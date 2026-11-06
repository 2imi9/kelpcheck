#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-canopy
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Recall and confidence by Kelpwatch canopy on the held-out 2024 Q2 cells (cluster/canopy_recall.py): Studio's own
# cells first (its top-k 2 export, so only the pixels it kept), then $RUN_NAME's full-coverage cells, which 07 gathered
# in results/$RUN_NAME/predictions. Other years: add their cells files to the list. Submit with
# --export=ALL,RUN_NAME=studio_tiny. Reads only; writes one new CSV.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
P=$PROJ/results/$RUN_NAME/predictions OLD=$CODE/data/processed/predictions/tiny_q2_p4_2024Q2_cells.csv
for f in "$CODE/cluster/canopy_recall.py" "$OLD" "$P/${RUN_NAME}_2024Q2_cells.csv"; do [ -f "$f" ] || { echo "missing $f"; exit 1; }; done
cd "$CODE"
"$THESIS_VENV/bin/python" cluster/canopy_recall.py "$OLD" "$P/${RUN_NAME}_2024Q2_cells.csv" \
  --out "$PROJ/results/$RUN_NAME/outputs/canopy_recall_${RUN_NAME}_${SLURM_JOB_ID}.csv"
