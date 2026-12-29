"""Repeat the full fastest panel with two simultaneous games, same binaries and settings."""
import json
import hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import calibrate as cal

OUT = cal.OUT/'two_workers'
LOG = OUT/'pairs.jsonl'
TASKS = [t for t in cal.schedule() if t[2]==0]


def manifest():
    m = cal.manifest()
    m['workers'] = 2
    m['clocks'] = m['clocks'][:1]
    m['hashes']['low_load.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return m


def main():
    OUT.mkdir(exist_ok=True)
    m = OUT/'manifest.json'
    if not m.exists():
        m.write_text(json.dumps(manifest(),indent=2))
    assert manifest()==json.loads(m.read_text())
    assert cal.manifest()==json.loads((cal.OUT/'manifest.json').read_text())
    assert len(cal.LOG.read_text().splitlines())==720
    done = {(r['i'],r['elo'],r['c'],r['first']) for r in map(json.loads,LOG.open())} if LOG.exists() else set()
    tasks = [t for t in TASKS if t not in done]
    with ProcessPoolExecutor(2,initializer=cal.setup) as pool,LOG.open('a') as out:
        while tasks:
            again = []
            for task,r in zip(tasks,pool.map(cal.pair,tasks)):
                if any(max(g['times'])>30000 for g in r['games']):
                    with (OUT/'stalls.jsonl').open('a') as log:
                        print(json.dumps(r),file=log)
                    again.append(task)
                else:
                    print(json.dumps(r,separators=(',',':')),file=out,flush=True)
            tasks = again


if __name__=='__main__':
    main()
