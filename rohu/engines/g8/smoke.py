"""UCI sanity check for the standalone G8 build without training dependencies."""
from pathlib import Path
import sys
import chess

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'g7'))
from tournament import Engine

e=Engine(HERE/'Rohu-G8.exe')
try:
    assert e.name=='Rohu G8 Experimental'
    for mode,limit,expected in [(1,'wtime 2000 btime 2000',True),(0,'wtime 2000 btime 2000',False),
                                (1,'nodes 20000',False),(1,'movetime 80',False)]:
        e.send(f'setoption name LearnedStop value {mode}')
        e.reset()
        e.send('position startpos')
        e.send('go '+limit)
        reply,info=e.read('bestmove ')
        assert chess.Board().parse_uci(reply.split()[1])
        assert any(s.startswith('info string halt ') for s in info)==expected
    print('G8 learned timing and explicit limits passed.')
finally:
    e.close()
