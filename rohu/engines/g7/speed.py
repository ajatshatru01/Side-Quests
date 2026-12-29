"""Latency includes UCI round trip, excludes new-game reset and engine startup."""
import json
import statistics
import time
from tournament import Engine, PATHS, OUT

samples = json.loads((OUT/'parity.json').read_text())
fens = [r['fen'] for r in samples if r['x'][1]>=20][:10]
results = {}
engines = {name:Engine(PATHS[name]) for name in ('G6','G7')}
for name,e in engines.items():
    print(e.name)
    for kind,cmd in [('fixed','nodes 60000'),('clock','wtime 60000 btime 60000'),
                     ('fast','wtime 60000 btime 60000')]:
        if kind=='fast':
            if name=='G6':
                continue
            e.send('setoption name MaxMoveTime value 100')
        times = []
        for fen in fens:
            e.reset()
            t = time.perf_counter()
            e.send('position fen '+fen)
            e.send('go '+cmd)
            reply,info = e.read('bestmove ')
            times.append(round(1000*(time.perf_counter()-t),3))
        results[name+'_'+kind] = dict(ms=times,median=statistics.median(times),maximum=max(times))
        print(kind,results[name+'_'+kind],flush=True)
    e.close()
(OUT/'speed.json').write_text(json.dumps(dict(fens=fens,results=results),indent=2))
