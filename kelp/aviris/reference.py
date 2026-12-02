"""AVIRIS-NG 2022 reference (protocols/independent_refs/prereg_aviris_2022.md), job 2, step 1: the canopy rule.

Applies the plan's rule (its steps 1 to 9) to the scenes job 1 downloaded (the ok and present rows of its
scenes.csv): window means, valid pixels, the floating algae index (FAI), a local offshore background b and s for each
habitat cell, canopy pixels, one endmember pooled over every scene, pixel cover, and for each test-coast habitat cell
and date the two values (rule A, the mean pixel cover; rule B, the share of canopy pixels) from the scene of that date
with the most valid pixels in the cell. The plan's shifted variant (every pixel centre moved 10 m north, south, east
or west) moves each pixel to the cell it then falls in and keeps the pixel's own values. No image is drawn; the log
prints counts, not places.

Inputs:  --aviris  job 1's folder: scenes.csv and rfl/<name>_RFL_ORT.nc
         data/processed/habitat_cells.csv                  every habitat cell: station, x, y (EPSG:32611), role
         studio_upload/prediction_area_water.geojson       the sea over every habitat cell plus 150 m (shore cells)
Outputs: <out>/cell_dates.csv   per test-coast habitat cell, date and shift, for the scene that counts: the pixel
                                counts, b, s and the values (rule A at the endmember and at 0.8 and 1.2 times it, B)
         <out>/cells.csv        per test-coast habitat cell: station, coast, x, y and whether it is a shore cell
         <out>/scenes.csv       per scene: the rule's record (pixel counts, background, the spread of b and s, the
                                share of background pixels passing step 5, the pixels the extra conditions remove,
                                the habitat pixels failing each limit of step 2)
         <out>/endmember.json   the pooled endmember, the per-date values (reported only) and their pixel counts
"""

import argparse
import concurrent.futures as cf
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from kelp import config as C

WINDOWS = {"blue": (440.0, 460.0), "red": (655.0, 675.0), "nir": (845.0, 875.0), "swir1": (1230.0, 1250.0),
           "swir2": (1590.0, 1610.0)}  # nm, step 1
BRIGHT = 0.15  # step 2: blue and SWIR-2 at most this
NODATA = -9999.0
BG_NEAR, BG_FAR = 150.0, 600.0  # step 4: background distance from the nearest habitat cell's centre
LOCAL_R, LOCAL_MIN, SCENE_MIN_BG = 1000.0, 2000, 5000
MAD_K, K_SIGMA, S_MAX = 1.4826, 5.0, 0.01
INTERIOR_Q, E_MIN = 90.0, 2000  # step 6
MIN_CENTRES, MIN_VALID = 25, 0.75  # step 8
SHIFTS = {"none": (0.0, 0.0), "north": (0.0, 10.0), "south": (0.0, -10.0), "east": (10.0, 0.0),
          "west": (-10.0, 0.0)}
SCALES = {"value_a": 1.0, "value_a08": 0.8, "value_a12": 1.2}
CELL, HALF = 30.0, 15.0
COASTS = {"test_unseen": "middle", "test_far": "far"}
UTM = "EPSG:32611"
NEAR_MAX = BG_FAR + 40.0  # nearest-centre search radius: the background's far edge, with room for a margin pixel
WATER = Path("studio_upload/prediction_area_water.geojson")


class Habitat:
    """Every habitat cell on the 30 m grid: centres, a lookup raster, which cells are test-coast cells, and which are
    interior cells (all eight neighbouring squares are habitat cells too)."""

    def __init__(self, cells):
        from scipy.spatial import cKDTree

        self.station = cells.station.to_numpy()
        self.x, self.y = cells.x.to_numpy(float), cells.y.to_numpy(float)
        self.role = cells.role.astype(str).to_numpy()
        self.x0, self.y0 = self.x.min(), self.y.max()
        ci = np.rint((self.x - self.x0) / CELL).astype(int)
        ri = np.rint((self.y0 - self.y) / CELL).astype(int)
        assert np.allclose(self.x, self.x0 + ci * CELL, rtol=0, atol=0.5) and \
            np.allclose(self.y, self.y0 - ri * CELL, rtol=0, atol=0.5), "cells off the grid"
        self.grid = np.full((ri.max() + 3, ci.max() + 3), -1, np.int64)  # one empty ring on the far sides
        self.grid[ri, ci] = np.arange(len(cells))
        assert (self.grid[ri, ci] == np.arange(len(cells))).all(), "two habitat cells share a square"
        pad = np.pad(self.grid, 1, constant_values=-1)
        nb = [pad[1 + dr:1 + dr + self.grid.shape[0], 1 + dc:1 + dc + self.grid.shape[1]]
              for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]
        inner = np.logical_and.reduce([g >= 0 for g in nb])
        self.interior = inner[ri, ci]
        self.test = np.isin(self.role, list(COASTS))
        # The plan uses no pixel of the training coast (the west stretch): not for the background, not for e.
        self.west = ((cells["stretch"].astype(str) == "west").to_numpy() if "stretch" in cells
                     else np.zeros(len(cells), bool))
        self.tree = cKDTree(np.column_stack([self.x, self.y]))

    def lookup(self, x, y):
        """The habitat cell whose 30 m square holds each point, or -1."""
        ci = np.rint((np.asarray(x) - self.x0) / CELL)
        ri = np.rint((self.y0 - np.asarray(y)) / CELL)
        ok = (ci >= 0) & (ri >= 0) & (ci < self.grid.shape[1]) & (ri < self.grid.shape[0])
        out = np.full(np.shape(x), -1, np.int64)
        out[ok] = self.grid[ri[ok].astype(int), ci[ok].astype(int)]
        return out


def _plain(v):
    """An HDF5 attribute as a plain Python value (bytes decoded, one-element arrays unwrapped)."""
    if isinstance(v, bytes):
        return v.decode()
    if isinstance(v, np.ndarray):
        return _plain(v.item()) if v.size == 1 else [_plain(u) for u in v.tolist()]
    return v.item() if isinstance(v, np.generic) else v


def scene_crs(attrs):
    """The scene's CRS from its transverse_mercator variable's attributes (crs_wkt, spatial_ref or CF parameters)."""
    from pyproj import CRS

    gm = {k: _plain(v) for k, v in dict(attrs).items()}
    for key in ("crs_wkt", "spatial_ref"):
        if key in gm:
            return CRS.from_wkt(str(gm[key]))
    return CRS.from_cf(gm)


def _one(f, name):
    """The file's single dataset with this name, wherever it sits in the file's groups."""
    import h5py

    hits = []

    def visit(p, o):  # a netCDF dimension without a variable is a placeholder dataset: never the one wanted
        if (isinstance(o, h5py.Dataset) and p.split("/")[-1] == name
                and not str(_plain(o.attrs.get("NAME", b""))).startswith("This is a netCDF dimension but not")):
            hits.append(p)

    f.visititems(visit)
    if len(hits) != 1:
        raise SystemExit(f"{f.filename}: {len(hits)} datasets named {name}; stopping")
    return f[hits[0]]


def reflectance_axes(refl, n_band, n_row, n_col, name):
    """Which axis of reflectance holds the bands, the rows (northing) and the columns (easting): from the netCDF
    dimension scales attached to it when they name northing and easting, else from the axes' lengths. Stops unless the
    lengths agree."""
    names = []
    for i in range(refl.ndim):
        try:
            names.append([s.name.split("/")[-1] for s in refl.dims[i].values()])
        except Exception:  # no dimension scales attached
            names.append([])
    ay = next((i for i, n in enumerate(names) if "northing" in n), None)
    ax = next((i for i, n in enumerate(names) if "easting" in n), None)
    if refl.ndim == 3 and (ay is None or ax is None or ay == ax):
        by_len = {k: [i for i, s in enumerate(refl.shape) if s == n] for k, n in
                  (("y", n_row), ("x", n_col))}
        ay = by_len["y"][0] if len(by_len["y"]) == 1 else None
        ax = by_len["x"][0] if len(by_len["x"]) == 1 else None
    ok = refl.ndim == 3 and ay is not None and ax is not None and ay != ax
    ab = ({0, 1, 2} - {ay, ax}).pop() if ok else None
    if not ok or (refl.shape[ab], refl.shape[ay], refl.shape[ax]) != (n_band, n_row, n_col):
        raise SystemExit(f"{name}: reflectance shape {refl.shape} does not match {n_band} bands, {n_row} rows and "
                         f"{n_col} columns; stopping")
    return ab, ay, ax


def read_scene(path):
    """Step 1 on one scene: each window's mean reflectance (rows x columns), the pixels with no data in any window
    band, the pixel centres in EPSG:32611, and the bands used. Reads only the window bands, with h5py, wherever the
    variables sit in the file; the axes of reflectance are told apart by their lengths."""
    import h5py
    from pyproj import Transformer

    with h5py.File(path, "r") as f:
        refl, wl = _one(f, "reflectance"), np.asarray(_one(f, "wavelength")[()], float).ravel()
        east = np.asarray(_one(f, "easting")[()], float).ravel()
        north = np.asarray(_one(f, "northing")[()], float).ravel()
        crs = scene_crs(_one(f, "transverse_mercator").attrs)
        ab, ay, ax = reflectance_axes(refl, len(wl), len(north), len(east), Path(path).name)
        idx = {k: np.flatnonzero((wl >= lo) & (wl <= hi)) for k, (lo, hi) in WINDOWS.items()}
        if any(len(j) == 0 for j in idx.values()):
            raise SystemExit(f"{Path(path).name}: a window has no band; stopping")
        allj = np.unique(np.concatenate(list(idx.values())))
        sel = [slice(None)] * 3
        sel[ab] = allj.tolist()
        cube = np.moveaxis(refl[tuple(sel)], [ab, ay, ax], [0, 1, 2]).astype(np.float32, copy=False)
        att = {k: _plain(v) for k, v in refl.attrs.items()}
    fill = att.get("_FillValue")
    bad = ~np.isfinite(cube)
    bad |= cube == NODATA
    if fill is not None:
        bad |= cube == np.float32(fill)
    nodata = bad.any(axis=0)
    del bad
    sf, ao = float(att.get("scale_factor", 1.0)), float(att.get("add_offset", 0.0))
    if sf != 1.0 or ao != 0.0:  # in place, to keep the peak memory down
        cube *= np.float32(sf)
        cube += np.float32(ao)
        nodata |= (cube == NODATA).any(axis=0)
    pos = {int(j): i for i, j in enumerate(allj)}
    with np.errstate(invalid="ignore"):
        bands = {k: cube[[pos[int(j)] for j in v]].mean(axis=0).astype(np.float32) for k, v in idx.items()}
    lam = {k: float(wl[v].mean()) for k, v in idx.items()}
    xx, yy = np.meshgrid(east, north)
    if crs.to_epsg() != 32611:
        xx, yy = Transformer.from_crs(crs, UTM, always_xy=True).transform(xx, yy)
    return {"bands": bands, "lam": lam, "nodata": nodata, "x": np.asarray(xx), "y": np.asarray(yy),
            "crs": crs.to_string(), "used": {k: [round(float(wl[j]), 2) for j in v] for k, v in idx.items()}}


def fai(b, lam):
    """Step 3: the near-infrared above the straight line from red to SWIR-1 (Hu 2009)."""
    t = (lam["nir"] - lam["red"]) / (lam["swir1"] - lam["red"])
    return b["nir"] - (b["red"] + (b["swir1"] - b["red"]) * t)


def robust(v):
    """Median and 1.4826 times the median absolute deviation from it."""
    m = float(np.median(v))
    return m, MAD_K * float(np.median(np.abs(v - m)))


def local_background(cells_xy, bg_xy, bg_f, scene_b, scene_s, chunk=256):
    """Step 4 for each cell: b and s from the background pixels within 1 km of the cell's centre, or the scene's own
    when fewer than 2,000 lie there. Returns b, s and whether the scene's values were used."""
    from scipy.spatial import cKDTree

    tree = cKDTree(bg_xy)
    n = len(cells_xy)
    b, s, fell = np.full(n, scene_b), np.full(n, scene_s), np.ones(n, bool)
    for i0 in range(0, n, chunk):
        near = tree.query_ball_point(cells_xy[i0:i0 + chunk], r=LOCAL_R, workers=1)
        for j, ids in enumerate(near):
            if len(ids) >= LOCAL_MIN:
                b[i0 + j], s[i0 + j] = robust(bg_f[ids])
                fell[i0 + j] = False
    return b, s, fell


def interior_pixels(canopy):
    """Canopy pixels whose eight raster neighbours are canopy pixels too (the raster's edge pixels never are)."""
    out = np.zeros_like(canopy)
    c = canopy[1:-1, 1:-1].copy()
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            c &= canopy[1 + dr:canopy.shape[0] - 1 + dr, 1 + dc:canopy.shape[1] - 1 + dc]
    out[1:-1, 1:-1] = c
    return out


_H = None


def _init(hab):
    global _H
    _H = hab


def scene_pass(path):
    """Steps 1 to 6 on one scene, before the endmember is known. Returns the scene's record, its pixels near
    test-coast cells (per shift, the test-coast cell each falls in, or -1; no data; valid; canopy; FAI - b), b and s
    of every test-coast cell it touches, and FAI - b of its interior canopy pixels inside interior habitat cells."""
    H = _H
    sc = read_scene(path)
    bd, nod, x, y = sc["bands"], sc["nodata"], sc["x"], sc["y"]
    with np.errstate(invalid="ignore"):
        valid = ~nod & (bd["blue"] <= BRIGHT) & (bd["swir2"] <= BRIGHT)
        f = np.where(nod, np.nan, fai(bd, sc["lam"]))
    inside = H.lookup(x, y)
    dist, near = H.tree.query(np.column_stack([x.ravel(), y.ravel()]), distance_upper_bound=NEAR_MAX, workers=1)
    dist, near = dist.reshape(x.shape), near.reshape(x.shape)
    has_near = np.isfinite(dist)
    near = np.where(has_near, near, -1)
    south = np.zeros(x.shape, bool)
    south[has_near] = y[has_near] < H.y[near[has_near]] - HALF
    bg = valid & (inside < 0) & has_near & (dist >= BG_NEAR) & (dist <= BG_FAR) & south & ~H.west[np.maximum(near, 0)]
    rec = {"file": Path(path).name, "crs": sc["crs"], "rows": int(x.shape[0]), "cols": int(x.shape[1]),
           "pixels": int(x.size), "nodata": int(nod.sum()), "valid": int(valid.sum()), "background": int(bg.sum()),
           "bands": json.dumps(sc["used"])}
    if bg.sum() < SCENE_MIN_BG:
        rec["status"] = f"left out: {int(bg.sum())} background pixels, fewer than {SCENE_MIN_BG}"
        return rec, None
    bg_f = f[bg]
    scene_b, scene_s = robust(bg_f)
    rec.update(status="used", b_scene=scene_b, s_scene=scene_s)

    # Each pixel near the habitat takes b and s from the cell holding it, or (outside every square) the nearest cell.
    lookups = {k: H.lookup(x + dx, y + dy) for k, (dx, dy) in SHIFTS.items()}
    test_at = {k: np.where((v >= 0) & H.test[np.maximum(v, 0)], v, -1) for k, v in lookups.items()}
    keep = np.logical_or.reduce([v >= 0 for v in test_at.values()])
    hab = inside >= 0
    bs_cell = np.where(hab, inside, np.where(keep, near, -1))
    need = np.unique(np.concatenate([bs_cell[bs_cell >= 0]] + [v[v >= 0] for v in test_at.values()]))
    b_c, s_c, fell = local_background(np.column_stack([H.x[need], H.y[need]]), np.column_stack([x[bg], y[bg]]),
                                      bg_f, scene_b, scene_s)
    pos = np.full(len(H.x), -1, np.int64)
    pos[need] = np.arange(len(need))
    px = bs_cell >= 0
    b_px, s_px = np.full(x.shape, np.nan), np.full(x.shape, np.nan)
    b_px[px], s_px[px] = b_c[pos[bs_cell[px]]], s_c[pos[bs_cell[px]]]
    with np.errstate(invalid="ignore"):
        above = valid & px & (f > b_px + K_SIGMA * s_px)
        canopy = above & (f > 0) & (bd["nir"] > bd["red"])
        bg_pass = (bg_f > 0) & (bg_f > scene_b + K_SIGMA * scene_s) & (bd["nir"][bg] > bd["red"][bg])
    exc = np.where(canopy, f - b_px, np.nan)

    cell_in = np.maximum(inside, 0)
    inner = interior_pixels(canopy) & hab & H.interior[cell_in] & ~H.west[cell_in]
    nh = int(hab.sum())
    with np.errstate(invalid="ignore"):
        spread = (lambda v: json.dumps([float(u) for u in np.percentile(v, [0, 50, 100])]) if len(v) else "[]")
        rec.update(b_cells=spread(b_c), s_cells=spread(s_c),
                   cells_on_scene_background=int(fell.sum()), cells_with_b=int(len(need)),
                   background_passing_step5=float(bg_pass.mean()),
                   removed_by_extra_conditions=int((above & hab & ~canopy).sum()),
                   habitat_pixels=nh, habitat_nodata=float(nod[hab].mean()) if nh else 0.0,
                   habitat_blue_over=float((~nod[hab] & (bd["blue"][hab] > BRIGHT)).mean()) if nh else 0.0,
                   habitat_swir2_over=float((~nod[hab] & (bd["swir2"][hab] > BRIGHT)).mean()) if nh else 0.0,
                   interior_pixels=int(inner.sum()))
    tc = [c for c in need if H.test[c]]
    pix = {"cells": {k: v[keep].astype(np.int32) for k, v in test_at.items()}, "nodata": nod[keep],
           "valid": valid[keep], "canopy": canopy[keep], "excess": exc[keep].astype(np.float32)}
    return rec, {"pix": pix, "cell_b": {int(c): float(b_c[pos[c]]) for c in tc},
                 "cell_s": {int(c): float(s_c[pos[c]]) for c in tc}, "interior": exc[inner].astype(np.float32)}


def endmember(pools, dates):
    """Step 6: the 90th percentile of FAI - b over every scene's interior canopy pixels; the per-date values are only
    reported. Stops with fewer than 2,000 pixels."""
    allv = np.concatenate(pools) if pools else np.zeros(0, np.float32)
    if len(allv) < E_MIN:
        raise SystemExit(f"{len(allv)} interior canopy pixels in all, fewer than {E_MIN}: the plan's job stops")
    per = {}
    for d in sorted(set(dates)):
        v = np.concatenate([p for p, dd in zip(pools, dates) if dd == d])
        per[d] = {"endmember": float(np.percentile(v, INTERIOR_Q)) if len(v) else None, "pixels": int(len(v))}
    return float(np.percentile(allv, INTERIOR_Q)), int(len(allv)), per


def cell_values(pix, e, cell_s, shift):
    """Per test-coast cell under one shift: pixel centres, any no data, valid pixels, the values (rule A at each scale
    of e, rule B) and whether the scene observes the cell (step 8)."""
    c = pix["cells"][shift]
    m = c >= 0
    if not m.any():
        return pd.DataFrame()
    valid, canopy = pix["valid"][m], pix["canopy"][m]
    d = {"cell": c[m], "nodata": pix["nodata"][m], "valid": valid, "canopy": canopy & valid}
    for name, k in SCALES.items():
        d[name] = np.where(canopy & valid, np.minimum(1.0, pix["excess"][m] / (e * k)), 0.0)
    g = pd.DataFrame(d).groupby("cell")
    out = pd.DataFrame({"n_centres": g.size(), "any_nodata": g.nodata.any(), "n_valid": g.valid.sum(),
                        "n_canopy": g.canopy.sum(), **{n: g[n].sum() for n in SCALES}})
    for n in SCALES:
        out[n] = out[n] / out.n_valid.where(out.n_valid > 0)
    out["value_b"] = out.n_canopy / out.n_valid.where(out.n_valid > 0)
    out["s"] = [cell_s.get(int(i), np.nan) for i in out.index]
    out["observes"] = ((out.n_centres >= MIN_CENTRES) & ~out.any_nodata & (out.n_valid >= MIN_VALID * out.n_centres)
                       & (out.s <= S_MAX))
    return out


def best_per_date(rows):
    """Step 8: for each cell, date and shift, the observing scene with the most valid pixels (ties: the earlier)."""
    obs = rows[rows.observes]
    obs = obs.sort_values(["cell", "date", "shift", "n_valid", "start"], ascending=[True, True, True, False, True])
    return obs.drop_duplicates(["cell", "date", "shift"], keep="first")


def shore_cells(hab, idx, water):
    """Test-coast cells with a neighbouring 30 m square not wholly inside the water polygon."""
    import shapely
    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import transform

    geo = json.loads(Path(water).read_text())
    shapes = [shape(f["geometry"]) for f in geo["features"]]
    poly = transform(Transformer.from_crs("EPSG:4326", UTM, always_xy=True).transform, shapely.union_all(shapes))
    x, y = hab.x[idx], hab.y[idx]
    return ~shapely.contains(poly, shapely.box(x - 3 * HALF, y - 3 * HALF, x + 3 * HALF, y + 3 * HALF))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m kelp aviris-reference", description=__doc__.split("\n\n")[0])
    ap.add_argument("--aviris", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "4")))
    a = ap.parse_args(argv)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists; stopping (rename it to keep it)")

    scenes = pd.read_csv(a.aviris / "scenes.csv", dtype=str, keep_default_na=False)
    use = scenes[scenes.status.isin(["ok", "present"])].sort_values(["start", "granule"]).reset_index(drop=True)
    paths = [a.aviris / "rfl" / f for f in use.file]
    if missing := [p.name for p in paths if not p.exists()]:
        raise SystemExit(f"{len(missing)} scenes of scenes.csv are not in rfl/: {', '.join(missing[:5])}; stopping")
    hab = Habitat(pd.read_csv(C.PROCESSED / "habitat_cells.csv"))
    print(f"{len(use)} scenes; {len(hab.x)} habitat cells, {int(hab.test.sum())} on the two test coasts, "
          f"{int(hab.interior.sum())} interior", flush=True)

    recs, kept = [], []
    with cf.ProcessPoolExecutor(max(1, a.workers), initializer=_init, initargs=(hab,)) as ex:
        for i, (row, (rec, res)) in enumerate(zip(use.itertuples(), ex.map(scene_pass, paths)), 1):
            rec.update(granule=row.granule, date=row.date, start=row.start)
            recs.append(rec)
            if res is not None:
                kept.append((row, res))
            print(f"  {i}/{len(use)} {row.date}: {rec['status']}, {rec['valid']} valid pixels, "
                  f"{rec['background']} background", flush=True)
    if not kept:
        raise SystemExit("no scene passed step 4; stopping")
    e, n_e, per_date = endmember([r["interior"] for _, r in kept], [row.date for row, _ in kept])
    print(f"endmember: {e:.5f} from {n_e} interior canopy pixels", flush=True)

    parts = []
    for row, res in kept:
        for shift in SHIFTS:
            v = cell_values(res["pix"], e, res["cell_s"], shift)
            if len(v):
                v = v.assign(date=row.date, start=row.start, granule=row.granule, shift=shift,
                             b=[res["cell_b"].get(int(c), np.nan) for c in v.index])
                parts.append(v.rename_axis("cell").reset_index())
    rows = pd.concat(parts, ignore_index=True)
    best = best_per_date(rows)
    idx = np.flatnonzero(hab.test)
    coast = pd.Series(hab.role).map(COASTS).to_numpy()
    best = best.assign(station=hab.station[best.cell.to_numpy()], coast=coast[best.cell.to_numpy()])
    a.out.mkdir(parents=True)
    cols = ["station", "coast", "date", "shift", "granule", "start", "n_centres", "n_valid", "n_canopy", "b", "s",
            *SCALES, "value_b"]
    best[cols].sort_values(["shift", "date", "station"]).to_csv(a.out / "cell_dates.csv", index=False)
    pd.DataFrame({"station": hab.station[idx], "coast": coast[idx], "x": hab.x[idx], "y": hab.y[idx],
                  "shore": shore_cells(hab, idx, WATER)}).to_csv(a.out / "cells.csv", index=False)
    pd.DataFrame(recs).to_csv(a.out / "scenes.csv", index=False)
    (a.out / "endmember.json").write_text(json.dumps({"endmember": e, "pixels": n_e, "quantile": INTERIOR_Q,
                                                      "per_date": per_date}, indent=1) + "\n")
    b0 = best[best["shift"] == "none"]
    print(f"cells observed on at least one date (no shift): {b0.station.nunique()} of {len(idx)} test-coast habitat "
          f"cells; scenes used {len(kept)} of {len(use)}", flush=True)


if __name__ == "__main__":
    main()
