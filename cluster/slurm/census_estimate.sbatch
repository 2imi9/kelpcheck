#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-census-est
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Hand-label census, step 3 (amendment 4). Submit only after the census labels are saved in hand_labels/census/ and
# committed to git, and copied here. CPU only, no network.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
FIRST=$PROJ/results/hand_labels_2024 OUT=$PROJ/results/hand_labels_2024_census
SET=$(sed -n 's/^window\.SET = "\([0-9a-f]*\)";$/\1/p' "$OUT/blind/index.js")
[ -n "$SET" ] || { echo "no chip set in $OUT/blind/index.js"; exit 1; }
L1=hand_labels/labels_830c1342a72bfe59.csv L=hand_labels/census/labels_$SET.csv
echo "e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490  protocols/hand_labels/prereg_hand_labels_2024.md" | sha256sum -c -
echo "8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c  protocols/hand_labels/prereg_hand_labels_2024_amendment1.md" | sha256sum -c -
echo "7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5  protocols/hand_labels/prereg_hand_labels_2024_amendment2.md" | sha256sum -c -
echo "5affc5b50cb3ff87e410946c4a049f2626e8686df3a70381c3a7ef037684a5b3  protocols/hand_labels/prereg_hand_labels_2024_amendment3.md" | sha256sum -c -
echo "b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94  $FIRST/key/key.csv" | sha256sum -c -
echo "b02811706e26981aef67696eee4adaa104c689b0fa760a5c7d3568a5206f3d8f  $L1" | sha256sum -c -
[ -f "$L" ] || { echo "no $L"; exit 1; }
[ ! -e "$OUT/estimate" ] || { echo "$OUT/estimate exists; stopping"; exit 1; }
for f in "$FIRST"/key/olmoearth_2024Q2.tif "$FIRST"/key/kelpwatch_2024Q2.tif "$FIRST"/blind/index.js; do
  [ -f "$f" ] || { echo "no $f (scratch purge? restore it from the backup first)"; exit 1; }
done
[ "$(ls "$FIRST"/blind/H*.png | wc -l)" -eq 150 ] && [ "$(ls "$OUT"/blind/C*.png | wc -l)" -eq 188 ] \
  || { echo "the first 150 or the census 188 chips are not all on scratch"; exit 1; }
"$THESIS_VENV/bin/python" -c "import importlib.metadata as m; print('olmoearth-inferencex', m.version('olmoearth-inferencex'))"

echo "######## $(date -Is) census estimate"
"$THESIS_VENV/bin/python" -m kelp census-estimate --first "$FIRST" --census "$OUT" --first-labels "$L1" --labels "$L"
cp "$L" "$OUT/estimate/"
echo "== $(date -Is) done"; ls -la "$OUT/estimate"
