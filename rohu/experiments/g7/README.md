# Rohu G7 results

[Direct Stockfish 19 calibration](stockfish19/README.md) estimates G7 at **2,519** on the local engine scale at 10 seconds plus 100 ms per move. That study also reports two faster clocks and a repeat with fewer simultaneous games.

**G7 replies faster under normal chess clocks. Its playing-strength advantage remains unproven.** The clearest result is a practical one. With a minute on the clock G7 returned moves in a median 311 ms on the latency sample, down from 1,652 ms for G6 Native. Keep G6 Native available for uncapped comparison.

## Playing strength

G7 played 520 paired openings per opponent. Both sides started with 500 ms and received 8 ms after each move. Each row reports G7's results.

| Opponent | Wins | Draws | Losses | Score | Relative Elo | Paired 95% interval | Paired p |
|---|---:|---:|---:|---:|---:|---:|---:|
| G6 Joint Native | 303 | 401 | 336 | 48.41% | -11.0 | -25.8 to +3.7 | .156 |
| Classical Rohu 0.8 | 326 | 391 | 323 | 50.14% | +1.0 | -15.0 to +17.1 | .935 |

All 2,080 games passed independent move replay, clock accounting and termination checks. No time forfeits or stalls occurred. Four games reached the 240-ply draw cap. A sensitivity analysis resampling 20 opening prefixes gave -21.7 to -0.7 against G6 and -10.4 to +13.0 against 0.8. The direction against G6 warrants caution. Both primary intervals include zero. These numbers cannot supply an absolute FIDE or online rating.

G7 spent 752 ms per game compared with 760 ms for G6, and 755 ms compared with 743 ms for 0.8. The clocks gave the same opportunity to each engine. Actual time spent differed slightly. G7 and G6 share the graph policy and alpha-beta search but differ in allocation, budget rounding and handling of forced moves. The match against 0.8 changes both ordering and timing. Neither match isolates the contribution of entropy.

[Statistics](results.json) | [All clock records and moves](pairs.jsonl) | [G6 PGN](G6.pgn) | [Classical PGN](Classic.pgn) | [Methods, related research and replication](methods.md)

## Faster play

Add `engines\g7\Rohu-G7.exe` as a local UCI engine. It runs on its own on Windows x86-64-v3. G7 ships with a 500 ms search target ceiling for clocked play. A chess GUI that issues explicit depth or movetime commands controls those limits itself.

| Setting | Median reply | Slowest observed |
|---|---:|---:|
| G6 Native, 60 seconds left | 1,652 ms | 2,243 ms |
| G7 default, 60 seconds left | 311 ms | 467 ms |
| G7 MaxMoveTime 100, 60 seconds left | 52 ms | 89 ms |

These are ten identical positions with at least 20 legal moves, no increment, fresh tables and UCI round-trip timing. At 60,000 requested nodes the medians were 75 ms for G6 and 63 ms for G7. The shared search and small, sequential benchmark do not establish a throughput gain. The 5.3-fold improvement in typical clocked latency mainly reflects shorter search targets. MaxMoveTime 0 removes the cap for longer games. The cap trades potential depth for responsiveness and was inactive during the very fast tournament. [Raw latency samples](speed.json)

## Predicting the value of search

G7 fits 60 shallow regression trees to signed changes in bounded teacher utility after doubling the node budget. It reads the frozen graph network's outputs, graph relation counts, policy entropy, board features and budget. Only Rohu code runs during games.

Of 23,851 positions, 15,905 trained the predictor, 3,982 selected the estimator and 3,964 tested it. The extra search changed 401 test moves. Of those, 236 improved, 146 worsened and 19 had equal measured utility. Most moves stayed the same.

| Ranking within budget | Lowest quarter | Second | Third | Highest | Prediction MSE |
|---|---:|---:|---:|---:|---:|
| G6 multiplier | .425 | .417 | .440 | .425 | n/a |
| Board basics | .116 | .496 | .382 | .713 | 23.858 |
| Entropy and budget | .437 | .276 | .440 | .554 | 23.896 |
| Graph model without explicit entropy | -.010 | .122 | .716 | .881 | 23.803 |
| Full G7 | -.002 | .103 | .852 | .755 | 23.808 |

Quarter values are observed mean gains in utility points, not game scores. The constant training-mean predictor had MSE 23.908. G7 reduced that error by only 0.42%. Its strongest separation was between halves. The top quarter did worse than the third. Removing the explicit entropy feature slightly improved test MSE even though validation favored the full model. The upstream graph encoder had access to the seed corpus. [Training metrics](training.json)

## Equal-budget test on fresh positions

This secondary experiment asks whether G7 can rank decisions when extra work is scarce. Each of 520 opening groups supplied eight fresh positions. Double the search from 5,000 to 10,000 nodes for exactly four of them. Measure mean improvement across all eight against always using 5,000 nodes. The unit is bounded teacher utility, with the formula in [methods](methods.md). All rankings requested 31.2 million nodes.

| Selection rule | Mean gain | G7 minus rule, paired 95% interval |
|---|---:|---:|
| Uniform random, exact expectation | .296 | +.111 [.037, .184] |
| G6 clock multiplier | .298 | +.109 [.012, .209] |
| Policy entropy | .309 | +.097 [-.004, .201] |
| Model using basic board features | .319 | +.087 [-.014, .192] |
| Model without explicit entropy | .400 | +.007 [-.074, .092] |
| G7 | .407 | reference |

Extra search changed the choice on 788 of 4,160 boards. On the half G7 prioritized, doubling search gained .813 utility points per decision compared with .370 in the other half. G7 used 30,978,786 actual nodes versus 30,884,402 for the G6 ranking, a 0.31% difference due to early exits and overshoot. The comparison with the model omitting entropy differed by only 853 nodes.

**The model helped rank positions relative to random allocation and G6 on this sample.** The benefit specifically attributable to explicit entropy remains uncertain, as does the advantage over basic features. These exploratory intervals are unadjusted for multiple comparisons. The test uses independent cold searches and static groups of positions sampled from the tournament. During a game the engine must budget before seeing future positions, and reuses search information. Better offline ranking therefore need not produce higher Elo.

The next research question is whether observing the first few iterations improves the stopping decision. A useful test would add best-move changes, the score gap and search effort, then compare the learned rule with the same engine at zero VoCStrength while matching actual spend.

[Fresh results](fresh_summary.json) | [Fresh position records](fresh.jsonl) | [Training and match code](../../engines/g7)
