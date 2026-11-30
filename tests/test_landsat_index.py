"""Tests of amendment 3's index code (kelp/landsat_index.py, protocols/landsat/prereg_landsat_amendment3_index.md) on
stand-in rasters: no network, no real window."""

import json

import numpy as np
import pandas as pd
import pytest
import rasterio
from affine import Affine

E1, E2 = 0.2, 1 / 3  # NDVI of (0.02, 0.03) and (0.02, 0.04)


def dn(r):
    """Collection 2 Level-1 reflectance to DN."""
    return (r + 0.1) / 2.0e-5


def period(b5=0.03, shape=(12, 12)):
    return {"B4": np.full(shape, dn(0.02)), "B5": np.full(shape, dn(b5)), "B6": np.full(shape, dn(0.01))}


def test_landsat_pixel_rules():
    from kelp import landsat_index as li
    p1, p2 = period(0.03), period(0.04)
    p1["B5"][0, 0] = 0             # DN 0: unseen in period 1 within 30 m (3 pixels, centre to centre) of (0, 0)
    p1["B4"][11, 11] = 0           # and of (11, 11)
    p2["B6"][:, 2:6] = dn(0.05)    # band 6 at 0.05: masked in period 2 on columns 2 to 5
    p2["B4"][6, 1], p2["B5"][6, 1] = dn(-0.06), dn(0.0)  # band 4 plus band 5 not above 0: no NDVI there
    p2["B6"][11, 11] = 0           # DN 0 in band 6: unseen in period 2 near (11, 11) too
    masked, ndvi = li.landsat_pixels([p1, p2])
    assert ndvi[0, 0] == pytest.approx(E2) and masked[0, 0] == 0     # seen in period 2 only
    assert ndvi[3, 0] == pytest.approx(E2)                            # 30 m from (0, 0): unseen in period 1
    assert masked[2, 2] == 1 and np.isnan(ndvi[2, 2])                 # 28 m: unseen in 1, masked in 2: masked
    assert ndvi[3, 1] == pytest.approx((E1 + E2) / 2)                 # 32 m: seen in period 1, the mean of both
    assert ndvi[3, 3] == pytest.approx(E1) and masked[3, 3] == 0      # 42 m: seen in 1; masked in 2 only
    assert ndvi[6, 1] == pytest.approx(E1) and masked[6, 1] == 0      # period 2 seen, unmasked, no NDVI
    assert np.isnan(masked[9, 9]) and np.isnan(ndvi[9, 9])            # 28 m from (11, 11): unseen in both
    assert np.isnan(masked[8, 11]) and np.isnan(ndvi[8, 11])          # 30 m: unseen in both
    assert ndvi[8, 8] == pytest.approx((E1 + E2) / 2)                 # 42 m: seen in both


def five_m_grid(data, x0=179985.0, y0=3810015.0):
    """A stand-in raster with 5 m pixels: each of kelp.rasters' 6 x 6 points of a 30 m cell falls in its own pixel."""
    from kelp.rasters import Grid
    return Grid(np.asarray(data, "float32"), Affine(5, 0, x0, 0, -5, y0), "EPSG:32611", (None,) * len(data), "w")


def fill(arr, cell, values):
    """Set the 36 pixels of cell number `cell` (6 columns each) from a flat list, row by row."""
    block = np.asarray(values, float).reshape(6, 6)
    arr[:, 6 * cell:6 * cell + 6] = block


def test_landsat_cells_half_masked_or_unseen():
    from kelp import landsat_index as li
    m, v = np.zeros((6, 24)), np.zeros((6, 24))
    for cell, (unseen, mask, val) in enumerate([(0, 16, 0.1), (0, 18, 0.2), (12, 5, 0.3), (12, 6, 0.4)]):
        fill(m, cell, [np.nan] * unseen + [1] * mask + [0] * (36 - unseen - mask))
        fill(v, cell, [np.nan] * (unseen + mask) + [val] * (36 - unseen - mask))
    cx = 180000 + 30 * np.arange(4)
    val, bad = li.landsat_cells([five_m_grid([m, v])], cx, np.full(4, 3810000.0))
    assert np.allclose(bad, [16 / 36, 18 / 36, 17 / 36, 18 / 36])
    assert val[0] == pytest.approx(0.1) and val[2] == pytest.approx(0.3)
    assert np.isnan(val[1]) and np.isnan(val[3])  # at least half masked or unseen: no Landsat value
    none, bad0 = li.landsat_cells([], cx, np.full(4, 3810000.0))
    assert np.isnan(none).all() and (bad0 == 1).all()


def write_tif(path, bands, transform, dtype="uint16"):
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.rint(np.stack(bands)).astype(dtype)  # DN are whole numbers: round, do not truncate
    with rasterio.open(path, "w", driver="GTiff", width=arr.shape[2], height=arr.shape[1], count=arr.shape[0],
                       dtype=dtype, crs="EPSG:32611", transform=transform) as ds:
        ds.write(arr)


L8_FOLDER = "B8_B1_B2_B3_B4_B5_B6_B7_B9_B10_B11"


def landsat_window(w, b5s, transform, shape=(8, 8), done=None):
    """A stand-in window with one landsat period per value in b5s (band 5 reflectance), completed as `done` says."""
    names = L8_FOLDER.split("_")
    for g, b5 in enumerate(b5s):
        layer = w / "layers" / ("landsat" if g == 0 else f"landsat.{g}")
        p = period(b5, shape)
        write_tif(layer / L8_FOLDER / "geotiff.tif", [p[b] if b in p else np.full(shape, 7.0) for b in names], transform)
        if done is None or done[g]:
            (layer / "completed").touch()


def test_landsat_grid_reads_bands_by_name_and_skips_unfinished(tmp_path):
    from kelp import landsat_index as li
    tf = Affine(10, 0, 180000, 0, -10, 3810080)
    landsat_window(tmp_path / "w", [0.03, 0.04, 0.5], tf, done=[True, True, False])
    g = li.landsat_grid(tmp_path / "w")
    assert g.transform == tf and g.crs == "EPSG:32611"
    assert np.allclose(g.data[1], (E1 + E2) / 2) and (g.data[0] == 0).all()  # the unfinished third period is not read
    assert li.landsat_grid(tmp_path / "empty") is None


def s2_window(w, b11, transform):
    """A stand-in Sentinel-2 month (B04 0.02, B06 0.03, B08 0.05; B11 as given, DN 0 where NaN)."""
    unseen = np.isnan(b11)
    bands = [np.where(unseen, 0, x) for x in (200.0, 300.0, 500.0)] + [np.where(unseen, 0, np.nan_to_num(b11))]
    write_tif(w / "layers" / "sentinel2_l2a" / "B04_B06_B08_B11" / "geotiff.tif",
              [np.broadcast_to(b, b11.shape) for b in bands], transform)


def test_sentinel2_cells_follow_q1(tmp_path):
    from kelp import landsat_index as li
    from kelp.baseline import index as q1
    b11 = np.full((6, 24), 100.0)
    fill(b11, 1, [500.0] * 18 + [100.0] * 18)      # half masked: not kelp (-inf)
    fill(b11, 2, [np.nan] * 20 + [100.0] * 16)     # imagery on 16 of 36 points: Q1 still gives its value
    fill(b11, 3, [500.0] * 17 + [100.0] * 19)      # 17 of 36 masked: a value
    s2_window(tmp_path / "windows" / "predict_2024" / "w0", b11, Affine(5, 0, 179985.0, 0, -5, 3810015.0))
    vals, cover = li.s2_cells(q1.window_grids(tmp_path, "predict_2024"), 180000 + 30 * np.arange(4),
                              np.full(4, 3810000.0))
    assert np.allclose(cover, [1, 1, 16 / 36, 1])
    assert np.allclose(vals["kd"][[0, 2, 3]], 0.01) and np.allclose(vals["ndvi"][[0, 2, 3]], 3 / 7)
    assert np.isneginf(vals["kd"][1]) and np.isneginf(vals["ndvi"][1])
    none, cover0 = li.s2_cells(q1.window_grids(tmp_path, "predict_2024"), np.array([190000.0]), np.array([3810000.0]))
    assert np.isnan(none["kd"][0]) and cover0[0] == 0  # no imagery at all: NaN, as Q1


def test_training_cells_read_each_window_on_its_own(tmp_path):
    from pyproj import Transformer
    from kelp import landsat_index as li
    from kelp.metrics import ABSENT, PRESENT
    inv = Transformer.from_crs(32611, 4326, always_xy=True)
    rows = []
    for t, (x0, kind) in {"10_20_2016Q2": (180030.0, "present"), "11_20_2017Q2": (180060.0, "absent")}.items():
        lon, lat = inv.transform(x0, 3810030.0)
        rows.append({"latitude": lat, "longitude": lon, "task_name": t, "kelp": kind, "kelp_value": 1.0,
                     "oe_split": "train"})
        w = tmp_path / "windows" / "label_q2" / t
        w.mkdir(parents=True)
        (w / "metadata.json").write_text(json.dumps({"options": {"split": "train"}}))
        tf = Affine(10, 0, 179990, 0, -10, 3810080)
        s2_window(w, np.full((10, 10), 100.0), tf)
        landsat_window(w, [0.03] if t.endswith("2016Q2") else [0.04], tf, shape=(10, 10))
    rows.append({**rows[0], "task_name": "12_20_2018Q2", "oe_split": "val"})  # not a train window: left out
    pd.DataFrame(rows).to_csv(tmp_path / "labels.csv", index=False)
    tr = li.training_cells(tmp_path, tmp_path / "labels.csv", n_windows=2)
    assert list(tr.window) == ["10_20_2016Q2", "11_20_2017Q2"] and list(tr.label) == [PRESENT, ABSENT]
    assert np.allclose(tr.x, [180030, 180060]) and np.allclose(tr.y, 3810030)
    assert np.allclose(tr.kd, 0.01) and np.allclose(tr.l8_ndvi, [E1, E2])  # each window's own Landsat period
    with pytest.raises(AssertionError):
        li.training_cells(tmp_path, tmp_path / "labels.csv", n_windows=3)
    (tmp_path / "windows" / "label_q2" / "11_20_2017Q2" / "metadata.json").write_text(
        json.dumps({"options": {"split": "val"}}))
    with pytest.raises(AssertionError):
        li.training_cells(tmp_path, tmp_path / "labels.csv", n_windows=2)


def stand_in_training(n=400, seed=0):
    from kelp.metrics import ABSENT, PRESENT
    rng = np.random.default_rng(seed)
    kd, nd, l8 = rng.normal(0, 1, n), rng.normal(0, 1, n), rng.normal(0, 1, n)
    y = rng.random(n) < 1 / (1 + np.exp(-(1.5 * kd + 0.5 * nd + l8)))
    kd[:5], l8[5:12] = -np.inf, np.nan  # masked on Sentinel-2; no Landsat value
    return pd.DataFrame({"kd": kd, "ndvi": nd, "l8_ndvi": l8, "label": np.where(y, PRESENT, ABSENT)})


def test_fit_standardizes_and_matches_sklearn():
    from sklearn.linear_model import LogisticRegression
    from kelp import landsat_index as li
    from kelp.baseline import index as q1
    from kelp.metrics import PRESENT
    tr = stand_in_training()
    f = li.fit(tr, "idx_s2l8")
    assert f["cells"] == 388 and f["left_out"] == 12 and f["converged"]
    X = tr[["kd", "ndvi", "l8_ndvi"]].to_numpy()
    keep = np.isfinite(X).all(axis=1)
    mu, sd = X[keep].mean(0), X[keep].std(0)
    m = LogisticRegression(penalty=None, solver="lbfgs", max_iter=1000).fit((X[keep] - mu) / sd,
                                                                             tr.label[keep] == PRESENT)
    p = li.predict(f, X[keep])
    assert np.allclose(p, m.predict_proba((X[keep] - mu) / sd)[:, 1], atol=1e-10)
    assert f["cutoff"] == pytest.approx(q1.best_cutoff(p, tr.label.to_numpy()[keep])[0])
    assert li.fit(tr, "idx_l8")["cells"] == 393 and li.fit(tr, "idx_s2")["cells"] == 395


def test_p_rules():
    from kelp import landsat_index as li
    tr = stand_in_training()
    fits = {a: li.fit(tr, a) for a in li.FEATURES}
    vals = {"kd": np.array([0.5, -np.inf, np.nan, 0.5, 0.2]), "ndvi": np.array([0.1, -np.inf, np.nan, 0.1, 0.3]),
            "l8_ndvi": np.array([0.3, 0.3, 0.3, np.nan, np.nan])}
    P, rules = li.arm_p(vals, fits)
    assert P["idx_s2"][1] == 0 and P["idx_s2"][2] == 0 and P["idx_s2l8"][1] == 0 and P["idx_s2l8"][2] == 0
    assert P["idx_s2l8"][3] == P["idx_s2"][3] and P["idx_s2l8"][4] == P["idx_s2"][4]  # no Landsat: idx_s2's P
    assert P["idx_s2l8"][0] == pytest.approx(li.predict(fits["idx_s2l8"], [[0.5, 0.1, 0.3]])[0])
    assert P["idx_l8"][3] == 0 and P["idx_l8"][4] == 0 and P["idx_l8"][1] > 0  # idx_l8 ignores Sentinel-2
    assert list(rules["p0_s2_at_least_half_masked"]) == [False, True, False, False, False]
    assert list(rules["p0_s2_no_value"]) == [False, False, True, False, False]
    assert list(rules["idx_s2_p_no_landsat"]) == [False, False, False, True, True]
    assert li.rule_counts(rules, li.FEATURES, np.array([True, True, True, True, False])) == {
        "idx_s2": {"p0_s2_at_least_half_masked": 1, "p0_s2_no_value": 1},
        "idx_s2l8": {"p0_s2_at_least_half_masked": 1, "p0_s2_no_value": 1, "idx_s2_p_no_landsat": 1},
        "idx_l8": {"p0_no_landsat": 1}}
    only, _ = li.arm_p(vals, fits, arms=("idx_l8",))
    assert list(only) == ["idx_l8"]


def test_cells_across_zones_and_overlapping_windows():
    from pyproj import Transformer
    from kelp import landsat_index as li
    from kelp.rasters import Grid
    cx, cy = np.array([180030.0]), np.array([3810030.0])  # a cell on the zone 11 grid
    g11 = Grid(np.stack([np.zeros((10, 10)), np.full((10, 10), E1)]).astype("float32"),
               Affine(10, 0, 179980, 0, -10, 3810080), "EPSG:32611", (None, None), "w11")
    x10, y10 = Transformer.from_crs(32611, 32610, always_xy=True).transform(cx[0], cy[0])
    x0, y0 = 10 * np.floor(x10 / 10) - 50, 10 * np.floor(y10 / 10) + 50
    g10 = Grid(np.stack([np.zeros((10, 10)), np.full((10, 10), E2)]).astype("float32"),
               Affine(10, 0, x0, 0, -10, y0), "EPSG:32610", (None, None), "w10")
    assert li.landsat_cells([g10], cx, cy)[0][0] == pytest.approx(E2)  # a zone 10 window read for a zone 11 cell
    v, bad = li.landsat_cells([g11, g10], cx, cy)
    assert v[0] == pytest.approx((E1 + E2) / 2) and bad[0] == 0  # where windows overlap, a point takes their mean


def test_ap_and_interval_match_seeds_and_q1():
    from kelp import landsat_index as li
    from kelp import seeds
    from kelp.baseline import index as q1
    rng = np.random.default_rng(4)
    s, y = np.round(rng.random(300), 2), rng.random(300) < 0.3
    assert li.ap(s, y) == pytest.approx(seeds.measures(s, y, s >= 0.5, 0.5)["ap"], abs=1e-12)
    assert np.isnan(li.ap(s, np.zeros(300, bool)))
    groups = [np.arange(i, i + 20) for i in range(0, 300, 20)]
    stat = lambda i: li.ap(s[i], y[i]) - li.ap(1 - s[i], y[i])
    est, lo, hi, nan = li.segment_ci_counted(stat, groups)
    assert (est, lo, hi) == pytest.approx(q1.segment_ci(stat, groups)) and nan == 0
    y2 = y.copy()
    y2[20:] = False  # only the first run has kelp: resamples without it have no value
    stat2 = lambda i: li.ap(s[i], y2[i])
    assert 250 < li.segment_ci_counted(stat2, groups)[3] < 450


def test_decision_and_wording():
    from kelp import landsat_index as li
    assert li.decide4(0.01, 0.05, [0.5] * 5, 0.4) == "OlmoEarth ranks better"
    assert li.decide4(0.01, 0.05, [0.5] * 4 + [0.39], 0.4) == "no clear difference"
    assert li.decide4(-0.05, -0.01, [0.3] * 5, 0.4) == "the index ranks better"
    assert li.decide4(-0.05, 0.01, [0.3] * 5, 0.4) == "no clear difference"
    w = li.describe_q4("OlmoEarth ranks better", {2024: ([90] * 5, 80), 2022: ([70] * 5, 75)})
    assert w["described_as"].startswith("OlmoEarth ranks better: agreement with Kelpwatch only")
    assert w["notes"] == ["OlmoEarth ranks more like Kelpwatch while the index is closer to NAIP in 2022"]
    assert li.describe_q4("OlmoEarth ranks better", {2024: ([90] * 5, 80), 2022: ([75] * 5, 75)})[
        "described_as"] == "OlmoEarth gives the better map"
    alone = li.describe_q4("the index ranks better", {2024: ([70] * 5, 80)}, alone=2022)
    assert alone["described_as"] == "the index gives the better map" and "2024 census alone" in alone["notes"][0]
    w1 = li.describe_q1("agrees with Kelpwatch more", {2024: (3.0, 0.01), 2022: (-2.0, 0.6)})
    assert w1["described_as"] == "Landsat improves OlmoEarth's map" and w1["notes"] == []
    w1 = li.describe_q1("agrees with Kelpwatch more", {2024: (3.0, 0.01), 2022: (-2.0, 0.01)})
    assert w1["described_as"].endswith("reported as they are")
    assert w1["notes"] == ["closer to Kelpwatch at NAIP's expense in 2022"]
    w1 = li.describe_q1("agrees with Kelpwatch less", {2024: (-3.0, 0.01), 2022: (2.0, 0.01)})
    assert w1["notes"] == ["further from Kelpwatch but closer to NAIP in 2022"]
    assert li.describe_q1("no clear difference", {2024: (3.0, 0.01)})["described_as"].startswith("no clear difference")


def test_index_pairs_runs_on_stand_in_cells():
    from kelp import landsat
    rng = np.random.default_rng(2)
    n = 240
    ref = pd.DataFrame({"block_id": [f"{i // 6}_0" for i in range(n)], "stretch": "west",
                        "role": np.where(np.arange(n) < n // 2, "test_unseen", "test_far"),
                        "label": (rng.random(n) < 0.3).astype(int)}, index=pd.Index(np.arange(n), name="station"))
    cells = {r: pd.DataFrame({"prob": np.clip(ref.label + rng.normal(0, 0.4, n), 0, 1)}, index=ref.index)
             for runs in landsat.ARMS.values() for r in runs}
    P = {a: np.clip(ref.label + rng.normal(0, 0.6, n), 0, 1).to_numpy() for a in ("idx_s2", "idx_s2l8", "idx_l8")}
    out = landsat.index_pairs(cells, ref, np.ones(n, bool), P)
    for coast in ("middle", "far"):
        lines = out[coast]["pairs"]
        assert set(lines) == {"ls_s2 minus idx_s2", "ls_s2l8 minus idx_s2l8", "ls_l8 minus idx_l8",
                              "idx_s2l8 minus idx_s2", "ls_s2l8 gain minus idx_s2l8 gain"}
        q4 = lines["ls_s2l8 minus idx_s2l8"]
        assert len(q4["runs"]) == 5 and q4["ci"][0] <= q4["ci"][1]
        assert q4["diff"] == pytest.approx(np.mean(list(q4["run_ap"].values())) - q4["index_ap"])
