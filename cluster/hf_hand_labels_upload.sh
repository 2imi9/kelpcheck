#!/bin/bash
# Upload the three hand-label sets to a private Hugging Face dataset; the card is docs/hf_hand_labels_card.md.
# Run on the AICR login node with nohup, after the Mac has sent README.md (the card), protocols/, tools/label.html and
# the three label files (from git) into $S. This adds the chips and keys from AICR, checks each set, then uploads.
set -euo pipefail
REPO=2imi9/kelpcheck-hand-labels
S=$HOME/hf_stage/kelpcheck-hand-labels
R=/scratch/qi_zim_neu/kelp_thesis/results
PY=/scratch/qi_zim_neu/kelp_thesis/venv_thesis/bin/python

add() {  # set folder, blind chips folder, key folder, extra key files
  local d=$1 blind=$2 key=$3; shift 3
  mkdir -p "$S/$d/chips"
  cp -p "$blind"/*.png "$blind/index.js" "$S/$d/chips/"
  cp -p "$key/key.csv" "$S/$d/"
  local f; for f in "$@"; do cp -p "$key/$f" "$S/$d/"; done
  local set ids dig n_png n_key n_lab
  set=$(sed -n 's/^window\.SET = "\([0-9a-f]*\)";$/\1/p' "$S/$d/chips/index.js")
  ids=$(sed -n 's/^window\.CHIPS = \(.*\);$/\1/p' "$S/$d/chips/index.js" | tr -d '[]" ' | tr ',' ' ')
  dig=$(for i in $ids; do cat "$S/$d/chips/$i.png"; done | sha256sum | cut -c1-16)
  [ -n "$set" ] && [ "$dig" = "$set" ] || { echo "$d: chip digest $dig, index.js says $set"; exit 1; }
  [ -f "$S/$d/labels_$set.csv" ] || { echo "$d: no labels_$set.csv"; exit 1; }
  n_png=$(ls "$S/$d/chips/"*.png | wc -l)
  n_key=$(($(wc -l < "$S/$d/key.csv") - 1)); n_lab=$(($(wc -l < "$S/$d/labels_$set.csv") - 1))
  [ "$n_png" = "$n_key" ] && [ "$n_key" = "$n_lab" ] || { echo "$d: $n_png chips, $n_key key rows, $n_lab labels"; exit 1; }
  cmp -s <(tail -n +2 "$S/$d/key.csv" | cut -d, -f1 | sort) <(tail -n +2 "$S/$d/labels_$set.csv" | cut -d, -f1 | sort) \
    || { echo "$d: the key and the labels list different chips"; exit 1; }
  echo "$d: $n_png chips, set $set, key and labels match"
}

echo "== $(date -Is) staging"
for f in README.md tools/label.html naip2024_first/labels_830c1342a72bfe59.csv naip2024_census/labels_94231a9bf0fdcbbb.csv \
         naip2022/labels_7e6cda86e4f79144.csv; do
  [ -f "$S/$f" ] || { echo "no $S/$f (send it from the Mac first)"; exit 1; }
done
add naip2024_first "$R/hand_labels_2024/blind" "$HOME/hand_labels_2024_key"
add naip2024_census "$R/hand_labels_2024_census/blind" "$HOME/hand_labels_2024_census_key"
add naip2022 "$R/hand_labels_2022/blind" "$HOME/hand_labels_2022_key" quads.csv summary.json
echo "$(find "$S" -type f | wc -l) files, $(du -sh "$S" | cut -f1)"

echo "== $(date -Is) uploading to $REPO (private)"
# The login node resolves huggingface.co to IPv6 first, and IPv6 connections hang there (SYN-SENT, no timeout; the
# first try on 2026-11-28 stopped this way), so Python is held to IPv4 and Xet (its own Rust networking) is off: the
# files go by plain LFS through Python.
HF_TOKEN_PATH=$HOME/.cache/huggingface/token HF_HUB_DISABLE_XET=1 "$PY" - "$REPO" "$S" <<'PY'
import socket
import sys

_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [r for r in _gai(*a, **k) if r[0] == socket.AF_INET] or _gai(*a, **k)

from huggingface_hub import HfApi  # noqa: E402

repo, folder = sys.argv[1], sys.argv[2]
api = HfApi()
if api.repo_exists(repo, repo_type="dataset"):
    files = api.list_repo_files(repo, repo_type="dataset")
    if not api.dataset_info(repo).private or set(files) - {".gitattributes"}:
        sys.exit(f"{repo} already exists with files {files[:5]} or is public; stopping")
    print(f"{repo} exists, private and empty (left by an earlier try); uploading into it")
else:
    api.create_repo(repo, repo_type="dataset", private=True)
if not api.dataset_info(repo).private:
    sys.exit(f"{repo} was created public; stopping before any upload")
api.upload_folder(folder_path=folder, repo_id=repo, repo_type="dataset",
                  commit_message="Three hand-label sets on NAIP: 2024 first, 2024 census, 2022")
info = api.dataset_info(repo, files_metadata=True)
print(f"{repo}: private={info.private}, files={len(info.siblings)}, "
      f"bytes={sum(s.size or 0 for s in info.siblings)}")
PY
echo "== $(date -Is) done"
