"""Fit only the G7 training split. Export plain tree arrays for inference without sklearn."""
import json
from pathlib import Path

import chess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT/'experiments/study03'
TRAIN = OUT.parent/'g7/labels.jsonl'
base = list(range(5))
B = base+list(range(16,28))
C = [5,6,7,8]
N = [9,10,12,13,14,15]
H = [11]
SETS = {'B':B,'BC':B+C,'BN':B+N,'BH':B+H,'BCN':B+C+N,'BCNH':B+C+N+H,
        'basic':base,'G7':list(range(16))}


def features(row):
    b = chess.Board(row['fen'])
    counts = [len(b.pieces(t,side)) for side in [b.turn,not b.turn] for t in range(1,6)]
    delta = sum((counts[i]-counts[5+i])*v for i,v in enumerate([1,3,3,5,9]))
    x = row['x']
    return [*x,abs(x[9]),*counts,abs(delta),delta]


def gain(row):
    cp = row['cp']
    return 50*(np.tanh(cp[1]/400)-np.tanh(cp[0]/400)) if cp else 0.


def predict(trees,x):
    y = np.full(len(x),trees[0],dtype=float)
    for tree in trees[1:]:
        idx = np.zeros(len(x),int)
        for _ in range(2):
            # Leaves route to themselves.
            col,cut,left,right,_ = tree[idx].T
            idx = np.where(x[np.arange(len(x)),col.astype(int)]<=cut,left,right).astype(int)
        y += tree[idx,4]
    return y


def arrays(model):
    return [model[0]]+[np.asarray(t) for t in model[1:]]


def fit():
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.model_selection import GroupKFold
    rows = [r for r in map(json.loads,TRAIN.open()) if r['split']=='train']
    assert len(rows)==15905
    x = np.asarray([features(r) for r in rows],np.float32)
    y = np.asarray([gain(r) for r in rows])
    groups = np.array([r['group'] for r in rows])
    splits = list(GroupKFold(4).split(x,y,groups))
    folds = [sorted(set(groups[t])) for _,t in splits]
    report = {'folds':folds,'n':len(x),'mse':{}}
    weights = {}
    def train(z,target):
        return GradientBoostingRegressor(n_estimators=60,max_depth=2,learning_rate=.045,
            min_samples_leaf=240,random_state=71).fit(z,target)
    for name,cols in SETS.items():
        z=x[:,cols]
        oof=np.empty_like(y)
        for i,t in splits:
            assert set(groups[i]).isdisjoint(groups[t])
            oof[t]=train(z[i],y[i]).predict(z[t])
        report['mse'][name]=np.mean((oof-y)**2)
        m=train(z,y)
        pack=[float(m.init_.constant_[0,0])]
        for estimator in m.estimators_[:,0]:
            t=estimator.tree_
            pack.append([[cols[t.feature[i]],float(t.threshold[i]),int(t.children_left[i]),
                          int(t.children_right[i]),0] if t.feature[i]>=0 else
                         [0,0,i,i,float(.045*t.value[i,0,0])] for i in range(t.node_count)])
        np.testing.assert_allclose(predict(arrays(pack),x),m.predict(z),atol=1e-10)
        weights[name]=pack
    for file,result in [('models.json',weights),('validation.json',report)]:
        (OUT/file).write_text(json.dumps(result,indent=1))
    print(report)


if __name__=='__main__':
    fit()
