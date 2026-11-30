"""Hand labels on NAIP 2022 (prereg_hand_labels_2022.md), step 1: the kept cells, the chips and the key.

Input:  data/processed/predictions/ts_base_<i>_2022Q2_cells.csv   the five base local runs in 2022 Q2 (cells, labels,
                                                                  calls)
        Microsoft Planetary Computer's NAIP catalog and its 2022 quarter quads, read over the network (free, an
        anonymous access token per read)
Output: <out>/blind/Y001.png ..., index.js, data/Y001.js ...     what the labeler sees; the only part copied to the Mac
        <out>/key/key.csv                                       which chip is which cell, with both maps' classes
        <out>/key/raw/Y001.npy ...                              each chip's NAIP pixels (4 bands, uint8; 0 = no quad)
        <out>/key/olmoearth_2022Q2.tif, kelpwatch_2022Q2.tif    the two maps on the 30 m Kelpwatch grid
        <out>/key/quads.csv, summary.json                       the quads read, and the counts the log leaves out
        <out>/key/pairs.csv, pairs.json                         only if more than 400 cells disagree (the sample)

    python -m kelp naip2022-sample --out <dir>

Cells: the 2022 Q2 cells of the two test coasts kept by the 2024 rules (label kelp or no kelp, coverage >= 0.5 in
every base run, a call from every base run), whose centre a 2022 quad's raster covers and whose 30 m square only
quads dated in Q2 2022 touch. A quad's NAD83 UTM coordinates are read as WGS84 UTM of the same zone (no datum shift)
and warped to EPSG:32611 by nearest neighbour. A quad has a pixel if it lies inside the quad's raster and its four
bands are not all 0. Each chip comes whole from the first quad (by date, then name) that has every one of its pixels;
only if none does, each pixel comes from the first quad that has it; pixels no quad has stay 0 and are drawn grey.
Seeds: oe-inferencex 0 (only if more than 400 disagree), numpy default_rng([2022, 1]) for the decoys, [2022, 2] for the
order. Before labeling, the log prints only the number of kept cells and of chips.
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
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import shapely
from PIL import Image, ImageDraw
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.errors import RasterioIOError
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform as warp_transform

from kelp.metrics import ABSENT, PRESENT

from kelp.baseline import index as s20
from kelp.handlabels import sample as s23

YEAR = 2022
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/naip"
Q2 = ("2022-04-01", "2022-06-30")
CAP, DECOYS, SEED = 400, 25, 2022
INFERENCEX = "1.20.1"
EPSG, CELL, HALF, PX = s23.EPSG, s23.CELL, s23.HALF, s23.PX
RES = 2 * HALF / PX  # 0.6 m
NAD83_UTM = {26910: 32610, 26911: 32611}  # read as WGS84 UTM of the same zone: no datum shift
GREY = 128
ENV = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
       "GDAL_HTTP_MAX_RETRY": "5", "GDAL_HTTP_RETRY_DELAY": "3"}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fetch_json(url, body=None, tries=8):
    """GET (or POST a JSON body) with retries (waits of 5 s doubling up to 60 s, about 4 minutes in all, for the
    token service's rate limit too). No message carries the URL's query or a token."""
    data = None if body is None else json.dumps(body).encode()
    hdr = {"User-Agent": "kelp-thesis", **({"Content-Type": "application/json"} if body is not None else {})}
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdr), timeout=120) as r:
                return json.loads(r.read())
        except (OSError, ValueError) as exc:
            if k == tries - 1:
                raise SystemExit(f"{url.split('?')[0]}: {type(exc).__name__}")
            time.sleep(min(60, 5 * 2 ** k))


def token():
    """A freshly requested anonymous access token for the NAIP container."""
    return fetch_json(TOKEN)["token"]


def stac_items(bbox, year=YEAR):
    """The NAIP items of year (2022 by default) over bbox (lon/lat), as [(name, date, href)] sorted by date and then
    name."""
    out, body, url = [], {"collections": ["naip"], "bbox": list(bbox),
                          "datetime": f"{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z", "limit": 500}, STAC
    while True:
        js = fetch_json(url, body)
        out += [(f["id"], f["properties"]["datetime"][:10], f["assets"]["image"]["href"]) for f in js["features"]]
        nxt = [ln for ln in js.get("links", []) if ln.get("rel") == "next"]
        if not nxt:
            break
        url, body = nxt[0]["href"], nxt[0].get("body", body)
    assert len({n for n, _, _ in out}) == len(out), "an item came back twice"
    return sorted(out, key=lambda t: (t[1], t[0]))


def opened(href, fn, tries=4):
    """fn(dataset) on the quad at href, opened with a fresh token; retried on network errors."""
    for k in range(tries):
        try:
            with rasterio.open(f"{href}?{token()}") as src:
                return fn(src)
        except RasterioIOError as exc:
            if k == tries - 1:
                raise SystemExit(f"a quad could not be read: {type(exc).__name__}")
            time.sleep(5 * 2 ** k)


def footprint(src):
    """A quad's raster bounds as a polygon in EPSG:32611, its NAD83 UTM zone read as WGS84 UTM (no datum shift);
    each edge densified, since a zone 10 quad is not a rectangle in zone 11."""
    epsg = src.crs.to_epsg() or src.crs.to_epsg(confidence_threshold=20)  # a GeoTIFF may lack the authority code
    assert epsg in NAD83_UTM, f"a quad is in EPSG:{epsg}, not NAD83 UTM 10 or 11"
    b, t = src.bounds, np.linspace(0, 1, 41)
    xs = np.concatenate([b.left + (b.right - b.left) * t, np.full(41, b.right), b.right - (b.right - b.left) * t,
                         np.full(41, b.left)])
    ys = np.concatenate([np.full(41, b.top), b.top - (b.top - b.bottom) * t, np.full(41, b.bottom),
                         b.bottom + (b.top - b.bottom) * t])
    x2, y2 = warp_transform(CRS.from_epsg(NAD83_UTM[epsg]), CRS.from_epsg(EPSG), list(xs), list(ys))
    return epsg, shapely.Polygon(zip(x2, y2))


def keep_rule(cx, cy, polys, dates, q2=Q2):
    """For each cell centred at (cx, cy): whether a quad covers its centre and every quad touching its 30 m square
    is dated in Q2 (q2: first and last day, 2022 by default), and the dates of the quads touching it."""
    tree = shapely.STRtree(polys)
    h = CELL / 2
    keep, when = np.zeros(len(cx), bool), []
    for i, (x, y) in enumerate(zip(cx, cy)):
        centre = tree.query(shapely.Point(x, y), predicate="covered_by")
        touch = tree.query(shapely.box(x - h, y - h, x + h, y + h), predicate="intersects")
        ds = sorted({dates[j] for j in touch})
        keep[i] = len(centre) > 0 and all(q2[0] <= d <= q2[1] for d in ds)
        when.append(";".join(ds))
    return keep, when


def compose(arrays):
    """The seam rule on the quads' warped pixels, in quad order: the whole chip from the first quad that has every
    pixel, else each pixel from the first quad that has it. Returns the chip, its valid mask and the quads used."""
    for j, a in enumerate(arrays):
        if a.any(axis=0).all():
            return a, np.ones(a.shape[1:], bool), [j]
    out = np.zeros_like(arrays[0])
    got = np.zeros(arrays[0].shape[1:], bool)
    used = []
    for j, a in enumerate(arrays):
        take = a.any(axis=0) & ~got
        if take.any():
            out[:, take] = a[:, take]
            got |= take
            used.append(j)
    return out, got, used


def warp_array(src, epsg, dst):
    """src's pixels on the chip grid dst (PX by PX, EPSG:32611) by nearest neighbour, its NAD83 UTM zone read as
    WGS84 UTM. No nodata is set, so pixels outside src stay 0 and every value inside is copied as it is (with a
    destination nodata of 0, GDAL would nudge a real 0 to 1)."""
    with WarpedVRT(src, src_crs=CRS.from_epsg(NAD83_UTM[epsg]), crs=CRS.from_epsg(EPSG), transform=dst, width=PX,
                   height=PX, resampling=Resampling.nearest) as v:
        a = v.read()
    assert a.shape == (4, PX, PX) and a.dtype == np.uint8, f"a chip read gave {a.shape} {a.dtype}"
    return a


def chip(cx, cy, quads, tree):
    """One chip's pixels: the 300 m square around (cx, cy) on the 0.6 m EPSG:32611 grid, warped by nearest
    neighbour from every quad whose raster touches it."""
    sq = shapely.box(cx - HALF, cy - HALF, cx + HALF, cy + HALF)
    js = sorted(tree.query(sq, predicate="intersects"), key=lambda j: (quads[j]["date"], quads[j]["name"]))
    assert js, "a chip touches no quad"
    dst = from_origin(cx - HALF, cy + HALF, RES, RES)

    arrays = []
    for j in js:  # read in quad order, stopping at the first quad that has every pixel
        arrays.append(opened(quads[j]["href"], lambda src, j=j: warp_array(src, quads[j]["epsg"], dst)))
        if arrays[-1].any(axis=0).all():
            break
    a, valid, used = compose(arrays)
    assert valid.any(), "a chip has no pixel from any quad"
    return a, valid, ";".join(quads[js[u]]["name"] for u in used)


def stretch(raws):
    """One contrast stretch for all chips, as script 23 computed it (0.5 and 99.5 percentiles of every 4th pixel),
    with the pixels no quad has left out."""
    sub = np.stack([a[:, ::4, ::4] for a in raws])
    ok = sub.any(axis=1)  # (chips, rows, cols)
    lo = np.array([np.percentile(sub[:, b][ok], 0.5) for b in range(4)])
    hi = np.array([np.percentile(sub[:, b][ok], 99.5) for b in range(4)])
    return lo, hi


def draw(a, lo, hi):
    """One chip as script 23 draws it (true color, then color infrared, the cell outlined), pixels no quad has grey."""
    grey = ~a.any(axis=0)

    def show(v, bands):
        rgb = np.dstack([np.clip((v[b] - lo[b]) / max(hi[b] - lo[b], 1.0) * 255, 0, 255).astype(np.uint8)
                         for b in bands])
        rgb[grey] = GREY
        return rgb

    PXX, GAP = s23.PX, s23.GAP
    c0, c1 = PXX // 2 - s23.CELL_PX // 2 - 1, PXX // 2 + s23.CELL_PX // 2
    img = Image.new("RGB", (2 * PXX + GAP, PXX), (40, 40, 40))
    for ox, bands in ((0, (0, 1, 2)), (PXX + GAP, (3, 0, 1))):
        img.paste(Image.fromarray(show(a.astype(float), bands)), (ox, 0))
        ImageDraw.Draw(img).rectangle([ox + c0, c0, ox + c1, c1], outline=(255, 230, 0), width=1)
    return img


def decoys(agree, kw, seed=SEED):
    """25 agreements where both maps call kelp and 25 where both call none (all of a class if it has fewer), drawn
    in that order from agree (ref rows in file order) with default_rng([2022, 1])."""
    rng = np.random.default_rng([seed, 1])
    ak, an = agree[kw[agree] == 1], agree[kw[agree] == 0]
    dk = rng.choice(ak, min(DECOYS, len(ak)), replace=False)
    dn = rng.choice(an, min(DECOYS, len(an)), replace=False)
    return dk, dn


def scored(year=YEAR):
    """The cells of year (2022 by default) on the two test coasts the 2024 rules score: label kelp or no kelp,
    coverage >= 0.5 in every base run, and a call from every base run. Returns runs, ref, the mask, the calls and each
    cell's coast."""
    runs, ref = s20.load_runs(year)
    assert ref.index.is_unique, "two cells share a station"
    calls = np.column_stack([runs[n].pred.to_numpy(float) for n in s20.BASE])
    label = ref.label.to_numpy()
    ok = (np.isin(label, [PRESENT, ABSENT]) & ref.role.isin(list(s20.COASTS)).to_numpy()
          & np.logical_and.reduce([runs[n].coverage.to_numpy(float) >= s20.MIN_COVERAGE for n in s20.BASE])
          & ~np.isnan(calls).any(axis=1))
    return runs, ref, ok, calls, ref.role.map(s20.COASTS).to_numpy()


def write_maps(key, x, y, k, olm, kw, year=YEAR, extra=None):
    """The two maps (and any in extra, {name: classes}) on the 30 m grid of the kept cells (255 = not kept), as
    <name>_<year>Q2.tif; returns each kept cell's (row, col)."""
    col = np.rint((x[k] - x[k].min()) / CELL).astype(int)
    row = np.rint((y[k].max() - y[k]) / CELL).astype(int)
    assert np.allclose(x[k], x[k].min() + col * CELL) and np.allclose(y[k], y[k].max() - row * CELL), \
        "cells are not on one 30 m grid"
    assert len({(r, c) for r, c in zip(row, col)}) == len(k), "two cells share a grid position"
    prof = {"driver": "GTiff", "height": int(row.max()) + 1, "width": int(col.max()) + 1, "count": 1,
            "dtype": "uint8", "nodata": 255, "crs": f"EPSG:{EPSG}",
            "transform": from_origin(x[k].min() - CELL / 2, y[k].max() + CELL / 2, CELL, CELL)}
    for name, v in (("olmoearth", olm), ("kelpwatch", kw), *(extra or {}).items()):
        a = np.full((prof["height"], prof["width"]), 255, np.uint8)
        a[row, col] = v[k]
        with rasterio.open(key / f"{name}_{year}Q2.tif", "w", **prof) as dst:
            dst.write(a, 1)
    return row, col


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = Path(ap.parse_args(argv).out)
    ver = importlib.metadata.version("olmoearth-inferencex")
    if ver != INFERENCEX:
        raise SystemExit(f"oe-inferencex {ver} is installed; the plan fixes {INFERENCEX}")
    logging.getLogger("rasterio").setLevel(logging.ERROR)  # GDAL retry warnings would name a quad's URL
    blind, key = out / "blind", out / "key"
    (blind / "data").mkdir(parents=True)
    (key / "raw").mkdir(parents=True)

    runs, ref, ok, calls, coast = scored()
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    m = np.flatnonzero(ok)
    lon, lat = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(x[m]), list(y[m]))
    bbox = (min(lon) - 0.02, min(lat) - 0.02, max(lon) + 0.02, max(lat) + 0.02)

    with rasterio.Env(**ENV):
        items = stac_items(bbox)
        quads = []
        for name, date, href in items:
            epsg, poly = opened(href, footprint)
            quads.append({"name": name, "date": date, "href": href, "epsg": epsg, "poly": poly})
        polys = [q["poly"] for q in quads]
        tree = shapely.STRtree(polys)

        good, when_m = keep_rule(x[m], y[m], polys, [q["date"] for q in quads])
        keep = np.zeros(len(ref), bool)
        keep[m[good]] = True
        when = dict(zip(m, when_m))
        k = np.flatnonzero(keep)

        olm = (np.nansum(calls, axis=1) >= 3).astype(np.uint8)
        kw = (ref.label.to_numpy() == PRESENT).astype(np.uint8)
        row, col = write_maps(key, x, y, k, olm, kw)
        differ = k[olm[k] != kw[k]]
        census = len(differ) <= CAP
        if census:
            dis = differ
        else:  # the sample: oe-inferencex draws 400, as in 2024; its output goes to the key folder only
            oe = Path(sys.executable).with_name("oe-inferencex")
            r = subprocess.run([str(oe), "sample", str(key / f"olmoearth_{YEAR}Q2.tif"), "--other",
                                str(key / f"kelpwatch_{YEAR}Q2.tif"), "--budget", str(CAP), "--patch", "1", "--seed",
                                "0", "--out", str(key / "pairs.csv")], capture_output=True, text=True)
            (key / "sample_log.txt").write_text(r.stdout + r.stderr)
            if r.returncode:
                raise SystemExit("oe-inferencex sample failed; see key/sample_log.txt")
            pairs = pd.read_csv(key / "pairs.csv")
            at = {(int(a), int(b)): i for a, b, i in zip(row, col, k)}
            dis = np.array([at[(int(a), int(b))] for a, b in zip(pairs.pixel_row, pairs.pixel_col)])
            assert len(set(dis)) == len(dis) == CAP and (olm[dis] != kw[dis]).all()
            assert (pairs.class_a.to_numpy() == olm[dis]).all() and (pairs.class_b.to_numpy() == kw[dis]).all()
        agree = k[olm[k] == kw[k]]
        dk, dn = decoys(agree, kw)
        picked = ([(int(i), "disagree", j) for j, i in enumerate(dis)] + [(int(i), "decoy_kelp", -1) for i in dk]
                  + [(int(i), "decoy_none", -1) for i in dn])
        assert len({p[0] for p in picked}) == len(picked), "a cell was drawn twice"
        order = np.random.default_rng([SEED, 2]).permutation(len(picked))
        print(f"kept cells: {len(k)}; chips: {len(picked)}")

        lo_, la_ = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(x), list(y))
        rows, raws = [], []
        for h, o in enumerate(order, 1):
            i, stratum, j = picked[o]
            a, valid, used = chip(x[i], y[i], quads, tree)
            raws.append(a)
            rows.append({"id": f"Y{h:03d}", "station": ref.index[i], "coast": coast[i], "stratum": stratum,
                         "pairs_row": j, "olmoearth": int(olm[i]), "kelpwatch": int(kw[i]),
                         **{n: int(calls[i, b]) for b, n in enumerate(s20.BASE)}, "x": x[i], "y": y[i],
                         "lon": round(lo_[i], 6), "lat": round(la_[i], 6), "quad_dates": when[i], "quads_used": used,
                         "grey_px": int((~valid).sum())})

    lo, hi = stretch(raws)
    for rw, a in zip(rows, raws):
        np.save(key / "raw" / f"{rw['id']}.npy", a)
        draw(a, lo, hi).save(blind / f"{rw['id']}.png")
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
    summary = {"year": YEAR, "oe_inferencex": ver, "quads": len(quads),
               "quad_dates": sorted({q["date"] for q in quads}),
               "scored": int(ok.sum()), "kept": int(len(k)), "left_out_by_naip": int(ok.sum() - len(k)),
               "disagree": int(len(differ)), "census": bool(census), "labeled_disagreements": int(len(dis)),
               "olmoearth_kelp_kelpwatch_none": int((olm[differ] == 1).sum()),
               "kelpwatch_kelp_olmoearth_none": int((olm[differ] == 0).sum()),
               "by_coast": {c: int((coast[differ] == c).sum()) for c in s20.COASTS.values()},
               "decoys": {"kelp": int(len(dk)), "none": int(len(dn))}, "chips": len(ids), "set": digest,
               "chips_with_grey_px": int(sum(rw["grey_px"] > 0 for rw in rows)),
               "stretch": {"low": lo.tolist(), "high": hi.tolist()}}
    (key / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"{len(ids)} chips, set {digest}")
    print(f"key.csv SHA-256 {sha256(key / 'key.csv')}")


if __name__ == "__main__":
    main()
