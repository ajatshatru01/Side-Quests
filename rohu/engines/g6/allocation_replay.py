"""Repeat only entire pairs affected by host suspension, keeping the raw archive."""
import json
from allocation import OUT, pool
from allocation_run import pair


def key(row):
    return row['i'],row['arm']


def peak(row):
    return max(t[7] for g in row['games'] for t in g['trace'])


def affected():
    with (OUT/'matches.jsonl').open() as f:
        return {key(r):peak(r) for r in map(json.loads,f) if peak(r)>1000}


def rows():
    bad = affected()
    retries = {}
    with (OUT/'replays.jsonl').open() as f:
        for r in map(json.loads,f):
            assert key(r) in bad and key(r) not in retries and peak(r)<=1000
            retries[key(r)] = r
    assert bad.keys()==retries.keys()
    with (OUT/'matches.jsonl').open() as f:
        for row in map(json.loads,f):
            yield retries.get(key(row),row)


if __name__=='__main__':
    jobs = list(affected())
    print(len(jobs),'pairs',flush=True)
    with pool() as workers, (OUT/'replays.jsonl').open('x') as out:
        for row in workers.map(pair,jobs):
            print(json.dumps(row,separators=(',',':')),file=out,flush=True)
    print(sum(1 for row in rows()),'validated pairs')
