#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-prereg
#SBATCH -c 2
#SBATCH --mem=16G
#SBATCH -t 00:40:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Preregistered Q2b test (prereg_Q2b_2025_2026.md; its SHA-256 is in README "Still to do"). Submit only after that
# file has been sent to Prof. Schultz. CPU only. In order:
#   1. check the frozen file and every input; nothing runs if one is missing,
#   2. scripts 20 and 21 for 2024 again, which must give the outputs of jobs 1658231 and 1673218 (the --year change
#      must not move 2024); stop if not,
#   3. scripts 20 and 21 for 2025 and 2026, then script 22, the pooled main measure.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
P=data/processed/predictions R24=$PROJ/results/index_baseline OUT=$PROJ/results/prereg_q2b
echo "4d4326915a3a6b0f3aca68a6e42dda42baf05745a6279015ea555a0ed87856c9  prereg_Q2b_2025_2026.md" | sha256sum -c -
[ ! -e "$OUT" ] || { echo "$OUT exists; stopping"; exit 1; }
for F in index_baseline_2024Q2.csv index_confidence_2024Q2.csv index_kd_2024Q2_cells.csv index_ndvi_2024Q2_cells.csv; do
  [ -f "$R24/$F" ] || { echo "no $R24/$F"; exit 1; }
done
[ -f "$P/tiny_q2_p4_fix_2024Q2_cells.csv" ] || { echo "no $P/tiny_q2_p4_fix_2024Q2_cells.csv"; exit 1; }
for Y in 2024 2025 2026; do
  [ -d "$DATASET/windows/predict_$Y" ] || { echo "no predict_$Y windows"; exit 1; }
  for R in ts_base_0 ts_base_1 ts_base_2 ts_base_3 ts_base_4; do
    F=${R}_${Y}Q2_cells.csv
    [ -f "$P/$F" ] || cp "$PROJ/results/$R/predictions/$F" "$P/" || { echo "no $F"; exit 1; }
  done
done

echo "######## $(date -Is) 2024 again"
"$THESIS_VENV/bin/python" scripts/20_index_baseline.py --dataset "$DATASET" --year 2024
"$THESIS_VENV/bin/python" scripts/21_index_confidence.py --year 2024
"$THESIS_VENV/bin/python" - "$R24" <<'EOF'
import sys
from pathlib import Path
import pandas as pd
old = Path(sys.argv[1])
for new in ["outputs/index_baseline_2024Q2.csv", "outputs/index_confidence_2024Q2.csv",
            "data/processed/predictions/index_kd_2024Q2_cells.csv",
            "data/processed/predictions/index_ndvi_2024Q2_cells.csv"]:
    a, b = pd.read_csv(new), pd.read_csv(old / Path(new).name)
    pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9, atol=1e-12)
    same = Path(new).read_bytes() == (old / Path(new).name).read_bytes()
    print(f"{new}: same as before ({'byte for byte' if same else 'within 1e-9'})")
EOF

for Y in 2025 2026; do
  echo "######## $(date -Is) $Y"
  "$THESIS_VENV/bin/python" scripts/20_index_baseline.py --dataset "$DATASET" --year "$Y"
  "$THESIS_VENV/bin/python" scripts/21_index_confidence.py --year "$Y"
done
echo "######## $(date -Is) pooled main measure"
"$THESIS_VENV/bin/python" scripts/22_prereg_pool.py
mkdir -p "$OUT"
cp prereg_Q2b_2025_2026.md outputs/index_baseline_202[56]Q2.csv outputs/index_confidence_202[56]Q2.csv \
  outputs/prereg_q2b_2025_2026.csv "$P"/index_kd_202[56]Q2_cells.csv "$P"/index_ndvi_202[56]Q2_cells.csv "$OUT/"
echo "== $(date -Is) done"; ls -la "$OUT"
