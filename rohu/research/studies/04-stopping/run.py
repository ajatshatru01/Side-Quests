"""Study 04. Arm 0 is adaptive. Game k has arm k as White."""
import gzip
import hashlib
import json
import math
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

import chess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT/'experiments/study04'
sys.path.insert(1,str(ROOT/'engines/g7'))
from tournament import Engine

EXE = ROOT/'engines/g8/Rohu-G8.exe'
CONTROL = ROOT/'experiments/study02/G7-study02.exe'
BOOK = json.loads((OUT/'book.json').read_text())
BASE,INC = 2000,30
PILOT_SCALES = [800,1200]
WORKERS = 2


def setup():
    global engines
    engines = [Engine(EXE),Engine(CONTROL)]
    assert [e.name for e in engines]==['Rohu G8 Experimental','Rohu G7']


def configure(scale):
    for j,e in enumerate(engines):
        settings = dict(Hash=8,MaxMoveTime=500,Order=6189,VoCStrength=300, Diagnostics=1)
        if j: settings.update(BaseScale=1000)
        else: settings.update(LearnedStop=1,StopScale=scale)
        for name,value in settings.items():
            e.send(f'setoption name {name} value {value}')
        e.reset()


def parity(scale):
    setup()
    configure(scale)
    original = Engine(ROOT/'engines/g7/Rohu-G7.exe')
    try:
        for r in BOOK['pilot'][:40]:
            moves = []
            for e in engines+[original]:
                e.reset()
                e.send('position startpos moves '+r['line'])
                e.send('go nodes 12000')
                moves.append(e.read('bestmove ')[0])
            assert len(set(moves))==1,moves
    finally:
        for e in engines+[original]:
            e.close()


def game(k,line):
    for e in engines: e.reset()
    b = chess.Board()
    for m in line.split(): b.push_uci(m)
    record,moves = [],[]
    left = [BASE*10**6]*2
    while True:
        end = b.outcome(claim_draw=True)
        if end:
            reason,score = end.termination.name,.5 if end.winner is None else int(end.winner)
            break
        if b.ply()>=240:
            reason,score = 'cap',.5
            break
        j = int(not b.turn)
        e = engines[k^j]
        pos = 'position startpos moves '+line+' '+' '.join(moves)
        w,t = [v//10**6 for v in left]
        cmd = f'go wtime {w} btime {t} winc {INC} binc {INC}'
        start = time.perf_counter_ns()
        e.send(pos)
        e.send(cmd)
        reply,info = e.read('bestmove ')
        ns = time.perf_counter_ns()-start
        move = reply.split()[1]
        diag = next((r for r in info if r.startswith('info string g7 ')),None)
        if diag:
            values = list(map(float,diag.split()[3:]))
            nodes = int(next(r for r in info if r.startswith('info string totalnodes ')).split()[-1])
            assert len(values)==19 and nodes>0
            depth=max((int(t.split()[2]) for t in info if t.startswith('info depth ')),default=0)
            values.append(depth)
            if k==j:
                halt=next(t for t in info if t.startswith('info string halt '))
                extra=list(map(float,halt.split()[3:]))
                assert len(extra)==10
                values.extend(extra)
        else:
            assert b.legal_moves.count()==1
            values,nodes = [],0
        record.append([move,left[j],ns,nodes,*values])
        left[j]-=ns
        if left[j]<0:
            reason,score = 'flag',j
            break
        left[j]+=INC*10**6
        b.push_uci(move)
        moves.append(move)
    return dict(score=score,reason=reason,trace=record)


def pair(task):
    stage,i,scale = task
    r = BOOK[stage][i]
    configure(scale)
    games = [None,None]
    start = datetime.now(timezone.utc).isoformat()
    for k in [r['first'],1-r['first']]:
        games[k]=game(k,r['line'])
    return dict(stage=stage,i=i,scale=scale,start=start,games=games,
                points=games[0]['score']+1-games[1]['score'])


def ledger(row):
    # Entries in arm order, independent of starting color and opening parity.
    totals = np.zeros((2,2))
    first = len(BOOK[row['stage']][row['i']]['line'].split())%2
    for k,g in enumerate(row['games']):
        for ply,r in enumerate(g['trace']):
            totals[k^((first+ply)%2)] += [r[2]/1e6,r[3]]
    return totals


def rows(stage):
    p = OUT/(stage+'.jsonl.gz')
    if not p.exists(): return []
    with gzip.open(p,'rt') as f: return [json.loads(s) for s in f]


def run(stage,start,stop,scale):
    old = rows(stage)
    assert [r['i'] for r in old]==list(range(len(old)))
    assert all(r['scale']==scale for r in old[start:stop])
    tasks = [(stage,i,scale) for i in range(max(start,len(old)),stop)]
    if not tasks: return
    with ProcessPoolExecutor(WORKERS,initializer=setup) as pool, (OUT/(stage+'.jsonl.gz')).open('ab') as f:
        for r in pool.map(pair,tasks):
            f.write(gzip.compress((json.dumps(r,separators=(',',':'))+'\n').encode(),compresslevel=4))
            f.flush()


def timing(d):
    a,b = sum(ledger(r)[:,0] for r in d)
    return a/b


def fit(d):
    # Local log-linear interpolation between two bracket arms, then update with validation.
    x = np.array([math.log(r['scale']/1000) for r in d])
    t = np.array([ledger(r)[:,0] for r in d])
    # Model the paired time difference in ms, not the average of within-game ratios.
    slope,offset = np.polyfit(x,t[:,0]-t[:,1],1)
    assert slope>0
    return round(1000*math.exp(np.clip(-offset/slope,math.log(.60),math.log(1.50))))


def pilot():
    parity(1200)
    for j,scale in enumerate(PILOT_SCALES):
        run('pilot',40*j,40*j+40,scale)
    scale = fit(rows('pilot')[:80])
    run('pilot',80,120,scale)
    d = rows('pilot')
    final = fit(d)
    parity(final)
    sd = np.std([r['points']/2 for r in d[80:]],ddof=1)
    report = dict(scales=PILOT_SCALES+[scale],ratios=[timing(d[j:j+40]) for j in range(0,120,40)],
                  final_scale=final,validation_sd=sd,validation_flags=sum(g['reason']=='flag' for r in d[80:] for g in r['games']),
                  approx_pairs_for_10elo=math.ceil((2.802*sd/(1/(1+10**(-10/400))-.5))**2),
                  fixed_node_agreements=40)
    (OUT/'pilot.json').write_text(json.dumps(report,indent=2))
    print(report)


if __name__=='__main__':
    pilot()
