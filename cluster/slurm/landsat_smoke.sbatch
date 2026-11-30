#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-smoke
#SBATCH -c 8
#SBATCH --mem=16G
#SBATCH -t 02:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Before the full Landsat download (protocols/landsat/prereg_landsat.md, amendment 1): the USGS M2M login works, the dataset's landsat
# layer is cluster/landsat_layer.json (swapped in here if not, the old config kept as config.json.pre-<job>), and the
# layer prepares, downloads (ingest) and materializes for six windows (training windows in 2016, 2020 and 2024;
# prediction windows in 2013, 2015 and 2024). Prints each step's time, the bytes this node received while downloading
# (USGS is free), the scenes per period and each band's share of 0. Needs ~/.usgs_m2m (mode 600), which sets
# M2M_USERNAME and M2M_TOKEN.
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

python - <<'PY'
from datetime import UTC, datetime
from rslearn.utils.m2m_api import M2MAPIClient
r = M2MAPIClient().scene_search("landsat_ot_c2_l1", bbox=(-120.0, 34.3, -119.9, 34.4),
                                acquisition_time_range=(datetime(2024, 4, 1, tzinfo=UTC), datetime(2024, 5, 1, tzinfo=UTC)))
print("USGS M2M login works;", len(r), "scenes over a test box in April 2024:", [s.get("displayId") for s in r][:4])
PY

python - "$DATASET/config.json" "$CODE/cluster/landsat_layer.json" "$SLURM_JOB_ID" <<'PY'
import json, os, shutil, sys
path, layer_file, job = sys.argv[1:]
cfg = json.load(open(path))
want = json.load(open(layer_file))
assert "landsat" in cfg["layers"], "no landsat layer in the config"
if cfg["layers"]["landsat"] == want:
    print("landsat layer: already cluster/landsat_layer.json")
else:
    shutil.copy2(path, f"{path}.pre-{job}")
    old = cfg["layers"]["landsat"]["data_source"]["class_path"]
    cfg["layers"]["landsat"] = want
    with open(path + ".tmp", "w") as f:
        json.dump(cfg, f, indent=2)
    os.replace(path + ".tmp", path)
    print(f"landsat layer: {old} replaced by {want['data_source']['class_path']}; old config kept as config.json.pre-{job}")
PY

rx() { for i in /sys/class/net/*; do [ "${i##*/}" = lo ] || cat "$i/statistics/rx_bytes"; done | awk '{s+=$1} END {print s}'; }
# The first window name in a group matching a pattern (sed reads all input, so no broken pipe under pipefail).
pick() { ls "$DATASET/windows/$1" | { grep -- "$2" || true; } | sed -n 1p; }
SPECS=()
for y in 2016 2020 2024; do SPECS+=("label_q2/$(pick label_q2 "_${y}Q2$")"); done
for y in 2013 2015 2024; do SPECS+=("predict_$y/$(pick predict_$y z11_)"); done
for s in "${SPECS[@]}"; do [ -n "${s#*/}" ] || { echo "no window found for $s"; exit 1; }; done
echo "windows: ${SPECS[*]}"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
step() {  # step <prepare|ingest|materialize>: run it on the six windows
  for s in "${SPECS[@]}"; do
    rslearn dataset "$1" --root "$DATASET" --group "${s%%/*}" --window "${s#*/}" --enabled-layers landsat --workers 1 \
      $R --no-ignore-errors
  done
}
t0=$(date +%s); step prepare
t1=$(date +%s); r0=$(rx); step ingest; r1=$(rx)
t2=$(date +%s); step materialize
t3=$(date +%s)
echo "== 6 windows: prepare $((t1 - t0)) s; download $((t2 - t1)) s, $(( (r1 - r0) / 1000000 )) MB received by this node; materialize $((t3 - t2)) s"
python "$CODE/cluster/landsat_smoke.py" "$DATASET" "${SPECS[@]}"
echo "scenes in the tile store: $(ls "$DATASET/tiles/landsat" 2>/dev/null | wc -l)"
du -sh "$DATASET/tiles/landsat" 2>/dev/null || true
