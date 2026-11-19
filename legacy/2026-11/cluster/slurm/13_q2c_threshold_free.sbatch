#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-q2c-apcheck
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Threshold-free check on the Q2c models (scripts/14_q2c_threshold_free.py): average precision of P(kelp) per model
# with paired bootstrap intervals, F1 at matched operating points, and recall by Kelpwatch canopy bin. Reads the
# per-cell CSVs of script 08; writes outputs/q2c_threshold_free_<year>Q<q>.csv and q2c_canopy_recall_<year>Q<q>.csv.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" scripts/14_q2c_threshold_free.py "$@"
mkdir -p "$PROJ/results/q2c" && cp outputs/q2c_threshold_free_*.csv outputs/q2c_canopy_recall_*.csv "$PROJ/results/q2c/"
