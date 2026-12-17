"""The benchmark's files: Sentinel-2 windows with Kelpwatch masks, and the NAIP hand-label mask of the random test
sample (protocols/hand_labels/plan_random_test_sample.md, "The test mask").

    python -m kelp benchmark windows --out <csv>
        The label table of the test blocks that have no window yet, in the columns cluster/make_windows.py reads.
    python -m kelp benchmark package --label-q2 <dir> --new <dir> --draw <dir> --labels <dir> --out <dir>
        Reads the finished windows and writes the files below. No network.

Input:  data/processed/habitat_cells.csv, data/processed/predictions/ts_base_0_<year>Q2_cells.csv
                        place, block, role and Kelpwatch label of every cell; the run's call is not read
        --label-q2      the rslearn window group of the train, val and middle-coast blocks
        --new           the rslearn window group made from the table of the first command
        --draw          the random test sample's folder (cells.csv, <year>/key/key.csv)
        --labels        hand_labels/, with the committed label files
Output: <split>_s2.npy          (windows, 3 periods, 12 bands, 128, 128) uint16, oldest period first; 0 is no data
        <split>_mask.npy        Kelpwatch: 1 kelp, 0 none, 255 ignored
        <split>_classes.npy     Kelpwatch: 0 none, 1 kelp, 2 canopy between 0 and 20%, 3 no value, 255 outside
        test_new_coasts_naip_mask.npy, test_new_coasts_naip_classes.npy      the same for the 500 hand-labeled cells:
                                2 is Little kelp, 3 is Can't tell, 255 is every pixel outside a drawn cell
        test_new_coasts_last_year_classes.npy       Kelpwatch a year earlier, the baseline map without a model
        windows.csv             one row per window, in file order
        naip_cells.csv          the 500 cells with both references
        summary.json            counts, checks, and the train split's band statistics

Splits: train and val (training coast, 2016 to 2024), test_same_coast (its six held-out blocks, 2016 to 2024) and
test_new_coasts (middle and far coasts, 2020, 2022, 2024). A window holds the labels of its own 990 m block only, as
in training, so every cell is in exactly one window a year.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer

from kelp import config as C

WIN, RES, CELL, EDGE, KEY = 128, 10, 30, 15, 10_000_000  # as cluster/make_windows.py
IGNORE, THIN, UNKNOWN = 255, 2, 3
ALL_YEARS, TEST_YEARS = tuple(range(2016, 2025)), (2020, 2022, 2024)
COAST = {"train": "training", "val": "training", "test_seen": "training", "test_unseen": "middle", "test_far": "far"}
SPLITS = {"train": (("train",), ALL_YEARS), "val": (("val",), ALL_YEARS), "test_same_coast": (("test_seen",), ALL_YEARS),
          "test_new_coasts": (("test_unseen", "test_far"), TEST_YEARS)}
NEW_ROLES = ("test_seen", "test_far")  # the blocks label_q2 has no window for
BANDS = ["B02", "B03", "B04", "B08", "B05", "B06", "B07", "B8A", "B11", "B12", "B01", "B09"]  # the stored order
PERIODS = ("sentinel2_l2a", "sentinel2_l2a.1", "sentinel2_l2a.2")
KELPWATCH = {0: 0, 1: 1, -1: THIN, -2: UNKNOWN}
HAND = {"none": 0, "kelp": 1, "little": THIN, "cant": UNKNOWN}
CELLS, REPEATS, MIN_SAME = 500, 30, 24  # the plan's


def cells(year):
    """Every habitat cell with its place, block, role and Kelpwatch class in April to June of the year."""
    c = pd.read_csv(C.PROCESSED / "predictions" / f"ts_base_0_{year}Q2_cells.csv",
                    usecols=["station", "block_id", "role", "x", "y", "label"])
    assert c.station.is_unique and c.label.isin(list(KELPWATCH)).all(), f"{year}: a cell is listed twice or has no code"
    return c.assign(kelpwatch=c.label.map(KELPWATCH).astype(np.uint8)).drop(columns="label")


def window_list(split, by_year):
    """[(block, role, year)] of a split: each block and year with at least one clear Kelpwatch cell, as in training."""
    roles, years = SPLITS[split]
    out = []
    for role in roles:
        for year in years:
            c = by_year[year]
            out += [(b, role, year) for b in sorted(c.block_id[(c.role == role) & (c.kelpwatch <= 1)].unique())]
    return out


def window_table(by_year):
    """make_windows.py's label table for the blocks in NEW_ROLES: one row per clear cell and year."""
    place = pd.read_csv(C.PROCESSED / "habitat_cells.csv", usecols=["station", "lon", "lat"])
    rows = []
    for split, (roles, years) in SPLITS.items():
        for role in roles:
            for year in years if role in NEW_ROLES else ():
                c = by_year[year]
                c = c[(c.role == role) & (c.kelpwatch <= 1)].merge(place, on="station", validate="1:1")
                rows.append(pd.DataFrame({
                    "latitude": c.lat, "longitude": c.lon, "task_name": c.block_id + f"_{year}Q2",
                    "observation_time": f"{year}-04-01T12:00:00Z", "observation_end_time": f"{year}-06-30T12:00:00Z",
                    "kelp": np.where(c.kelpwatch == 1, "present", "absent"), "oe_split": split}))
    return pd.concat(rows, ignore_index=True)


def hand_labels(folder):
    """{chip id: class} over every committed label file. An id in two files stops the job."""
    files = sorted(Path(folder).glob("labels_*.csv")) + sorted(Path(folder).glob("*/labels_*.csv"))
    t = pd.concat([pd.read_csv(f, usecols=["id", "label"]) for f in files], ignore_index=True)
    assert t.id.is_unique, "a chip id is in two label files"
    assert t.label.isin(list(HAND)).all(), "a label is not one of the four classes"
    return dict(zip(t.id, t.label.map(HAND)))


def check_repeats(draw, labels):
    """How many of the 30 chips shown twice kept their class (Kelp, No kelp or unclear). Stops below 24."""
    pairs = []
    for year in TEST_YEARS:
        k = pd.read_csv(Path(draw) / str(year) / "key" / "key.csv", usecols=["id", "repeat_of"])
        pairs += [(labels[i], labels[j]) for i, j in k[k.repeat_of.notna()].itertuples(index=False)]
    assert len(pairs) == REPEATS, f"{len(pairs)} repeats, not {REPEATS}"
    same = sum(min(a, THIN) == min(b, THIN) for a, b in pairs)
    if same < MIN_SAME:
        raise SystemExit(f"only {same} of {REPEATS} repeats kept their class; the plan releases no score")
    return same


def drawn_cells(draw, labels, by_year):
    """The 500 drawn cells with their hand label and Kelpwatch's class, each checked against the cells files."""
    d = pd.read_csv(Path(draw) / "cells.csv")
    assert len(d) == CELLS and not d.duplicated(["year", "station"]).any(), "the draw is not 500 cell-years"
    assert set(d.id) <= set(labels), "a drawn cell has no hand label"
    ref = pd.concat([by_year[y].assign(year=y) for y in TEST_YEARS], ignore_index=True)
    m = d.merge(ref, on=["year", "station"], how="left", suffixes=("", "_ref"), validate="1:1")
    assert ((m.x == m.x_ref) & (m.y == m.y_ref) & (m.block_id == m.block_id_ref) & (m.coast == m.role.map(COAST))).all(), \
        "a drawn cell's place, block or coast differs from the cells file"
    return d.assign(naip=d.id.map(labels).astype(np.uint8), kelpwatch=m.kelpwatch.astype(np.uint8).to_numpy())


class Cells:
    """Which of a block's cells holds each pixel centre of a window (the rule of cluster/make_windows.py)."""

    def __init__(self, transform, crs, x, y):
        cols = transform.c + (np.arange(WIN) + 0.5) * RES
        rows = transform.f - (np.arange(WIN) + 0.5) * RES
        px, py = np.meshgrid(cols, rows)
        if crs != C.UTM_CRS:
            px, py = Transformer.from_crs(crs, C.UTM_CRS, always_xy=True).transform(px, py)
        kx, ky = np.rint(np.asarray(x) / CELL).astype(np.int64), np.rint(np.asarray(y) / CELL).astype(np.int64)
        assert (kx * CELL == x).all() and (ky * CELL == y).all(), "a cell centre is off the 30 m grid"
        keys = kx * KEY + ky
        order = np.argsort(keys)
        assert (np.diff(keys[order]) > 0).all(), "a cell is listed twice"
        k = np.floor((px + EDGE) / CELL).astype(np.int64) * KEY + np.floor((py + EDGE) / CELL).astype(np.int64)
        i = np.clip(np.searchsorted(keys[order], k), 0, len(keys) - 1)
        self.index = np.where(keys[order][i] == k, order[i], -1)  # row of x and y, or -1
        self.n = np.bincount(self.index[self.index >= 0], minlength=len(keys))
        assert (self.n > 0).all() and (crs != C.UTM_CRS or (self.n == (CELL // RES) ** 2).all()), \
            "a cell is cut by the window's edge"

    def paint(self, values):
        return np.where(self.index >= 0, np.append(np.asarray(values, np.uint8), 0)[self.index], IGNORE).astype(np.uint8)


def to_mask(classes):
    """1 kelp, 0 none, and 255 for thin canopy, no value and everything outside."""
    return np.where(classes <= 1, classes, IGNORE).astype(np.uint8)


def read_window(path):
    """(Sentinel-2 as (3, 12, 128, 128), transform, crs, stored label raster, [dates per period])."""
    path, stack, where = Path(path), [], set()
    for layer in PERIODS:
        with rasterio.open(path / "layers" / layer / "_".join(BANDS) / "geotiff.tif") as ds:
            assert ds.dtypes[0] == "uint16" and abs(ds.transform.a) == RES, f"{path.name}: not 10 m uint16"
            stack.append(ds.read())
            where.add((ds.transform, ds.crs.to_string()))
    with rasterio.open(path / "layers" / "label" / "label" / "geotiff.tif") as ds:
        stored = ds.read(1)
        where.add((ds.transform, ds.crs.to_string()))
    assert len(where) == 1, f"{path.name}: its layers are on different grids"
    s2 = np.stack(stack)
    assert s2.shape == (len(PERIODS), len(BANDS), WIN, WIN), f"{path.name}: shape {s2.shape}"
    groups = {d["layer_name"]: d["serialized_item_groups"] for d in json.loads((path / "items.json").read_text())}
    dates = [sorted({item["name"][11:19] for item in g}) for g in groups[PERIODS[0]]]
    assert len(dates) == len(PERIODS) and [d[0] for d in dates] == sorted(d[0] for d in dates), \
        f"{path.name}: its periods are not oldest first"
    return s2, *where.pop(), stored, dates


def band_stats(s2):
    """Mean, standard deviation, lowest and highest value of each band over every period and pixel of a split."""
    n, total, square = 0, np.zeros(len(BANDS)), np.zeros(len(BANDS))
    low, high = np.full(len(BANDS), np.inf), np.zeros(len(BANDS))
    for a in s2:
        a = np.asarray(a, np.float64).transpose(1, 0, 2, 3).reshape(len(BANDS), -1)
        n, total, square = n + a.shape[1], total + a.sum(1), square + (a ** 2).sum(1)
        low, high = np.minimum(low, a.min(1)), np.maximum(high, a.max(1))
    mean = total / n
    std = np.sqrt(np.maximum(square / n - mean ** 2, 0))
    return {b: {"mean": round(float(mean[i]), 2), "std": round(float(std[i]), 2), "min": int(low[i]), "max": int(high[i])}
            for i, b in enumerate(BANDS)}


def package(a):
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    by_year = {y: cells(y) for y in sorted(set(ALL_YEARS) | {y - 1 for y in TEST_YEARS})}
    labels = hand_labels(a.labels)
    same = check_repeats(a.draw, labels)
    drawn = drawn_cells(a.draw, labels, by_year)
    todo = {s: window_list(s, by_year) for s in SPLITS}
    lost = set(zip(drawn.block_id, drawn.year)) - {(b, y) for b, _, y in todo["test_new_coasts"]}
    if lost:
        raise SystemExit(f"drawn cells lie in blocks with no clear Kelpwatch cell, so no window: {sorted(lost)}")
    folder = {(b, r, y): Path(a.new if r in NEW_ROLES else a.label_q2) / f"{b}_{y}Q2"
              for s in SPLITS for b, r, y in todo[s]}
    missing = [str(p) for p in folder.values() if not (p / "metadata.json").exists()]
    if missing:
        raise SystemExit(f"{len(missing)} windows are missing, the first {missing[0]}")
    out.mkdir(parents=True)
    rows, cell_rows, summary = [], [], {"windows": {}, "kelpwatch_pixels": {}}
    for split, wins in todo.items():
        new = split == "test_new_coasts"
        s2 = np.lib.format.open_memmap(out / f"{split}_s2.npy", mode="w+", dtype=np.uint16,
                                       shape=(len(wins), len(PERIODS), len(BANDS), WIN, WIN))
        names = ("classes", *(("naip_classes", "last_year_classes") if new else ()))
        maps = {k: np.full((len(wins), WIN, WIN), IGNORE, np.uint8) for k in names}
        for i, (block, role, year) in enumerate(wins):
            s2[i], transform, crs, stored, dates = read_window(folder[block, role, year])
            data = s2[i].any(axis=1)  # (period, row, col): a pixel has data unless all 12 bands are 0
            c = by_year[year]
            c = c[c.block_id == block].reset_index(drop=True)
            assert (c.role == role).all(), f"{block}: mixed roles"
            grid = Cells(transform, crs, c.x, c.y)
            maps["classes"][i] = grid.paint(c.kelpwatch)
            assert (to_mask(maps["classes"][i]) == stored).all(), f"{block} {year}: the stored label raster differs"
            hand = 0
            if new:
                before = by_year[year - 1].set_index("station").kelpwatch
                maps["last_year_classes"][i] = grid.paint(before.loc[c.station])
                d = drawn[(drawn.year == year) & (drawn.block_id == block)]
                hand, at = len(d), pd.Series(c.index, index=c.station)
                value = np.full(len(c), IGNORE, np.uint8)
                value[at.loc[d.station]] = d.naip
                maps["naip_classes"][i] = grid.paint(value)
                for r in d.itertuples(index=False):
                    pixels = grid.index == at[r.station]
                    cell_rows.append({"window": i, "year": year, "coast": r.coast, "station": r.station,
                                      "block_id": block, "x": r.x, "y": r.y, "chip": r.id, "naip": r.naip,
                                      "kelpwatch": r.kelpwatch, "kelpwatch_last_year": before[r.station],
                                      "pixels": int(pixels.sum()),
                                      "periods_with_data": int(data[:, pixels].all(axis=1).sum())})
            lon, lat = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(
                transform.c + WIN * RES / 2, transform.f - WIN * RES / 2)
            rows.append({"split": split, "window": i, "block_id": block, "coast": COAST[role], "year": year,
                         "lon": round(lon, 6), "lat": round(lat, 6), "crs": crs, "left": transform.c, "top": transform.f,
                         **{f"dates_{p + 1}": ";".join(t) for p, t in enumerate(dates)},
                         "empty_pixels": int((~data.any(axis=0)).sum()), "naip_cells": hand})
        s2.flush()
        for k, v in maps.items():
            np.save(out / f"{split}_{k}.npy", v)
        np.save(out / f"{split}_mask.npy", to_mask(maps["classes"]))
        if new:
            np.save(out / f"{split}_naip_mask.npy", to_mask(maps["naip_classes"]))
        summary["windows"][split] = len(wins)
        summary["kelpwatch_pixels"][split] = {n: int((maps["classes"] == v).sum())
                                              for n, v in (("none", 0), ("kelp", 1), ("thin", THIN), ("no_value", UNKNOWN))}
        if split == "train":
            summary["train_band_statistics"] = band_stats(s2)
        print(f"{split}: {len(wins)} windows")
    cell = pd.DataFrame(cell_rows)
    assert len(cell) == CELLS, f"{len(cell)} drawn cells were painted, not {CELLS}"
    assert int((maps["naip_classes"] != IGNORE).sum()) == cell.pixels.sum(), "the NAIP mask has other pixels"
    pd.DataFrame(rows).to_csv(out / "windows.csv", index=False)
    cell.to_csv(out / "naip_cells.csv", index=False)
    summary["naip"] = {
        "repeats_same_class": f"{same} of {REPEATS}", "windows_with_cells": int(cell.window.nunique()),
        "cells": {n: int((cell.naip == v).sum()) for n, v in HAND.items()},
        "pixels_per_cell": {int(k): int(v) for k, v in cell.pixels.value_counts().sort_index().items()},
        "cells_without_sentinel2": int((cell.periods_with_data == 0).sum())}
    summary |= {"bands": BANDS, "periods": "three 30-day periods from 1 April, oldest first"}
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print("NAIP:", json.dumps(summary["naip"]))
    if summary["naip"]["cells_without_sentinel2"]:
        print("WARNING: drawn cells without full Sentinel-2 data in any period; the plan's rule 3 was checked on other "
              "images, so settle this before any score")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp benchmark", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="step", required=True)
    sub.add_parser("windows").add_argument("--out", required=True)
    p = sub.add_parser("package")
    for o in ("--label-q2", "--new", "--draw", "--labels", "--out"):
        p.add_argument(o, required=True)
    a = ap.parse_args(argv)
    if a.step == "package":
        package(a)
        return 0
    if Path(a.out).exists():
        raise SystemExit(f"{a.out} exists; rename it to keep it")
    t = window_table({y: cells(y) for y in ALL_YEARS})
    t.to_csv(a.out, index=False)
    print(f"{t.task_name.nunique()} windows, {len(t)} clear cells")
    return 0


if __name__ == "__main__":
    main()
