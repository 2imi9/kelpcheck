"""Tests of the random test sample's code (protocols/hand_labels/plan_random_test_sample.md), with stand-in data: no
network, no cells files, no chips."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import rasterio
from PIL import Image
from rasterio.transform import from_origin

from kelp.handlabels import random_test_sample as ts


def test_habitat_keeps_cells_kelpwatch_or_a_run_says_nothing_clear_about(tmp_path, monkeypatch):
    monkeypatch.setattr(ts.C, "PROCESSED", tmp_path)
    (tmp_path / "predictions").mkdir()
    pd.DataFrame({"station": [5, 3, 9, 1, 7, 2], "block_id": ["a"] * 6, "stretch": ["middle"] * 6,
                  "role": ["test_unseen", "test_far", "pool_unseen", "test_unseen", "test_far", "train"],
                  "x": np.arange(6.0), "y": np.arange(6.0), "label": [1, -1, 0, -2, 0, 1],  # -1 between, -2 no value
                  "pred": [1, np.nan, 0, np.nan, 0, 1]}).to_csv(tmp_path / "predictions/ts_base_0_2022Q2_cells.csv")
    f = ts.habitat(2022)
    assert list(f.station) == [5, 3, 1, 7] and list(f.coast) == ["middle", "far", "middle", "far"]
    assert "label" not in f and "pred" not in f


def test_shares_are_largest_remainders_with_ties_to_the_earlier_group():
    assert ts.shares([100, 100, 100], 10) == [4, 3, 3]
    assert ts.shares([10, 20, 70], 10) == [1, 2, 7]
    assert ts.shares([15, 25, 60], 10) == [2, 2, 6]  # 1.5, 2.5, 6: the one left goes to the first
    assert sum(ts.shares([4928, 5476, 4000, 5000, 4100, 5200])) == 500
    with pytest.raises(AssertionError):
        ts.shares([10, 0, 20], 5)
    with pytest.raises(AssertionError):
        ts.shares([2, 2], 5)


def test_draw_is_fixed_and_takes_each_group_in_order():
    groups = {g: np.arange(1000 * j, 1000 * j + 900 + j) for j, g in enumerate(ts.GROUPS)}
    d = ts.draw(groups)
    assert ts.GROUPS[0] == (2020, "middle") and ts.GROUPS[-1] == (2024, "far")
    assert sum(len(v) for v in d.values()) == 500
    assert all(len(set(v)) == len(v) and set(v) <= set(groups[g]) for g, v in d.items())
    rng = np.random.default_rng([2024, 2022, 2020, 71])
    for (g, rows), k in zip(groups.items(), ts.shares([len(r) for r in groups.values()])):
        assert list(d[g]) == list(rows[rng.choice(len(rows), k, replace=False)])
    with pytest.raises(AssertionError):  # another group order would change the draw
        ts.draw(dict(reversed(groups.items())))


def test_chip_list_repeats_ten_new_cells_and_marks_the_later_chip():
    new = list(range(200, 260))
    shown = ts.chip_list(2024, new)
    assert shown == ts.chip_list(2024, new) and len(shown) == 70
    again = [i for i, r in shown if r]
    assert len(set(again)) == 10 and sorted(i for i, r in shown if not r) == new
    for i in again:
        assert [r for j, r in shown if j == i] == [False, True]
    with pytest.raises(AssertionError):
        ts.chip_list(2024, new[:9])


def test_the_first_set_in_the_plans_order_stands(tmp_path):
    def key(folder, ids, stations):
        (tmp_path / folder / "key").mkdir(parents=True)
        pd.DataFrame({"id": ids, "station": stations}).to_csv(tmp_path / folder / "key/key.csv", index=False)

    key("y", ["Y001", "Y002"], [10, 11])
    key("l/2022", ["Q001", "Q002"], [11, 12])
    key("s/2022", ["M001"], [12])
    key("t/2022", ["E001", "E002"], [13, 10])
    a = SimpleNamespace(first="none", census="none", chips_2022=tmp_path / "y", chips_2020="none",
                        landsat=tmp_path / "l", size=tmp_path / "s", tuned=tmp_path / "t")
    assert ts.labeled_before(2022, a) == {10: ("Y", "Y001"), 11: ("Y", "Y002"), 12: ("Q", "Q002"), 13: ("E", "E001")}
    key("wrong/2022", ["T001"], [14])
    a.tuned = tmp_path / "wrong"
    with pytest.raises(AssertionError):  # a set that was never labeled
        ts.labeled_before(2022, a)


def test_sentinel2_needs_one_whole_period(tmp_path, monkeypatch):
    monkeypatch.setattr(ts, "WINDOWS", 1)
    x0, y0 = 300000.0, 3800000.0
    cx, cy = x0 + np.array([45.0, 135.0, 225.0, 900.0]), np.full(4, y0 - 45.0)
    for p, layer in enumerate(ts.PERIODS):
        a = np.ones((12, 30, 30), "uint16")
        a[:, :, 13] = 0 if p < 2 else 1  # inside cell 1: only the third period is whole there
        a[:, 4, 22] = 0  # inside cell 2 in every period
        a[:11, 4, 4] = 0  # cell 0: one band left, so the pixel has data
        d = tmp_path / "windows/predict_2020/w0/layers" / layer / "bands"
        d.mkdir(parents=True)
        with rasterio.open(d / "geotiff.tif", "w", driver="GTiff", width=30, height=30, count=12, dtype="uint16",
                           crs="EPSG:32611", transform=from_origin(x0, y0, 10, 10), nodata=0) as dst:
            dst.write(a)
    assert list(ts.s2_data(tmp_path, 2020, cx, cy)) == [True, True, False, False]  # the last is outside the window


def test_a_cell_outside_the_searched_box_is_seen():
    sx, sy = np.array([250000.0, 260000.0]), np.array([3810000.0, 3812000.0])
    assert ts.in_box(sx, sy, sx, sy)
    assert ts.in_box(sx + 1000, sy, sx, sy)
    assert not ts.in_box(sx + 3000, sy, sx, sy)


def test_write_set_keeps_the_first_chip_and_fetches_a_repeat_once(tmp_path):
    n = []

    class Imagery:
        lo, hi, info = np.zeros(4), np.full(4, 255.0), {}

        def fetch(self, x, y):
            n.append(x)
            px = np.full((4, 8, 8), int(x) % 200 + 1, np.uint8)
            return px, px.any(axis=0), ""

        def draw(self, px):
            return Image.fromarray(np.moveaxis(px[:3], 0, 2))

    f = pd.DataFrame({"station": [70, 71, 72], "block_id": ["b"] * 3, "coast": ["far"] * 3,
                      "x": [250001.0, 250002.0, 250003.0], "y": [3810000.0] * 3})
    first = ts.write_set(2020, f, [(2, False), (0, False), (2, True)], ["d"] * 3, Imagery(), tmp_path / "2020")
    assert first == {2: "G001", 0: "G002"} and len(n) == 2
    key = pd.read_csv(tmp_path / "2020/key/key.csv", keep_default_na=False)
    assert list(key.id) == ["G001", "G002", "G003"] and list(key.station) == [72, 70, 72]
    assert list(key.repeat_of) == ["", "", "G001"]
    blind = tmp_path / "2020/blind"
    a, b = blind / "G001.png", blind / "G003.png"  # a repeat: the same picture, but not the same file
    assert np.array_equal(np.asarray(Image.open(a)), np.asarray(Image.open(b))) and a.read_bytes() != b.read_bytes()
    assert (blind / "data/G001.js").read_text()[25:] != (blind / "data/G003.js").read_text()[25:]
    assert len({p.stat().st_mtime for p in blind.rglob("*") if p.is_file()}) == 1
