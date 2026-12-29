# Study 02 | Does G7 win more games by choosing when to think longer?

**H4 passed both prespecified criteria at 2 seconds plus 30 ms per move.** Adaptive G7 scored **51.80%** against the same engine with calibrated constant time scaling. That corresponds to **+12.53 Elo** [95% interval +6.01, +19.06]. It used **0.55% more wall time** and searched **1.02% fewer nodes**. The entire time-ratio interval stayed inside the planned 1% tolerance.

This is evidence for the deployed allocation policy at this clock. Both arms used the same graph, entropy features, predictor, move ordering and alpha-beta search. The result leaves the separate contributions of graph features and entropy unresolved.

[Execution plan](design.md) | [Frozen configuration](../../../experiments/study02/freeze.json) | [Numerical results](../../../experiments/study02/test-results.json) | [Pair table](../../../experiments/study02/test.csv) | [Games](../../../experiments/study02/test.pgn)

## Primary test

The treatment, A, applies the G7 prediction to the clock. The control, B, computes the same prediction but ignores it for time allocation. Its base allowance depends on remaining time and increment, with a fixed calibrated scale. Every opening was played twice with colors reversed. Each row of the pair table therefore contributes one independent resampling unit in the primary analysis.

| Prespecified criterion | Observed | Decision |
|---|---|---|
| Lower bound of the paired 95% score interval above 50% | 51.8021% [50.8646%, 52.7396%] | Pass |
| Entire paired 95% elapsed-time ratio interval inside [0.99, 1.01] | 1.005499 [1.003749, 1.007267] | Pass |

A won 1,289, drew 2,395 and lost 1,116. This is 2,486.5 points from 4,800 games, 86.5 points above parity. The exact two-sided paired sign-flip test gave **p = 0.0001941** under arm-label symmetry. The interval excludes zero Elo. Its lower bound is below the 10 Elo planning effect, so the data do not establish a minimum 10 Elo gain.

| A's points across both colors | 0 | 0.5 | 1 | 1.5 | 2 |
|---|---:|---:|---:|---:|---:|
| Number of opening pairs | 100 | 532 | 1,012 | 607 | 149 |

A won 756 opening pairs, tied 1,012 and lost 632. Its descriptive scores were 53.42% as White and 50.19% as Black. A played White in the first game of 1,207 pairs, B in 1,193. Each arm played exactly 2,400 games with each color.

**Robustness.** The primary analysis used 50,000 resamples of 2,400 intact pairs. Resampling the 40 whole prefix families instead yielded **+6.73 to +18.26 Elo**. A scored above parity in 28 families, exactly parity in two and below in ten. These descriptive counts are not separate significance tests. The observed pair-score standard deviation was 0.2352.

## How the clock was used

| Measured quantity | A, learned scaling | B, constant scaling |
|---|---:|---:|
| BaseScale in thousandths | 1000 | 1111 |
| VoCStrength | 300 | 0 |
| Total elapsed seconds | 14,038.294 | 13,961.517 |
| Mean elapsed seconds per game | 2.9246 | 2.9086 |
| Total nodes | 13,770,985,335 | 13,913,175,712 |
| Recorded replies | 267,513 | 267,446 |
| Forced replies bypassing search | 3,293 | 3,591 |
| Mean search target excluding forced moves | 65.61 ms | 66.01 ms |
| Mean learned multiplier before clock safeguards | 1.1399 | 1.0000 |
| Median wall time per reply | 49.18 ms | 51.11 ms |
| 90th percentile | 88.38 ms | 80.34 ms |
| 95th percentile | 100.87 ms | 88.63 ms |
| 99th percentile | 118.30 ms | 98.42 ms |
| Maximum | 245.26 ms | 262.02 ms |
| Time losses | 2 | 0 |

A spent about **16 ms more per game** on average. The time difference was measurable and within tolerance. The node ratio was **0.989780** [0.987556, 0.991997]. The treatment searched 142,190,377 fewer nodes in total. Node throughput, inference, search difficulty and the positions reached can all vary. The lower median and higher upper percentiles are consistent with redistributing effort. They cannot identify which individual decisions caused the wins.

The inference is limited to an approximate wall-time match. This was neither an exact time equalization nor a node-matched trial. The residual time difference, changes in positions reached and interaction with this opponent may contribute. The effect is relative to this G7 control only. Do not add it to G7's calibrated Stockfish rating or interpret it as a victory over classical Rohu.

## Pilot, freeze and execution

The [book](../../../experiments/study02/book.json) lists the 40 prefixes, all lines, opening scores, color order and hashes of the exclusion sources. All 2,520 pilot and evaluation starts were distinct and checked against 1,048,452 excluded position keys. The prefixes can recur across historical studies. Exact starts from missing historical logs cannot be ruled out. All starts passed a depth-four absolute 70 cp filter. This synthetic mix may differ from tournament opening books.

The disjoint timing pilot comprised 120 pairs (240 games), excluded from all primary results. For each block below, the ratio is A elapsed time divided by B elapsed time.

| Block | Pairs | B scale | A/B |
|---|---:|---:|---:|
| Lower calibration | 40 | 0.980 | 1.06147 |
| Upper calibration | 40 | 1.200 | 0.96043 |
| Validation | 40 | 1.101 | 1.01303 |

Fitting all pilot time differences against log scale yielded **1.111**. No evaluation observations entered calibration. The pilot recorded no time losses. The validation SD of 0.24645 implied approximately 2,304 pairs for 80% nominal power at 10 Elo under the protocol's normal approximation. We retained the requested 2,400. Both conditions and release G7 agreed on all 40 fixed-node decisions at 12,000 nodes.

The local freeze was recorded on 2026-12-29 at 08:23:23 UTC. Evaluation ran from 08:23:26 to 12:22:12 UTC with two simultaneous games, one search thread and 8 MiB hash per engine. The clock started at 2,000 ms with 30 ms credited after each timely reply. All 4,800 scheduled results were retained. Both binary variants used one study executable with extra telemetry. The release executable was untouched.

**Run log and deviations.** Before the freeze, a module-name collision stopped the initial launch before any evaluation game. The import order was corrected. At the user's request, a descriptive interim count was inspected after 4,038 recorded games. No interim significance test, retuning, stopping decision or sample-size change occurred. This was an internally frozen study with an interim look, not a blinded external preregistration.

A system suspension produced an elapsed-minus-awake gap of 38.31 s on each of two concurrent pairs (zero-based IDs 1321 and 1322). Both [interrupted records](../../../experiments/study02/suspended.jsonl.gz) were archived and replaced by complete reversed-color pairs according to the plan. Neither interrupted record contributes to the 4,800. Ordinary flags at IDs 792 and 793 were both losses for A and were retained.

| Termination | Games |
|---|---:|
| Checkmate | 2,403 |
| Threefold repetition | 2,244 |
| Insufficient material | 119 |
| 240-ply cap | 30 |
| Fifty-move rule | 2 |
| Time forfeit | 2 |

## Verification and replication

[Primary analysis](analysis.py) replayed legal moves from the assigned starts, reconstructed every clock from the nanosecond traces, verified target times, terminal outcomes and flags, and exported the PGN and pair table. The [separate audit](audit.py) checked frozen hashes, PGN headers against the raw scores, color assignments, CSV scores, time and node totals and recomputed the sign-flip probability using two exact binomial counts.

Run from the rohu directory using the project environment. The audit reads the archived files. The second command regenerates derived evaluation files in place.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py research\studies\02-clock\audit.py
& $py research\studies\02-clock\analysis.py test
```

[Raw pilot trace](../../../experiments/study02/pilot.jsonl.gz) | [Pilot fit](../../../experiments/study02/pilot.json) | [Pilot statistics](../../../experiments/study02/pilot-results.json) | [Raw evaluation trace](../../../experiments/study02/test.jsonl.gz) | [Trace schema](design.md)

For a new run, use a separate checkout with an empty experiments/study02 folder, the original training and exclusion corpora and the G6 research libraries. Build G7 normally first, then use [build.cmd](build.cmd), [openings.py](openings.py), [run.py](run.py), [analysis.py](analysis.py) with argument pilot, and [evaluation.py](evaluation.py), in that order. The original binary hash identifies this run. Rebuilding on different hardware can change hashes and clocked results.

## What to test next

The strongest remaining attribution question is whether graph-derived signals or explicit entropy improve the clock policy beyond cheaper predictors. Keep ordering fixed. Fit each predictor on the same grouped training folds, calibrate spending separately and test on unseen starts. A slower-clock replication would test transfer beyond this time control.

[Research index](../../README.md) | [Evidence register](../../history.md) | [Original protocol](../../protocols/02-clock.md)
