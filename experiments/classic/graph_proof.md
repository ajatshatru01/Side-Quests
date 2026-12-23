# Graph policy and Shannon entropy experiment

Stockfish 17.1 at 5,000 nodes supplies the reference move. Agreement is an imitation metric. A different move may be just as good. Intervals resample entire opening groups or validation games 10,000 times, conditional on the fitted predictions and routing partitions. No model is refitted in the bootstrap.

## Four-fold out-of-opening evaluation

1129 unique positions across 32 opening groups. The control uses move attributes including capture, promotion, check, piece types and geometry. The graph adds typed attacks, defenses, pin-restricted rays, dependencies and destination neighborhoods. Both models use the same regularized conditional softmax.

- Graph vs control, top 1 - 24.5% vs 17.9%, +6.6 pp [95% +4.2, +9.1].
- Graph vs control, top 3 - 49.2% vs 35.0%, +14.3 pp [95% +10.8, +17.5].
- Entropy shortlist (1/3/5 by fold thirds) vs fixed three - 44.6% vs 49.2%, -4.6 pp [95% -6.8, -2.4].

## Fresh validation after the shortlist experiment

482 new positions from 64 seeded games, eight random legal plies then 250-node Stockfish moves. The reference and optional 800-node probe each start with cleared history. The graph makes the final decision unless a position is sent to the probe. Each routing rule sends the same number of positions (half the batch). Random routing is its analytical expectation. This tests a fixed number of probes, not equal wall time. The probe and reference share an engine, so results may favor the probe.

Graph alone: 25.1%. Probe alone: 55.8%. Graph accuracy in the lower entropy half: 34.4%, higher half: 15.8%.

- Shannon routing vs random routing - 39.2% vs 40.5%, -1.2 pp [95% -3.8, +1.2].
- Shannon vs legal move count - 39.2% vs 40.5%, -1.2 pp [95% -5.6, +2.9].
- Shannon vs maximum move probability - 39.2% vs 40.2%, -1.0 pp [95% -3.9, +1.8].

## Confidence test on the same fresh positions

Choose exactly half the positions for an immediate graph decision. The rest are deferred. These are descriptive comparisons of confidence, not additional independent games.

- Low entropy vs high entropy: 34.4% vs 15.8%, +18.7 pp [95% +11.8, +25.5].
- Low entropy vs fewest legal moves: 34.4% vs 27.8%, +6.6 pp [95% +0.9, +12.1].
- Low entropy vs highest maximum probability: 34.4% vs 34.9%, -0.4 pp [95% -3.3, +2.2].

## Reproduce

From Rohu, install python-chess, NumPy, SciPy and threadpoolctl. Use Stockfish 17.1 with its embedded networks. The saved labels and validation predictions allow offline analysis. The policy weights are fitted on all training positions after cross-validation. No engine is used by encode or predict.

```text
python tools/graph_proof_data.py PATH_TO_STOCKFISH
python tools/graph_proof.py
python tools/graph_validation.py PATH_TO_STOCKFISH
python tools/graph_report.py
```
