#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-label-budget-w
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Exploratory (protocols/exploratory/exploratory_label_budget_weighted.md): replays choosing cells by OlmoEarth's
# confidence with weights (oe-inferencex's confidence design) beside random, on the three NAIP censuses. Submit only
# after the plan and this code are committed. CPU only, no network; reads only files earlier jobs wrote, and writes $OUT
# with a copy in $HOME/label_budget_weighted.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=data/processed/predictions R=$PROJ/results OUT=$PROJ/results/label_budget_weighted FIRST=$HOME/label_budget/results.json
for d in "$OUT" "$HOME/label_budget_weighted"; do [ ! -e "$d" ] || { echo "$d exists; stopping"; exit 1; }; done
for Y in 2020 2022 2024; do for i in 0 1 2 3 4; do
  f=$P/ts_base_${i}_${Y}Q2_cells.csv; [ -f "$f" ] || { echo "no $f (scratch purge? restore it from the backup)"; exit 1; }
done; done
for f in "$P/tiny_q2_p4_fix_2024Q2_cells.csv" "$HOME/hand_labels_2024_key/key.csv" \
    "$HOME/hand_labels_2024_census_key/key.csv" "$HOME/hand_labels_2022_key/key.csv" "$HOME/hand_labels_2020_key/key.csv" \
    "$R/hand_labels_2024_census/estimate/results.json" "$R/hand_labels_2022/estimate/results.json" \
    "$R/hand_labels_2020/estimate/results.json" hand_labels/labels_830c1342a72bfe59.csv \
    hand_labels/census/labels_94231a9bf0fdcbbb.csv hand_labels/naip2022/labels_7e6cda86e4f79144.csv \
    hand_labels/naip2020/labels_890fe267af2e5124.csv protocols/exploratory/exploratory_label_budget.md \
    protocols/exploratory/exploratory_label_budget_weighted.md; do
  [ -f "$f" ] || { echo "no $f"; exit 1; }
done
# the first replay's results (job 1974787), as brought home to aicr_results/2026-11-30_label_budget/
echo "9a890f3adbb8a9f79d143a39b5c07d1c57a9929307d47d736d0a23f3e7d152f2  $FIRST" | sha256sum -c -
"$THESIS_VENV/bin/python" -m pytest -q tests/test_label_budget.py tests/test_label_budget_weighted.py

echo "######## $(date -Is) label budget, weighted"
"$THESIS_VENV/bin/python" -m kelp label-budget-weighted --out "$OUT" --first "$FIRST" \
  --key-2024 "$HOME/hand_labels_2024_key/key.csv" --key-2024-census "$HOME/hand_labels_2024_census_key/key.csv" \
  --key-2022 "$HOME/hand_labels_2022_key/key.csv" --key-2020 "$HOME/hand_labels_2020_key/key.csv" \
  --results-2024 "$R/hand_labels_2024_census/estimate/results.json" \
  --results-2022 "$R/hand_labels_2022/estimate/results.json" --results-2020 "$R/hand_labels_2020/estimate/results.json"
mkdir -p "$HOME/label_budget_weighted" && cp "$OUT/results.json" "$HOME/label_budget_weighted/"
echo "== $(date -Is) done"
