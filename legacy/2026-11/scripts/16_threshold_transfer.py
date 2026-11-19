"""Does the kelp call threshold carry from one coast to another, and how many local labels fix it?

Input:  data/processed/predictions/<name>_<year>Q<q>_cells.csv   per-cell output of script 08 (prob = mean P(kelp))
Output: outputs/threshold_transfer_<year>Q<q>.csv            whole coast, per model and target: F1 as called and with
                                                               prob thresholds set without target labels
        outputs/threshold_transfer_local_<year>Q<q>.csv      per model, target and k: thresholds set from k labeled
                                                               along-shore runs of the target, scored on the rest
        outputs/threshold_transfer_by_kelp_<year>Q<q>.csv    the same draws binned by how many kelp cells they held

Script 14 found that every model ranks far-coast kelp well (AP 0.81 to 0.89) but calls too little of it (F1 as
called 0.31 to 0.54, against 0.75 to 0.82 at a matched operating point). A cell is called kelp when prob >= t, prob
being the cell's mean P(kelp). Ways to set t:
  as_called    the model's own call (kelp_frac >= 0.5), not a prob threshold
  prob_05      prob >= 0.5, untuned: separates the switch from kelp_frac to prob from any tuning
  val          the F1-best t on the val cells. These are effectively one run of the western (training) coast, with a
               higher kelp share, and they also picked the checkpoint: what can be tuned with no new-coast labels
  other_coast  the F1-best t on the other test coast (middle for far, far for middle)
  local        the F1-best t on k labeled runs of the target coast
  count_local  no threshold search: call the top share of the remaining cells by prob, the share being the kelp
               share of the k labeled runs (labels used only as a count)
  best_rest    the F1-best t on the scored cells themselves: an optimistic ceiling
Runs are 2 block columns (scripts 02 and 13). k = 1 and 2 use every subset of runs, larger k random subsets; the
subsets are drawn once per target and k and shared by all models. Draws whose runs hold no kelp cannot set a local
threshold: they are counted (share_draws_with_kelp) and left out of every local summary. Gains are paired within a
draw (local minus each other method on the same left-out runs). The F1-best t is the midpoint between the chosen
prob value and the next lower one, so ties and the tuning cells' exact values do not decide it.
q2c_unseen100 trained on pool_unseen runs between the test_unseen runs, so test_unseen is not a new coast for it
(new_coast = False); test_far is a new coast for every model. "Wrong" means "disagrees with Kelpwatch".
"""

import argparse
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT

TARGETS = {"test_unseen": "test_far", "test_far": "test_unseen"}  # target coast: the other test coast
K_RUNS = [1, 2, 4, 8]
N_RANDOM = 500  # draws for k above 2
KELP_BINS = [0, 1, 10, 50, np.inf]  # kelp cells in the tuning runs: none, 1-9, 10-49, 50+
SEED = 0


def best_threshold(s, y):
    """Midpoint between the prob value whose 'call everything at or above' gives the best F1 and the next lower
    distinct value (None without kelp)."""
    if not y.any():
        return None
    o = np.argsort(-s, kind="stable")
    ss, yy = s[o], y[o]
    last = np.r_[ss[1:] != ss[:-1], True]
    vals, tp, called = ss[last], np.cumsum(yy)[last], np.arange(1, len(ss) + 1)[last]
    k = int(np.argmax(2 * tp / (called + yy.sum())))
    return (vals[k] + vals[k + 1]) / 2 if k + 1 < len(vals) else vals[k] / 2


def f1(called, y):
    tp, fp, fn = (called & y).sum(), (called & ~y).sum(), (~called & y).sum()
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else np.nan


def top_share(s, share):
    """Call the top `share` of cells by prob (ties broken by order)."""
    called = np.zeros(len(s), bool)
    called[np.argsort(-s, kind="stable")[:int(round(share * len(s)))]] = True
    return called


def subsets(runs, k, rng):
    if k <= 2:
        return [np.array(c) for c in itertools.combinations(runs, k)]
    return [rng.choice(runs, k, replace=False) for _ in range(N_RANDOM)]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", nargs="+",
                    default=["tiny_q2_p4_fix", "q2c_base_rerun", "q2c_seen100", "q2c_unseen100"],
                    help="model tags as passed to script 08 --name")
    ap.add_argument("--trained-on-middle", nargs="*", default=["q2c_unseen100"],
                    help="models that trained on pool_unseen, so test_unseen is not a new coast for them")
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--quarter", type=int, default=2)
    ap.add_argument("--tag", default="", help="suffix for the output files, so runs on other models do not overwrite")
    args = ap.parse_args()

    data = {}
    for n in args.names:
        path = C.PROCESSED / "predictions" / f"{n}_{args.year}Q{args.quarter}_cells.csv"
        if not path.exists():
            raise SystemExit(f"missing {path}; run script 08 for {n} first")
        c = pd.read_csv(path)
        bx = pd.to_numeric(c.block_id.astype(str).str.split("_").str[0], errors="coerce")
        c = c.assign(run=(bx - bx.groupby(c.stretch).transform("min")) // C.RUN_BLOCKS)  # on all cells, as in 02, 13
        data[n] = c[c.label.isin([PRESENT, ABSENT]) & c.pred.notna() & c.prob.notna()].set_index("station")
    ref = data[args.names[0]]
    for n, c in data.items():  # same scored cells in every file, so draws can be shared
        assert c.index.equals(ref.index) and c.role.equals(ref.role) and c.label.equals(ref.label), \
            f"{n}: scored cells differ from {args.names[0]}; this script needs them identical"

    # Run subsets, drawn once per target and k and shared by every model.
    draws = {}
    for i, target in enumerate(TARGETS):
        runs = np.unique(ref.run[ref.role == target].to_numpy())
        for k in K_RUNS:
            if k < len(runs):
                draws[target, k] = subsets(runs, k, np.random.default_rng([SEED, i, k]))

    whole, local, by_kelp = [], [], []
    for n, c in data.items():
        def part(r):
            m = (c.role == r).to_numpy()
            return (c.prob.to_numpy(float)[m], (c.label == PRESENT).to_numpy()[m], c.pred.to_numpy()[m] == 1,
                    c.run.to_numpy()[m])
        t_val = best_threshold(*part("val")[:2])
        assert t_val is not None, f"{n}: no kelp in the val cells"
        for target, other in TARGETS.items():
            s, y, as_called, run = part(target)
            if not y.any():
                print(f"{n}, {target}: no kelp cells, skipped")
                continue
            t_other = best_threshold(*part(other)[:2])
            t_best = best_threshold(s, y)
            new_coast = not (target == "test_unseen" and n in args.trained_on_middle)
            whole.append({"model": n, "target": target, "new_coast": new_coast, "cells": len(y),
                          "kelp_cells": int(y.sum()), "t_val": t_val, "t_other_coast": t_other, "t_best": t_best,
                          "f1_as_called": f1(as_called, y), "f1_prob_05": f1(s >= 0.5, y), "f1_val": f1(s >= t_val, y),
                          "f1_other_coast": f1(s >= t_other, y) if t_other is not None else np.nan,
                          "f1_count_oracle": f1(top_share(s, y.mean()), y), "f1_best": f1(s >= t_best, y)})
            for k in K_RUNS:
                if (target, k) not in draws:
                    continue
                d = []
                for pick_runs in draws[target, k]:
                    pick = np.isin(run, pick_runs)
                    rest = ~pick
                    t = best_threshold(s[pick], y[pick])
                    row = {"kelp": int(y[pick].sum()), "cells": int(pick.sum())}
                    if t is not None and y[rest].any():
                        sr, yr = s[rest], y[rest]
                        row |= {"t_local": t, "f1_local_in_sample": f1(s[pick] >= t, y[pick]),
                                "local": f1(sr >= t, yr), "as_called": f1(as_called[rest], yr),
                                "prob_05": f1(sr >= 0.5, yr), "val": f1(sr >= t_val, yr),
                                "other_coast": f1(sr >= t_other, yr) if t_other is not None else np.nan,
                                "count_local": f1(top_share(sr, y[pick].mean()), yr),
                                "best_rest": f1(sr >= best_threshold(sr, yr), yr)}
                    d.append(row)
                d = pd.DataFrame(d)
                ok = d.dropna(subset=["local"]) if "local" in d else d.iloc[:0]
                row = {"model": n, "target": target, "new_coast": new_coast, "k_runs": k, "draws": len(d),
                       "share_draws_with_kelp": len(ok) / len(d),
                       "tuning_kelp_median": d.kelp.median(), "tuning_kelp_p90": d.kelp.quantile(0.9)}
                if len(ok):
                    row |= {f"f1_{m}_median": ok[m].median()
                            for m in ["as_called", "prob_05", "val", "other_coast", "local", "count_local", "best_rest"]}
                    row |= {"f1_local_p10": ok.local.quantile(0.1), "f1_local_p90": ok.local.quantile(0.9),
                            "f1_local_in_sample_median": ok.f1_local_in_sample.median(),
                            "t_local_p10": ok.t_local.quantile(0.1), "t_local_median": ok.t_local.median(),
                            "t_local_p90": ok.t_local.quantile(0.9)}
                    for m in ["as_called", "prob_05", "val", "other_coast"]:
                        g = ok.local - ok[m]
                        row[f"gain_over_{m}_median"] = g.median()
                        row[f"share_local_beats_{m}"] = (g > 0).mean()
                    for lo, hi in zip(KELP_BINS[1:-1], KELP_BINS[2:]):
                        b = ok[(ok.kelp >= lo) & (ok.kelp < hi)]
                        if len(b):
                            by_kelp.append({"model": n, "target": target, "new_coast": new_coast, "k_runs": k,
                                            "tuning_kelp": f"{lo}-{hi - 1:g}" if np.isfinite(hi) else f"{lo}+",
                                            "draws": len(b), "f1_local_median": b.local.median(),
                                            "f1_val_median": b.val.median(),
                                            "gain_over_val_median": (b.local - b.val).median(),
                                            "share_local_beats_val": (b.local > b.val).mean(),
                                            "gain_over_as_called_median": (b.local - b.as_called).median()})
                local.append(row)

    tag = f"_{args.tag}" if args.tag else ""
    out = {s: C.OUTPUTS / f"threshold_transfer{s}_{args.year}Q{args.quarter}{tag}.csv" for s in ["", "_local", "_by_kelp"]}
    whole, local, by_kelp = pd.DataFrame(whole), pd.DataFrame(local), pd.DataFrame(by_kelp)
    for (s, path), t in zip(out.items(), [whole, local, by_kelp]):
        t.to_csv(path, index=False)
    fmt = lambda v: f"{v:.3f}"
    with pd.option_context("display.width", 320, "display.max_columns", 50):
        print("Whole coast, no labels from the target coast (except f1_count_oracle and f1_best):")
        print(whole.to_string(index=False, float_format=fmt))
        print(f"\nThresholds from k labeled runs of the target coast, scored on the other runs (k = 1, 2: every "
              f"subset; larger k: {N_RANDOM} random subsets; only draws whose runs hold kelp; medians):")
        cols = ["model", "target", "new_coast", "k_runs", "draws", "share_draws_with_kelp", "tuning_kelp_median",
                "f1_as_called_median", "f1_prob_05_median", "f1_val_median", "f1_other_coast_median",
                "f1_count_local_median", "f1_local_median", "f1_local_p10", "f1_local_p90", "f1_best_rest_median",
                "gain_over_val_median", "share_local_beats_val", "gain_over_as_called_median"]
        print(local[[c for c in cols if c in local]].to_string(index=False, float_format=fmt))
        print("\nBy kelp cells in the labeled runs:")
        print(by_kelp.to_string(index=False, float_format=fmt))
    print(f"\nWrote {', '.join(str(p) for p in out.values())}")
