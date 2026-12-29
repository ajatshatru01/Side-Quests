"""Interleave fresh-tree searches. No opening or inherited visits in timing."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import statistics
import time

from uci import ROOT, Engine, chess

spec = spec_from_file_location('g5_native',ROOT.parent/'g5/native.py')
g5 = module_from_spec(spec)
spec.loader.exec_module(g5)
weights = g5.load()
rows = json.loads((ROOT.parents[1]/'experiments/validation.json').read_text())
boards = [chess.Board(row[1]) for row in rows[::67]]
boards = [b for b in boards if g5.run(b,weights,nodes=2)[1][4]==2][:32]
e = Engine('A0')
for budget in (48,512):
    samples = {'G5':[], 'A0':[]}
    for b in boards:
        for order in [('G5','A0'),('A0','G5')]:
            for mode in order:
                e.reset()
                start = time.perf_counter()
                if mode=='G5':
                    m,s,*_ = g5.run(b,weights,nodes=budget)
                else:
                    m,s = e.play(b,nodes=budget)
                elapsed = time.perf_counter()-start
                assert m in b.legal_moves and s[4]==budget
                samples[mode].append(elapsed*1000)
    print(len(boards),budget,{k:statistics.median(v) for k,v in samples.items()})
e.close()
