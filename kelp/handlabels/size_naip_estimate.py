"""Model size on NAIP (protocols/model_size/prereg_model_size.md), the estimate: every label joined to its key;
decision N, the b12 map against the s2 map pooled over 2024, 2022 and 2020 Q2 by the census rule with a rerun's
29-cell margin; its reading with decision K; and every NAIP line the plan reports.

Input:  --first, --census, --first-labels, --labels     the 2024 census (sets H and C): its two chip jobs' folders and
                                                        label files
        --chips-2022, --labels-2022                     the 2022 census (set Y)
        --chips-2020, --labels-2020                     the 2020 chip job (set X: census, KD sample, decoys) and labels
        --landsat, --landsat-labels-2024, --landsat-labels-2022, --landsat-labels-2020
                                                        python -m kelp landsat-naip-sample's folder (sets P, Q and R)
                                                        and their label files
        --new, --new-labels-2024, --new-labels-2022, --new-labels-2020
                                                        python -m kelp size-naip-sample's folder (sets L, M and N) and
                                                        their label files
        --landsat-naip-results                          job 2012329's results.json: its s2 and ts_base lines,
                                                        recomputed here, must equal it
        --size-results                                  python -m kelp size's results.json: decision K
        data/processed/predictions/<run>_<year>Q2_cells.csv   sz_b12_*, ls_s2_*, ls_s2l8_*, ls_l8_* and ts_base_* in
                                                        the three years
Output: outputs/size_naip/results.json                  decision N, its reading with K, every line the plan reports
        outputs/size_naip/cells_<year>.csv              each cell of the year's completed set: the six maps, its label
                                                        and where the label comes from

    python -m kelp size-naip-estimate --first <dir> --census <dir> --first-labels <csv> --labels <csv>
        --chips-2022 <dir> --labels-2022 <csv> --chips-2020 <dir> --labels-2020 <csv> --landsat <dir>
        --landsat-labels-2024 <csv> --landsat-labels-2022 <csv> --landsat-labels-2020 <csv> --new <dir>
        --new-labels-2024 <csv> --new-labels-2022 <csv> --new-labels-2020 <csv> --landsat-naip-results <json>
        --size-results <json>

Labels are read as before: Kelp 1, No kelp 0, Little kelp and Can't tell ?; a cell's first label of the year stands.
A year's completed set is every kept cell where any of the five OlmoEarth maps (the 3-of-5 calls of ts_base_*,
ls_s2_*, ls_s2l8_*, ls_l8_* and sz_b12_*) differs from Kelpwatch, and every one must be labeled. For a pair of maps, on
the cells where they differ: A (the first matches NAIP), B (the second does) and U (?), with the census bounds
(A - B - U) / N to (A - B + U) / N over the N kept cells, read against 0 per year. Decision N, pooled over the three
years (N = 30,246): the b12 map is closer to NAIP if A - B - U > 29, the s2 map if A - B + U < -29, else there is no
clear difference beyond a rerun.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from kelp import config as C
from kelp import seeds
from kelp import size as sz

from kelp.handlabels import census_estimate as ce
from kelp.handlabels import confidence as cf
from kelp.handlabels import estimate as s24
from kelp.handlabels import landsat_naip_estimate as ne
from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import size_naip_sample as sns

PLAN = sz.PLAN
FILES = (PLAN, "kelp/handlabels/size_naip_sample.py", "kelp/handlabels/size_naip_estimate.py",
         "kelp/handlabels/landsat_naip_sample.py", "kelp/handlabels/landsat_naip_estimate.py", "kelp/landsat.py",
         "kelp/size.py")
YEARS = sns.YEARS
# The plan's pairs, the first map named first: decision N's; b12 against the base runs and against Kelpwatch; the
# rerun (s2 against ts_base, the size of a rerun's gap); and the two checks against each census and the Landsat check.
PAIRS = [("b12", "s2"), ("b12", "ts_base"), ("b12", "kelpwatch"), ("s2", "ts_base"), ("ts_base", "kelpwatch"),
         ("s2", "kelpwatch")]
DECISION = ("b12", "s2")
CHECKED = [("s2", "ts_base"), ("ts_base", "kelpwatch"), ("s2", "kelpwatch")]  # must equal job 2012329's lines
RUN_PAIRS = [("b12", "s2"), ("s2", "ts_base")]  # per run: the plan's pair, and the rerun beside it
MARGIN = 29  # cells: the largest gap the pooled s2-against-ts_base bounds allow, 27 - 11 + 13
EXPECT_POOLED = {("s2", "ts_base"): (27, 11, 13), ("s2", "kelpwatch"): (228, 219, 130)}  # job 2012329, A, B, U
EXPECT_N = 30246  # kept cells over the three years: 9,926 + 9,816 + 10,504
SOURCES = ("census", "earlier", "landsat", "new")
LABEL_NOTE = "the old and new labels may not be comparable (a label check flags over the three sets)"
K_SHORT = {"agrees with Kelpwatch more": "more", "no clear difference": "no clear difference",
           "agrees with Kelpwatch less": "less"}
N_WORDS = {"a": "the b12 map is closer to NAIP", "b": "the s2 map is closer to NAIP",
           None: "no clear difference beyond a rerun"}
READING = {  # the plan's table: decision K, decision N's code
    ("more", "a"): "The bigger model is closer to both Kelpwatch and NAIP",
    ("more", None): "The bigger model follows Kelpwatch more without coming closer to NAIP",
    ("more", "b"): "The bigger model follows Kelpwatch more and is further from NAIP",
    ("no clear difference", "a"): "The bigger model is closer to NAIP at the same agreement with Kelpwatch",
    ("no clear difference", None): "No clear effect of size on either reference",
    ("no clear difference", "b"): "The bigger model is further from NAIP at the same agreement with Kelpwatch",
    ("less", "a"): "The bigger model moves from Kelpwatch toward NAIP",
    ("less", None): "The bigger model follows Kelpwatch less without coming closer to NAIP",
    ("less", "b"): "The bigger model follows Kelpwatch less and is further from NAIP"}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def num(v):
    """NaN as None, so the JSON stays plain."""
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else v


def same(x, y):
    """Whether two lines are equal once written as JSON."""
    return json.dumps(json.loads(json.dumps(x)), sort_keys=True) == json.dumps(json.loads(json.dumps(y)), sort_keys=True)


def margin(a, b, u):
    """The plan's margin rule on A, B and U: "a" (the first map closer) if A - B - U > MARGIN, "b" (the second) if
    A - B + U < -MARGIN, else None."""
    return "a" if a - b - u > MARGIN else "b" if a - b + u < -MARGIN else None


def decide_n(a, b, u, n):
    """Decision N on the pooled A, B and U of the b12 map against the s2 map over n kept cells: its code (margin), the
    census rule's own code (bounds against 0), and the plan's note when that reading excludes 0 but not the margin."""
    code, census = margin(a, b, u), ce.decide(*ce.bounds(a, b, u, n))
    return code, census, ("no larger than a rerun alone gives" if census is not None and code is None else None)


def years_note(codes):
    """The plan's note when one year reads b12 closer and another s2 closer (codes "a", "b" or None per year)."""
    return "the years disagree" if {"a", "b"} <= set(codes.values()) else None


def earlier_labels(year, a):
    """Each station's first label of the year from the labeled sets before this plan's, indexed by station: id,
    stratum, label, whether it is a census cell, and the source: "census" or "earlier" (the census years' sets, read as
    kelp.handlabels.landsat_naip_estimate reads them) or "landsat" (the Landsat check's set, never a census cell)."""
    first = ne.earlier_labels(year, a)
    kk, _ = ne.labeled_set(Path(a.landsat) / str(year), getattr(a, f"landsat_labels_{year}"))
    assert kk.id.str.startswith(ns.PREFIX[year]).all(), f"{year}: not the Landsat check's set"
    kk = kk.set_index("station")[["id", "stratum", "label"]].assign(census=False, source="landsat")
    both = pd.concat([first, kk])
    return both[~both.index.duplicated(keep="first")]


def probs_of(calls, year):
    """Per map, each run's P(kelp) on the stations of its calls (NaN where it has none)."""
    pred = C.PROCESSED / "predictions"
    return {m: pd.DataFrame({n: pd.read_csv(pred / f"{n}_{year}Q2_cells.csv").set_index("station").prob
                             .reindex(c.index).to_numpy(float) for n in c.columns}, index=c.index)
            for m, c in calls.items()}


def conf_sets(calls, probs, naip):
    """Per run, on the clear cells of the completed set where it has a call and a P(kelp): (u, e), with
    u = 1 - |2P - 1| and e = 1 where the run's call differs from NAIP's class."""
    naip = np.asarray(naip)
    clear, truth = np.isin(naip, ["1", "0"]), (naip == "1").astype(float)
    out = {}
    for m, c in calls.items():
        for n in c.columns:
            call, p = c[n].to_numpy(float), probs[m][n].to_numpy(float)
            ok = clear & np.isfinite(call) & np.isfinite(p)
            out[n] = (1 - np.abs(2 * p[ok] - 1), (call[ok] != truth[ok]).astype(int))
    return out


def conf_lines(sets, arms):
    """Per run: its cells, errors and right calls, and the AUC of u for its errors (kelp.handlabels.confidence.auc,
    checked against inferenceX), given only when the run has at least 10 errors and 10 right calls, as in the earlier
    NAIP confidence lines; the mean AUC per arm; and per run pair the difference of means with its exact permutation p
    (None when a run of either arm has no AUC)."""
    runs = {}
    for n, (u, e) in sets.items():
        ne_ = int(e.sum())
        enough = ne_ >= cf.FLOOR and len(e) - ne_ >= cf.FLOOR
        runs[n] = {"cells": int(len(e)), "errors": ne_, "right": int(len(e) - ne_),
                   "auc": float(cf.auc(u, e)) if enough else None}
    auc = {m: np.array([np.nan if runs[n]["auc"] is None else runs[n]["auc"] for n in names], float)
           for m, names in arms.items()}
    return {"runs": runs, "floor": cf.FLOOR, "arms_mean": {m: num(float(v.mean())) for m, v in auc.items()},
            "pairs": {f"{x} minus {z}": {"diff": num(float(auc[x].mean() - auc[z].mean())),
                                         "p": num(float(seeds.permutation_p(auc[x], auc[z])))}
                      for x, z in RUN_PAIRS},
            "note": "on a selected set: the cells where some map differs from Kelpwatch"}


def run_lines(calls, votes, naip, part):
    """Per map: each run's counts on the completed set (kelp.handlabels.landsat_naip_estimate.counts4: matches on the
    clear cells, cells with a call, kelp calls by part), their mean and the 3-of-5 call's; for the run pairs, the
    difference of mean matches with its exact permutation p over runs. Returns the lines and each map's per-run
    matches."""
    out, matches = {"maps": {}, "pairs": {}}, {}
    for m, c in calls.items():
        runs = {n: ne.counts4(c[n].to_numpy(float), naip, part) for n in c.columns}
        per_run = pd.DataFrame.from_dict(runs, orient="index")
        matches[m] = per_run["matches"].to_numpy(float)
        out["maps"][m] = {"runs": runs, "mean": {t: float(v) for t, v in per_run.mean().items()},
                          "vote": ne.counts4(np.asarray(votes[m], float), naip, part)}
    for x, z in RUN_PAIRS:
        out["pairs"][f"{x} minus {z}"] = {"diff": float(matches[x].mean() - matches[z].mean()),
                                          "p": num(float(seeds.permutation_p(matches[x], matches[z])))}
    return out, matches


def label_tally(new, first):
    """The new set's label checks as counts: decoys, clear decoys, clear decoys matching their class, repeats, repeats
    with the same label as the cell's first, and repeats with the same class read as 1, 0 or ?."""
    dec = new[new.stratum.str.startswith("decoy")]
    want_class = np.where(dec.stratum == "decoy_kelp", "1", "0")
    dc = dec.label.map(s24.REF).to_numpy()
    clear = np.isin(dc, ["1", "0"])
    rep = new[new.stratum == "repeat"]
    assert rep.station.isin(first.index[first.census.to_numpy(bool)]).all() and \
        (rep.first_id.astype(str).to_numpy() == first.loc[rep.station, "id"].astype(str).to_numpy()).all(), \
        "a repeat is not of a census cell's first chip"
    old = first.loc[rep.station, "label"].to_numpy()
    return (len(dec), int(clear.sum()), int((clear & (dc == want_class)).sum()), len(rep),
            int((rep.label.to_numpy() == old).sum()),
            int((rep.label.map(s24.REF).to_numpy() == pd.Series(old).map(s24.REF).to_numpy()).sum()))


def year_lines(year, a, then):
    """Every line of one year. Returns the lines, each pair's ((A, B, U, N), split), each map's per-run matches, each
    run's (u, e), the label-check tally and the year's cells table."""
    ref, k, olm, kw, coast = ns.population(year, a)
    stations = ref.index[k]
    kwk, coastk = kw[k].astype(int), coast[k]
    calls, votes, left = sns.map_calls(year, stations)
    if left:
        raise SystemExit(f"{year}: no cells file for {left}: a map that failed its gate needs an amendment first")
    first = earlier_labels(year, a)
    census = stations.isin(first.index[first.census.to_numpy(bool)])
    assert int(census.sum()) == ns.EXPECT_CENSUS[year] and (census == (votes["ts_base"] != kwk)).all(), \
        f"{year}: the census cells are not where the base runs and Kelpwatch differ"

    # The new set: its cells to label must be exactly the kept cells where the b12 map differs from Kelpwatch and no
    # earlier labeled chip covers the cell.
    new, chip_set = ne.labeled_set(Path(a.new) / str(year), getattr(a, f"new_labels_{year}"))
    assert new.id.str.startswith(sns.PREFIX[year]).all(), f"{year}: not this plan's set"
    to = new[new.stratum == "to_label"]
    assert not to.station.isin(first.index).any(), f"{year}: a new chip is on a cell labeled before"
    d12 = votes["b12"] != kwk
    assert set(stations[d12 & ~stations.isin(first.index)]) == set(to.station), \
        f"{year}: the new chips are not the unlabeled cells where the b12 map differs from Kelpwatch"
    lab = pd.concat([first[["id", "label", "source"]], to.set_index("station")[["id", "label"]].assign(source="new")])
    assert lab.index.is_unique, f"{year}: a cell has two labels"
    anyd = np.logical_or.reduce([votes[m] != kwk for m in sns.MAPS])
    S = stations[anyd]
    assert S.isin(lab.index).all(), f"{year}: a cell of the completed set has no label"
    naip = lab.loc[S, "label"].map(s24.REF).to_numpy()
    maps = {"kelpwatch": kwk[anyd], **{m: v[anyd] for m, v in votes.items()}}
    part = ne.part_of(kwk[anyd], votes["ts_base"][anyd])

    pairs, raw = {}, {}
    for x, z in PAIRS:
        a_, b_, u_, n_d, split = ne.pair_counts(naip, maps[x], maps[z])
        assert a_ + b_ + u_ == n_d, f"{year} {x}, {z}: a differing cell is unlabeled"
        raw[(x, z)] = ((a_, b_, u_, len(k)), split)
        pairs[f"{x} against {z}"] = ne.pair_line(a_, b_, u_, len(k), x, z, split)
    assert raw[("ts_base", "kelpwatch")][0][:3] == ne.EXPECT_TS[year], \
        f"{year}: the base runs against Kelpwatch give {raw[('ts_base', 'kelpwatch')][0][:3]}, the census {ne.EXPECT_TS[year]}"
    for x, z in CHECKED:
        assert same(pairs[f"{x} against {z}"], then["years"][str(year)]["pairs"][f"{x} against {z}"]), \
            f"{year}: {x} against {z} differs from job 2012329's line"
    by_coast = {}
    for c in ("middle", "far"):
        m_ = coastk[anyd] == c
        a_, b_, u_, _, split = ne.pair_counts(naip[m_], maps["b12"][m_], maps["s2"][m_])
        n_c = int((coastk == c).sum())
        raw[("coast", c)] = ((a_, b_, u_, n_c), split)
        by_coast[c] = ne.pair_line(a_, b_, u_, n_c, *DECISION, split)

    sub = {m: c.loc[S] for m, c in calls.items()}
    runs, matches = run_lines(sub, {m: v[anyd] for m, v in votes.items()}, naip, part)
    conf = conf_sets(sub, probs_of(sub, year), naip)
    labeled = stations.isin(lab.index) | stations.isin(new.station)  # the new decoys are labeled too
    tally = label_tally(new, first)
    summ = json.loads((Path(a.new) / str(year) / "key" / "summary.json").read_text())
    assert summ["year"] == year and summ["set"] == chip_set, f"{year}: summary.json is not the labeled set's"

    table = pd.DataFrame({"station": S, "coast": coastk[anyd], "part": part, **maps,
                          "id": lab.loc[S, "id"].to_numpy(), "label": lab.loc[S, "label"].to_numpy(), "naip": naip,
                          "source": lab.loc[S, "source"].to_numpy()})
    s12 = lab.loc[stations[d12], "source"].to_numpy()
    lines = {"kept": int(len(k)), "new_set": chip_set,
             "completed_set": {"cells": int(len(S)), "by_part": {q: int((part == q).sum()) for q in ne.PARTS},
                               "by_source": {s: int((table.source == s).sum()) for s in SOURCES}},
             "b12_differs_from_kelpwatch": {"cells": int(d12.sum()),
                                            "label_from": {s: int((s12 == s).sum()) for s in SOURCES}},
             "kelp_cells_on_kept": {"kelpwatch": int(kwk.sum()), **{m: int(v.sum()) for m, v in votes.items()}},
             "pairs": pairs, "by_coast_b12_against_s2": by_coast,
             "runs": {**runs, "p": "descriptive: the added cells depend on the maps' own calls"},
             "runs_unlabeled_own_disagreement": ne.gaps(calls, kwk, labeled),
             "confidence": conf_lines(conf, {m: list(c.columns) for m, c in calls.items()}),
             "repeats_fetched_again_same": summ["repeats_fetched_again_same"], **ne.label_checks(*tally)}
    return lines, raw, matches, conf, tally, table


def pooled_line(raw, key, x, z):
    """A pair's line pooled over the three years: A, B, U and N summed, with the split summed."""
    s = np.sum([raw[y][key][0] for y in YEARS], axis=0)
    split = {side: {f: sum(raw[y][key][1][side][f] for y in YEARS) for f in ne.SPLIT}
             for side in ("first_calls_kelp", "second_calls_kelp")}
    return ne.pair_line(*s, x, z, split)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp size-naip-estimate", description=__doc__.splitlines()[0])
    for f in ("--first", "--census", "--first-labels", "--labels", "--chips-2022", "--labels-2022", "--chips-2020",
              "--labels-2020", "--landsat", "--landsat-labels-2024", "--landsat-labels-2022", "--landsat-labels-2020",
              "--new", "--new-labels-2024", "--new-labels-2022", "--new-labels-2020", "--landsat-naip-results",
              "--size-results"):
        ap.add_argument(f, required=True)
    a = ap.parse_args(argv)
    size = json.loads(Path(a.size_results).read_text())
    k_dec = size["decision"]
    assert size["meta"]["plan"] == PLAN and all(k_dec[f] == v for f, v in sz.DECISION.items()) and \
        k_dec["decision"] in K_SHORT, f"{a.size_results} is not decision K of {PLAN}"
    then = json.loads(Path(a.landsat_naip_results).read_text())
    out = C.OUTPUTS / "size_naip"
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    # Every file is hashed first, so a missing one stops the job before any work.
    labels = [a.first_labels, a.labels, a.labels_2022, a.labels_2020, a.landsat_labels_2024, a.landsat_labels_2022,
              a.landsat_labels_2020, a.new_labels_2024, a.new_labels_2022, a.new_labels_2020]
    meta = {"plan": PLAN, "files_sha256": {f: sha256(C.ROOT / f) for f in FILES},
            "labels_sha256": {str(f): sha256(f) for f in labels},
            "inputs_sha256": {str(f): sha256(f) for f in (a.size_results, a.landsat_naip_results)}}

    years, raw, matches, conf, tallies, tables = {}, {}, {}, {}, [], {}
    for year in YEARS:
        years[str(year)], raw[year], matches[year], conf[year], t, tables[year] = year_lines(year, a, then)
        tallies.append(t)

    # Pooled over the three years, read against 0 and against the margin; the checked pairs must equal job 2012329's.
    pooled = {}
    for x, z in PAIRS:
        line = pooled_line(raw, (x, z), x, z)
        if (x, z) in CHECKED:
            assert same(line, then["pooled"]["pairs"][f"{x} against {z}"]), \
                f"pooled {x} against {z} differs from job 2012329's line"
        abu = (line["a_first_right"], line["b_second_right"], line["unjudged"])
        if (x, z) in EXPECT_POOLED:
            assert abu == EXPECT_POOLED[(x, z)], f"pooled {x} against {z}: {abu}, not {EXPECT_POOLED[(x, z)]}"
        code = margin(*abu)
        pooled[f"{x} against {z}"] = {**line, "margin_code": code, "against_the_margin":
                                      f"{x} closer to NAIP beyond a rerun" if code == "a" else
                                      f"{z} closer to NAIP beyond a rerun" if code == "b" else
                                      "no clear difference beyond a rerun"}
    rerun = pooled["s2 against ts_base"]
    assert rerun["a_first_right"] - rerun["b_second_right"] + rerun["unjudged"] == MARGIN, "the margin is not 29"
    by_coast = {c: pooled_line(raw, ("coast", c), *DECISION) for c in ("middle", "far")}
    kelp_cells = {m: sum(years[str(y)]["kelp_cells_on_kept"][m] for y in YEARS)
                  for m in years[str(YEARS[0])]["kelp_cells_on_kept"]}
    runs = {}
    for x, z in RUN_PAIRS:
        sx, sz_ = sum(matches[y][x] for y in YEARS), sum(matches[y][z] for y in YEARS)
        runs[f"{x} minus {z}"] = {"diff": float(sx.mean() - sz_.mean()), "p": num(float(seeds.permutation_p(sx, sz_)))}
    conf_pooled = conf_lines({n: tuple(np.concatenate([conf[y][n][i] for y in YEARS]) for i in (0, 1))
                              for n in conf[YEARS[0]]}, {m: list(sns.ARMS[m]) for m in sns.MAPS})
    checks = ne.label_checks(*np.sum(tallies, axis=0))
    note = LABEL_NOTE if checks["decoys"]["flag"] or checks["repeats"]["flag"] else None

    # Decision N, and its reading with decision K.
    p = pooled["b12 against s2"]
    A, B, U, N = p["a_first_right"], p["b_second_right"], p["unjudged"], p["n_cells"]
    assert N == EXPECT_N, f"{N} kept cells over the three years, not {EXPECT_N}"
    code, census_code, rerun_note = decide_n(A, B, U, N)
    codes = {y: v["pairs"]["b12 against s2"]["code"] for y, v in years.items()}
    decision = {"pair": "b12 against s2", "a_first_right": A, "b_second_right": B, "unjudged": U, "n_cells": N,
                "difference": p["difference"], "margin_cells": MARGIN, "code": code, "decision": N_WORDS[code],
                "census_rule": p["reading"], "note": rerun_note, "years": codes, "years_note": years_note(codes),
                "split": p["split"], "label_note": note}
    together = {"k": k_dec["decision"], "k_diff": k_dec["diff"], "k_p": k_dec["p"], "n": N_WORDS[code],
                "described_as": READING[(K_SHORT[k_dec["decision"]], code)],
                "maps": "each NAIP reading names fixed maps (the b12 map against the s2 map), not an effect of size "
                        "in general", "label_note": note}
    if note:  # the plan: every reading carries the note
        for v in years.values():
            v["note"] = note

    res = {"meta": meta, "decision_n": decision, "reading": together, "years": years,
           "pooled": {"pairs": pooled, "by_coast_b12_against_s2": by_coast, "kelp_cells_on_kept": kelp_cells,
                      "runs_matches_summed": {**runs, "p": "descriptive: the added cells depend on the maps' own calls"},
                      "confidence": conf_pooled, "label_checks": checks, "note": note}}
    text = json.dumps(res, indent=1, allow_nan=True) + "\n"
    out.mkdir(parents=True)  # written only once every check has passed
    for year, table in tables.items():
        table.to_csv(out / f"cells_{year}.csv", index=False)
    (out / "results.json").write_text(text)

    for y, v in years.items():
        cs_ = v["completed_set"]
        print(f"\n{y}: {cs_['cells']} cells in the completed set ({cs_['by_source']}), {v['kept']} kept cells")
        for name, q in v["pairs"].items():
            print(f"  {name:24s} A {q['a_first_right']}, B {q['b_second_right']}, U {q['unjudged']}: "
                  f"{100 * q['difference'][0]:+.2f} to {100 * q['difference'][1]:+.2f} points, {q['reading']}")
        print(f"  kelp cells on the kept cells: {v['kelp_cells_on_kept']}")
        print(f"  decoys {v['decoys']}; repeats {v['repeats']}; repeats fetched again the same: "
              f"{v['repeats_fetched_again_same']}")
    print("\nPooled over the three years:")
    for name, q in pooled.items():
        print(f"  {name:24s} A {q['a_first_right']}, B {q['b_second_right']}, U {q['unjudged']}: "
              f"{100 * q['difference'][0]:+.2f} to {100 * q['difference'][1]:+.2f} points, {q['reading']}; "
              f"{q['against_the_margin']}")
    for name, r in runs.items():
        print(f"  runs, matches summed (descriptive p), {name}: {r['diff']:+.1f} (p {r['p']})")
    print(f"  confidence against NAIP, mean AUC per arm: {conf_pooled['arms_mean']}")
    print(f"  label checks over the three sets: {checks}" + (f"; NOTE: {note}" if note else ""))
    print(f"\nDecision N, b12 against s2 pooled: A {A}, B {B}, U {U} over {N:,} cells: {N_WORDS[code]}"
          + (f" (census rule: {p['reading']}; {rerun_note})" if rerun_note else "")
          + (f"; {decision['years_note']}" if decision["years_note"] else ""))
    print(f"With decision K ({k_dec['decision']}): {together['described_as']}")
    print(f"wrote {out / 'results.json'} and cells_<year>.csv")
    return 0


if __name__ == "__main__":
    main()
