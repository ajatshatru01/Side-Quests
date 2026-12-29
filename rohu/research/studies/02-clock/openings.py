"""One book, balanced blocks and explicit position exclusions."""
import hashlib
import json
from pathlib import Path
import random
import sys
import chess

ROOT = Path(__file__).resolve().parents[3]
EXP = ROOT/'experiments'
OUT = EXP/'study02'
sys.path.insert(0,str(ROOT/'engines/g6'))
from match import BOOK
from uci import Engine

SEED = 207016
ROOTS = json.loads((EXP/'allocation/openings.json').read_text())['roots']+BOOK+[
    'e2e4 d7d6 d2d4 g8f6 b1c3 g7g6','d2d4 d7d5 c2c4 c7c6 b1c3 g8f6',
    'e2e4 e7e5 g1f3 b8c6 b1c3 g8f6','f2f4 d7d5 g1f3 g8f6']
assert len(set(ROOTS))==40


def key(fen):
    # Remove non-capturable en passant targets for stronger transposition filtering.
    parts = fen.split()[:4]
    if parts[3]!='-':
        parts[3]=chess.Board(fen).fen().split()[3]
    return ' '.join(parts)


def board(line):
    b = chess.Board()
    for m in line.split():
        b.push_uci(m)
    return b


def exclusions():
    seen = set()
    files = {}
    def remember(path):
        files[str(path.relative_to(ROOT)).replace(chr(92),'/')]=hashlib.sha256(path.read_bytes()).hexdigest()
        return path
    for p in [ROOT/'data/seed.json',EXP/'validation.json']:
        seen.update(key(r[1]) for r in json.loads(remember(p).read_text()))
    for p in sorted((ROOT/'data').glob('*/labels*.jsonl')):
        with remember(p).open() as stream:
            seen.update(key(json.loads(line)[1]) for line in stream)
    for p in sorted((ROOT/'.rohu-local/Rohu-G5').glob('unc*.jsonl')):
        with remember(p).open() as stream:
            seen.update(key(json.loads(line)[0]) for line in stream)
    for p in [EXP/'g7/labels.jsonl',EXP/'g7/fresh.jsonl']:
        with remember(p).open() as stream:
            seen.update(key(json.loads(line)['fen']) for line in stream)
    old = list(BOOK)
    for name in ['g4','g5']:
        data = remember(ROOT/f'engines/{name}/matches.py').read_text().split('lines="""')[1].split('"""')[0]
        old.extend(s.split(' ',1)[1] for s in data.splitlines())
    for name in ['allocation','g6-joint','g7']:
        for lines in json.loads(remember(EXP/name/'openings.json').read_text()).values():
            old.extend(lines)
    seen.update(key(board(line).fen()) for line in old)
    meta = dict(files=files,old_starts=sorted(set(old)),unique=len(seen),
                keys_sha256=hashlib.sha256('\n'.join(sorted(seen)).encode()).hexdigest())
    return seen,meta


def main():
    rng = random.Random(SEED)
    seen,meta = exclusions()
    engine = Engine('Classic')
    suites = {}
    for name,rounds in [('pilot',3),('test',60)]:
        starts = []
        for j in range(rounds):
            block = []
            for i,line in enumerate(ROOTS):
                for attempt in range(2000):
                    b = board(line)
                    for _ in range(rng.choice((6,8,10))):
                        moves = list(b.legal_moves)
                        if not moves:
                            break
                        def weight(m):
                            if b.is_castling(m): return 12
                            if b.is_capture(m): return 6
                            if b.piece_type_at(m.from_square) in (2,3) and m.from_square//8 in (0,7): return 5
                            if b.piece_type_at(m.from_square)==1 and m.to_square%8 in (2,3,4,5): return 3
                            return .4
                        b.push(rng.choices(moves,weights=list(map(weight,moves)))[0])
                    k = key(b.fen())
                    if k in seen or b.is_check() or b.is_game_over(claim_draw=True): continue
                    engine.reset()
                    _,st = engine.play(b,depth=4)
                    if abs(st[7])>70 or st[5]!=4: continue
                    seen.add(k)
                    block.append(dict(family=i,line=' '.join(m.uci() for m in b.move_stack),
                                      cp=int(st[7]),first=rng.randrange(2)))
                    break
                else:
                    raise RuntimeError(line)
            rng.shuffle(block)
            starts.extend(block)
        suites[name]=starts
        print(name,len(starts),flush=True)
    engine.close()
    with (OUT/'book.json').open('x') as out:
        json.dump(dict(seed=SEED,roots=ROOTS,excluded=meta,**suites),out,indent=1)


if __name__=='__main__':
    main()
