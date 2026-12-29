# Study 01 | Can G7 choose without seeing the other positions?

**Status: exploratory reanalysis of existing outcomes.** No new games or training. The previous [G7 study](../../../experiments/g7/README.md) let the allocator compare eight boards at once. A player has to decide before seeing future boards. We test a fixed rule that needs only the current board and the proposed budget.

## Decision rule

At 5,000 nodes, request 10,000 if G7 predicts more than **0.29839956** points of extra utility. This is the stored mean prediction for this budget in the [trained model](../../../engines/g7/voc.hpp), also the neutral point of the production multiplier. The threshold comes from training. We chose to test it after seeing the earlier study. The deployed engine uses a continuous multiplier rather than this binary rule.

[Native scoring](score.py) retrieved the pre-search prediction from the archived G7 binary and checked all 16 features against each board record. The diagnostic UCI command runs a search afterward. Its move is discarded. Decisions never use that move, group membership or teacher evaluation.

| Decision | Boards | Predicted mean gain | Observed mean gain if doubled | Move changed | Improved | Worsened |
|---|---:|---:|---:|---:|---:|---:|
| Spend more | 2,999 | 0.497 | 0.747 | 592 | 371 | 213 |
| Keep smaller budget | 1,161 | 0.166 | 0.189 | 196 | 120 | 69 |

Most selected boards still returned the same move. The rule underestimated the average benefit in the selected group. A useful ranking can coexist with poor numerical calibration. Skipped positions also benefited on average, so this is a resource tradeoff.

## Counterfactual comparison

Each of 520 opening groups contains eight decisions sampled from G7 matches. Both search outcomes are available for each decision. The [original procedure](../../../experiments/g7/methods.md) used a frozen graph-guided alpha-beta search from cleared tables and Stockfish 19 with 8,000 nodes per candidate when moves differed. An unchanged move has zero measured gain. Scores are from the mover's perspective.

Let $y_i$ be the signed change in $50 \tanh(\mathrm{cp}/400)$ and $a_i$ be the binary decision. In a group of eight, let $q$ be the fraction selected. Uniform random selection of the same number of boards has expected benefit $q\sum_i y_i/8$. The within-group advantage is

$$
D = \frac{1}{8}\sum_{i=1}^8(a_i-q)y_i.
$$

Only the baseline uses the realized group count. The policy can decide immediately, but cannot guarantee a fixed total budget. This comparison removes gains due solely to choosing more boards in productive openings.

| Quantity | Estimate |
|---|---:|
| Mean benefit per board over always searching 5,000 nodes | 0.5387 |
| Matched random expectation | 0.4534 |
| Advantage per board | **+0.0853** |
| Opening-pair group bootstrap, 95% | +0.0413 to +0.1302 |
| Opening-family bootstrap, 95% | +0.0523 to +0.1196 |
| Families with positive mean | 16 of 20 |

These are bounded utility points per **all** decisions, including skipped boards. They have no direct conversion to game points or Elo. Both rules request 35,795,000 nodes. G7 actually used 35,569,723 versus an expected 35,443,969 for random selection, about 0.35% more. Node counts omit inference overhead.

## How much depends on the measurement?

- Restricting to 467 complete groups where every search reached both requested budgets gives +0.0814 [0.0341, 0.1298]. This excludes early exits and changes the sample.
- Clipping signed gains at plus or minus 5 utility points gives +0.0191 [0.0042, 0.0337]. At limits of 10 and 25, the estimates are +0.0403 and +0.0689. Large swings account for much of the effect.
- Intervals use 10,000 resamples of whole opening groups or whole opening families. The models stay fixed. Comparisons are exploratory and intervals are marginal. Reusing these boards cannot provide independent confirmation.

## When the budget is fixed in advance

The following separate test lets each ranking see all eight positions and choose exactly k. It measures the value of ranking under different resource constraints. Entries are average utility gains over always using the smaller budget. The last column is the opening-bootstrap interval for G7 minus random.

| k of 8 | Random | G6 timing score | Policy entropy | G7 | Difference, 95% interval |
|---:|---:|---:|---:|---:|---:|
| 1 | .074 | .095 | .029 | .103 | [-.028, .090] |
| 2 | .148 | .151 | .094 | .227 | [.004, .157] |
| 3 | .222 | .257 | .191 | .307 | [.008, .162] |
| 4 | .296 | .298 | .309 | .407 | [.039, .184] |
| 5 | .370 | .384 | .342 | .497 | [.072, .184] |
| 6 | .444 | .452 | .463 | .556 | [.071, .155] |
| 7 | .518 | .523 | .499 | .582 | [.036, .092] |

The smallest quota is inconclusive. At four, the script reproduces the archived G7, G6 and entropy means. In the [original feature comparison](../../../experiments/g7/fresh_summary.json), removing explicit entropy changed G7's gain by only 0.0067 with a 95% interval spanning zero. This analysis cannot identify the independent contribution of the GNN or entropy.

## Replicate

From the rohu directory, run the following with Python and NumPy. The first command uses only committed inputs. The second optionally verifies predictions using the Windows G7 build and python-chess.

```powershell
.\.venv\Scripts\python.exe research\studies\01-presearch\analyze.py
.\.venv\Scripts\python.exe research\studies\01-presearch\score.py
```

[Board outcomes](../../../experiments/g7/fresh.jsonl) | [Predictions](predictions.json) | [Analysis](analyze.py) | [Results](results.json) | [Index](../../README.md)
