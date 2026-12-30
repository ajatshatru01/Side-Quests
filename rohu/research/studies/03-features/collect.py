"""Local freeze, resumable label generation and locked analysis."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
import sys
from pathlib import Path

from models import ROOT, HERE, OUT, TRAIN
import analyze

sys.path.append(str(ROOT/'engines/g7'))
from label import collect

DEST = OUT/'outcomes.jsonl.gz'
FREEZE = OUT/'freeze.json'


def hashes():
    inputs=[HERE/n for n in ('prepare.py','models.py','analyze.py','plan.md','collect.py')]
    inputs += [OUT/n for n in ('models.json','validation.json','starts.json')]
    inputs += [TRAIN,OUT.parent/'study02/test.jsonl.gz',OUT.parent/'study02/book.json',
               OUT.parent/'g6-joint/tuned.json',HERE.parent/'02-clock/openings.py',
               next((ROOT/'build/sf19/stockfish').glob('*.exe'))]
    inputs += [ROOT/'engines'/n for n in ('g6/uci.py','g7/label.py','g6/rohu6.dll',
                                           'g4/inputs.dll','g6/joint.f32')]
    return {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}


def main():
    tasks=[(r['i'],fen,5000,'study03') for r in analyze.read('starts.json') for fen in r['fens']]
    assert len(tasks)==38304
    if not FREEZE.exists():
        assert not DEST.exists()
        with FREEZE.open('x') as f:
            json.dump(dict(utc=datetime.now(timezone.utc).isoformat(),seed=330401,
                           bootstrap_seed=330402,positions=len(tasks),hashes=hashes()),f,indent=1)
    assert analyze.read('freeze.json')['hashes']==hashes()
    done=0
    if DEST.exists():
        with gzip.open(DEST) as f:
            for line in f:
                row=json.loads(line)
                assert (row['group'],row['fen'])==tasks[done][:2]
                done+=1
    print('Frozen',len(tasks),'starts, completed',done,flush=True)
    with DEST.open('ab') as f:
        chunk=[]
        for row in collect(tasks[done:],5):
            assert row and (row['group'],row['fen'])==tasks[done][:2]
            chunk.append(json.dumps(row,separators=(',',':'))+'\n')
            done+=1
            if len(chunk)==400 or done==len(tasks):
                f.write(gzip.compress(''.join(chunk).encode(),compresslevel=4))
                f.flush()
                chunk.clear()
            if done%8000==0: print(done,flush=True)
    assert done==len(tasks) and hashes()==analyze.read('freeze.json')['hashes']
    analyze.main()


if __name__=='__main__':
    main()
