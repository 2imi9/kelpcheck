#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-chips
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:45:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Hand-label check, step 1 (prereg_hand_labels_2024.md; its SHA-256 is in README "Still to do"). Submit only after
# that file is frozen. CPU only, with network: USDA's NAIP image service and its 2024 image dates. Draws the sample
# with oe-inferencex, fetches the NAIP chips, and writes the key. Only $OUT/blind goes to the Mac; $OUT/key stays here
# until the labels are saved and their SHA-256 is recorded.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=data/processed/predictions OUT=$PROJ/results/hand_labels_2024
echo "e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490  prereg_hand_labels_2024.md" | sha256sum -c -
[ ! -e "$OUT" ] || { echo "$OUT exists; stopping"; exit 1; }
for R in ts_base_0 ts_base_1 ts_base_2 ts_base_3 ts_base_4; do
  [ -f "$P/${R}_2024Q2_cells.csv" ] || { echo "no $P/${R}_2024Q2_cells.csv"; exit 1; }
done
H=$("$THESIS_VENV/bin/oe-inferencex" sample --help)
[[ $H == *--other* ]] || { echo "this oe-inferencex has no sample --other"; exit 1; }
"$THESIS_VENV/bin/python" -c "import importlib.metadata as m; print('olmoearth-inferencex', m.version('olmoearth-inferencex'))"

echo "######## $(date -Is) sample and chips"
"$THESIS_VENV/bin/python" scripts/23_hand_label_sample.py --out "$OUT"
cp prereg_hand_labels_2024.md "$OUT/"
# Scratch purges files untouched for 30 days: keep a copy of the key (without the raw chips) in $HOME, outside $CODE.
K=$HOME/hand_labels_2024_key; [ ! -e "$K" ] || { echo "$K exists; stopping"; exit 1; }
mkdir -p "$K" && cp "$OUT"/key/*.csv "$OUT"/key/*.json "$OUT"/key/*.tif "$K/"
echo "== $(date -Is) done"; ls -la "$OUT" "$OUT/key" "$K"; du -sh "$OUT/blind"
