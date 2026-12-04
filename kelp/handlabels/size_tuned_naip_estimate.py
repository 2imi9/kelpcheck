"""Model size with tuned settings on NAIP (protocols/model_size/prereg_model_size_tuned.md), the estimate: every label
joined to its key; decision N2, the base_t map against the tiny_t map pooled over 2024, 2022 and 2020 Q2 by the census
rule with the first plan's 29-cell margin; its reading with decision K2; and every NAIP line the plan reports.

Input:  --first, --census, --first-labels, --labels     the 2024 census (sets H and C): its two chip jobs' folders and
                                                        label files
        --chips-2022, --labels-2022                     the 2022 census (set Y)
        --chips-2020, --labels-2020                     the 2020 chip job (set X: census, KD sample, decoys) and labels
        --landsat, --landsat-labels-2024, --landsat-labels-2022, --landsat-labels-2020
                                                        python -m kelp landsat-naip-sample's folder (sets P, Q and R)
                                                        and their label files
        --size, --size-labels-2024, --size-labels-2022, --size-labels-2020
                                                        python -m kelp size-naip-sample's folder (the first model-size
                                                        plan's sets L, M and N) and their label files
        --tuned, --tuned-labels-2024, --tuned-labels-2022, --tuned-labels-2020
                                                        python -m kelp size-tuned-naip-sample's folder (sets D, E and
                                                        F) and their label files
        --landsat-naip-results                          job 2012329's results.json: its s2 and ts_base lines,
                                                        recomputed here, must equal it
        --size-tuned-results                            python -m kelp size-tuned's results.json: decision K2
        --size-naip-results                             optional: python -m kelp size-naip-estimate's results.json (the
                                                        first plan's estimate, if it has run); its b12-against-s2
                                                        lines, recomputed here, must equal it
        --configs                                       the runs' configs ($PROJ/configs); with
                                                        outputs/tune/round2/results.json, checked as python -m kelp
                                                        size-tuned checks them
        data/processed/predictions/<run>_<year>Q2_cells.csv   tu_tiny_*, sz_b12_*, ls_s2_*, ls_s2l8_*, ls_l8_* and
                                                        ts_base_* in the three years
Output: outputs/size_tuned_naip/results.json            decision N2, its reading with K2, every line the plan reports
        outputs/size_tuned_naip/cells_<year>.csv        each cell of the year's completed set: the seven maps, its
                                                        label and where the label comes from

    python -m kelp size-tuned-naip-estimate --first <dir> --census <dir> --first-labels <csv> --labels <csv>
        --chips-2022 <dir> --labels-2022 <csv> --chips-2020 <dir> --labels-2020 <csv> --landsat <dir>
        --landsat-labels-2024 <csv> --landsat-labels-2022 <csv> --landsat-labels-2020 <csv> --size <dir>
        --size-labels-2024 <csv> --size-labels-2022 <csv> --size-labels-2020 <csv> --tuned <dir>
        --tuned-labels-2024 <csv> --tuned-labels-2022 <csv> --tuned-labels-2020 <csv> --landsat-naip-results <json>
        --size-tuned-results <json> [--size-naip-results <json>] --configs <dir>

Labels are read as before: Kelp 1, No kelp 0, Little kelp and Can't tell ?. A cell's first label of the year stands,
the sets read oldest first: the census years' sets, the Landsat check's, the first model-size plan's, this plan's. A
year's completed set is every kept cell where any of the seven OlmoEarth maps differs from Kelpwatch (the 3-of-5 calls
of ts_base_*, ls_s2_*, ls_s2l8_*, ls_l8_*, sz_b12_* as b12, tu_tiny_* as tiny_t, and sz_b12_* again as base_t, since
Base kept its settings), and every one must be labeled. For a pair of maps, on the cells where they differ: A (the
first matches NAIP), B (the second does) and U (?), with the census bounds (A - B - U) / N to (A - B + U) / N over the
N kept cells, read against 0 per year. Decision N2, pooled over the three years (N = 30,246): the base_t map is closer
to NAIP if A - B - U > 29, the tiny_t map if A - B + U < -29, else there is no clear difference beyond a rerun.

The decoy and repeat checks are given for this plan's sets D, E and F and, since N2 reads many of its labels from them,
for the first plan's sets L, M and N, counted as that plan's estimate counts them (and checked against it if it has
run); if either group flags over its three sets, every reading carries the note that old and new labels may not be
comparable.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from kelp import config as C
from kelp import seeds
from kelp import size_tuned as st

from kelp.handlabels import confidence as cf
from kelp.handlabels import estimate as s24
from kelp.handlabels import landsat_naip_estimate as ne
from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import size_naip_estimate as sne
from kelp.handlabels import size_naip_sample as sns
from kelp.handlabels import size_tuned_naip_sample as stn

PLAN = st.PLAN
FILES = (PLAN, "kelp/handlabels/size_tuned_naip_sample.py", "kelp/handlabels/size_tuned_naip_estimate.py",
         "kelp/handlabels/size_naip_sample.py", "kelp/handlabels/size_naip_estimate.py",
         "kelp/handlabels/landsat_naip_sample.py", "kelp/handlabels/landsat_naip_estimate.py", "kelp/landsat.py",
         "kelp/size.py", "kelp/size_tuned.py", "kelp/tune.py", "kelp/seeds.py", "kelp/handlabels/confidence.py",
         "kelp/handlabels/census_estimate.py", "kelp/handlabels/estimate.py")
YEARS = stn.YEARS
MAPS = stn.MAPS  # the seven OlmoEarth maps, keys of stn.ARMS
DECISION = ("base_t", "tiny_t")
# The plan's pairs, the first map named first: decision N2's; base_t against b12 (what tuning did to Base: the same
# runs, so no cell differs) and against Kelpwatch; tiny_t against s2 (what tuning did to Tiny) and against Kelpwatch;
# the rerun (s2 against ts_base, the size of a rerun's gap); and the checks: ts_base against Kelpwatch (each census),
# s2 against Kelpwatch (the Landsat check, job 2012329) and b12 against s2 (the first plan's estimate).
PAIRS = [("base_t", "tiny_t"), ("base_t", "b12"), ("base_t", "kelpwatch"), ("tiny_t", "s2"), ("tiny_t", "kelpwatch"),
         ("s2", "ts_base"), ("ts_base", "kelpwatch"), ("s2", "kelpwatch"), ("b12", "s2")]
CHECKED = sne.CHECKED  # must equal job 2012329's lines, per year and pooled
FIRST_PLAN = [("b12", "s2")]  # must equal the first plan's estimate, per year and pooled, if that has run
RUN_PAIRS = [("base_t", "tiny_t"), ("tiny_t", "s2"), ("s2", "ts_base")]  # per run: N2's pair, tuned Tiny, the rerun
MARGIN, EXPECT_POOLED, EXPECT_N = sne.MARGIN, sne.EXPECT_POOLED, sne.EXPECT_N  # 29 cells, job 2012329's, 30,246
SOURCES = ("census", "earlier", "landsat", "size", "tuned")
K_SHORT, READING, LABEL_NOTE = sne.K_SHORT, sne.READING, sne.LABEL_NOTE  # the first plan's table, as the plan says
N_WORDS = {"a": "the base_t map is closer to NAIP", "b": "the tiny_t map is closer to NAIP",
           None: "no clear difference beyond a rerun"}
BIGGER = ("in the table, the bigger model is Base with its tuned settings, against Tiny with its tuned settings; the "
          "search kept Base's settings, so base_t is the b12 map")


def earlier_labels(year, a):
    """Each station's first label of the year from the labeled sets before this plan's, indexed by station: the sets
    the first plan's estimate reads (kelp.handlabels.size_naip_estimate.earlier_labels: "census", "earlier" and
    "landsat"), then the first plan's own set (L, M or N, every row, source "size", never a census cell), the same sets
    kelp.handlabels.size_tuned_naip_sample picked this plan's cells against."""
    first = sne.earlier_labels(year, a)
    kk, _ = ne.labeled_set(Path(a.size) / str(year), getattr(a, f"size_labels_{year}"))
    assert kk.id.str.startswith(sns.PREFIX[year]).all(), f"{year}: not the first model-size plan's set"
    kk = kk.set_index("station")[["id", "stratum", "label"]].assign(census=False, source="size")
    both = pd.concat([first, kk])
    return both[~both.index.duplicated(keep="first")]


def new_cells(stations, votes, kw, covered):
    """The kept cells this plan's set must label: where the tiny_t or the base_t map differs from Kelpwatch and no
    earlier label covers the cell."""
    d = np.logical_or.reduce([np.asarray(votes[m]) != np.asarray(kw) for m in stn.NEW])
    return set(stations[d & ~stations.isin(covered)])


def k2_of(res):
    """Decision K2 from python -m kelp size-tuned's results.json, checked to be this plan's."""
    k = res["decision"]
    assert res["meta"]["plan"] == PLAN and all(k.get(f) == v for f, v in st.DECISION.items()) and \
        k.get("decision") in K_SHORT, f"not decision K2 of {PLAN}"
    return k


def label_note(*checks):
    """The plan's note if a decoy or repeat check flags over three sets: this plan's (D, E, F) or the first plan's (L,
    M, N), whose labels N2 reads too. Each argument is kelp.handlabels.landsat_naip_estimate.label_checks's output."""
    return LABEL_NOTE if any(c["decoys"]["flag"] or c["repeats"]["flag"] for c in checks) else None


def run_lines(calls, votes, naip, part):
    """As kelp.handlabels.size_naip_estimate.run_lines, with this plan's run pairs: per map, each run's counts on the
    completed set (matches on the clear cells, cells with a call, kelp calls by part), their mean and the 3-of-5 call's;
    for the run pairs, the difference of mean matches with its exact permutation p over runs. Returns the lines and each
    map's per-run matches."""
    out, matches = {"maps": {}, "pairs": {}}, {}
    for m, c in calls.items():
        runs = {n: ne.counts4(c[n].to_numpy(float), naip, part) for n in c.columns}
        per_run = pd.DataFrame.from_dict(runs, orient="index")
        matches[m] = per_run["matches"].to_numpy(float)
        out["maps"][m] = {"runs": runs, "mean": {t: float(v) for t, v in per_run.mean().items()},
                          "vote": ne.counts4(np.asarray(votes[m], float), naip, part)}
    for x, z in RUN_PAIRS:
        out["pairs"][f"{x} minus {z}"] = {"diff": float(matches[x].mean() - matches[z].mean()),
                                          "p": sne.num(float(seeds.permutation_p(matches[x], matches[z])))}
    return out, matches


def conf_lines(sets, arms):
    """As kelp.handlabels.size_naip_estimate.conf_lines, with this plan's run pairs: per run its cells, errors and
    right calls, and the AUC of u for its errors, given only with at least 10 errors and 10 right calls; the mean AUC
    per arm; per run pair the difference of means with its exact permutation p (None when a run of either arm has no
    AUC)."""
    runs = {}
    for n, (u, e) in sets.items():
        ne_ = int(e.sum())
        enough = ne_ >= cf.FLOOR and len(e) - ne_ >= cf.FLOOR
        runs[n] = {"cells": int(len(e)), "errors": ne_, "right": int(len(e) - ne_),
                   "auc": float(cf.auc(u, e)) if enough else None}
    auc = {m: np.array([np.nan if runs[n]["auc"] is None else runs[n]["auc"] for n in names], float)
           for m, names in arms.items()}
    return {"runs": runs, "floor": cf.FLOOR, "arms_mean": {m: sne.num(float(v.mean())) for m, v in auc.items()},
            "pairs": {f"{x} minus {z}": {"diff": sne.num(float(auc[x].mean() - auc[z].mean())),
                                         "p": sne.num(float(seeds.permutation_p(auc[x], auc[z])))}
                      for x, z in RUN_PAIRS},
            "note": "on a selected set: the cells where some map differs from Kelpwatch"}


def year_lines(year, a, then, before):
    """Every line of one year. Returns the lines, each pair's ((A, B, U, N), split), each map's per-run matches, each
    run's (u, e), the label-check tally and the year's cells table."""
    ref, k, olm, kw, coast = ns.population(year, a)
    stations = ref.index[k]
    kwk, coastk = kw[k].astype(int), coast[k]
    calls, votes, left = stn.map_calls(year, stations)
    if left:
        raise SystemExit(f"{year}: no cells file for {left}: a map that failed its gate needs an amendment first")
    assert (votes["base_t"] == votes["b12"]).all(), f"{year}: base_t is not the b12 map"
    first = earlier_labels(year, a)
    census = stations.isin(first.index[first.census.to_numpy(bool)])
    assert int(census.sum()) == ns.EXPECT_CENSUS[year] and (census == (votes["ts_base"] != kwk)).all(), \
        f"{year}: the census cells are not where the base runs and Kelpwatch differ"

    # This plan's set: its key must hold every map's call as it stands now, and its cells to label must be exactly the
    # kept cells where the tiny_t or base_t map differs from Kelpwatch and no earlier label covers the cell.
    new, chip_set = ne.labeled_set(Path(a.tuned) / str(year), getattr(a, f"tuned_labels_{year}"))
    assert new.id.str.startswith(stn.PREFIX[year]).all(), f"{year}: not this plan's set"
    pos = stations.get_indexer(new.station)
    assert (pos >= 0).all(), f"{year}: a chip of this plan's set is not on a kept cell"
    for m, v in {"kelpwatch": kwk, **votes}.items():
        assert (new[m].to_numpy(int) == np.asarray(v)[pos]).all(), f"{year}: the {m} calls are not the chips' key's"
    to = new[new.stratum == "to_label"]
    assert not to.station.isin(first.index).any(), f"{year}: a new chip is on a cell labeled before"
    assert new_cells(stations, votes, kwk, first.index) == set(to.station), \
        f"{year}: the new chips are not the unlabeled cells where the tiny_t or base_t map differs from Kelpwatch"
    lab = pd.concat([first[["id", "label", "source"]], to.set_index("station")[["id", "label"]].assign(source="tuned")])
    assert lab.index.is_unique, f"{year}: a cell has two labels"
    anyd = np.logical_or.reduce([votes[m] != kwk for m in MAPS])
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
    assert raw[("base_t", "b12")][0][:3] == (0, 0, 0), f"{year}: the base_t and b12 maps differ somewhere"
    for x, z in CHECKED:
        assert sne.same(pairs[f"{x} against {z}"], then["years"][str(year)]["pairs"][f"{x} against {z}"]), \
            f"{year}: {x} against {z} differs from job 2012329's line"
    if before is not None:
        for x, z in FIRST_PLAN:
            assert sne.same(pairs[f"{x} against {z}"], before["years"][str(year)]["pairs"][f"{x} against {z}"]), \
                f"{year}: {x} against {z} differs from the first plan's estimate"
    by_coast = {}
    for c in ("middle", "far"):
        m_ = coastk[anyd] == c
        a_, b_, u_, _, split = ne.pair_counts(naip[m_], maps["base_t"][m_], maps["tiny_t"][m_])
        n_c = int((coastk == c).sum())
        raw[("coast", c)] = ((a_, b_, u_, n_c), split)
        by_coast[c] = ne.pair_line(a_, b_, u_, n_c, *DECISION, split)

    sub = {m: c.loc[S] for m, c in calls.items()}
    runs, matches = run_lines(sub, {m: v[anyd] for m, v in votes.items()}, naip, part)
    conf = sne.conf_sets(sub, sne.probs_of(sub, year), naip)
    labeled = stations.isin(lab.index) | stations.isin(new.station)  # this set's decoys are labeled too
    tally = sne.label_tally(new, first)
    # The first plan's set (L, M or N), whose labels N2 reads too: its checks as that plan's estimate counts them.
    size_set, _ = ne.labeled_set(Path(a.size) / str(year), getattr(a, f"size_labels_{year}"))
    size_tally = sne.label_tally(size_set, sne.earlier_labels(year, a))
    if before is not None:
        assert ne.label_checks(*size_tally) == {c: before["years"][str(year)][c] for c in ("decoys", "repeats")}, \
            f"{year}: the first plan's set's label checks differ from its estimate's"
    summ = json.loads((Path(a.tuned) / str(year) / "key" / "summary.json").read_text())
    assert summ["year"] == year and summ["set"] == chip_set, f"{year}: summary.json is not the labeled set's"

    table = pd.DataFrame({"station": S, "coast": coastk[anyd], "part": part, **maps,
                          "id": lab.loc[S, "id"].to_numpy(), "label": lab.loc[S, "label"].to_numpy(), "naip": naip,
                          "source": lab.loc[S, "source"].to_numpy()})
    differs = {}
    for m in stn.NEW:
        d = votes[m] != kwk
        src = lab.loc[stations[d], "source"].to_numpy()
        differs[f"{m}_differs_from_kelpwatch"] = {"cells": int(d.sum()),
                                                  "label_from": {s: int((src == s).sum()) for s in SOURCES}}
    lines = {"kept": int(len(k)), "tuned_set": chip_set,
             "completed_set": {"cells": int(len(S)), "by_part": {q: int((part == q).sum()) for q in ne.PARTS},
                               "by_source": {s: int((table.source == s).sum()) for s in SOURCES}},
             **differs,
             "kelp_cells_on_kept": {"kelpwatch": int(kwk.sum()), **{m: int(v.sum()) for m, v in votes.items()}},
             "pairs": pairs, "by_coast_base_t_against_tiny_t": by_coast,
             "runs": {**runs, "p": "descriptive: the added cells depend on the maps' own calls"},
             "runs_unlabeled_own_disagreement": ne.gaps(calls, kwk, labeled),
             "confidence": conf_lines(conf, {m: list(c.columns) for m, c in calls.items()}),
             "repeats_fetched_again_same": summ["repeats_fetched_again_same"], **ne.label_checks(*tally),
             "first_plan_set_label_checks": ne.label_checks(*size_tally)}
    return lines, raw, matches, conf, tally, size_tally, table


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp size-tuned-naip-estimate", description=__doc__.splitlines()[0])
    for f in ("--first", "--census", "--first-labels", "--labels", "--chips-2022", "--labels-2022", "--chips-2020",
              "--labels-2020", "--landsat", "--landsat-labels-2024", "--landsat-labels-2022", "--landsat-labels-2020",
              "--size", "--size-labels-2024", "--size-labels-2022", "--size-labels-2020", "--tuned",
              "--tuned-labels-2024", "--tuned-labels-2022", "--tuned-labels-2020", "--landsat-naip-results",
              "--size-tuned-results", "--configs"):
        ap.add_argument(f, required=True)
    ap.add_argument("--size-naip-results", help="the first plan's estimate (its results.json), if it has run")
    a = ap.parse_args(argv)
    out = C.OUTPUTS / "size_tuned_naip"
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    # Every file is hashed first, so a missing one stops the job before any work.
    labels = [a.first_labels, a.labels, a.labels_2022, a.labels_2020, a.landsat_labels_2024, a.landsat_labels_2022,
              a.landsat_labels_2020, a.size_labels_2024, a.size_labels_2022, a.size_labels_2020, a.tuned_labels_2024,
              a.tuned_labels_2022, a.tuned_labels_2020]
    inputs = [a.size_tuned_results, a.landsat_naip_results, *([a.size_naip_results] if a.size_naip_results else [])]
    meta = {"plan": PLAN, "files_sha256": {f: sne.sha256(C.ROOT / f) for f in FILES},
            "labels_sha256": {str(f): sne.sha256(f) for f in labels},
            "inputs_sha256": {str(f): sne.sha256(f) for f in inputs}}
    meta["picks"] = st.check_picks(C.ROOT / st.PICKS_FROM)  # the maps stand for round 2's picks
    st.check_configs(a.configs)
    k_dec = k2_of(json.loads(Path(a.size_tuned_results).read_text()))
    then = json.loads(Path(a.landsat_naip_results).read_text())
    before = json.loads(Path(a.size_naip_results).read_text()) if a.size_naip_results else None
    assert before is None or before["meta"]["plan"] == sne.PLAN, f"{a.size_naip_results} is not the first plan's estimate"
    if before is not None:  # the label files both estimates read (all but this plan's three) must be the ones it read
        old = set(before["meta"]["labels_sha256"].values())
        assert all(meta["labels_sha256"][str(f)] in old for f in labels[:-3]), \
            "a label file the first plan's estimate read is not the same file now"
    meta["first_plan_estimate_checked"] = before is not None

    years, raw, matches, conf, tallies, size_tallies, tables = {}, {}, {}, {}, [], [], {}
    for year in YEARS:
        years[str(year)], raw[year], matches[year], conf[year], t, ts, tables[year] = year_lines(year, a, then, before)
        tallies.append(t)
        size_tallies.append(ts)

    # Pooled over the three years, read against 0 and against the margin; the checked pairs must equal job 2012329's
    # lines and, if it has run, the first plan's estimate.
    pooled = {}
    for x, z in PAIRS:
        line = sne.pooled_line(raw, (x, z), x, z)
        if (x, z) in CHECKED:
            assert sne.same(line, then["pooled"]["pairs"][f"{x} against {z}"]), \
                f"pooled {x} against {z} differs from job 2012329's line"
        abu = (line["a_first_right"], line["b_second_right"], line["unjudged"])
        if (x, z) in EXPECT_POOLED:
            assert abu == EXPECT_POOLED[(x, z)], f"pooled {x} against {z}: {abu}, not {EXPECT_POOLED[(x, z)]}"
        code = sne.margin(*abu)
        pooled[f"{x} against {z}"] = {**line, "margin_code": code, "against_the_margin":
                                      f"{x} closer to NAIP beyond a rerun" if code == "a" else
                                      f"{z} closer to NAIP beyond a rerun" if code == "b" else
                                      "no clear difference beyond a rerun"}
        if before is not None and (x, z) in FIRST_PLAN:
            assert sne.same(pooled[f"{x} against {z}"], before["pooled"]["pairs"][f"{x} against {z}"]), \
                f"pooled {x} against {z} differs from the first plan's estimate"
    rerun = pooled["s2 against ts_base"]
    assert rerun["a_first_right"] - rerun["b_second_right"] + rerun["unjudged"] == MARGIN, "the margin is not 29"
    by_coast = {c: sne.pooled_line(raw, ("coast", c), *DECISION) for c in ("middle", "far")}
    kelp_cells = {m: sum(years[str(y)]["kelp_cells_on_kept"][m] for y in YEARS)
                  for m in years[str(YEARS[0])]["kelp_cells_on_kept"]}
    runs = {}
    for x, z in RUN_PAIRS:
        sx, sz_ = sum(matches[y][x] for y in YEARS), sum(matches[y][z] for y in YEARS)
        runs[f"{x} minus {z}"] = {"diff": float(sx.mean() - sz_.mean()),
                                  "p": sne.num(float(seeds.permutation_p(sx, sz_)))}
    conf_pooled = conf_lines({n: tuple(np.concatenate([conf[y][n][i] for y in YEARS]) for i in (0, 1))
                              for n in conf[YEARS[0]]}, {m: list(stn.ARMS[m]) for m in MAPS})
    checks = ne.label_checks(*np.sum(tallies, axis=0))
    size_checks = ne.label_checks(*np.sum(size_tallies, axis=0))
    assert before is None or size_checks == before["pooled"]["label_checks"], \
        "the first plan's sets' label checks differ from its estimate's"
    note = label_note(checks, size_checks)

    # Decision N2, and its reading with decision K2.
    p = pooled["base_t against tiny_t"]
    A, B, U, N = p["a_first_right"], p["b_second_right"], p["unjudged"], p["n_cells"]
    assert N == EXPECT_N, f"{N} kept cells over the three years, not {EXPECT_N}"
    code, census_code, rerun_note = sne.decide_n(A, B, U, N)
    codes = {y: v["pairs"]["base_t against tiny_t"]["code"] for y, v in years.items()}
    decision = {"pair": "base_t against tiny_t", "a_first_right": A, "b_second_right": B, "unjudged": U, "n_cells": N,
                "difference": p["difference"], "margin_cells": MARGIN, "code": code, "decision": N_WORDS[code],
                "census_rule": p["reading"], "note": rerun_note, "years": codes, "years_note": sne.years_note(codes),
                "split": p["split"], "label_note": note}
    together = {"k2": k_dec["decision"], "k2_diff": k_dec["diff"], "k2_p": k_dec["p"], "n2": N_WORDS[code],
                "described_as": READING[(K_SHORT[k_dec["decision"]], code)], "bigger_model": BIGGER,
                "maps": "each NAIP reading names fixed maps (the base_t map against the tiny_t map), not an effect of "
                        "size in general", "label_note": note}
    if note:  # the plan: every reading carries the note
        for v in years.values():
            v["note"] = note

    res = {"meta": meta, "decision_n2": decision, "reading": together, "years": years,
           "pooled": {"pairs": pooled, "by_coast_base_t_against_tiny_t": by_coast, "kelp_cells_on_kept": kelp_cells,
                      "runs_matches_summed": {**runs, "p": "descriptive: the added cells depend on the maps' own calls"},
                      "confidence": conf_pooled, "label_checks": checks, "first_plan_sets_label_checks": size_checks,
                      "note": note}}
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
    print(f"  label checks over this plan's three sets: {checks}")
    print(f"  label checks over the first plan's three sets: {size_checks}" + (f"; NOTE: {note}" if note else ""))
    print(f"  the first plan's estimate {'checked' if before is not None else 'not checked (it has not run)'}")
    print(f"\nDecision N2, base_t against tiny_t pooled: A {A}, B {B}, U {U} over {N:,} cells: {N_WORDS[code]}"
          + (f" (census rule: {p['reading']}; {rerun_note})" if rerun_note else "")
          + (f"; {decision['years_note']}" if decision["years_note"] else ""))
    print(f"With decision K2 ({k_dec['decision']}): {together['described_as']}")
    print(f"wrote {out / 'results.json'} and cells_<year>.csv")
    return 0


if __name__ == "__main__":
    main()
