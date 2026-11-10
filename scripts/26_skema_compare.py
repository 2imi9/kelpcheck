"""README "Still to do" item 5 (exploratory_skema_2024.md), step 6: SKeMa against Kelpwatch beside the base local
runs, and SKeMa's calls on the hand-labeled NAIP cells. Exploratory: no number carries a decision.

Input:  data/processed/predictions/skema_s2only_2024Q2_cells.csv         script 08 on the plain-mean map
        data/processed/predictions/skema_s2only_clear_2024Q2_cells.csv   script 08 on the cloud-skipping map
        data/processed/predictions/<run>_2024Q2_cells.csv                the five base local runs, the first Studio run
        data/processed/predictions/index_{kd,ndvi}_2024Q2_cells.csv      only to rebuild Q1's scored cells
        <key>                                                            script 23's key.csv (the hand-labeled cells)
        hand_labels/labels_<set>.csv                                     the saved labels, read as script 24 reads them
Output: <out>/skema_vs_kelpwatch_2024Q2.csv   per coast, map and rule: precision, recall, F1, average precision, and
                                              the base local runs' mean F1 minus SKeMa's with its 95% interval
        <out>/skema_naip_2024.csv             counts on the hand-labeled cells, per rule and stratum
        <out>/skema_naip_cells.csv            one row per hand-labeled cell: its label and SKeMa's values and calls
        <out>/results.json                    cutoffs, cell counts, input hashes and versions

    python scripts/26_skema_compare.py --key ~/hand_labels_2024_key/key.csv --labels hand_labels/labels_<set>.csv \
        --out $PROJ/results/skema_2024/compare

Cells: Q1's scored cells (script 20: 21,775) that both SKeMa maps cover. Rules for calling a cell kelp:
  training-coast cutoff   cell mean P at or above the cutoff with the best F1 on the west coast's train cells (the
                          main row, as Q1's fair comparison); its interval is script 20's (1,000 resamples of
                          along-shore runs, seed 0, cutoff held fixed)
  as released             at least half the cell mapped kelp (kelp_frac >= 0.5), the rule every other map uses
  footprint               kelp_frac >= 0.2, Kelpwatch's own threshold
  best cutoff             the best cutoff on the test coast itself, an upper limit
Average precision of the cell mean P needs no cutoff (scikit-learn's, as script 14 defines it).
The far coast is also given without the cells of the 14 windows that read only orbit-27 scenes (cell centre at or
east of x = 273,920 m in EPSG:32611, the west edge of window column 214).

NAIP cells: counts only. They were drawn where OlmoEarth and Kelpwatch disagree, so they do not measure SKeMa's
accuracy. A Little kelp label is counted wrong, then right, as for the base runs.
"""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT, f1_scores


def script(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


s20 = script("s20", "20_index_baseline.py")
s24 = script("s24", "24_hand_label_estimate.py")

NOTE = ROOT / "exploratory_skema_2024.md"
MAPS = {"plain mean": "skema_s2only", "cloud-skipping": "skema_s2only_clear"}
MAIN = "plain mean"
CUTOFF, RELEASED, FOOTPRINT, BEST = ("training-coast cutoff", "as released (kelp_frac >= 0.5)",
                                     "footprint (kelp_frac >= 0.2)", "best cutoff (upper limit)")
ALL, NO_R027 = "all", "without the orbit-27 windows"
ORBIT27_X = 214 * 1280.0  # west edge (m, EPSG:32611) of the 14 easternmost windows, which read only orbit-27 scenes
OK_DIR, KW_DIR = "OlmoEarth kelp, Kelpwatch none", "Kelpwatch kelp, OlmoEarth none"


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def num(v):  # NaN as None, so the JSON stays plain
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else v


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out, labels, key_csv = Path(args.out), Path(args.labels), Path(args.key).expanduser()
    assert not out.exists(), f"{out} exists"
    pred = C.PROCESSED / "predictions"

    # Q1's scored cells, rebuilt as script 20 builds them (its cutoffs_2024() also checks them against job 1658231).
    s20.cutoffs_2024()
    runs, ref = s20.load_runs(2024)
    files = {n: pred / f"{n}_2024Q2_cells.csv" for n in [*runs, "index_kd", "index_ndvi", *MAPS.values()]}
    idx = {k: pd.read_csv(files[f"index_{k}"]).set_index("station") for k in ("kd", "ndvi")}
    for k, d in idx.items():
        assert d.index.equals(ref.index) and d.label.equals(ref.label), f"index {k}: cells differ"
    label = ref.label.to_numpy()
    q1 = (np.isin(label, [PRESENT, ABSENT]) & (idx["kd"].coverage.to_numpy() >= s20.MIN_COVERAGE)
          & np.logical_and.reduce([idx[k][k].notna().to_numpy() for k in idx])
          & np.logical_and.reduce([c.pred.notna().to_numpy() for c in runs.values()]))
    assert q1.sum() == 21775, f"Q1's scored cells: {q1.sum()}"

    # SKeMa's cells, on the same stations.
    sk = {m: pd.read_csv(files[tag]).set_index("station") for m, tag in MAPS.items()}
    for m, c in sk.items():
        assert c.index.equals(ref.index) and c.label.equals(ref.label) and c.role.equals(ref.role) and \
            c.x.equals(ref.x) and c.y.equals(ref.y), f"{m}: cells differ"
    covered = np.logical_and.reduce([(c.coverage.to_numpy() >= s20.MIN_COVERAGE) & c.prob.notna().to_numpy()
                                     & c.kelp_frac.notna().to_numpy() & c.pred.notna().to_numpy() for c in sk.values()])
    ok = q1 & covered
    role, x = ref.role.to_numpy(), ref.x.to_numpy()
    counts = {"q1_scored": int(q1.sum()), "scored_here": int(ok.sum()),
              **{f"{coast}_q1": int((q1 & (role == r)).sum()) for r, coast in s20.COASTS.items()},
              **{f"{coast}_here": int((ok & (role == r)).sum()) for r, coast in s20.COASTS.items()}}
    print(f"cells: {counts} (Q1 had 4,928 middle and 5,476 far)")
    for m, c in sk.items():  # script 08's own call is the as-released rule
        assert ((c.kelp_frac.to_numpy() >= 0.5) == (c.pred.to_numpy() == 1))[ok].all(), f"{m}: pred differs"

    train = ok & (role == "train")
    cut = {m: s20.best_cutoff(c.prob.to_numpy()[train], label[train]) for m, c in sk.items()}
    for m, (t, f) in cut.items():
        print(f"{m}: training-coast cutoff on cell mean P {t:.6f} (F1 {f:.3f} on {int(train.sum())} west train cells)")
    assert all(np.isfinite(t) for t, _ in cut.values()), "no training-coast cutoff"

    def calls(m, cells):
        """Per rule: SKeMa's calls on the cells of one map, and the cutoff used (the best cutoff is tuned on those
        cells themselves)."""
        p, frac = sk[m].prob.to_numpy()[cells], sk[m].kelp_frac.to_numpy()[cells]
        best = s20.best_cutoff(p, label[cells])[0]
        return {CUTOFF: (p >= cut[m][0], cut[m][0]), RELEASED: (frac >= 0.5, 0.5),
                FOOTPRINT: (frac >= C.PRESENT_MIN_FRACTION, C.PRESENT_MIN_FRACTION), BEST: (p >= best, best)}

    u = s20.units(ref)
    rows = []
    for r, coast in s20.COASTS.items():
        for cells_name in ((ALL, NO_R027) if r == "test_far" else (ALL,)):
            cells = ok & (role == r) & ((x < ORBIT27_X) if cells_name == NO_R027 else True)
            lab = label[cells]
            y = lab == PRESENT
            head = {"coast": coast, "cells": cells_name, "n": int(cells.sum()), "kelp": int(y.sum())}
            base = [runs[n].pred.to_numpy()[cells].astype(int) for n in s20.BASE]
            groups = s20.run_groups(u[cells])
            mean_f1 = lambda i: np.mean([f1_scores(lab[i], b[i])["f1"] for b in base])
            for n, c in runs.items():
                rows.append({**head, "map": n, "rule": "own call",
                             **f1_scores(lab, c.pred.to_numpy()[cells].astype(int)),
                             "ap": average_precision_score(y, c.prob.to_numpy()[cells])})
            for m in (MAPS if cells_name == ALL else (MAIN,)):
                got = calls(m, cells)
                want = [CUTOFF, RELEASED, FOOTPRINT] + ([BEST] if m == MAIN and cells_name == ALL else [])
                ap_m = average_precision_score(y, sk[m].prob.to_numpy()[cells])
                for rule in want:
                    q = got[rule][0].astype(int)
                    row = {**head, "map": f"SKeMa, {m}", "rule": rule, **f1_scores(lab, q), "ap": ap_m,
                           "cutoff": got[rule][1]}
                    if rule == CUTOFF:  # the base local runs' mean F1 (own call) minus SKeMa's, as Q1's test
                        est, lo, hi = s20.segment_ci(lambda i: mean_f1(i) - f1_scores(lab[i], q[i])["f1"], groups)
                        row.update(base_minus_skema_f1=est, ci_low=lo, ci_high=hi, along_shore_runs=len(groups))
                        print(f"{coast}, {cells_name}, {m}: base local runs minus SKeMa F1 {est:+.3f} "
                              f"(95% {lo:+.3f} to {hi:+.3f}), {len(groups)} runs")
                    rows.append(row)
    table = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    print(table.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    # The hand-labeled cells: SKeMa's calls on the plain-mean map, counts only.
    lab_df = pd.read_csv(labels, dtype=str, keep_default_na=False)
    assert list(lab_df.columns) == s24.COLS and lab_df.id.is_unique and lab_df.label.isin(list(s24.REF)).all(), \
        "the labels are not one known label per chip"
    key = pd.read_csv(key_csv)
    assert key.id.is_unique and sorted(key.id) == sorted(lab_df.id), "the labels do not cover the key's chips once each"
    k = key.merge(lab_df[["id", "label"]], on="id", how="left", validate="one_to_one")
    assert len(k) == 150 and k.station.is_unique and k.station.isin(ref.index).all(), "key stations"
    assert set(k.stratum) == {"disagree", "decoy_kelp", "decoy_none"} and (k.stratum == "disagree").sum() == 100, \
        f"strata {k.stratum.value_counts().to_dict()}"
    cell = ref.loc[k.station.to_numpy()]
    assert np.allclose(cell.x.to_numpy(), k.x.to_numpy(), rtol=0, atol=1e-6) and \
        np.allclose(cell.y.to_numpy(), k.y.to_numpy(), rtol=0, atol=1e-6), "a key position differs from its cell"
    assert ((cell.label.to_numpy() == PRESENT).astype(int) == k.kelpwatch.to_numpy()).all(), \
        "a Kelpwatch class differs from the key"
    here = pd.Series(ok, index=ref.index).loc[k.station.to_numpy()].to_numpy()
    naip_left_out = int((~here).sum())  # as for the Kelpwatch rows: a cell SKeMa's maps do not cover is left out
    print(f"hand-labeled cells: {len(k)}, of which {naip_left_out} are left out (not covered by both SKeMa maps)")
    k = k[here].reset_index(drop=True)
    s = sk[MAIN].loc[k.station.to_numpy()]
    naip = k.label.map(s24.REF).to_numpy()  # "1" Kelp, "0" No kelp, "?" Little kelp or Can't tell
    rule_calls = {CUTOFF: (s.prob.to_numpy() >= cut[MAIN][0]).astype(int),
                  FOOTPRINT: (s.kelp_frac.to_numpy() >= C.PRESENT_MIN_FRACTION).astype(int)}
    direction = np.where(k.stratum.to_numpy() != "disagree", "",
                         np.where(k.olmoearth.to_numpy() == 1, OK_DIR, KW_DIR))
    parts = [("disagree", "all", (k.stratum == "disagree").to_numpy()),
             ("disagree", OK_DIR, direction == OK_DIR), ("disagree", KW_DIR, direction == KW_DIR),
             ("decoy_kelp", "", (k.stratum == "decoy_kelp").to_numpy()),
             ("decoy_none", "", (k.stratum == "decoy_none").to_numpy())]
    naip_rows = []
    for rule, call in rule_calls.items():
        for stratum, part, m in parts:
            clear = m & (naip != "?")
            right = int((call[clear] == naip[clear].astype(int)).sum())
            n, unclear = int(m.sum()), int((m & (naip == "?")).sum())
            row = {"rule": rule, "stratum": stratum, "part": part, "cells": n, "skema_kelp": int(call[m].sum()),
                   "naip_kelp": int((m & (naip == "1")).sum()), "naip_none": int((m & (naip == "0")).sum()),
                   "naip_unclear": unclear, "right_on_clear": right,
                   "share_right_unclear_wrong": right / n if n else np.nan,
                   "share_right_unclear_right": (right + unclear) / n if n else np.nan}
            if stratum == "disagree":  # the two maps differ there, so SKeMa sides with exactly one
                row["sides_with_olmoearth"] = int((call[m] == k.olmoearth.to_numpy()[m]).sum())
                row["sides_with_kelpwatch"] = int((call[m] == k.kelpwatch.to_numpy()[m]).sum())
            naip_rows.append(row)
    naip_table = pd.DataFrame(naip_rows)
    for q in ("sides_with_olmoearth", "sides_with_kelpwatch"):  # whole numbers, blank for the decoys
        naip_table[q] = naip_table[q].astype("Int64")
    print(naip_table.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    naip_cells = pd.DataFrame({
        "id": k.id.to_numpy(), "station": k.station.to_numpy(), "stratum": k.stratum.to_numpy(),
        "coast": k.coast.to_numpy(), "direction": direction, "label": k.label.to_numpy(),
        "olmoearth": k.olmoearth.to_numpy(), "kelpwatch": k.kelpwatch.to_numpy(), "skema_p": s.prob.to_numpy(),
        "skema_kelp_frac": s.kelp_frac.to_numpy(), "skema_cutoff_call": rule_calls[CUTOFF],
        "skema_footprint_call": rule_calls[FOOTPRINT],
        "skema_p_clear": sk["cloud-skipping"].loc[k.station.to_numpy()].prob.to_numpy()})

    out.mkdir(parents=True)  # only after every check, so a refused run leaves nothing that blocks the next one
    table.to_csv(out / "skema_vs_kelpwatch_2024Q2.csv", index=False)
    naip_table.to_csv(out / "skema_naip_2024.csv", index=False)
    naip_cells.to_csv(out / "skema_naip_cells.csv", index=False)
    summary = {"note_sha256": sha256(NOTE),
               "inputs_sha256": {str(p): sha256(p) for p in (*files.values(), key_csv, labels)},
               "versions": {q: importlib.metadata.version(q) for q in ("numpy", "pandas", "scipy", "scikit-learn")},
               "cells": counts, "naip_cells_left_out": naip_left_out, "orbit27_x": ORBIT27_X,
               "n_resamples": s20.N_BOOT, "seed": s20.SEED,
               "training_coast_cutoff": {m: {"cutoff": float(t), "train_f1": float(f), "train_cells": int(train.sum())}
                                         for m, (t, f) in cut.items()},
               "rows": [{q: num(v.item() if isinstance(v, np.generic) else v) for q, v in row.items()} for row in rows],
               "naip": [{q: num(v.item() if isinstance(v, np.generic) else v) for q, v in row.items()}
                        for row in naip_rows]}
    (out / "results.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"wrote {out}")
