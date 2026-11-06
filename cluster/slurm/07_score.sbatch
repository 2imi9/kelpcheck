#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-score
#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 02:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Per year: rslearn output -> olmoearth-inferencex scores (with the condition layer) -> P(kelp) maps per UTM zone,
# gated so the job fails if any sea-polygon pixel has no value. Then the thesis scorers (scripts 08, 10, 11) on the
# 30 m Kelpwatch cells, and, for the years Studio predicted, the pixel-by-pixel comparison with Studio's nodata.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
AOI=$CODE/studio_upload/prediction_area_water.geojson
declare -A STUDIO=(
  [2024]="$INPUTS/Santa_Barbara_Kelp_Q2_Tiny_1280m_p4--04-01-2024--06-30-2024.zip"
  [2026]="$INPUTS/Santa_Barbara_Kelp_Q2_Tiny_1280m_p4--04-01-2026--06-30-2026--SBC_Kelp_Coast_(Conception_to_Ventura).zip"
)
for Y in $YEARS; do  # a missing Studio download stops the job before any scoring, never a silent skip
  [ -z "${STUDIO[$Y]:-}" ] || [ -f "${STUDIO[$Y]}" ] || { echo "missing Studio download for $Y: ${STUDIO[$Y]}"; exit 1; }
done
cd "$CODE"
for Y in $YEARS; do
  echo "== $Y"
  IX=$PROJ/ix/$RUN_NAME/predict_$Y MAPS=$PROJ/maps/${RUN_NAME}_${Y}Q2
  "$THESIS_VENV/bin/oe-inferencex" from-olmoearth "$DATASET" --out "$IX" --group predict_$Y \
    --layer "$OUTPUT_LAYER" --conditions --inputs sentinel2_l2a
  "$VENV/bin/python" cluster/export_maps.py --ix "$IX" --aoi "$AOI" --out "$MAPS" --dataset "$DATASET" \
    --group predict_$Y
  "$THESIS_VENV/bin/python" scripts/08_score_predictions.py score "$MAPS/studio_style" --year "$Y" \
    --name "$RUN_NAME" --prob confidence --prob-scale 1 --prob-offset 0
  "$THESIS_VENV/bin/python" scripts/10_studio_to_prob.py "$MAPS/studio_style" --year "$Y" --name "$RUN_NAME" \
    --prob-scale 1 --prob-offset 0
  "$THESIS_VENV/bin/python" scripts/11_inferencex.py "${RUN_NAME}_${Y}Q2"
  if [ -n "${STUDIO[$Y]:-}" ]; then
    "$VENV/bin/python" cluster/compare_studio.py --studio-zip "${STUDIO[$Y]}" --maps "$MAPS" --dataset "$DATASET" \
      --group predict_$Y --aoi "$AOI" --out "$CODE/outputs/studio_gap_${RUN_NAME}_${Y}Q2.json"
  fi
done
# Everything worth keeping, in one folder, so one rsync (one Duo push) brings it back before the scratch purge.
R=$PROJ/results/$RUN_NAME; mkdir -p "$R"/{outputs,predictions,maps,logs}
rsync -a "$CODE"/outputs/*"$RUN_NAME"* "$CODE"/outputs/figures/*"$RUN_NAME"* "$R/outputs/" 2>/dev/null || true
rsync -a "$CODE"/data/processed/predictions/"$RUN_NAME"_* "$R/predictions/"
rsync -a "$PROJ"/maps/"$RUN_NAME"_* "$R/maps/"
rsync -a "$CODE"/slurm/test-"$RUN_NAME"-* "$R/logs/" 2>/dev/null || true
du -sh "$PROJ/ix/$RUN_NAME" "$R"
