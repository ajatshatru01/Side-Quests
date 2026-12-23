"""Train two independent graph value estimators and a search-instability classifier."""
import json,ctypes,sys,random
from pathlib import Path
import numpy as np
import torch
from torch import nn
ROOT=Path(__file__).resolve().parent
torch.set_num_threads(4)
lib=ctypes.CDLL(str(ROOT/'summaries.dll'))
lib.init3()
lib.describe.argtypes=[ctypes.c_char_p,ctypes.c_void_p]
def matrix(fens):
    x=np.empty((len(fens),768),np.float32)
    for i,fen in enumerate(fens):
        assert lib.describe(fen.encode(),x[i].ctypes.data)
    return torch.from_numpy(x)
def data():
    old=json.loads(Path('../../data/seed.json').read_text())
    validation=json.loads(Path('../../experiments/validation.json').read_text())
    held={r[0] for r in validation}
    seen={' '.join(r[1].split()[:4]) for r in old+validation}
    test=[(r[1],r[3]) for r in validation]
    rows=[(r[1],r[3]) for r in old if r[0] not in held]
    for folder in ('../../data/base','../../data/extra'):
        for i in range(6):
            with open(f'{folder}/labels{i}.jsonl') as f:
                for line in f:
                    g,fen,_,cp=json.loads(line)
                    key=' '.join(fen.split()[:4])
                    if g not in held and key not in seen:
                        seen.add(key)
                        rows.append((fen,cp))
        if folder.endswith('base'):rows=rows[:500000]
    print('Unique training candidates',len(rows),flush=True)
    assert len(rows)>=1000000 and len(test)==2194
    rows=rows[:1000000]
    random.Random(504).shuffle(rows)
    def xy(rows):
        x=matrix([r[0] for r in rows])
        y=torch.tensor([r[1] for r in rows]).float().div(360).tanh()
        return x,y
    return xy(rows),xy(test)
def network():
    return nn.Sequential(nn.Linear(768,64),nn.ReLU(),nn.Linear(64,32),nn.ReLU(),nn.Linear(32,1))
def export(name,model):
    np.concatenate([p.detach().numpy().T.flatten() for p in model.parameters()]).astype('<f4').tofile(name+'.bin')
def uncertainty():
    train=[];test=[]
    for i in range(3):
        for line in open(f'unc{i}.jsonl'):
            fen,a,b,held=json.loads(line)
            (test if held else train).append((fen,float(abs(np.tanh(a/360)-np.tanh(b/360))>=.18)))
    assert len(train)==16000 and len(test)==2194
    x=matrix([r[0] for r in train+test])
    y=torch.tensor([r[1] for r in train+test])
    torch.manual_seed(531)
    model=network()
    opt=torch.optim.AdamW(model.parameters(),lr=.002)
    for _ in range(10):
        for ids in torch.randperm(13000).split(256):
            loss=nn.functional.binary_cross_entropy_with_logits(model(x[ids]).flatten(),y[ids])
            opt.zero_grad();loss.backward();opt.step()
    # Calibrate logits on 3,000 disjoint training examples. Fold the
    # affine transformation into the last layer for native inference.
    score=model(x[13000:16000]).flatten().detach()
    ab=torch.tensor([1.,0.],requires_grad=True)
    fit=torch.optim.LBFGS([ab],line_search_fn='strong_wolfe')
    def closure():
        fit.zero_grad()
        ll=nn.functional.binary_cross_entropy_with_logits(score*ab[0]+ab[1],y[13000:16000])
        ll.backward()
        return ll
    fit.step(closure)
    with torch.no_grad():
        model[-1].weight.mul_(ab[0])
        model[-1].bias.mul_(ab[0]).add_(ab[1])
    export('risk',model)
    p=model(x[len(train):]).flatten().sigmoid().detach()
    base=y[:len(train)].mean()
    y=y[len(train):]
    groups=p.argsort().chunk(4)
    metrics=dict(train=len(train),test=len(test),event_rate=float(y.mean()),brier=float((p-y).square().mean()),
        baseline=float((base-y).square().mean()),observed_by_quartile=[float(y[g].mean()) for g in groups])
    Path('risk.json').write_text(json.dumps(metrics,indent=2))
    print(metrics,flush=True)
def values():
    (x,y),(tx,ty)=data()
    predictions=[]
    metrics={}
    for seed in (510,511):
        torch.manual_seed(seed)
        model=network()
        opt=torch.optim.AdamW(model.parameters(),lr=.003)
        for epoch in range(4):
            for ids in torch.randperm(len(x)).split(1024):
                pred=model(x[ids]).flatten().tanh()
                loss=(pred-y[ids]).square().mean()
                opt.zero_grad();loss.backward();opt.step()
            opt.param_groups[0]['lr']*=.65
            print(seed,epoch,float(loss.detach()),flush=True)
        export(str(seed),model)
        p=model(tx).flatten().tanh().detach()
        predictions.append(p)
        metrics[str(seed)]=float((p-ty).square().mean())
    metrics['mean_mse']=float((torch.stack(predictions).mean(0)-ty).square().mean())
    Path('values.json').write_text(json.dumps(metrics,indent=2))
    print(metrics)
if __name__=='__main__':
    if 'risk' in sys.argv: uncertainty()
    else: values()
