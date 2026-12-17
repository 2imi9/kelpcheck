#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch,rtx-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-bench-models
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 2:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Nine runs of five frozen models, three seeds each (cluster/benchmark_models.py;
# protocols/hand_labels/plan_random_test_sample_models.md). It saves test predictions and prints validation scores only.
# The weights are downloaded beforehand on the login node (--weights). The scoring tool is our local copy of
# geo-eval-harness, branch kelp, with its own environment.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
H=$PROJ/harness/geo-eval-harness OUT=$HOME/kelp_benchmark_predictions
export TORCH_HOME=$PROJ/torch HF_HUB_OFFLINE=1
unset PYTHONPATH
echo "== $(date -Is) job $SLURM_JOB_ID on $(hostname)"; nvidia-smi -L
cd "$H"
.venv/bin/python -c "import torch, geo_eval_harness; print('torch', torch.__version__, torch.cuda.is_available())"
test -e data/kelp/windows.csv
.venv/bin/python "$CODE/cluster/benchmark_models.py" --out "$OUT"
echo "== $(date -Is) done"; du -sh "$OUT"; ls "$OUT"
