import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import arena
import lab
import report
import replay


def pair(score, reason='CHECKMATE'):
    return [dict(white=i, score=score if not i else 1-score, reason=reason, moves=[]) for i in range(2)]


class LabTests(unittest.TestCase):
    def test_sequential(self):
        for score, expected in [(1,'H1'),(0,'H0'),(.5,'H0')]:
            stats = report.Stats()
            for _ in range(250):
                stats.add({'line':''},pair(score))
            d = stats.summarize(dict(h1=10,sprt=True,games=500),5)
            self.assertTrue(d['state'].startswith(expected))
            self.assertEqual(d['score'],score)
        stats = report.Stats()
        stats.add({'line':''},pair(.5))
        self.assertEqual(stats.summarize(dict(h1=10,sprt=True,games=2),1)['state'],'inconclusive at cap')

    def test_excessive_flags(self):
        stats = report.Stats()
        for _ in range(2):
            stats.add({'line':''},pair(0,'FLAG'))
        d = stats.summarize(dict(h1=10,sprt=False,games=40),5)
        self.assertEqual(d['elo'],'withheld')
        self.assertEqual(d['flags'],[4,0])

    def test_replay(self):
        rows = np.array([[0,1,1,3,.25],[0,1,-1,2,.25],[1,1,3,5,.5]])
        gains,costs = replay.curve(rows,[0,.4,.6])
        np.testing.assert_allclose(gains,[1.5,1.5,0])
        np.testing.assert_allclose(costs,[1,.5,0])

    def test_restart(self):
        plan = dict(config=dict(paths=['w','a','b'],base=1,inc=1,nodes=0),jobs=1,
                    profile='test',rows=[dict(line='')]*2,h1=10,sprt=False,games=4)
        def partial(cfg, rows, jobs, commit):
            commit(0,pair(1))
            raise InterruptedError
        def resume(cfg, rows, jobs, commit):
            self.assertEqual(len(rows),1)
            commit(0,pair(0))
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            folder = Path(tmp)
            with patch.object(arena,'play',partial), self.assertRaises(InterruptedError):
                lab.experiment(folder,plan)
            with patch.object(arena,'play',resume):
                lab.experiment(folder,plan)
                lab.experiment(folder,plan)
            self.assertEqual(json.loads((folder/'status.json').read_text())['wdl'],[2,0,2])
            with self.assertRaises(ValueError):
                lab.experiment(folder,dict(plan,h1=20))

    def test_native(self):
        games = []
        rows = [dict(first=1,line='f2f3 e7e5 g2g4 d8h4'),
                dict(first=0,line='g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1')]
        arena.play(arena.config(),rows,1,lambda i,p:games.extend(p))
        self.assertEqual([g['reason'] for g in games],['CHECKMATE']*2+['THREEFOLD_REPETITION']*2)


if __name__=='__main__':
    unittest.main()
