#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-bench-score
#SBATCH -c 4
#SBATCH --mem=32G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Scores the simple baselines, and the OlmoEarth v1.2 Tiny maps made earlier, on the benchmark's files
# (kelp/benchmark_score.py; protocols/hand_labels/plan_random_test_sample_comparisons.md). CPU only, no network.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
DATA=$HOME/kelp_benchmark MAPS=$HOME/kelp_scratch_backup_2026-11-12/maps OUT=$HOME/kelp_benchmark_scores
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
for f in windows.csv train_s2.npy train_mask.npy test_same_coast_s2.npy test_new_coasts_s2.npy \
  test_same_coast_classes.npy test_new_coasts_classes.npy \
  test_new_coasts_naip_classes.npy test_new_coasts_last_year_classes.npy; do need "$DATA/$f"; done
for s in 0 1 2 3 4; do for y in 2016 2017 2018 2019 2020 2021 2022 2023 2024; do for z in 32610 32611; do
  need "$MAPS/ts_base_${s}_${y}Q2/p_kelp/p_kelp_$z.tif"; done; done; done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping"; exit 1; }
"$THESIS_VENV/bin/python" -m pytest -q tests/test_benchmark_score.py
"$THESIS_VENV/bin/python" -m kelp benchmark-score --data "$DATA" --maps "$MAPS" --out "$OUT"
echo "== $(date -Is) done"; ls -la "$OUT"
