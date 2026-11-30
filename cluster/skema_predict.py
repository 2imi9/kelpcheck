#!/usr/bin/env python
"""README "Still to do" item 5 (protocols/exploratory/exploratory_skema_2024.md), steps 2 to 5: SKeMa on each scene, then the maps.

    venv_skema/bin/python cluster/skema_predict.py time --weights <dir> --tiles 1324
    venv_skema/bin/python cluster/skema_predict.py run  --weights <dir> --out <out>
    venv_skema/bin/python cluster/skema_predict.py maps --out <out> --templates <dir> --aoi <sea polygon geojson>

time   Loads the Sentinel-2-only model with SKeMa's own loader and times one batch of 8 tiles. Exits 1 if --tiles
       tiles would take over LIMIT_S, so a slow node stops the job before any imagery is read. It also imports what
       the later steps need and checks that SKeMa's two British Columbia masks leave a square of each zone's coast
       unchanged.
run    Input:  <out>/scenes.json, <out>/inputs/<scene>/skema/ and valid.tif (cluster/skema_inputs.py)
       Output: <out>/scenes/skema_<scene>.tif   SKeMa's own map (uint8), written by its segment()
               <out>/scenes/p_<scene>.tif       P(kelp) before SKeMa's 0.5 cut (float32, NaN where no data)
               <out>/scenes/run.json            tiles, seconds and kelp pixels per scene, and the package versions
maps   Input:  the above, <out>/inputs/<scene>/scl.tif, the base runs' P(kelp) grid per UTM zone, the sea polygon
       Output: <out>/maps/skema_s2only/kelp_<EPSG>.tif         band 1 class (0/1), band 2 mean P(kelp); float32, NaN
               <out>/maps/skema_s2only_clear/kelp_<EPSG>.tif   the same over periods not marked cloud
               <out>/maps_periods/periods_<EPSG>.tif           periods with a value, and periods not marked cloud
               <out>/maps.json                                  pixel counts and the sea-pixel check

SKeMa runs as released, through skema.lib.segment() (512 px tiles every 256 px, halo 64, batch 8, kelp where the
stitched probability is above 0.5). Its loader is pointed at the checked weights file and cannot download. P(kelp) is
read from the two arrays SKeMa itself accumulates (a pass-through on DatasetInference._process_batch keeps a reference
to them), with SKeMa's own expression; run stops unless P > 0.5 equals the map SKeMa wrote at every pixel, which also
shows that its British Columbia masks changed nothing.

Maps. Per window and period, each pixel takes P from the first of the period's scenes (rslearn's order) that has data
there. The map is the mean over the periods that have a value, kelp where the mean is above 0.5. The second map
averages only periods whose pixel is not cloud shadow, cloud or cirrus in the scene that supplied it; a pixel with no
such period keeps the plain mean. maps exits 1 if a sea-polygon pixel has no value (as cluster/export_maps.py).
"""

import argparse
import ast
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from affine import Affine

MODEL = "model_s2bandsandindices_only"
WEIGHTS_SHA256 = "cc1fba3bbc7dbc97aade8872e06677d2907b3b92f1cb66d79b18fafb3ec78529"
# skema/cli.py, the Sentinel-2-only branch of main(); checked against the installed file before use.
MEAN10 = [208.88829040527344, 270.1573181152344, 152.23983764648438, 986.3375244140625, 326.3395690917969,
          0.05615551024675369, 0.16349990665912628, -0.16349990665912628, 1.635742425918579, 0.10964486002922058]
STD10 = [159.06369018554688, 218.41119384765625, 208.40899658203125, 1296.7060546875, 379.7621765136719,
         0.6531456708908081, 0.7117241024971008, 0.7117241024971008, 3.844733953475952, 0.39051857590675354]
LIMIT_S = 2 * 3600  # protocols/exploratory/exploratory_skema_2024.md: stop if the tiles would take over 2 hours
WINDOW_PX = 128
PACKAGES = ("skema-kelp", "torch", "torchvision", "timm", "segmentation-models-pytorch", "pytorch-lightning", "numpy",
            "rasterio", "geopandas", "shapely")


def ver(p):
    try:
        return importlib.metadata.version(p)
    except importlib.metadata.PackageNotFoundError:
        return "absent"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cli_constants():
    """The 10-channel mean and std lists in the installed skema/cli.py (they are local variables of main())."""
    src = (Path(importlib.util.find_spec("skema").submodule_search_locations[0]) / "cli.py").read_text()
    found = {"mean_per_channel": [], "std_per_channel": []}
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in found:
            v = ast.literal_eval(node.value)
            if len(v) == 10:
                found[node.targets[0].id].append(v)
    assert all(len(v) == 1 for v in found.values()), "skema/cli.py does not hold one 10-channel mean and std"
    return found["mean_per_channel"][0], found["std_per_channel"][0]


def setup(weights):
    """Point SKeMa's loader at the checked weights file, forbid downloads, and check its constants."""
    import torch
    import skema.model.loader as loader

    assert importlib.metadata.version("skema-kelp") == "0.4.0" and loader.__version__ == "0.4.0", "not SKeMa 0.4.0"
    folder = Path(weights).resolve()
    f = folder / f"modelS2Only_v{loader.__version__}.pth"
    assert f.is_file() and sha256(f) == WEIGHTS_SHA256, f"{f}: missing, or not the pinned weights"
    loader._CACHE_DIR = str(folder)  # the folder its _model_cache_path() looks in (default ~/.skema)
    assert loader._model_cache_path(f.name) == str(f), "SKeMa's loader would read another file"

    def refuse(*args, **kwargs):
        raise RuntimeError("SKeMa tried to download weights")

    urllib.request.urlretrieve = refuse  # the loader's only download call
    torch.set_num_threads(int(os.environ.get("SLURM_CPUS_PER_TASK", "1")))
    assert cli_constants() == (MEAN10, STD10), "the normalization constants differ from the installed skema/cli.py"
    print("versions:", ", ".join(f"{p} {ver(p)}" for p in PACKAGES),
          f"| torch threads {torch.get_num_threads()}", flush=True)
    return loader


def time_one_batch(a):
    import torch

    loader = setup(a.weights)
    import skema.inference.engine as engine
    import skema.lib  # noqa: F401  (an import error should stop the job here, not after the imagery is read)
    import pyproj  # noqa: F401  (what the maps step imports, for the same reason)
    import shapely
    from rasterio.crs import CRS
    from rasterio.features import geometry_mask  # noqa: F401
    from skema.masking import apply_depth_mask, apply_exclusion_zones

    from coverage import offsets  # noqa: F401

    assert callable(shapely.box), "the maps step needs shapely 2"
    assert str(engine.DEVICE) == "cpu", f"SKeMa would run on {engine.DEVICE}"
    # SKeMa's two British Columbia masks, which run after its 0.5 cut, on a 512 px square of each zone's coast: a
    # failure or a changed pixel should stop the job here, not after the first scene.
    for epsg, x0 in ((32610, 751160.0), (32611, 251180.0)):
        meta = {"crs": CRS.from_epsg(epsg), "transform": Affine(10.0, 0.0, x0, 0.0, -10.0, 3820000.0)}
        left = apply_depth_mask(apply_exclusion_zones(np.ones((512, 512), np.uint8), meta), meta)
        assert (left == 1).all(), f"SKeMa's British Columbia masks change pixels in EPSG:{epsg}"
    model = loader.load_model(MODEL)
    model.eval()
    torch.manual_seed(0)
    x = torch.randn(8, 10, 512, 512)
    with torch.no_grad():
        model(x)  # warm-up
        t = time.time()
        y = model(x)
        dt = time.time() - t
    assert tuple(y.shape) == (8, 1, 512, 512) and bool(torch.isfinite(y).all()), f"output {tuple(y.shape)}"
    total = dt / 8 * a.tiles
    print(f"SKeMa loaded with its own loader; one batch of 8 tiles took {dt:.1f} s ({dt / 8:.2f} s per tile); "
          f"{a.tiles} tiles would take {total / 60:.0f} min (limit {LIMIT_S / 60:.0f} min)")
    sys.exit(1 if total > LIMIT_S else 0)


def run(a):
    setup(a.weights)
    import skema.inference.engine as engine
    from skema.lib import segment

    assert str(engine.DEVICE) == "cpu", f"SKeMa would run on {engine.DEVICE}"
    out = Path(a.out).resolve()
    plan = json.loads((out / "scenes.json").read_text())
    (out / "scenes").mkdir()

    kept = {}
    original = engine.DatasetInference._process_batch

    def keep(self, tiles, coords, predictions, weight_accumulator):
        """SKeMa's own _process_batch, unchanged; only remembers the two arrays it adds into."""
        assert kept.setdefault("sum", predictions) is predictions and \
            kept.setdefault("weight", weight_accumulator) is weight_accumulator, "SKeMa changed arrays mid-scene"
        kept["tiles"] = kept.get("tiles", 0) + len(tiles)
        return original(self, tiles, coords, predictions, weight_accumulator)

    engine.DatasetInference._process_batch = keep
    report, t_all = {}, time.time()
    for key, s in plan["scenes"].items():
        own_path = out / "scenes" / f"skema_{key}.tif"
        kept.clear()
        t = time.time()
        # An absolute output name: segment() joins it to the input folder, and os.path.join then keeps it as it is.
        segment(str(out / "inputs" / key / "skema"), str(own_path), MEAN10, STD10, model_type=MODEL)
        seconds = time.time() - t
        with rasterio.open(own_path) as ds:
            own, tf, crs = ds.read(1), ds.transform, ds.crs
        assert tf.almost_equals(Affine(*s["transform"])) and own.shape == (s["box"][3], s["box"][2]), f"{key}: grid"
        total, weight = kept["sum"], kept["weight"]
        assert kept["tiles"] == s["tiles"], f"{key}: SKeMa cut {kept['tiles']} tiles, the plan has {s['tiles']}"
        assert total.dtype == np.float32 and weight.dtype == np.float32 and total.shape == own.shape, f"{key}: arrays"
        assert (weight > 0).all(), f"{key}: a pixel no tile covers"
        p = total / np.where(weight == 0, 1, weight)  # engine.py run_model_on_tiles, before its "> 0.5"
        differ = int(((p > 0.5).astype(np.uint8) != own).sum())
        assert differ == 0, f"{key}: P > 0.5 differs from SKeMa's own map on {differ} pixels"
        with rasterio.open(out / "inputs" / key / "valid.tif") as ds:
            assert ds.transform.almost_equals(tf) and ds.shape == own.shape, f"{key}: valid.tif grid"
            valid = ds.read(1) == 1
        with rasterio.open(out / "scenes" / f"p_{key}.tif", "w", driver="GTiff", width=own.shape[1],
                           height=own.shape[0], count=1, dtype="float32", crs=crs, transform=tf, nodata=np.nan,
                           compress="deflate") as dst:
            dst.write(np.where(valid, p, np.nan).astype("float32"), 1)
        report[key] = {"tiles": kept["tiles"], "seconds": round(seconds, 1), "valid_px": int(valid.sum()),
                       "kelp_px": int((own == 1).sum()), "kelp_px_valid": int(((own == 1) & valid).sum())}
        print(f"{key}: {report[key]}; P > 0.5 equals SKeMa's own map; {time.time() - t_all:.0f} s so far", flush=True)
    (out / "scenes" / "run.json").write_text(json.dumps(
        {"scenes": report, "versions": {p: ver(p) for p in PACKAGES},
         "weights_sha256": WEIGHTS_SHA256, "model": MODEL}, indent=1) + "\n")


def maps(a):
    import shapely
    import shapely.geometry
    import shapely.ops
    from pyproj import Transformer
    from rasterio.features import geometry_mask

    from coverage import offsets  # cluster/coverage.py

    out = Path(a.out).resolve()
    assert not (out / "maps").exists() and not (out / "maps_periods").exists(), f"{out}: maps exist"
    plan = json.loads((out / "scenes.json").read_text())
    cloud_classes = plan["cloud_classes"]
    half = {32610: shapely.box(-180, -90, -120.0, 90), 32611: shapely.box(-120.0, -90, 180, 90)}  # as export_maps.py
    aoi = shapely.geometry.shape(json.load(open(a.aoi))["features"][0]["geometry"])
    p_of, cloud_of, tf_of = {}, {}, {}
    for key, s in plan["scenes"].items():
        with rasterio.open(out / "scenes" / f"p_{key}.tif") as ds:
            assert ds.transform.almost_equals(Affine(*s["transform"])) and ds.crs.to_epsg() == s["epsg"], f"{key}: grid"
            p_of[key], tf_of[key] = ds.read(1), ds.transform
        with rasterio.open(out / "inputs" / key / "scl.tif") as ds:
            scl = ds.read(1)
        cloud_of[key] = np.isin(np.repeat(np.repeat(scl, 2, axis=0), 2, axis=1), cloud_classes)
        assert cloud_of[key].shape == p_of[key].shape, f"{key}: scl.tif is not half the 10 m grid"

    fail, report = False, {}
    for epsg in sorted(half):
        with rasterio.open(Path(a.templates) / f"p_kelp_{epsg}.tif") as ds:
            assert ds.crs.to_epsg() == epsg, f"template {epsg}: CRS {ds.crs}"
            base, tf, crs = np.isfinite(ds.read(1)), ds.transform, ds.crs
        shape = base.shape
        total, n = np.zeros(shape, np.float64), np.zeros(shape, np.uint8)
        total_clear, n_clear = np.zeros(shape, np.float64), np.zeros(shape, np.uint8)
        placed = np.zeros(shape, bool)
        for name, w in plan["windows"].items():
            if w["epsg"] != epsg:
                continue
            wtf = Affine(10.0, 0.0, 10.0 * w["bounds"][0], 0.0, -10.0, -10.0 * w["bounds"][1])
            r0, c0 = offsets(wtf, tf)
            assert 0 <= r0 and r0 + WINDOW_PX <= shape[0] and 0 <= c0 and c0 + WINDOW_PX <= shape[1], name
            here = (slice(r0, r0 + WINDOW_PX), slice(c0, c0 + WINDOW_PX))
            assert not placed[here].any(), f"{name}: overlaps another window"
            placed[here] = True
            assert len(w["periods"]) == 3, f"{name}: {len(w['periods'])} periods"
            for order in w["periods"]:
                p = np.full((WINDOW_PX, WINDOW_PX), np.nan, np.float32)
                cloudy = np.zeros((WINDOW_PX, WINDOW_PX), bool)
                for key in order:  # rslearn's order: the first scene with data at the pixel supplies it
                    r, c = offsets(wtf, tf_of[key])
                    assert 0 <= r and r + WINDOW_PX <= p_of[key].shape[0] and 0 <= c and \
                        c + WINDOW_PX <= p_of[key].shape[1], f"{name}: outside the box of {key}"
                    sl = (slice(r, r + WINDOW_PX), slice(c, c + WINDOW_PX))
                    take = np.isnan(p) & np.isfinite(p_of[key][sl])
                    p[take] = p_of[key][sl][take]
                    cloudy[take] = cloud_of[key][sl][take]
                has = np.isfinite(p)
                clear = has & ~cloudy
                total[here] += np.where(has, p, 0.0)
                n[here] += has
                total_clear[here] += np.where(clear, p, 0.0)
                n_clear[here] += clear
        mean = np.where(n > 0, total / np.maximum(n, 1), np.nan)
        mean_clear = np.where(n_clear > 0, total_clear / np.maximum(n_clear, 1), mean)
        region = shapely.ops.transform(Transformer.from_crs(4326, epsg, always_xy=True).transform,
                                       aoi.intersection(half[epsg]))
        inside = (geometry_mask([region], out_shape=shape, transform=tf, invert=True)
                  if not region.is_empty else np.zeros(shape, bool))
        gap = int((inside & ~np.isfinite(mean)).sum())
        meta = dict(driver="GTiff", width=shape[1], height=shape[0], crs=crs, transform=tf, nodata=np.nan,
                    compress="deflate")
        for tag, m in (("skema_s2only", mean), ("skema_s2only_clear", mean_clear)):
            d = out / "maps" / tag
            d.mkdir(parents=True, exist_ok=True)  # one file per zone in the same folder
            cls = np.where(np.isfinite(m), (m > 0.5).astype("float32"), np.nan)
            with rasterio.open(d / f"kelp_{epsg}.tif", "w", count=2, dtype="float32", **meta) as dst:
                dst.write(cls.astype("float32"), 1)
                dst.write(m.astype("float32"), 2)
        (out / "maps_periods").mkdir(exist_ok=True)
        with rasterio.open(out / "maps_periods" / f"periods_{epsg}.tif", "w", count=2, dtype="uint8",
                           **{**meta, "nodata": None}) as dst:
            dst.write(n, 1)
            dst.write(n_clear, 2)
        report[str(epsg)] = {
            "window_px": int(placed.sum()), "px_with_value": int((n > 0).sum()),
            "base_run_px": int(base.sum()), "base_run_px_without_value": int((base & (n == 0)).sum()),
            "sea_px": int(inside.sum()), "sea_px_without_value": gap,
            "sea_px_by_periods": {str(k): int((inside & (n == k)).sum()) for k in range(4)},
            "sea_px_by_clear_periods": {str(k): int((inside & (n_clear == k)).sum()) for k in range(4)},
            "kelp_px": int((mean > 0.5).sum()), "kelp_px_clear": int((mean_clear > 0.5).sum()),
            "sea_kelp_px": int((inside & (mean > 0.5)).sum()),
            "sea_kelp_px_clear": int((inside & (mean_clear > 0.5)).sum())}
        print(epsg, json.dumps(report[str(epsg)]))
        fail |= bool(gap)
    (out / "maps.json").write_text(json.dumps({"fail": fail, "zones": report}, indent=1) + "\n")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("time")
    t.add_argument("--weights", required=True)
    t.add_argument("--tiles", type=int, required=True)
    r = sub.add_parser("run")
    r.add_argument("--weights", required=True)
    r.add_argument("--out", required=True)
    m = sub.add_parser("maps")
    m.add_argument("--out", required=True)
    m.add_argument("--templates", required=True)
    m.add_argument("--aoi", required=True)
    a = ap.parse_args()
    {"time": time_one_batch, "run": run, "maps": maps}[a.cmd](a)
