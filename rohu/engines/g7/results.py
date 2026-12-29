"""Replay every move, verify clock ledgers, export PGNs and paired estimates."""
import json
import sys
from collections import Counter
import chess.pgn
import numpy as np
from tournament import BASE, INC, BOOK, LOG, OUT, SUITE, HERE, manifest
sys.path.insert(0,str(HERE.parent/'g6'))
from audit import estimates


def replay(line,g):
    b = chess.Board()
    for move in line.split():
        b.push_uci(move)
    moves = g['moves'].split()
    flagged = g['reason']=='flag'
    assert len(g['times'])==len(moves)+flagged
    left,spent = [BASE,BASE],[0.,0.]
    for ply,ms in enumerate(g['times']):
        assert 0<ms<=2000
        j = int(not b.turn)
        left[j]-=ms
        spent[j]+=ms
        if ply==len(moves):
            assert left[j]<0 and g['score']==j
        else:
            assert left[j]>=0
            left[j]+=INC
            b.push_uci(moves[ply])
    assert spent==g['ms']
    outcome = b.outcome(claim_draw=True)
    if g['reason']=='cap':
        assert not outcome and b.ply()==240 and g['score']==.5
    elif not flagged:
        assert outcome.termination.name==g['reason']
        assert g['score']==(.5 if outcome.winner is None else int(outcome.winner))
    return b


def main():
    assert manifest()==json.loads((OUT/'manifest.json').read_text())
    rows = list(map(json.loads,LOG.open()))
    assert len(rows)==1040 and all(len(r['games'])==2 for r in rows)
    report = {}
    for name in ['G6','Classic']:
        data = sorted([r for r in rows if r['opp']==name],key=lambda r:r['i'])
        assert [r['i'] for r in data]==list(range(520))
        result = estimates(data,BOOK,SUITE['roots'])
        times = [[],[]]
        total = [0.,0.]
        flags = [0,0]
        with (OUT/(name+'.pgn')).open('w') as stream:
            for r in data:
                line = BOOK[r['i']]
                for k,g in enumerate(r['games']):
                    b = replay(line,g)
                    players = ['Rohu G7','Rohu G6 Joint Native' if name=='G6' else 'Rohu 0.8']
                    game = chess.pgn.Game.from_board(b)
                    game.headers.update(Event='Rohu G7',White=players[k],Black=players[1-k],
                        Round=str(1+2*r['i']+k),Termination=g['reason'],
                        TimeControl=f'{BASE/1000}+{INC/1000}',Result={0:'0-1',1:'1-0',.5:'1/2-1/2'}[g['score']])
                    print(game,file=stream,end='\n\n')
                    if g['reason']=='flag':
                        flags[k^int(g['score'])]+=1
                    for j,v in enumerate(g['ms']):
                        total[k^j]+=v
                    for ply,v in enumerate(g['times']):
                        times[k^((len(line.split())+ply)%2)].append(v)
        result.update(flag_losses=flags,mean_ms_per_game=[t/1040 for t in total],
                      mean_ms_per_move=[np.mean(t) for t in times],
                      median_ms_per_move=[np.median(t) for t in times],
                      p95_ms_per_move=[np.quantile(t,.95) for t in times])
        report[name] = result
        print(name,result)
    (OUT/'results.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
