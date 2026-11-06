#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch,rtx-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-eval
#SBATCH -c 8
#SBATCH --mem=48G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Test on Studio's test split (the like-for-like number for Studio's F1 0.915), then predict every pixel of
# every prediction window for each year. Batch 1 on purpose: in eval mode the encoder ignores the padding mask,
# so mixing windows with different numbers of periods in one batch would leak padding.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
source "$VENV/bin/activate"; export HF_HUB_OFFLINE=1
RUN_DIR=$MANAGEMENT_DIR/$PROJECT_NAME/$RUN_NAME
if [ "$RUN_NAME" = studio_tiny ] && [ ! -f "$RUN_DIR/best.ckpt" ]; then  # Studio's own weights, made by 01_smoke
  mkdir -p "$RUN_DIR" && cp "$PROJ/weights/studio_tiny_rslearn.ckpt" "$RUN_DIR/best.ckpt"
fi
test -f "$RUN_DIR/best.ckpt" || { echo "no best.ckpt for $RUN_NAME"; exit 1; }
W="--data.init_args.num_workers $SLURM_CPUS_PER_TASK"
rslearn model test --config "$MODEL_YAML" $W 2>&1 | tee "$CODE/slurm/test-${RUN_NAME}-${SLURM_JOB_ID}.txt"
if [ "$RUN_NAME" = studio_tiny ]; then  # the data decide Studio's period order; predict with the better one
  rslearn model test --config "$CODE/cluster/model_tiny.yaml" $W 2>&1 \
    | tee "$CODE/slurm/test-${RUN_NAME}-oldest-first-${SLURM_JOB_ID}.txt"
  acc() { awk '/test_accuracy/ { if (match($0, /[0-9]+\.[0-9]+/)) { print substr($0, RSTART, RLENGTH); exit } }' "$1"; }
  NEW=$(acc "$CODE/slurm/test-${RUN_NAME}-${SLURM_JOB_ID}.txt")
  OLD=$(acc "$CODE/slurm/test-${RUN_NAME}-oldest-first-${SLURM_JOB_ID}.txt")
  [ -n "$NEW" ] && [ -n "$OLD" ] || { echo "could not read test_accuracy from both test logs"; exit 1; }
  if awk -v o="$OLD" -v n="$NEW" 'BEGIN { exit !(o > n) }'; then MODEL_YAML=$CODE/cluster/model_tiny.yaml; fi
  echo "period order: newest first $NEW, oldest first $OLD; predicting with $MODEL_YAML"
fi
for Y in $YEARS; do
  echo "== predict $Y"
  PREDICT_GROUP=predict_$Y rslearn model predict --config "$MODEL_YAML" --data.init_args.batch_size 1 $W
done
