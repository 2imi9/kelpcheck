#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-seed-analyses
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:45:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# After the seed runs (14_seed_run.sbatch, ts_<arm>_<seed>): scripts 18 (arm means over seeds), 16 (threshold
# transfer, every run) and 17 (disagreement: the base seeds alone, which share their labels, then all runs), on the
# 2024 Q2 cells. One job instead of three, to stay within three jobs at once. Writes CSVs only.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=$THESIS_VENV/bin/python
BASE=(ts_base_{0..4}); SEEN=(ts_seen_{0..4}); UNSEEN=(ts_unseen_{0..4})
for n in "${BASE[@]}" "${SEEN[@]}" "${UNSEEN[@]}"; do
  [ -f "data/processed/predictions/${n}_2024Q2_cells.csv" ] || { echo "missing ${n}_2024Q2_cells.csv"; exit 1; }
done
echo "######## 18 seed summary"; "$P" scripts/18_seed_summary.py
echo "######## 16 threshold transfer"
"$P" scripts/16_threshold_transfer.py --names "${BASE[@]}" "${SEEN[@]}" "${UNSEEN[@]}" --trained-on-middle "${UNSEEN[@]}" --tag ts
echo "######## 17 disagreement, base seeds"; "$P" scripts/17_disagreement.py --names "${BASE[@]}" --tag tsbase
echo "######## 17 disagreement, all runs"; "$P" scripts/17_disagreement.py --names "${BASE[@]}" "${SEEN[@]}" "${UNSEEN[@]}" --tag tsall
mkdir -p "$PROJ/results/q2c"
cp outputs/seed_runs_ts_2024Q2.csv outputs/seed_arms_ts_2024Q2.csv outputs/threshold_transfer*_2024Q2_ts.csv \
  outputs/disagreement_tsbase_2024Q2.csv outputs/disagreement_tsall_2024Q2.csv "$PROJ/results/q2c/"
