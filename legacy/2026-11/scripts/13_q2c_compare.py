"""Compare the Q2c arms on the same held-out cells: does adding labels from the unseen coast help more than the same
number of kelp cells from the seen coast?

Input:  data/processed/predictions/<name>_<year>Q<q>_cells.csv   per-cell output of script 08, one per model
Output: outputs/q2c_compare_<year>Q<q>_vs_<reference>.csv           per group: each model's P, R, F1 and f1_diff (F1
                                                                    minus the reference), plus a contrast row whose
                                                                    f1_diff is A minus B (default unseen100 minus
                                                                    seen100), with bootstrap 95% intervals

Groups: the three test roles, their union, and test_unseen split two ways, because the unseen arm trained on the
pool_unseen blocks in between and kelp beds run across block edges: by block column (next to a pool block or not)
and by distance from the nearest pool_unseen cell. The pools are not scored: each arm trained on one of them.
Only cells scored in every model count, so the models are paired cell by cell.

The arms are matched on kelp cells only: the seen arm adds more no-kelp cells (5,150 vs 3,137) in fewer tasks (36 vs
46), and more negatives can raise precision, so an arm gap is not only about which coast the labels came from.
The bootstrap resamples along-shore role runs (2 block columns, the unit script 02 assigns roles by), the same draw
for every model. Its interval covers which runs happen to be tested, not retraining noise. Each model is one
training run; the gap between the two models trained on the same labels (first model vs base rerun) is one draw of
that noise, so read any arm effect of a similar size as not shown.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT

TESTS = ["test_seen", "test_unseen", "test_far"]
DIST_KM = [1, 3]  # test_unseen split at these distances from the nearest pool_unseen cell
N_BOOT = 2000
SEED = 0


def counts(g, units):
    """tp, fp, fn per resampling unit for one model's calls."""
    y, p = g.label.to_numpy() == PRESENT, g.pred.to_numpy() == 1
    return pd.DataFrame({"unit": units, "tp": y & p, "fp": ~y & p, "fn": y & ~p}).groupby("unit")[["tp", "fp", "fn"]].sum()


def f1(c):
    """F1 from summed counts; c has tp, fp, fn on its last axis."""
    tp, fp, fn = c[..., 0], c[..., 1], c[..., 2]
    with np.errstate(invalid="ignore", divide="ignore"):
        return 2 * tp / (2 * tp + fp + fn)


def nearest_m(xy, to):
    """Distance in m from each row of xy to the nearest row of `to`, in chunks to keep memory small."""
    return np.concatenate([np.sqrt(((xy[i:i + 2000, None, :] - to[None]) ** 2).sum(-1)).min(1)
                           for i in range(0, len(xy), 2000)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", nargs="+",
                    default=["tiny_q2_p4_fix", "q2c_base_rerun", "q2c_seen100", "q2c_unseen100"],
                    help="model tags as passed to script 08 --name")
    ap.add_argument("--reference", default="q2c_base_rerun", help="model the others are compared with")
    ap.add_argument("--contrast", nargs=2, default=["q2c_unseen100", "q2c_seen100"], metavar=("A", "B"),
                    help="also report A minus B on the same bootstrap draws")
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--quarter", type=int, default=2)
    args = ap.parse_args()
    assert args.reference in args.names and set(args.contrast) <= set(args.names), \
        "--reference and --contrast must be among --names"

    cells = {}
    for n in args.names:
        path = C.PROCESSED / "predictions" / f"{n}_{args.year}Q{args.quarter}_cells.csv"
        if not path.exists():
            raise SystemExit(f"missing {path}; run script 08 for {n} first")
        cells[n] = pd.read_csv(path).set_index("station")
    ref = cells[args.reference]
    for n, c in cells.items():  # same cells, labels and roles in every file, so the models can be paired
        assert c.index.equals(ref.index), f"{n} has different cells from {args.reference}"
        assert c.label.equals(ref.label) and c.role.equals(ref.role) and c.block_id.equals(ref.block_id), \
            f"{n} has different labels, roles or blocks from {args.reference}"

    scored = ref.label.isin([PRESENT, ABSENT]) & np.logical_and.reduce([c.pred.notna() for c in cells.values()])
    print(f"Cells scored in every model: {scored.sum():,} of {len(ref):,} with a Kelpwatch label of kelp or no kelp")
    for n, c in cells.items():
        lost = (ref.label.isin([PRESENT, ABSENT]) & c.pred.isna()).sum()
        if lost:
            print(f"  {n}: {lost:,} labeled cells without a prediction, left out for every model")

    # Resampling unit: the along-shore run of RUN_BLOCKS block columns within a stretch, as in script 02.
    bx = pd.to_numeric(ref.block_id.astype(str).str.split("_").str[0], errors="coerce")
    run = (bx - bx.groupby(ref.stretch).transform("min")) // C.RUN_BLOCKS
    units = ref.stretch.astype(str) + "_" + run.astype("Int64").astype(str)

    # test_unseen next to the pools: by block column, and by distance from the nearest pool_unseen cell.
    pool = ref.role == "pool_unseen"
    pool_bx = set(bx[pool])
    near_col = bx.isin({b + d for b in pool_bx for d in (-1, 1)} - pool_bx)
    tu = ref.role == "test_unseen"
    dist_km = pd.Series(np.nan, index=ref.index)
    dist_km[tu] = nearest_m(ref.loc[tu, ["x", "y"]].to_numpy(float), ref.loc[pool, ["x", "y"]].to_numpy(float)) / 1e3
    print(f"pool_unseen block columns {sorted(int(b) for b in pool_bx)}; test_unseen columns next to them "
          f"{sorted(int(b) for b in set(bx[near_col & tu]))}")

    groups = {r: ref.role == r for r in TESTS}
    groups["all_test"] = ref.role.isin(TESTS)
    groups["test_unseen_next_to_pool_column"] = tu & near_col
    groups["test_unseen_not_next_to_pool_column"] = tu & ~near_col
    edges = [0] + DIST_KM + [np.inf]
    for lo, hi in zip(edges[:-1], edges[1:]):
        groups[f"test_unseen_{lo}_to_{hi}_km_from_pool"] = tu & (dist_km >= lo) & (dist_km < hi)

    rng = np.random.default_rng(SEED)
    r = args.names.index(args.reference)
    a, b = (args.names.index(n) for n in args.contrast)
    rows = []
    for gname, m in groups.items():
        m = m & scored
        if not m.any():
            print(f"{gname}: no scored cells, skipped")
            continue
        per = {n: counts(c[m], units[m].to_numpy()) for n, c in cells.items()}
        u = per[args.reference].index
        c3 = np.stack([per[n].reindex(u).to_numpy(float) for n in args.names], axis=1)  # unit x model x 3
        # Paired bootstrap: one draw of runs, every model scored on it.
        w = rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=N_BOOT)
        boot = f1(np.einsum("bk,kmc->bmc", w, c3))  # draw x model
        point = f1(c3.sum(axis=0))  # model
        base = {"group": gname, "runs": len(u), "blocks": ref.block_id[m].nunique(), "cells": int(m.sum()),
                "kelp_cells": int((ref.label[m] == PRESENT).sum())}
        for i, n in enumerate(args.names):
            tp, fp, fn = c3[:, i].sum(axis=0)
            d = boot[:, i] - boot[:, r]
            rows.append(base | {"model": n, "precision": tp / (tp + fp) if tp + fp else np.nan,
                                "recall": tp / (tp + fn) if tp + fn else np.nan, "f1": point[i],
                                "f1_diff": point[i] - point[r],
                                "ci_low": np.nanpercentile(d, 2.5), "ci_high": np.nanpercentile(d, 97.5)})
        d = boot[:, a] - boot[:, b]
        rows.append(base | {"model": f"{args.contrast[0]} minus {args.contrast[1]}", "f1_diff": point[a] - point[b],
                            "ci_low": np.nanpercentile(d, 2.5), "ci_high": np.nanpercentile(d, 97.5)})
    table = pd.DataFrame(rows)
    table.insert(1, "reference", args.reference)
    out = C.OUTPUTS / f"q2c_compare_{args.year}Q{args.quarter}_vs_{args.reference}.csv"
    table.to_csv(out, index=False)
    print(f"\nReference: {args.reference}. Interval: 95% over {N_BOOT} paired resamples of along-shore runs, seed "
          f"{SEED}. With fewer than about 10 runs in a group, read the interval as rough.")
    with pd.option_context("display.width", 250):
        print(table.drop(columns="reference").to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    print(f"\nWrote {out}")
