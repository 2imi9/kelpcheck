"""Hand-label census (protocols/hand_labels/prereg_hand_labels_2024_amendment4_census.md), step 3: join both label files to both keys and
compute the census answer.

Input:  <first>/key/key.csv, <first>/blind/          job 1682812: the first 100 disagreements and 50 decoys, as labeled
        <census>/key/key.csv, <census>/blind/        the census chip job: 118 disagreements, 50 decoys, 20 repeats
        hand_labels/labels_830c1342a72bfe59.csv       the first labels
        hand_labels/census/labels_<set>.csv           the census labels
        data/processed/predictions/ts_base_<i>_2024Q2_cells.csv   to check both keys' maps against
Output: <census>/estimate/results.json               everything amendment 4 reports, in one file

    python -m kelp census-estimate --first <dir> --census <dir> --first-labels <csv> --labels <csv>

Labels are read as before: Kelp 1, No kelp 0, Little kelp and Can't tell ?. On all 218 disagreements OlmoEarth is
right on A, Kelpwatch on B, ? on U; over the 9,926 kept cells the accuracy difference, OlmoEarth minus Kelpwatch, lies
in [(A - B - U) / 9926, (A - B + U) / 9926]. That census interval is the result and carries the only decision;
oe-inferencex's comparison is run on the same counts as a cross-check. A repeat's first label stands.
"""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

import numpy as np
import pandas as pd

from kelp.config import ROOT

from kelp.baseline import index as s20
from kelp.handlabels import census_sample as cs
from kelp.handlabels import estimate as s24

from oe_inferencex import estimate as est

DECISION = s24.DECISION
CLASSES = ("kelp", "little", "none", "cant")
READ = {"1": "kelp", "0": "none", "?": "?"}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read_labels(blind, labels):
    """A saved label file, checked as step 3 of the first check checks it, for the chips in blind/."""
    js = (blind / "index.js").read_text()
    ids = json.loads(js.split("window.CHIPS = ", 1)[1].split(";\n", 1)[0])
    chip_set = json.loads(js.split("window.SET = ", 1)[1].split(";\n", 1)[0])
    digest = hashlib.sha256(b"".join((blind / f"{i}.png").read_bytes() for i in ids)).hexdigest()[:16]
    assert digest == chip_set, f"{blind}: the chips changed after index.js was written"
    assert labels.name == f"labels_{chip_set}.csv", f"{labels.name} was not saved for chip set {chip_set}"
    lab = pd.read_csv(labels, dtype=str, keep_default_na=False)
    assert list(lab.columns) == s24.COLS, f"columns {list(lab.columns)}"
    assert lab.id.is_unique and sorted(lab.id) == sorted(ids), "the labels do not cover the chips once each"
    assert lab.label.isin(list(s24.REF)).all(), f"unknown labels {sorted(set(lab.label) - set(s24.REF))}"
    for c in ("mask", "white_mask"):
        assert (lab[c].str.len() == s24.CELL_PX).all() and lab[c].str.fullmatch("[01]+").all(), f"a {c} is not 0/1"
    assert not any(x == "1" and y == "1" for a, b in zip(lab["mask"], lab["white_mask"]) for x, y in zip(a, b)), \
        "a canopy pixel is also white"
    for c in ("kelp_px", "white_px", "tolerance", "color_px", "changed_px"):
        lab[c] = lab[c].astype(int)
    assert (lab.kelp_px == lab["mask"].str.count("1")).all() and (lab.white_px == lab["white_mask"].str.count("1")).all()
    auto = [s24.class_of(c, w) for c, w in zip(lab.kelp_px, lab.white_px)]
    assert all(lb == "cant" if a == "cant" else lb in (a, "cant") for a, lb in zip(auto, lab.label)), \
        "a class differs from its pixels"
    lab["n_picks"] = [len(s24.picks_of(s)) for s in lab.picks]
    assert lab.tolerance.between(*s24.TOL).all(), "a tolerance is out of range"
    assert lab.color_px.between(0, s24.CELL_PX).all() and (lab.color_px <= s24.CELL_PX - lab.white_px).all()
    assert ((lab.n_picks > 0) | (lab.color_px == 0)).all(), "a chip with no picked color has a color marking"
    assert lab.changed_px.between(0, s24.CELL_PX).all() and \
        ((lab.kelp_px - lab.color_px).abs() <= lab.changed_px).all(), "fewer pixels changed by hand than the counts differ by"
    return lab, chip_set


def counts(ref_class, olm, kw):
    """A (OlmoEarth right), B (Kelpwatch right), U (?) on a set of disagreements."""
    unj = ref_class == "?"
    rc = np.array([-1 if v == "?" else int(v) for v in ref_class], int)
    return int(((rc == olm) & ~unj).sum()), int(((rc == kw) & ~unj).sum()), int(unj.sum()), rc, unj


def bounds(a, b, u, n_pop):
    return (a - b - u) / n_pop, (a - b + u) / n_pop


def decide(lo, hi):
    return "a" if lo > 0 else "b" if hi < 0 else None


def near_line(kelp_px, white_px, label):
    """Chips whose canopy share of the visible pixels lies within 3 points of the 20% line (Kelp) or 0.5 points of the
    1% line (No kelp), where a small change of picked colors or tolerance moves the class. Never a Can't tell chip."""
    sh = np.asarray(kelp_px, float) / (s24.CELL_PX - np.asarray(white_px, float))
    return (np.asarray(label) != "cant") & ((np.abs(sh - 0.20) < 0.03) | (np.abs(sh - 0.01) < 0.005))


def marking(k):
    """As step 3 of the first check reports it, by part: white share, chips with a picked color, and on the chips that
    are not Can't tell, the canopy share of the visible pixels, pixels changed by hand, and how often the color
    marking alone gives another class."""
    out = {}
    for p, g in k.groupby("part", sort=True):
        gp = g[g.label != "cant"]
        sh = gp.kelp_px / (s24.CELL_PX - gp.white_px)
        out[p] = {"chips": int(len(g)), "not_cant": int(len(gp)), "with_picks": int((g.n_picks > 0).sum()),
                  "white_share_mean": float((g.white_px / s24.CELL_PX).mean()),
                  "canopy_share_median": float(sh.median()) if len(gp) else None,
                  "canopy_share_quartiles": [float(v) for v in sh.quantile([0.25, 0.5, 0.75])] if len(gp) else None,
                  "changed_px_median": float(gp.changed_px.median()) if len(gp) else None,
                  "color_marking_alone_gives_another_class": int(sum(s24.class_of(int(c), int(w)) != lb for c, w, lb
                                                                     in zip(gp.color_px, gp.white_px, gp.label)))}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", required=True)
    ap.add_argument("--census", required=True)
    ap.add_argument("--first-labels", required=True)
    ap.add_argument("--labels", required=True)
    args = ap.parse_args(argv)
    first, census = Path(args.first), Path(args.census)
    out = census / "estimate"

    runs, ref, k, olm, kw, coast, row, col, T, shape = cs.population(first)
    pos = {s: i for i, s in enumerate(ref.index)}
    lab1, set1 = read_labels(first / "blind", Path(args.first_labels))
    lab2, set2 = read_labels(census / "blind", Path(args.labels))
    k1 = pd.read_csv(first / "key" / "key.csv").merge(lab1, on="id", how="left", validate="one_to_one")
    k2 = pd.read_csv(census / "key" / "key.csv").merge(lab2, on="id", how="left", validate="one_to_one")
    for kk in (k1, k2):
        kk["ref_row"] = [pos[s] for s in kk.station]
        r = kk.ref_row.to_numpy()
        assert (kk.olmoearth.to_numpy() == olm[r]).all() and (kk.kelpwatch.to_numpy() == kw[r]).all(), \
            "a key's classes differ from the maps"
        assert kk.label.notna().all()

    # The census population: the first 100 and the new 118 disagreements, each cell once, together all 218.
    d1 = k1[k1.stratum == "disagree"].assign(part="first")
    d2 = k2[k2.stratum == "disagree"].assign(part="new")
    pop = pd.concat([d1, d2], ignore_index=True)
    differ = k[olm[k] != kw[k]]
    assert len(d1) == cs.N_FIRST and len(d2) == cs.N_NEW and pop.ref_row.is_unique
    assert sorted(pop.ref_row) == sorted(differ.tolist()), "the labeled disagreements are not all 218 once each"
    N, D = len(k), len(differ)
    pop["ref"] = pop.label.map(s24.REF)
    po, pk = pop.olmoearth.to_numpy(), pop.kelpwatch.to_numpy()
    A, B, U, rc, unj = counts(pop.ref.to_numpy(), po, pk)
    lo, hi = bounds(A, B, U, N)
    verdict = decide(lo, hi)
    print(f"Census of the {D} disagreements among {N} kept cells (map a OlmoEarth, map b Kelpwatch): OlmoEarth right "
          f"on {A}, Kelpwatch on {B}, ? on {U}; difference {100 * lo:+.2f} to {100 * hi:+.2f} points")
    print(f"Decision: {DECISION[verdict]}")

    # Cross-check: oe-inferencex's comparison on the census (n = D, where its interval is the census answer).
    width = shape[1]
    idx = row[pop.ref_row.to_numpy()] * width + col[pop.ref_row.to_numpy()]
    oe = est.compare_from_disagreement({"indices": idx, "n_population": N, "n_disagree": D}, po, pk, rc, unjudged=unj)
    agree = (np.isclose(oe["difference"]["low"], lo, rtol=0, atol=1e-12)
             and np.isclose(oe["difference"]["high"], hi, rtol=0, atol=1e-12) and oe["verdict"] == verdict)
    print(f"oe-inferencex on the census: {100 * oe['difference']['low']:+.2f} to {100 * oe['difference']['high']:+.2f} "
          f"points, {DECISION[oe['verdict']]} ({oe['verdict_rule']} rule); "
          + ("matches" if agree else "DIFFERS from the census interval above; the census interval stands"))

    # By direction and coast, with no decision: counts, and the bounds over the cells of that part.
    parts = {"OlmoEarth kelp, Kelpwatch none": (po == 1, N), "Kelpwatch kelp, OlmoEarth none": (po == 0, N)}
    for c in s20.COASTS.values():
        parts[f"coast {c}"] = (pop.coast.to_numpy() == c, int((coast[k] == c).sum()))
    by_part = {}
    for name, (m, n_pop) in parts.items():
        a, b, u, _, _ = counts(pop.ref.to_numpy()[m], po[m], pk[m])
        pl, ph = bounds(a, b, u, n_pop)
        by_part[name] = {"n_cells": n_pop, "n_disagree": int(m.sum()), "a_right": a, "b_right": b, "unjudged": u,
                         "difference": [pl, ph]}
        print(f"{name}: {int(m.sum())} disagreements; OlmoEarth right {a}, Kelpwatch {b}, ? {u}; difference "
              f"{100 * pl:+.2f} to {100 * ph:+.2f} points over its {n_pop} cells")

    # Each base run on the 218, a ? counted wrong, then right.
    clear = ~unj
    base = {}
    for n in s20.BASE:
        right = int((pop[n].to_numpy()[clear] == rc[clear]).sum())
        base[n] = {"right": right, "unjudged": U, "of": D}
    print("Base runs, right on the 218 (a ? counted wrong, then right): "
          + ", ".join(f"{n} {v['right']} to {v['right'] + U}" for n, v in base.items()))

    # The new decoys, the repeats, and the new 118 against the first 100.
    dec = k2[k2.stratum.str.startswith("decoy")]
    assert len(dec) == 2 * cs.DECOYS and (dec.olmoearth == dec.kelpwatch).all()
    assert ((dec.kelpwatch == 1) == (dec.stratum == "decoy_kelp")).all()
    dc = dec[dec.label.isin(["kelp", "none"])]
    match = int(((dc.label == "kelp") == (dc.kelpwatch == 1)).sum())
    share = match / len(dc) if len(dc) else float("nan")
    decoys = {"clear": int(len(dc)), "match": match, "share": share, "flag_below": s24.DECOY_MIN,
              "flagged": bool(not share >= s24.DECOY_MIN),
              "labels": {s: {q: int((dec[dec.stratum == s].label == q).sum()) for q in CLASSES}
                         for s in ("decoy_kelp", "decoy_none")}}
    print(f"New decoys: a clear label matches both maps on {match} of {len(dc)} ({100 * share:.0f}%)"
          + (f"; below {s24.DECOY_MIN:.0%}" if decoys["flagged"] else ""))
    rp = k2[k2.stratum == "repeat"].merge(k1[["id", "label", "station"]].rename(columns={"id": "first_id",
                                          "label": "first_label", "station": "first_station"}), on="first_id",
                                          how="left", validate="one_to_one")
    assert len(rp) == cs.REPEATS and (rp.station == rp.first_station).all(), "a repeat is not its first cell"
    same4 = int((rp.label == rp.first_label).sum())
    same3 = int((rp.label.map(s24.REF) == rp.first_label.map(s24.REF)).sum())
    repeats = {"pairs": [[a, b] for a, b in zip(rp.first_label, rp.label)], "same_class": same4,
               "same_read": same3, "of": int(len(rp))}
    print(f"Repeats: the same class on {same4} of {len(rp)}, the same read (Kelp, No kelp or ?) on {same3}")
    shares = {}
    for p, g in pop.groupby("part"):
        r = g.ref.map(READ).value_counts()
        shares[p] = {q: int(r.get(q, 0)) for q in ("kelp", "none", "?")} | {"n": int(len(g))}
    print("Reads, first 100 and new 118: " + "; ".join(f"{p} " + ", ".join(f"{q} {v}" for q, v in s.items())
                                                      for p, s in shares.items()))

    # Amendment 4: near the class lines, with no decision: how many of the 218 sit near the 20% or 1% line, and the
    # census interval with those cells moved to ?.
    near = near_line(pop.kelp_px, pop.white_px, pop.label)
    a2, b2, u2, _, _ = counts(np.where(near, "?", pop.ref.to_numpy()), po, pk)
    lo2, hi2 = bounds(a2, b2, u2, N)
    sens = {"near_line": int(near.sum()), "olmoearth_kelp_side": int((near & (po == 1)).sum()),
            "kelpwatch_kelp_side": int((near & (po == 0)).sum()), "a_right": a2, "b_right": b2, "unjudged": u2,
            "difference": [lo2, hi2]}
    print(f"Near a class line: {sens['near_line']} of {D} ({sens['olmoearth_kelp_side']} where only OlmoEarth calls "
          f"kelp); moved to ?: OlmoEarth right {a2}, Kelpwatch {b2}, ? {u2}; difference {100 * lo2:+.2f} to "
          f"{100 * hi2:+.2f} points")

    # The four classes by stratum (Little kelp and Can't tell apart), and the marking reports of amendments 1 to 3.
    k2["part"] = np.where(k2.stratum != "disagree", k2.stratum,
                          np.where(k2.olmoearth == 1, "OlmoEarth kelp, Kelpwatch none", "Kelpwatch kelp, OlmoEarth none"))
    classes = {p: {q: int((g.label == q).sum()) for q in CLASSES} for p, g in k2.groupby("part", sort=True)}
    classes["all 218"] = {q: int((pop.label == q).sum()) for q in CLASSES}
    print("Classes: " + "; ".join(f"{p} " + ", ".join(f"{q} {v}" for q, v in c.items()) for p, c in classes.items()))
    marks = marking(k2)

    out.mkdir()  # only after every check
    summary = {"protocol_sha256": sha256(ROOT / "protocols/hand_labels/prereg_hand_labels_2024.md"),
               **{f"amendment{i}_sha256": sha256(ROOT / f"protocols/hand_labels/prereg_hand_labels_2024_amendment{i}.md")
                  for i in (1, 2, 3)},
               "amendment4_sha256": sha256(ROOT / "protocols/hand_labels/prereg_hand_labels_2024_amendment4_census.md"),
               "first_labels": Path(args.first_labels).name, "first_labels_sha256": sha256(args.first_labels),
               "labels": Path(args.labels).name, "labels_sha256": sha256(args.labels),
               "first_key_sha256": sha256(first / "key" / "key.csv"), "key_sha256": sha256(census / "key" / "key.csv"),
               "chip_sets": [set1, set2], "olmoearth_inferencex": importlib.metadata.version("olmoearth-inferencex"),
               "labeled_from": lab2.labeled_at.min(), "labeled_to": lab2.labeled_at.max(),
               "main": {"n_population": N, "n_disagree": D, "a_right": A, "b_right": B, "unjudged": U,
                        "difference": [lo, hi], "verdict": verdict},
               "decision": DECISION[verdict],
               "inferencex": {"difference": [oe["difference"]["low"], oe["difference"]["high"]],
                              "verdict": oe["verdict"], "rule": oe["verdict_rule"], "matches": bool(agree)},
               "by_part": by_part, "base_runs": base, "decoys": decoys, "repeats": repeats, "reads": shares,
               "near_line": sens, "classes": classes, "marking": marks}
    (out / "results.json").write_text(json.dumps(summary, indent=1, default=lambda o: o.item() if hasattr(o, "item")
                                                 else str(o)) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
