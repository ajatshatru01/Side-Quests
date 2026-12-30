"""Persistent native workers, ordered pair delivery and machine-specific pilots."""
import hashlib
import json
import os
import platform
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT/'infrastructure/worker.exe'
LOCAL = ROOT/'.rohu-local/lab'
BOOK = ROOT/'experiments/study04/book.json'
G7 = ROOT/'experiments/study02/G7-study02.exe'
if not G7.exists():
    G7 = ROOT/'engines/g7/Rohu-G7.exe'
G8 = ROOT/'engines/g8/Rohu-G8.exe'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf8')
    tmp.replace(path)


def config(a=G8, b=G7, base=350, inc=6, nodes=0, options=('', '')):
    paths = [WORKER, Path(a).resolve(), Path(b).resolve()]
    return dict(paths=list(map(str, paths)), hashes=list(map(digest, paths)),
                base=base, inc=inc, nodes=nodes, options=list(options),
                cpu=platform.processor(), logical=os.cpu_count(), machine=platform.node())


class Worker:
    def __init__(self, cfg):
        args = cfg['paths'] + [str(cfg[k]) for k in ('base', 'inc', 'nodes')]
        self.proc = subprocess.Popen(args, stdin=-1, stdout=-1, text=True,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
        self.proc.stdin.write('\n'.join(cfg['options'])+'\n')

    def pair(self, row):
        p = self.proc
        p.stdin.write(str(row['first'])+' '+row['line']+'\n')
        p.stdin.flush()
        line = p.stdout.readline()
        if not line:
            raise RuntimeError('Worker exited. Check engine paths, options and stderr.')
        return json.loads(line)

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()  # Windows job closes both child engines
        self.proc.wait()
        self.proc.stdout.close()
        try:
            self.proc.stdin.close()
        except BrokenPipeError:
            pass


def play(cfg, rows, jobs, accept):
    """Bound speculation to one pair per process. Commit in book order."""
    pool = ThreadPoolExecutor(jobs)
    workers = []
    futures = {}
    timeout = max(60, (2*cfg['base']+240*cfg['inc'])/100 + cfg['nodes']*.01)
    try:
        for i in range(min(jobs, len(rows))):
            w = Worker(cfg)
            workers.append(w)
            futures[i] = pool.submit(w.pair, rows[i])
        for i in range(len(rows)):
            games = futures.pop(i).result(timeout)
            if accept(i, games):
                break
            if i+jobs < len(rows):
                futures[i+jobs] = pool.submit(workers[i%jobs].pair, rows[i+jobs])
    finally:
        for w in workers:
            w.proc.kill()
        pool.shutdown(cancel_futures=True)
        for w in workers:
            w.close()


def pilot(cfg, candidates=(2, 4, 6), pairs=12, book=BOOK):
    rows = json.loads(book.read_text())['pilot'][:pairs]
    if len(rows) != pairs or pairs < max(candidates):
        raise ValueError('Need at least one pilot pair per worker and sufficient pilot openings')
    results = []
    for jobs in candidates:
        games = []
        start = time.perf_counter()
        play(cfg, rows, jobs, lambda i, pair: games.extend(pair))
        elapsed = time.perf_counter()-start
        moves = [m for g in games for m in g['moves']]
        flags = sum(g['reason']=='FLAG' for g in games)
        nps = sum(m[2] for m in moves)*1e9/max(1, sum(m[1] for m in moves))
        result = dict(jobs=jobs, games=len(games), seconds=round(elapsed, 3),
                      flags=flags, reported_nps=round(nps), gpm=round(len(games)*60/elapsed, 2))
        print(result, flush=True)
        results.append(result)
    best = max(row['reported_nps'] for row in results)
    good = [r for r in results if (pairs>=48 or r['jobs']<=2) and not r['flags'] and r['reported_nps'] >= .8*best]
    selected = max(good, key=lambda r:r['gpm'])['jobs'] if good else 1
    LOCAL.mkdir(parents=True, exist_ok=True)
    data = dict(config=cfg, time=time.time(), book=digest(book), pairs=pairs,
                results=results, selected=selected, fallback=not good)
    data['version'] = 2
    save(LOCAL/(key(cfg)+'.json'), data)
    return data

