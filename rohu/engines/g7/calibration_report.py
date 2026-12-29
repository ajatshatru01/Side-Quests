"""Audit the direct matches and fit clock-specific performance ratings."""
from collections import Counter
import json
import chess.pgn
import numpy as np
import low_load
from calibrate import CLOCKS, LEVELS, LOG, OUT, manifest, schedule, ref


def replay(line,g,base,inc):
    b = chess.Board()
    for move in line.split():
        b.push_uci(move)
    moves = g['moves'].split()
    flagged = g['reason']=='flag'
    assert len(g['times'])==len(moves)+flagged
    left,spent = [base,base],[0.,0.]
    for ply,ms in enumerate(g['times']):
        assert 0<ms<=30000
        j = int(not b.turn)
        left[j]-=ms
        spent[j]+=ms
        if ply==len(moves):
            assert left[j]<0 and g['score']==j
        else:
            assert left[j]>=0
            left[j]+=inc
            b.push_uci(moves[ply])
    assert spent==g['ms']
    outcome = b.outcome(claim_draw=True)
    if g['reason']=='cap':
        assert not outcome and b.ply()==240 and g['score']==.5
    elif flagged:
        assert outcome is None and b.ply()<240
    else:
        assert outcome and outcome.termination.name==g['reason']
        assert g['score']==(.5 if outcome.winner is None else int(outcome.winner))
    return b


def rating(scores,levels=LEVELS):
    # Invert the mean expected score across a balanced panel of opponent settings.
    lo,hi = np.full_like(scores,500.,dtype=float),np.full_like(scores,4500.,dtype=float)
    for _ in range(30):
        mid = (lo+hi)/2
        expected = sum(1/(1+10**((level-mid)/400)) for level in levels)/len(levels)
        lo,hi = np.where(expected<scores,mid,lo),np.where(expected<scores,hi,mid)
    return (lo+hi)/2


def wdl(scores):
    return [int((scores==s).sum()) for s in (1,.5,0)]


def interval(values):
    return np.quantile(values,[.025,.975]).tolist()


def slope_check(observed):
    # A flatter response to nominal settings can shift the fitted midpoint.
    x = np.column_stack((np.ones(len(LEVELS)),(np.array(LEVELS)-2500)/100))
    coef = np.zeros(2)
    for _ in range(12):
        p = 1/(1+np.exp(-x@coef))
        coef += np.linalg.solve(x.T@(x*(p*(1-p))[:,None]),x.T@(observed-p))
    return dict(midpoint=2500-100*coef[0]/coef[1],scale=-100*np.log(10)/coef[1])


def main():
    assert manifest()==json.loads((OUT/'manifest.json').read_text())
    rows = list(map(json.loads,LOG.open()))
    assert sorted((r['i'],r['elo'],r['c'],r['first']) for r in rows)==sorted(schedule())
    clocks = CLOCKS.copy()
    if low_load.LOG.exists():
        assert low_load.manifest()==json.loads((low_load.OUT/'manifest.json').read_text())
        repeat = list(map(json.loads,low_load.LOG.open()))
        assert sorted((r['i'],r['elo'],r['c'],r['first']) for r in repeat)==sorted(low_load.TASKS)
        rows.extend(dict(r,c=3) for r in repeat)
        clocks.append(CLOCKS[0])
    n = len(clocks)
    results = {}
    scores = np.empty((n,6,40,2))
    ids = np.empty((n,6,40),dtype=int)
    for c,(base,inc) in enumerate(clocks):
        flags = [0,0]
        ms = [0.,0.]
        terms = Counter()
        noflag = []
        with (OUT/f'clock{c}.pgn').open('w') as out:
            for j,elo in enumerate(LEVELS):
                subset = sorted([r for r in rows if r['elo']==elo and r['c']==c],key=lambda r:r['i'])
                assert len(subset)==40
                for t,r in enumerate(subset):
                    ids[c,j,t] = r['i']
                    assert len(r['games'])==2
                    for k,g in enumerate(r['games']):
                        b = replay(ref.BOOK[r['i']],g,base,inc)
                        score = g['score']
                        scores[c,j,t,k] = 1-score if k else score
                        terms[g['reason']]+=1
                        if g['reason']=='flag':
                            flags[k^int(score)]+=1
                        for side,val in enumerate(g['ms']):
                            ms[k^side]+=val
                        game = chess.pgn.Game.from_board(b)
                        names = ['Rohu G7',f'Stockfish 19 ({elo})']
                        game.headers.update(Event='G7 direct calibration',White=names[k],Black=names[1-k],
                            Round=str(1+80*j+2*t+k),Termination=g['reason'],OpeningID=str(r['i']),
                            TimeControl=f'{base/1000}+{inc/1000}',Result={0:'0-1',1:'1-0',.5:'1/2-1/2'}[score])
                        print(game,file=out,end='\n\n')
                    assert scores[c,j,t].sum()==r['points']
                    if all(g['reason']!='flag' for g in r['games']):
                        noflag.append((elo,r['points']/2))
        results[c] = dict(clock_ms=[base,inc],wdl=wdl(scores[c]),flag_losses=flags,
            mean_ms_per_game=[v/480 for v in ms],terminations=dict(terms),
            nonflag_pairs=len(noflag),nonflag_sensitivity=float(rating(np.mean([s for _,s in noflag]),
                [e for e,_ in noflag])),by_level={elo:dict(wdl=wdl(a),score=a.mean())
                for elo,a in zip(LEVELS,scores[c])})
    assert (ids==ids[0]).all()
    # Keep clocks together when resampling a given opening pair.
    rng = np.random.default_rng(1970)
    pair = scores.mean(axis=-1)
    draw = np.zeros((n,50000))
    for j in range(6):
        idx = rng.integers(40,size=(50000,40))
        for c in range(n):
            draw[c]+=pair[c,j][idx].mean(axis=1)/6
    boot = rating(draw)
    # Secondary resampling unit is the entire opening family.
    family = np.array([pair[:,np.array([[ref.BOOK[i].startswith(p+' ') for i in level]
                        for level in ids[0]])].mean(axis=1) for p in ref.SUITE['roots']])
    family_boot = rating(family[rng.integers(20,size=(50000,20))].mean(axis=1))
    for c in range(n):
        results[c].update(score=scores[c].mean(),elo=float(rating(scores[c].mean())),
                          ci=interval(boot[c]),family_ci=interval(family_boot[:,c]),
                          flexible_slope=slope_check(pair[c].mean(axis=1)))
    results['pooled'] = dict(elo=float(rating(scores[:3].mean())),ci=interval(rating(draw[:3].mean(axis=0))),
                             wdl=wdl(scores[:3]),score=scores[:3].mean())
    if n==4:
        results['repeat_minus_fast'] = dict(delta=results[3]['elo']-results[0]['elo'],ci=interval(boot[3]-boot[0]))
    results['long_minus_medium'] = dict(delta=results[2]['elo']-results[1]['elo'],ci=interval(boot[2]-boot[1]))
    results['long_minus_fast'] = dict(delta=results[2]['elo']-results[0]['elo'],ci=interval(boot[2]-boot[0]))
    (OUT/'results.json').write_text(json.dumps(results,indent=2))
    for c in range(n):
        print(c,results[c]['elo'],results[c]['ci'],results[c]['flag_losses'])
    print(results['pooled'],results['long_minus_fast'])


if __name__=='__main__':
    main()
