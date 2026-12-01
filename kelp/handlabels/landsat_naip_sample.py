"""The Landsat runs on NAIP (protocols/exploratory/exploratory_landsat_naip.md, exploratory), step 2: the cells the Landsat arms' own
disagreements with Kelpwatch add to the 2024, 2022 and 2020 NAIP censuses, with decoys and repeats, as three blind
chip sets.

Input:  data/processed/predictions/<run>_<year>Q2_cells.csv   ls_s2_*, ls_s2l8_*, ls_l8_* and ts_base_* in 2024, 2022
                                                             and 2020 Q2 (python -m kelp score)
        --first, --census             the two 2024 chip jobs' folders (job 1682812 and the census job): key/key.csv,
                                      the two maps, key/raw/ and blind/
        --chips-2022, --chips-2020    the 2022 and 2020 chip jobs' folders: key/key.csv, the maps, summary.json,
                                      quads.csv, key/raw/ and blind/
        USDA's NAIP image service and its 2024 image dates; Planetary Computer's NAIP catalog and its 2022 and 2020
        quarter quads; all read over the network (free, anonymous)
Output: <out>/<year>/blind/P001.png ..., index.js, data/P001.js ...   what the labeler sees (P 2024, Q 2022, R 2020)
        <out>/<year>/key/key.csv, summary.json, raw/P001.npy ...    which chip is which cell, every map's call, counts

    python -m kelp landsat-naip-sample --first <dir> --census <dir> --chips-2022 <dir> --chips-2020 <dir> --out <dir>

In each year, on the kept cells of the year's census: a cell is to be labeled if the 3-of-5 call of ls_s2, ls_s2l8 or
ls_l8 differs from Kelpwatch there and no chip of the year labels it yet. Each set adds 5 + 5 decoys where Kelpwatch
and all four OlmoEarth maps call kelp (none), among the cells no chip labels yet (numpy default_rng([year, 21])), and
10 repeats of census cells (default_rng([year, 22])), and is shuffled once (default_rng([year, 23])). New chips are
fetched and drawn as the year's earlier chips were, with that year's contrast stretch; a repeat is drawn from its
first chip's saved pixels and checked pixel for pixel against that chip, and also fetched again to see whether the
source still gives the same pixels. The log prints only the number of chips per set; every other count goes to the
key folders.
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
import shapely
from PIL import Image
from rasterio.warp import transform as warp_transform

from kelp import landsat as ls
from kelp.metrics import PRESENT

from kelp.handlabels import census_sample as cs
from kelp.handlabels import naip2022_estimate as n22e
from kelp.handlabels import naip2022_sample as n22
from kelp.handlabels import sample as s23

YEARS = (2024, 2022, 2020)
MAPS = ("ts_base", "s2", "s2l8", "l8")  # the four OlmoEarth maps (3-of-5 calls), keys of kelp.landsat.ARMS
NEW = ("s2", "s2l8", "l8")  # the arms whose own disagreements with Kelpwatch get labeled
PREFIX = {2024: "P", 2022: "Q", 2020: "R"}
DECOYS, REPEATS, CAP = 5, 10, 300
EXPECT_KEPT = {2024: 9926, 2022: 9816, 2020: 10504}
EXPECT_CENSUS = {2024: 218, 2022: 166, 2020: 190}
Q2 = {2022: ("2022-04-01", "2022-06-30"), 2020: ("2020-04-01", "2020-06-30")}
EPSG = s23.EPSG


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def maps_population(chips, year):
    """The year's kept cells as a chip job's two maps hold them, checked cell by cell against the base runs and the
    Kelpwatch labels, as naip2022_estimate.population checks 2022's: (ref, kept ref rows ascending, OlmoEarth call,
    Kelpwatch call, coast of each ref row)."""
    key = Path(chips) / "key"
    with rasterio.open(key / f"olmoearth_{year}Q2.tif") as s:
        A, T = s.read(1), s.transform
    with rasterio.open(key / f"kelpwatch_{year}Q2.tif") as s:
        B = s.read(1)
        assert s.transform == T and B.shape == A.shape and ((A == 255) == (B == 255)).all(), \
            f"{year}: the two maps differ in shape"
    _, ref, ok, calls, coast = n22.scored(year)
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    fin = np.isfinite(x) & np.isfinite(y)
    col = np.where(fin, np.rint((np.nan_to_num(x) - T.c) / n22.CELL - 0.5), -1).astype(int)
    row = np.where(fin, np.rint((T.f - np.nan_to_num(y)) / n22.CELL - 0.5), -1).astype(int)
    on = fin & (row >= 0) & (row < A.shape[0]) & (col >= 0) & (col < A.shape[1])
    kept = np.zeros(len(ref), bool)
    kept[on] = A[row[on], col[on]] != 255
    k = np.flatnonzero(kept)
    assert len(k) == (A != 255).sum(), f"{year}: {len(k)} kept cells, {(A != 255).sum()} on the maps"
    assert ok[k].all(), f"{year}: a kept cell is not scored"
    assert np.allclose(x[k], T.c + (col[k] + 0.5) * n22.CELL, rtol=0, atol=1.0) and \
        np.allclose(y[k], T.f - (row[k] + 0.5) * n22.CELL, rtol=0, atol=1.0), f"{year}: a kept cell is off its square"
    olm, kw = np.full(len(ref), -1), np.full(len(ref), -1)
    olm[k], kw[k] = A[row[k], col[k]], B[row[k], col[k]]
    assert (olm[k] == (np.nansum(calls[k], axis=1) >= 3)).all(), f"{year}: the OlmoEarth map differs from the base runs"
    assert (kw[k] == (ref.label.to_numpy()[k] == PRESENT)).all(), f"{year}: the Kelpwatch map differs from the labels"
    return ref, k, olm, kw, coast


def population(year, a):
    """The year's census population as the census code reads it: (ref, kept ref rows ascending, the base runs'
    3-of-5 call, Kelpwatch's call, coast of each ref row)."""
    if year == 2024:
        _, ref, k, olm, kw, coast, *_ = cs.population(a.first)
    elif year == 2022:
        _, ref, k, olm, kw, coast, *_ = n22e.population(a.chips_2022)
    else:
        ref, k, olm, kw, coast = maps_population(a.chips_2020, year)
    assert len(k) == EXPECT_KEPT[year], f"{year}: {len(k)} kept cells, not {EXPECT_KEPT[year]}"
    return ref, k, olm, kw, coast


def earlier(year, a):
    """The year's earlier chip sets, oldest first, as [(job folder, key)]."""
    jobs = {2024: (a.first, a.census), 2022: (a.chips_2022,), 2020: (a.chips_2020,)}[year]
    return [(Path(j), pd.read_csv(Path(j) / "key" / "key.csv")) for j in jobs]


def is_census(year, key):
    """The census rows of an earlier key: its disagreements (2024, 2022) or its Kelpwatch set (2020)."""
    if year == 2020:
        return key.in_kelpwatch_set.astype(str).str.lower().eq("true").to_numpy()
    return (key.stratum == "disagree").to_numpy()


def first_chips(year, keys):
    """Each station's first chip of the year, {station: (job folder, id, whether it is a census row)}. A later chip of
    the same cell (a repeat) never replaces it, so its first label stands."""
    first = {}
    for job, key in keys:
        for s, i, c in zip(key.station, key.id, is_census(year, key)):
            first.setdefault(s, (job, i, bool(c)))
    return first


def map_calls(year, stations):
    """Per OlmoEarth map: its five runs' calls on the stations (NaN where a run has no call) and its 3-of-5 call (a
    run with no call counts as not calling kelp). A map with a run lacking its cells file for the year is left out
    and listed."""
    calls, votes, left = {}, {}, {}
    for arm in MAPS:
        c, missing = ls.calls_of(ls.ARMS[arm], year, stations)
        if c is None:
            left[arm] = missing
            continue
        calls[arm], votes[arm] = c, ls.vote(c.to_numpy()).astype(int)
    return calls, votes, left


def select(kw, votes, labeled, arms=NEW):
    """The kept-cell positions to label: where the 3-of-5 call of any of the arms differs from Kelpwatch and no chip
    labels the cell yet. Also returns, per arm present, where its call differs from Kelpwatch."""
    kw = np.asarray(kw)
    differ = {m: np.asarray(votes[m]) != kw for m in arms if m in votes}
    anyd = np.logical_or.reduce(list(differ.values())) if differ else np.zeros(len(kw), bool)
    return np.flatnonzero(anyd & ~np.asarray(labeled, bool)), differ


def decoys(kw, votes, labeled, year):
    """DECOYS kept-cell positions where Kelpwatch and every map present call kelp, then DECOYS where all call none,
    among the cells no chip labels yet (all of a class if it has fewer), drawn in that order with
    default_rng([year, 21]) from those cells in kept-cell order."""
    kw = np.asarray(kw)
    agree = ~np.asarray(labeled, bool)
    for v in votes.values():
        agree &= np.asarray(v) == kw
    pos = np.flatnonzero(agree)
    kelp, none = pos[kw[pos] == 1], pos[kw[pos] == 0]
    rng = np.random.default_rng([year, 21])
    return (rng.choice(kelp, min(DECOYS, len(kelp)), replace=False),
            rng.choice(none, min(DECOYS, len(none)), replace=False))


def repeats(census_pos, year):
    """REPEATS census cells (kept-cell positions), drawn with default_rng([year, 22]) from them in kept-cell order."""
    pos = np.sort(np.asarray(census_pos))
    return pos[np.random.default_rng([year, 22]).choice(len(pos), REPEATS, replace=False)]


def chip_list(new, dk, dn, rep):
    """The chips before the shuffle, as [(kept-cell position, stratum)]: the cells to label, the kelp decoys, the
    no-kelp decoys, then the repeats. One chip per cell."""
    picked = ([(int(i), "to_label") for i in new] + [(int(i), "decoy_kelp") for i in dk]
              + [(int(i), "decoy_none") for i in dn] + [(int(i), "repeat") for i in rep])
    assert len({p[0] for p in picked}) == len(picked), "a cell was listed twice"
    return picked


class Usda2024:
    """2024: chips from USDA's NAIP image service, fetched and drawn as the census set's were, with the first set's
    contrast stretch (recomputed from its saved pixels and checked against its log)."""

    def __init__(self, first):
        first = Path(first)
        self.lo, self.hi = cs.stretch(first, pd.read_csv(first / "key" / "key.csv"))
        self.info = {}

    def fetch(self, x, y):
        a = cs.fetch(x, y)
        return a, np.ones(a.shape[1:], bool), ""

    def draw(self, a):
        return cs.draw(a, self.lo, self.hi)

    def check_new(self, x, y):
        """The dates of the 2024 exposures touching each new cell; every one must still be wholly imaged in Q2 2024,
        as the census checked its new cells."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        feats = s23.exposures((x.min() - 1000, y.min() - 1000, x.max() + 1000, y.max() + 1000))
        touch, centre = s23.exposure_dates(x, y, feats)
        assert centre.all() and all(s and all(s23.Q2[0] <= d <= s23.Q2[1] for d in s) for s in touch), \
            "a new cell is not wholly imaged in Q2 2024 now"
        return [";".join(sorted(s)) for s in touch]


class Quads:
    """2022 and 2020: chips from Planetary Computer's NAIP quarter quads, the ones the year's chip job read, each
    found again in the catalog with its date and its footprint read again and checked; drawn with that job's
    contrast stretch, recomputed from its saved pixels and checked against its summary.json."""

    def __init__(self, job, year):
        key = Path(job) / "key"
        summ = json.loads((key / "summary.json").read_text())
        assert summ["year"] == year, f"{key}: summary.json is for {summ['year']}"
        ids = pd.read_csv(key / "key.csv").id  # chip order, the order the job computed the stretch in
        self.lo, self.hi = n22.stretch([np.load(key / "raw" / f"{i}.npy") for i in ids])
        assert np.allclose(self.lo, summ["stretch"]["low"], rtol=0, atol=1e-9) and \
            np.allclose(self.hi, summ["stretch"]["high"], rtol=0, atol=1e-9), f"{year}: the stretch is not the job's"
        self.year = year
        # The catalog searched over the same box as the chip job searched (its scored cells, 0.02 degrees around).
        _, ref, ok, _, _ = n22.scored(year)
        m = np.flatnonzero(ok)
        lon, lat = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(ref.x.to_numpy(float)[m]),
                                  list(ref.y.to_numpy(float)[m]))
        items = {n: (d, h) for n, d, h in n22.stac_items((min(lon) - 0.02, min(lat) - 0.02, max(lon) + 0.02,
                                                           max(lat) + 0.02), year)}
        saved = pd.read_csv(key / "quads.csv", dtype={"name": str, "date": str})
        assert len(saved) == summ["quads"], f"{year}: quads.csv does not list the job's {summ['quads']} quads"
        self.quads = []
        for name, date, epsg, wkt in zip(saved.name, saved.date, saved.epsg, saved.poly):
            assert name in items and items[name][0] == date, f"{year}: a quad the job read is not in the catalog now"
            href = items[name][1]
            e, poly = n22.opened(href, n22.footprint)
            assert e == int(epsg) and shapely.equals_exact(poly, shapely.from_wkt(wkt), tolerance=0.01), \
                f"{year}: a quad's footprint is not the one the job read"
            self.quads.append({"name": name, "date": date, "href": href, "epsg": e, "poly": poly})
        self.tree = shapely.STRtree([q["poly"] for q in self.quads])
        self.info = {"quads": len(self.quads), "catalog_items_now": len(items),
                     "catalog_items_not_read_by_the_job": len(set(items) - set(saved.name))}

    def fetch(self, x, y):
        return n22.chip(x, y, self.quads, self.tree)

    def draw(self, a):
        return n22.draw(a, self.lo, self.hi)

    def check_new(self, x, y):
        """The dates of the quads touching each new cell; every one must pass the year's NAIP rule again."""
        keep, when = n22.keep_rule(np.asarray(x, float), np.asarray(y, float), [q["poly"] for q in self.quads],
                                   [q["date"] for q in self.quads], Q2[self.year])
        assert keep.all(), f"{self.year}: a new cell fails the NAIP rule now"
        return when


def plan_year(year, a):
    """Every choice of one year's set, made before any chip is fetched."""
    ref, k, olm, kw, coast = population(year, a)
    keys = earlier(year, a)
    first = first_chips(year, keys)
    stations = ref.index[k]
    labeled = np.array([s in first for s in stations])
    census = np.array([s in first and first[s][2] for s in stations])
    kwk, olmk = kw[k].astype(int), olm[k].astype(int)
    assert int(census.sum()) == EXPECT_CENSUS[year] and (census == (olmk != kwk)).all(), \
        f"{year}: the census rows are not every kept cell where the base runs and Kelpwatch differ, once"
    calls, votes, left = map_calls(year, stations)
    assert "ts_base" in votes and (votes["ts_base"] == olmk).all(), f"{year}: the base runs' call is not the census map"
    new, differ = select(kwk, votes, labeled)
    dk, dn = decoys(kwk, votes, labeled, year)
    rep = repeats(np.flatnonzero(census), year)
    picked = chip_list(new, dk, dn, rep)
    anyd = np.logical_or.reduce(list(differ.values())) if differ else np.zeros(len(k), bool)
    by_arm = {m: {"arm_kelp_kelpwatch_none": int((d[new] & (votes[m][new] == 1)).sum()),
                  "kelpwatch_kelp_arm_none": int((d[new] & (votes[m][new] == 0)).sum())} for m, d in differ.items()}
    counts = {"year": year, "kept": int(len(k)), "census_cells": int(census.sum()), "maps_left_out": left,
              "differ_from_kelpwatch": {m: int(d.sum()) for m, d in differ.items()},
              "not_labeled_before": {m: int((d & ~labeled).sum()) for m, d in differ.items()},
              "labeled_before_outside_the_census": int((anyd & labeled & ~census).sum()),
              "to_label": int(len(new)), "to_label_by_arm": by_arm,
              "to_label_by_coast": {c: int((coast[k[new]] == c).sum()) for c in ("middle", "far")},
              "decoys": {"kelp": int(len(dk)), "none": int(len(dn))}, "repeats": int(len(rep))}
    return {"ref": ref, "k": k, "coast": coast, "first": first, "calls": calls, "votes": votes, "kw": kwk,
            "picked": picked, "order": np.random.default_rng([year, 23]).permutation(len(picked)),
            "counts": counts, "keys": keys}


def write_set(year, p, a, out):
    """Fetch, draw and write one year's chips and key."""
    imagery = Usda2024(a.first) if year == 2024 else Quads(a.chips_2022 if year == 2022 else a.chips_2020, year)
    ref, k, first, picked, order = p["ref"], p["k"], p["first"], p["picked"], p["order"]
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    blind, key = out / "blind", out / "key"
    (blind / "data").mkdir(parents=True)
    (key / "raw").mkdir(parents=True)
    fresh = [i for i, s in picked if s != "repeat"]
    dates = dict(zip(fresh, imagery.check_new(x[k[fresh]], y[k[fresh]]))) if fresh else {}
    old_keys = {job: kk.set_index("id") for job, kk in p["keys"]}  # a repeat's dates come from its first chip's row
    cells = [k[i] for i, _ in picked]
    lon, lat = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(x[cells]), list(y[cells]))
    rows, chips, n_bad, n_same = [], [], 0, 0
    for h, o in enumerate(order, 1):
        i, stratum = picked[o]
        r, cid = k[i], f"{PREFIX[year]}{h:03d}"
        st = ref.index[r]
        same = ""
        if stratum == "repeat":
            job, fid, _ = first[st]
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
                     "kelpwatch": int(p["kw"][i]),
                     **{m: int(p["votes"][m][i]) if m in p["votes"] else -1 for m in MAPS},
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
    print(f"{year}: {len(ids)} chips, set {digest}; key.csv SHA-256 {sha256(key / 'key.csv')}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp landsat-naip-sample", description=__doc__.splitlines()[0])
    for f in ("--first", "--census", "--chips-2022", "--chips-2020", "--out"):
        ap.add_argument(f, required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    logging.getLogger("rasterio").setLevel(logging.ERROR)  # GDAL retry warnings would name a quad's URL
    plans = {year: plan_year(year, a) for year in YEARS}  # every set is chosen before any chip is fetched
    for year, p in plans.items():
        print(f"{year}: kept cells {p['counts']['kept']}; chips {len(p['picked'])}")
    over = {year: p["counts"]["to_label"] for year, p in plans.items() if p["counts"]["to_label"] > CAP}
    if over:
        raise SystemExit(f"more than {CAP} cells to label in {sorted(over)}: the plan says to amend it first")
    with rasterio.Env(**n22.ENV):  # as the 2022 and 2020 chip jobs read the catalog and the quads
        for year in YEARS:
            write_set(year, plans[year], a, out / str(year))
    return 0


if __name__ == "__main__":
    main()
