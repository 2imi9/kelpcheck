#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-aviris-estimate
#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 08:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/independent_refs/prereg_aviris_2022.md, job 2. Submit only after that plan and this code are committed to
# git and job 1 has finished. CPU only, no network. Checks every input first and stops before reading any scene if one
# is missing; then python -m kelp aviris-reference applies the canopy rule to the downloaded scenes (no image drawn,
# counts only in the log) and python -m kelp aviris-estimate joins the 2022 census's maps and NAIP labels and writes
# the checks, the decision and the reported lines. Submit with COMMITS=<plan commit>,<code commit> exported.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
AV=$PROJ/aviris REF=$PROJ/results/aviris_reference R=$PROJ/results P=data/processed/predictions
BACKUP=$HOME/kelp_scratch_backup_2026-11-12/rsl_dataset KEEP=$HOME/aviris_2022_results
LY=hand_labels/naip2022/labels_7e6cda86e4f79144.csv LQ=hand_labels/naip2022_landsat/labels_3351189644ea1cbd.csv
for D in "$REF" outputs/aviris "$KEEP"; do
  [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }
done
miss=0
need() { [ -s "$1" ] || { echo "missing $1"; miss=1; }; }
need "$AV/scenes.csv"; need "$AV/tide_9411340_2022Q2.csv"; need "$AV/summary.json"
need data/processed/habitat_cells.csv; need studio_upload/prediction_area_water.geojson; need "$LY"; need "$LQ"
TESTS="tests/test_aviris_download.py tests/test_aviris_reference.py tests/test_aviris_estimate.py"
for f in kelp/aviris/download.py kelp/aviris/reference.py kelp/aviris/estimate.py $TESTS \
         protocols/independent_refs/prereg_aviris_2022.md; do need "$f"; done
for s in 0 1 2 3 4; do for a in ts_base ls_s2 ls_s2l8 ls_l8; do need "$P/${a}_${s}_2022Q2_cells.csv"; done
  need "$P/ts_base_${s}_2024Q2_cells.csv"; done
for f in tiny_q2_p4_fix_2024Q2_cells.csv index_kd_2024Q2_cells.csv index_ndvi_2024Q2_cells.csv; do need "$P/$f"; done
for j in hand_labels_2022 landsat_naip_chips/2022; do
  need "$R/$j/key/key.csv"; need "$R/$j/blind/index.js"
  [ "$( (ls "$R/$j"/blind/*.png 2>/dev/null || true) | wc -l)" -gt 0 ] || { echo "missing $R/$j/blind/*.png"; miss=1; }
done
need "$R/hand_labels_2022/key/olmoearth_2022Q2.tif"; need "$R/hand_labels_2022/key/kelpwatch_2022Q2.tif"
if [ -s "$AV/scenes.csv" ]; then
  # Every scene job 1 marked ok or present must be in rfl/ (the file column is the fifth).
  n=0; while IFS=, read -r _ _ _ _ file _ _ status _; do
    case "$status" in ok|present) n=$((n + 1)); need "$AV/rfl/$file";; esac
  done < <(tail -n +2 "$AV/scenes.csv")
  echo "$n scenes to read"
fi
N=$( (ls -d "$BACKUP"/windows/predict_2022/*/ 2>/dev/null || true) | wc -l)
T=$( (ls "$BACKUP"/windows/predict_2022/*/layers/sentinel2_l2a*/*/geotiff.tif 2>/dev/null || true) | wc -l)
echo "predict_2022 in the backup: $N windows, $T Sentinel-2 images"
[ "$N" -eq 153 ] && [ "$T" -eq 459 ] || { echo "the backup's predict_2022 windows are incomplete"; miss=1; }
[ -n "${COMMITS:-}" ] || { echo "set COMMITS=<plan commit>,<code commit> at submission"; miss=1; }
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping before any scene is read"; exit 1; }
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py $TESTS

echo "######## $(date -Is) python -m kelp aviris-reference"
"$THESIS_VENV/bin/python" -m kelp aviris-reference --aviris "$AV" --out "$REF" --workers 8
echo "######## $(date -Is) python -m kelp aviris-estimate"
"$THESIS_VENV/bin/python" -m kelp aviris-estimate --reference "$REF" --aviris "$AV" --chips-2022 "$R/hand_labels_2022" \
  --labels-2022 "$LY" --new "$R/landsat_naip_chips" --new-labels-2022 "$LQ" --dataset "$BACKUP" --commits "$COMMITS"
# outputs/ and scratch are purged after 30 days: keep a copy in $HOME, outside $CODE.
mkdir -p "$KEEP"/reference && cp outputs/aviris/results.json outputs/aviris/cells.csv "$KEEP"/
cp "$REF"/*.csv "$REF"/endmember.json "$KEEP"/reference/
cp "$AV"/scenes.csv "$AV"/summary.json "$AV"/tide_*.csv "$KEEP"/
cp protocols/independent_refs/prereg_aviris_2022.md "$KEEP"/
echo "== $(date -Is) done"; ls -la "$KEEP"
