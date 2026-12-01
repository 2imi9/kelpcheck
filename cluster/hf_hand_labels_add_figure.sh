#!/bin/bash
# Add the example figure (docs/figures/hand_label_examples.png) to the private Hugging Face dataset and replace its card
# with docs/hf_hand_labels_card.md. Run on the AICR login node after the Mac has sent README.md (the card) and
# figures/hand_label_examples.png into $S. Uploads only those two files: nothing in the dataset is deleted, and the
# script stops if the dataset is public. Then it reads both files back from the Hub and compares them with $S.
set -euo pipefail
REPO=2imi9/kelpcheck-hand-labels
S=$HOME/hf_stage/kelpcheck-hand-labels-figure
PY=/scratch/qi_zim_neu/kelp_thesis/venv_thesis/bin/python
[ -f "$S/README.md" ] && [ -f "$S/figures/hand_label_examples.png" ] || { echo "stage files missing in $S"; exit 1; }
[ "$(find "$S" -type f | wc -l)" = 2 ] || { echo "files other than the two in $S:"; find "$S" -type f; exit 1; }
grep -q "(figures/hand_label_examples.png)" "$S/README.md" || { echo "the card does not show the figure"; exit 1; }
echo "== $(date -Is) uploading to $REPO (private)"
# As in hf_hand_labels_upload.sh: Python held to IPv4 and Xet off (IPv6 connections hang on the login node).
HF_TOKEN_PATH=$HOME/.cache/huggingface/token HF_HUB_DISABLE_XET=1 "$PY" - "$REPO" "$S" <<'PY'
import hashlib
import socket
import sys

_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [r for r in _gai(*a, **k) if r[0] == socket.AF_INET] or _gai(*a, **k)
from huggingface_hub import HfApi, hf_hub_download  # noqa: E402

repo, folder = sys.argv[1:]
api = HfApi()
if not api.dataset_info(repo).private:
    sys.exit(f"{repo} is public; stopping before any upload")
before = set(api.list_repo_files(repo, repo_type="dataset"))
api.upload_folder(folder_path=folder, repo_id=repo, repo_type="dataset",
                  commit_message="Example figure: one chip per class, with its labeled cell")
after = set(api.list_repo_files(repo, repo_type="dataset"))
missing = before - after
assert not missing, f"files gone after the upload: {sorted(missing)[:5]}"
for f in ("README.md", "figures/hand_label_examples.png"):
    got = hf_hub_download(repo, f, repo_type="dataset", force_download=True)
    same = hashlib.sha256(open(got, "rb").read()).digest() == hashlib.sha256(open(f"{folder}/{f}", "rb").read()).digest()
    print(f"{f}: on the Hub, same bytes as staged: {same}")
    assert same, f"{f} differs on the Hub"
print(f"{len(after)} files in {repo} ({len(after - before)} new); private: {api.dataset_info(repo).private}")
PY
echo "== $(date -Is) done"
