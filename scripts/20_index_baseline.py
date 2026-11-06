"""Q1: do the fine-tuned OlmoEarth runs beat a simple Kelp Difference (KD) or NDVI threshold on the same cells?

Input:  $DATASET/windows/<group>/*/layers/sentinel2_l2a*/<bands>/geotiff.tif   the Sentinel-2 L2A images the local runs
                                                                               read (3 monthly mosaics, April to June)
        data/processed/predictions/<name>_<year>Q2_cells.csv                   per-cell output of script 08 for the
                                                                               five base local runs and, in 2024, the
                                                                               first Studio run (cells, labels, calls)
Output: outputs/index_baseline_<year>Q2.csv    F1, precision and recall per coast and method, and the Q1 test
        data/processed/predictions/index_kd_<year>Q2_cells.csv, index_ndvi_<year>Q2_cells.csv   per-cell index values

--year defaults to 2024 and --group to predict_<year>. Other years are for the preregistered test
(prereg_Q2b_2025_2026.md): only the five base local runs are read (the first Studio run has no cells for those years),
and the training-coast cutoffs are the 2024 ones (job 1658231), not re-tuned.

The indices follow Mora-Soto et al. 2020 (Remote Sensing 12(4):694, section 2.2 and Table 2): pixels with
B11 >= 0.028 are masked as coast or land; KD = B6 - B4; NDVI = (B8 - B4) / (B8 + B4); kelp where KD >= 0.003216 or
NDVI >= -0.003411. The paper set these on Sentinel-2 L1C composites (2015 to 2019), not on L2A, so the published
thresholds are reported but are not the fair comparison. Each index gets three cutoffs:
  - paper: the published threshold per 10 m pixel; a cell is kelp when at least half of it is (as the runs' own call),
  - training coast: the cutoff on the cell mean index with the best F1 on the west coast's train cells, applied to the
    test coasts (the runs' cutoffs also come from the training coast),
  - best: the cutoff with the best F1 on the test coast itself, an upper limit.
Per 10 m pixel and monthly mosaic: seen = any band > 0, reflectance = DN / 10000 (rslearn harmonizes the
processing-baseline offset), masked = B11 >= 0.028. The pixel's index is the mean over its seen, unmasked months; it is
masked only when every seen month is masked (so one hazy month does not mask it). NDVI is left out where B4 and B8 are
both clamped to DN 1. A cell's index is the mean over its unmasked points; a cell at least half masked is not kelp. As in
script 08, a cell is scored only when at least half of it has imagery.

Hypothesis (Q1): OlmoEarth beats both indices on the middle and far coasts. The test is the base local runs' mean F1 at
their own call minus the index's F1 at the training-coast cutoff, with a 95% interval over resampled along-shore runs
(2 block columns, about 2 km, as script 19). Supported if the interval is above 0 for both indices on both coasts. The
training-coast cutoff is held fixed across resamples, so its own uncertainty is not in the interval.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT, f1_scores
from kelp.rasters import Grid, sample_cells

PAPER = {"kd": 0.003216, "ndvi": -0.003411}  # Mora-Soto et al. 2020, Table 2 (kelp at or above)
B11_MASK = 0.028  # Mora-Soto et al. 2020, section 2.2: B11 >= 0.028 is coast or land
MIN_COVERAGE = 0.5  # as script 08
BASE = [f"ts_base_{i}" for i in range(5)]
STUDIO_FIRST = "tiny_q2_p4_fix"
COASTS = {"test_unseen": "middle", "test_far": "far"}
N_BOOT, SEED = 1000, 0


def window_grids(dataset, group):
    """One Grid per window, bands: masked (1/0, NaN unseen), paper KD call, paper NDVI call, KD, NDVI (NaN masked)."""
    grids = []
    for w in sorted((Path(dataset) / "windows" / group).iterdir()):
        files = sorted(w.glob("layers/sentinel2_l2a*/*/geotiff.tif"))
        if not files:
            continue
        acc = None
        for f in files:
            names = f.parent.name.split("_")
            assert all(b in names for b in ("B04", "B06", "B08", "B11")), f"{f}: bands {names}"
            with rasterio.open(f) as ds:
                arr, tf, crs = ds.read().astype("float64"), ds.transform, ds.crs.to_string()
            assert arr.shape[0] == len(names), f"{f}: {arr.shape[0]} bands, folder names {len(names)}"
            raw = {b: arr[names.index(b)] for b in ("B04", "B06", "B08", "B11")}
            b4, b6, b8, b11 = (raw[b] / 10000.0 for b in ("B04", "B06", "B08", "B11"))
            seen = np.all([raw[b] > 0 for b in raw], axis=0)  # 0 is nodata: a month counts only if all four bands have data
            good = seen & (b11 < B11_MASK)
            ndvi_ok = good & ~((raw["B04"] == 1) & (raw["B08"] == 1))
            with np.errstate(invalid="ignore", divide="ignore"):
                ndvi = (b8 - b4) / (b8 + b4)
            step = {"seen": seen.astype(int), "good": good.astype(int), "kd": np.where(good, b6 - b4, 0.0),
                    "ndvi_n": ndvi_ok.astype(int),
                    "ndvi": np.where(ndvi_ok, ndvi, 0.0)}
            acc = step if acc is None else {k: acc[k] + step[k] for k in acc}
        n_seen, n_good, n_ndvi = acc["seen"].astype(int), acc["good"].astype(int), acc["ndvi_n"].astype(int)
        with np.errstate(invalid="ignore", divide="ignore"):
            kd = np.where(n_good > 0, acc["kd"] / n_good, np.nan)
            ndvi = np.where(n_ndvi > 0, acc["ndvi"] / n_ndvi, np.nan)
        masked = np.where(n_seen > 0, (n_good == 0).astype(float), np.nan)
        call_kd = np.where(n_seen > 0, (kd >= PAPER["kd"]).astype(float), np.nan)  # masked: kd NaN -> 0
        call_ndvi = np.where(n_seen > 0, (ndvi >= PAPER["ndvi"]).astype(float), np.nan)
        grids.append(Grid(np.stack([masked, call_kd, call_ndvi, kd, ndvi]).astype("float32"), tf, crs, (None,) * 5,
                          str(w)))
    print(f"{len(grids)} windows with Sentinel-2 in {group}")
    return grids


def units(c):
    """Each cell's along-shore run (RUN_BLOCKS block columns within a stretch, counted over all cells), as script 19."""
    bx = pd.to_numeric(c.block_id.astype(str).str.split("_").str[0], errors="coerce")
    return (c.stretch.astype(str) + "_"
            + ((bx - bx.groupby(c.stretch).transform("min")) // C.RUN_BLOCKS).astype("Int64").astype(str)).to_numpy()


def run_groups(u):
    _, inv = np.unique(u, return_inverse=True)
    return [np.flatnonzero(inv == j) for j in range(inv.max() + 1)]


def segment_ci(stat, groups):
    r = stats.bootstrap((np.arange(len(groups)),), lambda s: stat(np.concatenate([groups[j] for j in s.astype(int)])),
                        vectorized=False, n_resamples=N_BOOT, method="percentile", rng=np.random.default_rng(SEED))
    lo, hi = np.nanpercentile(r.bootstrap_distribution, [2.5, 97.5])
    return stat(np.arange(sum(map(len, groups)))), lo, hi


def best_cutoff(value, label):
    """Cutoff on value with the best F1 for the labeled cells (candidates: the kelp cells' own finite values)."""
    cand = np.unique(value[(label == PRESENT) & np.isfinite(value)])
    if cand.size == 0:
        return np.nan, np.nan
    f = [f1_scores(label, value >= t)["f1"] for t in cand]
    k = int(np.nanargmax(f))
    return cand[k], f[k]


def run_names(year):
    """The five base local runs, plus the first Studio run in 2024 (it has no cells for other years)."""
    return [*BASE, STUDIO_FIRST] if year == 2024 else list(BASE)


def load_runs(year):
    """Script 08's per-cell output for each run of the year, checked to share cells, labels and roles."""
    pred = C.PROCESSED / "predictions"
    runs = {n: pd.read_csv(pred / f"{n}_{year}Q2_cells.csv").set_index("station") for n in run_names(year)}
    ref = runs[BASE[0]]
    for n, c in runs.items():
        assert c.index.equals(ref.index) and c.label.equals(ref.label) and c.role.equals(ref.role), f"{n}: cells differ"
    return runs, ref


def cutoffs_2024():
    """The training-coast cutoffs of job 1658231, recomputed from its saved 2024 files (as script 21 does): per index,
    (cutoff, F1) with the best F1 on the west coast's 2024 train cells."""
    runs, ref = load_runs(2024)
    pred = C.PROCESSED / "predictions"
    idx = {k: pd.read_csv(pred / f"index_{k}_2024Q2_cells.csv").set_index("station") for k in ("kd", "ndvi")}
    for k, d in idx.items():
        assert d.index.equals(ref.index) and d.label.equals(ref.label), f"index {k}: cells differ"
    label = ref.label.to_numpy()
    ok = (np.isin(label, [PRESENT, ABSENT]) & (idx["kd"].coverage.to_numpy() >= MIN_COVERAGE)
          & np.logical_and.reduce([idx[k][k].notna().to_numpy() for k in idx])
          & np.logical_and.reduce([c.pred.notna().to_numpy() for c in runs.values()]))
    assert ok.sum() == 21775, f"2024 scored cells {ok.sum()}, job 1658231 had 21775"
    train = ok & (ref.role == "train").to_numpy()
    cut = {k: best_cutoff(idx[k][k].to_numpy()[train], label[train]) for k in idx}
    for k, logged in (("kd", 0.01157), ("ndvi", 0.11910)):  # job 1658231's log, rounded to 5 decimals
        assert abs(cut[k][0] - logged) <= 5e-6, f"{k}: 2024 cutoff {cut[k][0]}, job 1658231 logged {logged}"
    return cut


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--group", help="window group (default predict_<year>)")
    a = ap.parse_args()
    group = a.group or f"predict_{a.year}"
    pred = C.PROCESSED / "predictions"
    runs, ref = load_runs(a.year)

    grids = window_grids(a.dataset, group)
    assert grids, f"no Sentinel-2 windows in {group}"
    C.OUTPUTS.mkdir(exist_ok=True)
    cx, cy = ref.x.to_numpy(), ref.y.to_numpy()
    seen_f, cover = sample_cells([Grid(g.data[:3], g.transform, g.crs, (None,) * 3, g.path) for g in grids], cx, cy,
                                 C.UTM_CRS, lambda raw: (raw, np.isfinite(raw[0])))
    vals = {}
    for k, b in (("kd", 3), ("ndvi", 4)):
        f, _ = sample_cells([Grid(g.data[b:b + 1], g.transform, g.crs, (None,), g.path) for g in grids], cx, cy,
                            C.UTM_CRS, lambda raw: (raw, np.isfinite(raw[0])))
        # A cell at least half masked is not kelp; so is a seen cell with no usable value (e.g. B4 and B8 clamped).
        no_value = np.isnan(f[0]) & (cover > 0)
        vals[k] = np.where((seen_f[0] >= 0.5) | no_value, -np.inf, f[0])
        print(f"{k}: {int(((seen_f[0] < 0.5) & no_value).sum())} seen cells with no usable value, set to not kelp")
    idx = pd.DataFrame({"masked_share": seen_f[0], "kd_paper_frac": seen_f[1], "ndvi_paper_frac": seen_f[2],
                        "kd": vals["kd"], "ndvi": vals["ndvi"], "coverage": cover}, index=ref.index)
    for k in ("kd", "ndvi"):
        idx[[k, f"{k}_paper_frac", "masked_share", "coverage"]].join(ref[["role", "label"]]).to_csv(
            pred / f"index_{k}_{a.year}Q2_cells.csv")

    label = ref.label.to_numpy()
    ok = (np.isin(label, [PRESENT, ABSENT]) & (idx.coverage >= MIN_COVERAGE).to_numpy()
          & idx[["kd", "ndvi"]].notna().all(1).to_numpy()
          & np.logical_and.reduce([c.pred.notna().to_numpy() for c in runs.values()]))
    print(f"scored cells: {ok.sum()} of {len(ok)}; at least half masked: {(idx.masked_share[ok] >= 0.5).sum()}")
    train = ok & (ref.role == "train").to_numpy()
    if a.year == 2024:
        cut = {k: best_cutoff(idx[k].to_numpy()[train], label[train]) for k in ("kd", "ndvi")}
    else:  # preregistered test: the 2024 cutoffs, not re-tuned
        cut = cutoffs_2024()
    for k, (t, f) in cut.items():
        print(f"{k}: training-coast cutoff {t:.5f} (2024 west train cells F1 {f:.3f}); paper threshold {PAPER[k]}")

    u = units(ref)
    rows = []
    for role, coast in COASTS.items():
        m = ok & (ref.role == role).to_numpy()
        lab = label[m]
        calls = {f"{n}, own call": runs[n].pred.to_numpy()[m] for n in runs}
        for k in ("kd", "ndvi"):
            v = idx[k].to_numpy()[m]
            calls[f"{k}, paper"] = idx[f"{k}_paper_frac"].to_numpy()[m] >= 0.5
            calls[f"{k}, training coast"] = v >= cut[k][0]
            calls[f"{k}, best (upper limit)"] = v >= best_cutoff(v, lab)[0]
        for name, p in calls.items():
            rows.append({"coast": coast, "method": name, **f1_scores(lab, np.asarray(p).astype(int))})
        groups = run_groups(u[m])
        base = [runs[n].pred.to_numpy()[m].astype(int) for n in BASE]
        mean_f1 = lambda i: np.mean([f1_scores(lab[i], b[i])["f1"] for b in base])
        for k in ("kd", "ndvi"):
            q = calls[f"{k}, training coast"].astype(int)
            est, lo, hi = segment_ci(lambda i: mean_f1(i) - f1_scores(lab[i], q[i])["f1"], groups)
            rows.append({"coast": coast, "method": f"base local runs minus {k} (training coast)", "f1": est,
                         "ci_low": lo, "ci_high": hi, "supported": bool(lo > 0)})
            print(f"{coast}: base local runs minus {k} F1 {est:+.3f} (95% {lo:+.3f} to {hi:+.3f}), {len(groups)} runs")
    out = pd.DataFrame(rows)
    out.to_csv(C.OUTPUTS / f"index_baseline_{a.year}Q2.csv", index=False)
    pd.set_option("display.width", 200)
    print(out.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
