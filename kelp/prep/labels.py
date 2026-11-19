"""Turn Kelpwatch quarters into OlmoEarth Studio label GeoJSON, and a per-cell table for local scoring.

Input:  data/interim/kelpwatch_sbc.nc, data/processed/habitat_cells.csv
Output: data/processed/studio_labels_base.geojson   train + val + test_unseen, for the base model upload
        data/processed/labels_holdout.geojson       test_seen + test_far, scored locally only
        data/processed/labels_pools.geojson         pool_seen + pool_unseen, for the Q2c label test
        data/processed/labels_cells.nc              every habitat cell x quarter with its label code
        outputs/label_counts.csv

Each GeoJSON feature is one class ("present" or "absent") in one ~1 km block in one quarter: a MultiPolygon
made of that block's 30 m Kelpwatch squares. Excluded (0 < fraction < 0.2) and missing cells are left out,
so Studio sees them as unlabeled. The `task` field (block + quarter) groups features into one Studio task.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
import xarray as xr
from pyproj import Transformer
from shapely.geometry import mapping

from kelp import config as C

TO_WGS = Transformer.from_crs(C.UTM_CRS, "EPSG:4326", always_xy=True)
PRESENT, ABSENT, EXCLUDED, MISSING = 1, 0, -1, -2
QUARTER_START = {1: "01-01", 2: "04-01", 3: "07-01", 4: "10-01"}
QUARTER_END = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
FILES = {
    "studio_labels_base.geojson": ["train", "val", "test_unseen"],
    "labels_holdout.geojson": ["test_seen", "test_far"],
    "labels_pools.geojson": ["pool_seen", "pool_unseen"],
}


def label_codes(area):
    """Kelpwatch canopy area (m^2 per 900 m^2 pixel, -1 missing) to label codes."""
    frac = area / C.PIXEL_AREA_M2
    code = np.full(area.shape, EXCLUDED, dtype=np.int8)
    code[frac >= C.PRESENT_MIN_FRACTION] = PRESENT
    code[area == 0] = ABSENT
    code[area < 0] = MISSING
    return code


def load():
    ds = xr.open_dataset(C.KELPWATCH_SBC, engine="h5netcdf", mask_and_scale=False)
    cells = pd.read_csv(C.PROCESSED / "habitat_cells.csv")
    years = ds["year"].values
    sel = (years >= C.YEARS[0]) & (years <= C.YEARS[1])
    col = pd.Series(np.arange(ds.sizes["station"]), index=ds["station"].values)[cells.station].values
    area = ds["area"].values[sel][:, col]
    yq = list(zip(years[sel].tolist(), ds["quarter"].values[sel].tolist()))
    return cells, area, yq


def squares(x, y):
    h = C.PIXEL_M / 2
    return shapely.box(x - h, y - h, x + h, y + h)


def to_wgs(geom):
    g = shapely.transform(geom, lambda xy: np.column_stack(TO_WGS.transform(xy[:, 0], xy[:, 1])))
    # RFC 7946: exterior rings counterclockwise, holes clockwise (GEOS union returns the reverse).
    return shapely.orient_polygons(shapely.set_precision(g, 1e-7), exterior_cw=False)


def features(cells, code, area, yq, roles):
    out = []
    sub = cells[cells.role.isin(roles)]
    boxes = squares(cells.x.to_numpy(), cells.y.to_numpy())
    for block_id, g in sub.groupby("block_id"):
        idx = g.index.to_numpy()
        role, stretch = g.role.iat[0], g.stretch.iat[0]
        for t, (year, q) in enumerate(yq):
            for cls, name in ((PRESENT, "present"), (ABSENT, "absent")):
                m = idx[code[t, idx] == cls]
                if m.size == 0:
                    continue
                geom = to_wgs(shapely.union_all(boxes[m]))
                if geom.geom_type == "Polygon":
                    geom = shapely.MultiPolygon([geom])
                props = {
                    "kelp": name,
                    # Numeric copy of the class: a per-pixel regression on it estimates P(kelp).
                    "kelp_value": float(cls == PRESENT),
                    "start_date": f"{year}-{QUARTER_START[q]}",
                    "end_date": f"{year}-{QUARTER_END[q]}",
                    "task": f"{block_id}_{year}Q{q}",
                    "oe_split": C.OE_SPLIT.get(role),
                    "role": role,
                    "stretch": stretch,
                    "block_id": block_id,
                    "year": year,
                    "quarter": q,
                    "n_cells": int(m.size),
                    "mean_fraction": round(float(area[t, m].mean() / C.PIXEL_AREA_M2), 3),
                }
                if props["oe_split"] is None:
                    del props["oe_split"]
                out.append({"type": "Feature", "geometry": mapping(geom), "properties": props})
    return out


def save_cells(cells, code, area, yq):
    ds = xr.Dataset(
        {
            "area": (("time", "cell"), area, {"units": "m^2 canopy per 900 m^2 pixel", "missing": -1}),
            "label": (("time", "cell"), code, {"codes": "1 present, 0 absent, -1 excluded, -2 missing"}),
        },
        coords={
            "year": ("time", [y for y, _ in yq]),
            "quarter": ("time", [q for _, q in yq]),
            **{c: ("cell", cells[c].to_numpy()) for c in ["station", "lon", "lat", "x", "y", "block_id", "stretch", "role"]},
        },
    )
    ds.to_netcdf(C.PROCESSED / "labels_cells.nc", engine="h5netcdf")


def main(argv=None):
    if argv:
        raise SystemExit(f"this step takes no arguments, got {argv}")
    cells, area, yq = load()
    code = label_codes(area)
    save_cells(cells, code, area, yq)

    rows = []
    for fname, roles in FILES.items():
        feats = features(cells, code, area, yq, roles)
        path = C.PROCESSED / fname
        path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
        props = pd.DataFrame([f["properties"] for f in feats])
        nverts = sum(len(shapely.get_coordinates(shapely.geometry.shape(f["geometry"]))) for f in feats)
        print(f"{fname}: {len(feats):,} features, {props.task.nunique():,} tasks, "
              f"{nverts:,} vertices, {path.stat().st_size / 1e6:.1f} MB")
        for (role, kelp), g in props.groupby(["role", "kelp"]):
            rows.append({"file": fname, "role": role, "kelp": kelp, "features": len(g),
                         "tasks": g.task.nunique(), "cell_quarters": int(g.n_cells.sum())})
    counts = pd.DataFrame(rows)
    C.OUTPUTS.mkdir(parents=True, exist_ok=True)
    counts.to_csv(C.OUTPUTS / "label_counts.csv", index=False)
    print(counts.to_string(index=False))


if __name__ == "__main__":
    main()
