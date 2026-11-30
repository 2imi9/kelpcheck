#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naip2022-chips
#SBATCH -c 4
#SBATCH --mem=8G
#SBATCH -t 02:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# NAIP 2022 hand labels, step 1 (protocols/hand_labels/prereg_hand_labels_2022.md). Submit only after that plan and this code are committed
# to git. CPU only, with network: Microsoft Planetary Computer's NAIP catalog and quarter quads (free, anonymous). Draws
# the 2022 chips and writes the key. Only $OUT/blind goes to the Mac; $OUT/key stays here until the labels are
# committed. The log prints only the number of kept cells and of chips.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=data/processed/predictions OUT=$PROJ/results/hand_labels_2022 K=$HOME/hand_labels_2022_key
echo "91de1e291a50ec4493b3dbc90a54150ad95618b90f9c0042b32f719701c71056  protocols/hand_labels/prereg_hand_labels_2022.md" | sha256sum -c -
for D in "$OUT" "$OUT.partial" "$K"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
for i in 0 1 2 3 4; do [ -f "$P/ts_base_${i}_2022Q2_cells.csv" ] || { echo "no $P/ts_base_${i}_2022Q2_cells.csv"; exit 1; }; done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py

echo "######## $(date -Is) NAIP 2022 chips"
# Written to $OUT.partial and renamed only when complete.
"$THESIS_VENV/bin/python" -m kelp naip2022-sample --out "$OUT.partial"
cp protocols/hand_labels/prereg_hand_labels_2022.md "$OUT.partial/"
mv "$OUT.partial" "$OUT"
# Scratch purges files untouched for 30 days: keep a copy of the key (without the raw chips) in $HOME, outside $CODE.
mkdir -p "$K" && cp "$OUT"/key/key.csv "$OUT"/key/summary.json "$OUT"/key/quads.csv "$OUT"/key/*_2022Q2.tif "$K/"
cp -r "$OUT/blind" "$K/blind"; for p in pairs.csv pairs.json; do [ ! -f "$OUT/key/$p" ] || cp "$OUT/key/$p" "$K/"; done
echo "== $(date -Is) done"; ls "$OUT/blind" | wc -l; du -sh "$OUT/blind"
