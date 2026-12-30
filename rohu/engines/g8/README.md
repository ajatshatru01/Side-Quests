# Rohu G8 Experimental

Windows x86-64-v3 UCI executable. Build from the rohu directory with engines/g8/build.cmd or the standard build.cmd. The binary embeds the G7 neural model, G7 computation predictor and the new stopping model. Stockfish and Python are unnecessary at play time.

Use a game clock to exercise dynamic stopping. At a fixed depth, node count, explicit movetime or infinite search, learned stopping is bypassed. Clocked forced replies return immediately.

| UCI control | Default | Role |
|---|---:|---|
| LearnedStop | 1 | Enable completed-depth decisions. Set 0 for the G7 timing rule in this build. |
| StopScale | 1161 | Calibrated soft threshold scale in thousandths. Higher values tend to allow longer searches. |
| TraceSteps | 0 | Set 1 to print the completed-iteration features and predicted gain. This adds overhead. |
| MaxMoveTime | 500 | G7 hard target ceiling in milliseconds for clocked play. Zero removes the cap. |
| VoCStrength | 300 | Sensitivity of G7's initial allowance. |
| Order | 6189 | G7 graph ordering bonus scale. |
| Diagnostics | 0 | G7 root feature telemetry. |
| Hash | 8 | Transposition table size in MiB. |

The shared G7 entry point and classical search expose G8 behavior only under ROHU_G8. The separate trace.exe build is for data collection and contains no learned stop model. Use Rohu-G8.exe for the trained experimental version. Monitor output and data formats are described in [methods](../../research/studies/04-stopping/methods.md).

The [4,800-game test](../../research/studies/04-stopping/README.md) did not demonstrate a strength improvement. G7 remains the recommended playing engine.
