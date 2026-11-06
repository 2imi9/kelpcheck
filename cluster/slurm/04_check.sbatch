#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-check
#SBATCH -c 8
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Gate before training: fails if any prediction window has no imagery or any group is unfinished.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
source "$VENV/bin/activate"
python "$CODE/cluster/check_dataset.py" --root "$DATASET" --retag-short --zeros --workers 8
du -sh "$DATASET"
