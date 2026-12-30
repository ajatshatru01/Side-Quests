# Study 03 | Which features predict the payoff from deeper search?

**Both primary questions remain open.** On 38,304 positions, graph counts and neural outputs together increased mean allocation benefit from 0.2938 to 0.3237, a 10.2% relative increase. Adding explicit policy entropy changed it to 0.3171. Both adjusted intervals include zero. Keep the current engine unchanged on this evidence.

[Plan](plan.md) | [Freeze](../../../experiments/study03/freeze.json) | [Results](../../../experiments/study03/results.json) | [Per-opening ledger](../../../experiments/study03/paired.csv) | [Research index](../../README.md)

## What we tested

The earlier [clock match](../02-clock/README.md) tested all of G7's learned time modulation together. Here we hold the search procedure and its graph-guided root ordering constant and vary the information available to the allocator. All policies receive the same menu of search outcomes. This isolates prediction and ranking for this search task. It does not measure game strength or the cost of removing the neural network from an executable.

- **B, board baseline.** Budget, legal moves, occupancy, check, captures, piece counts by side, signed and absolute material balance.
- **C, graph counts.** Number of attack, defense, pin and x-ray edges.
- **N, network outputs.** Value, absolute value, dispersion, predicted error, information gain and risk from the frozen graph model.
- **H, policy entropy.** Normalized Shannon entropy over the tactically adjusted distribution of legal moves. Removing H retains ensemble information gain and other correlated signals.

The baseline is deliberately stronger than the five-input comparator in Study 01. All eight fitted predictors use the same model capacity, search labels and 15,905 G7 training boards. We ran four-fold validation grouped by training opening family and refit on the entire training partition. No hyperparameter was selected on the new outcomes. The shared encoder's historical pretraining overlaps the original training corpus.

## Primary results

Each arm doubled the search budget on exactly eight of 16 boards per opening pair. The outcome is the average improvement over always taking the 5,000-node decision across all boards. The two prespecified contrasts use Bonferroni-adjusted **97.5%** two-sided percentile intervals, giving a nominal familywise error rate of 5%.

| Hypothesis and contrast | Difference in utility | Opening-pair interval | Opening-family interval | Positive families |
|---|---:|---:|---:|---:|
| H2, B+C+N minus B | +0.02994 | [-0.00284, +0.06368] | [-0.00310, +0.06488] | 22/40 |
| H3, B+C+N+H minus B+C+N | -0.00664 | [-0.03026, +0.01625] | [-0.02782, +0.01497] | 18/40 |

Both lower bounds must be read against zero for their respective hypotheses. Neither passed. The intervals remain compatible with some benefit for either feature set. The graph comparison adds a bundle of counts and learned summaries, so even a positive result would not establish that a GNN outperforms a capacity-matched non-graph neural network.

H2 displaced 5,747 of 19,152 deeper searches. H3 displaced 3,085. All arms requested 287,280,000 nodes. Early terminations and node overshoot produced small differences in actual work. The H2 treatment spent 0.0173% more nodes and the H3 treatment 0.0007% fewer than their controls. These are requested-node controls. No wall-time calibration or fresh Elo match was performed.

## Descriptive comparisons

| Ranking | Gain per board | Actual nodes | Test prediction MSE |
|---|---:|---:|---:|
| Uniform random, expectation | 0.2421 | 284,697,940 | - |
| Raw policy entropy | 0.2099 | 284,788,591 | - |
| G6 clock multiplier | 0.2112 | 284,529,697 | - |
| Original five basic features | 0.2645 | 285,374,789 | 25.4348 |
| Material-aware B | 0.2938 | 285,584,118 | 25.3942 |
| B+C | 0.3059 | 285,550,711 | 25.3962 |
| B+N | 0.3230 | 285,603,406 | 25.3700 |
| B+H | 0.3129 | 285,638,392 | 25.3651 |
| B+C+N | 0.3237 | 285,633,467 | 25.3719 |
| B+C+N+H | 0.3171 | 285,631,568 | 25.3586 |
| Original G7 feature specification, refit | 0.3139 | 285,645,599 | 25.3599 |

The neural summaries alone nearly matched the combination with explicit edge counts. Entropy helped the board-only baseline descriptively but did not improve the point estimate once the other graph features were present. The complete model achieved the smallest prediction error while spending its quota slightly less effectively than B+C+N. Minimizing prediction error and selecting the best half are distinct objectives. These comparisons are exploratory.

## Data and robustness

The local freeze was recorded at 2026-12-30 08:35:54 UTC before generating new search labels. Positions came from both games in each of Study 02's 2,400 opening pairs. The selector never used the game result, the prior timing decision or the reference utility. Six pairs lacked 16 eligible unique positions. The remaining 2,394 groups cover all 40 opening families. The boards are fresh cold-search starts sampled from known games. They are not independent new games. Positions reached under G7 may differ from those reached by other engines.

We generated 76,608 cold searches with G6 Joint Hybrid at 5,000 and 10,000 nodes. In 6,901 positions the move changed. Stockfish 19 scored both candidates separately at 8,000 nodes each. In mover-relative utility, 4,050 decisions improved, 2,728 worsened and 123 changed moves had equal scores. The other 31,403 boards kept the same move. The utility change is the difference in 50 tanh(cp/400) with mate mapped to signed 10,000 cp. These points are neither Elo nor calibrated win probabilities.

- **Resampling.** Both bootstrap analyses use 50,000 samples. The primary unit is the complete 16-board group. A sensitivity analysis resamples families with their original group counts. Models remain fixed.
- **Large swings.** Clipping each signed gain to plus or minus 10 points gives +0.01237 for H2 and -0.00570 for H3. The graph estimate is sensitive to the size of tactical swings.
- **Tied predictions.** B had 1,081 tied cutoffs, B+C+N had 554 and the full model had 497. The plan fixed stable sorting on randomized candidate order. A [post hoc check](ties.py) averaged over all uniform tie resolutions and yielded [differences](../../../experiments/study03/ties.json) of +0.02311 and -0.00612. Both directions persisted.
- **Verification.** A separate tree traversal verified all 23,940 policy-by-group allocations, all actual node totals, every board's presence in its source games and the legality of the candidate moves. All frozen inputs were present. Repeating 128 randomly sampled labels reproduced every record exactly, including 25 changed choices.

## Reproduce the analysis

From the rohu directory, the following commands use the saved outcomes and plain tree arrays with Python, NumPy and python-chess. The audit also reads the archived Study 02 trace. It reports absent local generation inputs separately.

```powershell
$py = '.\.venv\Scripts\python.exe'
$dir = 'research\studies\03-features'
& $py "$dir\analyze.py"
& $py "$dir\ties.py"
& $py "$dir\audit.py"
```

[Position list](../../../experiments/study03/starts.json) | [Paired search outcomes](../../../experiments/study03/outcomes.jsonl.gz) | [Exported trees](../../../experiments/study03/models.json) | [Validation folds](../../../experiments/study03/validation.json)

For regeneration use a separate checkout with an empty experiments/study03 folder and the original G7 training corpus, G6 research libraries, Stockfish 19 and scikit-learn. Run [prepare.py](prepare.py), [models.py](models.py) and [collect.py](collect.py) in order. Collection checks the frozen inputs before resuming. Use [audit.py](audit.py) with --repeat for the Stockfish replay sample. Do not overwrite the original freeze for a new experiment.

## Interpretation for the engine

Study 02 still supports the combined controller against calibrated constant scaling. Study 03 gives no basis for assigning its +12.53 Elo to a particular signal. The next useful control would compare the material-aware predictor and the graph-output predictor in play with separately calibrated time budgets. Before a larger match, check whether the ranking survives a stronger teacher and search histories with warm tables.
