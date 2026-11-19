"""Figures for the brainstorm document's October 31 update: one figure per claim, drawn from the per-cell predictions
and the summary tables of scripts 08, 16 and 18 and cluster/outside_habitat.py.

Input:  data/processed/predictions/<name>_<year>Q2_cells.csv   per-cell output of script 08: Studio's four models,
                                                                studio_tiny (Studio's first model's weights run in our
                                                                pipeline) and the ts_<arm>_<seed> runs
        outputs/threshold_transfer_2024Q2.csv, outputs/threshold_transfer_local_2024Q2.csv   script 16, Studio models
        outputs/seed_runs_ts_<year>Q2.csv                          script 18 (2025 and 2026: base seeds only)
        --outside: two cluster/outside_habitat.py CSVs (studio_tiny, ts_base_0), from $PROJ/results/<run>/outputs
        --canopy: data/processed/canopy_by_stretch.csv               script 02, Kelpwatch canopy km2 per stretch and quarter
        --planet: outputs/planet_vs_kelpwatch.csv                     script 04, Planet September against Kelpwatch Q3
Output: outputs/figures/brainstorm_threshold.png    F1 against the prob threshold for Studio's first model, and
                                                     far-coast F1 of Studio's four models with the threshold set four ways
        outputs/figures/brainstorm_models.png       far-coast F1 by training labels, and precision against recall; kelp
                                                     called in open water is printed for the caption
        outputs/figures/brainstorm_confidence.png   our five base seeds checking cells least confident first or highest
                                                     P(kelp) first (the measured version of the document's Figure 4
                                                     sketch): mean share of errors found, the share in the first 10% of
                                                     cells, and the AUC of confidence for the errors, whole coasts and
                                                     far-coast thin kelp (also Studio's); 95% cluster-bootstrap intervals
                                                     over along-shore runs (scipy.stats.bootstrap, percentile, as script 17)
        outputs/figures/brainstorm_years.png        F1 and precision of the base seeds by year, and the area of
                                                     Kelpwatch's kelp cells against the area the models call, same cells
        outputs/figures/brainstorm_history.png      Kelpwatch April to June canopy by coast, 1984 to 2026
        outputs/figures/brainstorm_planet.png       30 m cells where Planet (September) and Kelpwatch (July to September)
                                                     call kelp, by year, 2017 to 2024
SciencePlots' "science" style without LaTeX, grey scale and a serif font; AUC from scikit-learn. Measures as in
scripts 16 to 18: a cell's call is
pred (kelp_frac >= 0.5), prob is its mean P(kelp), an error is a call that disagrees with Kelpwatch, thin kelp is a
kelp cell with 20 to 40% canopy (script 17). The numbers behind each figure are printed, so the log can be checked
against the document.
"""

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import scienceplots  # noqa: F401  registers the "science" styles
from scipy import stats
from sklearn.metrics import roc_auc_score

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullLocator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT

STUDIO = {"tiny_q2_p4_fix": "First model", "q2c_base_rerun": "Rerun, same labels",
          "q2c_seen100": "+ west-coast pool", "q2c_unseen100": "+ middle-coast pool"}
STUDIO_ARM = {"base": ["tiny_q2_p4_fix", "q2c_base_rerun"], "seen": ["q2c_seen100"], "unseen": ["q2c_unseen100"]}
BRIDGE = "studio_tiny"  # Studio's first model's weights, run in our pipeline
BASE = [f"ts_base_{i}" for i in range(5)]
ARMS = {"base": "Base labels", "seen": "+ west-coast pool", "unseen": "+ middle-coast pool"}
COASTS = {"test_unseen": "Middle coast", "test_far": "Far coast"}
YEARS = [2024, 2025, 2026]
CELL_KM2 = C.PIXEL_M ** 2 / 1e6
FIG = C.OUTPUTS / "figures"
N_BOOT, SEED = 1000, 0  # Figure 10's intervals, as in script 17
plt.style.use(["science", "no-latex"])
plt.rcParams.update({"font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
                     "font.size": 12, "legend.fontsize": 10, "savefig.dpi": 200,  # sizes for a 6.5 in page width
                     "xtick.major.pad": 6, "ytick.major.pad": 6,  # the two 0.0 labels at an origin no longer touch
                     # Every figure is 9 in wide with constrained layout and saved uncropped, so text prints at one
                     # size in the document (the science style crops to the drawing, which varies by figure).
                     "savefig.bbox": "standard"})


def cells(name, year=2024):
    path = C.PROCESSED / "predictions" / f"{name}_{year}Q2_cells.csv"
    if not path.exists():
        raise SystemExit(f"missing {path}; run script 08 for {name} first")
    return pd.read_csv(path).set_index("station")


def scored(cs):
    """One scored set for every model, as in scripts 17 and 18."""
    ref = next(iter(cs.values()))
    for n, c in cs.items():
        assert c.index.equals(ref.index) and c.label.equals(ref.label) and c.role.equals(ref.role), f"{n}: cells differ"
    return ref.label.isin([PRESENT, ABSENT]) & np.logical_and.reduce([c.pred.notna() & c.prob.notna()
                                                                      for c in cs.values()])


def auc(score, err):
    """ROC AUC of score for the errors (scikit-learn; equal to script 17's Mann-Whitney with ties half); NaN without
    both errors and non-errors."""
    return roc_auc_score(err, score) if 0 < err.sum() < len(err) else np.nan


def found_curve(order_key, err):
    """Share of errors found after checking the first k cells, highest order_key first (k = 0 .. n)."""
    o = np.argsort(-order_key, kind="stable")
    f = np.r_[0, np.cumsum(err[o])] / err.sum() if err.any() else np.full(len(o) + 1, np.nan)
    return np.arange(len(o) + 1) / len(o), f


def caught(order_key, err):
    """Share of the errors in the first 10% of cells (k = ceil(0.1 n)), highest order_key first: found_curve at 10%."""
    k = int(np.ceil(0.1 * len(order_key)))
    return err[np.argsort(-order_key, kind="stable")[:k]].sum() / err.sum() if err.any() else np.nan


def units(c):
    """Each cell's along-shore run (RUN_BLOCKS block columns within a stretch), the resampling unit of script 17."""
    bx = pd.to_numeric(c.block_id.astype(str).str.split("_").str[0], errors="coerce")
    return (c.stretch.astype(str) + "_"
            + ((bx - bx.groupby(c.stretch).transform("min")) // C.RUN_BLOCKS).astype("Int64").astype(str)).to_numpy()


def run_groups(u):
    """Positions of each along-shore run's cells, for the runs u of one set of cells."""
    _, inv = np.unique(u, return_inverse=True)
    return [np.flatnonzero(inv == j) for j in range(inv.max() + 1)]


def segment_ci(stat, groups):
    """Estimate, 95% interval and number of dropped resamples of stat (a function of cell positions) over N_BOOT
    resamples of the runs in groups: a cluster bootstrap with scipy.stats.bootstrap, percentile method. Resamples where
    stat is undefined (NaN) are left out of the percentiles, as in script 17. The fixed rng draws the same resamples in
    every call on the same runs."""
    r = stats.bootstrap((np.arange(len(groups)),), lambda s: stat(np.concatenate([groups[j] for j in s.astype(int)])),
                        vectorized=False, n_resamples=N_BOOT, method="percentile", rng=np.random.default_rng(SEED))
    dist = r.bootstrap_distribution
    lo, hi = np.nanpercentile(dist, [2.5, 97.5])
    dropped = int(np.isnan(dist).sum())
    assert dropped or np.allclose([lo, hi], r.confidence_interval), "percentiles differ from scipy's interval"
    return stat(np.arange(sum(map(len, groups)))), lo, hi, dropped


def categorical(ax, axis):
    """No minor ticks on an axis of categories (the science style turns them on)."""
    getattr(ax, f"{axis}axis").set_minor_locator(NullLocator())


def intervals(ax, rows):
    """Interval plot in the style of rliable (Agarwal et al. 2021): per row (label, segment_ci result, shade), a bar
    from the low to the high end of the interval and a tick at the estimate, top to bottom."""
    for i, (lab, (est, lo, hi, _), fc) in enumerate(rows):
        ax.barh(i, hi - lo, left=lo, height=0.6, color=fc, alpha=0.5, lw=0)
        ax.plot([est, est], [i - 0.3, i + 0.3], color="0.0", lw=1)  # thin, so short intervals still show
    ax.set(yticks=range(len(rows)), yticklabels=[r[0] for r in rows], ylim=(len(rows) - 0.5, -0.5),
           xlim=(-0.03, 1.03))  # room for ticks at 0 and 1
    ax.tick_params(axis="y", labelsize=10)
    categorical(ax, "y")


def open_water(path, name):
    rows = pd.read_csv(path)
    v = rows.loc[rows["map"] == f"{name}_2024Q2", "open water_km2"]
    assert len(v) == 1, f"{path}: expected one row for {name}_2024Q2"
    return float(v.iloc[0])


def fig_threshold(tt, tl):
    c = cells("tiny_q2_p4_fix")
    ok = scored({"tiny_q2_p4_fix": c})
    row = tt[tt.model == "tiny_q2_p4_fix"].set_index("target")
    t = np.linspace(0.005, 0.995, 199)
    # Constrained layout: room for (b)'s model names, and one legend row under both panels instead of white space.
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 4.6), layout="constrained", gridspec_kw={"width_ratios": [1, 1.2]})
    for g, ls in [("test_unseen", "-"), ("test_far", "--")]:
        m = ok & (c.role == g)
        s, y = c.prob[m].to_numpy(float), (c.label[m] == PRESENT).to_numpy()
        a.plot(t, [2 * (y & (s >= v)).sum() / ((s >= v).sum() + y.sum()) for v in t], color="0.1", ls=ls, lw=1.6,
               label=COASTS[g])
        a.plot(row.loc[g, "t_best"], row.loc[g, "f1_best"], "o", color="0.1", ms=5,
               label="Best (upper limit)" if g == "test_far" else None)
        print(f"threshold, first model, {g}: t_best {row.loc[g, 't_best']:.3f}, F1 {row.loc[g, 'f1_best']:.3f}")
    tv = row.loc["test_far", "t_val"]
    a.axvline(tv, color="0.45", lw=1, ls=":")
    a.text(tv + 0.02, 0.74, f"validation\nthreshold ({tv:.2f})", color="0.3", fontsize=10, va="top")
    a.set(xlabel="Threshold on P(kelp)", ylabel="F1", xlim=(0, 1), ylim=(0, 1), title="(a) Studio's first model")
    a.legend(loc="lower left", bbox_to_anchor=(0.03, 0.02), fontsize=10, frameon=True, facecolor="white",
             edgecolor="none", framealpha=1)  # white box: the validation line runs behind it

    far = tt[tt.target == "test_far"].set_index("model")
    mid = tt[tt.target == "test_unseen"].set_index("model")
    loc = tl[(tl.target == "test_far") & (tl.k_runs == 2)].set_index("model")
    for i, n in enumerate(STUDIO):
        pts = [("Own call", "o", "white", far.f1_as_called[n], i),
               ("Middle-coast threshold", "s", "0.65", far.f1_other_coast[n], i),
               ("Best threshold (upper limit)", "D", "0.05", far.f1_best[n], i),
               ("2 labeled far segments (median, 10 to 90%)", "^", "0.35", loc.f1_local_median[n], i + 0.22)]
        b.plot([min(p[3] for p in pts), max(p[3] for p in pts)], [i, i], color="0.85", lw=1, zorder=0)
        b.plot([loc.f1_local_p10[n], loc.f1_local_p90[n]], [i + 0.22] * 2, color="0.35", lw=2, solid_capstyle="butt")
        for lab, mk, fc, x, yy in pts:
            b.plot(x, yy, mk, mfc=fc, mec="0.1", ms=7, label=lab if i == 0 else None)
        b.plot(mid.f1_best[n], i, "|", color="0.1", ms=13, mew=1.5, label="Middle coast, best threshold" if i == 0 else None)
        print(f"threshold, far F1, {n}: " + ", ".join(f"{p[0]} {p[3]:.3f}" for p in pts)
              + f"; local p10 {loc.f1_local_p10[n]:.3f}, p90 {loc.f1_local_p90[n]:.3f}, share of 2-stretch draws "
                f"with kelp {loc.share_draws_with_kelp[n]:.3f}; middle best {mid.f1_best[n]:.3f}")
    b.set(yticks=range(len(STUDIO)), yticklabels=list(STUDIO.values()), xlim=(0, 1), ylim=(len(STUDIO) - 0.4, -0.5),
          xlabel="Far-coast F1", title="(b) Studio's four models, far coast")
    categorical(b, "y")
    fig.legend(*b.get_legend_handles_labels(), loc="outside lower center", ncol=3, fontsize=10)
    return fig


def fig_models(tt, outside):
    sr = pd.read_csv(C.OUTPUTS / "seed_runs_ts_2024Q2.csv")
    sr = sr[sr.group == "test_far"]
    st = {n: cells(n) for n in [*STUDIO, BRIDGE]}
    ok = scored(st)
    ts = cells("ts_base_0")
    ts_far = ts.index[(ts.label.isin([PRESENT, ABSENT]) & ts.pred.notna() & ts.prob.notna()
                       & (ts.role == "test_far")).to_numpy()]
    ref = st["tiny_q2_p4_fix"]
    assert ts_far.equals(ref.index[(ok & (ref.role == "test_far")).to_numpy()]), \
        "Studio models and seed runs are scored on different far-coast cells"
    rows = {}
    for n, c in st.items():
        m = ok & (c.role == "test_far")
        y, call = (c.label[m] == PRESENT).to_numpy(), (c.pred[m] == 1).to_numpy()
        tp = (call & y).sum()
        rows[n] = {"precision": tp / call.sum(), "recall": tp / y.sum(), "f1": 2 * tp / (call.sum() + y.sum()),
                   "called_km2": call.sum() * CELL_KM2, "kelpwatch_km2": y.sum() * CELL_KM2}
    stud = pd.DataFrame(rows).T.astype(float)
    far = tt[tt.target == "test_far"].set_index("model")
    assert np.allclose(stud.f1[list(STUDIO)], far.f1_as_called[list(STUDIO)]), "F1 as called differs from script 16"
    print("models, far coast (Studio and the bridge):\n" + stud.to_string(float_format=lambda v: f"{v:.3f}"))
    b0 = sr[sr.run == "ts_base_0"].iloc[0]
    print(f"models, ts_base_0 far coast: called {b0.kelp_cells * b0.recall / b0.precision * CELL_KM2:.3f} km2 against "
          f"Kelpwatch {b0.kelp_cells * CELL_KM2:.3f} km2 on the scored cells")

    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 4.1), layout="constrained", gridspec_kw={"width_ratios": [1.1, 1]})
    for x, (arm, lab) in enumerate(ARMS.items()):
        q = sr[sr.arm == arm]
        v = q.f1_called.to_numpy()
        a.plot(x + 0.13 + np.linspace(-0.1, 0.1, len(v)), v, "o", color="0.1", ms=5, alpha=0.75,
               label="Ours (5 seeds each)" if x == 0 else None)
        a.text(x + 0.13, v.min() - 0.04, f"range {v.max() - v.min():.2f}", ha="center", va="top", fontsize=10,
               color="0.3")
        sv = stud.loc[STUDIO_ARM[arm], "f1"].to_numpy()
        a.plot([x - 0.13] * len(sv), sv, "s", mfc="white", mec="0.1", ms=7, label="Studio" if x == 0 else None)
        if len(sv) > 1:  # the gap between Studio's two runs is in the caption (a label here ran into the next column)
            n0, n1 = STUDIO_ARM[arm]
            a.plot([x - 0.13] * 2, sv, color="0.5", lw=1, zorder=0)
            a.plot(x - 0.13, stud.f1[BRIDGE], "X", mfc="0.6", mec="0.1", ms=8, label="Studio's first model, our pipeline")
            print(f"models, Studio's two base runs: {abs(sv[0] - sv[1]):.3f} apart as called, "
                  f"{abs(far.f1_best[n0] - far.f1_best[n1]):.3f} at the best threshold")
        print(f"models, far F1, {arm}: ours {v.min():.3f} to {v.max():.3f} (range {v.max() - v.min():.3f}; best "
              f"threshold {q.f1_best.min():.3f} to {q.f1_best.max():.3f}); Studio {', '.join(f'{x:.3f}' for x in sv)}"
              + (f" (best threshold {', '.join(f'{far.f1_best[n]:.3f}' for n in STUDIO_ARM[arm])})"))
    a.set(xticks=range(3), xticklabels=["Base\nlabels", "+ west\ncoast pool", "+ middle\ncoast pool"], xlim=(-0.5, 2.6),
          ylim=(0, 1), ylabel="Far-coast F1 (own call)", title="(a) Far-coast F1 by training labels")
    categorical(a, "x")
    a.legend(frameon=False, loc="lower right", fontsize=10)

    r = np.linspace(0.01, 1, 400)
    for f in [0.4, 0.6, 0.8]:
        k = 2 * r > f
        p = f * r[k] / (2 * r[k] - f)
        keep = (p <= 1) & (p >= 0.48)  # stop above the legend box, so no piece shows on its far side
        b.plot(r[k][keep], p[keep], color="0.85", lw=0.8, zorder=0, label="F1 = 0.4, 0.6, 0.8" if f == 0.4 else None)
    for arm, mk, fc in [("seen", "^", "0.55"), ("unseen", "D", "white"), ("base", "o", "0.1")]:  # base last, on top
        q = sr[sr.arm == arm]
        b.plot(q.recall, q.precision, mk, mfc=fc, mec="0.1", ms=5, alpha=0.75, label=f"Ours, {ARMS[arm][0].lower() + ARMS[arm][1:]}")
    b.plot(stud.recall[list(STUDIO)], stud.precision[list(STUDIO)], "s", mfc="white", mec="0.1", ms=7,
           label="Studio (4 models)")
    b.plot(stud.recall[BRIDGE], stud.precision[BRIDGE], "X", mfc="0.6", mec="0.1", ms=8,
           label="Studio's first model, our pipeline")
    b.set(xlim=(0, 1), ylim=(0, 1.02), xlabel="Far-coast recall", ylabel="Far-coast precision",
          title="(b) Precision against recall")
    # White box: the F1 guide curves run behind the legend.
    b.legend(loc="lower left", fontsize=10, frameon=True, facecolor="white", edgecolor="none", framealpha=1)

    # Kelp called in open water (outside the habitat cells) goes in the caption, not a panel: one seed only.
    print(f"models, open water km2, 2024: {BRIDGE} {open_water(outside[0], BRIDGE):.3f}, "
          f"ts_base_0 {open_water(outside[1], 'ts_base_0'):.3f}")
    return fig


def fig_confidence():
    cs = {n: cells(n) for n in [*BASE, *STUDIO]}
    ok_base = scored({n: cs[n] for n in BASE})  # as script 17 on the base seeds alone
    ok = scored(cs)
    ref = cs[BASE[0]]
    assert all(c.area.equals(ref.area) for c in cs.values()), "Kelpwatch canopy differs between cell files"
    u = units(ref)
    conf = lambda p: 1 - np.abs(2 * p - 1)  # the flag: higher = less confident
    # Constrained layout: room for the category labels of (b) and (c), and one legend row under all three panels.
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(9, 3.8), layout="constrained",
                                  gridspec_kw={"width_ratios": [1.2, 1, 1]})
    fig.get_layout_engine().set(wspace=0.06)
    rows, at10, aucs = [], {}, {}
    for g, col in [("test_unseen", "0.1"), ("test_far", "0.55")]:
        m = (ok_base & (ref.role == g)).to_numpy()
        pe = [(cs[n].prob.to_numpy(float)[m],
               (cs[n].pred.to_numpy()[m] == 1) != (cs[n].label.to_numpy()[m] == PRESENT)) for n in BASE]
        for n, (p, e) in zip(BASE, pe):
            rows.append({"group": g, "run": n, "cells": len(p), "errors": int(e.sum()), "auc": auc(conf(p), e),
                         "found_in_top10": caught(conf(p), e), "found_in_top10_by_prob": caught(p, e)})
        for key, ls, name in [(conf, "-", "least confident first"), (lambda p: p, "--", "highest P(kelp) first")]:
            x, f = np.mean([found_curve(key(p), e) for p, e in pe], axis=0)  # the seeds share the cells, so one x
            a.plot(x, f, color=col, ls=ls, lw=1.4, label=f"{COASTS[g].split()[0]}: {name}")
        # Mean of the five seeds, with intervals over resamples of along-shore runs (same resamples for every measure).
        groups = run_groups(u[m])
        seed_mean = lambda fn: (lambda i: np.mean([fn(p[i], e[i]) for p, e in pe]))
        by_conf, by_prob = seed_mean(lambda p, e: caught(conf(p), e)), seed_mean(caught)
        at10[g] = {"confidence": segment_ci(by_conf, groups), "prob": segment_ci(by_prob, groups),
                   "difference": segment_ci(lambda i: by_conf(i) - by_prob(i), groups)}
        aucs[g] = segment_ci(seed_mean(lambda p, e: auc(conf(p), e)), groups)
        print(f"confidence, {g}, mean of {len(pe)} seeds, {len(groups)} segments, 95% over {N_BOOT} resamples "
              f"(dropped where undefined): "
              + "; ".join(f"first 10% {k} {v[0]:+.3f} ({v[1]:+.3f} to {v[2]:+.3f}, {v[3]} dropped)"
                          for k, v in at10[g].items())
              + f"; AUC {aucs[g][0]:.3f} ({aucs[g][1]:.3f} to {aucs[g][2]:.3f}, {aucs[g][3]} dropped)")
    a.axvline(0.1, color="0.5", lw=0.8, ls=":")
    a.plot([0, 1], [0, 1], color="0.4", ls=":", lw=1, label="Random order")
    s = pd.DataFrame(rows)
    print("confidence, whole coasts:\n" + s.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    a.set(xlim=(0, 0.3), ylim=(0, 1.02), xlabel="Share of cells checked", ylabel="Share of errors found",
          title="(a) Errors found")
    fig.legend(*a.get_legend_handles_labels(), loc="outside lower center", ncol=3, fontsize=10)

    thin = (ok & (ref.role == "test_far") & (ref.label == PRESENT) & (ref.area >= 180) & (ref.area < 360)).to_numpy()
    groups = run_groups(u[thin])
    fe = {lab: [(conf(cs[n].prob.to_numpy(float)[thin]), cs[n].pred.to_numpy()[thin] != 1) for n in names]
          for lab, names in [("ours", BASE), ("Studio", list(STUDIO))]}  # every thin cell is kelp: errors are misses
    # Mean AUC of a group's models: undefined (so dropped) in a resample where a model has no hit or no miss.
    mean_auc = lambda lab: (lambda i: np.mean([auc(f[i], e[i]) for f, e in fe[lab]]))
    for lab in fe:
        v = aucs[f"thin {lab}"] = segment_ci(mean_auc(lab), groups)
        print(f"confidence, far-coast thin kelp, {lab}: mean AUC {v[0]:.3f} ({v[1]:.3f} to {v[2]:.3f}), {len(groups)} "
              f"segments, {v[3]} of {N_BOOT} resamples dropped")
        for n, (f, e) in zip(BASE if lab == "ours" else STUDIO, fe[lab]):
            print(f"  {n}: thin cells {len(e)}, misses {int(e.sum())}, AUC {auc(f, e):.3f}")
    d = segment_ci(lambda i: mean_auc("ours")(i) - mean_auc("Studio")(i), groups)
    print(f"confidence, far-coast thin kelp, ours minus Studio mean AUC: {d[0]:+.3f} ({d[1]:+.3f} to {d[2]:+.3f}), "
          f"{d[3]} dropped")

    intervals(b, [("Middle, confidence", at10["test_unseen"]["confidence"], "0.1"),
                  ("Middle, P(kelp)", at10["test_unseen"]["prob"], "0.1"),
                  ("Far, confidence", at10["test_far"]["confidence"], "0.55"),
                  ("Far, P(kelp)", at10["test_far"]["prob"], "0.55")])
    b.set(xlabel="Share of errors found", title="(b) First 10% of cells")
    intervals(c, [("Middle", aucs["test_unseen"], "0.1"), ("Far", aucs["test_far"], "0.55"),
                  ("Far thin, ours", aucs["thin ours"], "0.55"), ("Far thin, Studio", aucs["thin Studio"], "0.8")])
    c.axvline(0.5, color="0.4", ls=":", lw=1)
    c.set(xlabel="AUC (0.5 = random)", title="(c) AUC")
    return fig


def fig_years():
    r = pd.concat([pd.read_csv(C.OUTPUTS / f"seed_runs_ts_{y}Q2.csv").assign(year=y) for y in YEARS])
    r = r[r.arm == "base"].assign(called_km2=lambda d: d.kelp_cells * d.recall / d.precision * CELL_KM2,
                                  kelpwatch_km2=lambda d: d.kelp_cells * CELL_KM2)
    assert r.groupby("year").run.nunique().eq(5).all(), "expected the five base seeds in every year"
    assert r.groupby(["year", "group"]).kelp_cells.nunique().eq(1).all(), "seeds scored on different cells"
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.8), layout="constrained")
    for g, col, dx in [("test_unseen", "0.1", -0.07), ("test_far", "0.55", 0.07)]:
        q = r[r.group == g].groupby("year")
        for k, mk, ls in [("f1_called", "s", "-"), ("precision", "o", "--")]:
            mean, lo, hi = q[k].mean(), q[k].min(), q[k].max()
            a.errorbar(mean.index.to_numpy() + dx, mean.to_numpy(), yerr=[(mean - lo).to_numpy(), (hi - mean).to_numpy()],
                       color=col, ls=ls, lw=1.2, marker=mk, ms=6, capsize=3,
                       label=f"{COASTS[g]}, {'F1' if k == 'f1_called' else k}")
        for k in ["f1_called", "precision", "recall", "kelpwatch_km2", "called_km2"]:
            mean, lo, hi = q[k].mean(), q[k].min(), q[k].max()
            print(f"years, {g}, {k}: " + ", ".join(f"{y} {mean[y]:.3f} ({lo[y]:.3f} to {hi[y]:.3f})" for y in YEARS))
    a.set(xticks=YEARS, ylim=(0, 1.05), ylabel="Mean of 5 models (bars: range)", title="(a) Base models by year")
    categorical(a, "x")
    a.legend(frameon=False, loc="lower left", fontsize=10)
    w = 0.36
    for j, (g, fc) in enumerate([("test_unseen", "0.3"), ("test_far", "0.75")]):
        q = r[r.group == g].groupby("year")
        x = np.array(YEARS) + (j - 0.5) * w
        kw = q.kelpwatch_km2.first()
        b.bar(x, kw.to_numpy(), w, color=fc, label=f"Kelpwatch kelp cells, {COASTS[g].lower()}")
        cm, cl, ch = q.called_km2.mean(), q.called_km2.min(), q.called_km2.max()
        b.errorbar(x, cm.to_numpy(), yerr=[(cm - cl).to_numpy(), (ch - cm).to_numpy()], fmt="_", color="0.0",
                   ms=14, mew=2, capsize=0, label="Called by the models (mean, range)" if j == 0 else None)
        for xi, y in zip(x, YEARS):  # called / Kelpwatch, readable even where the bars are tiny
            b.text(xi, max(kw[y], ch[y]) + 0.04, f"{cm[y] / kw[y]:.1f}×", ha="center", va="bottom", fontsize=10)
        print(f"years, {g}, called / Kelpwatch: " + ", ".join(f"{y} {cm[y] / kw[y]:.2f}" for y in YEARS))
    b.set(xticks=YEARS, ylim=(0, 2.8), ylabel="km² of scored 30 m cells",
          title="(b) Kelp cells (canopy ≥ 20%)")
    categorical(b, "x")
    b.legend(frameon=False, loc="upper left", fontsize=10)
    return fig


STRETCH_LINES = {"west": ("West (training)", "0.1", "-"), "middle": ("Middle (test)", "0.45", "--"),
                 "east": ("Far (test)", "0.65", "-")}


def fig_history(path):
    """Kelpwatch April to June canopy per coast; quarters with over a quarter of stations missing are left as gaps."""
    q = pd.read_csv(path)
    q = q[q.quarter == 2].assign(canopy_km2=lambda d: d.canopy_km2.where(d.missing_share <= 0.25))
    fig, ax = plt.subplots(figsize=(9, 3.4), layout="constrained")
    ax.axvspan(C.YEARS[0] - 0.5, C.YEARS[1] + 0.5, color="0.92", lw=0,
               label=f"Label years ({C.YEARS[0]} to {C.YEARS[1]})")
    for s, (name, col, ls) in STRETCH_LINES.items():
        d = q[q.stretch == s].set_index("year").canopy_km2
        ax.plot(d.index, d.to_numpy(), color=col, ls=ls, lw=1.6 if s == "east" else 1.3, marker="o", ms=3, label=name)
        print(f"history, {s}: {d.isna().sum()} of {len(d)} years left out (over 25% missing); "
              + ", ".join(f"{y} {d[y]:.3f}" for y in [2014, 2015, 2016, 2020, 2024, 2025, 2026])
              + f"; 2026 / 2024 = {d[2026] / d[2024]:.2f}; max {d.max():.3f} in {d.idxmax()}")
    ax.set(xlim=(q.year.min() - 1, q.year.max() + 1), ylim=(0, None), xlabel="Year", ylabel="Canopy, km²",
           title="Kelpwatch canopy, April to June")
    fig.legend(*ax.get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
    return fig


def fig_planet(path):
    """Cells both call kelp, cells only Kelpwatch calls kelp, and cells Planet calls kelp where Kelpwatch is 0."""
    p = pd.read_csv(path)
    p = p[(p.grid == "center") & (p.stretch == "all")].set_index("year").sort_index()
    parts = [("tp", "Both call kelp", "0.25"), ("fp", "Kelpwatch only", "0.6"),
             ("kw_zero_planet_present", "Planet only (Kelpwatch 0)", "0.9")]
    fig, ax = plt.subplots(figsize=(9, 3.4), layout="constrained")
    bottom = np.zeros(len(p))
    for k, name, fc in parts:
        ax.bar(p.index, p[k].to_numpy(), 0.7, bottom=bottom, color=fc, edgecolor="0.2", lw=0.6, label=name)
        bottom += p[k].to_numpy()
    cols = ["tp", "fp", "fn", "kw_zero_planet_present", "f1_planet_as_ref"]
    print("planet, cells by year (both, Kelpwatch only, Planet only with Kelpwatch 0, F1 with Planet as reference):\n"
          + p[cols].to_string(float_format=lambda v: f"{v:.3f}"))
    pooled = 2 * p.tp.sum() / (2 * p.tp.sum() + p.fp.sum() + p.fn.sum())
    print(f"planet, Planet only with Kelpwatch 0: {p.kw_zero_planet_present.min()} to {p.kw_zero_planet_present.max()} "
          f"cells a year; F1 {p.f1_planet_as_ref.min():.2f} to {p.f1_planet_as_ref.max():.2f} by year, {pooled:.2f} pooled")
    ax.set(xticks=p.index.to_numpy(), ylabel="30 m cells", title="Planet (September) against Kelpwatch (July to September)")
    categorical(ax, "x")
    fig.legend(*ax.get_legend_handles_labels(), loc="outside lower center", ncol=3, frameon=False)
    return fig


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--outside", nargs=2, type=Path, required=True, metavar=("STUDIO_TINY_CSV", "TS_BASE_0_CSV"),
                    help="cluster/outside_habitat.py results for studio_tiny and ts_base_0 (in $PROJ/results/<run>)")
    ap.add_argument("--canopy", type=Path, default=C.PROCESSED / "canopy_by_stretch.csv")
    ap.add_argument("--planet", type=Path, default=C.OUTPUTS / "planet_vs_kelpwatch.csv")
    args = ap.parse_args()
    print("packages: " + ", ".join(f"{p} {version(p)}" for p in ["numpy", "scipy", "scikit-learn", "matplotlib",
                                                                 "scienceplots"]))
    FIG.mkdir(parents=True, exist_ok=True)
    tt = pd.read_csv(C.OUTPUTS / "threshold_transfer_2024Q2.csv")
    tl = pd.read_csv(C.OUTPUTS / "threshold_transfer_local_2024Q2.csv")
    for name, make in [("threshold", lambda: fig_threshold(tt, tl)), ("models", lambda: fig_models(tt, args.outside)),
                       ("confidence", fig_confidence), ("years", fig_years),
                       ("history", lambda: fig_history(args.canopy)), ("planet", lambda: fig_planet(args.planet))]:
        fig = make()
        path = FIG / f"brainstorm_{name}.png"
        fig.savefig(path)  # uncropped: every figure 9 in wide (savefig.bbox above)
        plt.close(fig)
        print(f"Wrote {path}\n")
