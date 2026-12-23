"""Fixed-position timing, transposition accounting and evaluation diagnostics."""
from matches import ROOT,chess,load,run,g4
import time,statistics,json
import numpy as np
rows=json.loads((ROOT.parents[1]/'experiments/validation.json').read_text())
a,b=load(),g4.load()
arms=[('G4',g4.run,b,0),('G5',run,a,0),('rebuild',run,a,32),('no_see',run,a,64),('no_ensemble',run,a,128),('no_tt',run,a,512),('no_bonus',run,a,4)]
results={}
boards=[]
for _,fen,*_ in rows[::67]:
    board=chess.Board(fen)
    if run(board,a,nodes=2)[1][4]<2:continue
    boards.append(board)
    if len(boards)>=32:break
for budget,repeats in [(48,4),(512,2)]:
    timings={name:[] for name,*_ in arms}
    hits=shared=evals=0
    for board in boards:
        for i in range(repeats):
            each={}
            for name,fn,w,flags in (arms if i%2==0 else reversed(arms)):
                start=time.perf_counter()
                m,s,c,n,p=fn(board,w,flags,budget)
                timings[name].append((time.perf_counter()-start)*1000)
                assert s[4]==budget
                each[name]=n
                if name=='G5':
                    hits+=int(s[12]);shared+=int(s[13]);evals+=int(s[7])
            assert np.array_equal(each['G5'],each['rebuild'])
    results[str(budget)]=dict(boards=len(boards),passes=repeats,median_ms={k:statistics.median(v) for k,v in timings.items()},
                              hits=hits,shared=shared,expansions=evals)
    print(results[str(budget)],flush=True)
scores=[]
for _,fen,target,cp in rows:
    board=chess.Board(fen)
    _,s,c,n,p=run(board,a,nodes=1)
    _,o,*_=g4.run(board,b,nodes=1)
    y=np.tanh(cp/360)
    scores.append([float((s[0]-y)**2),float((o[0]-y)**2),float(s[10]),float(s[14]),float(s[1])])
z=np.array(scores)
results['heldout']=dict(count=len(z),g5_mse=z[:,0].mean(),g4_mse=z[:,1].mean(),
    corr_with_squared_error=dict(zip(['information_gain','risk','disagreement'],np.corrcoef(z.T)[0,2:])))
print(results['heldout'])
(ROOT/'benchmark.json').write_text(json.dumps(results,indent=2))
