"""Verify model export, recorded feature parity, clock modes and UCI limits."""
import json
import time
import chess
import numpy as np

from run import Engine, EXE, CONTROL, ROOT, OUT, BOOK, parity
from traces import observe,tasks


def main():
    parity(1000)
    e=Engine(EXE)
    control=Engine(CONTROL)
    original=Engine(ROOT/'engines/g7/Rohu-G7.exe')
    assert e.name=='Rohu G8 Experimental'
    try:
        e.send('setoption name TraceSteps value 1')
        with np.load(OUT/'holdout.npz') as data:
            rows=data['rows']
            full=data['full'][:,0]
        samples=np.unique(rows[:,2]).astype(int)
        pick=np.random.default_rng(404).choice(samples,64,replace=False)
        inputs=list(tasks())
        checked=0
        for i in pick:
            fen=inputs[i][2]
            steps,reply,nodes=observe(e,fen)
            by_depth={x[3]:(x,p) for _,x,p in steps}
            for row,pred in zip(rows[rows[:,2]==i],full[rows[:,2]==i]):
                x,p=by_depth[row[10]]
                np.testing.assert_allclose(x,row[7:],rtol=1e-6,atol=1e-7)
                assert abs(p-pred)<1e-6
                checked+=1
        e.send('setoption name TraceSteps value 0')
        for engine in [control,original,e]:
            engine.send('setoption name Diagnostics value 1')
        for r in BOOK['pilot'][:16]:
            results=[]
            for engine in [control,original,e]:
                engine.reset()
                engine.send('position startpos moves '+r['line'])
                engine.send('go nodes 50000')
                reply,info=engine.read('bestmove ')
                assert not any('string halt' in m for m in info)
                results.append((reply,next(m for m in info if 'string g7' in m)))
            assert results[0]==results[1]==results[2]
        def play(cmd):
            e.reset()
            e.send('position startpos')
            e.send('go '+cmd)
            reply,info=e.read('bestmove ')
            assert chess.Board().parse_uci(reply.split()[1])
            return any('string halt' in m for m in info)
        for command in ('depth 5','nodes 10000','movetime 40'):
            assert not play(command)
        assert play('wtime 2000 btime 2000 winc 30 binc 30')
        e.send('setoption name LearnedStop value 0')
        assert not play('wtime 2000 btime 2000 winc 30 binc 30')
        e.send('setoption name LearnedStop value 1')
        e.send('go infinite')
        time.sleep(.08)
        e.send('stop')
        assert chess.Board().parse_uci(e.read('bestmove ')[0].split()[1])
        e.send('position fen 7k/8/6K1/8/8/8/8/7R b - - 0 1')
        e.send('go wtime 60000 btime 60000')
        assert e.read('bestmove ')[0]=='bestmove h8g8'
        report=dict(positions=64,checked_steps=checked,parity_12000=40,parity_50000=16,
                    clock_modes=True,explicit_limits=True,stop=True,forced=True)
        print(report)
        path=OUT/'checks.json'
        if path.exists(): assert json.loads(path.read_text())==report
        else: path.write_text(json.dumps(report,indent=2))
    finally:
        for engine in [e,control,original]: engine.close()


if __name__=='__main__':
    main()
