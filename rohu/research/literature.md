# Prior work and what it means for Rohu

**Question.** Can features available before expensive deliberation predict the improvement that deliberation would buy? This targeted review covers metareasoning, chess time management, graph representations, adaptive search and allocation across tasks. It is a narrative review of primary papers and implementations. It does not establish priority or exhaust unpublished work.

## Choosing computations is itself a decision

[Hay, Russell, Tolpin and Shimony, *Selecting Computations: Theory and Applications*](https://arxiv.org/abs/1207.5879) treat the selection of simulations as a decision problem. A computation is useful insofar as it improves the eventual action enough to justify its cost. This gives Rohu a reason to measure what happens to the chosen move, even when the internal score moves dramatically.

[Callaway and colleagues, *Learning to Select Computations*](https://arxiv.org/abs/1711.06892) learn an approximate policy for choosing computations through Bayesian metalevel policy search. This is strong precedent for learning computational control. Rohu estimates the gain of one specified budget increase. It has yet to learn a sequential policy for allocating an entire game clock.

[Hansen and Zilberstein, *Monitoring and Control of Anytime Algorithms*](https://www.cs.cmu.edu/~eugene/refs/f-thesis/Hansen-zilberstein-01.pdf) study when to monitor and stop a running algorithm. Monitoring has a cost, and partial results reveal information. Their framework motivates testing whether an early search trace is worth obtaining after we already have a cheap board representation.

## Chess separates three prediction targets

| Target | Prior work | Implication |
|---|---|---|
| How long would a human think? | [Rheude, *Time Management in Chess with Neural Networks and Human Data*](https://ml-research.github.io/papers/rheude2021time.pdf) and [Zhang et al., *Human-aligned Chess with a Bit of Search*](https://arxiv.org/abs/2410.03893) | Allie varies MCTS effort using predicted human thinking time. A human time label is relevant to imitation. It can also reflect habit, skill and pressure. |
| Where do humans benefit from planning? | [Russek et al., *Time Spent Thinking in Online Chess Reflects the Value of Computation*](https://pmc.ncbi.nlm.nih.gov/articles/PMC12553403/) and [Kuperwajs et al., *Exploring Resource-Rational Planning Under Time Pressure in Online Chess*](https://cocosci.princeton.edu/papers/KuperwajsTime2025.pdf) | Shallow and deeper decisions give a way to estimate potential benefit. Human timing associations do not measure the causal effect of changing Rohu's clock. |
| Where does this engine benefit? | [G7 label generator](../engines/g7/label.py) and [fixed-budget intervention](../experiments/g7/methods.md) | Hold the move selector fixed, compare decisions under two node limits and score both candidates independently. A new search algorithm can change the correct allocation. |

The closest engineering control is a search that adapts as evidence arrives. [Stockfish 19 search](https://github.com/official-stockfish/Stockfish/blob/sf_19/src/search.cpp) uses search-derived indicators such as changes in the preferred move. [Lan et al., *Learning to Stop*](https://arxiv.org/abs/2012.07910) study dynamic simulation counts in MCTS for Go and NoGo. A decision can be unstable because alternatives are nearly equivalent. Comparing the utilities of the moves tests whether resolving that instability matters.

## What the representation adds

[Rigaux and Kashima, *Enhancing Chess Reinforcement Learning with Graph Representation*](https://arxiv.org/abs/2410.23753) investigate graphs in a chess reinforcement-learning framework. Graph-based chess learning has clear precedent. Rohu's narrower question is whether relations and neural outputs improve prediction of **signed additional search benefit** over cheap features. A better graph policy can change the search being measured. To isolate the predictor, keep the search policy constant for every feature set.

[Damani et al., *Learning How Hard to Think*](https://proceedings.iclr.cc/paper_files/paper/2025/file/ff414825df833edb8b1839e3d5d495e9-Paper-Conference.pdf) study allocation of language-model compute across inputs before responding. This is a close analogue of a batch of chess boards. A game creates a harder problem because the next inputs depend on today's move. A batch result alone cannot establish a better clock policy.

## Contribution and open alternatives

Rohu combines a relational root encoder, policy entropy and disagreement features with a separately learned estimate of what a specific alpha-beta search gains from more nodes. A defensible research contribution is a **controlled comparison of these predictors under the same search intervention**, with explicit evidence about failures to transfer to games. Neural time allocation, chess graphs and rational metareasoning each have prior art.

Three explanations remain compatible with the evidence.

- **Basic features explain most of the gain.** The fresh comparison against a model of budget, mobility, occupancy, check and captures has a confidence interval crossing zero. Test a stronger cheap model and include evaluation cost.
- **The signal predicts the teacher's preferences.** Re-evaluate decisions with more teacher effort and a second evaluator. A stable result should survive plausible reference choices.
- **Search benefit is real but mistimed.** Cleared-table decisions omit warm caches, clock pressure and future opportunity cost. Compare a starting estimate with a controller updated after a completed iteration.

[Earlier G6 novelty review](../experiments/g6-joint/novelty.md) | [Formal definitions](theory.md) | [Research index](README.md)
