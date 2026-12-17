"""Scores the foundation models' saved predictions on the benchmark, by
protocols/hand_labels/plan_random_test_sample_models.md and the frozen rules it builds on.

    python -m kelp benchmark-model-score --data <dir> --pred <dir> --out <dir>

Input:  --data    the folder written by python -m kelp benchmark package
        --pred    the folder written by cluster/benchmark_models.py
Output: <out>/scores.csv        every map, test, reference and group of windows
        <out>/comparisons.csv   the paired differences with their intervals
        <out>/changes.csv       each model's lead over NDVI against Kelpwatch minus its lead against the hand labels
        <out>/summary.json      the cutoffs, and one verdict per pair and reference
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from kelp import benchmark_score as s
from kelp.benchmark import IGNORE

MAIN = {"oe_tiny_40m": "OlmoEarth v1.2 Tiny", "oe_base_40m": "OlmoEarth v1.2 Base", "dofa_base_40m": "DOFA Base",
        "terrafm_base_40m": "TerraFM Base", "resnet50_40m": "ResNet-50 ImageNet"}
SECOND = {k: f"{MAIN[k.replace('_preset', '_40m')]}, preset size"
          for k in ("oe_tiny_preset", "oe_base_preset", "dofa_base_preset", "terrafm_base_preset")}
RUNS = MAIN | SECOND
SEEDS = (0, 1, 2)
FIRST = MAIN["oe_tiny_40m"]
PAIRS = [(m, b) for m in RUNS.values() for b in (s.LAST, s.NDVI)] + [(FIRST, m) for m in MAIN.values() if m != FIRST]


def load_calls(folder, test, shape):
    """{map name: its seeds' calls}, (windows, 128, 128) of 0 and 1."""
    out = {}
    for run, name in RUNS.items():
        out[name] = []
        for seed in SEEDS:
            with np.load(Path(folder) / run / f"seed{seed}.npz") as f:
                call = f[f"{test}_call"]
            assert call.shape == shape and call.max() <= 1, f"{run} seed {seed}: not a map of {test}"
            record = json.loads((Path(folder) / run / f"seed{seed}.json").read_text())
            same = record["run"] == run and record["seed"] == seed
            assert same and not record["check"], f"{run} seed {seed}: another run or a try-out"
            out[name].append(call)
    return out


def interval_of_change(lead_1, lead_2, block, coast):
    """(a - b) on reference 1 minus (a - b) on reference 2, with its 95% interval. Each lead is a pair (a, b) of
    (seeds, windows, 4) counts. Blocks, draws and redraws are those of benchmark_score.interval."""
    arrays = [*lead_1, *lead_2]
    held = arrays[0][0].sum(1) > 0
    for c in arrays:
        assert (c.sum(2) == arrays[0][0].sum(1)).all(), "the maps are not on the same pixels"
    table = pd.DataFrame({"coast": coast, "block": block})
    keys = table[held].drop_duplicates().sort_values(["coast", "block"]).reset_index(drop=True)
    at = table.merge(keys.assign(j=keys.index), on=["coast", "block"], how="left").j.to_numpy()[held].astype(int)
    sums = []
    for c in arrays:
        t = np.zeros((len(c), len(keys), 4))
        for seed in range(len(c)):
            np.add.at(t[seed], at, c[seed][held])
        sums.append(t)

    def value(w):
        a1, b1, a2, b2 = (np.mean(s.miou(np.einsum("rj,sjk->rsk", w, t)), axis=1) for t in sums)
        return (a1 - b1) - (a2 - b2)

    groups = [np.flatnonzero(keys.coast == c) for c in sorted(keys.coast.unique())]
    rng, done, again = np.random.default_rng(s.SEED), [], 0
    while sum(map(len, done)) < s.N_BOOT:
        n = s.N_BOOT - sum(map(len, done))
        w = np.zeros((n, len(keys)))
        for g in groups:
            draws = rng.integers(0, len(g), (n, len(g)))
            np.add.at(w, (np.arange(n)[:, None], g[draws]), 1)
        x = value(w)
        ok = np.isfinite(x)
        again += int((~ok).sum())
        assert again < s.N_BOOT, "most resamples have no defined score"
        done.append(x[ok])
    low, high = np.percentile(np.concatenate(done), [2.5, 97.5])
    return float(value(np.ones((1, len(keys))))[0]), float(low), float(high), len(keys), again


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp benchmark-model-score", description=__doc__.splitlines()[0])
    for o in ("--data", "--pred", "--out"):
        ap.add_argument(o, required=True)
    a = ap.parse_args(argv)
    data, out = Path(a.data), Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    load = lambda name: np.load(data / f"{name}.npy")
    table = pd.read_csv(data / "windows.csv")

    values = [s.index_values(x) for x in np.load(data / "train_s2.npy", mmap_mode="r")]
    train = load("train_mask")
    clear = train <= 1
    cut = {k: s.best_cutoff(np.stack([v[j] for v in values])[clear], train[clear] == 1)
           for j, k in ((0, s.KD), (1, s.NDVI))}
    info = {"cutoffs": {k: {"cutoff": c, "train_kelp_f1": f} for k, (c, f) in cut.items()},
            "pairs_compared": len(PAIRS)}

    scores, comparisons, changes = [], [], []
    for test in ("test_same_coast", "test_new_coasts"):
        w = table[table.split == test].reset_index(drop=True)
        assert (w.window == w.index).all(), f"{test}: windows.csv is not in file order"
        classes = load(f"{test}_classes")
        mask = np.where(classes <= 1, classes, IGNORE).astype(np.uint8)
        maps = {"All none": [np.zeros(mask.shape, np.uint8)], "All kelp": [np.ones(mask.shape, np.uint8)]}
        values = [s.index_values(x) for x in np.load(data / f"{test}_s2.npy", mmap_mode="r")]
        for j, k in ((0, s.KD), (1, s.NDVI)):
            maps[k] = [(np.nan_to_num(np.stack([v[j] for v in values]), nan=-np.inf) >= cut[k][0]).astype(np.uint8)]
        models = load_calls(a.pred, test, mask.shape)
        maps |= models
        if test == "test_same_coast":
            scores += s.score_rows(test, "Kelpwatch", "", w, mask, maps)
            continue
        maps[s.LAST] = [s.as_map(load(f"{test}_last_year_classes"))]
        naip = load(f"{test}_naip_classes")
        refs = {("Kelpwatch", ""): mask, **{("NAIP", k): v for k, v in s.readings(naip).items()}}
        for (reference, reading), ref in refs.items():
            scores += s.score_rows(test, reference, reading, w, ref, maps)
            for first, second in PAIRS:
                same = np.where(np.all([m <= 1 for m in maps[first] + maps[second]], axis=0), ref, IGNORE)
                x, y = (np.stack([s.counts(same, m) for m in maps[k]]) for k in (first, second))
                d, low, high, blocks, again = s.interval(x, y, w.block_id, w.coast)
                comparisons.append({"reference": reference, "reading": reading, "first": first, "second": second,
                                    "miou_difference": d, "low": low, "high": high, "blocks": blocks,
                                    "pixels": int(x[0].sum()), "resamples_drawn_again": again})
        # Kelpwatch as a map against the hand labels: cells where it has no value are dropped for every map
        kw = s.as_map(classes)
        for reading, ref in s.readings(naip).items():
            scores += s.score_rows(test, "NAIP, cells with a Kelpwatch value", reading, w,
                                   np.where(kw <= 1, ref, IGNORE), {**maps, s.KW: [kw]})
        both = (mask <= 1) & (naip <= 1)
        on = [np.where(both, ref, IGNORE).astype(np.uint8) for ref in (mask, naip)]
        for reference, ref in zip(("Kelpwatch", "NAIP"), on):
            scores += s.score_rows(test, f"{reference}, pixels clear in both", "", w, ref, maps)
        for name, seeds in models.items():
            leads = [tuple(np.stack([s.counts(ref, m) for m in k]) for k in (seeds, maps[s.NDVI])) for ref in on]
            d, low, high, blocks, again = interval_of_change(*leads, w.block_id, w.coast)
            lead = [float(np.mean(s.miou(x.sum(1))) - np.mean(s.miou(y.sum(1)))) for x, y in leads]
            changes.append({"map": name, "lead_kelpwatch": lead[0], "lead_naip": lead[1], "change": d, "low": low,
                            "high": high, "blocks": blocks, "pixels": int(both.sum()), "resamples_drawn_again": again,
                            "lead_depends_on_reference": bool(low > 0 or high < 0)})
    c = pd.DataFrame(comparisons)
    info["verdicts"] = [{"reference": r, "first": f, "second": x, "verdict": s.verdict(g.to_dict("records"))}
                        for (r, f, x), g in c.groupby(["reference", "first", "second"], sort=False)]
    out.mkdir(parents=True)
    t, h = pd.DataFrame(scores), pd.DataFrame(changes)
    t.to_csv(out / "scores.csv", index=False)
    c.to_csv(out / "comparisons.csv", index=False)
    h.to_csv(out / "changes.csv", index=False)
    (out / "summary.json").write_text(json.dumps(info, indent=1) + "\n")
    show = dict(index=False, float_format=lambda v: f"{v:.3f}", na_rep="-")
    cols = ["test", "reference", "reading", "map", "pixels", "miou", "miou_lowest_seed", "miou_highest_seed", "kelp_f1"]
    for x in (t[t.group == "all"][cols], c.drop(columns=["resamples_drawn_again"]), h):
        print(x.to_string(**show))
    print(json.dumps(info, indent=1))
    return 0


if __name__ == "__main__":
    main()
