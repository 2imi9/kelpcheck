#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-independent
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/independent_refs/prereg_independent_refs.md: OlmoEarth and Kelpwatch against Planet's September maps and SBC LTER divers. Needs the
# base runs' scored cells for 2016 to 2026 (predict_years.sbatch for 2016 to 2023), the Planet grid file, the diver
# tables in data/raw/sbc_lter/ and the two hand-label folders. CPU only, no network.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
F=$PROJ/results/hand_labels_2024 O=$PROJ/results/hand_labels_2024_census
L1=hand_labels/labels_830c1342a72bfe59.csv L2=hand_labels/census/labels_94231a9bf0fdcbbb.csv
# A year without all five maps is left out and listed by the code (the plan's rule), so it is only reported here.
for y in $(seq 2016 2026); do for s in 0 1 2 3 4; do
  f=data/processed/predictions/ts_base_${s}_${y}Q2_cells.csv; [ -f "$f" ] || echo "no maps file (that year is left out): $f"
done; done
S=data/raw/sbc_lter
for f in data/processed/planet_on_kelpwatch_grid.nc "$F/key/key.csv" "$O/key/key.csv" "$L1" "$L2" \
         $S/knb-lter-sbc.178.3/SBS_Kelp_All_Years_20260311.csv $S/knb-lter-sbc.178.3/knb-lter-sbc.178.3.xml \
         "$S/knb-lter-sbc.112.15/Macrocystis pyrifera standing crop plant density and loss rates with SE_2026-09-09.csv" \
         $S/knb-lter-sbc.112.15/knb-lter-sbc.112.15.xml; do
  [ -f "$f" ] || { echo "missing $f"; exit 1; }
done
[ ! -e outputs/independent ] || { echo "outputs/independent exists; stopping"; exit 1; }
"$THESIS_VENV/bin/python" -m kelp independent --first "$F" --census "$O" --first-labels "$L1" --labels "$L2"
R=$PROJ/results/independent; mkdir -p "$R"
cp -r outputs/independent/. outputs/figures/independent_planet.png "$R/"
echo "== $(date -Is) done"; ls -la "$R"
