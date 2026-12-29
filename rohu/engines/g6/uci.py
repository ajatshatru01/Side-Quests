"""Rohu G6 UCI and single-threaded native search adapter."""
import ctypes as ct
import json
import sys
import threading
import time
from pathlib import Path

import chess
import numpy as np

ROOT = Path(__file__).resolve().parent
MODES = ('Hybrid', 'A0', 'A1', 'A2', 'A3', 'A4a', 'A4b', 'Classic')
# Order matches Config in search.cpp. Fractional controls use thousandths.
OPTIONS = dict(Order=(9000, 0, 50000), CPuct=(1650, 100, 5000), FPU=(250, 0, 1000),
               Entropy=(350, -1000, 1000), Gain=(150, -1000, 1000),
               Risk=(500, -1000, 1500), Kappa=(2000, 0, 4000), Gamma=(1000, 0, 2000))
lib = ct.CDLL(str(ROOT/'rohu6.dll'))
P = ct.c_void_p
lib.run6.argtypes = [P, ct.c_char_p, ct.c_char_p, P, P, P]
lib.create_tree.restype = P
lib.destroy_tree.argtypes = [P]
for func in (lib.initialize, lib.reset6, lib.cancel3, lib.destroy_tree):
    func.restype = None
lib.initialize()
model = np.concatenate([np.fromfile(ROOT.parent/'g5/g5.bin', np.float32, count=48881),
                        np.fromfile(ROOT/'heads.f32', np.float32)])
if len(model) != 48881+296+10*4705 or not np.isfinite(model).all() or min(model[48205:48881]) <= 0:
    raise ValueError("Invalid G6 weights")


class Engine:
    def __init__(self, mode='Hybrid', joint=False):
        self.mode = mode
        self.params = {key: val[0] for key, val in OPTIONS.items()}
        self.joint = joint
        self.weights = model
        if joint:
            self.weights = np.fromfile(ROOT/'joint.f32',np.float32)
            if (self.weights.shape!=model.shape or not np.isfinite(self.weights).all()
                    or min(self.weights[48205:48881])<=0 or min(self.weights[[48881,48883]])<=0):
                raise ValueError('Invalid joint weights')
            preset = json.loads((ROOT.parents[1]/'experiments/g6-joint/tuned.json').read_text())
            if set(preset)!={'Order','Entropy','Gain','Risk'} or not all(
                    isinstance(v,int) and OPTIONS[k][1]<=v<=OPTIONS[k][2] for k,v in preset.items()):
                raise ValueError('Invalid SPSA preset')
            self.params.update(preset)
        self.average = 0
        self.tree = None
        self.reset()

    def reset(self):
        if self.tree:
            lib.destroy_tree(self.tree)
        self.tree = lib.create_tree()
        self.balance = 0
        lib.reset6()

    def close(self):
        if self.tree:
            lib.destroy_tree(self.tree)
            self.tree = None

    def play(self, b, **limits):
        if not b.is_valid():
            raise ValueError('invalid position')
        side = 'w' if b.turn else 'b'
        ms = left = -1
        if 'movetime' in limits:
            ms = max(1, limits['movetime']-5)
        elif side+'time' in limits:
            left = max(0, limits[side+'time']-(0 if self.joint else 10))
            horizon = max(1, limits.get('movestogo', 30 if self.joint else max(15, 40-b.ply()/2)))
            ms = max(1, int(left/horizon+(.75 if self.joint else .8)*limits.get(side+'inc', 0)))
        classical = self.mode in ('Hybrid', 'Classic')
        default = (0 if classical else 100000) if ms >= 0 or 'infinite' in limits else (
            (0 if 'depth' in limits else 50000) if classical else 256)
        nodes = max(1, min(limits['nodes'], 2000000000 if classical else 100000)) if 'nodes' in limits else default
        bank = -1
        if self.mode == 'A3' and self.average and not limits:
            nodes = self.average
            bank = self.balance+3*nodes
        cfg = np.array([MODES.index(self.mode), nodes, max(1,min(96,limits.get('depth',96))),
                        ms, left, bank, *self.params.values()], np.int32)
        stats = np.zeros(16, np.float32)
        history = ' '.join(m.uci() for m in b.move_stack)
        code = lib.run6(self.tree, b.root().fen(en_passant='fen').encode(), history.encode(),
                        self.weights.ctypes.data, cfg.ctypes.data, stats.ctypes.data)
        if code < 0:
            raise ValueError('invalid move history')
        if bank >= 0:
            self.balance = max(-3*nodes,min(5*nodes,self.balance+nodes-int(stats[4])))
        move = chess.Move(code%64, code//64%64, code//4096 or None) if code else chess.Move.null()
        if not move and not b.is_game_over():
            move = next(iter(b.legal_moves))
        return move, stats


def main(joint=False):
    engine = Engine(joint=joint)
    defaults = engine.params.copy()
    board = chess.Board()
    stop = threading.Event()
    worker = None

    def run(b, limits):
        start = time.monotonic()
        try:
            move, s = engine.play(b, **limits)
            if 'infinite' in limits:
                stop.wait()
            print(f'info string G6 mode={engine.mode} entropy={s[2]:.5f} gain={s[10]:.7f} '
                  f'risk={s[14]:.6f} value={s[0]:.6f} error={s[3]:.6f} multiplier={s[6]:.3f} '
                  f'reused={int(s[9])} bank={engine.balance}')
            elapsed = int(1000*(time.monotonic()-start))
            score = f' score cp {int(s[7])}' if engine.mode in ('Hybrid','Classic') else ''
            if score and abs(s[7]) >= 30000:
                distance = (31001-abs(int(s[7])))//2
                score = f' score mate {distance if s[7]>0 else -distance}'
            print(f'info depth {int(s[5])} nodes {int(s[4])} time {elapsed}{score} pv {move}')
            print('bestmove', move, flush=True)
        except Exception as exc:
            print('info string', exc)
            print('bestmove 0000', flush=True)

    for line in sys.stdin:
        args = line.split()
        if not args:
            continue
        cmd = args[0]
        if cmd == 'isready':
            print('readyok', flush=True)
            continue
        if worker:
            stop.set()
            lib.cancel3(1)
            worker.join()
            worker = None
        if cmd == 'quit':
            break
        try:
            if cmd == 'uci':
                print('id name Rohu G6'+(' Joint' if joint else '')+'\nid author Rohu Project')
                print('option name Mode type combo default Hybrid var '+' var '.join(MODES))
                print('option name BankAverage type spin default 0 min 0 max 4096')
                for key,(_,lo,hi) in OPTIONS.items():
                    print(f'option name {key} type spin default {defaults[key]} min {lo} max {hi}')
                print('uciok',flush=True)
            elif cmd == 'ucinewgame':
                engine.reset()
                board = chess.Board()
            elif cmd == 'setoption':
                name, val = args[2],args[4]
                if name == 'Mode' and val in MODES:
                    engine.mode = val
                elif name == 'BankAverage':
                    engine.average = max(0,min(4096,int(val)))
                elif name in OPTIONS:
                    _,lo,hi = OPTIONS[name]
                    engine.params[name] = max(lo,min(hi,int(val)))
                engine.reset()
            elif cmd == 'position':
                mark = args.index('moves') if 'moves' in args else len(args)
                b = chess.Board() if args[1]=='startpos' else chess.Board(' '.join(args[2:mark]))
                if not b.is_valid():
                    raise ValueError('invalid FEN')
                for move in args[mark+1:]:
                    b.push_uci(move)
                board = b
            elif cmd == 'go':
                limits = {key:int(args[i+1]) for i,key in enumerate(args[:-1]) if args[i+1].isdigit()}
                if 'infinite' in args:
                    limits['infinite'] = 1
                stop.clear()
                lib.cancel3(0)
                worker = threading.Thread(target=run,args=(board.copy(),limits))
                worker.start()
        except (IndexError,ValueError) as exc:
            print('info string',exc,flush=True)
    if worker:
        stop.set()
        lib.cancel3(1)
        worker.join()
    engine.close()


if __name__ == '__main__':
    main()
