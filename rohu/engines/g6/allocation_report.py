"""Audit match records, reconstruct interventions and export the three studies."""
import json
import random

import chess
import chess.pgn
import numpy as np

from allocation import BASE, BOOK, INC, LIMIT, OUT, stratum
from allocation_run import ARMS, SEED
from allocation_replay import affected, rows as corrected, key
from audit import estimates

ROOTS = json.loads((OUT/'openings.json').read_text())['roots']
PARAMS = json.loads((OUT/'controls.json').read_text())
NAMES = {'constant':'Constant entropy', 'shuffle':'Shuffled entropy','order':'No graph ordering',
         'spend':'Neutral entropy'}


def check_game(row,j,g):
    b = chess.Board()
    for m in BOOK[row['i']].split():
        b.push_uci(m)
    arm = row['arm']
    moves = g['moves'].split()
    assert len(g['trace'])==len(moves)+(g['reason']=='flag')
    ms,ns,count = [0.,0.],[0,0],[0,0]
    rng = random.Random(SEED+2*row['i']+j)
    for t,(s,group,left,base,h,mult,replacement,elapsed,n) in enumerate(g['trace']):
        assert s==int(not b.turn) and group==stratum(b,left)
        assert 0<=h<=1.00001 and .35<=mult<=2.75 and n>=0 and elapsed>=0
        if arm=='order':
            assert left==base==-1 and n<=LIMIT+128
        else:
            # Traces round elapsed milliseconds to 4 places. The game totals are full precision.
            remaining = BASE+INC*count[s]-ms[s]
            assert left-.015<=remaining<left+1.015 and base==max(1,int(left/30+.75*INC))
        if arm=='spend':
            if j==s:
                assert abs(replacement-PARAMS['constant'])<.000001
            else:
                assert replacement is None
        elif j==s or arm=='order':
            assert replacement is None
        else:
            expected = PARAMS[arm]
            if arm=='shuffle':
                expected += rng.choice(PARAMS['pool'][group])
            assert abs(expected-replacement)<.000001
        ms[s] += elapsed
        ns[s] += n
        if t<len(moves):
            if arm!='order':
                assert ms[s]<=BASE+INC*count[s]+.015
            b.push_uci(moves[t])
            count[s] += 1
    assert ns==g['nodes'] and max(abs(ms[i]-g['ms'][i]) for i in (0,1))<.015
    reason = g['reason']
    if reason=='flag':
        loser = int(not b.turn)
        assert arm!='order' and g['score']==loser and g['ms'][loser]>BASE+INC*count[loser]
    elif reason=='cap':
        assert b.ply()==240 and g['score']==.5
    elif reason=='claim':
        assert (b.is_repetition(3) or b.halfmove_clock>=100) and g['score']==.5
    else:
        result = b.outcome()
        assert result and result.termination.name==reason
        assert g['score']==(.5 if result.winner is None else int(result.winner))
    return b


def resources(rows,field):
    data = np.array([[sum(game[field][k^j] for j,game in enumerate(row['games']))
                      for k in (0,1)] for row in rows])
    a,b = data.sum(0)
    # Ratio of totals, clustered by color-reversed starting position.
    rng = np.random.default_rng(47)
    blocks = []
    for _ in range(20):
        sample = data[rng.integers(len(rows),size=(1000,len(rows)))].sum(1)
        blocks.append(sample[:,0]/sample[:,1]-1)
    return dict(actual=float(a),control=float(b),relative=a/b-1,
                ci=np.quantile(np.concatenate(blocks),[.025,.975]).tolist())


def summarize(rows):
    arm = rows[0]['arm']
    actual = estimates(rows,BOOK,ROOTS)
    if arm!='order':
        clean = [row for row in rows if all(g['reason']!='flag' for g in row['games'])]
        actual['excluding_flag_pairs'] = estimates(clean,BOOK,ROOTS)
        actual['flag_losses'] = [sum(g['reason']=='flag' and g['score']==(j^k)
                                     for row in rows for j,g in enumerate(row['games'])) for k in (0,1)]
    for field in ('ms','nodes'):
        actual[field] = resources(rows,field)
    # Index 0 always represents the original signal, regardless of color.
    by_side = [[],[]]
    for row in rows:
        for j,g in enumerate(row['games']):
            for s,group,left,base,h,mult,replacement,elapsed,n in g['trace']:
                by_side[s^j].append((h,elapsed,n,group,replacement))
    if arm!='order':
        actual['mean_entropy'] = [np.mean([t[0] for t in ts]) for ts in by_side]
        actual['mean_replacement'] = np.mean([t[4] for t in by_side[0 if arm=='spend' else 1]])
        if arm=='shuffle':
            q = np.array(by_side[1])
            for group in np.unique(q[:,3]):
                idx = q[:,3]==group
                for col in (0,4):
                    q[idx,col] -= q[idx,col].mean()
            actual['within_group_entropy_correlation'] = np.corrcoef(q[:,0],q[:,4])[0,1]
    else:
        actual['max_extra_nodes'] = max(t[2] for ts in by_side for t in ts)-LIMIT
    return actual


def export(arm,rows):
    assert sorted(r['i'] for r in rows)==list(range(520))
    with (OUT/(arm+'.pgn')).open('w',encoding='utf8') as stream:
        for row in sorted(rows,key=lambda r:r['i']):
            assert len(row['games'])==2
            for j,g in enumerate(row['games']):
                b = check_game(row,j,g)
                rec = chess.pgn.Game.from_board(b)
                names = ('Constant entropy' if arm=='spend' else 'G6 Joint',NAMES[arm])
                rec.headers.update(Event='Rohu allocation '+arm,Round=str(row['i']+1),
                                   White=names[j],Black=names[1-j],TimeControl='-' if arm=='order' else '0.35+0.004',
                                   Result={1:'1-0',0:'0-1',.5:'1/2-1/2'}[g['score']],
                                   Termination=g['reason'])
                if arm=='order':
                    rec.headers['Budget']=str(LIMIT)+' nodes'
                print(rec,file=stream,end='\n\n')
    results = summarize(rows)
    print(arm,results,flush=True)
    return results


if __name__=='__main__':
    table = {}
    bad = affected()
    with (OUT/'matches.jsonl').open() as f:
        assert sum(1 for _ in f)==len(ARMS)*len(BOOK)
    for arm in ARMS:
        with (OUT/'matches.jsonl').open() as f:
            raw = [r for r in map(json.loads,f) if r['arm']==arm]
        unaffected = [r for r in raw if key(r) not in bad]
        rows = [r for r in corrected() if r['arm']==arm]
        table[arm] = export(arm,rows)
        table[arm]['including_pauses'] = estimates(raw,BOOK,ROOTS)
        table[arm]['without_interrupted_pairs'] = estimates(unaffected,BOOK,ROOTS)
        table[arm]['interrupted'] = {str(i):ms for (i,a),ms in bad.items() if a==arm}
        del rows,raw,unaffected
    a,b = sorted(('constant','shuffle'),key=lambda k:table[k]['paired_p'])
    table[a]['holm_p'] = min(1,2*table[a]['paired_p'])
    table[b]['holm_p'] = max(table[a]['holm_p'],table[b]['paired_p'])
    if (OUT/'spend.jsonl').exists():
        with (OUT/'spend.jsonl').open() as f:
            table['spend'] = export('spend',list(map(json.loads,f)))
    (OUT/'results.json').write_text(json.dumps(table,indent=2))
