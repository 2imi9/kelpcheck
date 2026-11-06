#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-outside
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Kelp mapped outside the Kelpwatch habitat cells, split into land, sea next to the beds and open water with ESA
# WorldCover 2021 (cluster/outside_habitat.py), for every year of $RUN_NAME's maps from 07. Reads two WorldCover tiles
# from ESA's public bucket over HTTPS, only the blocks the maps cover. Submit with --export=ALL,RUN_NAME=studio_tiny.
# Reads only; writes one new CSV.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
[ -f "$CODE/cluster/outside_habitat.py" ] || { echo "missing $CODE/cluster/outside_habitat.py"; exit 1; }
M=()
for Y in $YEARS; do  # a missing year stops the job before anything runs, never a silent skip
  D=$PROJ/maps/${RUN_NAME}_${Y}Q2/studio_style
  [ -d "$D" ] || { echo "missing $D"; exit 1; }
  M+=("$D")
done
cd "$CODE"
"$THESIS_VENV/bin/python" cluster/outside_habitat.py "${M[@]}" \
  --out "$PROJ/results/$RUN_NAME/outputs/outside_habitat_${RUN_NAME}_${SLURM_JOB_ID}.csv"
