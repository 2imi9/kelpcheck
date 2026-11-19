"""Monthly and quarterly MUR SST anomalies next to the kelp habitat, per block and per stretch.

Input:  data/raw/mur/jplMURSST41mday_sbc_200206_202609.nc (MUR monthly means from NOAA CoastWatch ERDDAP),
        data/processed/habitat_cells.csv, data/interim/kelpwatch_sbc.nc
Output: data/processed/sst_monthly.csv     level (block or stretch), id, year, month, sst, clim, anom
        data/processed/sst_quarterly.csv   same, by Kelpwatch quarter (mean of the three monthly anomalies)
        outputs/figures/q3_sst_vs_canopy.png   first look at Q3, one panel per stretch

Anomaly = monthly SST minus that calendar month's mean over SST_BASELINE_YEARS.
"""

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import xarray as xr
from scipy.spatial import cKDTree

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from kelp import config as C

RADIUS_KM = 3.0  # MUR pixels within this distance of a block center are averaged
KM_PER_DEG_LAT = 111.32


def block_sst(sst, cells):
    """Monthly SST series per habitat block: mean of nearby always-ocean MUR pixels."""
    lat, lon = sst.latitude.values, sst.longitude.values
    lon2, lat2 = np.meshgrid(lon, lat)
    v = sst.values.reshape(sst.sizes["time"], -1)
    ocean = ~np.isnan(v).any(axis=0)  # skip pixels that are land or ever missing
    kx = KM_PER_DEG_LAT * np.cos(np.radians(34.4))
    pts = np.column_stack([lon2.ravel()[ocean] * kx, lat2.ravel()[ocean] * KM_PER_DEG_LAT])
    tree = cKDTree(pts)
    vo = v[:, ocean]
    blocks = cells.groupby("block_id").agg(lon=("lon", "mean"), lat=("lat", "mean"), stretch=("stretch", "first"))
    series = {}
    for b, r in blocks.iterrows():
        q = [r.lon * kx, r.lat * KM_PER_DEG_LAT]
        idx = tree.query_ball_point(q, RADIUS_KM)
        if not idx:
            idx = [tree.query(q)[1]]
        series[b] = vo[:, idx].mean(axis=1)
    out = pd.DataFrame(series, index=pd.to_datetime(sst.time.values))
    return out, blocks


def anomalies(wide):
    """wide: DataFrame (month timestamps x series). Returns long table with sst, clim, anom."""
    df = wide.stack().rename("sst").reset_index()
    df.columns = ["time", "id", "sst"]
    df["year"], df["month"] = df.time.dt.year, df.time.dt.month
    base = df[(df.year >= C.SST_BASELINE_YEARS[0]) & (df.year <= C.SST_BASELINE_YEARS[1])]
    clim = base.groupby(["id", "month"]).sst.mean().rename("clim")
    df = df.join(clim, on=["id", "month"])
    df["anom"] = df.sst - df.clim
    return df.drop(columns="time")


def quarterly(monthly):
    m = monthly.assign(quarter=(monthly.month - 1) // 3 + 1)
    g = m.groupby(["level", "id", "year", "quarter"])
    q = g.agg(sst=("sst", "mean"), clim=("clim", "mean"), anom=("anom", "mean"), n_months=("anom", "size")).reset_index()
    return q[q.n_months == 3].drop(columns="n_months")


def canopy_by_stretch(cells):
    ds = xr.open_dataset(C.KELPWATCH_SBC, engine="h5netcdf", mask_and_scale=False)
    col = pd.Series(np.arange(ds.sizes["station"]), index=ds["station"].values)
    rows = []
    for name, g in cells.groupby("stretch"):
        a = ds["area"].values[:, col[g.station].values].astype(float)
        missing = (a < 0).mean(axis=1)
        km2 = np.where(a >= 0, a, 0).sum(axis=1) / 1e6
        rows.append(pd.DataFrame({"stretch": name, "year": ds.year.values, "quarter": ds.quarter.values,
                                  "canopy_km2": np.where(missing <= 0.1, km2, np.nan), "missing_share": missing}))
    return pd.concat(rows)


def plot(q, canopy):
    names = list(C.STRETCHES)
    fig, axes = plt.subplots(len(names), 1, figsize=(12, 3.2 * len(names)), sharex=True)
    for ax, name in zip(axes, names):
        s = q[(q.level == "stretch") & (q.id == name)]
        t = s.year + (s.quarter - 0.5) / 4
        ax.bar(t, s.anom, width=0.24, color=np.where(s.anom > 0, "#c0392b", "#2c7fb8"))
        ax.axhline(0, color="k", lw=0.6)
        ax.set_ylabel("SST anomaly (°C)")
        ax2 = ax.twinx()
        c = canopy[(canopy.stretch == name) & (canopy.year >= 2002)]
        ax2.plot(c.year + (c.quarter - 0.5) / 4, c.canopy_km2, color="k", lw=1.2)
        ax2.set_ylabel("Kelpwatch canopy (km²)")
        ax.set_title(f"{name} stretch")
        ax.axvspan(C.YEARS[0], C.YEARS[1] + 1, color="0.92", zorder=-1)
    axes[-1].set_xlabel("year (shaded: study years)")
    fig.tight_layout()
    fig.savefig(C.OUTPUTS / "figures" / "q3_sst_vs_canopy.png", dpi=110)


def main(argv=None):
    if argv:
        raise SystemExit(f"this step takes no arguments, got {argv}")
    mur = xr.open_dataset(C.MUR_MONTHLY_RAW, engine="scipy")
    cells = pd.read_csv(C.PROCESSED / "habitat_cells.csv")
    blk, blocks = block_sst(mur["sst"], cells)
    stretch = blk.T.groupby(blocks.stretch).mean().T
    monthly = pd.concat([anomalies(blk).assign(level="block"), anomalies(stretch).assign(level="stretch")])
    monthly = monthly[["level", "id", "year", "month", "sst", "clim", "anom"]]
    q = quarterly(monthly)
    monthly.to_csv(C.PROCESSED / "sst_monthly.csv", index=False, float_format="%.3f")
    q.to_csv(C.PROCESSED / "sst_quarterly.csv", index=False, float_format="%.3f")
    canopy = canopy_by_stretch(cells)
    canopy.to_csv(C.PROCESSED / "canopy_by_stretch.csv", index=False, float_format="%.4f")
    plot(q, canopy)

    s = q[q.level == "stretch"]
    print(f"blocks: {len(blocks)}, months: {blk.shape[0]} ({blk.index[0]:%Y-%m} to {blk.index[-1]:%Y-%m})")
    print("largest quarterly anomalies (stretch mean):")
    print(s.sort_values("anom", ascending=False).head(6).to_string(index=False))
    # First look only: correlation of quarterly anomaly with canopy, study years, same quarter.
    m = s.rename(columns={"id": "stretch"}).merge(canopy, on=["stretch", "year", "quarter"])
    m = m[(m.year >= C.YEARS[0]) & (m.year <= C.YEARS[1])]
    print("\nSpearman r, quarterly SST anomaly vs canopy area, 2016-2024 (no lag, first look):")
    print(m.groupby("stretch")[["anom", "canopy_km2"]].corr(method="spearman").xs("anom", level=1)["canopy_km2"].round(2))


if __name__ == "__main__":
    main()
