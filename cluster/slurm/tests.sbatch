#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-tests
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:20:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# The package's tests on stand-in data (every file in tests/), for a code change that no other job tests before it
# runs. CPU only, no network, no dataset or result read or written.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
"$THESIS_VENV/bin/python" -m pytest -q tests
echo "== $(date -Is) done"
