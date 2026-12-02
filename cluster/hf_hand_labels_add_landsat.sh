#!/bin/bash
# Add the three Landsat-on-NAIP hand-label sets (P 2024, Q 2022, R 2020; protocols/exploratory/exploratory_landsat_naip.md)
# to the Hugging Face dataset, and replace its card with docs/hf_hand_labels_card.md. Run on the AICR login node with
# nohup, after the Mac has sent into $S, all from git once the card is committed: README.md (the card),
# protocols/exploratory_landsat_naip.md and naip<year>_landsat/labels_<set>.csv for the three sets.
# This adds each set's chips, key and summary.json from their home copy, checks that copy against the chip job's own
# output, checks each set as the earlier scripts did, and uploads only what is in $S: nothing already in the dataset is
# deleted, and the script stops if the dataset already has the protocol or any of the three folders. The dataset is
# public, so every file is public as soon as the upload ends.
set -euo pipefail
REPO=2imi9/kelpcheck-hand-labels
S=$HOME/hf_stage/kelpcheck-hand-labels-landsat
K=$HOME/landsat_naip_key                                      # home copy: <year>/key.csv, summary.json, blind/
J=/scratch/qi_zim_neu/kelp_thesis/results/landsat_naip_chips  # the chip job's output: <year>/key/, <year>/blind/
PY=/scratch/qi_zim_neu/kelp_thesis/venv_thesis/bin/python
P=protocols/exploratory_landsat_naip.md
# year:folder:set:chips, the set being the id in each committed label file's name
SETS="2024:naip2024_landsat:e3f9bdb83eca5a4c:95 2022:naip2022_landsat:3351189644ea1cbd:73 2020:naip2020_landsat:4bda7310e4ff0659:81"
DIRS=$(for s in $SETS; do echo "$s" | cut -d: -f2; done)

echo "== $(date -Is) checking"
for f in README.md "$P"; do
  [ -f "$S/$f" ] || { echo "no $S/$f (send it from the Mac first)"; exit 1; }
done
grep -q '^# Exploratory: the Landsat runs on NAIP' "$S/$P" || { echo "$S/$P is not the Landsat-on-NAIP plan"; exit 1; }
want=2  # files to upload: the card, the protocol, and per set its PNGs, index.js, key.csv, summary.json and labels
for s in $SETS; do
  IFS=: read -r year d set n <<< "$s"
  want=$((want + n + 4))
  [ -f "$S/$d/labels_$set.csv" ] || { echo "no $S/$d/labels_$set.csv (send it from the Mac first)"; exit 1; }
  grep -qF "$d/labels_$set.csv" "$S/README.md" || { echo "the card does not list $d (not the new card?)"; exit 1; }
  [ ! -e "$S/$d/chips" ] || { echo "$S/$d/chips exists (an earlier try?); stopping"; exit 1; }
  # No hash of the key was written down, so the home copy must equal the chip job's own files.
  cmp -s "$K/$year/key.csv" "$J/$year/key/key.csv" && cmp -s "$K/$year/summary.json" "$J/$year/key/summary.json" \
    && cmp -s "$K/$year/blind/index.js" "$J/$year/blind/index.js" \
    || { echo "$d: the home key.csv, summary.json or index.js differs from the chip job's (or one is missing)"; exit 1; }
done

echo "== $(date -Is) staging"
for s in $SETS; do
  IFS=: read -r year d set n <<< "$s"
  mkdir -p "$S/$d/chips"
  cp -p "$K/$year"/blind/*.png "$K/$year/blind/index.js" "$S/$d/chips/"
  cp -p "$K/$year/key.csv" "$K/$year/summary.json" "$S/$d/"
  got=$(sed -n 's/^window\.SET = "\([0-9a-f]*\)";$/\1/p' "$S/$d/chips/index.js")
  ids=$(sed -n 's/^window\.CHIPS = \(.*\);$/\1/p' "$S/$d/chips/index.js" | tr -d '[]" ' | tr ',' ' ')
  dig=$(for i in $ids; do cat "$S/$d/chips/$i.png"; done | sha256sum | cut -c1-16)
  [ "$got" = "$set" ] && [ "$dig" = "$set" ] || { echo "$d: chip digest $dig, index.js says $got, expected $set"; exit 1; }
  n_png=$(ls "$S/$d/chips/"*.png | wc -l)
  n_key=$(($(wc -l < "$S/$d/key.csv") - 1)); n_lab=$(($(wc -l < "$S/$d/labels_$set.csv") - 1))
  [ "$n_png" = "$n" ] && [ "$n_key" = "$n" ] && [ "$n_lab" = "$n" ] || { echo "$d: $n_png chips, $n_key key rows, $n_lab labels"; exit 1; }
  cmp -s <(tail -n +2 "$S/$d/key.csv" | cut -d, -f1 | sort) <(tail -n +2 "$S/$d/labels_$set.csv" | cut -d, -f1 | sort) \
    || { echo "$d: the key and the labels list different chips"; exit 1; }
  echo "$d: $n_png chips, set $set, key and labels match"
done
have=$(find "$S" -type f | wc -l)
[ "$have" = "$want" ] || { echo "staged $have files, expected $want (a stray file such as ._* or .DS_Store?)"; exit 1; }
echo "staged: $have files, $(du -sh "$S" | cut -f1)"

echo "== $(date -Is) uploading to $REPO"
# As in hf_hand_labels_upload.sh: Python held to IPv4 and Xet off (IPv6 connections hang on the login node).
# shellcheck disable=SC2086  # DIRS splits into the three folder names
HF_TOKEN_PATH=$HOME/.cache/huggingface/token HF_HUB_DISABLE_XET=1 "$PY" - "$REPO" "$S" "$P" $DIRS <<'PY'
import socket
import sys
from pathlib import Path

_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [r for r in _gai(*a, **k) if r[0] == socket.AF_INET] or _gai(*a, **k)

from huggingface_hub import HfApi  # noqa: E402

repo, folder, proto, *dirs = sys.argv[1:]
api = HfApi()
print(f"{repo}: private={api.dataset_info(repo).private}")
before = api.list_repo_files(repo, repo_type="dataset")
# Only the card may replace a file already in the dataset; everything else staged must be new and belong to these sets.
staged = sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*") if p.is_file())
stray = [f for f in staged if f not in {"README.md", proto} and not f.startswith(tuple(d + "/" for d in dirs))]
if stray:
    sys.exit(f"staged files outside {dirs}, the card and the protocol: {stray[:5]}; stopping")
there = sorted((set(staged) - {"README.md"}) & set(before))
there += [d + "/" for d in dirs if any(f.startswith(d + "/") for f in before)]
if there:
    sys.exit(f"{repo} already has {there[:5]}; stopping")
api.upload_folder(folder_path=folder, repo_id=repo, repo_type="dataset",
                  commit_message="Add the Landsat-on-NAIP sets P, Q and R (249 chips) and update the card")
after = api.list_repo_files(repo, repo_type="dataset")
missing = set(before) - set(after)
assert not missing, f"files gone after the upload: {sorted(missing)[:5]}"
absent = set(staged) - set(after)
assert not absent, f"staged files not in the dataset after the upload: {sorted(absent)[:5]}"
info = api.dataset_info(repo, files_metadata=True)
print(f"{repo}: private={info.private}, files {len(before)} -> {len(after)}, "
      + ", ".join(f"{sum(f.startswith(d + '/') for f in after)} under {d}/" for d in dirs)
      + f", bytes={sum(s.size or 0 for s in info.siblings)}")
PY
echo "== $(date -Is) done"
