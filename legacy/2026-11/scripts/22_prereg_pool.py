"""Preregistered Q2b test: the main measure, pooled over 2025 and 2026 and both test coasts (prereg_Q2b_2025_2026.md;
its SHA-256 is in README "Still to do").

Input:  what script 21 --year 2025 and --year 2026 read (script 08's cells of the five base local runs, script 20's
        cell index values) and wrote (outputs/index_confidence_<year>Q2.csv, used only as a check)
Output: outputs/prereg_q2b_2025_2026.csv   one row per coast-year and index, then one pooled row per index

Each coast-year uses exactly script 21's cells, cutoffs (2024 training coast), uncertainties and AUCs. Main measure:
the five base local runs' mean AUC minus NDVI's AUC, averaged over the four coast-years (2025 and 2026, middle and far).
A coast-year is left out of the average when NDVI, or any one of the five runs, makes fewer than 10 errors there (each
run is graded on its own errors). Interval: 95% over 1,000 resamples of along-shore runs. A coast's runs are drawn with
replacement, and the same draw is used in both of its years, since a run is the same stretch of shore in both; the two
coasts are drawn independently. A draw in which an AUC cannot be computed (no errors, or only errors) is dropped and
counted. Each coast-year row's interval uses the same draws (script 21's own files keep their own resamples).
Decision (prereg): model better if the interval's lower end is above 0; about the same if the whole interval lies
within -0.02 to +0.02; otherwise unclear. The first two can both hold (an interval inside 0 to +0.02), and then both
are reported. KD is computed the same way and reported with no decision.
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kelp import config as C

spec = importlib.util.spec_from_file_location("s21", ROOT / "scripts" / "21_index_confidence.py")
s21 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s21)
s20 = s21.s20

YEARS = (2025, 2026)
MIN_ERRORS, MARGIN, N_BOOT, SEED = 10, 0.02, 1000, 0


def aucs(s, i):
    """The runs' mean AUC and each index's AUC on the cells i of one coast-year."""
    return (np.mean([s21.auc(un[i], err[i]) for un, err in s["model"]]),
            {k: s21.auc(un[i], err[i]) for k, (un, err) in s["index"].items()})


if __name__ == "__main__":
    # A station's along-shore run must be the same in both years, or one draw would mix different stretches of shore.
    ref = {y: pd.read_csv(C.PROCESSED / "predictions" / f"{s20.BASE[0]}_{y}Q2_cells.csv").set_index("station")
           for y in YEARS}
    run_of = {y: pd.Series(s20.units(r), index=r.index) for y, r in ref.items()}
    both = run_of[YEARS[0]].index.intersection(run_of[YEARS[1]].index)
    assert (run_of[YEARS[0]][both] == run_of[YEARS[1]][both]).all(), "a station's along-shore run differs by year"

    sets = {y: s21.coast_sets(y) for y in YEARS}
    rows, draws = [], {}
    for c, coast in enumerate(s20.COASTS.values()):
        ids = np.unique(np.concatenate([sets[y][coast]["units"] for y in YEARS]))
        pick = np.random.default_rng([SEED, c]).integers(0, len(ids), size=(N_BOOT, len(ids)))
        for y in YEARS:
            s = sets[y][coast]
            where = [np.flatnonzero(s["units"] == r) for r in ids]
            boot = [aucs(s, np.concatenate([where[j] for j in p])) for p in pick]
            run_auc, index_auc = aucs(s, np.arange(len(s["units"])))
            run_errors = min(int(err.sum()) for _, err in s["model"])
            check = pd.read_csv(C.OUTPUTS / f"index_confidence_{y}Q2.csv")
            for k, (_, err) in s["index"].items():
                d = run_auc - index_auc[k]
                ref_d = check[(check.coast == coast) & (check.method == f"base local runs minus {k}")
                              & (check.measure == "auc")]["diff"].item()
                assert np.isclose(d, ref_d, equal_nan=True), f"{y} {coast} {k}: {d} here, {ref_d} from script 21"
                dd = draws[(coast, y, k)] = np.array([b[0] - b[1][k] for b in boot])
                fin = np.isfinite(dd)
                lo, hi = np.percentile(dd[fin], [2.5, 97.5]) if fin.any() else (np.nan, np.nan)
                rows.append({"coast": coast, "year": y, "index": k, "cells": len(err), "run_errors_min": run_errors,
                             "index_errors": int(err.sum()), "runs_mean_auc": run_auc, "index_auc": index_auc[k],
                             "diff": d, "ci_low": lo, "ci_high": hi, "draws_used": int(fin.sum()),
                             "in_average": run_errors >= MIN_ERRORS and int(err.sum()) >= MIN_ERRORS})
    for k in ("ndvi", "kd"):
        inc = [r for r in rows if r["index"] == k and r["in_average"]]
        row = {"coast": "pooled", "year": "2025 and 2026", "index": k, "coast_years": len(inc),
               "diff": np.mean([r["diff"] for r in inc]) if inc else np.nan}
        pooled = np.mean([draws[(r["coast"], r["year"], k)] for r in inc], axis=0) if inc else np.array([])
        fin = np.isfinite(pooled)
        if fin.any():
            lo, hi = np.percentile(pooled[fin], [2.5, 97.5])
            better, same = bool(lo > 0), bool(lo >= -MARGIN and hi <= MARGIN)
            verdict = ("model better, and about the same (both hold)" if better and same else
                       "model better" if better else "about the same" if same else "unclear")
            row.update({"ci_low": lo, "ci_high": hi,
                        "draws_used": int(fin.sum()), "above_0": better, "within_margin": same,
                        "decision": verdict if k == "ndvi" else f"secondary, no decision (the rules give: {verdict})"})
        else:
            row["decision"] = "no pooled value: no coast-year has 10 errors for every method, or no usable draw"
        rows.append(row)
        print(f"{'MAIN' if k == 'ndvi' else 'secondary'}, runs minus {k}: {row}")
    out = pd.DataFrame(rows)
    out.to_csv(C.OUTPUTS / "prereg_q2b_2025_2026.csv", index=False)
    pd.set_option("display.width", 240)
    print(out.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
