"""Optional native replay. Extract the pre-search estimate and validate its inputs."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT/'experiments/g7'
sys.path.insert(0, str(ROOT/'engines/g7'))
from tournament import Engine, PATHS


def main():
    path = PATHS['G7']
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    engine = Engine(path)
    records = []
    try:
        assert engine.name == 'Rohu G7'
        engine.send('setoption name Diagnostics value 1')
        for line in (DATA/'fresh.jsonl').read_text().splitlines():
            row = json.loads(line)
            engine.reset()
            engine.send('position fen '+row['fen'])
            # G7 emits the prediction before alpha-beta. Drain bestmove but never use it.
            engine.send('go nodes 5000')
            _, info = engine.read('bestmove ')
            report = next(s for s in info if s.startswith('info string g7 '))
            gain, mult, ms, *x = map(float, report.split()[3:])
            expected = row['x']+[abs(row['x'][9])]
            assert len(x)==len(expected)==16 and ms==-1
            assert max(abs(a-b) for a,b in zip(x,expected))<1e-5, row['fen']
            records.append((row['fen'],gain))
    finally:
        engine.close()
    assert len(records)==len(dict(records))==4160
    dest = HERE/'predictions.json'
    if dest.exists():
        saved = json.loads(dest.read_text())['predictions']
        assert all(abs(saved[fen]-p)<1e-6 for fen,p in records)
    else:
        dest.write_text(json.dumps(dict(binary_sha256=fingerprint,predictions=dict(records)),indent=1)+'\n')
    print(len(records),fingerprint)


if __name__=='__main__':
    main()
