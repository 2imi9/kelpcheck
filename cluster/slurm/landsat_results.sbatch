#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-landsat-results
#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/landsat/prereg_landsat.md with amendments 1 to 3, once every run line has finished: python -m kelp landsat
# gives the decision (far-coast AP in 2024 Q2, ls_s2l8 against ls_s2, five runs each), every other measure and pair,
# the first NAIP check, both NAIP censuses (amendment 2), the index arms and question 4 (amendment 3), and the
# Landsat-only runs in every year from 2013 to 2026. Needs the cells files of the 15 Landsat runs and the five base
# runs in 2024, of ls_l8_* in 2013 to 2026, and of ls_s2_*, ls_s2l8_* and ts_base_* in 2022 (amendment 2's 2022 line);
# the three hand-label folders and their label files; studio_upload/kelp_labels_Q2.csv; and rsl_landsat. Submit it
# with --dependency=afterok on the 2022 line. CPU only, no network. Writes outputs/landsat and
# outputs/figures/landsat_years.png, then copies both to $PROJ/results/landsat.
set -euo pipefail
export RUN_NAME=landsat_results
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results D=$PROJ/rsl_landsat P=data/processed/predictions O=outputs/landsat T=$PROJ/results/landsat.partial
L1=hand_labels/labels_830c1342a72bfe59.csv L2=hand_labels/census/labels_94231a9bf0fdcbbb.csv
L3=hand_labels/naip2022/labels_7e6cda86e4f79144.csv
NAIP=$R/hand_labels_2024/confidence/confidence_cells.csv
# Every input is checked first, so a file lost to the scratch purge stops the job before the long part. The 2022 line
# exits 1 if any map fails its gate, and this job then never starts, so every cells file must be here.
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
for s in 0 1 2 3 4; do
  for a in ls_s2 ls_s2l8 ls_l8 ts_base; do need "$P/${a}_${s}_2024Q2_cells.csv"; done
  for a in ls_s2 ls_s2l8 ts_base; do need "$P/${a}_${s}_2022Q2_cells.csv"; done
  for y in $(seq 2013 2026); do need "$P/ls_l8_${s}_${y}Q2_cells.csv"; done
done
for f in data/processed/habitat_cells.csv "$L1" "$L2" "$L3" "$NAIP"; do need "$f"; done
# The windows as the Landsat check found them (job 1991805): 153 per prediction year and 726 in label_q2, each with its
# three Landsat periods finished, one file each; and Sentinel-2 files in every window of the groups whose Sentinel-2
# values the index arms read. A window short of these would be read with fewer periods instead of stopping the job.
for g in label_q2 $(seq -f 'predict_%g' 2013 2026); do
  W=$D/windows/$g
  [ -d "$W" ] || { echo "missing $W"; miss=1; continue; }
  n=$(find "$W" -mindepth 1 -maxdepth 1 -type d | wc -l)
  full=$(find "$W" -mindepth 4 -maxdepth 4 -regex '.*/layers/landsat\(\.[12]\)?/completed' | sed 's|/layers/.*||' \
         | sort | uniq -c | awk '$1 == 3' | wc -l)
  tifs=$(find "$W" -mindepth 5 -maxdepth 5 -regex '.*/layers/landsat\(\.[12]\)?/[^/]*/geotiff.tif' | wc -l)
  want=153; [ "$g" = label_q2 ] && want=726
  echo "$g: $n windows, $full with 3 finished Landsat periods, $tifs Landsat files"
  [ "$n" -eq "$want" ] && [ "$full" -eq "$want" ] && [ "$tifs" -eq $((3 * want)) ] \
    || { echo "  expected $want windows, $want with 3 periods and $((3 * want)) files"; miss=1; }
done
for g in label_q2 predict_2024 predict_2022; do
  W=$D/windows/$g
  [ -d "$W" ] || continue
  n=$(find "$W" -mindepth 1 -maxdepth 1 -type d | wc -l)
  s2=$(find "$W" -mindepth 5 -maxdepth 5 -path '*/layers/sentinel2_l2a*/*/geotiff.tif' | sed 's|/layers/.*||' | sort -u | wc -l)
  echo "$g: Sentinel-2 files in $s2 of $n windows"
  [ "$s2" -eq "$n" ] || miss=1
done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping (restore them from the home backup first)"; exit 1; }
for f in "$P/index_kd_2024Q2_cells.csv" "$P/index_ndvi_2024Q2_cells.csv"; do
  [ -e "$f" ] || echo "no $f: the check of the recomputed Q1 values will be reported as None"
done
if [ -e "$O" ] || [ -e "$R/landsat" ] || [ -e "$T" ]; then echo "$O, $R/landsat or $T exists; stopping"; exit 1; fi

# The checks main() makes late, made here first: the files it hashes at the end, the training label file and its 304
# train windows, both censuses read in full (keys, maps, chips and labels, with amendment 2's counts) and the first
# NAIP check's clear count.
"$THESIS_VENV/bin/python" - "$R" "$D" "$NAIP" "$L1" "$L2" "$L3" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from kelp import config as C
from kelp import landsat as ls
from kelp import landsat_index as li

r, d, naip, l1, l2, l3 = sys.argv[1:]
gone = [f for f in ls.FILES if not (C.ROOT / f).is_file()]
assert not gone, f"files main() hashes at the end are missing: {gone}"
assert hashlib.sha256(li.TRAIN_LABELS.read_bytes()).hexdigest() == li.TRAIN_LABELS_SHA256, f"{li.TRAIN_LABELS} changed"
lab = pd.read_csv(li.TRAIN_LABELS)
tasks = sorted(lab[lab.oe_split == "train"].task_name.unique())
assert len(tasks) == li.TRAIN_WINDOWS, f"{len(tasks)} train windows"
bad = [t for t in tasks if json.loads((Path(d) / "windows" / "label_q2" / t / "metadata.json").read_text())
       .get("options", {}).get("split") != "train"]
assert not bad, f"train windows not tagged train: {bad[:5]}"
a = SimpleNamespace(first=f"{r}/hand_labels_2024", census=f"{r}/hand_labels_2024_census", first_labels=l1, labels=l2,
                    chips_2022=f"{r}/hand_labels_2022", labels_2022=l3)
for year in ls.CENSUS_YEARS:
    pop, kept = ls.census_cells(year, a)
    print(year, "census:", len(pop), "cells,", len(kept), "kept cells")
clear = int(pd.read_csv(naip).naip.notna().sum())
assert clear == ls.EXPECT_NAIP_CLEAR, f"{clear} clear NAIP labels"
print(f"preflight passed: {len(ls.FILES)} hashed files, {len(tasks)} train windows, {clear} clear NAIP labels")
PY
"$THESIS_VENV/bin/python" -m pytest -q tests/test_landsat_index.py tests/test_package.py

echo "######## $(date -Is) python -m kelp landsat"
"$THESIS_VENV/bin/python" -m kelp landsat --naip "$NAIP" --first "$R/hand_labels_2024" \
  --census "$R/hand_labels_2024_census" --first-labels "$L1" --labels "$L2" \
  --chips-2022 "$R/hand_labels_2022" --labels-2022 "$L3" --dataset "$D"
# Copied to a folder of its own first, renamed only when the copy is complete.
mkdir "$T"
cp -r "$O/." outputs/figures/landsat_years.png "$T/"
mv "$T" "$R/landsat"
echo "== $(date -Is) done"; ls -la "$R/landsat"
