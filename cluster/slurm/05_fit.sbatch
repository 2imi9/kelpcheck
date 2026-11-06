#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch,rtx-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-fit
#SBATCH -c 16
#SBATCH --mem=96G
#SBATCH -t 06:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Fine-tune. RUN_NAME and MODEL_YAML come from the submit line (default: v1.3 Base). Resubmitting resumes from
# last.ckpt. Early stopping on val accuracy (patience 20) usually ends it well before 100 epochs.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
source "$VENV/bin/activate"; export HF_HUB_OFFLINE=1
python -c "import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0))"
nvidia-smi --query-gpu=timestamp,memory.used,memory.total,utilization.gpu --format=csv -l 60 \
  > "$CODE/slurm/gpu-${SLURM_JOB_ID}.csv" &
NV=$!; trap 'kill $NV 2>/dev/null || true' EXIT
rslearn model fit --config "$MODEL_YAML"
ls -la "$MANAGEMENT_DIR/$PROJECT_NAME/$RUN_NAME"
