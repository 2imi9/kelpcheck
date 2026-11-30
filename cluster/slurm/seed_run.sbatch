#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch,rtx-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-seed
#SBATCH -c 16
#SBATCH --mem=96G
#SBATCH -t 04:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# One training run of OlmoEarth v1.2 Tiny (model_tiny.yaml, Studio's recipe) for the run-to-run noise and Q2c
# tests, then Studio's test split, a 2024 Q2 prediction of every sea pixel and the 2024 score on the 30 m cells.
# From the submit line: RUN_NAME (new; also names the output layer out_<RUN_NAME>), SEED, and TRAIN_GROUPS
# (comma-separated window groups trained on with split=train; default label_q2, the base labels). Only the seed and
# the training groups differ from the base config, BASE_YAML (default model_tiny.yaml; model_tiny_kelpf1.yaml picks
# the checkpoint by val kelp F1). Runs are meant to go one after another: each adds its output
# layer to the dataset config (a backup of the config is kept first) and writes predictions into predict_2024.
# COVER_LAYER (default sentinel2_l2a) is the imagery layer whose periods the map gate counts and oe-inferencex reads as
# conditions; the Landsat-only arm of protocols/landsat/prereg_landsat.md sets it to landsat (and DATASET to the Landsat dataset).
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
: "${RUN_NAME:?set RUN_NAME}" "${SEED:?set SEED}"
export TRAIN_GROUPS=${TRAIN_GROUPS:-label_q2}
export COVER_LAYER=${COVER_LAYER:-sentinel2_l2a}
BASE_YAML=${BASE_YAML:-$CODE/cluster/model_tiny.yaml}; [ -f "$BASE_YAML" ] || { echo "missing $BASE_YAML"; exit 1; }
grep -q "layers: \\[$COVER_LAYER\\]" "$BASE_YAML" || { echo "$BASE_YAML has no $COVER_LAYER input; set COVER_LAYER"; exit 1; }
export OUTPUT_LAYER=out_$RUN_NAME PREDICT_GROUP=predict_2024 YEARS=2024
print_env
echo "seed $SEED, train groups $TRAIN_GROUPS, output layer $OUTPUT_LAYER, base config $BASE_YAML, dataset $DATASET, gate layer $COVER_LAYER"
RUN_DIR=$MANAGEMENT_DIR/$PROJECT_NAME/$RUN_NAME
[ ! -e "$RUN_DIR" ] || { echo "$RUN_DIR exists; use a new RUN_NAME"; exit 1; }
source "$VENV/bin/activate"; export HF_HUB_OFFLINE=1
# DataLoader workers pass each tensor through a file descriptor; the first try (job 1604287) died with "Too many
# open files" at epoch 5 under the default soft limit. Raise it to the hard limit (131072 on the GPU nodes). Sharing
# tensors through the file system instead avoided the error, but that run (job 1604502) trained normally to epoch 75
# and then hung until its time limit, so it is not used.
ulimit -n "$(ulimit -Hn)" 2>/dev/null || true; echo "open files limit $(ulimit -n)"
python -c "import torch, torch.multiprocessing as m; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0), '| sharing', m.get_sharing_strategy())"
stamp() { echo "== $(date -Is) $*"; }

# This run's config: BASE_YAML with its seed and training groups; each substitution must hit exactly once.
CFG=$PROJ/configs/$RUN_NAME.yaml; mkdir -p "$PROJ/configs"
G="[${TRAIN_GROUPS//,/, }]"
sed -e "s/^seed_everything: 0$/seed_everything: $SEED/" \
    -e "s/train_config: {groups: \[label_q2\], tags: {split: train}}/train_config: {groups: $G, tags: {split: train}}/" \
    "$BASE_YAML" > "$CFG"
[ "$(grep -c "^seed_everything: $SEED$" "$CFG")" = 1 ] || { echo "seed not set in $CFG"; exit 1; }
[ "$(grep -cF "train_config: {groups: $G, tags: {split: train}}" "$CFG")" = 1 ] || { echo "groups not set in $CFG"; exit 1; }
diff "$BASE_YAML" "$CFG" || true

# Output layer in the dataset config (added once, written atomically; the previous config is kept).
python - "$DATASET/config.json" "$OUTPUT_LAYER" "$SLURM_JOB_ID" <<'EOF'
import json, os, shutil, sys
path, layer, job = sys.argv[1:]
cfg = json.load(open(path))
for g in os.environ["TRAIN_GROUPS"].split(","):
    assert os.path.isdir(os.path.join(os.environ["DATASET"], "windows", g)), f"no window group {g}"
if layer in cfg["layers"]:
    print(f"layer {layer} already in the dataset config")
else:
    shutil.copy2(path, f"{path}.pre-{job}")
    cfg["layers"][layer] = {"type": "raster", "band_sets": [{"bands": ["absent", "present"], "dtype": "float32"}]}
    with open(path + ".tmp", "w") as f:
        json.dump(cfg, f, indent=2)
    os.replace(path + ".tmp", path)
    print(f"added layer {layer}; previous config kept as config.json.pre-{job}")
EOF

nvidia-smi --query-gpu=timestamp,memory.used,memory.total,utilization.gpu --format=csv -l 60 \
  > "$CODE/slurm/gpu-${SLURM_JOB_ID}.csv" &
NV=$!; trap 'kill $NV 2>/dev/null || true' EXIT
W="--data.init_args.num_workers $SLURM_CPUS_PER_TASK"
stamp fit; rslearn model fit --config "$CFG"
ls -la "$RUN_DIR"; test -f "$RUN_DIR/best.ckpt" || { echo "no best.ckpt"; exit 1; }
tail -3 "$RUN_DIR"/lightning_logs/*/metrics.csv 2>/dev/null || find "$RUN_DIR" -name metrics.csv -exec tail -3 {} \;
stamp test; rslearn model test --config "$CFG" $W 2>&1 | tee "$CODE/slurm/test-${RUN_NAME}-${SLURM_JOB_ID}.txt"
stamp predict; rslearn model predict --config "$CFG" --data.init_args.batch_size 1 $W
deactivate

stamp score; cd "$CODE"
AOI=$CODE/studio_upload/prediction_area_water.geojson
IX=$PROJ/ix/$RUN_NAME/predict_2024 MAPS=$PROJ/maps/${RUN_NAME}_2024Q2
"$THESIS_VENV/bin/oe-inferencex" from-olmoearth "$DATASET" --out "$IX" --group predict_2024 \
  --layer "$OUTPUT_LAYER" --conditions --inputs "$COVER_LAYER"
"$VENV/bin/python" cluster/export_maps.py --ix "$IX" --aoi "$AOI" --out "$MAPS" --dataset "$DATASET" --group predict_2024 \
  --layer "$COVER_LAYER"
"$THESIS_VENV/bin/python" -m kelp score "$MAPS/studio_style" --year 2024 \
  --name "$RUN_NAME" --prob confidence --prob-scale 1 --prob-offset 0

R=$PROJ/results/$RUN_NAME; mkdir -p "$R"/{outputs,predictions,logs}
rsync -a "$CODE"/outputs/*"$RUN_NAME"* "$CODE"/outputs/figures/*"$RUN_NAME"* "$R/outputs/" 2>/dev/null || true
rsync -a "$CODE"/data/processed/predictions/"$RUN_NAME"_* "$R/predictions/"
cp "$CODE/slurm/test-${RUN_NAME}-${SLURM_JOB_ID}.txt" "$CFG" "$R/logs/"
stamp done; du -sh "$RUN_DIR" "$IX" "$MAPS" "$R"
