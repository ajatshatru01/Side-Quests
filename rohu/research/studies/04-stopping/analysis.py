"""Study 04 frozen primary analysis. All time and node ratios are A/B."""
from collections import Counter
import csv
import hashlib
import json
import math
import sys
import chess.pgn
import numpy as np
from run import BASE, INC, OUT, BOOK, ledger, rows

SEED = 440322


def verify_book():
    assert len(BOOK['roots'])==40
    seen = set()
    for stage,count in [('pilot',3),('test',60)]:
        assert Counter(r['family'] for r in BOOK[stage])==Counter({i:count for i in range(40)})
        for r in BOOK[stage]:
            assert abs(r['cp'])<=70 and r['line'].startswith(BOOK['roots'][r['family']]+' ')
            b = chess.Board()
            for m in r['line'].split(): b.push_uci(m)
            key = ' '.join(b.fen().split()[:4])
            assert key not in seen and not b.is_check() and not b.is_game_over(claim_draw=True)
            seen.add(key)
    return seen


def replay(r,k,g):
    start = BOOK[r['stage']][r['i']]
    b = chess.Board()
    for move in start['line'].split(): b.push_uci(move)
    clocks = [BASE*10**6]*2
    flag = False
    for ply,entry in enumerate(g['trace']):
        m,left,elapsed,nodes,*diag = entry
        side = int(not b.turn)
        arm = side^k
        assert b.ply()<240 and left==clocks[side] and elapsed>0
        if diag:
            value,mult,target,*x = diag[:19]
            assert len(diag)==(20 if arm else 30) and diag[19]>=0
            if not arm:
                stop,d,n,deadline,pred,h,dh,js,stable,changes = diag[20:]
                assert stop in (0,1) and 0<=n<=nodes and 0<=h<=1.00001 and -1e-5<=js<=1.00001
                if stop: assert d>=4 and target>=10 and deadline<=target
            assert len(x)==16 and nodes>0 and all(map(math.isfinite,diag))
            assert .55<=mult<=1.75 and 1<=target<=500
            assert x[0]==15000 and abs(x[9])==x[15] and 0<=x[11]<=1.00001
            ms = left//10**6
            base = min(500/1.5,(ms/30+.75*INC))
            expected = min(ms//4,math.floor(base*mult+.5))
            if ms<150: expected=min(expected,ms//45+INC//2)
            # Printed multipliers have ten significant figures.
            if max(1,min(500,expected))!=target:
                assert abs(base*mult-math.floor(base*mult)-.5)<1e-6 and abs(expected-target)==1
        else:
            assert nodes==0 and b.legal_moves.count()==1
        clocks[side]-=elapsed
        if clocks[side]<0:
            assert ply==len(g['trace'])-1 and g['reason']=='flag' and g['score']==side
            assert b.outcome(claim_draw=True) is None
            flag=True
            break
        clocks[side]+=INC*10**6
        b.push_uci(m)
    end=b.outcome(claim_draw=True)
    if not flag:
        if end:
            assert end.termination.name==g['reason']
            assert g['score']==(.5 if end.winner is None else int(end.winner))
        else:
            assert b.ply()==240 and g['reason']=='cap' and g['score']==.5
    return b


def metrics(d):
    # Each input row includes pair score, elapsed A/B, nodes A/B.
    return np.stack((d[...,0],d[...,1]/d[...,2],d[...,3]/d[...,4]),axis=-1)


def bootstrap(data,rng):
    blocks=[]
    for _ in range(250):
        idx=rng.integers(len(data),size=(200,len(data)))
        blocks.append(metrics(data[idx].mean(axis=1)))
    return np.quantile(np.concatenate(blocks),[.025,.975],axis=0).T


def elo(score):
    return 400*math.log10(score/(1-score))


def signflip(pair):
    # In quarter-point units each deviation has absolute value 0, 1 or 2.
    d = np.rint(4*pair-2).astype(int)
    pmf=np.array([1.])
    for v in abs(d):
        if v:
            pmf=.5*(np.pad(pmf,(0,2*v))+np.pad(pmf,(2*v,0)))
    return min(1.,float(pmf[abs(np.arange(len(pmf))-len(pmf)//2)>=abs(d.sum())].sum()))


def main(stage):
    assert stage in ('pilot','test')
    verify_book()
    series=rows(stage)
    assert [r['i'] for r in series]==list(range(len(BOOK[stage])))
    if stage=='test':
        manifest=json.loads((OUT/'freeze.json').read_text())
        assert all(r['scale']==manifest['stop_scale'] for r in series)
    data,groups,outcomes=[],[],[]
    flags,forced=[0,0],[0,0]
    reasons=Counter()
    latency=[[],[]]
    targets=[[],[]]
    multipliers=[[],[]]
    depths=[[],[]]
    dynamic=[]
    with (OUT/(stage+'.pgn')).open('w',encoding='utf8') as pgn, (OUT/(stage+'.csv')).open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['i','family','stop_scale','first_white','A_white','A_black','A_ms','B_ms','A_nodes','B_nodes'])
        for r in series:
            assert len(r['games'])==2 and r['stage']==stage
            start=BOOK[stage][r['i']]
            groups.append(start['family'])
            parity=len(start['line'].split())%2
            for k,g in enumerate(r['games']):
                b=replay(r,k,g)
                reasons[g['reason']]+=1
                if g['reason']=='flag': flags[k^int(g['score'])]+=1
                outcomes.append(1-g['score'] if k else g['score'])
                for ply,entry in enumerate(g['trace']):
                    arm=k^((parity+ply)%2)
                    latency[arm].append(entry[2]/1e6)
                    if len(entry)==4:
                        forced[arm]+=1
                    else:
                        multipliers[arm].append(entry[5])
                        targets[arm].append(entry[6])
                        depths[arm].append(entry[23])
                        if arm==0: dynamic.append(entry[24:])
                game=chess.pgn.Game.from_board(b)
                names=['G8 Experimental','G7 Native']
                game.headers.update(Event='Rohu Study 04 '+stage,Round=str(2*r['i']+1+int(k!=start['first'])),
                    White=names[k],Black=names[1-k],Termination=g['reason'],TimeControl='2+0.03',
                    Result={0:'0-1',1:'1-0',.5:'1/2-1/2'}[g['score']])
                print(game,file=pgn,end='\n\n')
            assert sum(outcomes[-2:])==r['points']
            time,nodes=ledger(r).T
            data.append([r['points']/2,*time,*nodes])
            writer.writerow([r['i'],groups[-1],r['scale'],start['first'],*outcomes[-2:],*time,*map(int,nodes)])
    a=np.array(data)
    family=np.array([a[np.array(groups)==j].mean(axis=0) for j in range(40)])
    rng=np.random.default_rng(SEED)
    ci=bootstrap(a,rng)
    fci=bootstrap(family,rng)
    score,tr,nr=metrics(a.mean(axis=0))
    matched=bool(ci[1,0]>=.99 and ci[1,1]<=1.01)
    report=dict(pairs=len(a),WDL=[outcomes.count(s) for s in (1,.5,0)],
        bins=np.bincount((4*a[:,0]).astype(int),minlength=5).tolist(),
        score=score,score_ci=ci[0].tolist(),elo=elo(score),elo_ci=list(map(elo,ci[0])),
        paired_p=signflip(a[:,0]),pair_sd=a[:,0].std(ddof=1),
        family_elo_ci=list(map(elo,fci[0])),family_intervals=fci.tolist(),
        family_scores=family[:,0].tolist(),flags=flags,forced=forced,terminations=dict(reasons),
        total_seconds=(a[:,1:3].sum(axis=0)/1000).tolist(),time_ratio=tr,time_ci=ci[1].tolist(),
        total_nodes=a[:,3:].sum(axis=0).astype(int).tolist(),node_ratio=nr,node_ci=ci[2].tolist(),
        mean_target=[np.mean(t) for t in targets],mean_mult=[np.mean(t) for t in multipliers],
        replies=[len(t) for t in latency],latency_ms_p50_p90_p95_p99_max=[np.percentile(t,[50,90,95,99,100]).tolist() for t in latency],
        matched=matched,stopping_supported=stage=='test' and matched and bool(ci[0,0]>.5),
        raw_sha256=hashlib.sha256((OUT/(stage+'.jsonl.gz')).read_bytes()).hexdigest())
    events=np.array(dynamic)
    stop=events[:,0]==1
    report.update(mean_depth=[np.mean(ds) for ds in depths],
                  monitored=len(events),stop_breaks=int(stop.sum()),other_exits=int((~stop).sum()),
                  avg_js=events[:,7].mean(),avg_entropy=events[:,5].mean())
    (OUT/(stage+'-results.json')).write_text(json.dumps(report,indent=2))
    print({k:v for k,v in report.items() if k not in ('family_scores','family_intervals')})


if __name__=='__main__':
    main(sys.argv[1])
