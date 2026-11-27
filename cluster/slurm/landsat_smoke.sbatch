#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-ls-smoke
#SBATCH -c 8
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Before the full Landsat download: the AWS key works, the WRS-2 index builds, and the landsat layer prepares and
# materializes for six windows (training windows in 2016, 2020 and 2024; prediction windows in 2013, 2015 and 2024).
# Prints the scenes per period, each band's share of 0, the time, and the bytes this node received meanwhile (an
# upper bound on the AWS transfer, which the bucket bills to us as requester). Needs ~/.aws/credentials (mode 600).
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
export DATASET=$PROJ/rsl_landsat AWS_DEFAULT_REGION=us-west-2
print_env
source "$VENV/bin/activate"
test -s "$HOME/.aws/credentials" || { echo "no ~/.aws/credentials"; exit 1; }
[ "$(stat -c %a "$HOME/.aws/credentials")" = 600 ] || { echo "~/.aws/credentials is not mode 600"; exit 1; }
grep -q '"landsat"' "$DATASET/config.json" || { echo "no landsat layer in $DATASET/config.json"; exit 1; }
python - <<'PY'
import boto3
r = boto3.client("s3").list_objects_v2(Bucket="usgs-landsat", MaxKeys=2, RequestPayer="requester",
                                       Prefix="collection02/level-1/standard/oli-tirs/2024/042/036/")
print("AWS key works; first keys:", [o["Key"] for o in r.get("Contents", [])])
PY
rx() { for i in /sys/class/net/*; do [ "${i##*/}" = lo ] || cat "$i/statistics/rx_bytes"; done | awk '{s+=$1} END {print s}'; }
# The first window name in a group matching a pattern (sed reads all input, so no broken pipe under pipefail).
pick() { ls "$DATASET/windows/$1" | { grep -- "$2" || true; } | sed -n 1p; }
SPECS=()
for y in 2016 2020 2024; do SPECS+=("label_q2/$(pick label_q2 "_${y}Q2$")"); done
for y in 2013 2015 2024; do SPECS+=("predict_$y/$(pick predict_$y z11_)"); done
for s in "${SPECS[@]}"; do [ -n "${s#*/}" ] || { echo "no window found for $s"; exit 1; }; done
echo "windows: ${SPECS[*]}"
R="--retry-max-attempts 8 --retry-backoff-seconds 10"
r0=$(rx); t0=$(date +%s)
for s in "${SPECS[@]}"; do
  g=${s%%/*} n=${s#*/}
  rslearn dataset prepare --root "$DATASET" --group "$g" --window "$n" --enabled-layers landsat --workers 1 $R --no-ignore-errors
  rslearn dataset materialize --root "$DATASET" --group "$g" --window "$n" --enabled-layers landsat --workers 1 $R --no-ignore-errors
done
r1=$(rx); t1=$(date +%s)
echo "== 6 windows: $((t1 - t0)) s, node received $(( (r1 - r0) / 1000000 )) MB (upper bound on the AWS transfer)"
python "$CODE/cluster/landsat_smoke.py" "$DATASET" "${SPECS[@]}"
du -sh "$DATASET/cache/landsat"
