"""Fit G6 heads on the frozen graph representation. Supply the directory of unc*.jsonl."""
import ctypes as ct
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

root = Path(__file__).resolve().parent
torch.manual_seed(606)
torch.set_num_threads(3)
dll = ct.CDLL(str(root/'embed.dll'))
dll.init3()
dll.embedding.argtypes = [ct.c_char_p, ct.c_void_p, ct.c_void_p]
w = np.fromfile(root.parent/'g5/g5.bin', np.float32, count=48881)
assert w.size == 48881
rows = {}
for path in sorted(Path(sys.argv[1]).glob('unc*.jsonl')):
    for line in path.read_text().splitlines():
        fen, shallow, deep, held = json.loads(line)
        key = ' '.join(fen.split()[:4])
        if held or key not in rows:
            rows[key] = fen, shallow, deep, held
x = np.zeros((len(rows),145), np.float32)
split, masks, labels = [], [], []
for i,(key,(fen,a,b,held)) in enumerate(rows.items()):
    assert dll.embedding(fen.encode(),w.ctypes.data,x[i].ctypes.data)
    h = hashlib.sha256(key.encode()).digest()
    split.append(2 if held else int(h[0] < 26))
    masks.append([v < 205 for v in h[1:5]])
    lo,hi = np.tanh(np.array([a,b])/800)
    labels.append([hi,float(abs(hi-lo)>=.24)])
train,cal,test = [torch.tensor(np.flatnonzero(np.array(split)==j)) for j in range(3)]
print('train/cal/test',len(train),len(cal),len(test),flush=True)
x = torch.from_numpy(x)
mu = x[train].mean(0)
inv = 1/x[train].std(0).clamp_min(.001)
x = (x-mu)*inv
y,r = torch.tensor(labels,dtype=torch.float32).T
mask = torch.tensor(masks)
def head():
    return nn.Sequential(nn.Linear(145,32),nn.ReLU(),nn.Linear(32,1))
net = nn.ModuleList(head() for _ in range(10))
net[4:8].requires_grad_(False)
opt = torch.optim.AdamW(net.parameters(),lr=.003,weight_decay=.0001)

def forward(idx):
    z = x[idx]
    o = torch.cat([m(z) for m in net],1)
    return (o[:,:4]+.2*o[:,4:8]).tanh(),o[:,8],F.softplus(o[:,9])+.02

for epoch in range(16):
    for idx in train[torch.randperm(len(train))].split(256):
        v,u,e = forward(idx)
        loss = ((v-y[idx,None]).square()*mask[idx]).mean()
        loss += .25*F.binary_cross_entropy_with_logits(u,r[idx])
        loss += .2*F.huber_loss(e,(v.mean(1).detach()-y[idx]).abs(),delta=.2)
        opt.zero_grad()
        loss.backward()
        opt.step()

with torch.no_grad():
    logits = forward(cal)[1]
    temp = min(np.geomspace(.4,3,201), key=lambda t: F.binary_cross_entropy_with_logits(logits/t,r[cal]))
    def bits(q):
        q = q.clamp(1e-7,1-1e-7)
        return -q*q.log2()-(1-q)*(1-q).log2()
    v,u,e = forward(train)
    q = (v+1)/2
    gain = bits(q.mean(1))-bits(q).mean(1)
    norm = ((gain-gain.mean())/(3*gain.std())).clamp(0,1)
    meta = [temp,gain.mean(),gain.std(),norm.mean(),(u/temp).sigmoid().mean(),e.mean()]
    v,u,e = forward(test)
    p = (u/temp).sigmoid()
    truth = r[test]
    groups = p.argsort()
    print('metadata',list(map(float,meta)))
    print('MSE',float((v.mean(1)-y[test]).square().mean()),
          'Brier',float((p-truth).square().mean()),'constant',float((truth-r[train].mean()).square().mean()),
          'ECE',sum(float((p[g]-truth[g]).sum().abs()) for g in groups.tensor_split(10))/len(test),
          'quartiles',[float(truth[g].mean()) for g in groups.tensor_split(4)])
    print('probe',rows[list(rows)[test[0]]][0],float(v[0].mean()),float(p[0]),float(e[0]))
    with (root/'heads.f32').open('wb') as out:
        np.asarray(meta,np.float32).tofile(out)
        for t in [mu,inv,*net.parameters()]:
            t.numpy().T.copy().tofile(out)
