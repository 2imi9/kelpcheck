#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-figures
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:20:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Figures for the brainstorm document's October 31 update (script 19), from the per-cell predictions of Studio's four
# models and the seed runs, and the CSVs of scripts 16 and 18. Writes PNGs only and copies them to
# $PROJ/results/figures_brainstorm.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
cd "$CODE"
# Script 19 needs the ml and figures extras (scikit-learn, SciencePlots). The first run adds them to the thesis
# environment, keeping the raster extra and the dev group that 00_setup installed (--inexact: removes nothing);
# later runs skip this. uv also adds the figures extra to uv.lock.
"$THESIS_VENV/bin/python" -c "import scienceplots, sklearn" 2>/dev/null \
  || { cp -p uv.lock "uv.lock.pre-$SLURM_JOB_ID" && uv sync --inexact --extra raster --extra ml --extra figures --python 3.12; }
"$THESIS_VENV/bin/python" -c "import importlib.metadata as m; print({p: m.version(p) for p in ['scienceplots', 'scikit-learn', 'scipy', 'matplotlib', 'rasterio', 'pytest']})"
# The canopy and Planet tables were made on the laptop (scripts 02 and 04) and arrive in incoming/brainstorm.
sha1sum incoming/brainstorm/canopy_by_stretch.csv incoming/brainstorm/planet_vs_kelpwatch.csv
"$THESIS_VENV/bin/python" scripts/19_brainstorm_figures.py --outside \
  "$PROJ/results/studio_tiny/outputs/outside_habitat_studio_tiny_1588467.csv" \
  "$PROJ/results/ts_base_0/outputs/outside_habitat_ts_base_0_1605957.csv" \
  --canopy incoming/brainstorm/canopy_by_stretch.csv --planet incoming/brainstorm/planet_vs_kelpwatch.csv
mkdir -p "$PROJ/results/figures_brainstorm"
cp outputs/figures/brainstorm_*.png "$PROJ/results/figures_brainstorm/"
ls -la "$PROJ/results/figures_brainstorm"
