#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-q2c-compare
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:10:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Q2c arms side by side on the same 2024 Q2 test cells (scripts/13_q2c_compare.py), after 08_score_studio.sbatch has
# run for each arm. Reads the per-cell CSVs of script 08; writes outputs/q2c_compare_<year>Q<q>_vs_<reference>.csv.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" scripts/13_q2c_compare.py "$@"
mkdir -p "$PROJ/results/q2c" && cp outputs/q2c_compare_*.csv "$PROJ/results/q2c/"
