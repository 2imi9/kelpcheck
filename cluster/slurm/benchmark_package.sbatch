#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-benchmark
#SBATCH -c 16
#SBATCH --mem=32G
#SBATCH -t 03:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# The benchmark's files (kelp/benchmark.py; protocols/hand_labels/plan_random_test_sample.md, step 5). CPU only, with
# network: Planetary Computer's Sentinel-2, free and anonymous. Makes the windows the far coast and the training
# coast's held-out blocks do not have yet, fetches their images as the training windows' were, then writes the arrays
# and masks. Nothing is uploaded. Resubmitting resumes the fetch: finished windows are skipped.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
BACKUP=$HOME/kelp_scratch_backup_2026-11-12 NEW=$PROJ/rsl_benchmark OUT=$PROJ/results/benchmark KEEP=$HOME/kelp_benchmark
DRAW=$PROJ/results/random_test_sample LABELS=$CODE/hand_labels
miss=0
need() { [ -e "$1" ] || { echo "missing $1"; miss=1; }; }
need data/processed/habitat_cells.csv; need "$BACKUP/rsl_dataset/config.json"; need "$DRAW/cells.csv"
for y in 2016 2017 2018 2019 2020 2021 2022 2023 2024; do need "data/processed/predictions/ts_base_0_${y}Q2_cells.csv"; done
for y in 2020 2022 2024; do need "$DRAW/$y/key/key.csv"; done
need "$LABELS/naip2024_test/labels_3658c871e83b9a4b.csv"
need "$LABELS/naip2022_test/labels_6422d8407132ae34.csv"
need "$LABELS/naip2020_test/labels_098186875a8aeb75.csv"
T=$( (ls "$BACKUP"/rsl_dataset/windows/label_q2/*/layers/sentinel2_l2a*/*/geotiff.tif 2>/dev/null || true) | wc -l)
[ "$T" -eq 2178 ] || { echo "label_q2: $T Sentinel-2 images, not 2178"; miss=1; }
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping"; exit 1; }
for D in "$OUT.partial" "$NEW.partial"; do  # left by a job that stopped halfway: kept under a new name
  [ ! -e "$D" ] || mv "$D" "$D.stopped-$(date +%Y%m%d-%H%M%S)"
done
for D in "$OUT" "$KEEP"; do [ ! -e "$D" ] || { echo "$D exists; stopping (rename it to keep it)"; exit 1; }; done
"$THESIS_VENV/bin/python" -m pytest -q tests/test_benchmark.py

if [ ! -e "$NEW" ]; then
  echo "######## $(date -Is) windows"
  mkdir -p "$NEW.partial" && cp "$BACKUP/rsl_dataset/config.json" "$NEW.partial/config.json"
  "$THESIS_VENV/bin/python" -m kelp benchmark windows --out "$NEW.partial/labels.csv"
  "$VENV/bin/python" cluster/make_windows.py --root "$NEW.partial" --labels "$NEW.partial/labels.csv" --group new_blocks
  mv "$NEW.partial" "$NEW"
fi
echo "######## $(date -Is) images"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
"$VENV/bin/rslearn" dataset prepare --root "$NEW" --group new_blocks --workers 8 $R --no-ignore-errors
"$VENV/bin/rslearn" dataset materialize --root "$NEW" --group new_blocks --workers "$SLURM_CPUS_PER_TASK" $R --no-ignore-errors

echo "######## $(date -Is) package"
# Written to $OUT.partial and renamed only when complete.
"$THESIS_VENV/bin/python" -m kelp benchmark package --label-q2 "$BACKUP/rsl_dataset/windows/label_q2" \
  --new "$NEW/windows/new_blocks" --draw "$DRAW" --labels "$LABELS" --out "$OUT.partial"
mv "$OUT.partial" "$OUT"
cp -r "$OUT" "$KEEP"  # scratch purges files untouched for 30 days
echo "== $(date -Is) done"; ls -la "$OUT"; cat "$OUT/summary.json"
