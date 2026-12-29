# G7 design and reproducibility

## Research question

Should Rohu spend extra nodes on this position? A high-entropy policy can describe a choice among equally good moves. A low-entropy policy can miss a tactic. Neither implies that another iteration of search will improve the decision. The [earlier clock controls](../allocation/README.md) motivated measuring the effect of extra search directly.

[Russek and colleagues](https://cocosci.princeton.edu/papers/RussekThinking2025.pdf) study human thinking time and the value of computation in chess. [Kuperwajs and colleagues](https://cocosci.princeton.edu/papers/KuperwajsTime2025.pdf) compare decisions at search depths 1 and 15. [Lan and colleagues](https://arxiv.org/abs/2012.07910) learn when to stop MCTS using uncertainty. [Stockfish's search](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp) uses changes in the best move and effort on it to adjust time. These are precedents for measuring or adapting search effort. The G7 experiment tests a particular combination of graph features and a learned utility estimate for a native alpha-beta engine. It makes no priority claim.

## What G7 learns

1. Sample 24,000 unique positions from the local seed corpus, keyed by the first four FEN fields. Skip 149 invalid, terminal or forced positions. Assign one smaller budget B uniformly from 1,500, 5,000 and 15,000 nodes. Run the same frozen G6 Joint Hybrid search at B and 2B from cleared tables. Iterative deepening can return early or overshoot by a few nodes.
2. If both moves agree the gain is zero. Otherwise run [Stockfish 19](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19) separately on each root move with 8,000 nodes, one thread, 4 MB hash and a fresh game per choice. Scores are from the mover's perspective. Map mate to signed 10,000 cp. The teacher is a noisy reference at a fixed budget, especially when both candidates are close.
3. Define utility in points as `U(cp) = 50 * tanh(cp / 400)`. Train on `U(score of move at 2B) - U(score of move at B)`. Negative targets matter. The scale discounts further gains in already decisive positions. It is neither calibrated win probability nor Elo.
4. Use B, legal move count, occupied squares, check, captures, directed counts for attacks, defenses, pins and x-rays, G6 graph value, dispersion, normalized policy entropy, predicted error, information gain, risk and absolute value. The entropy is Shannon entropy in bits divided by log2 of legal move count. All inputs are available before alpha-beta. G7 reuses the trained G6 graph encoder and root ordering. Only the value-of-computation predictor was newly fitted.
5. Split the new predictor by opening family. Validation uses Dutch, Petroff, QGA and Reti. Testing uses Dragon, Nimzo-Indian, French and Bird. Other families train the predictor. The upstream encoder used the seed corpus, so these are held out for the new predictor only.
6. Compare a direct squared-error regressor with blends using probability of a changed move times pooled mean gain given change. Both use 60 depth-two boosted trees with learning rate 0.045 and at least 240 samples per leaf. Validation MSE selected 100% direct regression. Export its thresholds and leaf values to [voc.hpp](../../engines/g7/voc.hpp). Test prediction parity on 96 positions across the budget buckets.

## Clock policy

The base allowance is remaining milliseconds divided by moves to go (default 30), plus 75% of increment. With an active cap it is limited to two thirds of that cap to leave headroom. Approximate effective nodes by 600 times base milliseconds, a machine-dependent approximation. Select the nearest training regime using cutoffs at 3,000 and 10,000. Center and scale the prediction by the training predictions for that regime. For standardized estimate z, the multiplier is `clamp(1 + 0.30 z, 0.55, 1.75)`. The response sensitivity and cutoffs are engineering choices. Long searches saturate the last regime.

Limit spending to one quarter of remaining time and to MaxMoveTime when enabled. Under 150 ms remaining, also cap at remaining time divided by 45 plus half the increment. Honor a one millisecond minimum. As in G6, search can stop after a completed iteration past half the target and polls for time every 256 nodes. Inference, protocol overhead and operating system scheduling can make replies later than the target. Clocked forced replies bypass both inference and search.

Set `VoCStrength` to 0 to disable learned modulation. `Order` defaults to 6189, carried over from G6. `Diagnostics` set to 1 emits the estimated gain, multiplier, target ms and 16 features, in that order. An explicit movetime overrides MaxMoveTime with the inherited two millisecond reserve. Depth, node and infinite searches without clocks keep their requested limits. Bare go uses the cap if enabled.

## Match protocol

The frozen [manifest](manifest.json) records the three executable hashes, predictor, test book, runner and settings. Use 520 starts across 20 opening prefixes. Extend each prefix by 4, 6 or 8 weighted random plies, exclude prior Joint and allocation starts and known corpus positions, reject checks and terminal boards, and require absolute depth-four evaluation at most 70 cp. Prefixes overlap earlier work, while starting positions are fresh. This synthetic opening mix limits generalization.

Each engine plays both colors per opening with tables cleared per game. Shuffle opponent-opening pairs together and run five workers with one active single-threaded engine each. Both players receive 500 ms plus 8 ms per move. Record wall time from sending the position until bestmove. The 500 ms interactive cap never binds at this control. A draw claim or 240 total plies ends play. Count time losses. If a response exceeds two seconds, preserve the stalled pair separately and replay both colors. No score-based stopping or tuning on tournament results.

The score is (wins + half draws) divided by games. Relative Elo is 400 log10(score / (1 - score)). Use 100,000 bootstrap resamples of complete opening pairs for marginal 95% intervals and 50,000 resamples of the 20 prefixes as a sensitivity check. The two-sided randomization test flips whole pair advantages. Report unadjusted per-comparison statistics. These are local engine differences at one very fast time control.

## Additional budget control

The [fresh-position check](../../engines/g7/fresh.py) samples decisions 6 to 85 plies after each opening, cycling through the four games per start. Exclude repeated positions, seed and validation boards, earlier label corpora and available G5 uncertainty boards. Use complete groups of eight. Re-search each board independently at 5,000 and 10,000 nodes and use the same Stockfish scoring rule. For each group, allocate the larger budget to the four highest-ranked positions and the smaller budget to the rest. Each ranking receives 60,000 requested nodes. Report actual node counts as early exits and overshoot can differ.

The random allocation expectation is half the mean gain of doubling all eight searches. Rank by the G6 multiplier, raw policy entropy, basic board features, the full model minus explicit entropy, or G7. The no-entropy variant retains other outputs of the shared graph network. Bootstrap paired differences by opening with 10,000 resamples. This evaluates a fixed set of decisions from games produced by the tested engines. It omits game history and warm search tables and does not establish a causal Elo effect.

## Reproduction

From the rohu directory, build with `build.cmd research` and run `.venv\Scripts\python tools\check.py`. G7 itself needs only its executable. Recreating the learning experiment also requires the existing local research corpora, scikit-learn 1.7.0, and the official Windows x86-64 universal Stockfish 19 release unpacked under `build\sf19\stockfish`. The ZIP SHA-256 was `3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7`. Stockfish is separate from the G7 executable.

Use a fresh working copy for a new experiment to preserve the frozen files. In engines/g7, run these commands in PowerShell.

```powershell
$py = '..\..\.venv\Scripts\python.exe'
& $py label.py
& $py fit.py
.\build.cmd
& $py verify.py
& $py speed.py
& $py openings.py
& $py tournament.py
& $py results.py
& $py fresh.py
```

The opening generator creates a new file exclusively. Skip that step to reuse the published book. For a new match, use a new output directory or a clean copy without prior manifest, pairs or fresh labels. The runner resumes only matching manifests. Labels and fresh records are local research data. Clocked games and timing measurements will vary by machine and load.
