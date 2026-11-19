#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-threshold
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Does the kelp call threshold carry across coasts, and how many local labels fix it (scripts/16_threshold_transfer.py)?
# Reads the per-cell CSVs of script 08; writes outputs/threshold_transfer_<year>Q<q>.csv. Pass --names to add runs.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" scripts/16_threshold_transfer.py "$@"
mkdir -p "$PROJ/results/q2c" && cp outputs/threshold_transfer_*.csv "$PROJ/results/q2c/"
