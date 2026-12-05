#!/bin/bash
# Tallies for protocols/hand_labels/prereg_added_kelp.md, run on the AICR login node after the two NAIP estimates of
# the model-size plans (jobs 2065588 and 2065589). Only filters and counts: the second plan's estimate tables
# (cells_<year>.csv), a join with the AVIRIS-NG cells table by station, and the six label files joined to their keys
# for the decoys. No new run and no new label. Usage: bash cluster/added_kelp_tally.sh
set -euo pipefail
source "$HOME/kelp_thesis/cluster/env.sh" > /dev/null 2>&1
R=$PROJ/results
T=$R/size_tuned_naip
AV=${AVIRIS_CELLS:-$HOME/aviris_2022_results/cells.csv}
CELLS="$T/cells_2024.csv $T/cells_2022.csv $T/cells_2020.csv"
echo "== files"
md5sum $CELLS "$AV" | sed "s|$R/||; s|$HOME/||"

echo
echo "== 1. new cells and the two groups (rows with source size or tuned)"
awk -F, '
function rd(n, a, b, u) {
  if (n < 20) return "not read (under 20 cells)"
  if (a - b - u > 0) return "MOSTLY KELP ON NAIP"
  if (a - b + u < 0) return "MOSTLY NOT KELP ON NAIP"
  return "NOT DETERMINED"
}
function add(g, s, n, lab) { c[g, s, n]++; l[g, s, lab]++ }
FNR == 1 {
  for (i = 1; i <= NF; i++) h[$i] = i
  y = FILENAME; sub(/.*cells_/, "", y); sub(/\.csv$/, "", y); next
}
{
  src = $h["source"]
  if (src != "size" && src != "tuned") next
  kw = $h["kelpwatch"]; g = (kw == "0") ? "added" : "dropped"; n = $h["naip"]; lab = $h["label"]
  b12d = ($h["b12"] != kw); tnd = ($h["tiny_t"] != kw); isL = (y == "2024" && src == "size")
  tot++
  if (!b12d && !tnd) neither++
  if (src == "size" && !b12d) ndec++
  for (k = 1; k <= 2; k++) {
    gg = (k == 1) ? g : "both groups"
    add(gg, "all six sets", n, lab); add(gg, "year " y, n, lab)
    add(gg, "coast " $h["coast"], n, lab); add(gg, "source " src, n, lab)
    if (b12d) add(gg, "b12 differs", n, lab)
    if (tnd) add(gg, "tiny_t differs", n, lab)
    if (!isL) { add(gg, "without set L", n, lab); add(gg, "without set L, year " y, n, lab) }
  }
}
END {
  printf "new cells: %d; neither b12 nor tiny_t differs: %d; ", tot, neither + 0
  printf "first-plan decoys among them (size rows with b12 equal to kelpwatch): %d\n", ndec + 0
  s1 = "all six sets|year 2024|year 2022|year 2020|without set L|without set L, year 2024|"
  s2 = "without set L, year 2022|without set L, year 2020|coast far|coast middle|source size|source tuned|"
  ns = split(s1 s2 "b12 differs|tiny_t differs", S, "|")
  ng = split("added|dropped|both groups", G, "|")
  for (gi = 1; gi <= ng; gi++) {
    g = G[gi]; print "-- " g
    for (si = 1; si <= ns; si++) {
      s = S[si]; a = c[g, s, "1"] + 0; b = c[g, s, "0"] + 0; u = c[g, s, "?"] + 0; n = a + b + u
      li = l[g, s, "little"] + 0; ca = l[g, s, "cant"] + 0
      read = (g != "both groups" && si <= 8) ? rd(n, a, b, u) : ""
      printf "  %-27s cells %3d: Kelp %3d, No kelp %3d, ? %3d ", s, n, a, b, u
      printf "(Little %3d, Cannot tell %3d); a-b-u %+4d, a-b+u %+4d; ", li, ca, a - b - u, a - b + u
      printf "Kelp of clear %d of %d; Kelp+Little %d vs No kelp %d; %s\n", a, a + b, a + li, b, read
    }
  }
}' $CELLS

echo
echo -n "== 3. combined maps, old and new labels together "
echo "(every row of the tables; s2 and ts_base as a check on earlier numbers)"
awk -F, '
FNR == 1 {
  for (i = 1; i <= NF; i++) h[$i] = i
  y = FILENAME; sub(/.*cells_/, "", y); sub(/\.csv$/, "", y); next
}
{
  kw = $h["kelpwatch"]; n = $h["naip"]; nm = split("b12|tiny_t|s2|ts_base", M, "|")
  for (i = 1; i <= nm; i++) {
    m = M[i]; v = $h[m]
    if (v == kw) continue
    side = (v == "1") ? "model" : "kw"; c[m, y, side, n]++; c[m, "pooled", side, n]++
  }
}
END {
  N["2024"] = 9926; N["2022"] = 9816; N["2020"] = 10504; N["pooled"] = 30246  # kept cells
  ny = split("2024|2022|2020|pooled", Y, "|"); nm = split("b12|tiny_t|s2|ts_base", M, "|")
  for (i = 1; i <= nm; i++) for (j = 1; j <= ny; j++) {
    m = M[i]; y = Y[j]
    mk = c[m, y, "model", "1"] + 0; mn = c[m, y, "model", "0"] + 0; mu = c[m, y, "model", "?"] + 0
    kk = c[m, y, "kw", "1"] + 0; kn = c[m, y, "kw", "0"] + 0; ku = c[m, y, "kw", "?"] + 0
    printf "%-7s %-6s only %s kelp: K %3d, N %3d, ? %3d | ", m, y, m, mk, mn, mu
    printf "only Kelpwatch kelp: K %3d, N %3d, ? %3d | ", kk, kn, ku
    printf "%s against kelpwatch A %d, B %d, U %d | ", m, mk + kn, mn + kk, mu + ku
    printf "combined vs Kelpwatch %+.2f to %+.2f | ", 100 * (mk - mn - mu) / N[y], 100 * (mk - mn + mu) / N[y]
    printf "combined vs %s %+.2f to %+.2f points\n", m, 100 * (kk - kn - ku) / N[y], 100 * (kk - kn + ku) / N[y]
  }
}' $CELLS

echo
echo "== 4. AVIRIS-NG 2022, cover rule over all dates (class_a), on the new 2022 cells (sets M and E)"
awk -F, 'NF != 17 { bad++ } END { print "AVIRIS table rows with a field count other than 17: " bad + 0 }' "$AV"
awk -F, '
FNR == NR {
  if (FNR == 1) { for (i = 1; i <= NF; i++) a[$i] = i; next }
  cls[$a["station"]] = $a["class_a"]; inav[$a["station"]] = 1; next
}
FNR == 1 { for (i = 1; i <= NF; i++) h[$i] = i; next }
{
  src = $h["source"]
  if (src != "size" && src != "tuned") next
  g = ($h["kelpwatch"] == "0") ? "added" : "dropped"; st = $h["station"]; n = $h["naip"]
  k = (st in inav) ? ((cls[st] == "") ? "not observed" : cls[st]) : "not in the table"
  c[g, k]++; tot[g]++; x[g, n, k]++
  if ((n == "1" || n == "0") && (k == "1" || k == "0")) { both[g]++; ball++; if (n == k) { agree[g]++; aall++ } }
}
END {
  ng = split("added|dropped", G, "|"); nk = split("1|0|?|not observed|not in the table", K, "|")
  nn = split("1|0|?", NN, "|")
  for (i = 1; i <= ng; i++) {
    g = G[i]; printf "%s (%d new 2022 cells):", g, tot[g] + 0
    for (j = 1; j <= nk; j++) printf " class %s: %d;", K[j], c[g, K[j]] + 0
    printf " label and class both clear: %d, agree %d\n", both[g] + 0, agree[g] + 0
    for (p = 1; p <= nn; p++) {
      printf "    NAIP %s ->", NN[p]
      for (j = 1; j <= nk; j++) printf " [class %s] %d", K[j], x[g, NN[p], K[j]] + 0
      print ""
    }
  }
  flag = (ball >= 10 && aall / ball < 0.8) ? "  FLAG (below 80%)" : ""
  printf "both clear over the two groups: %d, agree %d%s\n", ball + 0, aall + 0, flag
}' "$AV" "$T/cells_2022.csv"

echo
echo "== 5. the six sets decoys: label files joined to their keys"
TMP=$(mktemp)
for d in size tuned; do
  for y in 2024 2022 2020; do
    if [ $d = size ]; then K=$R/size_naip_chips/$y/key/key.csv; else K=$R/size_tuned_naip_chips/$y/key/key.csv; fi
    LF=$(ls "$HOME"/kelp_thesis/hand_labels/naip${y}_$d/labels_*.csv)
    awk -F, -v tag="$d $y" '
    FNR == NR { if (FNR > 1) lab[$1] = $2; next }
    FNR == 1 { for (i = 1; i <= NF; i++) h[$i] = i; next }
    {
      s = $h["stratum"]
      if (s != "decoy_none" && s != "decoy_kelp") next
      id = $h["id"]; v = (id in lab) ? lab[id] : "missing"; print tag, s, v
    }' "$LF" "$K"
  done
done > "$TMP"
awk '
function four(s, d) {  # one set, one decoy class: its four label counts
  return sprintf("kelp %d, little %d, none %d, cant %d", c[s, d, "kelp"], c[s, d, "little"], c[s, d, "none"],
                 c[s, d, "cant"])
}
function all4(d) {  # the six sets together
  return sprintf("kelp %d, little %d, none %d, cant %d", t[d, "kelp"], t[d, "little"], t[d, "none"], t[d, "cant"])
}
{ set = $1 " " $2; c[set, $3, $4]++; t[$3, $4]++; n[$3]++ }
END {
  ns = split("size 2024|size 2022|size 2020|tuned 2024|tuned 2022|tuned 2020", S, "|")
  for (i = 1; i <= ns; i++)
    printf "%-10s decoy_none: %s | decoy_kelp: %s\n", S[i], four(S[i], "decoy_none"), four(S[i], "decoy_kelp")
  printf "six sets   decoy_none (%d): %s, missing %d | ", n["decoy_none"], all4("decoy_none"),
         t["decoy_none", "missing"]
  printf "decoy_kelp (%d): %s, missing %d\n", n["decoy_kelp"], all4("decoy_kelp"), t["decoy_kelp", "missing"]
  k = t["decoy_none", "kelp"] + 0
  printf "decoy rule: %d of %d no-kelp decoys labeled Kelp (%.0f%%); ", k, n["decoy_none"], 100 * k / n["decoy_none"]
  printf "the rule stops the reading at 20%% or more\n"
}' "$TMP"
rm -f "$TMP"
echo
echo "== run $(date -Is) on $(hostname -s)"
