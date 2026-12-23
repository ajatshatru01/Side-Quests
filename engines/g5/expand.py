"""Label fresh positions from training-only branches, reserving all G2 test groups."""
import chess,chess.engine,json,random,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
N=6
def worker(i):
    rows=json.loads(Path('../../data/seed.json').read_text())
    validation=json.loads(Path('../../experiments/validation.json').read_text())
    held={r[0] for r in validation}
    seen={' '.join(r[1].split()[:4]) for r in rows+validation}
    base=[r for r in rows if r[0] not in held][i::N]
    rng=random.Random(5010+i)
    with open(f'../../data/base/labels{i}.jsonl') as f:
        base.extend(json.loads(line) for line in f)
    path=Path(f'../../data/extra/labels{i}.jsonl')
    path.parent.mkdir(parents=True,exist_ok=True)
    with chess.engine.SimpleEngine.popen_uci(sys.argv[1]) as sf,path.open('w') as f:
        sf.configure({'Threads':1,'Hash':16})
        count=0
        while count<89000:
            group,fen,move,_=rng.choice(base)
            b=chess.Board(fen)
            b.push_uci(move)
            for j in range(rng.choice((0,1,1,2))):
                moves=list(b.legal_moves)
                if moves: b.push(rng.choice(moves))
            if b.is_game_over() or b.is_fifty_moves(): continue
            fen=b.fen()
            key=' '.join(fen.split()[:4])
            if key in seen: continue
            seen.add(key)
            info=sf.analyse(b,chess.engine.Limit(nodes=1200))
            row=[group,fen,info['pv'][0].uci(),info['score'].relative.score(mate_score=10000)]
            f.write(json.dumps(row)+'\n')
            base.append(row)
            count+=1
            if count%5000==0:
                f.flush()
                if i==0: print(count*N,flush=True)

if __name__=='__main__':
    with ProcessPoolExecutor(N) as pool: list(pool.map(worker,range(N)))
