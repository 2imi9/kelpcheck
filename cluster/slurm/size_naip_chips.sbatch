#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-size-naip-chips
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/model_size/prereg_model_size.md, the chips, after the Base chain (submit with --dependency=afterok on the
# 2020 and 2022 prediction job). CPU only, with network: USDA's NAIP image service and image dates (2024) and Planetary
# Computer's NAIP catalog and quarter quads (2022, 2020), all free and anonymous. Picks, in each year, the kept cells
# where the b12 map differs from Kelpwatch and no labeled chip covers them yet (sets H, C, Y, X and the Landsat check's
# P, Q, R), with decoys and repeats, and draws them as that year's earlier chips were drawn. Only $OUT/<year>/blind goes
# to the Mac; the keys stay here until the labels are committed. The log prints only the number of chips per set.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions L=$PROJ/results/landsat_naip_chips OUT=$PROJ/results/size_naip_chips
K=$HOME/size_naip_key
# Every input is checked first: a file lost to the scratch purge stops the job before any chip is fetched.
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
for s in 0 1 2 3 4; do for a in sz_b12 ls_s2 ls_s2l8 ls_l8 ts_base; do for y in 2024 2022 2020; do
  need "$P/${a}_${s}_${y}Q2_cells.csv"; done; done; done
need "$P/tiny_q2_p4_fix_2024Q2_cells.csv"  # the base-run loader reads it with the 2024 cells
need protocols/model_size/prereg_model_size.md  # copied beside the chips at the end
for j in hand_labels_2024 hand_labels_2024_census hand_labels_2022 hand_labels_2020; do
  need "$R/$j/key/key.csv"; need "$R/$j/blind/index.js"
  [ -e "$R/$j/key/key.csv" ] || continue
  rows=$(($(wc -l < "$R/$j/key/key.csv") - 1))
  raw=$( (find "$R/$j/key/raw" -name '*.npy' 2>/dev/null || true) | wc -l)
  png=$( (find "$R/$j/blind" -maxdepth 1 -name '*.png' 2>/dev/null || true) | wc -l)
  echo "$j: $rows chips in the key, $raw saved pixel files, $png blind chips"
  [ "$raw" -eq "$rows" ] && [ "$png" -eq "$rows" ] || { echo "  $j is incomplete"; miss=1; }
done
for y in 2024 2022 2020; do need "$L/$y/key/key.csv"; done  # the Landsat check's sets: only their keys are read
for f in hand_labels_2024/key/olmoearth_2024Q2.tif hand_labels_2024/key/kelpwatch_2024Q2.tif \
         hand_labels_2022/key/olmoearth_2022Q2.tif hand_labels_2022/key/kelpwatch_2022Q2.tif \
         hand_labels_2022/key/summary.json hand_labels_2022/key/quads.csv \
         hand_labels_2020/key/olmoearth_2020Q2.tif hand_labels_2020/key/kelpwatch_2020Q2.tif \
         hand_labels_2020/key/summary.json hand_labels_2020/key/quads.csv; do need "$R/$f"; done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping (restore them from the home backup first)"; exit 1; }
for D in "$OUT" "$OUT.partial" "$K"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_size.py tests/test_package.py

echo "######## $(date -Is) chips"
# Written to $OUT.partial and renamed only when complete.
"$THESIS_VENV/bin/python" -m kelp size-naip-sample --first "$R/hand_labels_2024" --census "$R/hand_labels_2024_census" \
  --chips-2022 "$R/hand_labels_2022" --chips-2020 "$R/hand_labels_2020" --landsat "$L" --out "$OUT.partial"
cp protocols/model_size/prereg_model_size.md "$OUT.partial/"
mv "$OUT.partial" "$OUT"
# Scratch purges files untouched for 30 days: a copy of the keys and blind chips (without the raw pixels) in $HOME.
for y in 2024 2022 2020; do
  mkdir -p "$K/$y" && cp "$OUT/$y/key/key.csv" "$OUT/$y/key/summary.json" "$K/$y/" && cp -r "$OUT/$y/blind" "$K/$y/blind"
done
echo "== $(date -Is) done"; for y in 2024 2022 2020; do echo "$y: $(ls "$OUT/$y/blind" | grep -c '\.png$') chips"; done
du -sh "$OUT"/*/blind
