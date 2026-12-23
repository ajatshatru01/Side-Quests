import ctypes,random,chess,json,sys
from pathlib import Path
lib=ctypes.CDLL(str(Path(sys.argv[1] if len(sys.argv)>1 else 'rohu5.dll').resolve()))
lib.init3()
rng=random.Random(509)
rows=json.loads(Path('../../experiments/validation.json').read_text())
n=0
for fen in [chess.STARTING_FEN,'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1','4k3/P7/8/3pP3/8/8/8/4K3 w - d6 0 1']+[r[1] for r in rng.sample(rows,2000)]:
    b=chess.Board(fen)
    for m in b.legal_moves:
        assert lib.verify_delta(fen.encode(),m.uci().encode())==1,(fen,m)
        n+=1
print(n,'moves match complete reconstruction',flush=True)
for fen,m,v in [
    ('4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1','e4d5',900),
    ('4k3/8/2p5/3p4/4Q3/8/8/4K3 w - - 0 1','e4d5',-800),
    ('2k5/8/2p5/3p4/4Q3/8/8/2R1K3 w - - 0 1','e4d5',100),
    ('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1','e5d6',100),
    ('1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1','a7b8q',1300)]:
    assert lib.exchange(fen.encode(),m.encode())==v,(fen,m)
print('SEE checks passed')
