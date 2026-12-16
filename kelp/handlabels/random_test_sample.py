"""The random test sample (protocols/hand_labels/plan_random_test_sample.md), steps 2 and 3: every cell that can be
drawn, the draw of 500 cell-years, and the blind chips of the cells no earlier set labeled.

Input:  data/processed/predictions/ts_base_0_<year>Q2_cells.csv   used only as the list of habitat cells (station,
                                                                  block, role, place); its label and call are not read
        data/processed/predictions/ts_base_<i>_<year>Q2_cells.csv the base runs' files, read only to search NAIP's
                                                                  catalog over the box the earlier jobs searched
        --first, --census             the two 2024 chip jobs' folders (sets H and C)
        --chips-2022, --chips-2020    the 2022 and 2020 chip jobs' folders (sets Y and X)
        --landsat, --size, --tuned    the folders of sets P, Q, R; L, M, N; and D, E, F, each with <year>/key/key.csv
        --dataset                     the rslearn dataset with the predict_<year> windows' Sentinel-2 images
        USDA's NAIP image service and its 2024 image dates; Planetary Computer's NAIP catalog and quarter quads
Output: <out>/<year>/blind/A001.png ..., index.js, data/A001.js ...   what the labeler sees (A 2024, B 2022, G 2020)
        <out>/<year>/key/key.csv, summary.json, raw/A001.npy ...    which chip is which cell, and which are repeats
        <out>/cells.csv                                             the 500 cells, each with the chip its label is from
        <out>/draw.json                                             the group sizes and shares

    python -m kelp random-test-sample --first <dir> --census <dir> --chips-2022 <dir> --chips-2020 <dir> --landsat <dir>
        --size <dir> --tuned <dir> --dataset <dir> --out <dir>

A cell can be drawn in a year if its role is test_unseen or test_far, if that year's NAIP covers its centre and every
image touching its square is dated April to June, and if in at least one of the three 30-day periods Sentinel-2 has
data at all 36 points of a 5 m grid on the cell (so on every 10 m pixel the points fall in; a pixel has no data where
all 12 bands are 0). Kelpwatch's value and the runs' calls play no part. The log prints only the group sizes and the
number of chips per set.
"""

import argparse
import base64
import hashlib
import json
import logging
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL.PngImagePlugin import PngInfo
from rasterio.warp import transform as warp_transform

from kelp import config as C
from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import naip2022_sample as n22
from kelp.handlabels import sample as s23
from kelp.rasters import Grid, sample_cells

PLAN = "protocols/hand_labels/plan_random_test_sample.md"
YEARS = (2020, 2022, 2024)
COASTS = {"test_unseen": "middle", "test_far": "far"}
GROUPS = tuple((y, c) for y in YEARS for c in COASTS.values())  # the plan's group order
N = 500
REPEATS = 10  # per year
PREFIX = {2024: "A", 2022: "B", 2020: "G"}
SETS = {2024: "HCPLD", 2022: "YQME", 2020: "XRNF"}  # the earlier sets, oldest first: the first label stands
WINDOWS, PERIODS = 153, ("sentinel2_l2a", "sentinel2_l2a.1", "sentinel2_l2a.2")
BOX, EDGE = 0.02, 0.001  # degrees: the margin ns.Quads searches around the scored cells, and how near its edge is too near
COLUMNS = ["station", "block_id", "role", "x", "y"]  # no label, no area, no call


def habitat(year):
    """The habitat cells of the two test coasts in cells-file row order, whatever Kelpwatch or a run says of them."""
    c = pd.read_csv(C.PROCESSED / "predictions" / f"ts_base_0_{year}Q2_cells.csv", usecols=COLUMNS)
    assert c.station.is_unique and c[["x", "y"]].notna().all().all(), f"{year}: a cell is listed twice or has no place"
    c = c[c.role.isin(list(COASTS))].reset_index(drop=True)
    return c.assign(coast=c.role.map(COASTS))


def s2_data(dataset, year, cx, cy):
    """Whether Sentinel-2 has data at every point of each cell in at least one of the year's three periods."""
    root = Path(dataset) / "windows" / f"predict_{year}"
    wins = sorted(p for p in root.iterdir() if p.is_dir())
    assert len(wins) == WINDOWS, f"{root}: {len(wins)} windows, not {WINDOWS}"
    ok = np.zeros(len(cx), bool)
    for layer in PERIODS:
        grids = []
        for w in wins:
            files = list((w / "layers" / layer).glob("*/geotiff.tif"))
            assert len(files) == 1, f"{year}: a window has {len(files)} images in {layer}"
            with rasterio.open(files[0]) as ds:
                a = ds.read()
                assert a.shape[0] == 12, f"{year}: an image has {a.shape[0]} bands, not 12"
                grids.append(Grid(a.any(axis=0)[None].astype("float32"), ds.transform, ds.crs.to_string(), (None,),
                                  str(w)))
        _, cover = sample_cells(grids, cx, cy, C.UTM_CRS, lambda raw: (raw, raw[0] == 1))
        ok |= cover == 1
    return ok


def in_box(x, y, sx, sy):
    """Whether every cell (x, y) lies inside the box ns.Quads searches around the scored cells (sx, sy), with EDGE to
    spare, so no image touching it can be missing from the search."""
    lon, lat = map(np.asarray, warp_transform(f"EPSG:{ns.EPSG}", "EPSG:4326", list(x), list(y)))
    slon, slat = map(np.asarray, warp_transform(f"EPSG:{ns.EPSG}", "EPSG:4326", list(sx), list(sy)))
    m = BOX - EDGE
    return bool(((lon > slon.min() - m) & (lon < slon.max() + m) & (lat > slat.min() - m)
                 & (lat < slat.max() + m)).all())


def naip_rule(year, imagery, x, y, s2):
    """The year's NAIP rule as its chip job coded it: (whether each cell passes, the dates of the images touching it).
    Only cells with Sentinel-2 data (s2) must lie inside the searched box; the others cannot be drawn anyway."""
    if year == 2024:
        feats = s23.exposures((x.min() - 1000, y.min() - 1000, x.max() + 1000, y.max() + 1000))
        touch, centre = s23.exposure_dates(x, y, feats)
        good = centre & np.array([bool(s) and all(s23.Q2[0] <= d <= s23.Q2[1] for d in s) for s in touch])
        return good, [";".join(sorted(s)) for s in touch]
    _, ref, ok, _, _ = n22.scored(year)
    assert in_box(x[s2], y[s2], ref.x.to_numpy(float)[ok], ref.y.to_numpy(float)[ok]), \
        f"{year}: a cell lies outside the box searched for NAIP"
    return n22.keep_rule(x, y, [q["poly"] for q in imagery.quads], [q["date"] for q in imagery.quads], ns.Q2[year])


def labeled_before(year, a):
    """{station: (set, id)}: each cell's first chip in the year's earlier sets, read in SETS order. Sets S, T and U
    were never labeled and are not read."""
    root = {"H": a.first, "C": a.census, "Y": a.chips_2022, "X": a.chips_2020,
            **{s: Path(a.landsat) / str(year) for s in "PQR"}, **{s: Path(a.size) / str(year) for s in "LMN"},
            **{s: Path(a.tuned) / str(year) for s in "DEF"}}
    first = {}
    for s in SETS[year]:
        key = pd.read_csv(Path(root[s]) / "key" / "key.csv")
        assert len(key) and key.id.str.fullmatch(s + r"\d{3}").all(), f"{year}: a key is not set {s}'s"
        for st, i in zip(key.station, key.id):
            first.setdefault(st, (s, i))
    return first


def shares(sizes, n=N):
    """n shared over the groups in proportion to their sizes, by largest remainders; a tie goes to the earlier group."""
    sizes = [int(s) for s in sizes]
    assert all(s > 0 for s in sizes), "a group is empty"
    total = sum(sizes)
    assert total >= n, "fewer cells than the sample"
    out = [n * s // total for s in sizes]
    order = sorted(range(len(sizes)), key=lambda j: (-(n * sizes[j] % total), j))
    for j in order[: n - sum(out)]:
        out[j] += 1
    assert sum(out) == n and all(o <= s for o, s in zip(out, sizes)), "the shares do not add up"
    return out


def draw(groups, n=N):
    """{(year, coast): frame rows in the order drawn}: one choice with default_rng([2024, 2022, 2020, 71]) per group,
    in GROUPS order, from the group's rows in cells-file order."""
    assert tuple(groups) == GROUPS, "the groups are not in the plan's order"
    rng = np.random.default_rng([2024, 2022, 2020, 71])
    return {g: np.asarray(rows)[rng.choice(len(rows), k, replace=False)]
            for (g, rows), k in zip(groups.items(), shares([len(r) for r in groups.values()], n))}


def chip_list(year, new):
    """The year's chips in the order shown, as [(frame row, is the repeat)]: the new cells, then REPEATS of them drawn
    with default_rng([year, 72]), shuffled once with default_rng([year, 73]). Of a cell shown twice, the chip shown
    first is the one that counts and the later one is the repeat."""
    new = [int(i) for i in new]
    assert len(set(new)) == len(new) >= REPEATS, f"{year}: {len(new)} new cells"
    both = new + [new[j] for j in np.random.default_rng([year, 72]).choice(len(new), REPEATS, replace=False)]
    seen, out = set(), []
    for o in np.random.default_rng([year, 73]).permutation(len(both)):
        out.append((both[o], both[o] in seen))
        seen.add(both[o])
    return out


def padding():
    """A PNG text note of random length. A repeat has its first chip's pixels, so without it the two files would be
    byte for byte the same and their sizes would give the repeat away."""
    info = PngInfo()
    info.add_text("pad", os.urandom(int.from_bytes(os.urandom(2), "big") % 4096 + 64).hex())
    return info


def write_set(year, f, shown, when, imagery, out):
    """Fetch, draw and write one year's chips and key. Returns {frame row: the id of its first chip}."""
    blind, key = out / "blind", out / "key"
    (blind / "data").mkdir(parents=True)
    (key / "raw").mkdir(parents=True)
    x, y = f.x.to_numpy(float), f.y.to_numpy(float)
    lon, lat = warp_transform(f"EPSG:{ns.EPSG}", "EPSG:4326", list(x), list(y))
    pixels, first, rows, chips = {}, {}, [], []
    for h, (i, again) in enumerate(shown, 1):
        cid = f"{PREFIX[year]}{h:03d}"
        if i not in pixels:
            pixels[i] = imagery.fetch(x[i], y[i])
            first[i] = cid
        px, valid, used = pixels[i]
        rows.append({"id": cid, "station": f.station[i], "block_id": f.block_id[i], "coast": f.coast[i],
                     "repeat_of": first[i] if again else "", "x": x[i], "y": y[i], "lon": round(lon[i], 6),
                     "lat": round(lat[i], 6), "dates": when[i], "quads_used": used, "grey_px": int((~valid).sum())})
        chips.append((cid, px))
    for cid, px in chips:  # every file is written after the last fetch, with one time below, so no file stands out
        np.save(key / "raw" / f"{cid}.npy", px)
        imagery.draw(px).save(blind / f"{cid}.png", pnginfo=padding())
    ids = [r["id"] for r in rows]
    png = {i: (blind / f"{i}.png").read_bytes() for i in ids}
    for i in ids:
        b64 = base64.b64encode(png[i]).decode("ascii")
        (blind / "data" / f"{i}.js").write_text(f"window.chipData({json.dumps(i)}, {json.dumps(b64)});\n")
    digest = hashlib.sha256(b"".join(png[i] for i in ids)).hexdigest()[:16]
    (blind / "index.js").write_text(f"window.CHIPS = {json.dumps(ids)};\nwindow.SET = {json.dumps(digest)};\n")
    t = time.time()
    for p in blind.rglob("*"):
        os.utime(p, (t, t))
    pd.DataFrame(rows).to_csv(key / "key.csv", index=False)
    (key / "summary.json").write_text(json.dumps(
        {"year": year, "chips": len(ids), "repeats": sum(again for _, again in shown), "set": digest,
         "chips_with_grey_px": sum(r["grey_px"] > 0 for r in rows),
         "stretch": {"low": np.asarray(imagery.lo).tolist(), "high": np.asarray(imagery.hi).tolist()},
         **imagery.info}, indent=1) + "\n")
    print(f"{year}: {len(ids)} chips")
    return first


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp random-test-sample", description=__doc__.splitlines()[0])
    for o in ("--first", "--census", "--chips-2022", "--chips-2020", "--landsat", "--size", "--tuned", "--dataset",
              "--out"):
        ap.add_argument(o, required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    logging.getLogger("rasterio").setLevel(logging.ERROR)  # GDAL retry warnings would name a quad's URL
    with rasterio.Env(**n22.ENV):  # as the 2022 and 2020 chip jobs read the catalog and the quads
        frame, when, imagery, before, steps = {}, {}, {}, {}, {}
        for year in YEARS:  # every cell is drawn before any chip is fetched
            f = frame[year] = habitat(year)
            x, y = f.x.to_numpy(float), f.y.to_numpy(float)
            imagery[year] = ns.Usda2024(a.first) if year == 2024 else ns.Quads(
                a.chips_2022 if year == 2022 else a.chips_2020, year)
            s2 = s2_data(a.dataset, year, x, y)
            naip, when[year] = naip_rule(year, imagery[year], x, y, s2)
            before[year] = labeled_before(year, a)
            old = f.station.isin(list(before[year])).to_numpy()
            assert old.sum() == len(before[year]) and naip[old].all(), f"{year}: an earlier chip's cell fails the rules now"
            f["can_draw"] = naip & s2
            steps[year] = {"habitat": len(f), "naip": int(naip.sum()), "sentinel2": int(s2.sum()),
                           "both": int(f.can_draw.sum())}
        groups = {(yr, c): np.flatnonzero((frame[yr].can_draw & (frame[yr].coast == c)).to_numpy()) for yr, c in GROUPS}
        for (yr, c), rows in groups.items():
            print(f"{yr} {c}: {len(rows)} cells")
        drawn = draw(groups)
        shown = {}
        for year in YEARS:
            mine = [int(i) for c in COASTS.values() for i in drawn[year, c]]
            shown[year] = chip_list(year, [i for i in mine if frame[year].station[i] not in before[year]])
        out.mkdir(parents=True)
        (out / "draw.json").write_text(json.dumps(
            {"plan": PLAN, "steps": steps, "groups": [{"year": yr, "coast": c, "cells": len(groups[yr, c]),
                                                       "drawn": len(drawn[yr, c])} for yr, c in GROUPS]}, indent=1) + "\n")
        first = {year: write_set(year, frame[year], shown[year], when[year], imagery[year], out / str(year))
                 for year in YEARS}
    cells = []
    for (yr, c), rows in drawn.items():
        for i in rows:
            r = frame[yr].loc[i]
            s, cid = before[yr].get(r.station) or (PREFIX[yr], first[yr][int(i)])
            cells.append({"year": yr, "coast": c, "station": r.station, "block_id": r.block_id, "x": r.x, "y": r.y,
                          "set": s, "id": cid})
    cells = pd.DataFrame(cells)
    assert len(cells) == N and not cells.duplicated(["year", "station"]).any(), "the draw is not 500 cell-years"
    cells.to_csv(out / "cells.csv", index=False)
    return 0


if __name__ == "__main__":
    main()
