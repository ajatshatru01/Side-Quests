"""Training data for deciding whether to attempt one more iteration."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import gzip
import json
import sys

import chess.engine

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT/'experiments/study04'
G8 = ROOT/'engines/g8'
sys.path.insert(1,str(ROOT/'engines/g7'))
from tournament import Engine

LIMIT=100000
DEST=OUT/'traces.jsonl.gz'


def tasks():
    for r in json.loads((OUT.parent/'study03/starts.json').read_text()):
        for fen in r['fens'][:8]:
            yield (r['family'],r['i'],fen)


def observe(e,fen):
    e.reset()
    e.send('position fen '+fen)
    e.send('go nodes '+str(LIMIT))
    reply,info=e.read('bestmove ')
    steps=[]
    for line in info:
        if line.startswith('info string step '):
            tokens=line.split()
            x=list(map(float,tokens[6:-1]))
            assert len(x)==17 and -1e-5<=x[13]<=1.00001 and -1e-5<=x[15]<=1.00001
            steps.append((tokens[3],x,float(tokens[-1])))
    nodes=int(next(s for s in info if s.startswith('info string totalnodes ')).split()[-1])
    return steps,reply.split()[1],nodes


def batch(items):
    engine=Engine(G8/'trace.exe')
    engine.send('setoption name TraceSteps value 1')
    teacher=chess.engine.SimpleEngine.popen_uci(str(next((ROOT/'build/sf19/stockfish').glob('*.exe'))))
    teacher.configure({'Hash':4,'Threads':1})
    data=[]
    try:
        for family,i,fen in items:
            b=chess.Board(fen)
            steps,final,nodes=observe(engine,fen)
            scores={}
            records=[]
            for j,(a,x,_) in enumerate(steps):
                if x[3]<4 or not 1000<=x[4]<=50000: continue
                if j+1<len(steps):
                    nxt,features,_=steps[j+1]
                    assert features[3]==x[3]+1
                    cost=int(features[4]-x[4])
                else:
                    # The last attempt may hit the node cap or return a forced mate.
                    nxt=final
                    cost=int(nodes-x[4])
                assert cost>=0
                if a!=nxt:
                    for name in (a,nxt):
                        if name not in scores:
                            m=b.parse_uci(name)
                            info=teacher.analyse(b,chess.engine.Limit(nodes=8000),game=object(),root_moves=[m])
                            assert info['pv'][0]==m
                            scores[name]=info['score'].relative.score(mate_score=10000)
                records.append([a,nxt,x,cost,j+1<len(steps)])
            data.append(dict(family=family,i=i,fen=fen,nodes=nodes,steps=records,scores=scores))
    finally:
        engine.close()
        teacher.quit()
    return data


def main():
    queue=list(tasks())
    done=0
    if DEST.exists():
        with gzip.open(DEST) as src:
            for line in src:
                assert json.loads(line)['fen']==queue[done][2]
                done+=1
    print(len(queue),done,flush=True)
    with ProcessPoolExecutor(5) as pool, DEST.open('ab') as f:
        for data in pool.map(batch,[queue[i:i+200] for i in range(done,len(queue),200)]):
            f.write(gzip.compress(''.join(json.dumps(r,separators=(',',':'))+'\n' for r in data).encode(),compresslevel=4))
            f.flush()
            done+=len(data)
            if done%4000==0: print(done,flush=True)
    print(done)


if __name__=='__main__':
    main()
