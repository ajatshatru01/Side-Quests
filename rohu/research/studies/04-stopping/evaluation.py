"""Freeze before the first test game. Resume only intact records with the same manifest."""
import ctypes
from datetime import datetime,timezone
import gzip
import hashlib
import json
import os
import platform
import time
from concurrent.futures import ProcessPoolExecutor

import chess
import numpy as np
import analysis
from run import OUT,ROOT,HERE,BOOK,WORKERS,EXE,CONTROL,setup,pair,parity,rows

FREEZE=OUT/'freeze.json'
DEST=OUT/'test.jsonl.gz'


def hashes():
    paths=[HERE/name for name in ['analysis.py','evaluation.py','book04.py','traces.py','train.py','verify.py','run.py','design.md']]
    paths += [EXE,CONTROL,OUT/'traces.jsonl.gz',OUT/'training.json',OUT/'checks.json',OUT/'book.json',OUT/'pilot.json',OUT/'pilot.jsonl.gz',OUT/'pilot-results.json',
              ROOT/'engines/g7/main.cpp',ROOT/'engines/g7/voc.hpp',ROOT/'engines/g7/tournament.py',
              ROOT/'engines/g6/joint.f32',ROOT/'engines/classic/src/search.cpp',
              ROOT/'engines/classic/src/search.hpp',ROOT/'engines/g8/build.cmd',
              ROOT/'engines/g8/stopping.hpp',ROOT/'engines/g8/model.hpp',
              HERE.parent/'02-clock/openings.py']
    return {str(p.relative_to(ROOT)).replace(chr(92),'/'):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths}


def freeze():
    if not FREEZE.exists():
        assert not DEST.exists()
        from book04 import exclusions
        previously,meta=exclusions()
        assert meta==BOOK['excluded'] and not previously.intersection(analysis.verify_book())
        d=rows('pilot')
        assert len(d)==120
        pilot=json.loads((OUT/'pilot.json').read_text())
        scale=pilot['final_scale']
        parity(scale)
        record=dict(frozen_utc=datetime.now(timezone.utc).isoformat(),pairs=2400,workers=WORKERS,
            stop_scale=scale,strength=[300,300],order=6189,hash_mib=8,cap_ms=500,
            clock_ms=[2000,30],book_seed=BOOK['seed'],bootstrap_seed=analysis.SEED,
            python=platform.python_version(),numpy=np.__version__,chess=chess.__version__,
            processor=platform.processor(),cpu_count=os.cpu_count(),os=platform.platform(),
            pilot=pilot,hashes=hashes())
        with FREEZE.open('x') as f: json.dump(record,f,indent=2)
    record=json.loads(FREEZE.read_text())
    assert record['hashes']==hashes()
    return record['stop_scale']


def awake():
    ticks=ctypes.c_uint64()
    if not ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(ticks)):
        raise ctypes.WinError()
    return ticks.value/1e7


def trial(task):
    t0=time.perf_counter()
    a0=awake()
    r=pair(task)
    r['wall_s']=time.perf_counter()-t0
    r['awake_s']=awake()-a0
    r['end']=datetime.now(timezone.utc).isoformat()
    return r


def completed(scale):
    done=set()
    if DEST.exists():
        with gzip.open(DEST,'rt') as stream:
            for line in stream:
                r=json.loads(line)
                assert r['stage']=='test' and r['scale']==scale and r['i'] not in done
                done.add(r['i'])
    assert done==set(range(len(done)))
    return len(done)


def main():
    scale=freeze()
    first=completed(scale)
    print('Frozen stop scale',scale,'completed',first,flush=True)
    # Keep two workers supplied while committing in schedule order.
    window=12
    pending={}
    with ProcessPoolExecutor(WORKERS,initializer=setup) as pool, DEST.open('ab') as log:
        def submit(i):
            pending[i]=pool.submit(trial,('test',i,scale))
        for i in range(first,min(first+window,2400)): submit(i)
        for i in range(first,2400):
            while True:
                r=pending.pop(i).result()
                blob=gzip.compress((json.dumps(r,separators=(',',':'))+'\n').encode(),compresslevel=4)
                if r['wall_s']-r['awake_s']>2:
                    with (OUT/'suspended.jsonl.gz').open('ab') as f: f.write(blob)
                    submit(i)
                    continue
                log.write(blob)
                log.flush()
                break
            if i+window<2400: submit(i+window)
    assert completed(scale)==2400
    assert json.loads(FREEZE.read_text())['hashes']==hashes()
    analysis.main('test')


if __name__=='__main__':
    main()
