#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch,rtx-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-bench-harness
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 3:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# A check, not a new result: the scoring tool's own command (geo-eval-harness run) on the three kelp datasets, with the
# settings of protocols/hand_labels/plan_random_test_sample_models.md. The command cannot try several learning rates
# with this head, so each seed gets the rate our run kept for it. Its scores are compared with ours from
# cluster/benchmark_models.py. TerraFM at 40 m is left out: the command cannot enlarge its input after loading.
# DRY=1 only checks the settings of every run and trains nothing.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
H=$PROJ/harness/geo-eval-harness OUT=$HOME/kelp_benchmark_harness_check
export TORCH_HOME=$PROJ/torch HF_HUB_OFFLINE=1
unset PYTHONPATH
echo "== $(date -Is) job ${SLURM_JOB_ID:-none} on $(hostname)"
cd "$H"
test -e data/kelp/windows.csv
mkdir -p "$OUT/configs"
TERRAFM=$(.venv/bin/python -c "from huggingface_hub import hf_hub_download as d; print(d('MBZUAI/TerraFM', 'TerraFM-B.pth', revision='86f62795ff0e8dfae729e170e0ed82fb3e07ec9e'))")
config() {  # run name, preset, model settings as YAML flow; one file per seed, with the rate our run kept for it
  for seed in 0 1 2; do
  rate=$(.venv/bin/python -c "import json, sys; print(json.load(open(sys.argv[1]))['kept']['learning_rate'])" "$HOME/kelp_benchmark_predictions/$1/seed$seed.json")
  cat > "$OUT/configs/$1_seed$seed.yaml" <<Y
model:
  name: $2
  kwargs: $3
datasets: [kelp-same-coast, kelp-new-coasts, kelp-new-coasts-naip]
input:
  bands: all
  time_steps: 3
  normalization: dataset
  image_size: null
runtime:
  device: cuda
  batch_size: 16
  workers: 0
segmentation:
  head: linear
  epochs: 50
  batch_size: 16
  ignore_index: 255
  cache_features: true
  cache_dtype: float16
  learning_rate: $rate
Y
  done
}
config oe_tiny_40m olmoearth_v1_2_tiny "{patch_size: 4}"
config oe_base_40m olmoearth_v1_2_base "{patch_size: 4}"
config dofa_base_40m torchgeo/dofa_base "{img_size: 512, target_size: 512}"
config resnet50_40m timm/resnet50 "{}"
config oe_tiny_preset olmoearth_v1_2_tiny "{}"
config oe_base_preset olmoearth_v1_2_base "{}"
config dofa_base_preset torchgeo/dofa_base "{}"
config terrafm_base_preset terrafm/base_s2 "{checkpoint_path: $TERRAFM}"
for run in oe_tiny_40m oe_base_40m dofa_base_40m resnet50_40m oe_tiny_preset oe_base_preset dofa_base_preset terrafm_base_preset; do
  for seed in 0 1 2; do
    if [ -n "${DRY:-}" ]; then
      .venv/bin/geo-eval-harness run --config "$OUT/configs/${run}_seed$seed.yaml" --seed "$seed" --dry-run --device cpu >/dev/null; echo "$run seed $seed: settings accepted, rate $(grep learning_rate "$OUT/configs/${run}_seed$seed.yaml")"
      continue
    fi
    echo "== $(date -Is) $run seed $seed"
    .venv/bin/geo-eval-harness run --config "$OUT/configs/${run}_seed$seed.yaml" --seed "$seed" --output-dir "$OUT/$run/seed$seed"
  done
done
echo "== $(date -Is) done"; find "$OUT" -type f | grep -v configs | head -80
