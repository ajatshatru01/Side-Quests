# Rohu G4 match results

Scores and W/D/L are for the first engine. Each row uses 16 openings played in both colors.
Engine matches use 2 s + 30 ms. Stockfish calibration uses 4 s + 50 ms. Fixed games allow 48 new simulations per move, with immediate mates handled directly. Tactical extensions can add one evaluation per simulation.

| Comparison | Budget | W/D/L | Points | Score | Pair +/=/- | Two-sided p | Caps | Flags |
|---|---|---|---|---|---|---|---|---|
| G4 vs G3 | Fixed | 17/6/9 | 20/32 | 62.5% | 7/7/2 | 0.1562 | 1 | 0 |
| G4 vs G3 | 2+0.03 | 14/14/4 | 21/32 | 65.6% | 8/7/1 | 0.02734 | 5 | 0 |
| G4 vs 0.8 | 2+0.03 | 1/1/30 | 1.5/32 | 4.7% | 0/1/15 | 6.104e-05 | 0 | 0 |
| Learned vs uniform edges | Fixed | 13/9/10 | 17.5/32 | 54.7% | 6/5/5 | 0.7168 | 4 | 0 |
| G4 vs frozen G3 weights | Fixed | 11/10/11 | 16/32 | 50.0% | 6/5/5 | 1 | 3 | 0 |
| Tactics on vs off | Fixed | 10/13/9 | 16.5/32 | 51.6% | 7/2/7 | 1 | 8 | 0 |
| Tactics on vs off | 2+0.03 | 6/15/11 | 13.5/32 | 42.2% | 3/7/6 | 0.3125 | 13 | 0 |
| Gain vs off | Fixed | 8/12/12 | 14/32 | 43.8% | 4/5/7 | 0.4316 | 2 | 0 |
| Gain vs G3 bonus | Fixed | 13/9/10 | 17.5/32 | 54.7% | 7/4/5 | 0.6704 | 2 | 0 |
| Gain vs off | 2+0.03 | 8/12/12 | 14/32 | 43.8% | 5/4/7 | 0.5493 | 6 | 0 |
| Reuse vs fresh | Fixed | 13/12/7 | 19/32 | 59.4% | 8/4/4 | 0.2437 | 4 | 0 |
| G4 vs SF 1320 | 4+0.05 | 29/2/1 | 30/32 | 93.8% | 15/1/0 | 6.104e-05 | 2 | 0 |
| G4 vs SF 1600 | 4+0.05 | 20/5/7 | 22.5/32 | 70.3% | 9/5/2 | 0.02148 | 5 | 0 |
| G4 vs SF 1800 | 4+0.05 | 13/6/13 | 16/32 | 50.0% | 5/7/4 | 1 | 5 | 0 |
| G4 vs SF 2000 | 4+0.05 | 11/6/15 | 14/32 | 43.8% | 4/7/5 | 0.5508 | 5 | 0 |

Pair counts show openings won, tied and lost on combined points. The exact sign-flip test assumes independent openings and exchangeable engine labels within each pair under the null. These exploratory p-values are unadjusted for fifteen comparisons. Related openings and timing noise limit generalization.

Caps count draws at 200 additional plies. Flags count time forfeits. Threefold repetitions and fifty-move draws are taken automatically.

## Rating calibration

Estimated local performance 1836 Elo. Opening bootstrap 95% interval 1767 to 1908.
The logistic model fits the total points against Stockfish 17.1 at nominal 1320, 1600, 1800 and 2000. Each bootstrap sample draws 16 opening blocks with replacement, keeping colors and all four opponents together. This interval omits opponent calibration error and systematic time-control effects. It is not a human rating.

Against G3 on the clock, information gain was enabled on 884,813 of 980,229 expanded non-root nodes (90.3%). Terminal leaves count as inactive. G4 inherited 175,987 visits and ran 896,247 new simulations, of which 275,882 used an extra ply. Inherited counts can include visits already inherited earlier.

## Timed simulations per move

| Comparison | First engine | Second engine |
|---|---|---|
| G4 vs G3 | 452.9 | 1239.4 |
| Tactics on vs off | 449.9 | 741.5 |
| Gain vs off | 689.1 | 442.3 |

Totals include immediate mates. Different game lengths, positions, CPU load and clock use affect these averages. The 0.8 search uses a different unit of work.
