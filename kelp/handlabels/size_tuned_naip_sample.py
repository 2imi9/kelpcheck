"""Model size with tuned settings on NAIP (protocols/model_size/prereg_model_size_tuned.md), the chips: the cells the
tuned maps' own disagreements with Kelpwatch add to the NAIP sets of 2024, 2022 and 2020, with decoys and repeats, as
three blind chip sets.

Input:  data/processed/predictions/<run>_<year>Q2_cells.csv   tu_tiny_*, sz_b12_*, ls_s2_*, ls_s2l8_*, ls_l8_* and
                                                             ts_base_* in 2024, 2022 and 2020 Q2 (python -m kelp score)
        --first, --census, --chips-2022, --chips-2020, --landsat   read as python -m kelp size-naip-sample reads them
                                      (sets H and C, Y, X, and the Landsat check's P, Q and R)
        --size                        python -m kelp size-naip-sample's folder: 2024/, 2022/ and 2020/ (the first
                                      model-size plan's sets L, M and N), each with key/key.csv
        --configs                     the folder of the runs' configs ($PROJ/configs); with
                                      outputs/tune/round2/results.json, checked as python -m kelp size-tuned checks
                                      them before any cell is picked
        USDA's NAIP image service and its 2024 image dates; Planetary Computer's NAIP catalog and its 2022 and 2020
        quarter quads; all read over the network (free, anonymous)
Output: <out>/<year>/blind/D001.png ..., index.js, data/D001.js ...   what the labeler sees (D 2024, E 2022, F 2020)
        <out>/<year>/key/key.csv, summary.json, raw/D001.npy ...    which chip is which cell, every map's call, counts

    python -m kelp size-tuned-naip-sample --first <dir> --census <dir> --chips-2022 <dir> --chips-2020 <dir>
        --landsat <dir> --size <dir> --configs <dir> --out <dir>

In each year, on the kept cells of the year's census: a cell is to be labeled if the 3-of-5 call of tiny_t (the
tu_tiny runs) or of base_t differs from Kelpwatch there and no chip of the year covers it yet (sets H and C in 2024, Y
in 2022, X in 2020, the Landsat check's P, Q and R, and the first model-size plan's L, M and N, which cover their cells
before they are labeled). Base kept its settings, so base_t is the b12 map, whose disagreements L, M and N already
cover: it adds no cell. Every kept cell where the ts_base, s2, s2l8, l8 or b12 map differs from Kelpwatch must be
covered already. Each set adds 5 + 5 decoys where Kelpwatch and all seven maps call kelp (none), among the cells no
chip covers (numpy default_rng([year, 81])), and 10 repeats of census cells (default_rng([year, 82])), and is shuffled
once (default_rng([year, 83])). Chips are fetched and drawn as the first plan's sets were
(kelp.handlabels.size_naip_sample), with each year's contrast stretch; a repeat is drawn from its first chip's saved
pixels and checked pixel for pixel against that chip, and fetched again to see whether the source still gives the same
pixels. A year with more than 300 cells to label stops the job before any chip is fetched. The log prints only the
number of chips per set; every other count goes to the key folders.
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

from kelp import config as C
from kelp import landsat as ls
from kelp import size_tuned as st

from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import naip2022_sample as n22
from kelp.handlabels import size_naip_sample as sns

YEARS = sns.YEARS
ARMS = {**sns.ARMS, "tiny_t": st.ARMS["tiny_t"], "base_t": st.ARMS["base_t"]}
MAPS = (*sns.MAPS, "tiny_t", "base_t")  # the seven OlmoEarth maps (3-of-5 calls), keys of ARMS
OLD = sns.MAPS  # the five maps whose every disagreement with Kelpwatch the earlier sets cover
NEW = ("tiny_t", "base_t")  # the maps whose own disagreements with Kelpwatch get labeled
PREFIX = {2024: "D", 2022: "E", 2020: "F"}
SEED = 81  # decoys default_rng([year, 81]), repeats [year, 82], the shuffle [year, 83]
DECOYS, REPEATS, CAP = sns.DECOYS, sns.REPEATS, sns.CAP
EPSG = sns.EPSG
SOURCES = ("census", "earlier", "landsat", "size")


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def earlier(year, a):
    """The year's chip sets, oldest first, as [(job folder, key, census rows)]: the sets the first model-size plan's
    chips read (kelp.handlabels.size_naip_sample.earlier), then that plan's own set, none of whose rows is a census
    row."""
    job = Path(a.size) / str(year)
    key = pd.read_csv(job / "key" / "key.csv")
    assert key.id.str.startswith(sns.PREFIX[year]).all(), f"{job}: not the first model-size plan's {year} set"
    return sns.earlier(year, a) + [(job, key, np.zeros(len(key), bool))]


def source_of(first, stations, landsat_job, size_job):
    """Where each station's first chip comes from: "census", "earlier" (another chip of the census years' sets),
    "landsat" (the Landsat check's set), "size" (the first model-size plan's set), or "" (no chip)."""
    return np.array(["" if s not in first else "census" if first[s][2] else "landsat" if first[s][0] == landsat_job
                     else "size" if first[s][0] == size_job else "earlier" for s in stations])


def map_calls(year, stations):
    """Per OlmoEarth map: its five runs' calls on the stations (NaN where a run has no call) and its 3-of-5 call (a run
    with no call counts as not calling kelp). A map with a run lacking its cells file for the year is listed in left."""
    calls, votes, left = {}, {}, {}
    for arm in MAPS:
        c, missing = ls.calls_of(ARMS[arm], year, stations)
        if c is None:
            left[arm] = missing
            continue
        calls[arm], votes[arm] = c, ls.vote(c.to_numpy()).astype(int)
    return calls, votes, left


def decoys(kw, votes, labeled, year):
    """DECOYS kept-cell positions where Kelpwatch and every map call kelp, then DECOYS where all call none, among the
    cells no chip covers (all of a class if it has fewer), drawn in that order with default_rng([year, 81]) from those
    cells in kept-cell order."""
    kw = np.asarray(kw)
    agree = ~np.asarray(labeled, bool)
    for v in votes.values():
        agree &= np.asarray(v) == kw
    pos = np.flatnonzero(agree)
    kelp, none = pos[kw[pos] == 1], pos[kw[pos] == 0]
    rng = np.random.default_rng([year, SEED])
    return (rng.choice(kelp, min(DECOYS, len(kelp)), replace=False),
            rng.choice(none, min(DECOYS, len(none)), replace=False))


def repeats(census_pos, year):
    """REPEATS census cells (kept-cell positions), drawn with default_rng([year, 82]) from them in kept-cell order."""
    pos = np.sort(np.asarray(census_pos))
    return pos[np.random.default_rng([year, SEED + 1]).choice(len(pos), REPEATS, replace=False)]


def plan_year(year, a):
    """Every choice of one year's set, made before any chip is fetched."""
    ref, k, olm, kw, coast = ns.population(year, a)
    keys = earlier(year, a)
    first = sns.first_chips(keys)
    stations = ref.index[k]
    labeled = np.array([s in first for s in stations])
    census = np.array([s in first and first[s][2] for s in stations])
    kwk, olmk = kw[k].astype(int), olm[k].astype(int)
    assert int(census.sum()) == ns.EXPECT_CENSUS[year] and (census == (olmk != kwk)).all(), \
        f"{year}: the census rows are not every kept cell where the base runs and Kelpwatch differ, once"
    calls, votes, left = map_calls(year, stations)
    if left:
        raise SystemExit(f"{year}: no cells file for {left}: a map that failed its gate needs an amendment first")
    assert (votes["ts_base"] == olmk).all(), f"{year}: the base runs' call is not the census map"
    assert (votes["base_t"] == votes["b12"]).all(), f"{year}: base_t is not the b12 map"
    old = np.logical_or.reduce([votes[m] != kwk for m in OLD])
    assert not (old & ~labeled).any(), f"{year}: a cell where an earlier map differs from Kelpwatch has no chip"
    new, differ = ns.select(kwk, votes, labeled, arms=NEW)
    dk, dn = decoys(kwk, votes, labeled, year)
    rep = repeats(np.flatnonzero(census), year)
    picked = ns.chip_list(new, dk, dn, rep)
    src = source_of(first, stations, keys[-2][0], keys[-1][0])
    t = votes["tiny_t"][new]
    counts = {"year": year, "kept": int(len(k)), "census_cells": int(census.sum()),
              **{f"{m}_differs_from_kelpwatch": int(differ[m].sum()) for m in NEW},
              **{f"{m}_differs_covered_before": {s: int((differ[m] & (src == s)).sum()) for s in SOURCES} for m in NEW},
              "to_label": int(len(new)),
              "to_label_by_map": {m: int(differ[m][new].sum()) for m in NEW},
              "to_label_by_direction": {"tiny_t_kelp_kelpwatch_none": int(((t == 1) & (kwk[new] == 0)).sum()),
                                        "kelpwatch_kelp_tiny_t_none": int(((t == 0) & (kwk[new] == 1)).sum())},
              "to_label_by_coast": {c: int((coast[k[new]] == c).sum()) for c in ("middle", "far")},
              "decoys": {"kelp": int(len(dk)), "none": int(len(dn))}, "repeats": int(len(rep))}
    return {"ref": ref, "k": k, "coast": coast, "first": first, "calls": calls, "votes": votes, "kw": kwk,
            "picked": picked, "order": np.random.default_rng([year, SEED + 2]).permutation(len(picked)),
            "counts": counts, "keys": keys}


def write_set(year, p, a, out):
    """Fetch, draw and write one year's chips and key, as kelp.handlabels.size_naip_sample.write_set does, with this
    plan's letters and all seven maps' calls in the key."""
    imagery = ns.Usda2024(a.first) if year == 2024 else ns.Quads(a.chips_2022 if year == 2022 else a.chips_2020, year)
    ref, k, first, picked, order = p["ref"], p["k"], p["first"], p["picked"], p["order"]
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    blind, key = out / "blind", out / "key"
    (blind / "data").mkdir(parents=True)
    (key / "raw").mkdir(parents=True)
    fresh = [i for i, s in picked if s != "repeat"]
    dates = dict(zip(fresh, imagery.check_new(x[k[fresh]], y[k[fresh]]))) if fresh else {}
    old_keys = {job: kk.set_index("id") for job, kk, _ in p["keys"]}  # a repeat's dates come from its first chip's row
    cells = [k[i] for i, _ in picked]
    lon, lat = warp_transform(f"EPSG:{EPSG}", "EPSG:4326", list(x[cells]), list(y[cells]))
    rows, chips, n_bad, n_same = [], [], 0, 0
    for h, o in enumerate(order, 1):
        i, stratum = picked[o]
        r, cid = k[i], f"{PREFIX[year]}{h:03d}"
        sn = ref.index[r]
        same = ""
        if stratum == "repeat":
            job, fid, _ = first[sn]
            px = np.load(job / "key" / "raw" / f"{fid}.npy")
            img = imagery.draw(px)
            with Image.open(job / "blind" / f"{fid}.png") as shown:
                n_bad += not np.array_equal(np.asarray(shown.convert("RGB")), np.asarray(img))
            same = bool(np.array_equal(imagery.fetch(x[r], y[r])[0], px))
            n_same += same
            valid, used = px.any(axis=0), ""
            prev = old_keys[job].loc[fid]
            when = next(prev[c] for c in ("exposure_dates", "quad_dates", "dates") if c in prev.index)
        else:
            fid = ""
            px, valid, used = imagery.fetch(x[r], y[r])
            img = imagery.draw(px)
            when = dates[i]
        rows.append({"id": cid, "station": sn, "coast": p["coast"][r], "stratum": stratum, "first_id": fid,
                     "kelpwatch": int(p["kw"][i]), **{m: int(p["votes"][m][i]) for m in MAPS},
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
    ap = argparse.ArgumentParser(prog="kelp size-tuned-naip-sample", description=__doc__.splitlines()[0])
    for f in ("--first", "--census", "--chips-2022", "--chips-2020", "--landsat", "--size", "--configs", "--out"):
        ap.add_argument(f, required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    st.check_picks(C.ROOT / st.PICKS_FROM)  # the maps stand for round 2's picks, as in python -m kelp size-tuned
    st.check_configs(a.configs)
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
