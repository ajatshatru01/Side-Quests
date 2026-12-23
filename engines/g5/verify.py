"""Regression suite for G5 native inference, transpositions, and UCI."""
from native import *
import json,sys,chess.engine
from matches import g4
from train import network,matrix,torch
w=load()
old=g4.load()
models=[]
for ix in range(3):
    flat=w[48881+ix*BLOCK:48881+(ix+1)*BLOCK]
    mod=network()
    pos=0
    for p in mod.parameters():
        p.data.copy_(torch.tensor(flat[pos:pos+p.numel()].reshape(tuple(reversed(p.shape))).T.copy()))
        pos+=p.numel()
    models.append(mod)
rows=json.loads(Path('../../experiments/validation.json').read_text())[::13]
x=matrix([r[1] for r in rows])
with torch.no_grad():
    outputs=torch.stack([m(x).flatten() for m in models],1)
    outputs[:,:2]=outputs[:,:2].tanh()
    outputs[:,2]=outputs[:,2].sigmoid()
for j,(_,fen,_,_) in enumerate(rows):
    b=chess.Board(fen)
    m,s,c,n,p=run(b,w,nodes=3)
    assert set(b.legal_moves)==set(decode(int(i)) for i in c)
    o=g4.run(b,old,nodes=2)[1]
    side=outputs[j].numpy()
    values=np.array([o[0],*side[:2]],float)
    weights=np.array([.7,.15,.15])
    mean=values@weights
    std=np.sqrt((values-mean)**2@weights)
    q=np.clip((1+values)/2,1e-7,1-1e-7)
    avg=q@weights
    gain=weights@(q*np.log2(q/avg)+(1-q)*np.log2((1-q)/(1-avg)))
    np.testing.assert_allclose(s[[0,1,10,14]],[mean,std,gain,side[2]],atol=.0002)
    assert abs(run(b,w,128,1)[1][0]-o[0])<1e-5
    if j%10==0:
        a=run(b,w,nodes=64)
        rebuild=run(b,w,32,64)
        for lhs,rhs in zip(a[1:],rebuild[1:]):np.testing.assert_array_equal(lhs,rhs)
print('Native ensemble, risk, information gain and incremental parity passed')
s=run(chess.Board(),w,nodes=2000)[1]
assert s[12]>=s[13]>0
assert run(chess.Board(),w,512,2000)[1][12]==0
assert run(chess.Board(),w,256)[1][14]==0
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
u=chess.engine.SimpleEngine.popen_uci(str(ROOT/'Rohu-G5.cmd'))
try:
    for mode in ['gain','risk','off']:
        u.configure({'Entropy':mode})
        assert u.play(chess.Board(),chess.engine.Limit(nodes=48)).move in chess.Board().legal_moves
    for key in ['Incremental','SEE','Ensemble','LearnedRisk','Transpositions']:
        u.configure({key:False})
        assert u.play(chess.Board(),chess.engine.Limit(nodes=48)).move in chess.Board().legal_moves
        u.configure({key:True})
    task=u.analysis(chess.Board())
    task.stop()
    assert task.wait().move in chess.Board().legal_moves
finally: u.quit()
print('UCI passed')
