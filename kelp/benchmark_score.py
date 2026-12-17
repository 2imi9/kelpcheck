"""Scores the simple baselines, and OlmoEarth maps made earlier, on the benchmark's files, by the frozen rules in
protocols/hand_labels/plan_random_test_sample_comparisons.md.

    python -m kelp benchmark-score --data <dir> --maps <dir> --out <dir>

Input:  --data    the folder written by python -m kelp benchmark package
        --maps    the folder with ts_base_<seed>_<year>Q2/p_kelp/p_kelp_<epsg>.tif (OlmoEarth v1.2 Tiny, trained on the
                  training coast; P(kelp) per 10 m pixel)
Output: <out>/scores.csv        every map, test, reference and group of windows: mIoU; IoU, F1, precision and recall of
                                kelp; their two-class averages; for seeded maps the mean, lowest and highest seed
        <out>/comparisons.csv   the paired differences with their intervals
        <out>/summary.json      the cutoffs, the pixels dropped, and one verdict per pair and reference

Maps (each pixel kelp or none):
- All none, all kelp.
- Last year's Kelpwatch: kelp at 20% canopy or more, else none; no value where Kelpwatch has none. New coasts only.
- NDVI and KD: computed per pixel as kelp/baseline/index.py does (Mora-Soto et al. 2020: the mean over the periods not
  masked by B11; a pixel with no usable period is none). One cutoff each, the one with the best kelp F1 against
  Kelpwatch over the train split's clear pixels, the labels the models train on.
- OlmoEarth v1.2 Tiny, five seeds: kelp where P(kelp) > 0.5. These maps were made on this project's own prediction
  grid before the benchmark existed, from a mosaic that can differ in date from a benchmark window's image. They are
  not a run of the scoring tool.
- Kelpwatch itself, against the hand labels only.

Main score: mIoU, the mean of the two classes' IoU, from pixel counts pooled over the windows.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

from kelp.baseline.index import B11_MASK
from kelp.benchmark import BANDS, IGNORE, THIN, UNKNOWN, WIN

SEEDS = range(5)
N_BOOT, SEED = 10_000, [2024, 2022, 2020, 74]
NONE, DROP = 0, 255
READINGS = {"unclear ignored": IGNORE, "unclear as kelp": 1, "unclear as none": 0}
OE, LAST, NDVI, KD, KW = "OlmoEarth v1.2 Tiny", "Last year's Kelpwatch", "NDVI", "KD", "Kelpwatch"
PAIRS = ((OE, LAST), (OE, NDVI), (OE, KD), (NDVI, LAST))
COUNTS = ("tp", "fp", "fn", "tn")


def index_values(s2):
    """(KD, NDVI) per pixel of one window (period, band, row, col), NaN where no period is usable."""
    b4, b6, b8, b11 = (s2[:, BANDS.index(b)].astype(np.float64) for b in ("B04", "B06", "B08", "B11"))
    good = (b4 > 0) & (b6 > 0) & (b8 > 0) & (b11 > 0) & (b11 / 10000 < B11_MASK)
    both_low = (b4 == 1) & (b8 == 1)  # both clamped to the lowest value: no ratio to read
    out = []
    for value, ok in (((b6 - b4) / 10000, good), ((b8 - b4) / np.maximum(b8 + b4, 1), good & ~both_low)):
        n = ok.sum(0)
        out.append(np.where(n > 0, np.where(ok, value, 0).sum(0) / np.maximum(n, 1), np.nan))
    return out


def best_cutoff(value, kelp):
    """(cutoff, kelp F1): the kelp pixels' own value that gives the best F1 for "kelp where value >= cutoff". NaN is
    never kelp. Of equal F1 the lowest cutoff wins."""
    v = np.where(np.isfinite(value), value, -np.inf)
    order = np.argsort(-v, kind="stable")
    v, k = v[order], np.asarray(kelp, bool)[order]
    tp, called = np.cumsum(k), np.arange(1, len(v) + 1)
    f1 = 2 * tp / (called + k.sum())
    last = np.append(v[1:] != v[:-1], True) & np.isfinite(v)  # a cutoff takes every pixel with the same value
    f1[~last] = -1
    best = np.flatnonzero(f1 == f1.max())[-1]
    return float(v[best]), float(f1[best])


def seed_map(folder, seed, windows):
    """The seed's calls on each window: 1 kelp, 0 none, 255 where the map has no value."""
    out = np.full((len(windows), WIN, WIN), DROP, np.uint8)
    for (year, crs), g in windows.groupby(["year", "crs"]):
        f = Path(folder) / f"ts_base_{seed}_{year}Q2" / "p_kelp" / f"p_kelp_{crs.split(':')[1]}.tif"
        with rasterio.open(f) as ds:
            assert ds.crs.to_string() == crs and ds.transform.a == 10 and ds.transform.e == -10, f"{f}: another grid"
            for i, left, top in zip(g.window, g.left, g.top):
                col, row = (left - ds.transform.c) / 10, (ds.transform.f - top) / 10
                assert col == int(col) and row == int(row), f"{f}: its pixels do not line up with the windows"
                p = ds.read(1, window=Window(int(col), int(row), WIN, WIN), boundless=True, fill_value=np.nan)
                out[i] = np.where(np.isfinite(p), p > 0.5, DROP)
    return out


def counts(ref, call):
    """(windows, 4): tp, fp, fn, tn per window, over pixels with a reference (0 or 1) and a call (0 or 1)."""
    ok = (ref <= 1) & (call <= 1)
    k, c = ref == 1, call == 1
    return np.stack([(ok & a).reshape(len(ref), -1).sum(1) for a in (k & c, ~k & c, k & ~c, ~k & ~c)], 1).astype(np.int64)


def miou(c):
    """Mean IoU of kelp and none from counts (..., 4); NaN if a class is in neither the map nor the reference."""
    c = np.asarray(c, float)
    tp, fp, fn, tn = np.moveaxis(c, -1, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (tp / (tp + fp + fn) + tn / (tn + fp + fn)) / 2


def kelp_scores(c):
    """mIoU, kelp's own scores, and F1, precision and recall averaged over the two classes. As scikit-learn does, the
    average counts a class the map never calls as 0; kelp's own precision is left empty then."""
    tp, fp, fn, tn = (float(v) for v in c)
    d = lambda a, b, empty=np.nan: a / b if b else empty
    both = lambda k, n: (k + n) / 2
    return {"miou": float(miou(c)), "kelp_iou": d(tp, tp + fp + fn), "kelp_f1": d(2 * tp, 2 * tp + fp + fn),
            "precision": d(tp, tp + fp), "recall": d(tp, tp + fn),
            "mean_f1": both(d(2 * tp, 2 * tp + fp + fn, 0.0), d(2 * tn, 2 * tn + fp + fn, 0.0)),
            "mean_precision": both(d(tp, tp + fp, 0.0), d(tn, tn + fn, 0.0)),
            "mean_recall": both(d(tp, tp + fn, 0.0), d(tn, tn + fp, 0.0))}


def readings(classes):
    """{reading: reference}: the hand labels' two unclear classes ignored, counted as kelp, and counted as none."""
    unclear = (classes == THIN) | (classes == UNKNOWN)
    return {k: np.where(unclear, v, classes).astype(np.uint8) for k, v in READINGS.items()}


def as_map(classes):
    """Kelpwatch as a map: kelp at 20% canopy or more, else none, and no value where it has none."""
    return np.where(classes == THIN, NONE, np.where(classes <= 1, classes, DROP)).astype(np.uint8)


def interval(a, b, block, coast):
    """The mean-over-seeds mIoU of map a minus that of map b, with its 95% interval over resampled blocks.

    a, b: (seeds, windows, 4) counts on the same pixels. block, coast: per window. Returns (difference, low, high,
    blocks, resamples drawn again)."""
    table = pd.DataFrame({"coast": coast, "block": block})
    held = a[0].sum(1) > 0
    assert (a.sum(2) == a[0].sum(1)).all() and (b.sum(2) == a[0].sum(1)).all(), "the two maps are not on the same pixels"
    keys = table[held].drop_duplicates().sort_values(["coast", "block"]).reset_index(drop=True)
    at = table.merge(keys.assign(j=keys.index), on=["coast", "block"], how="left").j.to_numpy()
    sums = []
    for c in (a, b):
        s = np.zeros((len(c), len(keys), 4))
        for seed in range(len(c)):
            np.add.at(s[seed], at[held].astype(int), c[seed][held])
        sums.append(s)
    score = lambda w: [np.mean(miou(np.einsum("rj,sjk->rsk", w, s)), axis=1) for s in sums]
    whole = score(np.ones((1, len(keys))))
    rng, done, again = np.random.default_rng(SEED), [], 0
    groups = [np.flatnonzero(keys.coast == c) for c in sorted(keys.coast.unique())]
    while sum(map(len, done)) < N_BOOT:
        n = N_BOOT - sum(map(len, done))
        w = np.zeros((n, len(keys)))
        for g in groups:
            draws = rng.integers(0, len(g), (n, len(g)))
            for r in range(n):
                w[r, g] = np.bincount(draws[r], minlength=len(g))
        x, y = score(w)
        ok = np.isfinite(x - y)
        again += int((~ok).sum())
        assert again < N_BOOT, "most resamples have no defined score"
        done.append((x - y)[ok])
    low, high = np.percentile(np.concatenate(done), [2.5, 97.5])
    return float((whole[0] - whole[1])[0]), float(low), float(high), len(keys), again


def verdict(rows):
    """Section 3 of the rules: the same side of zero under every reading given, else no clear difference."""
    if all(r["low"] > 0 for r in rows):
        return f"{rows[0]['first']} is better"
    if all(r["high"] < 0 for r in rows):
        return f"{rows[0]['second']} is better"
    return "no clear difference"


def subsets(w):
    out = {"all": np.ones(len(w), bool)}
    if w.coast.nunique() > 1:
        out |= {c: (w.coast == c).to_numpy() for c in ("middle", "far")}
        out |= {str(y): (w.year == y).to_numpy() for y in sorted(w.year.unique())}
    return out


def score_rows(test, reference, reading, w, ref, maps):
    rows = []
    for name, seeds in maps.items():
        per = np.stack([counts(ref, m) for m in seeds])
        for group, take in subsets(w).items():
            total = per[:, take].sum(1)
            s = pd.DataFrame([kelp_scores(c) for c in total])
            row = {"test": test, "reference": reference, "reading": reading, "group": group, "map": name,
                   "seeds": len(seeds), "pixels": int(total[0].sum()), "kelp_pixels": int(total[0][[0, 2]].sum()),
                   **s.mean(skipna=False).to_dict()}
            if len(seeds) > 1:
                row |= {"miou_lowest_seed": s.miou.min(), "miou_highest_seed": s.miou.max()}
            rows.append(row)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp benchmark-score", description=__doc__.splitlines()[0])
    for o in ("--data", "--maps", "--out"):
        ap.add_argument(o, required=True)
    a = ap.parse_args(argv)
    data, out = Path(a.data), Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    load = lambda name: np.load(data / f"{name}.npy")
    table = pd.read_csv(data / "windows.csv")

    values = [index_values(x) for x in np.load(data / "train_s2.npy", mmap_mode="r")]
    train = load("train_mask")
    clear, cut = train <= 1, {}
    for j, k in ((0, KD), (1, NDVI)):
        cut[k] = best_cutoff(np.stack([v[j] for v in values])[clear], train[clear] == 1)
        print(f"{k}: cutoff {cut[k][0]:.5f}, kelp F1 {cut[k][1]:.3f} on the train split")

    scores, comparisons, info = [], [], {"cutoffs": {k: {"cutoff": c, "train_kelp_f1": f} for k, (c, f) in cut.items()}}
    for test in ("test_same_coast", "test_new_coasts"):
        w = table[table.split == test].reset_index(drop=True)
        assert (w.window == w.index).all(), f"{test}: windows.csv is not in file order"
        classes = load(f"{test}_classes")
        shape = classes.shape
        maps = {"All none": [np.zeros(shape, np.uint8)], "All kelp": [np.ones(shape, np.uint8)]}
        values = [index_values(x) for x in np.load(data / f"{test}_s2.npy", mmap_mode="r")]
        for j, k in ((0, KD), (1, NDVI)):
            maps[k] = [(np.nan_to_num(np.stack([v[j] for v in values]), nan=-np.inf) >= cut[k][0]).astype(np.uint8)]
        maps[OE] = [seed_map(a.maps, s, w) for s in SEEDS]
        # every map is scored on the same pixels: those where all five OlmoEarth maps have a value
        seen = np.all([m <= 1 for m in maps[OE]], axis=0)
        mask = np.where(seen, np.where(classes <= 1, classes, IGNORE), IGNORE).astype(np.uint8)
        info[f"{test}_dropped_no_olmoearth_value"] = {"kelpwatch_pixels": int(((classes <= 1) & ~seen).sum())}
        if test == "test_same_coast":
            scores += score_rows(test, "Kelpwatch", "", w, mask, maps)
            continue
        maps[LAST] = [as_map(load(f"{test}_last_year_classes"))]
        naip = load(f"{test}_naip_classes")
        info[f"{test}_dropped_no_olmoearth_value"]["naip_pixels"] = int(((naip != IGNORE) & ~seen).sum())
        naip = np.where(seen, naip, IGNORE).astype(np.uint8)
        refs = {("Kelpwatch", ""): mask, **{("NAIP", k): v for k, v in readings(naip).items()}}
        for (reference, reading), ref in refs.items():
            scores += score_rows(test, reference, reading, w, ref, maps)
            for first, second in PAIRS:
                same = np.where(np.all([m <= 1 for m in maps[first] + maps[second]], axis=0), ref, IGNORE)
                x, y = (np.stack([counts(same, m) for m in maps[k]]) for k in (first, second))
                d, low, high, blocks, again = interval(x, y, w.block_id, w.coast)
                comparisons.append({"reference": reference, "reading": reading, "first": first, "second": second,
                                    "miou_difference": d, "low": low, "high": high, "blocks": blocks,
                                    "pixels": int(x[0].sum()), "resamples_drawn_again": again})
        # Kelpwatch as a map against the hand labels: cells where it has no value are dropped for every map
        kw = as_map(classes)
        for reading, ref in readings(naip).items():
            base = np.where(kw <= 1, ref, IGNORE)
            scores += score_rows(test, "NAIP, cells with a Kelpwatch value", reading, w, base, {**maps, KW: [kw]})
            scores += score_rows(test, "NAIP, without Kelpwatch's 0 to 20% cells", reading, w,
                                 np.where(classes <= 1, ref, IGNORE), {**maps, KW: [kw]})
        both = (mask <= 1) & (naip <= 1)
        for reference, ref in (("Kelpwatch", mask), ("NAIP", naip)):
            scores += score_rows(test, f"{reference}, pixels clear in both", "", w, np.where(both, ref, IGNORE), maps)
    c = pd.DataFrame(comparisons)
    info["pairs_compared"] = len(PAIRS)
    info["verdicts"] = [{"reference": r, "first": f, "second": s, "verdict": verdict(g.to_dict("records"))}
                        for (r, f, s), g in c.groupby(["reference", "first", "second"], sort=False)]
    out.mkdir(parents=True)
    t = pd.DataFrame(scores)
    t.to_csv(out / "scores.csv", index=False)
    c.to_csv(out / "comparisons.csv", index=False)
    (out / "summary.json").write_text(json.dumps(info, indent=1) + "\n")
    show = dict(index=False, float_format=lambda v: f"{v:.3f}", na_rep="-")
    print(t[t.group == "all"].drop(columns=["group", "kelp_iou"]).to_string(**show))
    print(t[(t.group != "all") & t.reference.isin(["Kelpwatch", "NAIP"]) & t.reading.isin(["", "unclear ignored"])]
          [["reference", "group", "map", "pixels", "kelp_pixels", "miou", "kelp_f1"]].to_string(**show))
    print(c.to_string(**show))
    print(json.dumps(info, indent=1))
    return 0


if __name__ == "__main__":
    main()
