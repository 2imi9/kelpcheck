#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naipconf
#SBATCH -c 1
#SBATCH --mem=4G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# README "Still to do" item 7 (exploratory_naip_confidence_2024.md): each base local run's confidence on the 100
# labeled disagreements of the hand-label check. CPU only, no network. Then, outside item 7: copies the small 2024 inputs
# that live only on scratch to ~/kelp_inputs_2024/, and lists the Sentinel-2 scenes the predict_2024 windows used (for
# the SKeMa job). `CHECK_ONLY=1 bash cluster/slurm/27_naip_confidence.sbatch` runs the checks alone, before sbatch.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
cd "$CODE"
OUT=$PROJ/results/hand_labels_2024
KEEP=$HOME/kelp_inputs_2024
PRED=data/processed/predictions
L=hand_labels/labels_830c1342a72bfe59.csv
sha256sum --strict -c - <<EOF
05abb40338c23f17261b98b2ce8a40cfbf25bf922bed5dd5ccd7331eda245994  exploratory_naip_confidence_2024.md
95adf2bf69edb9e87755c50862563b3a1f8780df283c17345c77a48f5ef45415  scripts/25_naip_confidence.py
5c0bca7c5623f436b0c076c71312d3a6e15b9285d1c3e5488b74c17a15b7de98  scripts/20_index_baseline.py
7841c1008912d35919774631a07f796355bf6975c736a725feac14adea4384fe  scripts/21_index_confidence.py
8c28cf662e86de6cbff57d8d5bd16975420b0112b72d30852376e150a2a231a7  scripts/24_hand_label_estimate.py
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  kelp/__init__.py
19c2c87e402e583d7c2ef7c25d532dc641b0b09738f540cbb622e884e63480b9  kelp/config.py
325190d127a2d6cb4296a3433b96a77726fb99540aa47ff6ce04eb7fb1bf6528  kelp/metrics.py
49bdb8e6abbdbcf4ed2397f1ef7d25286c9fd28078722c86352e9645bb710257  kelp/rasters.py
b02811706e26981aef67696eee4adaa104c689b0fa760a5c7d3568a5206f3d8f  $L
b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94  $OUT/key/key.csv
abdc53425a27f8a201bfe0a8b76c3f42db5dc17d141d7840b0b5c92d37ed4525  $OUT/estimate/pairs_labeled.csv
df0622a7f6d625ed11a07edba03c00bc92ad7865fa3a93fca7ba85e0dafec1bd  $PRED/ts_base_0_2024Q2_cells.csv
5f4be3f5358f706c9fa157811da6ca0b136bc122698faba311c2535d46f70d25  $PRED/ts_base_1_2024Q2_cells.csv
dedfe0ed395f981380359a7178dcfd0ce4505c28e8959cde55f52eaddaa84433  $PRED/ts_base_2_2024Q2_cells.csv
e764f101497daf5e640feaa2e093176746d7034784c50f5119f375c94bfbc927  $PRED/ts_base_3_2024Q2_cells.csv
bb71d817bbb96681e0add98e5f5a20beaa0f36d93618320c3066d5a37880ade4  $PRED/ts_base_4_2024Q2_cells.csv
EOF
[ ! -e "$OUT/confidence" ] || { echo "$OUT/confidence exists; stopping"; exit 1; }
[ ! -e "$KEEP" ] || { echo "$KEEP exists; stopping"; exit 1; }
[ -x "$THESIS_VENV/bin/python" ] || { echo "no $THESIS_VENV/bin/python"; exit 1; }
# The sources of the copy outside item 7: a missing one stops the submission instead of failing the job.
for f in "$PRED"/{tiny_q2_p4_fix,index_kd,index_ndvi}_2024Q2_cells.csv data/processed/labels_cells.nc \
         "$PROJ/maps/ts_base_0_2024Q2/p_kelp" "$DATASET/windows/predict_2024"; do
  [ -e "$f" ] || { echo "missing $f; stopping"; exit 1; }
done
[ -n "$(ls -A "$PROJ/maps/ts_base_0_2024Q2/p_kelp")" ] && [ -n "$(ls -A "$DATASET/windows/predict_2024")" ] \
  || { echo "an empty copy source; stopping"; exit 1; }
du -sh "$PROJ/maps/ts_base_0_2024Q2/p_kelp" data/processed/labels_cells.nc
if [ "${CHECK_ONLY:-0}" = 1 ]; then echo "checks passed"; exit 0; fi
print_env
"$THESIS_VENV/bin/python" -c "import importlib.metadata as m; print('olmoearth-inferencex', m.version('olmoearth-inferencex'))"

echo "######## $(date -Is) item 7: confidence on the labeled disagreements"
rc7=0
"$THESIS_VENV/bin/python" scripts/25_naip_confidence.py --dir "$OUT" --labels "$L" || rc7=$?

# Outside item 7, and run whatever item 7 gave: a failure here is reported in the exit code, not hidden.
echo "######## $(date -Is) copy the small 2024 inputs to $KEEP"
set +e
(
  set -euo pipefail
  mkdir -p "$KEEP/predictions" "$KEEP/maps/ts_base_0_2024Q2" "$KEEP/windows/predict_2024"
  for n in ts_base_0 ts_base_1 ts_base_2 ts_base_3 ts_base_4 tiny_q2_p4_fix index_kd index_ndvi; do
    cp -p "$PRED/${n}_2024Q2_cells.csv" "$KEEP/predictions/"
  done
  cp -p data/processed/labels_cells.nc "$KEEP/"
  cp -rp "$PROJ/maps/ts_base_0_2024Q2/p_kelp" "$KEEP/maps/ts_base_0_2024Q2/"
  nw=0; nm=0; ni=0
  for w in "$DATASET"/windows/predict_2024/*/; do
    [ -d "$w" ] || continue
    n=$(basename "$w"); nw=$((nw + 1))
    mkdir "$KEEP/windows/predict_2024/$n"
    if [ -f "${w}metadata.json" ]; then cp -p "${w}metadata.json" "$KEEP/windows/predict_2024/$n/"; nm=$((nm + 1)); fi
    if [ -f "${w}items.json" ]; then cp -p "${w}items.json" "$KEEP/windows/predict_2024/$n/"; ni=$((ni + 1)); fi
  done
  echo "$nw windows: metadata.json in $nm, items.json in $ni"
  [ "$nw" -gt 0 ]
  cd "$KEEP"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  echo "$(wc -l < SHA256SUMS) files, $(du -sh . | cut -f1)"
)
rc_copy=$?
set -e

echo "######## $(date -Is) Sentinel-2 scenes the predict_2024 windows used (uses per scene)"
{
  ls "$DATASET/windows/predict_2024" | wc -l
  ls -la "$(ls -d "$DATASET"/windows/predict_2024/*/ | head -1)"
  grep -ho '"name": *"S2[AB]_MSIL2A_[^"]*"' "$DATASET"/windows/predict_2024/*/items.json \
    | sed 's/.*"\(S2[^"]*\)"/\1/' | sort | uniq -c
} || echo "the scene list is incomplete (see above)"

echo "== $(date -Is) done: item 7 exit $rc7, copy exit $rc_copy"
ls -la "$OUT/confidence" 2>/dev/null || true
[ "$rc7" = 0 ] && [ "$rc_copy" = 0 ]
