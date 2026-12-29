"""End-to-end G4 fine-tuning on the held-out opening split."""
import numpy as np,torch,json,math
from pathlib import Path
from torch import nn
import torch.nn.functional as F
torch.set_num_threads(4)
torch.manual_seed(409)
class Net(nn.Module):
    def __init__(self, checkpoint='g4.pt'):
        super().__init__()
        self.embed=nn.Linear(22,48)
        self.layers=nn.ModuleList([nn.Linear(240,48) for _ in range(2)])
        self.policy=nn.Sequential(nn.Linear(104,32),nn.ReLU(),nn.Linear(32,2))
        self.att=nn.Linear(48,2)
        self.hidden=nn.Linear(144,96)
        self.context=nn.Linear(144,36)
        self.v=nn.Parameter(torch.zeros(4,24))
        self.bias=nn.Parameter(torch.zeros(4))
        self.edge=nn.Parameter(torch.zeros(676))
        # Continue from the released G4 weights. The earlier pretraining
        # checkpoints are not required to evaluate or fine-tune this model.
        self.load_state_dict(torch.load(checkpoint,weights_only=True))
    def forward(self,x,rows,idx,key,m,attention=True,readout=False):
        b=len(x)
        # Normalize over all incoming relations and restore the original in-degree.
        dest=rows*64+idx//64%64
        scale=self.edge.clamp(-3,3).exp()[key] if attention else torch.ones_like(key,dtype=x.dtype)
        denom=x.new_zeros(b*64).scatter_add_(0,dest,scale)
        count=torch.bincount(dest,minlength=b*64)
        weights=scale*count[dest]/denom[dest]
        a=x.new_zeros(b,16384)
        a[rows,idx]=weights
        a=a.view(b,256,64)
        h=self.embed(x).relu()
        for layer in self.layers:
            h=h+layer(torch.cat([h,*a.bmm(h).chunk(4,1)],2)).relu()
        batch=torch.arange(b)[:,None]
        u=torch.cat([h[batch,m[:,:,0]],h[batch,m[:,:,1]],F.one_hot(m[:,:,2],6).float(),m[:,:,3:].float()],2)
        rep=self.policy[:2](u)
        move=torch.cat([rep,self.policy[2](rep),m[:,:,3].float().unsqueeze(-1),(m[:,:,2]>0).float().unsqueeze(-1)],2)
        att=self.att(h).masked_fill(x[:,:,12:13]>0,-1e8).softmax(1)
        z=torch.cat([h.sum(1)/8,(att.transpose(1,2)@h).flatten(1)],1)
        v=(self.hidden(z).relu().view(b,4,24)*self.v).sum(2)+self.bias
        result=move[:,:,32]+.1*(move*self.context(z)[:,None]).sum(2),v.tanh()
        return (*result,z) if readout else result
    def export(self, destination=None):
        parts=[]
        def emit(mod):
            parts.extend([mod.weight.detach().numpy().T.flatten(),mod.bias.detach().numpy()])
        for mod in [self.embed,*self.layers,self.policy[0],self.policy[2]]:emit(mod)
        # Keep the G3 layout for native inference. Its old value subnetwork is unused.
        parts.append(np.zeros(28867-sum(p.size for p in parts),np.float32))
        for mod in (self.att,self.hidden,self.context):emit(mod)
        parts.extend([self.v.detach().numpy().flatten(),self.bias.detach().numpy(),self.edge.detach().clamp(-3,3).exp().numpy()])
        packed=np.concatenate(parts).astype('<f4')
        if destination is not None:
            packed.tofile(destination)
            return
        packed.tofile('g4.bin')
        torch.save(self.state_dict(),'g4.pt')
def batches(i):
    with np.load(f'cache/{i}.npz') as d:
        x=torch.from_numpy(d['x']).float()
        e,m=[torch.from_numpy(d[k].astype(np.int64)) for k in ('e','m')]
        y=torch.from_numpy(d['y'])
    nums,lens,t=y[:,:3].long().T
    starts=lens.cumsum(0)-lens
    pos=0
    for ids in torch.arange(len(x)).split(192):
        rows=torch.repeat_interleave(torch.arange(len(ids)),nums[ids])
        idx,key=e[pos:pos+len(rows)].T
        pos+=len(rows)
        col=torch.arange(lens[ids].max())
        mask=col[None]>=lens[ids,None]
        moves=m[(starts[ids,None]+col).masked_fill(mask,0)]
        yield (x[ids],rows,idx,key,moves),mask,t[ids],y[ids,3]
@torch.no_grad()
def evaluate(net,att=True):
    results=[]
    for args,mask,t,y in batches(-1):
        logits,v=net(*args,attention=att)
        p=logits.masked_fill(mask,-1e8)
        r=(p>p.gather(1,t[:,None])).sum(1)+1
        results.append(torch.stack([r.float(),(v.mean(1)-y)**2,v.std(1,unbiased=False)],1))
    r,e,s=torch.cat(results).T
    return dict(top1=float((r==1).float().mean()),top3=float((r<=3).float().mean()),mse=float(e.mean()),sigma=float(s.mean()),corr=float(torch.corrcoef(torch.stack([e,s]))[0,1]))
if __name__=='__main__':
    net=Net()
    opt=torch.optim.AdamW([{'params':[p for k,p in net.named_parameters() if k!='edge'],'lr':.00023},{'params':[net.edge],'lr':.004}])
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,50*53,eta_min=.00002)
    initial={k:v.detach().clone() for k,v in net.named_parameters()}
    print('Before',evaluate(net),flush=True)
    for j,i in enumerate(torch.randperm(50).tolist()):
        for args,mask,t,y in batches(i):
            p,v=net(*args,attention=torch.rand(()).item()>.10)
            loss=F.cross_entropy(p.masked_fill(mask,-1e8),t)+3*((v-y[:,None]).square()*(torch.rand_like(v)<.75)).mean()
            opt.zero_grad();loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),2)
            opt.step();sched.step()
        if (j+1)%5==0:print(j+1,float(loss.detach()),flush=True)
    updates={k:float((v.detach()-initial[k]).norm()) for k,v in net.named_parameters()}
    assert min(updates.values())>0
    metrics=dict(full=evaluate(net),uniform=evaluate(net,False),updates=updates)
    net.export()
    Path('metrics.json').write_text(json.dumps(metrics,indent=2))
    print(metrics)
