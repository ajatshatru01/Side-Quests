"""Independent move replay, integrity checks and paired estimates for Joint."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import chess
import chess.pgn
import numpy as np

from match import BOOK as ROOTS

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/'experiments/g6-joint'
OPENINGS = json.loads((OUT/'openings.json').read_text())


def lines(name):
    return [json.loads(row) for row in (OUT/(name+'.jsonl')).read_text().splitlines()]


def replay(opening,game,base,inc):
    b = chess.Board()
    for move in opening.split():
        b.push_uci(move)
    counts = [0,0]
    for move in game['moves'].split():
        counts[int(not b.turn)] += 1
        b.push_uci(move)
    reason = game['reason']
    score = game['score']
    if reason=='flag':
        assert score==int(not b.turn)
        assert game['ms'][score]>base+counts[score]*inc
    else:
        if base:
            assert all(game['ms'][j]<=base+max(0,counts[j]-1)*inc+1e-4 for j in (0,1))
        else:
            assert all(game['nodes'][j]<=counts[j]*(6000+game['overshoot'][j]) for j in (0,1))
        if reason=='cap':
            assert b.ply()==240 and score==.5
        elif reason=='claim':
            assert (b.is_repetition(3) or b.halfmove_clock>=100) and score==.5
        else:
            result = b.outcome()
            assert result and result.termination.name==reason
            assert score==(.5 if result.winner is None else int(result.winner))
    return b


def elo(score):
    return 400*math.log10(score/(1-score))


def estimates(rows,openings=OPENINGS['test'],roots=ROOTS):
    # Resample complete opening pairs. Secondary bootstrap groups by book prefix.
    scores = np.array([g['score'] if j==0 else 1-g['score']
                       for row in rows for j,g in enumerate(row['games'])])
    pairs = scores.reshape(-1,2).mean(1)
    assert np.array_equal(pairs,[r['points']/2 for r in rows])
    counts = np.bincount((4*pairs).astype(int),minlength=5)
    rng = np.random.default_rng(608)
    draws = rng.multinomial(len(rows),counts/len(rows),100000)
    boot = (draws@np.arange(5))/(4*len(rows))
    lo,hi = np.quantile(boot,[.025,.975])
    groups = [[v for r,v in zip(rows,pairs) if openings[r['i']].startswith(prefix+' ')]
              for prefix in roots]
    assert sum(map(len,groups))==len(rows)
    idx = rng.integers(len(groups),size=(50000,len(groups)))
    totals = np.array(list(map(sum,groups)))[idx].sum(1)
    sizes = np.array(list(map(len,groups)))[idx].sum(1)
    family = np.quantile(totals/sizes,[.025,.975])
    # Exact conditional randomization test for color-reversed pairs under label symmetry.
    pmf = np.array([1.])
    for gap in abs((4*pairs-2).astype(int)):
        if gap:
            pmf = .5*(np.pad(pmf,(0,2*gap))+np.pad(pmf,(2*gap,0)))
    threshold = abs(int(sum(4*pairs-2)))
    p = pmf[abs(np.arange(len(pmf))-len(pmf)//2)>=threshold].sum()
    return dict(games=len(scores),WDL=[int((scores==s).sum()) for s in (1,.5,0)],
                bins=counts.tolist(),score=pairs.mean(),elo=elo(pairs.mean()),
                score_ci=[lo,hi],elo_ci=[elo(lo),elo(hi)],
                family_elo_ci=list(map(elo,family)),paired_p=p,
                terminations=dict(Counter(g['reason'] for r in rows for g in r['games'])))


def audit():
    manifest = json.loads((OUT/'manifest.json').read_text())
    for file in [HERE/'joint.f32',OUT/'openings.json']:
        assert hashlib.sha256(file.read_bytes()).hexdigest()==manifest[file.name]
    seen = set()
    for lineset in OPENINGS.values():
        for line in lineset:
            b = chess.Board()
            for m in line.split():
                b.push_uci(m)
            position = b.epd()
            assert position not in seen
            seen.add(position)
    log = lines('spsa')
    assert [r['k'] for r in log]==list(range(32))
    assert [r['i'] for step in log for r in step['pairs']]==list(range(128))
    for step in log:
        for r in step['pairs']:
            for game in r['games']:
                replay(OPENINGS['tune'][r['i']],game,180,2)
            assert r['points']==1+r['games'][0]['score']-r['games'][1]['score']
        assert step['diff']==sum(r['points']-1 for r in step['pairs'])
    theta = np.mean([r['theta'] for r in log[16:]],axis=0).round().tolist()
    assert theta==list(json.loads((OUT/'tuned.json').read_text()).values())
    print('256 tuning games verified',flush=True)


def export(arm):
    rows = lines(arm)
    assert [r['i'] for r in rows]==list(range(520))
    results = estimates(rows)
    for field in ('nodes','ms'):
        if field in rows[0]['games'][0]:
            results[field] = [sum(game[field][j^color] for row in rows
                                   for j,game in enumerate(row['games'])) for color in (0,1)]
    if arm=='fixed':
        results['max_extra_nodes'] = max(max(g['overshoot']) for row in rows for g in row['games'])
    names = ['G6 Joint','G6 Joint without entropy' if arm=='entropy' else 'Rohu 0.8 core']
    with (OUT/(arm+'.pgn')).open('w',encoding='utf8') as stream:
        for row in rows:
            for j,game in enumerate(row['games']):
                b = replay(OPENINGS['test'][row['i']],game,0 if arm=='fixed' else 350,4)
                rec = chess.pgn.Game.from_board(b)
                rec.headers.update(Event='Rohu Joint '+arm,Round=str(row['i']+1),
                                   White=names[j],Black=names[1-j],TimeControl='-' if arm=='fixed' else '0.35+0.004',
                                   Result={1:'1-0',0:'0-1',.5:'1/2-1/2'}[game['score']],
                                   Termination=game['reason'])
                if arm=='fixed':
                    rec.headers['Budget']='6000 nodes'
                print(rec,file=stream,end='\n\n')
    print(arm,results,flush=True)
    return results


def audit_uci(stem,count):
    rows = []
    name = 'Rohu G6 Joint Native' if stem=='native' else 'Rohu G6 Joint'
    with (OUT/(stem+'.pgn')).open(encoding='utf8') as stream:
        while rec := chess.pgn.read_game(stream):
            assert not rec.errors
            h = rec.headers
            i = int(h['Round'])-1
            b = rec.end().board()
            line = OPENINGS['test'][i].split()
            assert [m.uci() for m in b.move_stack[:len(line)]]==line
            if h['Termination']=='240 ply cap':
                assert b.ply()==240 and h['Result']=='1/2-1/2'
            elif h['Termination']!='time forfeit':
                assert b.result(claim_draw=True)==h['Result']
            if h['White']==name:
                assert h['Black']=='Rohu 0.8'
                rows.append(dict(i=i,games=[]))
            else:
                assert (h['White'],h['Black'])==('Rohu 0.8',name)
                assert rows[-1]['i']==i and len(rows[-1]['games'])==1
            games = rows[-1]['games']
            games.append(dict(score={'1-0':1,'0-1':0,'1/2-1/2':.5}[h['Result']],reason=h['Termination']))
            if len(games)==2:
                rows[-1]['points'] = 1+games[0]['score']-games[1]['score']
    assert len(rows)==len(set(r['i'] for r in rows))==count
    result = estimates(rows)
    assert result==json.loads((OUT/(stem+'.json')).read_text())
    return rows


if __name__=='__main__':
    audit()
    summary = {arm:export(arm) for arm in ('classic','entropy','fixed')}
    pilot = audit_uci('uci',64)
    remaining = audit_uci('uci-extension',456)
    assert sorted(r['i'] for r in pilot+remaining)==list(range(520))
    summary['uci_pilot'] = estimates(pilot)
    summary['uci_extension'] = estimates(remaining)
    summary['uci_all'] = estimates(pilot+remaining)
    assert summary['uci_all']==json.loads((OUT/'uci-all.json').read_text())
    summary['native'] = estimates(audit_uci('native',520))
    print('UCI games verified',summary['uci_all'])
    (OUT/'results.json').write_text(json.dumps(summary,indent=2))
