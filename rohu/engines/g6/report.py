"""Replay the paired PGNs and report opening-level uncertainty."""
from collections import Counter
from pathlib import Path

import chess.pgn
import numpy as np
from match import BOOK


def report(path):
    scores = []
    reasons = Counter()
    with path.open(encoding='utf8') as f:
        while game := chess.pgn.read_game(f):
            assert not game.errors
            h = game.headers
            if not scores:
                names = h['White'],h['Black']
            assert (h['White'],h['Black']) == names[::1 if len(scores)%2==0 else -1]
            assert int(h['Round']) == len(scores)//2+1
            b = game.end().board()
            assert [m.uci() for m in b.move_stack][:len(BOOK[len(scores)//2].split())] == BOOK[len(scores)//2].split()
            reasons[h['Termination']] += 1
            if h['Termination']=='240 ply cap':
                assert b.ply() == 240 and h['Result']=='1/2-1/2'
            elif h['Termination']!='time forfeit':
                assert b.result(claim_draw=True) == h['Result']
            s = {'1-0':1, '0-1':0, '1/2-1/2':.5}[h['Result']]
            scores.append(1-s if len(scores)%2 else s)
    pairs = np.array(scores).reshape(-1,2).mean(1)
    bins = np.bincount((4*pairs).astype(int), minlength=5)
    boot = np.random.default_rng(606).choice(pairs,(50000,len(pairs))).mean(1)
    print(path.name, [scores.count(s) for s in (1,.5,0)],bins,
          pairs.mean(), np.quantile(boot,[.025,.975]),dict(reasons))


if __name__ == '__main__':
    for file in sorted((Path(__file__).resolve().parents[2]/'experiments/g6').glob('*.pgn')):
        report(file)
