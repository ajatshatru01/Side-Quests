"""Pre-search ranking and single-position gate. Uses archived data and NumPy only."""
from pathlib import Path
import json
import re
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT/'experiments/g7'


def read(folder, name):
    return json.loads((folder/name).read_text(encoding='utf8'))


def main():
    pred = read(HERE,'predictions.json')
    assert pred['binary_sha256']==read(DATA,'manifest.json')['hashes']['Rohu-G7.exe']
    rows = sorted(map(json.loads,(DATA/'fresh.jsonl').read_text().splitlines()),key=lambda r:r['group'])
    assert len(rows)==len(set(r['fen'] for r in rows))==4160
    assert all(r['group']==i//8 and r['x'][0]==5000 for i,r in enumerate(rows))
    assert all(len(r['cp'])==(2 if r['moves'][0]!=r['moves'][1] else 0) for r in rows)
    book = read(DATA,'openings.json')
    families = np.array([[i for i,s in enumerate(book['test']) if s.startswith(root+' ')]
                         for root in book['roots']])
    assert families.shape==(20,26) and len(np.unique(families))==520
    def grid(fn):
        return np.array([fn(r) for r in rows]).reshape(520,8)
    gain = lambda cp: 50*np.tanh(cp/400)
    y = grid(lambda r: gain(r['cp'][1])-gain(r['cp'][0]) if r['cp'] else 0.)
    p = grid(lambda r: pred['predictions'][r['fen']])
    changed = grid(lambda r: bool(r['cp']))
    b = grid(lambda r:r['nodes'][0])
    extra = grid(lambda r:r['nodes'][1])-b
    ranks = dict(G7=p,G6=grid(lambda r:r['g6']),entropy=grid(lambda r:r['x'][11]))
    model = (ROOT/'engines/g7/voc.hpp').read_text()
    threshold = float(re.search(r'mean1=([^,]+)',model)[1])
    # Decide independently before looking at group members or observed outcomes.
    chosen = p>threshold
    rng = np.random.default_rng(70174)
    sample = rng.integers(520,size=(10000,520),dtype=np.int32)
    family_sample = rng.integers(20,size=(10000,20))
    def ci(d,idx=sample):
        return np.quantile(d[idx].mean(axis=1),[.025,.975]).tolist()
    def effect(d):
        fam = d[families].mean(axis=1)
        return dict(mean=d.mean(),opening_ci=ci(d),family_ci=ci(fam,family_sample),
                    families_positive=int((fam>0).sum()))
    def describe(mask):
        return dict(n=int(mask.sum()),predicted=p[mask].mean(),observed=y[mask].mean(),
                    changed=int(changed[mask].sum()),better=int((y[mask]>0).sum()),
                    worse=int((y[mask]<0).sum()))
    def evaluate(mask):
        rate = mask.mean(axis=1,keepdims=True)
        d = ((mask-rate)*y).mean(axis=1)
        return dict(gain=(mask*y).mean(),random=(rate*y).mean(),over_random=effect(d),
                    requested_nodes=int(5000*(mask.size+mask.sum())),
                    actual_nodes=int((b+extra*mask).sum()),random_actual_expected=(b+extra*rate).sum())
    report = dict(threshold=threshold,selected=describe(chosen),skipped=describe(~chosen),
                  gate=evaluate(chosen),budget_curve={})
    # Sensitivity to extreme teacher scores and early terminations.
    center = chosen-chosen.mean(axis=1,keepdims=True)
    report['clipped_gain'] = {str(limit):effect((center*np.clip(y,-limit,limit)).mean(axis=1))
                              for limit in (5,10,25)}
    complete = ((b>=5000)&(b+extra>=10000)).all(axis=1)
    d = (center*y).mean(axis=1)[complete]
    report['complete_searches'] = dict(groups=len(d),mean=d.mean(),
        opening_ci=ci(d,rng.integers(len(d),size=(10000,len(d)))))
    for k in range(1,8):
        outcomes = {}
        for name,score in ranks.items():
            order = np.argsort(score,axis=1,kind='stable')
            mask = np.zeros_like(chosen)
            np.put_along_axis(mask,order[:,-k:],True,axis=1)
            outcomes[name] = (mask*y).mean(axis=1)
        report['budget_curve'][k] = dict(random=k*y.mean()/8,
            gains={name:v.mean() for name,v in outcomes.items()},
            G7_minus_random=effect(outcomes['G7']-k*y.mean(axis=1)/8),
            G7_minus_G6=effect(outcomes['G7']-outcomes['G6']))
    # Reproduce the original primary group comparison before interpreting the extension.
    old = read(DATA,'fresh_summary.json')
    for key,name in [('full','G7'),('g6','G6'),('entropy','entropy')]:
        assert abs(report['budget_curve'][4]['gains'][name]-old[key]['gain']['mean'])<1e-8
    dest = HERE/'results.json'
    dest.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(report['selected'],report['skipped'],report['gate'])
    for k,r in report['budget_curve'].items():
        print(k,*(round(v,4) for v in [r['random'],*r['gains'].values(),
                                       *r['G7_minus_random']['opening_ci']]))


if __name__=='__main__':
    main()
