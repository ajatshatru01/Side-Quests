"""Frozen, color-reversed, interleaved UCI tournament. One record per pair."""
import atexit
import hashlib
import json
import random
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import chess

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/'experiments/g7'
SUITE = json.loads((OUT/'openings.json').read_text())
BOOK = SUITE['test']
PATHS = {'G7':HERE/'Rohu-G7.exe','G6':HERE.parent/'g6-joint/Rohu-G6-Native.exe',
         'Classic':HERE.parent/'classic/rohu.exe'}
BASE, INC = 500, 8
LOG = OUT/'pairs.jsonl'


class Engine:
    def __init__(self,path):
        self.p = subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  text=True,bufsize=1)
        atexit.register(self.close)
        self.send('uci')
        self.name = self.read('id name ')[0][8:]
        self.read('uciok')

    def send(self,line):
        print(line,file=self.p.stdin,flush=True)

    def read(self,prefix):
        info = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError(self.p.poll())
            if line.startswith(prefix):
                return line.strip(),info
            info.append(line.strip())

    def reset(self):
        self.send('ucinewgame')
        self.send('isready')
        self.read('readyok')

    def close(self):
        if self.p.poll() is None:
            self.send('quit')
            self.p.wait(timeout=10)


def setup():
    global engines
    engines = {k:Engine(v) for k,v in PATHS.items()}


def play(names,line):
    for name in names:
        engines[name].reset()
    b = chess.Board()
    for move in line.split():
        b.push_uci(move)
    times,moves,spent,clocks = [],[],[0.,0.],[BASE,BASE]
    while True:
        outcome = b.outcome(claim_draw=True)
        if outcome:
            reason = outcome.termination.name
            score = .5 if outcome.winner is None else int(outcome.winner)
            break
        if b.ply()>=240:
            reason,score = 'cap',.5
            break
        j = int(not b.turn)
        engine = engines[names[j]]
        command = f'go wtime {int(clocks[0])} btime {int(clocks[1])} winc {INC} binc {INC}'
        pos = 'position startpos moves '+line+' '+' '.join(moves)
        start = time.perf_counter_ns()
        engine.send(pos)
        engine.send(command)
        reply,_ = engine.read('bestmove ')
        ms = (time.perf_counter_ns()-start)/1e6
        times.append(ms)
        spent[j]+=ms
        clocks[j]-=ms
        if clocks[j]<0:
            reason,score = 'flag',j
            break
        clocks[j]+=INC
        move = reply.split()[1]
        b.push_uci(move)
        moves.append(move)
    return dict(moves=' '.join(moves),reason=reason,score=score,ms=spent,times=times)


def pair(task):
    i,opp = task
    games = [play(names,BOOK[i]) for names in [('G7',opp),(opp,'G7')]]
    return dict(i=i,opp=opp,games=games,points=games[0]['score']+1-games[1]['score'])


def manifest():
    files = [*PATHS.values(),OUT/'openings.json',HERE/'voc.hpp',HERE/'main.cpp',Path(__file__)]
    return dict(base=BASE,inc=INC,workers=5,hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})


if __name__=='__main__':
    assert len(set(BOOK))==520
    m = OUT/'manifest.json'
    if not m.exists():
        m.write_text(json.dumps(manifest(),indent=2))
    assert manifest()==json.loads(m.read_text())
    tasks = [(i,k) for i in range(len(BOOK)) for k in ('G6','Classic')]
    random.Random(7291).shuffle(tasks)
    done = {(r['i'],r['opp']) for r in map(json.loads,LOG.open())} if LOG.exists() else set()
    tasks = [t for t in tasks if t not in done]
    with ProcessPoolExecutor(5,initializer=setup) as pool,LOG.open('a') as out:
        while tasks:
            again = []
            for r in pool.map(pair,tasks):
                # A single response over 2 seconds at this control indicates a machine stall.
                if any(max(g['times'])>2000 for g in r['games']):
                    with (OUT/'stalls.jsonl').open('a') as log:
                        print(json.dumps(r),file=log)
                    again.append((r['i'],r['opp']))
                else:
                    print(json.dumps(r,separators=(',',':')),file=out,flush=True)
            tasks = again
