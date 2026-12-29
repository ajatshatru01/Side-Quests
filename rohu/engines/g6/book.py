"""Freeze disjoint opening suites before tuning. Filter with the classical search."""
import json
import random
from pathlib import Path

import chess
from match import BOOK
from uci import Engine, ROOT

OUT = ROOT.parents[1]/'experiments/g6-joint'
TUNE = [
    'e2e4 e7e5 f1c4 f8c5', 'd2d4 d7d5 c2c4 c7c6',
    'g1f3 g8f6 c2c4 c7c5', 'e2e4 c7c5 g1f3 e7e6',
    'd2d4 d7d6 g1f3 g8f6', 'e2e4 e7e6 d2d4 d7d5 b1c3 f8b4',
    'c2c4 c7c5 b1c3 b8c6', 'd2d4 g8f6 g1f3 e7e6 e2e3 b7b6'
]


def key(fen):
    return ' '.join(fen.split()[:4])


def generate(seed, suites, exclude=()):
    rng = random.Random(seed)
    root = ROOT.parents[1]
    seen = {key(r[1]) for f in ('data/seed.json','experiments/validation.json')
            for r in json.loads((root/f).read_text())}
    for line in exclude:
        b = chess.Board()
        for move in line.split():
            b.push_uci(move)
        seen.update([key(b.fen()),key(b.fen(en_passant='fen'))])
    for path in (root/'data').glob('*/labels*.jsonl'):
        with path.open() as stream:
            seen.update(key(json.loads(line)[1]) for line in stream)
    engine = Engine('Classic')
    book = {}
    for name,lines,count in suites:
        book[name] = []
        for i in range(count):
            for _ in range(500):
                b = chess.Board()
                for move in lines[i%len(lines)].split():
                    b.push_uci(move)
                for _ in range(rng.choice((4,6,8))):
                    moves = list(b.legal_moves)
                    if not moves:
                        break
                    def weight(m):
                        pt = b.piece_type_at(m.from_square)
                        if b.is_castling(m):
                            return 12
                        if b.is_capture(m):
                            return 6
                        if pt in (chess.BISHOP,chess.KNIGHT) and chess.square_rank(m.from_square) in (0,7):
                            return 5
                        if pt==chess.PAWN and chess.square_file(m.to_square) in (2,3,4,5):
                            return 3
                        return .4
                    b.push(rng.choices(moves,weights=list(map(weight,moves)))[0])
                k = key(b.fen(en_passant='fen'))
                if k in seen or key(b.fen()) in seen or b.is_check() or b.is_game_over():
                    continue
                _,s = engine.play(b,depth=4)
                if abs(s[7])>70 or s[5]!=4:
                    continue
                seen.update([k,key(b.fen())])
                book[name].append(' '.join(m.uci() for m in b.move_stack))
                break
            else:
                raise RuntimeError((name,i))
        rng.shuffle(book[name])
        print(name,len(book[name]),flush=True)
    engine.close()
    return book


def main():
    book = generate(9641,[('tune',TUNE,128),('test',BOOK,520)])
    (OUT/'openings.json').write_text(json.dumps(book,indent=2))


if __name__=='__main__':
    main()
