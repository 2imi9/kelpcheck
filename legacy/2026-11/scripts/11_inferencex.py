"""Q2 with olmoearth-inferencex: where to look first, the error rate with an exact interval, and the certified zone.

Input:  data/processed/predictions/<tag>_maps/   from scripts/10_studio_to_prob.py
Output: in the same folder, per UTM zone:
            audit_heldout_<epsg>/      assess: review sets and, against Kelpwatch, the share of errors each budget catches
            sample_heldout_<epsg>.csv  400 random windows, `wrong` filled from Kelpwatch (the "reviewer" here)
            ..._estimate.json          the error rate with an exact 95% interval
            ..._zone.json              the certified zone at ALPHA (wrong at most ALPHA of the time, delta 0.1)
        outputs/inferencex_<tag>.csv   one row per zone with the headline numbers

    .venv/bin/python scripts/11_inferencex.py tiny_q2_p4_2024Q2

Population: held-out pixels with a Kelpwatch label (prob_heldout_*.tif), windows of 3 px (30 m). The reviewer is
Kelpwatch, so "wrong" means "disagrees with Kelpwatch", with Kelpwatch's own misses in thin kelp passed through.
A window's reference class is the majority of its labelled pixels. Settings (budget, seed, alpha, rule) are fixed
here before any label is read; rerunning with other settings is a new test, so change them in the file, not ad hoc.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

PATCH, BUDGET, SEED, ALPHA = 3, 400, 0, 0.05
BUDGETS = ["0.05", "0.1", "0.2"]
OE = str(C.ROOT / ".venv" / "bin" / "oe-inferencex")


def run(*cmd):
    r = subprocess.run([OE, *map(str, cmd)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    return r.stdout


def fill_from_reference(csv, truth):
    s = pd.read_csv(csv, dtype={"wrong": str})
    with rasterio.open(truth) as ds:
        t = ds.read(1)
    ref = []
    for r, c in zip(s.pixel_row, s.pixel_col):
        w = t[r:r + PATCH, c:c + PATCH]
        w = w[w != 255]
        ref.append(np.nan if w.size == 0 else int(w.mean() >= 0.5))
    ref = np.array(ref)
    s["reference_class"] = ref
    s["wrong"] = np.where(np.isnan(ref), "?", (s.map_class.to_numpy() != np.nan_to_num(ref, nan=-1)).astype(int))
    s.to_csv(csv, index=False)
    return s


if __name__ == "__main__":
    tag = sys.argv[1]
    m = C.PROCESSED / "predictions" / f"{tag}_maps"
    rows = []
    for prob in sorted(m.glob("prob_heldout_*.tif")):
        epsg = prob.stem.split("_")[-1]
        truth, sample = m / f"truth_heldout_{epsg}.tif", m / f"sample_heldout_{epsg}.csv"
        out = run("assess", prob, "--patch", PATCH, "--reference", truth, "--budgets", *BUDGETS,
                  "--out", m / f"audit_heldout_{epsg}")
        a = json.load(open(m / f"audit_heldout_{epsg}" / "assessment.json"))
        run("sample", prob, "--patch", PATCH, "--design", "random", "--budget", BUDGET, "--seed", SEED, "--out", sample)
        s = fill_from_reference(sample, truth)
        print(run("estimate", sample).splitlines()[0])
        print(run("certify", sample, "--alpha", ALPHA).splitlines()[0])
        e = json.load(open(m / f"sample_heldout_{epsg}_estimate.json"))
        z = json.load(open(m / f"sample_heldout_{epsg}_zone.json"))
        ref = a["against_reference"]
        cap = {b: ref["error_capture_at_budget"][b]["errors_captured_fraction"] for b in BUDGETS}
        rows.append({"zone": epsg, "windows": a["n_windows"], "error_rate_all_windows": ref["error_rate"],
                     "excess_aurc": ref["excess_aurc_confidence"], **{f"capture_{b}": cap[b] for b in BUDGETS},
                     "labelled": BUDGET, "wrong": int((s.wrong == "1").sum()),
                     "misses": int(((s.wrong == "1") & (s.map_class == 0)).sum()),
                     "false_kelp": int(((s.wrong == "1") & (s.map_class == 1)).sum()),
                     "error_rate": e["estimate"], "ci_low": e["low"], "ci_high": e["high"],
                     "alpha": ALPHA, "zone_share": z.get("coverage"), "zone_windows": z.get("n_zone"),
                     "zone_margin": z.get("threshold"), "zone_upper_bound": z.get("upper_bound")})
        print(f"{epsg}: {a['n_windows']} windows; errors caught at 5/10/20% of windows: "
              + ", ".join(f"{cap[b]:.2f}" for b in BUDGETS))
    table = pd.DataFrame(rows)
    table.to_csv(C.OUTPUTS / f"inferencex_{tag}.csv", index=False)
    print(table.to_string(index=False))
