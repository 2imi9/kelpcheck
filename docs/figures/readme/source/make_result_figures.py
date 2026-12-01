#!/usr/bin/env python3
"""The result figures on the README, drawn as figures in a remote sensing paper: white background, no titles inside
the figure (the captions are in the README), panel letters, a colorblind-safe palette.

- study_area.png   a study-area map: graticule in degrees, scale bar, north arrow
- naip.png         an error matrix per year (map pattern against the NAIP reference class), and the accuracy
                   difference of the two maps as bounds (a forest plot)
- confidence.png   ROC curves of each run's confidence as a detector of its errors, with AUC, and the review curve
                   (cumulative share of errors found as cells are checked, least confident first)
- models.png       far-coast F1 of every run by training labels, and precision against recall with F1 isolines
- years.png        F1 and precision by year, and the kelp area the runs call against Kelpwatch's

Plotting only. Every number comes from a file an AICR job wrote, and nothing here is a new result:
- data/processed/habitat_cells.csv (the habitat cells and their roles)
- the three NAIP censuses: aicr_results/2026-11-27_census_estimate/results.json (2024),
  aicr_results/2026-11-28_naip2022_estimate/estimate/results.json (2022) and
  aicr_results/2026-11-30_naip2020_estimate/estimate/results.json (2020, question 1, with the three years pooled)
- data/processed/predictions/ts_base_<i>_2024Q2_cells.csv, outputs/seed_runs_ts_2024Q2.csv and
  outputs/threshold_transfer_2024Q2.csv, copied from ~/kelp_thesis on AICR. Measures as in
  legacy/2026-11/scripts/19_brainstorm_figures.py; the cells, errors, AUC and share found in the first 10% must equal
  that job's log, aicr_results/2026-10-31_brainstorm_figures/figures_log_1632585.txt, which also gives the Studio runs'
  precision and recall and the yearly means and ranges.

The old versions were moved out of the public repository on 2026-12-01 (kept in the author's private records). Needs the project .venv (matplotlib, numpy, pandas).
Usage: .venv/bin/python docs/figures/readme/source/make_result_figures.py
"""
import json
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import geopandas as gpd
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import FuncFormatter, MultipleLocator

ROOT = Path(__file__).resolve().parents[4]
FIG = ROOT / "docs" / "figures"
PRED = ROOT / "data" / "processed" / "predictions"
LAND = ROOT / "data" / "external" / "natural_earth_10m_land" / "ne_10m_land.shp"  # naciscdn.org/naturalearth
LOG = ROOT / "aicr_results" / "2026-10-31_brainstorm_figures" / "figures_log_1632585.txt"
CENSUS = {2020: ROOT / "aicr_results" / "2026-11-30_naip2020_estimate" / "estimate" / "results.json",
          2022: ROOT / "aicr_results" / "2026-11-28_naip2022_estimate" / "estimate" / "results.json",
          2024: ROOT / "aicr_results" / "2026-11-27_census_estimate" / "results.json"}
PRESENT, ABSENT = 1, 0  # kelp.metrics
BASE = [f"ts_base_{i}" for i in range(5)]
COASTS = {"test_unseen": "Middle coast", "test_far": "Far coast"}

# Journal style: white background, Arial, no titles inside the figures (the captions are in the README), panel letters,
# and the Okabe-Ito colorblind-safe palette: blue for OlmoEarth and the middle coast, vermillion for the far coast,
# orange for Kelpwatch.
BLUE, VERMILLION, ORANGE, GREEN, GREY, DARK = "#0072B2", "#D55E00", "#E69F00", "#009E73", "#999999", "#4D4D4D"
COAST_COLOR = {"test_unseen": BLUE, "test_far": VERMILLION}
WIDTH = 7.2  # inches: a two-column journal figure
plt.rcParams.update({
    "font.family": "Arial", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5, "legend.fontsize": 7.5, "legend.frameon": False, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 3, "ytick.major.size": 3,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.2, "figure.dpi": 100,
    "savefig.dpi": 300, "figure.facecolor": "white", "savefig.facecolor": "white"})


def panel(ax, letter, x=-0.16):
    """A bold lowercase panel letter at the top left of the axes."""
    ax.text(x, 1.04, letter, transform=ax.transAxes, fontsize=10, fontweight="bold", va="bottom", ha="left")


def save(fig, name):
    fig.savefig(FIG / name)
    plt.close(fig)
    print(f"wrote docs/figures/{name}")


def log_text():
    return LOG.read_text()


# ---------------------------------------------------------------------------------------------------- study area


def study_area():
    c = pd.read_csv(ROOT / "data" / "processed" / "habitat_cells.csv")
    lon, lat = c.lon.to_numpy(), c.lat.to_numpy()
    lat0 = 34.4
    km_lat = 1 / 110.95  # degrees of latitude per km
    km_lon = km_lat / math.cos(math.radians(lat0))
    x0, x1, y0, y1 = lon.min() - 0.03, lon.max() + 0.03, lat.min() - 6.5 * km_lat, lat.max() + 5.5 * km_lat
    left, right, bottom, top = 0.62, 0.1, 0.3, 0.08  # margins in inches
    aw = WIDTH - left - right
    ah = aw * ((y1 - y0) / math.cos(math.radians(lat0))) / (x1 - x0)
    fig = plt.figure(figsize=(WIDTH, ah + bottom + top))
    ax = fig.add_axes([left / WIDTH, bottom / (ah + bottom + top), aw / WIDTH, ah / (ah + bottom + top)])
    ax.set(xlim=(x0, x1), ylim=(y0, y1))
    ax.set_aspect(1 / math.cos(math.radians(lat0)))
    ax.xaxis.set_major_locator(MultipleLocator(0.2))
    ax.yaxis.set_major_locator(MultipleLocator(0.05))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{abs(v):.1f}°W"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}°N"))
    ax.grid(True, color="0.88", lw=0.4)
    ax.set_axisbelow(True)
    for sp in ax.spines.values():
        sp.set_visible(True)
    ax.tick_params(top=True, right=True, direction="in")
    # Land: Natural Earth 10 m land polygons (public domain), downloaded once into data/external (not in git).
    land = gpd.read_file(LAND).clip((x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1))
    land.plot(ax=ax, facecolor="0.9", edgecolor="0.55", linewidth=0.5, zorder=0.5)
    ax.set(xlim=(x0, x1), ylim=(y0, y1), xlabel="", ylabel="")

    groups = [("Training labels", ["train", "val"], DARK), ("Held out on the training coast", ["test_seen"], GREY),
              ("Extra label pools (Q2c)", ["pool_seen", "pool_unseen"], GREEN),
              ("Test, middle coast", ["test_unseen"], BLUE), ("Test, far coast", ["test_far"], VERMILLION)]
    assert sorted(sum((g[1] for g in groups), [])) == sorted(c.role.unique()), "a role has no group"
    handles = []
    for name, roles, col in groups:
        m = c.role.isin(roles).to_numpy()
        ax.scatter(lon[m], lat[m], s=0.9, marker="s", color=col, linewidths=0, rasterized=True)
        handles.append(Line2D([], [], ls="", marker="s", ms=4.5, color=col, label=f"{name} (n = {m.sum():,})"))
    ax.legend(handles=handles, loc="lower left", handletextpad=0.3, labelspacing=0.3, borderaxespad=0.5)

    # Each stretch: a bracket under its cells with its name.
    for s, label in [("west", "West coast (training)"), ("middle", "Middle coast (test)"),
                     ("east", "Far coast (test)")]:
        m = (c.stretch == s).to_numpy()
        lo, hi, yb = lon[m].min(), lon[m].max(), lat[m].min() - 1.5 * km_lat
        ax.plot([lo, lo, hi, hi], [yb + 0.6 * km_lat, yb, yb, yb + 0.6 * km_lat], color="k", lw=0.7)
        ax.text((lo + hi) / 2, yb - 0.5 * km_lat, label, ha="center", va="top", fontsize=8, fontweight="bold")

    # Towns on the shore, labeled on the land side (north).
    for name, plon, plat, ha in [("Point Conception", -120.4716, 34.4486, "left"),
                                 ("Gaviota", -120.2271, 34.4711, "center"), ("Goleta", -119.8276, 34.4358, "center"),
                                 ("Santa Barbara", -119.6982, 34.4208, "center"),
                                 ("Carpinteria", -119.5185, 34.3989, "center")]:
        ax.plot([plon, plon], [plat + 0.9 * km_lat, plat + 2.3 * km_lat], color="0.4", lw=0.5)
        ax.text(plon - (0.4 * km_lon if ha == "left" else 0), plat + 2.6 * km_lat, name, ha=ha, va="bottom",
                fontsize=7, color="0.25")

    ax.text(-119.95, 34.325, "Santa Barbara Channel", ha="center", va="center", fontsize=8.5, color="0.45",
            fontstyle="italic")
    sx, sy = -120.08, y0 + 1.6 * km_lat  # scale bar: 10 km at 34.4°N
    ax.plot([sx, sx + 10 * km_lon], [sy, sy], color="k", lw=1.5, solid_capstyle="butt")
    for k in (0, 5, 10):
        ax.plot([sx + k * km_lon] * 2, [sy, sy + 0.45 * km_lat], color="k", lw=0.7)
        ax.text(sx + k * km_lon, sy + 0.7 * km_lat, f"{k} km" if k == 10 else f"{k}", ha="center", va="bottom",
                fontsize=7)
    ax.annotate("", xy=(0.975, 0.86), xytext=(0.975, 0.66), xycoords="axes fraction",
                arrowprops=dict(arrowstyle="-|>,head_width=0.25,head_length=0.5", color="k", lw=0.9))
    ax.text(0.975, 0.875, "N", transform=ax.transAxes, ha="center", va="bottom", fontsize=8, fontweight="bold")
    save(fig, "study_area.png")


# ---------------------------------------------------------------------------------------------------------- NAIP


def naip():
    raw = {yr: json.loads(p.read_text()) for yr, p in CENSUS.items()}
    # 2024 and 2022 keep the census at the top level ("main", "by_part"); the 2020 plan calls it question 1.
    q1 = {yr: (r["main"], r["by_part"]) if "main" in r else (r["question_1"], r["question_1"]["by_part"])
          for yr, r in raw.items()}
    parts = [("OlmoEarth kelp, Kelpwatch none", "OlmoEarth kelp,\nKelpwatch none"),
             ("Kelpwatch kelp, OlmoEarth none", "Kelpwatch kelp,\nOlmoEarth none")]
    for m, bp in q1.values():  # the two directions add up to the census
        for k in ("n_disagree", "a_right", "b_right", "unjudged"):
            assert m[k] == sum(bp[p][k] for p, _ in parts), k
    assert raw[2022]["pooled"]["a_right"] == q1[2022][0]["a_right"] + q1[2024][0]["a_right"]
    assert raw[2022]["beside_2024"]["2024 census"]["difference"] == q1[2024][0]["difference"]
    pooled = raw[2020]["pooled_three_years"]
    for k in ("a_right", "b_right", "unjudged"):
        assert pooled[k] == sum(m[k] for m, _ in q1.values()), k
    assert pooled["cell_quarters"] == sum(m["n_population"] for m, _ in q1.values())

    # Error matrix: rows are the map pattern, columns the NAIP reference class. A cell is shaded by the map NAIP backs
    # there (OlmoEarth blue, Kelpwatch orange, neither grey), darker for more cells, on one scale for all years.
    cols = ["Kelp", "Little kelp or\ncan't tell", "No kelp"]
    who = [[BLUE, GREY, ORANGE], [ORANGE, GREY, BLUE]]
    order = [("a_right", "unjudged", "b_right"), ("b_right", "unjudged", "a_right")]
    counts = {yr: [[bp[parts[j][0]][k] for k in order[j]] for j in range(2)] for yr, (_, bp) in q1.items()}
    top = max(v for n in counts.values() for row in n for v in row)
    fig = plt.figure(figsize=(WIDTH, 4.3))
    gs = fig.add_gridspec(1, 3, left=0.14, right=0.985, bottom=0.55, top=0.81, wspace=0.18)
    for i, (yr, (m, _)) in enumerate(q1.items()):
        n = counts[yr]
        ax = fig.add_subplot(gs[i])
        ax.set(xlim=(0, 3), ylim=(2, 0))
        for j in range(2):
            for k in range(3):
                v = n[j][k]
                a = 0.10 + 0.90 * v / top
                ax.add_patch(Rectangle((k, j), 1, 1, facecolor=who[j][k], alpha=a, lw=0))
                ax.text(k + 0.5, j + 0.5, f"{v}", ha="center", va="center", fontsize=10,
                        color="white" if a > 0.6 else "k")
        for v in (1, 2):
            ax.axvline(v, color="white", lw=1.5)
        ax.axhline(1, color="white", lw=1.5)
        ax.set_xticks([0.5, 1.5, 2.5], cols)
        ax.xaxis.tick_top()
        ax.xaxis.set_label_position("top")
        ax.set_xlabel(f"NAIP reference, {yr}", labelpad=6, fontweight="bold")
        ax.set_yticks([0.5, 1.5], [p[1] for p in parts] if i == 0 else ["", ""])
        if i == 0:
            ax.set_ylabel("Maps", fontweight="bold")
        ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(True)
        ax.text(1.5, 2.12, f"OlmoEarth right {m['a_right']}, Kelpwatch {m['b_right']},\nunclear "
                           f"{m['unjudged']}; {m['n_disagree']} of {m['n_population']:,} disagree",
                ha="center", va="top", fontsize=7, linespacing=1.3)
        fig.text(0.008 if i == 0 else ax.get_position().x0 - 0.014, 0.955, "abc"[i], fontsize=10, fontweight="bold",
                 va="center", ha="left")
    fig.legend(handles=[Patch(color=c, label=l) for c, l in [(BLUE, "NAIP backs OlmoEarth"),
                                                              (ORANGE, "NAIP backs Kelpwatch"), (GREY, "Unclear")]],
               loc="lower left", bbox_to_anchor=(0.13, 0.385), ncol=3, handlelength=1.0, handleheight=1.0,
               columnspacing=1.5)

    # Accuracy difference over all kept cells, as bounds: every unclear cell counted for one map, then the other.
    f = fig.add_axes([0.36, 0.115, 0.5, 0.22])
    rows = [(str(yr), m["difference"]) for yr, (m, _) in q1.items()] + [("All three years", pooled["difference"])]
    for y, (lab, (lo, hi)) in enumerate(rows):
        lo, hi = lo * 100, hi * 100
        col = BLUE if lo > 0 else ORANGE if hi < 0 else "k"
        f.plot([lo, hi], [y, y], color=col, lw=2.2, marker="|", ms=7, mew=1.4, solid_capstyle="butt")
        f.text((lo + hi) / 2, y - 0.2, f"{lo:+.2f} to {hi:+.2f}".replace("-", "−"), ha="center", va="bottom",
               fontsize=7, bbox=dict(fc="white", ec="none", pad=0.6))
    f.axvline(0, color="0.4", lw=0.7, ls=(0, (3, 2)))
    f.set(ylim=(len(rows) - 0.5, -0.8), xlim=(-1.6, 1.4))
    f.set_yticks(range(len(rows)), [r[0] for r in rows])
    f.tick_params(axis="y", length=0)
    f.set_xlabel("OlmoEarth − Kelpwatch accuracy (percentage points)")
    fig.text(0.008, 0.355, "d", fontsize=10, fontweight="bold", va="center", ha="left")
    save(fig, "naip.png")


# ---------------------------------------------------------------------------------------------------- confidence


def base_cells():
    cs = [pd.read_csv(PRED / f"{n}_2024Q2_cells.csv").set_index("station") for n in BASE]
    ref = cs[0]
    for n, c in zip(BASE, cs):
        assert c.index.equals(ref.index) and c.label.equals(ref.label) and c.role.equals(ref.role), f"{n}: cells differ"
    ok = ref.label.isin([PRESENT, ABSENT]) & np.logical_and.reduce([c.pred.notna() & c.prob.notna() for c in cs])
    return cs, ref, ok


def logged_confidence():
    """cells, errors, AUC and the share found in the first 10% per coast and run, from the old figure job's log."""
    pat = re.compile(r"^\s*(test_unseen|test_far) (ts_base_\d)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s*$")
    out = {(m[1], m[2]): (int(m[3]), int(m[4]), float(m[5]), float(m[6]))
           for m in map(pat.match, log_text().splitlines()) if m}
    assert len(out) == 10, f"{len(out)} confidence rows in the log"
    return out


def roc(score, pos):
    """ROC curve of score for the positives, one point per distinct score (ties form one step), and its area
    (trapezoids, so ties count half: the Mann-Whitney AUC)."""
    o = np.argsort(-score, kind="stable")
    s, p = score[o], pos[o]
    last = np.r_[np.flatnonzero(np.diff(s) != 0), len(s) - 1]
    tpr = np.r_[0, np.cumsum(p)[last]] / p.sum()
    fpr = np.r_[0, np.cumsum(~p)[last]] / (~p).sum()
    return fpr, tpr, np.trapezoid(tpr, fpr)


def confidence():
    cs, ref, ok = base_cells()
    logged = logged_confidence()
    conf = lambda p: 1 - np.abs(2 * p - 1)  # higher = less confident
    curves, rocs, top10 = {}, {}, {}
    for g in COASTS:
        m = (ok & (ref.role == g)).to_numpy()
        for n, c in zip(BASE, cs):
            p = conf(c.prob.to_numpy(float)[m])
            e = (c.pred.to_numpy()[m] == 1) != (c.label.to_numpy()[m] == PRESENT)
            o = np.argsort(-p, kind="stable")
            curves[g, n] = (np.arange(len(p) + 1) / len(p), np.r_[0, np.cumsum(e[o])] / e.sum())
            top10[g, n] = e[o[:math.ceil(0.1 * len(p))]].sum() / e.sum()
            rocs[g, n] = roc(p, e)
            cells, errors, auc, found = logged[g, n]
            assert (len(p), int(e.sum())) == (cells, errors), f"{g} {n}: {len(p)} cells, {e.sum()} errors"
            assert abs(top10[g, n] - found) < 5e-4 and abs(rocs[g, n][2] - auc) < 5e-4, \
                f"{g} {n}: found {top10[g, n]:.4f}, AUC {rocs[g, n][2]:.4f}; the log says {found}, {auc}"
    print(f"confidence: first 10% finds {min(top10.values()):.3f} to {max(top10.values()):.3f} of the errors")

    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH, 3.0), gridspec_kw={"width_ratios": [1, 1.25]},
                               layout="constrained")
    for g, name in COASTS.items():
        aucs = [rocs[g, n][2] for n in BASE]
        for i, n in enumerate(BASE):
            a.plot(rocs[g, n][0], rocs[g, n][1], color=COAST_COLOR[g], lw=0.9, alpha=0.8,
                   label=f"{name} (AUC {min(aucs):.3f} to {max(aucs):.3f})" if i == 0 else None)
    a.plot([0, 1], [0, 1], color="0.5", lw=0.8, ls="--", label="Chance (AUC 0.5)")
    a.set(xlim=(0, 1), ylim=(0, 1.005), aspect="equal", xlabel="False positive rate",
          ylabel="True positive rate")
    a.legend(loc="lower right")
    panel(a, "a", x=-0.2)

    for g, name in COASTS.items():
        for n in BASE:
            b.plot(*curves[g, n], color=COAST_COLOR[g], lw=0.6, alpha=0.4)
        v = [top10[g, n] for n in BASE]
        b.plot(curves[g, BASE[0]][0], np.mean([curves[g, n][1] for n in BASE], axis=0), color=COAST_COLOR[g], lw=1.8,
               label=f"{name} ({min(v) * 100:.0f} to {max(v) * 100:.0f}% at 10%)")
    b.plot([0, 0.3], [0, 0.3], color="0.5", lw=0.8, ls="--", label="Random order (10% at 10%)")
    b.axvline(0.1, color="0.5", lw=0.6, ls=":")
    b.set(xlim=(0, 0.3), ylim=(0, 1.005), xlabel="Cells checked, least confident first (%)",
          ylabel="Errors found (%)")
    b.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:.0f}"))
    b.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:.0f}"))
    b.legend(loc="center right", bbox_to_anchor=(1.0, 0.45))
    panel(b, "b", x=-0.14)
    save(fig, "confidence.png")


# -------------------------------------------------------------------------------------------------------- models

STUDIO = {"base": ["tiny_q2_p4_fix", "q2c_base_rerun"], "seen": ["q2c_seen100"], "unseen": ["q2c_unseen100"]}
FIRST_LOCAL = "studio_tiny"  # the first Studio run's weights, run in the local pipeline
ARMS = {"base": "Base labels", "seen": "+ west-coast pool", "unseen": "+ middle-coast pool"}


def logged_studio():
    """Far-coast precision, recall and F1 of the Studio runs and of the first one in the local pipeline (the log's
    "models, far coast" table)."""
    names = [*sum(STUDIO.values(), []), FIRST_LOCAL]
    pat = re.compile(r"^(" + "|".join(names) + r")\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s*$")
    out = {m[1]: dict(precision=float(m[2]), recall=float(m[3]), f1=float(m[4]))
           for m in map(pat.match, log_text().splitlines()) if m}
    assert sorted(out) == sorted(names), sorted(out)
    return pd.DataFrame(out).T


def models():
    sr = pd.read_csv(ROOT / "outputs" / "seed_runs_ts_2024Q2.csv")
    sr = sr[sr.group == "test_far"]
    assert sr.groupby("arm").size().to_dict() == {"base": 5, "seen": 5, "unseen": 5}
    st = logged_studio()
    tt = pd.read_csv(ROOT / "outputs" / "threshold_transfer_2024Q2.csv")
    far = tt[tt.target == "test_far"].set_index("model").f1_as_called
    for n in sum(STUDIO.values(), []):
        assert abs(st.f1[n] - far[n]) < 5e-4, f"{n}: F1 {st.f1[n]} in the log, {far[n]:.4f} in threshold_transfer"

    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH, 3.0), gridspec_kw={"width_ratios": [1.15, 1]},
                               layout="constrained")
    for x, (arm, lab) in enumerate(ARMS.items()):
        v = sr[sr.arm == arm].f1_called.to_numpy()
        a.plot(x + 0.14 + np.linspace(-0.11, 0.11, len(v)), v, "o", ms=4.5, color=BLUE, mec="white", mew=0.4,
               label="Local runs (n = 5 per label set)" if x == 0 else None)
        a.text(x + 0.14, v.min() - 0.04, f"range {v.max() - v.min():.2f}", ha="center", va="top", fontsize=7)
        sv = st.f1[STUDIO[arm]].to_numpy()
        if len(sv) > 1:
            a.plot([x - 0.17] * 2, sv, color="0.5", lw=0.7, zorder=1)
        a.plot([x - 0.17] * len(sv), sv, "s", ms=4.5, mfc="white", mec="k", mew=0.8,
               label="Studio runs" if x == 0 else None)
        if arm == "base":
            a.plot(x - 0.17, st.f1[FIRST_LOCAL], "x", ms=5.5, color="k", mew=1.2,
                   label="First Studio run, local pipeline")
    a.set(xticks=range(3), xlim=(-0.5, 2.5), ylim=(0, 1), ylabel="Far-coast F1")
    a.set_xticklabels([l.replace(" pool", "\npool") for l in ARMS.values()])
    a.tick_params(axis="x", length=0)
    a.legend(loc="lower right")
    panel(a, "a", x=-0.14)

    r = np.linspace(0.01, 1, 400)
    for f in [0.4, 0.6, 0.8]:
        k = 2 * r > f
        p = f * r[k] / (2 * r[k] - f)
        keep = p <= 1.0
        b.plot(r[k][keep], p[keep], color="0.75", lw=0.6, zorder=0)
        b.text(0.99, f / (2 - f) - 0.045, f"F1 = {f}", fontsize=6.5, color="0.45", ha="right", va="top")
    for arm, mk, fill in [("seen", "^", BLUE), ("unseen", "D", "white"), ("base", "o", BLUE)]:
        q = sr[sr.arm == arm]
        b.plot(q.recall, q.precision, mk, ms=4.5, mfc=fill, mec=BLUE if fill == "white" else "white",
               mew=0.8 if fill == "white" else 0.4, label="Local, " + ARMS[arm][0].lower() + ARMS[arm][1:])
    names = sum(STUDIO.values(), [])
    b.plot(st.recall[names], st.precision[names], "s", ms=4.5, mfc="white", mec="k", mew=0.8, label="Studio runs")
    b.plot(st.recall[FIRST_LOCAL], st.precision[FIRST_LOCAL], "x", ms=5.5, color="k", mew=1.2,
           label="First Studio run, local pipeline")
    b.set(xlim=(0, 1), ylim=(0, 1.0), aspect="equal", xlabel="Far-coast recall", ylabel="Far-coast precision")
    b.legend(loc="lower left")
    panel(b, "b", x=-0.2)
    save(fig, "models.png")


# --------------------------------------------------------------------------------------------------------- years


def logged_years():
    """{(coast, measure): {year: (mean, lo, hi)}} from the log's "years" lines."""
    out = {}
    for m in re.finditer(r"^years, (test_unseen|test_far), (\w+): (.*)$", log_text(), re.M):
        vals = re.findall(r"(\d{4}) ([\d.]+) \(([\d.]+) to ([\d.]+)\)", m[3])
        out[m[1], m[2]] = {int(y): tuple(map(float, v)) for y, *v in vals}
    for g in COASTS:
        for k in ("f1_called", "precision", "kelpwatch_km2", "called_km2"):
            assert sorted(out[g, k]) == [2024, 2025, 2026], (g, k)
    return out


def years():
    yv = logged_years()
    yrs = [2024, 2025, 2026]
    # The ratio of the means as the job printed it (from unrounded areas); the bars use the logged areas, which are
    # rounded to 0.001 km2, so they are close but not exact for the small far-coast areas.
    ratio = {}
    for m in re.finditer(r"^years, (test_unseen|test_far), called / Kelpwatch: (.*)$", log_text(), re.M):
        ratio[m[1]] = [float(v) for _, v in re.findall(r"(\d{4}) ([\d.]+)", m[2])]
    for g in COASTS:
        approx = [yv[g, "called_km2"][y][0] / yv[g, "kelpwatch_km2"][y][0] for y in yrs]
        assert len(ratio[g]) == 3 and np.allclose(ratio[g], approx, atol=0.03), (g, ratio[g], approx)
    r26 = [r[2] for r in ratio.values()]
    assert 1.4 <= min(r26) and max(r26) < 1.6, r26  # the README says "about 1.5 times"
    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH, 2.9), layout="constrained")
    for g, name in COASTS.items():
        for k, ls, mfc, lab in [("f1_called", "-", COAST_COLOR[g], "F1"), ("precision", "--", "white", "precision")]:
            m, lo, hi = (np.array([yv[g, k][y][i] for y in yrs]) for i in range(3))
            a.errorbar(yrs, m, yerr=[m - lo, hi - m], ls=ls, marker="o", ms=4, mfc=mfc, mec=COAST_COLOR[g], mew=0.8,
                       color=COAST_COLOR[g], capsize=2, elinewidth=0.8, label=f"{name}, {lab}")
    a.set(xticks=yrs, xlim=(2023.7, 2026.3), ylim=(0.5, 1.0), ylabel="Score against Kelpwatch")
    a.legend(loc="lower left")
    panel(a, "a", x=-0.16)

    b.axhline(1, color="0.5", lw=0.7, ls="--")
    for j, (g, name) in enumerate(COASTS.items()):
        dx = -0.07 if j == 0 else 0.07
        kw = np.array([yv[g, "kelpwatch_km2"][y][0] for y in yrs])
        lo = np.array([yv[g, "called_km2"][y][1] for y in yrs]) / kw
        hi = np.array([yv[g, "called_km2"][y][2] for y in yrs]) / kw
        xs, rv = np.array(yrs) + dx, np.array(ratio[g])
        b.errorbar(xs, rv, yerr=[rv - lo, hi - rv], ls="", marker="o", ms=4.5, color=COAST_COLOR[g], capsize=2,
                   elinewidth=0.8, label=f"{name} (Kelpwatch: {', '.join(f'{k:.2f}' for k in kw)} km²)")
        for x, v in zip(xs, rv):
            b.text(x + (0.06 if j else -0.06), v, f"{v:.2f}", fontsize=7, va="center", ha="left" if j else "right")
    b.set(xticks=yrs, xlim=(2023.6, 2026.4), ylim=(0.8, 1.8), ylabel="Kelp area called / Kelpwatch kelp area")
    b.legend(loc="upper left")
    panel(b, "b", x=-0.16)
    save(fig, "years.png")


if __name__ == "__main__":
    study_area()
    naip()
    confidence()
    models()
    years()
