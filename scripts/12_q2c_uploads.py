"""Write the Q2c upload files: the Q2 base labels plus a matched batch of pool labels from one coast.

Input:  studio_upload/kelp_labels_Q2.geojson   the base file the first Studio model was trained on
        data/processed/labels_pools.geojson    pool_seen (west, training coast) and pool_unseen (middle, test coast)
Output: studio_upload/q2c/kelp_labels_Q2_plus_<seen|unseen>_<budget>.geojson   base + the chosen pool tasks as train
        studio_upload/q2c/q2c_tasks.csv                                         every pool Q2 task and its arms

Q2c asks whether labels from the unseen coast close the gap faster than the same amount from the seen coast.
A task is one block in one Q2 year, the unit Studio trains on. Each pool's Q2 tasks are shuffled with a fixed seed
and taken in that order until their kelp cells are closest to the budget, so a small batch sits inside the larger
one and both coasts add about the same number of kelp cells (absent cells and task counts are not matched; the
summary prints them). Budgets are percentages of the smaller pool's kelp cells, so 100% of that pool stops at its
last task with kelp in the shuffled order. q2c_tasks.csv, not the seed, is the record of what each arm holds.
The base features are copied unchanged, so val and test (oe_split) stay exactly as in the first model.
Scoring an arm: the pool it trained on is no longer held out, so compare arms on test_unseen, test_seen and
test_far, not on script 08's all_held_out or anything else built on its HELD_OUT list.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

BASE = C.ROOT / "studio_upload" / "kelp_labels_Q2.geojson"
OUT = C.ROOT / "studio_upload" / "q2c"
POOLS = {"seen": "pool_seen", "unseen": "pool_unseen"}
SEED = 0


def upload_feature(f):
    p = f["properties"]
    props = {
        "task_name": p["task"],
        "observation_time": f"{p['start_date']}T12:00:00Z",
        "observation_end_time": f"{p['end_date']}T12:00:00Z",
        "kelp": p["kelp"],
        "kelp_value": p["kelp_value"],
        "oe_split": "train",
    }
    return {"type": "Feature", "properties": props, "geometry": f["geometry"]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--budgets", type=int, nargs="+", default=[25, 100],
                    help="percent of the smaller pool's Q2 kelp cells")
    args = ap.parse_args()
    assert all(0 < b <= 100 for b in args.budgets), "budgets are percentages from 1 to 100"

    base = json.loads(BASE.read_text())["features"]
    base_tasks = {f["properties"]["task_name"] for f in base}
    assert all(f["properties"]["observation_time"][5:10] == "04-01" for f in base), "base file is not Q2 only"
    pools = [f for f in json.loads((C.PROCESSED / "labels_pools.geojson").read_text())["features"]
             if f["properties"]["quarter"] == 2]
    assert not base_tasks & {f["properties"]["task"] for f in pools}, "a pool task is already in the base file"

    props = pd.DataFrame([f["properties"] for f in pools])
    tasks = (props.pivot_table(index=["task", "role", "block_id", "year"], columns="kelp", values="n_cells",
                               aggfunc="sum", fill_value=0)
             .reindex(columns=["present", "absent"], fill_value=0).reset_index().sort_values("task"))
    kelp_total = tasks.groupby("role").present.sum()
    full = int(kelp_total[list(POOLS.values())].min())

    tasks["order"] = -1
    for role in POOLS.values():
        m = (tasks.role == role).to_numpy()
        tasks.loc[m, "order"] = np.random.default_rng(SEED).permutation(m.sum())
    tasks = tasks.sort_values(["role", "order"]).reset_index(drop=True)

    OUT.mkdir(exist_ok=True)
    rows = []
    for name, role in POOLS.items():
        t = tasks[tasks.role == role]
        cum = t.present.cumsum().to_numpy()
        for b in args.budgets:
            target = round(full * b / 100)
            assert target <= cum[-1], f"{role} has only {cum[-1]} kelp cells, budget {b}% needs {target}"
            # Prefix whose kelp cells land closest to the target (ties go to the shorter one), so both coasts add
            # about the same kelp; still monotone in the target, so the smaller batch stays inside the larger one.
            k = int(np.argmin(np.abs(cum - target)) + 1)
            chosen = set(t.task.iloc[:k])
            arm = f"plus_{name}_{b}"
            tasks[arm] = tasks.task.isin(chosen)
            feats = base + [upload_feature(f) for f in pools if f["properties"]["task"] in chosen]
            path = OUT / f"kelp_labels_Q2_{arm}.geojson"
            path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
            sel = t.iloc[:k]
            rows.append({"file": path.name, "pool": role, "budget_pct": b, "target_kelp_cells": target,
                         "tasks": k, "blocks": sel.block_id.nunique(), "kelp_cells": int(sel.present.sum()),
                         "absent_cells": int(sel.absent.sum()), "features": len(feats),
                         "MB": round(path.stat().st_size / 1e6, 2)})
    tasks.to_csv(OUT / "q2c_tasks.csv", index=False)

    train = [f for f in base if f["properties"]["oe_split"] == "train"]
    print(f"Base: {len(base):,} features, {len(base_tasks):,} tasks, "
          f"{len({f['properties']['task_name'] for f in train}):,} train tasks")
    print("Pool Q2 totals:")
    print(tasks.groupby("role").agg(tasks=("task", "size"), blocks=("block_id", "nunique"),
                                    kelp_cells=("present", "sum"), absent_cells=("absent", "sum")).to_string())
    print(f"Budget 100% = {full:,} kelp cells (the smaller pool)")
    print(pd.DataFrame(rows).to_string(index=False))
