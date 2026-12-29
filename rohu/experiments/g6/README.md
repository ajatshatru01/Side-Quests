# Rohu G6 research review and pilot results

**Use Hybrid for play.** It substantially outscored G5 in this short test. Most of that difference could come from classical tactical search. The experiment that isolated entropy in clock allocation returned a point estimate below 50% with substantial uncertainty.

## 144 games, replayed and checked

Each row scores the first player. Opening colors reverse within each pair. Intervals are descriptive 95% percentiles from 50,000 resamples of complete opening pairs. These small, hand-picked samples share openings across rows. Some runs overlapped other CPU work. No time forfeits or 240-ply adjudications occurred. These are exploratory comparisons without a multiple-testing adjustment or sequential stopping decision.

| PGN | Budget | W / D / L | Score | Pair bootstrap interval |
|---|---|---|---|---|
| [Hybrid vs G5](hybrid-g5.pgn) | 20 ms requested per move | 15 / 1 / 0 | 96.9% | 90.6–100% |
| [Hybrid vs internal Classic](hybrid-classic.pgn) | 1 s + 15 ms | 10 / 15 / 7 | 54.7% | 42.2–67.2% |
| [Hybrid vs Hybrid with Entropy=0](entropy.pgn) | 1 s + 15 ms | 6 / 17 / 9 | 45.3% | 34.4–56.3% |
| [A0 vs G5](a0-g5.pgn) | 48 simulations | 7 / 19 / 6 | 51.6% | 40.6–60.9% |
| [A2 vs A0](a2-a0.pgn) | 48 simulations | 3 / 20 / 9 | 40.6% | 32.8–48.4% |

The first row uses eight openings and fixed movetime, so adaptive clock allocation is bypassed. Both programs reserve 5 ms. The other rows use 16 openings. The entropy ablation leaves the policy, graph, disagreement and risk unchanged. A2 modifies all three contributions to exploration together. Its result does not identify entropy alone as the cause. A0 vs G5 changes the estimator, target scale, FPU and selection rule together.

[Reproduction commands and mode definitions](../../engines/g6/README.md) · [Match runner](../../engines/g6/match.py) · [PGN audit and statistics](../../engines/g6/report.py)

## What was learned from the G5 archive

The two supplied documents correctly distinguish predicting a large change in evaluation from deciding where another unit of computation helps. The historical G5 model used tanh(cp/360) and a change threshold of 0.18. G6 uses tanh(cp/800), equivalent to centering the proposed logistic transform, with threshold 0.24 in centered units. This is a difference of 0.12 on the logistic scale. The scale is a score proxy without outcome calibration. MSE, risk prevalence and Brier scores across those definitions are not directly comparable.

G5's archived uncertainty rows contain evaluations at 160 and 4,000 teacher nodes. After deduplication by the first four FEN fields, a deterministic split gave 14,446 training rows, 1,554 for temperature calibration and 2,194 from the original held-out partition for testing. The test partition has been used in earlier development. Calibration rows are position-separated and can share openings with training.

| Measurement | G6 |
|---|---|
| Temperature | 1.17549 |
| Mean value MSE against transformed deep evaluation | 0.04615 |
| Risk Brier score vs training prevalence predictor | 0.05108 vs 0.05171 |
| Ten equal-count bins, expected calibration error | 0.01882 |
| Observed positive fraction from lowest to highest predicted risk quartile | 1.64%, 3.10%, 4.56%, 12.59% |
| Q4 / Q1 lift | 7.68× |

The model separates extremes but improves average probability error only modestly. The mean training risk was about 6%, well below the specification's assumed 12–18%. Reusing thresholds such as 0.22 for an extension may trigger very few extensions.

[Fresh-tree timing](../../engines/g6/benchmark.py) interleaved both orders twice per position across 32 validation boards. Median elapsed milliseconds were 8.79 for G5 and 8.68 for G6 A0 at 48 simulations, then 88.14 and 91.36 at 512. The builds use different floating-point optimization flags, the search paths can diverge and the adapter costs are included. This measures delivered runtime. It cannot isolate the cost of a head. There is no evidence here for a substantial speed gain from sharing the encoder.

## Literature and design decisions

- [Rigaux and Kashima](https://arxiv.org/abs/2410.23753) give a chess-specific basis for learning from edge features. Their abstract describes rapid fine-tuning for transfer between board sizes. The compendium's stronger zero-shot claim is unnecessary for this design.
- [Fragility](https://arxiv.org/abs/2410.02333) and [strategic tension](https://arxiv.org/abs/2508.13213) motivate graph descriptions of tactical pressure. A graph statistic alone cannot tell us which side benefits. Hybrid leaves the final score to tactical search. [Neural MoveMap](https://pradu.us/old/Nov27_2008/Buzz/research/parallel/movemap_heuristic.pdf) provides precedent for combining learned move ordering with existing chess heuristics.
- [Randomized prior functions](https://arxiv.org/abs/1806.03335) motivate the frozen prior networks. Agreement on shared features can still mask shared errors. The Jensen gap measures disagreement under a binary-score model. It is not an estimate of how much a particular simulation will improve the move.
- [Dynamic Simulation MCTS](https://arxiv.org/abs/2012.07910) studies stopping in Go and NoGo. The distinction between decision changes and score changes matters here. A large evaluation swing can leave the best move unchanged. [Variance-aware tree policies](https://arxiv.org/abs/2512.21648) motivate A4a as a separate control. The G6 implementations follow the supplied experimental formulas with documented initialization choices.
- The proposed variance-based log ratio uses two sample moments and can degenerate with tiny samples. Treat it as an approximation. These pilots report pair counts and bootstrap intervals. They do not certify an Elo gain, priority claim or statistically validated A5 combination.

## Highest-value follow-up

For a direct test of allocation, freeze a separate opening book and save the best move at 48, 128, 256, 512 and 1,024 simulations. Evaluate the chosen moves under the same independent deep teacher budget, including the earlier choice when it changes. Estimate the reduction in regret per extra millisecond conditional on H, I, R and the visit gap. Use held-out opening families to check whether a learned allocator beats uniform time. Compare at a common game clock and record realized time and visits. The supplied two-score rows alone cannot yield chosen-move centipawn loss. No deep move-loss audit, full joint retraining, SPSA tuning or powered tournament was conducted here.
