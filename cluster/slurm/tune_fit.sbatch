#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-tune1
#SBATCH -c 16
#SBATCH --mem=96G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%A_%a.out
# One fit of the training-settings search in protocols/model_size/prereg_model_size_tuned.md, on a B200 node: line
# SLURM_ARRAY_TASK_ID of LIST (cluster/tune/round1.txt or round2.txt; each line: run name, seed, candidate file). Fit
# only, on the rsl_landsat train windows with the validation windows checked after each epoch: no test split, no
# prediction, no score. The job name gives the round (kt-tune1 or kt-tune2) and must match LIST; the scoring job counts
# each round's GPU minutes by it. Round 1, at most 2 fits at a time:
#   sbatch -J kt-tune1 --array=1-20%2 --export=ALL,LIST=cluster/tune/round1.txt cluster/slurm/tune_fit.sbatch
# A round-2 fit first checks, with round 1's outputs/tune/round1/results.json, that round 1 called for it (and that an
# F2 file is on the plan's menu). After a crash or a lost node, keep the run's folder under a new name, then submit its
# line again with the same job name and --array=<line>. The fits share the output layer out_hp_search, which fit never
# writes: rslearn's prediction writer only needs it in the dataset config.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
export DATASET=$PROJ/rsl_landsat
: "${LIST:?set LIST}" "${SLURM_ARRAY_TASK_ID:?submit as an array job}"
case "$SLURM_JOB_NAME" in kt-tune1|kt-tune2) ;; *) echo "job name $SLURM_JOB_NAME: use kt-tune1 or kt-tune2"; exit 1;; esac
ROUND=${SLURM_JOB_NAME#kt-tune}
[ "$LIST" = "cluster/tune/round$ROUND.txt" ] || { echo "job $SLURM_JOB_NAME reads cluster/tune/round$ROUND.txt, not $LIST"; exit 1; }
cd "$CODE"
LINE=$(sed -n "${SLURM_ARRAY_TASK_ID}p" "$LIST")
read -r RUN_NAME SEED BASE_YAML EXTRA <<< "$LINE"
[[ "$RUN_NAME" =~ ^hp_(tiny|base)_(c[1-5]|f2)_([0-4])$ ]] && [ -z "$EXTRA" ] && [ "$SEED" = "${BASH_REMATCH[3]}" ] \
  && [ "$BASE_YAML" = "cluster/tune/${BASH_REMATCH[1]}_${BASH_REMATCH[2]}.yaml" ] \
  || { echo "line $SLURM_ARRAY_TASK_ID of $LIST is not 'hp_<size>_<candidate>_<seed> <seed> <its file>': $LINE"; exit 1; }
[ -f "$BASE_YAML" ] || { echo "missing $BASE_YAML"; exit 1; }
[ -d "$DATASET/windows/label_q2" ] || { echo "no label_q2 windows in $DATASET"; exit 1; }
if [ "$ROUND" = 2 ]; then
  "$THESIS_VENV/bin/python" -c 'import sys; from kelp import tune; tune.check_round2_line(*sys.argv[1:])' \
    "$RUN_NAME" outputs/tune/round1/results.json
fi
export RUN_NAME OUTPUT_LAYER=out_hp_search PREDICT_GROUP=predict_2024
print_env
echo "line $SLURM_ARRAY_TASK_ID of $LIST: run $RUN_NAME, seed $SEED, candidate file $BASE_YAML, dataset $DATASET"
RUN_DIR=$MANAGEMENT_DIR/$PROJECT_NAME/$RUN_NAME
[ ! -e "$RUN_DIR" ] || { echo "$RUN_DIR exists; keep it under a new name before a rerun"; exit 1; }
source "$VENV/bin/activate"; export HF_HUB_OFFLINE=1
ulimit -n "$(ulimit -Hn)" 2>/dev/null || true; echo "open files limit $(ulimit -n)"  # as in seed_run.sbatch
python -c "import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0))"
stamp() { echo "== $(date -Is) $*"; }

# This run's config: the candidate file with its seed; the substitution must hit exactly once.
CFG=$PROJ/configs/$RUN_NAME.yaml; mkdir -p "$PROJ/configs"
sed -e "s/^seed_everything: 0$/seed_everything: $SEED/" "$BASE_YAML" > "$CFG"
[ "$(grep -c "^seed_everything: $SEED$" "$CFG")" = 1 ] || { echo "seed not set in $CFG"; exit 1; }
diff "$BASE_YAML" "$CFG" || true

# The shared output layer, added if missing (the previous config is kept). Two fits that start together may both add
# it: each writes the same content to its own temporary file and renames it into place.
python - "$DATASET/config.json" "$OUTPUT_LAYER" "$SLURM_JOB_ID" <<'EOF'
import json, os, shutil, sys
path, layer, job = sys.argv[1:]
cfg = json.load(open(path))
if layer in cfg["layers"]:
    print(f"layer {layer} already in the dataset config")
else:
    shutil.copy2(path, f"{path}.pre-{job}")
    cfg["layers"][layer] = {"type": "raster", "band_sets": [{"bands": ["absent", "present"], "dtype": "float32"}]}
    tmp = f"{path}.tmp-{job}"
    with open(tmp, "w") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, path)
    print(f"added layer {layer}; previous config kept as config.json.pre-{job}")
EOF

nvidia-smi --query-gpu=timestamp,memory.used,memory.total,utilization.gpu --format=csv -l 60 \
  > "$CODE/slurm/gpu-${SLURM_JOB_ID}.csv" &
NV=$!; trap 'kill $NV 2>/dev/null || true' EXIT
stamp fit; T0=$SECONDS
rslearn model fit --config "$CFG"
FIT_S=$((SECONDS - T0))
M=$RUN_DIR/lightning_logs/version_0/metrics.csv
{ test -f "$RUN_DIR/best.ckpt" && test -f "$M"; } || { echo "no best.ckpt or no fit log in $RUN_DIR"; exit 1; }
tail -2 "$M"
# Written only when the fit returned: python -m kelp tune scores no search run without it, and finds the job in the
# sacct listing by sacct_id (the array task's id there).
printf 'sacct_id: %s_%s\njob_name: %s\nlist: %s\nline: %s\njob: %s\nhost: %s\ngpu: %s\nfit_seconds: %s\n' \
  "$SLURM_ARRAY_JOB_ID" "$SLURM_ARRAY_TASK_ID" "$SLURM_JOB_NAME" "$LIST" "$SLURM_ARRAY_TASK_ID" "$SLURM_JOB_ID" \
  "$(hostname)" "$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)" "$FIT_S" > "$RUN_DIR/fit_done.txt"
stamp done; cat "$RUN_DIR/fit_done.txt"; du -sh "$RUN_DIR"
