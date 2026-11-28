#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-landsat-census-check
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:15:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Before any Landsat run: checks amendment 2's census code (kelp/landsat.py) on the inputs it will read, with only the
# base runs, whose 3-of-5 call is the OlmoEarth map the censuses were drawn from. So it must give back the censuses'
# own counts: OlmoEarth right on 103 of 2024's clear cells and 17 of 2022's, every Kelpwatch-only cell called none,
# every OlmoEarth-only cell called kelp, and no unlabeled disagreement. The Landsat arms have no cells files yet and
# are listed as left out. CPU only, no network; writes nothing.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
R=$PROJ/results
for d in "$R/hand_labels_2024/key" "$R/hand_labels_2024/blind" "$R/hand_labels_2024_census/key" \
         "$R/hand_labels_2024_census/blind" "$R/hand_labels_2022/key" "$R/hand_labels_2022/blind"; do
  [ -d "$d" ] || { echo "no $d (scratch purge? restore it from the home backup first)"; exit 1; }
done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py

echo "######## $(date -Is) census check, base runs only"
"$THESIS_VENV/bin/python" - "$R" <<'PY'
import sys
from types import SimpleNamespace

from kelp import landsat as ls

r = sys.argv[1]
a = SimpleNamespace(first=f"{r}/hand_labels_2024", census=f"{r}/hand_labels_2024_census",
                    first_labels="hand_labels/labels_830c1342a72bfe59.csv",
                    labels="hand_labels/census/labels_94231a9bf0fdcbbb.csv",
                    chips_2022=f"{r}/hand_labels_2022", labels_2022="hand_labels/naip2022/labels_7e6cda86e4f79144.csv")
expect = {2024: 103, 2022: 17}  # OlmoEarth right on the clear cells, from the two census estimates
for year in ls.CENSUS_YEARS:
    pop, kept = ls.census_cells(year, a)
    c = ls.census_lines(year, pop, kept)
    v, cov = c["arms"]["ts_base"]["vote"], c["coverage"]["ts_base"]
    print(year, "left out:", c["left_out"])
    print(year, "ts_base 3 of 5:", v)
    print(year, "ts_base coverage:", cov, "| per-run matches:", {n: x["matches"] for n, x in c["arms"]["ts_base"]["runs"].items()})
    assert v["matches"] == expect[year], f"{year}: {v['matches']} matches, the census estimate had {expect[year]}"
    assert v["kelpwatch_only_called_kelp"] == 0 and v["olmoearth_only_called_kelp"] == v["olmoearth_only_cells"]
    assert cov["a_run_without_call"] == 0 and cov["not_labeled"] == 0 and cov["differ"] == len(pop)
    assert v["with_call"] == len(pop)
    assert set(c["left_out"]) == {"s2", "s2l8", "l8"} and not c["pairs"]
print("looks:", {y: ls.landsat_looks(f"{r}/../rsl_landsat", y) for y in ls.CENSUS_YEARS})
print("census check passed")
PY
echo "== $(date -Is) done"
