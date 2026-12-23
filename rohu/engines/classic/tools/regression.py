"""Run with python tools/regression.py [path-to-rohu]."""
from pathlib import Path
import subprocess
import re
import math
import sys
from unittest.mock import Mock, patch

from uci_match import UCIEngine, play_game, sprt_llr

exe = str(Path(sys.argv[1] if len(sys.argv) > 1 else "rohu.exe").resolve())
subprocess.run([exe, "--perft"], check=True, timeout=60)
engine = UCIEngine(exe)
try:
    engine.send("position startpos")
    original = engine.go(depth=4)
    assert "Hreply=" not in original[3]
    engine.set_option("UseShannon", True)
    engine.set_option("ShannonWeight", 0)
    assert engine.go(depth=4) == original
    engine.set_option("ShannonWeight", 15)
    _, _, _, info = engine.go(depth=4)
    bits, concentration = map(float, re.search(
        r"Hreply=([0-9.]+)bits concentration=([0-9.]+)", info).groups())
    # Every legal first move gives Black exactly twenty replies.
    assert 0 < bits <= math.log2(20)
    assert abs(concentration - (1 - bits / math.log2(20))) < .001
    candidates = int(re.search(r" k=(\d+)", info).group(1))
    reused, bounds = map(int, re.search(r"reused=(\d+) bounds=(\d+)", info).groups())
    assert reused == 20 * candidates and 0 < bounds < reused
    engine.set_option("UseIntervalEntropy", True)
    interval = engine.go(depth=4)[3]
    low, high = map(float, re.search(r"Hmin=([0-9.]+) Hmax=([0-9.]+)", interval).groups())
    assert 0 <= low <= bits <= high <= math.log2(20) + .001
    engine.set_option("UseSelectiveEntropy", True)
    assert "Hreply=" not in engine.go(depth=4)[3]
    engine.set_option("UseDynamicGraph", True)
    assert "graphChange=" in engine.go(depth=4)[3]
    engine.set_option("UseGraphTactics", True)
    engine.set_option("UseAdaptiveEntropy", True)
    engine.set_position("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", [])
    uncached = engine.go(depth=4)
    engine.set_option("UseIncrementalGraph", True)
    cached = engine.go(depth=4)
    assert cached[:3] == uncached[:3]
    assert re.sub(r" srcHits=\d+ graphHits=\d+", "", cached[3]) == uncached[3]
    assert "tactics=" in cached[3] and re.search(r"srcHits=[1-9]", cached[3])
    engine.send("position startpos")
    assert "Hgate=0.250" in engine.go(depth=3)[3]
    engine.send("go depth 1 wtime 300 btime 300")
    assert any("Hgate=0.450" in line for line in engine.wait_for("bestmove"))
    engine.set_position("7k/8/5K2/8/8/8/8/R7 w - - 0 1", [])
    assert "Hgate=0.350" in engine.go(depth=3)[3]
    for switch in ("UseIncrementalGraph", "UseGraphTactics", "UseAdaptiveEntropy"):
        engine.set_option(switch, False)
    engine.send("position startpos")
    engine.set_option("UseDynamicGraph", False)
    engine.set_option("UseSelectiveEntropy", False)
    engine.set_option("UseIntervalEntropy", False)
    engine.set_option("ReuseReplies", False)
    assert "reused=0 " in engine.go(depth=4)[3]
    engine.set_option("ReuseReplies", True)
    engine.set_option("UseGraphOrder", True)
    engine.set_option("UseGraphExtensions", True)
    engine.set_position("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", [])
    info = engine.go(depth=4)[3]
    assert re.search(r"ordered=[1-9]\d* extended=[1-9]", info), info
    engine.send("position startpos")
    engine.set_option("UseSoftmin", True)
    engine.set_option("SoftminJ", 2)
    assert "Hreply=" in engine.go(depth=4)[3]
    cycle = " g1f3 g8f6 f3g1 f6g8"
    for prefix in ("", " e2e4 e7e5"):
        for n in (1, 2):
            engine.send("position startpos moves" + prefix + cycle * n)
            assert engine.status()["rep"] == (n == 2)
    for clock in (0, 99):
        engine.set_position(f"7k/8/5KQ1/8/8/8/8/8 w - - {clock} 1", [])
        assert engine.go(depth=3)[:3] == ("g6g7", 30000, True)
    engine.set_position("7k/8/5K2/8/8/8/8/B7 w - - 0 1", [])
    assert engine.status()["insuff"] and engine.go(depth=2)[1] == 0
    engine.set_position("7k/8/5K2/8/8/8/7n/B7 w - - 0 1", [])
    assert not engine.status()["insuff"]
    engine.set_position("7k/5K2/6Q1/8/8/8/8/8 b - - 0 1", [])
    assert engine.go(depth=1)[0] == "0000"
finally:
    engine.close()

out = subprocess.check_output([exe], input="position startpos\ngo infinite\nisready\nstop\nquit\n",
                              timeout=5, text=True)
assert "readyok" in out.splitlines() and out.count("bestmove ") == 1 and "bestmove 0000" not in out
assert abs(sprt_llr([1.0], 0, 15)) < 1
white, black = Mock(), Mock()
white.status.return_value = dict(legal=20, rep=0, hmc=0, insuff=0, stm="w")
white.go.return_value = ("e2e4", 0, False, "")
with patch("uci_match.time.perf_counter", side_effect=[0, 0.011]):
    assert play_game(white, black, "", [], tc_ms=10, inc_ms=100) == (0, 0, "timeout")
print("Search, adjudication, clock and UCI regressions passed.")
