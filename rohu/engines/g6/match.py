"""Paired UCI games. Run from engines/g6. Each player runs in its own process."""
import argparse
import time
from pathlib import Path

import chess
import chess.engine
import chess.pgn

BOOK = [
    'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6',
    'd2d4 g8f6 c2c4 g7g6 b1c3 d7d5',
    'e2e4 c7c6 d2d4 d7d5 e4e5 c8f5',
    'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5',
    'e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6',
    'g1f3 d7d5 g2g3 g8f6 f1g2 c7c6',
    'd2d4 f7f5 g2g3 g8f6 f1g2 e7e6',
    'e2e4 e7e6 d2d4 d7d5 e4e5 c7c5 c2c3 b8c6',
    'c2c4 e7e5 b1c3 g8f6 g2g3 d7d5',
    'd2d4 g8f6 c2c4 e7e6 b1c3 f8b4 e2e3',
    'e2e4 c7c5 b1c3 b8c6 g2g3 g7g6',
    'd2d4 d7d5 g1f3 g8f6 c1f4 c7c5 e2e3',
    'e2e4 e7e5 g1f3 g8f6 f3e5 d7d6 e5f3',
    'd2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6',
    'e2e4 d7d5 e4d5 d8d5 b1c3 d5a5',
    'c2c4 g8f6 b1c3 e7e6 g1f3 d7d5',
]
ROOT = Path(__file__).resolve().parent


def launch(mode):
    path = ROOT.parent/'g5/Rohu-G5.exe' if mode=='G5' else ROOT/'Rohu-G6.exe'
    engine = chess.engine.SimpleEngine.popen_uci(str(path))
    if mode == 'NoEntropy':
        engine.configure({'Mode':'Hybrid','Entropy':0})
    elif mode != 'G5':
        engine.configure({'Mode':mode})
    return engine


def game(players, names, line, args):
    b = chess.Board()
    for m in line.split():
        b.push_uci(m)
    clocks = [args.seconds]*2
    token = object()
    result, reason = '1/2-1/2','240 ply cap'
    while True:
        outcome = b.outcome(claim_draw=True)
        if outcome:
            result, reason = outcome.result(),outcome.termination.name
            break
        if b.ply() >= 240:
            break
        i = int(not b.turn)
        if args.nodes:
            limit = chess.engine.Limit(nodes=args.nodes)
        elif args.ms:
            limit = chess.engine.Limit(time=args.ms/1000)
        else:
            limit = chess.engine.Limit(white_clock=clocks[0],black_clock=clocks[1],
                                       white_inc=args.inc,black_inc=args.inc)
        start = time.perf_counter()
        move = players[i].play(b,limit,game=token).move
        clocks[i] -= time.perf_counter()-start
        if not (args.nodes or args.ms) and clocks[i]<0:
            result, reason = ('0-1' if i==0 else '1-0'),'time forfeit'
            break
        clocks[i] += args.inc
        assert move in b.legal_moves, (move,b.fen())
        b.push(move)
    record = chess.pgn.Game.from_board(b)
    record.headers.update(White=names[0],Black=names[1],Result=result,Termination=reason,
                          Event='Rohu G6 pilot',TimeControl='-' if args.nodes or args.ms else f'{args.seconds}+{args.inc}')
    record.headers['Budget'] = f'{args.nodes} nodes' if args.nodes else f'{args.ms} ms' if args.ms else 'clock'
    return record, {'1-0':1,'0-1':0,'1/2-1/2':.5}[result]


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('first')
    p.add_argument('second')
    p.add_argument('file')
    p.add_argument('--pairs',type=int,choices=range(1,len(BOOK)+1),default=len(BOOK))
    p.add_argument('--seconds',type=float,default=2)
    p.add_argument('--inc',type=float,default=.03)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--nodes',type=int)
    group.add_argument('--ms',type=int)
    args = p.parse_args()
    names = [args.first,args.second]
    ab = ('Classic','Hybrid','NoEntropy')
    if args.nodes and ((args.first in ab) != (args.second in ab)):
        p.error('Use clocks to compare alpha-beta and MCTS')
    engines = []
    scores, bins = [], [0]*5
    try:
        for name in names:
            engines.append(launch(name))
        with open(args.file,'x',encoding='utf8') as out:
            for i,line in enumerate(BOOK[:args.pairs]):
                for step in (1,-1):
                    record, score = game(engines[::step],names[::step],line,args)
                    record.headers['Round'] = str(i+1)
                    print(record,file=out,end='\n\n',flush=True)
                    scores.append(score if step==1 else 1-score)
                bins[round(2*sum(scores[-2:]))] += 1
                print(i+1,[scores.count(x) for x in (1,.5,0)],bins,flush=True)
    finally:
        for e in engines:
            e.quit()
