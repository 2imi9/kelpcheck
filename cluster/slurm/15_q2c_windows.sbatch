#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-q2c-windows
#SBATCH -c 16
#SBATCH --mem=32G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Training windows for the Q2c arms in our own pipeline: the pool tasks each 100% arm added in Studio
# (scripts/15_q2c_pool_csv.py), as window groups q2c_seen100 and q2c_unseen100 beside label_q2, with Sentinel-2
# prepared and materialized as in 03, then the 04 gate on those groups only (windows with fewer than 3 periods are
# retagged short_train, as label_q2's were). label_q2 and the prediction windows are not touched.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
for g in q2c_seen100 q2c_unseen100; do
  [ ! -e "$DATASET/windows/$g" ] || { echo "$DATASET/windows/$g exists; stopping"; exit 1; }
done
cd "$CODE"
"$THESIS_VENV/bin/python" scripts/15_q2c_pool_csv.py
source "$VENV/bin/activate"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
for arm in seen unseen; do
  G=q2c_${arm}100
  echo "== $G"
  python cluster/make_windows.py --root "$DATASET" --group "$G" \
    --labels "$CODE/studio_upload/q2c/kelp_labels_Q2_pool_${arm}_100.csv"
  time rslearn dataset prepare --root "$DATASET" --group "$G" --workers 8 $R --no-ignore-errors
  time rslearn dataset materialize --root "$DATASET" --group "$G" --workers "$SLURM_CPUS_PER_TASK" $R --no-ignore-errors
  du -sh "$DATASET/windows/$G"
done
python cluster/check_dataset.py --root "$DATASET" --groups q2c_seen100 q2c_unseen100 --retag-short --zeros --workers 8
