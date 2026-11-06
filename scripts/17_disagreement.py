"""Do retrained models disagree where a model is wrong? Disagreement between training runs as an error flag, against
the model's own confidence.

Input:  data/processed/predictions/<name>_<year>Q<q>_cells.csv   per-cell output of script 08, one per model; the
                                                                 models are retrainings on the same or nearly the same
                                                                 labels (Studio's four 2024 runs by default)
Output: outputs/disagreement_<year>Q<q>.csv   per target model, group and flag: AUC for the model's errors (cells
                                                its call gets wrong against Kelpwatch), the share of its errors in the
                                                10% most-flagged cells, and the paired bootstrap difference from its
                                                own confidence

Flags, higher = more likely wrong:
  own          1 - |2 prob - 1| of the target model (its own confidence, as in script 08's check-here-first)
  others_calls share of the other models whose call differs from the target's call
  others_prob  |mean prob of the other models - prob of the target|
  others_std   standard deviation of prob over the other models
The others exclude the target, so a flag cannot score by repeating the target's own value. Groups: test_unseen,
test_far, and their kelp cells with 20 to 40% Kelpwatch canopy (thin; there every error is a miss, and the
earlier full-coverage check found own confidence at chance, AUC 0.47). Intervals: 95% over paired resamples of
along-shore runs (scripts 02 and 13), which cover which runs are tested, not which models were trained.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT

FLAGS = ["own", "others_calls", "others_prob", "others_std"]
N_BOOT = 1000
TOP = 0.10
SEED = 0


def auc(score, err):
    """P(flag of a wrong cell > flag of a right cell), ties half (Mann-Whitney)."""
    n1, n0 = err.sum(), (~err).sum()
    if not n1 or not n0:
        return np.nan
    r = pd.Series(score).rank().to_numpy()
    return (r[err].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def caught(score, err, top=TOP):
    """Share of the errors among the top share of cells by flag (ties at the cut by order)."""
    if not err.any():
        return np.nan
    k = int(np.ceil(top * len(score)))
    return err[np.argsort(-score, kind="stable")[:k]].sum() / err.sum()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", nargs="+",
                    default=["tiny_q2_p4_fix", "q2c_base_rerun", "q2c_seen100", "q2c_unseen100"],
                    help="model tags as passed to script 08 --name (at least 3)")
    ap.add_argument("--tag", default="studio4", help="name for this set of models in the output file")
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--quarter", type=int, default=2)
    args = ap.parse_args()
    assert len(args.names) >= 3, "need at least 3 models"

    cells = {}
    for n in args.names:
        path = C.PROCESSED / "predictions" / f"{n}_{args.year}Q{args.quarter}_cells.csv"
        if not path.exists():
            raise SystemExit(f"missing {path}; run script 08 for {n} first")
        cells[n] = pd.read_csv(path).set_index("station")
    ref = cells[args.names[0]]
    for n, c in cells.items():
        assert c.index.equals(ref.index) and c.label.equals(ref.label) and c.role.equals(ref.role), \
            f"{n}: cells, labels or roles differ from {args.names[0]}"
    bx = pd.to_numeric(ref.block_id.astype(str).str.split("_").str[0], errors="coerce")
    units = (ref.stretch.astype(str) + "_"
             + ((bx - bx.groupby(ref.stretch).transform("min")) // C.RUN_BLOCKS).astype("Int64").astype(str)).to_numpy()
    scored = ref.label.isin([PRESENT, ABSENT]) & np.logical_and.reduce(
        [c.pred.notna() & c.prob.notna() for c in cells.values()])
    P = np.column_stack([c.prob.to_numpy(float) for c in cells.values()])
    K = np.column_stack([c.pred.to_numpy() == 1 for c in cells.values()])
    y = (ref.label == PRESENT).to_numpy()
    thin = y & (ref.area.to_numpy() >= 180) & (ref.area.to_numpy() < 360)
    groups = {g: (ref.role == g).to_numpy() for g in ["test_unseen", "test_far"]}
    groups |= {f"{g}_thin": m & thin for g, m in list(groups.items())}

    rng = np.random.default_rng(SEED)
    rows = []
    for gname, gm in groups.items():
        m = gm & scored.to_numpy()
        u, u_idx = np.unique(units[m], return_inverse=True)
        idx = [np.flatnonzero(u_idx == j) for j in range(len(u))]
        draws = [np.concatenate([idx[j] for j in rng.integers(0, len(u), len(u))]) for _ in range(N_BOOT)]
        for i, n in enumerate(args.names):
            o = [j for j in range(len(args.names)) if j != i]
            p, call = P[m, i], K[m, i]
            err = call != y[m]
            flags = {"own": 1 - np.abs(2 * p - 1),
                     "others_calls": (K[m][:, o] != call[:, None]).mean(axis=1),
                     "others_prob": np.abs(P[m][:, o].mean(axis=1) - p),
                     "others_std": P[m][:, o].std(axis=1)}
            boot = {f: np.array([auc(v[d], err[d]) for d in draws]) for f, v in flags.items()}
            for f, v in flags.items():
                d = boot[f] - boot["own"]
                rows.append({"models": args.tag, "group": gname, "model": n, "flag": f, "runs": len(u),
                             "cells": int(m.sum()), "errors": int(err.sum()), "auc": auc(v, err),
                             "auc_minus_own": auc(v, err) - auc(flags["own"], err),
                             "ci_low": np.nanpercentile(d, 2.5), "ci_high": np.nanpercentile(d, 97.5),
                             f"errors_in_top_{int(TOP * 100)}pct": caught(v, err)})
    table = pd.DataFrame(rows)
    out = C.OUTPUTS / f"disagreement_{args.tag}_{args.year}Q{args.quarter}.csv"
    table.to_csv(out, index=False)
    with pd.option_context("display.width", 250, "display.max_rows", 500):
        print(f"Models: {', '.join(args.names)}. AUC for the target model's errors; intervals are the paired "
              f"difference from 'own' over {N_BOOT} resamples of along-shore runs (seed {SEED}).")
        print(table.drop(columns="models").to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    print(f"\nWrote {out}")
