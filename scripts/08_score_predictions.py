"""Score a Studio kelp prediction against Kelpwatch on the 30 m cells, one quarter at a time.

Input:  Studio prediction GeoTIFF(s): files, a folder, or the downloaded .zip (read in place)
        data/processed/labels_cells.nc   (labels for 2016 to 2024; other years come from data/interim/kelpwatch_sbc.nc)
Output: data/processed/predictions/<name>_<year>Q<q>_cells.csv   per cell: label, Kelpwatch area, kelp_frac, prob, coverage
        outputs/scores_<name>_<year>Q<q>.csv                       per role: F1, area, calibration, check-here-first
        outputs/figures/pred_<name>_<year>Q<q>.png                 agreement maps, one panel per stretch
        outputs/figures/reliability_<name>_<year>Q<q>.png          reliability curve (only with confidence scores)

Run `inspect` on a new download first, to see its bands, CRS, nodata and values, then `score`:
    .venv/bin/python scripts/08_score_predictions.py inspect ~/Downloads/<prediction>.zip
    .venv/bin/python scripts/08_score_predictions.py score ~/Downloads/<prediction>.zip --year 2024 --name tiny_q2_p4

Studio's download (its README.md, October 2026): one GeoTIFF per UTM zone, 2k bands for k top classes: band 1 the
rank-1 class index, band 2 its softmax score as uint8, probability = (value - 1) / 254, then rank 2 and so on.
Only band 1's nodata (255) marks a pixel without prediction; a score of 255 is a real value. Scores are uncalibrated.
The defaults below read that layout, with class 1 = present (Studio lists absent, then present).

From 10 m map to 30 m cell: kelp_frac is the share of the cell's area mapped as kelp, and prob the mean P(kelp)
when Studio wrote confidence scores. A cell is called kelp when kelp_frac >= 0.5. That is the model's side of the
"fraction >= 0.2" label, because training marked whole 30 m squares as present or absent.
Studio's own test scores count 10 m pixels in overlapping windows (about 1.3 per labeled pixel for the first model),
so these per-cell scores are the ones to compare with the index baseline.

Held out: test_unseen (middle coast, Studio's test split), test_seen, test_far and the two pools.
train is in-sample, and val was seen during training (Studio's validation split), but only for the training years
(2016 to 2024). For 2025 and 2026 every coast is an unseen year.
"""

import argparse
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import rasterio
import xarray as xr
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
from pyproj import Transformer
from rasterio.warp import transform_bounds

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C
from kelp.metrics import ABSENT, PRESENT, area_error, check_here_first, f1_scores, reliability, scored
from kelp.rasters import load, raster_paths, sample_cells

ROLES = ["train", "val", "test_seen", "test_unseen", "test_far", "pool_seen", "pool_unseen"]
HELD_OUT = ["test_seen", "test_unseen", "test_far", "pool_seen", "pool_unseen"]
NOTE = {"train": "in-sample", "val": "seen in training"}
MIN_COVERAGE = 0.5  # cells with less than half their area predicted are left out of the scores
CALL_KELP = 0.5  # kelp_frac at or above this calls the cell kelp
SHIFTS_M = np.arange(-30, 31, 10)
# Agreement map classes: label vs call. "Not scored" cells have 0 < fraction < 0.2 or no Kelpwatch value.
OUTCOMES = [("kelp, both", "#1b9e77"), ("missed kelp", "#e6550d"), ("false kelp", "#7b3294"),
            ("no kelp, both", "#d9d9d9"), ("not scored, mapped kelp", "#9ecae1"), ("not scored", "#f4f4f4"),
            ("no prediction", "#000000")]


def inspect(paths):
    for p in raster_paths(paths):
        with rasterio.open(p) as ds:
            west, south, east, north = transform_bounds(ds.crs, "EPSG:4326", *ds.bounds)
            print(f"\n{p}\n  {ds.driver}, {ds.width} x {ds.height} px, {ds.count} band(s), {ds.crs}, "
                  f"pixel {ds.res[0]:g} x {ds.res[1]:g}, lon {west:.3f} to {east:.3f}, lat {south:.3f} to {north:.3f}")
            if ds.tags():
                print(f"  tags: {ds.tags()}")
            for b in range(1, ds.count + 1):
                a, nd = ds.read(b), ds.nodatavals[b - 1]
                # Values are counted before masking: Studio may tag nodata 0 while 0 is also a class.
                print(f"  band {b}: {ds.dtypes[b - 1]}, nodata tag {nd}, description {ds.descriptions[b - 1]!r}"
                      + (f", tags {ds.tags(b)}" if ds.tags(b) else ""))
                v = a[np.isfinite(a)]
                if v.size == 0:
                    continue
                values, counts = np.unique(v, return_counts=True)
                if values.size <= 20:
                    print("    values: " + ", ".join(f"{x:g}{' (nodata tag)' if x == nd else ''}: {n:,}"
                                                      for x, n in zip(values, counts)))
                else:
                    q = np.quantile(v, [0.01, 0.5, 0.99])
                    print(f"    {values.size:,} distinct values, min {v.min():g}, 1% {q[0]:g}, median {q[1]:g}, "
                          f"99% {q[2]:g}, max {v.max():g}")


def load_cells(year, quarter):
    ds = xr.open_dataset(C.PROCESSED / "labels_cells.nc", engine="h5netcdf")
    t = np.flatnonzero((ds["year"].values == year) & (ds["quarter"].values == quarter))
    cells = pd.DataFrame({c: ds[c].values for c in ["station", "x", "y", "block_id", "stretch", "role"]})
    if t.size:
        cells["label"] = ds["label"].values[t[0]]
        cells["area"] = ds["area"].values[t[0]]
        return cells
    # Outside the training years: same cells, labels made from Kelpwatch with the rule in scripts/03_build_labels.py.
    kw = xr.open_dataset(C.KELPWATCH_SBC, engine="h5netcdf", mask_and_scale=False)
    t = np.flatnonzero((kw["year"].values == year) & (kw["quarter"].values == quarter))
    if t.size == 0:
        raise SystemExit(f"Kelpwatch has no {year} Q{quarter} (revision {C.KELPWATCH_REVISION} ends in 2026 Q3).")
    col = pd.Series(np.arange(kw.sizes["station"]), index=kw["station"].values)[cells.station].values
    area = kw["area"].values[t[0]][col]
    label = np.full(area.shape, -1, dtype=np.int8)  # 0 < fraction < 0.2: excluded
    label[area / C.PIXEL_AREA_M2 >= C.PRESENT_MIN_FRACTION] = PRESENT
    label[area == 0] = ABSENT
    label[area < 0] = -2  # missing
    cells["label"], cells["area"] = label, area
    print(f"{year} Q{quarter} is outside the training years: labels made from {C.KELPWATCH_SBC.name}")
    return cells


def make_decoder(args, grids):
    """Turn raw bands into kelp (0/1) and, with confidence scores, P(kelp) per point."""
    n_bands = grids[0].data.shape[0]
    cb, pb = args.class_band - 1, args.prob_band - 1
    if cb >= n_bands or (args.prob != "none" and pb >= n_bands):
        raise SystemExit(f"The rasters have {n_bands} band(s); check --class-band and --prob-band against `inspect`.")

    def decode(raw):
        cls = raw[cb]
        valid = (cls == args.present_value) | (cls == args.absent_value)
        kelp = (cls == args.present_value).astype(float)
        if args.prob == "none":
            return kelp[None], valid
        p = np.clip((raw[pb] - args.prob_offset) / args.prob_scale, 0, 1)
        valid &= np.isfinite(p)
        if args.prob == "confidence":  # the band holds P(predicted class)
            p = np.where(kelp == 1, p, 1 - p)
        return np.stack([kelp, p]), valid

    return decode


def score_group(g, has_prob):
    label, pred = g.label.to_numpy(), g.pred.to_numpy(bool)
    f = f1_scores(label, pred)
    a = area_error(g.area.to_numpy(), g.kelp_frac.to_numpy())
    sparse = g.label.to_numpy() == -1  # 0 < fraction < 0.2
    row = {"cells": len(g), "scored": f["n"],
           **{k: f[k] for k in ["precision", "recall", "f1", "tp", "fp", "fn", "tn"]},
           # Footprint: cells called kelp vs cells with Kelpwatch fraction >= 0.2, over cells Kelpwatch observed.
           "kelpwatch_footprint_km2": (label == PRESENT).sum() * C.PIXEL_AREA_M2 / 1e6,
           "pred_footprint_km2": (pred & (g.area.to_numpy() >= 0)).sum() * C.PIXEL_AREA_M2 / 1e6,
           # Canopy: Kelpwatch fractional cover vs area mapped as kelp. Not like for like (see README, Planet check).
           "kelpwatch_canopy_km2": a["true_km2"], "pred_kelp_area_km2": a["pred_km2"],
           "sparse_cells": int(sparse.sum()), "sparse_called_kelp": pred[sparse].mean() if sparse.any() else np.nan}
    if has_prob and f["n"]:
        r = reliability(g.prob.to_numpy(), label)
        h = check_here_first(g.prob.to_numpy(), label, g.block_id.to_numpy())
        row |= {"ece": r["ece"], "brier": r["brier"], "blocks": h["units"], "blocks_checked": h["picked"],
                "errors_caught": h["captured_share"], "errors_caught_random": h["random_mean"],
                "enrichment": h["enrichment"], "p_value": h["p_value"]}
    return row


def scores(cells, has_prob, year):
    c = cells[cells.covered]
    note = NOTE if C.YEARS[0] <= year <= C.YEARS[1] else {"train": "training coast, unseen year",
                                                           "val": "validation coast, unseen year"}
    rows = [{"group": r, "note": note.get(r, "held out"), **score_group(c[c.role == r], has_prob)}
            for r in ROLES if (c.role == r).any()]
    held = c[c.role.isin(HELD_OUT)]
    if len(held):
        rows.append({"group": "all_held_out", "note": "held out", **score_group(held, has_prob)})
    return pd.DataFrame(rows)


def check_class_values(cells, args):
    s = cells[cells.covered & cells.role.isin(HELD_OUT)]
    on, off = s.kelp_frac[s.label == PRESENT].mean(), s.kelp_frac[s.label == ABSENT].mean()
    print(f"Share mapped as kelp (held out): {on:.2f} in Kelpwatch kelp cells, {off:.2f} in no-kelp cells")
    if on < off:
        print(f"WARNING: the map looks inverted. Try --present-value {args.absent_value:g} "
              f"--absent-value {args.present_value:g}, and check `inspect`.")


def shift_check(grids, cells, decode):
    """F1 on held-out cells when the cells are read up to 30 m away. A best shift other than (0, 0) means misalignment."""
    s = cells[cells.role.isin(HELD_OUT) & scored(cells.label.to_numpy())]
    label = s.label.to_numpy()
    rows = []
    for dx in SHIFTS_M:
        for dy in SHIFTS_M:
            f, cov = sample_cells(grids, s.x.to_numpy() + dx, s.y.to_numpy() + dy, C.UTM_CRS, decode)
            ok = cov >= MIN_COVERAGE
            rows.append({"dx_m": dx, "dy_m": dy, "f1": f1_scores(label[ok], f[0][ok] >= CALL_KELP)["f1"]})
    t = pd.DataFrame(rows)
    if t.f1.isna().all():
        print("Alignment check skipped: no held-out kelp cells with a prediction")
        return
    best, zero = t.loc[t.f1.idxmax()], t.f1[(t.dx_m == 0) & (t.dy_m == 0)].iat[0]
    print(f"Alignment: held-out F1 {zero:.3f} as placed; best {best.f1:.3f} with cells read "
          f"{best.dx_m:+.0f} m east, {best.dy_m:+.0f} m north")
    if best.f1 - zero > 0.02:
        print("WARNING: a shifted read scores clearly better, so the map and the Kelpwatch grid may be misaligned.")


def kelp_outside_habitat(grids, cells, decode):
    """Area mapped as kelp at 10 m pixels inside vs outside the study's habitat cells (scripts/02).

    Outside includes land wherever the map covers land (the AICR studio_style maps cover whole windows) and Kelpwatch
    beds outside the study stretches; cluster/outside_habitat.py splits it into those, sea next to the beds, open
    water and pixels with no WorldCover value.
    """
    key = lambda x, y: np.round(x / C.PIXEL_M).astype(np.int64) * 10_000_000 + np.round(y / C.PIXEL_M).astype(np.int64)
    habitat = key(cells.x.to_numpy(), cells.y.to_numpy())
    pts, pixel_m2 = [], []
    for g in grids:
        raw = g.data.reshape(g.data.shape[0], -1).astype(float)
        for b, nd in enumerate(g.nodata):
            if nd is not None:
                raw[b, raw[b] == nd] = np.nan
        fields, valid = decode(raw)
        rows, cols = np.divmod(np.flatnonzero(valid & (fields[0] == 1)), g.data.shape[2])
        x, y = g.transform @ (cols + 0.5, rows + 0.5)
        pts.append(np.column_stack(Transformer.from_crs(g.crs, C.UTM_CRS, always_xy=True).transform(x, y)))
        pixel_m2.append(abs(g.transform.determinant))
    xy = (np.unique(np.floor(np.concatenate(pts) / 10), axis=0) + 0.5) * 10  # overlapping tiles count once
    inside = np.isin(key(xy[:, 0], xy[:, 1]), habitat)
    km2 = np.mean(pixel_m2) / 1e6
    print(f"Mapped kelp: {inside.sum() * km2:.2f} km2 inside Kelpwatch habitat cells, "
          f"{(~inside).sum() * km2:.2f} km2 outside them, land included "
          f"({(~inside).mean() if len(xy) else 0:.0%} of all mapped kelp)")


def outcome_codes(cells):
    lab, call = cells.label.to_numpy(), cells.pred.to_numpy(bool)
    code = np.select([lab == PRESENT, lab == ABSENT], [np.where(call, 0, 1), np.where(call, 2, 3)],
                     np.where(call, 4, 5))
    return np.where(cells.covered, code, 6)


def plot_maps(cells, table, path, title):
    cmap = ListedColormap([c for _, c in OUTCOMES])
    norm = BoundaryNorm(np.arange(len(OUTCOMES) + 1) - 0.5, len(OUTCOMES))
    f1 = dict(zip(table.group, table.f1))
    fig, axes = plt.subplots(3, 1, figsize=(15, 13))
    for ax, stretch in zip(axes, C.STRETCHES):
        s = cells[cells.stretch == stretch]
        ix = ((s.x - s.x.min()) / C.PIXEL_M).round().astype(int)
        iy = ((s.y.max() - s.y) / C.PIXEL_M).round().astype(int)
        img = np.full((iy.max() + 1, ix.max() + 1), np.nan)
        img[iy, ix] = outcome_codes(s)
        h = C.PIXEL_M / 2
        ax.imshow(img, cmap=cmap, norm=norm, interpolation="nearest",
                  extent=[(s.x.min() - h) / 1e3, (s.x.max() + h) / 1e3, (s.y.min() - h) / 1e3, (s.y.max() + h) / 1e3])
        roles = [r for r in ROLES if (s.role == r).any()]
        ax.set_title(f"{stretch}: " + ", ".join(f"{r} F1 {f1.get(r, np.nan):.2f}" for r in roles), fontsize=10)
        ax.set_ylabel("UTM 11N north (km)")
    axes[-1].set_xlabel("UTM 11N east (km)")
    fig.legend(handles=[Patch(color=c, label=n) for n, c in OUTCOMES], loc="lower center", ncol=len(OUTCOMES))
    fig.suptitle(title)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_reliability(cells, path, title):
    s = cells[cells.covered & cells.role.isin(HELD_OUT)]
    r = reliability(s.prob.to_numpy(), s.label.to_numpy())
    used = r["count"] > 0
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot([0, 1], [0, 1], color="0.6", lw=1)
    ax.plot(r["mean_prob"][used], r["observed"][used], "o-")
    for x, y, n in zip(r["mean_prob"][used], r["observed"][used], r["count"][used]):
        ax.annotate(f"{n:,}", (x, y), fontsize=7, xytext=(3, -9), textcoords="offset points")
    ax.set(xlabel="mean P(kelp) in bin", ylabel="share of cells Kelpwatch calls kelp", xlim=(0, 1), ylim=(0, 1),
           title=f"{title}\nheld-out cells, ECE {r['ece']:.3f}, Brier {r['brier']:.3f}")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def score(args):
    grids = load(raster_paths(args.paths))
    print(f"{len(grids)} raster(s), CRS: {sorted({g.crs for g in grids})}")
    for g in grids:
        # Only the class band's nodata marks "no prediction"; a score band can hold the same value legitimately.
        g.nodata = tuple(x if b == args.class_band - 1 else None for b, x in enumerate(g.nodata))
        nd = g.nodata[args.class_band - 1]
        if nd in (args.present_value, args.absent_value):
            # A nodata tag equal to a class value would drop every pixel of that class.
            print(f"WARNING: {Path(g.path).name} tags nodata {nd:g}, which is also a class value. Ignoring the tag, "
                  "so pixels without a prediction (if any) count as that class.")
            g.nodata = tuple(None if b == args.class_band - 1 else x for b, x in enumerate(g.nodata))
    decode = make_decoder(args, grids)
    has_prob = args.prob != "none"
    cells = load_cells(args.year, args.quarter)
    fields, coverage = sample_cells(grids, cells.x.to_numpy(), cells.y.to_numpy(), C.UTM_CRS, decode)
    cells["kelp_frac"] = fields[0]
    cells["prob"] = fields[1] if has_prob else np.nan
    cells["coverage"] = coverage
    cells["covered"] = coverage >= MIN_COVERAGE
    cells["pred"] = cells.covered & (cells.kelp_frac >= CALL_KELP)
    print(f"Cells with a prediction: {cells.covered.sum():,} of {len(cells):,}")
    print(cells.groupby("role").covered.agg(["sum", "size"]).rename(columns={"sum": "covered", "size": "cells"})
          .to_string())

    check_class_values(cells, args)
    shift_check(grids, cells, decode)
    kelp_outside_habitat(grids, cells, decode)
    table = scores(cells, has_prob, args.year)

    tag = f"{args.name}_{args.year}Q{args.quarter}"
    title = f"{args.name}, {args.year} Q{args.quarter} vs Kelpwatch"
    out_cells = C.PROCESSED / "predictions" / f"{tag}_cells.csv"
    out_cells.parent.mkdir(exist_ok=True)
    keep = ["station", "block_id", "stretch", "role", "x", "y", "label", "area", "kelp_frac", "prob", "coverage"]
    cells[keep].assign(pred=cells.pred.where(cells.covered).astype(float)).to_csv(out_cells, index=False)
    table.to_csv(C.OUTPUTS / f"scores_{tag}.csv", index=False)
    (C.OUTPUTS / "figures").mkdir(parents=True, exist_ok=True)
    plot_maps(cells, table, C.OUTPUTS / "figures" / f"pred_{tag}.png", title)
    if has_prob:
        plot_reliability(cells, C.OUTPUTS / "figures" / f"reliability_{tag}.png", title)

    cols = ["group", "note", "scored", "precision", "recall", "f1", "kelpwatch_footprint_km2", "pred_footprint_km2",
            "sparse_called_kelp"] + (["ece", "brier", "errors_caught", "errors_caught_random", "p_value"] if has_prob else [])
    print("\n" + table[cols].to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    print(f"\nWrote {out_cells.relative_to(C.ROOT)}, outputs/scores_{tag}.csv, outputs/figures/pred_{tag}.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Score a Studio kelp prediction against Kelpwatch.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inspect", help="print bands, CRS, nodata and values of the prediction files")
    i.add_argument("paths", nargs="+", help=".tif files, folders or .zip downloads")
    s = sub.add_parser("score", help="score one quarter's prediction against Kelpwatch")
    s.add_argument("paths", nargs="+", help=".tif files, folders or .zip downloads")
    s.add_argument("--year", type=int, required=True)
    s.add_argument("--quarter", type=int, default=2, choices=[1, 2, 3, 4])
    s.add_argument("--name", default="studio", help="model tag for the output file names")
    s.add_argument("--class-band", type=int, default=1, help="band holding the class (1-based)")
    s.add_argument("--present-value", type=float, default=1, help="class value for kelp present")
    s.add_argument("--absent-value", type=float, default=0, help="class value for kelp absent")
    s.add_argument("--prob", choices=["none", "kelp", "confidence"], default="confidence",
                   help="kelp: a band holds P(present); confidence: a band holds P(predicted class)")
    s.add_argument("--prob-band", type=int, default=2, help="band holding the probability (1-based)")
    s.add_argument("--prob-scale", type=float, default=254, help="probability = (value - offset) / scale")
    s.add_argument("--prob-offset", type=float, default=1, help="see --prob-scale (Studio: (value - 1) / 254)")
    args = ap.parse_args()
    if args.cmd == "inspect":
        inspect(args.paths)
    else:
        score(args)
