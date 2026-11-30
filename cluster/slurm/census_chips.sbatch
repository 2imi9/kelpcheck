#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-census-chips
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Hand-label census, step 1 (protocols/hand_labels/prereg_hand_labels_2024_amendment4_census.md). Submit only after that file is committed
# to git (the freeze). CPU only, with network: USDA's NAIP image service and its 2024 image dates. Reads the key
# job 1682812 wrote (checked by its SHA-256), draws the census chips and writes a new key. Only $OUT/blind goes to the
# Mac; $OUT/key stays here until the census labels are saved and committed.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=data/processed/predictions FIRST=$PROJ/results/hand_labels_2024 OUT=$PROJ/results/hand_labels_2024_census
echo "e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490  protocols/hand_labels/prereg_hand_labels_2024.md" | sha256sum -c -
echo "8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c  protocols/hand_labels/prereg_hand_labels_2024_amendment1.md" | sha256sum -c -
echo "7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5  protocols/hand_labels/prereg_hand_labels_2024_amendment2.md" | sha256sum -c -
echo "5affc5b50cb3ff87e410946c4a049f2626e8686df3a70381c3a7ef037684a5b3  protocols/hand_labels/prereg_hand_labels_2024_amendment3.md" | sha256sum -c -
echo "b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94  $FIRST/key/key.csv" | sha256sum -c -
K=$HOME/hand_labels_2024_census_key
for D in "$OUT" "$OUT.partial" "$K"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
[ "$(ls "$FIRST"/key/raw/H*.npy | wc -l)" -eq 150 ] && [ "$(ls "$FIRST"/blind/H*.png | wc -l)" -eq 150 ] \
  || { echo "the first job's 150 raw chips or PNGs are not all in $FIRST"; exit 1; }
for R in ts_base_0 ts_base_1 ts_base_2 ts_base_3 ts_base_4 tiny_q2_p4_fix; do
  [ -f "$P/${R}_2024Q2_cells.csv" ] || { echo "no $P/${R}_2024Q2_cells.csv"; exit 1; }
done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py

echo "######## $(date -Is) census chips"
# Written to $OUT.partial and renamed only when complete: a failed run leaves a folder marked incomplete (rename it
# before resubmitting), never an $OUT that looks finished.
"$THESIS_VENV/bin/python" -m kelp census-sample --first "$FIRST" --out "$OUT.partial"
cp protocols/hand_labels/prereg_hand_labels_2024_amendment4_census.md "$OUT.partial/"
mv "$OUT.partial" "$OUT"
# Scratch purges files untouched for 30 days: keep a copy of the key (without the raw chips) in $HOME, outside $CODE.
mkdir -p "$K" && cp "$OUT"/key/key.csv "$K/"
echo "== $(date -Is) done"; ls -la "$OUT" "$OUT/key" "$K"; du -sh "$OUT/blind"
