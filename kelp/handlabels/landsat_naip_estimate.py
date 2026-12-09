"""The Landsat runs on NAIP (protocols/exploratory/exploratory_landsat_naip.md, exploratory), step 4: every label joined to its key,
and the four OlmoEarth maps and Kelpwatch compared on NAIP where they differ, in 2024, 2022 and 2020 Q2 and over the
three years.

Input:  --first, --census, --first-labels, --labels     the 2024 census: its two chip jobs' folders and label files
        --chips-2022, --labels-2022                     the 2022 census
        --chips-2020, --labels-2020                     the 2020 chip job (census, KD sample, decoys) and its labels
        --new, --new-labels-2024, --new-labels-2022, --new-labels-2020
                                                        python -m kelp landsat-naip-sample's folder (2024/, 2022/,
                                                        2020/) and the three new label files
        data/processed/predictions/<run>_<year>Q2_cells.csv   ls_s2_*, ls_s2l8_*, ls_l8_*, ts_base_* in the three years
        --landsat-results (optional)                    job 1993305's results.json: amendment 2's 2024 and 2022 census
                                                        lines, recomputed here, must equal it
Output: outputs/landsat_naip/results.json               every line the plan reports
        outputs/landsat_naip/cells_<year>.csv           each cell of the year's completed set: the five maps, its label
                                                        and where the label comes from

    python -m kelp landsat-naip-estimate --first <dir> --census <dir> --first-labels <csv> --labels <csv>
        --chips-2022 <dir> --labels-2022 <csv> --chips-2020 <dir> --labels-2020 <csv> --new <dir>
        --new-labels-2024 <csv> --new-labels-2022 <csv> --new-labels-2020 <csv> [--landsat-results <json>]

Labels are read as before: Kelp 1, No kelp 0, Little kelp and Can't tell ?; a cell's first label of the year stands.
A year's completed set is every kept cell where any of the four OlmoEarth maps (the 3-of-5 calls of ts_base_*,
ls_s2_*, ls_s2l8_* and ls_l8_*) differs from Kelpwatch, and every one must be labeled. A map with no cells file
for a year is left out and listed, and it must be one that was left out when the year's chips were chosen.
For each pair of maps, on the cells where they differ: A (the first map matches NAIP), B (the second does), U (?),
and the census bounds (A - B - U) / N to (A - B + U) / N over the year's N kept cells. The first map is closer to
NAIP if the lower bound is above 0, the second if the upper bound is below 0, else there is no clear difference.
Pooled: A, B, U and N summed over the years.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from kelp import config as C
from kelp import landsat as ls
from kelp import seeds

from kelp.handlabels import census_estimate as ce
from kelp.handlabels import estimate as s24
from kelp.handlabels import landsat_naip_sample as ns

PLAN = "protocols/exploratory/exploratory_landsat_naip.md"
FILES = (PLAN, "kelp/handlabels/landsat_naip_sample.py", "kelp/handlabels/landsat_naip_estimate.py",
         "kelp/landsat.py")
YEARS = ns.YEARS
# The plan's pairs, the first map named first: amendment 2's four, then each OlmoEarth map against Kelpwatch.
PAIRS = [("s2l8", "s2"), ("l8", "s2"), ("s2l8", "l8"), ("s2", "ts_base"),
         ("ts_base", "kelpwatch"), ("s2", "kelpwatch"), ("s2l8", "kelpwatch"), ("l8", "kelpwatch")]
LANDSAT = ("s2l8", "s2")  # the pair the plan describes in words
PARTS = ("kelpwatch_only", "olmoearth_only", "both_kelp", "both_none")
TESTED = ["matches"] + [f"{q}_called_kelp" for q in PARTS]
# Each census's own answer, OlmoEarth (the base runs) against Kelpwatch: A, B, U (docs/hand_labels.md).
EXPECT_TS = {2024: (103, 55, 60), 2022: (17, 129, 20), 2020: (101, 44, 45)}
EXPECT_2020 = {"cells": 190, "clear": 145, "kelp": 125, "none": 20, "kelpwatch_only": 68, "olmoearth_only": 122}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def labeled_set(job, labels):
    """One chip set's key with its labels, checked as every census checks a label file against its chips."""
    key = pd.read_csv(Path(job) / "key" / "key.csv")
    lab, chip_set = ce.read_labels(Path(job) / "blind", Path(labels))
    out = key.merge(lab[["id", "label"]], on="id", how="left", validate="one_to_one")
    assert out.label.notna().all(), f"{job}: a chip has no label"
    return out, chip_set


def earlier_labels(year, a):
    """Each station's first label of the year from its earlier sets, indexed by station: id, label, whether it is a
    census cell, and the source ("census" or "earlier")."""
    files = {2024: (a.first_labels, a.labels), 2022: (a.labels_2022,), 2020: (a.labels_2020,)}[year]
    rows = []
    for (job, _), f in zip(ns.earlier(year, a), files):
        kk, _ = labeled_set(job, f)
        kk["census"] = ns.is_census(year, kk)
        rows.append(kk[["station", "id", "stratum", "label", "census"]])
    first = pd.concat(rows, ignore_index=True).drop_duplicates("station", keep="first").set_index("station")
    first["source"] = np.where(first.census, "census", "earlier")
    return first


def part_of(kw, base):
    """Each cell's part: only Kelpwatch calls kelp, only the base runs do, both do, or neither does."""
    kw, base = np.asarray(kw), np.asarray(base)
    return np.select([(kw == 1) & (base == 0), (kw == 0) & (base == 1), (kw == 1) & (base == 1)],
                     list(PARTS[:3]), PARTS[3])


SPLIT = ("cells", "naip_kelp", "naip_none", "naip_unsure")


def pair_counts(naip, x, z):
    """On the cells where maps x and z (0/1) differ: A (x matches NAIP), B (z does), U (?), how many differ, and their
    NAIP classes split by which map calls kelp there."""
    naip, x, z = np.asarray(naip), np.asarray(x, int), np.asarray(z, int)
    d = x != z
    a, b, u, _, _ = ce.counts(naip[d], x[d], z[d])
    split = {side: dict(zip(SPLIT, (int(m.sum()), int((m & (naip == "1")).sum()), int((m & (naip == "0")).sum()),
                                    int((m & (naip == "?")).sum()))))
             for side, m in (("first_calls_kelp", d & (x == 1)), ("second_calls_kelp", d & (z == 1)))}
    return a, b, u, int(d.sum()), split


def pair_line(a, b, u, n, x, z, split=None):
    """A, B and U with the census bounds over n cells and how the census rule reads them; with the split by which map
    calls kelp, if given."""
    lo, hi = ce.bounds(a, b, u, n)
    d = ce.decide(lo, hi)
    return {"a_first_right": int(a), "b_second_right": int(b), "unjudged": int(u), "n_cells": int(n),
            "difference": [lo, hi], "code": d,
            "reading": f"{x} closer to NAIP" if d == "a" else f"{z} closer to NAIP" if d == "b" else "no clear difference",
            **({"split": split} if split is not None else {})}


def describe(codes, pooled):
    """The plan's words over the three years for the s2l8 map against the s2 map, from each year's census reading
    ("a": s2l8 closer, "b": s2 closer, None) and the pooled one."""
    seen = set(codes.values())
    if "a" in seen and "b" in seen:
        return "depends on the year"
    if pooled == "a" and "b" not in seen:
        return "the s2l8 map is closer to NAIP than the s2 map"
    return "no clear difference over the three years"  # the plan has no "s2 closer" wording: 2022 rules it out


def label_checks(dec_chips, dec_clear, dec_match, rep_chips, rep_same, rep_read):
    """The decoy and repeat checks with their flags (below 80% of clear decoys matching, or of repeats with the same
    class read as 1, 0 or ?). The decoy check also flags when no decoy has a clear label, as the censuses' decoy checks
    do: with no share to read, the check has not passed."""
    d = dec_match / dec_clear if dec_clear else None
    r = rep_read / rep_chips if rep_chips else None
    return {"decoys": {"chips": int(dec_chips), "clear": int(dec_clear), "match": int(dec_match),
                       "share": None if d is None else float(d), "flag": bool(d is None or d < s24.DECOY_MIN)},
            "repeats": {"chips": int(rep_chips), "same_class": int(rep_same), "same_read_class": int(rep_read),
                        "share_read": None if r is None else float(r), "flag": bool(r is not None and r < s24.DECOY_MIN)}}


def counts4(call, naip, part):
    """One call (a run's, or a map's 3-of-5) on a completed set: cells with a call, matches on the clear cells, and per
    part the cells called kelp with their NAIP classes. A cell with no call counts as not matching and not kelp."""
    call, naip, part = np.asarray(call, float), np.asarray(naip), np.asarray(part)
    clear = np.isin(naip, ["1", "0"])
    out = {"with_call": int((~np.isnan(call)).sum()),
           "matches": int((clear & (call == (naip == "1").astype(float))).sum())}
    for q in PARTS:
        kelp = (part == q) & (call == 1)
        out.update({f"{q}_cells": int((part == q).sum()), f"{q}_called_kelp": int(kelp.sum()),
                    f"{q}_naip_kelp": int((kelp & (naip == "1")).sum()),
                    f"{q}_naip_none": int((kelp & (naip == "0")).sum()),
                    f"{q}_naip_unsure": int((kelp & (naip == "?")).sum())})
    return out


def run_lines(calls, votes, naip, part):
    """Amendment 2's lines on a completed set: per map, each run, the mean over runs and the 3-of-5 call; for
    amendment 2's pairs, the exact permutation p over runs on each tested count."""
    out, per_run = {"maps": {}, "pairs": {}}, {}
    for m, c in calls.items():
        runs = {n: counts4(c[n].to_numpy(float), naip, part) for n in c.columns}
        per_run[m] = pd.DataFrame.from_dict(runs, orient="index")
        out["maps"][m] = {"runs": runs, "mean": {t: float(v) for t, v in per_run[m].mean().items()},
                          "vote": counts4(np.asarray(votes[m], float), naip, part)}
    for x, z in ls.PAIRS:
        if x in per_run and z in per_run:
            out["pairs"][f"{x} minus {z}"] = {
                t: {"diff": float(per_run[x][t].mean() - per_run[z][t].mean()),
                    "p": seeds.permutation_p(per_run[x][t].to_numpy(float), per_run[z][t].to_numpy(float))}
                for t in TESTED}
    return out, per_run


def gaps(calls, kw, labeled):
    """Per run: the kept cells where the run's own call differs from Kelpwatch and no label covers the cell (a run
    with no call counts as not calling kelp)."""
    kw, labeled = np.asarray(kw), np.asarray(labeled, bool)
    return {n: int((((np.nan_to_num(c[n].to_numpy(float)) == 1).astype(int) != kw) & ~labeled).sum())
            for c in calls.values() for n in c.columns}


def census_2020(stations, census, kwk, first):
    """2020's census cells as amendment 2 reads 2024's and 2022's: station, part and NAIP class, with the plan's
    counts checked, and the kept cells with Kelpwatch's call."""
    st = stations[census]
    pop = pd.DataFrame({"station": st, "part": np.where(kwk[census] == 1, "kelpwatch_only", "olmoearth_only"),
                        "naip": first.loc[st, "label"].map(s24.REF).to_numpy()})
    got = {"cells": len(pop), "clear": int(pop.naip.isin(["1", "0"]).sum()), "kelp": int((pop.naip == "1").sum()),
           "none": int((pop.naip == "0").sum()), **{q: int((pop.part == q).sum()) for q in ls.PARTS}}
    assert got == EXPECT_2020, f"2020 census: {got}, the plan says {EXPECT_2020}"
    return pop, pd.DataFrame({"kelpwatch": kwk.astype(float)}, index=stations)


def same_maps(year, left, summary):
    """Stops unless the maps left out now are the maps left out when the year's chips were chosen (the new set's
    summary.json). A cells file lost or added since then would change the completed set, so the labels would no longer
    cover the set the plan describes."""
    then = sorted(summary["maps_left_out"])
    if sorted(left) != then:
        raise SystemExit(f"{year}: maps left out now {sorted(left)}, when the chips were chosen {then}: a cells file "
                         "is missing or new, so the completed set is not the one that was labeled")


def year_lines(year, a, out):
    """Every line of one year; writes the year's cells table. Returns the lines, each pair's ((A, B, U, N), split),
    each map's per-run matches, and the label-check tally."""
    ref, k, olm, kw, coast = ns.population(year, a)
    stations = ref.index[k]
    kwk, coastk = kw[k].astype(int), coast[k]
    calls, votes, left = ns.map_calls(year, stations)
    assert "ts_base" in votes, f"{year}: the base runs have no cells file"
    first = earlier_labels(year, a)
    census = stations.isin(first.index[first.census.to_numpy(bool)])
    assert int(census.sum()) == ns.EXPECT_CENSUS[year] and (census == (votes["ts_base"] != kwk)).all(), \
        f"{year}: the census cells are not where the base runs and Kelpwatch differ"

    # The new set: its cells to label must be exactly the completed set's cells no earlier chip labels.
    new_dir, new_labels = Path(a.new) / str(year), getattr(a, f"new_labels_{year}")
    new, chip_set = labeled_set(new_dir, new_labels)
    summ = json.loads((new_dir / "key" / "summary.json").read_text())
    assert summ["year"] == year and summ["set"] == chip_set, f"{year}: summary.json is not the labeled set's"
    same_maps(year, left, summ)
    to = new[new.stratum == "to_label"]
    assert not to.station.isin(first.index).any(), f"{year}: a new chip is on a cell labeled before"
    anyd = np.logical_or.reduce([votes[m] != kwk for m in votes])
    want = set(stations[anyd & ~stations.isin(first.index)])
    assert want == set(to.station), f"{year}: the new chips are not the completed set's unlabeled cells"
    lab = pd.concat([first[["id", "label", "source"]], to.set_index("station")[["id", "label"]].assign(source="new")])
    assert lab.index.is_unique, f"{year}: a cell has two labels"
    S = stations[anyd]
    assert S.isin(lab.index).all(), f"{year}: a cell of the completed set has no label"
    naip = lab.loc[S, "label"].map(s24.REF).to_numpy()
    maps = {"kelpwatch": kwk[anyd], **{m: v[anyd] for m, v in votes.items()}}
    part = part_of(kwk[anyd], votes["ts_base"][anyd])

    pairs, raw = {}, {}
    for x, z in PAIRS:
        if x in maps and z in maps:
            a_, b_, u_, n_d, split = pair_counts(naip, maps[x], maps[z])
            assert a_ + b_ + u_ == n_d, f"{year} {x}, {z}: a differing cell is unlabeled"
            raw[(x, z)] = ((a_, b_, u_, len(k)), split)
            pairs[f"{x} against {z}"] = pair_line(a_, b_, u_, len(k), x, z, split)
    assert raw[("ts_base", "kelpwatch")][0][:3] == EXPECT_TS[year], \
        f"{year}: the base runs against Kelpwatch give {raw[('ts_base', 'kelpwatch')][0][:3]}, the census {EXPECT_TS[year]}"
    kelp_cells = {"kelpwatch": int(kwk.sum()), **{m: int(v.sum()) for m, v in votes.items()}}  # on the kept cells
    by_coast = {}
    if all(m in maps for m in LANDSAT):
        cs_ = coastk[anyd]
        for c in ("middle", "far"):
            m_ = cs_ == c
            a_, b_, u_, _, split = pair_counts(naip[m_], maps[LANDSAT[0]][m_], maps[LANDSAT[1]][m_])
            raw[("coast", c)] = ((a_, b_, u_, int((coastk == c).sum())), split)
            by_coast[c] = pair_line(a_, b_, u_, int((coastk == c).sum()), *LANDSAT, split)
    if year == 2024 and a.landsat_results and "s2l8 against s2" in pairs:  # set beside amendment 3's wording
        pairs["s2l8 against s2"]["amendment_3_wording_of_question_1"] = \
            json.loads(Path(a.landsat_results).read_text())["index_amendment3"]["wording"]["question_1"]

    runs, per_run = run_lines({m: c.loc[S] for m, c in calls.items()}, {m: v[anyd] for m, v in votes.items()},
                              naip, part)
    labeled = stations.isin(lab.index) | stations.isin(new.station)  # the new decoys are labeled too

    # Checks: the decoys, the repeats, and amendment 2's census lines (2020 alone; 2024 and 2022 against job 1993305).
    dec = new[new.stratum.str.startswith("decoy")]
    want_class = np.where(dec.stratum == "decoy_kelp", "1", "0")
    dc = dec.label.map(s24.REF).to_numpy()
    clear = np.isin(dc, ["1", "0"])
    rep = new[new.stratum == "repeat"]
    assert (rep.first_id.astype(str).to_numpy() == first.loc[rep.station, "id"].astype(str).to_numpy()).all(), \
        f"{year}: a repeat is not of its cell's first chip"
    old = first.loc[rep.station, "label"].to_numpy()
    tally = (len(dec), int(clear.sum()), int((clear & (dc == want_class)).sum()), len(rep),
             int((rep.label.to_numpy() == old).sum()),
             int((rep.label.map(s24.REF).to_numpy() == pd.Series(old).map(s24.REF).to_numpy()).sum()))
    if year == 2020:
        pop, kept = census_2020(stations, census, kwk, first)
        census_only = ls.census_lines(year, pop, kept)
    else:
        pop, kept = ls.census_cells(year, a)
        census_only = ls.census_lines(year, pop, kept)
        if a.landsat_results:
            then = json.loads(Path(a.landsat_results).read_text())["naip_census"][str(year)]
            assert json.dumps(json.loads(json.dumps(census_only)), sort_keys=True) == json.dumps(then, sort_keys=True), \
                f"{year}: amendment 2's lines differ from job 1993305's"
            census_only = {"equal_to_job_1993305": True}

    table = pd.DataFrame({"station": S, "coast": coastk[anyd], "part": part, **maps,
                          "id": lab.loc[S, "id"].to_numpy(), "label": lab.loc[S, "label"].to_numpy(), "naip": naip,
                          "source": lab.loc[S, "source"].to_numpy()})
    table.to_csv(out / f"cells_{year}.csv", index=False)
    lines = {"kept": int(len(k)), "maps_left_out": left, "new_set": chip_set,
             "completed_set": {"cells": int(len(S)), "by_part": {q: int((part == q).sum()) for q in PARTS},
                               "by_source": {s: int((table.source == s).sum()) for s in ("census", "earlier", "new")}},
             "kelp_cells_on_kept": kelp_cells, "pairs": pairs, "by_coast_s2l8_against_s2": by_coast,
             "runs": {**runs, "p": "descriptive: the added cells depend on the arms' own calls"},
             "runs_unlabeled_own_disagreement": gaps(calls, kwk, labeled), **label_checks(*tally),
             "census_only": census_only}
    matches = {m: d["matches"] for m, d in per_run.items()}
    return lines, raw, matches, tally


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp landsat-naip-estimate", description=__doc__.splitlines()[0])
    for f in ("--first", "--census", "--first-labels", "--labels", "--chips-2022", "--labels-2022", "--chips-2020",
              "--labels-2020", "--new", "--new-labels-2024", "--new-labels-2022", "--new-labels-2020"):
        ap.add_argument(f, required=True)
    ap.add_argument("--landsat-results", default=None, help="job 1993305's results.json, for the check")
    a = ap.parse_args(argv)
    out = C.OUTPUTS / "landsat_naip"
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    out.mkdir(parents=True)

    years, raw, matches, tallies = {}, {}, {}, []
    for year in YEARS:
        years[str(year)], raw[year], matches[year], t = year_lines(year, a, out)
        tallies.append(t)

    # Pooled only over all three years: a pair with a map left out of a year gets no pooled line and no wording.
    pooled, not_pooled = {}, []
    for x, z in PAIRS:
        if all((x, z) in raw[y] for y in YEARS):
            s = np.sum([raw[y][(x, z)][0] for y in YEARS], axis=0)
            split = {side: {f: sum(raw[y][(x, z)][1][side][f] for y in YEARS) for f in SPLIT}
                     for side in ("first_calls_kelp", "second_calls_kelp")}
            pooled[f"{x} against {z}"] = pair_line(*s, x, z, split)
        else:
            not_pooled.append(f"{x} against {z}")
    by_coast = {}
    for c in ("middle", "far"):
        if all(("coast", c) in raw[y] for y in YEARS):
            s = np.sum([raw[y][("coast", c)][0] for y in YEARS], axis=0)
            split = {side: {f: sum(raw[y][("coast", c)][1][side][f] for y in YEARS) for f in SPLIT}
                     for side in ("first_calls_kelp", "second_calls_kelp")}
            by_coast[c] = pair_line(*s, *LANDSAT, split)
    runs = {}
    for x, z in ls.PAIRS:
        if all(x in matches[y] and z in matches[y] for y in YEARS):
            sx = sum(matches[y][x].to_numpy(float) for y in YEARS)
            sz = sum(matches[y][z].to_numpy(float) for y in YEARS)
            runs[f"{x} minus {z}"] = {"diff": float(sx.mean() - sz.mean()), "p": seeds.permutation_p(sx, sz)}
    codes = {y: v["pairs"]["s2l8 against s2"]["code"] for y, v in years.items() if "s2l8 against s2" in v["pairs"]}
    words = describe(codes, pooled["s2l8 against s2"]["code"]) if "s2l8 against s2" in pooled else None
    checks = label_checks(*np.sum(tallies, axis=0))
    note = ("the old and new labels may not be comparable (a label check flags over the three sets)"
            if checks["decoys"]["flag"] or checks["repeats"]["flag"] else None)
    if note:  # the plan: every reading carries the note
        for v in years.values():
            v["note"] = note

    labels = [a.first_labels, a.labels, a.labels_2022, a.labels_2020, a.new_labels_2024, a.new_labels_2022,
              a.new_labels_2020]
    meta = {"plan": PLAN, "files_sha256": {f: sha256(C.ROOT / f) for f in FILES},
            "labels_sha256": {str(f): sha256(f) for f in labels}}
    res = {"meta": meta, "years": years,
           "pooled": {"pairs": pooled, "not_pooled": not_pooled, "by_coast_s2l8_against_s2": by_coast,
                      "runs_matches_summed": {**runs, "p": "descriptive: the added cells depend on the arms' own calls"},
                      "s2l8_map_against_s2_map": words, "label_checks": checks, "note": note}}
    (out / "results.json").write_text(json.dumps(res, indent=1, allow_nan=True) + "\n")

    for y, v in years.items():
        cs_ = v["completed_set"]
        print(f"\n{y}: {cs_['cells']} cells in the completed set ({cs_['by_source']}), {v['kept']} kept cells; "
              f"left out: {v['maps_left_out'] or 'none'}")
        for name, p in v["pairs"].items():
            print(f"  {name:24s} A {p['a_first_right']}, B {p['b_second_right']}, U {p['unjudged']}: "
                  f"{100 * p['difference'][0]:+.2f} to {100 * p['difference'][1]:+.2f} points, {p['reading']}")
        print(f"  kelp cells on the kept cells: {v['kelp_cells_on_kept']}")
        print(f"  decoys {v['decoys']}; repeats {v['repeats']}")
    print(f"\nPooled over the three years (not pooled: {not_pooled or 'none'}):")
    for name, p in pooled.items():
        print(f"  {name:24s} A {p['a_first_right']}, B {p['b_second_right']}, U {p['unjudged']}: "
              f"{100 * p['difference'][0]:+.2f} to {100 * p['difference'][1]:+.2f} points, {p['reading']}; "
              f"where the first calls kelp {p['split']['first_calls_kelp']}, where the second does "
              f"{p['split']['second_calls_kelp']}")
    for name, r in runs.items():
        print(f"  runs, matches summed (descriptive p), {name}: {r['diff']:+.1f} (p {r['p']:.3f})")
    print(f"  label checks over the three sets: {checks}" + (f"; NOTE: {note}" if note else ""))
    print(f"\nThe s2l8 map against the s2 map, as the plan words it: {words}")
    print(f"wrote {out / 'results.json'} and cells_<year>.csv")
    return 0


if __name__ == "__main__":
    main()
