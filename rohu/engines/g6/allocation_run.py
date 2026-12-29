"""Fixed 520-pair evaluations. Resume only if the original inputs still match."""
import hashlib
import json
import random
from pathlib import Path

from allocation import BASE, BOOK, CENTER, INC, LIMIT, OUT, THETA, arena, play, pool

ARMS = ('constant','shuffle','order')
SEED = 74621


def pair(job):
    i,arm = job
    params = json.loads((OUT/'controls.json').read_text()) if arm!='order' else None
    games = [None,None]
    for j in (i%2,1-i%2):
        g = play(BOOK[i],arm,j,SEED+2*i+j,params)
        # Time and node totals are exact. Keep compact per-move diagnostics.
        g['trace'] = [[s,band,left,base,round(h,6),round(mult,6),
                       None if r is None else round(r,6),round(ms,4),n]
                      for s,band,left,base,h,mult,r,ms,n in g['trace']]
        games[j] = g
    return dict(i=i,arm=arm,games=games,points=1+games[0]['score']-games[1]['score'])


def freeze():
    files = [arena.WEIGHTS,arena.ROOT/'rohu6.dll',arena.OUT/'tuned.json',OUT/'openings.json',
             OUT/'controls.json',OUT/'fit.json',Path(__file__),arena.ROOT/'allocation.py',
             arena.ROOT/'allocation_fit.py']
    hashes = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    plan = dict(pairs=520,arms=ARMS,base=BASE,increment=INC,nodes=LIMIT,seed=SEED,
                max_relative_time_gap=.01,primary='constant and shuffle, two-sided Holm 5%',
                hashes=hashes)
    assert len(BOOK)==520
    path = OUT/'plan.json'
    if path.exists():
        assert json.loads(path.read_text())==json.loads(json.dumps(plan))
    else:
        path.write_text(json.dumps(plan,indent=2))


if __name__=='__main__':
    freeze()
    path = OUT/'matches.jsonl'
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            done.add((r['i'],r['arm']))
    jobs = [(i,arm) for i in range(len(BOOK)) for arm in ARMS]
    random.Random(SEED).shuffle(jobs)
    with pool() as workers, path.open('a') as out:
        for r in workers.map(pair,[job for job in jobs if job not in done]):
            print(json.dumps(r,separators=(',',':')),file=out,flush=True)
            done.add((r['i'],r['arm']))
            if len(done)%100==0 or len(done)==len(jobs):
                print(len(done),'of',len(jobs),'pairs',flush=True)
