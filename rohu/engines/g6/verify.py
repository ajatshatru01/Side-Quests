"""Native numerical parity, rules, budget, persistence and UCI checks."""
import json
import chess.engine
import numpy as np
from uci import Engine, MODES, ROOT, lib

probe = chess.Board('1r1r1k2/p3pp2/p1p1b1p1/P1P1P1Bp/8/8/1PR2PPP/4R1K1 w - - 2 26')
mate = chess.Board('7k/5Q2/6K1/8/8/8/8/8 w - - 0 1')
special = [chess.Board(f) for f in (
    'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',
    'k7/8/8/3pP3/8/8/8/7K w - d6 0 1',
    '8/1P5k/8/8/8/8/8/K7 w - - 0 1',
)]
for mode in MODES:
    e = Engine(mode)
    ab = mode in ('Hybrid','Classic')
    count = 5000 if ab else 48
    move,s = e.play(probe,nodes=count)
    assert move in probe.legal_moves and s[4] == count, (mode,move,s)
    if mode != 'Classic':
        np.testing.assert_allclose(s[[0,14,3]],[.18676081,.02976844,.097601],atol=2e-5)
    for board in special:
        move,s = e.play(board,nodes=count)
        assert move in board.legal_moves
        assert np.isfinite(s).all() and 0 <= s[2] <= 1.00001
    b = mate.copy()
    b.push(e.play(b,nodes=count)[0])
    assert b.is_checkmate(), mode
    assert not e.play(b,nodes=count)[0]
    if not ab:
        b = chess.Board()
        a,s = e.play(b,nodes=128)
        _,t = e.play(b,nodes=48)
        assert t[9]==128 and t[4]==48
        e.reset()
        assert e.play(b,nodes=128)[0]==a
        b.push(a)
        assert e.play(b,nodes=48)[1][9]>0
        e.reset()
        assert e.play(b,nodes=48)[1][9]==0
    e.close()

e = Engine('A3')
e.average = 128
b = chess.Board()
for _ in range(10):
    old = e.balance
    m,s = e.play(b)
    assert e.balance == min(640,old+128-s[4]) and e.balance>=-384
    b.push(m)
assert e.play(b,nodes=48)[1][4]==48
e.reset()
assert e.balance == 0
e.close()

with chess.engine.SimpleEngine.popen_uci(str(ROOT/'Rohu-G6.exe')) as u:
    for mode in MODES:
        u.configure({'Mode':mode})
        b = chess.Board()
        answer = u.play(b,chess.engine.Limit(time=.03))
        assert answer.move in b.legal_moves
    with u.analysis(b) as analysis:
        analysis.stop()
        assert analysis.wait().move in b.legal_moves
    u.ping()
print('G6 checks passed')

# The joint checkpoint carries its own encoder as well as the auxiliary heads.
joint_dir = ROOT.parents[1]/'experiments/g6-joint'
fen,*reference = json.loads((joint_dir/'training.json').read_text())['probe']
settings = json.loads((joint_dir/'tuned.json').read_text())
for mode in MODES:
    e = Engine(mode,joint=True)
    b = chess.Board(fen)
    m,s = e.play(b,nodes=48)
    assert m in b.legal_moves
    if mode!='Classic':
        np.testing.assert_allclose(s[[0,14,3]],reference,atol=2e-5)
    else:
        assert s[6]==1 and s[2]==0
    if mode=='Hybrid':
        assert all(e.params[k]==v for k,v in settings.items())
        e.params['Entropy']=0
        e.reset()
        _,control = e.play(b,nodes=48)
        assert s[6]!=control[6]
        np.testing.assert_array_equal(s[[0,2,10,14]],control[[0,2,10,14]])
    e.close()
with chess.engine.SimpleEngine.popen_uci(str(ROOT.parent/'g6-joint/Rohu-G6-Joint.exe')) as u:
    assert u.id['name']=='Rohu G6 Joint'
    assert all(u.options[k].default==v for k,v in settings.items())
    board = chess.Board()
    assert u.play(board,chess.engine.Limit(nodes=4000)).move in board.legal_moves
print('Joint model and launcher checks passed')

# Independent UCI front ends must agree at fixed node budgets after clearing history.
native = ROOT.parent/'g6-joint/Rohu-G6-Native.exe'
with chess.engine.SimpleEngine.popen_uci(str(native)) as u:
    assert u.id['name']=='Rohu G6 Joint Native'
    assert all(u.options[k].default==v for k,v in settings.items())
    e = Engine(joint=True)
    for row in json.loads((joint_dir/'openings.json').read_text())['test'][::17]:
        board = chess.Board()
        for token in row.split():
            board.push_uci(token)
        e.reset()
        expected = e.play(board,nodes=6000)[0]
        actual = u.play(board,chess.engine.Limit(nodes=6000),game=object()).move
        assert actual==expected,(row,actual,expected)
    e.close()
    with u.analysis(chess.Board()) as search:
        search.stop()
        assert search.wait().move in chess.Board().legal_moves
    u.ping()
print('Native Joint agrees on 31 independent opening searches')
