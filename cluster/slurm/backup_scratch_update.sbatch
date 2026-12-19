#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-backup-update
#SBATCH -c 2
#SBATCH --mem=4G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Brings the /home copy of scratch (made by 29_backup_scratch.sbatch, job 1756749) up to date: new and changed files
# under the same folders, plus check_package. Nothing is deleted on either side; a file that changed on scratch since
# the copy replaces its old copy, which is kept as <name>.pre-<date of the run> (first run 2026-11-27; a later run
# uses its own date, so no earlier kept copy is overwritten). Rebuildable folders (uv-cache, the venvs,
# hf, tmp, stage, lean) are left out, as before. CPU only, no network.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
DEST=$HOME/kelp_scratch_backup_2026-11-12
SUF=.pre-$(date +%F)
KEEP="README.md configs pyhooks outputs studio_upload inputs data ix maps weights results checks rsl_dataset runs check_package"
# SKIP_CKPT=1 leaves model checkpoints (*.ckpt) out: on 2026-12-19 the 102 new ones were 48.7 GB and the home quota had
# 17.5 GB free. They can be made again by rerunning the training jobs.
EX=()
[ "${SKIP_CKPT:-0}" = 1 ] && EX=(--exclude="*.ckpt")
[ -d "$DEST" ] || { echo "no $DEST; stopping"; exit 1; }
free_kb=$(df -Pk "$HOME" | awk 'NR == 2 { print $4 }')
[ "$free_kb" -gt $((5 * 1024 * 1024)) ] || { echo "under 5 GB free on the /home filesystem; stopping"; exit 1; }
echo "== $(date -Is) job ${SLURM_JOB_ID:-none} on $(hostname)"
for d in $KEEP; do
  [ -e "$PROJ/$d" ] || { echo "$d: not on scratch (purged?); its copy in $DEST is kept as it is"; continue; }
  echo "######## $(date -Is) $d"
  log=$TMPDIR/backup_update_$d.txt
  rsync -a ${EX[@]+"${EX[@]}"} --backup --suffix="$SUF" --itemize-changes "$PROJ/$d" "$DEST/" > "$log"
  echo "$d: $( { grep -v '/$' "$log" || true; } | wc -l) files copied or updated"
  { grep -v '/$' "$log" || true; } | sed -n 1,10p
  out=$(rsync -a ${EX[@]+"${EX[@]}"} --dry-run --itemize-changes "$PROJ/$d" "$DEST/")  # what still differs: should be nothing
  left=$(printf '%s\n' "$out" | { grep -v -e '/$' -e '^$' || true; } | wc -l)
  [ "$left" = 0 ] || { echo "$d: $left files still differ after the copy; stopping"; exit 1; }
done
echo "== $(date -Is) done"
du -sh "$DEST"
df -h "$HOME" | tail -1
