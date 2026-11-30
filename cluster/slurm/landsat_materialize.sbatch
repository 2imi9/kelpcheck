#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-imagery
#SBATCH -c 16
#SBATCH --mem=32G
#SBATCH -t 12:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%A_%a.out
#SBATCH --array=0-14%1
# The landsat layer for every window group of the Landsat dataset (protocols/landsat/prereg_landsat.md, amendment 1): task 0 = label_q2,
# then predict_2013 to predict_2026, one group at a time so no scene is written by two tasks at once; a group reuses
# the scenes earlier groups downloaded. Each task lists scenes (prepare, USGS scene search), downloads the picked
# scenes whole into the tile store (ingest; cluster/usgs_landsat_kelp.py skips scenes already there) and crops the
# windows (materialize). Only the landsat layer is touched (--enabled-layers). Windows and scenes go in batches so a
# batch shares one USGS login. Stops if another Landsat download or smoke job is queued or running. As in
# 03_materialize, a request that still fails after the retries stops the task; resubmitting resumes (finished windows
# and downloaded scenes are skipped). Needs ~/.usgs_m2m (mode 600), and the dataset's landsat layer must be
# cluster/landsat_layer.json (landsat_smoke puts it there).
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
export DATASET=$PROJ/rsl_landsat
print_env
source "$VENV/bin/activate"
M=$HOME/.usgs_m2m
test -s "$M" || { echo "no ~/.usgs_m2m"; exit 1; }
[ "$(stat -c %a "$M")" = 600 ] || { echo "~/.usgs_m2m is not mode 600"; exit 1; }
# Two lines, M2M_USERNAME=<name> and M2M_TOKEN=<token>, read as text (never run as shell code, so never echoed).
M2M_USERNAME=$(sed -n "s/^M2M_USERNAME=//p" "$M" | sed -n 1p)
M2M_TOKEN=$(sed -n "s/^M2M_TOKEN=//p" "$M" | sed -n 1p)
[ -n "$M2M_USERNAME" ] && [ -n "$M2M_TOKEN" ] || { echo "~/.usgs_m2m lacks an M2M_USERNAME= or M2M_TOKEN= line"; exit 1; }
export M2M_USERNAME M2M_TOKEN
# One writer at a time: stop if another download or smoke job is queued or running.
others=$(squeue -h -u "$USER" -n kt-ls-imagery,kt-ls-smoke -o %F 2>/dev/null | sort -u | { grep -v -x "$SLURM_ARRAY_JOB_ID" || true; })
[ -z "$others" ] || { echo "another Landsat job is queued or running ($others); stopping"; exit 1; }
python - "$DATASET/config.json" "$CODE/cluster/landsat_layer.json" <<'PY'
import json, sys
cfg, want = (json.load(open(p)) for p in sys.argv[1:])
assert cfg["layers"].get("landsat") == want, "the dataset's landsat layer is not cluster/landsat_layer.json (run landsat_smoke first)"
PY
GLIST=(label_q2 $(seq -f predict_%g 2013 2026))
[ "$SLURM_ARRAY_TASK_ID" -lt "${#GLIST[@]}" ] || { echo "task $SLURM_ARRAY_TASK_ID beyond ${#GLIST[@]} groups"; exit 1; }
G=${GLIST[$SLURM_ARRAY_TASK_ID]}
echo "group $G"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
A=(--root "$DATASET" --group "$G" --enabled-layers landsat)
time rslearn dataset prepare "${A[@]}" --workers 8 --batch-size 20 $R --no-ignore-errors
time rslearn dataset ingest "${A[@]}" --workers 8 --batch-size 4 $R --no-ignore-errors
time rslearn dataset materialize "${A[@]}" --workers "$SLURM_CPUS_PER_TASK" --batch-size 20 $R --no-ignore-errors
du -sh "$DATASET/windows/$G" "$DATASET/tiles/landsat" || true
