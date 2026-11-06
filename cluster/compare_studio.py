#!/usr/bin/env python
"""Which rule left Studio's prediction empty? Compare Studio's nodata with our full-coverage run, pixel by pixel.

For each UTM zone, on Studio's own 10 m grid, inside the sea polygon, where our run has a value and all 3 periods
saw the pixel (Studio dropped whole windows with fewer than 3 periods, a different cause, reported apart):
  output side: our max(P) on pixels Studio left empty vs pixels it filled. A rule in Studio's writer that drops
     very confident pixels predicts an AUC near 1 with Studio's own weights (run studio_tiny); a retrained model
     gives a weaker signal in the same direction.
  input side: pixels where some band of some period is exactly 1 in our Sentinel-2 (a dark pixel rslearn kept,
     which an unclamped harmonize step would have zeroed), and each pixel's darkest band value.
Studio's grid and ours both start on multiples of 1280 m, so pixels match without resampling.
Writes a JSON summary and prints it.
"""
import argparse
import json
import zipfile
from pathlib import Path

import numpy as np
import rasterio
import shapely
import shapely.geometry
import shapely.ops
from pyproj import Transformer
from rasterio.features import geometry_mask

from coverage import coverage, offsets, paste

HALF = {32610: shapely.box(-180, -90, -120.0, 90), 32611: shapely.box(-120.0, -90, 180, 90)}


def auc(score, y):
    """P(score of a positive > score of a negative), ties counted half (Mann-Whitney)."""
    order = np.argsort(score, kind="mergesort")
    _, first, counts = np.unique(score[order], return_index=True, return_counts=True)
    ranks = np.empty(score.size)
    ranks[order] = np.repeat(first + (counts + 1) / 2, counts)
    npos, nneg = int(y.sum()), int((~y).sum())
    return float((ranks[y].sum() - npos * (npos + 1) / 2) / (npos * nneg)) if npos and nneg else float("nan")


def share(x):
    return float(x.mean()) if x.size else float("nan")


ap = argparse.ArgumentParser()
ap.add_argument("--studio-zip", required=True)
ap.add_argument("--maps", required=True, help="folder with p_kelp/p_kelp_<EPSG>.tif from export_maps.py")
ap.add_argument("--dataset", required=True)
ap.add_argument("--group", required=True, help="e.g. predict_2024")
ap.add_argument("--aoi", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
aoi = shapely.geometry.shape(json.load(open(a.aoi))["features"][0]["geometry"])
names = zipfile.ZipFile(a.studio_zip).namelist()
summary = {}
for epsg in (32610, 32611):
    tif = [n for n in names if n.endswith(f"epsg{epsg}_0_native.tif")]
    ours = Path(a.maps) / "p_kelp" / f"p_kelp_{epsg}.tif"
    if not tif or not ours.exists():
        continue
    with rasterio.open(f"/vsizip/{Path(a.studio_zip).resolve()}/{tif[0]}") as ds:
        cls, tf = ds.read(1), ds.transform
    empty = cls == 255
    p = np.full(cls.shape, np.nan, np.float32)
    with rasterio.open(ours) as ds:
        r0, c0 = offsets(ds.transform, tf)
        paste(p, ds.read(1), r0, c0, lambda d, s: np.copyto(d, s))
    periods, darkest, dark = coverage(a.dataset, a.group, epsg, cls.shape, tf)
    region = shapely.ops.transform(Transformer.from_crs(4326, epsg, always_xy=True).transform,
                                   aoi.intersection(HALF[epsg]))
    inside = geometry_mask([region], out_shape=cls.shape, transform=tf, invert=True)
    base = inside & np.isfinite(p)
    m = base & (periods == 3)
    y, pmax = empty[m], np.maximum(p[m], 1 - p[m])
    ts = [0.9, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999, 0.9995, 0.9999]
    filled = m & ~empty
    out = {
        "pixels_compared": int(m.sum()), "studio_empty_share": share(y),
        "left_out": {f"seen_by_{k}_periods": {"pixels": int((base & (periods == k)).sum()),
                                              "studio_empty_share": share(empty[base & (periods == k)])}
                     for k in range(3)},
        "output_side": {
            "auc_maxP_predicts_empty": auc(pmax, y),
            "maxP_quantiles_empty": np.quantile(pmax[y], [0.05, 0.25, 0.5, 0.75]).round(5).tolist() if y.any() else [],
            "maxP_quantiles_filled": np.quantile(pmax[~y], [0.05, 0.25, 0.5, 0.75]).round(5).tolist() if (~y).any() else [],
            "agreement_of_rule_empty_if_maxP_ge_t": {f"{t:g}": share((pmax >= t) == y) for t in ts},
        },
        "input_side": {
            "share_dark_px": share(dark[m]),
            "P_empty_given_dark": share(y[dark[m]]),
            "P_empty_given_not_dark": share(y[~dark[m]]),
            "auc_darkness_predicts_empty": auc(-darkest[m].astype(np.float64), y),
        },
        "class_agreement_where_studio_filled": share((cls[filled] == 1) == (p[filled] >= 0.5)),
    }
    summary[str(epsg)] = out
    print(epsg, json.dumps(out, indent=1))
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(summary, indent=1))
print("wrote", a.out)
