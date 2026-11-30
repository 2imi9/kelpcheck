"""Hand labels on NAIP 2022 (protocols/hand_labels/prereg_hand_labels_2022.md), step 3: join the labels to the key and compute the answer.

Input:  <chips>/key/key.csv, summary.json, olmoearth_2022Q2.tif, kelpwatch_2022Q2.tif (and pairs.csv if sampled)
        <chips>/blind/                                  the chips as labeled
        hand_labels/naip2022/labels_<set>.csv           the labels, committed to git before this runs
        data/processed/predictions/ts_base_<i>_2022Q2_cells.csv   to check the key's maps against; P for the AUC
        <first>/key/ (job 1682812)                      the 2024 maps, for the 2024 kept cells
        <first key csv>, <census key csv>               the cells shown in 2024 (the home copies of both keys)
        <census results.json>                           the 2024 census answer, shown beside 2022 and pooled with it
Output: <chips>/estimate/results.json

    python -m kelp naip2022-estimate --chips <dir> --labels <csv> --first <dir> --first-key <csv> \
        --census-key <csv> --census-results <json>

Labels are read as before: Kelp 1, No kelp 0, Little kelp and Can't tell ?. With at most 400 disagreements (a census)
OlmoEarth is right on A, Kelpwatch on B, ? on U, and over the N kept cells the accuracy difference, OlmoEarth minus
Kelpwatch, lies in [(A - B - U) / N, (A - B + U) / N]: that interval decides, and oe-inferencex's comparison is a
cross-check. With more (a sample of 400), oe-inferencex estimate decides by its own rule.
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
from kelp.metrics import PRESENT

from kelp.baseline import index as s20
from kelp.handlabels import census_estimate as ce
from kelp.handlabels import census_sample as cs
from kelp.handlabels import confidence as cf
from kelp.handlabels import estimate as s24
from kelp.handlabels import naip2022_sample as ns

from oe_inferencex import estimate as est

YEAR = ns.YEAR
DECISION = s24.DECISION
CLASSES = ce.CLASSES
OK_DIR, KW_DIR = "OlmoEarth kelp, Kelpwatch none", "Kelpwatch kelp, OlmoEarth none"


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def population(chips):
    """The 2022 kept cells as the chip job's two maps hold them, checked cell by cell against the base runs and the
    Kelpwatch labels. Returns (runs, ref, kept ref rows ascending, OlmoEarth call, Kelpwatch call, coast, grid row,
    grid col, the maps' shape)."""
    key = Path(chips) / "key"
    with rasterio.open(key / f"olmoearth_{YEAR}Q2.tif") as s:
        A, T = s.read(1), s.transform
    with rasterio.open(key / f"kelpwatch_{YEAR}Q2.tif") as s:
        B = s.read(1)
        assert s.transform == T and B.shape == A.shape and ((A == 255) == (B == 255)).all(), "the maps differ in shape"
    runs, ref, ok, calls, coast = ns.scored()
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    fin = np.isfinite(x) & np.isfinite(y)
    col = np.where(fin, np.rint((np.nan_to_num(x) - T.c) / ns.CELL - 0.5), -1).astype(int)
    row = np.where(fin, np.rint((T.f - np.nan_to_num(y)) / ns.CELL - 0.5), -1).astype(int)
    on = fin & (row >= 0) & (row < A.shape[0]) & (col >= 0) & (col < A.shape[1])
    kept = np.zeros(len(ref), bool)
    kept[on] = A[row[on], col[on]] != 255
    k = np.flatnonzero(kept)
    assert len(k) == (A != 255).sum(), f"{len(k)} kept cells, {(A != 255).sum()} on the maps"
    assert ok[k].all(), "a kept cell is not scored"
    assert np.allclose(x[k], T.c + (col[k] + 0.5) * ns.CELL, rtol=0, atol=1.0) and \
        np.allclose(y[k], T.f - (row[k] + 0.5) * ns.CELL, rtol=0, atol=1.0), "a kept cell is off its grid square"
    olm, kw = np.full(len(ref), -1), np.full(len(ref), -1)
    olm[k], kw[k] = A[row[k], col[k]], B[row[k], col[k]]
    assert (olm[k] == (np.nansum(calls[k], axis=1) >= 3)).all(), "the OlmoEarth map differs from the base runs"
    assert (kw[k] == (ref.label.to_numpy()[k] == PRESENT)).all(), "the Kelpwatch map differs from the labels"
    return runs, ref, k, olm, kw, coast, row, col, A.shape


def main(argv=None):
    ap = argparse.ArgumentParser()
    for a in ("--chips", "--labels", "--first", "--first-key", "--census-key", "--census-results"):
        ap.add_argument(a, required=True)
    args = ap.parse_args(argv)
    chips = Path(args.chips)
    out, work = chips / "estimate", chips / "estimate.partial"  # renamed to estimate/ only when complete
    assert not out.exists() and not work.exists(), "estimate/ or estimate.partial/ exists; rename it first"
    ver = importlib.metadata.version("olmoearth-inferencex")
    if ver != ns.INFERENCEX:
        raise SystemExit(f"oe-inferencex {ver} is installed; the plan fixes {ns.INFERENCEX}")

    runs, ref, k, olm, kw, coast, row, col, shape = population(chips)
    pos = {s: i for i, s in enumerate(ref.index)}
    summ = json.loads((chips / "key" / "summary.json").read_text())
    lab, chip_set = ce.read_labels(chips / "blind", Path(args.labels))
    assert chip_set == summ["set"], "the labels are for another chip set"
    kk = pd.read_csv(chips / "key" / "key.csv").merge(lab, on="id", how="left", validate="one_to_one")
    kk["ref_row"] = [pos[s] for s in kk.station]
    r = kk.ref_row.to_numpy()
    assert (kk.olmoearth.to_numpy() == olm[r]).all() and (kk.kelpwatch.to_numpy() == kw[r]).all(), \
        "the key's classes differ from the maps"
    assert kk.label.notna().all() and np.isin(r, k).all()

    N = len(k)
    differ = k[olm[k] != kw[k]]
    D = len(differ)
    census = D <= ns.CAP
    assert census == summ["census"] and D == summ["disagree"] and N == summ["kept"], "summary.json disagrees"
    pop = kk[kk.stratum == "disagree"].copy()
    pop["ref"] = pop.label.map(s24.REF)
    if census:
        assert sorted(pop.ref_row) == sorted(differ.tolist()), "the labeled disagreements are not all of them once"
    else:
        assert len(pop) == ns.CAP and pop.ref_row.is_unique and np.isin(pop.ref_row, differ).all()
    po, pk = pop.olmoearth.to_numpy(), pop.kelpwatch.to_numpy()
    A, B, U, rc, unj = ce.counts(pop.ref.to_numpy(), po, pk)
    idx = row[pop.ref_row.to_numpy()] * shape[1] + col[pop.ref_row.to_numpy()]
    out_files = {}

    if census:
        lo, hi = ce.bounds(A, B, U, N)
        verdict = ce.decide(lo, hi)
        print(f"Census of the {D} disagreements among {N} kept cells (2022 Q2; map a OlmoEarth, map b Kelpwatch): "
              f"OlmoEarth right on {A}, Kelpwatch on {B}, ? on {U}; difference {100 * lo:+.2f} to {100 * hi:+.2f} "
              f"points")
        oe = est.compare_from_disagreement({"indices": idx, "n_population": N, "n_disagree": D}, po, pk, rc,
                                           unjudged=unj)
        agree = (np.isclose(oe["difference"]["low"], lo, rtol=0, atol=1e-12)
                 and np.isclose(oe["difference"]["high"], hi, rtol=0, atol=1e-12) and oe["verdict"] == verdict)
        print(f"oe-inferencex on the census: {100 * oe['difference']['low']:+.2f} to "
              f"{100 * oe['difference']['high']:+.2f} points, {DECISION[oe['verdict']]}; "
              + ("matches" if agree else "DIFFERS from the census interval above; the census interval stands"))
        main_res = {"design": "census", "n_population": N, "n_disagree": D, "a_right": A, "b_right": B,
                    "unjudged": U, "difference": [lo, hi], "verdict": verdict,
                    "inferencex": {"difference": [oe["difference"]["low"], oe["difference"]["high"]],
                                   "verdict": oe["verdict"], "matches": bool(agree)}}
    else:
        key = chips / "key"
        with open(key / "pairs.csv", newline="") as f:
            rd = csv.DictReader(f)
            fields, prow = rd.fieldnames, list(rd)
        dis = pop.set_index("pairs_row").sort_index()
        assert list(dis.index) == list(range(len(prow))), "the key's disagreements do not match pairs.csv"
        for j, pr in enumerate(prow):
            d = dis.iloc[j]
            assert int(pr["class_a"]) == d.olmoearth and int(pr["class_b"]) == d.kelpwatch, f"pairs row {j}"
            pr["reference_class"] = s24.REF[d.label]
        work.mkdir()
        with open(work / "pairs_labeled.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(prow)
        shutil.copyfile(key / "pairs.json", work / "pairs_labeled.json")
        oe_bin = Path(sys.executable).with_name("oe-inferencex")
        res = subprocess.run([str(oe_bin), "estimate", str(work / "pairs_labeled.csv"), "--out",
                              str(work / "pairs_labeled_estimate.json")], capture_output=True, text=True)
        if res.returncode:
            raise SystemExit(res.stdout + res.stderr)
        print("Main measure (sample of 400; map a OlmoEarth, map b Kelpwatch):\n" + res.stdout.strip())
        m = json.loads((work / "pairs_labeled_estimate.json").read_text())
        verdict = m["verdict"]
        main_res = {"design": "sample", "n_population": N, "n_disagree": D, "a_right": A, "b_right": B,
                    "unjudged": U, "difference": [m["difference"]["low"], m["difference"]["high"]],
                    "verdict": verdict, "rule": m["verdict_rule"]}
    print(f"Decision: {DECISION[verdict]}")

    def part(mask, n_pop, n_dis):
        a, b, u, rcm, unm = ce.counts(pop.ref.to_numpy()[mask], po[mask], pk[mask])
        d = {"n_cells": int(n_pop), "n_disagree": int(n_dis), "labelled": int(mask.sum()), "a_right": a,
             "b_right": b, "unjudged": u}
        if census:
            d["difference"] = list(ce.bounds(a, b, u, n_pop)) if n_pop else None
        elif mask.any():
            rr = est.compare_from_disagreement({"indices": idx[mask], "n_population": int(n_pop),
                                                "n_disagree": int(n_dis)}, po[mask], pk[mask], rcm, unjudged=unm)
            d["difference"] = [rr["difference"]["low"], rr["difference"]["high"]]
        return d

    # By direction and coast, with no decision.
    by_part = {OK_DIR: part(po == 1, N, int((olm[differ] == 1).sum())),
               KW_DIR: part(po == 0, N, int((olm[differ] == 0).sum()))}
    for c in s20.COASTS.values():
        by_part[f"coast {c}"] = part(pop.coast.to_numpy() == c, int((coast[k] == c).sum()),
                                     int((coast[differ] == c).sum()))
    for name, d in by_part.items():
        dd = d.get("difference")
        print(f"{name}: {d['labelled']} labeled of {d['n_disagree']}; OlmoEarth right {d['a_right']}, Kelpwatch "
              f"{d['b_right']}, ? {d['unjudged']}" + (f"; difference {100 * dd[0]:+.2f} to {100 * dd[1]:+.2f} points"
                                                      f" over its {d['n_cells']} cells" if dd else ""))

    # Each base run's right count on the labeled disagreements (a ? counted wrong, then right).
    clear = ~unj
    base = {n: {"right": int((pop[n].to_numpy()[clear] == rc[clear]).sum()), "unjudged": U, "of": len(pop)}
            for n in s20.BASE}
    print("Base runs, right on the labeled disagreements (a ? counted wrong, then right): "
          + ", ".join(f"{n} {v['right']} to {v['right'] + U}" for n, v in base.items()))

    # The four classes and the marking reports by stratum.
    kk["part"] = np.where(kk.stratum != "disagree", kk.stratum, np.where(kk.olmoearth == 1, OK_DIR, KW_DIR))
    classes = {p: {q: int((g.label == q).sum()) for q in CLASSES} for p, g in kk.groupby("part", sort=True)}
    print("Classes: " + "; ".join(f"{p} " + ", ".join(f"{q} {v}" for q, v in c.items()) for p, c in classes.items()))
    marks = ce.marking(kk)

    # Decoys.
    dec = kk[kk.stratum.str.startswith("decoy")]
    assert (dec.olmoearth == dec.kelpwatch).all() and ((dec.kelpwatch == 1) == (dec.stratum == "decoy_kelp")).all()
    dc = dec[dec.label.isin(["kelp", "none"])]
    match = int(((dc.label == "kelp") == (dc.kelpwatch == 1)).sum())
    share = match / len(dc) if len(dc) else None
    decoys = {"chips": int(len(dec)), "clear": int(len(dc)), "match": match, "share": share,
              "flag_below": s24.DECOY_MIN, "flagged": bool(share is None or share < s24.DECOY_MIN)}
    shown = f"{100 * share:.0f}%" if share is not None else "no clear decoy"
    print(f"Decoys: a clear label matches both maps on {match} of {len(dc)} ({shown})"
          + (f"; below {s24.DECOY_MIN:.0%}" if decoys["flagged"] else ""))

    # Near the class lines, and the answer with those cells moved to ?.
    near = ce.near_line(pop.kelp_px, pop.white_px, pop.label)
    a2, b2, u2, _, _ = ce.counts(np.where(near, "?", pop.ref.to_numpy()), po, pk)
    sens = {"near_line": int(near.sum()), "olmoearth_kelp_side": int((near & (po == 1)).sum()),
            "kelpwatch_kelp_side": int((near & (po == 0)).sum()), "a_right": a2, "b_right": b2, "unjudged": u2}
    if census:
        sens["difference"] = list(ce.bounds(a2, b2, u2, N))
    print(f"Near a class line: {sens['near_line']} of {len(pop)}; moved to ?: OlmoEarth right {a2}, Kelpwatch {b2}, "
          f"? {u2}" + (f"; difference {100 * sens['difference'][0]:+.2f} to {100 * sens['difference'][1]:+.2f} points"
                       if census else ""))
    print(f"Chips with grey pixels (no quad): {summ['chips_with_grey_px']} of {summ['chips']}; NAIP quads "
          f"{summ['quads']}, dated {', '.join(summ['quad_dates'])}; scored cells left out by the NAIP rule: "
          f"{summ['left_out_by_naip']}")

    # 2022 beside the 2024 census, on all 2022 kept cells and on those also kept in 2024, and the two years pooled.
    c24 = json.loads(Path(args.census_results).read_text())["main"]
    _, ref24, k24, *_ = cs.population(Path(args.first))
    st24 = set(ref24.index[k24])
    in24 = np.array([s in st24 for s in ref.index[k]])
    m24 = np.array([s in st24 for s in pop.station])
    both = part(m24, int(in24.sum()), int(np.isin(differ, k[in24]).sum()))
    beside = {"2024 census": {q: c24[q] for q in ("n_population", "n_disagree", "a_right", "b_right", "unjudged",
                                                   "difference", "verdict")},
              "2022": main_res, "2022 on cells also kept in 2024": both}
    print(f"2024 census: OlmoEarth right {c24['a_right']}, Kelpwatch {c24['b_right']}, ? {c24['unjudged']} of "
          f"{c24['n_disagree']}; 2022 on the {int(in24.sum())} cells also kept in 2024: OlmoEarth right "
          f"{both['a_right']}, Kelpwatch {both['b_right']}, ? {both['unjudged']}")
    pooled = {"a_right": A + c24["a_right"], "b_right": B + c24["b_right"], "unjudged": U + c24["unjudged"],
              "cell_quarters": N + c24["n_population"]}
    if census:
        pooled["difference"] = list(ce.bounds(pooled["a_right"], pooled["b_right"], pooled["unjudged"],
                                              pooled["cell_quarters"]))
    print(f"Pooled 2022 and 2024: OlmoEarth right {pooled['a_right']}, Kelpwatch {pooled['b_right']}, ? "
          f"{pooled['unjudged']} over {pooled['cell_quarters']} cell-quarters"
          + (f"; difference {100 * pooled['difference'][0]:+.2f} to {100 * pooled['difference'][1]:+.2f} points"
             if census else ""))

    # Places seen before: 2022 chips on cells shown in 2024 (either key), and the main counts without them.
    seen = set(pd.read_csv(args.first_key).station) | set(pd.read_csv(args.census_key).station)
    assert len(seen) == 318, f"{len(seen)} cells shown in 2024, not 318"
    n_seen = int(kk.station.isin(seen).sum())
    ms = ~pop.station.isin(seen).to_numpy()
    kept_unseen = int((~np.isin(ref.index[k], list(seen))).sum())
    unseen = part(ms, kept_unseen, int((~np.isin(ref.index[differ], list(seen))).sum()))
    print(f"Places seen before: {n_seen} of {len(kk)} chips are on cells shown in 2024 ({len(seen)} cells); without "
          f"them: OlmoEarth right {unseen['a_right']}, Kelpwatch {unseen['b_right']}, ? {unseen['unjudged']}")

    # Each base run's confidence on the clear labeled disagreements, where it has 10 errors and 10 right calls.
    cl = pop[clear]
    rcl = rc[clear]
    conf = {}
    for n in s20.BASE:
        rr = cl.ref_row.to_numpy()
        p = runs[n].prob.to_numpy(float)[rr]
        call = runs[n].pred.to_numpy(float)[rr]
        assert np.isfinite(p).all() and (call == cl[n].to_numpy()).all()
        e = (call != rcl).astype(int)
        u = 1 - np.abs(2 * p - 1)
        ne = int(e.sum())
        row_ = {"cells": int(len(e)), "errors": ne, "right": int(len(e) - ne), "auc": None}
        if ne >= cf.FLOOR and len(e) - ne >= cf.FLOOR:
            a, l_, h_, left = cf.boot(lambda i: cf.auc(u[i], e[i]), len(e))
            row_.update(auc=a, ci_low=l_, ci_high=h_, resamples_left_out=left)
        conf[n] = row_
        print(f"{n}: {ne} errors of {len(e)} clear; " + (f"AUC {row_['auc']:.3f} ({row_['ci_low']:.3f} to "
                                                          f"{row_['ci_high']:.3f})" if row_["auc"] is not None
                                                          else "below the floor of 10, no AUC"))

    work.mkdir(exist_ok=not census)  # the sample branch made it already
    summary = {"plan_sha256": sha256(ROOT / "protocols" / "hand_labels" / "prereg_hand_labels_2022.md"),
               "labels": Path(args.labels).name, "labels_sha256": sha256(args.labels),
               "key_sha256": sha256(chips / "key" / "key.csv"), "chip_set": chip_set, "olmoearth_inferencex": ver,
               "labeled_from": lab.labeled_at.min(), "labeled_to": lab.labeled_at.max(), "chip_job": summ,
               "main": main_res, "decision": DECISION[verdict], "by_part": by_part, "base_runs": base,
               "classes": classes, "marking": marks, "decoys": decoys, "near_line": sens, "beside_2024": beside,
               "pooled": pooled, "places_seen": {"chips": n_seen, "cells_shown_2024": len(seen), "without": unseen},
               "confidence": conf}
    (work / "results.json").write_text(json.dumps(summary, indent=1, default=lambda o: o.item() if hasattr(o, "item")
                                                 else str(o)) + "\n")
    work.rename(out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
