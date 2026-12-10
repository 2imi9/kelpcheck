"""Compose README Figure 6: two zarr-sql-views cubes and Q3's kelp canopy on one time axis.

(a) Canvas capture of the viewer on the display variable sst_kelp (make_cube.py), no filter: every quarter is a
layer; the top face is 2026 Q3, kelp cells green. (b) The same cube with the SQL filter
`WHERE (value > 1 AND value < 100) OR value >= 105 OR (value IS NULL AND year = 2002.5)`: cells above +1 C, kelp
cells with at least 5 ha of canopy, and land on the first layer as a base map. (c) Kelpwatch canopy area per
stretch, the series Q3 tested (data/processed/canopy_by_stretch.csv), aligned with the cubes' time axis. Faint bands
mark quarters whose Channel-mean SST anomaly is above +1 C. No statistic is computed here.

Usage: python compose_figure.py <cube.zarr> <capture_all.png> <capture_filtered.png> <out.png>
       (needs numpy, zarr 3, matplotlib, pillow)
"""

import csv
import sys
from pathlib import Path

import matplotlib
import numpy as np
import zarr
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[5]  # repository root
CANOPY = ROOT / "data/processed/canopy_by_stretch.csv"
T0, T1 = 2002.5, 2026.5  # 2002 Q3 and 2026 Q3, the cube's first and last quarters
ANOMALY_STOPS = ["#2166ac", "#67a9cf", "#d1e5f0", "#f7f7f7", "#fddbc7", "#ef8a62", "#b2182b"]  # viewer palette
KELP_LIGHT, KELP_DARK = "#8cdb73", "#005c1f"  # viewer shader: canopy 0 ha and 15 ha or more
STRETCHES = [("west", "West", "#1b5e3b"), ("middle", "Middle", "#3f9b5a"), ("east", "East", "#a8b83a")]
SCALE = 0.62  # cube captures are 2x canvas pixels


def load(path):
    im = np.asarray(Image.open(path).convert("RGBA")).astype(float) / 255
    return im[..., :3] * im[..., 3:] + (1 - im[..., 3:]), im[..., 3]  # flattened onto white, alpha


def crop_scale(rgb, alpha, box):
    x0, y0, x1, y1 = box
    im = Image.fromarray((rgb[y0:y1, x0:x1] * 255).astype(np.uint8))
    a = Image.fromarray((alpha[y0:y1, x0:x1] * 255).astype(np.uint8))
    size = (round((x1 - x0) * SCALE), round((y1 - y0) * SCALE))
    return np.asarray(im.resize(size, Image.LANCZOS)), np.asarray(a.resize(size, Image.LANCZOS)) / 255


def year_axis(rgb, alpha):
    """Rows of the cube's 2026 Q3 and 2002 Q3 ticks: ends of the vertical year-axis line (left third)."""
    dark = (rgb.sum(axis=2) < 1.6 * 255) & (alpha > 0.6)
    left = dark[:, : rgb.shape[1] // 3]
    col = int(np.argmax(left.sum(axis=0)))
    rows = np.nonzero(left[:, col])[0]
    runs = np.split(rows, np.nonzero(np.diff(rows) > 2)[0] + 1)  # the axis line is the longest dark run
    run = max(runs, key=len)
    return int(run.min()), int(run.max())


def warm_quarters(cube_path):
    g = zarr.open_group(cube_path, mode="r")
    anom, t = g["sst_anomaly"][:], g["time"][:]
    mean = np.nanmean(anom.reshape(anom.shape[0], -1), axis=1)
    return [float(v) for v, m in zip(t, mean) if m > 1.0]


def canopy():
    """Canopy km2 per stretch, centred 12-month mean (2x4 moving average); NaN unless all five quarters exist."""
    raw = {s: {} for s, _, _ in STRETCHES}
    for r in csv.DictReader(open(CANOPY)):
        if r["stretch"] in raw:
            t = int(r["year"]) + (int(r["quarter"]) - 1) / 4
            raw[r["stretch"]][round(t * 4)] = float(r["canopy_km2"]) if r["canopy_km2"] else np.nan
    t = np.arange(T0, T1 + 0.01, 0.25)
    w = np.array([0.5, 1, 1, 1, 0.5]) / 4
    out = {}
    for s, series in raw.items():
        out[s] = np.array([np.dot(w, [series.get(round(v * 4) + k, np.nan) for k in range(-2, 3)]) for v in t])
    return t, out


def main():
    cube_path, cap_all, cap_filtered, out_path = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4])
    (rgb_a, al_a), (rgb_b, al_b) = load(cap_all), load(cap_filtered)
    ys, xs = np.nonzero((al_a > 0.04) | (al_b > 0.04))
    pad = 24
    box = (max(xs.min() - pad, 0), max(ys.min() - pad, 0), xs.max() + pad, ys.max() + pad)
    cube_a, alpha_a = crop_scale(rgb_a, al_a, box)
    cube_b, _ = crop_scale(rgb_b, al_b, box)
    top, bottom = year_axis(cube_a, alpha_a)
    h, w = cube_a.shape[:2]
    title_h, panel_w = 170, 760
    H, W = h + title_h, 2 * w + panel_w
    dpi = 100
    fig = plt.figure(figsize=(W / dpi, H / dpi), dpi=dpi, facecolor="white")
    fig.figimage(cube_a, xo=0, yo=0, origin="upper")
    fig.figimage(cube_b, xo=w, yo=0, origin="upper")

    def frac_y(row):  # image row (from the top of a cube image) to figure fraction
        return (h - row) / H

    ax = fig.add_axes([(2 * w + 70) / W, frac_y(bottom), (panel_w - 110) / W, (bottom - top) / H])
    for t in warm_quarters(cube_path):
        ax.axhspan(t - 0.125, t + 0.125, color="#d6604d", alpha=0.16, lw=0)
    t, ma = canopy()
    base = np.zeros_like(t)
    for key, label, color in STRETCHES:
        ax.fill_betweenx(t, base, base + ma[key], color=color, lw=0, label=label)
        base = base + ma[key]
    ax.set_ylim(T0, T1)
    ax.set_xlim(0, None)
    ax.set_yticks([2005, 2010, 2015, 2020, 2025])
    ax.tick_params(labelsize=14, length=5)
    ax.set_xlabel("Kelp canopy, km² (12-month mean)", fontsize=15, labelpad=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#dddddd", lw=0.8)
    ax.legend(fontsize=13, frameon=False, loc="upper right", title="Stretch", title_fontsize=13)

    def title(x, head, sub):
        fig.text(x / W, 1 - 44 / H, head, fontsize=19, weight="bold")
        fig.text(x / W, 1 - 76 / H, sub, fontsize=13, color="#444444")

    title(20, "(a) Every quarter, 2002 Q3 to 2026 Q3", "zarr-sql-views; top layer 2026 Q3; grey land")
    title(w + 20, "(b) SQL filter: warm cells and kelp", "SST anomaly above +1 °C; kelp 5 ha or more; land as a base map")
    title(2 * w + 20, "(c) Kelp canopy, Kelpwatch", "red bands: Channel-mean SST anomaly above +1 °C")

    cax = fig.add_axes([20 / W, 1 - 122 / H, 300 / W, 13 / H])
    cmap = LinearSegmentedColormap.from_list("anomaly", ANOMALY_STOPS)
    cax.imshow(np.linspace(-2.5, 2.5, 256)[None, :], aspect="auto", cmap=cmap, extent=(-2.5, 2.5, 0, 1))
    cax.set_yticks([])
    cax.set_xticks([-2.5, 0, 1, 2.5])
    cax.set_xticklabels(["−2.5", "0", "+1", "+2.5"], fontsize=11)
    cax.tick_params(length=3, pad=2)
    cax.axvline(1, color="black", lw=1.1)
    fig.text(330 / W, 1 - 122 / H, "SST anomaly, °C (MUR, vs 2003 to 2024)", fontsize=11, color="#444444",
             va="bottom")
    kax = fig.add_axes([(w + 20) / W, 1 - 122 / H, 160 / W, 13 / H])
    kax.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto",
               cmap=LinearSegmentedColormap.from_list("kelp", [KELP_LIGHT, KELP_DARK]), extent=(0, 15, 0, 1))
    kax.set_yticks([])
    kax.set_xticks([0, 15])
    kax.set_xticklabels(["0", "15+ ha"], fontsize=11)
    kax.tick_params(length=3, pad=2)
    fig.text((w + 190) / W, 1 - 122 / H, "kelp canopy per cell (Kelpwatch)", fontsize=11, color="#444444",
             va="bottom")
    fig.legend(handles=[Patch(color="#ccc7ba", label="land")], loc="upper left", frameon=False, fontsize=11,
               bbox_to_anchor=((w + 430) / W, 1 - 104 / H), handlelength=1.2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=dpi, facecolor="white")
    print(f"cubes {w}x{h} each, year axis rows {top} to {bottom}; figure {W}x{H} -> {out_path}")


if __name__ == "__main__":
    main()
