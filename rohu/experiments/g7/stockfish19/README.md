# G7 direct calibration against Stockfish 19

**Use approximately 2,520 Elo at 10 seconds plus 100 ms per move on this machine.** This matches the longest tested clock and the earlier classical calibration clock. It supersedes the provisional 2,566 figure inferred through a different opponent. It is a performance estimate against nominal UCI settings. There is no established conversion to FIDE or chess-site ratings.

## Results

All 1,920 games passed replay, result and clock-accounting checks. Each row contains 480 games. Each clock starts with the indicated time per player and adds the increment after each move.

| Clock | Concurrent games | G7 W/D/L | Score | Elo | 95% interval | Flag losses G7 / SF |
|---|---:|---|---:|---:|---:|---:|
| [10 s + 100 ms](clock2.pgn) | 6 | 163/168/149 | 51.46% | **2519** | 2481-2557 | 1 / 1 |
| [2 s + 30 ms](clock1.pgn) | 6 | 121/160/199 | 41.88% | 2396 | 2356-2436 | 1 / 0 |
| [0.5 s + 8 ms](clock0.pgn) | 6 | 116/60/304 | 30.42% | 2245 | 2194-2294 | 109 / 0 |
| [0.5 s + 8 ms repeat](clock3.pgn) | 2 | 143/143/194 | 44.69% | 2432 | 2391-2472 | 0 / 0 |

The main 1,440-game schedule yielded 400 wins, 388 draws and 652 losses, a pooled performance of 2,388 (2,362-2,414). This average gives equal weight to all three clocks, including the run with severe time losses. For the same six-game concurrency, the long clock beat the medium one by an estimated 122 points (95% interval 66-179). The repeat was added after observing frequent time losses, so it is reported separately.

Reducing concurrency coincided with a 187-point improvement (125-250) on the shortest clock. The repeat used the same 240 opening pairs, settings, color order and executable hashes. It was run later under potentially different background load. The study cannot attribute the entire difference to CPU contention. Excluding all pairs with any flag would give 2,351, 2,397 and 2,516 in ascending clock order. This exclusion selects games by how they ended and is a sensitivity check only.

## Score by Stockfish setting

Each cell is G7's score across 80 games. A draw counts as half a point.

| UCI_Elo | 10 s + 100 ms | 2 s + 30 ms | 0.5 s + 8 ms | 0.5 s repeat |
|---|---:|---:|---:|---:|
| 2000 | 80.00% | 62.50% | 45.00% | 69.38% |
| 2200 | 64.38% | 58.75% | 36.25% | 61.25% |
| 2400 | 58.75% | 54.38% | 41.25% | 51.25% |
| 2600 | 49.38% | 32.50% | 23.75% | 40.63% |
| 2800 | 33.75% | 25.63% | 24.38% | 25.63% |
| 3000 | 22.50% | 17.50% | 11.88% | 20.00% |

## Interpretation and audit

The estimator solves for the rating R whose mean expected score across the six levels equals the observed score. For level L the expectation is `1 / (1 + 10^((L-R)/400))`. The observed curve is flatter than this formula implies. As a sensitivity check, estimating the slope too gives a 2,528 midpoint at the longest clock. Against the 2,600 setting alone G7 scored 23 wins, 33 draws and 24 losses. The full-panel estimate uses all six levels.

Intervals resample 40 complete opening pairs within each opponent level 50,000 times, keeping each opening paired across clocks. Resampling the 20 opening families instead gives 2,481-2,553 at the longest clock. The intervals capture opening and game sampling variation under the model. They omit systematic errors in the strength settings, hardware effects and uncertainty in the rating curve. [Stockfish 19's strength mapping](https://github.com/official-stockfish/Stockfish/blob/sf_19/src/search.h#L227-L245) approximates a computer-engine scale. Earlier Rohu 0.8 tests used Stockfish 17.1 and only 64 games. Subtracting those estimates cannot establish a head-to-head strength difference.

Stockfish 19 used UCI_LimitStrength, one thread and 8 MiB hash. G7 used the unchanged native executable and default 500 ms move ceiling. The 240 starts were sampled from the earlier G7 test book, 12 per family and two per level within each family. The schedule randomized pair order and which color G7 played first. The referee cleared tables each game, timed the full UCI position-to-bestmove exchange, allowed draw claims and adjudicated draws at 240 total plies. A predeclared machine-stall rule would replay a pair after any response over 30 seconds. No such replay occurred. Respectively 6, 44, 31 and 35 games hit the ply cap in PGNs 0 through 3.

[Detailed results](results.json) | [Main records](pairs.jsonl) | [Repeat records](two_workers/pairs.jsonl) | [Main hashes](manifest.json) | [Repeat hashes](two_workers/manifest.json)

In engines/g7, run [calibrate.py](../../../engines/g7/calibrate.py), [low_load.py](../../../engines/g7/low_load.py) and [calibration_report.py](../../../engines/g7/calibration_report.py) with the project Python environment. The runners resume recorded pairs. Use a fresh output directory in a separate working copy for a new experiment. Stockfish is the official Windows x86-64 universal release in build/sf19/stockfish. Clocked play and Stockfish's limited-strength move selection can vary between runs.
