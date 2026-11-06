"""Spectral index baseline for Q1, and moving 10 m rasters onto the 30 m Kelpwatch cells.

Sentinel-2 L2A band names: B02 blue, B04 red, B05 red edge 1, B08 NIR (10 m), B8A narrow NIR (20 m).
Reflectances are expected as floats (L2A digital numbers / 10000, after the processing-baseline offset).

KD (Kelp Difference, Mora-Soto et al. 2020) is not filled in yet: the formula and thresholds must be
copied from the paper, not guessed. Until then the baseline is NDVI with a threshold tuned on the
training stretch, which is a fair comparison on its own.
"""

import numpy as np

from kelp.metrics import f1_scores, scored

# From Mora-Soto et al. 2020, Remote Sensing 12(4):694. Fill in from the paper before using KD.
MORA_SOTO_THRESHOLDS = {"ndvi": None, "kd": None}


def ndvi(b04, b08):
    return (b08 - b04) / (b08 + b04)


def kelp_difference(**bands):
    raise NotImplementedError("Copy the KD formula from Mora-Soto et al. 2020 (Remote Sensing 12(4):694).")


def tune_threshold(index, label, candidates=None):
    """Pick the index threshold with the best F1 on training cells. Returns (threshold, F1)."""
    m = scored(label) & np.isfinite(index)
    if candidates is None:
        candidates = np.quantile(index[m], np.linspace(0.50, 0.995, 200))
    best = max(((t, f1_scores(label[m], index[m] >= t)["f1"]) for t in np.unique(candidates)),
               key=lambda r: -1 if np.isnan(r[1]) else r[1])
    return best


def overlap_weights(edge0, res, n, starts, size):
    """Per-axis weights: share of each target interval [s, s + size) covered by each source pixel."""
    pix = edge0 + res * np.arange(n + 1)  # source pixel edges, increasing
    lo = np.maximum(pix[None, :-1], starts[:, None])
    hi = np.minimum(pix[None, 1:], starts[:, None] + size)
    return np.clip(hi - lo, 0, None) / size  # (targets, source pixels)


def aggregate_to_cells(raster, x_left, y_top, res, cx, cy, cell=30.0):
    """Area-weighted mean of a north-up raster over each 30 m cell centered at (cx, cy).

    raster: 2D array in the same UTM CRS as cx, cy (EPSG:32611 for Kelpwatch). Reproject first if a
    Sentinel-2 tile is in zone 10 (west of 120 W). NaN pixels are ignored; cells with no data get NaN.
    Sentinel-2 pixel edges sit on 10 m multiples and Kelpwatch cell edges on 30k + 15 m, so a cell
    covers two full and two half pixels per axis; the weights handle that exactly.
    """
    ny, nx = raster.shape
    h = cell / 2
    wx = overlap_weights(x_left, res, nx, cx - h, cell)
    # Rows run north to south, so measure y downward from the top edge.
    wy = overlap_weights(0.0, res, ny, (y_top - (cy + h)), cell)
    valid = np.isfinite(raster)
    filled = np.where(valid, raster, 0.0)
    out = np.empty(cx.size)
    for i in range(cx.size):
        cols = np.flatnonzero(wx[i])
        rows = np.flatnonzero(wy[i])
        w = np.outer(wy[i, rows], wx[i, cols]) * valid[np.ix_(rows, cols)]
        out[i] = (w * filled[np.ix_(rows, cols)]).sum() / w.sum() if w.sum() > 0 else np.nan
    return out
