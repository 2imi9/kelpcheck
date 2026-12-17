#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-bench-model-score
#SBATCH -c 4
#SBATCH --mem=32G
#SBATCH -t 02:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Scores the predictions of cluster/slurm/benchmark_models.sbatch (kelp/benchmark_model_score.py;
# protocols/hand_labels/plan_random_test_sample_models.md). CPU only, no network.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
DATA=$HOME/kelp_benchmark PRED=$HOME/kelp_benchmark_predictions OUT=$HOME/kelp_benchmark_model_scores
"$THESIS_VENV/bin/python" -m pytest -q tests/test_benchmark_score.py tests/test_benchmark_model_score.py
"$THESIS_VENV/bin/python" -m kelp benchmark-model-score --data "$DATA" --pred "$PRED" --out "$OUT"
echo "== $(date -Is) done"; ls -la "$OUT"
