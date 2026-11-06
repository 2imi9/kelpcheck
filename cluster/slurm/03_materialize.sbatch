#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-imagery
#SBATCH -c 16
#SBATCH --mem=32G
#SBATCH -t 06:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%A_%a.out
#SBATCH --array=0-11%2
# Array, one task per window group: task 0 = label_q2, then predict_<year> for each year in $YEARS.
# The range must be 0 to the number of YEARS (11 years, 2016 to 2026, so 0-11); %2 runs two at a time (32 CPUs).
# prepare and materialize both fail on a request that still fails after the retries, so a network error stops the
# chain at this task instead of silently dropping windows; resubmitting resumes (finished windows are skipped).
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
source "$VENV/bin/activate"
GLIST=(label_q2 $(for y in $YEARS; do echo predict_$y; done))
[ "$SLURM_ARRAY_TASK_ID" -lt "${#GLIST[@]}" ] || { echo "task $SLURM_ARRAY_TASK_ID beyond ${#GLIST[@]} groups"; exit 1; }
G=${GLIST[$SLURM_ARRAY_TASK_ID]}
echo "group $G"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
time rslearn dataset prepare --root "$DATASET" --group "$G" --workers 8 $R --no-ignore-errors
time rslearn dataset materialize --root "$DATASET" --group "$G" --workers "$SLURM_CPUS_PER_TASK" $R --no-ignore-errors
du -sh "$DATASET/windows/$G"
