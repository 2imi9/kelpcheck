"""Hand labels on NAIP 2020 (protocols/hand_labels/prereg_hand_labels_2020.md), step 4: join the labels to the key and answer the plan's
three questions.

Input:  <chips>/key/key.csv, summary.json, kd_2020Q2_cells.csv, olmoearth_, kelpwatch_ and kd_2020Q2.tif
        (and pairs_kelpwatch.csv, pairs_kd.csv with their sidecars where a set was sampled)
        <chips>/blind/                                  the chips as labeled
        hand_labels/naip2020/labels_<set>.csv           the labels, committed to git before this runs
        data/processed/predictions/ts_base_<i>_2020Q2_cells.csv   the maps' source; P and calls for question 2
        data/processed/predictions/ts_base_<i>_2024Q2_cells.csv, index_kd_2024Q2_cells.csv, index_ndvi_2024Q2_cells.csv,
        tiny_q2_p4_fix_2024Q2_cells.csv                 job 1658231's 2024 files, for Q1's KD cutoff (cutoffs_2024())
        <dataset>/windows/predict_2020/                 the backed-up Sentinel-2 windows: KD is computed again here, to
                                                        check the key's KD map and for KD's 2020 F1
        <first key csv>, <census key csv>, <2022 key csv>   the cells shown before (the home copies of the three keys)
        <census results.json>, <2022 results.json>      the 2024 and 2022 census answers, pooled with 2020
Output: <chips>/estimate/results.json

    python -m kelp naip2020-estimate --chips <dir> --labels <csv> --dataset <dir> --first-key <csv> \
        --census-key <csv> --key-2022 <csv> --census-results <json> --results-2022 <json>

Labels are read as before: Kelp 1, No kelp 0, Little kelp and Can't tell ?. Each question uses only its own set's
chips (in a sample, only the cells that set's own draw picked).
1. OlmoEarth or Kelpwatch, on the Kelpwatch set: in a census OlmoEarth is right on A, Kelpwatch on B, ? on U, and over
   the N kept cells the accuracy difference lies in [(A - B - U) / N, (A - B + U) / N]; that interval decides, and
   oe-inferencex's comparison is a cross-check. In a sample, oe-inferencex estimate decides by its own rule.
2. Confidence, on the Kelpwatch set's clear chips (no decision if that set is a sample). Per base run, P = prob, the
   call = pred, an error = a call that differs from the label, u = 1 - |2P - 1|. The cells are split by direction and
   by the run's own call; a run's AUC is the share of (error, right call) pairs within the same group where the error
   has the higher u, ties half, over all four groups together. The statistic is the mean of the five AUCs, with a 95%
   percentile interval over 1,000 resamples of along-shore runs (units() on all rows of ts_base_0_2020Q2_cells.csv,
   kept where they hold a cell): one generator, numpy default_rng(0), draws the middle coast's runs and then the far
   coast's, with replacement, for all 1,000 resamples (the coasts independent, as Q2b's pooled interval), and the same
   draws serve all five runs. A resample where any run has no pair is left out. Tested only if every run has 10 errors
   and 10 right calls in one group, the cells lie in at least 10 runs and at most 100 resamples are left out.
   Uncertainty points to the errors if the interval is above 0.5 and all five AUCs are; away from them if it is below
   0.5 and all five are; otherwise no clear relation.
3. OlmoEarth or KD, on the KD set: as question 1 with KD in place of Kelpwatch, over the same N.
The labels' SHA-256 goes into results.json, to compare with the file committed to git.
"""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from kelp.config import ROOT
from kelp.metrics import ABSENT, PRESENT, f1_scores

from kelp.baseline import index as s20
from kelp.handlabels import census_estimate as ce
from kelp.handlabels import confidence as cf
from kelp.handlabels import estimate as s24
from kelp.handlabels import naip2020_sample as ns
from kelp.handlabels import naip2022_sample as n22

from oe_inferencex import estimate as est

YEAR = ns.YEAR
PLAN = ROOT / "protocols" / "hand_labels" / "prereg_hand_labels_2020.md"
DECISION = s24.DECISION
DECISION_KD = {"a": "OlmoEarth closer to NAIP", "b": "KD closer to NAIP", None: "no clear difference"}
CLASSES = ce.CLASSES
OK_DIR, KW_DIR = "OlmoEarth kelp, Kelpwatch none", "Kelpwatch kelp, OlmoEarth none"
OK_KD, KD_DIR = "OlmoEarth kelp, KD none", "KD kelp, OlmoEarth none"
FLOOR, MIN_UNITS, MAX_LEFT_OUT = 10, 10, 100  # question 2's conditions
N_BOOT, SEED = 1000, 0
SETS = {"kelpwatch": ("kelpwatch", ns.CAP_KW), "kd": ("kd", ns.CAP_KD)}  # set name: (map b's key column, cap)


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def population(chips, dataset):
    """The 2020 kept cells as the chip job's three maps hold them, checked cell by cell against the base runs, the
    Kelpwatch labels and KD computed again from the backed-up windows with the 2024 cutoff. Returns a dict."""
    key = Path(chips) / "key"
    maps, tfs = {}, {}
    for name in ("olmoearth", "kelpwatch", "kd"):
        with rasterio.open(key / f"{name}_{YEAR}Q2.tif") as s:
            maps[name], tfs[name] = s.read(1), s.transform
    A, T0 = maps["olmoearth"], tfs["olmoearth"]
    for name, M in maps.items():
        assert tfs[name] == T0 and M.shape == A.shape and ((M == 255) == (A == 255)).all(), \
            f"the {name} map differs in shape"
    runs, ref, ok, calls, coast = n22.scored(YEAR)
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    fin = np.isfinite(x) & np.isfinite(y)
    col = np.where(fin, np.rint((np.nan_to_num(x) - T0.c) / n22.CELL - 0.5), -1).astype(int)
    row = np.where(fin, np.rint((T0.f - np.nan_to_num(y)) / n22.CELL - 0.5), -1).astype(int)
    on = fin & (row >= 0) & (row < A.shape[0]) & (col >= 0) & (col < A.shape[1])
    kept = np.zeros(len(ref), bool)
    kept[on] = A[row[on], col[on]] != 255
    k = np.flatnonzero(kept)
    assert len(k) == (A != 255).sum(), f"{len(k)} kept cells, {(A != 255).sum()} on the maps"
    assert ok[k].all(), "a kept cell is not scored"
    assert np.allclose(x[k], T0.c + (col[k] + 0.5) * n22.CELL, rtol=0, atol=1.0) and \
        np.allclose(y[k], T0.f - (row[k] + 0.5) * n22.CELL, rtol=0, atol=1.0), "a kept cell is off its grid square"
    cls = {}
    for name, M in maps.items():
        v = np.full(len(ref), -1)
        v[k] = M[row[k], col[k]]
        cls[name] = v
    assert (cls["olmoearth"][k] == (np.nansum(calls[k], axis=1) >= 3)).all(), "the OlmoEarth map differs from the runs"
    assert (cls["kelpwatch"][k] == (ref.label.to_numpy()[k] == PRESENT)).all(), "the Kelpwatch map differs from the labels"

    # KD again, from the same windows and the same 2024 cutoff, on every cell (the train coast too, for its F1).
    ns.check_backup(dataset)
    cut = s20.cutoffs_2024()["kd"][0]
    kdv, masked, cover = ns.kd_values(s20.window_grids(dataset, ns.GROUP), x, y)
    kdc = ns.kd_class(kdv, cover, cut)
    assert (cls["kd"][k] == kdc[k]).all(), "the KD map differs from KD computed again"
    kc = pd.read_csv(key / f"kd_{YEAR}Q2_cells.csv", index_col=0)
    m = np.flatnonzero(ok)
    assert kc.index.equals(ref.index[m]), "kd_2020Q2_cells.csv holds other cells"
    assert np.allclose(kc.kd.to_numpy(float), kdv[m], rtol=0, atol=1e-12, equal_nan=True) and \
        np.allclose(kc.coverage.to_numpy(float), cover[m], rtol=0, atol=1e-12, equal_nan=True) and \
        (kc.kd_class.to_numpy() == kdc[m]).all() and (kc.kept.to_numpy(bool) == kept[m]).all(), \
        "kd_2020Q2_cells.csv differs from KD computed again"
    return {"runs": runs, "ref": ref, "calls": calls, "coast": coast, "k": k, "row": row, "col": col,
            "shape": A.shape, "cut": cut, "kd_class_all": kdc, "kd_cover_all": cover, **cls}


def tally(ref_class, olm, other, n_pop, n_dis, census):
    """A, B and U on some labeled cells of a set, with the census bounds over n_pop (counts only in a sample)."""
    a, b, u, _, _ = ce.counts(np.asarray(ref_class), np.asarray(olm), np.asarray(other))
    d = {"n_cells": int(n_pop), "n_disagree": int(n_dis), "labelled": int(len(ref_class)), "a_right": a,
         "b_right": b, "unjudged": u}
    if census:
        d["difference"] = list(ce.bounds(a, b, u, n_pop)) if n_pop else None
    return d


def show(name, d, b_name):
    dd = d.get("difference")
    print(f"  {name}: {d['labelled']} labeled of {d['n_disagree']}; OlmoEarth right {d['a_right']}, {b_name} "
          f"{d['b_right']}, ? {d['unjudged']}" + (f"; difference {100 * dd[0]:+.2f} to {100 * dd[1]:+.2f} points over "
                                                  f"its {d['n_cells']} cells" if dd else ""))


def question(chips, work, kk, P, name, differ, census):
    """Questions 1 and 3 on one set's chips: (the set's labeled rows, the result)."""
    other, cap = SETS[name]
    b_name = "Kelpwatch" if name == "kelpwatch" else "KD"
    N, D = len(P["k"]), len(differ)
    pop = kk[kk[f"in_{name}_set"]].copy()
    pop["ref"] = pop.label.map(s24.REF)
    srow = f"{name}_set_row"
    if census:
        assert sorted(pop.ref_row) == sorted(differ.tolist()), f"the {name} set's chips are not all its cells once"
        assert (pop.sort_values(srow).ref_row.to_numpy() == differ).all(), f"the {name} set's rows are not file order"
    else:
        assert len(pop) == cap and pop.ref_row.is_unique and np.isin(pop.ref_row, differ).all()
    assert sorted(pop[srow]) == list(range(len(pop))), f"the {name} set's rows are not 0 to {len(pop) - 1}"
    po, pb = pop.olmoearth.to_numpy(), pop[other].to_numpy()
    assert (po != pb).all(), f"a {name}-set chip is not a disagreement"
    A, B, U, rc, unj = ce.counts(pop.ref.to_numpy(), po, pb)
    rr = pop.ref_row.to_numpy()
    if census:
        lo, hi = ce.bounds(A, B, U, N)
        verdict = ce.decide(lo, hi)
        print(f"Census of the {D} cells where OlmoEarth and {b_name} differ, among {N} kept cells: OlmoEarth right on "
              f"{A}, {b_name} on {B}, ? on {U}; difference {100 * lo:+.2f} to {100 * hi:+.2f} points")
        res = {"design": "census", "n_population": N, "n_disagree": D, "a_right": A, "b_right": B, "unjudged": U,
               "difference": [lo, hi], "verdict": verdict, "inferencex": None}
        if D:  # oe-inferencex's cross-check needs at least one disagreement
            idx = P["row"][rr] * P["shape"][1] + P["col"][rr]
            oe = est.compare_from_disagreement({"indices": idx, "n_population": N, "n_disagree": D}, po, pb, rc,
                                               unjudged=unj)
            agree = (np.isclose(oe["difference"]["low"], lo, rtol=0, atol=1e-12)
                     and np.isclose(oe["difference"]["high"], hi, rtol=0, atol=1e-12) and oe["verdict"] == verdict)
            print(f"  oe-inferencex on the census: {100 * oe['difference']['low']:+.2f} to "
                  f"{100 * oe['difference']['high']:+.2f} points; "
                  + ("matches" if agree else "DIFFERS from the census interval above; the census interval stands"))
            res["inferencex"] = {"difference": [oe["difference"]["low"], oe["difference"]["high"]],
                                 "verdict": oe["verdict"], "matches": bool(agree)}
    else:
        key = Path(chips) / "key"
        with open(key / f"pairs_{name}.csv", newline="") as f:
            rd = csv.DictReader(f)
            fields, prow = rd.fieldnames, list(rd)
        dis = pop.set_index(srow).sort_index()
        assert len(prow) == len(dis), f"pairs_{name}.csv has {len(prow)} rows, the key {len(dis)}"
        for j, pr in enumerate(prow):
            d = dis.iloc[j]
            assert int(pr["class_a"]) == d.olmoearth and int(pr["class_b"]) == d[other], f"pairs_{name} row {j}"
            assert int(pr["pixel_row"]) == P["row"][d.ref_row] and int(pr["pixel_col"]) == P["col"][d.ref_row], \
                f"pairs_{name} row {j} is another cell"
            pr["reference_class"] = s24.REF[d.label]
        lab_csv = work / f"pairs_{name}_labeled.csv"
        with open(lab_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(prow)
        shutil.copyfile(key / f"pairs_{name}.json", work / f"pairs_{name}_labeled.json")
        oe_bin = Path(sys.executable).with_name("oe-inferencex")
        r = subprocess.run([str(oe_bin), "estimate", str(lab_csv), "--out", str(work / f"pairs_{name}_estimate.json")],
                           capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stdout + r.stderr)
        print(f"Sample of {cap} of the {D} cells where OlmoEarth and {b_name} differ (map a OlmoEarth, map b "
              f"{b_name}):\n" + r.stdout.strip())
        m = json.loads((work / f"pairs_{name}_estimate.json").read_text())
        verdict = m["verdict"]
        res = {"design": "sample", "n_population": N, "n_disagree": D, "a_right": A, "b_right": B, "unjudged": U,
               "difference": [m["difference"]["low"], m["difference"]["high"]], "verdict": verdict,
               "rule": m["verdict_rule"]}
    return pop, res


def strat_auc(u, e, g):
    """The share of (error, right call) pairs in the same group g where the error has the higher u, ties counted
    half, over all groups together; NaN where no group holds both."""
    wins = pairs = 0.0
    for gv in np.unique(g):
        ue, ur = u[(g == gv) & e], np.sort(u[(g == gv) & ~e])
        if len(ue) and len(ur):
            lo, hi = np.searchsorted(ur, ue, "left"), np.searchsorted(ur, ue, "right")
            wins += lo.sum() + 0.5 * (hi - lo).sum()
            pairs += len(ue) * len(ur)
    return wins / pairs if pairs else np.nan


def relation(aucs, lo, hi):
    """Question 2's three outcomes."""
    if lo > 0.5 and all(a > 0.5 for a in aucs):
        return "points to the errors"
    if hi < 0.5 and all(a < 0.5 for a in aucs):
        return "points away from the errors"
    return "no clear relation"


def q2(U, E, call, direction, unit, coast):
    """Question 2's statistic on some cells (rows): U, E (bool) and call are cells x runs; direction 0/1 per cell;
    unit and coast per cell. Returns the per-run AUCs, the mean, its interval and the conditions."""
    nr = U.shape[1]
    g = [2 * direction + call[:, j].astype(int) for j in range(nr)]
    aucs = [strat_auc(U[:, j], E[:, j], g[j]) for j in range(nr)]
    floor = []
    for j in range(nr):
        floor.append(any(int((E[:, j] & (g[j] == v)).sum()) >= FLOOR and int((~E[:, j] & (g[j] == v)).sum()) >= FLOOR
                         for v in range(4)))
    rng = np.random.default_rng(SEED)
    ids, picks = [], []
    for c in s20.COASTS.values():
        uc = np.unique(unit[coast == c])
        ids.append(uc)
        picks.append(rng.integers(0, len(uc), size=(N_BOOT, len(uc))) if len(uc) else np.zeros((N_BOOT, 0), int))
    where = {v: np.flatnonzero(unit == v) for v in np.unique(unit)}
    stat = np.full(N_BOOT, np.nan)
    for b in range(N_BOOT):
        ii = np.concatenate([where[ids[c][j]] for c in range(len(ids)) for j in picks[c][b]] or [np.zeros(0, int)])
        a = [strat_auc(U[ii, j], E[ii, j], g[j][ii]) for j in range(nr)]
        if np.isfinite(a).all():
            stat[b] = np.mean(a)
    fin = np.isfinite(stat)
    lo, hi = (float(v) for v in np.percentile(stat[fin], [2.5, 97.5])) if fin.any() else (np.nan, np.nan)
    n_units = sum(len(v) for v in ids)
    left = int((~fin).sum())
    testable = all(floor) and n_units >= MIN_UNITS and left <= MAX_LEFT_OUT and np.isfinite(aucs).all()
    return {"cells": int(len(U)), "aucs": [float(a) for a in aucs], "mean": float(np.mean(aucs)), "ci": [lo, hi],
            "resamples_left_out": left, "units": int(n_units), "floor_met": [bool(f) for f in floor],
            "testable": bool(testable),
            "errors": [int(E[:, j].sum()) for j in range(nr)], "right": [int((~E[:, j]).sum()) for j in range(nr)],
            "by_group": [{"group": int(v), "errors": int((E[:, j] & (g[j] == v)).sum()),
                          "right": int((~E[:, j] & (g[j] == v)).sum())} for j in range(nr) for v in range(4)]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    for a in ("--chips", "--labels", "--dataset", "--first-key", "--census-key", "--key-2022", "--census-results",
              "--results-2022"):
        ap.add_argument(a, required=True)
    args = ap.parse_args(argv)
    chips = Path(args.chips)
    out, work = chips / "estimate", chips / "estimate.partial"  # renamed to estimate/ only when complete
    assert not out.exists() and not work.exists(), "estimate/ or estimate.partial/ exists; rename it first"
    ver = importlib.metadata.version("olmoearth-inferencex")
    if ver != ns.INFERENCEX:
        raise SystemExit(f"oe-inferencex {ver} is installed; the plan fixes {ns.INFERENCEX}")

    P = population(chips, args.dataset)
    runs, ref, calls, coast, k = P["runs"], P["ref"], P["calls"], P["coast"], P["k"]
    olm, kw, kd = P["olmoearth"], P["kelpwatch"], P["kd"]
    N = len(k)
    pos = {s: i for i, s in enumerate(ref.index)}
    summ = json.loads((chips / "key" / "summary.json").read_text())
    lab, chip_set = ce.read_labels(chips / "blind", Path(args.labels))
    assert chip_set == summ["set"], "the labels are for another chip set"
    kk = pd.read_csv(chips / "key" / "key.csv").merge(lab, on="id", how="left", validate="one_to_one")
    kk["ref_row"] = [pos[s] for s in kk.station]
    r = kk.ref_row.to_numpy()
    assert kk.ref_row.is_unique and np.isin(r, k).all() and kk.label.notna().all()
    for name, v in (("olmoearth", olm), ("kelpwatch", kw), ("kd", kd)):
        assert (kk[name].to_numpy() == v[r]).all(), f"the key's {name} classes differ from the maps"
    for b, n in enumerate(s20.BASE):
        assert (kk[n].to_numpy() == calls[r, b]).all(), f"the key's {n} calls differ from its cells file"

    differ = {"kelpwatch": k[olm[k] != kw[k]], "kd": k[olm[k] != kd[k]]}
    census = {s: len(differ[s]) <= SETS[s][1] for s in SETS}
    assert N == summ["kept"] and float(P["cut"]) == summ["kd_cutoff"], "summary.json disagrees (kept cells, cutoff)"
    for s in SETS:
        ss = summ[f"{s}_set"]
        assert ss["disagree"] == len(differ[s]) and ss["census"] == census[s], f"summary.json disagrees ({s} set)"
    work.mkdir()

    # Question 1: OlmoEarth or Kelpwatch.
    print("== Question 1: OlmoEarth or Kelpwatch")
    pop1, q1 = question(chips, work, kk, P, "kelpwatch", differ["kelpwatch"], census["kelpwatch"])
    print(f"Decision 1: {DECISION[q1['verdict']]}")
    c1 = census["kelpwatch"]
    po1, pk1 = pop1.olmoearth.to_numpy(), pop1.kelpwatch.to_numpy()
    d1 = differ["kelpwatch"]
    by1 = {OK_DIR: tally(pop1.ref[po1 == 1], po1[po1 == 1], pk1[po1 == 1], N, (olm[d1] == 1).sum(), c1),
           KW_DIR: tally(pop1.ref[po1 == 0], po1[po1 == 0], pk1[po1 == 0], N, (olm[d1] == 0).sum(), c1)}
    for c in s20.COASTS.values():
        m = pop1.coast.to_numpy() == c
        by1[f"coast {c}"] = tally(pop1.ref[m], po1[m], pk1[m], (coast[k] == c).sum(), (coast[d1] == c).sum(), c1)
    for nm, d in by1.items():
        show(nm, d, "Kelpwatch")
    _, _, U1, rc1, unj1 = ce.counts(pop1.ref.to_numpy(), po1, pk1)
    clear1 = ~unj1
    base = {n: {"right": int((pop1[n].to_numpy()[clear1] == rc1[clear1]).sum()), "unjudged": U1, "of": len(pop1)}
            for n in s20.BASE}
    print("  Base runs, right on the Kelpwatch set (a ? counted wrong, then right): "
          + ", ".join(f"{n} {v['right']} to {v['right'] + U1}" for n, v in base.items()))
    near = ce.near_line(pop1.kelp_px, pop1.white_px, pop1.label)
    sens = tally(np.where(near, "?", pop1.ref.to_numpy()), po1, pk1, N, len(d1), c1)
    sens.update(near_line=int(near.sum()), olmoearth_kelp_side=int((near & (po1 == 1)).sum()),
                kelpwatch_kelp_side=int((near & (po1 == 0)).sum()))
    show(f"near a class line ({sens['near_line']} of {len(pop1)}) moved to ?", sens, "Kelpwatch")
    print(f"  Chips with grey pixels (no quad): {summ['chips_with_grey_px']} of {summ['chips']}; NAIP quads "
          f"{summ['quads']}, dated {', '.join(summ['quad_dates'])}; scored cells left out by the NAIP rule: "
          f"{summ['left_out_by_naip']}; kept cells with KD coverage below 0.5: {summ['kept_kd_coverage_below_half']}")

    # Question 3: OlmoEarth or KD.
    print("== Question 3: OlmoEarth or KD")
    pop3, q3 = question(chips, work, kk, P, "kd", differ["kd"], census["kd"])
    print(f"Decision 3: {DECISION_KD[q3['verdict']]}")
    c3 = census["kd"]
    po3, pd3 = pop3.olmoearth.to_numpy(), pop3.kd.to_numpy()
    d3 = differ["kd"]
    by3 = {OK_KD: tally(pop3.ref[po3 == 1], po3[po3 == 1], pd3[po3 == 1], N, (olm[d3] == 1).sum(), c3),
           KD_DIR: tally(pop3.ref[po3 == 0], po3[po3 == 0], pd3[po3 == 0], N, (olm[d3] == 0).sum(), c3)}
    for c in s20.COASTS.values():
        m = pop3.coast.to_numpy() == c
        by3[f"coast {c}"] = tally(pop3.ref[m], po3[m], pd3[m], (coast[k] == c).sum(), (coast[d3] == c).sum(), c3)
    for nm, d in by3.items():
        show(nm, d, "KD")
    _, _, _, rc3, unj3 = ce.counts(pop3.ref.to_numpy(), po3, pd3)
    kw3 = pop3.kelpwatch.to_numpy()[~unj3]
    kw_on_kd = {"clear": int((~unj3).sum()), "kelpwatch_matches": int((kw3 == rc3[~unj3]).sum())}
    print(f"  Kelpwatch matches a clear label on {kw_on_kd['kelpwatch_matches']} of {kw_on_kd['clear']} KD-set chips")

    # KD's 2020 F1 against Kelpwatch, on Q1's scored cells (label kelp or no kelp, KD coverage at least 0.5, a call
    # from every base run; with that coverage KD and NDVI always have a value).
    label = ref.label.to_numpy()
    sc = (np.isin(label, [PRESENT, ABSENT]) & (P["kd_cover_all"] >= s20.MIN_COVERAGE)
          & np.logical_and.reduce([runs[n].pred.notna().to_numpy() for n in s20.BASE]))
    kd_f1 = {}
    for role in ("train", *s20.COASTS):
        m = sc & (ref.role == role).to_numpy()
        kd_f1[role] = f1_scores(label[m], P["kd_class_all"][m].astype(int))
        v = kd_f1[role]
        print(f"  KD 2020 against Kelpwatch, {role}: F1 {v['f1']:.3f}, precision {v['precision']:.3f}, recall "
              f"{v['recall']:.3f} ({v['n']} cells)")

    # Question 2: confidence, on the Kelpwatch set's clear chips.
    print("== Question 2: confidence on the Kelpwatch set")
    cl = pop1[clear1]
    rr = cl.ref_row.to_numpy()
    y = rc1[clear1]
    Pm = np.column_stack([runs[n].prob.to_numpy(float)[rr] for n in s20.BASE])
    call = np.column_stack([runs[n].pred.to_numpy(float)[rr] for n in s20.BASE])
    assert np.isfinite(Pm).all() and ((Pm >= 0) & (Pm <= 1)).all(), "a P(kelp) is missing or out of range"
    assert (call == cl[s20.BASE].to_numpy()).all(), "a run's call differs from the key's"
    Um = 1 - np.abs(2 * Pm - 1)
    E = call != y[:, None]
    direction = cl.olmoearth.to_numpy().astype(int)  # 1: only OlmoEarth calls kelp; 0: only Kelpwatch does
    unit_all = s20.units(ref)
    unit, ccoast = unit_all[rr], cl.coast.to_numpy()
    for v in np.unique(unit):
        assert len(set(ccoast[unit == v])) == 1, f"along-shore run {v} spans two coasts"
    main2 = q2(Um, E, call, direction, unit, ccoast)
    if not census["kelpwatch"]:
        main2["outcome"] = "reported with no decision: the Kelpwatch set is a sample"
    elif not main2["testable"]:
        main2["outcome"] = "no answer: a condition of the test is not met"
    else:
        main2["outcome"] = relation(main2["aucs"], *main2["ci"])
    print(f"  {main2['cells']} clear cells in {main2['units']} along-shore runs; AUCs "
          + ", ".join(f"{a:.3f}" for a in main2["aucs"]) + f"; mean {main2['mean']:.3f} (95% {main2['ci'][0]:.3f} to "
          f"{main2['ci'][1]:.3f}), {main2['resamples_left_out']} resamples left out; floor met "
          f"{sum(main2['floor_met'])} of 5")
    print(f"Decision 2: {main2['outcome']}")
    within = {}
    for dv, nm in ((1, OK_DIR), (0, KW_DIR)):
        m = direction == dv
        within[nm] = q2(Um[m], E[m], call[m], direction[m], unit[m], ccoast[m]) if m.any() else None
        if within[nm]:
            w = within[nm]
            print(f"  within {nm} ({w['cells']} cells, no decision): mean AUC {w['mean']:.3f} (95% {w['ci'][0]:.3f} "
                  f"to {w['ci'][1]:.3f}), {w['resamples_left_out']} resamples left out")
    # As the 2024 and 2022 looks measured it: plain AUC over all clear cells, resampling cells.
    looks = {}
    for j, n in enumerate(s20.BASE):
        e = E[:, j].astype(int)
        ne = int(e.sum())
        looks[n] = {"cells": int(len(e)), "errors": ne, "right": int(len(e) - ne), "auc": None}
        if ne >= cf.FLOOR and len(e) - ne >= cf.FLOOR:
            a, l_, h_, left = cf.boot(lambda i, j=j, e=e: cf.auc(Um[i, j], e[i]), len(e))
            looks[n].update(auc=a, ci_low=l_, ci_high=h_, resamples_left_out=left)
    if all(v["auc"] is not None for v in looks.values()):
        a, l_, h_, left = cf.boot(lambda i: float(np.mean([cf.auc(Um[i, j], E[i, j].astype(int)) for j in range(5)])),
                                  len(E))
        looks["mean of the five"] = {"auc": a, "ci_low": l_, "ci_high": h_, "resamples_left_out": left}
    print("  As the earlier looks (all clear cells pooled, cells resampled): "
          + ", ".join(f"{n} {v['auc']:.3f}" if v["auc"] is not None else f"{n} below the floor"
                      for n, v in looks.items()))

    # The four classes and the marking reports by part, and the decoys.
    kk["part"] = np.select([kk.stratum == "kelpwatch_set", kk.stratum == "kd_set_only"],
                           [np.where(kk.olmoearth == 1, OK_DIR, KW_DIR),
                            np.where(kk.olmoearth == 1, "KD set only, " + OK_KD, "KD set only, " + KD_DIR)],
                           kk.stratum.to_numpy())
    classes = {p: {q: int((g.label == q).sum()) for q in CLASSES} for p, g in kk.groupby("part", sort=True)}
    print("Classes: " + "; ".join(f"{p} " + ", ".join(f"{q} {v}" for q, v in c.items()) for p, c in classes.items()))
    marks = ce.marking(kk)
    dec = kk[kk.stratum.str.startswith("decoy")]
    assert ((dec.olmoearth == dec.kelpwatch) & (dec.kelpwatch == dec.kd)).all() and \
        ((dec.kelpwatch == 1) == (dec.stratum == "decoy_kelp")).all(), "a decoy is not one"
    dc = dec[dec.label.isin(["kelp", "none"])]
    match = int(((dc.label == "kelp") == (dc.kelpwatch == 1)).sum())
    share = match / len(dc) if len(dc) else None
    decoys = {"chips": int(len(dec)), "clear": int(len(dc)), "match": match, "share": share,
              "flag_below": s24.DECOY_MIN, "flagged": bool(share is None or share < s24.DECOY_MIN)}
    print(f"Decoys: a clear label matches all three maps on {match} of {len(dc)} "
          f"({f'{100 * share:.0f}%' if share is not None else 'no clear decoy'})"
          + (f"; below {s24.DECOY_MIN:.0%}" if decoys["flagged"] else ""))

    # The three years of question 1 pooled (census branch only).
    c24 = json.loads(Path(args.census_results).read_text())["main"]
    c22 = json.loads(Path(args.results_2022).read_text())["main"]
    assert c22["design"] == "census", "the 2022 answer is not a census"
    pooled = None
    if c1:
        pooled = {"a_right": q1["a_right"] + c22["a_right"] + c24["a_right"],
                  "b_right": q1["b_right"] + c22["b_right"] + c24["b_right"],
                  "unjudged": q1["unjudged"] + c22["unjudged"] + c24["unjudged"],
                  "cell_quarters": N + c22["n_population"] + c24["n_population"]}
        pooled["difference"] = list(ce.bounds(pooled["a_right"], pooled["b_right"], pooled["unjudged"],
                                              pooled["cell_quarters"]))
        print(f"Question 1 pooled over 2020, 2022 and 2024: OlmoEarth right {pooled['a_right']}, Kelpwatch "
              f"{pooled['b_right']}, ? {pooled['unjudged']} over {pooled['cell_quarters']} cell-quarters; difference "
              f"{100 * pooled['difference'][0]:+.2f} to {100 * pooled['difference'][1]:+.2f} points")

    # Places seen before: 2020 chips on cells shown in 2024 (either key) or 2022, and questions 1 and 3 without them.
    s24_seen = set(pd.read_csv(args.first_key).station) | set(pd.read_csv(args.census_key).station)
    assert len(s24_seen) == 318, f"{len(s24_seen)} cells shown in 2024, not 318"
    k22 = pd.read_csv(args.key_2022)
    assert len(k22) == 216 and k22.station.is_unique, "the 2022 key is not its 216 chips"
    seen = s24_seen | set(k22.station)
    n_seen = int(kk.station.isin(seen).sum())
    kept_unseen = int((~ref.index[k].isin(list(seen))).sum())
    without = {}
    for nm, pop, other, dd, cc in (("question 1", pop1, "kelpwatch", d1, c1), ("question 3", pop3, "kd", d3, c3)):
        m = ~pop.station.isin(seen).to_numpy()
        without[nm] = tally(pop.ref[m], pop.olmoearth[m], pop[other][m], kept_unseen,
                            (~ref.index[dd].isin(list(seen))).sum(), cc)
    print(f"Places seen before: {n_seen} of {len(kk)} chips are on cells shown in 2024 or 2022 ({len(seen)} cells); "
          f"without them: question 1 OlmoEarth right {without['question 1']['a_right']}, Kelpwatch "
          f"{without['question 1']['b_right']}, ? {without['question 1']['unjudged']}; question 3 OlmoEarth right "
          f"{without['question 3']['a_right']}, KD {without['question 3']['b_right']}, ? "
          f"{without['question 3']['unjudged']}")

    summary = {"plan_sha256": sha256(PLAN), "labels": Path(args.labels).name, "labels_sha256": sha256(args.labels),
               "key_sha256": sha256(chips / "key" / "key.csv"), "chip_set": chip_set, "olmoearth_inferencex": ver,
               "labeled_from": lab.labeled_at.min(), "labeled_to": lab.labeled_at.max(), "chip_job": summ,
               "question_1": {**q1, "decision": DECISION[q1["verdict"]], "by_part": by1, "base_runs": base,
                              "near_line": sens},
               "question_2": {**main2, "resampling": "one numpy default_rng(0): the middle coast's along-shore runs "
                              "for all 1,000 resamples, then the far coast's, each with replacement; the same draws "
                              "for all five runs", "within_direction": within, "as_earlier_looks": looks},
               "question_3": {**q3, "decision": DECISION_KD[q3["verdict"]], "by_part": by3,
                              "kelpwatch_on_kd_set": kw_on_kd},
               "kd_2020_against_kelpwatch": kd_f1, "kd_cutoff": float(P["cut"]),
               "classes": classes, "marking": marks, "decoys": decoys, "pooled_three_years": pooled,
               "places_seen": {"chips": n_seen, "cells_shown_before": len(seen), "without": without}}
    (work / "results.json").write_text(json.dumps(summary, indent=1, default=lambda o: o.item() if hasattr(o, "item")
                                                 else str(o)) + "\n")
    work.rename(out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
