"""Joint warm-start training. Regenerates graph tensors directly from teacher FENs."""
import ctypes as ct
import hashlib
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT/'experiments/g6-joint'
sys.path.insert(0,str(ROOT/'engines'))
from g4.train import Net

torch.set_num_threads(5)
torch.manual_seed(607)
rng = random.Random(607)
lib = ct.CDLL(str(ROOT/'engines/g4/inputs.dll'))
lib.init3()
lib.inputs.argtypes = [ct.c_char_p]+[ct.c_void_p]*3


def key(fen):
    return ' '.join(fen.split()[:4])


def dataset():
    held = json.loads((ROOT/'experiments/validation.json').read_text())
    excluded = {r[0] for r in held}
    seed = json.loads((ROOT/'data/seed.json').read_text())
    policy = {key(r[1]):r[2] for r in seed+held}
    labels = {}
    for path in sorted((ROOT/'.rohu-local/Rohu-G5').glob('unc*.jsonl')):
        for line in path.read_text().splitlines():
            fen,a,b,test = json.loads(line)
            k = key(fen)
            if test or k not in labels:
                labels[k] = (fen,policy[k],b,float(abs(np.tanh(b/800)-np.tanh(a/800))>=.24),test)
    risk,cal,testset = [],[],[]
    for k,(*row,test) in labels.items():
        target = testset if test else cal if hashlib.sha256(k.encode()).digest()[0]<26 else risk
        target.append(row)
    assert (len(risk),len(cal),len(testset))==(14446,1554,2194)
    seen = set(labels)|{key(r[1]) for r in held}
    train = []
    def add(row):
        group,fen,best,cp = row
        k = key(fen)
        if group not in excluded and k not in seen:
            seen.add(k)
            train.append((fen,best,cp,-1.))
    for r in seed:
        add(r)
    for folder in ('base','extra'):
        for path in sorted((ROOT/'data'/folder).glob('labels*.jsonl')):
            for line in path.read_text().splitlines():
                add(json.loads(line))
                if len(train)==500000:
                    rng.shuffle(train)
                    return train,risk,cal,testset
    raise ValueError('incomplete corpus')


def square(m):
    return ord(m[0])-97+8*(int(m[1])-1)


def batch(rows):
    x = np.empty((len(rows),64,22),np.float32)
    pairs = np.empty((16384,2),np.uint16)
    moves = np.empty((256,5),np.uint8)
    edges,actions,targets,masks = [],[],[],[]
    for j,(fen,best,cp,r) in enumerate(rows):
        n,m = divmod(lib.inputs(fen.encode(),x[j].ctypes.data,pairs.ctypes.data,moves.ctypes.data),256)
        assert n>=0 and m
        target = [square(best),square(best[2:]),'  nbrq'.index(best[4]) if len(best)>4 else 0]
        t = np.flatnonzero((moves[:m,:3]==target).all(1))
        assert len(t)==1,(fen,best)
        edges.append(pairs[:n].copy())
        actions.append(moves[:m].copy())
        targets.append((n,m,t[0],np.tanh(cp/800),r))
        masks.append([v<205 for v in hashlib.sha256(key(fen).encode()).digest()[1:5]])
    y = torch.tensor(targets,dtype=torch.float32)
    nums,lens,t = y[:,:3].long().T
    dest = torch.repeat_interleave(torch.arange(len(rows)),nums)
    idx,rel = torch.from_numpy(np.concatenate(edges).astype(np.int64)).T
    moves = torch.nn.utils.rnn.pad_sequence([torch.from_numpy(a) for a in actions],batch_first=True).long()
    mask = torch.arange(moves.size(1))[None]>=lens[:,None]
    return (torch.from_numpy(x),dest,idx,rel,moves),mask,t,y[:,3],y[:,4],torch.tensor(masks)


class Joint(nn.Module):
    def __init__(self):
        super().__init__()
        self.graph = Net(ROOT/'engines/g4/g4.pt')
        self.heads = nn.ModuleList(nn.Sequential(nn.Linear(145,32),nn.ReLU(),nn.Linear(32,1)) for _ in range(10))
        self.heads[4:8].requires_grad_(False)
        weights = np.fromfile(HERE/'heads.f32',np.float32)
        self.mu,self.inv = torch.from_numpy(weights[6:296].reshape(2,145))
        pos = 296
        with torch.no_grad():
            for p in self.heads.parameters():
                p.copy_(torch.from_numpy(weights[pos:pos+p.numel()].reshape(tuple(p.shape)[::-1]).T))
                pos += p.numel()
        assert pos==len(weights)

    def forward(self,inputs):
        logits,base,z = self.graph(*inputs,readout=True)
        h = (torch.cat((z,base.mean(1,keepdim=True)),1)-self.mu)*self.inv
        scores = torch.cat([head(h.detach() if 4<=i<8 else h) for i,head in enumerate(self.heads)],1)
        v = (scores[:,:4]+.2*scores[:,4:8]).tanh()
        return logits,v,scores[:,8],F.softplus(scores[:,9])+.02

    def export(self,metadata):
        with (HERE/'joint.f32').open('wb') as out:
            self.graph.export(out)
            np.asarray(metadata,np.float32).tofile(out)
            for t in [self.mu,self.inv,*self.heads.parameters()]:
                t.detach().numpy().T.copy().tofile(out)


@torch.no_grad()
def predict(net,rows):
    out = []
    for i in range(0,len(rows),192):
        inputs,mask,t,y,r,_ = batch(rows[i:i+192])
        logits,v,u,e = net(inputs)
        hit = logits.masked_fill(mask,-1e8).argmax(1)==t
        out.append(torch.cat((v,torch.stack([u,e,y,r,hit],1)),1))
    return torch.cat(out)


def metrics(pred,temp):
    u,e,y,r,hit = pred[:,4:].T
    mean = pred[:,:4].mean(1)
    p = (u/temp).sigmoid()
    return dict(top1=hit.mean().item(),mse=(mean-y).square().mean().item(),
                brier=(p-r).square().mean().item(),error_mae=(e-(mean-y).abs()).abs().mean().item(),
                quartiles=[r[g].mean().item() for g in p.argsort().tensor_split(4)])


def main():
    start = time.monotonic()
    train,risk,cal,test = dataset()
    net = Joint()
    initial = {k:p.detach().clone() for k,p in net.named_parameters()}
    before = metrics(predict(net,test),1.1754868)
    print('initial',before,flush=True)
    opt = torch.optim.AdamW([
        dict(params=[p for k,p in net.graph.named_parameters() if k!='edge'],lr=.00011),
        dict(params=[net.graph.edge],lr=.0015),
        dict(params=[p for p in net.heads.parameters() if p.requires_grad],lr=.00065)],weight_decay=.0001)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt,(len(train)+191)//192,eta_min=.00001)
    for i in range(0,len(train),192):
        j = (i//192)*16%len(risk)
        if j<16:
            rng.shuffle(risk)
        rows = train[i:i+192]+risk[j:j+16]
        inputs,mask,t,y,r,m = batch(rows)
        logits,v,u,e = net(inputs)
        loss = F.cross_entropy(logits.masked_fill(mask,-1e8),t)
        loss = loss+((v-y[:,None]).square()*m).mean()
        loss = loss+.25*F.binary_cross_entropy_with_logits(u[r>=0],r[r>=0])
        loss = loss+.2*F.huber_loss(e,(v.mean(1).detach()-y).abs(),delta=.2)
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),2,error_if_nonfinite=True)
        opt.step()
        sched.step()
        if i%24960==0:
            print(i,round(time.monotonic()-start,1),float(loss.detach()),flush=True)
    updates = {k:float((p.detach()-initial[k]).norm()) for k,p in net.named_parameters()}
    assert all((updates[k]>0)==p.requires_grad for k,p in net.named_parameters())
    pred = predict(net,cal)
    temp = min(np.geomspace(.4,3,201),key=lambda t:F.binary_cross_entropy_with_logits(pred[:,4]/t,pred[:,7]))
    pred = predict(net,risk)
    def bits(q):
        q=q.clamp(1e-7,1-1e-7)
        return -q*q.log2()-(1-q)*(1-q).log2()
    q = (pred[:,:4]+1)/2
    gain = bits(q.mean(1))-bits(q).mean(1)
    meta = [temp,gain.mean(),gain.std(),((gain-gain.mean())/(3*gain.std())).clamp(0,1).mean(),
            (pred[:,4]/temp).sigmoid().mean(),pred[:,5].mean()]
    final = predict(net,test)
    after = metrics(final,temp)
    info = dict(before=before,after=after,metadata=list(map(float,meta)),updates=updates,
                probe=[test[0][0],float(final[0,:4].mean()),float((final[0,4]/temp).sigmoid()),float(final[0,5])])
    net.export(meta)
    (OUT/'training.json').write_text(json.dumps(info,indent=2))
    print('final',after,flush=True)


if __name__=='__main__':
    main()
