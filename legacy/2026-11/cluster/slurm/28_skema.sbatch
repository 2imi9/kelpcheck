#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-skema
#SBATCH -c 16
#SBATCH --mem=32G
#SBATCH -t 04:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# README "Still to do" item 5 (exploratory_skema_2024.md): SKeMa v0.4.0 (Sentinel-2-only model, as released, on CPU) on
# the scenes each predict_2024 window read, scored against Kelpwatch beside the base local runs. With network: PyPI
# (skema-kelp and its dependencies), Hugging Face (the weights, once) and the Planetary Computer (Sentinel-2 L2A).
# `CHECK_ONLY=1 bash cluster/slurm/28_skema.sbatch` runs the checks alone (shell only), before sbatch.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
cd "$CODE"
OUT=$PROJ/results/skema_2024
KEEP=$HOME/kelp_inputs_2024                 # job 1734047's copy of the small 2024 inputs, with its SHA256SUMS
KEY=$HOME/hand_labels_2024_key/key.csv
PRED=data/processed/predictions
L=hand_labels/labels_830c1342a72bfe59.csv
AOI=studio_upload/prediction_area_water.geojson
SKENV=$PROJ/venv_skema
W=$PROJ/weights/skema
REV=0fad01a1cf9a0db152ac6c0e8e43d03a8a7e3123
WSHA=cc1fba3bbc7dbc97aade8872e06677d2907b3b92f1cb66d79b18fafb3ec78529
TAGS="skema_s2only skema_s2only_clear"
# scripts/08_score_predictions.py is pinned to AICR's own copy (27 October), the one that scored the base runs. The
# Mac's copy (899da8a8...) differs from it only in one docstring and one printed message.
sha256sum --strict -c - <<EOF
ab53e3ddf99ba5c415002b6aabaed8160d09ece12c36c652a472d920e9e30496  exploratory_skema_2024.md
452e6b8517f9dad4548e3447c9e87accd6fcdf3cb0d2db75c937ebed8156ea18  cluster/skema_inputs.py
42b385bc2f7768326c390138290d19696797e5376b88c9b9df8a7257fa7cbe13  cluster/skema_predict.py
c8cb79ad6aef8ecc4ed365e2a4fadd50bf74efb5f4b9c4fa8ead6b660d04f3b2  scripts/26_skema_compare.py
b81e4b620445acec46e5dc4e3855fe45319e8d259bac849871b5c9690709f5dc  cluster/coverage.py
9cbb6bc6b06aa5855f64ef2c3ab7c4e565ca772c54e09a614cc213ee2550aeb9  scripts/08_score_predictions.py
5c0bca7c5623f436b0c076c71312d3a6e15b9285d1c3e5488b74c17a15b7de98  scripts/20_index_baseline.py
8c28cf662e86de6cbff57d8d5bd16975420b0112b72d30852376e150a2a231a7  scripts/24_hand_label_estimate.py
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  kelp/__init__.py
19c2c87e402e583d7c2ef7c25d532dc641b0b09738f540cbb622e884e63480b9  kelp/config.py
325190d127a2d6cb4296a3433b96a77726fb99540aa47ff6ce04eb7fb1bf6528  kelp/metrics.py
49bdb8e6abbdbcf4ed2397f1ef7d25286c9fd28078722c86352e9645bb710257  kelp/rasters.py
b02811706e26981aef67696eee4adaa104c689b0fa760a5c7d3568a5206f3d8f  $L
b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94  $KEY
6eba7861029f1487d4b0607e8e0144560b2dffd2141a74aac95b764d9dfead9e  $AOI
467b788294fa0bbdfe3ba7cda8ead6b1a2685fd237b65d81c822703b204ea048  $KEEP/SHA256SUMS
49cbd3c8c3afd48caa46dd895ed1d81a2bdca536337fe76915498a5c39acc420  data/processed/labels_cells.nc
df0622a7f6d625ed11a07edba03c00bc92ad7865fa3a93fca7ba85e0dafec1bd  $PRED/ts_base_0_2024Q2_cells.csv
5f4be3f5358f706c9fa157811da6ca0b136bc122698faba311c2535d46f70d25  $PRED/ts_base_1_2024Q2_cells.csv
dedfe0ed395f981380359a7178dcfd0ce4505c28e8959cde55f52eaddaa84433  $PRED/ts_base_2_2024Q2_cells.csv
e764f101497daf5e640feaa2e093176746d7034784c50f5119f375c94bfbc927  $PRED/ts_base_3_2024Q2_cells.csv
bb71d817bbb96681e0add98e5f5a20beaa0f36d93618320c3066d5a37880ade4  $PRED/ts_base_4_2024Q2_cells.csv
ae422702bf2f91204d78a48aa859898eca387669e118ee68ee543ae8e906d180  $PRED/tiny_q2_p4_fix_2024Q2_cells.csv
3b029e41533b00d6573389bce5546c91e52852ca79bdf3239f375a6b1d9f57dd  $PRED/index_kd_2024Q2_cells.csv
726c38e7f3d7951d1e26f1af7b05699d38f0b24ed6999b07ae7e249c58cfa321  $PRED/index_ndvi_2024Q2_cells.csv
EOF
# The copy in $KEEP (its list has the base runs' P(kelp) grids and each window's metadata.json and items.json), and
# the dataset's own window files against the same list.
( cd "$KEEP" && sha256sum --strict --quiet -c SHA256SUMS )
[ "$(grep -c ' ./windows/predict_2024/' "$KEEP/SHA256SUMS")" = 306 ] || { echo "not 306 window files in the list"; exit 1; }
( cd "$DATASET" && grep ' ./windows/predict_2024/' "$KEEP/SHA256SUMS" | sha256sum --strict --quiet -c - )
# The stored bands the reader check compares with: one file per window and period.
for G in sentinel2_l2a sentinel2_l2a.1 sentinel2_l2a.2; do
  n=$(ls "$DATASET"/windows/predict_2024/*/layers/$G/*/geotiff.tif | wc -l)
  [ "$n" = 153 ] || { echo "$n stored files for $G, not 153; stopping"; exit 1; }
done
[ ! -e "$OUT" ] || { echo "$OUT exists; stopping"; exit 1; }
for T in $TAGS; do
  for f in "$PRED/${T}_2024Q2_cells.csv" "outputs/scores_${T}_2024Q2.csv" "outputs/figures/pred_${T}_2024Q2.png" \
           "outputs/figures/reliability_${T}_2024Q2.png"; do
    [ ! -e "$f" ] || { echo "$f exists; stopping"; exit 1; }
  done
done
[ -x "$VENV/bin/python" ] && [ -x "$THESIS_VENV/bin/python" ] || { echo "a venv is missing; stopping"; exit 1; }
command -v uv >/dev/null || { echo "no uv; stopping"; exit 1; }
if [ "${CHECK_ONLY:-0}" = 1 ]; then echo "checks passed"; exit 0; fi
print_env
export NO_ALBUMENTATIONS_UPDATE=1 MPLBACKEND=Agg
mkdir -p "$OUT" "$W"

echo "######## $(date -Is) step 2: venv_skema, the weights, one timed batch"
# What step 3 imports, checked now so a missing package stops the job before anything is downloaded.
"$VENV/bin/python" -c "import planetary_computer, rasterio, requests; print('rasterio', rasterio.__version__, '| planetary_computer', planetary_computer.__version__)"
"$THESIS_VENV/bin/python" -c "import sklearn, oe_inferencex; print('scikit-learn', sklearn.__version__)"
uv venv --python 3.12 --allow-existing "$SKENV"
# skema-kelp needs numpy below 2, so it gets its own venv. timm, numpy and rasterio as in SKeMa's poetry.lock; torch as $VENV.
uv pip install --python "$SKENV/bin/python" "skema-kelp==0.4.0" "torch==2.8.0" "torchvision==0.23.0" \
  "segmentation-models-pytorch==0.5.0" "timm==1.0.27" "numpy==1.26.4" "rasterio==1.4.4"
uv pip freeze --python "$SKENV/bin/python" > "$OUT/venv_skema_freeze.txt"
F=$W/modelS2Only_v0.4.0.pth   # the name SKeMa 0.4.0's loader looks for in its cache folder
if [ ! -f "$F" ]; then
  REV=$REV W=$W "$VENV/bin/python" - <<'EOF'
import os
from huggingface_hub import hf_hub_download
print(hf_hub_download("m5ghanba/SKeMa", "modelS2Only.pth", revision=os.environ["REV"], local_dir=os.environ["W"] + "/hf"))
EOF
  cp "$W/hf/modelS2Only.pth" "$F"
fi
echo "$WSHA  $F" | sha256sum --strict -c -
HF_HUB_OFFLINE=1 "$SKENV/bin/python" cluster/skema_predict.py time --weights "$W" --tiles 1324

echo "######## $(date -Is) step 3: the ten scenes, and the reader check"
"$VENV/bin/python" cluster/skema_inputs.py --dataset "$DATASET" --group predict_2024 --out "$OUT"

echo "######## $(date -Is) step 4: SKeMa on each scene"
HF_HUB_OFFLINE=1 "$SKENV/bin/python" cluster/skema_predict.py run --weights "$W" --out "$OUT"

echo "######## $(date -Is) step 5: the maps"
"$SKENV/bin/python" cluster/skema_predict.py maps --out "$OUT" --templates "$KEEP/maps/ts_base_0_2024Q2/p_kelp" --aoi "$AOI"

echo "######## $(date -Is) step 6: cells (script 08, unchanged) and the comparison"
for T in $TAGS; do
  "$THESIS_VENV/bin/python" scripts/08_score_predictions.py score "$OUT/maps/$T" --year 2024 --name "$T" \
    --prob kelp --prob-band 2 --prob-scale 1 --prob-offset 0
done
"$THESIS_VENV/bin/python" scripts/26_skema_compare.py --key "$KEY" --labels "$L" --out "$OUT/compare"

# Everything worth keeping in one folder; the band files (inputs/) stay on scratch, with their hashes listed.
mkdir "$OUT/cells" "$OUT/outputs"
for T in $TAGS; do
  cp -p "$PRED/${T}_2024Q2_cells.csv" "$OUT/cells/"
  cp -p "outputs/scores_${T}_2024Q2.csv" "outputs/figures/pred_${T}_2024Q2.png" \
    "outputs/figures/reliability_${T}_2024Q2.png" "$OUT/outputs/"
done
cp -p exploratory_skema_2024.md "$OUT/"
( cd "$OUT" && find inputs -type f -print0 | sort -z | xargs -0 sha256sum > inputs_SHA256SUMS \
  && find . -type f ! -path './inputs/*' ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS )
echo "== $(date -Is) done"
du -sh "$OUT" "$OUT/inputs" "$SKENV" "$W"
ls -la "$OUT" "$OUT/compare"
