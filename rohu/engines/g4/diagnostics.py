"""Assess whether ensemble information gain predicts value error on held-out openings."""
from train import Net,torch,batches
import json
from pathlib import Path
net=Net()
net.load_state_dict(torch.load('g4.pt',weights_only=True))
def entropy(p):
    p=p.clamp(1e-7,1-1e-7)
    return -p*p.log2()-(1-p)*(1-p).log2()
@torch.no_grad()
def assess():
    rows=[]
    for args,mask,t,y in batches(-1):
        logits,v=net(*args)
        p=(1+v.double())/2
        gain=entropy(p.mean(1))-entropy(p).mean(1)
        mse=(y-v.mean(1))**2
        policy=logits.masked_fill(mask,-1e8).softmax(1)
        miss=(policy.argmax(1)!=t).double()
        rows.append(torch.stack([gain,mse,miss],1))
    all_rows=torch.cat(rows)
    quarters=all_rows[all_rows[:,0].argsort()].chunk(4)
    return dict(correlation=float(torch.corrcoef(all_rows.T)[0,1]),
                quartiles=[dict(n=len(q),bits=float(q[:,0].mean()),value_mse=float(q[:,1].mean()),
                                top1=float(1-q[:,2].mean())) for q in quarters])
result=assess()
print(result)
Path('diagnostics.json').write_text(json.dumps(result,indent=2))
