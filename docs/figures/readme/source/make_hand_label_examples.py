#!/usr/bin/env python3
"""Example chips for the hand-label dataset card (docs/hf_hand_labels_card.md): what one chip and its pixel labels look
like. Plotting only; nothing here is a new result.

One chip per class, chosen from the label files alone by fixed rules, over all four sets, so not picked by eye:
- Kelp: no white pixels, the canopy in one piece, its share of the cell closest to half (H024, 2024).
- Little kelp: no white pixels, the canopy in one patch, its share closest to 10%, the middle of 1 to 20% (Y107, 2022).
- No kelp: no canopy and no white pixels, the first in id order in the 2024 first set (H028).
- Can't tell: the most white pixels (Y066, 2022), so under half the cell can be read.
Only those four PNGs are opened; the script stops if the rules give other ids.

- hand_label_examples.png   per class: (a) the true-color panel (300 m), (b) the color-infrared panel, (c) the view
                            the labeling page showed (the cell and 9 m around it, 80 x 80 px, color infrared), with
                            the canopy and white pixels as labeled and the Sentinel-2 10 m pixel edges

The cell is 50 x 50 NAIP pixels (0.6 m), and the labeling page drew each pixel 3 to 8 screen pixels wide
(`label.html`: VIEW = 80, scale 3 to 8). Kelpwatch cell centres sit on multiples of 30 m in UTM 11N and Sentinel-2
pixel edges on multiples of 10 m, so those edges fall 5 m inside each cell edge: a cell holds two whole Sentinel-2
pixels and two halves each way, not an exact 3 x 3.

Needs the project .venv (matplotlib, numpy, pandas, Pillow, scipy).
Usage: .venv/bin/python docs/figures/readme/source/make_hand_label_examples.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[4]
HL = ROOT / "hand_labels"
SETS = {  # set: (NAIP year, label file, chip folder), in the order ties are broken
    "naip2024_first": (2024, HL / "labels_830c1342a72bfe59.csv", HL / "chips"),
    "naip2024_census": (2024, HL / "census" / "labels_94231a9bf0fdcbbb.csv", HL / "census" / "chips"),
    "naip2022": (2022, HL / "naip2022" / "labels_7e6cda86e4f79144.csv", HL / "naip2022" / "chips"),
    "naip2020": (2020, HL / "naip2020" / "labels_890fe267af2e5124.csv", HL / "naip2020" / "chips"),
}
OUT = ROOT / "docs" / "figures" / "hand_label_examples.png"
CLASSES = {"kelp": "Kelp", "little": "Little kelp", "none": "No kelp", "cant": "Can't tell"}
EXPECT = {"kelp": "H024", "little": "Y107", "none": "H028", "cant": "Y066"}
PANEL, GAP, CELL = 500, 12, 50  # chip panels of 500 x 500 px (300 m at 0.6 m), 12 px apart; the cell is 50 x 50 px
C0 = (PANEL - CELL) // 2  # the cell's first row and column in a panel
ZOOM = 80  # (c) shows 80 x 80 px (48 m), the labeling page's view: the cell and 15 px (9 m) on each side
Z0 = (PANEL - ZOOM) // 2
RES, S2, S2_IN = 0.6, 10.0, 5.0  # m per NAIP pixel; Sentinel-2 pixel; where its edges fall inside a cell edge
GREEN, SKY, YELLOW = "#009E73", "#56B4E9", "#F0E442"  # Okabe-Ito
plt.rcParams.update({
    "font.family": "Arial", "font.size": 8, "axes.titlesize": 8, "figure.dpi": 100, "savefig.dpi": 220,
    "figure.facecolor": "white", "savefig.facecolor": "white"})


def grid(s):
    """A 2,500-digit mask, row by row from the cell's north-west corner, as a 50 x 50 boolean array."""
    s = str(s).strip()
    assert len(s) == CELL * CELL and set(s) <= {"0", "1"}, f"mask of {len(s)} characters"
    return np.frombuffer(s.encode(), np.uint8).reshape(CELL, CELL) == ord("1")


def table():
    """Every labeled chip of the four sets with its canopy and white pixels, share and number of canopy pieces."""
    rows = []
    for s, (year, labels, chips) in SETS.items():
        for r in pd.read_csv(labels, dtype=str, keep_default_na=False).itertuples():
            k, w = grid(r.mask), grid(r.white_mask)
            assert k.sum() == int(r.kelp_px) and w.sum() == int(r.white_px), f"{r.id}: mask counts"
            v = CELL * CELL - w.sum()
            rows.append({"set": s, "year": year, "chips": chips, "id": r.id, "label": r.label, "kelp": k, "white": w,
                         "n_white": int(w.sum()), "share": k.sum() / v if v else np.nan,
                         "pieces": ndimage.label(k)[1]})
    t = pd.DataFrame(rows)
    t["order"] = t.set.map({s: i for i, s in enumerate(SETS)})
    return t.sort_values(["order", "id"], kind="stable")


def choose(t):
    """The four fixed rules, one chip per class (ties go to the earlier set, then the lower id)."""
    clear = t[t.n_white == 0]
    kelp = clear[(clear.label == "kelp") & (clear.pieces == 1)]
    little = clear[(clear.label == "little") & (clear.pieces == 1)]
    return {"kelp": kelp.loc[(kelp.share - 0.5).abs().sort_values(kind="stable").index[0]],
            "little": little.loc[(little.share - 0.10).abs().sort_values(kind="stable").index[0]],
            "none": clear[(clear.label == "none") & (clear.set == "naip2024_first")].iloc[0],
            "cant": t[t.label == "cant"].sort_values("n_white", ascending=False, kind="stable").iloc[0]}


def outline(ax, mask, x0, y0, color, lw):
    """Draw the edges between masked and unmasked pixels (and the mask's outer edge) of a mask placed at (x0, y0)."""
    m = np.pad(mask, 1)
    for r, c in zip(*np.nonzero(m[1:-1, 1:-1])):
        y, x = y0 + r, x0 + c
        if not m[r, c + 1]:
            ax.plot([x, x + 1], [y, y], color=color, lw=lw, solid_capstyle="butt")
        if not m[r + 2, c + 1]:
            ax.plot([x, x + 1], [y + 1, y + 1], color=color, lw=lw, solid_capstyle="butt")
        if not m[r + 1, c]:
            ax.plot([x, x], [y, y + 1], color=color, lw=lw, solid_capstyle="butt")
        if not m[r + 1, c + 2]:
            ax.plot([x + 1, x + 1], [y, y + 1], color=color, lw=lw, solid_capstyle="butt")


def main():
    picks = choose(table())
    got = {c: r.id for c, r in picks.items()}
    assert got == EXPECT, f"the rules give {got}, not {EXPECT}"
    fig, axes = plt.subplots(3, 4, figsize=(7.2, 6.3), gridspec_kw={"hspace": 0.12, "wspace": 0.06})
    for j, (c, r) in enumerate(picks.items()):
        img = np.asarray(Image.open(r.chips / f"{r.id}.png").convert("RGB"))
        assert img.shape == (PANEL, 2 * PANEL + GAP, 3), f"{r.id}: chip of shape {img.shape}"
        tc, cir = img[:, :PANEL], img[:, PANEL + GAP:]
        axes[0, j].imshow(tc)
        axes[1, j].imshow(cir)
        ax = axes[2, j]
        ax.imshow(cir[Z0:Z0 + ZOOM, Z0:Z0 + ZOOM], interpolation="nearest", extent=(0, ZOOM, ZOOM, 0))
        x0 = C0 - Z0  # the cell's corner inside the zoom
        over = np.zeros((CELL, CELL, 4))
        over[r.kelp] = matplotlib.colors.to_rgba(GREEN, 0.25)
        over[r.white] = matplotlib.colors.to_rgba(SKY, 0.9)
        ax.imshow(over, interpolation="nearest", extent=(x0, x0 + CELL, x0 + CELL, x0))
        outline(ax, r.kelp, x0, x0, GREEN, 1.1)
        step, first = S2 / RES, x0 + S2_IN / RES  # Sentinel-2 pixel edges, 16.7 px apart, 8.3 px inside the cell edge
        for v in np.arange(first - step * np.floor(first / step), ZOOM, step):
            ax.axvline(v, color="white", lw=0.6, ls=(0, (3, 2)), alpha=0.85)
            ax.axhline(v, color="white", lw=0.6, ls=(0, (3, 2)), alpha=0.85)
        ax.set_xlim(0, ZOOM)
        ax.set_ylim(ZOOM, 0)
        axes[0, j].set_title(f"{CLASSES[c]} ({r.id}, {r.year})", fontweight="bold", pad=4)
        ax.text(0.5, -0.04, f"canopy {int(r.kelp.sum()):,} of 2,500 px\nwhite {r.n_white:,} px", ha="center",
                va="top", transform=ax.transAxes, fontsize=7.5, linespacing=1.3)
        print(f"{c:6s} {r.id} ({r.set}): canopy {int(r.kelp.sum())} px, white {r.n_white} px, "
              f"share {r.share:.3f}, pieces {r.pieces}")
    for ax in axes.flat:
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_linewidth(0.6)
    for i, (letter, text) in enumerate([("a", "True color, 300 m"), ("b", "Color infrared, 300 m"),
                                        ("c", "Labeling view, 48 m")]):
        axes[i, 0].text(-0.1, 0.5, text, transform=axes[i, 0].transAxes, rotation=90, ha="center", va="center")
        axes[i, 0].text(-0.2, 1.0, letter, transform=axes[i, 0].transAxes, fontsize=10, fontweight="bold",
                        ha="left", va="top")
    fig.legend(handles=[Patch(fc=matplotlib.colors.to_rgba(GREEN, 0.25), ec=GREEN, lw=1.1, label="canopy, as labeled"),
                        Patch(fc=SKY, alpha=0.9, label="white (glare or foam), counted as neither"),
                        Patch(fill=False, ec=YELLOW, lw=1.0, label="labeled 30 m cell"),
                        Line2D([], [], color="0.4", lw=0.7, ls=(0, (3, 2)), label="Sentinel-2 10 m pixel edges")],
               loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.005), fontsize=7.5,
               handlelength=1.8, columnspacing=1.2)
    fig.subplots_adjust(left=0.06, right=0.995, top=0.96, bottom=0.11)
    fig.savefig(OUT)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
