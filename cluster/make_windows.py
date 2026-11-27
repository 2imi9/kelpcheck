#!/usr/bin/env python
"""Create the rslearn windows for our own kelp runs. Runs on AICR only (cluster/slurm/02_windows.sbatch).

label_q2: one 128 x 128 px (1280 m) window per Studio task (one 990 m block in one Q2), centred on the block, in
the UTM zone of the block centre (EPSG:32610 west of 120 W, else 32611). Its 'label' raster is 0 absent, 1 present,
255 elsewhere. A 10 m pixel takes the label of the 30 m Kelpwatch cell holding its centre (cell k spans
[30k - 15, 30k + 15) m in EPSG:32611), the rule of scripts/10_studio_to_prob.py. Splits come from oe_split, as in
Studio (train, val, test).
predict_YYYY: 128 px windows on a 1280 m grid per zone, every cell touching the sea polygon (the two zones overlap
about 3 km at 120 W, so there is no gap). Studio's grid has its origin on multiples of 1280 m too, so our pixels
line up with Studio's. No pixel filter anywhere: every pixel of every window is predicted.
"""
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import shapely
import shapely.geometry
import shapely.ops
from pyproj import Transformer
from rasterio.crs import CRS
from upath import UPath

from rslearn.dataset import Dataset, Window
from rslearn.utils.geometry import Projection
from rslearn.utils.raster_array import RasterArray, RasterMetadata
from rslearn.utils.raster_format import GeotiffRasterFormat

WIN, RES, CELL, NODATA = 128, 10, 30, 255
BLOCK_M, EDGE0 = 990, 15  # kelp/config.py block size; scripts/02_habitat_stretches.py grid edge
CLASS = {"absent": 0, "present": 1}
ZONE_LON, MARGIN, KEY = -120.0, 0.015, 10_000_000


def tr(a, b):
    return Transformer.from_crs(a, b, always_xy=True)


def proj(epsg):
    return Projection(CRS.from_epsg(epsg), RES, -RES)


def new_window(ds, group, name, epsg, bounds, t0, t1, options):
    w = Window(storage=ds.storage, group=group, name=name, projection=proj(epsg), bounds=bounds,
               time_range=(t0, t1), options=options, data_factory=ds.window_data_storage_factory)
    w.save()
    return w


def pixel_centres(bounds):
    cols = (np.arange(bounds[0], bounds[2]) + 0.5) * RES
    rows = -(np.arange(bounds[1], bounds[3]) + 0.5) * RES
    return np.meshgrid(cols, rows)  # x, y shaped (rows, cols); array[r, c] is pixel (b0 + c, b1 + r)


def lookup(x, y, keys, vals):
    k = np.floor((x + EDGE0) / CELL).astype(np.int64) * KEY + np.floor((y + EDGE0) / CELL).astype(np.int64)
    i = np.clip(np.searchsorted(keys, k), 0, keys.size - 1)
    return np.where(keys[i] == k, vals[i], NODATA).astype(np.uint8)


def training_windows(ds, args):
    with open(args.labels) as f:
        rows = list(csv.DictReader(f))
    x, y = tr(4326, 32611).transform(np.array([float(r["longitude"]) for r in rows]),
                                     np.array([float(r["latitude"]) for r in rows]))
    kx, ky = np.rint(x / CELL).astype(np.int64), np.rint(y / CELL).astype(np.int64)
    off = max(np.abs(x - kx * CELL).max(), np.abs(y - ky * CELL).max())
    assert off < 1.0, f"cell centres {off:.2f} m off the 30 m grid"
    tasks = defaultdict(list)
    for i, r in enumerate(rows):
        tasks[r["task_name"]].append(i)
    per_split = defaultdict(int)
    for name, idx in sorted(tasks.items()):
        r0 = rows[idx[0]]
        split = r0["oe_split"]
        assert {rows[i]["oe_split"] for i in idx} == {split}, f"{name}: mixed splits"
        if args.limit_train and per_split[split] >= args.limit_train:
            continue
        per_split[split] += 1
        bx, by = (int(v) for v in name.split("_")[:2])
        cx, cy = EDGE0 + (bx + 0.5) * BLOCK_M, EDGE0 + (by + 0.5) * BLOCK_M  # block centre, EPSG:32611
        lon, _ = tr(32611, 4326).transform(cx, cy)
        epsg = 32610 if lon < ZONE_LON else 32611
        if epsg != 32611:
            cx, cy = tr(32611, epsg).transform(cx, cy)
        col, row = int(round(cx / RES)), int(round(-cy / RES))
        bounds = (col - WIN // 2, row - WIN // 2, col + WIN // 2, row + WIN // 2)
        px, py = pixel_centres(bounds)
        if epsg != 32611:
            px, py = tr(epsg, 32611).transform(px, py)
        keys = kx[idx] * KEY + ky[idx]
        vals = np.array([CLASS[rows[i]["kelp"]] for i in idx], np.uint8)
        o = np.argsort(keys)
        keys, vals = keys[o], vals[o]
        assert np.all(np.diff(keys) > 0), f"{name}: duplicate cells"
        if args.ties == "assign":
            label = lookup(px, py, keys, vals)
        else:  # 255 where a pixel straddles two cells that disagree
            e = 1e-3
            ls = [lookup(px + dx, py + dy, keys, vals) for dx in (-e, e) for dy in (-e, e)]
            label = np.where(np.all([lab == ls[0] for lab in ls], axis=0), ls[0], NODATA).astype(np.uint8)
        if epsg == 32611 and args.ties == "assign":
            n = int((label != NODATA).sum())
            assert n == 9 * len(idx), f"{name}: {n} labelled px for {len(idx)} cells"
        t0 = datetime.fromisoformat(r0["observation_time"].replace("Z", "+00:00"))
        t1 = datetime.fromisoformat(r0["observation_end_time"].replace("Z", "+00:00"))
        w = new_window(ds, args.group, name, epsg, bounds, t0, t1, {"split": split, "zone": str(epsg)})
        with w.data.open_layer_writer("label") as writer:
            writer.write_raster(bands=["label"], raster_format=GeotiffRasterFormat(), projection=proj(epsg),
                                bounds=bounds, raster=RasterArray(chw_array=label[None],
                                                                  metadata=RasterMetadata(nodata_value=NODATA)))
        w.mark_layer_completed("label")
    print(f"{args.group} windows per split:", dict(per_split))


def prediction_windows(ds, args):
    with open(args.aoi) as f:
        aoi = shapely.geometry.shape(json.load(f)["features"][0]["geometry"])
    halves = {32610: shapely.box(-180, -90, ZONE_LON + MARGIN, 90),
              32611: shapely.box(ZONE_LON - MARGIN, -90, 180, 90)}
    grid, cells = WIN * RES, []
    for epsg, half in halves.items():
        part = aoi.intersection(half)
        if part.is_empty:
            continue
        part = shapely.ops.transform(tr(4326, epsg).transform, part)
        shapely.prepare(part)
        x0, y0, x1, y1 = part.bounds
        for i in range(int(x0 // grid), int(x1 // grid) + 1):
            for j in range(int(y0 // grid), int(y1 // grid) + 1):
                if part.intersects(shapely.box(i * grid, j * grid, (i + 1) * grid, (j + 1) * grid)):
                    cells.append((epsg, i, j))
    if args.limit_predict:
        cells = cells[: args.limit_predict]
    for year in args.years:
        t0 = datetime(year, 4, 1, 12, tzinfo=timezone.utc)
        t1 = datetime(year, 6, 30, 12, tzinfo=timezone.utc)
        for epsg, i, j in cells:
            b = (i * WIN, -(j + 1) * WIN, (i + 1) * WIN, -j * WIN)
            new_window(ds, f"predict_{year}", f"z{epsg % 100}_{i}_{j}", epsg, b, t0, t1, {"zone": str(epsg)})
    print(f"prediction windows per year: {len(cells)} ({sum(c[0] == 32610 for c in cells)} in EPSG:32610)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True)
    ap.add_argument("--labels", help="Studio label CSV for the training windows (required unless --no-train)")
    ap.add_argument("--no-train", action="store_true", help="only add prediction windows to an existing dataset")
    ap.add_argument("--group", default="label_q2", help="window group for the training windows")
    ap.add_argument("--aoi", help="sea polygon for the prediction windows; without it none are made")
    ap.add_argument("--years", type=int, nargs="+", default=list(range(2016, 2027)))
    ap.add_argument("--ties", choices=["assign", "ignore"], default="assign")
    ap.add_argument("--limit-train", type=int, default=0, help="smoke test: N tasks per split")
    ap.add_argument("--limit-predict", type=int, default=0, help="smoke test: N prediction cells")
    a = ap.parse_args()
    if not a.no_train and not a.labels:
        ap.error("--labels is required unless --no-train")
    d = Dataset(UPath(a.root))
    if not a.no_train:
        training_windows(d, a)
    if a.aoi:
        prediction_windows(d, a)
