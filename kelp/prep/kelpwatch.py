"""Cut the Santa Barbara Channel out of the full Kelpwatch NetCDF and describe it.

Input:  data/raw/kelpwatch/LandsatKelpBiomass_2026_Q3_withmetadata.nc (2.45 GB, whole West Coast)
Output: data/interim/kelpwatch_sbc.nc (Channel stations only, all quarters)

The full file can be deleted after this runs; KELPWATCH_URL and KELPWATCH_SHA1 in kelp/config.py
let anyone fetch the exact same file again.
"""

import hashlib
import sys

import h5py
import numpy as np
import xarray as xr

from kelp import config as C

VARS = ["area", "area_se", "biomass", "biomass_se", "passes", "passes5", "passes7", "passes8"]


def sha1(path, block=1 << 24):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(block):
            h.update(chunk)
    return h.hexdigest()


def subset(src, dst, bbox):
    with h5py.File(src, "r") as f:
        lat = f["latitude"][:]
        lon = f["longitude"][:]
        keep = np.flatnonzero(
            (lon >= bbox["lon_min"]) & (lon <= bbox["lon_max"]) & (lat >= bbox["lat_min"]) & (lat <= bbox["lat_max"])
        )
        print(f"{keep.size:,} of {lat.size:,} stations fall inside the Channel box")

        data = {}
        for name in VARS:
            ds = f[name]
            arr = ds[:, keep]
            fill = ds.attrs.get("_FillValue")
            attrs = {k: (v.decode() if isinstance(v, bytes) else v) for k, v in ds.attrs.items()
                     if k in ("units", "long_name", "comment")}
            data[name] = xr.Variable(("time", "station"), arr, attrs=attrs,
                                     encoding={"_FillValue": None if fill is None else fill[0], "zlib": True})

        out = xr.Dataset(
            data,
            coords={
                "time": ("time", f["time"][:].astype("int64"), {"units": "days since 1970-01-01"}),
                "year": ("time", f["year"][:]),
                "quarter": ("time", f["quarter"][:]),
                "station": ("station", keep),  # index into the full West Coast file
                "latitude": ("station", lat[keep]),
                "longitude": ("station", lon[keep]),
            },
            attrs={
                "source": f"Kelpwatch knb-lter-sbc.74 revision {C.KELPWATCH_REVISION}, doi:{C.KELPWATCH_DOI}",
                "subset_bbox": str(bbox),
                "missing_value_note": "-1 means no usable Landsat estimate that quarter",
            },
        )
    out = xr.decode_cf(out, mask_and_scale=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.to_netcdf(dst, engine="h5netcdf")
    return out


def describe(ds):
    area = ds["area"].values
    t = ds["time"].values
    yq = list(zip(ds["year"].values.tolist(), ds["quarter"].values.tolist()))
    print(f"quarters: {len(yq)} from {yq[0][0]} Q{yq[0][1]} to {yq[-1][0]} Q{yq[-1][1]}")
    print(f"time values (first, last): {t[0]}, {t[-1]}")
    valid = area >= 0
    print(f"missing cell-quarters: {100 * (~valid).mean():.1f}%")
    print(f"area range where valid: {area[valid].min()} to {area[valid].max()} m^2 per 900 m^2 pixel")
    ever = (area > 0).any(axis=0)
    print(f"stations ever > 0: {ever.sum():,} of {ever.size:,}")
    sel = (ds["year"].values >= C.YEARS[0]) & (ds["year"].values <= C.YEARS[1])
    a = area[sel]
    frac = np.where(a >= 0, a / C.PIXEL_AREA_M2, np.nan)
    print(f"{C.YEARS[0]}-{C.YEARS[1]}: {sel.sum()} quarters")
    print(f"  present (>= {C.PRESENT_MIN_FRACTION}): {(frac >= C.PRESENT_MIN_FRACTION).sum():,} cell-quarters")
    print(f"  excluded (0 < f < {C.PRESENT_MIN_FRACTION}): {((frac > 0) & (frac < C.PRESENT_MIN_FRACTION)).sum():,}")
    print(f"  zero: {(frac == 0).sum():,}   missing: {np.isnan(frac).sum():,}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if set(argv) - {"--check"}:
        raise SystemExit(f"this step takes only --check, got {argv}")
    if "--check" in argv:
        got = sha1(C.KELPWATCH_RAW)
        print("sha1 ok" if got == C.KELPWATCH_SHA1 else f"sha1 MISMATCH: {got}")
    ds = subset(C.KELPWATCH_RAW, C.KELPWATCH_SBC, C.SBC_BBOX)
    describe(ds)
    print(f"wrote {C.KELPWATCH_SBC}")


if __name__ == "__main__":
    main()
