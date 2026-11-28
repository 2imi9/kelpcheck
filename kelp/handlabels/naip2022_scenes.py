"""Exploratory, after the NAIP 2022 estimate (docs/hand_labels.md, "A first look at why"): what the three Sentinel-2
scenes OlmoEarth read show on the beds where, in 2022 Q2, it mapped less kelp than Kelpwatch and NAIP.

The beds are the 1 km blocks (x // 1000, y // 1000 in EPSG:32611) holding the 135 census cells where Kelpwatch calls
kelp and OlmoEarth (at least 3 of the 5 base runs) does not. In those blocks every scored cell of a year is put in a
group by that year's two maps: missed (Kelpwatch kelp, OlmoEarth none), both_kelp, oe_only and both_none. For 2022
and 2024, each cell's 30 m square is read from the three monthly Sentinel-2 mosaics of its prediction window in the
Landsat dataset (rsl_landsat, which holds the Sentinel-2 windows the base runs predicted from), as the area-weighted
mean of the 10 m pixels it overlaps, in reflectance (rslearn's harmonized values / 10000). A square that reaches past
its window or onto a pixel with every band 0 is left out. The kelp signal is near-infrared minus red (B08 - B04): open
water sits near or below 0 and floating canopy above it. In zone 10 windows only the centre is reprojected and the
square is laid on the zone 10 grid, a few degrees off the true footprint. "Above water" means above the 95th
percentile of the both_none cells of the same blocks, year and month. Reported only: no number carries a decision.

Input:  data/processed/predictions/ts_base_<k>_<year>Q2_cells.csv (k = 0..4), the 2022 hand-label key.csv,
        <dataset>/windows/predict_<year>/<window>/{items.json, layers/sentinel2_l2a[.1|.2]/<bands>/geotiff.tif}
Output: <out>/cells.csv (one row per cell, year and month), <out>/scenes.csv (each window's scenes per month),
        <out>/summary.json; the summary is also printed.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform as warp_transform

from kelp.config import ROOT
from kelp.metrics import ABSENT, PRESENT

YEARS = (2022, 2024)
RUNS = 5
WIN = 1280  # prediction window side, m (128 pixels of 10 m)
HALF = 15.0  # half a 30 m cell, m
LAYER = "sentinel2_l2a"
MONTHS = 3
GROUPS = ("missed", "both_kelp", "oe_only", "both_none")
PRED = ROOT / "data" / "processed" / "predictions"


def group_of(kw, oe):
    """A cell's group from Kelpwatch's label (PRESENT / ABSENT) and OlmoEarth's call (True = kelp)."""
    if kw == PRESENT:
        return "both_kelp" if oe else "missed"
    if kw == ABSENT:
        return "oe_only" if oe else "both_none"
    return None


def window_name(zone, x, y):
    """The prediction window holding point (x, y) of UTM zone `zone` (windows are named z<zone>_<col>_<row>)."""
    return f"z{zone}_{int(np.floor(x / WIN))}_{int(np.floor(y / WIN))}"


def square_mean(arr, tf, x, y, half=HALF):
    """Area-weighted mean per band of the pixels the square of side 2 * half around (x, y) overlaps, for an array
    (bands, rows, cols) on a north-up grid `tf`. None if the square leaves the array or touches a pixel whose bands
    are all 0."""
    px, py = tf.a, -tf.e
    c0, c1 = (x - half - tf.c) / px, (x + half - tf.c) / px
    r0, r1 = (tf.f - (y + half)) / py, (tf.f - (y - half)) / py
    if c0 < 0 or r0 < 0 or c1 > arr.shape[2] or r1 > arr.shape[1]:
        return None
    cols = np.arange(int(np.floor(c0)), int(np.ceil(c1)))
    rows = np.arange(int(np.floor(r0)), int(np.ceil(r1)))
    wc = np.minimum(cols + 1, c1) - np.maximum(cols, c0)
    wr = np.minimum(rows + 1, r1) - np.maximum(rows, r0)
    block = arr[:, rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1].astype(float)
    if not block.any(axis=0).all():
        return None
    w = np.outer(wr, wc)
    return (block * w).sum(axis=(1, 2)) / w.sum()


def cells_of(year):
    """Every scored cell of a year with Kelpwatch's label, OlmoEarth's call (>= 3 of 5 runs) and the runs' means."""
    runs = [pd.read_csv(PRED / f"ts_base_{k}_{year}Q2_cells.csv") for k in range(RUNS)]
    base = runs[0][["station", "x", "y", "label"]].copy()
    for k, r in enumerate(runs[1:], 1):
        assert (r.station.to_numpy() == base.station.to_numpy()).all(), f"ts_base_{k} {year}: other cells"
    base["oe_votes"] = sum(r.pred.to_numpy() for r in runs).astype(int)
    base["kelp_frac"] = np.mean([r.kelp_frac.to_numpy() for r in runs], axis=0)
    base["prob"] = np.mean([r.prob.to_numpy() for r in runs], axis=0)
    base["group"] = [group_of(kw, v >= 3) for kw, v in zip(base.label, base.oe_votes)]
    return base[base.group.notna()].reset_index(drop=True)


def scenes_of(win_dir):
    """Per month: the scene names of the window's mosaic and their dates (YYYY-MM-DD)."""
    items = json.loads((win_dir / "items.json").read_text())
    layer = [lay for lay in items if lay.get("layer_name") == LAYER]
    assert len(layer) == 1, f"{win_dir}: no single {LAYER} entry in items.json"
    out = []
    for g in layer[0]["serialized_item_groups"]:
        names = [it["name"] for it in g]
        dates = sorted({f"{n.split('_')[2][:4]}-{n.split('_')[2][4:6]}-{n.split('_')[2][6:8]}" for n in names})
        out.append((";".join(names), ";".join(dates)))
    return out


def read_months(win_dir):
    """The window's monthly rasters: list of (band names, array, transform, crs), one per month present."""
    out = []
    for m in range(MONTHS):
        d = win_dir / "layers" / (LAYER if m == 0 else f"{LAYER}.{m}")
        tifs = sorted(d.glob("*/geotiff.tif"))
        if not tifs:
            out.append(None)
            continue
        assert len(tifs) == 1, f"{d}: {len(tifs)} band sets"
        stamp = json.loads((tifs[0].parent / "metadata.json").read_text())["timestamps"][0][0][:10]
        with rasterio.open(tifs[0]) as src:
            out.append((tifs[0].parent.name.split("_"), src.read(), src.transform, src.crs, stamp))
    return out


def sample_year(year, cells, dataset):
    """One row per cell and month with the scene and the cell's reflectances; plus the windows' scenes."""
    root = Path(dataset) / "windows" / f"predict_{year}"
    lon, _ = warp_transform("EPSG:32611", "EPSG:4326", cells.x.tolist(), cells.y.tolist())
    x10, y10 = warp_transform("EPSG:32611", "EPSG:32610", cells.x.tolist(), cells.y.tolist())
    where = []
    for i, c in cells.iterrows():
        tries = [(10, x10[i], y10[i]), (11, c.x, c.y)]
        if lon[i] >= -120:
            tries.reverse()
        name = next((window_name(z, x, y) for z, x, y in tries if (root / window_name(z, x, y)).is_dir()), None)
        where.append(name)
    cells = cells.assign(window=where)
    rows, scenes = [], []
    for name, part in cells.groupby("window", dropna=False):
        if not isinstance(name, str):
            rows += [dict(year=year, station=s, month=m, seen=False, note="no window") for s in part.station
                     for m in range(MONTHS)]
            continue
        win_dir = root / name
        sc, months = scenes_of(win_dir), read_months(win_dir)
        for m in range(MONTHS):
            scene, dates = sc[m] if m < len(sc) else ("", "")
            scenes.append(dict(year=year, window=name, month=m, scenes=scene, dates=dates))
            if months[m] is None:
                rows += [dict(year=year, station=s, window=name, month=m, dates=dates, seen=False, note="no raster")
                         for s in part.station]
                continue
            bands, arr, tf, crs, stamp = months[m]
            assert stamp in dates.split(";"), f"{win_dir} month {m}: raster dated {stamp}, items.json says {dates}"
            xs, ys = warp_transform("EPSG:32611", crs, part.x.tolist(), part.y.tolist())
            for s, x, y in zip(part.station, xs, ys):
                v = square_mean(arr, tf, x, y)
                row = dict(year=year, station=s, window=name, month=m, dates=dates, seen=v is not None,
                           note="" if v is not None else "edge or empty")
                if v is not None:
                    row.update({b: float(r) / 10000 for b, r in zip(bands, v)})
                rows.append(row)
    assert any("B08" in r for r in rows), f"{year}: no cell was read"
    out = pd.DataFrame(rows).merge(cells.drop(columns="window"), on="station", how="left")
    out["nir_red"] = out.B08 - out.B04
    return out, pd.DataFrame(scenes)


def q(s, p):
    return None if s.empty else round(float(np.percentile(s, p)), 4)


def summarize(df, missed_xy, blocks):
    """The numbers the docs report: per year and month, each group's kelp signal, and the beds' own lines."""
    out = {"blocks": len(blocks), "years": {}}
    for year, yd in df.groupby("year"):
        seen = yd[yd.seen]
        y = {"cells": {g: int(yd[yd.month == 0].group.eq(g).sum()) for g in GROUPS},
             "not_seen": int((~yd.seen).sum()), "months": [], "any_month_above_water": {}}
        above = []
        for m, md in seen.groupby("month"):
            water = q(md[md.group == "both_none"].nir_red, 95)
            line = {"month": int(m), "dates": sorted(set(";".join(md.dates.dropna()).split(";")) - {""}),
                    "water_p95": water,
                    "water_blue_median": q(md[md.group == "both_none"].B02, 50)}
            for g in GROUPS:
                s = md[md.group == g].nir_red
                line[g] = {"n": int(s.size), "nir_red_q25_q50_q75": [q(s, 25), q(s, 50), q(s, 75)],
                           "above_water": None if water is None or s.empty else round(float((s > water).mean()), 3)}
            out_m = md.assign(above=md.nir_red > water if water is not None else False)
            above.append(out_m[["station", "group", "above"]])
            y["months"].append(line)
        if above:
            a = pd.concat(above).groupby(["station", "group"]).above.any().reset_index()
            y["any_month_above_water"] = {g: round(float(a[a.group == g].above.mean()), 3)
                                          for g in GROUPS if (a.group == g).any()}
        y["mean_kelp_frac"] = {g: round(float(yd[(yd.month == 0) & (yd.group == g)].kelp_frac.mean()), 3)
                               for g in GROUPS if ((yd.month == 0) & (yd.group == g)).any()}
        out["years"][str(year)] = y
    first = df[(df.year == 2024) & (df.month == 0)]
    first = first[[(x, y) in missed_xy for x, y in zip(first.x, first.y)]]  # by place, not by station id
    out["key_missed_cells_in_2024"] = {g: int(first.group.eq(g).sum()) for g in GROUPS}
    out["key_missed_cells_in_2024"]["not_scored"] = int(len(missed_xy) - len(first))
    beds = []
    all22 = df[(df.year == 2022) & (df.month == 0)]
    d22 = df[(df.year == 2022) & df.seen]
    for b in blocks:
        bd = d22[d22.block == b]
        line = {"block": b, "missed": int(((all22.block == b) & (all22.group == "missed")).sum()), "months": []}
        for m, md in bd.groupby("month"):
            line["months"].append({"dates": sorted(set(";".join(md.dates.dropna()).split(";")) - {""}),
                                   **{g: q(md[md.group == g].nir_red, 50) for g in GROUPS},
                                   "water_blue": q(md[md.group == "both_none"].B02, 50)})
        beds.append(line)
    out["beds_2022"] = sorted(beds, key=lambda d: -d["missed"])
    return out


def show(s):
    print(f"Beds: {s['blocks']} blocks of 1 km holding the 135 missed census cells of 2022")
    for year, y in s["years"].items():
        print(f"== {year}: cells {y['cells']}, cell-months not read {y['not_seen']}")
        for line in y["months"]:
            parts = [f"{g} {line[g]['nir_red_q25_q50_q75'][1]} (above water {line[g]['above_water']}, n {line[g]['n']})"
                     for g in GROUPS]
            print(f"  month {line['month']} {','.join(line['dates'])}: water p95 {line['water_p95']}, "
                  f"water blue {line['water_blue_median']}; NIR - red median: " + "; ".join(parts))
        print(f"  above water in any month: {y['any_month_above_water']}; runs' mean kelp_frac: {y['mean_kelp_frac']}")
    print(f"The 135 missed cells in 2024: {s['key_missed_cells_in_2024']}")
    print("2022 beds, most missed cells first (NIR - red median per month: missed / both_kelp / both_none; water blue):")
    for b in s["beds_2022"][:10]:
        ms = "; ".join(f"{','.join(m['dates'])} {m['missed']} / {m['both_kelp']} / {m['both_none']}; {m['water_blue']}"
                       for m in b["months"])
        print(f"  {b['block']} ({b['missed']} missed): {ms}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dataset", required=True, help="the Landsat dataset (rsl_landsat) with predict_<year> windows")
    ap.add_argument("--key", required=True, type=Path, help="the 2022 hand-label key.csv")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    assert not a.out.exists(), f"{a.out} exists"
    key = pd.read_csv(a.key)
    missed = key[(key.stratum == "disagree") & (key.kelpwatch == 1) & (key.olmoearth == 0)]
    assert len(missed) == 135, f"{len(missed)} missed cells in the key, not 135"
    block = lambda x, y: f"{int(x // 1000)}_{int(y // 1000)}"
    blocks = sorted({block(x, y) for x, y in zip(missed.x, missed.y)})
    frames, scene_frames = [], []
    for year in YEARS:
        cells = cells_of(year)
        cells["block"] = [block(x, y) for x, y in zip(cells.x, cells.y)]
        cells = cells[cells.block.isin(blocks)].reset_index(drop=True)
        assert len(cells), f"{year}: no scored cell in the beds"
        if year == 2022:
            got = set(cells[cells.group == "missed"].station)
            assert set(missed.station) <= got, "a missed census cell is not missed in the 2022 cells files"
        df, sc = sample_year(year, cells, a.dataset)
        frames.append(df)
        scene_frames.append(sc)
    df, scenes = pd.concat(frames, ignore_index=True), pd.concat(scene_frames, ignore_index=True)
    s = summarize(df, set(zip(missed.x, missed.y)), blocks)
    a.out.mkdir(parents=True)
    df.to_csv(a.out / "cells.csv", index=False)
    scenes.to_csv(a.out / "scenes.csv", index=False)
    (a.out / "summary.json").write_text(json.dumps(s, indent=1))
    show(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
