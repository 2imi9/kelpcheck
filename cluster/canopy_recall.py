"""Recall and confidence by Kelpwatch canopy on the held-out 30 m cells, from the scorer's cells files (script 08).

Definitions as in scripts/08_score_predictions.py: held-out roles only, cells with at least half their area predicted,
"kelp present" when Kelpwatch canopy covers 20% of the cell or more, and a cell called kelp when at least half of it is
mapped as kelp. Bins are on Kelpwatch's canopy area (m^2 per 900 m^2 cell); -1, a quarter Kelpwatch has no value
for, is left out. share_called is the recall for the kelp bins, and the share called kelp for the no-kelp and sparse
(0 < canopy < 20%, not scored) bins. all_cells counts a bin's held-out cells with or without a prediction; covered is
the counterpart of 08's cells. Confidence is max(P, 1 - P) of the cell's mean P(kelp); auc_miss is how well low
confidence picks out the missed cells among a bin's kelp cells (0.5 is chance).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp.metrics import PRESENT

HELD_OUT = ["test_seen", "test_unseen", "test_far", "pool_seen", "pool_unseen"]  # as in scripts/08
MIN_COVERAGE = 0.5  # as in scripts/08
# 20, 40, 60 and 80% of a 900 m^2 cell. Bins are [lo, hi), as the 20% rule is; the README's 0.90 at 40 to 60% used
# (lo, hi] and is 0.89 this way.
CUTS_M2 = [180, 360, 540, 720]
KELP_BINS = ["20-40%", "40-60%", "60-80%", "80-100%", "60-100%", "all kelp (20-100%)"]


def bins(area):
    """Masks over Kelpwatch canopy area. The last two overlap the others: 60-100% matches the earlier README figure."""
    out = {"no kelp (0%)": area == 0, "sparse (0-20%)": (area > 0) & (area < CUTS_M2[0])}
    for lo, hi, name in zip(CUTS_M2, CUTS_M2[1:] + [np.inf], KELP_BINS):
        out[name] = (area >= lo) & (area < hi)
    out["60-100%"] = area >= CUTS_M2[2]
    out["all kelp (20-100%)"] = area >= CUTS_M2[0]
    return out


def auc(score, y):
    """P(score of a y cell > score of a non-y cell), ties counted half (Mann-Whitney, as in compare_studio.py)."""
    r = pd.Series(score).rank().to_numpy()
    n1, n0 = int(y.sum()), int((~y).sum())
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")


def summarize(g):
    """One bin: coverage, share called kelp, and the confidence of called vs missed kelp cells."""
    cov = g[g.coverage >= MIN_COVERAGE]
    called = cov.pred.to_numpy() == 1
    conf = np.maximum(cov.prob, 1 - cov.prob).to_numpy()
    r = {"all_cells": len(g), "covered": len(cov), "called_kelp": int(called.sum()),
         "share_called": called.mean() if len(cov) else np.nan,
         "mean_p_kelp": cov.prob.mean(), "mean_conf": np.nanmean(conf) if len(cov) else np.nan,
         "no_prob": int(np.isnan(conf).sum())}  # covered cells without a P(kelp); left out of the confidence columns
    kelp = cov.label.to_numpy() == PRESENT
    if kelp.any():
        r |= {"missed": int((kelp & ~called).sum()),  # missed_entirely: not one 10 m pixel of the cell mapped as kelp
              "missed_entirely": int((kelp & ~called & (cov.kelp_frac.to_numpy() == 0)).sum())}
        ok = np.isfinite(conf)
        hit, miss = kelp & called & ok, kelp & ~called & ok
        r |= {"conf_called": conf[hit].mean() if hit.any() else np.nan,
              "conf_missed": conf[miss].mean() if miss.any() else np.nan,
              "auc_miss": auc(-conf[kelp & ok], miss[kelp & ok])}
    return r


ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("cells", nargs="+", help="<tag>_cells.csv files written by scripts/08_score_predictions.py")
ap.add_argument("--out", required=True, help="CSV with one row per file, role and canopy bin")
a = ap.parse_args()

rows = []
for f in a.cells:
    c = pd.read_csv(f)
    c = c[c.role.isin(HELD_OUT) & (c.area >= 0)]
    bad = (c.area >= CUTS_M2[0]) != (c.label == PRESENT)
    if bad.any():  # the bins would not match the scorer's labels
        sys.exit(f"{f}: {int(bad.sum())} cells where the label and Kelpwatch's area disagree on the 20% rule")
    tag = Path(f).name.removesuffix("_cells.csv")
    for role, g in [("all_held_out", c), *c.groupby("role")]:
        for name, m in bins(g.area.to_numpy()).items():
            rows.append({"file": tag, "role": role, "canopy": name, **summarize(g[m])})
t = pd.DataFrame(rows)

pd.set_option("display.width", 220, "display.max_columns", 30)
for tag, g in t.groupby("file", sort=False):
    h = g[g.role == "all_held_out"].set_index("canopy").drop(columns=["file", "role"])
    print(f"\n== {tag}: held-out cells (share_called is the recall for the kelp bins)\n{h.round(3).to_string()}")
    roles = g[g.role != "all_held_out"]
    rec, n = (roles.pivot(index="role", columns="canopy", values=v) for v in ["share_called", "covered"])
    cols = [b for b in KELP_BINS if b in rec]
    both = rec[cols].round(2).astype(str) + " (" + n[cols].astype(int).astype(str) + ")"
    print(f"recall by role (covered kelp cells)\n{both.to_string()}")
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
t.to_csv(a.out, index=False)
print("\nwrote", a.out)
