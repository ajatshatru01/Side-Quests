"""Choose positions without reading scores, prior timing decisions or teacher labels."""
import gzip
import json
from pathlib import Path
import random
import sys

import chess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT/'experiments/study03'
PREV = OUT.parent/'study02'
sys.path.insert(0,str(HERE.parent/'02-clock'))
from openings import board, exclusions, key

SEED = 330401


def main():
    book = json.loads((PREV/'book.json').read_text())
    seen,meta = exclusions()
    assert meta==book['excluded']
    for start in book['pilot']+book['test']:
        seen.add(key(board(start['line']).fen()))
    rng = random.Random(SEED)
    starts = []
    with gzip.open(PREV/'test.jsonl.gz') as stream:
        for i,line in enumerate(stream):
            row = json.loads(line)
            assert row['i']==i
            origin = book['test'][i]
            pool = {}
            for game in row['games']:
                b = board(origin['line'])
                for j,entry in enumerate(game['trace'][:100]):
                    if j>=6:
                        fen = b.fen()
                        k = key(fen)
                        if k not in seen: pool.setdefault(k,fen)
                    b.push_uci(entry[0])
            candidates = list(pool)
            rng.shuffle(candidates)
            chosen = []
            for k in candidates:
                b = chess.Board(pool[k])
                if b.legal_moves.count()>1 and not b.is_game_over(claim_draw=True):
                    chosen.append(k)
                if len(chosen)==16: break
            if len(chosen)==16:
                seen.update(chosen)
                starts.append(dict(i=i,family=origin['family'],fens=[pool[k] for k in chosen]))
    assert i==2399 and len(starts)>=2200
    with (OUT/'starts.json').open('x') as f:
        json.dump(starts,f,indent=1)
    print(len(starts),len(starts)*16)


if __name__=='__main__':
    main()
