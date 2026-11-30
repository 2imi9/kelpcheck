#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-q3
#SBATCH -c 2
#SBATCH --mem=4G
#SBATCH -t 00:20:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Q3 (protocols/q3/prereg_Q3_sst.md): lagged correlation of the deseasonalized Kelpwatch canopy with the MUR SST anomaly, per
# stretch. Submit only after the plan is committed to git. CPU only, no network.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
for f in protocols/q3/prereg_Q3_sst.md data/processed/canopy_by_stretch.csv data/processed/sst_quarterly.csv; do
  [ -f "$f" ] || { echo "no $f"; exit 1; }
done
[ ! -e outputs/q3 ] || { echo "outputs/q3 exists; stopping (rename it to keep it)"; exit 1; }
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py

echo "######## $(date -Is) q3"
"$THESIS_VENV/bin/python" -m kelp q3
cp protocols/q3/prereg_Q3_sst.md outputs/q3/
echo "== $(date -Is) done"; ls -la outputs/q3 outputs/figures/q3_lags.png
