#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-setup
#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 01:30:00
#SBATCH -o /scratch/qi_zim_neu/kelp_thesis/stage/%x-%j.out
# Unpack the one transfer (scratch stage/), build both environments, fetch the v1.3 weights, run the project tests.
# Its own log is in stage/ (it starts before ~/kelp_thesis is filled); every later job logs to ~/kelp_thesis/slurm.
# Copies only; never deletes: a file it replaces in ~/kelp_thesis is kept as <name>.pre-<jobid>.
set -euo pipefail
STAGE=/scratch/qi_zim_neu/kelp_thesis/stage
PROJ=/scratch/qi_zim_neu/kelp_thesis
BK="--backup --suffix=.pre-${SLURM_JOB_ID:-manual}"
test -d "$STAGE/thesis/cluster" || { echo "no $STAGE/thesis: run the transfer first"; exit 1; }
for z in "Santa_Barbara_Kelp_Q2_Tiny_1280m_p4.zip" "Santa_Barbara_Kelp_Q2_Tiny_1280m_p4--04-01-2024--06-30-2024.zip" \
         "Santa_Barbara_Kelp_Q2_Tiny_1280m_p4--04-01-2026--06-30-2026--SBC_Kelp_Coast_(Conception_to_Ventura).zip"; do
  [ -f "$STAGE/inputs/$z" ] || { echo "missing $STAGE/inputs/$z: the transfer is incomplete"; exit 1; }
done
mkdir -p "$HOME/kelp_thesis/slurm" "$PROJ"/{data,studio_upload,outputs,inputs,weights,runs,ix,maps,checks}
rsync -a $BK --exclude data --exclude studio_upload --exclude outputs --exclude .venv "$STAGE/thesis/" "$HOME/kelp_thesis/"
rsync -a $BK "$STAGE/thesis/data/" "$PROJ/data/"
rsync -a $BK "$STAGE/thesis/studio_upload/" "$PROJ/studio_upload/"
rsync -a $BK "$STAGE/inputs/" "$PROJ/inputs/"
rsync -a $BK "$STAGE/thesis/cluster/README.md" "$PROJ/README.md"   # scratch index: the bundle README; old one kept
for d in data studio_upload outputs; do  # -L first, so a link left dangling by a failed run is kept, not redone
  [ -L "$HOME/kelp_thesis/$d" ] || [ -e "$HOME/kelp_thesis/$d" ] || ln -s "$PROJ/$d" "$HOME/kelp_thesis/$d"
  [ "$(readlink "$HOME/kelp_thesis/$d")" = "$PROJ/$d" ] || { echo "$HOME/kelp_thesis/$d is not a link to $PROJ/$d"; exit 1; }
done
source "$HOME/kelp_thesis/cluster/env.sh"
# scripts/11_inferencex.py calls .venv/bin/oe-inferencex
[ -L "$CODE/.venv" ] || [ -e "$CODE/.venv" ] || ln -s "$THESIS_VENV" "$CODE/.venv"
[ "$(readlink "$CODE/.venv")" = "$THESIS_VENV" ] || { echo "$CODE/.venv is not a link to $THESIS_VENV"; exit 1; }
mkdir -p "$INPUTS/studio_ckpt"
[ -f "$INPUTS/studio_ckpt/checkpoint.ckpt" ] || unzip -j -o "$INPUTS/Santa_Barbara_Kelp_Q2_Tiny_1280m_p4.zip" "*/checkpoint.ckpt" -d "$INPUTS/studio_ckpt"
print_env
uv --version

echo "== rslearn environment"
uv venv --python 3.12 --allow-existing "$VENV"
uv pip install --python "$VENV/bin/python" "torch==2.8.0" "torchvision==0.23.0" "rslearn[extra]==0.1.19" \
  "olmoearth-pretrain-minimal==0.1.5"
echo "== project environment (scoring, olmoearth-inferencex)"
cd "$CODE" && uv sync --extra raster --extra ml --python 3.12   # ml: scikit-learn, which the package and its tests import

echo "== weights"
"$VENV/bin/python" - <<'EOF'
import os
from huggingface_hub import snapshot_download
snapshot_download("allenai/OlmoEarth-v1_3-Base", revision=os.environ["OE_V13_REVISION"], local_dir=os.environ["OE_WEIGHTS"])
snapshot_download("allenai/OlmoEarth-v1_2-Tiny")  # control run, cached in $HF_HOME
EOF

echo "== checks"
"$VENV/bin/python" - <<'EOF'
import importlib.util, inspect, os
from importlib.metadata import version
import torch
assert torch.version.cuda and torch.version.cuda.startswith("12."), torch.version.cuda
assert version("rslearn") == "0.1.19" and version("olmoearth-pretrain-minimal") == "0.1.5"
assert importlib.util.find_spec("olmoearth_pretrain") is None, "olmoearth-pretrain (full) is installed; it breaks v1.3 via model_path"
import rslearn.data_sources.copernicus as c
assert "was_valid" in inspect.getsource(c.get_harmonize_callback), "this rslearn lacks the dark-pixel clamp"
from olmoearth_pretrain_minimal import ModelID, load_model_from_path
assert ModelID.OLMOEARTH_V1_3_BASE.repo_id() == "allenai/OlmoEarth-v1_3-Base"
w = os.environ["OE_WEIGHTS"]
assert os.path.getsize(f"{w}/weights.pth") == 785065291, os.path.getsize(f"{w}/weights.pth")
enc = load_model_from_path(w).encoder
print("v1.3 encoder params (M):", round(sum(p.numel() for p in enc.parameters()) / 1e6, 1), "| torch", torch.__version__, torch.version.cuda)
EOF
"$THESIS_VENV/bin/python" -m pytest -q "$CODE/tests"
for f in "$CODE"/cluster/slurm/*.sbatch "$CODE"/cluster/env.sh; do bash -n "$f"; done   # syntax of every later job
"$VENV/bin/python" -m py_compile "$CODE"/cluster/*.py
# Parse what rslearn parses: the text after its own ${VAR} substitution, which turns an unset variable into "".
"$VENV/bin/python" - <<'EOF'
import glob, json, os, re, yaml
from rslearn.template_params import substitute_env_vars_in_string
for f in sorted(glob.glob(os.environ["CODE"] + "/cluster/*.yaml")):
    text = open(f).read()
    unset = sorted({v for v in re.findall(r"\$\{([^}]+)\}", text) if not os.environ.get(v)})
    assert not unset, f"{f}: {unset} not set by env.sh"
    yaml.safe_load(substitute_env_vars_in_string(text))
json.load(open(os.environ["CODE"] + "/cluster/config.json"))
print("configs parse")
EOF
# To a file, not | head: under pipefail, head closing the pipe early would fail the job.
"$THESIS_VENV/bin/oe-inferencex" from-olmoearth --help > "$PROJ/checks/from_olmoearth_help.txt"
head -40 "$PROJ/checks/from_olmoearth_help.txt"
du -sh "$VENV" "$THESIS_VENV" "$PROJ/weights" "$HF_HOME" "$UV_CACHE_DIR" 2>/dev/null || true
echo "== setup done"
