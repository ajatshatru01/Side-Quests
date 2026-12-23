import ctypes,json,random,sys
import numpy as np
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parent
def setup():
    global lib
    lib=ctypes.CDLL(str(ROOT/'inputs.dll'))
    lib.init3()
    lib.inputs.argtypes=[ctypes.c_char_p]+[ctypes.c_void_p]*3
def square(s): return ord(s[0])-97+8*(int(s[1])-1)
def chunk(job):
    i,rows=job
    x=np.empty((len(rows),64,22),np.float32)
    pairs=np.empty((16384,2),np.uint16)
    moves=np.empty((256,5),np.uint8)
    edges=[];actions=[];targets=[]
    for j,(_,fen,best,cp) in enumerate(rows):
        val=lib.inputs(fen.encode(),x[j].ctypes.data,pairs.ctypes.data,moves.ctypes.data)
        n,m=divmod(val,256)
        assert val>0 and m
        target=[square(best),square(best[2:]),'  nbrq'.index(best[4]) if len(best)>4 else 0]
        t=np.flatnonzero((moves[:m,:3]==target).all(1))
        assert len(t)==1
        edges.append(pairs[:n].copy())
        actions.append(moves[:m].copy())
        targets.append((n,m,t[0],np.tanh(cp/360)))
    np.savez(f'cache/{i}.npz',x=x.astype(np.float16),e=np.concatenate(edges),m=np.concatenate(actions),y=np.array(targets,np.float32))
    return i
if __name__=='__main__':
    setup()

    Path('cache').mkdir(exist_ok=True)
    validation=json.loads(Path('../../experiments/validation.json').read_text())
    held={r[0] for r in validation}
    if '--validation' in sys.argv:
        chunk((-1,validation))
        sys.exit(0)
    rows=json.loads(Path('../../data/seed.json').read_text())
    seen={' '.join(r[1].split()[:4]) for r in rows+validation}
    test=[r for r in validation]
    train=[r for r in rows if r[0] not in held]
    for i in range(6):
        with open(f'../../data/base/labels{i}.jsonl') as f:
            for line in f:
                r=json.loads(line)
                key=' '.join(r[1].split()[:4])
                if key not in seen and r[0] not in held:
                    seen.add(key)
                    train.append(r)
    print('unique',len(train),flush=True)
    assert len(train)>=500000 and len(test)==2194
    train=train[:500000]
    random.Random(309).shuffle(train)
    with ProcessPoolExecutor(4,initializer=setup) as executor:
        jobs=[(-1,test)]+[(i,train[i*10000:(i+1)*10000]) for i in range(50)]
        for i in executor.map(chunk,jobs):
            if i%5==0:print(i,flush=True)
