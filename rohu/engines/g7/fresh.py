"""Offline intervention on unseen boards, blocked by opening. Run after the match."""
import json
import random

import chess
import numpy as np
from label import collect as run_labels, OUT, BASE
from tournament import BOOK, LOG

FRESH = OUT/'fresh.jsonl'


def key(fen):
    return ' '.join(fen.split()[:4])


def select():
    rows = list(map(json.loads,LOG.open()))
    assert len(rows)==1040
    seen = {key(r[1]) for name in ('data/seed.json','experiments/validation.json')
            for r in json.loads((BASE/name).read_text())}
    for f in (BASE/'data').glob('*/labels*.jsonl'):
        with f.open() as stream:
            seen.update(key(json.loads(line)[1]) for line in stream)
    for f in (BASE/'.rohu-local/Rohu-G5').glob('unc*.jsonl'):
        with f.open() as stream:
            seen.update(key(json.loads(line)[0]) for line in stream)
    rng = random.Random(77016)
    for i,line in enumerate(BOOK):
        candidates = []
        for r in sorted((r for r in rows if r['i']==i),key=lambda r:r['opp']):
            for game in r['games']:
                b = chess.Board()
                for move in line.split():
                    b.push_uci(move)
                pool = []
                for ply,move in enumerate(game['moves'].split()):
                    if 6<=ply<86 and b.legal_moves.count()>1 and not b.is_game_over():
                        pool.append((b.fen(),b.fen(en_passant='fen')))
                    b.push_uci(move)
                rng.shuffle(pool)
                candidates.append(pool)
        count = 0
        while count<8 and any(candidates):
            for pool in candidates:
                while pool and count<8:
                    normal,fen = pool.pop()
                    if key(normal) in seen or key(fen) in seen:
                        continue
                    seen.update([key(normal),key(fen)])
                    yield i,fen,5000,'fresh'
                    count+=1
                    break


def collect():
    tasks = list(select())
    print('Unique boards',len(tasks),flush=True)
    done = {json.loads(line)['fen'] for line in FRESH.open()} if FRESH.exists() else set()
    with FRESH.open('a') as out:
        for r in run_labels([t for t in tasks if t[1] not in done],5):
            assert r
            print(json.dumps(r,separators=(',',':')),file=out,flush=True)


def analyze():
    import fit
    rows = list(map(json.loads,FRESH.open()))
    x = np.array([r['x'] for r in rows],np.float32)
    x = np.column_stack((x,abs(x[:,9])))
    y = np.array([50*np.diff(np.tanh(np.array(r['cp'])/400))[0] if r['cp'] else 0 for r in rows])
    nodes = np.array([r['nodes'] for r in rows])
    assert np.all(x[:,0]==5000)
    groups = np.array([r['group'] for r in rows])
    ids = [np.flatnonzero(groups==i) for i in range(520)]
    ids = np.array([ii for ii in ids if len(ii)==8])
    assert len(ids)>490
    rng = np.random.default_rng(700)
    bootstrap = rng.integers(len(ids),size=(10000,len(ids)))
    def stats(a):
        return dict(mean=a.mean(),ci=np.quantile(a[bootstrap].mean(axis=1),[.025,.975]).tolist())
    baseline = y[ids].mean(axis=1)*.5
    report = dict(openings=len(ids),positions=int(ids.size),random=stats(baseline),
                  doubling_mean=y[ids].mean(),changed=sum(bool(rows[i]['cp']) for i in ids.flat))
    pred = {'g6':np.array([r['g6'] for r in rows]),'entropy':x[:,11]}
    for name,cols in [('basic',list(range(5))),('without_H',[i for i in range(16) if i!=11]),
                      ('full',list(range(16)))]:
        _,models,_ = fit.fit(cols)
        pred[name] = sum(w*m.predict(x[:,cols]) for m,w in models)
        if name=='full':
            sample = json.loads((OUT/'parity.json').read_text())
            checks = sum(w*m.predict([r['x'] for r in sample]) for m,w in models)
            np.testing.assert_allclose(checks,[r['voc'] for r in sample],atol=1e-7)
    outcomes = {}
    for name,p in pred.items():
        rank = np.take_along_axis(ids,np.argsort(p[ids],axis=1,kind='stable'),axis=1)
        hi,lo = rank[:,4:],rank[:,:4]
        outcomes[name] = y[hi].mean(axis=1)*.5
        report[name] = dict(gain=stats(outcomes[name]),over_random=stats(outcomes[name]-baseline),
            high=y[hi].mean(),low=y[lo].mean(),actual_nodes=int(nodes[hi,1].sum()+nodes[lo,0].sum()))
    for name in ('g6','entropy','basic','without_H'):
        report['full_minus_'+name] = stats(outcomes['full']-outcomes[name])
    (OUT/'fresh_summary.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    collect()
    analyze()
