#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-check
#SBATCH -c 8
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Gate before the Landsat runs: fails if any window of these groups has no Landsat period or an unfinished one.
# No retagging: the training set (split tags) stays the one Sentinel-2 set, the same for every arm.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
export DATASET=$PROJ/rsl_landsat
print_env
source "$VENV/bin/activate"
python "$CODE/cluster/check_dataset.py" --root "$DATASET" --layer landsat --zeros --workers 8 \
  --groups label_q2 $(seq -f predict_%g 2013 2026)
du -sh "$DATASET"
