#!/usr/bin/env python3
"""
Phase 6: Controlled SPRT Ablation Benchmark Suite for Rohu.

Pits the pure Fast-Tier baseline against isolated toggles of every Smart-Tier
mechanism and Texel-tuned weights across:
  1. Equal-strength fixed-depth engine-vs-engine matches
  2. Clock-controlled matches (specifically testing Fragility-Driven Time Budgeting)
  3. Practical sparring matches vs a shallower (fallible) opponent
"""
import argparse
import json
from pathlib import Path

from uci_match import run_match

FAST_BASELINE = {
    "UseShannon": False,
    "UseEntropy": False,
    "UseFragility": False,
    "UseFragilityTime": False,
    "UseAdaptiveLMR": False,
    "UseSoftmin": False,
}

ALL_SMART = {
    "UseShannon": True,
    "UseEntropy": True,
    "UseFragility": True,
    "UseFragilityTime": True,
    "UseAdaptiveLMR": True,
    "UseSoftmin": True,
}


def format_row(name: str, regime: str, r: dict) -> str:
    err = f"±{r['elo_err95']:.1f}" if r["elo_err95"] is not None else "n/a"
    return (
        f"| {name} | {regime} | {r['wins']}/{r['draws']}/{r['losses']} "
        f"| {r['score_rate']:.3f} | {r['elo']:+.1f} ({err}) | {r['llr']:+.2f} | {r['sprt_status']} |"
    )


def main():
    ap = argparse.ArgumentParser(description="Controlled SPRT ablation suite for Rohu")
    ap.add_argument("--engine", default=str(Path(__file__).resolve().parent.parent / "rohu.exe"))
    ap.add_argument("--pairs", type=int, default=8, help="Opening pairs per equal-strength arm")
    ap.add_argument("--depth", type=int, default=4, help="Fixed depth for equal-strength ablations")
    ap.add_argument("--tc-ms", type=int, default=1200, help="Initial clock (ms) for time-budget test")
    ap.add_argument("--inc-ms", type=int, default=40, help="Increment (ms) for time-budget test")
    ap.add_argument("--weights", default=None, help="Optional Texel weights file to ablate")
    ap.add_argument("--out-json", default="tuning/ablation_results.json")
    ap.add_argument("--out-md", default="tuning/ablation_table.md")
    args = ap.parse_args()

    arms = [
        ("Shannon reply entropy", {**FAST_BASELINE, "UseShannon": True}, "equal", None),
        ("Shannon + adaptive LMR", {**FAST_BASELINE, "UseShannon": True, "UseAdaptiveLMR": True}, "equal", None),
        ("Asymmetric Entropy (`UseEntropy`)",      {**FAST_BASELINE, "UseEntropy": True},       "equal", None),
        ("Directional Fragility (`UseFragility`)", {**FAST_BASELINE, "UseFragility": True},     "equal", None),
        ("Adaptive LMR (`UseAdaptiveLMR`)",        {**FAST_BASELINE, "UseAdaptiveLMR": True},   "equal", None),
        ("Softmin Cliffs (`UseSoftmin`)",          {**FAST_BASELINE, "UseSoftmin": True},       "equal", None),
        ("Full Smart Tier (All ON)",               dict(ALL_SMART),                             "equal", None),
        ("Fragility Time (`UseFragilityTime`)",    {**FAST_BASELINE, "UseFragilityTime": True}, "clock", None),
    ]
    if args.weights and Path(args.weights).exists():
        arms.append(("Texel Weights (`WeightsFile`)", {**FAST_BASELINE, "WeightsFile": args.weights}, "equal", None))

    # Practical sparring regime (vs depth-1 fallible Fast-Tier opponent)
    arms.append(("Fast Baseline vs d-1 opponent", dict(FAST_BASELINE), "sparring", None))
    arms.append(("Full Smart Tier vs d-1 opponent", dict(ALL_SMART),   "sparring", None))

    results = []
    md_lines = [
        "| Mechanism / Arm | Regime | W / D / L | Score | Elo (95% CI) | LLR | SPRT |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]

    for label, opts_a, regime, _ in arms:
        if regime == "equal":
            res = run_match(
                args.engine, args.engine, opts_a, FAST_BASELINE,
                pairs=args.pairs, depth=args.depth, use_sprt=False, verbose=False,
            )
            rlabel = f"Equal d{args.depth}"
        elif regime == "clock":
            res = run_match(
                args.engine, args.engine, opts_a, FAST_BASELINE,
                pairs=max(4, args.pairs // 2), depth=None, tc_ms=args.tc_ms, inc_ms=args.inc_ms,
                use_sprt=False, verbose=False,
            )
            rlabel = f"Clock {args.tc_ms}+{args.inc_ms}ms"
        else:
            res = run_match(
                args.engine, args.engine, opts_a, FAST_BASELINE,
                pairs=args.pairs, depth_a=args.depth, depth_b=max(1, args.depth - 1),
                use_sprt=False, verbose=False,
            )
            rlabel = f"Sparring d{args.depth} vs d{max(1, args.depth - 1)}"

        row = {"name": label, "regime": rlabel, **res}
        results.append(row)
        line = format_row(label, rlabel, res)
        md_lines.append(line)
        print(line, flush=True)

    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(results, indent=2), encoding="utf-8")
    Path(args.out_md).write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\n[ablation] saved -> {args.out_json} and {args.out_md}")


if __name__ == "__main__":
    main()
