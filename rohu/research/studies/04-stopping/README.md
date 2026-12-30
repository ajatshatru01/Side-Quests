# Study 04 | Can Rohu learn when to stop thinking?

**G8 Experimental learned to recognize changes in search behavior, but did not beat G7.** In 4,800 games at 2 seconds plus 30 ms per move, G8 scored **49.78%**. Estimated relative strength was **-1.52 Elo** with a paired 95% interval of **-7.67 to +4.71**. Aggregate wall time met the planned matching criterion. Keep G7 as the playing baseline.

[Design before evaluation](design.md) | [Research and methods](methods.md) | [Training results](../../../experiments/study04/training.json) | [Frozen match manifest](../../../experiments/study04/freeze.json) | [Match results](../../../experiments/study04/test-results.json)

## What changed

G7 evaluates the board graph once, uses the resulting policy to guide root ordering and predicts a time budget before starting search. It normally stops at a completed depth once half that budget has elapsed. G8 keeps G7's starting estimate, classical search and hard deadline. After each eligible completed iteration it predicts the value of attempting another one. A learned soft deadline can stop the search earlier or allow more time.

The new monitor measures which root branches consumed the work, whether that distribution concentrated or shifted, whether the best move changed and whether its evaluation stabilized. A 40-tree regression model predicts the signed utility gain. The [native implementation](../../../engines/g8/stopping.hpp) uses an engineered mapping from that estimate to a threshold. Stockfish served as an offline judge only. The experiment did not learn an optimal policy over future moves.

## What did the extra information tell us?

The training data contain 74,192 eligible checkpoints from 19,152 traced positions. A position can contribute several checkpoints or none. The prefix split kept validation and test families outside the new estimator's training set.

| Partition | Boards with checkpoints | Checkpoints | Move changes | Improved | Worsened |
|---|---:|---:|---:|---:|---:|
| Train | 11,328 | 44,648 | 6,289 | 3,587 | 2,584 |
| Validation | 3,784 | 14,733 | 2,120 | 1,223 | 871 |
| Test | 3,774 | 14,811 | 2,104 | 1,188 | 883 |

Of the held-out move changes, 33 produced equal teacher scores. At the other 12,707 checkpoints the returned move stayed the same. This is why willingness to switch and the value of switching require separate tests.

| Held-out feature set | Change log loss, bits | Signed-gain MSE | Observed gain, lowest predicted quarter | Highest quarter |
|---|---:|---:|---:|---:|
| Starting signals plus depth and nodes | 0.54296 | 13.10059 | 0.0595 | 0.4983 |
| Add stability, drift, cost and leader share | 0.51778 | 13.08292 | 0.0495 | 0.5888 |
| Add dynamic entropy and divergence | **0.51638** | 13.08346 | 0.0458 | 0.6335 |

All uncertainty intervals below resample entire held-out opening groups 20,000 times. Log loss and MSE are lower when predictions are better. These secondary intervals are descriptive and unadjusted.

- Compared with the starting features, the complete model saved **0.02657 bits** per change prediction [0.02220, 0.03124]. Compared with the stability features alone, it saved **0.00140 bits** [0.00045, 0.00237]. The extra predictive information specific to the entropy and divergence bundle was small.
- For signed improvement, adding the bundle reduced MSE by **-0.00053** [-0.00382, 0.00276]. There was no reliable incremental gain. Even the full comparison against starting features was inconclusive at +0.01713 [-0.00161, 0.03631].
- The full model ranked checkpoints with observed gains of 0.046, 0.142, 0.183 and 0.634 across quarters. Their next attempts averaged 17,701, 18,577, 17,160 and 15,004 nodes. These are descriptive groups with unequal cost, not a budget-matched intervention.
- Inspection of the [exported model](../../../engines/g8/model.hpp) shows seven splits on Jensen-Shannon divergence and one on current effort entropy. Neither entropy decline nor decline per 1,000 nodes appeared directly. Split counts are not estimates of causal impact. The predictive information metric comes from separate move-change classifiers. The live engine runs only the signed regression model.

## Controlled game results

Two simultaneous games ran with a single search thread, 8 MiB hash and the same graph and root parameters per engine. The G7 control was the Study 02 native instrumented binary with its standard base scale and learned root modulation enabled. Colors reversed within each of 2,400 opening pairs. Scope is the tested configuration and opening mix.

| Criterion frozen before evaluation | Result | Decision |
|---|---|---|
| Entire paired 95% time ratio interval inside [0.99, 1.01] | 0.99672 [0.99546, 0.99797] | Passed |
| Paired score interval entirely above 50% | 49.781% [48.896%, 50.677%] | Failed |

G8 earned 2,389.5 points, with **1,155 wins, 2,469 draws and 1,176 losses**. The exact two-sided paired sign-flip probability was 0.6484. Pair totals at 0, 0.5, 1, 1.5 and 2 points occurred 104, 561, 1,086, 550 and 99 times. The family bootstrap gave [-6.80, +3.91] Elo. G8 was above parity in 16 opening families, even in three and below in 21. Both bootstrap analyses used 50,000 resamples.

The data do not establish a G8 advantage or a G7 advantage. The upper primary bound is below a 10 Elo gain. This is not an absolute rating estimate or a test against classical Rohu. Study 02 tested G7's initial allocation against a constant. The current study asks whether adapting again during search improves on G7.

| Resource or behavior | G8 | G7 |
|---|---:|---:|
| Total seconds | 13,954.12 | 14,000.05 |
| Total nodes | 20,184,743,327 | 20,583,546,473 |
| Timed replies including forced moves | 269,651 | 269,653 |
| Forced replies | 3,540 | 3,392 |
| Average reported completed depth excluding forced moves | 8.359 | 8.435 |
| Median wall time | 48.24 ms | 48.87 ms |
| 90th percentile | 91.45 ms | 87.30 ms |
| 95th percentile | 103.59 ms | 99.88 ms |
| 99th percentile | 119.16 ms | 117.24 ms |
| Maximum | 245.38 ms | 314.27 ms |
| Time forfeits | 0 | 0 |

G8 used 0.33% less wall time and searched 1.94% fewer nodes. The node ratio was 0.98063 [0.97907, 0.98218]. Its median reply was slightly quicker but its 95th percentile was slower. The comparison charges monitoring and communication overhead to each engine. Different trajectories and search costs prevent identifying the node difference as pure monitoring overhead.

Terminations were 2,331 checkmates, 2,318 threefold repetitions, 121 insufficient-material draws, 15 ply caps, 11 fifty-move draws and four stalemates.

## Why might predictive information fail to improve play?

The learned threshold ended 174,899 of 266,111 non-forced G8 replies. Other exits include the hard deadline, mates and fallback behavior. A [post hoc trace check](diagnostics.py) retained 257,765 final checkpoints with a comparable depth, positive work and at least 10 ms of target time.

- At 129,082 of these checkpoints (50.1%), cumulative work already exceeded the training limit of 50,000 nodes. Another 1,656 were below 1,000. This is a mismatch in the distribution of **final** checkpoints. Earlier checkpoints were not all logged in the match.
- The final soft deadline was below G7's half-budget rule 159,414 times, above it 90,737 times and unchanged 7,614 times. Actual end-to-end time was below that half-budget at 15,880 learned breaks. The engine checks only at iteration boundaries. A lower threshold can arrive too late to change which depth finishes.
- In 82,800 comparable replies the engine accumulated additional work without finishing another iteration. Such tails accounted for 25.57% of nodes in the comparable G8 sample. The search may retain useful table entries, and the G7 control did not record equivalent tails. This cannot be interpreted as 25.57% wasted or as an excess over G7.

These observations suggest a follow-up that predicts the probability of finishing the next depth before the hard deadline alongside its expected benefit. Train on clocked positions with warm search tables, extend the node range, and log matching per-depth traces for both arms. Test against the same G7 baseline on new openings.

## Integrity and reproducibility

The 240-game pilot used 120 separate pairs. StopScale settings 800, 1,200 and 1,148 produced G8/G7 time ratios of 0.88518, 1.01318 and 0.99256. Refitting on all pilot elapsed differences selected **1,161**. This value became the executable default before evaluation. No pilot game enters the 4,800.

The generator excluded 1,089,276 position keys and selected new starts across 40 existing prefixes. The local manifest was frozen at 09:24:14 UTC on 30 December 2026. The first worker startup failed before recording a game. A restart used the unchanged freeze and completed all scheduled pairs. No host suspensions, discarded evaluation pairs or time forfeits occurred. The recorded games ran from 09:24 to 13:20 UTC. No external preregistration was made.

[Native checks](../../../experiments/study04/checks.json) matched 233 model predictions from 64 held-out boards and confirmed agreement with the original G7 and instrumented control on 40 fixed-node openings at 12,000 nodes and 16 at 50,000 nodes. Replay checked all legal moves, clocks and terminations. An independent [audit](audit.py) reconciled PGNs, scores, node totals, elapsed times and the exact paired probability.

[PGN](../../../experiments/study04/test.pgn) | [Pair CSV](../../../experiments/study04/test.csv) | [Per-move records](../../../experiments/study04/test.jsonl.gz) | [Training traces](../../../experiments/study04/traces.jsonl.gz) | [Held-out predictions](../../../experiments/study04/holdout.npz) | [Diagnostics](../../../experiments/study04/diagnostics.json) | [Research index](../../README.md)
