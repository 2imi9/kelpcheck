"""Landsat (prereg_landsat.md): does adding Landsat 8/9 to Sentinel-2 change how well OlmoEarth Tiny ranks kelp on the
far coast in 2024 Q2? Also reported, with no decision: every measure and arm on both test coasts, the NAIP
disagreements, and the Landsat-only runs in each year from 2013 to 2026.

Input:  data/processed/predictions/<run>_<year>Q2_cells.csv   python -m kelp score, for ls_<arm>_<seed> in 2024
                                                              (arms s2, s2l8, l8; seeds 0 to 4), ls_l8_<seed> in
                                                              2013 to 2026, and the base seeds ts_base_<seed> in 2024
        --naip confidence_cells.csv                            the first NAIP check (hand_labels_2024/confidence):
                                                              station and NAIP class of each labeled disagreement
        data/processed/habitat_cells.csv                       the stretch of each cell
Output: outputs/landsat/results.json        the decision and every number the plan reports
        outputs/landsat/runs_2024.csv       per run and coast in 2024
        outputs/landsat/years_l8.csv        per Landsat-only run, year and coast
        outputs/figures/landsat_years.png   kelp cells per stretch and year, Landsat-only maps and Kelpwatch

    python -m kelp landsat --naip <confidence_cells.csv>
"""

import argparse
import hashlib
import json

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from kelp import config as C
from kelp import seeds
from kelp.baseline import confidence as s21
from kelp.metrics import ABSENT, PRESENT

SEEDS = range(5)
YEAR = 2024
L8_YEARS = range(2013, 2027)
COASTS = {"test_unseen": "middle", "test_far": "far"}
# Each arm's runs: the three arms of the plan, and the Sentinel-2 base seeds of Q2c for the control.
ARMS = {"s2": [f"ls_s2_{s}" for s in SEEDS], "s2l8": [f"ls_s2l8_{s}" for s in SEEDS],
        "l8": [f"ls_l8_{s}" for s in SEEDS], "ts_base": [f"ts_base_{s}" for s in SEEDS]}
PAIRS = [("s2l8", "s2"), ("l8", "s2"), ("s2l8", "l8"), ("s2", "ts_base")]
DECISION = {"coast": "far", "measure": "ap", "arm": "s2l8", "against": "s2"}
ALPHA = 0.05
MEASURES = ["ap", "f1_called", "f1_at_kw", "precision", "recall", "f1_best", "f1_val_t", "auc_conf", "caught10"]
YEAR_MEASURES = ["ap", "f1_called", "f1_at_kw", "precision", "recall", "auc_conf", "caught10"]
EXPECT_NAIP_CLEAR = 73  # disagreements labeled kelp or no kelp in the first check (27 of 100 were little kelp)
FILES = ("prereg_landsat.md", "prereg_landsat_amendment1_usgs.md", "kelp/landsat.py", "kelp/seeds.py",
         "cluster/landsat_layer.json", "cluster/usgs_landsat_kelp.py")


def load(names, year):
    """Each run's cells for the year, checked to share cells, labels and roles, and the cells every run scores."""
    pred = C.PROCESSED / "predictions"
    cells = {n: pd.read_csv(pred / f"{n}_{year}Q2_cells.csv").set_index("station") for n in names}
    ref = next(iter(cells.values()))
    for n, c in cells.items():
        assert c.index.equals(ref.index) and c.label.equals(ref.label) and c.role.equals(ref.role), \
            f"{n} {year}: cells, labels or roles differ"
    ok = ref.label.isin([PRESENT, ABSENT]) & np.logical_and.reduce(
        [c.pred.notna() & c.prob.notna() for c in cells.values()])
    return cells, ref, ok


def scores(c, ok, role):
    """One run on one coast: the seed-run measures (kelp.seeds) and Q2a's pair, own uncertainty 1 - |2P - 1| against
    the cells where the call differs from Kelpwatch (AUC, and the share of errors in the least sure 10%)."""
    val = ok & (c.role == "val")
    t_val = seeds.best_threshold(c.prob[val].to_numpy(float), (c.label[val] == PRESENT).to_numpy())
    m = ok & (c.role == role)
    s, y = c.prob[m].to_numpy(float), (c.label[m] == PRESENT).to_numpy()
    called = (c.pred[m] == 1).to_numpy()
    unsure, err = 1 - np.abs(2 * s - 1), called != y
    with np.errstate(divide="ignore", invalid="ignore"):  # a coast with no kelp cells in a year gives NaN
        out = seeds.measures(s, y, called, t_val) if y.any() else {k: np.nan for k in seeds.METRICS}
    return {"cells": int(m.sum()), "kelp_cells": int(y.sum()), **out,
            "auc_conf": s21.auc(unsure, err), "caught10": s21.caught(unsure, err)}


def decide(diff, p):
    """The plan's rule on the far-coast AP difference (Sentinel-2 and Landsat minus Sentinel-2 only): agreement with
    Kelpwatch, not accuracy."""
    if p < ALPHA:
        return "agrees with Kelpwatch more" if diff > 0 else "agrees with Kelpwatch less"
    return "no clear difference"


def naip_right(cells, naip):
    """Per run: of the disagreements NAIP labels kelp (1) or no kelp (0), how many its 2024 call matches, and how many
    it calls at all (a cell with no call counts as not matching)."""
    clear = naip[naip.naip.notna()]
    st, truth = clear.station.to_numpy(), clear.naip.astype(int).to_numpy()
    right = {n: int((c.loc[st, "pred"].to_numpy() == truth).sum()) for n, c in cells.items()}
    called = {n: int(c.loc[st, "pred"].notna().sum()) for n, c in cells.items()}
    return right, called, len(clear)


def arm_table(runs, measures):
    """Per coast: each arm's mean and sd over its runs, and each pair's difference of means with its exact
    permutation p over runs (uncorrected)."""
    out = {}
    for coast in COASTS.values():
        r = runs[runs.coast == coast]
        arms = {a: {k: {"mean": float(r[r.arm == a][k].mean()), "sd": float(r[r.arm == a][k].std(ddof=1))}
                    for k in measures} for a in r.arm.unique()}
        pairs = {}
        for a, b in PAIRS:
            x, z = r[r.arm == a], r[r.arm == b]
            if len(x) >= 2 and len(z) >= 2:
                pairs[f"{a} minus {b}"] = {k: {"diff": float(x[k].mean() - z[k].mean()),
                                               "p": seeds.permutation_p(x[k].to_numpy(), z[k].to_numpy())}
                                           for k in measures}
        out[coast] = {"arms": arms, "pairs": pairs}
    return out


def kelp_cells_by_stretch(cells, ref, ok, stretch):
    """Per stretch, on the cells every run scores: Kelpwatch's kelp cells and each run's cells called kelp."""
    lab = ok
    st = stretch.reindex(ref.index)
    out = {}
    for s in ("west", "middle", "east"):
        m = lab & (st == s)
        out[s] = {"kelpwatch": int((ref.label[m] == PRESENT).sum()),
                  "runs": [int((c.pred[m] == 1).sum()) for c in cells.values()]}
    return out


def figure(series, path):
    years = sorted(series)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6), sharex=True)
    for ax, s in zip(axes, ("west", "middle", "east")):
        kw = [series[y][s]["kelpwatch"] for y in years]
        runs = np.array([series[y][s]["runs"] for y in years], float)
        ax.axvspan(2013.5, 2016.5, color="0.9", lw=0)
        ax.fill_between(years, runs.min(1), runs.max(1), color="C0", alpha=0.25, lw=0)
        ax.plot(years, runs.mean(1), "o-", color="C0", ms=3, label="Landsat-only runs (mean, range)")
        ax.plot(years, kw, "s--", color="k", ms=3, label="Kelpwatch (canopy 20% or more)")
        ax.set_title(f"{s} stretch")
        ax.set_xlabel("year (April to June)")
    axes[0].set_ylabel("30 m cells with kelp")
    axes[0].legend(fontsize=8, loc="upper left")
    fig.text(0.5, -0.02, "Grey: 2014 to 2016 warm event. The runs never trained on 2013 to 2015 or 2025 to 2026, nor on"
             " the middle and east stretches.", ha="center", fontsize=8)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp landsat", description=__doc__.splitlines()[0])
    ap.add_argument("--naip", required=True, help="confidence_cells.csv of the first NAIP check")
    a = ap.parse_args(argv)
    out = C.OUTPUTS / "landsat"
    out.mkdir(parents=True, exist_ok=True)
    stretch = pd.read_csv(C.PROCESSED / "habitat_cells.csv").set_index("station").stretch

    # 2024: every run of every arm on the same cells.
    names = [n for runs in ARMS.values() for n in runs]
    arm_of = {n: a for a, runs in ARMS.items() for n in runs}
    cells, ref, ok = load(names, YEAR)
    print(f"{YEAR}: {len(names)} runs, cells scored in every run: {int(ok.sum()):,}")
    rows = [{"run": n, "arm": arm_of[n], "coast": coast, **scores(c, ok, role)}
            for n, c in cells.items() for role, coast in COASTS.items()]
    runs = pd.DataFrame(rows)
    runs.to_csv(out / "runs_2024.csv", index=False)
    table = arm_table(runs, MEASURES)
    d = table[DECISION["coast"]]["pairs"][f"{DECISION['arm']} minus {DECISION['against']}"][DECISION["measure"]]
    decision = {**DECISION, "diff": d["diff"], "p": d["p"], "alpha": ALPHA, "decision": decide(d["diff"], d["p"]),
                "runs": {k: ARMS[DECISION[k]] for k in ("arm", "against")}}
    print(f"Decision, far-coast AP, Sentinel-2 and Landsat minus Sentinel-2 only: {d['diff']:+.4f} "
          f"(exact permutation p {d['p']:.3f}): {decision['decision']}")

    # NAIP: the first check's labeled disagreements, the 2024 call of each run.
    naip = pd.read_csv(a.naip)
    right, called, n_clear = naip_right(cells, naip)
    assert n_clear == EXPECT_NAIP_CLEAR, f"{n_clear} clear NAIP labels, the first check had {EXPECT_NAIP_CLEAR}"
    share = pd.DataFrame({"run": list(right), "arm": [arm_of[n] for n in right],
                          "share": [v / n_clear for v in right.values()]})
    naip_out = {"clear": n_clear, "right": right, "called": called,
                "arms": {g: float(s.share.mean()) for g, s in share.groupby("arm")},
                "pairs": {f"{x} minus {z}": {"diff": float(share[share.arm == x].share.mean()
                                                           - share[share.arm == z].share.mean()),
                                             "p": seeds.permutation_p(share[share.arm == x].share.to_numpy(),
                                                                      share[share.arm == z].share.to_numpy())}
                          for x, z in PAIRS}}

    # The Landsat-only runs in every year; a year with a run unscored (its map failed the gate) is left out and listed.
    years, series, left_out = [], {}, {}
    for year in L8_YEARS:
        missing = [n for n in ARMS["l8"] if not (C.PROCESSED / "predictions" / f"{n}_{year}Q2_cells.csv").exists()]
        if missing:
            left_out[str(year)] = missing
            print(f"{year} left out: no cells file for {missing}")
            continue
        c_y, ref_y, ok_y = load(ARMS["l8"], year)
        series[year] = kelp_cells_by_stretch(c_y, ref_y, ok_y, stretch)
        years += [{"run": n, "year": year, "coast": coast, **scores(c, ok_y, role)}
                  for n, c in c_y.items() for role, coast in COASTS.items()]
    years = pd.DataFrame(years)
    years.to_csv(out / "years_l8.csv", index=False)
    by_year = {str(y): {coast: {k: {"mean": float(g[k].mean()), "sd": float(g[k].std(ddof=1))}
                                for k in ["cells", "kelp_cells", *YEAR_MEASURES]}
                        for coast, g in years[years.year == y].groupby("coast")}
               for y in series}
    figure(series, C.OUTPUTS / "figures" / "landsat_years.png")

    digest = {f: hashlib.sha256((C.ROOT / f).read_bytes()).hexdigest() for f in FILES}
    meta = {"plan": FILES[0], "files_sha256": digest, "year": YEAR, "cells_scored_2024": int(ok.sum())}
    res = {"meta": meta, "decision": decision, "arms_2024": table, "naip_2024": naip_out,
           "l8_by_year": by_year, "l8_years_left_out": left_out, "kelp_cells_by_stretch": {str(y): v for y, v in series.items()}}
    (out / "results.json").write_text(json.dumps(res, indent=1, allow_nan=True) + "\n")
    for coast in COASTS.values():
        print(f"\n{coast}: arm means (sd)")
        for arm, v in table[coast]["arms"].items():
            print(f"  {arm:8s} " + ", ".join(f"{k} {v[k]['mean']:.3f} ({v[k]['sd']:.3f})" for k in MEASURES))
        for pair, v in table[coast]["pairs"].items():
            print(f"  {pair:18s} " + ", ".join(f"{k} {v[k]['diff']:+.3f} (p {v[k]['p']:.3f})" for k in MEASURES))
    print(f"\nNAIP, share of the {n_clear} clear disagreements called as NAIP shows: "
          + ", ".join(f"{k} {v:.3f}" for k, v in naip_out["arms"].items()))
    print("\nLandsat-only runs by year (mean over runs): AP and own-confidence AUC")
    for y in series:
        print(f"  {y}: " + "; ".join(f"{coast} AP {v['ap']['mean']:.3f} AUC {v['auc_conf']['mean']:.3f} "
                                     f"({v['kelp_cells']['mean']:.0f} kelp cells)"
                                     for coast, v in by_year[str(y)].items()))
    print(f"\nwrote {out / 'results.json'}, runs_2024.csv, years_l8.csv and outputs/figures/landsat_years.png")
    return 0
