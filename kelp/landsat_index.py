"""Landsat amendment 3 (protocols/landsat/prereg_landsat_amendment3_index.md): a simple index model given the same
Sentinel-2 and Landsat periods and fit on the same training windows and labels as the runs, the baseline for the
Landsat gain. kelp/landsat.py calls these; nothing here runs on its own.

Cell values (per 30 m cell, sampled at kelp.rasters' 6 x 6 points):
- Sentinel-2 KD and NDVI exactly as Q1 computes them (kelp/baseline/index.py): its window_grids, then its per-cell rule
  (-inf where the cell is at least half masked, or seen with no usable value; NaN where no point has imagery). The
  share of the cell with imagery is kept beside them; Q1 scored only cells at least half covered, and the plan's cells,
  which every run scores, have imagery.
- Landsat NDVI from bands 5 and 4 of the window's finished `landsat` periods. DN to Collection 2 Level-1 reflectance
  as 2.0e-5 DN - 0.1, with no sun-angle term. A 10 m pixel is seen in a period if no pixel within 30 m of it (centre to
  centre, 30 m included) has DN 0 in band 4, 5 or 6; the edge of the window counts as data. A seen pixel is masked
  where band 6 is 0.028 or more, and has an NDVI only where band 4 plus band 5
  is above 0. A pixel's NDVI is the mean over its periods with one; it is masked only if every period that sees it
  masks it (as Q1's months). A cell's value is the mean over its points with a value; a cell whose points are at least
  half masked or unseen has no Landsat value (NaN).

The arms, one fit each with no seeds: idx_s2 (KD, NDVI), idx_s2l8 (KD, NDVI, Landsat NDVI) and idx_l8 (Landsat NDVI).
Each is a logistic regression with no penalty on its features standardized by its training cells: the 30 m cells of
the 304 label_q2 train windows with their labels (studio_upload/kelp_labels_Q2.csv, the file the windows' labels were
made from, so the labels the runs train on), each window read on its own periods, every feature of the arm finite.
P is the model's probability; the call is P at or above the cutoff with the best F1 on the training cells (Q1's
best_cutoff). On scored cells: idx_s2 and idx_s2l8 give P = 0 where Sentinel-2 is at least half masked or has no value;
idx_s2l8 gives idx_s2's P where Sentinel-2 has values and Landsat has none; idx_l8 gives P = 0 where Landsat has none.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from scipy import ndimage, special, stats

from kelp import config as C
from kelp import seeds
from kelp.baseline import index as q1
from kelp.metrics import ABSENT, PRESENT
from kelp.rasters import Grid, sample_cells

AMENDMENT = "protocols/landsat/prereg_landsat_amendment3_index.md"
LANDSAT, LANDSAT_GROUPS = "landsat", 3
L8_BANDS = ("B4", "B5", "B6")
DN_SCALE, DN_OFFSET = 2.0e-5, -0.1  # Collection 2 Level-1 reflectance for every reflective band
NEAR_PX = 3  # 30 m in 10 m pixels
_dy, _dx = np.mgrid[-NEAR_PX:NEAR_PX + 1, -NEAR_PX:NEAR_PX + 1]
NEAR = _dx ** 2 + _dy ** 2 <= NEAR_PX ** 2  # the pixels whose centres lie within 30 m of a pixel's centre
B6_MASK = q1.B11_MASK  # 0.028, Q1's B11 cut, on band 6
HALF = 0.5
TOL = 1e-9  # a share of exactly half can come out of the point means one float below 0.5
TRAIN_LABELS = C.ROOT / "studio_upload" / "kelp_labels_Q2.csv"
TRAIN_LABELS_SHA256 = "79b5f9b142a8bf0dd2fcb1856d2e9ba6aa97454d0d2c3f253fd0217728234af9"  # the file make_windows read
TRAIN_WINDOWS = 304
CELL = 30.0
FEATURES = {"idx_s2": ("kd", "ndvi"), "idx_s2l8": ("kd", "ndvi", "l8_ndvi"), "idx_l8": ("l8_ndvi",)}
RUN_ARM = {"idx_s2": "s2", "idx_s2l8": "s2l8", "idx_l8": "l8"}  # the OlmoEarth arm each index arm is compared with
MAX_ITER = 1000


# ----------------------------------------------------------------------------- Landsat pixels and cells
def landsat_pixels(periods):
    """Per 10 m pixel over a window's Landsat periods (each a dict of DN arrays for B4, B5 and B6): masked (1 or 0,
    NaN where no period sees it) and NDVI (the mean over the periods with one, NaN where none has)."""
    acc = None
    for raw in periods:
        dn = {b: np.asarray(raw[b], float) for b in L8_BANDS}
        zero = np.logical_or.reduce([dn[b] <= 0 for b in L8_BANDS])
        near = ndimage.maximum_filter(zero.astype(np.uint8), footprint=NEAR, mode="constant", cval=0) > 0
        seen = ~near
        r4, r5, r6 = (DN_SCALE * dn[b] + DN_OFFSET for b in L8_BANDS)
        good = seen & (r6 < B6_MASK)
        has = good & (r4 + r5 > 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            ndvi = (r5 - r4) / (r5 + r4)
        step = {"seen": seen.astype(int), "good": good.astype(int), "n": has.astype(int),
                "ndvi": np.where(has, ndvi, 0.0)}
        acc = step if acc is None else {k: acc[k] + step[k] for k in acc}
    masked = np.where(acc["seen"] > 0, (acc["good"] == 0).astype(float), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = np.where(acc["n"] > 0, acc["ndvi"] / acc["n"], np.nan)
    return masked, ndvi


def landsat_grid(w):
    """One window's Landsat pixels as a kelp.rasters Grid (bands: masked, NDVI) from its finished landsat periods
    (layers/landsat, landsat.1 and landsat.2 with a completed marker), or None if none is finished."""
    periods, tf, crs = [], None, None
    for g in range(LANDSAT_GROUPS):
        layer = Path(w) / "layers" / (LANDSAT if g == 0 else f"{LANDSAT}.{g}")
        if not (layer / "completed").exists():
            continue
        files = sorted(layer.glob("*/geotiff.tif"))
        assert len(files) == 1, f"{layer}: {len(files)} band folders"
        names = files[0].parent.name.split("_")
        assert all(b in names for b in L8_BANDS), f"{files[0]}: bands {names}"
        with rasterio.open(files[0]) as ds:
            assert ds.count == len(names), f"{files[0]}: {ds.count} bands, folder names {len(names)}"
            arr = ds.read([names.index(b) + 1 for b in L8_BANDS]).astype("float64")
            t, c = ds.transform, ds.crs.to_string()
        if tf is None:
            tf, crs = t, c
        assert t == tf and c == crs, f"{layer}: its periods are on different grids"
        periods.append(dict(zip(L8_BANDS, arr)))
    if not periods:
        return None
    masked, ndvi = landsat_pixels(periods)
    return Grid(np.stack([masked, ndvi]).astype("float32"), tf, crs, (None, None), str(w))


def _band(grids, b):
    return [Grid(g.data[b:b + 1], g.transform, g.crs, (None,), g.path) for g in grids]


def _finite(raw):
    return raw, np.isfinite(raw[0])


def landsat_cells(grids, cx, cy):
    """Landsat NDVI per cell (NaN where the cell's points are at least half masked or unseen, or none has a value),
    and the share of its points that are masked or unseen."""
    n = len(cx)
    if not grids:
        return np.full(n, np.nan), np.ones(n)
    m, cover = sample_cells(_band(grids, 0), cx, cy, C.UTM_CRS, _finite)
    v, _ = sample_cells(_band(grids, 1), cx, cy, C.UTM_CRS, _finite)
    bad = (1 - cover) + cover * np.nan_to_num(m[0], nan=0.0)
    return np.where(bad >= HALF - TOL, np.nan, v[0]), bad


def s2_cells(grids, cx, cy):
    """Q1's KD and NDVI per cell, exactly as its main computes them (kelp/baseline/index.py): -inf where the cell is at
    least half masked or seen with no usable value, NaN where no point has imagery; and the share with imagery."""
    n = len(cx)
    if not grids:
        return {"kd": np.full(n, np.nan), "ndvi": np.full(n, np.nan)}, np.zeros(n)
    seen_f, cover = sample_cells(_band(grids, 0), cx, cy, C.UTM_CRS, _finite)
    vals = {}
    for k, b in (("kd", 3), ("ndvi", 4)):
        f, _ = sample_cells(_band(grids, b), cx, cy, C.UTM_CRS, _finite)
        no_value = np.isnan(f[0]) & (cover > 0)
        with np.errstate(invalid="ignore"):
            vals[k] = np.where((seen_f[0] >= 0.5) | no_value, -np.inf, f[0])
    return vals, cover


def cell_values(dataset, year, ref, s2=True):
    """The year's cell values on the cells of ref (station, x, y): Sentinel-2 KD and NDVI (if s2) and Landsat NDVI from
    the predict_<year> windows."""
    root = Path(dataset) / "windows" / f"predict_{year}"
    cx, cy = ref.x.to_numpy(float), ref.y.to_numpy(float)
    out = pd.DataFrame(index=ref.index)
    if s2:
        v, cover = s2_cells(q1.window_grids(dataset, f"predict_{year}"), cx, cy)
        out["kd"], out["ndvi"], out["s2_coverage"] = v["kd"], v["ndvi"], cover
    else:
        out["kd"] = out["ndvi"] = np.nan
        out["s2_coverage"] = 0.0
    grids = [g for w in sorted(root.iterdir()) if w.is_dir() for g in [landsat_grid(w)] if g is not None]
    out["l8_ndvi"], out["l8_bad_share"] = landsat_cells(grids, cx, cy)
    return out, len(grids)


# ----------------------------------------------------------------------------- training cells and fits
def training_cells(dataset, labels=TRAIN_LABELS, n_windows=TRAIN_WINDOWS):
    """The 30 m cells of the label_q2 train windows with their label and each window's own Sentinel-2 and Landsat
    values."""
    lab = pd.read_csv(labels)
    tr = lab[lab.oe_split == "train"].copy()
    x, y = Transformer.from_crs(4326, 32611, always_xy=True).transform(tr.longitude.to_numpy(float),
                                                                     tr.latitude.to_numpy(float))
    kx, ky = np.rint(x / CELL), np.rint(y / CELL)
    off = max(np.abs(x - kx * CELL).max(), np.abs(y - ky * CELL).max())
    assert off < 1.0, f"training cell centres {off:.2f} m off the 30 m grid"
    tr["x"], tr["y"] = kx * CELL, ky * CELL
    tr["label"] = tr.kelp.map({"present": PRESENT, "absent": ABSENT})
    assert tr.label.notna().all(), "a training label is neither present nor absent"
    tasks = sorted(tr.task_name.unique())
    assert len(tasks) == n_windows, f"{len(tasks)} train windows in {labels}, the amendment has {n_windows}"
    root = Path(dataset) / "windows" / "label_q2"
    for t in tasks:
        split = json.loads((root / t / "metadata.json").read_text()).get("options", {}).get("split")
        assert split == "train", f"label_q2 window {t}: split {split}, the label file says train"
    s2 = {Path(g.path).name: g for g in q1.window_grids(dataset, "label_q2")}
    parts = []
    for t, d in tr.groupby("task_name", sort=True):
        cx, cy = d.x.to_numpy(float), d.y.to_numpy(float)
        v, cover = s2_cells([s2[t]] if t in s2 else [], cx, cy)
        g = landsat_grid(root / t)
        l8, bad = landsat_cells([] if g is None else [g], cx, cy)
        parts.append(pd.DataFrame({"window": t, "x": cx, "y": cy, "label": d.label.to_numpy(int), "kd": v["kd"],
                                   "ndvi": v["ndvi"], "s2_coverage": cover, "l8_ndvi": l8, "l8_bad_share": bad}))
    return pd.concat(parts, ignore_index=True)


def fit(train, arm):
    """One arm's logistic regression (no penalty, lbfgs, up to 1,000 iterations) on its training cells with every
    feature finite, standardized by their mean and standard deviation; with Q1's best-F1 cutoff on those cells."""
    from sklearn.linear_model import LogisticRegression
    feats = list(FEATURES[arm])
    X = train[feats].to_numpy(float)
    keep = np.isfinite(X).all(axis=1)
    label = train.label.to_numpy(int)[keep]
    mu, sd = X[keep].mean(axis=0), X[keep].std(axis=0)
    assert (sd > 0).all(), f"{arm}: a feature is constant on its training cells"
    m = LogisticRegression(penalty=None, solver="lbfgs", max_iter=MAX_ITER).fit((X[keep] - mu) / sd, label == PRESENT)
    f = {"arm": arm, "features": feats, "mean": mu.tolist(), "sd": sd.tolist(), "coef": m.coef_[0].tolist(),
         "intercept": float(m.intercept_[0]), "n_iter": int(m.n_iter_[0]), "converged": bool(m.n_iter_[0] < MAX_ITER),
         "cells": int(keep.sum()), "kelp_cells": int((label == PRESENT).sum()), "left_out": int((~keep).sum())}
    p = predict(f, X[keep])
    cut, f1 = q1.best_cutoff(p, label)
    f.update({"cutoff": float(cut), "train_f1": float(f1)})
    return f


def predict(f, X):
    """A fit's P(kelp) for feature rows X (finite)."""
    z = f["intercept"] + ((np.asarray(X, float) - np.asarray(f["mean"])) / np.asarray(f["sd"])) @ np.asarray(f["coef"])
    return special.expit(z)


def arm_p(vals, fits, arms=tuple(FEATURES)):
    """Each arm's P(kelp) on cells with values kd and ndvi (Q1's: -inf masked, NaN none) and l8_ndvi (NaN none), by the
    amendment's rules; with the cells each rule sets."""
    kd, nd, l8 = (np.asarray(vals[k], float) for k in ("kd", "ndvi", "l8_ndvi"))
    s2, ls = np.isfinite(kd) & np.isfinite(nd), np.isfinite(l8)
    masked = ~s2 & (np.isneginf(kd) | np.isneginf(nd))
    P = {}
    if "idx_s2" in arms or "idx_s2l8" in arms:
        P["idx_s2"] = np.zeros(kd.size)
        P["idx_s2"][s2] = predict(fits["idx_s2"], np.column_stack([kd, nd])[s2])
        P["idx_s2l8"] = P["idx_s2"].copy()
        both = s2 & ls
        P["idx_s2l8"][both] = predict(fits["idx_s2l8"], np.column_stack([kd, nd, l8])[both])
    if "idx_l8" in arms:
        P["idx_l8"] = np.zeros(kd.size)
        P["idx_l8"][ls] = predict(fits["idx_l8"], l8[ls, None])
    P = {a: P[a] for a in arms}
    rules = {"p0_s2_at_least_half_masked": masked, "p0_s2_no_value": ~s2 & ~masked,
             "idx_s2_p_no_landsat": s2 & ~ls, "p0_no_landsat": ~ls}
    return P, rules


ARM_RULES = {"idx_s2": ("p0_s2_at_least_half_masked", "p0_s2_no_value"),
             "idx_s2l8": ("p0_s2_at_least_half_masked", "p0_s2_no_value", "idx_s2_p_no_landsat"),
             "idx_l8": ("p0_no_landsat",)}


def rule_counts(rules, arms, sel):
    """Per arm, the cells of sel that each of its P rules sets."""
    sel = np.asarray(sel, bool)
    return {arm: {k: int((rules[k] & sel).sum()) for k in ARM_RULES[arm]} for arm in arms}


def as_run(ref, p, cutoff):
    """An index arm as a run's cells table (prob, pred, label, role), for kelp/landsat.py's scores."""
    return pd.DataFrame({"prob": p, "pred": (np.asarray(p) >= cutoff).astype(float), "label": ref.label.to_numpy(),
                         "role": ref.role.to_numpy()}, index=ref.index)


# ----------------------------------------------------------------------------- AP, intervals, decision, wording
def ap(s, y):
    """kelp/seeds.py's AP of scores s for kelp cells y (NaN with no kelp cell)."""
    s, y = np.asarray(s, float), np.asarray(y, bool)
    if not y.any():
        return np.nan
    _, tp, n = seeds.curve(s, y)
    return float((np.diff(tp, prepend=0) / y.sum() * (tp / n)).sum())


def segment_ci_counted(stat, groups):
    """kelp/baseline/index.py's segment_ci (the same 1,000 resamples of along-shore runs, seed 0, percentile), with the
    count of resamples with no value."""
    r = stats.bootstrap((np.arange(len(groups)),), lambda s: stat(np.concatenate([groups[j] for j in s.astype(int)])),
                        vectorized=False, n_resamples=q1.N_BOOT, method="percentile",
                        rng=np.random.default_rng(q1.SEED))
    dist = np.asarray(r.bootstrap_distribution, float)
    lo, hi = np.nanpercentile(dist, [2.5, 97.5])
    return float(stat(np.arange(sum(map(len, groups))))), float(lo), float(hi), int(np.isnan(dist).sum())


def decide4(lo, hi, run_aps, idx_ap):
    """Question 4: OlmoEarth ranks better if the interval is above 0 and each run's AP is above the index's; the index
    ranks better if the interval is below 0 and each run's AP is below the index's; otherwise no clear difference."""
    if lo > 0 and all(a > idx_ap for a in run_aps):
        return "OlmoEarth ranks better"
    if hi < 0 and all(a < idx_ap for a in run_aps):
        return "the index ranks better"
    return "no clear difference"


def describe_q1(decision, pairs, alone=None):
    """Amendment 3's wording for question 1 from amendment 2's census lines: pairs {year: (diff, p)} of the ls_s2l8
    minus ls_s2 matches on each census used; alone names a census left out by amendment 2's gate."""
    higher = [y for y, (d, p) in pairs.items() if d > 0 and p < 0.05]
    lower = [y for y, (d, p) in pairs.items() if d < 0 and p < 0.05]
    text, notes = None, []
    if decision == "agrees with Kelpwatch more":
        text = "Landsat improves OlmoEarth's map" if higher and not lower else None
        notes = [f"closer to Kelpwatch at NAIP's expense in {y}" for y in lower]
    elif decision == "agrees with Kelpwatch less":
        text = "Landsat makes the map worse" if lower and not higher else None
        notes = [f"further from Kelpwatch but closer to NAIP in {y}" for y in higher]
    return _wording(decision, text, notes, pairs, alone)


def describe_q4(decision, census, alone=None):
    """Amendment 3's wording for question 4: census {year: (the five ls_s2l8 runs' matches, idx_s2l8's matches)} on
    each census used; alone names a census left out by amendment 2's gate."""
    above = [y for y, (r, i) in census.items() if all(m > i for m in r)]
    below = [y for y, (r, i) in census.items() if all(m < i for m in r)]
    text, notes = None, []
    if decision == "OlmoEarth ranks better":
        text = "OlmoEarth gives the better map" if above and not below else None
        notes = [f"OlmoEarth ranks more like Kelpwatch while the index is closer to NAIP in {y}" for y in below]
    elif decision == "the index ranks better":
        text = "the index gives the better map" if below and not above else None
        notes = [f"the index ranks more like Kelpwatch while OlmoEarth is closer to NAIP in {y}" for y in above]
    return _wording(decision, text, notes, census, alone)


def _wording(decision, text, notes, used, alone):
    if alone:
        notes = [*notes, f"the {alone} census leaves an arm out (amendment 2's gate), so the "
                         f"{' and '.join(map(str, used))} census alone is used"]
    return {"decision": decision, "described_as": text or f"{decision}: agreement with Kelpwatch only; the census "
                                                          "lines are reported as they are", "notes": notes,
            "censuses": [str(y) for y in used]}
