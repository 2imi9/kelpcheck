#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-imagery
#SBATCH -c 16
#SBATCH --mem=32G
#SBATCH -t 06:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%A_%a.out
#SBATCH --array=0-14%2
# The landsat layer for every window group of the Landsat dataset (prereg_landsat.md): task 0 = label_q2, then
# predict_2013 to predict_2026. Only the landsat layer is touched (--enabled-layers). As in 03_materialize, a request
# that still fails after the retries stops the task; resubmitting resumes (finished windows are skipped).
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
export DATASET=$PROJ/rsl_landsat AWS_DEFAULT_REGION=us-west-2
print_env
source "$VENV/bin/activate"
GLIST=(label_q2 $(seq -f predict_%g 2013 2026))
[ "$SLURM_ARRAY_TASK_ID" -lt "${#GLIST[@]}" ] || { echo "task $SLURM_ARRAY_TASK_ID beyond ${#GLIST[@]} groups"; exit 1; }
G=${GLIST[$SLURM_ARRAY_TASK_ID]}
echo "group $G"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
time rslearn dataset prepare --root "$DATASET" --group "$G" --enabled-layers landsat --workers 8 $R --no-ignore-errors
time rslearn dataset materialize --root "$DATASET" --group "$G" --enabled-layers landsat \
  --workers "$SLURM_CPUS_PER_TASK" $R --no-ignore-errors
du -sh "$DATASET/windows/$G"
