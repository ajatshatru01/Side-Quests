# Rohu G5 match results

Scores and W/D/L are for the first engine. Each row uses 16 openings played in both colors.
Engine matches use 2 s + 30 ms. Stockfish calibration uses 4 s + 50 ms. Fixed games allow 48 new simulations per move, with immediate mates handled directly. Tactical extensions can add one evaluation per simulation.

| Comparison | Budget | W/D/L | Points | Score | Pair +/=/- | Two-sided p | Caps | Flags |
|---|---|---|---|---|---|---|---|---|
| G5 vs G4 | Fixed | 12/9/11 | 16.5/32 | 51.6% | 6/5/5 | 1 | 3 | 0 |
| G5 vs G4 | 2+0.03 | 15/9/8 | 19.5/32 | 60.9% | 9/2/5 | 0.3164 | 7 | 0 |
| G5 vs 0.8 | 2+0.03 | 0/0/32 | 0/32 | 0.0% | 0/0/16 | 3.052e-05 | 0 | 0 |
| Incremental vs rebuild | 2+0.03 | 17/9/6 | 21.5/32 | 67.2% | 8/7/1 | 0.02344 | 3 | 0 |
| Independent ensemble vs G4 value | Fixed | 9/12/11 | 15/32 | 46.9% | 5/6/5 | 0.8086 | 3 | 0 |
| Risk on vs off | Fixed | 10/11/11 | 15.5/32 | 48.4% | 3/9/4 | 1 | 2 | 0 |
| Risk on vs off | 2+0.03 | 8/14/10 | 15/32 | 46.9% | 6/5/5 | 0.8281 | 8 | 0 |
| SEE on vs off | Fixed | 14/10/8 | 19/32 | 59.4% | 7/7/2 | 0.2461 | 3 | 0 |
| SEE on vs off | 2+0.03 | 12/12/8 | 18/32 | 56.2% | 6/6/4 | 0.4648 | 8 | 0 |
| Transpositions on vs off | Fixed | 11/10/11 | 16/32 | 50.0% | 2/12/2 | 1 | 4 | 0 |
| Full bonus vs off | Fixed | 11/8/13 | 15/32 | 46.9% | 5/5/6 | 0.8486 | 2 | 0 |
| Full bonus vs off | 2+0.03 | 13/8/11 | 17/32 | 53.1% | 6/6/4 | 0.8086 | 3 | 0 |
| Gain + risk vs risk | Fixed | 12/10/10 | 17/32 | 53.1% | 4/9/3 | 0.7656 | 2 | 0 |
| Gain + risk vs risk | 2+0.03 | 12/15/5 | 19.5/32 | 60.9% | 7/6/3 | 0.2363 | 8 | 0 |
| G5 vs SF 1320 | 4+0.05 | 28/3/1 | 29.5/32 | 92.2% | 15/1/0 | 6.104e-05 | 1 | 0 |
| G5 vs SF 1600 | 4+0.05 | 19/6/7 | 22/32 | 68.8% | 11/2/3 | 0.07263 | 6 | 0 |
| G5 vs SF 1800 | 4+0.05 | 16/4/12 | 18/32 | 56.2% | 5/9/2 | 0.4688 | 2 | 0 |
| G5 vs SF 2000 | 4+0.05 | 6/8/18 | 10/32 | 31.2% | 3/5/8 | 0.04883 | 7 | 0 |

Pair counts show openings won, tied and lost on combined points. The exact sign-flip test assumes independent openings and exchangeable engine labels within each pair under the null. These exploratory p-values are unadjusted for eighteen comparisons. Related openings and timing noise limit generalization.

Caps count draws at 200 additional plies. Flags count time forfeits. Threefold repetitions and fifty-move draws are taken automatically.

## G5 against G4

- Fixed score 51.56%, 95% opening bootstrap interval 35.9% to 65.6%.
- Timed score 60.94%, 95% opening bootstrap interval 43.8% to 78.1%.

Each interval resamples two-game opening pairs 20,000 times. An interval describes variation across these 16 openings only. The same openings have been used throughout development.

## Rating calibration

Estimated local performance 1811 Elo. Opening bootstrap 95% interval 1739 to 1886.
The logistic model fits the total points against Stockfish 17.1 at nominal 1320, 1600, 1800 and 2000. Each bootstrap sample draws 16 opening blocks with replacement, keeping colors and all four opponents together. This interval omits opponent calibration error and systematic time-control effects. It is not a human rating.

Against G4 on the clock, information gain was enabled on 688,163 of 797,541 expanded non-root nodes (86.3%). Terminal leaves count as inactive. G5 inherited 127,045 visits and ran 776,291 new simulations, of which 269,314 used an extra ply. Inherited counts can include visits already inherited earlier. There were 181,628 transposition hits, including 17,991 visits to shared subtrees. Other hits reused only static estimates.

## Timed simulations per move

| Comparison | First engine | Second engine |
|---|---|---|
| G5 vs G4 | 399.1 | 438.9 |
| Incremental vs rebuild | 442.8 | 542.5 |
| Risk on vs off | 364.4 | 375.9 |
| SEE on vs off | 385.3 | 565.9 |
| Full bonus vs off | 528.4 | 711.2 |
| Gain + risk vs risk | 632.3 | 1456.8 |

Totals include immediate mates. Different game lengths, positions, CPU load and clock use affect these averages. The 0.8 search uses a different unit of work.
