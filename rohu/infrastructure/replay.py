"""Evaluate first-stop policies with prefix minima, one sort and cumulative sums."""
import gzip
import json
import subprocess
import time

import numpy as np
import arena

STUDY = arena.ROOT/'experiments/study04'


def table():
    source = STUDY/'traces.jsonl.gz'
    holdout = STUDY/'holdout.npz'
    cache_id = arena.key([arena.digest(p) for p in (source, holdout, arena.WORKER, __file__)])
    cache = arena.LOCAL/('replay-'+cache_id+'.npz')
    if not cache.exists():
        rows = []
        with gzip.open(source) as f:
            for board, line in enumerate(f):
                r = json.loads(line)
                cp = r['scores']
                for move, nxt, x, cost, complete in r['steps']:
                    gain = 0 if move==nxt else 50*(np.tanh(cp[nxt]/400)-np.tanh(cp[move]/400))
                    rows.append([board,r['family']%5,gain,cost,*x])
        data = np.asarray(rows)
        pred = subprocess.run([str(arena.WORKER),'predict'],check=True,stdout=-1,
                              input=data[:,4:].astype('<f4').tobytes()).stdout
        pred = np.fromstring(pred.decode(),sep=' ')
        test = data[:,1]==0
        with np.load(holdout) as ref:
            np.testing.assert_allclose(pred[test],ref['full'][:,0],atol=1e-9)
            np.testing.assert_allclose(data[test,2:4],ref['rows'][:,4:6],atol=1e-9)
        minima = pred.copy()
        for i in range(1,len(data)):
            if data[i,0]==data[i-1,0]:
                minima[i] = min(minima[i-1],pred[i])
        arena.LOCAL.mkdir(exist_ok=True,parents=True)
        np.savez(cache, rows=np.column_stack((data[:,:4],minima)))
    with np.load(cache) as f:
        return cache_id, f['rows']


def curve(rows, thresholds):
    # Continuing at checkpoint k requires every prediction through k >= threshold.
    ordered = rows[rows[:,4].argsort()]
    sums = np.vstack((ordered[:,2:4][::-1].cumsum(axis=0)[::-1],[0,0]))
    chosen = sums[np.searchsorted(ordered[:,4],thresholds)]
    return chosen[:,0]/len(np.unique(rows[:,0])), chosen[:,1]/sums[0,1]


def sweep(budget):
    if not 0<=budget<=1:
        raise ValueError('Budget is a fraction between 0 and 1')
    start = time.perf_counter()
    cache_id, rows = table()
    ready = time.perf_counter()
    valid = rows[rows[:,1]==1]
    thresholds = np.r_[np.unique(valid[:,4]),np.nextafter(valid[:,4].max(),np.inf)]
    gains, costs = curve(valid,thresholds)
    k = int(np.argmax(np.where(costs<=budget,gains,-np.inf)))
    held = rows[rows[:,1]==0]
    test_gain,test_cost = curve(held, np.array([-np.inf,thresholds[k]]))
    result = dict(cache=cache_id,checkpoints=len(rows),validation=len(valid),holdout=len(held),
                  thresholds=len(thresholds),budget=budget,threshold=float(thresholds[k]),
                  validation_gain=float(gains[k]),validation_cost=float(costs[k]),
                  holdout_gain=float(test_gain[1]),holdout_cost=float(test_cost[1]),
                  holdout_always_continue_gain=float(test_gain[0]),
                  load_seconds=round(ready-start,4),sweep_seconds=round(time.perf_counter()-ready,5))
    out = arena.LOCAL/f'replay-{budget}.json'
    arena.save(out,result)
    np.savetxt(out.with_suffix('.csv'),np.column_stack((thresholds,gains,costs)),
               header='threshold,utility_gain_per_board,additional_node_fraction',delimiter=',',comments='')
    print(json.dumps(result,indent=2))
