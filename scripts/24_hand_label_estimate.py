"""Hand-label check, step 3 (prereg_hand_labels_2024.md with amendments 1 to 3): join the saved labels to the key and
compute the measures.

Input:  <dir>/key/key.csv, pairs.csv, pairs.json, olmoearth_2024Q2.tif, kelpwatch_2024Q2.tif   from script 23
        <dir>/blind/index.js, H001.png ...                                                     the chips as labeled
        hand_labels/labels_<set>.csv                            the labels hand_labels/label.html saved
        data/processed/predictions/ts_base_<i>_2024Q2_cells.csv         to check the key's two maps against
Output: <dir>/estimate/pairs_labeled.csv, pairs_labeled.json    pairs.csv with reference_class filled, and its design
        <dir>/estimate/pairs_labeled_estimate.json              oe-inferencex estimate: the main measure and decision
        <dir>/estimate/results.json                             everything the protocol reports, in one file

    python scripts/24_hand_label_estimate.py --dir <dir> --labels hand_labels/labels_<set>.csv

The labels are read as the protocol fixes them: Kelp as kelp (1), No kelp as no kelp (0), Little kelp and Can't tell
as ?. Under amendments 2 and 3 a chip's class follows from its canopy pixels C and white pixels W over the visible
pixels V = 2500 - W (Can't tell if V is under 1250, Kelp if C is at least 20% of V, No kelp if under 1%, Little kelp in
between), unless the labeler marked it Can't tell; this script checks that it does. Under amendment 3 the canopy starts
from the colors the labeler picked, saved with the labels. Map a is OlmoEarth (kelp where at least 3 of the 5 base local
runs call kelp), map b Kelpwatch's 2024 Q2 label. Only the main measure carries a decision; the rest is reported as it
comes out.
"""

import argparse
import csv
import hashlib
import importlib.metadata
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kelp.metrics import PRESENT

spec = importlib.util.spec_from_file_location("s20", ROOT / "scripts" / "20_index_baseline.py")
s20 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s20)

from oe_inferencex import estimate as est

CELL = 30.0
CELL_PX = 2500  # the cell's NAIP pixels
COLS = ["id", "label", "kelp_px", "white_px", "picks", "tolerance", "color_px", "changed_px", "labeled_at", "mask",
        "white_mask"]
TOL = (4, 120)  # amendment 3: the tolerance's range
REF = {"kelp": "1", "none": "0", "little": "?", "cant": "?"}
DECISION = {"a": "OlmoEarth closer to NAIP", "b": "Kelpwatch closer to NAIP", None: "no clear difference"}
DECOY_MIN = 0.8
KEEP = ("n_population", "n_disagree", "n_labelled", "n_unjudged", "n_a_right", "n_b_right", "share_a_right",
        "share_b_right", "difference", "verdict", "verdict_rule", "sign_test")


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pct(r):
    return f"{100 * r['low']:.0f} to {100 * r['high']:.0f}%"


def class_of(c, w):  # amendments 2 and 3: the class canopy pixels c and white pixels w give, as label.html computes it
    v = CELL_PX - w
    return "cant" if 2 * v < CELL_PX else "kelp" if 5 * c >= v else "none" if 100 * c < v else "little"


def picks_of(s):  # amendment 3: the picked colors, "r g b n|r g b n|..." (each 0 to 255), "" when none was picked
    if s == "":
        return []
    out = []
    for p in s.split("|"):
        v = p.split(" ")
        assert len(v) == 4 and all(x.isdigit() and int(x) <= 255 for x in v), f"a picked color is not 4 values: {p!r}"
        out.append(tuple(int(x) for x in v))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--labels", required=True)
    args = ap.parse_args()
    top, labels = Path(args.dir), Path(args.labels)
    key, blind, out = top / "key", top / "blind", top / "estimate"

    # The labels belong to these chips: the set named in the file name is the digest of the chips as they are now.
    js = (blind / "index.js").read_text()
    ids = json.loads(js.split("window.CHIPS = ", 1)[1].split(";\n", 1)[0])
    chip_set = json.loads(js.split("window.SET = ", 1)[1].split(";\n", 1)[0])
    digest = hashlib.sha256(b"".join((blind / f"{i}.png").read_bytes() for i in ids)).hexdigest()[:16]
    assert digest == chip_set, "the chips changed after index.js was written"
    assert labels.name == f"labels_{chip_set}.csv", f"{labels.name} was not saved for chip set {chip_set}"
    lab = pd.read_csv(labels, dtype=str, keep_default_na=False)
    assert list(lab.columns) == COLS, f"columns {list(lab.columns)}"
    assert lab.id.is_unique and sorted(lab.id) == sorted(ids), "the labels do not cover the chips once each"
    assert lab.label.isin(list(REF)).all(), f"unknown labels {sorted(set(lab.label) - set(REF))}"
    for c in ("mask", "white_mask"):  # length and digits checked apart: some regex engines refuse a count of 2500
        assert (lab[c].str.len() == CELL_PX).all() and lab[c].str.fullmatch("[01]+").all(), f"a {c} is not 0/1 x {CELL_PX}"
    assert not any(x == "1" and y == "1" for a, b in zip(lab["mask"], lab["white_mask"]) for x, y in zip(a, b)), \
        "a canopy pixel is also white"
    for c in ("kelp_px", "white_px", "tolerance", "color_px", "changed_px"):
        lab[c] = lab[c].astype(int)
    assert (lab.kelp_px == lab["mask"].str.count("1")).all(), "a canopy pixel count differs from its mask"
    assert (lab.white_px == lab["white_mask"].str.count("1")).all(), "a white pixel count differs from its mask"
    auto = [class_of(c, w) for c, w in zip(lab.kelp_px, lab.white_px)]  # the labeler may also mark any chip Can't tell
    assert all(lb == "cant" if a == "cant" else lb in (a, "cant") for a, lb in zip(auto, lab.label)), \
        "a class differs from its pixels"
    lab["n_picks"] = [len(picks_of(s)) for s in lab.picks]
    assert lab.tolerance.between(*TOL).all(), "a tolerance is out of range"
    assert lab.color_px.between(0, CELL_PX).all() and (lab.color_px <= CELL_PX - lab.white_px).all(), \
        "the color marking counts more pixels than are visible"
    assert ((lab.n_picks > 0) | (lab.color_px == 0)).all(), "a chip with no picked color has a color marking"
    assert lab.changed_px.between(0, CELL_PX).all() and ((lab.kelp_px - lab.color_px).abs() <= lab.changed_px).all(), \
        "fewer pixels changed by hand than the counts differ by"
    k = pd.read_csv(key / "key.csv").merge(lab, on="id", how="left", validate="one_to_one")
    assert sorted(k.id) == sorted(ids) and (k.label != "").all() and k.label.notna().all()

    # The key's two maps, checked cell by cell against the base runs and Kelpwatch labels they were made from.
    with rasterio.open(key / "olmoearth_2024Q2.tif") as s:
        A, T = s.read(1), s.transform
    with rasterio.open(key / "kelpwatch_2024Q2.tif") as s:
        B = s.read(1)
        assert s.transform == T and B.shape == A.shape and ((A == 255) == (B == 255)).all()
    runs, ref = s20.load_runs(2024)
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    fin = np.isfinite(x) & np.isfinite(y)
    col = np.where(fin, np.rint((np.nan_to_num(x) - T.c) / CELL - 0.5), -1).astype(int)
    row = np.where(fin, np.rint((T.f - np.nan_to_num(y)) / CELL - 0.5), -1).astype(int)
    on = fin & (row >= 0) & (row < A.shape[0]) & (col >= 0) & (col < A.shape[1])
    kept = np.zeros(len(ref), bool)
    kept[on] = A[row[on], col[on]] != 255
    assert kept.sum() == (A != 255).sum(), "the key's cells and the base runs' cells do not match one to one"
    calls = np.column_stack([runs[n].pred.to_numpy(float) for n in s20.BASE])
    a_k, b_k = A[row[kept], col[kept]], B[row[kept], col[kept]]
    assert (a_k == (np.nansum(calls[kept], axis=1) >= 3)).all(), "the OlmoEarth map differs from the base runs"
    assert (b_k == (ref.label.to_numpy()[kept] == PRESENT)).all(), "the Kelpwatch map differs from the labels"
    c_k = ref.role.map(s20.COASTS).to_numpy()[kept]
    N, D = int(kept.sum()), int((a_k != b_k).sum())
    side = json.loads((key / "pairs.json").read_text())
    assert side["n_population"] == N and side["n_disagree"] == D, "the sample's design does not match the maps"

    # pairs.csv with reference_class filled from the labels, every other field kept as written.
    with open(key / "pairs.csv", newline="") as f:
        rd = csv.DictReader(f)
        fields, prow = rd.fieldnames, list(rd)
    dis = k[k.stratum == "disagree"].set_index("pairs_row").sort_index()
    assert list(dis.index) == list(range(len(prow))), "the key's disagreement rows do not match pairs.csv"
    for j, r in enumerate(prow):
        d = dis.iloc[j]
        assert int(r["class_a"]) == d.olmoearth and int(r["class_b"]) == d.kelpwatch, f"pairs row {j}: classes"
        assert np.isclose(d.x, T.c + (int(r["pixel_col"]) + 0.5) * CELL, rtol=0, atol=1.0) and \
            np.isclose(d.y, T.f - (int(r["pixel_row"]) + 0.5) * CELL, rtol=0, atol=1.0), f"pairs row {j}: position"
        r["reference_class"] = REF[d.label]
    out.mkdir()  # only after every check, so a refused run leaves nothing that blocks the next one
    with open(out / "pairs_labeled.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(prow)
    shutil.copyfile(key / "pairs.json", out / "pairs_labeled.json")

    # Main measure and decision: oe-inferencex estimate on the labeled disagreements.
    oe = Path(sys.executable).with_name("oe-inferencex")
    r = subprocess.run([str(oe), "estimate", str(out / "pairs_labeled.csv"), "--out",
                        str(out / "pairs_labeled_estimate.json")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    print("Main measure (map a OlmoEarth, map b Kelpwatch):\n" + r.stdout.strip())
    main = json.loads((out / "pairs_labeled_estimate.json").read_text())
    print(f"Decision: {DECISION[main['verdict']]} (by the {main['verdict_rule']} rule)")
    wb, ver = side.get("written_by"), importlib.metadata.version("olmoearth-inferencex")
    drawn = wb.get("version") if isinstance(wb, dict) else wb
    if drawn != ver:
        print(f"note: the sample was drawn with oe-inferencex {drawn}; this estimate runs {ver}")

    # By coast and by direction, with no decision: the labeled disagreements of a part are a simple random sample of
    # that part's disagreements, given how many fell in it, so inferenceX's comparison applies to each part as it is.
    idx = np.array([int(r["index"]) for r in prow])
    ca = np.array([int(r["class_a"]) for r in prow])
    cb = np.array([int(r["class_b"]) for r in prow])
    rc = np.array([-1 if r["reference_class"] == "?" else int(r["reference_class"]) for r in prow])
    unj = rc < 0
    parts = {f"coast {c}": (dis.coast.to_numpy() == c, int((c_k == c).sum()), int(((c_k == c) & (a_k != b_k)).sum()))
             for c in s20.COASTS.values()}
    parts["OlmoEarth kelp, Kelpwatch none"] = (ca == 1, N, int(((a_k == 1) & (b_k == 0)).sum()))
    parts["Kelpwatch kelp, OlmoEarth none"] = (ca == 0, N, int(((a_k == 0) & (b_k == 1)).sum()))
    by_part = {}
    for name, (m, n_pop, n_dis) in parts.items():
        if not m.any():
            by_part[name] = {"n_population": n_pop, "n_disagree": n_dis, "n_labelled": 0}
            print(f"{name}: no labeled disagreement")
            continue
        res = est.compare_from_disagreement({"indices": idx[m], "n_population": n_pop, "n_disagree": n_dis},
                                            ca[m], cb[m], rc[m], unjudged=unj[m])
        by_part[name] = {q: res[q] for q in KEEP}
        dd = res["difference"]
        print(f"{name}: {res['n_labelled']} labeled of {n_dis} disagreements ({res['n_unjudged']} ?); OlmoEarth right "
              f"on {res['n_a_right']} ({pct(res['share_a_right'])}), Kelpwatch on {res['n_b_right']} "
              f"({pct(res['share_b_right'])}); difference {100 * dd['low']:+.1f} to {100 * dd['high']:+.1f} points "
              f"over its {n_pop} cells; inferenceX would name: {DECISION[res['verdict']]}")

    # Each base run on the disagreements with a clear label, the label counts, and the decoys.
    clear, nl, nu = ~unj, len(prow), int(unj.sum())
    base = {}
    for n in s20.BASE:  # a ? counted wrong, then right, as the main measure counts it
        right = int((dis[n].to_numpy()[clear] == rc[clear]).sum())
        base[n] = {"right": right, "clear": int(clear.sum()), "unjudged": nu, "labelled": nl,
                   "share_right": [right / nl, (right + nu) / nl]}
    print(f"Base runs, right on the {nl} labeled disagreements (a ? counted wrong, then right): "
          + ", ".join(f"{n} {v['right']} to {v['right'] + nu}" for n, v in base.items()))
    counts = {s: {q: int((k[k.stratum == s].label == q).sum()) for q in REF}
              for s in ("disagree", "decoy_kelp", "decoy_none")}
    print("Labels: " + "; ".join(f"{s} " + ", ".join(f"{q} {v}" for q, v in c.items()) for s, c in counts.items()))
    dec = k[k.stratum.str.startswith("decoy")]
    assert (dec.olmoearth == dec.kelpwatch).all() and ((dec.kelpwatch == 1) == (dec.stratum == "decoy_kelp")).all()
    dc = dec[dec.label.isin(["kelp", "none"])]
    match = int(((dc.label == "kelp") == (dc.kelpwatch == 1)).sum())
    share = match / len(dc) if len(dc) else float("nan")
    decoys = {"clear": int(len(dc)), "match": match, "share": share, "flag_below": DECOY_MIN,
              "flagged": bool(not share >= DECOY_MIN)}
    print(f"Decoys: a clear label matches both maps on {match} of {len(dc)} ({100 * share:.0f}%)"
          + (f"; below {DECOY_MIN:.0%}, so the NAIP snapshot may not stand for the quarter" if decoys["flagged"] else ""))

    # Amendments 1 to 3, with no decision, by stratum: the white share of the cells; how many chips have a picked
    # color; and on the chips that are not Can't tell, the canopy share of the visible pixels, the pixels the labeler
    # changed by hand, and how often the color marking alone would have given another class.
    k["part"] = np.where(k.stratum != "disagree", k.stratum,
                         np.where(k.olmoearth == 1, "OlmoEarth kelp, Kelpwatch none", "Kelpwatch kelp, OlmoEarth none"))
    marking = {}
    for p, g in k.groupby("part", sort=True):
        gp = g[g.label != "cant"]  # every one has at least half its cell visible
        sh = gp.kelp_px / (CELL_PX - gp.white_px)
        other = int(sum(class_of(int(c), int(w)) != lb for c, w, lb in zip(gp.color_px, gp.white_px, gp.label)))
        picked = int((g.n_picks > 0).sum())
        marking[p] = {"chips": int(len(g)), "not_cant": int(len(gp)), "with_picks": picked,
                      "white_share_mean": float((g.white_px / CELL_PX).mean()),
                      "canopy_share_mean": float(sh.mean()) if len(gp) else None,
                      "canopy_share_quartiles": [float(v) for v in sh.quantile([0.25, 0.5, 0.75])] if len(gp) else None,
                      "changed_px_mean": float(gp.changed_px.mean()) if len(gp) else None,
                      "changed_px_median": float(gp.changed_px.median()) if len(gp) else None,
                      "color_marking_alone_gives_another_class": other}
        line = (f"{p}: white share mean {(g.white_px / CELL_PX).mean():.0%}; {picked} of {len(g)} chips with a picked "
                f"color; {len(gp)} not Can't tell")
        if len(gp):
            line += (f", canopy share of the visible median {sh.median():.0%}, pixels changed by hand median "
                     f"{gp.changed_px.median():.0f}, the color marking alone gives another class on {other}")
        print(line)

    summary = {"protocol_sha256": sha256(ROOT / "prereg_hand_labels_2024.md"),
               "amendment1_sha256": sha256(ROOT / "prereg_hand_labels_2024_amendment1.md"),
               "amendment2_sha256": sha256(ROOT / "prereg_hand_labels_2024_amendment2.md"),
               "amendment3_sha256": sha256(ROOT / "prereg_hand_labels_2024_amendment3.md"), "labels": labels.name,
               "labels_sha256": sha256(labels), "key_sha256": sha256(key / "key.csv"), "chip_set": chip_set,
               "olmoearth_inferencex": ver, "sample_drawn_with": drawn,
               "labeled_from": lab.labeled_at.min(), "labeled_to": lab.labeled_at.max(),
               "main": {q: main[q] for q in KEEP}, "decision": DECISION[main["verdict"]], "by_part": by_part,
               "base_runs": base, "label_counts": counts, "decoys": decoys, "marking": marking}
    (out / "results.json").write_text(json.dumps(summary, indent=1, default=lambda o: o.item() if hasattr(o, "item")
                                                 else str(o)) + "\n")
    print(f"wrote {out}")
