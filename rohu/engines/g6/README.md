# Rohu G6

For the retrained and tuned edition use [G6 Joint](../../experiments/g6-joint/README.md). The original G6 settings and training instructions below remain available for comparison.

Add **Rohu-G6.exe** as a UCI engine in a chess GUI. Keep it in this folder. The launcher needs the project Python environment, rohu6.dll, heads.f32 and ../g5/g5.bin. No external engine is used for play. From the rohu directory, run **.\build.cmd** to build all engines, or **.\engines\g6\build.cmd** for G6 alone.

For terminal play, run **.\engines\g6\Rohu-G6.exe** and enter the following lines. Wait for bestmove before sending quit.

~~~text
uci
isready
ucinewgame
position startpos moves e2e4 e7e5 g1f3 b8c6
go wtime 60000 btime 60000 winc 1000 binc 1000
~~~

To test a graph-only search, send these lines after the search finishes.

~~~text
setoption name Mode value A4b
ucinewgame
position startpos
go nodes 512
~~~

## What the modes do

| Mode | Search | Experimental change |
|---|---|---|
| Hybrid (default) | Iterative alpha-beta with quiescence | Add Order × √prior to quiet root history scores below killer priority. Allocate time using root uncertainty. |
| Classic | Same alpha-beta and base clock formula | Skip neural inference, ordering hints and uncertainty scaling. This is an internal control, with different time management from the original 0.8 executable. |
| A0 | Pure graph MCTS | Standard PUCT with c = 1.65 and visited-prior FPU penalty 0.25 below the root. |
| A1 | A0 | G5-style gated additive bonus using new heads. Use parent estimates before the child exists. |
| A2 | A0 | Multiply c by clip(1 + priority, 0.5, 2.2). |
| A3 | A0 | Adaptive clocks or an opt-in simulation bank. |
| A4a | MCTS | Variance-dependent exploration using Welford updates. Standard deviation starts at 1 until two samples exist. |
| A4b | A0 | Weight backups by (mean predicted error / leaf predicted error)^Gamma clipped to [0.25, 4]. Terminal weight 4. Selection still uses integer visits. |

All MCTS modes use G5 incremental graph updates, static exchange analysis, forcing extensions, persistent trees and search-local transpositions. Reversible transpositions copy predictions and reset edge statistics. Checkmate in one takes precedence. Repeated analysis of the same position adds visits. Send ucinewgame for an independent run.

**Limits.** In Hybrid and Classic, nodes count alpha-beta search nodes. In MCTS, nodes count new simulations up to 100,000 per call and depth caps the path. A mate or terminal position can finish early. Use clocks for comparisons between algorithms. Explicit movetime reserves 5 ms and bypasses adaptive time. A game clock reserves 10 ms, uses remaining time divided by moves to go (default max(15, 40 − ply/2)) plus 80% of increment, then applies the multiplier and a quarter-clock cap. Scheduling overhead can exceed tiny budgets. Infinite analysis waits for stop after the internal search cap.

**Controls.** UCI spin values except Order and BankAverage are in thousandths. H is normalized Shannon entropy over legal priors after tactical adjustments. I is binary entropy of the mean head score minus mean binary entropy, standardized with training statistics, clipped to [0,3] and divided by three. R is calibrated instability probability. Priority = 0.35(H − 0.55) + 0.15(I − mean I) + 0.50(R − mean R). The entropy center is a heuristic. Hybrid and A3 multiply the clock slice by exp(2 × priority) bounded to [0.35,2.75]. Set Entropy to zero to remove H alone, Kappa to zero for uniform allocation or Order to zero for no ordering effect. The reported multiplier is the proposed value before limits.

**Bank experiment.** Set Mode to A3 and BankAverage to a positive simulation count, then send bare go for each move. The bounded balance carries savings or debt between searches. Checkpoints at 25%, 50%, 75% with at least 24 simulations test visit dominance and low-risk confidence. One contested high-risk extension is possible. A clipped bank and unknown game length cannot guarantee equal realized totals. Log actual nodes. Explicit nodes always take precedence. Clock mode uses the multiplier only.

## Model and reproduction

G6 freezes the two-layer 48-wide G4 encoder and legal policy packed at the start of G5. It retains the original edge normalization and residuals. Inputs to each new 32-hidden-unit MLP are the 48 global features, 96 dual-attention features and original scalar value, standardized on training rows. Four value heads use deterministic per-position bootstrap masks and frozen random MLP priors scaled by 0.2. Separate heads predict instability and absolute teacher error. The latter target uses the detached mean prediction. All ten MLPs share one graph evaluation.

This is a transfer-learning experiment. The proposed per-relation softmax, LayerNorm and end-to-end policy retraining would invalidate the existing weights. No A5 winner has been selected. [Results and research review](../../experiments/g6/README.md) explain the limits.

From this folder in PowerShell, with the repository environment installed, run the following. Match output paths must be new.

~~~powershell
$py = '..\..\.venv\Scripts\python.exe'
& $py verify.py
& $py benchmark.py
& $py report.py
& $py match.py Hybrid G5 pilot.pgn --pairs 8 --ms 20
& $py match.py Hybrid Classic control.pgn --seconds 1 --inc .015
& $py match.py Hybrid NoEntropy entropy-test.pgn --seconds 1 --inc .015
& $py match.py A2 A0 exploration.pgn --nodes 48
& $py match.py A0 G5 shared.pgn --nodes 48
~~~

For training only, use PyTorch 2.8 CPU and the archived G5 unc*.jsonl files. The local archive used here is ignored by Git. See ../g5/uncertainty_data.py for regeneration from the seed corpus and a Stockfish executable. Each row contains FEN, shallow cp, deep cp and a held-out flag. Retraining replaces heads.f32. The numerical fixture in verify.py corresponds to the shipped weights.

~~~powershell
.\build.cmd embed
& $py train.py ..\..\.rohu-local\Rohu-G5
~~~
