#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-seed-summary
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Q2c arms with seeds (scripts/18_seed_summary.py), after the 14_seed_run.sbatch runs: per-run measures on the
# 2024 Q2 test cells and arm means with exact permutation p-values over seeds.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" scripts/18_seed_summary.py "$@"
mkdir -p "$PROJ/results/q2c" && cp outputs/seed_runs_*.csv outputs/seed_arms_*.csv "$PROJ/results/q2c/"
