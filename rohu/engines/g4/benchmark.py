"""Compare cold-root equal simulation counts on fixed held-out boards."""
from matches import ROOT,chess,load,run
import time,statistics,json
rows=json.loads((ROOT.parents[1]/'experiments/validation.json').read_text())
a=load()
arms=[('G4',run,a,0),('no_tactics',run,a,2),('uniform',run,a,1),('no_gain',run,a,4)]
times={name:[] for name,*_ in arms}
for _,fen,*_ in rows[::67]:
    board=chess.Board(fen)
    if run(board,a,nodes=2)[1][4]<2: continue
    for i in range(4):
        for name,fn,w,flags in (arms if i%2==0 else reversed(arms)):
            start=time.perf_counter()
            count=fn(board,w,flags,48)[1][4]
            times[name].append((time.perf_counter()-start)*1000)
            assert count==48
    if len(times['G4'])>=128: break
r={name:statistics.median(t) for name,t in times.items()}
print(r)
(ROOT/'benchmark.json').write_text(json.dumps(r,indent=2))
