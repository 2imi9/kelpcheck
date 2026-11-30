#!/usr/bin/env python
"""Gate between data and training: item groups of one imagery layer (Sentinel-2 by default, or Landsat) per window, unfinished groups, zeros and ones per band.

--retag-short renames split -> short_<split> for fully materialized label_q2 and q2c_* windows for which prepare found fewer
than 3 periods (Studio used min_matches 3, so those windows were not in its training either), and undoes a stale tag. A value of 1 marks a dark pixel that an
unclamped harmonize step would have zeroed (rslearn clamps 0 to 1 for valid pixels).
Exits 1 on a prediction window with no Sentinel-2 group (a hole) or on groups prepared but not materialized.
"""
import argparse
import sys
from collections import Counter, defaultdict

import numpy as np
import rasterio
from upath import UPath

from rslearn.dataset import Dataset

BANDS_OF = {"sentinel2_l2a": ["B02", "B03", "B04", "B08", "B05", "B06", "B07", "B8A", "B11", "B12", "B01", "B09"],
            "landsat": ["B8", "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B9", "B10", "B11"]}
ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True)
ap.add_argument("--workers", type=int, default=8)
ap.add_argument("--retag-short", action="store_true")
ap.add_argument("--zeros", action="store_true")
ap.add_argument("--allow-holes", action="store_true")
ap.add_argument("--layer", choices=sorted(BANDS_OF), default="sentinel2_l2a")
ap.add_argument("--groups", nargs="+", help="check only these window groups (default: all)")
a = ap.parse_args()
LAYER, BANDS = a.layer, BANDS_OF[a.layer]
# The short_ tags come from Sentinel-2 and define every arm's training set, so another layer never retags them.
assert not (a.retag_short and LAYER != "sentinel2_l2a"), "--retag-short is for the Sentinel-2 layer only"
windows = Dataset(UPath(a.root)).load_windows(groups=a.groups, show_progress=True, workers=a.workers)
ngroups, holes, unfinished, unprepared, retagged = defaultdict(Counter), [], [], [], Counter()
zeros = defaultdict(lambda: np.zeros(len(BANDS), np.int64))
ones = defaultdict(lambda: np.zeros(len(BANDS), np.int64))
pixels, empty = defaultdict(int), defaultdict(int)
by_split = defaultdict(Counter)  # label_q2 windows by split tag and finished groups (protocols/landsat/prereg_landsat.md's 5% trigger)
for w in windows:
    ld = w.load_layer_datas().get(LAYER)
    if ld is None:  # prepare never wrote this layer (a failed query, logged and skipped): never retag, always fail
        unprepared.append(f"{w.group}/{w.name}")
        continue
    done = sorted(g for name, g in w.list_completed_layers() if name == LAYER)
    prepared = len(ld.serialized_item_groups)
    ngroups[w.group][len(done)] += 1
    if len(done) < prepared:
        unfinished.append(f"{w.group}/{w.name}")
    # Landsat: a training window without it would drop out of the Landsat arms only, so it fails the gate too.
    if (w.group.startswith("predict_") or LAYER != "sentinel2_l2a") and not done:
        holes.append(f"{w.group}/{w.name}")
    split = w.options.get("split", "")
    if w.group == "label_q2":
        by_split[split][len(done)] += 1
    # "Short" is decided by what prepare found (fewer than 3 periods exist), never by unfinished materialize work,
    # and a stale short_ tag is undone, so rerunning 03 and then 04 always restores a window.
    if a.retag_short and (w.group == "label_q2" or w.group.startswith("q2c_")) and len(done) == prepared:
        if prepared < 3 and not split.startswith("short_"):
            w.options["split"] = "short_" + split
            w.save()
            retagged[split] += 1
        elif prepared >= 3 and split.startswith("short_"):
            w.options["split"] = split[len("short_"):]
            w.save()
            retagged["restored_" + w.options["split"]] += 1
    if a.zeros:
        for g in done:
            for f in w.get_layer_dir(LAYER, g).glob("*/geotiff.tif"):
                with rasterio.open(str(f)) as src:
                    arr = src.read()
                zeros[w.group] += (arr == 0).reshape(arr.shape[0], -1).sum(1)
                ones[w.group] += (arr == 1).reshape(arr.shape[0], -1).sum(1)
                empty[w.group] += int((arr == 0).all(0).sum())
                pixels[w.group] += arr.shape[1] * arr.shape[2]
for g in sorted(ngroups):
    print(g, f"windows by number of {LAYER} groups:", dict(sorted(ngroups[g].items())))
    if a.zeros and pixels[g]:
        print("   share == 0:", {b: round(int(v) / pixels[g], 6) for b, v in zip(BANDS, zeros[g])})
        print("   share == 1:", {b: round(int(v) / pixels[g], 6) for b, v in zip(BANDS, ones[g])})
        print("   pixels with all bands 0 (no scene):", empty[g])
for s in sorted(by_split):
    print(f"label_q2 split {s or '(none)'}: windows by number of {LAYER} groups:", dict(sorted(by_split[s].items())))
tvt = [c for s, c in by_split.items() if s in ("train", "val", "test")]
if tvt:
    few, n = sum(v for c in tvt for k, v in c.items() if k < 3), sum(sum(c.values()) for c in tvt)
    print(f"train, val and test windows with fewer than 3 {LAYER} groups: {few} of {n} ({100 * few / n:.1f}%; "
          "protocols/landsat/prereg_landsat.md: over 5% for Landsat needs an amendment before training)")
print("training windows retagged short, per split:", dict(retagged))
if unprepared:
    print(f"{len(unprepared)} windows were never prepared (a prepare error), rerun 03 for their groups:", unprepared[:20])
if unfinished:
    print(f"{len(unfinished)} windows have unfinished groups, rerun 03 for them:", unfinished[:20])
if holes:
    print(f"{len(holes)} windows have no {LAYER} data:", holes[:20])
sys.exit(1 if unprepared or unfinished or (holes and not a.allow_holes) else 0)
