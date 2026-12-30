# Study 03 | Which inputs help choose the next search?

Local prospective analysis plan. Freeze this document, programs, model coefficients, position list and search binaries before generating any new utility labels. This is a follow-up to Studies 01 and 02. We already know the older experiments and outcomes of the source games.

## Interventions

Hold the G6 Joint Hybrid move selector and its graph ordering fixed throughout. Only the columns available to a separate computation predictor change. Define B as the G7 basic inputs (budget, mobility, occupied count, check, captures) plus counts of each side's pawns, knights, bishops, rooks and queens and absolute and signed material balance in pawn units (1,3,3,5,9). C contains four graph edge counts. N contains the frozen graph network's value, absolute value, dispersion, error, information gain and risk. H is normalized policy entropy. Information gain remains in N, so H3 refers specifically to move-policy entropy.

Fit B, B+C, B+N, B+H, B+C+N and B+C+N+H independently. Include the original five basic features, raw H, G6's time multiplier and the original G7 specification for context. Every fitted predictor uses 60 depth-two squared-error gradient boosting trees, learning rate 0.045, minimum leaf size 240, seed 71. Report four-fold opening-family grouped validation on the original G7 training partition. Refit on that whole partition without tuning. The frozen encoder can have seen training-fold boards.

## Board sample and cost calibration

Use Study 02's 2,400 evaluation pairs as sampling clusters. Combine their two games, take candidate decision positions 6 through 99 plies after the book, remove terminal and forced boards and deduplicate by legal four-field FEN. Exclude Study 02 starts and the previous corpus, opening and Study 01 keys recorded by its exclusion code. Draw 16 per cluster without replacement, seed 330401. Skip clusters with insufficient unique boards. Require at least 2,200 complete groups. No use of game score, prior targets or teacher scores to select positions. These are new independent-search starts drawn from known games, not new games or unseen opening families.

For each board use the G7 label generator to compare 5,000 versus 10,000 nodes with fresh tables. When moves differ, Stockfish 19 assesses each separately at 8,000 nodes. Signed gain is the difference of 50 tanh(cp/400) from the mover's perspective. Equal moves give zero. Exclude no valid cases based on gain. Score each policy by doubling exactly eight searches per group, sorting by prediction with stable ties favoring later positions in the randomized list. This fixes requested expenditure at 120,000 nodes per group without estimating a clock multiplier. Report actual nodes separately. Inference cost is common and excluded. The result measures batched allocation under a fixed node quota, not an online clock policy.

## Locked primary comparisons

1. H2 tests whether adding C and N jointly to B improves average utility per board.
2. H3 tests whether adding H to B+C+N improves average utility per board.

A group's benefit is the sum of the eight selected gains divided by 16. Random selection has expected benefit half the mean of all 16. Compare paired group differences across all eligible groups. Bootstrap whole opening pairs 50,000 times using seed 330402, with two-sided 97.5% percentile intervals for each primary contrast (Bonferroni familywise 5%). Support a positive effect if its lower endpoint exceeds zero. An interval crossing zero leaves the effect unresolved. Resample 40 whole opening families as a sensitivity check, retaining group weights. Secondary contrasts, mean squared error, clipping signed gain at 10 points, tie frequency and the remaining feature sets are descriptive. No outcome-driven stopping.

This experiment tests incremental information in the features. It cannot compare the GNN architecture to a capacity-matched non-graph encoder, establish a causal role for entropy in the underlying policy or measure Elo.
