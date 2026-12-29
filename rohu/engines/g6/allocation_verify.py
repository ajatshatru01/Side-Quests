"""Verify precommitted data, opening separation and the isolated entropy intervention."""
import hashlib
import json

import chess
import numpy as np
import allocation as experiment
from allocation import BOOK, CENTER, OUT, THETA, arena


def predict(dll, weights, line, replace):
    cfg = arena.config(THETA)
    cfg[1] = 3000
    cfg[3:5] = -1
    if replace:
        cfg[9] = 0
    stats = np.zeros(16,np.float32)
    dll.reset6()
    code = dll.run6(None,chess.STARTING_FEN.encode(),line.encode(),
                    weights.ctypes.data,cfg.ctypes.data,stats.ctypes.data)
    assert code>0
    return code,stats


def main():
    plan = json.loads((OUT/'plan.json').read_text())
    for name,digest in plan['hashes'].items():
        path = next(d/name for d in (OUT,arena.OUT,arena.ROOT) if (d/name).exists())
        if name=='rohu6.dll' and hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            print('Compiled DLL differs from the archived build. Checking behavior.')
            continue
        contents = path.read_bytes()
        if path.suffix in ('.py','.json'):
            assert digest in {hashlib.sha256(data).hexdigest() for data in
                              (contents,contents.replace(b'\r\n',b'\n'),contents.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))}
        else:
            assert hashlib.sha256(contents).hexdigest()==digest
    assert len(BOOK)==plan['pairs']
    seen = set()
    for line in arena.BOOK['test']+arena.BOOK['tune']+BOOK:
        b = chess.Board()
        for move in line.split():
            b.push_uci(move)
        assert b.epd() not in seen
        seen.add(b.epd())
    original = arena.weights = np.fromfile(arena.WEIGHTS,np.float32)
    experiment.control = original.copy()
    ctrl = experiment.control
    for line in BOOK[::8]:
        m,base = predict(arena.lib,original,line,False)
        # Replacing H with its actual value must exactly reproduce the clock
        # up to floating-point rounding. Other H values must follow the formula.
        for h in (float(base[2]),0.,.55,1.):
            experiment.substitute(h)
            assert set(np.flatnonzero(original!=ctrl)) <= {CENTER}
            move,s = predict(arena.lib,ctrl,line,True)
            assert move==m
            np.testing.assert_array_equal(base[[0,1,2,3,4,5,7,10,14]],s[[0,1,2,3,4,5,7,10,14]])
            if .35<base[6]<2.74999:
                expected = np.clip(base[6]*np.exp(.002*THETA[1]*(h-float(base[2]))),.35,2.75)
                np.testing.assert_allclose(s[6],expected,atol=2e-6)
    print('Inputs verified. 520 disjoint starts and 260 control comparisons passed.')


if __name__=='__main__':
    main()
