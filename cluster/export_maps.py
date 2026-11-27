#!/usr/bin/env python
"""oe-inferencex scores_<EPSG>.tif -> <out>/p_kelp/p_kelp_<EPSG>.tif (float32 P(kelp), NaN = none) and
<out>/studio_style/kelp_<EPSG>.tif (band 1 class 0/1, band 2 P(that class), float32, NaN), which
scripts/08_score_predictions.py and 10_studio_to_prob.py read with --prob-scale 1 --prob-offset 0.
<out>/periods/periods_<EPSG>.tif holds how many of the 3 periods saw each pixel (0 to 3).

The no-filter gate. Exits 1 if
  - a UTM zone that the sea polygon reaches has no scores file,
  - a sea-polygon pixel has no value, or lies beyond the grid,
  - a sea-polygon pixel was seen by no period (its value would come from zeros, not from imagery),
  - or p0 + p1 != 1.
Sea pixels seen by only 1 or 2 periods are counted and reported, not failed (Studio dropped whole windows instead).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
import shapely
import shapely.geometry
import shapely.ops
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.transform import array_bounds

from coverage import coverage

HALF = {32610: shapely.box(-180, -90, -120.0, 90), 32611: shapely.box(-120.0, -90, 180, 90)}
ap = argparse.ArgumentParser()
ap.add_argument("--ix", required=True)
ap.add_argument("--aoi", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--dataset", help="rslearn dataset, to check which pixels the imagery saw")
ap.add_argument("--group", help="window group of this year, e.g. predict_2024")
ap.add_argument("--layer", default="sentinel2_l2a", help="imagery layer whose periods count as seeing a pixel")
ap.add_argument("--no-gate", action="store_true")
a = ap.parse_args()
aoi = shapely.geometry.shape(json.load(open(a.aoi))["features"][0]["geometry"])
fail, report = False, {}
for epsg, half in HALF.items():
    part = aoi.intersection(half)
    f = Path(a.ix) / f"scores_{epsg}.tif"
    if not f.exists():
        if not part.is_empty:
            print(f"{epsg}: the sea polygon reaches this zone but {f} is missing")
            fail = True
        continue
    with rasterio.open(f) as src:
        p, crs, tf = src.read().astype("float32"), src.crs, src.transform
    assert p.shape[0] == 2, f"{f}: {p.shape[0]} bands"
    ok = np.isfinite(p).all(0)
    pk = np.where(ok, p[1], np.nan).astype("float32")
    cls = np.where(ok, (p[1] > p[0]).astype("float32"), np.nan).astype("float32")  # tie -> absent (argmax)
    conf = np.where(ok, np.maximum(p[0], p[1]), np.nan).astype("float32")
    region = shapely.ops.transform(Transformer.from_crs(4326, epsg, always_xy=True).transform, part)
    inside = (geometry_mask([region], out_shape=ok.shape, transform=tf, invert=True)
              if not region.is_empty else np.zeros(ok.shape, bool))
    gap = int((inside & ~ok).sum())
    w, s, e, n = array_bounds(ok.shape[0], ok.shape[1], tf)
    rb = region.bounds if not region.is_empty else (w, s, e, n)
    outside = rb[0] < w - 1 or rb[1] < s - 1 or rb[2] > e + 1 or rb[3] > n + 1
    err = float(np.abs(p[0] + p[1] - 1)[ok].max()) if ok.any() else 0.0
    meta = dict(driver="GTiff", width=ok.shape[1], height=ok.shape[0], crs=crs, transform=tf, dtype="float32",
                nodata=np.nan, compress="deflate", photometric="MINISBLACK")
    outs = [("p_kelp", f"p_kelp_{epsg}.tif", [pk]), ("studio_style", f"kelp_{epsg}.tif", [cls, conf])]
    seen = {}
    if a.dataset:
        periods, _, _ = coverage(a.dataset, a.group, epsg, ok.shape, tf, a.layer)
        seen = {str(k): int((inside & (periods == k)).sum()) for k in range(4)}
        outs.append(("periods", f"periods_{epsg}.tif", [np.where(ok, periods, np.nan).astype("float32")]))
    for sub, fname, arrs in outs:
        d = Path(a.out) / sub
        d.mkdir(parents=True, exist_ok=True)
        with rasterio.open(d / fname, "w", count=len(arrs), **meta) as dst:
            for b, arr in enumerate(arrs, 1):
                dst.write(arr, b)
    report[str(epsg)] = {"pixels": int(ok.sum()), "sea_px": int(inside.sum()), "sea_px_without_value": gap,
                         "polygon_beyond_grid": bool(outside), "max_sum_error": err,
                         "sea_px_by_periods_seen": seen}
    print(epsg, json.dumps(report[str(epsg)]))
    fail |= bool(gap or outside or err > 1e-3 or seen.get("0", 0))
Path(a.out).mkdir(parents=True, exist_ok=True)
(Path(a.out) / "gate.json").write_text(json.dumps({"fail": fail, "zones": report}, indent=1))
sys.exit(1 if fail and not a.no_gate else 0)
