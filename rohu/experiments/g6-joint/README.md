# Rohu G6 Joint vs Rohu 0.8

**[Follow-up spending controls](../allocation/README.md)** found no clear advantage for the position's actual entropy over either a calibrated constant or a resampled value. The earlier +25.8 Elo result below compares different spending levels as well as different allocation policies.

**The standalone G6 Joint scored 52.40% against the original Rohu 0.8 executable at 1 second plus 15 ms per move.** Over 520 color-reversed pairs the estimated advantage was +16.7 Elo. The 95% paired bootstrap interval was +2.3 to +31.2. There were no time forfeits in this match.

For play, register **engines/g6-joint/Rohu-G6-Native.exe** in a UCI GUI. It runs locally with the network and tuned settings embedded. Keep the Python version for MCTS experiments. [Build and play](../../README.md#build-and-play) · [Standalone C++](../../engines/g6/standalone.cpp) · [Machine-readable results](results.json)

![Elo differences for five 1,040-game comparisons, with paired bootstrap intervals](elo.svg)

## Results from 5,200 evaluation games

Every score and Elo estimate is from Joint's perspective. Each row below has 1,040 games on the same 520 opening positions. Draws score half a point. All time forfeits and adjudications count. The 256 additional SPSA games used a separate book.

| Opponent and link to games | Limit | W / D / L | Score | Relative Elo [95% CI] | Paired p |
|---|---|---|---:|---:|---:|
| [Original 0.8 vs standalone Joint](native.pgn) | 1 s + 15 ms | 289 / 512 / 239 | 52.40% | +16.7 [+2.3, +31.2] | 0.0267 |
| [0.8 core, DLL](classic.pgn) | 350 ms + 4 ms | 400 / 305 / 335 | 53.13% | +21.7 [+5.3, +38.2] | 0.0116 |
| [Joint with entropy disabled, DLL](entropy.pgn) | 350 ms + 4 ms | 400 / 317 / 323 | 53.70% | +25.8 [+8.7, +42.6] | 0.0034 |
| [0.8 core, DLL](fixed.pgn) | 6,000 nodes | 400 / 224 / 416 | 49.23% | −5.3 [−22.4, +11.7] | 0.5614 |
| Original 0.8 vs Python Joint, [initial](uci.pgn) and [extension](uci-extension.pgn) | 1 s + 15 ms | 239 / 464 / 337 | 45.29% | −32.8 [−48.4, −17.1] | <0.0001 |

### What the comparisons establish

**Practical result.** The standalone engine beat 0.8 under this short clock. Resampling the 16 opening families instead of individual opening pairs gives a sensitivity interval of +8.0 to +25.2 Elo. Because the executable test followed earlier experiments on the same book, this is exploratory evidence. The +16.7 estimate is relative to this opponent on this machine. It is not a rating against humans or a prediction for longer games.

**Entropy.** The entropy switch changed only the contribution of normalized policy entropy to the clock multiplier. Disabling it lowered the score in that comparison. The equal-node test found no clear advantage for ordering quiet root moves with the graph. The standalone win is for the combined hybrid, which still relies on the classical engine for tactical search.

**Clock use.** In the DLL comparison against the classical core, Joint spent 520.6 seconds across the games versus 486.8 for its opponent and searched 819.5 million nodes versus 781.5 million. In the entropy comparison, it spent 530.7 seconds versus 499.8 and searched 1,010.3 million nodes versus 952.1 million. Equal clocks let the players spend different fractions of their budgets. The result supports the tested entropy policy under those rules. It leaves open whether the same gain could come from raising average spending alone. A useful further control is a constant multiplier calibrated on the tuning book to match realized expenditure.

**Deployment.** The Python research launcher lost 110 games on time. Its first 128 games scored 46.09%, and the subsequent 912 scored 45.18%. The standalone version embeds the same trained weights, uses the original C++ UCI loop, and limits the slice below 150 ms remaining to at most half the increment plus one forty-fifth of the time left, with a 1 ms minimum. On 31 sampled openings both versions selected the same move at 6,000 nodes. The launcher and the time reserve changed together. The tests cannot separate their effects. Five standalone games reached the 240-ply draw cap.

## What changed

G6 Joint uses the same native search as the [pilot](../g6/README.md). During a game, the neural policy changes the order of quiet root moves. The model also supplies three inputs to time management. The search score still comes from Rohu 0.8 alpha-beta and quiescence. The standalone executable uses Hybrid. The Python research launcher also offers the MCTS modes. All playing-strength comparisons here concern Hybrid.

### End-to-end training

[Training code](../../engines/g6/joint.py) · [Metrics and tensor changes](training.json) · [Packed model](../../engines/g6/joint.f32)

I initialized the two-layer network with G4 graph weights and G6 readout weights. One full pass used 500,000 distinct policy/value positions, with 16 additional examples per minibatch drawn repeatedly from 14,446 positions with shallow and deep teacher evaluations. The training split excludes the 1,554 risk calibration positions and 2,194 evaluation positions by position key. The existing evaluation partition has seen earlier development. The original G4 pretraining can include calibration boards. Temperature was fitted after training.

All trainable tensors changed, including input projection, relational edge weights, both message-passing layers, attention pooling, legal policy, context, value, risk and absolute-error heads. The four random prior functions stayed fixed by design. Training kept G4's residual architecture, normalization and policy representation and G6's standardized 145-input readout. This is an end-to-end warm start. The corpus and model layout differ from a new from-scratch architecture with per-relation softmax and LayerNorm.

| Held-out measure | Before | After |
|---|---:|---:|
| Top teacher move | 35.73% | 35.78% |
| Value MSE | 0.04615 | 0.04797 |
| Instability Brier score | 0.05108 | 0.05068 |
| Error-head MAE | 0.09717 | 0.09785 |
| Observed change rates, Q1 to Q4 | 1.64%, 3.10%, 4.56%, 12.59% | 2.00%, 2.73%, 5.66%, 11.50% |

The policy gained one top-move hit on the test set. The value fit deteriorated. The model and SPSA settings were tested together, so these matches do not establish the separate advantage of either training or tuning over the pilot.

### Tuning

[Opening book](openings.json) · [SPSA trace and games](spsa.jsonl) · [Frozen preset](tuned.json) · [File hashes](manifest.json)

The opening generator added four, six or eight plies to book lines. It rejected repeated positions, corpus matches, checks, game-over positions and depth-four scores outside ±70 cp. The 128 tuning positions and 520 test positions come from different sets of opening lines. The latter extend 16 families used during earlier development. Unusual continuations and the shallow balance filter limit extrapolation to tournament openings.

SPSA used 32 updates, each with four fresh color-reversed pairs at 180 ms + 2 ms per move. Perturbations were independent random signs with initial scales (6500, 260, 250, 400) decaying with exponent 0.101. The update used the sum of paired points above one per pair, multiplied by the signed perturbation and 0.36 / (k + 4.2)^0.602 for zero-based step k. The mean of the last 16 iterates was rounded and frozen before testing.

| UCI control | Pilot | Joint |
|---|---:|---:|
| Order | 9000 | 6189 |
| Entropy | 350 | 405 |
| Gain | 150 | 157 |
| Risk | 500 | 679 |

Order weights the square root of graph prior probability. The clock multiplier is exp(2 × priority), bounded to [0.35, 2.75]. Priority uses centered legal-policy entropy, standardized head disagreement and risk with weights 0.405, 0.157 and 0.679. Each DLL player starts from the same integer time slice, remaining milliseconds divided by 30 plus 75% of increment, capped at a quarter of remaining time after scaling. A 1 ms floor applies. The standalone 0.8 executable has its own clock reserve and UCI overhead.
### Evaluation protocol

The DLL runner uses two copies of the same DLL per worker to isolate transposition tables, killers and history. It clears state before every game. Colors reverse on each opening. The 0.8 core runs with no neural evaluation and no quiet-move hints. The entropy control retains graph ordering, inference, disagreement and risk and sets Entropy to zero. Both clocks include inference and the native call, including replaying moves. The controller, move validation and Python adjudication are outside both timers. Fixed nodes exclude the neural inference cost. A comparison at equal nodes is a diagnostic of move ordering and pruning. The search can finish early on mate. A pending principal-variation re-search increments the counter before reading the stop flag. The largest measured overrun was four nodes. Aggregate node counts differed by 0.02%.

Each DLL trial uses 520 fixed pairs, six workers, and a 240-ply draw cap. Threefold and 50-move claims occur once the position meets the rule. Both executable trials use 1 s + 15 ms, five workers, GUI-like communication costs and python-chess claims including prospective claims. The Python UCI trial started with the first four test positions from each family. After inspecting those 128 games, I extended it to all remaining positions. The archive reports the initial 128, the subsequent 912 and the combined result separately. Treat the pooled estimate as descriptive. The standalone trial used the full 520 pairs from the outset. It was added in response to clock losses. The five tests reuse openings and are not independent replications.

Relative Elo = 400 log10(score / (1 − score)). Confidence intervals resample whole opening pairs 100,000 times, then transform score endpoints. The paired p-value uses the exact two-sided sign randomization distribution of pair-score deviations under the exchangeability null. The family sensitivity check resamples 16 opening groups 50,000 times to account for common opening roots. These intervals describe this book and local machine. There was no significance-based early stopping. Intervals and p-values are per comparison, without a correction for multiple testing. The equal-node comparison and UCI replication are secondary checks. The independent effects of the three neural signals, underlying network changes and SPSA settings cannot be estimated from just the aggregate Joint vs classical comparison.

## Reproduction

[Native match runner](../../engines/g6/arena.py) · [Equal-node runner](../../engines/g6/fixed.py) · [UCI runner](../../engines/g6/uci_test.py) · [Replay and statistics](../../engines/g6/audit.py)

Run from the rohu directory on Windows, with the project environment configured. For a quick verification, use the existing model and archive.

~~~powershell
.\build.cmd
$py = '.\.venv\Scripts\python.exe'
& $py engines\g6\verify.py
& $py engines\g6\audit.py
& $py engines\g6\forest.py
~~~

To repeat the optimization and main native trials without overwriting the archive, supply a new folder. The copy of the DLL for the second player is generated in engines/g6/cache. Run one tournament process at a time.

~~~powershell
& $py engines\g6\arena.py --folder build\new-joint-trial
& $py engines\g6\uci_test.py build\new-joint-trial
& $py engines\g6\uci_test.py --native build\new-joint-trial
~~~

The Python launcher reads the archived preset. The native executable embeds it at build time. Rebuild with engines/g6/standalone.cmd after a model or preset change. Use a separate checkout to deploy a newly tuned preset, run fixed.py or regenerate the training files. fixed.py resumes existing rows in experiments/g6-joint/fixed.jsonl. In a clean trial directory, it needs the new tuned.json, openings.json and a fresh output path. Only regenerate the book and model in a separate copy. They are inputs to the archived audit.

Training requires the research build (build.cmd research), PyTorch 2.8 CPU, data/seed.json, data/base/labels*.jsonl, data/extra/labels*.jsonl and the G5 shallow/deep labels in .rohu-local/Rohu-G5/unc*.jsonl. The raw corpora are local and ignored by Git. Use engines/g6/joint.py for training and engines/g6/book.py to regenerate openings from the original data. Model files, training metrics, opening lines, tuned settings, replay logs and PGNs are provided. Wall-clock matches can vary with scheduling and hardware.
