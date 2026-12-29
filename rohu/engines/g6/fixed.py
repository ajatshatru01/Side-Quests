"""Separate equal-node comparison of the tuned root ordering against 0.8."""
import json
import shutil
from concurrent.futures import ProcessPoolExecutor

import chess
import numpy as np

import arena

BUDGET = 6000


def game(line,color,theta):
    b = chess.Board()
    for m in line.split():
        b.push_uci(m)
    cfg = [arena.config(theta if i==color else None) for i in (0,1)]
    for c,dll in zip(cfg,arena.dlls):
        c[1] = BUDGET
        c[3:5] = -1
        dll.reset6()
    moves = []
    nodes = [0,0]
    overshoot = [0,0]
    history = line.encode()
    stats = np.zeros(16,np.float32)
    while True:
        outcome = b.outcome()
        if outcome:
            score = .5 if outcome.winner is None else int(outcome.winner)
            reason = outcome.termination.name
            break
        if b.is_repetition(3) or b.halfmove_clock>=100 or b.ply()>=240:
            score,reason = .5,('cap' if b.ply()>=240 else 'claim')
            break
        i = int(not b.turn)
        code = arena.dlls[i].run6(None,chess.STARTING_FEN.encode(),history,arena.weights.ctypes.data,
                                  cfg[i].ctypes.data,stats.ctypes.data)
        # A pending PVS re-search may increment the counter before checking stop.
        assert 0<=stats[4]<=BUDGET+128,stats
        overshoot[i] = max(overshoot[i],int(stats[4])-BUDGET)
        nodes[i] += int(stats[4])
        move = chess.Move(code%64,code//64%64,code//4096 or None)
        assert code>0 and b.is_legal(move)
        b.push(move)
        moves.append(move.uci())
        history += b' '+moves[-1].encode()
    return dict(score=score,reason=reason,moves=' '.join(moves),nodes=nodes,overshoot=overshoot)


def pair(i):
    line = arena.BOOK['test'][i]
    theta = list(json.loads((arena.OUT/'tuned.json').read_text()).values())
    games = [game(line,color,theta) for color in (0,1)]
    return dict(i=i,games=games,points=1+games[0]['score']-games[1]['score'])


if __name__=='__main__':
    arena.COPY.parent.mkdir(exist_ok=True)
    shutil.copyfile(arena.ROOT/'rohu6.dll',arena.COPY)
    path = arena.OUT/'fixed.jsonl'
    done = set()
    if path.exists():
        done = {json.loads(s)['i'] for s in path.read_text().splitlines()}
    with ProcessPoolExecutor(6,initializer=arena.setup) as pool, path.open('a') as out:
        for result in pool.map(pair,[i for i in range(520) if i not in done]):
            print(json.dumps(result),file=out,flush=True)
            if result['i']%50==49:
                print(result['i']+1,flush=True)
