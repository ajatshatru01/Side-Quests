# Reproducing the Rohu experiments

[Study 04](../research/studies/04-stopping/README.md) reports stopping-model training and 4,800 games against G7. The [data archive](study04) includes training traces, the pilot and the frozen match.

[Study 03](../research/studies/03-features/README.md) documents the fixed-budget feature comparisons. The [data](study03) include new search outcomes, model arrays, grouped validation results and per-opening comparisons.

[Study 02](../research/studies/02-clock/README.md) documents the 4,800-game clock experiment. Its [data directory](study02) includes the frozen manifest, pilot, full per-move records, PGNs and summary statistics.

See the [research register](../research/history.md) for the complete sequence through G7 and the [research index](../research/README.md) for theory, references and follow-up studies.

[Project overview](../README.md) · [0.8 ablations](classic/strength_08.md) · [G4 report](g4/results.md) · [G5 report](g5/results.md)

## Inspect the evidence

| File | Contents |
|---|---|
| [G4 pairs](g4/pairs.jsonl) and [G5 pairs](g5/pairs.jsonl) | One record per opening and comparison. Each contains both colors, move lists, scores, termination reasons and search counters. |
| [G4 PGN](g4/games.pgn) and [G5 PGN](g5/games.pgn) | 480 and 576 games for a chess viewer. Try [G4’s win against 0.8](g4/win-vs-08.pgn) in the Benoni. |
| [Validation set](validation.json) | 2,194 positions with opening group, FEN, teacher move and centipawn score. |
| [G4 diagnostics](g4/diagnostics.json), [G5 risk](g5/risk.json) and [G5 values](g5/values.json) | Held-out prediction and calibration measurements. |
| [0.8 rating](classic/rating_08.md) and [graph policy study](classic/graph_proof.md) | Earlier summary reports. Individual records for these studies are outside this release. |

## Verify a build

After the [standard build](../README.md#build-and-play), run these commands from the `rohu/` project directory.

```powershell
.\.venv\Scripts\python.exe tools\check.py
```

This runs the classical perft and regression suites, requests legal moves via all three UCI launchers, replays the saved games and compares regenerated reports and PGNs with the archive. It writes into each engine’s ignored `matches/replay/` folder. Archived G3 comparisons remain auditable from the moves. Playing those comparisons again would require the retired G3 checkpoint and engine.

For deeper validation, add PyTorch and the native research libraries.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.8.0
.\build.cmd research
.\.venv\Scripts\python.exe tools\check.py --research
```

The extra checks compare C++ and PyTorch outputs, exercise terminal positions, search budgets and tree reuse, and compare incremental G5 graphs against full rebuilds. They also test exchange evaluation and UCI options.

## Play a new paired match

From the `rohu/` project directory, run the following after a standard build.

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
Push-Location engines\g5
& $python matches.py previous timed_previous --resume
& $python report.py --local
& $python export.py --local
Pop-Location
```

The two comparisons play G5 against G4 at fixed simulations and on the clock. Results go to `engines/g5/matches/local/`. The scripts read all completed local comparison sets together. Finish interrupted arms with `--resume` before generating a report. Start with an empty local matches folder after changing weights or settings to avoid mixing runs.

- Substitute `baseline` to face 0.8 with `UseAdaptiveLMR` disabled. This is the fast classical configuration. The default 0.8 launcher enables adaptive late move reductions.
- Use `entropy timed_entropy` to compare G5’s full bonus against no bonus. Use `gain timed_gain` to isolate information gain while retaining learned risk. See the full [G5](../engines/g5/matches.py) and [G4](../engines/g4/matches.py) comparison lists.
- Calibration requires a separately installed Stockfish 17.1 executable. Set `$env:STOCKFISH` to its absolute path and run `matches.py sf1320 sf1600 sf1800 sf2000` with the same Python interpreter. All four arms are needed for the rating fit.
- Six worker processes run by default. Set `$env:G5_WORKERS = '1'` or `$env:G4_WORKERS = '1'` to reduce contention. Clock results depend on hardware and load.

Each opening contributes two games with reversed colors. The referee counts threefold repetition, the fifty-move threshold and a cap of 200 additional plies as draws. The sign-flip test exchanges engine labels within entire opening pairs. Bootstrap intervals resample openings together with both colors. The same opening pool was used during development, so interpret small differences cautiously.

## Training scope

The released weights support play, match experiments and validation without the original training corpus. The large training shards, caches, legacy checkpoints and teacher executable are excluded. Full retraining requires separately supplied data. Run training scripts from their engine directory in a separate working copy because they write model files.

- **G4** uses `data/seed.json` and six `data/base/labels0.jsonl` through `labels5.jsonl` shards at the `rohu/` project directory. Rows follow the validation schema. The seed is a JSON array and each shard has one row per line. `prepare.py` separates held-out opening groups and builds feature caches. `train.py` fine-tunes the shipped `g4.pt` and exports `g4.bin`. This starts from the released checkpoint, so it cannot reproduce the original pretraining run.
- **G5** uses six additional shards under `data/extra/`. With the base data available, `expand.py` and `uncertainty_data.py` take a Stockfish path and generate extra positions and uncertainty labels respectively. `train.py` fits the two independently initialized value models. `train.py risk` fits and calibrates the risk model. `pack.py` combines those outputs with the G4 backbone into `g5.bin`.

The public validation set has been inspected during development. Evaluate new claims on fresh opening groups.
