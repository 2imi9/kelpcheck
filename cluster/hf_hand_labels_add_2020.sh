#!/bin/bash
# Add the NAIP 2020 hand-label set to the private Hugging Face dataset made by hf_hand_labels_upload.sh, and replace
# its card with docs/hf_hand_labels_card.md. Run on the AICR login node with nohup, after the Mac has sent README.md
# (the card), protocols/prereg_hand_labels_2020.md and naip2020/labels_890fe267af2e5124.csv (all from git) into $S.
# This adds the 2020 chips and key from their home copy, checks the set as the first script did, and uploads only
# what is in $S: nothing already in the dataset is deleted, and the script stops if the dataset is public or already
# has a naip2020/ folder.
set -euo pipefail
REPO=2imi9/kelpcheck-hand-labels
S=$HOME/hf_stage/kelpcheck-hand-labels-2020
K=$HOME/hand_labels_2020_key
PY=/scratch/qi_zim_neu/kelp_thesis/venv_thesis/bin/python
KEY_SHA=190c023ddac702305f7c7fb18c5c603aa55177bf64da195a486ea73cf370aed0  # job 1971941's key.csv
d=naip2020 set=890fe267af2e5124

echo "== $(date -Is) staging"
for f in README.md protocols/prereg_hand_labels_2020.md "$d/labels_$set.csv"; do
  [ -f "$S/$f" ] || { echo "no $S/$f (send it from the Mac first)"; exit 1; }
done
[ ! -e "$S/$d/chips" ] || { echo "$S/$d/chips exists (an earlier try?); stopping"; exit 1; }
mkdir -p "$S/$d/chips"
cp -p "$K"/blind/*.png "$K/blind/index.js" "$S/$d/chips/"
cp -p "$K/key.csv" "$K/quads.csv" "$K/summary.json" "$S/$d/"
echo "$KEY_SHA  $S/$d/key.csv" | sha256sum -c -
got=$(sed -n 's/^window\.SET = "\([0-9a-f]*\)";$/\1/p' "$S/$d/chips/index.js")
ids=$(sed -n 's/^window\.CHIPS = \(.*\);$/\1/p' "$S/$d/chips/index.js" | tr -d '[]" ' | tr ',' ' ')
dig=$(for i in $ids; do cat "$S/$d/chips/$i.png"; done | sha256sum | cut -c1-16)
[ "$got" = "$set" ] && [ "$dig" = "$set" ] || { echo "$d: chip digest $dig, index.js says $got, expected $set"; exit 1; }
n_png=$(ls "$S/$d/chips/"*.png | wc -l)
n_key=$(($(wc -l < "$S/$d/key.csv") - 1)); n_lab=$(($(wc -l < "$S/$d/labels_$set.csv") - 1))
[ "$n_png" = 411 ] && [ "$n_key" = 411 ] && [ "$n_lab" = 411 ] || { echo "$d: $n_png chips, $n_key key rows, $n_lab labels"; exit 1; }
cmp -s <(tail -n +2 "$S/$d/key.csv" | cut -d, -f1 | sort) <(tail -n +2 "$S/$d/labels_$set.csv" | cut -d, -f1 | sort) \
  || { echo "$d: the key and the labels list different chips"; exit 1; }
echo "$d: $n_png chips, set $set, key and labels match; $(find "$S" -type f | wc -l) files, $(du -sh "$S" | cut -f1)"

echo "== $(date -Is) uploading to $REPO (private)"
# As in hf_hand_labels_upload.sh: Python held to IPv4 and Xet off (IPv6 connections hang on the login node).
HF_TOKEN_PATH=$HOME/.cache/huggingface/token HF_HUB_DISABLE_XET=1 "$PY" - "$REPO" "$S" "$d" <<'PY'
import socket
import sys

_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [r for r in _gai(*a, **k) if r[0] == socket.AF_INET] or _gai(*a, **k)

from huggingface_hub import HfApi  # noqa: E402

repo, folder, d = sys.argv[1:4]
api = HfApi()
if not api.dataset_info(repo).private:
    sys.exit(f"{repo} is public; stopping before any upload")
before = api.list_repo_files(repo, repo_type="dataset")
# Only the card may replace a file already in the dataset; everything else staged must be new and belong to this set.
from pathlib import Path  # noqa: E402
staged = sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*") if p.is_file())
allowed = {"README.md", "protocols/prereg_hand_labels_2020.md"}
stray = [f for f in staged if f not in allowed and not f.startswith(d + "/")]
if stray:
    sys.exit(f"staged files outside {d}/ and the card: {stray[:5]}; stopping")
clash = sorted((set(staged) - {"README.md"}) & set(before))
if clash or any(f.startswith(d + "/") for f in before):
    sys.exit(f"{repo} already has {clash[:5] or d + '/'}; stopping")
api.upload_folder(folder_path=folder, repo_id=repo, repo_type="dataset",
                  commit_message="Add the NAIP 2020 set (411 chips) and update the card")
after = api.list_repo_files(repo, repo_type="dataset")
missing = set(before) - set(after)
assert not missing, f"files gone after the upload: {sorted(missing)[:5]}"
info = api.dataset_info(repo, files_metadata=True)
print(f"{repo}: private={info.private}, files {len(before)} -> {len(after)}, "
      f"{sum(f.startswith(d + '/') for f in after)} under {d}/, bytes={sum(s.size or 0 for s in info.siblings)}")
PY
echo "== $(date -Is) done"
