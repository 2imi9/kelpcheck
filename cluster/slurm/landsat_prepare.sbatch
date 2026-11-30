#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-prepare
#SBATCH -c 8
#SBATCH --mem=16G
#SBATCH -t 02:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# While USGS download access is pending: landsat_materialize's prepare step alone (the USGS scene search, which works
# without download access) for its 15 window groups, then what prepare picked. No scene is downloaded and no pixel is
# read. Prepare writes each window's scene picks into the dataset (items.json); landsat_materialize reuses them, since
# rslearn skips windows already prepared. Prints per group the windows by number of Landsat periods prepared, the
# label_q2 windows by split with the share under 3 periods (protocols/landsat/prereg_landsat.md's 5% trigger; landsat_check counts it
# again on the finished periods), the windows with none, and the distinct scenes the download will fetch. Writes
# $PROJ/results/landsat_prepare/summary.json. Needs ~/.usgs_m2m (mode 600).
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
export DATASET=$PROJ/rsl_landsat
print_env
cd "$CODE" && "$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py
source "$VENV/bin/activate"
M=$HOME/.usgs_m2m
test -s "$M" || { echo "no ~/.usgs_m2m"; exit 1; }
[ "$(stat -c %a "$M")" = 600 ] || { echo "~/.usgs_m2m is not mode 600"; exit 1; }
# Two lines, M2M_USERNAME=<name> and M2M_TOKEN=<token>, read as text (never run as shell code, so never echoed).
M2M_USERNAME=$(sed -n "s/^M2M_USERNAME=//p" "$M" | sed -n 1p)
M2M_TOKEN=$(sed -n "s/^M2M_TOKEN=//p" "$M" | sed -n 1p)
[ -n "$M2M_USERNAME" ] && [ -n "$M2M_TOKEN" ] || { echo "~/.usgs_m2m lacks an M2M_USERNAME= or M2M_TOKEN= line"; exit 1; }
export M2M_USERNAME M2M_TOKEN
# Not beside a Landsat download or smoke job, which write the same windows.
others=$(squeue -h -u "$USER" -n kt-ls-imagery,kt-ls-smoke -o %F 2>/dev/null | sort -u)
[ -z "$others" ] || { echo "a Landsat download or smoke job is queued or running ($others); stopping"; exit 1; }
python - "$DATASET/config.json" "$CODE/cluster/landsat_layer.json" <<'PY'
import json, sys
cfg, want = (json.load(open(p)) for p in sys.argv[1:])
assert cfg["layers"].get("landsat") == want, "the dataset's landsat layer is not cluster/landsat_layer.json"
PY
GLIST=(label_q2 $(seq -f predict_%g 2013 2026))
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
for G in "${GLIST[@]}"; do
  echo "== $(date -Is) prepare $G"
  rslearn dataset prepare --root "$DATASET" --group "$G" --enabled-layers landsat --workers 8 --batch-size 20 $R \
    --no-ignore-errors
done

echo "== $(date -Is) what prepare picked"
OUT=$PROJ/results/landsat_prepare; mkdir -p "$OUT"
python - "$DATASET" "$OUT/summary.json" "${GLIST[@]}" <<'PY'
import json, sys
from collections import Counter, defaultdict

from rslearn.dataset import Dataset
from upath import UPath
from usgs_landsat_kelp import day_oli_tirs  # cluster/ is on PYTHONPATH (env.sh)

root, out, groups = sys.argv[1], sys.argv[2], sys.argv[3:]
windows = Dataset(UPath(root)).load_windows(groups=groups, workers=8)
by_group, by_split, none, scenes, wrong = defaultdict(Counter), defaultdict(Counter), [], set(), set()
for w in windows:
    ld = w.load_layer_datas().get("landsat")
    items = ld.serialized_item_groups if ld is not None else []
    k = str(len(items)) if ld is not None else "not prepared"
    by_group[w.group][k] += 1
    if w.group == "label_q2":
        by_split[w.options.get("split", "")][k] += 1
    if not items:
        none.append(f"{w.group}/{w.name}")
    for grp in items:
        for it in grp:
            scenes.add(it["name"])
            if not day_oli_tirs(it["name"]):
                wrong.add(it["name"])
tvt = [c for s, c in by_split.items() if s in ("train", "val", "test")]
n = sum(sum(c.values()) for c in tvt)
few = sum(v for c in tvt for k, v in c.items() if k != "3")
per_year = Counter(s.split("_")[3][:4] for s in scenes)
for g in groups:
    print(g, "windows by Landsat periods prepared:", dict(sorted(by_group[g].items())))
for s in sorted(by_split):
    print(f"label_q2 split {s or '(none)'}: windows by Landsat periods prepared:", dict(sorted(by_split[s].items())))
print(f"train, val and test windows with fewer than 3 periods prepared: {few} of {n} "
      f"({100 * few / max(n, 1):.1f}%; protocols/landsat/prereg_landsat.md: over 5% needs an amendment before training)")
print(f"windows with no Landsat period: {len(none)}", none[:20])
print(f"distinct scenes picked: {len(scenes)}; by acquisition year: {dict(sorted(per_year.items()))}")
print(f"picked scenes that are not daytime LC08/LC09: {sorted(wrong)}")
json.dump({"by_group": by_group, "label_q2_by_split": by_split, "train_val_test": n, "fewer_than_3": few,
           "no_period": none, "scenes": sorted(scenes), "not_daytime_lc": sorted(wrong)}, open(out, "w"), indent=1)
print("wrote", out)
PY
echo "== $(date -Is) done"
