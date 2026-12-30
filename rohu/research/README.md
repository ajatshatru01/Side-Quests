# Rohu research

**[Study 04](studies/04-stopping/README.md) tested a learned stopping rule during search.** Effort redistribution modestly improved prediction of move changes. G8 Experimental scored 49.78% against G7 at matched time over 4,800 games (-1.52 Elo, 95% interval -7.67 to +4.71). G7 remains the playing baseline.

**[Study 03](studies/03-features/README.md) tested H2 and H3 on 38,304 positions.** Graph counts and network outputs improved the estimated benefit of extra search by 0.02994 utility points per board over a material-aware baseline. Adding policy entropy changed it by -0.00664. Both adjusted intervals included zero. The separate contributions remain unresolved.

**[Study 02](studies/02-clock/README.md) supports H4 at 2 s + 30 ms.** Adaptive G7 scored 51.80% over 4,800 games versus a calibrated constant controller using the same neural network and search. The estimated gain was +12.53 Elo [6.01, 19.06]. It spent 0.55% more time, within the prespecified 1% tolerance, and searched 1.02% fewer nodes. This contrast isolates the timing policy as a whole. H2 and H3, concerning graph features and explicit entropy separately, remain open.

**Can a system tell which decisions deserve more thinking before doing the extra work?**

In Rohu's archived chess positions, **yes, on average**. The frozen G7 predictor used only the current position and a proposed node budget. A simple threshold allocated extra search to 72% of positions. At the same requested cost, those choices earned **0.539 utility points per board** above shallow search, compared with **0.453** for random placement. The difference was **+0.085**, with a 95% opening-bootstrap interval of **+0.041 to +0.130**. [Study 01](studies/01-presearch/README.md) explains the comparison and its limitations.

The experiment measures a teacher's assessment of the chosen move. It reuses 4,160 boards from earlier games. It cannot establish an Elo gain, the independent value of entropy, or the best use of a full game clock. G7 was approximately level with classical Rohu over [1,040 direct games](../experiments/g7/README.md).

## Reading guide

| Question | Document |
|---|---|
| What is the difference between uncertainty, expected gain and resource cost? | [Formal model](theory.md) |
| Who has studied this in chess, AI and human decisions? | [Annotated literature review](literature.md) |
| What has Rohu tried, from classical search to G7? | [Evidence register](history.md) |
| Can the deployed predictor identify promising boards individually? | [Study 01 and reproducible analysis](studies/01-presearch/README.md) |
| Does allocating time by predicted benefit improve game results? | [Study 02 findings](studies/02-clock/README.md) and [original protocol](protocols/02-clock.md) |
| Which features help rank positions for additional search? | [Study 03 findings](studies/03-features/README.md) and [analysis plan](studies/03-features/plan.md) |
| Can the engine learn when to stop during search? | [Study 04 findings](studies/04-stopping/README.md) and [dynamic information measures](studies/04-stopping/methods.md) |
| Where are the original matches and model files? | [Experiment archive](../experiments/README.md) and [engine overview](../README.md) |

## Research practice

Keep executable implementations in engines, original runs in experiments and cross-study analysis here. Link the original records so corrections can be traced. Preserve unsuccessful and inconclusive tests. Distinguish studies using new data from new analyses of old data.

For each new study, record the following before interpreting results.

1. **Question and status.** Specify an estimand, a comparator, the unit of analysis and whether the study is proposed, exploratory or confirmatory.
2. **Design.** List inputs available at decision time, training and evaluation exclusions, seeds, hardware, clocks, costs, sample size, failure handling and stopping rule.
3. **Evidence.** Save executable and dataset identifiers, raw outcomes, reproducible analysis commands and uncertainty intervals. Mark any data unavailable in a clean checkout.
4. **Interpretation.** Separate move agreement, teacher utility, latency, relative Elo and calibrated engine performance. Identify plausible competing explanations and a test that could distinguish them.

The new analysis can be run from the rohu directory with Python and NumPy. No Stockfish download, model retraining or local training corpus is required.

```powershell
.\.venv\Scripts\python.exe research\studies\01-presearch\analyze.py
```
