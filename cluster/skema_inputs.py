#!/usr/bin/env python
"""README "Still to do" item 5 (protocols/exploratory/exploratory_skema_2024.md), step 1: the Sentinel-2 scenes SKeMa is given.

Input:  <dataset>/windows/<group>/<window>/metadata.json, items.json     the scenes each window read, in order
        <dataset>/windows/<group>/<window>/layers/sentinel2_l2a*/<bands>/geotiff.tif   the stored bands (reader check)
        Planetary Computer Sentinel-2 L2A (network): ten scenes, each read over one box
Output: <out>/scenes.json                 the scenes, their boxes and tile counts, and each window's scenes per period
        <out>/inputs/<scene>/skema/<item>_B2B3B4B8.tif          B02, B03, B04, B08 at 10 m  } as SKeMa's own
        <out>/inputs/<scene>/skema/<item>_B5B6B7B8A_B11B12.tif  six bands at 20 m           } extraction writes them
        <out>/inputs/<scene>/valid.tif    1 where all five bands SKeMa reads have data (10 m)
        <out>/inputs/<scene>/scl.tif      Sentinel-2's scene classification (20 m)
        <out>/reader_check.csv            the new reads against the stored bands, per window and period

    $VENV/bin/python cluster/skema_inputs.py --dataset $DATASET --group predict_2024 --out $PROJ/results/skema_2024

A scene is the tile of the window's own UTM zone (T10SGD or T11SKU) from the same satellite pass as an item the window
read, so SKeMa sees unresampled pixels on the window's own 10 m grid. Each scene is read over a box: the windows that
list it plus at least MARGIN pixels (one SKeMa tile) on every side, with its corner on a multiple of SKeMa's stride
from the scene's corner. SKeMa cuts tiles every STEP pixels from the raster's corner, so the tiles that reach a window
are the ones a whole-scene run would cut, and none of them is padded.

Values follow SKeMa's band extraction for processing baseline 4.0 and later: raw minus 1000, clipped at 0, uint16, no
nodata tag (SKeMa copies the tag to its map, where 0 is a class).

Reader check: for a window period whose only item is its own zone's tile, the new B02, B03, B04 and B08 must be within
1 DN of the stored ones on at least 99.9% of pixels (rslearn stores a dark valid pixel as 1 where this stores 0). The
script exits 1 otherwise, or if fewer than 10 window periods per zone could be checked. Other window periods (they
read the other zone's tile, or more than one item) get the median absolute difference, reported only.
"""

import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import planetary_computer
import rasterio
import requests
from affine import Affine
from rasterio.windows import Window

LAYER = "sentinel2_l2a"
TILE_OF = {32610: "T10SGD", 32611: "T11SKU"}  # the tile SKeMa gets in each UTM zone
CORNER = {"T10SGD": (699960.0, 3900000.0), "T11SKU": (199980.0, 3900000.0)}  # upper-left corner (m); checked on read
SIDE = 10980  # 10 m pixels per tile side
TILE, STEP, MARGIN = 512, 256, 512  # SKeMa's tile and stride (segment(): 512 px, overlap 0.5); the margin kept
WINDOW_PX = 128
B10 = ["B02", "B03", "B04", "B08"]
B20 = ["B05", "B06", "B07", "B8A", "B11", "B12"]
CLOUD = (3, 8, 9, 10)  # scene classification: cloud shadow, cloud medium and high probability, thin cirrus
PERIODS = [["2024-04-01T12:00:00+00:00", "2024-05-01T12:00:00+00:00"],
           ["2024-05-01T12:00:00+00:00", "2024-05-31T12:00:00+00:00"],
           ["2024-05-31T12:00:00+00:00", "2024-06-30T12:00:00+00:00"]]
# The ten scenes of protocols/exploratory/exploratory_skema_2024.md; the script stops if the windows' items give any other set.
SCENES = {
    "T10SGD_20240410": "S2A_MSIL2A_20240410T183921_R070_T10SGD_20240411T021526",
    "T10SGD_20240525": "S2B_MSIL2A_20240525T183919_R070_T10SGD_20240525T231748",
    "T10SGD_20240619": "S2A_MSIL2A_20240619T183921_R070_T10SGD_20240620T022222",
    "T11SKU_20240402": "S2B_MSIL2A_20240402T182919_R027_T11SKU_20240402T234549",
    "T11SKU_20240410": "S2A_MSIL2A_20240410T183921_R070_T11SKU_20240411T021346",
    "T11SKU_20240507": "S2A_MSIL2A_20240507T182921_R027_T11SKU_20240508T014918",
    "T11SKU_20240525": "S2B_MSIL2A_20240525T183919_R070_T11SKU_20240525T231758",
    "T11SKU_20240616": "S2A_MSIL2A_20240616T182921_R027_T11SKU_20240617T021516",
    "T11SKU_20240619": "S2A_MSIL2A_20240619T183921_R070_T11SKU_20240620T022222",
    "T11SKU_20240629": "S2A_MSIL2A_20240629T183921_R070_T11SKU_20240630T032127",
}
# No window read T11SKU of 19 June itself (53 zone-11 windows read T10SGD of that pass), so its files come from the
# Planetary Computer catalogue, checked against the pass.
EXTRA = "T11SKU_20240619"
EXTRA_PASS = {"s2:mgrs_tile": "11SKU", "sat:relative_orbit": 70, "s2:datatake_id": "GS2A_20240619T183921_046971_N05.10"}
STAC_ITEM = "https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a/items/"
EXPECT_WINDOWS, EXPECT_TILES = 153, 1324
MIN_WITHIN_1, MIN_EXACT_PER_ZONE = 0.999, 10
NAME = re.compile(r"^(S2[AB])_MSIL2A_(\d{8})T(\d{6})_(R\d{3})_(T[0-9A-Z]{5})_\d{8}T\d{6}$")


def parts(name):
    """(satellite pass, tile, sensing date) of a Planetary Computer item name."""
    m = NAME.match(name)
    assert m, f"unexpected item name {name}"
    sat, day, clock, orbit, tile = m.groups()
    return (sat, day + "T" + clock, orbit), tile, day


def n_tiles(size):
    """Tiles SKeMa cuts along one axis (engine.py generate_tiles)."""
    return 1 if size <= TILE else (size - TILE + STEP - 1) // STEP + 1


def load_windows(root):
    """Per window: its zone, pixel bounds, and per period the scenes to use, in rslearn's order."""
    scene_of_pass = {}
    for key, name in SCENES.items():
        p, tile, day = parts(name)
        assert key == f"{tile}_{day}" and (p, tile) not in scene_of_pass, key
        scene_of_pass[p, tile] = key
    windows, hrefs = {}, {}
    for w in sorted(q for q in root.iterdir() if q.is_dir()):
        meta = json.loads((w / "metadata.json").read_text())
        pr, b = meta["projection"], meta["bounds"]
        epsg = int(pr["crs"].split(":")[1])
        assert epsg in TILE_OF and pr["x_resolution"] == 10 and pr["y_resolution"] == -10, f"{w.name}: {pr}"
        assert b[2] - b[0] == WINDOW_PX and b[3] - b[1] == WINDOW_PX, f"{w.name}: bounds {b}"
        layers = [q for q in json.loads((w / "items.json").read_text()) if q["layer_name"] == LAYER]
        assert len(layers) == 1, f"{w.name}: {len(layers)} {LAYER} layers"
        groups = layers[0]["serialized_item_groups"]
        assert layers[0]["group_time_ranges"] == PERIODS and len(groups) == 3, f"{w.name}: periods differ"
        periods, exact = [], []
        for g in groups:
            assert g, f"{w.name}: a period with no item"
            order = []
            for it in g:
                p, tile, _ = parts(it["name"])
                key = scene_of_pass.get((p, TILE_OF[epsg]))
                assert key is not None, f"{w.name}: {it['name']} has no scene in {TILE_OF[epsg]}"
                if key not in order:
                    order.append(key)
                if it["name"] == SCENES[key]:
                    hrefs.setdefault(key, it["asset_urls"])
                    assert hrefs[key] == it["asset_urls"], f"{it['name']}: asset URLs differ between windows"
            periods.append(order)
            exact.append(len(g) == 1 and g[0]["name"] == SCENES[order[0]])
        windows[w.name] = {"epsg": epsg, "bounds": b, "periods": periods, "exact": exact}
    return windows, hrefs


def boxes(windows):
    """Per scene: the box (col0, row0, width, height in the scene's 10 m pixels) around the windows that list it."""
    out = {}
    for key, name in SCENES.items():
        tile = parts(name)[1]
        x0, y0 = CORNER[tile]
        epsg = {v: k for k, v in TILE_OF.items()}[tile]
        mine = [w for w in windows.values() if w["epsg"] == epsg and any(key in p for p in w["periods"])]
        assert mine, f"{key}: no window lists it"
        # Window bounds are 10 m pixel coordinates (x east, y south, so rows are negative northings).
        c_lo = min(w["bounds"][0] for w in mine) - int(x0 // 10)
        c_hi = max(w["bounds"][2] for w in mine) - int(x0 // 10)
        r_lo = min(w["bounds"][1] for w in mine) + int(y0 // 10)
        r_hi = max(w["bounds"][3] for w in mine) + int(y0 // 10)
        c0, r0 = STEP * ((c_lo - MARGIN) // STEP), STEP * ((r_lo - MARGIN) // STEP)
        c1 = min(STEP * -((c_hi + MARGIN) // -STEP), SIDE)
        r1 = min(STEP * -((r_hi + MARGIN) // -STEP), SIDE)
        assert c0 >= 0 and r0 >= 0, f"{key}: the box leaves the scene"
        assert min(c_lo - c0, r_lo - r0, c1 - c_hi, r1 - r_hi) >= MARGIN, f"{key}: under {MARGIN} px of margin"
        assert c0 % 2 == 0 and r0 % 2 == 0 and (c1 - c0) % 2 == 0 and (r1 - r0) % 2 == 0, f"{key}: not on the 20 m grid"
        out[key] = {"name": name, "tile": tile, "epsg": epsg, "box": [c0, r0, c1 - c0, r1 - r0],
                    "transform": [10.0, 0.0, x0 + 10 * c0, 0.0, -10.0, y0 - 10 * r0], "windows": len(mine),
                    "tiles": n_tiles(c1 - c0) * n_tiles(r1 - r0)}
    return out


def read_box(href, tile, epsg, res, box, dtype):
    """One band of a scene over its box, with the file's grid checked against the tile's."""
    x0, y0 = CORNER[tile]
    k = res // 10
    with rasterio.open(planetary_computer.sign(href)) as ds:
        assert ds.count == 1 and ds.dtypes[0] == dtype, f"{href}: {ds.count} band(s), {ds.dtypes}"
        assert ds.crs.to_epsg() == epsg and ds.width == SIDE // k and ds.height == SIDE // k, f"{href}: grid"
        assert ds.transform.almost_equals(Affine(res, 0, x0, 0, -res, y0)), f"{href}: transform {ds.transform}"
        a = ds.read(1, window=Window(box[0] // k, box[1] // k, box[2] // k, box[3] // k))
    assert a.shape == (box[3] // k, box[2] // k), f"{href}: read {a.shape}"
    return a


def write(path, arrs, epsg, tf, dtype):
    with rasterio.open(path, "w", driver="GTiff", width=arrs[0].shape[1], height=arrs[0].shape[0], count=len(arrs),
                       dtype=dtype, crs=f"EPSG:{epsg}", transform=tf, compress="lzw") as dst:  # no nodata tag
        for b, a in enumerate(arrs, 1):
            dst.write(a.astype(dtype), b)


def window_slice(w, scene):
    """Rows and columns of a window inside a scene's box."""
    x0, y0 = CORNER[scene["tile"]]
    c = w["bounds"][0] - int(x0 // 10) - scene["box"][0]
    r = w["bounds"][1] + int(y0 // 10) - scene["box"][1]
    assert 0 <= c and c + WINDOW_PX <= scene["box"][2] and 0 <= r and r + WINDOW_PX <= scene["box"][3]
    return slice(r, r + WINDOW_PX), slice(c, c + WINDOW_PX)


def stored_bands(wdir, period):
    """The stored B02, B03, B04, B08 of one window period (rslearn's harmonized values), with its grid."""
    files = sorted((wdir / "layers" / (LAYER if period == 0 else f"{LAYER}.{period}")).glob("*/geotiff.tif"))
    assert len(files) == 1, f"{wdir.name} period {period}: {len(files)} stored files"
    names = files[0].parent.name.split("_")
    with rasterio.open(files[0]) as ds:
        assert ds.count == len(names), f"{files[0]}: {ds.count} bands, folder names {len(names)}"
        return ds.read([names.index(b) + 1 for b in B10]), ds.transform, ds.crs.to_epsg()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--group", default="predict_2024")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    root, out = Path(a.dataset) / "windows" / a.group, Path(a.out)
    assert out.is_dir() and not (out / "inputs").exists() and not (out / "scenes.json").exists(), f"{out}: not empty"

    windows, hrefs = load_windows(root)
    scenes = boxes(windows)
    total = sum(s["tiles"] for s in scenes.values())
    for key, s in scenes.items():
        print(f"{key}: {s['windows']} windows, box {s['box']}, {s['tiles']} tiles")
    assert len(windows) == EXPECT_WINDOWS and total == EXPECT_TILES, f"{len(windows)} windows, {total} tiles"
    assert set(hrefs) == set(SCENES) - {EXTRA}, f"scenes with files from the windows: {sorted(hrefs)}"
    it = requests.get(STAC_ITEM + SCENES[EXTRA], timeout=120)
    it.raise_for_status()
    it = it.json()
    assert it["id"] == SCENES[EXTRA] and all(it["properties"][k] == v for k, v in EXTRA_PASS.items()), \
        f"{SCENES[EXTRA]}: the catalogue item is not the expected pass"
    hrefs[EXTRA] = {k: v["href"] for k, v in it["assets"].items()}

    rows, t0 = [], time.time()
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="5",
                      GDAL_HTTP_TIMEOUT="300"):
        for key, s in scenes.items():
            h = hrefs[key]
            head, tail = s["name"][:26], "_".join(s["name"].split("_")[3:]) + ".SAFE/"  # <orbit>_<tile>_<time>
            for b in B10 + B20 + ["SCL"]:
                assert f"/{head}_N" in h[b] and tail in h[b] and f"_{b}_" in h[b], f"{key}: {h[b]} is not its {b}"
                base = re.search(r"_N(\d{4})_", h[b])
                assert base and int(base.group(1)) >= 400, f"{key}: processing baseline of {h[b]}"
            raw10 = np.stack([read_box(h[b], s["tile"], s["epsg"], 10, s["box"], "uint16") for b in B10])
            raw20 = np.stack([read_box(h[b], s["tile"], s["epsg"], 20, s["box"], "uint16") for b in B20])
            scl = read_box(h["SCL"], s["tile"], s["epsg"], 20, s["box"], "uint8")
            # SKeMa's band_extraction for baseline >= 4.0: raw minus 1000, clipped at 0.
            new10 = np.clip(raw10.astype(np.int32) - 1000, 0, None).astype(np.uint16)
            new20 = np.clip(raw20.astype(np.int32) - 1000, 0, None).astype(np.uint16)
            up = lambda x: np.repeat(np.repeat(x, 2, axis=0), 2, axis=1)  # 20 m onto 10 m, nearest (as SKeMa reads B05)
            valid = (raw10 > 0).all(0) & (up(raw20[0]) > 0)
            tf10 = Affine(*s["transform"])
            tf20 = Affine(20.0, 0.0, tf10.c, 0.0, -20.0, tf10.f)
            d = out / "inputs" / key
            (d / "skema").mkdir(parents=True)
            write(d / "skema" / f"{s['name']}_B2B3B4B8.tif", list(new10), s["epsg"], tf10, "uint16")
            write(d / "skema" / f"{s['name']}_B5B6B7B8A_B11B12.tif", list(new20), s["epsg"], tf20, "uint16")
            write(d / "valid.tif", [valid], s["epsg"], tf10, "uint8")
            write(d / "scl.tif", [scl], s["epsg"], tf20, "uint8")

            cloud, listed = np.isin(up(scl), CLOUD), np.zeros(valid.shape, bool)
            for name, w in windows.items():
                if w["epsg"] != s["epsg"] or not any(key in p for p in w["periods"]):
                    continue
                sl = window_slice(w, s)
                listed[sl] = True
                for g, order in enumerate(w["periods"]):
                    if order[0] != key:
                        continue
                    old, tf, epsg = stored_bands(root / name, g)
                    assert epsg == s["epsg"] and old.shape == (4, WINDOW_PX, WINDOW_PX) and tf.almost_equals(
                        Affine(10, 0, 10 * w["bounds"][0], 0, -10, -10 * w["bounds"][1])), f"{name}: stored grid"
                    diff = np.abs(old.astype(np.int32) - new10[(slice(None), *sl)].astype(np.int32))
                    rows.append({"window": name, "period": g + 1, "scene": key, "zone": s["epsg"],
                                 "exact": bool(w["exact"][g]), "share_equal": float((diff == 0).mean()),
                                 "share_within_1": float((diff <= 1).mean()), "median_abs_diff": float(np.median(diff)),
                                 "share_valid": float(valid[sl].mean())})
            m = listed & valid
            s["valid_share_in_windows"] = float(valid[listed].mean())
            s["cloud_share_in_windows"] = float(cloud[m].mean()) if m.any() else None
            print(f"{key}: read and written, {time.time() - t0:.0f} s so far; valid {s['valid_share_in_windows']:.3f} "
                  f"and cloud {s['cloud_share_in_windows']} of its windows' pixels", flush=True)

    with open(out / "reader_check.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    (out / "scenes.json").write_text(json.dumps(
        {"group": a.group, "tile": TILE, "step": STEP, "margin": MARGIN, "cloud_classes": CLOUD, "tiles": total,
         "scenes": scenes, "windows": windows}, indent=1) + "\n")
    bad = [r for r in rows if r["exact"] and r["share_within_1"] < MIN_WITHIN_1]
    fail = bool(bad)
    for zone in TILE_OF:
        ex = [r for r in rows if r["exact"] and r["zone"] == zone]
        other = [r for r in rows if not r["exact"] and r["zone"] == zone]
        print(f"reader check, zone {zone}: {len(ex)} window periods on their own tile, "
              f"lowest share within 1 DN {min((r['share_within_1'] for r in ex), default=float('nan')):.5f}, "
              f"lowest share equal {min((r['share_equal'] for r in ex), default=float('nan')):.5f}; "
              f"{len(other)} others, median absolute difference up to "
              f"{max((r['median_abs_diff'] for r in other), default=float('nan')):.0f} DN (reported only)")
        fail |= len(ex) < MIN_EXACT_PER_ZONE
    for r in bad[:20]:
        print(f"FAILED: {r['window']} period {r['period']} ({r['scene']}): {r['share_within_1']:.5f} within 1 DN")
    print(f"wrote {out}/scenes.json, reader_check.csv and inputs/ ({total} tiles in {len(scenes)} scenes)")
    sys.exit(1 if fail else 0)
