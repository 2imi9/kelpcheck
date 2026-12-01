#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-naip-random-est
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/exploratory/exploratory_random_sample.md, step 3, after the Landsat-on-NAIP estimate and once the label files of
# sets P, Q, R, S, T and U are committed to git and copied here. CPU only, no network. Joins every label of 2024, 2022
# and 2020 to its key and writes the plan's lines to outputs/naip_random, then copies them to $PROJ/results/naip_random.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions N=$PROJ/results/landsat_naip_chips M=$PROJ/results/naip_random_chips
O=outputs/naip_random T=$PROJ/results/naip_random.partial
L1=hand_labels/labels_830c1342a72bfe59.csv L2=hand_labels/census/labels_94231a9bf0fdcbbb.csv
L3=hand_labels/naip2022/labels_7e6cda86e4f79144.csv L4=hand_labels/naip2020/labels_890fe267af2e5124.csv
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
one() {  # the one label file of a set's folder (its name carries the set's id)
  local f; f=$(ls hand_labels/naip$1/labels_*.csv 2>/dev/null || true)
  [ "$(echo "$f" | grep -c .)" -eq 1 ] && echo "$f" || { echo "need exactly one hand_labels/naip$1/labels_*.csv" >&2; echo none; }
}
N24=$(one 2024_landsat) N22=$(one 2022_landsat) N20=$(one 2020_landsat)
M24=$(one 2024_random) M22=$(one 2022_random) M20=$(one 2020_random)
for s in 0 1 2 3 4; do for a in ls_s2 ls_s2l8 ls_l8 ts_base; do for y in 2024 2022 2020; do
  need "$P/${a}_${s}_${y}Q2_cells.csv"; done; done; done
need "$P/tiny_q2_p4_fix_2024Q2_cells.csv"
for f in "$L1" "$L2" "$L3" "$L4" "$N24" "$N22" "$N20" "$M24" "$M22" "$M20"; do need "$f"; done
need "$R/landsat_naip/results.json"  # the plan: this estimate runs after the Landsat-on-NAIP estimate
for j in "$R/hand_labels_2024" "$R/hand_labels_2024_census" "$R/hand_labels_2022" "$R/hand_labels_2020" \
         "$N/2024" "$N/2022" "$N/2020" "$M/2024" "$M/2022" "$M/2020"; do
  need "$j/key/key.csv"; need "$j/blind/index.js"
done
for f in hand_labels_2024/key/olmoearth_2024Q2.tif hand_labels_2024/key/kelpwatch_2024Q2.tif \
         hand_labels_2022/key/olmoearth_2022Q2.tif hand_labels_2022/key/kelpwatch_2022Q2.tif \
         hand_labels_2020/key/olmoearth_2020Q2.tif hand_labels_2020/key/kelpwatch_2020Q2.tif; do need "$R/$f"; done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping (restore them from the home backup first)"; exit 1; }
if [ -e "$O" ] || [ -e "$R/naip_random" ] || [ -e "$T" ]; then echo "$O, $R/naip_random or $T exists; stopping"; exit 1; fi
"$THESIS_VENV/bin/python" -m pytest -q tests/test_naip_random.py tests/test_landsat_naip.py tests/test_package.py

echo "######## $(date -Is) python -m kelp naip-random-estimate"
"$THESIS_VENV/bin/python" -m kelp naip-random-estimate --first "$R/hand_labels_2024" --census "$R/hand_labels_2024_census" \
  --first-labels "$L1" --labels "$L2" --chips-2022 "$R/hand_labels_2022" --labels-2022 "$L3" \
  --chips-2020 "$R/hand_labels_2020" --labels-2020 "$L4" --landsat "$N" \
  --landsat-labels-2024 "$N24" --landsat-labels-2022 "$N22" --landsat-labels-2020 "$N20" --random "$M" \
  --random-labels-2024 "$M24" --random-labels-2022 "$M22" --random-labels-2020 "$M20"
mkdir "$T"
cp -r "$O/." "$T/"
mv "$T" "$R/naip_random"
echo "== $(date -Is) done"; ls -la "$R/naip_random"
