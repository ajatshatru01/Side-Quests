# Rohu G6 Joint Native — research novelty assessment

**Verdict.** A plausible original integration of established methods. The best candidate contribution is how a single root graph evaluation controls a classical search. The evidence does not establish a new graph operator, entropy measure, search algorithm, or a first-in-literature claim.

## What the executable does

The [native entry point](../../engines/g6/standalone.cpp) invokes [the graph model](../../engines/g6/search.cpp) once at a nonterminal root. The [graph](../../engines/g5/graph.hpp) represents 64 squares with attack, defense, absolute-pin and x-ray relations. A shared encoder produces a move policy and inputs to four bootstrapped value estimators, a risk predictor and an error predictor. [Joint training](../../engines/g6/joint.py) updates the encoder and heads while keeping the random priors fixed. SPSA separately fits the controller. The training gradients do not pass through alpha-beta or the clock.

1. The policy is adjusted for exchanges and forcing moves. For eligible quiet moves, [alpha-beta](../../engines/classic/src/search.cpp) adds an integer ordering bonus of 6,189 times the square root of the adjusted prior to the existing root history score.
2. The same evaluation supplies normalized Shannon entropy H, standardized value-head disagreement I and temperature-scaled horizon risk R. The clock multiplier is exp(2 × [0.405(H − 0.55) + 0.157(I − mean I) + 0.679(R − mean R)]), clipped to 0.35–2.75 before clock safeguards. This applies to game clocks. An explicit node limit bypasses adaptive timing.
3. Classical search scores the moves. The neural mean value is not the leaf evaluator. The error head is trained but does not weight native alpha-beta results. Native play does not run the experimental MCTS modes.

## Closest prior work

| Precedent | Overlap | Remaining distinction |
|---|---|---|
| [Rigaux and Kashima, AlphaGateau, NeurIPS 2024](https://arxiv.org/abs/2410.23753) | Chessboard squares as graph nodes, attention with edge information, move policy and value | Rohu uses four explicit relation channels and guides classical root search. The broad graph-policy idea predates Rohu. |
| [The Neural MoveMap Heuristic in Chess](https://pradu.us/old/Nov27_2008/Buzz/research/parallel/movemap_heuristic.pdf) | Neural move ordering, including weighted combinations with the history heuristic | Rohu restricts its hints to quiet root moves and reuses the prediction for timing. |
| [Rheude, Time Management in Chess with Neural Networks and Human Data](https://ml-research.github.io/papers/rheude2021time.pdf) | Neural time allocation integrated with chess engines, including Stockfish 13 | Rohu uses uncertainty features from its own policy and teacher labels instead of imitating human clock behavior. |
| [Allie, Human-aligned Chess with a Bit of Search](https://arxiv.org/html/2410.03893v1) | One chess model supplies move, value and compute guidance | Allie predicts human pondering time and scales MCTS. Rohu combines uncertainty signals to control an alpha-beta clock. |
| [KataGo time management, lines 59–69](https://github.com/lightvector/KataGo/blob/master/cpp/search/searchtimehelpers.cpp#L59-L69) | Exponential policy-entropy and surprise terms adjust thinking time in Go | Rohu uses a pre-search, legal-move-normalized entropy signal alongside internal disagreement and learned risk. Entropy-sensitive time control itself has clear precedent. |
| [Stockfish search](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp) | Adapts time to evaluation changes and search stability | Rohu makes the allocation before iterative deepening, using a learned graph representation. |
| [Osband et al., Randomized Prior Functions](https://arxiv.org/abs/1806.03335) and [Lan et al., Learning to Stop](https://arxiv.org/abs/2012.07910) | Randomized prior ensembles and uncertainty-guided computation have separate precedents | Rohu combines these ideas with a supervised chess horizon-change target. The disagreement score is a proxy, not measured information gained by searching. |

This targeted review covered public papers and engine code on graph chess networks, neural move ordering, clock allocation, uncertainty and adaptive search. No exact match for the full combination emerged from the reviewed sources. That does not rule out other engines, unpublished implementations or differently indexed work.

## What would distinguish a research contribution

The [match archive](README.md) supports an exploratory result on one machine and opening book. The standalone comparison (+16.7 Elo) tests the complete system. The entropy comparison (+25.8 Elo) used the DLL at a different clock. Those numbers cannot be added or subtracted to estimate the contribution of the graph. The fixed-node ordering result (−5.3 Elo, interval −22.4 to +11.7) is inconclusive.

**[Follow-up experiment completed](../allocation/README.md).** On new openings with actual spending matched to within 1%, neither the constant nor the shuffled comparison showed a clear advantage for position-specific entropy. The independent value of the entropy signal remains unresolved.

**Graph-specific evidence.** Compare a retrained feature-matched grid or nonrelational model with the graph model at similar measured latency and policy strength. Cross encoder choice with entropy on/off, then ablate disagreement and risk separately. Check whether extra time actually reduces move regret at high-priority positions. A large change in a teacher's evaluation can occur with the same best move at both depths.

**Suggested claim.** We evaluate a root-only graph network that supplies move-ordering priors and uncertainty-based time allocation to an alpha-beta chess engine. In paired short-clock matches, the integrated engine outscored its classical predecessor. Equal-node testing left the independent benefit of graph-based ordering unresolved.
