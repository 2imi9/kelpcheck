#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-index
#SBATCH -c 2
#SBATCH --mem=16G
#SBATCH -t 00:40:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Q1: Kelp Difference and NDVI thresholds against the OlmoEarth runs, 2024, same cells (scripts/20_index_baseline.py).
# Reads the predict_2024 Sentinel-2 windows of the rslearn dataset and the per-cell CSVs of script 08. CPU only.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
[ -d "$DATASET/windows/predict_2024" ] || { echo "no predict_2024 windows in $DATASET"; exit 1; }
ls "$DATASET/windows/predict_2024" | wc -l
ls "$(ls -d "$DATASET"/windows/predict_2024/*/ | head -1)layers" || true
"$THESIS_VENV/bin/python" scripts/20_index_baseline.py --dataset "$DATASET" --group predict_2024
mkdir -p "$PROJ/results/index_baseline"
cp outputs/index_baseline_2024Q2.csv data/processed/predictions/index_*_2024Q2_cells.csv "$PROJ/results/index_baseline/"
