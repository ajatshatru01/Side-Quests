# Does Rohu benefit from spending time on high-entropy positions?

**We found no clear benefit from knowing the current position's entropy once aggregate thinking time was matched.** Real entropy scored 50.96% against a calibrated constant and 49.33% against a phase- and clock-matched random substitute. The earlier [G6 Joint study](../g6-joint/README.md) found +25.8 Elo with 6.2% more time spent. That result measured the whole clock policy. It cannot establish that entropy identifies where extra computation helps.

## Four comparisons on 520 new openings

Each match contains 1,040 games with colors reversed. Time and nodes are the first player's totals relative to the second player's. The scores below include all ordinary time losses. Confidence intervals resample opening pairs.

| Players and game archive | W / D / L | Score | Relative Elo [95% CI] | Time difference | Node difference |
|---|---:|---:|---:|---:|---:|
| [Real vs constant entropy](constant.pgn) | 435 / 190 / 415 | 50.96% | +6.7 [−10.7, +24.1] | +0.30% | +1.37% |
| [Real vs shuffled entropy](shuffle.pgn) | 407 / 212 / 421 | 49.33% | −4.7 [−22.7, +13.4] | −0.28% | +0.02% |
| [Higher vs neutral fixed spending](spend.pgn) | 413 / 243 / 384 | 51.39% | +9.7 [−7.0, +26.8] | +5.27% | +4.59% |
| [Graph ordering on vs off at 12,000 nodes](order.pgn) | 373 / 290 / 377 | 49.81% | −1.3 [−18.4, +15.7] | +0.08% | +0.06% |

**How close was the match?** Aggregate time was 528.68 vs 527.11 seconds for the constant comparison and 530.58 vs 532.09 seconds for the shuffled comparison. Both met the 1% target. Even the respective paired bootstrap intervals for the spending gap (+0.07% to +0.52% and −0.50% to −0.06%) fit within it. The shuffle provides the closest match on nodes too. Its actual and substitute entropy were effectively uncorrelated within bands. Both primary tests had Holm-adjusted p = 0.952. These are tests for a difference. The data do not prove equivalence.

**Clock losses.** Actual vs constant lost 18 vs 18 games on time. Actual vs shuffled lost 26 vs 22. Removing entire pairs containing a flag gave +1.4 Elo over 978 games and −4.4 Elo over 956 games respectively. No timeouts occurred in the separate spending-only comparison. That comparison also ran at a higher observed node rate, so its estimate should not be subtracted from the earlier result.

**Implications.** Raising average spending without any position-specific entropy gave a small positive estimate with a wide interval (p = 0.282). Extra spending remains a plausible explanation, but this test did not establish that it accounts for the earlier win. The separate ordering test (p = 0.909) agrees with the 6,000-node pilot in leaving the independent ordering benefit unresolved. This tests the root ordering hint alone. It does not test removing the graph representation from the model. No playing defaults were changed.

**Next research question.** Does a feature predict the reduction in move error from another fixed block of search? A direct test would evaluate the same positions at two node budgets, score both chosen moves with an independent deeper teacher and compare the reduction in error across entropy bands. A large teacher score change need not change the best move.

## Design

We froze the [model and executable hashes, two primary comparisons and 1% spending tolerance](plan.json) before evaluating. The same G6 Joint DLL and SPSA preset ran on both sides. Each player had an independent transposition table. We interleaved the primary trials and the node trial, reversed colors on every opening, alternated which color played first, and reset search state at each game. A fourth, exploratory spending-only comparison ran afterwards.

[Opening set](openings.json) · [Generation](../../engines/g6/allocation_book.py) · [Calibration](../../engines/g6/allocation_fit.py) · [Runner](../../engines/g6/allocation_run.py) · [Audit](../../engines/g6/allocation_report.py)

There are 26 starts from each of 20 new opening lines, filtered at classical depth four to within 70 cp of equality. The generator excludes earlier tuning and test starts and checks local training positions. The lines can still share opening ideas. The previous 520 test starts were excluded. The original 128 SPSA tuning positions were reserved for calibration.

### Changing only the entropy contribution

G6 computes a per-move clock multiplier from three centered signals. They are legal-policy entropy H after tactical adjustments, value-head disagreement, and predicted horizon instability. The H contribution to the log multiplier is 0.810 × (H − 0.55). All timed tests used 350 ms plus 4 ms per move, the original DLL clock formula, and the same safety cap. The timer covers native inference, move history replay and search. The Python controller and selection of substitute values are outside both clocks.

- **Constant.** Replace H with 0.720644 on every turn. This contributes a fixed factor of about 1.148 before clipping. The other two signals still vary.
- **Shuffled.** Draw an independent H from calibration moves in the same material and clock band, with replacement. Subtract 0.009569 to calibrate spending. The bands are 12 or fewer, 13–23, and at least 24 pieces, crossed with under 100 ms, 100–199 ms, and at least 200 ms remaining. An empty band borrows from the nearest clock band at the same material level. This is stratified resampling, not a permutation of the test games. The observed within-band correlation with the position's entropy was 0.0013.
- **Ordering.** Both sides compute the same graph and heads. Switch off only the root quiet-move ordering bonus for the control. Node limits bypass clock allocation. At a nominal 12,000 nodes, the largest overrun was four nodes during search cancellation. Early mates can use less.
- **Spending only.** Compare the constant control against setting the entropy coefficient to zero. Neither side uses the position's H. This changes the spending level while preserving the same disagreement and risk signals. The final exploratory match ran separately, so compare the opponents within each match. Elo differences across rows are not additive.

The first 64 calibration games supplied 8,356 move records. We matched the mean proposed budget, then tested offsets of ±0.075 on the remaining 64 openings with colors reversed for both controls, interpolating to match actual milliseconds. Only spending entered the fit. [Calibration moves](reference.jsonl) · [Fitted controls](controls.json) · [Spending data](fit.json)

To keep the production DLL unchanged, the harness disables the actual entropy coefficient for a replacement and uses a private copy of the risk centering constant to insert exactly the required scalar offset into the priority. The risk prediction itself is unchanged. [Verification](../../engines/g6/allocation_verify.py) checked 65 positions at four substitutions each. The selected moves, search scores, node counts, values, policy entropies, disagreement and risk were unchanged at fixed nodes, and the multiplier followed the expected formula.

### Audit and limitations

Each comparison reports 520 paired openings. A draw counts as half. We resample whole color-reversed pairs 100,000 times for 95% percentile intervals on score and convert endpoints to relative Elo. The p-values use a two-sided randomization test based on swapping the player labels in each pair. The two preselected clock tests use Holm correction. Other comparisons are exploratory. [Results](results.json) also include a bootstrap over opening families, the five possible pair-score counts and estimates after excluding pairs with time forfeits. The latter selection can be biased and is a sensitivity check only.

System pauses interrupted the initial run. After observing extreme wall times, we chose a one-second single-call cutoff and replayed **both colors** for every affected opening, keeping the same settings and random seeds. This affected seven constant pairs, one shuffled pair and ten ordering pairs. Peak calls ranged from 1.4 seconds to almost eight hours. The next largest unaffected peak was under 274 ms. This recovery rule was added after the interruption. All ordinary clock losses count. Results with the original games and with the affected pairs removed are archived separately in results.json. The conclusions hold under all three treatments.

[Raw primary records](matches.jsonl) · [Replayed pairs](replays.jsonl) · [Spending-only records](spend.jsonl)

The raw trace columns are side (0 White, 1 Black), material/clock band, remaining ms, base ms, actual H, proposed multiplier, replacement H if used, elapsed ms and nodes. Game totals use full precision. The 240-ply draw cap and threefold and 50-move claims follow the earlier DLL harness. Timing is hardware-dependent, especially at these very short clocks.

### Reproduce

From rohu/engines/g6 in PowerShell, use the existing checkout for the audit. The original binary, raw games, replacement records, and frozen settings are inputs.

~~~powershell
$py = '..\..\.venv\Scripts\python.exe'
& $py allocation_verify.py
& $py allocation_report.py
~~~

For a new study use a separate checkout with a clean experiments/allocation output directory. Build G6 and provide the local labels required by book.py, or reuse the archived openings.json. Run allocation_book.py if generating openings, then allocation.py, allocation_fit.py and allocation_run.py. Run allocation_spend.py separately. The archived allocation_replay.py repeats whole pairs with a peak over one second and creates the replay file, including an empty file if no pairs qualify. Then run the two audit commands. Run one tournament process at a time.
