#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-size-tuned-est
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/model_size/prereg_model_size_tuned.md, the estimate, once the first model-size plan's label files (sets L, M
# and N) and this plan's (sets D, E and F) are committed to git and copied here, and after python -m kelp size-tuned
# (size_tuned_results.sbatch). CPU only, no network. Joins every label of 2024, 2022 and 2020 to its key, gives decision
# N2 and its reading with decision K2, and writes the plan's NAIP lines to outputs/size_tuned_naip, then copies them to
# $PROJ/results/size_tuned_naip. If the first plan's estimate has run ($PROJ/results/size_naip), its b12-against-s2
# lines must equal the ones recomputed here.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions L=$PROJ/results/landsat_naip_chips N=$PROJ/results/size_naip_chips
D=$PROJ/results/size_tuned_naip_chips O=outputs/size_tuned_naip T=$PROJ/results/size_tuned_naip.partial
L1=hand_labels/labels_830c1342a72bfe59.csv L2=hand_labels/census/labels_94231a9bf0fdcbbb.csv
L3=hand_labels/naip2022/labels_7e6cda86e4f79144.csv L4=hand_labels/naip2020/labels_890fe267af2e5124.csv
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
one() {  # the one label file of a set (its name carries the set's id): one <year> <landsat, size or tuned>
  local f; f=$(ls hand_labels/naip$1_$2/labels_*.csv 2>/dev/null || true)
  [ "$(echo "$f" | grep -c .)" -eq 1 ] && echo "$f" || { echo "need exactly one hand_labels/naip$1_$2/labels_*.csv" >&2; echo none; }
}
P24=$(one 2024 landsat) P22=$(one 2022 landsat) P20=$(one 2020 landsat)
N24=$(one 2024 size) N22=$(one 2022 size) N20=$(one 2020 size)
D24=$(one 2024 tuned) D22=$(one 2022 tuned) D20=$(one 2020 tuned)
for s in 0 1 2 3 4; do
  need "$PROJ/configs/tu_tiny_$s.yaml"  # checked against the tuned Tiny file before any label is read
  for a in tu_tiny sz_b12 ls_s2 ls_s2l8 ls_l8 ts_base; do for y in 2024 2022 2020; do
    need "$P/${a}_${s}_${y}Q2_cells.csv"; done; done
done
need "$P/tiny_q2_p4_fix_2024Q2_cells.csv"  # the base-run loader reads it with the 2024 cells
for f in protocols/model_size/prereg_model_size_tuned.md kelp/size.py kelp/size_tuned.py kelp/landsat.py \
         kelp/handlabels/size_tuned_naip_sample.py kelp/handlabels/size_tuned_naip_estimate.py \
         kelp/handlabels/size_naip_sample.py kelp/handlabels/size_naip_estimate.py \
         kelp/handlabels/landsat_naip_sample.py kelp/handlabels/landsat_naip_estimate.py kelp/tune.py kelp/seeds.py \
         kelp/handlabels/confidence.py kelp/handlabels/census_estimate.py kelp/handlabels/estimate.py; do
  need "$f"  # the files python -m kelp size-tuned-naip-estimate hashes into its results
done
for f in outputs/tune/round2/results.json cluster/model_tiny_tuned.yaml cluster/tune/tiny_f2.yaml \
         cluster/model_base12_tuned.yaml cluster/model_base12.yaml; do need "$f"; done  # the search's picks, checked first
for f in "$L1" "$L2" "$L3" "$L4" "$P24" "$P22" "$P20" "$N24" "$N22" "$N20" "$D24" "$D22" "$D20" \
         "$R/landsat_naip/results.json" "$R/size_tuned/results.json" \
         "$D/2024/key/summary.json" "$D/2022/key/summary.json" "$D/2020/key/summary.json"; do
  need "$f"
done
# Every set's blind chips are read again to check its label file, so each must still hold every chip of its key.
for j in "$R/hand_labels_2024" "$R/hand_labels_2024_census" "$R/hand_labels_2022" "$R/hand_labels_2020" \
         "$L/2024" "$L/2022" "$L/2020" "$N/2024" "$N/2022" "$N/2020" "$D/2024" "$D/2022" "$D/2020"; do
  need "$j/key/key.csv"; need "$j/blind/index.js"
  [ -e "$j/key/key.csv" ] || continue
  rows=$(($(wc -l < "$j/key/key.csv") - 1))
  png=$( (find "$j/blind" -maxdepth 1 -name '*.png' 2>/dev/null || true) | wc -l)
  [ "$png" -eq "$rows" ] || { echo "$j: $rows chips in the key, $png blind chips"; miss=1; }
done
for f in hand_labels_2024/key/olmoearth_2024Q2.tif hand_labels_2024/key/kelpwatch_2024Q2.tif \
         hand_labels_2022/key/olmoearth_2022Q2.tif hand_labels_2022/key/kelpwatch_2022Q2.tif \
         hand_labels_2020/key/olmoearth_2020Q2.tif hand_labels_2020/key/kelpwatch_2020Q2.tif; do need "$R/$f"; done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping (restore them from the home backup first)"; exit 1; }
if [ -e "$O" ] || [ -e "$R/size_tuned_naip" ] || [ -e "$T" ]; then
  echo "$O, $R/size_tuned_naip or $T exists; stopping"; exit 1; fi
FIRST=()  # the first plan's estimate, checked against when it has run
if [ -e "$R/size_naip/results.json" ]; then FIRST=(--size-naip-results "$R/size_naip/results.json")
else echo "the first plan's estimate has not run: its b12-against-s2 lines are not checked"; fi
"$THESIS_VENV/bin/python" -m pytest -q tests/test_size_tuned.py tests/test_size.py tests/test_tune.py tests/test_package.py

echo "######## $(date -Is) python -m kelp size-tuned-naip-estimate"
"$THESIS_VENV/bin/python" -m kelp size-tuned-naip-estimate --first "$R/hand_labels_2024" \
  --census "$R/hand_labels_2024_census" --first-labels "$L1" --labels "$L2" --chips-2022 "$R/hand_labels_2022" \
  --labels-2022 "$L3" --chips-2020 "$R/hand_labels_2020" --labels-2020 "$L4" --landsat "$L" \
  --landsat-labels-2024 "$P24" --landsat-labels-2022 "$P22" --landsat-labels-2020 "$P20" --size "$N" \
  --size-labels-2024 "$N24" --size-labels-2022 "$N22" --size-labels-2020 "$N20" --tuned "$D" \
  --tuned-labels-2024 "$D24" --tuned-labels-2022 "$D22" --tuned-labels-2020 "$D20" \
  --landsat-naip-results "$R/landsat_naip/results.json" --size-tuned-results "$R/size_tuned/results.json" \
  ${FIRST[@]+"${FIRST[@]}"} --configs "$PROJ/configs"
mkdir "$T"
cp -r "$O/." "$T/"
mv "$T" "$R/size_tuned_naip"
echo "== $(date -Is) done"; ls -la "$R/size_tuned_naip"
