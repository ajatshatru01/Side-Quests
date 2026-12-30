# Local benchmark results

These are engineering checks on the development machine, using G8 against instrumented Study 02 G7 and the Study 04 opening book. They measure throughput and robustness. Reused openings, machine load and clock differences limit playing-strength comparisons.

| Clock per side | Workers | Games | Seconds | Games/min | Flags | Disposition |
|---|---:|---:|---:|---:|---:|---|
| 350 + 6 ms | 2 | 24 | 14.39 | 100.06 | 0 | Short pilot |
| 350 + 6 ms | 4 | 24 | 7.66 | 188.07 | 0 | Short pilot |
| 350 + 6 ms | 6 | 24 | 6.60 | 218.15 | 0 | Short pilot |
| 350 + 6 ms | 6 | 240 | 47.75 | 301.55 | 194 | Rejected before guard was added |
| 350 + 6 ms | 2 | 164 | 89.85 | 109.52 | 4 | Guard stopped run, independently audited |
| 500 + 8 ms | 2 | 240 | 190.83 | 75.46 | 1 | [Quick screen](quick-example.md), independently audited |
| 2000 + 30 ms | 4 | 24 | 39.80 | 36.18 | 0 | Full-clock smoke test, independently audited |
| 2000 + 30 ms | 4 | 96 | 157.96 | 36.46 | 0 | Full-clock calibration, pilot book |

The full-clock pilot suggests roughly 132 minutes for 4,800 games at four workers, excluding calibration and audit. This extrapolation assumes comparable game lengths and sustained throughput. Relative to a four-hour baseline it implies around 45% less elapsed time. A full run has not verified the projection. No matched measurement isolates referee overhead from parallelism. The 96-game calibration tested only four workers, so it does not establish the optimum. Automatic selection above two workers requires longer pilots after the six-worker failure.

The quick run scored 61 wins, 100 draws and 79 losses for G8. Its approximate pair-based 95% range of -55.5 to +2.9 Elo includes zero. One loss was on time. This is an exploratory screen and does not change the recommended engine.

## Offline benchmark

74,192 checkpoints loaded in 1.34 seconds on cache creation and 0.030 seconds from cache. The sweep evaluated 2,227 distinct thresholds in 0.034 seconds on the warm run. Times exclude Python startup. The native model reproduced the archived predictions on all 14,811 holdout rows.

At a 65% validation budget, the selected threshold was 0.1363804. It spent 63.34% of optional validation nodes and 62.83% on holdout. Holdout mean gain was 0.9262 utility units per eligible board versus 0.9855 for always continuing. That retains 94.0% of the measured additional gain. This is a proxy for shortlisting policies. It gives no direct estimate of Elo.

## Reproduction

From the Rohu directory, using the variables in the [guide](README.md), use fresh names for new trials.

~~~powershell
& $py $lab replay --budget 0.65
& $py $lab run screen-500 --jobs 2
& $py $lab audit screen-500
& $py $lab run full-clock-pilot --profile confirmation --games 24 --jobs 4
& $py $lab audit full-clock-pilot
& $py $lab calibrate --profile confirmation --candidates 4 --pairs 48
~~~

The original short pilots used 350 + 6 ms. The current guard stops invalid runs early. A four-game fixed-node smoke test also verified option handling, the inconclusive sequential cap and PGN export. Unit tests cover both likelihood boundaries, a flag abort, prefix replay, restart after interruption, configuration mismatch, checkmate and claimable threefold repetition.
