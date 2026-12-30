"""Independent python-chess verification and PGN export from durable pair records."""
import json
import sqlite3
import chess
import chess.pgn
from report import Stats


def check(ok, why):
    if not ok:
        raise ValueError(why)


def verify(folder):
    plan = json.loads((folder/'plan.json').read_text())
    cfg = plan['config']
    stats = Stats()
    db = sqlite3.connect((folder/'pairs.sqlite').as_uri()+'?mode=ro',uri=True)
    with (folder/'games.tmp').open('w',encoding='utf8') as out:
        for i,raw,elapsed in db.execute('SELECT * FROM pairs ORDER BY id'):
            row = plan['rows'][i]
            games = json.loads(raw)
            check(len(stats.trend)==i and len(games)==2,'pair sequence')
            stats.add(row,games)
            for j,g in enumerate(games):
                label = f'pair {i+1}, game {j+1}'
                check(g['white']==row['first']^j,label+' color')
                b = chess.Board()
                for m in row['line'].split():
                    b.push_uci(m)
                left = [cfg['base']*1000000]*2
                flag = False
                for k,(m,ns,nodes,depth,exact) in enumerate(g['moves']):
                    check(not flag and ns>=0 and b.ply()<240,label+' invalid continuation')
                    side = int(not b.turn)
                    if not cfg['nodes']:
                        left[side] -= ns
                        if left[side]<=0:
                            flag = True
                            break
                        left[side] += cfg['inc']*1000000
                    check(b.parse_uci(m) in b.legal_moves,label+' illegal move')
                    b.push_uci(m)
                outcome = b.outcome(claim_draw=True)
                if flag:
                    score,why = float(not b.turn),'FLAG'
                    check(k==len(g['moves'])-1 and not outcome,label+' flag timing')
                elif outcome:
                    score = .5 if outcome.winner is None else float(outcome.winner)
                    why = outcome.termination.name
                else:
                    check(b.ply()==240,label+' unfinished')
                    score,why = .5,'CAP'
                check((score,why)==(g['score'],g['reason']),f'{label} expected {score} {why}')
                game = chess.pgn.Game.from_board(b)
                names = ['A','B']
                game.headers.update(Event=folder.name,Round=f'{i+1}.{j+1}',
                                    White=names[g['white']],Black=names[1-g['white']],
                                    Result={0:'0-1',.5:'1/2-1/2',1:'1-0'}[score],Termination=why)
                print(game,file=out,end='\n\n')
    db.close()
    check(bool(stats.trend),'No pairs recorded')
    saved = json.loads((folder/'status.json').read_text())
    check(stats.summarize(plan,elapsed)==saved,'Summary mismatch or active experiment')
    (folder/'games.tmp').replace(folder/'games.pgn')
    print('Verified',2*len(stats.trend),'games, pairs, clocks, terminal outcomes and aggregate report')
