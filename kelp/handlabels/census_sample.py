"""Hand-label census (protocols/hand_labels/prereg_hand_labels_2024_amendment4_census.md), step 1: chips for the 118 disagreements the first
sample left out, 50 new decoys and 20 repeats, and a new key.

Input:  <first>/key/key.csv, pairs.csv, olmoearth_2024Q2.tif, kelpwatch_2024Q2.tif, raw/H001.npy ...   job 1682812
        <first>/blind/H001.png ...                       the first chips, to check that a repeat is drawn the same
        data/processed/predictions/ts_base_<i>_2024Q2_cells.csv   to check the key's two maps against
        USDA's NAIP image service and its 2024 California image dates, both read over the network
Output: <out>/blind/C001.png ..., index.js, data/C001.js ...    what the labeler sees; the only part copied to the Mac
        <out>/key/key.csv                                      which chip is which cell, with both maps' classes
        <out>/key/raw/C001.npy ...                             each chip's NAIP pixels (4 bands, uint8)

    python -m kelp census-sample --first <dir job 1682812 wrote> --out <dir>

The population is the first job's: the 9,926 kept cells of its two maps, OlmoEarth (kelp where at least 3 of the 5
base local runs call kelp) and Kelpwatch's 2024 Q2 label, and the 218 cells where they differ. New chips are fetched
and drawn as step 1 of the first check (kelp.handlabels.sample) does, with the contrast stretch that job computed,
recomputed here from its saved pixels and checked against its log. A repeat is drawn from the first job's saved pixels
and checked to match its first chip pixel for pixel. Seeds: numpy default_rng([0, 3]) for the decoys, [0, 4] for the
repeats, [0, 5] for the order. Nothing printed ties a chip id to a place or a class.
"""

import argparse
import base64
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL import Image, ImageDraw
from rasterio.warp import transform as warp_transform

from kelp.metrics import PRESENT

from kelp.baseline import index as s20
from kelp.handlabels import sample as s23

N_POP, N_DISAGREE, N_FIRST, N_NEW = 9926, 218, 100, 118
DECOYS, REPEATS, SEED = 25, 20, 0
LOGGED = ((1, 216), (33, 209), (52, 201), (1, 207))  # job 1682812's log: "stretch (band: low, high)", rounded


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def population(first):
    """The first job's two maps, checked cell by cell against the base runs and Kelpwatch labels they were made from.
    Returns (runs, ref, kept ref rows in ascending order, OlmoEarth call, Kelpwatch call, coast, grid (row, col) of each
    ref row, the maps' transform and shape)."""
    key = Path(first) / "key"
    with rasterio.open(key / "olmoearth_2024Q2.tif") as s:
        A, T = s.read(1), s.transform
    with rasterio.open(key / "kelpwatch_2024Q2.tif") as s:
        B = s.read(1)
        assert s.transform == T and B.shape == A.shape and ((A == 255) == (B == 255)).all(), "the two maps differ in shape"
    runs, ref = s20.load_runs(2024)
    assert ref.index.is_unique, "two cells share a station"
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    fin = np.isfinite(x) & np.isfinite(y)
    col = np.where(fin, np.rint((np.nan_to_num(x) - T.c) / s23.CELL - 0.5), -1).astype(int)
    row = np.where(fin, np.rint((T.f - np.nan_to_num(y)) / s23.CELL - 0.5), -1).astype(int)
    on = fin & (row >= 0) & (row < A.shape[0]) & (col >= 0) & (col < A.shape[1])
    kept = np.zeros(len(ref), bool)
    kept[on] = A[row[on], col[on]] != 255
    k = np.flatnonzero(kept)
    assert len(k) == (A != 255).sum() == N_POP, f"{len(k)} kept cells, {(A != 255).sum()} on the maps, not {N_POP}"
    assert len({(int(row[i]), int(col[i])) for i in k}) == len(k), "two kept cells share a grid position"
    assert np.allclose(x[k], T.c + (col[k] + 0.5) * s23.CELL, rtol=0, atol=1.0) and \
        np.allclose(y[k], T.f - (row[k] + 0.5) * s23.CELL, rtol=0, atol=1.0), "a kept cell is off its grid square"
    calls = np.column_stack([runs[n].pred.to_numpy(float) for n in s20.BASE])
    olm = np.full(len(ref), -1)
    kw = np.full(len(ref), -1)
    olm[k], kw[k] = A[row[k], col[k]], B[row[k], col[k]]
    assert (olm[k] == (np.nansum(calls[k], axis=1) >= 3)).all(), "the OlmoEarth map differs from the base runs"
    assert (kw[k] == (ref.label.to_numpy()[k] == PRESENT)).all(), "the Kelpwatch map differs from the labels"
    assert not np.isnan(calls[k]).any(), "a kept cell lacks a base run's call"
    coast = ref.role.map(s20.COASTS).to_numpy()
    assert pd.notna(coast[k]).all(), "a kept cell is not on a test coast"
    return runs, ref, k, olm, kw, coast, row, col, T, A.shape


def first_parts(first, ref, k, olm, kw, row, col):
    """The first job's key, its 100 disagreements (in pairs.csv order) and its 50 decoys, as ref rows."""
    key = Path(first) / "key"
    fk = pd.read_csv(key / "key.csv")
    pos = {s: i for i, s in enumerate(ref.index)}
    fk["ref_row"] = [pos[s] for s in fk.station]
    dis = fk[fk.stratum == "disagree"].sort_values("pairs_row")
    assert list(dis.pairs_row) == list(range(N_FIRST)), "the first key does not hold 100 disagreements"
    pairs = pd.read_csv(key / "pairs.csv")
    assert len(pairs) == N_FIRST
    r = dis.ref_row.to_numpy()
    assert (pairs.pixel_row.to_numpy() == row[r]).all() and (pairs.pixel_col.to_numpy() == col[r]).all(), \
        "pairs.csv and the first key place a disagreement differently"
    assert (dis.olmoearth.to_numpy() == olm[r]).all() and (dis.kelpwatch.to_numpy() == kw[r]).all()
    assert (olm[r] != kw[r]).all() and np.isin(r, k).all()
    dec = fk[fk.stratum.str.startswith("decoy")]
    assert len(dec) == 2 * DECOYS and (olm[dec.ref_row] == kw[dec.ref_row]).all()
    return fk, dis, dec


def stretch(first, fk):
    """The contrast stretch of job 1682812, recomputed from its saved pixels exactly as it computed it."""
    raw = [np.load(Path(first) / "key" / "raw" / f"{i}.npy") for i in fk.id]  # key.csv is in chip order
    sub = np.stack([a[:, ::4, ::4] for a in raw])
    lo = np.percentile(sub, 0.5, axis=(0, 2, 3))
    hi = np.percentile(sub, 99.5, axis=(0, 2, 3))
    got = tuple((int(f"{lo[b]:.0f}"), int(f"{hi[b]:.0f}")) for b in range(4))
    assert got == LOGGED, f"the recomputed stretch {got} is not the logged one {LOGGED}"
    return lo, hi


def draw(a, lo, hi):
    """One chip as step 1 of the first check draws it: true color, then color infrared, the cell outlined."""
    def show(v, bands):
        return np.dstack([np.clip((v[b] - lo[b]) / max(hi[b] - lo[b], 1.0) * 255, 0, 255).astype(np.uint8)
                          for b in bands])

    PX, GAP = s23.PX, s23.GAP
    c0, c1 = PX // 2 - s23.CELL_PX // 2 - 1, PX // 2 + s23.CELL_PX // 2
    img = Image.new("RGB", (2 * PX + GAP, PX), (40, 40, 40))
    for ox, bands in ((0, (0, 1, 2)), (PX + GAP, (3, 0, 1))):
        img.paste(Image.fromarray(show(a.astype(float), bands)), (ox, 0))
        ImageDraw.Draw(img).rectangle([ox + c0, c0, ox + c1, c1], outline=(255, 230, 0), width=1)
    return img


def fetch(cx, cy):
    """One chip's NAIP 2024 pixels, requested as step 1 of the first check requests them."""
    from rasterio.io import MemoryFile
    b = (cx - s23.HALF, cy - s23.HALF, cx + s23.HALF, cy + s23.HALF)
    data = s23.get(s23.NAIP + "/exportImage", {
        "bbox": ",".join(f"{v:.1f}" for v in b), "bboxSR": s23.EPSG, "imageSR": s23.EPSG,
        "size": f"{s23.PX},{s23.PX}", "format": "tiff", "pixelType": "U8", "interpolation": "RSP_NearestNeighbor",
        "mosaicRule": json.dumps({"where": "year_ts=2024"}), "renderingRule": json.dumps({"rasterFunction": "None"}),
        "f": "image"})
    with MemoryFile(data) as mf, mf.open() as src:
        a = src.read()
        if src.crs is not None:  # no message names a chip: the log must not tie an id to a place or a stratum
            assert np.allclose(tuple(src.bounds), b, atol=0.6), "a chip's bounds differ from the request"
    assert a.shape == (4, s23.PX, s23.PX) and a.dtype == np.uint8 and a.any(), f"a chip is {a.shape} or empty"
    return a


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    first, out = Path(args.first), Path(args.out)

    runs, ref, k, olm, kw, coast, row, col, T, shape = population(first)
    fk, dis, dec = first_parts(first, ref, k, olm, kw, row, col)
    lo, hi = stretch(first, fk)

    # The 118 disagreements the first sample left out.
    differ = k[olm[k] != kw[k]]
    assert len(differ) == N_DISAGREE, f"{len(differ)} disagreements, not {N_DISAGREE}"
    new = differ[~np.isin(differ, dis.ref_row.to_numpy())]
    assert len(new) == N_NEW, f"{len(new)} unlabeled disagreements, not {N_NEW}"
    print(f"disagreements: {len(differ)}; not in the first sample: {len(new)} (OlmoEarth kelp, Kelpwatch none: "
          f"{int((olm[new] == 1).sum())}; the reverse: {int((olm[new] == 0).sum())}; "
          + ", ".join(f"{c} coast {int((coast[new] == c).sum())}" for c in s20.COASTS.values()) + ")")

    # 50 new decoys among the agreements the first decoys left, then 20 repeats of the first disagreements.
    agree = k[olm[k] == kw[k]]
    left = agree[~np.isin(agree, dec.ref_row.to_numpy())]
    assert len(agree) == N_POP - N_DISAGREE and len(left) == len(agree) - 2 * DECOYS
    rng = np.random.default_rng([SEED, 3])
    dk = rng.choice(left[kw[left] == 1], DECOYS, replace=False)
    dn = rng.choice(left[kw[left] == 0], DECOYS, replace=False)
    rep = dis.iloc[np.random.default_rng([SEED, 4]).choice(N_FIRST, REPEATS, replace=False)]
    picked = ([(int(i), "disagree", "") for i in new] + [(int(i), "decoy_kelp", "") for i in dk]
              + [(int(i), "decoy_none", "") for i in dn]
              + [(int(i), "repeat", h) for i, h in zip(rep.ref_row, rep.id)])
    assert len({p[0] for p in picked if p[1] != "repeat"}) == len(picked) - REPEATS, "a new cell was drawn twice"
    order = np.random.default_rng([SEED, 5]).permutation(len(picked))

    # Every new cell is still covered by a NAIP 2024 exposure dated in Q2, as the first job required of the population.
    fresh = np.array([p[0] for p in picked if p[1] != "repeat"])
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    feats = s23.exposures((x[fresh].min() - 1000, y[fresh].min() - 1000, x[fresh].max() + 1000, y[fresh].max() + 1000))
    touch, centre = s23.exposure_dates(x[fresh], y[fresh], feats)
    assert centre.all() and all(s and all(s23.Q2[0] <= d <= s23.Q2[1] for d in s) for s in touch), \
        "a new cell is not wholly imaged in Q2 2024 now"
    when = dict(zip(fresh, (";".join(sorted(s)) for s in touch)))
    when.update({int(i): d for i, d in zip(rep.ref_row, rep.exposure_dates)})

    blind, key = out / "blind", out / "key"
    (blind / "data").mkdir(parents=True)
    (key / "raw").mkdir(parents=True)
    calls = np.column_stack([runs[n].pred.to_numpy(float) for n in s20.BASE])
    lon, lat = warp_transform(f"EPSG:{s23.EPSG}", "EPSG:4326", list(x[[p[0] for p in picked]]),
                              list(y[[p[0] for p in picked]]))
    rows = []
    for h, o in enumerate(order, 1):
        i, stratum, f = picked[o]
        rows.append({"id": f"C{h:03d}", "station": ref.index[i], "coast": coast[i], "stratum": stratum, "first_id": f,
                     "olmoearth": int(olm[i]), "kelpwatch": int(kw[i]),
                     **{n: int(calls[i, b]) for b, n in enumerate(s20.BASE)}, "x": x[i], "y": y[i],
                     "lon": round(lon[o], 6), "lat": round(lat[o], 6), "exposure_dates": when[i]})

    # Chips in chip order: a repeat from the first job's pixels (checked against its first chip), the rest fetched.
    # Every file is written after the loop and given one modification time, so file times do not single out repeats.
    n_fetched, n_bad, chips = 0, 0, []
    for rw in rows:
        if rw["stratum"] == "repeat":
            a = np.load(first / "key" / "raw" / f"{rw['first_id']}.npy")
            img = draw(a, lo, hi)
            with Image.open(first / "blind" / f"{rw['first_id']}.png") as old:
                n_bad += not np.array_equal(np.asarray(old.convert("RGB")), np.asarray(img))
        else:
            a = fetch(rw["x"], rw["y"])
            img = draw(a, lo, hi)
            n_fetched += 1
        chips.append((rw["id"], a, img))
    assert n_bad == 0, f"{n_bad} repeats are not drawn as their first chips"  # no id: the log must not name a repeat
    for cid, a, img in chips:
        np.save(key / "raw" / f"{cid}.npy", a)
        img.save(blind / f"{cid}.png")

    # What the page reads: index.js, and each chip's bytes as base64 in data/<id>.js (as the page now loads them).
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
    counts = pd.Series([rw["stratum"] for rw in rows]).value_counts().to_dict()
    print(f"{len(ids)} chips ({', '.join(f'{s} {counts[s]}' for s in ('disagree', 'decoy_kelp', 'decoy_none', 'repeat'))}"
          f"; {n_fetched} fetched), set {digest}")
    print(f"key.csv SHA-256 {sha256(key / 'key.csv')}")


if __name__ == "__main__":
    main()
