#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-windows
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 00:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Training windows with labels (label_q2) and prediction windows over the sea polygon (predict_<year>).
# Run once: running it again rewrites window metadata and undoes the re-tagging done by 04_check.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
source "$VENV/bin/activate"
test ! -e "$DATASET/windows" || { echo "$DATASET/windows exists; use a new DATASET"; exit 1; }
mkdir -p "$DATASET" && cp "$CODE/cluster/config.json" "$DATASET/config.json"
python "$CODE/cluster/make_windows.py" --root "$DATASET" --labels "$CODE/studio_upload/kelp_labels_Q2.csv" \
  --aoi "$CODE/studio_upload/prediction_area_water.geojson" --years $YEARS
du -sh "$DATASET"
