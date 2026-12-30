# Rohu

[Research Infrastructure](infrastructure/README.md) includes native paired matches, offline stopping-policy replay, calibration, live dashboards and auditable reports. See the [benchmark results](infrastructure/BENCHMARKS.md).

**[Study 04](research/studies/04-stopping/README.md)** trained [G8 Experimental](engines/g8/README.md) to update its stopping decision after each completed search depth. In 4,800 games against G7 it scored 49.78% at matched time. G7 remains the recommended engine for play.

[Study 03](research/studies/03-features/README.md) compares graph features and policy entropy at equal requested node budgets on 38,304 positions. Neither separate contribution was conclusive.

[Research index](research/README.md) · [Evidence across generations](research/history.md) · [Pre-search computation study](research/studies/01-presearch/README.md)

**[Study 02](research/studies/02-clock/README.md)** found that G7's learned clock policy scored 51.80% (+12.53 Elo) against the same G7 with calibrated constant scaling over 4,800 games at 2 seconds plus 30 ms. It spent 0.55% more time and met the planned 1% matching criterion.

Rohu is a **research project exploring graph-based chess intelligence and uncertainty-guided search**.

Two questions drive the experiments. Can a graph of attacks, defenses, pins and x-rays help a chess engine recognize promising moves? When several moves look plausible, can entropy and disagreement between models predict where extra search will help?

**[Rohu G7](experiments/g7/README.md)** learns how much doubling the search budget is likely to improve the move. The standalone executable embeds both models. For interactive play, G7 targets at most 500 ms of search per clocked move. Set `MaxMoveTime` to `100` for quicker replies or `0` to let the chess clock govern longer searches.

**[Rohu G6 Joint Native](experiments/g6-joint/README.md)** combines a jointly retrained graph network and SPSA-tuned clock allocation with Rohu 0.8 tactical search. The standalone engine scored **52.40%** against the original 0.8 executable over 1,040 games at 1 second plus 15 ms per move. The graph-only ordering test at equal nodes was inconclusive. See the [full results and limitations](experiments/g6-joint/README.md) and [original G6 pilot](experiments/g6/README.md).

[Experiments](#what-the-experiments-show) · [Entropy spending controls](experiments/allocation/README.md) · [Worked position](engines/g5/HOW_IT_WORKS.md) · [Build](#build-and-play) · [Play against Rohu](#play-on-a-graphical-board) · [Development history](#development-history)

| Engine | How it chooses moves | Where to start |
|---|---|---|
| G6 Joint | End-to-end neural training and a tuned Hybrid preset | [Model](engines/g6/joint.py) · [Experiments](experiments/g6-joint/README.md) |
| G7 | Graph policy, entropy and a learned estimate of the benefit of extra search | [Model](engines/g7/fit.py) · [Experiments](experiments/g7/README.md) |
| [Rohu G6](engines/g6/) | Hybrid graph-guided alpha-beta and experimental shared-encoder MCTS | [Training](engines/g6/train.py) · [Search](engines/g6/search.cpp) |
| [Rohu 0.8](engines/classic/) | C++ bitboards, hand-crafted evaluation, iterative deepening, alpha-beta with principal variation search, quiescence, reductions and a transposition table | [Search](engines/classic/src/search.cpp) · [Fragility](engines/classic/src/fragility.cpp) |
| [Rohu G4](engines/g4/) | End-to-end graph attention predicts move priors and position values. Persistent Monte Carlo tree search (MCTS) explores promising moves. | [Training](engines/g4/train.py) · [Search](engines/g4/search.cpp) |
| [Rohu G5](engines/g5/) | Adds incremental attack graphs, graph-based exchange evaluation, independent value models, learned risk and transposition reuse to G4 | [Graph](engines/g5/graph.hpp) · [Exchanges](engines/g5/see.hpp) · [Search](engines/g5/search.cpp) |

## What makes Rohu different

The same chess relationships support **prediction, tactical analysis and search allocation**. This is the project's technical bet. It gives us specific claims we can test by switching individual mechanisms off.

### One graph describes the board

Each of the 64 squares has 22 features, including the piece, occupancy, location and special move state. Directed edges represent control, defense, absolute pins and x-rays. A bishop on c4 can send a message directly to f7, several squares away. Two rounds of attention let related squares influence each other. The network predicts a probability for each legal move (the policy) and an evaluation for the side to move (the value).

G5 updates affected links as pieces move. A capture can uncover a rook behind a blocker, so its static exchange evaluator updates the attackers after each recapture. King moves, castling and en passant trigger a full graph rebuild. Neural inference still processes the whole position.

### Entropy guides exploration

G5 separates three questions that can look alike over the board.

| Question | Signal | How G5 uses it |
|---|---|---|
| Are several moves plausible? | Normalized Shannon entropy of the legal move priors, `H = −Σ pᵢ log₂(pᵢ) / log₂(K)` | With one legal move H is zero. Above 0.35 the exploration bonus becomes available. |
| Do the evaluators disagree? | Weighted information gain, `I = h(Σ wᵢqᵢ) − Σ wᵢh(qᵢ)`, where h is binary entropy and `qᵢ = (1 + vᵢ) / 2` | The G4 value gets 70% weight and two independently trained estimators get 15% each. Agreement gives zero information gain. |
| Might more search change the evaluation? | A classifier trained on the difference between 160-node and 4,000-node teacher searches | It estimates the chance that `tanh(cp / 360)` changes by at least 0.18. |

The selection rule combines average value and policy-guided exploration (PUCT). When the entropy gate opens, G5 adds `min(0.20, 2I + 0.18 × risk) / (1 + move visits)`. The bonus fades as the move gets explored. Information gain here measures disagreement between evaluators. Whether a new simulation actually resolves that disagreement is an empirical question.

### A second graph connects positions

Search backs up values with alternating signs and usually plays the most visited move. Immediate mates take priority. The tree survives between moves when the game history matches. G5 can also reuse work when different move orders reach the same board. It restricts full node sharing to protect history-sensitive draw rules. The [worked Italian Game example](engines/g5/HOW_IT_WORKS.md) explains why G5 picked **d3** over castling and which switch reversed that choice.

G4 and G5 use the 0.8 board and legal move generator. Their search runs in C++ without a classical alpha-beta fallback. Stockfish provided offline training targets and calibration opponents. It is unnecessary for play.

## What the experiments show

**The graph has the clearest evidence as a representation. The independent playing-strength benefit of entropy remains unresolved.**

- In the [first policy experiment](experiments/classic/graph_proof.md), adding graph features raised top-move agreement with Stockfish from **17.9% to 24.5%** across 1,129 positions grouped by opening. An entropy-sized shortlist reduced coverage from 49.2% to 44.6%. These measures test move prediction.
- G1 and G2 each scored **85.9%** against their grid controls at equal simulation budgets. This result applies to those particular controls.
- [Rohu 0.8’s combined features](experiments/classic/strength_08.md) scored **53.9% at depth 5** and **26.6% on the clock** against the classical configuration. The cost of computing a feature matters in real play.

The [G4](experiments/g4/results.md) and [G5](experiments/g5/results.md) archives contain 1,056 games. Each row below covers 16 openings played once in each color. Fixed games allow 48 fresh simulations per move. Timed games use 2 seconds plus 30 ms per move. A draw earns half a point.

| First side vs second side | Fixed score | Timed W/D/L | Timed score | Paired p, timed |
|---|---:|---:|---:|---:|
| G4 vs G3 | 62.5% | 14/14/4 | 65.6% | 0.027 |
| G5 vs G4 | 51.6% | 15/9/8 | 60.9% | 0.316 |
| G4 vs 0.8 | — | 1/1/30 | 4.7% | <0.001 |
| G5 vs 0.8 | — | 0/0/32 | 0.0% | <0.001 |
| G5 incremental graph vs full rebuild | — | 17/9/6 | 67.2% | 0.023 |
| G5 exchange evaluation on vs off | 59.4% | 12/12/8 | 56.2% | 0.465 |
| G5 full exploration bonus vs off | 46.9% | 13/8/11 | 53.1% | 0.809 |
| G5 information gain + risk vs risk alone | 53.1% | 12/15/5 | 60.9% | 0.236 |

G5’s timed score against G4 has a 95% opening-pair bootstrap interval of **43.8% to 78.1%**. Either engine could be stronger. Incremental updates look promising, but these exploratory tests reuse openings and the p-values are unadjusted for multiple comparisons. A larger test on fresh openings would help separate speed gains from search quality.

| Local performance estimate | Approximate 95% interval | Calibration |
|---|---|---|
| [0.8 classical](experiments/classic/rating_08.md) · 2565 | 2466–2665 | 64 games at 10 s + 100 ms |
| [G4](experiments/g4/results.md) · 1836 | 1767–1908 | 128 games at 4 s + 50 ms |
| [G5](experiments/g5/results.md) · 1811 | 1739–1886 | 128 games at 4 s + 50 ms |
| [G7](experiments/g7/stockfish19/README.md) · 2519 | 2481–2557 | 480 games at 10 s + 100 ms |

G7 used strength-limited Stockfish 19. Earlier calibrations used Stockfish 17.1. These estimates depend on the opponent settings, hardware and clocks. The intervals cover sampling variation only. Use direct games for comparisons across different test conditions. These figures have no established conversion to human ratings.

## Build and play

The supplied build targets **Windows x64 with an x86-64-v3 CPU**. Tested with Python 3.13.4. From the Side-Quests repository root, run `Set-Location .\rohu` in PowerShell first. All commands below assume this working directory. The pinned Zig package supplies the C++ compiler. All graph engines ship with trained weights.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\build.cmd
.\.venv\Scripts\python.exe tools\check.py
```

### Play on a graphical board

After the [Windows build](#build-and-play), install a UCI chess GUI such as [En Croissant](https://encroissant.org/docs/getting-started). The GUI draws the board and handles your moves. Rohu runs locally and plays the other side.

1. Open **Engines** and add a local engine. Browse to one of the files below, starting from the `rohu` folder. Repeat for any additional engines.
2. Start a game against the computer. Choose a human for White and **Rohu G7** for Black, or reverse the colors to have Rohu move first.
3. Try **10 minutes plus 5 seconds per move**. For graph MCTS experiments, select the separate Python research launcher and choose Mode A0.

| Engine | Launcher |
|---|---|
| 0.8 | `engines\classic\rohu.exe` |
| G4 | `engines\g4\Rohu-G4.exe` |
| G5 | `engines\g5\Rohu-G5.exe` |
| G6 | `engines\g6\Rohu-G6.exe` |
| G6 Joint Native (standalone) | `engines\g6-joint\Rohu-G6-Native.exe` |
| G7 (standalone) | `engines\g7\Rohu-G7.exe` |
| G8 Experimental (standalone) | `engines\g8\Rohu-G8.exe` |
| G6 Joint (Python research launcher) | `engines\g6-joint\Rohu-G6-Joint.exe` |

**G6 Joint Native** embeds its trained weights and settings. You can move the EXE on its own. Keep the Python launchers in their build folders with the native libraries, trained weights and the project’s `.venv`. The Joint research launcher also reads the shared G6 directory and `experiments/g6-joint/tuned.json`. If an executable is missing, rerun `.\build.cmd` from `rohu`.

### Try UCI from the terminal

To try G5, run `.\engines\g5\Rohu-G5.cmd` and enter these lines. Wait for `bestmove` before entering `quit`.

```text
uci
isready
position startpos moves e2e4 e7e5 g1f3 b8c6 f1c4 f8c5
go nodes 512
```

For a breakdown of that position, run `.\.venv\Scripts\python.exe engines\g5\explain.py`. See the [experiment guide](experiments/README.md) for validation, new paired matches, training data requirements and replaying the [G4 games](experiments/g4/games.pgn) and [G5 games](experiments/g5/games.pgn).

## Development history

Only 0.8, G4, G5 and G6 have runnable source in this repository. Earlier milestones are summarized here to show how the hypothesis evolved.

| Milestone | Main change |
|---|---|
| Early prototypes through 0.4 | Built the classical search and experimented with reply diversity, piece fragility and time allocation. |
| 0.5 | Added Shannon entropy over scored replies. |
| 0.6 | Reused alpha-beta scores for entropy and tried graph-guided move ordering and extensions. |
| 0.7 | Added score intervals, dynamic graph fragility and selective entropy activation. |
| 0.8 | Added incremental graph updates, tactical graph features and adaptive thresholds. Retained the fast classical configuration as the reference. |
| Graph policy study | Tested whether explicit piece relationships improved move prediction on unseen opening groups. |
| G1 | Switched to a graph policy and value model with policy-guided MCTS. Tested an entropy bonus against a disabled control. |
| G2 | Expanded training to 100,000 positions, learned uncertainty and moved inference to C++. Scored 81.2% against G1 on the clock. |
| G3 | Moved graph construction and MCTS to C++, added attention pooling, value-head disagreement and selective exploration. Scored 81.2% against G2 on the clock. |
| G4 | Trained graph layers and edge attention end to end on 500,000 positions. Added tactical search, information gain and persistent trees. |
| G5 | Added incremental links, two independent value estimators trained on a million positions, learned instability, graph-based exchanges and transposition reuse. |
| G6 | Combined graph-guided root ordering and clock allocation with classical search. Added shared graph features for value, risk and error prediction in MCTS. |
| G6 Joint | Trained the encoder and heads together, tuned four parameters with SPSA and ran paired tests on 520 openings. |
| G7 | Trained a predictor of signed improvement from doubling search, added a response cap and ran paired games against G6 Native and 0.8. |
