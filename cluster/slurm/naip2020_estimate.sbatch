#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naip2020-estimate
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# NAIP 2020 hand labels, step 4 (protocols/hand_labels/prereg_hand_labels_2020.md). Submit only after the labels are saved in
# hand_labels/naip2020/, committed to git and copied here. CPU only, no network. Computes KD again from the home backup
# of the predict_2020 windows, to check the key and for KD's 2020 F1.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=data/processed/predictions OUT=$PROJ/results/hand_labels_2020 CENSUS=$PROJ/results/hand_labels_2024_census
R22=$PROJ/results/hand_labels_2022/estimate/results.json BACKUP=$HOME/kelp_scratch_backup_2026-11-12/rsl_dataset
echo "b301b57ea62e955685c8de2b22d6ba56f7f5874e498a47e65be8abf585f51c67  protocols/hand_labels/prereg_hand_labels_2020.md" | sha256sum -c -
SET=$(sed -n 's/^window\.SET = "\([0-9a-f]*\)";$/\1/p' "$OUT/blind/index.js")
[ -n "$SET" ] || { echo "no chip set in $OUT/blind/index.js"; exit 1; }
L=hand_labels/naip2020/labels_$SET.csv
[ -f "$L" ] || { echo "no $L"; exit 1; }
# The labels must be the file committed to git: pass its SHA-256 from the Mac at submit time,
#   sbatch --export=ALL,LABELS_SHA=$(git show HEAD:$L | shasum -a 256 | cut -d' ' -f1) naip2020_estimate.sbatch
[ -n "${LABELS_SHA:-}" ] || { echo "LABELS_SHA not set (the committed labels' SHA-256)"; exit 1; }
echo "$LABELS_SHA  $L" | sha256sum -c -
for d in "$OUT/estimate" "$OUT/estimate.partial"; do [ ! -e "$d" ] || { echo "$d exists; stopping"; exit 1; }; done
for i in 0 1 2 3 4; do for Y in 2020 2024; do
  [ -f "$P/ts_base_${i}_${Y}Q2_cells.csv" ] || { echo "no $P/ts_base_${i}_${Y}Q2_cells.csv"; exit 1; }; done; done
for f in "$P"/index_kd_2024Q2_cells.csv "$P"/index_ndvi_2024Q2_cells.csv "$P"/tiny_q2_p4_fix_2024Q2_cells.csv \
    "$OUT"/key/key.csv "$OUT"/key/summary.json "$OUT"/key/kd_2020Q2_cells.csv "$OUT"/key/olmoearth_2020Q2.tif \
    "$OUT"/key/kelpwatch_2020Q2.tif "$OUT"/key/kd_2020Q2.tif "$OUT"/blind/index.js "$HOME"/hand_labels_2024_key/key.csv \
    "$HOME"/hand_labels_2024_census_key/key.csv "$HOME"/hand_labels_2022_key/key.csv "$CENSUS"/estimate/results.json "$R22"; do
  [ -f "$f" ] || { echo "no $f (scratch purge? restore it from the backup or the home copy first)"; exit 1; }
done
for p in "$OUT"/key/pairs_*.csv; do [ ! -e "$p" ] || [ -f "${p%.csv}.json" ] || { echo "no ${p%.csv}.json"; exit 1; }; done
[ "$(ls "$OUT"/blind/*.png | wc -l)" = "$(grep -o '"X[0-9]*"' "$OUT"/blind/index.js | wc -l)" ] || { echo "blind/ lacks chips (scratch purge? the home copy is $HOME/hand_labels_2020_key/blind)"; exit 1; }
N=$(ls -d "$BACKUP"/windows/predict_2020/*/ | wc -l); T=$(ls "$BACKUP"/windows/predict_2020/*/layers/sentinel2_l2a*/*/geotiff.tif | wc -l)
[ "$N" = 153 ] && [ "$T" = 459 ] || { echo "backup predict_2020: $N windows, $T images; the plan needs 153 and 459"; exit 1; }
"$THESIS_VENV/bin/python" -m pytest -q tests/test_naip2020.py

echo "######## $(date -Is) NAIP 2020 estimate"
"$THESIS_VENV/bin/python" -m kelp naip2020-estimate --chips "$OUT" --labels "$L" --dataset "$BACKUP" \
  --first-key "$HOME/hand_labels_2024_key/key.csv" --census-key "$HOME/hand_labels_2024_census_key/key.csv" \
  --key-2022 "$HOME/hand_labels_2022_key/key.csv" --census-results "$CENSUS/estimate/results.json" --results-2022 "$R22"
cp "$L" "$OUT/estimate/"
mkdir -p "$HOME/hand_labels_2020_key/estimate" && cp "$OUT"/estimate/* "$HOME/hand_labels_2020_key/estimate/"
echo "== $(date -Is) done"; ls -la "$OUT/estimate"
