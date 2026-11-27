"""Per-pixel coverage by one imagery layer (Sentinel-2 by default) of one window group, pasted onto a UTM zone's 10 m grid.

Shared by export_maps.py (the no-filter gate) and compare_studio.py. rslearn marks a pixel missing only when every
band is 0, and its harmonize step clamps dark observed pixels to 1, so "any band > 0" means the period saw the pixel
and "a band exactly 1" marks a dark pixel that an unclamped harmonize step would have zeroed.
"""
from pathlib import Path

import numpy as np
import rasterio

NONE = np.iinfo(np.uint16).max


def offsets(tf_small, tf_big):
    """Row and column of tf_small's origin on tf_big's grid; both grids must share pixel size and alignment."""
    assert tf_small.a == tf_big.a and tf_small.e == tf_big.e, "pixel sizes differ"
    col, row = (tf_small.c - tf_big.c) / tf_big.a, (tf_small.f - tf_big.f) / tf_big.e
    assert abs(col - round(col)) < 1e-6 and abs(row - round(row)) < 1e-6, "grids do not line up"
    return int(round(row)), int(round(col))


def paste(dst, src, r0, c0, how):
    h, w = dst.shape
    rs, cs = max(r0, 0), max(c0, 0)
    re, ce = min(r0 + src.shape[0], h), min(c0 + src.shape[1], w)
    if rs < re and cs < ce:
        how(dst[rs:re, cs:ce], src[rs - r0:re - r0, cs - c0:ce - c0])


def coverage(dataset, group, epsg, shape, tf, layer="sentinel2_l2a"):
    """Periods that saw each pixel (0 to 3), the lowest band value over those periods, and the dark-pixel flag."""
    periods = np.zeros(shape, np.uint8)
    darkest = np.full(shape, NONE, np.uint16)
    dark = np.zeros(shape, bool)
    for f in sorted(Path(dataset).glob(f"windows/{group}/*/layers/{layer}*/*/geotiff.tif")):
        with rasterio.open(f) as ds:
            if ds.crs.to_epsg() != epsg:
                continue
            arr = ds.read()
            r0, c0 = offsets(ds.transform, tf)
        seen = (arr > 0).any(0)
        paste(periods, seen.astype(np.uint8), r0, c0, lambda d, s: np.add(d, s, out=d))
        paste(dark, seen & (arr == 1).any(0), r0, c0, lambda d, s: np.logical_or(d, s, out=d))
        lo = np.where(seen, arr.min(0), NONE).astype(np.uint16)
        paste(darkest, lo, r0, c0, lambda d, s: np.minimum(d, s, out=d))
    return periods, darkest, dark
