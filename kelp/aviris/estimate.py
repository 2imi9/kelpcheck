"""AVIRIS-NG 2022 reference (protocols/independent_refs/prereg_aviris_2022.md), job 2, step 2: the estimate.

Joins the reference (python -m kelp aviris-reference) to the 2022 census's kept cells, its maps and the NAIP hand labels
of 2022, and writes the plan's two checks, its decision with the two-reference reading, and every line it reports
with no decision. Under each rule (A, the mean pixel cover; B, the share of canopy pixels) a kept cell's class comes
from the mean of its values over the dates that observe it: Kelp at 0.20 or more, No kelp under 0.03, `?` between.

Inputs:  --reference    aviris-reference's folder (cell_dates.csv, cells.csv, scenes.csv, endmember.json)
         --aviris       job 1's folder (tide_9411340_2022Q2.csv)
         --chips-2022, --labels-2022      the 2022 census chip job and set Y's labels
         --new, --new-labels-2022         the Landsat-on-NAIP chip job (its 2022/ folder) and set Q's labels
         --dataset      the backed-up rslearn dataset; its predict_2022 windows give the KD map
         data/processed/predictions/<run>_2022Q2_cells.csv   ts_base_*, ls_s2_*, ls_s2l8_*, ls_l8_*
Output:  outputs/aviris/results.json, outputs/aviris/cells.csv (one row per kept cell)
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from kelp import config as C
from kelp.baseline import index as s20
from kelp.handlabels import census_estimate as ce
from kelp.handlabels import estimate as s24
from kelp.handlabels import landsat_naip_estimate as lne
from kelp.handlabels import landsat_naip_sample as lns
from kelp.handlabels import naip2020_estimate as n20e
from kelp.handlabels import naip2020_sample as n20s
from kelp.handlabels import naip2022_estimate as n22e

PLAN = "protocols/independent_refs/prereg_aviris_2022.md"
FILES = (PLAN, "kelp/aviris/download.py", "kelp/aviris/reference.py", "kelp/aviris/estimate.py")
KELP_LINE, NONE_LINE, NEAR = 0.20, 0.03, 0.05
CHECK_SHARE, MIN_DATES, TARGET, MAY = 0.80, 3, "2022-05-17", "2022-05-01"
EXPECT_KEPT, EXPECT_CENSUS, EXPECT_NAIP = 9816, 166, (17, 129, 20)
GROUP = "predict_2022"
RULES = {"A": "value_a", "B": "value_b"}
MAIN = ("ts_base", "kelpwatch")
PAIRS = [("s2l8", "s2"), ("l8", "s2"), ("s2", "ts_base"), ("kd", "ts_base"), ("s2", "kelpwatch"),
         ("s2l8", "kelpwatch"), ("l8", "kelpwatch"), ("kd", "kelpwatch")]
SHIFTED = ("north", "south", "east", "west")
WORDS = {"a": "OlmoEarth closer to AVIRIS-NG", "b": "Kelpwatch closer to AVIRIS-NG", None: "no clear difference"}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def q2_values(cd, value, shift="none", dates=None):
    """Per station: the mean of value over the dates that observe it (one shift; some dates only, if given) and the
    number of those dates."""
    d = cd[cd["shift"] == shift]
    if dates is not None:
        d = d[d.date.isin(list(dates))]
    g = d.groupby("station")[value]
    return g.mean(), g.size()


def classes(v):
    """Step 10: Kelp "1" at 0.20 or more, No kelp "0" under 0.03, "?" in between."""
    v = np.asarray(v, float)
    return np.where(v >= KELP_LINE, "1", np.where(v < NONE_LINE, "0", "?"))


def pair(ref, x, z, n):
    """The census of maps x and z (0/1) against ref ("1", "0", "?") where they differ, with bounds over n cells."""
    ref, x, z = np.asarray(ref), np.asarray(x, int), np.asarray(z, int)
    d = x != z
    a, b, u = ce.counts(ref[d], x[d], z[d])[:3]
    lo, hi = ce.bounds(a, b, u, n) if n else (float("nan"), float("nan"))
    return {"a_first_right": int(a), "b_second_right": int(b), "unjudged": int(u), "differ": int(d.sum()),
            "n_cells": int(n), "difference": [lo, hi], "code": ce.decide(lo, hi) if n else None}


def worded(line, x, z):
    c = line["code"]
    return {**line, "reading": f"{x} closer to AVIRIS-NG" if c == "a" else f"{z} closer to AVIRIS-NG" if c == "b"
            else "no clear difference"}


def rule_check(ref, olm, kw):
    """The check of the rule on the cells where the two maps agree (they cannot enter A - B)."""
    ref, olm, kw = np.asarray(ref), np.asarray(olm, int), np.asarray(kw, int)
    bk, bn, clear = (olm == 1) & (kw == 1), (olm == 0) & (kw == 0), ref != "?"
    kc, nc = bk & clear, bn & clear
    m_k = float((ref[kc] == "1").mean()) if kc.any() else float("nan")
    m_n = float((ref[nc] == "0").mean()) if nc.any() else float("nan")
    c_k = float(clear[bk].mean()) if bk.any() else float("nan")
    return {"both_kelp": int(bk.sum()), "both_kelp_clear": int(kc.sum()), "both_kelp_clear_share": c_k,
            "both_kelp_matching": m_k, "both_none": int(bn.sum()), "both_none_clear": int(nc.sum()),
            "both_none_matching": m_n,
            "passes": bool(m_k >= CHECK_SHARE and m_n >= CHECK_SHARE and c_k >= 0.5)}  # a NaN fails


def coverage(observed, coast, census):
    """N must hold at least half of each coast's kept cells and at least half of the census disagreements."""
    observed, coast, census = np.asarray(observed, bool), np.asarray(coast), np.asarray(census, bool)
    per = {c: {"observed": int((observed & (coast == c)).sum()), "kept": int((coast == c).sum())}
           for c in ("middle", "far")}
    dis = {"observed": int((observed & census).sum()), "cells": int(census.sum())}
    ok = all(2 * v["observed"] >= v["kept"] for v in per.values()) and 2 * dis["observed"] >= dis["cells"]
    return {"by_coast": per, "census_disagreements": dis, "passes": bool(ok)}


def outcome(lines, checks_pass, rule_pass):
    """The decision: a map named under both rules, if both checks pass."""
    if not rule_pass:
        return "rule failed"
    if not checks_pass:
        return "too little coverage"
    a, b = lines["A"]["code"], lines["B"]["code"]
    return a if a == b else None


def two_references(naip_code, out):
    """The plan's reading of AVIRIS-NG's outcome beside NAIP's 2022 answer."""
    names = {"a": "OlmoEarth", "b": "Kelpwatch"}
    if out == "rule failed":
        return "the AVIRIS-NG rule failed its check: no decision is read, and NAIP's answer for 2022 stands alone"
    if out == "too little coverage":
        return "too little coverage: no decision is read, and NAIP's answer for 2022 stands alone"
    if out is None:
        return "no clear difference on AVIRIS-NG: NAIP's answer for 2022 stands alone"
    if out == naip_code:
        win, lose = names[out], names["b" if out == "a" else "a"]
        return (f"{win} was more accurate than {lose} on the N observed cells in 2022 by two fine references made "
                "from neither map's sensor")
    return "the two references disagree, and 2022 has no answer"


def prf(ref, call):
    """Precision, recall and F1 of a map against AVIRIS-NG's Kelp and No kelp (? left out)."""
    ref, call = np.asarray(ref), np.asarray(call, int)
    c = ref != "?"
    y, p = ref[c] == "1", call[c] == 1
    tp, fp, fn = int((y & p).sum()), int((~y & p).sum()), int((y & ~p).sum())
    pr = tp / (tp + fp) if tp + fp else float("nan")
    rc = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else float("nan")  # as kelp.metrics.f1_scores
    return {"clear": int(c.sum()), "tp": tp, "fp": fp, "fn": fn, "precision": pr, "recall": rc, "f1": f1}


def nearest_dates(cd, target=TARGET):
    """Per station, its observing date nearest the target (ties: the earlier), with the values."""
    d = cd[cd["shift"] == "none"].copy()
    d["gap"] = (pd.to_datetime(d.date) - pd.Timestamp(target)).abs()
    return d.sort_values(["station", "gap", "date"]).drop_duplicates("station").set_index("station")


def tide_at(starts, tide):
    """NOAA's verified six-minute water level at each start time, rounded to the nearest six minutes (NaN if missing
    or not verified)."""
    t = pd.to_datetime(tide.time_utc, utc=True)
    v = pd.to_numeric(tide.water_level_m, errors="coerce").where(tide.quality.astype(str).eq("v"))
    level = pd.Series(v.to_numpy(), index=t)
    level = level[~level.index.duplicated()]
    at = pd.to_datetime(pd.Series(list(starts)), utc=True).dt.round("6min")
    return [float(level.get(x, np.nan)) for x in at]


def confidence(P, call, y, unit, coast, direction=None):
    """Line 5: the AUC of u = 1 - |2P - 1| for each run's errors against y, by question 2 of the 2020 plan (its
    resampling of along-shore runs and its conditions): like with like when a direction is given, else one group."""
    U, E = 1 - np.abs(2 * P - 1), call != y[:, None]
    if direction is None:
        return n20e.q2(U, E, np.zeros_like(call), np.zeros(len(y), int), unit, coast)
    return n20e.q2(U, E, call, np.asarray(direction, int), unit, coast)


def check_windows(dataset, group=GROUP):
    """Stop unless every one of the 153 windows of the group has its three Sentinel-2 images (for KD)."""
    root = Path(dataset) / "windows" / group
    ws = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    n = [len(list(w.glob("layers/sentinel2_l2a*/*/geotiff.tif"))) for w in ws]
    if len(ws) != n20s.WINDOWS or any(v != n20s.IMAGES for v in n):
        raise SystemExit(f"{root}: {len(ws)} windows and {sum(n)} Sentinel-2 images; KD needs {n20s.WINDOWS} windows "
                         f"with {n20s.IMAGES} each")


def census_lines(cls, maps, mask, pairs=(MAIN,)):
    """Each pair's census over the cells in mask (N = their number), worded."""
    n = int(mask.sum())
    return {f"{x} against {z}": worded(pair(cls[mask], maps[x][mask], maps[z][mask], n), x, z) for x, z in pairs}


def clean(o):
    """Plain JSON values: numpy numbers and arrays as Python ones, NaN as null."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [clean(v) for v in (o.tolist() if isinstance(o, np.ndarray) else o)]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if np.isnan(o) else float(o)
    return o


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m kelp aviris-estimate", description=__doc__.split("\n\n")[0])
    for f in ("--reference", "--aviris", "--chips-2022", "--labels-2022", "--new", "--new-labels-2022", "--dataset"):
        ap.add_argument(f, required=True)
    ap.add_argument("--commits", default="", help="the git commits of the plan and the code, as given at submission")
    a = ap.parse_args(argv)
    if not a.commits.strip():
        raise SystemExit("--commits is empty: give the git commits of the plan and the code")
    out = C.OUTPUTS / "aviris"
    if out.exists():
        raise SystemExit(f"{out} exists; stopping (rename it to keep it)")
    ref_dir, av = Path(a.reference), Path(a.aviris)
    cd = pd.read_csv(ref_dir / "cell_dates.csv")
    rcells = pd.read_csv(ref_dir / "cells.csv").set_index("station")
    rscenes = pd.read_csv(ref_dir / "scenes.csv")
    endm = json.loads((ref_dir / "endmember.json").read_text())
    tide = pd.read_csv(av / "tide_9411340_2022Q2.csv")

    # The 2022 census's kept cells and maps, checked as the census code checks them; KD computed again.
    runs, ref, k, olm, kw, coast_all, *_ = n22e.population(a.chips_2022)
    assert len(k) == EXPECT_KEPT, f"{len(k)} kept cells, not {EXPECT_KEPT}"
    st, coast = ref.index[k], coast_all[k]
    calls, votes, left = lns.map_calls(2022, st)
    if left:
        raise SystemExit(f"maps without every run's 2022 cells file: {left}; stopping")
    assert (np.asarray(votes["ts_base"]) == olm[k]).all(), "the base runs' map differs from the census's"
    maps = {"kelpwatch": np.asarray(kw[k], int), **{m: np.asarray(v, int) for m, v in votes.items()}}
    check_windows(a.dataset)
    cut = s20.cutoffs_2024()["kd"][0]
    kdv, _, cover = n20s.kd_values(s20.window_grids(a.dataset, GROUP), ref.x.to_numpy(float), ref.y.to_numpy(float))
    maps["kd"] = np.asarray(n20s.kd_class(kdv, cover, cut)[k], int)
    census = maps["ts_base"] != maps["kelpwatch"]
    assert int(census.sum()) == EXPECT_CENSUS, f"{int(census.sum())} census disagreements, not {EXPECT_CENSUS}"

    # The NAIP labels of 2022: set Y (census and decoys) and set Q (new cells and decoys); a cell's first label stands.
    old = argparse.Namespace(chips_2022=a.chips_2022, labels_2022=a.labels_2022, first=None, census=None,
                             first_labels=None, labels=None, chips_2020=None, labels_2020=None)  # 2022 is read
    first = lne.earlier_labels(2022, old)
    qset, _ = lne.labeled_set(Path(a.new) / "2022", a.new_labels_2022)
    q = qset[qset.stratum != "repeat"].set_index("station")
    assert not q.index.isin(first.index).any(), "a set Q chip is on a cell set Y labeled"
    lab = pd.concat([first.assign(set="Y")[["id", "stratum", "label", "set"]],
                     q.assign(set="Q")[["id", "stratum", "label", "set"]]])
    assert lab.index.is_unique and lab.index.isin(st).all(), "labels off the kept cells"
    naip = lab.label.map(s24.REF).reindex(st).to_numpy()
    naip_line = pair(naip, maps["ts_base"], maps["kelpwatch"], len(st))
    got = (naip_line["a_first_right"], naip_line["b_second_right"], naip_line["unjudged"])
    assert got == EXPECT_NAIP, f"NAIP census {got}, docs/hand_labels.md says {EXPECT_NAIP}"

    # AVIRIS-NG's classes under each rule, from the dates that observe each kept cell (no shift).
    vals = {r: q2_values(cd, v) for r, v in RULES.items()}
    ndates = vals["A"][1].reindex(st).fillna(0).astype(int).to_numpy()
    obs = ndates > 0
    cls = {r: classes(v[0].reindex(st).to_numpy()) for r, v in vals.items()}
    N = int(obs.sum())
    print(f"kept cells {len(st)}, observed on at least one date {N}", flush=True)

    checks = {"rule": {r: rule_check(cls[r][obs], maps["ts_base"][obs], maps["kelpwatch"][obs]) for r in RULES},
              "coverage": coverage(obs, coast, census)}
    rule_pass = all(c["passes"] for c in checks["rule"].values())
    main_lines = {r: census_lines(cls[r], maps, obs)[f"{MAIN[0]} against {MAIN[1]}"] for r in RULES}
    out_code = outcome(main_lines, checks["coverage"]["passes"], rule_pass)
    decision = {"outcome": WORDS.get(out_code, out_code), "code": out_code,
                "two_references": two_references(naip_line["code"], out_code)}
    print(f"decision: {decision['outcome']}; {decision['two_references']}", flush=True)

    # Line 1: NAIP on the same cells.
    line1 = worded(pair(naip[obs], maps["ts_base"][obs], maps["kelpwatch"][obs], N), *MAIN)
    # Line 2: NAIP against AVIRIS-NG on every labeled cell.
    near = nearest_dates(cd)
    li = pd.Index(st).get_indexer(lab.index)
    line2 = {}
    for r, v in RULES.items():
        q2c = np.where(obs[li], cls[r][li], "not observed")
        nd = near[v].reindex(lab.index)
        ndc = np.where(nd.notna(), classes(nd.fillna(0).to_numpy()), "not observed")
        both = {}
        for name, avc in (("q2", q2c), ("nearest_17_may", ndc)):
            tab = pd.crosstab(pd.Series(lab.label.to_numpy(), name="naip"), pd.Series(avc, name="aviris"))
            nl = lab.label.map(s24.REF).to_numpy()
            clear = np.isin(nl, ["1", "0"]) & np.isin(avc, ["1", "0"])
            dec = {}
            for s in ("Y", "Q"):
                m = (lab.set.to_numpy() == s) & lab.stratum.str.startswith("decoy").to_numpy()
                want = np.where(lab.stratum.to_numpy() == "decoy_kelp", "1", "0")
                cm = m & np.isin(avc, ["1", "0"])
                share = float((avc[cm] == want[cm]).mean()) if cm.any() else float("nan")
                dec[s] = {"decoys": int(m.sum()), "clear": int(cm.sum()), "matching": share,
                          "flag": bool(not share >= CHECK_SHARE)}
            both[name] = {"table": {str(i): {str(c): int(tab.loc[i, c]) for c in tab.columns} for i in tab.index},
                          "both_clear": int(clear.sum()),
                          "agree_where_both_clear": float((nl[clear] == avc[clear]).mean()) if clear.any() else None,
                          "decoys": dec}
        line2[r] = both
    # Lines 3 and 4: the other pairs, and each map's own accuracy.
    line3 = {r: census_lines(cls[r], maps, obs, PAIRS) for r in RULES}
    line4 = {r: {m: {c: prf(cls[r][obs & (coast == c if c != "both" else True)],
                            v[obs & (coast == c if c != "both" else True)]) for c in ("both", "middle", "far")}
                 for m, v in maps.items()} for r in RULES}
    # Line 5: confidence, three ways.
    P = np.column_stack([runs[n].prob.to_numpy(float)[k] for n in s20.BASE])
    call = np.column_stack([runs[n].pred.to_numpy(float)[k] for n in s20.BASE])
    unit = s20.units(ref)[k]
    for v in np.unique(unit):
        assert len(set(coast[unit == v])) == 1, f"along-shore run {v} spans two coasts"
    line5 = {}
    for r in RULES:
        clr = obs & (cls[r] != "?")
        y = (cls[r] == "1").astype(int)
        res = {"a_all_clear_cells": confidence(P[clr], call[clr], y[clr], unit[clr], coast[clr])}
        cd_ = clr & census
        res["b_census_disagreements_pooled"] = confidence(P[cd_], call[cd_], y[cd_], unit[cd_], coast[cd_])
        res["c_census_disagreements_like_with_like"] = confidence(P[cd_], call[cd_], y[cd_], unit[cd_], coast[cd_],
                                                                  maps["ts_base"][cd_])
        line5[r] = res
    # Line 6: by date, with the tide.
    used = rscenes[rscenes.status == "used"]
    line6 = {}
    for d in sorted(cd[cd["shift"] == "none"].date.unique()):
        dd = cd[(cd["shift"] == "none") & (cd.date == d)].set_index("station")
        od = pd.Index(st).isin(dd.index)
        row = {"observed": int(od.sum()), "tide_m_mllw": tide_at(used[used.date == d].start, tide),
               "mean_cover_a": float(dd.value_a.reindex(st[od]).mean()) if od.any() else None}
        if 2 * od.sum() >= N:
            for r, v in RULES.items():
                c = classes(dd[v].reindex(st).fillna(0).to_numpy())
                row[r] = census_lines(c, maps, od)[f"{MAIN[0]} against {MAIN[1]}"]
        line6[d] = row
    # Line 7: cover against cover.
    from scipy.stats import spearmanr

    frac = ref.area.to_numpy(float) / C.PIXEL_AREA_M2
    va_all = vals["A"][0]
    hab_obs = ref.index.isin(va_all.index) & (ref.area.to_numpy(float) >= 0)
    line7 = {"kept_cells": dict(zip(("rho", "p"), map(float, spearmanr(frac[k][obs],
                                                                       va_all.reindex(st[obs]).to_numpy())))),
             "kept_n": N,
             "habitat_cells": dict(zip(("rho", "p"), map(float, spearmanr(frac[hab_obs],
                                                                          va_all.reindex(ref.index[hab_obs]))))),
             "habitat_n": int(hab_obs.sum())}
    # Line 8: variants of the main census.
    line8 = {}
    for name, col in (("endmember_0.8", "value_a08"), ("endmember_1.2", "value_a12")):
        v, _ = q2_values(cd, col)
        line8[name] = {"A": census_lines(classes(v.reindex(st).to_numpy()), maps, obs)[f"{MAIN[0]} against {MAIN[1]}"]}
    line8["near_line_to_unjudged"] = {}
    for r in RULES:
        v = vals[r][0].reindex(st).to_numpy()
        c = np.where(np.abs(v - KELP_LINE) < NEAR, "?", cls[r])
        line8["near_line_to_unjudged"][r] = census_lines(c, maps, obs)[f"{MAIN[0]} against {MAIN[1]}"]
    line8["three_dates_or_more"] = {r: census_lines(cls[r], maps, ndates >= MIN_DATES)[f"{MAIN[0]} against {MAIN[1]}"]
                                    for r in RULES}
    may = [d for d in cd.date.unique() if d >= MAY]
    line8["may_dates_only"] = {}
    for r, v in RULES.items():
        vm, nm = q2_values(cd, v, dates=may)
        om = pd.Index(st).isin(vm.index)
        line8["may_dates_only"][r] = census_lines(classes(vm.reindex(st).fillna(0).to_numpy()), maps, om)[
            f"{MAIN[0]} against {MAIN[1]}"]
    shore = rcells.shore.reindex(st).fillna(True).to_numpy(bool)
    line8["without_shore_cells"] = {r: census_lines(cls[r], maps, obs & ~shore)[f"{MAIN[0]} against {MAIN[1]}"]
                                    for r in RULES}
    line8["shifted_10_m"] = {}
    for r, v in RULES.items():
        per = {}
        for s in SHIFTED:
            vs, _ = q2_values(cd, v, shift=s)
            os_ = pd.Index(st).isin(vs.index)
            per[s] = census_lines(classes(vs.reindex(st).fillna(0).to_numpy()), maps, os_)[
                f"{MAIN[0]} against {MAIN[1]}"]
        lo = min(p["difference"][0] for p in per.values())
        hi = max(p["difference"][1] for p in per.values())
        line8["shifted_10_m"][r] = {"runs": per, "range_of_bounds": [lo, hi]}
    # Line 9: the rule's record.
    tb, kk = maps["ts_base"], maps["kelpwatch"]
    groups = np.select([(tb == 1) & (kk == 1), (tb == 0) & (kk == 0), tb == 1],
                       ["both kelp", "both none", "only OlmoEarth kelp"], "only Kelpwatch kelp")
    d0 = cd[cd["shift"] == "none"]
    obs_by = d0.merge(pd.DataFrame({"station": st, "kept": True}), on="station").groupby(["coast", "date"]).size()
    j1 = pd.read_csv(av / "scenes.csv", dtype=str, keep_default_na=False)
    line9 = {"endmember": endm, "scenes": {"used": int((rscenes.status == "used").sum()),
                                           "left_out": rscenes.loc[rscenes.status != "used",
                                                                   ["granule", "status"]].to_dict("records"),
                                           "left_out_by_download": j1.loc[j1.status.str.startswith("left out"),
                                                                          ["granule", "status"]].to_dict("records")},
             "per_scene": rscenes.drop(columns=[c for c in ("bands",) if c in rscenes]).to_dict("records"),
             "observed_by_coast_and_date": {f"{c} {d}": int(n) for (c, d), n in obs_by.items()},
             "kept_not_observed": {f"{c}, {g}": int(((~obs) & (coast == c) & (groups == g)).sum())
                                   for c in ("middle", "far") for g in ("both kelp", "both none",
                                                                        "only OlmoEarth kelp", "only Kelpwatch kelp")}}

    out.mkdir(parents=True)
    pd.DataFrame({"station": st, "coast": coast, "census_group": groups, **maps, "dates": ndates,
                  "value_a": vals["A"][0].reindex(st).to_numpy(), "value_b": vals["B"][0].reindex(st).to_numpy(),
                  "class_a": np.where(obs, cls["A"], ""), "class_b": np.where(obs, cls["B"], ""), "shore": shore,
                  "naip": lab.label.reindex(st).fillna("").to_numpy(), "naip_set": lab.set.reindex(st).fillna("")
                  .to_numpy()}).to_csv(out / "cells.csv", index=False)
    results = {"plan": PLAN, "commits": a.commits, "files_sha256": {f: sha256(f) for f in FILES},
               "kept": len(st), "observed": N, "kd_cutoff": float(cut), "naip_census_2022": worded(naip_line, *MAIN),
               "checks": checks, "main": main_lines, "decision": decision,
               "line_1_naip_on_the_same_cells": line1, "line_2_naip_against_aviris": line2,
               "line_3_other_pairs": line3, "line_4_own_accuracy": line4, "line_5_confidence": line5,
               "line_6_by_date": line6, "line_7_cover_against_cover": line7, "line_8_variants": line8,
               "line_9_record": line9}
    (out / "results.json").write_text(json.dumps(clean(results), indent=1) + "\n")
    for r in RULES:
        m = main_lines[r]
        print(f"rule {r}: A {m['a_first_right']}, B {m['b_second_right']}, U {m['unjudged']} over {m['n_cells']}: "
              f"{m['difference'][0] * 100:+.2f} to {m['difference'][1] * 100:+.2f} points, {m['reading']}; rule check "
              f"{'passes' if checks['rule'][r]['passes'] else 'fails'}", flush=True)
    print(f"wrote {out}/results.json and cells.csv")


if __name__ == "__main__":
    main()
