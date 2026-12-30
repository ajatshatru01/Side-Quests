"""Rohu Research Infrastructure command line."""
import argparse
from contextlib import closing
import json
import re
import sqlite3
import time
from pathlib import Path
import arena
from report import Stats, render

PROFILES = dict(quick=(240,500,8), validation=(1000,1000,15), confirmation=(4800,2000,30))


def options(values):
    out = {}
    for item in values:
        if not re.fullmatch(r'[A-Za-z]\w*=-?\d+',item):
            raise ValueError('Expected spin option Name=integer')
        name, value = item.split('=')
        out[name] = int(value)
    return ' '.join(f'{k} {v}' for k,v in sorted(out.items()))


def experiment(folder, plan):
    folder.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(folder/'pairs.sqlite')) as db:
        run_locked(folder, plan, db)


def run_locked(folder, plan, db):
    db.execute('CREATE TABLE IF NOT EXISTS pairs(id INTEGER PRIMARY KEY, games TEXT, elapsed REAL)')
    db.execute('BEGIN IMMEDIATE')
    path = folder/'plan.json'
    if path.exists() and json.loads(path.read_text()) != plan:
        raise ValueError('Frozen plan differs. Use a new name or restore original settings and binaries.')
    if not path.exists():
        arena.save(path,plan)
    stats = Stats()
    rows = plan['rows']
    elapsed = 0
    for i, games, elapsed in db.execute('SELECT * FROM pairs ORDER BY id'):
        if i != len(stats.trend):
            raise ValueError('Broken checkpoint sequence')
        stats.add(rows[i], json.loads(games))
    db.commit()
    start = time.monotonic()
    offset = len(stats.trend)
    last = 0
    if offset:
        d = stats.summarize(plan,elapsed)
        render(folder,plan,stats,d)
        if d['state'] != 'running':
            print(d)
            return

    def accept(index, games):
        nonlocal last
        i = index+offset
        seconds = elapsed+time.monotonic()-start
        db.execute('INSERT INTO pairs VALUES (?,?,?)',(i,json.dumps(games),seconds))
        db.commit()
        stats.add(rows[i],games)
        d = stats.summarize(plan,seconds)
        done = d['state']!='running'
        if done or not index or seconds-last>=2:
            render(folder,plan,stats,d)
            last = seconds
            print(f"{d['games']}/{d['target']}  {d['wdl']}  {d['gpm']} games/min  flags {d['flags']}  {d['state']}",flush=True)
        return done

    print(folder/'live.html', flush=True)
    arena.play(plan['config'],rows[offset:],plan['jobs'],accept)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['run','calibrate','audit','replay'])
    p.add_argument('name',nargs='?')
    p.add_argument('--profile',choices=PROFILES,default='quick')
    p.add_argument('--games',type=int)
    p.add_argument('--base',type=int,help='milliseconds per side')
    p.add_argument('--inc',type=int,help='milliseconds per move')
    p.add_argument('--nodes',type=int,default=0)
    p.add_argument('--jobs',type=int,help='override automatic calibration')
    p.add_argument('--candidates',nargs='+',type=int,default=[1,2])
    p.add_argument('--pairs',type=int,default=12,help='pilot pairs per candidate')
    p.add_argument('--sprt',action='store_true')
    p.add_argument('--h1',type=float,default=10)
    p.add_argument('--a',type=Path,default=arena.G8)
    p.add_argument('--b',type=Path,default=arena.G7)
    p.add_argument('--set-a',action='append',default=[])
    p.add_argument('--set-b',action='append',default=[])
    p.add_argument('--book',type=Path,default=arena.BOOK)
    p.add_argument('--budget',type=float,default=.65)
    args = p.parse_args()
    if args.action=='replay':
        import replay
        replay.sweep(args.budget)
        return
    if args.action!='calibrate' and not re.fullmatch(r'[a-zA-Z0-9_-]+',args.name or ''):
        p.error('Supply an experiment name with letters, numbers, _ or -')
    folder = arena.LOCAL/(args.name or 'pilot')
    if args.action=='audit':
        import audit
        audit.verify(folder)
        return
    games,base,inc = PROFILES[args.profile]
    games = games if args.games is None else args.games
    base = base if args.base is None else args.base
    inc = inc if args.inc is None else args.inc
    if not (0<base<=10000000 and 0<=inc<=100000 and 0<=args.nodes<=10**9 and 0<args.h1<=400):
        p.error('Invalid clock, node budget or hypothesis')
    if any(not 1<=j<=64 for j in args.candidates+[args.jobs if args.jobs is not None else 1]):
        p.error('Use between 1 and 64 workers')
    if args.nodes:
        print('Fixed nodes bypass the G7/G8 clock policies. Use for search comparisons only.')
        base,inc = 1,0
    cfg = arena.config(args.a,args.b,base,inc,args.nodes,[options(args.set_a),options(args.set_b)])
    if args.action=='calibrate':
        data = arena.pilot(cfg,args.candidates,args.pairs,args.book)
        print('Selected workers',data['selected'])
        return
    book = json.loads(args.book.read_text())
    if games<2 or games%2 or games>2*len(book['test']):
        p.error('Use an even number of games covered by the test book')
    rows = book['test'][:games//2]
    for row in rows:
        if type(row['first'])!=int or row['first'] not in (0,1) or not re.fullmatch(r'[a-h1-8qnr ]*',row['line']):
            p.error('Invalid opening or color')
    jobs = args.jobs
    frozen = folder/'plan.json'
    if jobs is None and frozen.exists():
        jobs = json.loads(frozen.read_text())['jobs']
    if jobs is None:
        path = arena.LOCAL/(arena.key(cfg)+'.json')
        data = json.loads(path.read_text()) if path.exists() else {}
        if data.get('version')!=2 or data.get('book')!=arena.digest(args.book) or time.time()-data.get('time',0)>86400:
            data = arena.pilot(cfg,args.candidates,args.pairs,args.book)
        jobs = data['selected']
    plan = dict(config=cfg,profile=args.profile,games=games,rows=rows,jobs=jobs,
                book=arena.digest(args.book),sprt=args.sprt,h1=args.h1,
                code={s:arena.digest(Path(__file__).with_name(s)) for s in ('lab.py','arena.py','report.py')})
    experiment(folder,plan)


if __name__=='__main__':
    main()


