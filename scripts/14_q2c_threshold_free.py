"""Threshold-free check on the Q2c models: do the training runs rank cells differently, or do they mostly call kelp
at different confidence levels? And are the kelp cells one run finds and another misses thin kelp?

Input:  data/processed/predictions/<name>_<year>Q<q>_cells.csv   per-cell output of script 08
Output: outputs/q2c_threshold_free_<year>Q<q>.csv   per group, score and model: AP, best F1 and F1 at Kelpwatch's
                                                    kelp count, each minus the reference, plus a contrast row
                                                    (A minus B), with paired bootstrap 95% intervals; F1 as called
        outputs/q2c_canopy_recall_<year>Q<q>.csv    per group and Kelpwatch canopy bin: each model's recall, and for
                                                    model pairs the kelp cells found by one and missed by the other

Scores: prob (mean P(kelp) of the cell's 10 m pixels) and kelp_frac (share of the cell mapped as kelp; the call is
kelp_frac >= 0.5, so F1 as called is a point on its curve but not on prob's). Measures over thresholds:
  ap         average precision, as in scikit-learn (tied scores form one threshold); chance level = kelp share
  f1_best    the best F1 over thresholds (uses the labels: an optimistic ceiling for that score)
  f1_at_kw   F1 when exactly as many cells are called as Kelpwatch has kelp cells (precision = recall), the
             matched operating point; cells tied at the cut get fractional credit
Reading it: the F1 gap as called is an operating-point (confidence) difference when the matched-point F1 gap
(f1_at_kw, f1_best) is much smaller than the F1-as-called gap and inside the gap between the two models trained on
the same labels (tiny_q2_p4_fix minus q2c_base_rerun, printed as the first model's row). A paired interval that
covers 0 is not by itself evidence that two models are equal. AP is a summary over all recall levels and can hide a
ranking gap near the call, so it is secondary to the matched-point F1.
Groups: test_unseen and test_far only (test_seen has 2 kelp cells in 2024; pooling coasts with 26% and 5% kelp
would turn a per-coast confidence offset into an AP difference). Canopy bins are Kelpwatch's canopy area in the
30 m cell, [lo, hi) as in cluster/canopy_recall.py: 20 to 40% (thin), 40 to 60%, 60% and above. Cells, run units
and the caveat that the bootstrap covers which runs are tested, not retraining noise, are as in scripts/13. Draws
that pick no run with kelp have no AP and are left out; their number is printed.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT

GROUPS = ["test_unseen", "test_far"]
SCORES = ["prob", "kelp_frac"]
MEASURES = ["ap", "f1_best", "f1_at_kw"]
CUTS_M2 = [180, 360, 540, np.inf]  # 20, 40 and 60% of a 900 m2 cell
BIN_NAMES = ["20-40%", "40-60%", "60%+"]
N_BOOT = 2000
CHUNK = 100  # bootstrap draws per pass, to keep the draws x cells arrays small
SEED = 0


def curve_measures(score, y, w):
    """AP, best F1 and F1 at the kelp count for each row of cell weights w (draws x cells)."""
    o = np.argsort(-score, kind="stable")
    s, y, w = score[o], y[o], w[:, o]
    last = np.r_[s[1:] != s[:-1], True]  # last cell of each run of tied scores: one threshold per distinct score
    tp = np.cumsum(w * y, axis=1)[:, last]
    called = np.cumsum(w, axis=1)[:, last]
    kelp = tp[:, -1]
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.where(called > 0, tp / called, 0.0)
        ap = (np.diff(tp, axis=1, prepend=0) / kelp[:, None] * precision).sum(axis=1)
        f1_best = (2 * tp / (called + kelp[:, None])).max(axis=1)
        # First threshold that calls at least `kelp` cells; interpolate tp inside its tie block.
        k = (called < kelp[:, None]).sum(axis=1)
        c0, t0 = np.pad(called, ((0, 0), (1, 0))), np.pad(tp, ((0, 0), (1, 0)))
        rows = np.arange(len(w))
        c_lo, c_hi, t_lo, t_hi = c0[rows, k], c0[rows, k + 1], t0[rows, k], t0[rows, k + 1]
        f1_at_kw = (t_lo + (kelp - c_lo) * (t_hi - t_lo) / (c_hi - c_lo)) / kelp
    nan = kelp == 0
    return {"ap": np.where(nan, np.nan, ap), "f1_best": np.where(nan, np.nan, f1_best),
            "f1_at_kw": np.where(nan, np.nan, f1_at_kw)}


def f1(tp, fp, fn):
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else np.nan


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", nargs="+",
                    default=["tiny_q2_p4_fix", "q2c_base_rerun", "q2c_seen100", "q2c_unseen100"],
                    help="model tags as passed to script 08 --name")
    ap.add_argument("--reference", default="q2c_base_rerun", help="model the others are compared with")
    ap.add_argument("--contrast", nargs=2, default=["q2c_unseen100", "q2c_seen100"], metavar=("A", "B"),
                    help="also report A minus B on the same bootstrap draws")
    ap.add_argument("--pairs", nargs="+", default=["tiny_q2_p4_fix:q2c_base_rerun", "q2c_unseen100:q2c_seen100"],
                    help="A:B pairs for the found-by-one-not-the-other counts")
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--quarter", type=int, default=2)
    args = ap.parse_args()
    pairs = [tuple(p.split(":")) for p in args.pairs]
    assert args.reference in args.names and set(args.contrast) <= set(args.names), \
        "--reference and --contrast must be among --names"
    assert all(len(p) == 2 and set(p) <= set(args.names) for p in pairs), "--pairs must be A:B with both in --names"

    cells = {}
    for n in args.names:
        path = C.PROCESSED / "predictions" / f"{n}_{args.year}Q{args.quarter}_cells.csv"
        if not path.exists():
            raise SystemExit(f"missing {path}; run script 08 for {n} first")
        cells[n] = pd.read_csv(path).set_index("station")
    ref = cells[args.reference]
    for n, c in cells.items():  # same cells, labels and roles in every file, so the models can be paired
        assert c.index.equals(ref.index), f"{n} has different cells from {args.reference}"
        assert c.label.equals(ref.label) and c.role.equals(ref.role) and c.block_id.equals(ref.block_id), \
            f"{n} has different labels, roles or blocks from {args.reference}"

    labeled = ref.label.isin([PRESENT, ABSENT])
    scored = labeled & np.logical_and.reduce(
        [c.pred.notna() & c.prob.notna() & c.kelp_frac.notna() for c in cells.values()])
    print(f"Cells scored in every model (call, prob, kelp_frac): {scored.sum():,} of {labeled.sum():,} labeled cells")

    # Resampling unit: the along-shore run of RUN_BLOCKS block columns within a stretch, as in scripts 02 and 13.
    bx = pd.to_numeric(ref.block_id.astype(str).str.split("_").str[0], errors="coerce")
    run = (bx - bx.groupby(ref.stretch).transform("min")) // C.RUN_BLOCKS
    units = (ref.stretch.astype(str) + "_" + run.astype("Int64").astype(str)).to_numpy()
    canopy = pd.cut(ref.area, CUTS_M2, right=False, labels=BIN_NAMES).to_numpy()

    rng = np.random.default_rng(SEED)
    r = args.names.index(args.reference)
    a, b = (args.names.index(n) for n in args.contrast)
    rows, canopy_rows = [], []
    for gname in GROUPS:
        m = ((ref.role == gname) & scored).to_numpy()
        y = (ref.label.to_numpy() == PRESENT)[m]
        if not y.any():
            print(f"{gname}: no kelp cells, skipped")
            continue
        u, u_idx = np.unique(units[m], return_inverse=True)
        draws = rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=N_BOOT)  # draw x run, shared by models
        base = {"group": gname, "runs": len(u), "cells": int(m.sum()), "kelp_cells": int(y.sum()),
                "chance_ap": y.mean()}
        for sname in SCORES:
            point = {k: np.empty(len(args.names)) for k in MEASURES}
            boot = {k: np.empty((N_BOOT, len(args.names))) for k in MEASURES}
            for i, n in enumerate(args.names):
                s = cells[n][sname].to_numpy(float)[m]
                for k, v in curve_measures(s, y, np.ones((1, len(s)))).items():
                    point[k][i] = v[0]
                for j in range(0, N_BOOT, CHUNK):
                    for k, v in curve_measures(s, y, draws[j:j + CHUNK][:, u_idx]).items():
                        boot[k][j:j + CHUNK, i] = v
            no_kelp = int(np.isnan(boot["ap"][:, r]).sum())
            if no_kelp:
                print(f"{gname}: {no_kelp} of {N_BOOT} draws had no kelp cells and are left out of the intervals")
            for i, n in list(enumerate(args.names)) + [(None, f"{args.contrast[0]} minus {args.contrast[1]}")]:
                row = base | {"score": sname, "model": n}
                if i is not None:
                    called = cells[n].pred.to_numpy()[m] == 1
                    row["f1_called"] = f1((y & called).sum(), (~y & called).sum(), (y & ~called).sum())
                for k in MEASURES:
                    if i is None:
                        row[f"{k}_diff"], d = point[k][a] - point[k][b], boot[k][:, a] - boot[k][:, b]
                    else:
                        row[k] = point[k][i]
                        row[f"{k}_diff"], d = point[k][i] - point[k][r], boot[k][:, i] - boot[k][:, r]
                    row[f"{k}_ci"] = f"[{np.nanpercentile(d, 2.5):+.3f}, {np.nanpercentile(d, 97.5):+.3f}]"
                rows.append(row)

        # Recall by canopy bin, and which kelp cells one model finds and the other misses.
        bins = canopy[m][y]
        found = {n: (cells[n].pred.to_numpy()[m] == 1)[y] for n in args.names}
        for name in BIN_NAMES:
            k = bins == name
            for n in args.names:
                canopy_rows.append({"group": gname, "bin": name, "what": "recall", "model": n,
                                    "kelp_cells": int(k.sum()), "found": int(found[n][k].sum()),
                                    "share": found[n][k].mean() if k.any() else np.nan})
            for p, q in pairs:
                for x, z in ((p, q), (q, p)):
                    canopy_rows.append({"group": gname, "bin": name, "what": f"found by {x}, missed by {z}",
                                        "model": f"{p} vs {q}", "kelp_cells": int(k.sum()),
                                        "found": int((found[x] & ~found[z] & k).sum())})

    if not rows:
        raise SystemExit("no group has scored kelp cells; nothing to compare")
    table = pd.DataFrame(rows)
    table.insert(1, "reference", args.reference)
    by_bin = pd.DataFrame(canopy_rows)
    out = C.OUTPUTS / f"q2c_threshold_free_{args.year}Q{args.quarter}.csv"
    out_bins = C.OUTPUTS / f"q2c_canopy_recall_{args.year}Q{args.quarter}.csv"
    table.to_csv(out, index=False)
    by_bin.to_csv(out_bins, index=False)

    fmt = lambda v: f"{v:.3f}"
    with pd.option_context("display.width", 300, "display.max_columns", 40):
        print(f"\nReference: {args.reference}; *_diff is model minus reference, or A minus B on the contrast row; "
              f"intervals 95% over {N_BOOT} paired resamples of along-shore runs, seed {SEED} (not retraining noise). "
              f"The {args.names[0]} row's diffs are the same-labels gap, the yardstick for retraining noise.")
        for (gname, sname), g in table.groupby(["group", "score"], sort=False):
            print(f"\n{gname}, score {sname} (kelp cells {g.kelp_cells.iat[0]}, runs {g.runs.iat[0]}, "
                  f"chance AP {g.chance_ap.iat[0]:.3f})")
            cols = ["model", "f1_called"] + [c for k in MEASURES for c in (k, f"{k}_diff", f"{k}_ci")]
            print(g[cols].to_string(index=False, float_format=fmt, na_rep=""))
        rec = by_bin[by_bin.what == "recall"]
        print("\nRecall by Kelpwatch canopy (kelp cells in brackets):")
        for gname, g in rec.groupby("group", sort=False):
            t = g.pivot(index="model", columns="bin", values="share").reindex(index=args.names, columns=BIN_NAMES)
            n = g.drop_duplicates("bin").set_index("bin").kelp_cells.reindex(BIN_NAMES)
            t.columns = [f"{c} ({n[c]})" for c in BIN_NAMES]
            print(f"{gname}\n{t.to_string(float_format=fmt)}")
        diff = by_bin[by_bin.what != "recall"].pivot_table(index=["group", "what"], columns="bin", values="found",
                                                           aggfunc="sum", sort=False).reindex(columns=BIN_NAMES)
        print("\nKelp cells found by one model and missed by the other, by canopy bin:")
        print(diff.to_string())
    print(f"\nWrote {out} and {out_bins}")
