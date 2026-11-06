"""Write the Studio upload files in the same layout as OlmoEarth's sample files.

Input:  data/processed/studio_labels_base.geojson, data/processed/labels_cells.nc
Output: studio_upload/kelp_labels.geojson   30 m label squares merged per block and quarter (MultiPolygon)
        studio_upload/kelp_labels.csv       one point per labeled 30 m cell center (CSV takes points only)

Fields follow the sample: task_name, observation_time (ISO, UTC), then the label fields.
observation_time is the first day of the quarter and observation_end_time the last, both at noon UTC:
midnight UTC on 1 January is still 31 December in California, and Studio's preview then picked the
wrong year. oe_split pins each label to train, val or test.

Studio's "state" mode pairs every label with one fixed calendar window (the label date only picks the
year), so one model can match only one quarter. `--quarter 2` writes kelp_labels_Q2.* with that quarter only.
"""

import argparse

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

OUT = C.ROOT / "studio_upload"
QUARTER_START = {1: "01-01", 2: "04-01", 3: "07-01", 4: "10-01"}
QUARTER_END = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
UPLOAD_ROLES = {"train": "train", "val": "val", "test_unseen": "test"}


def times(year, q):
    return f"{year}-{QUARTER_START[q]}T12:00:00Z", f"{year}-{QUARTER_END[q]}T12:00:00Z"


def geojson(quarter, suffix):
    src = json.loads((C.PROCESSED / "studio_labels_base.geojson").read_text())
    feats = []
    for f in src["features"]:
        p = f["properties"]
        if quarter and p["quarter"] != quarter:
            continue
        start, end = times(p["year"], p["quarter"])
        props = {
            "task_name": p["task"],
            "observation_time": start,
            "observation_end_time": end,
            "kelp": p["kelp"],
            "kelp_value": p["kelp_value"],
            "oe_split": p["oe_split"],
        }
        feats.append({"type": "Feature", "properties": props, "geometry": f["geometry"]})
    path = OUT / f"kelp_labels{suffix}.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    return path, feats


def csv(quarter, suffix):
    ds = xr.open_dataset(C.PROCESSED / "labels_cells.nc", engine="h5netcdf")
    label = ds["label"].values  # (time, cell): 1 present, 0 absent, -1 excluded, -2 missing
    role = ds["role"].values
    keep_cell = np.isin(role, list(UPLOAD_ROLES))
    rows = []
    for t, (year, q) in enumerate(zip(ds["year"].values.tolist(), ds["quarter"].values.tolist())):
        if quarter and q != quarter:
            continue
        m = keep_cell & ((label[t] == 1) | (label[t] == 0))
        start, end = times(year, q)
        rows.append(pd.DataFrame({
            "latitude": np.round(ds["lat"].values[m], 7),
            "longitude": np.round(ds["lon"].values[m], 7),
            "task_name": [f"{b}_{year}Q{q}" for b in ds["block_id"].values[m]],
            "observation_time": start,
            "observation_end_time": end,
            "kelp": np.where(label[t][m] == 1, "present", "absent"),
            "kelp_value": (label[t][m] == 1).astype(float),
            "oe_split": [UPLOAD_ROLES[r] for r in role[m]],
        }))
    df = pd.concat(rows, ignore_index=True)
    path = OUT / f"kelp_labels{suffix}.csv"
    df.to_csv(path, index=False)
    return path, df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", type=int, choices=[1, 2, 3, 4], help="keep only this quarter")
    args = ap.parse_args()
    suffix = f"_Q{args.quarter}" if args.quarter else ""
    OUT.mkdir(exist_ok=True)
    gpath, feats = geojson(args.quarter, suffix)
    cpath, df = csv(args.quarter, suffix)
    print(f"{gpath.name}: {len(feats):,} features, {gpath.stat().st_size / 1e6:.1f} MB")
    print(f"{cpath.name}: {len(df):,} points, {cpath.stat().st_size / 1e6:.1f} MB")
    print(df.groupby(["oe_split", "kelp"]).size().to_string())
