# Dynamic information during chess search

## Prior work and research question

[Hansen and Zilberstein](https://www.cs.cmu.edu/~eugene/refs/f-thesis/Hansen-zilberstein-01.pdf) frame monitoring an anytime algorithm as a decision under computational costs. A monitor is useful only if its decisions repay the cost of gathering evidence. [Lan et al.](https://arxiv.org/abs/2012.07910) learned when to stop Monte Carlo simulations in Go and NoGo. In chess, [Stockfish 19](https://github.com/official-stockfish/Stockfish/blob/sf_19/src/search.cpp#L530-L536) already uses best-move instability and search effort to adjust its thinking time. [Russek et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC12553403/) motivate measuring potential improvement in a decision instead of treating all effort as equally valuable.

Study 04 asks how much an observed iteration changes the estimate of whether the *next* iteration is worthwhile. The distinctive experiment here is a controlled comparison against Rohu's frozen root predictor. Adaptive stopping itself has substantial precedent.

## What is measured?

G7 predicts initial value of computation before alpha-beta. G8 retains that predictor, ordering and hard time limit. For each completed iterative-deepening depth $d$, let $n_{dm}$ count all nodes entered below legal root move $m$ at that depth, including reduced probes, re-searches and aspiration retries. Define $p_{dm}=n_{dm}/\sum_j n_{dj}$. The monitor tracks

$$
H_d=-\frac{\sum_m p_{dm}\log_2 p_{dm}}{\log_2 M},\qquad
D_d=H_{d-1}-H_d.
$$

Here $M$ is the number of legal root moves. The convention is $0\log 0=0$. Positive $D_d$ means search effort concentrated. It can also reflect a favorable move order, a hash hit or more pruning. Root move scores often contain only bounds. We do not turn them into probabilities.

If two iterations put all their effort on different moves, both entropies can be zero. The Jensen-Shannon divergence still registers the redistribution. In bits, with $h$ denoting unnormalized Shannon entropy,

$$
J_d=h((p_{d-1}+p_d)/2)-[h(p_{d-1})+h(p_d)]/2.
$$

The monitor also records $1000D_d/w_d$ for iteration cost $w_d$ in nodes. These are effort statistics. A separate diagnostic measures **predictive information** through log loss on held-out boards. For the event $C$ that the next attempt changes the returned move, compare models by averaging $\log_2 [P_{\rm full}(C)/P_{\rm baseline}(C)]$ using the probability assigned to the observed binary outcome. This score can be negative for imperfect estimators. It measures improvement over the chosen model class, not an exact information-theoretic property of chess.

## Training examples

The trace generator used 19,152 positions, eight per retained Study 03 pair, separated by opening prefix. A new game clears the tables for each board. The same tables persist across depths within one search. The engine records only completed non-mating depths. At each eligible stage, the outcome of attempting another iteration is observed from the same search. If there is no subsequent non-mating stage, the final returned move supplies the outcome. This includes reaching the 100,000-node limit without completing another depth and early mate termination.

The eligible range is depth at least 4 and cumulative work from 1,000 through 50,000 nodes. The position generator and human clock budgets are absent from the label. The reference is Stockfish 19, one thread, 4 MiB hash, a fresh game per candidate and an 8,000-node root-restricted search. Repeated candidates within a board reuse their reference score. Equal choices have zero measured benefit. For distinct choices, the label is

$$
Y_d=50[\tanh(Q_{d+1}/400)-\tanh(Q_d/400)].
$$

The scores are centipawns from the mover's perspective with mate mapped to signed 10,000. This is a one-step signed gain. It omits delayed benefits beyond that step, the future cost of consuming game time and possible mistakes by the teacher. A chess engine may have to continue through several uninformative iterations before finding a refutation.

## Model and integration

The signed model uses squared-error boosting, 240 observations per leaf minimum, maximum depth two, learning rate 0.05 and seed 440314. Validation selected 40 of 20, 40, 60, 80 and 100 trees. Separate binary classifiers use 100 histogram-boosting iterations with up to eight leaves for diagnostic log loss. Only the full signed model is embedded in the engine. No classifier or Stockfish process participates in live play.

| Feature indices | Inputs available at the current checkpoint |
|---|---|
| 0 to 4 | G7 predicted utility, graph policy entropy, legal count, depth and cumulative nodes |
| 5 to 8 | Iteration nodes, ratio to prior iteration work, absolute score, absolute score drift |
| 9 to 12 | Preferred move changed, stable streak, cumulative switches, leading move's node share |
| 13 to 16 | Effort entropy, decline, Jensen-Shannon divergence, decline per 1,000 nodes |

Features 0 to 4 define the static comparison, 0 to 12 the stability comparison, and all features the full estimator. Static here includes current depth and cumulative work. None of the predictors receives the result or cost of the next iteration.

For predicted gain $\hat g$, standardize using training predictions on checkpoints with at least 5,000 nodes, $z=(\hat g-0.23544)/0.15914$. The fraction of G7's hard target used as a stopping threshold is

$$
f=\operatorname{clip}\left(0.5\frac{\mathrm{StopScale}}{1000}(1+0.32z),0.20,0.88\right).
$$

After a completed iteration, stop if elapsed time meets the rounded threshold, otherwise start another iteration. The threshold can move after each depth. The original hard time check may interrupt that next iteration. The model was learned, while this mapping and its bounds are engineering choices. G8 uses G7's half-budget rule below depth four or with a target under 10 ms. Fixed-depth, explicit movetime, node and infinite commands bypass learned timing. Clocked forced replies return immediately.

## Data and replication

From rohu, use the existing Windows Python environment with NumPy, python-chess, scikit-learn 1.7.0 and Zig. The match control is the instrumented G7 executable from Study 02 with its base scale set to 1. Its build can be regenerated with the Study 02 build script. The standard release G7 is used for parity checks. Reproduction of the book and teacher labels requires the original research corpora and local Stockfish 19 installation. Do not replace archived results when running a new trial. Use an isolated working copy with an empty experiments/study04 directory.

1. Build the trace variant with engines/g8/build.cmd trace. Run [book04.py](book04.py) and [traces.py](traces.py).
2. Run [train.py](train.py) to produce the coefficient header, diagnostics and held-out predictions. Run engines/g8/build.cmd, then [verify.py](verify.py).
3. Run [run.py](run.py) for pilot calibration, followed by [analysis.py](analysis.py) with argument pilot. Use [launch.py](launch.py) to run the [evaluation runner](evaluation.py). It separates the book import path from Windows worker startup by freezing in a fresh process first. Its manifest requires exact local files for resumption.
4. The [analysis](analysis.py) with argument test reconstructs the games and recomputes bootstrap intervals. The [cross-check](audit.py) independently tallies scores and node and time totals. Clocked play is sensitive to machine load.

The training trace is gzip JSON Lines. Each stage stores current move, continuation move, 17 inputs, additional nodes, and whether another non-mating depth was recorded. The held-out NPZ stores opening ID, family, board ID, move-change indicator, gain, additional nodes, next-stage indicator and the same inputs. Each fitted model has two saved prediction columns, signed gain and change probability.

Each match pair contains both games in G8-White then G8-Black order, regardless of execution order. Fields 0 through 3 of a move record are move, remaining ns, elapsed ns and nodes. Forced replies end there. Fields 4 through 22 store the G7 estimate, multiplier, target and 16 starting features. Field 23 records last reported depth. G8 also records the learned stop flag, completed depth, nodes at the last monitored iteration, soft threshold, predicted gain, effort entropy, decline, divergence, stable streak and cumulative switches. A move that loses on time is recorded but not added to the PGN.

The study added compile-time hooks to shared source files. To verify the historic Study 02 source hashes, use its archived checkout at commit `17e7b39`. The prior G7 executable itself was unchanged. For Study 04 the original freeze identifies the instrumented G7 control and the final G8 binary.

[Study design](design.md) | [Training report](../../../experiments/study04/training.json) | [Monitor](../../../engines/g8/stopping.hpp) | [Trained model](../../../engines/g8/model.hpp)
