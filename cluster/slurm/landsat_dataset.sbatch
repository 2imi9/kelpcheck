#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-dataset
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# The Landsat dataset (protocols/landsat/prereg_landsat.md): a copy of rsl_dataset (every window, label, Sentinel-2 period and output
# layer), with the landsat layer (cluster/landsat_layer.json) added to its config and prediction windows for 2013 to
# 2015. No network; rsl_dataset is not changed. cp without -p gives the copies new dates, so the scratch purge (files
# over 30 days old) does not reach them for a month.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
source "$VENV/bin/activate"
SRC=$PROJ/rsl_dataset DST=$PROJ/rsl_landsat
test ! -e "$DST" && test ! -e "$DST.tmp" || { echo "$DST or $DST.tmp exists"; exit 1; }
count() { find "$1" -type f -printf '%s\n' | awk '{n++; s+=$1} END {print n, s}'; }
before=$(count "$SRC")
cp -r "$SRC" "$DST.tmp"
after=$(count "$DST.tmp")
echo "files and bytes: rsl_dataset $before, copy $after"
[ "$before" = "$after" ] || { echo "the copy differs from rsl_dataset"; exit 1; }
mv "$DST.tmp" "$DST"

python - "$DST/config.json" "$CODE/cluster/landsat_layer.json" "$SLURM_JOB_ID" <<'PY'
import json, os, shutil, sys
path, layer_file, job = sys.argv[1:]
cfg = json.load(open(path))
assert "landsat" not in cfg["layers"], "landsat is already in the config"
shutil.copy2(path, f"{path}.pre-{job}")
cfg["layers"]["landsat"] = json.load(open(layer_file))
with open(path + ".tmp", "w") as f:
    json.dump(cfg, f, indent=2)
os.replace(path + ".tmp", path)
print("layers:", ", ".join(cfg["layers"]))
PY

python "$CODE/cluster/make_windows.py" --root "$DST" --no-train \
  --aoi "$CODE/studio_upload/prediction_area_water.geojson" --years 2013 2014 2015
for g in label_q2 predict_2013 predict_2014 predict_2015 predict_2016 predict_2024 predict_2026; do
  echo "$g: $(ls "$DST/windows/$g" | wc -l) windows"
done
du -sh "$DST"
