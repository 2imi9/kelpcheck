#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-aviris-download
#SBATCH -c 4
#SBATCH --mem=8G
#SBATCH -t 08:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# protocols/independent_refs/prereg_aviris_2022.md, job 1. Submit only after that plan and this code are committed to
# git. CPU only, with network: NASA's catalog (CMR) and ORNL DAAC's AVIRIS-NG files (free, with the Earthdata token in
# ~/.earthdata, mode 600, read as text and never printed), and NOAA's tide API (free). Downloads the RFL_ORT.nc of every
# scene of 1 April to 30 June 2022 whose footprint touches a kept cell of the 2022 census (about 100 scenes, 107 GB) to
# $OUT/rfl, checks each against the catalog's SHA-512, and fetches the tide series. It reads no pixel and draws nothing.
# A rerun checks and skips the files already present. Scratch purges files untouched for 30 days: run job 2 within
# that time, or download again.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
OUT=$PROJ/aviris KEPT=$HOME/hand_labels_2022_key/kelpwatch_2022Q2.tif T=$HOME/.earthdata
miss=0
need() { [ -s "$1" ] || { echo "missing $1"; miss=1; }; }
need "$KEPT"; need protocols/independent_refs/prereg_aviris_2022.md; need kelp/aviris/download.py
need tests/test_aviris_download.py; need "$T"
if [ -s "$T" ]; then
  [ "$(stat -c %a "$T")" = 600 ] || { echo "~/.earthdata is not mode 600"; miss=1; }
  grep -q '^EARTHDATA_TOKEN=.' "$T" || { echo "~/.earthdata lacks an EARTHDATA_TOKEN= line"; miss=1; }
fi
[ "$miss" -eq 0 ] || { echo "inputs missing; stopping"; exit 1; }
"$THESIS_VENV/bin/python" -m pytest -q tests/test_package.py tests/test_aviris_download.py

echo "######## $(date -Is) AVIRIS-NG download"
"$THESIS_VENV/bin/python" -m kelp aviris-download --kept "$KEPT" --token-file "$T" --out "$OUT"
cp protocols/independent_refs/prereg_aviris_2022.md "$OUT/"
echo "== $(date -Is) done"; du -sh "$OUT/rfl"; find "$OUT/rfl" -name '*_RFL_ORT.nc' | wc -l
