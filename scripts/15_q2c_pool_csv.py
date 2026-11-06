"""Per-cell CSVs of the Q2c pool tasks, for our own training runs on AICR (cluster/make_windows.py --group).

Input:  data/processed/labels_cells.nc, studio_upload/q2c/q2c_tasks.csv (which pool tasks each arm added)
Output: studio_upload/q2c/kelp_labels_Q2_pool_<seen|unseen>_<budget>.csv   one point per labeled 30 m cell centre
        of the arm's pool tasks, in the layout of studio_upload/kelp_labels_Q2.csv (script 06), all oe_split=train
Only the pool tasks are written: the base tasks are already the label_q2 windows. Each task's kelp and no-kelp cell
counts are checked against q2c_tasks.csv, so the windows hold exactly the labels the Studio arm added.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

Q2C = C.ROOT / "studio_upload" / "q2c"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", default=["plus_seen_100", "plus_unseen_100"],
                    help="arm columns of q2c_tasks.csv")
    args = ap.parse_args()
    tasks = pd.read_csv(Q2C / "q2c_tasks.csv")
    ds = xr.open_dataset(C.PROCESSED / "labels_cells.nc", engine="h5netcdf")
    label, years, quarters = ds["label"].values, ds["year"].values, ds["quarter"].values
    block, role = ds["block_id"].values.astype(str), ds["role"].values.astype(str)
    lat, lon = ds["lat"].values, ds["lon"].values
    for arm in args.arms:
        chosen = tasks[tasks[arm].astype(bool)]
        rows = []
        for t in chosen.itertuples():
            ti = np.flatnonzero((years == t.year) & (quarters == 2))
            assert ti.size == 1, f"{t.task}: {ti.size} Q2 time steps"
            lab = label[ti[0]]
            m = (block == t.block_id) & ((lab == 1) | (lab == 0))
            assert set(role[m]) == {t.role}, f"{t.task}: roles {set(role[m])}, expected {t.role}"
            present, absent = int((lab[m] == 1).sum()), int((lab[m] == 0).sum())
            assert (present, absent) == (t.present, t.absent), \
                f"{t.task}: {present} kelp / {absent} no-kelp cells, q2c_tasks.csv has {t.present} / {t.absent}"
            rows.append(pd.DataFrame({
                "latitude": np.round(lat[m], 7),
                "longitude": np.round(lon[m], 7),
                "task_name": t.task,
                "observation_time": f"{t.year}-04-01T12:00:00Z",
                "observation_end_time": f"{t.year}-06-30T12:00:00Z",
                "kelp": np.where(lab[m] == 1, "present", "absent"),
                "kelp_value": (lab[m] == 1).astype(float),
                "oe_split": "train",
            }))
        df = pd.concat(rows, ignore_index=True)
        path = Q2C / f"kelp_labels_Q2_pool_{arm.removeprefix('plus_')}.csv"
        assert not path.exists(), f"{path} exists"
        df.to_csv(path, index=False)
        print(f"{path.name}: {len(chosen)} tasks, {len(df):,} cells, {int((df.kelp == 'present').sum()):,} kelp, "
              f"{int((df.kelp == 'absent').sum()):,} no kelp")
