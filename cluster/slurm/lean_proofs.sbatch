#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-lean
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Check the Lean proofs in proofs/ (proofs/README.md). The first run installs elan (the Lean installer), Lean v4.19.0
# and Mathlib v4.19.0 with its prebuilt files under $PROJ/lean (network: GitHub and Mathlib's file cache, about 6 GB
# on disk). Later runs reuse them. CPU only.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"; print_env
L=$PROJ/lean
export ELAN_HOME=$L/elan PATH=$L/elan/bin:$PATH
export XDG_CACHE_HOME=$L/cache  # Mathlib's file cache, and the curl it downloads, stay on scratch
# That curl cannot find AICR's certificates by itself (job 1926144 failed on every download without this).
export CURL_CA_BUNDLE=/etc/pki/tls/certs/ca-bundle.crt SSL_CERT_FILE=/etc/pki/tls/certs/ca-bundle.crt
# Lean's files keep their 2025 release dates, so the scratch purge (files over 30 days old) removes them; a later run
# then needs elan to fetch Lean again and Mathlib's cache to fetch its files again.
mkdir -p "$L"
if [ ! -x "$ELAN_HOME/bin/elan" ]; then
  echo "######## $(date -Is) install elan"
  curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o "$L/elan-init.sh"
  sh "$L/elan-init.sh" -y --no-modify-path --default-toolchain none
fi
W=$L/kelp_proofs  # a working copy; the Mathlib checkout and build files stay here between runs
mkdir -p "$W/KelpProofs"
cp "$CODE"/proofs/lean-toolchain "$CODE"/proofs/lakefile.toml "$CODE"/proofs/KelpProofs.lean "$W/"
cp "$CODE"/proofs/KelpProofs/*.lean "$W/KelpProofs/"
cd "$W"
if [ ! -d .lake/packages/mathlib ]; then
  echo "######## $(date -Is) get Mathlib"
  lake update
fi
echo "######## $(date -Is) get Mathlib's prebuilt files"
lake exe cache get
echo "######## $(date -Is) build"
set +e
lake build > build.log 2>&1
status=$?
set -e
cat build.log
echo "== lake build exit status: $status"
echo "== uses of sorry: $(grep -c "declaration uses 'sorry'" build.log || true)"
echo "== $(date -Is) done"
exit $status
