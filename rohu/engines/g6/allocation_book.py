"""Generate the allocation study book once, excluding every earlier Joint start."""
import json

import arena
from book import generate

OUT = arena.OUT.parent/'allocation'
ROOTS = [
    'e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f3d4',
    'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3',
    'e2e4 e7e5 b1c3 g8f6 f1c4',
    'e2e4 c7c5 g1f3 b8c6 d2d4 c5d4 f3d4 e7e5',
    'e2e4 c7c5 g1f3 d7d6 f1b5 c8d7',
    'e2e4 c7c5 c2c3 d7d5 e4d5 d8d5',
    'e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4',
    'e2e4 e7e6 d2d4 d7d5 b1d2 c7c5',
    'e2e4 g8f6 e4e5 f6d5 d2d4 d7d6',
    'e2e4 g7g6 d2d4 f8g7 b1c3 d7d6',
    'd2d4 g8f6 c2c4 c7c5 d4d5 e7e6 b1c3',
    'd2d4 g8f6 c2c4 e7e6 g1f3 f8b4 c1d2',
    'd2d4 g8f6 c2c4 e7e6 g2g3 d7d5',
    'd2d4 g8f6 c1g5 f6e4 g5f4',
    'd2d4 d7d5 c2c4 d5c4 g1f3 g8f6',
    'd2d4 d7d5 c2c4 e7e6 b1c3 c7c5',
    'c2c4 g7g6 b1c3 f8g7 g2g3',
    'g1f3 g8f6 g2g3 d7d5 f1g2 e7e6',
    'b2b3 e7e5 c1b2 b8c6 e2e3',
    'g2g3 d7d5 f1g2 e7e5 d2d3'
]

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    old = arena.BOOK['tune']+arena.BOOK['test']
    new = generate(7319,[('test',ROOTS,520)],old)
    with (OUT/'openings.json').open('x') as out:
        json.dump(dict(roots=ROOTS,**new),out,indent=2)
