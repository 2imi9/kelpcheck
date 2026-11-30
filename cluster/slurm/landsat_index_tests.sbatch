#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-index-tests
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:20:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Landsat amendment 3 (protocols/landsat/prereg_landsat_amendment3_index.md): the index code's tests on stand-in
# rasters (tests/test_landsat_index.py) and the package tests, which import every command's module. CPU only, no
# network, no dataset read or written: run before the first job that writes Landsat pixels.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" -m pytest -q tests/test_landsat_index.py tests/test_package.py
echo "== $(date -Is) done"
