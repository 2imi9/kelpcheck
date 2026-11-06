"""Put the Planet Dove September kelp maps (3 m, Zenodo 17644635) on the 30 m Kelpwatch grid and compare.

Input:  data/raw/planet/YYYY_09_PlanetDove_KelpPolygon.zip (2017-2024), data/processed/labels_cells.nc
Output: data/processed/planet_on_kelpwatch_grid.nc   Planet kelp and surveyed fraction per habitat cell, per year
        outputs/planet_vs_kelpwatch.csv              agreement with the Kelpwatch July-September quarter

Planet is a September composite and Kelpwatch Q3 is a July-September mean, so some disagreement is timing.
Planet is also model-derived: treat agreement as a check between two products, not as accuracy.
"""

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

YEARS = range(2017, 2025)
FULLY_SURVEYED = 0.99  # a cell counts only if Planet surveyed at least this share of it


def read_layer(year, layer, bbox):
    z = C.RAW / "planet" / f"{year}_09_PlanetDove_KelpPolygon.zip"
    path = f"/vsizip/{z}/{year}_09_California_KelpCanopy_{layer}.shp"
    b = (bbox["lon_min"], bbox["lat_min"], bbox["lon_max"], bbox["lat_max"])
    gdf = gpd.read_file(path, bbox=b, engine="pyogrio")
    # The surveyed layer is one invalid polygon with ~1.5M vertices for the whole state.
    # Clip before anything else; repair happens later on small pieces.
    geom = shapely.clip_by_rect(gdf.geometry.values, *b)
    return gpd.GeoSeries(geom, crs=gdf.crs).to_crs(C.UTM_CRS).values


def overlap_area(cells, polys):
    """Area of each cell covered by the union of polys (polys may not overlap each other)."""
    polys = shapely.make_valid(polys[~shapely.is_empty(polys)])
    tree = shapely.STRtree(polys)
    ci, pi = tree.query(cells, predicate="intersects")
    a = shapely.area(shapely.intersection(cells[ci], polys[pi]))
    return np.bincount(ci, weights=a, minlength=len(cells))


def overlap_area_by_block(cells, blocks, big):
    """Same as overlap_area for one huge polygon: cut it into one piece per block first."""
    big = shapely.union_all(big[~shapely.is_empty(big)])
    out = np.zeros(len(cells))
    for b in np.unique(blocks):
        m = np.flatnonzero(blocks == b)
        x0, y0, x1, y1 = shapely.total_bounds(cells[m])
        piece = shapely.make_valid(shapely.clip_by_rect(big, x0 - 1, y0 - 1, x1 + 1, y1 + 1))
        out[m] = shapely.area(shapely.intersection(cells[m], piece))
    return out


def cell_squares(x, y, shift=0.0):
    h = C.PIXEL_M / 2
    return shapely.box(x - h + shift, y - h + shift, x + h + shift, y + h + shift)


def compare(kw_area, planet_frac, surveyed):
    """Agreement between Kelpwatch Q3 and Planet September on fully surveyed cells with a Kelpwatch value."""
    ok = (surveyed >= FULLY_SURVEYED) & (kw_area >= 0)
    kw = kw_area[ok] / C.PIXEL_AREA_M2
    pl = planet_frac[ok]
    r = np.corrcoef(kw, pl)[0, 1] if ok.sum() > 2 and kw.std() > 0 and pl.std() > 0 else np.nan
    # Planet is a 3 m footprint (kelp or not), Kelpwatch is fractional cover, so where both see kelp
    # Planet fills most of the cell. These two numbers show that gap and Kelpwatch's sparse-canopy misses.
    both = (kw > 0) & (pl > 0)
    diag = {"median_kw_frac_where_both": float(np.median(kw[both])) if both.any() else np.nan,
            "median_planet_frac_where_both": float(np.median(pl[both])) if both.any() else np.nan,
            "kw_zero_planet_present": int(((kw == 0) & (pl >= C.PRESENT_MIN_FRACTION)).sum())}
    # Same label rules as training: present >= 0.2, absent = 0, in-between excluded.
    kw_lab = np.where(kw >= C.PRESENT_MIN_FRACTION, 1, np.where(kw == 0, 0, -1))
    pl_lab = np.where(pl >= C.PRESENT_MIN_FRACTION, 1, np.where(pl == 0, 0, -1))
    both = (kw_lab >= 0) & (pl_lab >= 0)
    tp = int(((kw_lab == 1) & (pl_lab == 1) & both).sum())
    fp = int(((kw_lab == 1) & (pl_lab == 0) & both).sum())
    fn = int(((kw_lab == 0) & (pl_lab == 1) & both).sum())
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else np.nan
    return {"cells": int(ok.sum()), "pearson_r": r, "kw_area_km2": kw.sum() * 900 / 1e6,
            "planet_area_km2": pl.sum() * 900 / 1e6, "f1_planet_as_ref": f1, "tp": tp, "fp": fp, "fn": fn, **diag}


if __name__ == "__main__":
    lab = xr.open_dataset(C.PROCESSED / "labels_cells.nc", engine="h5netcdf")
    x, y = lab.x.values, lab.y.values
    shifts = {"center": 0.0, "corner_+15m": 15.0, "corner_-15m": -15.0}
    kelp = {s: np.zeros((len(YEARS), x.size)) for s in shifts}
    surveyed = np.zeros((len(YEARS), x.size))
    rows = []
    for i, year in enumerate(YEARS):
        kelp_polys = read_layer(year, "KelpPresence", C.SBC_BBOX)
        surv_polys = read_layer(year, "AreaSurveyed", C.SBC_BBOX)
        surveyed[i] = overlap_area_by_block(cell_squares(x, y), lab.block_id.values, surv_polys) / C.PIXEL_AREA_M2
        t = int(np.flatnonzero((lab.year.values == year) & (lab.quarter.values == 3))[0])
        for s, d in shifts.items():
            kelp[s][i] = overlap_area(cell_squares(x, y, d), kelp_polys) / C.PIXEL_AREA_M2
            for stretch in ("all", "west", "middle", "east"):
                m = slice(None) if stretch == "all" else (lab.stretch.values == stretch)
                res = compare(lab.area.values[t][m], kelp[s][i][m], surveyed[i][m])
                rows.append({"year": year, "grid": s, "stretch": stretch, **res})
        print(f"{year}: {len(kelp_polys):,} kelp polygons in box, "
              f"{(surveyed[i] >= FULLY_SURVEYED).mean():.0%} of habitat cells fully surveyed")

    out = xr.Dataset(
        {"planet_fraction": (("year", "cell"), kelp["center"]), "surveyed_fraction": (("year", "cell"), surveyed)},
        coords={"year": list(YEARS), "station": ("cell", lab.station.values)},
        attrs={"source": "Planet Dove kelp canopy polygons, Zenodo 17644635 (Cavanaugh et al.)"},
    )
    out.to_netcdf(C.PROCESSED / "planet_on_kelpwatch_grid.nc", engine="h5netcdf")
    df = pd.DataFrame(rows)
    df.to_csv(C.OUTPUTS / "planet_vs_kelpwatch.csv", index=False)
    print("\nGrid convention check (all stretches, mean over years):")
    print(df[df.stretch == "all"].groupby("grid")[["pearson_r", "f1_planet_as_ref"]].mean().round(3))
    print("\nCenter grid, per year (all stretches):")
    print(df[(df.stretch == "all") & (df.grid == "center")].drop(columns=["grid", "stretch"]).round(3).to_string(index=False))
    print("\nCenter grid, by stretch (mean over years):")
    print(df[(df.grid == "center") & (df.stretch != "all")].groupby("stretch")[["pearson_r", "f1_planet_as_ref", "kw_area_km2", "planet_area_km2"]].mean().round(3))
