"""Tests of the benchmark's packaging code (kelp/benchmark.py), with a small stand-in coast: no network, no real data."""

import json

import numpy as np
import pandas as pd
import pytest
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin

from kelp import benchmark as b

BLOCKS = {"181_3856": "train", "185_3856": "val", "190_3856": "test_seen", "240_3849": "test_unseen",
          "268_3847": "test_far"}  # the first three lie west of 120 W, in zone 10


def block_cells():
    """Nine cells in the middle of each block, stations numbered in order."""
    rows = []
    for block, role in BLOCKS.items():
        bx, by = map(int, block.split("_"))
        for i in range(9):
            rows.append({"block_id": block, "role": role, "x": (bx * 33 + 16 + i % 3) * 30.0 + 30,
                         "y": (by * 33 + 16 + i // 3) * 30.0 + 30})
    return pd.DataFrame(rows).assign(station=lambda t: np.arange(len(t)) + 100)


def codes(year):
    """Kelpwatch codes by cell: every class occurs in each block, and the pattern moves with the year."""
    return np.array([1, 0, -1, 0, 1, -2, 0, 0, 1])[(np.arange(45) + year) % 9]


def write_window(root, block, year, cells, label):
    bx, by = map(int, block.split("_"))
    x, y = 15 + (bx + 0.5) * 990, 15 + (by + 0.5) * 990
    lon, _ = Transformer.from_crs(32611, 4326, always_xy=True).transform(x, y)
    crs = "EPSG:32610" if lon < -120 else "EPSG:32611"
    if crs == "EPSG:32610":
        x, y = Transformer.from_crs(32611, 32610, always_xy=True).transform(x, y)
    t = from_origin((round(x / 10) - 64) * 10, (round(y / 10) + 64) * 10, 10, 10)
    w = root / f"{block}_{year}Q2"
    for p, layer in enumerate(b.PERIODS):
        d = w / "layers" / layer / "_".join(b.BANDS)
        d.mkdir(parents=True)
        a = np.full((12, 128, 128), 100 * (p + 1), np.uint16) + np.arange(12, dtype=np.uint16)[:, None, None]
        with rasterio.open(d / "geotiff.tif", "w", driver="GTiff", width=128, height=128, count=12, dtype="uint16",
                           crs=crs, transform=t) as ds:
            ds.write(a)
    # the stored label raster, painted pixel by pixel without the code under test
    px, py = np.meshgrid(t.c + (np.arange(128) + 0.5) * 10, t.f - (np.arange(128) + 0.5) * 10)
    if crs == "EPSG:32610":
        px, py = Transformer.from_crs(32610, 32611, always_xy=True).transform(px, py)
    stored = np.full((128, 128), 255, np.uint8)
    for cx, cy, v in zip(cells.x, cells.y, label):
        if v >= 0:
            stored[(px >= cx - 15) & (px < cx + 15) & (py >= cy - 15) & (py < cy + 15)] = v
    d = w / "layers" / "label" / "label"
    d.mkdir(parents=True)
    with rasterio.open(d / "geotiff.tif", "w", driver="GTiff", width=128, height=128, count=1, dtype="uint8", crs=crs,
                       transform=t) as ds:
        ds.write(stored, 1)
    (w / "metadata.json").write_text("{}")
    (w / "items.json").write_text(json.dumps([{"layer_name": "sentinel2_l2a", "serialized_item_groups": [
        [{"name": f"S2A_MSIL2A_{year}{m}T185432_R070"}] for m in ("0416", "0526", "0615")]}]))


@pytest.fixture
def coast(tmp_path, monkeypatch):
    """A stand-in project: cells files, windows, a draw of 12 cells with 3 repeats a year, and label files."""
    monkeypatch.setattr(b.C, "PROCESSED", tmp_path / "processed")
    monkeypatch.setattr(b, "CELLS", 12)
    monkeypatch.setattr(b, "REPEATS", 9)
    monkeypatch.setattr(b, "MIN_SAME", 8)
    (tmp_path / "processed" / "predictions").mkdir(parents=True)
    c = block_cells()
    lon, lat = Transformer.from_crs(32611, 4326, always_xy=True).transform(c.x.to_numpy(), c.y.to_numpy())
    c.assign(lon=lon, lat=lat).to_csv(tmp_path / "processed/habitat_cells.csv", index=False)
    for year in b.ALL_YEARS:
        label = codes(year)
        c.assign(label=label, pred=0.0).to_csv(
            tmp_path / f"processed/predictions/ts_base_0_{year}Q2_cells.csv", index=False)
        for block, role in BLOCKS.items():
            if role.startswith("test_") and role != "test_seen" and year not in b.TEST_YEARS:
                continue
            m = (c.block_id == block).to_numpy()
            write_window(tmp_path / ("new" if role in b.NEW_ROLES else "label_q2"), block, year, c[m], label[m])
    rows, labels = [], []
    for year, letter in ((2020, "G"), (2022, "B"), (2024, "A")):
        d = c[c.role.isin(["test_unseen", "test_far"])].iloc[[0, 4, 9, 13]]
        ids = [f"{letter}{i:03d}" for i in range(1, 5)]
        for r, i in zip(d.itertuples(), ids):
            rows.append({"year": year, "coast": b.COAST[r.role], "station": r.station, "block_id": r.block_id,
                         "x": r.x, "y": r.y, "set": letter, "id": i})
        names = ["kelp", "none", "little", "cant"]
        again = [f"{letter}{i:03d}" for i in range(5, 8)]
        key = tmp_path / "draw" / str(year) / "key"
        key.mkdir(parents=True)
        pd.DataFrame({"id": ids + again, "repeat_of": [""] * 4 + ids[:3]}).to_csv(key / "key.csv", index=False)
        f = tmp_path / "labels" / f"set_{letter}"
        f.mkdir(parents=True)
        # the third repeat reads Can't tell after Little kelp: still the same class, unclear
        pd.DataFrame({"id": ids + again, "label": names + ["kelp", "none", "cant"]}).to_csv(
            f / f"labels_{letter}.csv", index=False)
    pd.DataFrame(rows).to_csv(tmp_path / "draw" / "cells.csv", index=False)
    return tmp_path


def run(p, out="out"):
    b.main(["package", "--label-q2", str(p / "label_q2"), "--new", str(p / "new"), "--draw", str(p / "draw"),
            "--labels", str(p / "labels"), "--out", str(p / out)])
    return p / out


def test_package_writes_every_split_with_its_masks(coast):
    out = run(coast)
    w = pd.read_csv(out / "windows.csv")
    assert w.groupby("split").size().to_dict() == {"train": 9, "val": 9, "test_same_coast": 9, "test_new_coasts": 6}
    assert set(w.crs) == {"EPSG:32610", "EPSG:32611"}
    assert list(w[["dates_1", "dates_2", "dates_3"]].iloc[0]) == [20160416, 20160526, 20160615]
    for split, n in w.groupby("split").size().items():
        s2, mask = np.load(out / f"{split}_s2.npy"), np.load(out / f"{split}_mask.npy")
        assert s2.shape == (n, 3, 12, 128, 128) and s2.dtype == np.uint16 and mask.shape == (n, 128, 128)
        assert s2[0, :, 0, 0, 0].tolist() == [100, 200, 300] and s2[0, 0, :, 0, 0].tolist() == list(range(100, 112))
        assert set(np.unique(mask)) == {0, 1, 255}
        classes = np.load(out / f"{split}_classes.npy")
        assert set(np.unique(classes)) == {0, 1, 2, 3, 255} and ((classes <= 1) == (mask != 255)).all()


def test_naip_mask_holds_only_the_drawn_cells_with_a_clear_label(coast):
    out = run(coast)
    cell = pd.read_csv(out / "naip_cells.csv")
    classes = np.load(out / "test_new_coasts_naip_classes.npy")
    mask = np.load(out / "test_new_coasts_naip_mask.npy")
    assert len(cell) == 12 and (cell.pixels == 9).all() and (cell.periods_with_data == 3).all()
    assert cell.naip.value_counts().to_dict() == {0: 3, 1: 3, 2: 3, 3: 3}
    assert (classes != 255).sum() == 12 * 9 and (mask == 1).sum() == 27 and (mask == 0).sum() == 27
    w = pd.read_csv(out / "windows.csv").query("split == 'test_new_coasts'").reset_index(drop=True)
    for r in cell.itertuples():  # each cell's pixels are found from its place alone
        left, top = w.left[r.window], w.top[r.window]
        col, row = int((r.x - 10 - left) // 10), int((top - r.y - 10) // 10)
        assert w.year[r.window] == r.year and w.block_id[r.window] == r.block_id
        assert (classes[r.window, row:row + 3, col:col + 3] == r.naip).sum() >= 4
        assert r.kelpwatch == b.KELPWATCH[codes(r.year)[r.station - 100]]
        assert r.kelpwatch_last_year == b.KELPWATCH[codes(r.year - 1)[r.station - 100]]


def test_the_new_window_table_holds_only_the_blocks_without_a_window(coast):
    b.main(["windows", "--out", str(coast / "new.csv")])
    t = pd.read_csv(coast / "new.csv")
    assert set(t.task_name.str[:8]) == {"190_3856", "268_3847"}
    assert t[t.task_name.str.startswith("190")].task_name.nunique() == 9
    assert set(t[t.task_name.str.startswith("268")].task_name.str[-6:]) == {"2020Q2", "2022Q2", "2024Q2"}
    assert len(t) == 12 * 7 and set(t.kelp) == {"present", "absent"}  # 7 of each block's 9 cells are clear


def test_too_few_steady_repeats_stop_the_job(coast):
    f = coast / "labels" / "set_A" / "labels_A.csv"
    t = pd.read_csv(f)
    t.loc[t.id.isin(["A005", "A006"]), "label"] = ["none", "kelp"]
    t.to_csv(f, index=False)
    with pytest.raises(SystemExit, match="only 7 of 9"):
        run(coast)
    assert not (coast / "out").exists()


def test_a_drawn_cell_in_a_block_without_a_window_stops_the_job_first(coast):
    f = coast / "processed/predictions/ts_base_0_2022Q2_cells.csv"
    t = pd.read_csv(f)
    t.loc[t.block_id == "268_3847", "label"] = -2
    t.to_csv(f, index=False)
    with pytest.raises(SystemExit, match="268_3847"):
        run(coast)
    assert not (coast / "out").exists()


def test_a_stored_label_that_differs_stops_the_job(coast):
    f = coast / "new" / "268_3847_2022Q2" / "layers" / "label" / "label" / "geotiff.tif"
    with rasterio.open(f, "r+") as ds:
        a = ds.read(1)
        a[a == 1] = 0
        ds.write(a, 1)
    with pytest.raises(AssertionError, match="stored label raster differs"):
        run(coast)


def test_a_missing_window_and_periods_out_of_order_stop_the_job(coast):
    f = coast / "new" / "268_3847_2022Q2" / "items.json"
    d = json.loads(f.read_text())
    d[0]["serialized_item_groups"].reverse()
    f.write_text(json.dumps(d))
    with pytest.raises(AssertionError, match="oldest first"):
        run(coast)
    (coast / "new" / "268_3847_2022Q2" / "metadata.json").rename(coast / "moved.json")
    with pytest.raises(SystemExit, match="1 windows are missing"):
        run(coast, "out2")


def test_a_cell_without_sentinel2_is_counted_and_reported(coast, capsys):
    cell = pd.read_csv(run(coast) / "naip_cells.csv").query("year == 2024 and coast == 'far'").iloc[0]
    for layer in b.PERIODS:
        f = coast / "new" / f"{cell.block_id}_2024Q2" / "layers" / layer / "_".join(b.BANDS) / "geotiff.tif"
        with rasterio.open(f, "r+") as ds:
            a = ds.read()
            r, c = ds.index(cell.x, cell.y)
            a[:, r, c] = 0
            ds.write(a)
    out = run(coast, "out2")
    assert json.loads((out / "summary.json").read_text())["naip"]["cells_without_sentinel2"] == 1
    assert "WARNING" in capsys.readouterr().out


def test_band_statistics_match_numpy():
    a = np.random.default_rng(1).integers(0, 9000, (4, 3, 12, 5, 5)).astype(np.uint16)
    s = b.band_stats(a)
    assert s["B04"]["mean"] == pytest.approx(a[:, :, 2].mean(), abs=0.01)
    assert s["B04"]["std"] == pytest.approx(a[:, :, 2].std(), abs=0.01) and s["B09"]["max"] == a[:, :, 11].max()
