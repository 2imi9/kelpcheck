#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naip2022-scenes
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Exploratory, after the NAIP 2022 estimate (docs/hand_labels.md): what the three Sentinel-2 scenes of 2022 and 2024
# show on the beds where OlmoEarth mapped less kelp than Kelpwatch and NAIP in 2022 Q2. CPU only, no network; reads
# the rsl_landsat windows, the base runs' cells files and the 2022 key. No number carries a decision.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
OUT=$PROJ/results/naip2022_scenes P=data/processed/predictions KEY=$HOME/hand_labels_2022_key/key.csv
for D in "$OUT" "$OUT.partial"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
[ -f "$KEY" ] || { echo "no $KEY"; exit 1; }
for y in 2022 2024; do for i in 0 1 2 3 4; do
  [ -f "$P/ts_base_${i}_${y}Q2_cells.csv" ] || { echo "no $P/ts_base_${i}_${y}Q2_cells.csv"; exit 1; }
done; [ -d "$PROJ/rsl_landsat/windows/predict_$y" ] || { echo "no predict_$y windows"; exit 1; }; done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py

echo "######## $(date -Is) NAIP 2022 scenes"
"$THESIS_VENV/bin/python" -m kelp naip2022-scenes --dataset "$PROJ/rsl_landsat" --key "$KEY" --out "$OUT.partial"
mv "$OUT.partial" "$OUT"
echo "== $(date -Is) done"; ls -la "$OUT"
