"""Reading GeoTIFFs (Studio predictions, later Sentinel-2) onto the 30 m Kelpwatch cells, whatever their CRS.

The Channel crosses the UTM 10/11 boundary at 120 W (13,338 of 23,712 habitat cells lie west of it), so a raster
may be in zone 10 while the cells are on the zone 11 grid. Instead of warping, each 30 m cell is sampled at an
n x n grid of points (5 m apart for n = 6) and the raster values at those points are averaged. On a 10 m raster
in the cells' own zone, with pixel edges on 10 m multiples, every pixel holds a whole number of points, so this
equals the exact area-weighted mean of aggregate_to_cells. In the other zone it is a close approximation.
"""

import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from affine import Affine
from pyproj import Transformer

TIF = {".tif", ".tiff"}


@dataclass
class Grid:
    data: np.ndarray  # (bands, rows, cols)
    transform: Affine
    crs: str
    nodata: tuple  # one value (or None) per band
    path: str = ""


def raster_paths(inputs):
    """GDAL paths for .tif files, folders of them, and .zip archives (read in place, nothing is extracted)."""
    out = []
    for p in map(Path, inputs):
        if p.is_dir():
            out += sorted(str(f) for f in p.rglob("*") if f.suffix.lower() in TIF)
        elif p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                out += [f"/vsizip/{p.resolve()}/{n}" for n in sorted(z.namelist()) if Path(n).suffix.lower() in TIF]
        else:
            out.append(str(p))
    if not out:
        raise SystemExit(f"No GeoTIFFs found in {list(map(str, inputs))}")
    return out


def load(paths):
    grids = []
    for p in paths:
        with rasterio.open(p) as ds:
            if ds.crs is None:
                raise SystemExit(f"{p} has no CRS, so it cannot be placed on the Kelpwatch grid")
            grids.append(Grid(ds.read(), ds.transform, ds.crs.to_string(), tuple(ds.nodatavals), p))
    return grids


def cell_points(cx, cy, n=6, cell=30.0):
    """(cells, n * n) sample points spread evenly over each square cell centered at (cx, cy)."""
    off = (np.arange(n) + 0.5) * cell / n - cell / 2
    ox, oy = np.meshgrid(off, off)
    return np.asarray(cx, float)[:, None] + ox.ravel(), np.asarray(cy, float)[:, None] + oy.ravel()


def sample_cells(grids, cx, cy, crs, decode, n=6):
    """Per-cell means of decoded raster values, sampled at n x n points in each 30 m cell.

    decode(raw) turns raw band values (bands, points), with nodata already set to NaN, into
    (fields (k, points), valid (points,)). Where rasters overlap, a point takes the mean of the valid ones.
    Returns fields (k, cells), averaged over a cell's points that have data (NaN if none), and
    coverage (cells,), the share of the cell's points that have data.
    """
    px, py = cell_points(cx, cy, n)
    shape = px.shape
    px, py = px.ravel(), py.ravel()
    projected, total, count = {}, None, np.zeros(px.size)
    for g in grids:
        if g.crs not in projected:
            projected[g.crs] = Transformer.from_crs(crs, g.crs, always_xy=True).transform(px, py)
        col, row = ~g.transform @ projected[g.crs]
        col, row = np.floor(col).astype(np.int64), np.floor(row).astype(np.int64)
        inside = (row >= 0) & (row < g.data.shape[1]) & (col >= 0) & (col < g.data.shape[2])
        raw = np.full((g.data.shape[0], px.size), np.nan)
        raw[:, inside] = g.data[:, row[inside], col[inside]]
        for b, nd in enumerate(g.nodata):
            if nd is not None:
                raw[b, raw[b] == nd] = np.nan
        fields, valid = decode(raw)
        valid = valid & inside
        if total is None:
            total = np.zeros((fields.shape[0], px.size))
        total += np.where(valid, fields, 0.0)
        count += valid
    has = (count > 0).reshape(shape)
    point_mean = (total / np.maximum(count, 1)).reshape(-1, *shape)
    n_has = has.sum(axis=1)
    out = (point_mean * has).sum(axis=2) / np.maximum(n_has, 1)
    out[:, n_has == 0] = np.nan
    return out, n_has / has.shape[1]
