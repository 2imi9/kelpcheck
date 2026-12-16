#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-random-test
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/hand_labels/plan_random_test_sample.md, steps 2 and 3. CPU only, with network: USDA's NAIP image service and
# image dates (2024) and Planetary Computer's NAIP catalog and quarter quads (2022, 2020), all free and anonymous.
# Lists every cell that can be drawn, draws 500 cell-years in proportion to the six year-and-coast groups, and draws
# the blind chips of the cells no earlier set labeled, with 10 repeats a year (sets A 2024, B 2022, G 2020). Only
# $OUT/<year>/blind goes to the Mac; the keys and cells.csv stay here until the labels are committed. The log prints
# only the group sizes and the number of chips per set.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions OUT=$PROJ/results/random_test_sample K=$HOME/random_test_sample_key
BACKUP=$HOME/kelp_scratch_backup_2026-11-12
FIRST=$BACKUP/results/hand_labels_2024  # scratch purged this folder; the home backup holds it whole
PLAN=protocols/hand_labels/plan_random_test_sample.md
# Every input is checked first: a file lost to the scratch purge stops the job before any chip is fetched.
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
need "$PLAN"
for s in 0 1 2 3 4; do for y in 2024 2022 2020; do need "$P/ts_base_${s}_${y}Q2_cells.csv"; done; done
for j in "$FIRST:150" "$R/hand_labels_2022:216" "$R/hand_labels_2020:411"; do  # their saved pixels give the stretch
  d=${j%:*} want=${j##*:}
  need "$d/key/key.csv"
  raw=$( (find "$d/key/raw" -name '*.npy' 2>/dev/null || true) | wc -l)
  [ "$raw" -eq "$want" ] || { echo "$d: $raw saved pixel files, not $want"; miss=1; }
done
need "$R/hand_labels_2024_census/key/key.csv"
for s in landsat_naip_chips size_naip_chips size_tuned_naip_chips; do for y in 2024 2022 2020; do
  need "$R/$s/$y/key/key.csv"; done; done
for y in 2022 2020; do need "$R/hand_labels_$y/key/summary.json"; need "$R/hand_labels_$y/key/quads.csv"; done
for y in 2024 2022 2020; do
  W=$BACKUP/rsl_dataset/windows/predict_$y
  T=$( (ls "$W"/*/layers/sentinel2_l2a*/*/geotiff.tif 2>/dev/null || true) | wc -l)
  [ "$T" -eq 459 ] || { echo "$W: $T Sentinel-2 images, not 459"; miss=1; }
done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping (restore them from the home backup first)"; exit 1; }
for D in "$OUT" "$OUT.partial" "$K"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_random_test_sample.py

echo "######## $(date -Is) chips"
# Written to $OUT.partial and renamed only when complete.
"$THESIS_VENV/bin/python" -m kelp random-test-sample --first "$FIRST" --census "$R/hand_labels_2024_census" \
  --chips-2022 "$R/hand_labels_2022" --chips-2020 "$R/hand_labels_2020" --landsat "$R/landsat_naip_chips" \
  --size "$R/size_naip_chips" --tuned "$R/size_tuned_naip_chips" --dataset "$BACKUP/rsl_dataset" --out "$OUT.partial"
cp "$PLAN" "$OUT.partial/"
mv "$OUT.partial" "$OUT"
# Scratch purges files untouched for 30 days: a copy of the keys and blind chips (without the raw pixels) in $HOME.
mkdir -p "$K" && cp "$OUT/draw.json" "$OUT/cells.csv" "$K/"
for y in 2024 2022 2020; do
  mkdir -p "$K/$y" && cp "$OUT/$y/key/key.csv" "$OUT/$y/key/summary.json" "$K/$y/" && cp -r "$OUT/$y/blind" "$K/$y/blind"
done
echo "== $(date -Is) done"; for y in 2024 2022 2020; do echo "$y: $(ls "$OUT/$y/blind" | grep -c '\.png$') chips"; done
du -sh "$OUT"/*/blind
