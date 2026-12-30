"""Locked policy evaluation. Works from archived outcomes without Stockfish or sklearn."""
import gzip
import json
from pathlib import Path
import csv

import numpy as np
from models import OUT, features, gain, predict, arrays

PRIMARY = [('BCN','B'),('BCNH','BCN')]
SECONDARY = [('BC','B'),('BN','B'),('BCNH','B'),('BH','B'),('G7','basic'),('BCNH','G7')]


def read(file):
    return json.loads((OUT/file).read_text())


def load_data():
    with gzip.open(OUT/'outcomes.jsonl.gz','rt') as stream:
        rows = list(map(json.loads,stream))
    starts = read('starts.json')
    assert len(starts)>=2200 and len(rows)==16*len(starts)
    assert [(r['group'],r['fen']) for r in rows]==[(s['i'],f) for s in starts for f in s['fens']]
    assert len(set(tuple(r['fen'].split()[:4]) for r in rows))==len(rows)
    assert all(len(r['cp'])==2*(r['moves'][0]!=r['moves'][1]) and r['x'][0]==5000 for r in rows)
    return rows,starts


def main():
    rows,starts = load_data()
    x = np.asarray([features(r) for r in rows],np.float32)
    y = np.array([gain(r) for r in rows]).reshape(-1,16)
    family = np.array([s['family'] for s in starts])
    assert set(family)==set(range(40))
    nodes = np.array([r['nodes'] for r in rows]).reshape(-1,16,2)
    w = read('models.json')
    scores = {k:predict(arrays(model),x) for k,model in w.items()}
    scores.update(entropy=x[:,11],G6=np.array([r['g6'] for r in rows]))
    report = dict(n=len(rows),groups=len(starts),family_sizes=np.bincount(family).tolist(),
        changed=sum(bool(r['cp']) for r in rows),better=int((y>0).sum()),worse=int((y<0).sum()),
        requested_nodes=120000*len(starts),random_nodes=float(nodes.sum()/2),random_gain=y.mean()/2,
        arms={},primary={},secondary={})
    masks,values,clipped={},{},{}
    for name,s in scores.items():
        p=s.reshape(-1,16)
        order=np.argsort(p,axis=1,kind='stable')
        choice=np.zeros_like(y,dtype=bool)
        np.put_along_axis(choice,order[:,8:],True,axis=1)
        assert np.all(choice.sum(axis=1)==8)
        masks[name]=choice
        values[name]=(choice*y).mean(axis=1)
        clipped[name]=(choice*y.clip(-10,10)).mean(axis=1)
        ranked=np.take_along_axis(p,order,axis=1)
        report['arms'][name]=dict(gain=values[name].mean(),high=y[choice].mean(),low=y[~choice].mean(),
            mse=np.mean((p-y)**2) if name in w else None,
            ties=int((ranked[:,7]==ranked[:,8]).sum()),
            actual_nodes=int(np.where(choice,nodes[:,:,1],nodes[:,:,0]).sum()))
    with (OUT/'paired.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['opening','family','random',*values])
        for i,start in enumerate(starts):
            writer.writerow([start['i'],start['family'],y[i].mean()/2,*[v[i] for v in values.values()]])
    diffs=np.column_stack([values[a]-values[b] for a,b in PRIMARY])
    rng=np.random.default_rng(330402)
    sizes=np.bincount(family)
    fsum=np.array([diffs[family==j].sum(axis=0) for j in range(40)])
    def bootstrap(sums,counts):
        blocks=[]
        for _ in range(200):
            idx=rng.integers(len(sums),size=(250,len(sums)))
            blocks.append(sums[idx].sum(axis=1)/counts[idx].sum(axis=1)[:,None])
        return np.quantile(np.concatenate(blocks),[.0125,.9875],axis=0).T
    bounds=bootstrap(diffs,np.ones(len(starts)))
    alt=bootstrap(fsum,sizes)
    for i,(a,b) in enumerate(PRIMARY+SECONDARY):
        res=dict(gain=(values[a]-values[b]).mean(),clipped=(clipped[a]-clipped[b]).mean(),
                 swaps=int((masks[a]!=masks[b]).sum()//2),
                 node_ratio=report['arms'][a]['actual_nodes']/report['arms'][b]['actual_nodes'])
        if i<2:
            res.update(ci=bounds[i].tolist(),family_ci=alt[i].tolist(),
                       positive_families=int((fsum[:,i]>0).sum()),supported=bool(bounds[i,0]>0))
        report['primary' if i<2 else 'secondary'][a+'-'+b]=res
    (OUT/'results.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print(report['primary'])


if __name__=='__main__':
    main()
