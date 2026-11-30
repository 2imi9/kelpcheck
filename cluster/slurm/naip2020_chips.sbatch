#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naip2020-chips
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# NAIP 2020 hand labels, step 1 (protocols/hand_labels/prereg_hand_labels_2020.md). Submit only after that plan and this code are committed
# to git. CPU only, with network: Microsoft Planetary Computer's NAIP catalog and quarter quads (free, anonymous).
# Computes the 2020 KD map from the home backup of the predict_2020 windows (scratch lost their images), draws the two
# chip sets and writes the key. Only $OUT/blind goes to the Mac; $OUT/key stays here until the labels are committed.
# The log prints only the number of kept cells and of chips.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=data/processed/predictions OUT=$PROJ/results/hand_labels_2020 K=$HOME/hand_labels_2020_key
BACKUP=$HOME/kelp_scratch_backup_2026-11-12/rsl_dataset
echo "b301b57ea62e955685c8de2b22d6ba56f7f5874e498a47e65be8abf585f51c67  protocols/hand_labels/prereg_hand_labels_2020.md" | sha256sum -c -
for D in "$OUT" "$OUT.partial" "$K"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
for i in 0 1 2 3 4; do for Y in 2020 2024; do
  [ -f "$P/ts_base_${i}_${Y}Q2_cells.csv" ] || { echo "no $P/ts_base_${i}_${Y}Q2_cells.csv"; exit 1; }; done; done
for F in index_kd_2024Q2_cells.csv index_ndvi_2024Q2_cells.csv tiny_q2_p4_fix_2024Q2_cells.csv; do
  [ -f "$P/$F" ] || { echo "no $P/$F (job 1658231's 2024 files, for the KD cutoff)"; exit 1; }; done
N=$(ls -d "$BACKUP"/windows/predict_2020/*/ | wc -l); T=$(ls "$BACKUP"/windows/predict_2020/*/layers/sentinel2_l2a*/*/geotiff.tif | wc -l)
[ "$N" = 153 ] && [ "$T" = 459 ] || { echo "backup predict_2020: $N windows, $T images; the plan needs 153 and 459"; exit 1; }
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py tests/test_naip2020.py

echo "######## $(date -Is) NAIP 2020 chips"
# Written to $OUT.partial and renamed only when complete.
"$THESIS_VENV/bin/python" -m kelp naip2020-sample --out "$OUT.partial" --dataset "$BACKUP"
cp protocols/hand_labels/prereg_hand_labels_2020.md "$OUT.partial/"
mv "$OUT.partial" "$OUT"
# Scratch purges files untouched for 30 days: keep a copy of the key (without the raw chips) in $HOME, outside $CODE.
mkdir -p "$K" && cp "$OUT"/key/key.csv "$OUT"/key/summary.json "$OUT"/key/quads.csv "$OUT"/key/*_2020Q2.tif \
  "$OUT"/key/kd_2020Q2_cells.csv "$K/"
cp -r "$OUT/blind" "$K/blind"
for p in pairs_kelpwatch.csv pairs_kelpwatch.json pairs_kd.csv pairs_kd.json sample_kelpwatch_log.txt sample_kd_log.txt; do [ ! -f "$OUT/key/$p" ] || cp "$OUT/key/$p" "$K/"; done
echo "== $(date -Is) done"; ls "$OUT/blind" | wc -l; du -sh "$OUT/blind"
