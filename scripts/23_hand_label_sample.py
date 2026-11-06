"""Hand-label check, step 1 (prereg_hand_labels_2024.md): draw the cells, fetch their NAIP 2024 chips, write the key.

Input:  data/processed/predictions/ts_base_<i>_2024Q2_cells.csv   script 08, the five base local runs (cells, labels,
                                                                  calls)
        USDA's NAIP image service and its 2024 California image dates, both read over the network
Output: <out>/blind/H001.png ... and <out>/blind/index.js          what the labeler sees; the only part copied to the Mac
        <out>/key/key.csv                                          which chip is which cell, with both maps' classes
        <out>/key/pairs.csv, pairs.json                            oe-inferencex's sample of the disagreements
        <out>/key/olmoearth_2024Q2.tif, kelpwatch_2024Q2.tif       the two maps on the 30 m Kelpwatch grid
        <out>/key/raw/H001.npy ...                                 each chip's NAIP pixels (4 bands, uint8)

    python scripts/23_hand_label_sample.py --out <dir>

Cells: the 2024 cells of the two test coasts that script 08 scores (label kelp or no kelp, coverage >= 0.5 in every
base run, a call from every base run), whose centre a NAIP 2024 exposure covers and which every exposure touching them
dates to Q2. OlmoEarth's map is the call of at least 3 of the 5 base runs; Kelpwatch's is its 2024 Q2 label. Seeds
(oe-inferencex 0; numpy default_rng([0, 1]) for the decoys and default_rng([0, 2]) for the order), budget, chip size
and the date window are fixed here and in the preregistration.
"""

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from matplotlib.path import Path as MPath
from matplotlib.transforms import Bbox
from PIL import Image, ImageDraw
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from rasterio.warp import transform as warp_transform

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kelp.metrics import ABSENT, PRESENT

spec = importlib.util.spec_from_file_location("s20", ROOT / "scripts" / "20_index_baseline.py")
s20 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s20)

NAIP = "https://apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer"
DATES = ("https://services.arcgis.com/LLVEmB8Lsae3Um4s/arcgis/rest/services/"
         "2024_California_Image_Dates/FeatureServer/0")
Q2 = ("2024-04-01", "2024-06-30")
BUDGET, DECOYS, SEED = 100, 25, 0
EPSG, CELL = 32611, 30.0
HALF, PX, GAP = 150.0, 500, 12  # chips cover 300 m at 0.6 m; GAP px between the two panels
CELL_PX = int(round(CELL / (2 * HALF / PX)))  # 50: the cell's width in chip pixels


def get(url, params, tries=4):
    """GET with retries, for network errors and for a JSON error from an ArcGIS service alike."""
    q = url + "?" + urllib.parse.urlencode(params)
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": "kelp-thesis"}),
                                        timeout=120) as r:
                data = r.read()
            if data[:1] == b"{" and b'"error"' in data[:200]:
                raise OSError(data[:400].decode(errors="replace"))
            return data
        except OSError as exc:
            if k == tries - 1:
                raise SystemExit(f"{url}: {exc}")
            time.sleep(5 * 2 ** k)


def exposures(env):
    """The NAIP 2024 exposures over env (xmin, ymin, xmax, ymax in EPSG:32611), as [(IDATE, [ring arrays])]."""
    out, offset = [], 0
    while True:
        js = json.loads(get(DATES + "/query", {
            "where": "1=1", "geometry": ",".join(f"{v:.0f}" for v in env), "geometryType": "esriGeometryEnvelope",
            "inSR": EPSG, "spatialRel": "esriSpatialRelIntersects", "outFields": "IDATE", "returnGeometry": "true",
            "outSR": EPSG, "geometryPrecision": 1, "resultOffset": offset, "resultRecordCount": 1000, "f": "json"}))
        feats = js.get("features", [])
        out += [(str(f["attributes"]["IDATE"]), [np.asarray(r, float) for r in f["geometry"]["rings"]]) for f in feats]
        if not (js.get("exceededTransferLimit") and feats):
            return out
        offset += len(feats)


def exposure_dates(cx, cy, feats):
    """For each 30 m cell centred at (cx, cy): the dates of every exposure with a ring touching or enclosing its
    square (a hole counts too, which can only leave more cells out), and whether an exposure covers its centre."""
    touch, centre = [set() for _ in range(len(cx))], np.zeros(len(cx), bool)
    h = CELL / 2
    for date, rings in feats:
        v = np.vstack(rings)
        near = np.flatnonzero((cx + h >= v[:, 0].min()) & (cx - h <= v[:, 0].max())
                              & (cy + h >= v[:, 1].min()) & (cy - h <= v[:, 1].max()))
        if not len(near):
            continue
        paths = [MPath(r) for r in rings]
        inside = sum(p.contains_points(np.column_stack([cx[near], cy[near]])).astype(int) for p in paths) % 2 == 1
        centre[near[inside]] = True
        for i in near:
            box = Bbox.from_extents(cx[i] - h, cy[i] - h, cx[i] + h, cy[i] + h)
            if any(p.intersects_bbox(box, filled=True) for p in paths):
                touch[i].add(date)
    return touch, centre


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = Path(ap.parse_args().out)
    blind, key = out / "blind", out / "key"
    blind.mkdir(parents=True)
    (key / "raw").mkdir(parents=True)

    # Cells scored by script 08 on the two test coasts, with a call from every base run.
    runs, ref = s20.load_runs(2024)
    calls = np.column_stack([runs[n].pred.to_numpy(float) for n in s20.BASE])
    label = ref.label.to_numpy()
    ok = (np.isin(label, [PRESENT, ABSENT]) & ref.role.isin(list(s20.COASTS)).to_numpy()
          & np.logical_and.reduce([runs[n].coverage.to_numpy(float) >= s20.MIN_COVERAGE for n in s20.BASE])
          & ~np.isnan(calls).any(axis=1))
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    coast = ref.role.map(s20.COASTS).to_numpy()

    # An exposure must cover the cell's centre, and every exposure touching the cell must be dated in Q2 2024.
    m = np.flatnonzero(ok)
    feats = exposures((x[m].min() - 1000, y[m].min() - 1000, x[m].max() + 1000, y[m].max() + 1000))
    print(f"NAIP 2024 exposures over the test coasts: {len(feats)}, dated "
          f"{', '.join(sorted({d for d, _ in feats}))}")
    touch, centre = exposure_dates(x[m], y[m], feats)
    good = centre & np.array([all(Q2[0] <= d <= Q2[1] for d in s) for s in touch])
    keep = np.zeros(len(ok), bool)
    keep[m[good]] = True
    when = dict(zip(m, (";".join(sorted(s)) for s in touch)))
    for c in s20.COASTS.values():
        print(f"{c}: {int((ok & (coast == c)).sum())} scored cells, {int((keep & (coast == c)).sum())} kept "
              f"(the rest are not imaged in Q2 2024, or not wholly)")

    # The two maps on the 30 m grid (255 = no data), and the disagreements among the kept cells.
    olm = (np.nansum(calls, axis=1) >= 3).astype(np.uint8)
    kw = (label == PRESENT).astype(np.uint8)
    k = np.flatnonzero(keep)
    col = np.rint((x[k] - x[k].min()) / CELL).astype(int)
    row = np.rint((y[k].max() - y[k]) / CELL).astype(int)
    assert np.allclose(x[k], x[k].min() + col * CELL) and np.allclose(y[k], y[k].max() - row * CELL), \
        "cells are not on one 30 m grid"
    at = {(r, c): i for r, c, i in zip(row, col, k)}
    assert len(at) == len(k), "two cells share a grid position"
    prof = {"driver": "GTiff", "height": int(row.max()) + 1, "width": int(col.max()) + 1, "count": 1,
            "dtype": "uint8", "nodata": 255, "crs": f"EPSG:{EPSG}",
            "transform": from_origin(x[k].min() - CELL / 2, y[k].max() + CELL / 2, CELL, CELL)}
    for name, v in (("olmoearth", olm), ("kelpwatch", kw)):
        a = np.full((prof["height"], prof["width"]), 255, np.uint8)
        a[row, col] = v[k]
        with rasterio.open(key / f"{name}_2024Q2.tif", "w", **prof) as dst:
            dst.write(a, 1)
    differ = k[olm[k] != kw[k]]
    print(f"kept cells: {len(k)}; the maps differ on {len(differ)} "
          f"(OlmoEarth kelp, Kelpwatch none: {int((olm[differ] == 1).sum())}; the reverse: "
          f"{int((olm[differ] == 0).sum())})")

    # The disagreement sample, drawn by oe-inferencex so that its estimate can read it back.
    budget = min(BUDGET, len(differ))
    oe = Path(sys.executable).with_name("oe-inferencex")
    r = subprocess.run([str(oe), "sample", str(key / "olmoearth_2024Q2.tif"), "--other",
                        str(key / "kelpwatch_2024Q2.tif"), "--budget", str(budget), "--patch", "1", "--seed",
                        str(SEED), "--out", str(key / "pairs.csv")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    print(r.stdout.strip())
    pairs = pd.read_csv(key / "pairs.csv")
    side = json.loads((key / "pairs.json").read_text())
    assert side["n_disagree"] == len(differ) and side["n_population"] == len(k), \
        f"oe-inferencex counts {side['n_disagree']} of {side['n_population']}, here {len(differ)} of {len(k)}"
    pos = np.array([at[(int(a), int(b))] for a, b in zip(pairs.pixel_row, pairs.pixel_col)])
    assert len(set(pos)) == len(pos) == budget
    assert (pairs.class_a.to_numpy() == olm[pos]).all() and (pairs.class_b.to_numpy() == kw[pos]).all()
    assert (olm[pos] != kw[pos]).all()

    # Decoys among the agreements, then one shuffled order for all chips.
    agree = k[olm[k] == kw[k]]
    rng = np.random.default_rng([SEED, 1])
    dk = rng.choice(agree[kw[agree] == 1], DECOYS, replace=False)
    dn = rng.choice(agree[kw[agree] == 0], DECOYS, replace=False)
    picked = ([(i, "disagree", j) for j, i in enumerate(pos)] + [(i, "decoy_kelp", -1) for i in dk]
              + [(i, "decoy_none", -1) for i in dn])
    order = np.random.default_rng([SEED, 2]).permutation(len(picked))
    lon, lat = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(x), list(y))
    rows = []
    for h, o in enumerate(order, 1):
        i, stratum, j = picked[o]
        rows.append({"id": f"H{h:03d}", "station": ref.index[i], "coast": coast[i], "stratum": stratum,
                     "pairs_row": j, "olmoearth": int(olm[i]), "kelpwatch": int(kw[i]),
                     **{n: int(calls[i, b]) for b, n in enumerate(s20.BASE)}, "x": x[i], "y": y[i],
                     "lon": round(lon[i], 6), "lat": round(lat[i], 6), "exposure_dates": when[i]})

    # Chips, fetched and written in chip order.
    raw = []
    for rw in rows:
        b = (rw["x"] - HALF, rw["y"] - HALF, rw["x"] + HALF, rw["y"] + HALF)
        data = get(NAIP + "/exportImage", {
            "bbox": ",".join(f"{v:.1f}" for v in b), "bboxSR": EPSG, "imageSR": EPSG, "size": f"{PX},{PX}",
            "format": "tiff", "pixelType": "U8", "interpolation": "RSP_NearestNeighbor",
            "mosaicRule": json.dumps({"where": "year_ts=2024"}), "renderingRule": json.dumps({"rasterFunction": "None"}),
            "f": "image"})
        with MemoryFile(data) as mf, mf.open() as src:
            a = src.read()
            if src.crs is not None:  # the message names the chip only: the log must not tie an id to a place
                assert np.allclose(tuple(src.bounds), b, atol=0.6), f"{rw['id']}: chip bounds differ from the request"
        assert a.shape == (4, PX, PX) and a.dtype == np.uint8 and a.any(), f"{rw['id']}: chip {a.shape}, empty?"
        np.save(key / "raw" / f"{rw['id']}.npy", a)
        raw.append(a)
    sub = np.stack([a[:, ::4, ::4] for a in raw])  # one stretch for all chips, from every 4th pixel
    lo = np.percentile(sub, 0.5, axis=(0, 2, 3))
    hi = np.percentile(sub, 99.5, axis=(0, 2, 3))
    print("stretch (band: low, high): " + ", ".join(f"{b + 1}: {lo[b]:.0f}, {hi[b]:.0f}" for b in range(4)))

    def show(a, bands):
        return np.dstack([np.clip((a[b] - lo[b]) / max(hi[b] - lo[b], 1.0) * 255, 0, 255).astype(np.uint8)
                          for b in bands])

    c0, c1 = PX // 2 - CELL_PX // 2 - 1, PX // 2 + CELL_PX // 2  # the outline sits just outside the cell's pixels
    for rw, a in zip(rows, raw):
        img = Image.new("RGB", (2 * PX + GAP, PX), (40, 40, 40))
        for ox, bands in ((0, (0, 1, 2)), (PX + GAP, (3, 0, 1))):  # true color; color infrared (NIR, red, green)
            img.paste(Image.fromarray(show(a.astype(float), bands)), (ox, 0))
            ImageDraw.Draw(img).rectangle([ox + c0, c0, ox + c1, c1], outline=(255, 230, 0), width=1)
        img.save(blind / f"{rw['id']}.png")

    ids = [rw["id"] for rw in rows]
    digest = hashlib.sha256(b"".join((blind / f"{i}.png").read_bytes() for i in ids)).hexdigest()[:16]
    (blind / "index.js").write_text(f"window.CHIPS = {json.dumps(ids)};\nwindow.SET = {json.dumps(digest)};\n")
    pd.DataFrame(rows).to_csv(key / "key.csv", index=False)
    print(f"{len(ids)} chips ({budget} disagreements, {2 * DECOYS} decoys), set {digest}")
    print(f"key.csv SHA-256 {sha256(key / 'key.csv')}")
