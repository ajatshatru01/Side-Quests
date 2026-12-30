# Rohu Research Infrastructure

See the [local benchmarks](BENCHMARKS.md) for measured timings and failed configurations.

Run from the Rohu directory on Windows x64 with the repository virtual environment, Zig, NumPy, python-chess and a CPU supporting x86-64-v3. Build G7 and G8 using their existing build scripts if absent. Rebuild the worker after changing the G8 model. All runs are local.

~~~powershell
.\infrastructure\build.cmd
$py = ".\.venv\Scripts\python.exe"
$lab = "infrastructure\lab.py"
& $py infrastructure\test_lab.py
& $py $lab replay --budget 0.65
& $py $lab run candidate01 --profile quick
& $py $lab audit candidate01
~~~

Open [.rohu-local/lab](../.rohu-local/lab) and select the experiment's `live.html`. It refreshes every three seconds while running. The final Markdown report, JSON summary, frozen plan and SQLite pair records stay together. Audit writes `games.pgn` after matching the summary. The dashboard is a local file and requires no server. If interrupted, the last dashboard snapshot can remain marked running. Reissue the identical run command to resume from the last committed pair. Run one supervisor per experiment. Use a new name for a changed configuration. Copy any reports and plans you want to publish into research before committing. Local runs are ignored by Git.

## Choose the cheapest useful test

| Mode | Work | Use |
|---|---|---|
| replay | Cached Study 04 trajectories | Shortlist stopping thresholds |
| quick | 240 games, 500 + 8 ms | Catch large regressions |
| validation | 1,000 games, 1,000 + 15 ms | Check a shortlisted candidate |
| confirmation | 4,800 games, 2,000 + 30 ms | Evaluate a frozen comparison |

Each clock is per side with an increment per move. All live profiles default to fixed sample sizes. The profiles use overlapping prefixes of the same historical Study 04 test book. These benchmarks are exploratory. For independent confirmation provide a fresh disjoint book via `--book`, with separate `pilot` and `test` arrays of objects like `{"first":0,"line":"e2e4 c7c5"}`. Use legal nonterminal openings, randomly ordered and independently sampled. The first field identifies the engine playing White first, 0 for A and 1 for B. Reverse colors in game two. Avoid tuning against confirmation openings.

~~~powershell
& $py $lab run stopping --profile validation --sprt --h1 10 --set-a StopScale=1100
& $py $lab run ablation --b engines\g8\Rohu-G8.exe --set-b LearnedStop=0
& $py $lab run ordering --nodes 10000 --games 100 --jobs 2 --a engines\g7\Rohu-G7.exe --set-a Order=0
& $py $lab calibrate --profile confirmation --pairs 48 --candidates 2 4
& $py $lab run frozen01 --profile confirmation --book fresh.json
~~~

A defaults to G8. B prefers instrumented Study 02 G7 and falls back to release G7. Use trusted Windows UCI executables with standard coordinate moves, integer spin options and no external working directory requirements. Use `--a`, `--b`, repeated `--set-a Name=integer` or `--set-b Name=integer`. Verify option ranges with the engine. Override game count with an even `--games`, clocks with `--base` and `--inc` in milliseconds. Fixed nodes bypass the adaptive clock logic in G7 and G8.

## Measurement and safeguards

* One native referee per slot owns two persistent UCI processes. A Windows job object closes the engines on worker exit. Each game starts with ucinewgame and isready. Both colors receive full position history. Charge wall time from sending position and go through receiving bestmove, with nanosecond accounting and millisecond UCI clocks. The attempted flagging move is logged but excluded from PGN. Count flags as losses. End on mate, stalemate, insufficient material, claimable threefold or fifty moves, or a 240-ply draw cap including the opening.
* Python schedules pairs and commits them in opening order. Every completed prefix is durable in SQLite. A crash, protocol failure or watchdog timeout leaves uncommitted pairs to rerun. The plan checks opening schedule, binary and orchestration hashes, machine, clocks and options. Resumption preserves the sample and settings. Timing variation and restarted engine processes can change later games.
* Default calibration tests one and two workers on 12 pilot pairs each. It selects the fastest flag-free candidate within 20% of the best reported nodes per second, falling back to one worker if no candidate qualifies. Higher concurrency requires at least 48 pilot pairs per candidate or explicit `--jobs`. The latest pilot is reused for 24 hours for matching machine, binaries, book, clock and settings. Explicit calibration replaces the cache for that configuration. Use a quiet machine. Recalibrate after load changes. A short pilot can miss scheduling stalls. Results are invalidated when at least three games flag and the flag rate exceeds 1%. Investigate any flag before interpreting a difference. Preserve failed runs and document reruns.
* The independent audit replays the legal move list, reconstructs clocks and checks final adjudication, color balance and aggregate statistics. Node totals come from UCI totalnodes where present, otherwise reported search info, possibly zero for forced moves. Reported nodes can be incomplete. Inspect total-node coverage before making efficiency claims.

## Statistical interpretation

A score of 1 for an A win, 0.5 for a draw and 0 for a loss gives five possible pair averages. The report transforms mean score p to relative Elo using 400 log10(p/(1-p)). The normal range uses the sample variance of pair averages divided by the number of pairs. It is approximate, can be unreliable for small or dependent samples and is descriptive only under optional stopping. No absolute rating follows from these matches.

With `--sprt`, after at least 20 pairs, compare the log likelihood of the five-bin data constrained to the H1 score against the likelihood constrained to 50%. For each hypothesis use empirical proportions q with 0.001 added to each bin count, and fitted probabilities q_i/(1+t(x_i-mu)). Solve for t so the fitted mean equals mu. Wald boundaries are +/-log(19) for nominal 5% errors. These are approximate for estimated nuisance probabilities and correlated families. An H0 crossing favors zero over the chosen alternative. A cap without a crossing is inconclusive. Freeze hypotheses and opening order before starting. The test has limited sensitivity to small gains at quick sample sizes. Fixed runs ignore the likelihood boundaries.

## Offline replay

The native worker scores the recorded 17-feature vectors with the compiled G8 model. Cache construction checks the held-out predictions and signed gains against the archived Study 04 holdout. The cache key includes source data, worker and replay code. Each board contributes a sequence of optional additional iterations. Continue while the predicted utility clears a threshold. A prefix minimum prevents re-entering after stopping. A single sort and suffix sums evaluate every distinct validation cutoff, including stopping immediately.

Choose maximum average signed gain within the requested fraction of additional nodes on validation families (family modulo five equals one). Report the chosen policy on historical holdout families (remainder zero). Gain is 50 times the change in tanh of reference centipawns divided by 400 inside the tanh. Costs include attempted iterations and exclude work before the first checkpoint. The budget constrains the validation mean only. CSV curves and JSON summaries are under `.rohu-local/lab`.

This is a threshold-policy simulation along fixed recorded paths. It cannot predict changed future positions, clock allocation, transposition tables or opponent responses. The threshold is in utility units and is distinct from G8's StopScale. Confirm candidate policies in the engine before drawing Elo conclusions. Repeatedly consulting this holdout for tuning compromises its independence.

