#!/usr/bin/env python3
"""
Stage 3: SPSA (Simultaneous Perturbation Stochastic Approximation) self-play tuner
over Rohu's UCI spin options. Matches the workflow used by modern chess engines.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from uci_match import run_match

# (default, min, max, c_end_step, r_end_rate)
DEFAULT_SPECS = {
    "ShannonWeight":      (15.0,  0.0,   40.0, 4.0,  0.05),
    "EntropyScale":       (350.0, 100.0, 700.0, 35.0, 0.05),
    "FragilityThreshold": (25.0,  8.0,   60.0,  4.0, 0.05),
    "SoftminTau":         (40.0,  10.0, 120.0,  8.0, 0.05),
    "SoftminWindow":      (50.0,  15.0, 120.0,  8.0, 0.05),
}

SMART_ON_FLAGS = {
    "UseEntropy": False,
    "UseShannon": True,
    "UseFragility": False,
    "UseFragilityTime": False,
    "UseAdaptiveLMR": True,
    "UseSoftmin": False,
}


def main():
    ap = argparse.ArgumentParser(description="Stage 3: SPSA self-play tuning over UCI spin options")
    ap.add_argument("--engine", default=str(Path(__file__).resolve().parent.parent / "rohu.exe"))
    ap.add_argument("--init", default=None, help="Optional JSON file from Stage 2 BayesOpt")
    ap.add_argument("--iters", type=int, default=20)
    ap.add_argument("--pairs", type=int, default=2, help="Opening pairs per SPSA iteration (2*pairs games)")
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--weights", default=None, help="Optional Texel weights file")
    ap.add_argument("--seed", type=int, default=123)
    ap.add_argument("--out", default="tuning/best_spsa_params.json")
    ap.add_argument("--history", default="tuning/spsa_history.jsonl")
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    keys = list(DEFAULT_SPECS.keys())
    theta = np.array([DEFAULT_SPECS[k][0] for k in keys], dtype=np.float64)
    lo = np.array([DEFAULT_SPECS[k][1] for k in keys], dtype=np.float64)
    hi = np.array([DEFAULT_SPECS[k][2] for k in keys], dtype=np.float64)
    c_end = np.array([DEFAULT_SPECS[k][3] for k in keys], dtype=np.float64)
    r_end = np.array([DEFAULT_SPECS[k][4] for k in keys], dtype=np.float64)

    if args.init and Path(args.init).exists():
        init_data = json.loads(Path(args.init).read_text(encoding="utf-8"))
        for i, k in enumerate(keys):
            if k in init_data:
                theta[i] = float(np.clip(init_data[k], lo[i], hi[i]))
        print(f"[spsa] initialized from {args.init}")

    # Standard Spall schedule constants
    alpha = 0.602
    gamma = 0.101
    A = max(1.0, 0.1 * args.iters)
    c = c_end * ((args.iters ** gamma))
    a = r_end * (c_end ** 2) * ((A + args.iters) ** alpha)

    hist_path = Path(args.history)
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    hist_file = hist_path.open("w", encoding="utf-8")

    try:
        for k_iter in range(1, args.iters + 1):
            ck = c / (k_iter ** gamma)
            ak = a / ((A + k_iter) ** alpha)
            delta = rng.choice([-1.0, 1.0], size=len(keys))

            theta_plus = np.clip(theta + ck * delta, lo, hi)
            theta_minus = np.clip(theta - ck * delta, lo, hi)

            opts_plus = {**SMART_ON_FLAGS, **{keys[i]: int(round(theta_plus[i])) for i in range(len(keys))}}
            opts_minus = {**SMART_ON_FLAGS, **{keys[i]: int(round(theta_minus[i])) for i in range(len(keys))}}
            if args.weights:
                opts_plus["WeightsFile"] = args.weights
                opts_minus["WeightsFile"] = args.weights

            res = run_match(args.engine, args.engine, opts_plus, opts_minus,
                            pairs=args.pairs, depth=args.depth, verbose=False)

            # Gradient signal: +1 when theta_plus wins all, -1 when theta_minus wins all
            grad_signal = float(res["wins"] - res["losses"]) / max(1, res["games"])
            theta = np.clip(theta + ak * (grad_signal / np.maximum(ck, 1e-6)) * delta, lo, hi)

            rounded = {keys[i]: int(round(theta[i])) for i in range(len(keys))}
            row = {
                "iter": k_iter,
                "wdl": [res["wins"], res["draws"], res["losses"]],
                "grad_signal": round(grad_signal, 4),
                "theta": rounded,
            }
            hist_file.write(json.dumps(row) + "\n")
            hist_file.flush()
            print(f"[spsa {k_iter:2d}/{args.iters}] W/D/L={res['wins']}/{res['draws']}/{res['losses']} "
                  f"sig={grad_signal:+.2f} | {rounded}", flush=True)
    finally:
        hist_file.close()

    final_params = {keys[i]: int(round(theta[i])) for i in range(len(keys))}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(final_params, indent=2), encoding="utf-8")
    print(f"\n[spsa] final params saved -> {args.out}\n{json.dumps(final_params, indent=2)}")


if __name__ == "__main__":
    main()
