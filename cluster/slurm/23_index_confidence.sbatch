#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-indexconf
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:20:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Q2b control: model confidence against an index's distance from its cutoff (scripts/21_index_confidence.py).
# Reads the per-cell CSVs of scripts 08 and 20. CPU only.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" scripts/21_index_confidence.py
mkdir -p "$PROJ/results/index_baseline"
cp outputs/index_confidence_2024Q2.csv "$PROJ/results/index_baseline/"
