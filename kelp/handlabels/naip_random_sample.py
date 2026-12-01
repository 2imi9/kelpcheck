"""The random sample (protocols/exploratory/exploratory_random_sample.md, exploratory), step 1: each year's kept cells split
into five strata, a random sample of the three strata where all five maps agree and no chip labels the cell (drawn
over the three years together), and repeats, as three blind chip sets.

Input:  data/processed/predictions/<run>_<year>Q2_cells.csv   ls_s2_*, ls_s2l8_*, ls_l8_* and ts_base_* in 2024, 2022
                                                             and 2020 Q2 (python -m kelp score)
        --first, --census             the two 2024 chip jobs' folders (sets H and C): key/key.csv, the two maps,
                                      key/raw/ and blind/
        --chips-2022, --chips-2020    the 2022 and 2020 chip jobs' folders (sets Y and X): key/key.csv, the maps,
                                      summary.json, quads.csv, key/raw/ and blind/
        --landsat                     python -m kelp landsat-naip-sample's folder: 2024/, 2022/ and 2020/ (sets P, Q
                                      and R), each with key/key.csv
        USDA's NAIP image service and its 2024 image dates; Planetary Computer's NAIP catalog and its 2022 and 2020
        quarter quads; all read over the network (free, anonymous)
Output: <out>/<year>/blind/S001.png ..., index.js, data/S001.js ...   what the labeler sees (S 2024, T 2022, U 2020)
        <out>/<year>/key/key.csv, summary.json, raw/S001.npy ...    which chip is which cell, its stratum, every
                                                                    map's call, and the year's counts
        <out>/draw.json                                             the strata over the three years and the draws

    python -m kelp naip-random-sample --first <dir> --census <dir> --chips-2022 <dir> --chips-2020 <dir>
        --landsat <dir> --out <dir>

The five maps are Kelpwatch's Q2 class and the 3-of-5 calls of ts_base, ls_s2, ls_s2l8 and ls_l8 (a run with no call
counts as not calling kelp). Each kept cell of a year is in the first of these strata that holds: census (an OlmoEarth
map differs from Kelpwatch; each such cell has a chip already), labeled earlier (a chip of H, C, Y, X, P, Q or R), all
kelp (every map calls kelp), near none (every map calls none, and a kept cell where some map calls kelp lies in the
5 x 5 block of the year's 30 m grid centred on it) and far none. Over the three years together, 40 cells of all kelp,
100 of near none and 100 of far none are drawn, one choice of numpy default_rng([2024, 2022, 2020, 31]) per stratum in
that order, each from the stratum's cells (2024's in cells-file row order, then 2022's, then 2020's), and each drawn
cell is chipped in its own year's set. Each set adds 10 census cells, then 10 no-kelp decoys, of the year's census sets
as repeats (default_rng([year, 32]), from those kept cells in cells-file row order, leaving out every cell a set
repeated before) and is shuffled once (default_rng([year, 33])). New chips are fetched and drawn as the year's earlier
chips were (as landsat_naip_sample draws them); a repeat is drawn from its first chip's saved pixels, checked pixel for
pixel against that chip, and fetched again to see whether the source still gives the same pixels. The log prints only
the stratum sizes and the number of chips per set; every other count goes to the key folders.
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
from PIL import Image
from rasterio.warp import transform as warp_transform

from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import naip2022_sample as n22

PLAN = "protocols/exploratory/exploratory_random_sample.md"
YEARS = ns.YEARS  # 2024, 2022, 2020: the order the three years' cells are listed in for the draw
MAPS = ("kelpwatch", *ns.MAPS)  # the five maps
PREFIX = {2024: "S", 2022: "T", 2020: "U"}
DRAW = {"all_kelp": 40, "near_none": 100, "far_none": 100}  # cells drawn over the three years, in this order
STRATA = ("census", "labeled_earlier", *DRAW)
REPEATS = {"repeat_census": 10, "repeat_decoy": 10}  # per set, in this order
SEED = [2024, 2022, 2020, 31]
NEAR = 2  # grid cells each way: the 5 x 5 block centred on a cell
ON_GRID = 3.0  # metres a kept cell's centre may lie off the 30 m grid
CAP = 300


def sets(year, a):
    """The year's chip sets, oldest first, as [(job folder, key)]: its census sets (H and C, Y, or X), then its
    Landsat-on-NAIP set (P, Q or R)."""
    land = Path(a.landsat) / str(year)
    return ns.earlier(year, a) + [(land, pd.read_csv(land / "key" / "key.csv"))]


def first_chips(keys):
    """Each station's first chip, {station: (job folder, id)}, the sets read oldest first: a later chip of the same
    cell (a repeat) never replaces it, so its first label stands."""
    first = {}
    for job, key in keys:
        for s, i in zip(key.station, key.id):
            first.setdefault(s, (job, i))
    return first


def grid(x, y):
    """Each kept cell's (row, column) on the year's 30 m grid, placed as naip2022_sample.write_maps places it."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    col = np.rint((x - x.min()) / n22.CELL).astype(int)
    row = np.rint((y.max() - y) / n22.CELL).astype(int)
    assert np.allclose(x, x.min() + col * n22.CELL, rtol=0, atol=ON_GRID) and \
        np.allclose(y, y.max() - row * n22.CELL, rtol=0, atol=ON_GRID), "the kept cells are not on one 30 m grid"
    assert len(set(zip(row.tolist(), col.tolist()))) == len(x), "two kept cells share a grid position"
    return row, col


def near(row, col, some, reach=NEAR):
    """For each kept cell, whether a kept cell where `some` holds lies within `reach` grid cells of it in both row and
    column (for reach 2, the 5 x 5 block centred on it, the cell itself included)."""
    row, col, some = np.asarray(row, int), np.asarray(col, int), np.asarray(some, bool)
    w = int(col.max()) + 2 * reach + 1  # a position's key, (row + reach) * w + col + reach, is unique
    have = (row[some] + reach) * w + col[some] + reach
    out = np.zeros(len(row), bool)
    for dr in range(-reach, reach + 1):
        for dc in range(-reach, reach + 1):
            out |= np.isin((row + dr + reach) * w + col + dc + reach, have)
    return out


def strata(kw, votes, labeled, row, col):
    """Each kept cell's stratum: the first of census (an OlmoEarth map's 3-of-5 call differs from Kelpwatch's), labeled
    earlier (a chip of an earlier set), all kelp, near none (a kept cell where some map calls kelp lies within NEAR
    grid cells) and far none."""
    kw = np.asarray(kw, int)
    calls = np.vstack([kw] + [np.asarray(votes[m], int) for m in ns.MAPS])
    differ = (calls[1:] != kw).any(axis=0)
    some, every = calls.any(axis=0), calls.all(axis=0)
    return np.select([differ, np.asarray(labeled, bool), every, near(row, col, some)], list(STRATA[:4]), STRATA[4])


def repeats(year, keys, pos_of):
    """REPEATS["repeat_census"] census cells, then REPEATS["repeat_decoy"] no-kelp decoys, of the year's census sets
    (every key but the last, the Landsat-on-NAIP set), as kept-cell positions: each drawn with default_rng([year, 32])
    from those kept cells in cells-file row order, leaving out every cell a set repeated before (C, P, Q or R); the
    job stops if a kind has fewer cells than its number. Also returns how many cells of each kind there were and why
    any were left out."""
    done = set()
    for _, key in keys:
        done |= set(key.station[(key.stratum == "repeat").to_numpy()])
    census, decoy = set(), set()
    for _, key in keys[:-1]:
        census |= set(key.station[ns.is_census(year, key)])
        decoy |= set(key.station[(key.stratum == "decoy_none").to_numpy()])
    rng = np.random.default_rng([year, 32])
    out, info = {}, {}
    for kind, cells in (("repeat_census", census), ("repeat_decoy", decoy - census)):
        free = cells - done
        pos = np.sort(np.array([pos_of[s] for s in free if s in pos_of], int))
        assert len(pos) >= REPEATS[kind], f"{year}: {len(pos)} cells to draw the {REPEATS[kind]} {kind} from"
        out[kind] = pos[rng.choice(len(pos), REPEATS[kind], replace=False)]
        info[kind] = {"cells": len(cells), "repeated_before": len(cells & done),
                      "not_kept": len([s for s in free if s not in pos_of]), "drawn_from": int(len(pos))}
    return out, info


def plan_year(year, a):
    """One year's strata and repeats, before any cell is drawn: (ref, kept ref rows, coast, keys, first chips, run
    calls, the five maps' calls, strata, repeats, repeat pools)."""
    ref, k, olm, kw, coast = ns.population(year, a)
    keys = sets(year, a)
    first = first_chips(keys)
    stations = ref.index[k]
    pos_of = {s: i for i, s in enumerate(stations)}
    kwk = kw[k].astype(int)
    calls, votes, left = ns.map_calls(year, stations)
    assert not left, f"{year}: maps with a run lacking its cells file: {left}"
    assert (votes["ts_base"] == olm[k]).all(), f"{year}: the base runs' call is not the census map"
    census = np.zeros(len(k), bool)
    for _, key in keys[:-1]:
        census[[pos_of[s] for s in key.station[ns.is_census(year, key)] if s in pos_of]] = True
    assert int(census.sum()) == ns.EXPECT_CENSUS[year] and (census == (votes["ts_base"] != kwk)).all(), \
        f"{year}: the census rows are not every kept cell where the base runs and Kelpwatch differ"
    labeled = np.array([s in first for s in stations])
    row, col = grid(ref.x.to_numpy(float)[k], ref.y.to_numpy(float)[k])
    st = strata(kwk, votes, labeled, row, col)
    assert labeled[st == "census"].all(), f"{year}: a cell where an OlmoEarth map differs from Kelpwatch has no chip"
    rep, info = repeats(year, keys, pos_of)
    return {"ref": ref, "k": k, "coast": coast, "keys": keys, "first": first, "calls": calls,
            "maps": {"kelpwatch": kwk, **votes}, "strata": st, "repeats": rep, "repeat_pools": info}


def draw(strata_by_year):
    """The cells drawn over the three years together, {stratum: [(year, kept-cell position), ...] in the order drawn}:
    for each stratum of DRAW in its order, one choice with default_rng(SEED) from its cells in all three years (2024's
    in cells-file row order, then 2022's, then 2020's); a stratum with fewer cells than its number is taken whole."""
    rng = np.random.default_rng(SEED)
    out = {}
    for s, n in DRAW.items():
        pool = [(y, int(i)) for y in YEARS for i in np.flatnonzero(np.asarray(strata_by_year[y]) == s)]
        out[s] = [pool[j] for j in rng.choice(len(pool), min(n, len(pool)), replace=False)]
    return out


def chip_list(year, drawn, rep):
    """One year's chips before the shuffle, as [(kept-cell position, stratum)]: its drawn cells in the order drawn (the
    strata in DRAW's order), then its census repeats, then its decoy repeats. One chip per cell."""
    picked = [(i, s) for s in DRAW for y, i in drawn[s] if y == year]
    picked += [(int(i), kind) for kind in REPEATS for i in rep[kind]]
    assert len({i for i, _ in picked}) == len(picked), "a cell was listed twice"
    return picked


def counts(year, p, drawn):
    """The year's counts for its summary.json."""
    st, coast = p["strata"], p["coast"][p["k"]]
    mine = {s: [i for y, i in drawn[s] if y == year] for s in DRAW}
    return {"year": year, "kept": int(len(p["k"])), "strata": {s: int((st == s).sum()) for s in STRATA},
            "drawn": {s: len(v) for s, v in mine.items()},
            "drawn_by_coast": {s: {c: int((coast[v] == c).sum()) for c in ("middle", "far")} for s, v in mine.items()},
            "repeats": {kind: int(len(v)) for kind, v in p["repeats"].items()}, "repeat_pools": p["repeat_pools"],
            "kelp_cells": {m: int(np.asarray(v).sum()) for m, v in p["maps"].items()}}


def write_set(year, p, a, out):
    """Fetch, draw and write one year's chips and key, as landsat_naip_sample.write_set does."""
    imagery = ns.Usda2024(a.first) if year == 2024 else ns.Quads(a.chips_2022 if year == 2022 else a.chips_2020, year)
    ref, k, first, picked, order = p["ref"], p["k"], p["first"], p["picked"], p["order"]
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    blind, key = out / "blind", out / "key"
    (blind / "data").mkdir(parents=True)
    (key / "raw").mkdir(parents=True)
    fresh = [i for i, s in picked if s in DRAW]
    dates = dict(zip(fresh, imagery.check_new(x[k[fresh]], y[k[fresh]]))) if fresh else {}
    old_keys = {job: kk.set_index("id") for job, kk in p["keys"]}  # a repeat's dates come from its first chip's row
    cells = [k[i] for i, _ in picked]
    lon, lat = warp_transform(f"EPSG:{ns.EPSG}", "EPSG:4326", list(x[cells]), list(y[cells]))
    rows, chips, n_bad, n_same = [], [], 0, 0
    for h, o in enumerate(order, 1):
        i, stratum = picked[o]
        r, cid = k[i], f"{PREFIX[year]}{h:03d}"
        st = ref.index[r]
        same = ""
        if stratum in REPEATS:
            job, fid = first[st]
            px = np.load(job / "key" / "raw" / f"{fid}.npy")
            img = imagery.draw(px)
            with Image.open(job / "blind" / f"{fid}.png") as shown:
                n_bad += not np.array_equal(np.asarray(shown.convert("RGB")), np.asarray(img))
            same = bool(np.array_equal(imagery.fetch(x[r], y[r])[0], px))
            n_same += same
            valid, used = px.any(axis=0), ""
            prev = old_keys[job].loc[fid]
            when = prev["exposure_dates"] if "exposure_dates" in prev.index else prev["quad_dates"]
        else:
            fid = ""
            px, valid, used = imagery.fetch(x[r], y[r])
            img = imagery.draw(px)
            when = dates[i]
        rows.append({"id": cid, "station": st, "coast": p["coast"][r], "stratum": stratum, "first_id": fid,
                     **{m: int(p["maps"][m][i]) for m in MAPS},
                     **{n: (-1 if np.isnan(v) else int(v)) for m in p["calls"]
                        for n, v in p["calls"][m].iloc[i].items()},
                     "x": x[r], "y": y[r], "lon": round(lon[o], 6), "lat": round(lat[o], 6), "dates": when,
                     "quads_used": used, "grey_px": int((~valid).sum()), "refetched_same": same})
        chips.append((cid, px, img))
    assert n_bad == 0, f"{year}: {n_bad} repeats are not drawn as their first chips"  # no id: the log names no repeat
    for cid, px, img in chips:  # every file written after the loop, with one time below, so no file stands out
        np.save(key / "raw" / f"{cid}.npy", px)
        img.save(blind / f"{cid}.png")
    ids = [rw["id"] for rw in rows]
    png = {i: (blind / f"{i}.png").read_bytes() for i in ids}
    for i in ids:
        b64 = base64.b64encode(png[i]).decode("ascii")
        assert base64.b64decode(b64) == png[i]
        (blind / "data" / f"{i}.js").write_text(f"window.chipData({json.dumps(i)}, {json.dumps(b64)});\n")
    digest = hashlib.sha256(b"".join(png[i] for i in ids)).hexdigest()[:16]
    (blind / "index.js").write_text(f"window.CHIPS = {json.dumps(ids)};\nwindow.SET = {json.dumps(digest)};\n")
    t = time.time()
    for f in blind.rglob("*"):
        os.utime(f, (t, t))
    pd.DataFrame(rows).to_csv(key / "key.csv", index=False)
    summary = {**p["counts"], "chips": len(ids), "set": digest, "repeats_fetched_again_same": int(n_same),
               "chips_with_grey_px": int(sum(rw["grey_px"] > 0 for rw in rows)),
               "stretch": {"low": np.asarray(imagery.lo).tolist(), "high": np.asarray(imagery.hi).tolist()},
               **imagery.info}
    (key / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"{year}: {len(ids)} chips, set {digest}; key.csv SHA-256 {ns.sha256(key / 'key.csv')}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp naip-random-sample", description=__doc__.splitlines()[0])
    for f in ("--first", "--census", "--chips-2022", "--chips-2020", "--landsat", "--out"):
        ap.add_argument(f, required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    logging.getLogger("rasterio").setLevel(logging.ERROR)  # GDAL retry warnings would name a quad's URL
    plans = {year: plan_year(year, a) for year in YEARS}  # every set is chosen before any chip is fetched
    drawn = draw({year: p["strata"] for year, p in plans.items()})
    for year, p in plans.items():
        p["picked"] = chip_list(year, drawn, p["repeats"])
        p["order"] = np.random.default_rng([year, 33]).permutation(len(p["picked"]))
        p["counts"] = counts(year, p, drawn)
        print(f"{year}: kept cells {p['counts']['kept']}; strata {p['counts']['strata']}; chips {len(p['picked'])}")
    pooled = {s: int(sum((p["strata"] == s).sum() for p in plans.values())) for s in STRATA}
    total = sum(len(p["picked"]) for p in plans.values())
    print(f"three years: strata {pooled}; chips {total}")
    if total > CAP:
        raise SystemExit(f"{total} chips, more than the plan's {CAP}")
    out.mkdir(parents=True)
    (out / "draw.json").write_text(json.dumps(
        {"plan": PLAN, "seed": SEED, "strata_over_three_years": pooled,
         "drawn": {s: [{"year": y, "station": str(plans[y]["ref"].index[plans[y]["k"][i]])} for y, i in v]
                   for s, v in drawn.items()}}, indent=1) + "\n")
    with rasterio.Env(**n22.ENV):  # as the 2022 and 2020 chip jobs read the catalog and the quads
        for year in YEARS:
            write_set(year, plans[year], a, out / str(year))
    return 0


if __name__ == "__main__":
    main()
