#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch,rtx-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-seed-years
#SBATCH -c 16
#SBATCH --mem=96G
#SBATCH -t 01:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Unseen years for the seed runs: each run's best checkpoint (from 14_seed_run.sbatch, no retraining) predicts every
# sea pixel of each year in YEARS_TO_DO, which is then scored on the 30 m cells as in 14 (scripts 08); then script 18
# summarizes each year over the runs. From the submit line: RUNS (space-separated run names, default the five base
# seeds) and YEARS_TO_DO (default "2025 2026"). Predictions go to each run's own output layer in predict_<year>.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
RUNS=${RUNS:-"ts_base_0 ts_base_1 ts_base_2 ts_base_3 ts_base_4"}
YEARS_TO_DO=${YEARS_TO_DO:-"2025 2026"}
print_env
echo "runs: $RUNS | years: $YEARS_TO_DO"
for R in $RUNS; do  # everything is checked before anything runs
  [ -f "$PROJ/configs/$R.yaml" ] && [ -f "$MANAGEMENT_DIR/$PROJECT_NAME/$R/best.ckpt" ] || { echo "$R: no config or best.ckpt"; exit 1; }
  for Y in $YEARS_TO_DO; do
    [ -d "$DATASET/windows/predict_$Y" ] || { echo "no predict_$Y windows"; exit 1; }
    [ ! -e "$PROJ/maps/${R}_${Y}Q2" ] || { echo "$PROJ/maps/${R}_${Y}Q2 exists; stopping"; exit 1; }
  done
done
ulimit -n "$(ulimit -Hn)" 2>/dev/null || true; echo "open files limit $(ulimit -n)"  # see 14_seed_run.sbatch
export HF_HUB_OFFLINE=1
AOI=$CODE/studio_upload/prediction_area_water.geojson
cd "$CODE"
for R in $RUNS; do
  for Y in $YEARS_TO_DO; do
    echo "== $(date -Is) $R $Y"
    OUTPUT_LAYER=out_$R PREDICT_GROUP=predict_$Y RUN_NAME=$R "$VENV/bin/rslearn" model predict \
      --config "$PROJ/configs/$R.yaml" --data.init_args.batch_size 1 --data.init_args.num_workers "$SLURM_CPUS_PER_TASK"
    IX=$PROJ/ix/$R/predict_$Y MAPS=$PROJ/maps/${R}_${Y}Q2
    "$THESIS_VENV/bin/oe-inferencex" from-olmoearth "$DATASET" --out "$IX" --group predict_$Y \
      --layer "out_$R" --conditions --inputs sentinel2_l2a
    "$VENV/bin/python" cluster/export_maps.py --ix "$IX" --aoi "$AOI" --out "$MAPS" --dataset "$DATASET" --group predict_$Y
    "$THESIS_VENV/bin/python" scripts/08_score_predictions.py score "$MAPS/studio_style" --year "$Y" \
      --name "$R" --prob confidence --prob-scale 1 --prob-offset 0
    rsync -a "$CODE"/outputs/*"${R}_${Y}"* "$CODE"/outputs/figures/*"${R}_${Y}"* "$PROJ/results/$R/outputs/" 2>/dev/null || true
    rsync -a "$CODE"/data/processed/predictions/"${R}_${Y}"* "$PROJ/results/$R/predictions/"
  done
done
for Y in $YEARS_TO_DO; do
  echo "######## 18 seed summary $Y"
  "$THESIS_VENV/bin/python" scripts/18_seed_summary.py --year "$Y" --arms base
done
mkdir -p "$PROJ/results/q2c" && cp outputs/seed_runs_ts_*.csv outputs/seed_arms_ts_*.csv "$PROJ/results/q2c/"
echo "== $(date -Is) done"; du -sh "$PROJ/maps" "$PROJ/ix"
