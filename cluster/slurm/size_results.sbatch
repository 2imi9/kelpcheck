#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-size-results
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/model_size/prereg_model_size.md, after the Base chain (submit with --dependency=afterok on the 2020 and
# 2022 prediction job). CPU only, no network. python -m kelp size gives decision K (far-coast AP in 2024 Q2, sz_b12
# against ls_s2, five runs each) and every Kelpwatch measure on both coasts for sz_b12, ls_s2 and ts_base in 2024, 2022
# and 2020. Writes outputs/size, then copies it to $PROJ/results/size.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions O=outputs/size T=$PROJ/results/size.partial
# Every cells file is checked first: a map that failed its gate has none and needs an amendment before it is scored.
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
for s in 0 1 2 3 4; do for a in sz_b12 ls_s2 ts_base; do for y in 2024 2022 2020; do
  need "$P/${a}_${s}_${y}Q2_cells.csv"; done; done; done
for f in protocols/model_size/prereg_model_size.md cluster/model_base12.yaml kelp/size.py kelp/landsat.py kelp/seeds.py; do
  need "$f"  # the files python -m kelp size hashes into its results
done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping"; exit 1; }
if [ -e "$O" ] || [ -e "$R/size" ] || [ -e "$T" ]; then echo "$O, $R/size or $T exists; stopping"; exit 1; fi
"$THESIS_VENV/bin/python" -m pytest -q tests/test_size.py tests/test_package.py

echo "######## $(date -Is) python -m kelp size"
"$THESIS_VENV/bin/python" -m kelp size
# Copied to a folder of its own first, renamed only when the copy is complete.
mkdir "$T"
cp -r "$O/." protocols/model_size/prereg_model_size.md "$T/"
mv "$T" "$R/size"
echo "== $(date -Is) done"; ls -la "$R/size"
