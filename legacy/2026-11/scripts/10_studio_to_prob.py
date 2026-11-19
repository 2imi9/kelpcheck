"""Turn a Studio prediction into the maps olmoearth-inferencex reads: P(kelp) per zone, plus Kelpwatch as reference.

Input:  the Studio download (.zip, folder or files), as for scripts/08_score_predictions.py
Output: data/processed/predictions/<name>_<year>Q<q>_maps/
            prob_<epsg>.tif            float32 P(kelp) per 10 m pixel, NaN where Studio wrote nothing
            truth_<epsg>.tif           uint8 Kelpwatch label on the same grid: 0 absent, 1 present, 255 elsewhere
            truth_heldout_<epsg>.tif   the same, with the train and val cells set to 255
            prob_heldout_<epsg>.tif    P(kelp) only where truth_heldout has a label (what scripts/11_inferencex.py reads)

    .venv/bin/python scripts/10_studio_to_prob.py ~/Downloads/<prediction>.zip --year 2024 --name tiny_q2_p4
    .venv/bin/python scripts/11_inferencex.py tiny_q2_p4_2024Q2

P(kelp) = (score - 1) / 254 where band 1 says present, and 1 - that where it says absent (the package's "binary
score in [0, 1] decided at 0.5"). A pixel takes the label of the 30 m cell its centre falls in; cells that are
sparse (0 < fraction < 0.2) or missing are 255. --patch 3 makes the package's windows 30 m, the cell size, though
they do not line up with the cells exactly (the 10 m grid starts at a multiple of 10 and the cells at 15).
"""

import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.rasters import load, raster_paths

spec = importlib.util.spec_from_file_location("score", Path(__file__).with_name("08_score_predictions.py"))
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("paths", nargs="+")
parser.add_argument("--year", type=int, required=True)
parser.add_argument("--quarter", type=int, default=2)
parser.add_argument("--name", default="studio")
parser.add_argument("--present-value", type=int, default=1)
parser.add_argument("--absent-value", type=int, default=0)
parser.add_argument("--prob-scale", type=float, default=254)
parser.add_argument("--prob-offset", type=float, default=1)
args = parser.parse_args()

cells = score.load_cells(args.year, args.quarter)
key = lambda x, y: np.floor((x + 15) / 30).astype(np.int64) * 10_000_000 + np.floor((y + 15) / 30).astype(np.int64)
order = np.argsort(key(cells.x.to_numpy(), cells.y.to_numpy()))
keys = key(cells.x.to_numpy(), cells.y.to_numpy())[order]
label = cells.label.to_numpy().astype(np.int16)[order]
held = ~cells.role.isin(["train", "val"]).to_numpy()[order]

out = C.PROCESSED / "predictions" / f"{args.name}_{args.year}Q{args.quarter}_maps"
out.mkdir(parents=True, exist_ok=True)
for g in load(raster_paths(args.paths)):
    cls, sc = g.data[0].astype(float), g.data[1].astype(float)
    nodata = g.nodata[0]
    present, absent = cls == args.present_value, cls == args.absent_value
    p = np.clip((sc - args.prob_offset) / args.prob_scale, 0, 1)
    prob = np.where(present, p, np.where(absent, 1 - p, np.nan)).astype("float32")
    if nodata is not None and nodata not in (args.present_value, args.absent_value):
        prob[cls == nodata] = np.nan

    rows, cols = np.indices(prob.shape)
    px, py = g.transform @ (cols.ravel() + 0.5, rows.ravel() + 0.5)
    ux, uy = Transformer.from_crs(g.crs, C.UTM_CRS, always_xy=True).transform(px, py)
    k = key(ux, uy)
    i = np.clip(np.searchsorted(keys, k), 0, keys.size - 1)
    hit = keys[i] == k
    lab = np.where(hit & np.isin(label[i], [0, 1]), label[i], 255).astype("uint8").reshape(prob.shape)
    lab_held = np.where(hit & held[i], lab.ravel(), 255).astype("uint8").reshape(prob.shape)

    epsg = g.crs.split(":")[-1]
    meta = dict(driver="GTiff", width=prob.shape[1], height=prob.shape[0], count=1, crs=g.crs, transform=g.transform,
                compress="deflate")
    with rasterio.open(out / f"prob_{epsg}.tif", "w", dtype="float32", nodata=np.nan, **meta) as dst:
        dst.write(prob, 1)
    # The population scripts/11_inferencex.py samples from: held-out pixels Kelpwatch can judge. Fixed here, before
    # any label is read, so that every rate and zone is about those pixels and no sampled window is unjudgeable.
    with rasterio.open(out / f"prob_heldout_{epsg}.tif", "w", dtype="float32", nodata=np.nan, **meta) as dst:
        dst.write(np.where(lab_held == 255, np.nan, prob).astype("float32"), 1)
    for name, arr in [("truth", lab), ("truth_heldout", lab_held)]:
        with rasterio.open(out / f"{name}_{epsg}.tif", "w", dtype="uint8", nodata=255, **meta) as dst:
            dst.write(arr, 1)
    print(f"{epsg}: {np.isfinite(prob).sum():,} predicted px, kelp {(prob >= 0.5).sum():,}; "
          f"labelled px {(lab != 255).sum():,} (held out {(lab_held != 255).sum():,}, "
          f"of which with a prediction {(np.isfinite(prob) & (lab_held != 255)).sum():,})")
print(f"Wrote {out}")
