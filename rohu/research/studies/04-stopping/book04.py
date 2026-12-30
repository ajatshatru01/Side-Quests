"""Reuse the Study 02 generator with a new seed and extra exclusions."""
from pathlib import Path
import sys
import json
import hashlib

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'02-clock'))
import openings as prior

old=prior.exclusions


def exclusions():
    seen,meta=old()
    book=json.loads((prior.EXP/'study02/book.json').read_text())
    assert meta==book['excluded']
    for row in book['pilot']+book['test']:
        seen.add(prior.key(prior.board(row['line']).fen()))
    for row in json.loads((prior.EXP/'study03/starts.json').read_text()):
        seen.update(prior.key(f) for f in row['fens'])
    meta.update(unique=len(seen),keys_sha256=hashlib.sha256('\n'.join(sorted(seen)).encode()).hexdigest(),
                extra=['study02 pilot + test','study03 all starts'])
    return seen,meta


if __name__=='__main__':
    prior.exclusions=exclusions
    prior.OUT=prior.EXP/'study04'
    prior.SEED=404002
    prior.main()
