"""Independent low- and high-budget teacher estimates, reset between analyses."""
import sys,random,json,chess,chess.engine
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
def worker(i):
    rows=json.loads(Path('../../data/seed.json').read_text())
    validation=json.loads(Path('../../experiments/validation.json').read_text())
    held={r[0] for r in validation}
    base=[row[1] for row in rows if row[0] not in held]
    random.Random(527).shuffle(base)
    test=[row[1] for row in validation]
    with chess.engine.SimpleEngine.popen_uci(sys.argv[1]) as sf, open(f'unc{i}.jsonl','w') as f:
        sf.configure({'Threads':1,'Hash':8})
        for j,fen in enumerate((base[:16000]+test)[i::3]):
            b=chess.Board(fen)
            cp=[sf.analyse(b,chess.engine.Limit(nodes=n),game=object())['score'].relative.score(mate_score=10000) for n in (160,4000)]
            f.write(json.dumps([fen,*cp,3*j+i>=16000])+'\n')
            if j%1000==0 and i==0: print(j*3,flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool: list(pool.map(worker,range(3)))
