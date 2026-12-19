#!/bin/bash
# Make the private Hugging Face dataset for the benchmark files and upload them with the card. Run on the AICR login
# node with nohup, after the Mac has sent the card (docs/hf_benchmark_card.md, from git) to $S/README.md.
# The 18 data files are linked in from ~/kelp_benchmark, the copy the packaging job wrote. The script stops if the
# dataset already exists, and it never makes anything public.
set -euo pipefail
REPO=2imi9/kelpcheck-benchmark
S=$HOME/hf_stage/kelpcheck-benchmark
D=$HOME/kelp_benchmark
PY=/scratch/qi_zim_neu/kelp_thesis/venv_thesis/bin/python

echo "== $(date -Is) staging"
[ -f "$S/README.md" ] || { echo "no $S/README.md (send it from the Mac first)"; exit 1; }
grep -q '^# KelpCheck benchmark' "$S/README.md" || { echo "$S/README.md is not the benchmark card"; exit 1; }
n=$(find "$D" -maxdepth 1 -type f | wc -l)
[ "$n" = 18 ] || { echo "$D has $n files, expected 18"; exit 1; }
for f in "$D"/*; do ln -f "$f" "$S/$(basename "$f")"; done
have=$(find "$S" -type f | wc -l)
[ "$have" = 19 ] || { echo "staged $have files, expected 19 (a stray file?)"; exit 1; }
echo "staged: $have files, $(du -shL "$S" | cut -f1)"

echo "== $(date -Is) uploading to $REPO"
# Python held to IPv4 and Xet off: IPv6 connections hang on the login node.
HF_TOKEN_PATH=$HOME/.cache/huggingface/token HF_HUB_DISABLE_XET=1 "$PY" - "$REPO" "$S" <<'PY'
import socket
import sys
from pathlib import Path

_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [r for r in _gai(*a, **k) if r[0] == socket.AF_INET] or _gai(*a, **k)

from huggingface_hub import HfApi  # noqa: E402

repo, folder = sys.argv[1:]
api = HfApi()
api.create_repo(repo, repo_type="dataset", private=True, exist_ok=False)
assert api.dataset_info(repo).private, "the new dataset is not private; stopping before any upload"
staged = {p.name: p.stat().st_size for p in Path(folder).iterdir() if p.is_file()}
api.upload_folder(folder_path=folder, repo_id=repo, repo_type="dataset",
                  commit_message="Benchmark files and card")
info = api.dataset_info(repo, files_metadata=True)
there = {s.rfilename: s.size for s in info.siblings if s.rfilename != ".gitattributes"}
bad = sorted(f for f in staged if there.get(f) != staged[f])
assert not bad and set(there) == set(staged), f"files missing or of another size: {bad[:5]}"
print(f"{repo}: private={info.private}, files={len(there)}, bytes={sum(there.values())}")
PY
echo "== $(date -Is) done"
