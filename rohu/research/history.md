# Rohu evidence register

Each row links to the surviving evidence. A prediction benchmark, a controlled intervention and a game match answer different questions. The links preserve the original reports, including unsuccessful comparisons. Historical results without raw logs are marked as summaries.

| Stage | Question and design | Finding and boundary |
|---|---|---|
| [0.5 to 0.7](../README.md#development-history) | Can reply entropy, score intervals, graph structure and reuse guide classical search? | Historical design summary. These versions introduced experimental controls. The fast reference retained for later comparisons is 0.8. |
| [0.8 feature tests](../experiments/classic/strength_08.md) | Add incremental graph, tactical and adaptive features under depth and clock limits. | The clocked combined arm scored 19/26/19 against the 0.7 combination. Small samples. See also the [64-game rating summary](../experiments/classic/rating_08.md). |
| [Graph policy](../experiments/classic/graph_proof.md) | Compare conditional move models across 32 opening groups and 1,129 positions. | Top-choice teacher agreement rose from 17.9% to 24.5%. Agreement measures imitation. It gives no Elo estimate. |
| [G1 to G3](../README.md#development-history) | Move to policy-guided MCTS, learned uncertainty, native inference and attention pooling. | Historical summaries. The retired G3 checkpoint limits reproduction. Some later comparisons survive as [game records](../experiments/g4/pairs.jsonl). |
| [G4](../experiments/g4/results.md) | Train attention and graph layers end to end. Add tactical search, disagreement and persistent trees. | 480 archived games across comparisons. G4 scored 65.6% against G3 on the clock and 4.7% against 0.8 in small panels. |
| [G5](../experiments/g5/results.md) | Add incremental graph updates, instability prediction, static exchanges and transposition reuse. | 576 archived games. G5 scored 60.9% against G4 on the clock but lost all 32 against 0.8. [Worked position](../engines/g5/HOW_IT_WORKS.md) and [risk diagnostics](../experiments/g5/risk.json). |
| [G6 pilot](../experiments/g6/README.md) | Compare shared representations, MCTS exploration and hybrid search. | 144 pilot games. Hybrid beat G5 by 15 wins and a draw at 20 ms. The move selector also changed. [Experimental modes](../engines/g6/README.md). |
| [G6 Joint](../experiments/g6-joint/README.md) | Jointly train graph and heads, tune four controls by [SPSA](../experiments/g6-joint/spsa.jsonl), compare native and Python UCI. | 256 tuning games and 5,200 evaluation games. Native scored +16.7 Elo [2.3, 31.2] versus 0.8 at 1 s + 15 ms. Python overhead materially affected comparisons. |
| [Spending controls](../experiments/allocation/README.md) | Match time against a constant and shuffled entropy. Separately vary spending and fixed-node ordering. | 4,160 games. Real entropy versus constant scored +6.7 Elo, versus shuffled -4.7. Ordering at 12,000 nodes scored -1.3. All intervals crossed zero. |
| [G7 learning](../experiments/g7/methods.md) | Estimate signed utility change from a budget doubling using a frozen graph encoder. | 23,851 positions across training, validation and test. The 3,964 test boards were held out for the new regressor. The upstream encoder had access to the corpus. [Training metrics](../experiments/g7/training.json). |
| [G7 competition](../experiments/g7/README.md) | Compare G7 against G6 and 0.8 across 520 paired openings per opponent. | 2,080 games at 500 ms + 8 ms. Relative Elo -11.0 versus G6 and +1.0 versus 0.8. No reliable advantage. [Latency samples](../experiments/g7/speed.json) show faster clocked replies with a cap. |
| [G7 fresh boards](../experiments/g7/fresh_summary.json) | Spend extra nodes on four of eight boards per opening. | G7 gained 0.407 points per board, G6 0.298. Removing explicit entropy gave 0.400. Neither the entropy increment nor the comparison against basic features was decisive. |
| [Stockfish 19 calibration](../experiments/g7/stockfish19/README.md) | Six opponent settings, three clocks and a separate lower-load repeat. | 1,920 games. Local estimate 2,519 [2,481, 2,557] at 10 s + 100 ms. Shortest-clock G7 flags fell from 109 to zero with lower concurrency. No human rating conversion. |
| [Study 01](studies/01-presearch/README.md) | Can a single board trigger more search without inspecting the other boards? | Reanalysis of the same 4,160 boards. The training-mean threshold beat matched random allocation by 0.0853 utility points per board. No new match evidence. |
| [Study 02](studies/02-clock/README.md) | Does learned timing improve game score at comparable total spend? | 240 pilot games and 4,800 evaluation games. G7 scored +12.53 Elo [6.01, 19.06] against the calibrated constant G7 controller, with a 0.55% time increase inside the planned tolerance. H4 passed at this clock. |

## From the original research questions to evidence

The supplied G5 compendium and G5/G6 mathematical specification framed the research agenda. Their proposals and the tested systems differ in scope. The original files remain outside this repository.

- **Representation and uncertainty.** Trace the [four relations](../engines/g5/graph.hpp), [message passing](../engines/g5/g4.cpp), [joint training](../engines/g6/joint.py) and [estimator heads](../engines/g6/search.cpp). Predicting evaluation instability and improving the selected action are separate tasks.
- **MCTS controls.** The [pilot report](../experiments/g6/README.md) identifies which modes received head-to-head tests. Having code for an experimental arm does not establish its strength. A combined A5 benefit remains unverified.
- **Optimization and inference.** [SPSA settings](../experiments/g6-joint/tuned.json) apply to G6 Joint. G7 uses the inherited ordering strength and a new regression controller. The neural weights were not retrained for G7.
- **Opponent modelling and practical play.** Playing weakened Stockfish measures performance against those settings. Learning an opponent-specific policy or contempt setting remains a proposal.

For interpreting the records, start with the [experiment archive](../experiments/README.md), [G6 novelty review](../experiments/g6-joint/novelty.md) and [formal definitions](theory.md). Avoid summing repeated analyses as independent experiments.
