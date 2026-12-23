# How Rohu G5 chooses a move

Think of two graphs. The first describes the relationships between pieces in one position. The second links positions that G5 explores while looking ahead. The first graph helps evaluate a position. The second helps decide how much time each candidate deserves.

## A position you can reproduce

Run `python explain.py` in the G5 environment. The default example is the Italian Game after 1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5. White is to move. The script accepts a quoted FEN and an optional simulation count for other examples.

The bishop on c4 attacks f7. The king on e8 defends f7. The knight on f3 attacks e5 and the knight on c6 defends it. These four links help explain why taking either pawn immediately looks expensive. With 512 fresh simulations G5 searched d3 153 times and castling 148 times. It played d3 even though castling began with the largest prior. Disabling the exploration bonus still produced d3. Disabling the exchange evaluator changed the choice to castling. These are decisions in one position, not evidence of overall strength.

## 1. Make a graph of the board

In [graph.hpp](graph.hpp), every square is a vertex, including empty squares. Each carries 22 numbers. Thirteen identify a friendly or opposing piece type or an empty square. The others describe location relative to the side to move, en passant, occupancy by side, castling rights and check.

The four directed relations are stored as 64-bit sets of incoming sources for each destination.

| Relation | What the link represents |
|---|---|
| Attack or control | A piece reaches an enemy piece or an empty square. |
| Defense | A piece reaches a friendly occupied square. |
| Absolute pin | The pinned piece and its king are linked in both directions. |
| X-ray | A sliding piece could reach a square if the first blocker disappeared. |

Absolute pins limit normal attacks to the king line. An x-ray is a potential interaction, not proof that a discovered attack is legal. The separate chess rules engine decides move legality.

G5 stores the links in the search node. After a move it reuses unaffected links, rebuilds the moved and captured sources, checks aligned sliders, and reconsiders pieces on king rays. It reclassifies attacks and defenses for the new occupants. The 22 vertex features refresh for the new side to move. King moves, castling and en passant fall back to a full reconstruction. This is incremental graph maintenance. The neural network still runs on the whole graph.

## 2. Predict the policy and value

The original G4 network is retained in [g4.cpp](g4.cpp). It projects each 22-number vector to 48 features. In each of two rounds, a square collects four separate sums of messages from its neighbors. Edge attention gives each source a weight based on its piece type, its target type and the relation. Incoming weights are normalized and multiplied by the original in-degree. Each square adds a learned transformation of these messages and its own state to its current embedding.

The move head reads the source and destination embeddings, promotion type, capture and castling flags. Two global attention pools let the model look at important occupied squares and adjust all legal-move scores. The tactical adjustments below happen before the final softmax. This produces the **policy**, a set of positive move priors that sum to one.

The network also has four value branches with a common encoder. Their mean is the base value. The value approximates a transformed teacher score from the side to move, bounded between −1 and +1. It is not a predicted winning percentage.

### What is independent in G5?

Two separately initialized neural networks have no shared trainable weights with each other or the base model. Each sees the same graph summarized by [summary.hpp](summary.hpp). There are 676 typed edge counts and 84 piece statistics, plus the check flag and seven unused entries in a 768-element buffer. The statistics describe counts, centrality, rank, attacked and undefended pieces, protection, local attack imbalance and pins. Each model has two hidden layers of 64 and 32 units.

They trained with seeds 510 and 511 for four passes over the same million positions. These are independent parameter sets with correlated training data. They are smaller than the policy network and do not cast separate policy votes. G5 uses 70% of the base estimate and 15% of each independent value. These are engineering choices.

In the Italian example the three estimates were +0.1573, +0.3059 and +0.3697. Their weighted mean is +0.2115 for White. The unchanged base and the two extra networks are distinguishable in the ensemble ablation, which disables the independent networks together.

## 3. Evaluate exchanges on the graph

[see.hpp](see.hpp) implements static exchange evaluation (SEE). For a capture G5 looks up attackers of the destination in the updated graph. It tries the least valuable legal recapture, refreshes the graph, and follows further recaptures on the same square. A side can decline a losing continuation in this approximation. The graph updates can reveal a previously hidden bishop, rook or queen. King safety is checked by making each candidate move.

The exchange values are pawn 100, knight 320, bishop 330, rook 500 and queen 900 centipawns. Promotions include the material gained. G5 assumes a queen when a recapturing pawn promotes. The algorithm approximates a local sequence and can miss a sacrifice with compensation elsewhere, an intermediate check or a stronger alternative recapture.

For Bxf7+ the local calculation gives a pawn for a bishop, or −230 cp. The move prior falls from 2.27% with SEE disabled to 1.13% with it enabled. G5 still considers the move. The SEE adjustment is the exchange score divided by 320 and clipped to ±1.35 logit units. Checks, promotions and non-losing captures receive a further 0.30 outside check. At a new leaf, G5 can take one extra selection if in check or if a forcing move has prior above 12%. The reply can be quiet. The engine always scans for immediate mate at the root.

## 4. Decide where extra search might help

Three different numbers are involved. They answer different questions.

**Policy entropy.** Are the move priors spread out? For legal move probabilities p and K legal moves, G5 computes Shannon entropy divided by log₂(K). A single move gets zero by convention. Close to zero means the prior concentrates on a move. Close to one means the network gives many moves similar probabilities. G5 enables the extra exploration bonus only above 0.35. A high value can occur in a quiet, easy position too.

**Ensemble information gain.** Do the value models disagree? Convert each model value v into a hypothetical binary probability q = (1 + v) / 2. With binary Shannon entropy h and model weights w, the calculation is

`I = h(sum(w × q)) − sum(w × h(q))`.

This is the mutual information between model identity and a hypothetical binary outcome. Identical estimates give zero. The Italian example gives 0.005482 bits. The model values came from centipawns, so I is a proxy for uncertainty. It does not measure how many bits the next simulation will actually reveal about the best move.

**Learned risk.** Does a deeper search tend to change the evaluation? A separate neural classifier uses the graph statistics. The event is an absolute change of at least 0.18 between tanh(cp/360) at 160 and 4,000 Stockfish nodes. This threshold is in transformed value units. It is not an 18-centipawn threshold. In the example the estimated risk is 16.97%. Stockfish supplied offline labels and is absent from actual G5 searches.

The model used 13,000 training positions and 3,000 disjoint calibration positions. After reviewing the first model's poor probability calibration, I fitted a slope and intercept on the calibration set and checked the same 2,194 held-out positions again. The final Brier score was 0.1185 versus 0.1226 for predicting a constant training frequency. Lower is better. The risk estimate has predictive signal, but this comparison has been inspected during development and deserves confirmation on fresh openings.

## 5. Search, reuse work, then choose

[search.cpp](search.cpp) uses policy-guided Monte Carlo tree search (MCTS). Each simulation repeatedly selects the highest-scoring outgoing edge until it reaches a new leaf, a terminal position or the depth limit. The score is

`Q + 1.65 × prior × sqrt(1 + parent visits) / (1 + move visits) + bonus`.

Q is the average backed-up value for that move. An unvisited move starts from the parent value minus 0.15. Above the policy entropy threshold, the extra bonus is

`min(0.20, 2 × I + 0.18 × risk) / (1 + move visits)`.

G5 uses the child's signals once evaluated, otherwise the parent's. The bonus shrinks with repeated visits. Entropy off removes both contributions. Risk mode keeps the risk contribution behind the same policy entropy gate. LearnedRisk off removes just the risk contribution. These controls isolate different hypotheses.

The leaf value changes sign at each step back toward the root because players alternate. Checkmate scores −1 for the side without a legal reply. Stalemate, insufficient material, threefold repetition and the fifty-move threshold score zero. When the budget expires the most visited root move wins, with its prior as tie-breaker. A mate in one takes priority.

**Persistent search** follows the played moves through the previous tree and keeps the matching subtree. It discards other branches. A changed history, starting FEN, model, option or new game invalidates the retained tree. A fresh FEN without the old move sequence cannot establish continuity. Roots above 100,000 inherited visits are reset.

**Transpositions** occur when different move orders reach the same position. A table local to each search indexes newly expanded positions by the board's 64-bit Zobrist key. The key describes pieces, side, castling and relevant en passant state. It does not fully describe the history needed to claim a draw. G5 checks the current repetition and fifty-move conditions before reuse. It shares the full node only at equal search depth when both arrivals reset the halfmove clock. Otherwise it copies static estimates and move priors, clears outgoing visit counts and child links, and evaluates further history on its own path. Each incoming edge keeps its own statistics. The hash key carries a small collision risk.

The engine uses C++ for board rules, graph updates, inference, exchanges and search. Python handles UCI commands, training, data generation, match orchestration and analysis. There is no classical alpha-beta fallback in G5. Its exchange heuristic does use explicit piece values.
