"""README "Still to do" item 7 (exploratory_naip_confidence_2024.md): on the 100 labeled disagreements of the
hand-label check, does each base local run's confidence point at the cells NAIP says it got wrong? Exploratory: no
number carries a decision.

Input:  <dir>/key/key.csv                                        script 23: which chip is which cell, each run's call
        <dir>/estimate/pairs_labeled.csv                         script 24: the labeled disagreements, a cross-check
        hand_labels/labels_<set>.csv                             the saved labels, read as script 24 reads them
        data/processed/predictions/ts_base_<i>_2024Q2_cells.csv  script 08: each base run's P(kelp) and call
Output: <dir>/confidence/confidence_cells.csv   one row per labeled disagreement: its label, and each run's P, call,
                                                uncertainty and error
        <dir>/confidence/confidence_auc.csv     one row per cell set and run, plus the mean of the five runs: cells,
                                                errors, right calls, AUC, 95% interval, resamples left out
        <dir>/confidence/results.json           all of it, with the descriptive counts and the input hashes

    python scripts/25_naip_confidence.py --dir <dir> --labels hand_labels/labels_<set>.csv

Kelp counts as 1 and No kelp as 0; Little kelp and Can't tell are left out. Per run: P = prob (the cell's mean
P(kelp), as Q2b ranks), the call = pred (kelp_frac >= 0.5), an error = a call that differs from NAIP, and the
uncertainty u = 1 - |2P - 1|. The AUC of u for the errors is script 21's, checked against oe-inferencex's
weighted_auroc with unit weights. Its 95% interval is a percentile bootstrap over the set's cells (1,000 resamples,
seed 0: script 20's segment_ci with one cell per group). An AUC is given only where a set has at least 10 errors and
10 right calls.
"""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT


def script(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


s20 = script("s20", "20_index_baseline.py")
s21 = script("s21", "21_index_confidence.py")
s24 = script("s24", "24_hand_label_estimate.py")

from oe_inferencex import weighted_auroc

NOTE = ROOT / "exploratory_naip_confidence_2024.md"
NAIP = {"kelp": 1.0, "none": 0.0}  # Little kelp and Can't tell are left out (NaN)
FLOOR = 10  # an AUC needs at least this many errors and right calls in the set
OK_DIR, KW_DIR = "OlmoEarth kelp, Kelpwatch none", "Kelpwatch kelp, OlmoEarth none"
SETS = ("all clear", OK_DIR, KW_DIR, "own kelp calls", "own no-kelp calls")
SHARED = SETS[:3]  # the same cells for every run, so the same resamples and a mean of the five
# From job 1731043 (estimate/results.json); the script stops if the data give anything else.
EXPECT_LABELS = {"kelp": 61, "none": 12, "little": 27, "cant": 0}
EXPECT_DIRECTION = {OK_DIR: (41, 11), KW_DIR: (20, 1)}  # clear cells: Kelp, No kelp
EXPECT_ERRORS = {"ts_base_0": 26, "ts_base_1": 27, "ts_base_2": 35, "ts_base_3": 24, "ts_base_4": 34}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def auc(u, e):
    """Script 21's AUC (NaN unless the cells hold errors and right calls), checked against inferenceX's."""
    a = s21.auc(u, e)
    b = weighted_auroc(u, e, np.ones(len(u)))
    assert np.isnan(a) == np.isnan(b) and (np.isnan(a) or abs(a - b) < 1e-12), f"AUC {a} differs from inferenceX {b}"
    return a


def boot(stat, n):
    """stat on all n cells and its 95% percentile interval over resamples of the cells, as script 20's segment_ci
    with one cell per group (1,000 resamples, seed 0); also how many resamples left stat undefined (left out)."""
    r = stats.bootstrap((np.arange(n),), lambda s: stat(s.astype(int)), vectorized=False, n_resamples=s20.N_BOOT,
                        method="percentile", rng=np.random.default_rng(s20.SEED))
    d = np.asarray(r.bootstrap_distribution, dtype=float)
    lo, hi = np.nanpercentile(d, [2.5, 97.5]) if np.isfinite(d).any() else (np.nan, np.nan)
    return float(stat(np.arange(n))), float(lo), float(hi), int(np.isnan(d).sum())


def num(v):  # NaN as None, so the JSON stays plain
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else v


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--labels", required=True)
    args = ap.parse_args()
    top, labels = Path(args.dir), Path(args.labels)
    out = top / "confidence"
    assert not out.exists(), f"{out} exists"

    # The labels, read as script 24 reads them, joined to the key's disagreements on id.
    lab = pd.read_csv(labels, dtype=str, keep_default_na=False)
    assert list(lab.columns) == s24.COLS, f"columns {list(lab.columns)}"
    assert lab.id.is_unique and lab.label.isin(list(s24.REF)).all(), "the labels are not one known label per chip"
    key = pd.read_csv(top / "key" / "key.csv")
    assert key.id.is_unique and sorted(key.id) == sorted(lab.id), "the labels do not cover the key's chips once each"
    k = key.merge(lab[["id", "label"]], on="id", how="left", validate="one_to_one")
    dis = k[k.stratum == "disagree"].set_index("pairs_row").sort_index()
    assert list(dis.index) == list(range(100)), "the key's disagreements are not pairs rows 0 to 99"
    assert dis.olmoearth.isin([0, 1]).all() and (dis.olmoearth != dis.kelpwatch).all(), "a disagreement is not one"
    pl = pd.read_csv(top / "estimate" / "pairs_labeled.csv", dtype=str, keep_default_na=False)
    assert len(pl) == len(dis) and list(pl.reference_class) == [s24.REF[q] for q in dis.label], \
        "the labels differ from pairs_labeled.csv"
    assert (pl.class_a.astype(int).to_numpy() == dis.olmoearth.to_numpy()).all() and \
        (pl.class_b.astype(int).to_numpy() == dis.kelpwatch.to_numpy()).all(), "the classes differ from pairs_labeled.csv"
    assert np.allclose(pl.x.astype(float).to_numpy(), dis.x.to_numpy(), rtol=0, atol=1.0) and \
        np.allclose(pl.y.astype(float).to_numpy(), dis.y.to_numpy(), rtol=0, atol=1.0), \
        "the positions differ from pairs_labeled.csv"

    # Each base run's P(kelp) and call on those cells, checked against the key.
    files = {r: C.PROCESSED / "predictions" / f"{r}_2024Q2_cells.csv" for r in s20.BASE}
    runs = {r: pd.read_csv(f).set_index("station") for r, f in files.items()}
    ref = runs[s20.BASE[0]]
    assert ref.index.is_unique, "a station appears twice"
    for r, c in runs.items():
        assert c.index.equals(ref.index) and all(c[q].equals(ref[q]) for q in ("x", "y", "role", "label")), \
            f"{r}: cells differ"
    st = dis.station.to_numpy()
    assert pd.Index(st).is_unique and pd.Index(st).isin(ref.index).all(), "a key station is missing or repeated"
    cell = ref.loc[st]
    assert np.allclose(cell.x.to_numpy(), dis.x.to_numpy(), rtol=0, atol=1e-6) and \
        np.allclose(cell.y.to_numpy(), dis.y.to_numpy(), rtol=0, atol=1e-6), "a key position differs from its cell"
    assert (cell.role.map(s20.COASTS).to_numpy() == dis.coast.to_numpy()).all(), "a key coast differs from its cell"
    kw = cell.label.to_numpy()
    assert np.isin(kw, [PRESENT, ABSENT]).all() and ((kw == PRESENT).astype(int) == dis.kelpwatch.to_numpy()).all(), \
        "a Kelpwatch class differs from the key"
    P = np.column_stack([runs[r].loc[st, "prob"].to_numpy(float) for r in s20.BASE])
    call = np.column_stack([runs[r].loc[st, "pred"].to_numpy(float) for r in s20.BASE])
    assert np.isfinite(P).all() and ((P >= 0) & (P <= 1)).all(), "a P(kelp) is missing or out of range"
    assert np.isin(call, [0.0, 1.0]).all(), "a run has no call on a labeled disagreement"
    assert (call.astype(int) == dis[s20.BASE].to_numpy()).all(), "a run's call differs from the key's"
    assert ((call.sum(axis=1) >= 3).astype(int) == dis.olmoearth.to_numpy()).all(), "3 of 5 differs from the key's map"

    # Labels, errors and the counts job 1731043 gave.
    got = {q: int((dis.label == q).sum()) for q in s24.REF}
    assert got == EXPECT_LABELS, f"label counts {got}"
    y = dis.label.map(NAIP).to_numpy(float)
    clear = np.isfinite(y)
    direction = np.where(dis.olmoearth.to_numpy() == 1, OK_DIR, KW_DIR)
    for d, want in EXPECT_DIRECTION.items():
        m = clear & (direction == d)
        assert (int((y[m] == 1).sum()), int((y[m] == 0).sum())) == want, f"{d}: clear labels"
    U = 1 - np.abs(2 * P - 1)
    E = call != y[:, None]  # read on clear cells only
    errors = {r: int(E[clear, j].sum()) for j, r in enumerate(s20.BASE)}
    assert errors == EXPECT_ERRORS, f"errors on the clear cells {errors}"

    def cells_of(s, j):
        if s == "all clear":
            return np.flatnonzero(clear)
        if s in (OK_DIR, KW_DIR):
            return np.flatnonzero(clear & (direction == s))
        return np.flatnonzero(clear & (call[:, j] == (1.0 if s == "own kelp calls" else 0.0)))

    # The interval is script 20's segment_ci with one cell per group: shown here once, on set 1 and the first run.
    i0 = cells_of("all clear", 0)
    u0, e0 = U[i0, 0], E[i0, 0]
    ours = boot(lambda i: auc(u0[i], e0[i]), len(i0))[:3]
    q2b = s20.segment_ci(lambda i: auc(u0[i], e0[i]), [np.array([g]) for g in range(len(i0))])
    assert np.allclose(ours, q2b, rtol=0, atol=1e-12, equal_nan=True), f"bootstrap {ours} differs from segment_ci {q2b}"

    rows = []
    for s in SETS:
        given = []
        for j, r in enumerate(s20.BASE):
            idx = cells_of(s, j)
            u, e = U[idx, j], E[idx, j]
            ne = int(e.sum())
            row = {"set": s, "run": r, "cells": len(idx), "errors": ne, "right": len(idx) - ne, "auc": None,
                   "ci_low": None, "ci_high": None, "resamples_left_out": None, "given": False}
            if ne >= FLOOR and len(idx) - ne >= FLOOR:
                a, lo, hi, left = boot(lambda i: auc(u[i], e[i]), len(idx))
                row.update(auc=a, ci_low=lo, ci_high=hi, resamples_left_out=left, given=True)
            rows.append(row)
            given.append(row["given"])
        if s in SHARED and all(given):
            idx = cells_of(s, 0)
            a, lo, hi, left = boot(lambda i: float(np.mean([auc(U[idx[i], j], E[idx[i], j]) for j in range(5)])),
                                   len(idx))
            rows.append({"set": s, "run": "mean of the five", "cells": len(idx), "errors": None, "right": None,
                         "auc": a, "ci_low": lo, "ci_high": hi, "resamples_left_out": left, "given": True})
    for s in SETS:
        print(f"{s}:")
        for row in (q for q in rows if q["set"] == s):
            n_e = "" if row["errors"] is None else f", {row['errors']} errors, {row['right']} right"
            res = (f"AUC {row['auc']:.3f} ({row['ci_low']:.3f} to {row['ci_high']:.3f}), "
                   f"{row['resamples_left_out']} resamples left out" if row["given"] else "below the floor, no AUC")
            print(f"  {row['run']}: {row['cells']} cells{n_e}; {res}")

    # Descriptive, on the clear cells: ties, calls on the other side of 0.5 from P, and mean uncertainty.
    little = (dis.label == "little").to_numpy()
    per_run = {}
    for j, r in enumerate(s20.BASE):
        u, e, p, c = U[clear, j], E[clear, j], P[clear, j], call[clear, j]
        _, inv, cnt = np.unique(u, return_inverse=True, return_counts=True)
        per_run[r] = {"tied_u": int((cnt[inv] > 1).sum()),
                      "call_and_p_opposite": int((((c == 1) & (p < 0.5)) | ((c == 0) & (p > 0.5))).sum()),
                      "mean_u_errors": float(u[e].mean()), "mean_u_right": float(u[~e].mean()),
                      "mean_u_little_kelp": float(U[little, j].mean())}
        v = per_run[r]
        print(f"{r} on the {int(clear.sum())} clear cells: {v['tied_u']} with tied u, {v['call_and_p_opposite']} with "
              f"call and P on opposite sides of 0.5; mean u {v['mean_u_errors']:.3f} on errors, {v['mean_u_right']:.3f} "
              f"on right calls, {v['mean_u_little_kelp']:.3f} on the {int(little.sum())} Little kelp cells")

    out.mkdir()  # only after every check, so a refused run leaves nothing that blocks the next one
    cells_out = pd.DataFrame({"pairs_row": dis.index.to_numpy(), "id": dis.id.to_numpy(), "station": st,
                              "coast": dis.coast.to_numpy(), "direction": direction, "label": dis.label.to_numpy(),
                              "naip": pd.array([None if np.isnan(v) else int(v) for v in y], dtype="Int64")})
    for j, r in enumerate(s20.BASE):
        cells_out[f"{r}_p"] = P[:, j]
        cells_out[f"{r}_call"] = call[:, j].astype(int)
        cells_out[f"{r}_u"] = U[:, j]
        cells_out[f"{r}_error"] = pd.array([int(E[i, j]) if clear[i] else None for i in range(len(y))], dtype="Int64")
    cells_out.to_csv(out / "confidence_cells.csv", index=False)
    auc_out = pd.DataFrame(rows)
    for q in ("errors", "right", "resamples_left_out"):  # whole numbers, blank where there are none
        auc_out[q] = auc_out[q].astype("Int64")
    auc_out.to_csv(out / "confidence_auc.csv", index=False)
    summary = {"note_sha256": sha256(NOTE),
               "inputs_sha256": {str(p): sha256(p) for p in (top / "key" / "key.csv",
                                                              top / "estimate" / "pairs_labeled.csv", labels,
                                                              *files.values())},
               "versions": {q: importlib.metadata.version(q) for q in ("olmoearth-inferencex", "numpy", "pandas",
                                                                       "scipy", "scikit-learn")},
               "label_counts": got, "clear_cells": int(clear.sum()), "floor": FLOOR, "n_resamples": s20.N_BOOT,
               "seed": s20.SEED, "auc": [{q: num(v) for q, v in row.items()} for row in rows], "per_run": per_run}
    (out / "results.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"wrote {out}")
