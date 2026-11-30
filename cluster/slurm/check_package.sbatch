#!/bin/bash
#SBATCH -A p2026_0089_neu
#SBATCH -p cpu
#SBATCH -J kt-pkgcheck
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -o /home/qi_zim_neu/kelp_thesis/slurm/%x-%j.out
# Checks the restructured kelp package (git branch restructure) before it replaces the numbered scripts: the tests,
# an import of every command's module, and a rerun of seven steps from saved inputs, whose outputs must equal the
# archived ones byte for byte (results.json files: equal once their input paths are set aside). It runs in its own
# copy of the code, $CHK/code, sent by tar before sbatch, so nothing in ~/kelp_thesis, data/ or results/ is written.
# CPU only, no network. `CHECK_ONLY=1 bash cluster/slurm/check_package.sbatch` runs the input checks alone.
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh"
CHK=$PROJ/check_package
CODE2=$CHK/code
W=$CHK/work
KEEP=$HOME/kelp_inputs_2024
KEYDIR=$HOME/hand_labels_2024_key
HL=$PROJ/results/hand_labels_2024
SK=$PROJ/results/skema_2024
L=hand_labels/labels_830c1342a72bfe59.csv
TAGS="skema_s2only skema_s2only_clear"
[ -d "$CODE2/kelp" ] && [ -f "$CODE2/$L" ] || { echo "no code in $CODE2: send it first"; exit 1; }
[ ! -e "$W" ] || { echo "$W exists; stopping"; exit 1; }
for x in python pytest oe-inferencex; do
  [ -x "$THESIS_VENV/bin/$x" ] || { echo "no $THESIS_VENV/bin/$x"; exit 1; }
done
( cd "$KEEP" && sha256sum --strict --quiet -c SHA256SUMS )
# The inputs and notes the steps hash into their results, and the archived references they are compared with.
sha256sum --strict -c - <<EOF
b02811706e26981aef67696eee4adaa104c689b0fa760a5c7d3568a5206f3d8f  $CODE2/$L
05abb40338c23f17261b98b2ce8a40cfbf25bf922bed5dd5ccd7331eda245994  $CODE2/protocols/exploratory/exploratory_naip_confidence_2024.md
ab53e3ddf99ba5c415002b6aabaed8160d09ece12c36c652a472d920e9e30496  $CODE2/protocols/exploratory/exploratory_skema_2024.md
e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490  $CODE2/protocols/hand_labels/prereg_hand_labels_2024.md
8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c  $CODE2/protocols/hand_labels/prereg_hand_labels_2024_amendment1.md
7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5  $CODE2/protocols/hand_labels/prereg_hand_labels_2024_amendment2.md
5affc5b50cb3ff87e410946c4a049f2626e8686df3a70381c3a7ef037684a5b3  $CODE2/protocols/hand_labels/prereg_hand_labels_2024_amendment3.md
b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94  $KEYDIR/key.csv
abdc53425a27f8a201bfe0a8b76c3f42db5dc17d141d7840b0b5c92d37ed4525  $HL/estimate/pairs_labeled.csv
4d37dfffc86ac23716fa3351b1cbaa171225a3063d12a2789969b6476e2b3434  $HL/confidence/results.json
5b1e0d26cb035f6337d1a163d7d916a8d814d761938c85642fa9a9bfd25eeb03  $HL/estimate/results.json
1d4b8c8fb2f7210f84538cc46f132b12ff30351861f48be165fa4f4ed96c9c3f  $HL/estimate/pairs_labeled_estimate.json
1091605158300ce034d3de532357ac563f6bc96fa6f86eea923ac410a642fcd1  $SK/compare/results.json
EOF
# The key's sidecar names the maps on scratch, so they must be there too (oe-inferencex estimate may open them).
for f in "$KEYDIR"/{pairs.csv,pairs.json,olmoearth_2024Q2.tif,kelpwatch_2024Q2.tif} "$HL/blind/index.js" \
         "$HL"/key/{olmoearth,kelpwatch}_2024Q2.tif \
         "$SK"/maps/skema_s2only/kelp_3261{0,1}.tif "$SK"/maps/skema_s2only_clear/kelp_3261{0,1}.tif; do
  [ -s "$f" ] || { echo "missing $f; stopping"; exit 1; }
done
# The stored bands index-baseline reads: one file per window and period.
for G in sentinel2_l2a sentinel2_l2a.1 sentinel2_l2a.2; do
  n=$(ls "$DATASET"/windows/predict_2024/*/layers/$G/*/geotiff.tif | wc -l)
  [ "$n" = 153 ] || { echo "$n stored files for $G, not 153; stopping"; exit 1; }
done
if [ "${CHECK_ONLY:-0}" = 1 ]; then echo "checks passed"; exit 0; fi

print_env
PY=$THESIS_VENV/bin/python
mkdir -p "$W"
cd "$CODE2"
mkdir -p data/processed/predictions outputs
for n in ts_base_0 ts_base_1 ts_base_2 ts_base_3 ts_base_4 tiny_q2_p4_fix; do
  cp -p "$KEEP/predictions/${n}_2024Q2_cells.csv" data/processed/predictions/
done
cp -p "$KEEP/labels_cells.nc" data/processed/
mkdir -p "$W/hl/key" "$W/hl/estimate" "$W/he/key"
cp -p "$KEYDIR/key.csv" "$W/hl/key/"
cp -p "$HL/estimate/pairs_labeled.csv" "$W/hl/estimate/"
cp -p "$KEYDIR"/{key.csv,pairs.csv,pairs.json,olmoearth_2024Q2.tif,kelpwatch_2024Q2.tif} "$W/he/key/"
ln -s "$HL/blind" "$W/he/blind"   # read only: the estimate step reads index.js and the PNGs

bad=0
step() {  # run one step; a failure is counted, and the job goes on to the next one
  echo "######## $(date -Is) $*"
  "$@" || { echo "FAILED (exit $?): $*"; bad=1; }
}
step "$PY" -m pytest -q tests
step "$PY" -m kelp
step "$PY" -c "import importlib; from kelp.cli import COMMANDS; [importlib.import_module(m).main for m, _, _ in COMMANDS.values()]; print(len(COMMANDS), 'commands import')"
step "$PY" -m kelp index-baseline --dataset "$DATASET"
step "$PY" -m kelp index-confidence
for T in $TAGS; do
  step "$PY" -m kelp score "$SK/maps/$T" --year 2024 --name "$T" --prob kelp --prob-band 2 --prob-scale 1 --prob-offset 0
done
step "$PY" -m kelp naip-confidence --dir "$W/hl" --labels "$L"
step "$PY" -m kelp skema-compare --key "$KEYDIR/key.csv" --labels "$L" --out "$W/compare"
step "$PY" -m kelp handlabel-estimate --dir "$W/he" --labels "$L"

echo "######## $(date -Is) outputs against the archived ones"
P=data/processed/predictions
while read -r want f; do
  if [ -f "$f" ] && [ "$(sha256sum "$f" | cut -d' ' -f1)" = "$want" ]; then echo "MATCH   $f"; else echo "DIFFER  $f"; bad=1; fi
done <<EOF
7b1cdad98414184253db1dfee4cca1791f567bfb98c162e7b61559b834a91935 outputs/index_baseline_2024Q2.csv
5f523d18ecfbf9db5d26b02fa8d1703a74a46947013fe34d3d21ff9ed14b2c4b outputs/index_confidence_2024Q2.csv
3b029e41533b00d6573389bce5546c91e52852ca79bdf3239f375a6b1d9f57dd $P/index_kd_2024Q2_cells.csv
726c38e7f3d7951d1e26f1af7b05699d38f0b24ed6999b07ae7e249c58cfa321 $P/index_ndvi_2024Q2_cells.csv
c3a5c337621061fb0596e5794cd3a7a25e36bd1e6b2b29579913bd222e224a96 $P/skema_s2only_2024Q2_cells.csv
9a2301b3519f5a01fb42576c7d1fef7c0eef3f6938e24145714600893f35b3b5 $P/skema_s2only_clear_2024Q2_cells.csv
a98570b715c30c0a568c92b2a3a0b608dbe06d6e9d535a759ba950e1cffc0e36 outputs/scores_skema_s2only_2024Q2.csv
d23bb78dcdbb04dd9d8e5d5b4c4fc9cf07f481d05169188fd4aa3f8cb01e2631 outputs/scores_skema_s2only_clear_2024Q2.csv
b2964d9acfba3a50f5620013f927c6b5d3a79f1b3fba6f36b1ec8ca371224a9a $W/hl/confidence/confidence_auc.csv
b5e8f0fee3c1c6365dddcbe88fea38369dcb6675466316c794cb54ef5d6e0475 $W/hl/confidence/confidence_cells.csv
26bddedbee27ad92ebbbef374f74693ce998973ac8e6a7be8c9146bcbc2853bb $W/compare/skema_vs_kelpwatch_2024Q2.csv
707022ad441ec0e22db22d9b89e514f0e6880005648f6ec65454daaba52114f2 $W/compare/skema_naip_2024.csv
57e737ef6fd7aff446d333c6a1064232b8322d1c95a5a50f2634f3adb56c48f8 $W/compare/skema_naip_cells.csv
abdc53425a27f8a201bfe0a8b76c3f42db5dc17d141d7840b0b5c92d37ed4525 $W/he/estimate/pairs_labeled.csv
EOF
# These record input paths, which differ here ("inputs_sha256" keys, inferenceX's "sample"); everything else, and the
# input hashes, must be equal.
"$PY" - "$W/hl/confidence/results.json" "$HL/confidence/results.json" "$W/compare/results.json" \
  "$SK/compare/results.json" "$W/he/estimate/results.json" "$HL/estimate/results.json" \
  "$W/he/estimate/pairs_labeled_estimate.json" "$HL/estimate/pairs_labeled_estimate.json" <<'PYEOF' || bad=1
import json, sys
def norm(d):
    d = dict(d)
    d.pop("sample", None)
    paths = d.pop("inputs_sha256", None)
    return d, sorted(paths.values()) if isinstance(paths, dict) else paths
ok = True
for new, old in zip(sys.argv[1::2], sys.argv[2::2]):
    try:
        same = norm(json.load(open(new))) == norm(json.load(open(old)))
    except FileNotFoundError as e:
        same = False
        print(e)
    print(("MATCH   " if same else "DIFFER  ") + new + " (input paths set aside)")
    ok &= same
sys.exit(0 if ok else 1)
PYEOF
echo "== $(date -Is) done: $([ "$bad" = 0 ] && echo 'every step ran and every output matches' || echo 'see FAILED and DIFFER above')"
[ "$bad" = 0 ]
