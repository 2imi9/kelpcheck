"""Build the habitat zone, the ~1 km blocks, and the train/test stretches.

Input:  data/interim/kelpwatch_sbc.nc
Output: data/processed/habitat_cells.csv   one row per habitat cell (station) with block and role
        data/processed/blocks.geojson       990 m blocks with stretch and role (for QGIS)
        data/processed/stretches.geojson    one outline per stretch
        outputs/figures/stretches.png
"""

import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import box, mapping
from shapely import union_all

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from kelp import config as C

TO_UTM = Transformer.from_crs("EPSG:4326", C.UTM_CRS, always_xy=True)
TO_WGS = Transformer.from_crs(C.UTM_CRS, "EPSG:4326", always_xy=True)
# Cell edges sit at 30k + 15 m, so block edges do too.
EDGE0 = C.PIXEL_M / 2


def habitat_cells(ds):
    lat = ds["latitude"].values
    lon = ds["longitude"].values
    keep = lat > C.MAINLAND_MIN_LAT
    n = C.NORTH_OF_CONCEPTION
    keep &= ~((lat > n["lat_min"]) & (lon < n["lon_max"]))
    x, y = TO_UTM.transform(lon[keep], lat[keep])
    # Kelpwatch centers are exact multiples of 30 m in UTM 11N; snap away float noise.
    x = np.round(x / C.PIXEL_M) * C.PIXEL_M
    y = np.round(y / C.PIXEL_M) * C.PIXEL_M
    df = pd.DataFrame({"station": ds["station"].values[keep], "lon": lon[keep], "lat": lat[keep], "x": x, "y": y})
    df["bx"] = ((df.x - C.PIXEL_M / 2 - EDGE0) // C.BLOCK_M).astype(int)
    df["by"] = ((df.y - C.PIXEL_M / 2 - EDGE0) // C.BLOCK_M).astype(int)
    df["block_id"] = df.bx.astype(str) + "_" + df.by.astype(str)
    return df


def block_box(bx, by):
    x0 = EDGE0 + bx * C.BLOCK_M
    y0 = EDGE0 + by * C.BLOCK_M
    return box(x0, y0, x0 + C.BLOCK_M, y0 + C.BLOCK_M)


def assign_roles(df):
    # Stretch from the block's center longitude; blocks in a gap get no stretch and are dropped.
    bx = np.sort(df.bx.unique())
    cx = EDGE0 + (bx + 0.5) * C.BLOCK_M
    cy = np.full_like(cx, df.y.median())
    clon, _ = TO_WGS.transform(cx, cy)
    stretch_of = {}
    for b, lon in zip(bx, clon):
        for name, (lo, hi) in C.STRETCHES.items():
            if lo <= lon < hi:
                stretch_of[b] = name
    df = df[df.bx.isin(stretch_of)].copy()
    df["stretch"] = df.bx.map(stretch_of)

    # Along-shore runs of RUN_BLOCKS block columns, roles cycled per stretch (west to east).
    role_of = {}
    for name in C.STRETCHES:
        cols = np.sort(df.loc[df.stretch == name, "bx"].unique())
        for i, b in enumerate(cols):
            run = (b - cols[0]) // C.RUN_BLOCKS
            cycle = C.ROLE_CYCLE[name]
            role_of[b] = cycle[run % len(cycle)]
    df["role"] = df.bx.map(role_of)
    df["oe_split"] = df.role.map(C.OE_SPLIT)  # NaN for pool_* (held back from the base model)
    return df


def check_gap(df):
    train = df.loc[df.stretch == "west", ["x", "y"]].to_numpy()
    for other in ("middle", "east"):
        pts = df.loc[df.stretch == other, ["x", "y"]].to_numpy()
        if len(pts) == 0:
            continue
        d, _ = cKDTree(train).query(pts)
        # Center-to-center distance minus one cell width = edge-to-edge gap.
        gap = d.min() - C.PIXEL_M
        print(f"closest west cell to a {other} cell: {gap:,.0f} m edge to edge")
        assert gap >= C.MIN_SPLIT_GAP_M, f"{other} is too close to the training stretch"


def to_wgs(geom):
    return shapely.transform(geom, lambda xy: np.column_stack(TO_WGS.transform(xy[:, 0], xy[:, 1])))


def write_geojson(df):
    blocks = df.groupby(["block_id", "bx", "by", "stretch", "role"]).size().rename("n_cells").reset_index()
    feats = []
    for r in blocks.itertuples():
        g = to_wgs(block_box(r.bx, r.by))
        feats.append({"type": "Feature", "geometry": mapping(g),
                      "properties": {"block_id": r.block_id, "stretch": r.stretch, "role": r.role, "n_cells": int(r.n_cells)}})
    (C.PROCESSED / "blocks.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}))

    feats = []
    for name, (lo, hi) in C.STRETCHES.items():
        sub = blocks[blocks.stretch == name]
        g = to_wgs(union_all([block_box(b.bx, b.by) for b in sub.itertuples()]))
        feats.append({"type": "Feature", "geometry": mapping(g),
                      "properties": {"stretch": name, "lon_range": [lo, hi], "n_blocks": int(len(sub))}})
    (C.PROCESSED / "stretches.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    return blocks


def plot(df):
    colors = {"train": "#1f77b4", "val": "#17becf", "test_seen": "#9467bd", "pool_seen": "#8c564b",
              "test_unseen": "#d62728", "pool_unseen": "#ff7f0e", "test_far": "#7f7f7f"}
    fig, ax = plt.subplots(figsize=(15, 5))
    for role, c in colors.items():
        m = df.role == role
        ax.scatter(df.lon[m], df.lat[m], s=0.3, c=c, label=f"{role} ({m.sum():,} cells)")
    ax.set_aspect(1 / np.cos(np.radians(34.4)))
    ax.legend(markerscale=15, fontsize=8, loc="lower left")
    ax.grid(alpha=0.3)
    ax.set_title("Habitat cells by role (990 m blocks in 2-block runs)")
    C.OUTPUTS.joinpath("figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(C.OUTPUTS / "figures" / "stretches.png", dpi=110, bbox_inches="tight")


def main(argv=None):
    if argv:
        raise SystemExit(f"this step takes no arguments, got {argv}")
    ds = xr.open_dataset(C.KELPWATCH_SBC, engine="h5netcdf", mask_and_scale=False)
    df = assign_roles(habitat_cells(ds))
    check_gap(df)
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(C.PROCESSED / "habitat_cells.csv", index=False)
    blocks = write_geojson(df)
    plot(df)
    print(f"habitat cells: {len(df):,} in {len(blocks)} blocks")
    print(blocks.groupby(["stretch", "role"]).agg(blocks=("block_id", "size"), cells=("n_cells", "sum")))


if __name__ == "__main__":
    main()
