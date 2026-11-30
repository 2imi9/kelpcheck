"""Hand labels on NAIP 2020 (protocols/hand_labels/prereg_hand_labels_2020.md), step 1: the kept cells, the KD map, the two chip sets and
the key.

Input:  data/processed/predictions/ts_base_<i>_2020Q2_cells.csv   the five base local runs in 2020 Q2 (cells, labels,
                                                                  calls)
        data/processed/predictions/ts_base_<i>_2024Q2_cells.csv, index_kd_2024Q2_cells.csv, index_ndvi_2024Q2_cells.csv
                                                                  job 1658231's 2024 files, for Q1's KD cutoff
        <dataset>/windows/predict_2020/*/layers/sentinel2_l2a*/*/geotiff.tif   the Sentinel-2 images the runs read (the
                                                                  home backup of 2026-11-12; scratch lost them)
        Microsoft Planetary Computer's NAIP catalog and its 2020 quarter quads, read over the network (free, an
        anonymous access token per read)
Output: <out>/blind/X001.png ..., index.js, data/X001.js ...     what the labeler sees; the only part copied to the Mac
        <out>/key/key.csv                                       which chip is which cell, its sets and the three maps
        <out>/key/raw/X001.npy ...                              each chip's NAIP pixels (4 bands, uint8; 0 = no quad)
        <out>/key/olmoearth_2020Q2.tif, kelpwatch_2020Q2.tif, kd_2020Q2.tif   the three maps on the 30 m grid
        <out>/key/kd_2020Q2_cells.csv                           each scored cell's KD value, masked share, coverage, class
        <out>/key/quads.csv, summary.json                       the quads read, and the counts the log leaves out
        <out>/key/pairs_kelpwatch.csv, pairs_kd.csv (+ .json)   only for a set too large for a census (the samples)

    python -m kelp naip2020-sample --out <dir> --dataset <rslearn dataset with the predict_2020 windows>

Kept cells, imagery, chips and drawing as in protocols/hand_labels/prereg_hand_labels_2022.md (kelp/handlabels/naip2022_sample.py), with
2020 for 2022. OlmoEarth: kelp where at least 3 of the 5 base runs call kelp. Kelpwatch: the 2020 Q2 label. KD: Q1's
index (kelp/baseline/index.py) on the backed-up predict_2020 windows, a kept cell being KD kelp if its coverage is at
least 0.5, it is less than half masked, it has a usable value and that value is at least the 2024 training-coast cutoff
(cutoffs_2024(), not re-tuned). Two sets: the Kelpwatch set (OlmoEarth differs from Kelpwatch; a census up to 400) and
the KD set (OlmoEarth differs from KD; a census up to 200), then 25 + 25 decoys where all three maps agree. Seeds:
oe-inferencex 0 and 1 (only for a set too large), numpy default_rng([2020, 1]) for the decoys, [2020, 2] for the order.
The log prints only the number of kept cells and of chips; no KD value or score leaves the key folder.
"""

import argparse
import base64
import hashlib
import importlib.metadata
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.warp import transform as warp_transform

from kelp import config as C
from kelp.baseline import index as s20
from kelp.handlabels import naip2022_sample as n22
from kelp.metrics import PRESENT
from kelp.rasters import Grid, sample_cells

YEAR = 2020
Q2 = ("2020-04-01", "2020-06-30")
GROUP = "predict_2020"
WINDOWS, IMAGES = 153, 3  # the backup's predict_2020 windows and Sentinel-2 images per window (the plan's counts)
CAP_KW, CAP_KD, DECOYS, SEED = 400, 200, 25, 2020
INFERENCEX = n22.INFERENCEX
EPSG = n22.EPSG


def check_backup(dataset):
    """Stop unless every one of the 153 predict_2020 windows has its three Sentinel-2 images."""
    root = Path(dataset) / "windows" / GROUP
    ws = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    n = [len(list(w.glob("layers/sentinel2_l2a*/*/geotiff.tif"))) for w in ws]
    if len(ws) != WINDOWS or any(v != IMAGES for v in n):
        raise SystemExit(f"{root}: {len(ws)} windows and {sum(n)} Sentinel-2 images; the plan needs {WINDOWS} windows "
                         f"with {IMAGES} each")


def kd_values(grids, cx, cy):
    """Each cell's KD value, masked share and coverage, by index.main's rules: the mean KD over the cell's unmasked
    points, -inf where the cell is at least half masked or seen with no usable value, NaN where it is not seen."""
    seen_f, cover = sample_cells([Grid(g.data[:3], g.transform, g.crs, (None,) * 3, g.path) for g in grids], cx, cy,
                                 C.UTM_CRS, lambda raw: (raw, np.isfinite(raw[0])))
    f, _ = sample_cells([Grid(g.data[3:4], g.transform, g.crs, (None,), g.path) for g in grids], cx, cy, C.UTM_CRS,
                        lambda raw: (raw, np.isfinite(raw[0])))
    no_value = np.isnan(f[0]) & (cover > 0)
    return np.where((seen_f[0] >= 0.5) | no_value, -np.inf, f[0]), seen_f[0], cover


def kd_class(kd, cover, cut):
    """KD kelp (1) where the coverage is at least 0.5 and the value is at least the cutoff; every other cell no kelp
    (a masked cell's -inf and an unseen cell's NaN are below any cutoff)."""
    with np.errstate(invalid="ignore"):
        return ((cover >= s20.MIN_COVERAGE) & (kd >= cut)).astype(np.uint8)


def decoys3(k, olm, kw, kd, seed=SEED):
    """25 kept cells where all three maps call kelp and 25 where all three call none (all of a class if it has
    fewer), in that order, from the kept cells k (cells-file row order) with default_rng([2020, 1])."""
    agree = k[(olm[k] == kw[k]) & (kw[k] == kd[k])]
    return n22.decoys(agree, kw, seed=seed)


def chip_list(kw_set, kd_set, dk, dn):
    """The chips before the shuffle: the Kelpwatch set, then the KD-set cells not already listed, then the kelp and
    the no-kelp decoys, as [(cell, stratum)]. One chip per cell."""
    seen = set(int(i) for i in kw_set)
    picked = ([(int(i), "kelpwatch_set") for i in kw_set] + [(int(i), "kd_set_only") for i in kd_set
                                                               if int(i) not in seen]
              + [(int(i), "decoy_kelp") for i in dk] + [(int(i), "decoy_none") for i in dn])
    assert len({p[0] for p in picked}) == len(picked), "a cell was listed twice"
    return picked


def draw_set(key, name, other_tif, cap, seed, differ, row, col, k, olm, other):
    """The cells of one set: every cell in differ (cells-file row order) if there are at most cap (a census), else the
    cap cells oe-inferencex draws (in the sample's row order), written to key/pairs_<name>.csv with its sidecar."""
    if len(differ) <= cap:
        return differ, True
    oe = Path(sys.executable).with_name("oe-inferencex")
    out = key / f"pairs_{name}.csv"
    r = subprocess.run([str(oe), "sample", str(key / f"olmoearth_{YEAR}Q2.tif"), "--other", str(other_tif),
                        "--budget", str(cap), "--patch", "1", "--seed", str(seed), "--out", str(out)],
                       capture_output=True, text=True)
    (key / f"sample_{name}_log.txt").write_text(r.stdout + r.stderr)
    if r.returncode:
        raise SystemExit(f"oe-inferencex sample failed; see key/sample_{name}_log.txt")
    pairs = pd.read_csv(out)
    at = {(int(a), int(b)): i for a, b, i in zip(row, col, k)}
    cells = np.array([at[(int(a), int(b))] for a, b in zip(pairs.pixel_row, pairs.pixel_col)])
    assert len(set(cells)) == len(cells) == cap and (olm[cells] != other[cells]).all()
    assert (pairs.class_a.to_numpy() == olm[cells]).all() and (pairs.class_b.to_numpy() == other[cells]).all()
    return cells, False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--dataset", required=True, help="rslearn dataset holding windows/predict_2020 (the home backup)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    ver = importlib.metadata.version("olmoearth-inferencex")
    if ver != INFERENCEX:
        raise SystemExit(f"oe-inferencex {ver} is installed; the plan fixes {INFERENCEX}")
    logging.getLogger("rasterio").setLevel(logging.ERROR)  # GDAL retry warnings would name a quad's URL
    check_backup(a.dataset)
    cut = s20.cutoffs_2024()["kd"][0]  # the exact 2024 training-coast cutoff; it asserts job 1658231's 21775 cells
    blind, key = out / "blind", out / "key"
    (blind / "data").mkdir(parents=True)
    (key / "raw").mkdir(parents=True)

    runs, ref, ok, calls, coast = n22.scored(YEAR)
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    kdv, masked_share, cover = kd_values(s20.window_grids(a.dataset, GROUP), x, y)
    kd = kd_class(kdv, cover, cut)
    m = np.flatnonzero(ok)
    lon, lat = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(x[m]), list(y[m]))
    bbox = (min(lon) - 0.02, min(lat) - 0.02, max(lon) + 0.02, max(lat) + 0.02)

    with rasterio.Env(**n22.ENV):
        quads = []
        for name, date, href in n22.stac_items(bbox, YEAR):
            epsg, poly = n22.opened(href, n22.footprint)
            quads.append({"name": name, "date": date, "href": href, "epsg": epsg, "poly": poly})
        polys = [q["poly"] for q in quads]
        tree = shapely.STRtree(polys)

        good, when_m = n22.keep_rule(x[m], y[m], polys, [q["date"] for q in quads], Q2)
        keep = np.zeros(len(ref), bool)
        keep[m[good]] = True
        when = dict(zip(m, when_m))
        k = np.flatnonzero(keep)

        olm = (np.nansum(calls, axis=1) >= 3).astype(np.uint8)
        kw = (ref.label.to_numpy() == PRESENT).astype(np.uint8)
        row, col = n22.write_maps(key, x, y, k, olm, kw, YEAR, {"kd": kd})
        pd.DataFrame({"kd": kdv[m], "masked_share": masked_share[m], "coverage": cover[m], "kd_class": kd[m],
                      "kept": keep[m]}, index=ref.index[m]).to_csv(key / f"kd_{YEAR}Q2_cells.csv")

        differ_kw, differ_kd = k[olm[k] != kw[k]], k[olm[k] != kd[k]]
        kw_set, kw_census = draw_set(key, "kelpwatch", key / f"kelpwatch_{YEAR}Q2.tif", CAP_KW, 0, differ_kw, row,
                                     col, k, olm, kw)
        kd_set, kd_census = draw_set(key, "kd", key / f"kd_{YEAR}Q2.tif", CAP_KD, 1, differ_kd, row, col, k, olm, kd)
        dk, dn = decoys3(k, olm, kw, kd)
        picked = chip_list(kw_set, kd_set, dk, dn)
        kw_pos = {int(i): j for j, i in enumerate(kw_set)}
        kd_pos = {int(i): j for j, i in enumerate(kd_set)}
        order = np.random.default_rng([SEED, 2]).permutation(len(picked))
        print(f"kept cells: {len(k)}; chips: {len(picked)}")

        lo_, la_ = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(x), list(y))
        rows, raws = [], []
        for h, o in enumerate(order, 1):
            i, stratum = picked[o]
            px, valid, used = n22.chip(x[i], y[i], quads, tree)
            raws.append(px)
            rows.append({"id": f"X{h:03d}", "station": ref.index[i], "coast": coast[i], "stratum": stratum,
                         "in_kelpwatch_set": i in kw_pos, "kelpwatch_set_row": kw_pos.get(i, -1),
                         "in_kd_set": i in kd_pos, "kd_set_row": kd_pos.get(i, -1),
                         "olmoearth": int(olm[i]), "kelpwatch": int(kw[i]), "kd": int(kd[i]),
                         **{n: int(calls[i, b]) for b, n in enumerate(s20.BASE)}, "x": x[i], "y": y[i],
                         "lon": round(lo_[i], 6), "lat": round(la_[i], 6), "quad_dates": when[i], "quads_used": used,
                         "grey_px": int((~valid).sum())})

    lo, hi = n22.stretch(raws)
    for rw, px in zip(rows, raws):
        np.save(key / "raw" / f"{rw['id']}.npy", px)
        n22.draw(px, lo, hi).save(blind / f"{rw['id']}.png")
    ids = [rw["id"] for rw in rows]
    png = {i: (blind / f"{i}.png").read_bytes() for i in ids}
    for i in ids:
        b64 = base64.b64encode(png[i]).decode("ascii")
        assert base64.b64decode(b64) == png[i]
        (blind / "data" / f"{i}.js").write_text(f"window.chipData({json.dumps(i)}, {json.dumps(b64)});\n")
    digest = hashlib.sha256(b"".join(png[i] for i in ids)).hexdigest()[:16]
    (blind / "index.js").write_text(f"window.CHIPS = {json.dumps(ids)};\nwindow.SET = {json.dumps(digest)};\n")
    t = time.time()
    for p in blind.rglob("*"):
        os.utime(p, (t, t))

    pd.DataFrame(rows).to_csv(key / "key.csv", index=False)
    pd.DataFrame([{q: v.wkt if q == "poly" else v for q, v in qd.items() if q != "href"} for qd in quads]).to_csv(
        key / "quads.csv", index=False)

    def counts(differ, other_name):
        return {"disagree": int(len(differ)),
                f"olmoearth_kelp_{other_name}_none": int((olm[differ] == 1).sum()),
                f"{other_name}_kelp_olmoearth_none": int((olm[differ] == 0).sum()),
                "by_coast": {c: int((coast[differ] == c).sum()) for c in s20.COASTS.values()}}

    summary = {"year": YEAR, "oe_inferencex": ver, "quads": len(quads),
               "quad_dates": sorted({q["date"] for q in quads}), "kd_cutoff": float(cut),
               "scored": int(ok.sum()), "kept": int(len(k)), "left_out_by_naip": int(ok.sum() - len(k)),
               "kept_kd_coverage_below_half": int((cover[k] < s20.MIN_COVERAGE).sum()),
               "kelpwatch_set": {**counts(differ_kw, "kelpwatch"), "census": bool(kw_census),
                                 "labeled": int(len(kw_set))},
               "kd_set": {**counts(differ_kd, "kd"), "census": bool(kd_census), "labeled": int(len(kd_set))},
               "in_both_sets": int(len(set(kw_pos) & set(kd_pos))),
               "decoys": {"kelp": int(len(dk)), "none": int(len(dn))}, "chips": len(ids), "set": digest,
               "chips_with_grey_px": int(sum(rw["grey_px"] > 0 for rw in rows)),
               "stretch": {"low": lo.tolist(), "high": hi.tolist()}}
    (key / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"{len(ids)} chips, set {digest}")
    print(f"key.csv SHA-256 {n22.sha256(key / 'key.csv')}")


if __name__ == "__main__":
    main()
