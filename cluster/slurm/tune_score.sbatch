#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-tune-score
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:30:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Scores one round of the search in protocols/model_size/prereg_model_size_tuned.md; submit with
# --dependency=afterany on that round's fit jobs. CPU only, no network. From the submit line: ROUND (1 or 2), FIT_JOBS
# (every search fit job so far, round 1's in round 2 too, reruns included) and, if any run failed twice, FAILED_TWICE
# (its names). Both are colon-separated, since sbatch's --export splits at commas:
#   sbatch -d afterany:<array job> --export=ALL,ROUND=1,FIT_JOBS=<array job>[:<rerun job>...] cluster/slurm/tune_score.sbatch
# python -m kelp tune reads only the fit logs and the runs' configs, and stops if a scored fit's job is missing from the
# listing; it writes outputs/tune/round<ROUND> (with a copy of every log it read), then copied to
# $PROJ/results/tune_round<ROUND> with the sacct listing it counted.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
: "${ROUND:?set ROUND}" "${FIT_JOBS:?set FIT_JOBS}"
cd "$CODE"
O=outputs/tune/round$ROUND R=$PROJ/results/tune_round$ROUND T=$PROJ/results/tune_round$ROUND.partial
if [ -e "$O" ] || [ -e "$R" ] || [ -e "$T" ]; then echo "$O, $R or $T exists; stopping"; exit 1; fi
"$THESIS_VENV/bin/python" -m pytest -q tests/test_tune.py tests/test_package.py

L=$TMPDIR/tune_sacct_$SLURM_JOB_ID.txt
sacct -X -n -P -j "${FIT_JOBS//:/,}" -o JobID,JobName,State,ElapsedRaw,NodeList > "$L"; cat "$L"
echo "######## $(date -Is) python -m kelp tune --round $ROUND"
"$THESIS_VENV/bin/python" -m kelp tune --round "$ROUND" --runs "$MANAGEMENT_DIR/$PROJECT_NAME" --configs "$PROJ/configs" \
  --sacct "$L" ${FAILED_TWICE:+--failed-twice ${FAILED_TWICE//:/ }}
# Copied to a folder of its own first, renamed only when the copy is complete.
mkdir "$T"
cp -r "$O/." "$T/"; cp "$L" "$T/sacct.txt"
mv "$T" "$R"
echo "== $(date -Is) done"; ls -la "$R"
