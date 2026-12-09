"""Landsat (protocols/landsat/prereg_landsat.md): does adding Landsat 8/9 to Sentinel-2 change how well OlmoEarth Tiny ranks kelp on the
far coast in 2024 Q2? Also reported, with no decision: every measure and arm on both test coasts, the NAIP
disagreements, and the Landsat-only runs in each year from 2013 to 2026. Amendment 3 (kelp/landsat_index.py) adds
question 4: with both sensors, does OlmoEarth rank kelp cells better than a simple index model given the same
Sentinel-2 and Landsat periods and the same training windows and labels (far coast, 2024 Q2, AP)? With its other lines.

Input:  data/processed/predictions/<run>_<year>Q2_cells.csv   python -m kelp score, for ls_<arm>_<seed> in 2024
                                                              (arms s2, s2l8, l8; seeds 0 to 4), ls_l8_<seed> in
                                                              2013 to 2026, and the base seeds ts_base_<seed> in 2024
        --naip confidence_cells.csv                            the first NAIP check (hand_labels_2024/confidence):
                                                              station and NAIP class of each labeled disagreement
        --first, --census, --first-labels, --labels           the 2024 census (amendment 2): the two chip jobs'
                                                              result folders and their label files
        --chips-2022, --labels-2022                            the 2022 census: its chip job's folder and labels
        --dataset (default $PROJ/rsl_landsat)                  the prediction and label_q2 windows, for the Landsat looks
        data/processed/predictions/<run>_2022Q2_cells.csv      amendment 2: ls_s2_*, ls_s2l8_*, ls_l8_*, ts_base_*
        data/processed/habitat_cells.csv                       the stretch of each cell
        studio_upload/kelp_labels_Q2.csv                       amendment 3: the labels of the label_q2 train windows
                                                              (the file cluster/make_windows.py made them from)
Output: outputs/landsat/results.json        the decision and every number the plan reports
        outputs/landsat/runs_2024.csv       per run and coast in 2024
        outputs/landsat/years_l8.csv        per Landsat-only run, year and coast
        outputs/landsat/years_idx_l8.csv    amendment 3: idx_l8 per year and coast
        outputs/landsat/index_cells_<year>.csv   amendment 3: each cell's index values, P and call per index arm
        outputs/figures/landsat_years.png   kelp cells per stretch and year, Landsat-only maps and Kelpwatch

    python -m kelp landsat --naip <confidence_cells.csv> --first <hand_labels_2024> --census <hand_labels_2024_census>
        --first-labels <labels_830c...csv> --labels <labels_9423...csv> --chips-2022 <hand_labels_2022>
        --labels-2022 <labels_7e6c...csv>
"""

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from kelp import config as C
from kelp import landsat_index as li
from kelp import seeds
from kelp.baseline import confidence as s21
from kelp.baseline import index as q1
from kelp.handlabels import census_estimate as ce
from kelp.handlabels import census_sample as cs
from kelp.handlabels import estimate as s24
from kelp.handlabels import naip2022_estimate as n22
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
# Amendment 2: the two NAIP censuses. Their counts, which the code asserts (protocols/landsat/prereg_landsat_amendment2_naip.md).
CENSUS_YEARS = (2024, 2022)
EXPECT_CENSUS = {2024: {"cells": 218, "clear": 158, "kelp": 138, "none": 20, "kelpwatch_only": 38,
                        "olmoearth_only": 180},
                 2022: {"cells": 166, "clear": 146, "kelp": 145, "none": 1, "kelpwatch_only": 135,
                        "olmoearth_only": 31}}
EXPECT_KEPT = {2024: 9926, 2022: 9816}
PARTS = ("kelpwatch_only", "olmoearth_only")
TESTED = ["matches", "kelpwatch_only_called_kelp", "olmoearth_only_called_kelp"]  # the counts that get a p
LANDSAT, LANDSAT_GROUPS = "landsat", 3
FILES = ("protocols/landsat/prereg_landsat.md", "protocols/landsat/prereg_landsat_amendment1_usgs.md",
         "protocols/landsat/prereg_landsat_amendment2_naip.md",
         "kelp/landsat.py", "kelp/seeds.py", "cluster/landsat_layer.json", "cluster/usgs_landsat_kelp.py",
         li.AMENDMENT, "kelp/landsat_index.py", "kelp/baseline/index.py")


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
    Kelpwatch, not accuracy. Stops if the difference or its p has no value (a run with no AP, as on a coast with no
    kelp cells): the plan gives no rule for that, and an empty comparison is not "no clear difference"."""
    if not (np.isfinite(diff) and np.isfinite(p)):
        raise SystemExit("the decision's difference or p has no value (a run has no AP): the plan gives no rule for "
                         "that, so it needs an amendment first")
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


def census_cells(year, a):
    """One NAIP census (amendment 2): every disagreement of the year's kept cells once, with its station, part
    (kelpwatch_only or olmoearth_only, from the key) and NAIP class ("1" Kelp, "0" No kelp, "?" Little kelp or Can't
    tell), and the kept cells with Kelpwatch's call. Decoys and repeats are left out, so a repeat's first label
    stands."""
    if year == 2024:
        first, census = Path(a.first), Path(a.census)
        _, ref, k, olm, kw, *_ = cs.population(first)
        pairs = [(first, a.first_labels), (census, a.labels)]
    else:
        chips = Path(a.chips_2022)
        _, ref, k, olm, kw, *_ = n22.population(chips)
        pairs = [(chips, a.labels_2022)]
    keys = []
    for job, labels in pairs:
        lab, _ = ce.read_labels(job / "blind", Path(labels))
        keys.append(pd.read_csv(job / "key" / "key.csv").merge(lab[["id", "label"]], on="id", how="left",
                                                                validate="one_to_one"))
    pop = pd.concat([kk[kk.stratum == "disagree"] for kk in keys], ignore_index=True)
    pos = {s: i for i, s in enumerate(ref.index)}
    r = np.array([pos[s] for s in pop.station])
    assert pop.station.is_unique and pop.label.notna().all(), f"{year}: a census cell twice or unlabeled"
    assert (pop.olmoearth.to_numpy() == olm[r]).all() and (pop.kelpwatch.to_numpy() == kw[r]).all(), \
        f"{year}: a key's classes differ from the maps"
    assert sorted(r.tolist()) == sorted(k[olm[k] != kw[k]].tolist()), \
        f"{year}: the census is not every disagreement once"
    pop["naip"] = pop.label.map(s24.REF)
    pop["part"] = np.where(pop.kelpwatch.to_numpy() == 1, "kelpwatch_only", "olmoearth_only")
    got = {"cells": len(pop), "clear": int(pop.naip.isin(["1", "0"]).sum()), "kelp": int((pop.naip == "1").sum()),
           "none": int((pop.naip == "0").sum()), **{p: int((pop.part == p).sum()) for p in PARTS}}
    assert got == EXPECT_CENSUS[year], f"{year} census: {got}, amendment 2 says {EXPECT_CENSUS[year]}"
    assert len(k) == EXPECT_KEPT[year], f"{year}: {len(k)} kept cells, not {EXPECT_KEPT[year]}"
    kept = pd.DataFrame({"kelpwatch": kw[k].astype(float)}, index=ref.index[k])
    return pop[["station", "part", "naip"]].reset_index(drop=True), kept


def calls_of(names, year, stations):
    """Each run's call on the stations (1, 0, or NaN where the run has no call), or the runs with no cells file."""
    pred = C.PROCESSED / "predictions"
    missing = [n for n in names if not (pred / f"{n}_{year}Q2_cells.csv").exists()]
    if missing:
        return None, missing
    return pd.DataFrame({n: pd.read_csv(pred / f"{n}_{year}Q2_cells.csv").set_index("station").pred
                        .reindex(stations).to_numpy(float) for n in names}, index=stations), []


def vote(calls):
    """An arm's 3-of-5 call, as amendment 2 words it and as the OlmoEarth map was made: kelp where at least 3 runs
    call kelp, none everywhere else (a run with no call counts as not calling kelp)."""
    return np.where((np.asarray(calls, float) == 1).sum(1) >= 3, 1.0, 0.0)


def census_counts(call, pop):
    """One call (a run's or an arm's 3-of-5) on a census: cells with a call; matches on the cells labeled Kelp or No
    kelp; and per part the cells called kelp and their NAIP classes. A cell with no call counts as not matching and
    not kelp."""
    call, naip, part = np.asarray(call, float), pop.naip.to_numpy(), pop.part.to_numpy()
    clear = np.isin(naip, ["1", "0"])
    out = {"with_call": int((~np.isnan(call)).sum()),
           "matches": int((clear & (call == (naip == "1").astype(float))).sum())}
    for p in PARTS:
        kelp = (part == p) & (call == 1)
        out.update({f"{p}_cells": int((part == p).sum()), f"{p}_called_kelp": int(kelp.sum()),
                    f"{p}_naip_kelp": int((kelp & (naip == "1")).sum()),
                    f"{p}_naip_none": int((kelp & (naip == "0")).sum()),
                    f"{p}_naip_unsure": int((kelp & (naip == "?")).sum())})
    return out


def census_lines(year, pop, kept):
    """Amendment 2's lines for one census: per arm, each run, the mean over runs and the 3-of-5 call; the pairs'
    exact permutation p on the tested counts; and how much of each arm's own disagreement with Kelpwatch the census
    labels. An arm with a run that has no cells file for the year is left out and listed."""
    out = {"arms": {}, "left_out": {}, "pairs": {}, "coverage": {}}
    per_run = {}
    labeled = kept.index.isin(pop.station)
    for arm, names in ARMS.items():
        calls, missing = calls_of(names, year, kept.index)
        if calls is None:
            out["left_out"][arm] = missing
            continue
        sub = calls.loc[pop.station]
        runs = {n: census_counts(sub[n], pop) for n in names}
        v = vote(calls.to_numpy())
        per_run[arm] = pd.DataFrame.from_dict(runs, orient="index")
        out["arms"][arm] = {"runs": runs, "mean": {c: float(x) for c, x in per_run[arm].mean().items()},
                            "vote": census_counts(pd.Series(v, index=kept.index).loc[pop.station], pop)}
        differ = v != kept.kelpwatch.to_numpy()
        out["coverage"][arm] = {"kept": len(kept), "a_run_without_call": int(calls.isna().any(axis=1).sum()),
                                "differ": int(differ.sum()),
                                "not_labeled": int((differ & ~labeled).sum())}
    for x, z in PAIRS:
        if x in per_run and z in per_run:
            out["pairs"][f"{x} minus {z}"] = {
                c: {"diff": float(per_run[x][c].mean() - per_run[z][c].mean()),
                    "p": seeds.permutation_p(per_run[x][c].to_numpy(float), per_run[z][c].to_numpy(float))}
                for c in TESTED}
    return out


def finished(w):
    """A window's finished Landsat periods (0 to 3): its layers/landsat[.g]/completed markers."""
    return sum((w / "layers" / (LANDSAT if g == 0 else f"{LANDSAT}.{g}") / "completed").exists()
               for g in range(LANDSAT_GROUPS))


def landsat_looks(dataset, year):
    """The year's prediction windows by number of finished Landsat periods (0 to 3), or None without the group."""
    root = Path(dataset) / "windows" / f"predict_{year}"
    if not root.is_dir():
        return None
    n = Counter(finished(w) for w in root.iterdir() if w.is_dir())
    return {str(i): n.get(i, 0) for i in range(LANDSAT_GROUPS + 1)}


def training_looks(dataset):
    """The plan's gate counts, reported with the results: the label_q2 windows by split tag (train, val, test) and
    number of finished Landsat periods (0 to 3), or None without the group."""
    root = Path(dataset) / "windows" / "label_q2"
    if not root.is_dir():
        return None
    n = Counter((json.loads((w / "metadata.json").read_text()).get("options", {}).get("split", ""), finished(w))
                for w in root.iterdir() if w.is_dir())
    return {s: {str(i): n.get((s, i), 0) for i in range(LANDSAT_GROUPS + 1)} for s in sorted({s for s, _ in n})}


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


def index_values(dataset, year, ref, cache, s2=True):
    """Amendment 3's cell values of a year on the cells of ref, read once per year: (table, Landsat windows read)."""
    if year not in cache:
        cache[year] = li.cell_values(dataset, year, ref, s2=s2)
    return cache[year]


def rule_counts(rules, arms, ok, ref):
    """How many scored cells each of amendment 3's P rules sets, per arm, in all and per coast."""
    out = {"all": li.rule_counts(rules, arms, ok)}
    for role, coast in COASTS.items():
        out[coast] = li.rule_counts(rules, arms, ok & (ref.role == role).to_numpy())
    return out


def write_index_cells(path, vals, P, fits):
    t = vals.copy()
    for arm, p in P.items():
        t[f"p_{arm}"], t[f"call_{arm}"] = p, (p >= fits[arm]["cutoff"]).astype(int)
    t.to_csv(path)


def index_pairs(cells, ref, ok, P):
    """Amendment 3's AP pairs per coast, each with the 95% interval over resampled along-shore runs (Q1's units,
    run_groups and segment_ci): each OlmoEarth arm's mean minus its index arm, with each run's own difference;
    idx_s2l8 minus idx_s2; and the difference of the two Landsat gains."""
    u = q1.units(ref)
    out = {}
    for role, coast in COASTS.items():
        m = ok & (ref.role == role).to_numpy()
        y = (ref.label[m] == PRESENT).to_numpy()
        groups = q1.run_groups(u[m])
        s = {n: cells[n].prob[m].to_numpy(float) for arm in li.RUN_ARM.values() for n in ARMS[arm]}
        p = {k: v[m] for k, v in P.items()}

        def mean_ap(arm, i):
            return float(np.mean([li.ap(s[n][i], y[i]) for n in ARMS[arm]]))

        def line(stat, **extra):
            est, lo, hi, nan = li.segment_ci_counted(stat, groups)
            return {"diff": est, "ci": [lo, hi], "resamples_no_value": nan, **extra}

        lines = {}
        for idx, arm in li.RUN_ARM.items():
            idx_ap = li.ap(p[idx], y)
            run_ap = {n: li.ap(s[n], y) for n in ARMS[arm]}
            lines[f"ls_{arm} minus {idx}"] = line(lambda i, arm=arm, idx=idx: mean_ap(arm, i) - li.ap(p[idx][i], y[i]),
                                                  run_ap=run_ap, index_ap=idx_ap,
                                                  runs={n: v - idx_ap for n, v in run_ap.items()})
        lines["idx_s2l8 minus idx_s2"] = line(lambda i: li.ap(p["idx_s2l8"][i], y[i]) - li.ap(p["idx_s2"][i], y[i]))
        lines["ls_s2l8 gain minus idx_s2l8 gain"] = line(
            lambda i: (mean_ap("s2l8", i) - mean_ap("s2", i)) - (li.ap(p["idx_s2l8"][i], y[i]) - li.ap(p["idx_s2"][i], y[i])))
        out[coast] = {"along_shore_runs": len(groups), "pairs": lines}
    return out


def q1_check(vals, ref):
    """The recomputed 2024 Sentinel-2 values against Q1's saved files (job 1658231), on the cells with a value."""
    out = {}
    for k in ("kd", "ndvi"):
        f = C.PROCESSED / "predictions" / f"index_{k}_2024Q2_cells.csv"
        if not f.exists():
            out[k] = None
            continue
        old = pd.read_csv(f).set_index("station")[k].reindex(ref.index).to_numpy(float)
        new = vals[k].to_numpy(float)
        same = (np.isnan(old) & np.isnan(new)) | np.isclose(old, new, rtol=0, atol=1e-12)  # -inf equals -inf
        out[k] = {"cells": len(new), "equal": int(same.sum()), "q1_nan": int(np.isnan(old).sum()),
                  "q1_minus_inf": int(np.isneginf(old).sum())}
    return out


def amendment3(a, cells, ref, ok, decision, census, pops, out):
    """Amendment 3's lines: the three index fits on the label_q2 train windows, question 4's decision, the other pairs
    and the Landsat gains, every measure of the index arms in 2024, their census lines and the wording of both
    decisions. Returns the lines, the fits and the cell values read (per year)."""
    train_sha = hashlib.sha256(Path(li.TRAIN_LABELS).read_bytes()).hexdigest()
    assert train_sha == li.TRAIN_LABELS_SHA256, f"{li.TRAIN_LABELS}: not the label file the training windows came from"
    train = li.training_cells(a.dataset)
    fits = {arm: li.fit(train, arm) for arm in li.FEATURES}
    cache = {}
    for year in (YEAR, *CENSUS_YEARS):
        index_values(a.dataset, year, ref, cache, s2=True)
    vals, _ = cache[YEAR]
    P, rules = li.arm_p(vals, fits)
    write_index_cells(out / f"index_cells_{YEAR}.csv", vals, P, fits)
    runs = {arm: li.as_run(ref, P[arm], fits[arm]["cutoff"]) for arm in li.FEATURES}
    measures = {arm: {coast: scores(c, ok, role) for role, coast in COASTS.items()} for arm, c in runs.items()}
    pairs = index_pairs(cells, ref, ok, P)
    q4 = pairs[DECISION["coast"]]["pairs"]["ls_s2l8 minus idx_s2l8"]
    decision4 = {"coast": DECISION["coast"], "measure": "ap", "arm": "s2l8", "against": "idx_s2l8", "diff": q4["diff"],
                 "ci": q4["ci"], "resamples_no_value": q4["resamples_no_value"], "run_ap": q4["run_ap"],
                 "index_ap": q4["index_ap"],
                 "decision": li.decide4(q4["ci"][0], q4["ci"][1], list(q4["run_ap"].values()), q4["index_ap"])}

    idx_census, census_rules = {}, {}
    for year, (pop, _) in pops.items():
        assert pop.station.isin(ref.index).all(), f"{year}: a census cell is not among the cells"
        v, _ = cache[year]
        Py, rules_y = li.arm_p(v, fits, arms=("idx_s2", "idx_s2l8"))
        census_rules[str(year)] = li.rule_counts(rules_y, ("idx_s2", "idx_s2l8"), ref.index.isin(pop.station))
        if year != YEAR:
            Pl8, _ = li.arm_p(v, fits, arms=("idx_l8",))
            write_index_cells(out / f"index_cells_{year}.csv", v, {**Py, **Pl8}, fits)
        rows = {}
        for idx in ("idx_s2", "idx_s2l8"):
            call = pd.Series((Py[idx] >= fits[idx]["cutoff"]).astype(float), index=ref.index).loc[pop.station]
            got = census_counts(call.to_numpy(), pop)
            arm = census[str(year)]["arms"].get(li.RUN_ARM[idx])
            rows[idx] = {"counts": got, "runs_range": None if arm is None else
                         {k: [min(r[k] for r in arm["runs"].values()), max(r[k] for r in arm["runs"].values())]
                          for k in got}}
        idx_census[str(year)] = rows

    def used(arms):
        left = [y for y in CENSUS_YEARS if any(x in census[str(y)]["left_out"] for x in arms)]
        return [y for y in CENSUS_YEARS if y not in left], (left[0] if left else None)

    years1, alone1 = used(("s2l8", "s2"))
    years4, alone4 = used(("s2l8",))
    pair = {y: census[str(y)]["pairs"]["s2l8 minus s2"]["matches"] for y in years1}
    wording = {
        "question_1": li.describe_q1(decision["decision"], {y: (v["diff"], v["p"]) for y, v in pair.items()}, alone1),
        "question_4": li.describe_q4(decision4["decision"],
                                     {y: ([r["matches"] for r in census[str(y)]["arms"]["s2l8"]["runs"].values()],
                                          idx_census[str(y)]["idx_s2l8"]["counts"]["matches"]) for y in years4},
                                     alone4)}
    lines = {"training": {"labels": str(li.TRAIN_LABELS.relative_to(C.ROOT)), "labels_sha256": train_sha,
                          "windows": int(train.window.nunique()), "cells": len(train),
                          "kelp_cells": int((train.label == PRESENT).sum()),
                          "with_landsat": int(np.isfinite(train.l8_ndvi).sum()),
                          "with_sentinel2": int((np.isfinite(train.kd) & np.isfinite(train.ndvi)).sum())},
             "fits": fits, "decision_4": decision4, "pairs": pairs, "measures_2024": measures,
             "p_rules_2024": rule_counts(rules, tuple(li.FEATURES), ok, ref), "p_rules_census": census_rules,
             "census": idx_census, "wording": wording, "q1_values_2024": q1_check(vals, ref)}
    return lines, fits, cache


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp landsat", description=__doc__.splitlines()[0])
    ap.add_argument("--naip", required=True, help="confidence_cells.csv of the first NAIP check")
    ap.add_argument("--first", required=True, help="the first 2024 chip job's results (hand_labels_2024)")
    ap.add_argument("--census", required=True, help="the 2024 census chip job's results (hand_labels_2024_census)")
    ap.add_argument("--first-labels", required=True, help="hand_labels/labels_830c1342a72bfe59.csv")
    ap.add_argument("--labels", required=True, help="hand_labels/census/labels_94231a9bf0fdcbbb.csv")
    ap.add_argument("--chips-2022", required=True, help="the 2022 chip job's results (hand_labels_2022)")
    ap.add_argument("--labels-2022", required=True, help="hand_labels/naip2022/labels_7e6cda86e4f79144.csv")
    proj = os.environ.get("PROJ")
    ap.add_argument("--dataset", default=os.path.join(proj, "rsl_landsat") if proj else None,
                    help="the dataset with the prediction windows (default $PROJ/rsl_landsat)")
    a = ap.parse_args(argv)
    if a.dataset is None:
        raise SystemExit("set $PROJ (cluster/env.sh) or pass --dataset: the Landsat looks need the prediction windows")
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

    # Amendment 2: both NAIP censuses, each scored with the calls of its own year, and the Landsat looks.
    census, pops = {}, {}
    for year in CENSUS_YEARS:
        pop, kept = census_cells(year, a)
        census[str(year)] = census_lines(year, pop, kept)
        pops[year] = (pop, kept)
    looks = {str(y): landsat_looks(a.dataset, y) for y in CENSUS_YEARS}

    # Amendment 3: the index arms, question 4 and its lines.
    index, fits, cache = amendment3(a, cells, ref, ok, decision, census, pops, out)
    d4 = index["decision_4"]
    print(f"Question 4, far-coast AP, ls_s2l8 mean minus idx_s2l8: {d4['diff']:+.4f} (95% {d4['ci'][0]:+.4f} to "
          f"{d4['ci'][1]:+.4f}; resamples with no value {d4['resamples_no_value']}): {d4['decision']}")
    train_looks = training_looks(a.dataset)
    label_files = {f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
                   for f in (a.first_labels, a.labels, a.labels_2022)}

    # The Landsat-only runs in every year; a year with a run unscored (its map failed the gate) is left out and listed.
    years, series, left_out = [], {}, {}
    idx_years, idx_rules = [], {}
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
        # Amendment 3: idx_l8 on the same cells, with the one fit and cutoff.
        assert ref_y.index.equals(ref.index) and np.array_equal(ref_y[["x", "y"]].to_numpy(), ref[["x", "y"]].to_numpy()), \
            f"{year}: the cells differ from 2024's"
        v_y, _ = index_values(a.dataset, year, ref, cache, s2=False)
        P_y, rules_y = li.arm_p(v_y, fits, arms=("idx_l8",))
        if year not in (YEAR, *CENSUS_YEARS):
            write_index_cells(out / f"index_cells_{year}.csv", v_y, P_y, fits)
        run_y = li.as_run(ref_y, P_y["idx_l8"], fits["idx_l8"]["cutoff"])
        idx_years += [{"run": "idx_l8", "year": year, "coast": coast, **scores(run_y, ok_y, role)}
                      for role, coast in COASTS.items()]
        idx_rules[str(year)] = rule_counts(rules_y, ("idx_l8",), ok_y, ref_y)
    years = pd.DataFrame(years)
    years.to_csv(out / "years_l8.csv", index=False)
    by_year = {str(y): {coast: {k: {"mean": float(g[k].mean()), "sd": float(g[k].std(ddof=1))}
                                for k in ["cells", "kelp_cells", *YEAR_MEASURES]}
                        for coast, g in years[years.year == y].groupby("coast")}
               for y in series}
    idx_years = pd.DataFrame(idx_years)
    idx_years.to_csv(out / "years_idx_l8.csv", index=False)
    index["idx_l8_by_year"] = {str(y): {r.coast: {k: float(getattr(r, k)) for k in ["cells", "kelp_cells", *YEAR_MEASURES]}
                                        for r in idx_years[idx_years.year == y].itertuples()} for y in series}
    index["idx_l8_p_rules"] = idx_rules
    index["landsat_windows_read"] = {str(y): c[1] for y, c in sorted(cache.items())}
    figure(series, C.OUTPUTS / "figures" / "landsat_years.png")

    digest = {f: hashlib.sha256((C.ROOT / f).read_bytes()).hexdigest() for f in FILES}
    meta = {"plan": FILES[0], "files_sha256": digest, "year": YEAR, "cells_scored_2024": int(ok.sum()),
            "census_labels_sha256": label_files}
    res = {"meta": meta, "decision": decision, "arms_2024": table, "naip_2024": naip_out,
           "naip_census": census, "landsat_looks": looks, "landsat_looks_label_q2": train_looks,
           "l8_by_year": by_year, "l8_years_left_out": left_out, "kelp_cells_by_stretch": {str(y): v for y, v in series.items()},
           "index_amendment3": index}
    (out / "results.json").write_text(json.dumps(res, indent=1, allow_nan=True) + "\n")
    for coast in COASTS.values():
        print(f"\n{coast}: arm means (sd)")
        for arm, v in table[coast]["arms"].items():
            print(f"  {arm:8s} " + ", ".join(f"{k} {v[k]['mean']:.3f} ({v[k]['sd']:.3f})" for k in MEASURES))
        for pair, v in table[coast]["pairs"].items():
            print(f"  {pair:18s} " + ", ".join(f"{k} {v[k]['diff']:+.3f} (p {v[k]['p']:.3f})" for k in MEASURES))
    print(f"\nNAIP, share of the {n_clear} clear disagreements called as NAIP shows: "
          + ", ".join(f"{k} {v:.3f}" for k, v in naip_out["arms"].items()))
    for year, c in census.items():
        n_clear = EXPECT_CENSUS[int(year)]["clear"]
        print(f"\nNAIP census {year} ({EXPECT_CENSUS[int(year)]['cells']} cells, {n_clear} Kelp or No kelp); "
              f"left out: {c['left_out'] or 'none'}")
        for arm, v in c["arms"].items():
            m, vt = v["mean"], v["vote"]
            print(f"  {arm:8s} matches {m['matches']:.1f} (3 of 5: {vt['matches']}); called kelp, only Kelpwatch "
                  f"kelp {m['kelpwatch_only_called_kelp']:.1f} of {vt['kelpwatch_only_cells']} (3 of 5: "
                  f"{vt['kelpwatch_only_called_kelp']}, NAIP Kelp {vt['kelpwatch_only_naip_kelp']}); only OlmoEarth "
                  f"kelp {m['olmoearth_only_called_kelp']:.1f} of {vt['olmoearth_only_cells']} (3 of 5: "
                  f"{vt['olmoearth_only_called_kelp']}, NAIP Kelp {vt['olmoearth_only_naip_kelp']}, No kelp "
                  f"{vt['olmoearth_only_naip_none']}); own disagreements not labeled "
                  f"{c['coverage'][arm]['not_labeled']} of {c['coverage'][arm]['differ']}")
        for pair, v in c["pairs"].items():
            print(f"  {pair:18s} " + ", ".join(f"{k} {v[k]['diff']:+.1f} (p {v[k]['p']:.3f})" for k in TESTED))
    tr = index["training"]
    print(f"\nAmendment 3: {tr['cells']:,} training cells in {tr['windows']} windows ({tr['kelp_cells']:,} kelp; "
          f"{tr['with_sentinel2']:,} with Sentinel-2 values, {tr['with_landsat']:,} with a Landsat value)")
    for arm, f in index["fits"].items():
        print(f"  {arm:9s} {f['cells']:,} cells ({f['left_out']:,} left out), coefficients "
              f"{dict(zip(f['features'], [round(c, 3) for c in f['coef']]))}, intercept {f['intercept']:.3f}, "
              f"{f['n_iter']} iterations; cutoff {f['cutoff']:.4f} (training F1 {f['train_f1']:.3f})")
    for coast, v in index["pairs"].items():
        print(f"  {coast} ({v['along_shore_runs']} along-shore runs), AP:")
        for pair, x in v["pairs"].items():
            print(f"    {pair:34s} {x['diff']:+.4f} (95% {x['ci'][0]:+.4f} to {x['ci'][1]:+.4f}, "
                  f"{x['resamples_no_value']} resamples with no value)")
    for year, c in index["census"].items():
        for arm, x in c.items():
            print(f"  census {year} {arm}: matches {x['counts']['matches']} (runs {x['runs_range']['matches'] if x['runs_range'] else 'left out'})")
    for q, w in index["wording"].items():
        print(f"  {q}: {w['described_as']}" + (f"; {'; '.join(w['notes'])}" if w["notes"] else ""))
    print(f"  Q1's 2024 Sentinel-2 values recomputed: {index['q1_values_2024']}")
    print(f"\nPrediction windows by finished Landsat periods: {looks}")
    print(f"Training, validation and test windows (label_q2) by split and finished Landsat periods: {train_looks}")
    print("\nLandsat-only runs by year (mean over runs): AP and own-confidence AUC")
    for y in series:
        print(f"  {y}: " + "; ".join(f"{coast} AP {v['ap']['mean']:.3f} AUC {v['auc_conf']['mean']:.3f} "
                                     f"({v['kelp_cells']['mean']:.0f} kelp cells)"
                                     for coast, v in by_year[str(y)].items()))
    print(f"\nwrote {out / 'results.json'}, runs_2024.csv, years_l8.csv, years_idx_l8.csv, index_cells_<year>.csv and "
          "outputs/figures/landsat_years.png")
    return 0
