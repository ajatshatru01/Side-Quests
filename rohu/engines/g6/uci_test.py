"""Real-UCI check at 1 second + 15 ms. Keep the initial pilot and play the remainder."""
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
import json
import sys
from pathlib import Path

import chess.engine

from audit import estimates, OPENINGS, OUT, ROOTS, HERE
from match import game


def block(indices,native=False):
    binary = 'Rohu-G6-Native.exe' if native else 'Rohu-G6-Joint.exe'
    paths = [HERE.parent/'g6-joint'/binary, HERE.parent/'classic/rohu.exe']
    engines = []
    rows = []
    try:
        for path in paths:
            engines.append(chess.engine.SimpleEngine.popen_uci(str(path)))
        names = [e.id['name'] for e in engines]
        assert names==['Rohu G6 Joint Native' if native else 'Rohu G6 Joint','Rohu 0.8'],names
        args = SimpleNamespace(seconds=1,inc=.015,nodes=None,ms=None)
        for i in indices:
            games = []
            for step in (1,-1):
                rec,score = game(engines[::step],names[::step],OPENINGS['test'][i],args)
                rec.headers.update(Event='Joint UCI cross-check',Round=str(i+1))
                games.append(dict(score=score,reason=rec.headers['Termination'],record=str(rec)))
            rows.append(dict(i=i,games=games,points=1+games[0]['score']-games[1]['score']))
    finally:
        for e in engines:
            e.quit()
    return rows


def run(output,indices,stem):
    assert len(indices)==len(set(indices))
    native = stem=='native'
    results = []
    path = output/(stem+'.pgn')
    if path.exists():
        with path.open(encoding='utf8') as stream:
            while rec := chess.pgn.read_game(stream):
                h = rec.headers
                i = int(h['Round'])-1
                assert not rec.errors and i in indices
                if h['White'].startswith('Rohu G6 Joint'):
                    results.append(dict(i=i,games=[]))
                row = results[-1]
                assert row['i']==i
                row['games'].append(dict(score={'1-0':1,'0-1':0,'1/2-1/2':.5}[h['Result']],reason=h['Termination']))
                if len(row['games'])==2:
                    row['points']=1+row['games'][0]['score']-row['games'][1]['score']
        assert [r['i'] for r in results]==indices[:len(results)] and all('points' in r for r in results)
    remaining = indices[len(results):]
    with ProcessPoolExecutor(5) as pool, path.open('a',encoding='utf8') as file:
        blocks = [remaining[i:i+2] for i in range(0,len(remaining),2)]
        for batch in pool.map(block,blocks,[native]*len(blocks)):
            for row in batch:
                for g in row['games']:
                    print(g['record'],file=file,end='\n\n',flush=True)
                results.append(row)
            print(len(results),'pairs',flush=True)
    return results


if __name__=='__main__':
    if '--native' in sys.argv:
        sys.argv.remove('--native')
        output = Path(sys.argv[1]) if len(sys.argv)>1 else OUT
        results = run(output,list(range(520)),'native')
        summary = estimates(results)
        (output/'native.json').write_text(json.dumps(summary,indent=2))
        print(summary)
        sys.exit()
    output = Path(sys.argv[1]) if len(sys.argv)>1 else OUT
    indices = sorted(i for prefix in ROOTS for i in
                     [j for j,line in enumerate(OPENINGS['test']) if line.startswith(prefix+' ')][:4])
    assert len(set(indices))==64
    pilot = run(output,indices,'uci')
    (output/'uci.json').write_text(json.dumps(estimates(pilot),indent=2))
    remainder = run(output,[i for i in range(520) if i not in indices],'uci-extension')
    for name,rows in [('uci-extension',remainder),('uci-all',pilot+remainder)]:
        result = estimates(rows)
        (output/(name+'.json')).write_text(json.dumps(result,indent=2))
        print(name,result)
