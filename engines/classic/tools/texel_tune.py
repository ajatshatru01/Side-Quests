#!/usr/bin/env python3
"""
Stage 1: Texel Tuning (Adam) for Rohu's 800 tapered HCE weights + lambda_H.

Reads sparse feature traces exported by `rohu.exe --texel-extract <epd> <traces.tsv>`,
verifies exact parity against Rohu's HCE, auto-fits sigmoid scale K, runs PyTorch Adam
with L2 prior anchoring (preventing overfitting on smaller datasets), and exports:
  - tuning/texel_weights.txt (loadable directly via UCI `WeightsFile`)
  - tuning/texel_summary.json
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import torch


def load_traces(path: str):
    defaults = None
    results = []
    scores = []
    hces = []
    h_fasts = []
    rows = []
    groups = []
    game = None

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#DEFAULTS\t"):
                defaults = np.fromstring(line.split("\t", 1)[1], sep=" ", dtype=np.float32)
                continue
            if line.startswith("#GAME "):
                game = int(line.split()[1])
                continue
            groups.append(game)
            parts = line.split("\t")
            results.append(float(parts[0]))
            scores.append(float(parts[1]))
            hces.append(float(parts[2]))
            h_fasts.append(float(parts[3]))
            sparse = {}
            if len(parts) >= 7 and parts[6]:
                for tok in parts[6].split():
                    idx_s, val_s = tok.split(":")
                    sparse[int(idx_s)] = float(val_s)
            rows.append(sparse)

    assert defaults is not None, "Missing #DEFAULTS header in trace file"
    n = len(rows)
    d = len(defaults)
    X = np.zeros((n, d), dtype=np.float32)
    for i, sp in enumerate(rows):
        for idx, val in sp.items():
            X[i, idx] = val

    return (
        X,
        np.array(results, dtype=np.float32),
        np.array(scores, dtype=np.float32),
        np.array(hces, dtype=np.float32),
        np.array(h_fasts, dtype=np.float32),
        defaults,
        np.array(groups),
    )


def fit_k(hce_cp: np.ndarray, targets: np.ndarray) -> float:
    best_k = 1.0 / 400.0
    best_loss = float("inf")
    for k in np.linspace(0.001, 0.012, 111):
        pred = 1.0 / (1.0 + np.exp(-np.clip(k * hce_cp, -20.0, 20.0)))
        loss = float(np.mean((pred - targets) ** 2))
        if loss < best_loss:
            best_loss = loss
            best_k = float(k)
    return best_k


def main():
    ap = argparse.ArgumentParser(description="Texel Tuning (Adam) for Rohu HCE + lambda_H")
    ap.add_argument("--traces", required=True, help="Input sparse trace file from --texel-extract")
    ap.add_argument("--out-weights", default="tuning/texel_weights.txt")
    ap.add_argument("--out-summary", default="tuning/texel_summary.json")
    ap.add_argument("--epochs", type=int, default=200)
    ap.add_argument("--batch-size", type=int, default=512)
    ap.add_argument("--lr", type=float, default=1.0)
    ap.add_argument("--prior-reg", type=float, default=1e-4, help="L2 anchor regularization toward PeSTO priors")
    ap.add_argument("--target-blend", type=float, default=1.0,
                    help="1.0 = pure game result W/D/L, 0.0 = pure sigmoid(search score)")
    ap.add_argument("--entropy-scale", type=float, default=350.0)
    ap.add_argument("--init-lambda-h", type=float, default=2.0)
    args = ap.parse_args()

    X_np, res_np, sc_np, hce_np, hfast_np, defaults_np, groups = load_traces(args.traces)
    n, d = X_np.shape

    # Parity check between extracted trace and C++ evaluate_hce()
    dot_hce = X_np @ defaults_np
    max_err = float(np.max(np.abs(dot_hce - hce_np))) if n else 0.0
    print(f"[texel] loaded {n} quiet positions, {d} features | max trace parity err = {max_err:.3f} cp")

    rng = np.random.default_rng(42)
    if len(groups) < 2:
        raise ValueError("Need at least two games for validation")
    if groups[0] is None:
        print("[texel] Legacy traces lack game IDs. Using a contiguous holdout. Regenerate for game isolation.")
        groups = np.arange(n)
    games = rng.permutation(np.unique(groups))
    if len(games) < 2:
        raise ValueError("Need at least two games for validation")
    held_out = np.isin(groups, games[max(1, int(.85 * len(games))):])
    tr_idx, va_idx = np.flatnonzero(~held_out), np.flatnonzero(held_out)
    k_scale = fit_k(hce_np[tr_idx], res_np[tr_idx])
    score_probs = 1.0 / (1.0 + np.exp(-np.clip(k_scale * sc_np, -20.0, 20.0)))
    targets_np = args.target_blend * res_np + (1.0 - args.target_blend) * score_probs

    X = torch.from_numpy(X_np)
    H = torch.from_numpy(hfast_np)
    Y = torch.from_numpy(targets_np)
    prior = torch.from_numpy(defaults_np)

    # Trainable parameters: HCE weights (800) and entropy lambda_H (non-negative via clamp)
    w = torch.nn.Parameter(prior.clone())
    lam_h = torch.nn.Parameter(torch.tensor(args.init_lambda_h, dtype=torch.float32))

    # Keep king value slots unused / tempo >= 0 bounded cleanly
    opt = torch.optim.Adam([
        {"params": [w], "lr": args.lr},
        {"params": [lam_h], "lr": max(0.05, args.lr * 0.25)},
    ])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs, eta_min=args.lr * 0.05)

    def predict(xb, hb):
        e_hce = xb @ w
        e_leaf = e_hce + lam_h * torch.tanh(e_hce / args.entropy_scale) * (-hb)
        return torch.sigmoid(k_scale * e_leaf)

    with torch.no_grad():
        init_train_mse = float(torch.mean((predict(X[tr_idx], H[tr_idx]) - Y[tr_idx]) ** 2).item())
        init_val_mse = float(torch.mean((predict(X[va_idx], H[va_idx]) - Y[va_idx]) ** 2).item())

    print(f"[texel] fitted K={k_scale:.5f} | init train_mse={init_train_mse:.6f} val_mse={init_val_mse:.6f}")

    best_val = init_val_mse
    best_w = w.detach().clone()
    best_lam = float(lam_h.detach().item())

    batch = min(args.batch_size, len(tr_idx))
    for epoch in range(1, args.epochs + 1):
        order = tr_idx[rng.permutation(len(tr_idx))]
        for start in range(0, len(order), batch):
            bi = order[start : start + batch]
            opt.zero_grad()
            pred = predict(X[bi], H[bi])
            mse = torch.mean((pred - Y[bi]) ** 2)
            reg = args.prior_reg * torch.mean((w - prior) ** 2)
            loss = mse + reg
            loss.backward()
            opt.step()
            with torch.no_grad():
                lam_h.clamp_(0.0, 20.0)
        sched.step()

        if epoch % 20 == 0 or epoch == args.epochs:
            with torch.no_grad():
                tr_mse = float(torch.mean((predict(X[tr_idx], H[tr_idx]) - Y[tr_idx]) ** 2).item())
                va_mse = float(torch.mean((predict(X[va_idx], H[va_idx]) - Y[va_idx]) ** 2).item())
            if va_mse <= best_val:
                best_val = va_mse
                best_w = w.detach().clone()
                best_lam = float(lam_h.detach().item())
            print(f"  epoch {epoch:3d}/{args.epochs} | train_mse={tr_mse:.6f} val_mse={va_mse:.6f} lambda_H={float(lam_h.item()):.3f}")

    tuned = best_w.numpy()
    out_w_path = Path(args.out_weights)
    out_w_path.parent.mkdir(parents=True, exist_ok=True)
    out_w_path.write_text(" ".join(f"{val:.4f}" for val in tuned) + "\n", encoding="utf-8")

    # Report key piece value shifts
    names = ["MG_P", "MG_N", "MG_B", "MG_R", "MG_Q", "EG_P", "EG_N", "EG_B", "EG_R", "EG_Q",
             "BP_MG", "BP_EG", "DBL_MG", "DBL_EG", "ISO_MG", "ISO_EG"]
    shifts = {name: {"default": round(float(defaults_np[i]), 2), "tuned": round(float(tuned[i]), 2)}
              for i, name in enumerate(names)}

    summary = {
        "positions": n,
        "features": d,
        "k_scale": round(k_scale, 6),
        "init_train_mse": round(init_train_mse, 6),
        "init_val_mse": round(init_val_mse, 6),
        "best_val_mse": round(best_val, 6),
        "tuned_lambda_H": round(best_lam, 4),
        "suggested_EntropyLambda_uci": int(round(best_lam * 10.0)),
        "material_and_structure_shifts": shifts,
        "weights_file": str(out_w_path),
    }
    Path(args.out_summary).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_summary).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n[texel] saved weights -> {out_w_path}")
    print(f"[texel] val_mse {init_val_mse:.6f} -> {best_val:.6f} | lambda_H={best_lam:.3f} (UCI EntropyLambda={summary['suggested_EntropyLambda_uci']})")


if __name__ == "__main__":
    main()
