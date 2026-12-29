"""Fit both controls from tuning positions only. Game results never enter the fit."""
import json
import numpy as np
from allocation import OUT, THETA, arena, pool, play


def initial():
    trace = np.array([t for line in (OUT/'reference.jsonl').read_text().splitlines()
                      for t in json.loads(line)['trace']],float)
    side,group,left,base,h,mult,_,ms,nodes = trace.T
    groups = [h[group==i].tolist() for i in range(9)]
    counts = list(map(len,groups))
    for i,g in enumerate(groups):
        if not g:
            nearest = min((j for j in range(9) if i//3==j//3 and counts[j]),key=lambda j:abs(i-j))
            groups[i] = groups[nearest]
    rng = np.random.default_rng(729)
    fake = np.zeros((16,len(h)))
    for i,g in enumerate(groups):
        fake[:,group==i] = rng.choice(g,(16,counts[i]))
    def budget(x):
        return np.maximum(1,np.minimum(left//4,np.floor(base*np.clip(x,.35,2.75)))).mean()
    def fit(draw):
        lo,hi = -.5,1.5
        for _ in range(26):
            mid = (lo+hi)/2
            if budget(mult*np.exp(.002*THETA[1]*(draw+mid-h))) < budget(mult):
                lo = mid
            else:
                hi = mid
        return (lo+hi)/2
    return dict(constant=fit(0),shuffle=fit(fake),counts=counts,pool=groups)


def calibrate(job):
    i,arm,params = job
    offset = .075 if (i%2) else -.075
    params[arm] += offset
    games = [play(arena.BOOK['tune'][i],arm,j,112358+2*i+j,params) for j in (0,1)]
    true = sum(g['ms'][j] for j,g in enumerate(games))
    ctrl = sum(g['ms'][1-j] for j,g in enumerate(games))
    return dict(i=i,arm=arm,offset=offset,actual=true,control=ctrl)


if __name__=='__main__':
    settings = initial()
    print('initial',settings['constant'],settings['shuffle'],flush=True)
    jobs = [(i,arm,settings) for i in range(64,128) for arm in ('constant','shuffle')]
    with pool() as workers:
        rows = list(workers.map(calibrate,jobs))
    details = {}
    for arm in ('constant','shuffle'):
        ratios = []
        for sign in (-1,1):
            sample = [r for r in rows if r['arm']==arm and r['offset']*sign>0]
            ratios.append(sum(r['control'] for r in sample)/sum(r['actual'] for r in sample))
        lo,hi = ratios
        change = .15*((1-lo)/(hi-lo)-.5) if hi-lo>.01 else 0
        details[arm] = dict(initial=settings[arm],ratios=ratios)
        settings[arm] += float(np.clip(change,-.075,.075))
        print(arm,ratios,settings[arm],flush=True)
    (OUT/'fit.json').write_text(json.dumps(dict(details=details,calibration=rows),indent=2))
    (OUT/'controls.json').write_text(json.dumps(settings))
