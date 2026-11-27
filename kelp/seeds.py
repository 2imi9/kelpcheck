"""Q2c with seeds (moved from scripts/18_seed_summary.py): each arm trained several times in our pipeline,
compared on the same 2024 Q2 test cells against the spread between seeds.

Input:  data/processed/predictions/<run>_<year>Q<q>_cells.csv   per-cell output of script 08 for every run named
        <prefix>_<arm>_<seed> (default prefix ts, arms base, seen, unseen; cluster/slurm/seed_run.sbatch)
Output: outputs/seed_runs_<prefix>_<year>Q<q>.csv      per run and group: F1 as called (P, R), AP of prob, F1 at
                                                        Kelpwatch's kelp count, best F1 and its threshold, F1 with
                                                        the threshold tuned on the val cells
        outputs/seed_arms_<prefix>_<year>Q<q>.csv      per arm: mean and sd over seeds; per pair of arms: difference
                                                        of means and an exact permutation p-value over seeds

The unit of replication is the training run: arm differences are judged against how much runs with the same labels
differ, which the Studio comparison (one run per arm) could not do. Measures as in scripts 14 and 16: prob is the
cell's mean P(kelp); F1 at Kelpwatch's count calls as many cells as Kelpwatch has kelp (uses the kelp total, not
which cells); the val threshold is the F1-best prob threshold on the val cells (western coast). Groups: test_unseen
(the coast the unseen arm's labels came from; its pool blocks sit between these runs) and test_far (a coast neither
arm saw). The permutation test reassigns runs to the two arms in every possible way (exact; with 5 and 5 runs, 252
splits), two-sided on the difference of means.

    python -m kelp seed-summary [--prefix ts] [--arms base seen unseen] [--year 2024]
"""

import argparse
import itertools
import re

import numpy as np
import pandas as pd

from kelp import config as C
from kelp.metrics import ABSENT, PRESENT

GROUPS = ["test_unseen", "test_far"]
METRICS = ["f1_called", "precision", "recall", "ap", "f1_at_kw", "f1_best", "t_best", "f1_val_t"]


def curve(s, y):
    """Distinct thresholds (descending) with cumulative kelp hits and cells called at or above each."""
    o = np.argsort(-s, kind="stable")
    ss, yy = s[o], y[o]
    last = np.r_[ss[1:] != ss[:-1], True]
    return ss[last], np.cumsum(yy)[last], np.arange(1, len(ss) + 1)[last]


def best_threshold(s, y):
    vals, tp, called = curve(s, y)
    k = int(np.argmax(2 * tp / (called + y.sum())))
    return (vals[k] + vals[k + 1]) / 2 if k + 1 < len(vals) else vals[k] / 2


def f1(called, y):
    tp, fp, fn = (called & y).sum(), (called & ~y).sum(), (~called & y).sum()
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else np.nan


def measures(s, y, called, t_val):
    vals, tp, n = curve(s, y)
    kelp = y.sum()
    precision = tp / n
    k = int(np.searchsorted(n, kelp))  # first threshold calling >= kelp cells; interpolate inside its tie block
    lo_n, lo_tp = (n[k - 1], tp[k - 1]) if k else (0, 0)
    t_best = best_threshold(s, y)
    return {"f1_called": f1(called, y),
            "precision": (called & y).sum() / called.sum() if called.any() else np.nan,
            "recall": (called & y).sum() / kelp,
            "ap": (np.diff(tp, prepend=0) / kelp * precision).sum(),
            "f1_at_kw": (lo_tp + (kelp - lo_n) * (tp[k] - lo_tp) / (n[k] - lo_n)) / kelp,
            "f1_best": f1(s >= t_best, y), "t_best": t_best, "f1_val_t": f1(s >= t_val, y)}


def permutation_p(a, b):
    """Exact two-sided p for the difference of means, over every split of the pooled runs into |a| and |b|
    (NaN if any run has no value)."""
    pooled, na = np.r_[a, b], len(a)
    if np.isnan(pooled).any():
        return np.nan
    obs = abs(a.mean() - b.mean())
    diffs = [abs(pooled[list(i)].mean() - np.delete(pooled, list(i)).mean())
             for i in itertools.combinations(range(len(pooled)), na)]
    return float(np.mean(np.array(diffs) >= obs - 1e-12))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp seed-summary")
    ap.add_argument("--prefix", default="ts")
    ap.add_argument("--arms", nargs="+", default=["base", "seen", "unseen"])
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--quarter", type=int, default=2)
    ap.add_argument("--tag", default="", help="suffix for the output files, so other arm sets do not overwrite")
    args = ap.parse_args(argv)
    pat = re.compile(rf"^{args.prefix}_({'|'.join(args.arms)})_(\d+)_{args.year}Q{args.quarter}_cells\.csv$")
    files = sorted((m.group(1), int(m.group(2)), p) for p in (C.PROCESSED / "predictions").iterdir()
                   if (m := pat.match(p.name)))
    if not files:
        raise SystemExit(f"no {args.prefix}_<arm>_<seed> cells files for {args.year} Q{args.quarter}")
    cells = {(arm, seed): pd.read_csv(path).set_index("station") for arm, seed, path in files}
    ref = next(iter(cells.values()))
    for (arm, seed), c in cells.items():
        assert c.index.equals(ref.index) and c.label.equals(ref.label) and c.role.equals(ref.role), \
            f"{args.prefix}_{arm}_{seed}: cells, labels or roles differ"
    # One scored set for every run, so all runs are measured on the same cells.
    ok = ref.label.isin([PRESENT, ABSENT]) & np.logical_and.reduce(
        [c.pred.notna() & c.prob.notna() for c in cells.values()])
    print(f"Runs: {len(cells)}; cells scored in every run: {ok.sum():,} of {ref.label.isin([PRESENT, ABSENT]).sum():,}")
    rows = []
    for (arm, seed), c in cells.items():
        val = ok & (c.role == "val")
        t_val = best_threshold(c.prob[val].to_numpy(float), (c.label[val] == PRESENT).to_numpy())
        for g in GROUPS:
            m = ok & (c.role == g)
            s, y = c.prob[m].to_numpy(float), (c.label[m] == PRESENT).to_numpy()
            rows.append({"run": f"{args.prefix}_{arm}_{seed}", "arm": arm, "seed": seed, "group": g, "cells": int(m.sum()),
                         "kelp_cells": int(y.sum()), "t_val": t_val, **measures(s, y, (c.pred[m] == 1).to_numpy(), t_val)})
    runs = pd.DataFrame(rows)

    summary = []
    for g in GROUPS:
        r = runs[runs.group == g]
        for arm in args.arms:
            a = r[r.arm == arm]
            if len(a):
                summary.append({"group": g, "compare": arm, "runs": len(a),
                                **{f"{k}_mean": a[k].mean() for k in METRICS},
                                **{f"{k}_sd": a[k].std(ddof=1) if len(a) > 1 else np.nan for k in METRICS}})
        for x, z in itertools.combinations(args.arms, 2):
            a, b = r[r.arm == x], r[r.arm == z]
            if len(a) >= 2 and len(b) >= 2:
                summary.append({"group": g, "compare": f"{x} minus {z}", "runs": f"{len(a)} vs {len(b)}",
                                **{f"{k}_mean": a[k].mean() - b[k].mean() for k in METRICS},
                                **{f"{k}_p": permutation_p(a[k].to_numpy(), b[k].to_numpy()) for k in METRICS}})
    summary = pd.DataFrame(summary)
    tag = f"_{args.tag}" if args.tag else ""
    out_runs = C.OUTPUTS / f"seed_runs_{args.prefix}_{args.year}Q{args.quarter}{tag}.csv"
    out_arms = C.OUTPUTS / f"seed_arms_{args.prefix}_{args.year}Q{args.quarter}{tag}.csv"
    runs.to_csv(out_runs, index=False)
    summary.to_csv(out_arms, index=False)
    fmt = lambda v: f"{v:.3f}"
    with pd.option_context("display.width", 300, "display.max_columns", 60, "display.max_rows", 200):
        print("Per run:")
        print(runs.to_string(index=False, float_format=fmt))
        for g in GROUPS:
            s = summary[summary.group == g]
            print(f"\n{g}: arm means (sd over seeds) and differences (exact permutation p over seeds)")
            for _, row in s.iterrows():
                if "minus" in row["compare"]:
                    print(f"  {row['compare']:22s} ({row['runs']}): " + ", ".join(
                        f"{k} {row[f'{k}_mean']:+.3f} (p {row[f'{k}_p']:.3f})" for k in ["f1_called", "ap", "f1_at_kw", "f1_val_t"]))
                else:
                    print(f"  {row['compare']:22s} (n={row['runs']}): " + ", ".join(
                        f"{k} {row[f'{k}_mean']:.3f} ({row[f'{k}_sd']:.3f})" for k in ["f1_called", "precision", "recall", "ap", "f1_at_kw", "f1_val_t"]))
    print(f"\nWrote {out_runs} and {out_arms}")
    return 0
