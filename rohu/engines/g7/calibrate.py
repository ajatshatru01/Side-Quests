"""Direct G7 calibration. Reuse the frozen tournament referee without modifying it."""
import hashlib
import json
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tournament as ref

OUT = ref.OUT/'stockfish19'
LOG = OUT/'pairs.jsonl'
SF = ref.HERE.parents[1]/'build/sf19/stockfish/stockfish-windows-x86-64-universal.exe'
CLOCKS = [(500,8),(2000,30),(10000,100)]
LEVELS = list(range(2000,3001,200))
WORKERS = 6
SETTINGS = dict(Threads=1,Hash=8,UCI_LimitStrength='true')
SEED = 70193


def schedule():
    rng = random.Random(SEED)
    tasks = []
    for prefix in ref.SUITE['roots']:
        ids = [i for i,line in enumerate(ref.BOOK) if line.startswith(prefix+' ')]
        assert len(ids)==26
        for j,i in enumerate(rng.sample(ids,12)):
            for c in range(3):
                tasks.append((i,LEVELS[j//2],c,rng.randrange(2)))
    rng.shuffle(tasks)
    assert len(tasks)==720
    return tasks


def manifest():
    paths = [SF,ref.PATHS['G7'],ref.OUT/'openings.json',Path(ref.__file__),Path(__file__)]
    return dict(clocks=[list(clock) for clock in CLOCKS],levels=LEVELS,seed=SEED,
                settings=SETTINGS,workers=WORKERS,stall_ms=30000,
                hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})


def setup():
    ref.engines = {'G7':ref.Engine(ref.PATHS['G7']),'SF':ref.Engine(SF)}
    assert ref.engines['G7'].name=='Rohu G7' and ref.engines['SF'].name=='Stockfish 19'
    for name,val in SETTINGS.items():
        ref.engines['SF'].send(f'setoption name {name} value {val}')


def pair(task):
    i,elo,c,first = task
    ref.BASE,ref.INC = CLOCKS[c]
    sf = ref.engines['SF']
    sf.send(f'setoption name UCI_Elo value {elo}')
    sf.send('isready')
    _,messages = sf.read('readyok')
    if any('error' in m.lower() or 'no such option' in m.lower() for m in messages):
        raise RuntimeError(messages)
    games = [None,None]
    for k in [first,1-first]:
        games[k] = ref.play([('G7','SF'),('SF','G7')][k],ref.BOOK[i])
    return dict(i=i,elo=elo,c=c,first=first,games=games,points=games[0]['score']+1-games[1]['score'])


def main():
    OUT.mkdir(exist_ok=True)
    m = OUT/'manifest.json'
    if not m.exists():
        m.write_text(json.dumps(manifest(),indent=2))
    assert manifest()==json.loads(m.read_text())
    tasks = schedule()
    done = {(r['i'],r['elo'],r['c'],r['first']) for r in map(json.loads,LOG.open())} if LOG.exists() else set()
    tasks = [t for t in tasks if t not in done]
    with ProcessPoolExecutor(WORKERS,initializer=setup) as pool,LOG.open('a') as out:
        while tasks:
            again = []
            for task,r in zip(tasks,pool.map(pair,tasks)):
                if any(max(g['times'])>30000 for g in r['games']):
                    with (OUT/'stalls.jsonl').open('a') as log:
                        print(json.dumps(r),file=log)
                    again.append(task)
                else:
                    print(json.dumps(r,separators=(',',':')),file=out,flush=True)
            tasks = again


if __name__=='__main__':
    main()
