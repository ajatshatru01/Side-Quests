from native import *
from train import Net,torch,batches
import json,sys,chess.engine
w=load()
net=Net()
net.load_state_dict(torch.load('g4.pt',weights_only=True))
test=json.loads((ROOT.parents[1]/'experiments/validation.json').read_text())
@torch.no_grad()
def parity():
    start=0
    for args,mask,t,y in batches(-1):
        for flags in [2,3]:
            logits,v=net(*args,attention=not flags&1)
            prob=logits.masked_fill(mask,-1e8).softmax(1)
            for j in range(0,len(y),5):
                b=chess.Board(test[start+j][1])
                m,s,c,n,p=run(b,w,flags,2)
                assert set(b.legal_moves)==set(decode(int(a)) for a in c)
                assert m in b.legal_moves and 0<=s[10]<=1
                vj=v[j].numpy()
                # Binary head identity information via KL divergences.
                q=(1+vj.astype(float))/2
                q=np.clip(q,1e-7,1-1e-7)
                mean=q.mean()
                gain=(q*np.log2(q/mean)+(1-q)*np.log2((1-q)/(1-mean))).mean()
                np.testing.assert_allclose(s[[0,1,10]],[vj.mean(),vj.std(),gain],atol=.0005)
                np.testing.assert_allclose(p,prob[j,:len(c)].numpy(),atol=.0005)
        start+=len(y)
    print('Native graph, attention, legal moves, values and information gain passed')
parity()
b=chess.Board()
tree=Tree()
m,s,*_=run(b,w,nodes=256,tree=tree)
assert s[9]==0 and s[11]>0 and s[4]==256
b.push(m)
reply,s,*_=run(b,w,nodes=96,tree=tree)
assert s[9]>0 and s[4]==96
b.push(reply)
m,s,*_=run(b,w,nodes=48,tree=tree)
assert s[9]>0 and m in b.legal_moves
assert run(b,w,16,tree=tree)[1][9]==0
assert run(b,w,2,tree=tree)[1][11]==0
assert run(b,w,4,tree=tree)[1][6]==0
assert run(chess.Board(),w,tree=tree)[1][9]==0
assert run(chess.Board('7k/8/5KQ1/8/8/8/8/8 w - - 99 1'),w)[0].uci()=='g6g7'
assert not run(chess.Board('7k/5K2/6Q1/8/8/8/8/8 b - - 0 1'),w)[0]
b=chess.Board()
for move in ['g1f3','g8f6','f3g1','f6g8']*2: b.push_uci(move)
assert not run(b,w)[0]
print('Tree reuse, invalidation, budgets, terminal rules and controls passed')
u=chess.engine.SimpleEngine.popen_uci(str(ROOT/'Rohu-G4.cmd'))
try:
    for mode in ['gain','legacy','off']:
        u.configure({'Entropy':mode})
        assert u.play(chess.Board(),chess.engine.Limit(nodes=48)).move in chess.Board().legal_moves
    task=u.analysis(chess.Board())
    task.stop()
    assert task.wait().move in chess.Board().legal_moves
finally: u.quit()
print('UCI passed')
