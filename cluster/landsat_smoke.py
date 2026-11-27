#!/usr/bin/env python
"""Print what the landsat layer holds for a few windows: the scenes picked per period, and per materialized period
each band's share of 0 (no data) and its median. Used by cluster/slurm/landsat_smoke.sbatch. Usage:
    landsat_smoke.py <dataset> <group>/<window> [<group>/<window> ...]
"""
import sys

import numpy as np
import rasterio
from upath import UPath

from rslearn.dataset import Dataset
from usgs_landsat_kelp import day_oli_tirs  # cluster/ is on PYTHONPATH (env.sh)

LAYER = "landsat"
BANDS = ["B8", "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B9", "B10", "B11"]

ds = Dataset(UPath(sys.argv[1]))
bad = 0
for spec in sys.argv[2:]:
    group, name = spec.split("/")
    (w,) = ds.load_windows(groups=[group], names=[name])
    ld = w.load_layer_datas().get(LAYER)
    groups = ld.serialized_item_groups if ld is not None else []
    done = sorted(g for layer, g in w.list_completed_layers() if layer == LAYER)
    print(f"{spec}: {w.time_range[0].date()} to {w.time_range[1].date()}, {len(groups)} periods prepared, "
          f"{len(done)} materialized")
    for i, items in enumerate(groups):
        print(f"   period {i}: {[item['name'] for item in items]}")
        wrong = [item["name"] for item in items if not day_oli_tirs(item["name"])]
        if wrong:
            print(f"   period {i}: not daytime LC08/LC09: {wrong}")
            bad += 1
    bad += not done
    for g in done:
        for f in sorted(w.get_layer_dir(LAYER, g).glob("*/geotiff.tif")):
            with rasterio.open(str(f)) as src:
                a = src.read()
            assert a.shape[0] == len(BANDS), f"{f}: {a.shape[0]} bands"
            flat = a.reshape(a.shape[0], -1)
            print(f"   period {g} {a.shape}: share 0", dict(zip(BANDS, np.round((flat == 0).mean(1), 3).tolist())))
            print(f"   period {g} median", dict(zip(BANDS, np.median(flat, 1).astype(int).tolist())))
sys.exit(1 if bad else 0)
