"""Fit signed gain of attempting the next iteration and evaluate predictive information."""
import os
os.environ['OMP_NUM_THREADS']='2'
os.environ['OPENBLAS_NUM_THREADS']='1'
import json
import gzip
import hashlib
import numpy as np
import sklearn
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingClassifier
from traces import OUT, G8, DEST, tasks

SEED=440314


def load():
    a=[]
    boards=0
    with gzip.open(DEST) as f:
        for task,line in zip(tasks(),f,strict=True):
            row=json.loads(line)
            assert task==(row['family'],row['i'],row['fen'])
            for m,nxt,x,cost,complete in row['steps']:
                assert len(x)==17 and x[3]>=4 and cost>=0
                cp=row['scores']
                y=0 if m==nxt else 50*(np.tanh(cp[nxt]/400)-np.tanh(cp[m]/400))
                a.append([row['i'],row['family'],boards,m!=nxt,y,cost,complete,*x])
            boards+=1
    assert boards==19152
    return np.array(a)


def export(model,n,center,spread):
    with (G8/'model.hpp').open('w') as f:
        print('// Generated from Study 04 training families by train.py',file=f)
        print(f'constexpr double center={center}, spread={spread};',file=f)
        print('inline double estimate(const float* x){',file=f)
        print(f'    double y={float(model.init_.constant_[0,0])};',file=f)
        def expr(t,i):
            if t.feature[i]<0:
                return str(float(t.value[i,0,0])*model.learning_rate)
            return f'(x[{t.feature[i]}]<={t.threshold[i]}?{expr(t,t.children_left[i])}:{expr(t,t.children_right[i])})'
        for tree in model.estimators_[:n,0]:
            print('    y += '+expr(tree.tree_,0)+';',file=f)
        print('    return y;\n}',file=f)


def main():
    data=load()
    groups,family,boards,changed,y,cost,complete=data[:,:7].T
    x=data[:,7:].astype(np.float32)
    train,valid,test=family%5>=2,family%5==1,family%5==0
    results={'sklearn':sklearn.__version__,'trace_sha256':hashlib.sha256(DEST.read_bytes()).hexdigest()}
    for split,idx in zip(('train','valid','test'),(train,valid,test)):
        results[split]=dict(rows=int(idx.sum()),boards_with_steps=len(np.unique(boards[idx])),
            openings=len(np.unique(groups[idx])),changed=int(changed[idx].sum()),
            better=int((y[idx]>0).sum()),worse=int((y[idx]<0).sum()),mean_gain=y[idx].mean(),
            last_attempt=int((complete[idx]==0).sum()),mean_next_nodes=cost[idx].mean())
    losses={}
    predictions={}
    for name,end in [('full',17),('stability',13),('static',5)]:
        z=x[:,:end]
        reg=GradientBoostingRegressor(n_estimators=100,max_depth=2,min_samples_leaf=240,
            learning_rate=.05,random_state=SEED).fit(z[train],y[train])
        if name=='full':
            errors={k:np.mean((v-y[valid])**2) for k,v in enumerate(reg.staged_predict(z[valid]),1)
                    if k in (20,40,60,80,100)}
            n=min(errors,key=errors.get)
            results.update(trees=n,validation_mse=errors)
        pred=next(p for k,p in enumerate(reg.staged_predict(z),1) if k==n)
        if name=='full':
            ref=pred[train & (x[:,4]>=5000)]
            export(reg,n,ref.mean(),ref.std())
            results.update(center=ref.mean(),spread=ref.std())
        # The change classifiers are diagnostic only. Never passed to the engine.
        cls=HistGradientBoostingClassifier(max_iter=100,learning_rate=.06,max_leaf_nodes=8,
            min_samples_leaf=120,early_stopping=False,random_state=SEED).fit(z[train],changed[train])
        p=np.clip(cls.predict_proba(z[test])[:,1],1e-6,1-1e-6)
        ll=-np.log2(np.where(changed[test],p,1-p))
        sq=(pred[test]-y[test])**2
        losses[name]=np.column_stack([ll,sq])
        predictions[name]=np.column_stack([pred[test],p])
        order=np.argsort(pred[test],kind='stable')
        q=np.array_split(order,4)
        results[name]=dict(bits=ll.mean(),mse=sq.mean(),
            quartiles=[y[test][ids].mean() for ids in q],costs=[cost[test][ids].mean() for ids in q])
    rng=np.random.default_rng(SEED)
    _,g=np.unique(groups[test],return_inverse=True)
    counts=np.bincount(g)
    for a,b in [('static','full'),('stability','full')]:
        d=losses[a]-losses[b]
        sums=np.column_stack([np.bincount(g,weights=col) for col in d.T])
        draws=[]
        for _ in range(100):
            i=rng.integers(len(counts),size=(200,len(counts)))
            draws.append(sums[i].sum(axis=1)/counts[i].sum(axis=1)[:,None])
        results[a+'_minus_'+b]=dict(bits_mse=d.mean(axis=0).tolist(),
            ci=np.quantile(np.concatenate(draws),[.025,.975],axis=0).T.tolist())
    np.savez_compressed(OUT/'holdout.npz',rows=data[test],**predictions)
    (OUT/'training.json').write_text(json.dumps(results,indent=2,allow_nan=False))
    print(results)


if __name__=='__main__':
    main()
