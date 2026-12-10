"""Build a small Zarr cube for the zarr-sql-views viewer (README figure only, not an analysis).

Quarterly MUR SST anomaly and Kelpwatch canopy area over the Santa Barbara Channel, both on
MUR's 0.01 degree grid, 2002 Q3 to 2026 Q3.

- Land: MUR's own mask (2 = land). MUR fills the Channel Islands with SST; the mask removes them.
- SST anomaly as kelp/prep/sst.py defines it: monthly SST minus that calendar month's mean over
  2003 to 2024 (kelp/config.py SST_BASELINE_YEARS), then the mean of a quarter's three months.
  Here per MUR pixel; kelp/prep/sst.py averages pixels near each habitat block first.
- sst_kelp, for display only: the SST anomaly, with each quarter's kelp cells (canopy above 0) set to 100 + ha.
- Kelp canopy: Kelpwatch area per 30 m station, summed per 0.01 degree cell, in hectares. A cell
  is missing in a quarter when more than 10% of its stations are missing (negative area), the
  rule canopy_by_stretch in kelp/prep/sst.py uses per stretch. Cells with no station are missing.

Usage: python make_cube.py <out.zarr>   (needs numpy, scipy, h5py and zarr 3)
"""

import sys
import warnings
from pathlib import Path

import h5py
import numpy as np
import zarr
from scipy.io import netcdf_file

ROOT = Path(__file__).resolve().parents[5]  # repository root
MUR = ROOT / "data/raw/mur/jplMURSST41mday_sbc_200206_202609.nc"
KELPWATCH = ROOT / "data/interim/kelpwatch_sbc.nc"
BASELINE = (2003, 2024)
MAX_MISSING = 0.10
FIRST, LAST = (2002, 3), (2026, 3)


def read_mur():
    f = netcdf_file(MUR, "r", mmap=False)
    sst = f.variables["sst"].data.astype("f8")
    sst[sst == -999.0] = np.nan
    sst[f.variables["mask"].data == 2] = np.nan  # MUR fills the Channel Islands; its mask marks them land
    days = (f.variables["time"].data.astype("f8") / 86400).astype("i8")
    date = np.datetime64("1970-01-01") + days.astype("timedelta64[D]")
    year = date.astype("datetime64[Y]").astype(int) + 1970
    month = date.astype("datetime64[M]").astype(int) % 12 + 1
    lat_src = f.variables["latitude"].data.astype("f8")
    lon_src = f.variables["longitude"].data.astype("f8")
    lat = np.round(round(lat_src[0], 2) + 0.01 * np.arange(lat_src.size), 2)
    lon = np.round(round(lon_src[0], 2) + 0.01 * np.arange(lon_src.size), 2)
    assert np.abs(lat - lat_src).max() < 1e-3 and np.abs(lon - lon_src).max() < 1e-3
    return sst, year, month, lat, lon


def quarters():
    out, (y, q) = [], FIRST
    while (y, q) <= LAST:
        out.append((y, q))
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)
    return out


def sst_anomaly(sst, year, month, qs):
    base = (year >= BASELINE[0]) & (year <= BASELINE[1])
    clim = np.stack([np.nanmean(sst[base & (month == m)], axis=0) for m in range(1, 13)])
    anom = sst - clim[month - 1]
    quarter = (month - 1) // 3 + 1
    out = np.full((len(qs),) + sst.shape[1:], np.nan)
    short = []
    for i, (y, q) in enumerate(qs):
        sel = (year == y) & (quarter == q)
        assert sel.sum() >= 2, (y, q, sel.sum())
        if sel.sum() < 3:
            short.append(f"{y}Q{q} ({sel.sum()} months)")
        out[i] = anom[sel].mean(axis=0)  # a pixel missing in any month stays missing (land)
    return out, short


def kelp_canopy(qs, lat, lon):
    with h5py.File(KELPWATCH, "r") as f:
        area = f["area"][:]  # (quarter, station), m^2 per 900 m^2 pixel; negative = missing
        kw_year, kw_quarter = f["year"][:], f["quarter"][:]
        slat, slon = f["latitude"][:], f["longitude"][:]
    iy = np.rint((slat - lat[0]) / 0.01).astype(int)
    ix = np.rint((slon - lon[0]) / 0.01).astype(int)
    inside = (iy >= 0) & (iy < lat.size) & (ix >= 0) & (ix < lon.size)
    cell = iy[inside] * lon.size + ix[inside]
    n_cells = lat.size * lon.size
    stations = np.bincount(cell, minlength=n_cells)
    row = {(int(y), int(q)): i for i, (y, q) in enumerate(zip(kw_year, kw_quarter))}
    out = np.full((len(qs), lat.size, lon.size), np.nan)
    for i, yq in enumerate(qs):
        a = area[row[yq], inside].astype("f8")
        missing = np.bincount(cell, weights=(a < 0).astype("f8"), minlength=n_cells)
        total = np.bincount(cell, weights=np.where(a >= 0, a, 0.0), minlength=n_cells) / 1e4
        ok = (stations > 0) & (missing <= MAX_MISSING * stations)
        out[i] = np.where(ok, total, np.nan).reshape(lat.size, lon.size)
    return out, int(inside.sum()), int((stations > 0).sum())


def main():
    warnings.filterwarnings("ignore", "Mean of empty slice")
    out_path = Path(sys.argv[1])
    sst, year, month, lat, lon = read_mur()
    qs = quarters()
    anom, short = sst_anomaly(sst, year, month, qs)
    kelp, n_stations, n_cells = kelp_canopy(qs, lat, lon)
    years = np.array([y + (q - 1) / 4 for y, q in qs], dtype="f8")  # Q1 = .00, Q2 = .25, Q3 = .50, Q4 = .75

    root = zarr.open_group(out_path, mode="w", zarr_format=3)
    root.attrs.update(
        title="Santa Barbara Channel: quarterly SST anomaly and kelp canopy, 2002 Q3 to 2026 Q3",
        source="NASA JPL MUR SST v4.1 monthly (NOAA CoastWatch ERDDAP); Kelpwatch (Bell et al. 2023)",
    )

    def put(name, data, dims, attrs):
        a = root.create_array(
            name, shape=data.shape, chunks=data.shape, dtype=data.dtype,
            compressors=None, dimension_names=dims, fill_value=np.nan,
        )
        a[...] = data
        a.attrs.update(attrs)

    put("time", years, ["time"], {"units": "quarter year", "long_name": "Year and quarter (Q1 = .00, Q4 = .75)"})
    put("latitude", lat, ["latitude"], {"units": "degrees_north", "standard_name": "latitude"})
    put("longitude", lon, ["longitude"], {"units": "degrees_east", "standard_name": "longitude"})
    put("sst_anomaly", anom.astype("f4"), ["time", "latitude", "longitude"],
        {"units": "degree_Celsius", "long_name": "SST anomaly, quarterly (MUR; 2003 to 2024 months)"})
    put("kelp_canopy", kelp.astype("f4"), ["time", "latitude", "longitude"],
        {"units": "ha", "long_name": "Kelp canopy area per 0.01 degree cell (Kelpwatch)"})
    shown = np.where(np.nan_to_num(kelp) > 0, 100 + kelp, anom)  # display only: kelp cells as 100 + ha
    put("sst_kelp", shown.astype("f4"), ["time", "latitude", "longitude"],
        {"units": "degree_Celsius", "long_name": "SST anomaly, with kelp canopy cells as 100 + ha (display)"})
    zarr.consolidate_metadata(out_path)

    warm = [f"{y}Q{q} {np.nanmean(a):+.2f}" for (y, q), a in zip(qs, anom) if np.nanmean(a) > 1.0]
    total = np.nansum(kelp, axis=(1, 2))
    print("quarters with fewer than 3 MUR months:", short or "none")
    print(f"quarters {len(qs)}, grid {lat.size} x {lon.size}, stations {n_stations} in {n_cells} cells")
    print(f"SST anomaly range {np.nanmin(anom):+.2f} to {np.nanmax(anom):+.2f} C; Channel-mean quarters above +1 C: {warm}")
    print(f"kelp canopy per cell max {np.nanmax(kelp):.1f} ha; Channel total min {total.min():.0f} ha, max {total.max():.0f} ha")


if __name__ == "__main__":
    main()
