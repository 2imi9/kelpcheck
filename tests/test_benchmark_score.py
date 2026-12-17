"""Tests of the benchmark's scoring code (kelp/benchmark_score.py), with stand-in arrays and maps."""

import json

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

from kelp import benchmark as b
from kelp import benchmark_score as s


def test_index_values_average_the_usable_periods():
    a = np.full((3, 12, 1, 3), 100, np.uint16)
    at = {k: b.BANDS.index(k) for k in ("B04", "B06", "B08", "B11")}
    a[:, at["B06"]], a[:, at["B08"]] = 200, 300  # KD 0.01, NDVI 0.5
    a[0, at["B11"], 0, 0] = 280  # at the land limit: this period is masked
    a[0, at["B08"], 0, 0] = 9000
    a[1, at["B08"], 0, 0] = 100  # NDVI 0 in period 2, 0.5 in period 3
    a[:, at["B11"], 0, 1] = 5000  # masked in every period
    a[0, at["B04"], 0, 2] = 0  # no data in period 1
    kd, ndvi = s.index_values(a)
    assert kd[0].tolist() == pytest.approx([0.01, np.nan, 0.01], nan_ok=True)
    assert ndvi[0].tolist() == pytest.approx([0.25, np.nan, 0.5], nan_ok=True)


def test_best_cutoff_matches_trying_every_value():
    rng = np.random.default_rng(0)
    kelp = rng.random(400) < 0.3
    v = np.round(rng.normal(kelp * 1.0, 1.0), 1)  # many equal values
    v[:20] = np.nan
    cut, f1 = s.best_cutoff(v, kelp)
    tried = {t: 2 * (kelp & (v >= t)).sum() / (kelp.sum() + (v >= t).sum()) for t in np.unique(v[np.isfinite(v)])}
    assert f1 == pytest.approx(max(tried.values())) and tried[cut] == pytest.approx(f1)


def test_counts_and_miou():
    ref = np.array([[[1, 1, 0, 0, 255, 1]]], np.uint8)
    call = np.array([[[1, 0, 1, 0, 1, 255]]], np.uint8)
    c = s.counts(ref, call)
    assert c.tolist() == [[1, 1, 1, 1]] and s.miou(c[0]) == pytest.approx(1 / 3)
    assert np.isnan(s.miou([0, 0, 0, 5]))
    assert s.miou([0, 0, 5, 15]) == pytest.approx((0 + 15 / 20) / 2)  # all none


def test_kelp_scores_and_their_two_class_averages():
    k = s.kelp_scores([6, 2, 3, 9])
    assert (k["precision"], k["recall"], k["kelp_f1"]) == pytest.approx((6 / 8, 6 / 9, 12 / 17))
    assert k["mean_precision"] == pytest.approx((6 / 8 + 9 / 12) / 2)
    assert k["mean_recall"] == pytest.approx((6 / 9 + 9 / 11) / 2)
    assert k["mean_f1"] == pytest.approx((12 / 17 + 18 / 23) / 2)
    none = s.kelp_scores([0, 0, 5, 15])
    assert np.isnan(none["precision"]) and none["mean_precision"] == pytest.approx(0.375) and none["mean_recall"] == 0.5


def test_readings_and_kelpwatch_as_a_map():
    c = np.array([0, 1, 2, 3, 255], np.uint8)
    r = s.readings(c)
    assert r["unclear ignored"].tolist() == [0, 1, 255, 255, 255]
    assert r["unclear as kelp"].tolist() == [0, 1, 1, 1, 255]
    assert r["unclear as none"].tolist() == [0, 1, 0, 0, 255]
    assert s.as_map(c).tolist() == [0, 1, 0, 255, 255]  # under 20% is none, no value stays no value


def test_interval_pools_counts_over_blocks_and_seeds(monkeypatch):
    monkeypatch.setattr(s, "N_BOOT", 400)
    rng = np.random.default_rng(3)
    n = 60
    block, coast = [f"b{i // 3}" for i in range(n)], ["far" if i < 30 else "middle" for i in range(n)]
    kelp, none = rng.integers(5, 30, n), rng.integers(5, 30, n)
    good = np.stack([np.stack([kelp - 1, np.ones(n), np.ones(n), none - 1], 1)] * 2).astype(int)
    poor = np.stack([np.stack([kelp - 4, 4 * np.ones(n), 4 * np.ones(n), none - 4], 1)]).astype(int)
    d, low, high, blocks, again = s.interval(good, poor, block, coast)
    assert d == pytest.approx(s.miou(good[0].sum(0)) - s.miou(poor[0].sum(0))) and blocks == 20 and again == 0
    assert 0 < low < d < high
    e = s.interval(poor, good, block, coast)
    assert e[0] == pytest.approx(-d) and e[1] == pytest.approx(-high)
    assert s.interval(good, good[:1], block, coast)[:3] == pytest.approx((0, 0, 0))
    good[:, 0] = 0  # windows without a scored pixel do not add a block
    poor[:, 0] = 0
    good[:, 1:3] = 0
    poor[:, 1:3] = 0
    assert s.interval(good, poor, block, coast)[3] == 19
    with pytest.raises(AssertionError, match="same pixels"):
        s.interval(good, poor + 1, block, coast)


def test_verdict_needs_every_reading_on_one_side():
    r = lambda low, high: {"first": "A", "second": "B", "low": low, "high": high}
    assert s.verdict([r(0.1, 0.2), r(0.01, 0.2)]) == "A is better"
    assert s.verdict([r(-0.2, -0.1)]) == "B is better"
    assert s.verdict([r(0.1, 0.2), r(-0.01, 0.2)]) == "no clear difference"
    assert s.verdict([r(0.1, 0.2), r(-0.2, -0.1)]) == "no clear difference"


def test_a_full_run_on_stand_in_files(tmp_path, monkeypatch, capsys):
    """Two windows a split. The far map of seed 0 is the truth; the others call everything none."""
    monkeypatch.setattr(s, "N_BOOT", 200)
    monkeypatch.setattr(s, "WIN", 8)
    data, maps = tmp_path / "data", tmp_path / "maps"
    data.mkdir()
    rng = np.random.default_rng(0)
    rows = []
    truth = {}
    for split, years in (("train", (2020, 2021)), ("test_same_coast", (2020, 2022)), ("test_new_coasts", (2020, 2022))):
        kelp = rng.random((2, 8, 8)) < 0.4
        kelp[:, 0, :2] = [True, False]
        s2 = np.full((2, 3, 12, 8, 8), 100, np.uint16)
        s2[:, :, b.BANDS.index("B08")] = np.where(kelp, 400, 90)[:, None]
        s2[:, :, b.BANDS.index("B06")] = np.where(kelp, 300, 100)[:, None]
        np.save(data / f"{split}_s2.npy", s2)
        classes = kelp.astype(np.uint8)
        np.save(data / f"{split}_mask.npy", classes)
        np.save(data / f"{split}_classes.npy", classes)
        truth[split] = kelp
        for i, y in enumerate(years):
            rows.append({"split": split, "window": i, "block_id": f"{split}{i}", "year": y, "crs": "EPSG:32611",
                         "coast": ["middle", "far"][i] if split == "test_new_coasts" else "training",
                         "left": 1000.0 * len(rows), "top": 5000.0})
    w = pd.DataFrame(rows)
    w.to_csv(data / "windows.csv", index=False)
    naip = np.full((2, 8, 8), 255, np.uint8)
    naip[:, :3] = truth["test_new_coasts"][:, :3]
    naip[:, 2, 7] = 2
    naip[0, 2, 6] = 3
    np.save(data / "test_new_coasts_naip_classes.npy", naip)
    last = np.zeros((2, 8, 8), np.uint8)
    last[:, 7, 7] = 3
    last[:, 0, 0] = 1
    np.save(data / "test_new_coasts_last_year_classes.npy", last)
    for seed in s.SEEDS:
        for year in (2020, 2022):
            p = np.full((8, 700), 0.1, np.float32)
            for r in w[(w.year == year) & (w.split != "train")].itertuples():
                if seed == 0:
                    p[:, int(r.left // 10):int(r.left // 10) + 8] = truth[r.split][r.window] * 0.8 + 0.1
            if seed == 1 and year == 2020:
                p[7, int(w.left[4] // 10)] = np.nan  # one pixel of a new-coast window without a value
            d = maps / f"ts_base_{seed}_{year}Q2" / "p_kelp"
            d.mkdir(parents=True)
            with rasterio.open(d / "p_kelp_32611.tif", "w", driver="GTiff", width=700, height=8, count=1,
                               dtype="float32", crs="EPSG:32611", transform=from_origin(0, 5000, 10, 10)) as ds:
                ds.write(p, 1)
    s.main(["--data", str(data), "--maps", str(maps), "--out", str(tmp_path / "out")])
    t = pd.read_csv(tmp_path / "out" / "scores.csv", keep_default_na=False, na_values=[""])
    top = t[(t.test == "test_new_coasts") & (t.reference == "Kelpwatch") & (t.group == "all")].set_index("map")
    assert top.miou[s.NDVI] == 1 and top.miou[s.KD] == 1 and top.kelp_f1["All none"] == 0
    assert top.miou_highest_seed[s.OE] == 1 and top.miou_lowest_seed[s.OE] == pytest.approx(top.miou["All none"])
    assert top.pixels[s.NDVI] == 127 and top.pixels[s.LAST] == 125  # one without a map value, two without last year
    n = t[(t.reference == "NAIP") & (t.group == "all") & (t["map"] == s.NDVI)].set_index("reading")
    assert n.pixels.tolist() == [45, 48, 48]
    assert {"middle", "far", "2020", "2022"} <= set(t.group)
    assert len(t[(t["map"] == s.KW)]) and not len(t[(t["map"] == s.KW) & (t.reference == "Kelpwatch")])
    c = pd.read_csv(tmp_path / "out" / "comparisons.csv")
    assert len(c) == 4 * 4 and (c.blocks == 2).all()
    v = json.loads((tmp_path / "out" / "summary.json").read_text())
    assert len(v["verdicts"]) == 8 and v["test_new_coasts_dropped_no_olmoearth_value"]["kelpwatch_pixels"] == 1
