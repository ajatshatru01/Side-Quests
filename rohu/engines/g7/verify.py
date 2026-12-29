"""Verify exported feature and prediction parity, time controls and stop."""
import json
import time
import chess
from tournament import Engine, PATHS, OUT

e = Engine(PATHS['G7'])
assert e.name=='Rohu G7'
e.send('setoption name Diagnostics value 1')


def request(fen,command):
    e.reset()
    e.send('position fen '+fen)
    e.send('go '+command)
    reply,info = e.read('bestmove ')
    assert chess.Move.from_uci(reply.split()[1]) in chess.Board(fen).legal_moves
    return list(map(float,next(l for l in info if l.startswith('info string g7 ')).split()[3:]))


for r in json.loads((OUT/'parity.json').read_text()):
    gain,mult,ms,*x = request(r['fen'],'nodes '+str(int(r['x'][0])))
    assert len(x)==16 and max(abs(a-b) for a,b in zip(x,r['x']))<1e-5,(x,r)
    assert abs(gain-r['voc'])<1e-6 and ms==-1 and .55<=mult<=1.75
start = chess.STARTING_FEN
assert 0<request(start,'wtime 600000 btime 600000')[2]<=500
e.send('setoption name MaxMoveTime value 30')
assert request(start,'')[2]==30
assert request(start,'movetime 80')[2]==78
assert request(start,'depth 3')[2]==-1
assert request(start,'wtime 120 btime 120')[2]<=2
e.send('setoption name VoCStrength value 0')
assert request(start,'wtime 600000 btime 600000')[1]==1
e.send('setoption name MaxMoveTime value 0')
e.send('go infinite')
time.sleep(.05)
e.send('stop')
assert chess.Move.from_uci(e.read('bestmove ')[0].split()[1]) in chess.Board().legal_moves
e.send('position fen 7k/8/6K1/8/8/8/8/7R b - - 0 1')
e.send('go wtime 600000 btime 600000')
assert e.read('bestmove ')[0]=='bestmove h8g8'
e.close()
print('G7 native parity, UCI limits, stop and forced reply passed.')
