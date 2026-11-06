#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-devel
#SBATCH -q interactive
#SBATCH --gpus=1
#SBATCH -J kt-smoke
#SBATCH -c 8
#SBATCH --mem=48G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Every stage on a throwaway dataset (2 tasks per split, 3 prediction windows, 2024), in checks/smoke/<jobid>.
# Fails on the first error, except the Studio-checkpoint probe at the end, which only reports.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
SMOKE=$PROJ/checks/smoke/$SLURM_JOB_ID
export DATASET=$SMOKE/ds MANAGEMENT_DIR=$SMOKE/runs PREDICT_GROUP=predict_2024
source "$VENV/bin/activate"
python -c "import torch; x=torch.randn(4096,4096,device='cuda',dtype=torch.bfloat16); print(torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0), (x@x).float().abs().mean().item())"

echo "== windows"
mkdir -p "$DATASET" && cp "$CODE/cluster/config.json" "$DATASET/config.json"
python "$CODE/cluster/make_windows.py" --root "$DATASET" --labels "$CODE/studio_upload/kelp_labels_Q2.csv" \
  --aoi "$CODE/studio_upload/prediction_area_water.geojson" --years 2024 --limit-train 2 --limit-predict 3
echo "== imagery"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"   # as in 03: one Planetary Computer timeout should not end the smoke
time rslearn dataset prepare --root "$DATASET" --workers 8 $R
time rslearn dataset materialize --root "$DATASET" --workers 8 $R
python "$CODE/cluster/check_dataset.py" --root "$DATASET" --zeros

check_out() {  # every prediction is float32, 2 bands, sums to 1, and no pixel is empty
  python - "$1" <<'EOF'
import glob, os, sys
import numpy as np, rasterio
fs = glob.glob(f"{os.environ['DATASET']}/windows/predict_2024/*/layers/{sys.argv[1]}/*/geotiff.tif")
assert fs, "no prediction rasters"
for f in fs:
    a = rasterio.open(f).read()
    assert a.dtype == np.float32 and a.shape[0] == 2, (f, a.dtype, a.shape)
    assert np.isfinite(a).all() and np.abs(a.sum(0) - 1).max() < 1e-3, f
print(len(fs), "prediction rasters ok:", sys.argv[1])
EOF
}

echo "== v1.3 Base: fit 1 batch, predict"
export RUN_NAME=smoke_v13 MODEL_YAML=$CODE/cluster/model_v13.yaml OUTPUT_LAYER=out_oe13_base
rslearn model fit --config "$MODEL_YAML" --trainer.max_epochs 1 --trainer.limit_train_batches 1 \
  --trainer.limit_val_batches 1 --data.init_args.batch_size 2 --data.init_args.num_workers 2
rslearn model predict --config "$MODEL_YAML" --data.init_args.batch_size 1 --data.init_args.num_workers 2
check_out out_oe13_base
nvidia-smi --query-gpu=memory.used,memory.total --format=csv

echo "== v1.2 Tiny: fit 1 batch, predict"
export RUN_NAME=smoke_tiny MODEL_YAML=$CODE/cluster/model_tiny.yaml OUTPUT_LAYER=out_oe12_tiny
rslearn model fit --config "$MODEL_YAML" --trainer.max_epochs 1 --trainer.limit_train_batches 1 \
  --trainer.limit_val_batches 1 --data.init_args.batch_size 2 --data.init_args.num_workers 2
rslearn model predict --config "$MODEL_YAML" --data.init_args.batch_size 1 --data.init_args.num_workers 2
check_out out_oe12_tiny

echo "== scoring handoff"
"$THESIS_VENV/bin/oe-inferencex" from-olmoearth "$DATASET" --out "$SMOKE/ix" --group predict_2024 \
  --layer out_oe13_base --conditions --inputs sentinel2_l2a
ls -la "$SMOKE/ix"
# --no-gate: 3 windows cover only a corner of the sea polygon, so the coverage gate would fail by design here
python "$CODE/cluster/export_maps.py" --ix "$SMOKE/ix" --aoi "$CODE/studio_upload/prediction_area_water.geojson" \
  --out "$SMOKE/maps" --dataset "$DATASET" --group predict_2024 --no-gate

echo "== Studio checkpoint probe (reports only)"
set +e
T=$(ls "$MANAGEMENT_DIR/$PROJECT_NAME/smoke_tiny/"*.ckpt | head -1)
python "$CODE/cluster/studio_ckpt.py" --template "$T" --studio "$INPUTS/studio_ckpt/checkpoint.ckpt" \
  --out "$SMOKE/studio_tiny_rslearn.ckpt"
if [ $? -eq 0 ]; then
  export RUN_NAME=smoke_studio OUTPUT_LAYER=out_studio_tiny MODEL_YAML=$CODE/cluster/model_studio.yaml
  mkdir -p "$MANAGEMENT_DIR/$PROJECT_NAME/smoke_studio"
  cp "$SMOKE/studio_tiny_rslearn.ckpt" "$MANAGEMENT_DIR/$PROJECT_NAME/smoke_studio/best.ckpt"
  rslearn model predict --config "$MODEL_YAML" --data.init_args.batch_size 1 --data.init_args.num_workers 2 \
    && check_out out_studio_tiny && echo "STUDIO WEIGHTS RUN IN OUR PIPELINE: yes" \
    && cp "$SMOKE/studio_tiny_rslearn.ckpt" "$PROJ/weights/studio_tiny_rslearn.ckpt"   # what 06_eval uses
fi
set -e
du -sh "$SMOKE"
echo "== smoke done"
