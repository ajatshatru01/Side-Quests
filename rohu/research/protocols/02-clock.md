# Study 02 | Does learned allocation improve game score at matched spend?

**Status: proposed protocol. No games run.** Freeze a dated version, book hashes, seeds, executable hashes and analysis code before collecting test outcomes. This is a design for independent confirmation.

## Primary hypothesis

At 2 seconds plus 30 ms per move, G7 with learned time modulation scores above 50% against an otherwise identical constant-multiplier controller at comparable aggregate expenditure. Estimate the mean of opening-pair scores from G7's perspective. The smallest improvement of practical interest for planning is 10 Elo, approximately 51.44%.

## Arms and isolation

- A uses the frozen G7 predictor and default VoCStrength 300.
- B runs the same feature extraction and inference but replaces the output multiplier with a constant. Start with VoCStrength 0 and introduce a shared base-time scale parameter in both arms for calibration. This parameter is proposed work. The current executable alone cannot adjust it independently.
- Both use identical graph ordering at 6189, forced replies, 8 MiB hash, single-threaded search, 500 ms ceiling and clock safeguards. Use the same binary and log features, multiplier, target, elapsed time, nodes, remaining clock and termination.
- Before the test, fit B's scale on a disjoint calibration book to match A's mean time per game. Freeze it, along with A. Verify matched fixed-node decisions with adaptive timing bypassed. Never recalibrate from the evaluation games.

## Sampling and execution

Construct 2,400 unique new opening starts balanced across 40 prespecified families, with a frozen balance filter and position keys excluding earlier training, tuning, match starts and Study 01 positions. Keep the opening generator seed and a list of exclusions. Use a disjoint timing pilot to check feasibility, flags and pair-score variance.

Play two games per start reversing colors, randomize which arm starts as White, interleave families, clear tables per game and restrict concurrency to two simultaneous games. Use external wall-clock UCI timing, allow claimable draws and apply the same 240-ply cap to both arms. Count ordinary time losses. Retain interrupted logs and replay a complete pair only for independently logged host suspension or referee failure. Document all exclusions. Finish the fixed sample without outcome-based stopping.

## Sample size and decision rule

For planning only, the [G7 versus G6 pair histogram](../../experiments/g7/results.json) gives a pair-score standard deviation of 0.247 on the 0 to 1 scale. With a two-sided 5% test, 80% target power and 10 Elo effect, the normal approximation gives

$$
n \approx \left(\frac{(1.96+0.842)\,0.247}{1/(1+10^{-10/400})-0.5}\right)^2 \approx 2{,}315
$$

opening pairs. Round up to 2,400 pairs, or 4,800 games. Dependence within families and different variance at this clock could reduce power. Revisit the calculation using only the disjoint pilot before freezing the design.

1. Report W/D/L, paired mean score, logistic Elo transform, 95% intervals from 50,000 opening-pair resamples and a two-sided sign-flip test of centered pair scores under arm symmetry. Report a family-block bootstrap sensitivity check.
2. Report time and node ratios with paired intervals, flag counts and per-move latency distributions. Require the 95% interval of the aggregate elapsed-time ratio to fit within [0.99, 1.01] for a matched-time interpretation. A time match alone does not establish a node match.
3. Claim a positive matched-time result only if the time criterion passes and the primary score interval lies entirely above 50%. If the time criterion fails, describe a comparison of deployed policies. If the score interval includes 50%, report uncertainty and the effects still compatible with the data.

## Separate follow-ups

- **Feature attribution.** On new boards, compare budget and basic features, graph counts, learned graph outputs, entropy alone, all features minus entropy and the complete model. Refit each on identical grouped folds. Keep the move policy unchanged. Include teacher-depth and utility-scale sensitivity.
- **Sequential stopping.** At a completed iteration, log best-move changes, runner-up bounds, score drift and nodes spent. Compare stopping now with continuing from that same state. Include the cost of the probe and treat bound scores distinctly from exact values.
- **Transfer.** Repeat on a slower clock and an independent opening generator. Separate hypotheses and adjust for multiplicity before treating these as confirmatory.

[Research index](../README.md) | [Study 01](../studies/01-presearch/README.md)
