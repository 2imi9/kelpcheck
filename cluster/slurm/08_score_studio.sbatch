#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-score-studio
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Score Studio prediction downloads against Kelpwatch: the top-k 1 reruns that avoid Studio's band-4-as-alpha export
# bug. One ZIP:YEAR argument per download, e.g.
#   sbatch 08_score_studio.sbatch "$PROJ/inputs/studio_k1/<2024 download>.zip:2024" "$PROJ/inputs/studio_k1/<2026>.zip:2026"
# Scripts 08 to 11 as in README.md, under the model tag $STUDIO_NAME (default tiny_q2_p4_k1), so the earlier top-k 2
# results (tag tiny_q2_p4) are left as they were.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
NAME=${STUDIO_NAME:-tiny_q2_p4_k1}
[ $# -gt 0 ] || { echo "usage: sbatch 08_score_studio.sbatch ZIP:YEAR ..."; exit 1; }
for a in "$@"; do  # every download is checked before any scoring
  [ -f "${a%:*}" ] || { echo "missing ${a%:*}"; exit 1; }
  [[ "${a##*:}" =~ ^20[0-9][0-9]$ ]] || { echo "no year after the last colon in $a"; exit 1; }
done
cd "$CODE"
for a in "$@"; do
  Z=${a%:*} Y=${a##*:} TAG=${NAME}_${a##*:}Q2
  echo "== $Y: $Z"
  "$THESIS_VENV/bin/python" scripts/08_score_predictions.py inspect "$Z"   # band count: top-k 1 should give 2
  "$THESIS_VENV/bin/python" scripts/08_score_predictions.py score "$Z" --year "$Y" --name "$NAME" --prob confidence
  "$THESIS_VENV/bin/python" scripts/09_review_list.py "$TAG"
  "$THESIS_VENV/bin/python" scripts/10_studio_to_prob.py "$Z" --year "$Y" --name "$NAME"
  "$THESIS_VENV/bin/python" scripts/11_inferencex.py "$TAG"
done
# Everything worth keeping in one folder, so one rsync (one Duo push) brings it back.
R=$PROJ/results/studio_$NAME; mkdir -p "$R"/{outputs,predictions}
rsync -a "$CODE"/outputs/*"$NAME"* "$CODE"/outputs/figures/*"$NAME"* "$R/outputs/" 2>/dev/null || true
rsync -a "$CODE"/data/processed/predictions/"$NAME"_* "$R/predictions/"
du -sh "$R"
