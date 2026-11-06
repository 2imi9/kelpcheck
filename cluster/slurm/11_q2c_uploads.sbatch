#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-q2c
#SBATCH -c 1
#SBATCH --mem=2G
#SBATCH -t 00:10:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Q2c upload files for Studio (scripts/12_q2c_uploads.py): the Q2 base labels plus a matched batch of pool_seen or
# pool_unseen tasks as train, at each budget. Reads two GeoJSONs; writes only into studio_upload/q2c (new folder).
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
for f in "$CODE/scripts/12_q2c_uploads.py" "$CODE/studio_upload/kelp_labels_Q2.geojson" "$CODE/data/processed/labels_pools.geojson"; do
  [ -f "$f" ] || { echo "missing $f"; exit 1; }
done
[ ! -e "$CODE/studio_upload/q2c" ] || { echo "$CODE/studio_upload/q2c exists; move it aside first"; exit 1; }
cd "$CODE"
"$THESIS_VENV/bin/python" -c "import numpy, pandas; print('numpy', numpy.__version__, '| pandas', pandas.__version__)"
"$THESIS_VENV/bin/python" scripts/12_q2c_uploads.py
ls -l studio_upload/q2c
sha1sum studio_upload/kelp_labels_Q2.geojson data/processed/labels_pools.geojson studio_upload/q2c/*
