"""Where to look: rank the ~1 km blocks of one scored prediction by what kind of problem they hold.

Input:  data/processed/predictions/<name>_<year>Q<q>_cells.csv   (from scripts/08_score_predictions.py)
Output: outputs/review_<name>_<year>Q<q>.csv            one row per block, worst first, with an empty "verdict" column
        outputs/figures/review_<name>_<year>Q<q>.png    map of the blocks by kind, one panel per stretch

    .venv/bin/python scripts/09_review_list.py tiny_q2_p4_2024Q2

Each scored cell is right or wrong (call vs Kelpwatch) and sure or unsure (P(kelp) beyond SURE either way):
  wrong, sure     blind spot: the model is confidently wrong. Either the model has a real gap, or the label is wrong.
                  These are the places to look at the image and decide which.
  wrong, unsure   flagged: the model knew it might be wrong. This is what "check here first" relies on.
  right, unsure   right by luck or near a bed edge.
  right, sure     fine.
A block's kind comes from its cells: blind spot if at least BLIND cells are confidently wrong, else flagged if it has
errors, else no prediction if less than half its habitat got a value, else fine.
The hint column guesses the cause from the cells; it is a starting point for the eye, not an answer.
Fill the verdict column after looking in Studio: model wrong / label wrong / image problem (cloud, glint) / unclear.
"""

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from pyproj import Transformer

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

SURE = 0.8  # P(kelp) >= 0.8 or <= 0.2 counts as sure
BLIND = 2  # confidently wrong cells that make a block a blind spot
THIN_M2 = 360  # Kelpwatch canopy under 40% of a 30 m cell counts as thin
KINDS = [("blind spot", "#d7301f"), ("flagged", "#fdae61"), ("no prediction", "#9e9e9e"), ("fine", "#1a9850")]


def hint(b):
    if b.kind == "no prediction":
        return "mostly nodata: compare with the image (cloud or Studio mask?)"
    if b.kind == "fine":
        return ""
    if b.misses >= b.false_kelp:
        return "missed thin kelp" if b.thin_misses >= b.misses / 2 else "missed dense kelp: check image date or label"
    return "false kelp next to real kelp (edge?)" if b.kelp_cells else "false kelp, no Kelpwatch kelp here: label miss or glint/foam?"


def blocks(cells):
    c = cells.copy()
    c["scored"] = (c.coverage >= 0.5) & c.label.isin([0, 1])
    c["wrong"] = c.scored & ((c.kelp_frac >= 0.5) != (c.label == 1))
    c["sure"] = (c.prob >= SURE) | (c.prob <= 1 - SURE)
    c["miss"] = c.wrong & (c.label == 1)
    to_ll = Transformer.from_crs(C.UTM_CRS, "EPSG:4326", always_xy=True)
    c["lon"], c["lat"] = to_ll.transform(c.x.to_numpy(), c.y.to_numpy())
    b = c.groupby("block_id").agg(
        stretch=("stretch", "first"), role=("role", "first"), lon=("lon", "mean"), lat=("lat", "mean"),
        cells=("station", "size"), covered=("coverage", lambda s: (s >= 0.5).mean()), scored=("scored", "sum"),
        kelp_cells=("label", lambda s: (s == 1).sum()), errors=("wrong", "sum"),
        sure_wrong=("wrong", lambda s: (s & c.loc[s.index, "sure"]).sum()), misses=("miss", "sum"),
        thin_misses=("miss", lambda s: (s & (c.loc[s.index, "area"] < THIN_M2)).sum()),
        mean_conf=("prob", lambda s: np.nanmean(np.maximum(s, 1 - s)) if s.notna().any() else np.nan))
    b["false_kelp"] = b.errors - b.misses
    b["unsure_wrong"] = b.errors - b.sure_wrong
    b["kind"] = np.select([b.sure_wrong >= BLIND, b.errors > 0, b.covered < 0.5],
                          ["blind spot", "flagged", "no prediction"], "fine")
    b["hint"] = b.apply(hint, axis=1)
    b["verdict"] = ""
    order = {k: i for i, (k, _) in enumerate(KINDS)}
    b = b.assign(_k=b.kind.map(order)).sort_values(["_k", "sure_wrong", "errors"], ascending=[True, False, False])
    cols = ["kind", "hint", "verdict", "stretch", "role", "lon", "lat", "cells", "covered", "scored", "kelp_cells",
            "errors", "sure_wrong", "unsure_wrong", "misses", "thin_misses", "false_kelp", "mean_conf"]
    return b.reset_index()[["block_id"] + cols].round({"lon": 5, "lat": 5, "covered": 2, "mean_conf": 3}), c


def plot(b, path, title):
    fig, axes = plt.subplots(3, 1, figsize=(12, 9))
    for ax, s in zip(axes, ["west", "middle", "east"]):
        g = b[b.stretch == s]
        for k, col in KINDS[::-1]:
            h = g[g.kind == k]
            ax.scatter(h.lon, h.lat, s=12 + 6 * h.errors, c=col, label=k, edgecolor="k", linewidth=0.3)
        for _, r in g[g.kind == "blind spot"].head(5).iterrows():
            ax.annotate(r.block_id, (r.lon, r.lat), fontsize=7, xytext=(3, 3), textcoords="offset points")
        ax.set_title(f"{s}: " + ", ".join(f"{(g.kind == k).sum()} {k}" for k, _ in KINDS), fontsize=9)
        ax.set_aspect(1 / np.cos(np.radians(34.4)))
    axes[0].legend(loc="upper right", fontsize=8)
    fig.suptitle(f"{title}: what kind of problem each block holds (dot size = errors)")
    fig.tight_layout()
    fig.savefig(path, dpi=110)


if __name__ == "__main__":
    tag = sys.argv[1]
    cells = pd.read_csv(C.PROCESSED / "predictions" / f"{tag}_cells.csv", dtype={"block_id": str})
    b, c = blocks(cells)
    b.to_csv(C.OUTPUTS / f"review_{tag}.csv", index=False)
    plot(b, C.OUTPUTS / "figures" / f"review_{tag}.png", tag)
    s = c[c.scored]
    print(f"{tag}: {len(s):,} scored cells, {s.wrong.sum():,} wrong")
    print(f"  wrong and sure (blind spots):  {(s.wrong & s.sure).sum():,}")
    print(f"  wrong and unsure (flagged):    {(s.wrong & ~s.sure).sum():,}")
    print(f"  right and unsure:              {(~s.wrong & ~s.sure).sum():,}")
    print(f"  right and sure:                {(~s.wrong & s.sure).sum():,}")
    print(b.kind.value_counts().to_string())
    print(b[b.kind == "blind spot"].head(10)[["block_id", "stretch", "role", "lon", "lat", "errors", "sure_wrong",
                                                "misses", "false_kelp", "hint"]].to_string(index=False))
    print(f"Wrote outputs/review_{tag}.csv, outputs/figures/review_{tag}.png")
