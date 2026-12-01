#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-rebuild-envs
#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Rebuild the two Python environments after the scratch purge removed their files (found on 2026-11-28). Only the
# environment steps of 00_setup.sbatch: no transfer, no copies into ~/kelp_thesis, no weights. A broken environment
# folder is moved aside, never deleted. The project environment comes from uv.lock (--frozen), so it matches the old one;
# the rslearn one pins what the earlier jobs printed (torch 2.8.0, rslearn 0.1.19, minimal 0.1.5, lightning 2.6.6,
# jsonargparse 4.53.0) and writes the full list of what it installed to the slurm folder.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
STAMP=$(date +%Y%m%d)
for V in "$VENV" "$THESIS_VENV"; do
  if [ -e "$V" ] && ! [ -x "$V/bin/python" ]; then mv "$V" "$V.purged-$STAMP"; echo "moved the broken $V aside"; fi
done
uv --version

echo "== $(date -Is) rslearn environment"
uv venv --python 3.12 --allow-existing "$VENV"
uv pip install --python "$VENV/bin/python" "torch==2.8.0" "torchvision==0.23.0" "rslearn[extra]==0.1.19" \
  "olmoearth-pretrain-minimal==0.1.5" "lightning==2.6.6" "jsonargparse==4.53.0"

echo "== $(date -Is) project environment (scoring, olmoearth-inferencex), from uv.lock"
cd "$CODE" && uv sync --frozen --extra raster --extra ml --python 3.12
[ "$(readlink "$CODE/.venv")" = "$THESIS_VENV" ] || { echo "$CODE/.venv is not a link to $THESIS_VENV"; exit 1; }

echo "== $(date -Is) checks"
print_env
"$VENV/bin/python" - <<'PY'
import importlib.util, inspect
from importlib.metadata import version
import torch
assert torch.version.cuda and torch.version.cuda.startswith("12."), torch.version.cuda
assert version("rslearn") == "0.1.19" and version("olmoearth-pretrain-minimal") == "0.1.5"
assert importlib.util.find_spec("olmoearth_pretrain") is None, "olmoearth-pretrain (full) is installed; it breaks v1.3"
import rslearn.data_sources.copernicus as c
assert "was_valid" in inspect.getsource(c.get_harmonize_callback), "this rslearn lacks the dark-pixel clamp"
import rslearn.data_sources.usgs_landsat  # the Landsat source (amendment 1)
print("rslearn environment ok")
PY
"$THESIS_VENV/bin/python" -c "import importlib.metadata as m; v = m.version('olmoearth-inferencex'); assert v == '1.20.1', v; print('oe-inferencex', v)"
"$THESIS_VENV/bin/python" -m pytest -q "$CODE/tests"
"$VENV/bin/python" -m py_compile "$CODE"/cluster/*.py

echo "== versions, for the record"
uv pip freeze --python "$VENV/bin/python" > "$HOME/kelp_thesis/slurm/venv_rsl-freeze-$SLURM_JOB_ID.txt"
uv pip freeze --python "$THESIS_VENV/bin/python" > "$HOME/kelp_thesis/slurm/venv_thesis-freeze-$SLURM_JOB_ID.txt"
wc -l "$HOME"/kelp_thesis/slurm/venv_*-freeze-"$SLURM_JOB_ID".txt
echo "== $(date -Is) done"
