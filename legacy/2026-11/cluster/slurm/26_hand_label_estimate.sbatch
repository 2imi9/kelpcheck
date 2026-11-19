#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-handest
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Hand-label check, step 3 (prereg_hand_labels_2024.md with amendments 1 to 3). Submit only after the labels are saved
# in hand_labels/ and their SHA-256 is recorded in README "Still to do". CPU only, no network. Joins the checked labels
# to the key that job 1682812 wrote (checked by its SHA-256) and runs oe-inferencex estimate and the other measures of
# the protocol and its amendments.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
OUT=$PROJ/results/hand_labels_2024
SET=$(sed -n 's/^window\.SET = "\([0-9a-f]*\)";$/\1/p' "$OUT/blind/index.js")
[ -n "$SET" ] || { echo "no chip set in $OUT/blind/index.js"; exit 1; }
L=hand_labels/labels_$SET.csv
echo "e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490  prereg_hand_labels_2024.md" | sha256sum -c -
echo "8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c  prereg_hand_labels_2024_amendment1.md" | sha256sum -c -
echo "7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5  prereg_hand_labels_2024_amendment2.md" | sha256sum -c -
echo "5affc5b50cb3ff87e410946c4a049f2626e8686df3a70381c3a7ef037684a5b3  prereg_hand_labels_2024_amendment3.md" | sha256sum -c -
echo "b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94  $OUT/key/key.csv" | sha256sum -c -
echo "b02811706e26981aef67696eee4adaa104c689b0fa760a5c7d3568a5206f3d8f  $L" | sha256sum -c -
[ ! -e "$OUT/estimate" ] || { echo "$OUT/estimate exists; stopping"; exit 1; }
"$THESIS_VENV/bin/python" -c "import importlib.metadata as m; print('olmoearth-inferencex', m.version('olmoearth-inferencex'))"

echo "######## $(date -Is) estimate"
"$THESIS_VENV/bin/python" scripts/24_hand_label_estimate.py --dir "$OUT" --labels "$L"
cp "$L" "$OUT/estimate/"
echo "== $(date -Is) done"; ls -la "$OUT/estimate"
