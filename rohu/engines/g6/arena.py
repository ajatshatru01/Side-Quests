"""Paired fixed-horizon native trials. Each player has a private DLL and hash table."""
import argparse
import ctypes as ct
import hashlib
import json
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess
import numpy as np

from uci import ROOT, lib, model

OUT = ROOT.parents[1]/'experiments/g6-joint'
BOOK = json.loads((OUT/'openings.json').read_text())
KNOBS = ('Order','Entropy','Gain','Risk')
START = np.array([9000,350,150,500],float)
BOUNDS = np.array([[0,-900,-900,-1200],[50000,900,900,1200]])
COPY = ROOT/'cache'/'opponent.dll'
WEIGHTS = ROOT/'joint.f32'


def setup():
    global dlls, weights
    other = ct.CDLL(str(COPY))
    other.run6.argtypes = lib.run6.argtypes
    other.initialize()
    assert lib._handle!=other._handle
    dlls = [lib,other]
    weights = np.fromfile(WEIGHTS,np.float32)
    assert weights.shape==model.shape and np.isfinite(weights).all()


def config(theta):
    order,h,g,r = theta if theta is not None else [0]*4
    return np.array([7 if theta is None else 0,0,96,0,0,-1,order,1650,250,h,g,r,2000,1000],np.int32)


def play(line,players,base,inc):
    b = chess.Board()
    for move in line.split():
        b.push_uci(move)
    history = line.encode()
    cfg = list(map(config,players))
    left = [float(base)]*2
    nodes = [0,0]
    used = [0.,0.]
    stats = np.zeros(16,np.float32)
    for dll in dlls:
        dll.reset6()
    moves = []
    while True:
        result = b.outcome()
        if result:
            reason = result.termination.name
            score = .5 if result.winner is None else int(result.winner)
            break
        if b.is_repetition(3) or b.halfmove_clock>=100 or b.ply()>=240:
            reason = 'cap' if b.ply()>=240 else 'claim'
            score = .5
            break
        side = int(not b.turn)
        c = cfg[side]
        c[4] = max(0,int(left[side]))
        c[3] = max(1,int(c[4]/30+.75*inc))
        start = time.perf_counter_ns()
        code = dlls[side].run6(None,chess.STARTING_FEN.encode(),history,weights.ctypes.data,
                              c.ctypes.data,stats.ctypes.data)
        elapsed = (time.perf_counter_ns()-start)/1e6
        used[side] += elapsed
        nodes[side] += int(stats[4])
        left[side] -= elapsed
        if left[side]<0:
            score,reason = side,'flag'
            break
        left[side] += inc
        m = chess.Move(code%64,code//64%64,code//4096 or None)
        assert code>0 and b.is_legal(m),(b.fen(),code)
        b.push(m)
        moves.append(m.uci())
        history += b' '+moves[-1].encode()
    return dict(score=score,reason=reason,moves=' '.join(moves),ms=used,nodes=nodes)


def pair(job):
    i,line,a,b,base,inc = job
    games = [None,None]
    for color in (i%2,1-i%2):
        games[color] = play(line,[a,b] if color==0 else [b,a],base,inc)
    return dict(i=i,games=games,points=games[0]['score']+1-games[1]['score'])


def tune(pool,folder):
    rng = np.random.default_rng(607)
    theta = START.copy()
    steps = 32
    history = []
    with (folder/'spsa.jsonl').open('x') as out:
        for k in range(steps):
            sign = rng.choice([-1,1],size=4)
            c = np.array([6500,260,250,400])/(1+k)**.101
            plus,minus = [np.clip(theta+d*c*sign,*BOUNDS).round().astype(int).tolist() for d in (1,-1)]
            jobs = [(i,BOOK['tune'][i],plus,minus,180,2) for i in range(4*k,4*k+4)]
            rows = list(pool.map(pair,jobs))
            diff = sum(r['points']-1 for r in rows)
            theta = np.clip(theta+.36/(1+k+steps*.1)**.602*diff*c*sign,*BOUNDS)
            history.append(theta.copy())
            record = dict(k=k,plus=plus,minus=minus,diff=diff,theta=theta.tolist(),pairs=rows)
            print(json.dumps(record),file=out,flush=True)
            print(k+1,diff,theta.round().tolist(),flush=True)
    final = np.mean(history[steps//2:],axis=0).round().astype(int).tolist()
    (folder/'tuned.json').write_text(json.dumps(dict(zip(KNOBS,final)),indent=2))


def test(pool,folder,arm):
    theta = list(json.loads((folder/'tuned.json').read_text()).values())
    other = None if arm=='classic' else [theta[0],0,*theta[2:]]
    path = folder/(arm+'.jsonl')
    done = set()
    if path.exists():
        done = {json.loads(line)['i'] for line in path.read_text().splitlines()}
    jobs = [(i,line,theta,other,350,4) for i,line in enumerate(BOOK['test']) if i not in done]
    with path.open('a') as out:
        for row in pool.map(pair,jobs):
            print(json.dumps(row),file=out,flush=True)
            if row['i']%40==39:
                print(arm,row['i']+1,flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--workers',type=int,default=6)
    p.add_argument('--folder',type=Path,default=OUT)
    args = p.parse_args()
    folder = args.folder
    folder.mkdir(exist_ok=True,parents=True)
    COPY.parent.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'rohu6.dll',COPY)
    files = [WEIGHTS,OUT/'openings.json',ROOT/'rohu6.dll',Path(__file__)]
    digest = {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    manifest = folder/'manifest.json'
    if manifest.exists():
        assert json.loads(manifest.read_text())==digest
    else:
        manifest.write_text(json.dumps(digest,indent=2))
    with ProcessPoolExecutor(args.workers,initializer=setup) as pool:
        if not (folder/'tuned.json').exists():
            tune(pool,folder)
        for arm in ('classic','entropy'):
            test(pool,folder,arm)


if __name__=='__main__':
    main()
