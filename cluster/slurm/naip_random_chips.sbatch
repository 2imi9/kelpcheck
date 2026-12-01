#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naip-random-chips
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/exploratory/exploratory_random_sample.md, step 1. CPU only, with network: USDA's NAIP image service and image dates
# (2024) and Planetary Computer's NAIP catalog and quarter quads (2022, 2020), all free and anonymous. Splits each
# year's kept cells into the plan's five strata, draws 40 cells of all kelp, 100 of near none and 100 of far none over
# the three years together, adds 10 census and 10 decoy repeats per year, and draws each chip as that year's earlier
# chips were drawn. Only $OUT/<year>/blind goes to the Mac; the keys stay here until the labels are committed. The
# log prints only the stratum sizes and the number of chips per set.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions OUT=$PROJ/results/naip_random_chips K=$HOME/naip_random_key
# Every input is checked first: a file lost to the scratch purge stops the job before any chip is fetched.
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
for s in 0 1 2 3 4; do for a in ls_s2 ls_s2l8 ls_l8 ts_base; do for y in 2024 2022 2020; do
  need "$P/${a}_${s}_${y}Q2_cells.csv"; done; done; done
need "$P/tiny_q2_p4_fix_2024Q2_cells.csv"  # the base-run loader reads it with the 2024 cells
for j in hand_labels_2024 hand_labels_2024_census hand_labels_2022 hand_labels_2020 \
         landsat_naip_chips/2024 landsat_naip_chips/2022 landsat_naip_chips/2020; do
  need "$R/$j/key/key.csv"; need "$R/$j/blind/index.js"
  [ -e "$R/$j/key/key.csv" ] || continue
  rows=$(($(wc -l < "$R/$j/key/key.csv") - 1))
  raw=$( (find "$R/$j/key/raw" -name '*.npy' 2>/dev/null || true) | wc -l)
  png=$( (find "$R/$j/blind" -maxdepth 1 -name '*.png' 2>/dev/null || true) | wc -l)
  echo "$j: $rows chips in the key, $raw saved pixel files, $png blind chips"
  [ "$raw" -eq "$rows" ] && [ "$png" -eq "$rows" ] || { echo "  $j is incomplete"; miss=1; }
done
for f in hand_labels_2024/key/olmoearth_2024Q2.tif hand_labels_2024/key/kelpwatch_2024Q2.tif \
         hand_labels_2022/key/olmoearth_2022Q2.tif hand_labels_2022/key/kelpwatch_2022Q2.tif \
         hand_labels_2022/key/summary.json hand_labels_2022/key/quads.csv \
         hand_labels_2020/key/olmoearth_2020Q2.tif hand_labels_2020/key/kelpwatch_2020Q2.tif \
         hand_labels_2020/key/summary.json hand_labels_2020/key/quads.csv; do need "$R/$f"; done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping (restore them from the home backup first)"; exit 1; }
for D in "$OUT" "$OUT.partial" "$K"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_naip_random.py tests/test_landsat_naip.py tests/test_package.py

echo "######## $(date -Is) chips"
# Written to $OUT.partial and renamed only when complete.
"$THESIS_VENV/bin/python" -m kelp naip-random-sample --first "$R/hand_labels_2024" --census "$R/hand_labels_2024_census" \
  --chips-2022 "$R/hand_labels_2022" --chips-2020 "$R/hand_labels_2020" --landsat "$R/landsat_naip_chips" \
  --out "$OUT.partial"
cp protocols/exploratory/exploratory_random_sample.md "$OUT.partial/"
mv "$OUT.partial" "$OUT"
# Scratch purges files untouched for 30 days: a copy of the keys and blind chips (without the raw pixels) in $HOME.
mkdir -p "$K" && cp "$OUT/draw.json" "$K/"
for y in 2024 2022 2020; do
  mkdir -p "$K/$y" && cp "$OUT/$y/key/key.csv" "$OUT/$y/key/summary.json" "$K/$y/" && cp -r "$OUT/$y/blind" "$K/$y/blind"
done
echo "== $(date -Is) done"; for y in 2024 2022 2020; do echo "$y: $(ls "$OUT/$y/blind" | grep -c '\.png$') chips"; done
du -sh "$OUT"/*/blind
