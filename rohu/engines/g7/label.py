"""Paired search choices, scored independently at equal teacher effort."""
import ctypes as ct
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess.engine
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
OUT = BASE/'experiments/g7'
DATA = OUT/'labels.jsonl'
sys.path.insert(0,str(HERE.parent/'g6'))


def setup():
    global teacher, engine, graph
    from uci import Engine
    engine = Engine(joint=True)
    graph = ct.CDLL(str(HERE.parent/'g4/inputs.dll'))
    graph.init3()
    graph.inputs.argtypes = [ct.c_char_p]+[ct.c_void_p]*3
    teacher = chess.engine.SimpleEngine.popen_uci(str(next((BASE/'build/sf19/stockfish').glob('*.exe'))))
    teacher.configure({'Hash': 4,'Threads': 1})


def batch(items):
    setup()
    try:
        return [label(item) for item in items]
    finally:
        teacher.quit()
        engine.close()


def collect(items,workers):
    # Close the UCI event loop inside the task, before Python joins worker threads.
    with ProcessPoolExecutor(workers) as pool:
        for rows in pool.map(batch,[items[i:i+400] for i in range(0,len(items),400)]):
            yield from rows


def label(task):
    group,fen,budget,split = task
    board = chess.Board(fen)
    x = np.empty((64,22),np.float32)
    pairs = np.empty((16384,2),np.uint16)
    moves = np.empty((256,5),np.uint8)
    n,m = divmod(graph.inputs(fen.encode(),x.ctypes.data,pairs.ctypes.data,moves.ctypes.data),256)
    assert n>=0
    if m<=1 or board.is_game_over() or not board.is_valid():
        return None
    engine.reset()
    first,s = engine.play(board,nodes=budget)
    engine.reset()
    second,t = engine.play(board,nodes=budget*2)
    assert first in board.legal_moves and second in board.legal_moves
    features = [budget,m,chess.popcount(board.occupied),int(board.is_check()),int(moves[:m,3].sum()),
                *np.bincount(pairs[:n,0]//4096,minlength=4).tolist(),
                *s[[0,1,2,3,10,14]].tolist()]
    scores = []
    if first!=second:
        for move in [first,second]:
            info = teacher.analyse(board,chess.engine.Limit(nodes=8000),game=object(),root_moves=[move])
            assert info['pv'][0]==move
            scores.append(info['score'].relative.score(mate_score=10000))
    return dict(group=group,fen=fen,split=split,x=features,moves=[first.uci(),second.uci()],
                cp=scores,nodes=[int(s[4]),int(t[4])],g6=float(s[6]))


def tasks():
    rng = random.Random(70031)
    rows = json.loads((BASE/'data/seed.json').read_text())
    rng.shuffle(rows)
    counts = dict(train=16000,valid=4000,test=4000)
    seen = set()
    for group,fen,*_ in rows:
        split = ('valid' if group in ('Dutch','Petroff','QGA','Reti') else
                 'test' if group in ('Dragon','Nimzo-Indian','French','Bird') else 'train')
        key = tuple(fen.split()[:4])
        if counts[split] and key not in seen:
            seen.add(key)
            counts[split]-=1
            yield group,fen,rng.choice([1500,5000,15000]),split
    assert not any(counts.values())


if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    done = {json.loads(line)['fen'] for line in DATA.open()} if DATA.exists() else set()
    with DATA.open('a') as f:
        for i,row in enumerate(collect([t for t in tasks() if t[1] not in done],6)):
            if row:
                print(json.dumps(row,separators=(',',':')),file=f)
            if i%100==0:
                f.flush()
