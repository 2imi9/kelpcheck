#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-disagree
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:20:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Disagreement between retrained models as an error flag against each model's own confidence
# (scripts/17_disagreement.py). Reads the per-cell CSVs of script 08; writes outputs/disagreement_<tag>_<year>Q<q>.csv.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" scripts/17_disagreement.py "$@"
mkdir -p "$PROJ/results/q2c" && cp outputs/disagreement_*.csv "$PROJ/results/q2c/"
