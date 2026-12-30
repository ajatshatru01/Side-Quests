"""Run from a built Windows checkout. Research checks also require PyTorch."""
import argparse
from pathlib import Path
import subprocess
import sys

import chess
import chess.engine

ROOT = Path(__file__).resolve().parents[1]
ENGINES = ROOT / "engines"


def run(engine, script, *args):
    subprocess.run([sys.executable, script, *args], cwd=ENGINES / engine, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", action="store_true")
    args = parser.parse_args()
    classic = ENGINES / "classic" / "rohu.exe"
    run("classic", "tools/regression.py")
    run("g6", "verify.py")
    run("g7", "verify.py")
    run("g8", "smoke.py")
    for path in (classic, ENGINES / "g4/Rohu-G4.exe", ENGINES / "g5/Rohu-G5.exe"):
        engine = chess.engine.SimpleEngine.popen_uci(str(path))
        try:
            board = chess.Board()
            board.push_uci("e2e4")
            limit = chess.engine.Limit(depth=3) if path == classic else chess.engine.Limit(nodes=64)
            move = engine.play(board, limit).move
            if move not in board.legal_moves:
                raise ValueError(f"{path} returned {move}")
            print(engine.id["name"], move, flush=True)
        finally:
            engine.quit()
    for name in ("g4", "g5"):
        run(name, "report.py")
        run(name, "export.py")
        for filename in ("results.md", "games.pgn"):
            saved = ROOT / "experiments" / name / filename
            generated = ENGINES / name / "matches/replay" / filename
            if generated.read_text(encoding="utf-8") != saved.read_text(encoding="utf-8"):
                raise ValueError(f"Regenerated {name}/{filename} differs from the archive")
        print(name, "match audit passed", flush=True)
    if args.research:
        run("g4", "prepare.py", "--validation")
        run("g4", "verify.py")
        run("g5", "graph_test.py")
        run("g5", "verify.py")


if __name__ == "__main__":
    main()
