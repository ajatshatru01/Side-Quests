"""Matched-expenditure clock experiments on the frozen Joint DLL."""
import json
import math
import random
import shutil
import time
from concurrent.futures import ProcessPoolExecutor

import chess
import numpy as np

import arena
from allocation_book import OUT

THETA = [json.loads((arena.OUT/'tuned.json').read_text())[key] for key in arena.KNOBS]
BASE, INC, LIMIT = 350,4,12000
CENTER = 48881+4
BOOK = json.loads((OUT/'openings.json').read_text())['test']


def setup():
    global control
    arena.setup()
    control = arena.weights.copy()


def stratum(b,clock):
    n = b.occupied.bit_count()
    return 3*((n>=13)+(n>=24))+(clock>=100)+(clock>=200)


def substitute(h):
    # The DLL has no separate intercept. With cfg.entropy=0, shift only its
    # centering constant to add 405*(h-.55) to 679*(risk-center).
    # No model parameter, predicted risk, or gain coefficient changes.
    control[CENTER] = float(arena.weights[CENTER])-THETA[1]*(h-.55)/THETA[3]


def play(line,arm,color,seed,settings):
    board = chess.Board()
    for token in line.split():
        board.push_uci(token)
    history = line.encode()
    cfg = [arena.config(THETA) for _ in range(2)]
    for dll in arena.dlls:
        dll.reset6()
    if arm=='order':
        for c in cfg:
            c[1],c[3],c[4] = LIMIT,-1,-1
        cfg[1-color][6] = 0
    if arm in ('constant','shuffle'):
        cfg[1-color][9] = 0
    rng = random.Random(seed)
    left = [float(BASE)]*2
    nodes,used = [0,0],[0.,0.]
    trace,moves = [],[]
    stats = np.zeros(16,np.float32)
    while True:
        outcome = board.outcome()
        if outcome:
            reason = outcome.termination.name
            score = .5 if outcome.winner is None else int(outcome.winner)
            break
        if board.is_repetition(3) or board.halfmove_clock>=100 or board.ply()>=240:
            reason = 'cap' if board.ply()>=240 else 'claim'
            score = .5
            break
        side = int(not board.turn)
        c = cfg[side]
        if arm!='order':
            c[4] = max(0,int(left[side]))
            c[3] = max(1,int(c[4]/30+.75*INC))
        group = stratum(board,int(c[4]))
        w = arena.weights
        replacement = None
        if side!=color and arm in ('constant','shuffle'):
            replacement = settings[arm]
            if arm=='shuffle':
                replacement += rng.choice(settings['pool'][group])
            substitute(replacement)
            w = control
        # Same timer boundary as the pilot. Both sides run full graph inference.
        start = time.perf_counter_ns()
        code = arena.dlls[side].run6(None,chess.STARTING_FEN.encode(),history,w.ctypes.data,
                                    c.ctypes.data,stats.ctypes.data)
        elapsed = (time.perf_counter_ns()-start)/1e6
        nodes[side] += int(stats[4])
        used[side] += elapsed
        trace.append([side,group,int(c[4]),int(c[3]),float(stats[2]),float(stats[6]),
                      replacement,elapsed,int(stats[4])])
        if arm!='order':
            left[side] -= elapsed
            if left[side]<0:
                score,reason = side,'flag'
                break
            left[side] += INC
        else:
            assert stats[4]<=LIMIT+128
        move = chess.Move(code%64,code//64%64,code//4096 or None)
        assert code>0 and board.is_legal(move)
        board.push(move)
        moves.append(move.uci())
        history += b' '+moves[-1].encode()
    return dict(score=score,reason=reason,moves=' '.join(moves),ms=used,nodes=nodes,trace=trace)


def collect(i):
    return play(arena.BOOK['tune'][i],'collect',i%2,i,None)


def pool():
    arena.COPY.parent.mkdir(exist_ok=True)
    shutil.copyfile(arena.ROOT/'rohu6.dll',arena.COPY)
    return ProcessPoolExecutor(6,initializer=setup)


if __name__=='__main__':
    with pool() as workers, (OUT/'reference.jsonl').open('x') as stream:
        for i,game in enumerate(workers.map(collect,range(64))):
            print(json.dumps(game),file=stream,flush=True)
    print('64 calibration games complete',flush=True)
