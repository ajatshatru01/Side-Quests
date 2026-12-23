#!/usr/bin/env python3
"""
Stage 2: Bayesian Optimization over Rohu's Smart-Tier UCI parameters.

Uses Optuna (TPE) automatically when installed; otherwise falls back cleanly to a
zero-dependency Gaussian Process (RBF kernel) + Expected Improvement optimizer built
on NumPy & SciPy.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist
from scipy.stats import norm

from uci_match import run_match

# Novel Smart-Tier knobs and bounded safe search ranges (UCI integer spin space)
SEARCH_SPACE = {
    "ShannonWeight":      (0, 40),
    "EntropyScale":       (150, 600),
    "FragilityThreshold": (10, 50),
    "SoftminTau":         (15, 100),
    "SoftminWindow":      (20, 90),
}

BASELINE_SMART_OFF = {
    "UseEntropy": False,
    "UseFragility": False,
    "UseFragilityTime": False,
    "UseAdaptiveLMR": False,
    "UseSoftmin": False,
}

SMART_ON_FLAGS = {
    "UseEntropy": False,
    "UseShannon": True,
    "UseFragility": False,
    "UseFragilityTime": False,
    "UseAdaptiveLMR": True,
    "UseSoftmin": False,
}


def gp_suggest(X_norm: np.ndarray, y: np.ndarray, rng: np.random.Generator, n_cand: int = 512) -> np.ndarray:
    """RBF Gaussian Process posterior + Expected Improvement acquisition."""
    d = X_norm.shape[1]
    length_scale = 0.5
    noise = 0.05

    K = np.exp(-0.5 * cdist(X_norm, X_norm, metric="sqeuclidean") / (length_scale ** 2))
    K += (noise ** 2 + 1e-6) * np.eye(len(X_norm))
    y_mean = float(np.mean(y))
    y_centered = y - y_mean
    alpha = np.linalg.solve(K, y_centered)
    y_best = float(np.max(y))

    cands = rng.uniform(0.0, 1.0, size=(n_cand, d))
    Ks = np.exp(-0.5 * cdist(cands, X_norm, metric="sqeuclidean") / (length_scale ** 2))
    mu = y_mean + Ks @ alpha
    v = np.linalg.solve(K, Ks.T)
    var = np.maximum(1e-9, 1.0 - np.sum(Ks.T * v, axis=0))
    sigma = np.sqrt(var)

    xi = 0.01
    imp = mu - y_best - xi
    z = imp / sigma
    ei = imp * norm.cdf(z) + sigma * norm.pdf(z)
    return cands[int(np.argmax(ei))]


def decode_params(u: np.ndarray) -> dict:
    keys = list(SEARCH_SPACE.keys())
    params = {}
    for i, k in enumerate(keys):
        lo, hi = SEARCH_SPACE[k]
        params[k] = int(round(lo + float(u[i]) * (hi - lo)))
    return params


def run_builtin_gp(engine: str, trials: int, init_points: int, pairs: int, depth: int,
                   weights_file: str | None, seed: int) -> tuple[dict, list[dict]]:
    rng = np.random.default_rng(seed)
    d = len(SEARCH_SPACE)
    X_obs = []
    y_obs = []
    history = []

    base_opts = dict(BASELINE_SMART_OFF)
    if weights_file:
        base_opts["WeightsFile"] = weights_file

    best_score = -1.0
    best_params = None

    for t in range(1, trials + 1):
        if len(X_obs) < init_points:
            u = rng.uniform(0.0, 1.0, size=d)
        else:
            u = gp_suggest(np.array(X_obs), np.array(y_obs), rng)
        params = decode_params(u)
        opts_a = {**SMART_ON_FLAGS, **params}
        if weights_file:
            opts_a["WeightsFile"] = weights_file

        res = run_match(engine, engine, opts_a, base_opts,
                        pairs=pairs, depth=depth, verbose=False)
        score = res["score_rate"]

        X_obs.append(u)
        y_obs.append(score)
        entry = {"trial": t, "params": params, "score_rate": score, "elo": res["elo"],
                 "wdl": [res["wins"], res["draws"], res["losses"]]}
        history.append(entry)

        if score > best_score:
            best_score = score
            best_params = params

        print(f"[bayes {t:2d}/{trials}] score={score:.3f} elo={res['elo']:+6.1f} "
              f"W/D/L={res['wins']}/{res['draws']}/{res['losses']} | {params}", flush=True)

    return best_params or decode_params(rng.uniform(0, 1, d)), history


def run_optuna(engine: str, trials: int, pairs: int, depth: int,
               weights_file: str | None, seed: int) -> tuple[dict, list[dict]]:
    import optuna
    history = []
    base_opts = dict(BASELINE_SMART_OFF)
    if weights_file:
        base_opts["WeightsFile"] = weights_file

    def objective(trial):
        params = {k: trial.suggest_int(k, lo, hi) for k, (lo, hi) in SEARCH_SPACE.items()}
        opts_a = {**SMART_ON_FLAGS, **params}
        if weights_file:
            opts_a["WeightsFile"] = weights_file
        res = run_match(engine, engine, opts_a, base_opts, pairs=pairs, depth=depth, verbose=False)
        history.append({"trial": trial.number + 1, "params": params,
                        "score_rate": res["score_rate"], "elo": res["elo"],
                        "wdl": [res["wins"], res["draws"], res["losses"]]})
        print(f"[optuna {trial.number+1:2d}/{trials}] score={res['score_rate']:.3f} elo={res['elo']:+6.1f} | {params}", flush=True)
        return res["score_rate"]

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=trials)
    return study.best_params, history


def main():
    ap = argparse.ArgumentParser(description="Stage 2: Bayesian Optimization over Smart-Tier knobs")
    ap.add_argument("--engine", default=str(Path(__file__).resolve().parent.parent / "rohu.exe"))
    ap.add_argument("--trials", type=int, default=12)
    ap.add_argument("--init-points", type=int, default=4)
    ap.add_argument("--pairs", type=int, default=4, help="Opening pairs per trial (2*pairs games)")
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--weights", default=None, help="Optional Texel weights file")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="tuning/best_bayes_params.json")
    ap.add_argument("--history", default="tuning/bayes_opt_results.json")
    args = ap.parse_args()

    try:
        import optuna  # noqa: F401
        print("[bayes] using Optuna TPE sampler")
        best_params, history = run_optuna(args.engine, args.trials, args.pairs, args.depth, args.weights, args.seed)
    except ImportError:
        print("[bayes] Optuna not installed — using built-in RBF Gaussian Process + Expected Improvement")
        best_params, history = run_builtin_gp(args.engine, args.trials, args.init_points, args.pairs, args.depth, args.weights, args.seed)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(best_params, indent=2), encoding="utf-8")
    Path(args.history).write_text(json.dumps(history, indent=2), encoding="utf-8")
    print(f"\n[bayes] best params saved -> {args.out}\n{json.dumps(best_params, indent=2)}")


if __name__ == "__main__":
    main()
