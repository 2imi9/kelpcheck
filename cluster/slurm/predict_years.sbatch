#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p b200-batch,rtx-batch
#SBATCH -q normal
#SBATCH --gpus=1
#SBATCH -J kt-predict-years
#SBATCH -c 8
#SBATCH --mem=48G
#SBATCH -t 10:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Trained runs on more years: for each run in RUNS (already trained, with its config in $PROJ/configs), predict every
# sea pixel of Q2 in each year of YEARS, make the maps with the gate on COVER_LAYER's periods, and score them on the
# 30 m cells. All three must be set on the submit line; the dataset is the Landsat dataset (rsl_landsat). Used by
# protocols/landsat/prereg_landsat.md (the Landsat-only runs, COVER_LAYER=landsat) and protocols/independent_refs/prereg_independent_refs.md (the base runs,
# COVER_LAYER=sentinel2_l2a). Batch 1 at prediction, as in 06_eval. A year whose map fails the gate (a sea pixel no
# period saw) is logged and skipped, and the job goes on; it exits 1 at the end if any year failed.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
: "${RUNS:?set RUNS}" "${YEARS:?set YEARS}" "${COVER_LAYER:?set COVER_LAYER}"
export DATASET=$PROJ/rsl_landsat
print_env
echo "runs: $RUNS; years: $YEARS; gate layer: $COVER_LAYER; dataset: $DATASET"
for RUN in $RUNS; do
  test -f "$PROJ/configs/$RUN.yaml" && test -f "$MANAGEMENT_DIR/$PROJECT_NAME/$RUN/best.ckpt" \
    || { echo "$RUN: no config or best.ckpt"; exit 1; }
  grep -q "\"out_$RUN\"" "$DATASET/config.json" || { echo "$RUN: no output layer in the dataset config"; exit 1; }
done
ulimit -n "$(ulimit -Hn)" 2>/dev/null || true
W="--data.init_args.num_workers $SLURM_CPUS_PER_TASK"
AOI=$CODE/studio_upload/prediction_area_water.geojson
stamp() { echo "== $(date -Is) $*"; }
cd "$CODE"
one_year() {  # $1 run, $2 year
  local RUN=$1 Y=$2 IX=$PROJ/ix/$1/predict_$2 MAPS=$PROJ/maps/$1_$2Q2
  (source "$VENV/bin/activate"; export HF_HUB_OFFLINE=1
   PREDICT_GROUP=predict_$Y rslearn model predict --config "$PROJ/configs/$RUN.yaml" --data.init_args.batch_size 1 $W) \
  && "$THESIS_VENV/bin/oe-inferencex" from-olmoearth "$DATASET" --out "$IX" --group "predict_$Y" \
       --layer "out_$RUN" --conditions --inputs "$COVER_LAYER" \
  && "$VENV/bin/python" cluster/export_maps.py --ix "$IX" --aoi "$AOI" --out "$MAPS" --dataset "$DATASET" \
       --group "predict_$Y" --layer "$COVER_LAYER" \
  && "$THESIS_VENV/bin/python" -m kelp score "$MAPS/studio_style" --year "$Y" \
       --name "$RUN" --prob confidence --prob-scale 1 --prob-offset 0
}
FAILED=()
for RUN in $RUNS; do
  export RUN_NAME=$RUN OUTPUT_LAYER=out_$RUN
  for Y in $YEARS; do
    stamp "$RUN $Y"
    one_year "$RUN" "$Y" || { echo "== $RUN $Y FAILED (see above; gate report in $PROJ/maps/${RUN}_${Y}Q2/gate.json)"; FAILED+=("$RUN:$Y"); }
  done
  R=$PROJ/results/$RUN; mkdir -p "$R/predictions"
  rsync -a "$CODE"/data/processed/predictions/"$RUN"_* "$R/predictions/"
done
stamp done
[ ${#FAILED[@]} -eq 0 ] || { echo "== failed run-years: ${FAILED[*]}"; exit 1; }
