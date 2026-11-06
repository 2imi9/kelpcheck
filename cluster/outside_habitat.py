"""Kelp mapped outside the study's habitat cells, split into other Kelpwatch cells, land, sea next to the beds and open water.

scripts/08's kelp_outside_habitat counts every 10 m pixel mapped as kelp outside the habitat cells of
data/processed/habitat_cells.csv (scripts/02: the three study stretches). The studio_style maps from export_maps.py
cover whole windows, land included, and the windows reach past the stretches, so that figure mixes kelp called at
sea with "kelp" on land and on Kelpwatch beds the study left out (the stretch gaps, north of Point Conception).
Here each such pixel goes, in this order, to: other Kelpwatch cells (any station of data/interim/kelpwatch_sbc.nc,
which holds only cells Kelpwatch has seen kelp in); no WorldCover value; land (ESA WorldCover 2021 v200 at 10 m, any
class but 80, permanent water); sea within 150 m of habitat (inside studio_upload/prediction_area_water.geojson, where
Kelpwatch masks its shore strip and misses thin canopy, so kelp there may be real); otherwise open water.
The two 3-degree WorldCover tiles over the Channel are read in place from ESA's public bucket, only the blocks the
maps cover. Spots and cells follow scripts/08: each 10 m spot counts once across overlapping zone maps, and its cell
comes from the spot centre.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import xarray as xr
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.warp import Resampling, reproject, transform_geom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

WORLDCOVER = ("/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
              "ESA_WorldCover_10m_2021_v200_{}_Map.tif")
TILES = ["N33W123", "N33W120"]  # named by the south-west corner, 3 degrees each: 123 to 117 W
WATER, NONE = 80, 0
PLACES = ["inside habitat", "other Kelpwatch cells", "land", "sea within 150 m of habitat", "open water",
          "no WorldCover value"]
HTTP = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
            GDAL_HTTP_CONNECTTIMEOUT="20", GDAL_HTTP_TIMEOUT="120", GDAL_HTTP_MAX_RETRY="5",
            GDAL_HTTP_RETRY_DELAY="3")


def cell_key(x, y):
    """The 30 m Kelpwatch cell of a point in C.UTM_CRS, as in scripts/08."""
    return np.round(x / C.PIXEL_M).astype(np.int64) * 10_000_000 + np.round(y / C.PIXEL_M).astype(np.int64)


def worldcover(crs, tf, shape):
    """WorldCover classes on a map's grid (nearest neighbour); the second tile fills what the first leaves at 0."""
    out = np.full(shape, NONE, np.uint8)
    for t in TILES:
        tmp = np.full(shape, NONE, np.uint8)
        with rasterio.open(WORLDCOVER.format(t)) as w:
            reproject(rasterio.band(w, 1), tmp, dst_transform=tf, dst_crs=crs, resampling=Resampling.nearest,
                      src_nodata=NONE, dst_nodata=NONE)
        out = np.where(out == NONE, tmp, out)
    return out


def kelp_pixels(path, water, cache):
    """Every 10 m pixel one zone map calls kelp: its spot in C.UTM_CRS, WorldCover class, inside the water polygon."""
    with rasterio.open(path) as src:
        cls, tf, crs = src.read(1), src.transform, src.crs
    grid = (crs.to_string(), tuple(tf), cls.shape)
    if grid not in cache:  # the yearly maps of a zone share one grid, so WorldCover is read once per zone
        cache[grid] = (worldcover(crs, tf, cls.shape),
                       geometry_mask([transform_geom("EPSG:4326", crs, water)], out_shape=cls.shape, transform=tf,
                                     invert=True))
    wc, near = cache[grid]
    rows, cols = np.nonzero(cls == 1)
    x, y = Transformer.from_crs(crs, C.UTM_CRS, always_xy=True).transform(*(tf @ (cols + 0.5, rows + 0.5)))
    return pd.DataFrame({"sx": np.floor(x / 10).astype(np.int64), "sy": np.floor(y / 10).astype(np.int64),
                         "wc": wc[rows, cols], "near": near[rows, cols], "px_m2": abs(tf.a * tf.e)})


ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("maps", nargs="+", help="studio_style folders from export_maps.py (<maps>/<run>_<year>Q2/studio_style)")
ap.add_argument("--habitat", default=str(C.PROCESSED / "habitat_cells.csv"))
ap.add_argument("--kelpwatch", default=str(C.KELPWATCH_SBC), help="every station here has had kelp at least once")
ap.add_argument("--water", default=str(C.ROOT / "studio_upload" / "prediction_area_water.geojson"))
ap.add_argument("--out", required=True, help="CSV with one row per map")
a = ap.parse_args()

h = pd.read_csv(a.habitat)
habitat = cell_key(h.x.to_numpy(), h.y.to_numpy())
kw = xr.open_dataset(a.kelpwatch, engine="h5netcdf", mask_and_scale=False)  # as scripts/02 reads it
kx, ky = Transformer.from_crs("EPSG:4326", C.UTM_CRS, always_xy=True).transform(kw["longitude"].values,
                                                                                kw["latitude"].values)
kelpwatch = cell_key(kx, ky)  # Kelpwatch centres are multiples of 30 m in UTM 11N, as scripts/02 snaps them
print(f"{len(habitat):,} habitat cells, {len(kelpwatch):,} Kelpwatch stations "
      f"({np.isin(habitat, kelpwatch).mean():.1%} of the habitat cells among them)")
water = json.load(open(a.water))["features"][0]["geometry"]
rows, by_class, cache = [], [], {}
with rasterio.Env(**HTTP):
    for d in a.maps:
        tifs = sorted(Path(d).glob("kelp_*.tif"))
        if not tifs:
            sys.exit(f"no kelp_<EPSG>.tif in {d}")
        k = pd.concat([kelp_pixels(t, water, cache) for t in tifs]).drop_duplicates(["sx", "sy"])
        if k.px_m2.nunique() > 1:
            sys.exit(f"{d}: zone maps with different pixel sizes {sorted(k.px_m2.unique())}")
        km2 = k.px_m2.iloc[0] / 1e6 if len(k) else 0.0
        cell = cell_key((k.sx.to_numpy() + 0.5) * 10, (k.sy.to_numpy() + 0.5) * 10)
        wc, near = k.wc.to_numpy(), k.near.to_numpy()
        place = np.select([np.isin(cell, habitat), np.isin(cell, kelpwatch), wc == NONE, wc != WATER, near],
                          ["inside habitat", "other Kelpwatch cells", "no WorldCover value", "land",
                           "sea within 150 m of habitat"], "open water")
        tag = Path(d).parent.name
        rows.append({"map": tag, "kelp_km2": len(k) * km2,
                     **{f"{p}_km2": (place == p).sum() * km2 for p in PLACES}})
        land = pd.Series(wc[place == "land"]).value_counts()
        by_class.append(pd.Series(land.to_numpy() * km2, index=land.index, name=tag))
t = pd.DataFrame(rows).set_index("map")
pd.set_option("display.width", 220, "display.max_columns", 30)
print("\nKelp mapped (km2). 'inside habitat' is scripts/08's inside; the other five columns together are its outside.")
print(t.round(3).to_string())
print("\nKelp on land by WorldCover class (km2; 10 tree, 20 shrub, 30 grass, 40 crop, 50 built, 60 bare, 90 wetland)")
print(pd.DataFrame(by_class).fillna(0).round(3).sort_index(axis=1).to_string())
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
t.to_csv(a.out)
print("\nwrote", a.out)
