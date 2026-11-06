# Sourced by every job in cluster/slurm/. AICR, account p2026_0089_neu (docs/AICR_USER_GUIDE.md on the Mac).
# Code lives in ~/kelp_thesis (backed up); everything else lives on scratch, which purges files untouched for 30 days.
export ACCOUNT=p2026_0089_neu
export CODE=$HOME/kelp_thesis
export PROJ=/scratch/qi_zim_neu/kelp_thesis
export INPUTS=$PROJ/inputs                       # Studio downloads and checkpoint (copied from stage/ by 00_setup)
export VENV=$PROJ/venv_rsl                       # torch + rslearn + olmoearth-pretrain-minimal
export THESIS_VENV=$PROJ/venv_thesis             # this project: scoring scripts, olmoearth-inferencex
export DATASET=${DATASET:-$PROJ/rsl_dataset}     # rslearn dataset: windows, Sentinel-2, labels, predictions
export MANAGEMENT_DIR=$PROJ/runs PROJECT_NAME=kelp_q2
export RUN_NAME=${RUN_NAME:-oe13_base_p4}
export MODEL_YAML=${MODEL_YAML:-$CODE/cluster/model_v13.yaml}
export OUTPUT_LAYER=${OUTPUT_LAYER:-out_oe13_base}
export OE_WEIGHTS=$PROJ/weights/OlmoEarth-v1_3-Base
export OE_V13_REVISION=9e9e918a369701c105dde7ef56789b0ff1d47f50
export PREDICT_GROUP=${PREDICT_GROUP:-predict_2024}
export YEARS=${YEARS:-"2016 2017 2018 2019 2020 2021 2022 2023 2024 2025 2026"}
export HF_HOME=$PROJ/hf UV_CACHE_DIR=$PROJ/uv-cache PIP_CACHE_DIR=$PROJ/pip-cache TRITON_CACHE_DIR=$PROJ/triton
export TMPDIR=$PROJ/tmp                          # short on purpose: a long TMPDIR breaks AF_UNIX sockets
export UV_PROJECT_ENVIRONMENT=$THESIS_VENV
export PYTHONPATH=$CODE/cluster${PYTHONPATH:+:$PYTHONPATH}   # model_studio.yaml imports time_order
export PATH=$HOME/.local/bin:$PATH
export WANDB_MODE=offline PYTHONUNBUFFERED=1
mkdir -p "$TMPDIR" "$HF_HOME" "$UV_CACHE_DIR"

# Print what this job runs with, so every number can be traced to its software.
print_env() {
  echo "== $(date -Is) job ${SLURM_JOB_ID:-none} on $(hostname), run $RUN_NAME"
  command -v nvidia-smi >/dev/null && nvidia-smi -L || true
  [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import importlib.metadata as m, torch; print('torch', torch.__version__, 'cuda', torch.version.cuda, '| rslearn', m.version('rslearn'), '| minimal', m.version('olmoearth-pretrain-minimal'), '| lightning', m.version('lightning'), '| jsonargparse', m.version('jsonargparse'))" || true
  df -h "$PROJ" | tail -1; quota -s 2>/dev/null | tail -1 || true
}
