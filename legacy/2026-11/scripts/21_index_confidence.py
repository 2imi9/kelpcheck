"""Q2b control: does OlmoEarth's confidence find its own errors better than a simple index's distance from its cutoff
finds the index's own errors?

Input:  data/processed/predictions/<name>_<year>Q2_cells.csv           script 08, the five base local runs
        data/processed/predictions/index_{kd,ndvi}_<year>Q2_cells.csv  script 20, cell index values
Output: outputs/index_confidence_<year>Q2.csv

--year defaults to 2024. 2025 and 2026 are the preregistered test (prereg_Q2b_2025_2026.md): the five base local runs
only, and the 2024 training-coast cutoffs, not re-tuned (as script 20 --year).

Same scored cells, cutoffs and along-shore runs as script 20. Each method ranks the cells of a test coast from least to
most sure and is graded on its own errors (its call disagrees with Kelpwatch):
  - the runs: uncertainty 1 - |2 P(kelp) - 1| (as scripts 17 and 19), errors of the run's own call; mean of the 5 runs,
  - an index: uncertainty -|index - training-coast cutoff| (cells at the cutoff first), errors of its training-coast
    call; cells at least half masked (index -inf) are the surest.
Measures: the AUC of the uncertainty for the errors (0.5 = random; the main measure, since it does not depend on how
many errors a method makes), the share of the errors in the least sure 10% of cells (k = ceil(0.1 n); random order
gives about 10%), and that share divided by its ceiling min(1, k / errors), so a method with more errors than k is not
penalised. The test: the runs' mean minus the index's value, with a 95% interval over resampled along-shore runs
(same resamples for every measure). Exploratory: this control was added after the Q1 result, not fixed in advance.
The runs' uncertainty is centred on mean P(kelp) = 0.5 while their call is kelp_frac >= 0.5 (as script 19); an
index's uncertainty is centred exactly on its own cutoff, which slightly favours the index.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT

spec = importlib.util.spec_from_file_location("s20", ROOT / "scripts" / "20_index_baseline.py")
s20 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s20)


def caught(unsure, err):
    """Share of err in the first ceil(10%) of cells, most unsure first (stable order)."""
    k = int(np.ceil(0.1 * len(unsure)))
    return err[np.argsort(-unsure, kind="stable")[:k]].sum() / err.sum() if err.any() else np.nan


def caught_of_max(unsure, err):
    """caught divided by its ceiling min(1, k / errors)."""
    k = int(np.ceil(0.1 * len(unsure)))
    return caught(unsure, err) / min(1.0, k / err.sum()) if err.any() else np.nan


def auc(unsure, err):
    return roc_auc_score(err, unsure) if 0 < err.sum() < len(err) else np.nan


def coast_sets(year):
    """Per test coast, on the scored cells: each base run's and each index's (uncertainty, errors), the cells'
    along-shore runs, and how many cells are at least half masked."""
    pred = C.PROCESSED / "predictions"
    runs, ref = s20.load_runs(year)
    idx = {k: pd.read_csv(pred / f"index_{k}_{year}Q2_cells.csv").set_index("station") for k in ("kd", "ndvi")}
    for k, d in idx.items():
        assert d.index.equals(ref.index) and d.label.equals(ref.label), f"index {k}: cells differ"
    label = ref.label.to_numpy()
    cov = idx["kd"].coverage.to_numpy()
    # Exactly script 20's scored set; P(kelp) must exist wherever a call does.
    ok = (np.isin(label, [PRESENT, ABSENT]) & (cov >= s20.MIN_COVERAGE)
          & np.logical_and.reduce([idx[k][k].notna().to_numpy() for k in idx])
          & np.logical_and.reduce([c.pred.notna().to_numpy() for c in runs.values()]))
    assert not (ok & ~np.logical_and.reduce([runs[n].prob.notna().to_numpy() for n in s20.BASE])).any(), \
        "a base run has a call but no P(kelp) on a scored cell"
    print(f"{year} scored cells: {ok.sum()} of {len(ok)}")
    cut = {k: t for k, (t, _) in s20.cutoffs_2024().items()}  # in 2024, the same as tuning on this year's train cells
    print("training-coast cutoffs (2024): " + ", ".join(f"{k} {t:.5f}" for k, t in cut.items()))

    u = s20.units(ref)
    sets = {}
    for role, coast in s20.COASTS.items():
        m = ok & (ref.role == role).to_numpy()
        y = label[m] == PRESENT
        model = [(1 - np.abs(2 * runs[n].prob.to_numpy()[m] - 1), runs[n].pred.to_numpy()[m].astype(bool) != y)
                 for n in s20.BASE]
        index = {}
        for k in idx:
            v = idx[k][k].to_numpy()[m]
            un = -np.abs(v - cut[k])
            fin = np.isfinite(un)  # cells at least half masked (-inf): set below every finite value, still the surest
            if fin.any():
                un[~fin] = un[fin].min() - 1.0
            index[k] = (un, (v >= cut[k]) != y)
        sets[coast] = {"model": model, "index": index, "units": u[m],
                       "masked_cells": int((~np.isfinite(idx["kd"]["kd"].to_numpy()[m])).sum())}
    return sets


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2024)
    year = ap.parse_args().year
    rows = []
    for coast, s in coast_sets(year).items():
        model, index = s["model"], s["index"]
        for name, (un, err) in [*zip(s20.BASE, model), *index.items()]:
            rows.append({"coast": coast, "method": name, "cells": len(err), "errors": int(err.sum()),
                         "masked_cells": s["masked_cells"],
                         "share_in_least_sure_10pct": caught(un, err), "share_of_max": caught_of_max(un, err),
                         "auc": auc(un, err)})
        groups = s20.run_groups(s["units"])
        measures = {"auc": auc, "share_in_least_sure_10pct": caught, "share_of_max": caught_of_max}
        for k, (un_k, err_k) in index.items():
            for meas, fn in measures.items():
                f_model = lambda i: np.mean([fn(un[i], err[i]) for un, err in model])
                f_index = lambda i: fn(un_k[i], err_k[i])
                est, lo, hi = s20.segment_ci(lambda i: f_model(i) - f_index(i), groups)
                rows.append({"coast": coast, "method": f"base local runs minus {k}", "measure": meas, "diff": est,
                             "ci_low": lo, "ci_high": hi, "above_0": bool(lo > 0)})
                print(f"{year} {coast}, {meas}: base local runs minus {k} {est:+.3f} (95% {lo:+.3f} to {hi:+.3f}), "
                      f"{len(groups)} runs")
    out = pd.DataFrame(rows)
    C.OUTPUTS.mkdir(exist_ok=True)
    out.to_csv(C.OUTPUTS / f"index_confidence_{year}Q2.csv", index=False)
    pd.set_option("display.width", 220)
    print(out.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
