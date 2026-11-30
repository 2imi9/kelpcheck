#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naip2022-estimate
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# NAIP 2022 hand labels, step 3 (protocols/hand_labels/prereg_hand_labels_2022.md). Submit only after the labels are saved in
# hand_labels/naip2022/, committed to git and copied here. CPU only, no network.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
OUT=$PROJ/results/hand_labels_2022 FIRST=$PROJ/results/hand_labels_2024 CENSUS=$PROJ/results/hand_labels_2024_census
echo "91de1e291a50ec4493b3dbc90a54150ad95618b90f9c0042b32f719701c71056  protocols/hand_labels/prereg_hand_labels_2022.md" | sha256sum -c -
SET=$(sed -n 's/^window\.SET = "\([0-9a-f]*\)";$/\1/p' "$OUT/blind/index.js")
[ -n "$SET" ] || { echo "no chip set in $OUT/blind/index.js"; exit 1; }
L=hand_labels/naip2022/labels_$SET.csv
[ -f "$L" ] || { echo "no $L"; exit 1; }
for d in "$OUT/estimate" "$OUT/estimate.partial"; do [ ! -e "$d" ] || { echo "$d exists; stopping"; exit 1; }; done
for f in "$FIRST"/key/olmoearth_2024Q2.tif "$FIRST"/key/kelpwatch_2024Q2.tif "$HOME"/hand_labels_2024_key/key.csv          "$HOME"/hand_labels_2024_census_key/key.csv "$CENSUS"/estimate/results.json; do
  [ -f "$f" ] || { echo "no $f (scratch purge? restore it from the backup first)"; exit 1; }
done

echo "######## $(date -Is) NAIP 2022 estimate"
"$THESIS_VENV/bin/python" -m kelp naip2022-estimate --chips "$OUT" --labels "$L" --first "$FIRST"   --first-key "$HOME/hand_labels_2024_key/key.csv" --census-key "$HOME/hand_labels_2024_census_key/key.csv"   --census-results "$CENSUS/estimate/results.json"
cp "$L" "$OUT/estimate/"
echo "== $(date -Is) done"; ls -la "$OUT/estimate"
