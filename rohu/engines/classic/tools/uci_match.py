#!/usr/bin/env python3
"""
Two-engine UCI game-pair match runner with SPRT (LLR) and Elo estimation.
Zero external dependencies — uses Rohu's exact `status` command for legal adjudication.
"""
import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

# Diverse 16-opening suite (balanced positions across major classical openings)
DEFAULT_OPENINGS = [
    ("e4 e5",       "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "e7e5"]),
    ("Sicilian",    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "c7c5", "g1f3", "d7d6"]),
    ("French",      "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "e7e6", "d2d4", "d7d5"]),
    ("Caro-Kann",   "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "c7c6", "d2d4", "d7d5"]),
    ("Ruy Lopez",   "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5"]),
    ("Italian",     "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4"]),
    ("QGD",         "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["d2d4", "d7d5", "c2c4", "e7e6"]),
    ("Slav",        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["d2d4", "d7d5", "c2c4", "c7c6"]),
    ("KID",         "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["d2d4", "g8f6", "c2c4", "g7g6"]),
    ("Nimzo-Indian","rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["d2d4", "g8f6", "c2c4", "e7e6", "b1c3", "f8b4"]),
    ("English",     "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["c2c4", "e7e5", "b1c3", "g8f6"]),
    ("Reti",        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["g1f3", "d7d5", "c2c4", "d5d4"]),
    ("Scandinavian","rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "d7d5", "e4d5", "d8d5"]),
    ("Pirc",        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["e2e4", "d7d6", "d2d4", "g8f6"]),
    ("Dutch",       "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["d2d4", "f7f5", "c2c4", "g8f6"]),
    ("Queen's Ind", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", ["d2d4", "g8f6", "c2c4", "e7e6", "g1f3", "b7b6"]),
]


class UCIEngine:
    def __init__(self, exe_path: str, options: dict | None = None):
        self.exe_path = exe_path
        self.proc = subprocess.Popen(
            [exe_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self.send("uci")
        self.wait_for("uciok")
        if options:
            for k, v in options.items():
                self.set_option(k, v)
        self.send("isready")
        self.wait_for("readyok")

    def send(self, line: str):
        assert self.proc.stdin is not None
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def readline(self) -> str:
        assert self.proc.stdout is not None
        return self.proc.stdout.readline().strip()

    def wait_for(self, token: str) -> list[str]:
        lines = []
        while True:
            line = self.readline()
            if not line:
                break
            lines.append(line)
            if line == token or line.startswith(token + " "):
                break
        return lines

    def set_option(self, name: str, value):
        if isinstance(value, bool):
            vstr = "true" if value else "false"
        else:
            vstr = str(value)
        self.send(f"setoption name {name} value {vstr}")

    def new_game(self):
        self.send("ucinewgame")
        self.send("isready")
        self.wait_for("readyok")

    def set_position(self, fen: str, moves: list[str]):
        cmd = f"position fen {fen}"
        if moves:
            cmd += " moves " + " ".join(moves)
        self.send(cmd)

    def status(self) -> dict:
        self.send("status")
        line = self.wait_for("status")[-1]
        out = {}
        for part in line.split()[1:]:
            if "=" in part:
                k, v = part.split("=", 1)
                out[k] = v if k == "stm" else int(v)
        return out

    def go(self, depth: int | None = None, movetime_ms: int | None = None,
           wtime_ms: int | None = None, btime_ms: int | None = None,
           winc_ms: int = 0, binc_ms: int = 0) -> tuple[str, int | None, bool, str]:
        if depth is not None:
            self.send(f"go depth {depth}")
        elif movetime_ms is not None:
            self.send(f"go movetime {movetime_ms}")
        else:
            self.send(f"go wtime {wtime_ms} btime {btime_ms} winc {winc_ms} binc {binc_ms}")

        score_cp = None
        is_mate = False
        telemetry = ""
        bestmove = "0000"

        while True:
            line = self.readline()
            if not line:
                break
            if line.startswith("info depth "):
                m_cp = re.search(r"score cp (-?\d+)", line)
                m_mt = re.search(r"score mate (-?\d+)", line)
                if m_cp:
                    score_cp = int(m_cp.group(1))
                    is_mate = False
                elif m_mt:
                    mv = int(m_mt.group(1))
                    score_cp = 30000 if mv > 0 else -30000
                    is_mate = True
            elif line.startswith("info string rohu"):
                telemetry = line
            elif line.startswith("bestmove "):
                bestmove = line.split()[1]
                break

        return bestmove, score_cp, is_mate, telemetry

    def close(self):
        try:
            self.send("quit")
            self.proc.wait(timeout=3)
        except Exception:
            self.proc.kill()


def elo_diff(score_rate: float) -> float:
    p = max(1e-5, min(1.0 - 1e-5, score_rate))
    return -400.0 * math.log10(1.0 / p - 1.0)


def elo_error_95(scores: list[float]) -> float:
    # Each observation is one opening, averaged across colors and repeats.
    if len(scores) < 2 or min(scores) == max(scores):
        return float("inf")
    mu = statistics.mean(scores)
    se = statistics.stdev(scores) / math.sqrt(len(scores))
    return (elo_diff(mu + 1.96 * se) - elo_diff(mu - 1.96 * se)) / 2


def sprt_llr(scores: list[float], elo0: float, elo1: float) -> float:
    """Conservative fractional Bernoulli log ratio for bounded pair scores.

    Each pair contributes at most one observation. Convexity bounds the
    expected likelihood ratio by one under the null mean, even with draws.
    """
    p0 = 1 / (1 + 10 ** (-elo0 / 400))
    p1 = 1 / (1 + 10 ** (-elo1 / 400))
    return sum(x * math.log(p1 / p0) + (1 - x) * math.log((1 - p1) / (1 - p0))
               for x in scores)


def play_game(eng_w: UCIEngine, eng_b: UCIEngine, fen: str, opening_moves: list[str],
              depth_w: int | None = None, depth_b: int | None = None,
              movetime_ms: int | None = None,
              tc_ms: int | None = None, inc_ms: int = 0,
              max_plies: int = 180) -> tuple[float, int, str]:
    """Returns (white_score, plies_played, reason)."""
    eng_w.new_game()
    eng_b.new_game()
    moves = list(opening_moves)

    wtime = tc_ms if tc_ms is not None else 0
    btime = tc_ms if tc_ms is not None else 0
    resign_w = 0
    resign_b = 0

    for _ in range(max_plies):
        eng_w.set_position(fen, moves)
        st = eng_w.status()
        if st["legal"] == 0:
            if st["check"]:
                return (0.0 if st["stm"] == "w" else 1.0), len(moves), "checkmate"
            return 0.5, len(moves), "stalemate"
        if st["rep"] or st["hmc"] >= 100 or st["insuff"]:
            return 0.5, len(moves), "draw"

        side = st["stm"]
        mover = eng_w if side == "w" else eng_b
        mover.set_position(fen, moves)
        cur_depth = depth_w if side == "w" else depth_b

        t0 = time.perf_counter()
        bm, score_cp, _is_mate, _tele = mover.go(
            depth=cur_depth,
            movetime_ms=movetime_ms,
            wtime_ms=math.ceil(wtime) if tc_ms is not None else None,
            btime_ms=math.ceil(btime) if tc_ms is not None else None,
            winc_ms=inc_ms,
            binc_ms=inc_ms,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if tc_ms is not None:
            if elapsed_ms >= (wtime if side == "w" else btime):
                return (0.0 if side == "w" else 1.0), len(moves), "timeout"
            if side == "w":
                wtime += inc_ms - elapsed_ms
            else:
                btime += inc_ms - elapsed_ms

        if bm == "0000":
            return (0.0 if side == "w" else 1.0), len(moves), "nomove"

        if score_cp is not None:
            sc_w = score_cp if side == "w" else -score_cp
            if sc_w >= 900:
                resign_w += 1
                resign_b = 0
                if resign_w >= 6:
                    return 1.0, len(moves), "adjudicated_w"
            elif sc_w <= -900:
                resign_b += 1
                resign_w = 0
                if resign_b >= 6:
                    return 0.0, len(moves), "adjudicated_b"
            else:
                resign_w = 0
                resign_b = 0

        moves.append(bm)

    return 0.5, len(moves), "max_plies"


def run_match(exe_a: str, exe_b: str, opts_a: dict, opts_b: dict,
              pairs: int = 8, depth: int | None = 5,
              depth_a: int | None = None, depth_b: int | None = None,
              movetime_ms: int | None = None,
              tc_ms: int | None = None, inc_ms: int = 0,
              openings=None, elo0: float = 0.0, elo1: float = 15.0,
              alpha: float = 0.05, beta: float = 0.05,
              use_sprt: bool = False, verbose: bool = True) -> dict:
    openings = openings or DEFAULT_OPENINGS
    if pairs < 1:
        raise ValueError("Need at least one opening pair")
    if use_sprt and len({(fen, tuple(moves)) for _, fen, moves in openings[:pairs]}) < pairs:
        raise ValueError("Sequential testing requires a distinct opening for every pair")
    if tc_ms is not None or movetime_ms is not None:
        depth = depth_a = depth_b = None
    eff_da = depth_a if depth_a is not None else depth
    eff_db = depth_b if depth_b is not None else depth

    eng_a = UCIEngine(exe_a, opts_a)
    eng_b = UCIEngine(exe_b, opts_b)

    w = d = l = 0
    bound_lo = math.log(beta)
    bound_hi = -math.log(alpha)
    sprt_status = "running" if use_sprt else "DISABLED"
    by_opening = {}
    timeouts = 0

    try:
        for i in range(pairs):
            name, fen, omoves = openings[i % len(openings)]
            # Game 1: A plays White, B plays Black
            sc1, plies1, r1 = play_game(
                eng_a, eng_b, fen, omoves,
                depth_w=eff_da, depth_b=eff_db,
                movetime_ms=movetime_ms, tc_ms=tc_ms, inc_ms=inc_ms,
            )
            if sc1 == 1.0:
                w += 1
            elif sc1 == 0.0:
                l += 1
            else:
                d += 1

            # Game 2: B plays White, A plays Black (color-reversed duplicate opening)
            sc2, plies2, r2 = play_game(
                eng_b, eng_a, fen, omoves,
                depth_w=eff_db, depth_b=eff_da,
                movetime_ms=movetime_ms, tc_ms=tc_ms, inc_ms=inc_ms,
            )
            if sc2 == 0.0:
                w += 1
            elif sc2 == 1.0:
                l += 1
            else:
                d += 1

            timeouts += (r1 == "timeout") + (r2 == "timeout")
            key = (fen, tuple(omoves))
            by_opening.setdefault(key, []).append((sc1 + 1 - sc2) / 2)
            scores = [statistics.mean(group) for group in by_opening.values()]
            total = w + d + l
            sr = (w + 0.5 * d) / total
            llr = sprt_llr(scores, elo0, elo1)
            if verbose:
                print(
                    f"[pair {i+1:3d}/{pairs}] {name:12s} "
                    f"g1={sc1:.1f}({r1},{plies1}) g2={1-sc2:.1f}({r2},{plies2}) | "
                    f"A W/D/L={w}/{d}/{l} score={sr:.3f} elo={elo_diff(sr):+.1f} LLR={llr:+.2f}",
                    flush=True,
                )

            if use_sprt:
                if llr >= bound_hi:
                    sprt_status = "H1_ACCEPTED"
                    break
                if llr <= bound_lo:
                    sprt_status = "H0_ACCEPTED"
                    break
    finally:
        eng_a.close()
        eng_b.close()

    total = w + d + l
    sr = (w + 0.5 * d) / total if total else 0.5
    elo = elo_diff(sr)
    err = elo_error_95(scores) if len(scores) == pairs or use_sprt else float("inf")
    llr = sprt_llr(scores, elo0, elo1)
    if sprt_status == "running":
        sprt_status = "INCONCLUSIVE"

    return {
        "unique_openings": len(scores), "timeouts": timeouts,
        "wins": w, "draws": d, "losses": l, "games": total,
        "score_rate": round(sr, 4),
        "elo": round(elo, 2),
        "elo_err95": round(err, 2) if math.isfinite(err) else None,
        "llr": round(llr, 3),
        "sprt_bounds": [round(bound_lo, 3), round(bound_hi, 3)],
        "sprt_status": sprt_status,
    }


def parse_opts(items: list[str] | None) -> dict:
    opts = {}
    for item in items or []:
        if "=" not in item:
            continue
        k, v = item.split("=", 1)
        if v.lower() in ("true", "false"):
            opts[k] = v.lower() == "true"
        else:
            try:
                opts[k] = int(v)
            except ValueError:
                opts[k] = v
    return opts


def main():
    ap = argparse.ArgumentParser(description="Two-engine UCI game-pair & SPRT match runner")
    ap.add_argument("--engine-a", default=str(Path(__file__).resolve().parent.parent / "rohu.exe"))
    ap.add_argument("--engine-b", default=None)
    ap.add_argument("--opts-a", nargs="*", help="key=value UCI options for Engine A")
    ap.add_argument("--opts-b", nargs="*", help="key=value UCI options for Engine B")
    ap.add_argument("--pairs", type=int, default=8)
    ap.add_argument("--depth", type=int, default=None)
    ap.add_argument("--movetime", type=int, default=None)
    ap.add_argument("--elo0", type=float, default=0.0)
    ap.add_argument("--elo1", type=float, default=15.0)
    ap.add_argument("--sprt", action="store_true")
    ap.add_argument("--out", default=None, help="Optional JSON summary output path")
    args = ap.parse_args()

    exe_b = args.engine_b or args.engine_a
    depth = args.depth if (args.depth is not None or args.movetime is not None) else 4
    res = run_match(
        args.engine_a, exe_b,
        parse_opts(args.opts_a), parse_opts(args.opts_b),
        pairs=args.pairs, depth=depth, movetime_ms=args.movetime,
        elo0=args.elo0, elo1=args.elo1, use_sprt=args.sprt,
    )
    print("\nSummary:", json.dumps(res, indent=2))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
