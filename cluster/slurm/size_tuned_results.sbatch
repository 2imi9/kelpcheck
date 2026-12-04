#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-size-tuned-results
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/model_size/prereg_model_size_tuned.md, after the tuned Tiny chain (once its 2020 and 2022 prediction job
# has finished, or with --dependency=afterok on it). CPU only, no network. python -m kelp size-tuned checks the search's
# picks (outputs/tune/round2/results.json) and the tu_tiny configs, then gives decision K2 (far-coast AP in 2024 Q2,
# base_t against tiny_t, five runs each) and every Kelpwatch measure on both coasts for tiny_t, base_t, s2, b12 and
# ts_base in 2024, 2022 and 2020. Writes outputs/size_tuned, then copies it to $PROJ/results/size_tuned.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results P=data/processed/predictions O=outputs/size_tuned T=$PROJ/results/size_tuned.partial
# Every input is checked first: a map that failed its gate has no cells file and needs an amendment before it is scored.
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
for s in 0 1 2 3 4; do
  need "$PROJ/configs/tu_tiny_$s.yaml"
  for a in tu_tiny sz_b12 ls_s2 ts_base; do for y in 2024 2022 2020; do need "$P/${a}_${s}_${y}Q2_cells.csv"; done; done
done
for f in protocols/model_size/prereg_model_size_tuned.md cluster/model_tiny_tuned.yaml cluster/model_base12_tuned.yaml \
    cluster/tune/tiny_f2.yaml cluster/model_base12.yaml outputs/tune/round2/results.json kelp/size_tuned.py kelp/size.py \
    kelp/landsat.py kelp/seeds.py kelp/tune.py; do
  need "$f"  # the files python -m kelp size-tuned hashes into its results
done
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping"; exit 1; }
if [ -e "$O" ] || [ -e "$R/size_tuned" ] || [ -e "$T" ]; then echo "$O, $R/size_tuned or $T exists; stopping"; exit 1; fi
"$THESIS_VENV/bin/python" -m pytest -q tests/test_size_tuned.py tests/test_size.py tests/test_tune.py tests/test_package.py

echo "######## $(date -Is) python -m kelp size-tuned"
"$THESIS_VENV/bin/python" -m kelp size-tuned --configs "$PROJ/configs"
# Copied to a folder of its own first, renamed only when the copy is complete.
mkdir "$T"
cp -r "$O/." protocols/model_size/prereg_model_size_tuned.md "$T/"
mv "$T" "$R/size_tuned"
echo "== $(date -Is) done"; ls -la "$R/size_tuned"
