#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-backup
#SBATCH -c 2
#SBATCH --mem=4G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Scratch deletes files untouched for 30 days; /home is not purged. This copies to /home everything under $PROJ that a
# purge would lose, except what can be rebuilt (uv-cache, the venvs, hf, tmp, stage). Copies only: nothing on scratch
# is changed or deleted. CPU only, no network. `CHECK_ONLY=1 bash cluster/slurm/29_backup_scratch.sbatch` runs the
# checks alone (shell only), before sbatch.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
DEST=$HOME/kelp_scratch_backup_2026-11-12
KEEP="README.md configs pyhooks outputs studio_upload inputs data ix maps weights results checks rsl_dataset runs"
[ ! -e "$DEST" ] || { echo "$DEST exists; stopping"; exit 1; }
for d in $KEEP; do
  [ -e "$PROJ/$d" ] || { echo "missing $PROJ/$d; stopping"; exit 1; }
done
free_kb=$(df -Pk "$HOME" | awk 'NR == 2 { print $4 }')
[ "$free_kb" -gt $((40 * 1024 * 1024)) ] || { echo "under 40 GB free on the /home filesystem; stopping"; exit 1; }
if [ "${CHECK_ONLY:-0}" = 1 ]; then echo "checks passed"; exit 0; fi

count() { find "$1" -type f -printf '%s\n' | awk '{ n++; s += $1 } END { print n + 0, s + 0 }'; }
echo "== $(date -Is) job ${SLURM_JOB_ID:-none} on $(hostname)"
mkdir "$DEST"
for d in $KEEP; do
  echo "######## $(date -Is) $d"
  cp -a "$PROJ/$d" "$DEST/"
  src=$(count "$PROJ/$d") dst=$(count "$DEST/$d")
  echo "$d: files and bytes on scratch $src, in the copy $dst"
  [ "$src" = "$dst" ] || { echo "$d: the copy differs from scratch; stopping"; exit 1; }
done
echo "== $(date -Is) done"
du -sh "$DEST"
df -h "$HOME" | tail -1
