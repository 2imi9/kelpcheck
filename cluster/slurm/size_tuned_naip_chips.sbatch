#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-size-tuned-chips
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 02:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/model_size/prereg_model_size_tuned.md, the chips, after the tuned Tiny chain (once its 2020 and 2022
# prediction job has finished, or with --dependency=afterok on it). CPU only, with network: USDA's NAIP image service
# and image dates (2024) and Planetary Computer's NAIP catalog and quarter quads (2022, 2020), all free and anonymous.
# First checks the search's picks and the tu_tiny configs, as size_tuned_results.sbatch does. Then picks, in each
# year, the kept cells where the tiny_t or base_t map differs from Kelpwatch and no chip covers them yet
# (sets H, C, Y, X, the Landsat check's P, Q, R and the first model-size plan's L, M, N), with decoys and repeats, and
# draws them as that year's earlier chips were drawn (sets D 2024, E 2022, F 2020). Only $OUT/<year>/blind goes to the
# Mac; the keys stay here until the labels are committed. The log prints only the number of chips per set.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions L=$PROJ/results/landsat_naip_chips S=$PROJ/results/size_naip_chips
OUT=$PROJ/results/size_tuned_naip_chips K=$HOME/size_tuned_naip_key
# Every input is checked first: a file lost to the scratch purge stops the job before any chip is fetched.
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
for s in 0 1 2 3 4; do
  need "$PROJ/configs/tu_tiny_$s.yaml"  # checked against the tuned Tiny file before any cell is picked
  for a in tu_tiny sz_b12 ls_s2 ls_s2l8 ls_l8 ts_base; do for y in 2024 2022 2020; do
    need "$P/${a}_${s}_${y}Q2_cells.csv"; done; done
done
need "$P/tiny_q2_p4_fix_2024Q2_cells.csv"  # the base-run loader reads it with the 2024 cells
need protocols/model_size/prereg_model_size_tuned.md  # copied beside the chips at the end
for f in outputs/tune/round2/results.json cluster/model_tiny_tuned.yaml cluster/tune/tiny_f2.yaml \
    cluster/model_base12_tuned.yaml cluster/model_base12.yaml; do need "$f"; done  # the search's picks, checked first
for j in hand_labels_2024 hand_labels_2024_census hand_labels_2022 hand_labels_2020; do
  need "$R/$j/key/key.csv"; need "$R/$j/blind/index.js"
  [ -e "$R/$j/key/key.csv" ] || continue
  rows=$(($(wc -l < "$R/$j/key/key.csv") - 1))
  raw=$( (find "$R/$j/key/raw" -name '*.npy' 2>/dev/null || true) | wc -l)
  png=$( (find "$R/$j/blind" -maxdepth 1 -name '*.png' 2>/dev/null || true) | wc -l)
  echo "$j: $rows chips in the key, $raw saved pixel files, $png blind chips"
  [ "$raw" -eq "$rows" ] && [ "$png" -eq "$rows" ] || { echo "  $j is incomplete"; miss=1; }
done
for y in 2024 2022 2020; do need "$L/$y/key/key.csv"; need "$S/$y/key/key.csv"; done  # only these sets' keys are read
for f in hand_labels_2024/key/olmoearth_2024Q2.tif hand_labels_2024/key/kelpwatch_2024Q2.tif \
         hand_labels_2022/key/olmoearth_2022Q2.tif hand_labels_2022/key/kelpwatch_2022Q2.tif \
         hand_labels_2022/key/summary.json hand_labels_2022/key/quads.csv \
         hand_labels_2020/key/olmoearth_2020Q2.tif hand_labels_2020/key/kelpwatch_2020Q2.tif \
         hand_labels_2020/key/summary.json hand_labels_2020/key/quads.csv; do need "$R/$f"; done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping (restore them from the home backup first)"; exit 1; }
for D in "$OUT" "$OUT.partial" "$K"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_size_tuned.py tests/test_size.py tests/test_tune.py tests/test_package.py

echo "######## $(date -Is) chips"
# Written to $OUT.partial and renamed only when complete.
"$THESIS_VENV/bin/python" -m kelp size-tuned-naip-sample --first "$R/hand_labels_2024" \
  --census "$R/hand_labels_2024_census" --chips-2022 "$R/hand_labels_2022" --chips-2020 "$R/hand_labels_2020" \
  --landsat "$L" --size "$S" --configs "$PROJ/configs" --out "$OUT.partial"
cp protocols/model_size/prereg_model_size_tuned.md "$OUT.partial/"
mv "$OUT.partial" "$OUT"
# Scratch purges files untouched for 30 days: a copy of the keys and blind chips (without the raw pixels) in $HOME.
for y in 2024 2022 2020; do
  mkdir -p "$K/$y" && cp "$OUT/$y/key/key.csv" "$OUT/$y/key/summary.json" "$K/$y/" && cp -r "$OUT/$y/blind" "$K/$y/blind"
done
echo "== $(date -Is) done"; for y in 2024 2022 2020; do echo "$y: $(ls "$OUT/$y/blind" | grep -c '\.png$') chips"; done
du -sh "$OUT"/*/blind
