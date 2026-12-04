# Hand labels on NAIP 2024, 2022 and 2020

Moved from the README as written.

The protocol is [`prereg_hand_labels_2024.md`](../protocols/hand_labels/prereg_hand_labels_2024.md) with amendments 1 to 3 ([`prereg_hand_labels_2024_amendment1.md`](../protocols/hand_labels/prereg_hand_labels_2024_amendment1.md),
[`prereg_hand_labels_2024_amendment2.md`](../protocols/hand_labels/prereg_hand_labels_2024_amendment2.md), [`prereg_hand_labels_2024_amendment3.md`](../protocols/hand_labels/prereg_hand_labels_2024_amendment3.md)). On each chip the labeler clicks
pixels of floating canopy; every cell pixel whose color (red, green, blue, near-infrared) lies within the tolerance of a
picked color is marked canopy, and white pixels (glare, foam) count as neither. The labeler corrects the marking if
needed, and the class follows from the canopy share of the visible pixels. The imagery is NAIP 2024 (0.6 m, four bands) from USDA's NAIP image
service (`apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer`). On the two test coasts it
was flown on 24, 27 and 29 May, 9 and 25 June, and 27 July 2024 (USDA's "2024 California Image Dates" layer). The
27 July strip, east of about 119.40 W at the east end of the far coast, falls outside Q2 and is left out. NAIP 2022
(flown 13 to 29 May 2022) is also in Q2, but the runs have no 2022 calls.

Steps:
1. Done: `scripts/23_hand_label_sample.py` via `cluster/slurm/25_hand_label_chips.sbatch` (AICR job 1682812, CPU,
   3 min 35 s, oe-inferencex 1.20.1), run on 2026-11-06 after the freeze. The three files went to AICR as a tar
   stream over plain ssh. Kept: all 4928 scored cells of the middle coast and 4998 of the 5476 of the far coast (the
   rest lie in the 27 July strip). The two maps differ on 218 of the 9926 kept cells (OlmoEarth kelp where Kelpwatch
   has none on 180, the reverse on 38), and `sample --other` drew 100 of them. That is more than a fifth of the
   disagreements, so inferenceX decides by the 95% interval, not the sign test. Chip set `830c1342a72bfe59`; key.csv
   SHA-256 `b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94`. The key is in
   `/scratch/qi_zim_neu/kelp_thesis/results/hand_labels_2024/key/`, with a copy without the raw chips in
   `~/hand_labels_2024_key/` on AICR, and the log is `~/kelp_thesis/slurm/kt-chips-1682812.out` there.
2. Done on 2026-11-09: the chips are in `hand_labels/chips/` (150 PNGs and `index.js`, 101 MB; the set digest checked on the Mac).
   Amendment 3 was frozen on 2026-11-09 (SHA-256 in README.md). Open `hand_labels/label.html` in a browser
   (amendment 3's page, tested on generated stand-in chips, not on the real ones); it loads the chips by itself. Pick
   the canopy colors on each chip that has canopy, save the CSV into `hand_labels/`, and record its SHA-256 in
   README.md ("Still to do") before the key is read. About 30 to 60 minutes. After the freeze, with no label saved, the
   labeler could not get the chips loaded by hand (dropping the `chips` folder or choosing the files, which still
   works), so the page was changed to read them by itself from `hand_labels/chips/data/` (each PNG's bytes as base64,
   made from the PNGs on the Mac and checked to decode back to them), and a second open tab of the page now takes the
   newest labels instead of stopping until it is reloaded. The marking, the classes and the saved file are unchanged.
   The first page, which judged classes by eye, is kept as
   `hand_labels/label_by_eye_superseded.html`, and amendment 2's page as `hand_labels/label_amendment2_superseded.html`;
   both were opened and saved no labels. Amendment 1's painting page was replaced in place by amendment 2's and saved
   no labels either. The labels were saved as `hand_labels/labels_830c1342a72bfe59.csv`, with its SHA-256 recorded in
   README.md; the key has not been read. 150 chips: 85 Kelp, 35 Little kelp, 30 No kelp, no Can't tell; a picked color
   on 112, pixels changed by hand on 31, white pixels on 19. A shell check found every row consistent (pixel counts
   match the masks, no canopy on a white pixel, each class follows from its pixels). All 150 saved times fall within
   47 seconds, from a last pass through the chips with Enter, so the file does not show how long the labeling took.
   Enter marks a chip done and would also have undone an earlier Can't tell; the labeler confirmed that no chip was
   marked Can't tell and that every saved class is theirs.
3. `scripts/24_hand_label_estimate.py` via `cluster/slurm/26_hand_label_estimate.sbatch` (CPU, no network), written
   before any label existed, and updated for amendments 1 to 3 (the labels file, the check that each class follows
   from its canopy and white pixels, the picked colors, and the extra measures) before any label was saved. It checks
   the protocol, the three amendments, the key and the labels against their SHA-256 (amendment 3's and the labels' go
   into the sbatch), checks
   the key's two maps against the base runs, fills `reference_class`, and runs `oe-inferencex estimate` and the other
   measures in the protocol and the amendments. Before submitting, eight read-only review agents checked script 24 and
   the sbatch against the labels and the frozen protocol. They found no code fault. They did find that amendments 1 and
   2 had never been sent to AICR, so the job would have stopped at its first hash check. Submitted on 2026-11-09 as AICR
   job 1731043 (job 3 of 3). The three amendments, the labels, script 24 and the sbatch went to AICR as a tar stream
   over plain ssh; none of them was there before. In the same command, before sbatch, AICR checked the six SHA-256
   values, the chip set, the key files, the base-run cells CSVs, the venv, and that `estimate/` did not exist. The
   by-coast and by-direction lines also print inferenceX's verdict wording; as the protocol says, they carry no
   decision.

## Result (AICR job 1731043, 2026-11-09)

The log and the output files are in `aicr_results/2026-11-09_hand_label_estimate/`. Every hash check passed, and the
sample was drawn and estimated with oe-inferencex 1.20.1.

Main measure and decision: **no clear difference.** Of the 100 labeled disagreements, OlmoEarth matches NAIP on 42,
Kelpwatch on 31, and 27 are Little kelp (`?`, counted against both maps). Counting each `?` both ways, OlmoEarth's
share right on the disagreements is 34 to 76% and Kelpwatch's 24 to 66%, and the difference in accuracy (OlmoEarth
minus Kelpwatch) over the 9926 compared cells lies between -0.7 and +1.1 points (95%). The 100 labels are more than a
fifth of the 218 disagreements, so the interval decides, and it names neither map.

Also reported, with no decision attached:
- By direction. OlmoEarth kelp, Kelpwatch none (180 disagreements): 78 labeled, of them Kelp 41, No kelp 11, Little
  kelp 26. Kelpwatch kelp, OlmoEarth none (38): 22 labeled, Kelp 20, No kelp 1, Little kelp 1 (the job log prints
  "inferenceX would name: Kelpwatch closer to NAIP" for this part; as the protocol says, it carries no decision).
- By coast. Middle, 62 labeled of 130: OlmoEarth right on 33, Kelpwatch on 16, Little kelp 13. Far, 38 of 88: 9, 15
  and 14.
- Base runs, share right on the 100 (a `?` counted wrong, then right): ts_base_0 47 to 74%, ts_base_1 46 to 73%,
  ts_base_2 38 to 65%, ts_base_3 49 to 76%, ts_base_4 39 to 66%.
- Little kelp on 27 of the 100 disagreements; Can't tell on none.
- Decoys: the clear labels match the class both maps give on 42 of 42 (100%; the flag is below 80%). The other 8
  decoys are Little kelp: 1 where both maps say kelp, 7 where both say none.
- Marking (amendments 2 and 3):

| Stratum | Chips | With a picked color | White share, mean | Canopy share of visible, median | Changed by hand, median | Color marking alone gives another class |
|---|---|---|---|---|---|---|
| OlmoEarth kelp, Kelpwatch none | 78 | 62 | 0.03% | 23% | 0 px | 14 |
| Kelpwatch kelp, OlmoEarth none | 22 | 21 | 2.8% | 79% | 0 px | 0 |
| Decoys, both kelp | 25 | 22 | 0.8% | 80% | 0 px | 3 |
| Decoys, both none | 25 | 7 | 0.7% | 0% | 0 px | 2 |

Reading: by the preregistered rule, the check cannot say which map matches NAIP better where they disagree. The parts,
which carry no decision, point two ways. Where only OlmoEarth calls kelp, NAIP shows Kelp on 41 of 78 and No kelp on
only 11. Where only Kelpwatch calls kelp, NAIP shows Kelp on 20 of 22. So the disagreements counted as OlmoEarth's
errors in Q2 include many cells where NAIP shows canopy that Kelpwatch calls none, and OlmoEarth's own misses are real.
The 27 Little kelp cells, counted against both maps, are what keep the main interval wide. One labeler, one NAIP
snapshot per place.

## Census of all 218 disagreements (amendment 4, AICR job 1933880, 2026-11-27)

Plan: [`prereg_hand_labels_2024_amendment4_census.md`](../protocols/hand_labels/prereg_hand_labels_2024_amendment4_census.md). The 188 new chips (118 disagreements, 50 new decoys, 20 repeats)
were labeled blind by the same labeler in one pass on 2026-11-27 (41 minutes); the labels are
`hand_labels/census/labels_94231a9bf0fdcbbb.csv`, committed before the run (commit 01533c3). Every hash check
passed. The log and `results.json` are in `aicr_results/2026-11-27_census_estimate/`.

Main measure and decision: **no clear difference.** Of all 218 disagreements, OlmoEarth matches NAIP on 103,
Kelpwatch on 55, and 60 are `?` (54 Little kelp, 6 Can't tell). Counting every `?` for one map and then the other,
the difference in accuracy over the 9,926 kept cells, OlmoEarth minus Kelpwatch, lies between -0.12 and +1.09 points.
The lower bound is just below 0, so the rule names neither map. oe-inferencex 1.20.1 gives the same bounds.

Also reported, with no decision attached:

| Part | Disagreements | OlmoEarth right | Kelpwatch right | `?` | Difference, OlmoEarth minus Kelpwatch |
|---|---|---|---|---|---|
| Only OlmoEarth calls kelp | 180 | 102 | 19 | 59 | +0.24 to +1.43 points (over 9,926 cells) |
| Only Kelpwatch calls kelp | 38 | 1 | 36 | 1 | -0.36 to -0.34 points (over 9,926 cells) |
| Middle coast | 130 | 79 | 24 | 27 | +0.57 to +1.66 points (over its 4,928 cells) |
| Far coast | 88 | 24 | 31 | 33 | -0.80 to +0.52 points (over its 4,998 cells) |

- Base runs, right on the 218 (a `?` counted wrong, then right): ts_base_0 105 to 165, ts_base_1 105 to 165,
  ts_base_2 94 to 154, ts_base_3 114 to 174, ts_base_4 92 to 152.
- Classes, all 218: Kelp 138, Little kelp 54, No kelp 20, Can't tell 6. The first 100 and the new 118 read alike
  (Kelp 61 and 77, No kelp 12 and 8, `?` 27 and 33).
- New decoys: a clear label matches the class both maps give on 42 of 43 (98%; the flag is below 80%).
- Repeats: the same class on 19 of 20 (one Kelp became Little kelp). The repeats are the same images as before, so
  this is an upper bound on how consistent the labeling is.
- Near a class line: 18 of the 218 (17 of them where only OlmoEarth calls kelp). With those moved to `?`: OlmoEarth
  94, Kelpwatch 52, `?` 72, and -0.30 to +1.15 points, so borderline marking does not change the answer.
- Marking of the 188 new chips (amendments 2 and 3):

| Stratum | Chips | With a picked color | White share, mean | Canopy share of visible, median | Changed by hand, median | Color marking alone gives another class |
|---|---|---|---|---|---|---|
| OlmoEarth kelp, Kelpwatch none | 102 | 79 | 0.7% | 30% | 0 px | 20 |
| Kelpwatch kelp, OlmoEarth none | 16 | 15 | 0% | 90% | 0 px | 1 |
| Decoys, both kelp | 25 | 20 | 0% | 98% | 0 px | 5 |
| Decoys, both none | 25 | 5 | 2.4% | 0% | 0 px | 4 |
| Repeats | 20 | 15 | 0.1% | 34% | 0 px | 3 |

Reading: by the preregistered rule, NAIP does not show either map as closer over all the disagreements, because the
60 `?` cells, almost all Little kelp where only OlmoEarth calls kelp, could fall either way. The parts are clearer than
in the first 100. Where only OlmoEarth calls kelp, NAIP shows Kelp on 102 cells and No kelp on 19: most of these
"errors" against Kelpwatch are canopy Kelpwatch misses. Where only Kelpwatch calls kelp, NAIP shows Kelp on 36 of 37
clear cells: OlmoEarth's misses are real, but there are only 38 such cells. On the middle coast OlmoEarth is closer
to NAIP even with every `?` counted against it; on the far coast neither map is. Limits: one labeler, one NAIP
snapshot (2024), and one OlmoEarth map (kelp where at least 3 of the 5 base runs call kelp in 2024).

## Exploratory: does a run's confidence find its NAIP errors? (README item 7, AICR job 1734047, 2026-11-09)

The details were fixed in [`exploratory_naip_confidence_2024.md`](../protocols/exploratory/exploratory_naip_confidence_2024.md) (SHA-256 `05abb403…5994`) after the key was read; no
number here carries a decision. The log and outputs are in `aicr_results/2026-11-09_naip_confidence/`. Every hash check
passed, with oe-inferencex 1.20.1.

Each base run's uncertainty 1 - |2P - 1| on its own call, graded against NAIP on the 73 clear disagreements (AUC, with
a 95% percentile bootstrap over the cells, 1,000 resamples, none left out):

| Cells | ts_base_0 | ts_base_1 | ts_base_2 | ts_base_3 | ts_base_4 | Mean of the five |
|---|---|---|---|---|---|---|
| All 73 | 0.54 (0.40 to 0.67) | 0.50 (0.37 to 0.64) | 0.57 (0.44 to 0.70) | 0.62 (0.48 to 0.75) | 0.52 (0.40 to 0.66) | 0.55 (0.45 to 0.65) |
| Only OlmoEarth calls kelp (52) | 0.50 (0.28 to 0.72) | 0.60 (0.41 to 0.78) | 0.70 (0.52 to 0.84) | 0.72 (0.54 to 0.88) | 0.63 (0.47 to 0.78) | 0.63 (0.49 to 0.76) |
| The run's own kelp calls | 0.45 (0.25 to 0.66) | 9 errors, no AUC | 0.68 (0.49 to 0.84) | 0.68 (0.49 to 0.85) | 9 errors, no AUC | |

- Errors on the 73: 26, 27, 35, 24 and 34. Among a run's own kelp calls (45 to 59 cells) the errors are the No kelp
  cells it calls kelp, 9 to 12, so two runs fall below the floor of 10.
- No AUC where only Kelpwatch calls kelp (1 to 8 right calls per run) or on a run's own no-kelp calls (0 to 3 right).
- No tied u; 3 to 7 cells per run have the call and P on opposite sides of 0.5.
- Mean u is a little higher on errors than on right calls for every run (by 0.03 to 0.11), and highest on the 27 Little
  kelp cells (0.63 to 0.83).

Reading: where OlmoEarth and Kelpwatch disagree, a run's confidence says little about which of its calls NAIP supports.
The five AUCs on all 73 are 0.50 to 0.62 (mean 0.55, 0.45 to 0.65), and 0.50 to 0.72 where only OlmoEarth calls kelp
(mean 0.63, 0.49 to 0.76). This does not contradict Q2b's 0.955 to 0.985: Q2b asks whether low confidence marks the
disagreements with Kelpwatch among all scored cells, and this asks which side NAIP supports within them. The runs are
least sure on the Little kelp cells. Exploratory, on one quarter, with one labeler and one NAIP snapshot per place.

The same job copied the 2024 inputs that lived only on scratch to `~/kelp_inputs_2024/` on AICR (317 files, 35 MB; the
`SHA256SUMS` list is in the results folder), and listed the Sentinel-2 scenes each predict_2024 window read (README
item 5).

## NAIP 2022 (prereg_hand_labels_2022.md; AICR jobs 1942403 and 1947297, 2026-11-28)

The plan is [`prereg_hand_labels_2022.md`](../protocols/hand_labels/prereg_hand_labels_2022.md), frozen by the commit that adds it (a5a6e76), with its code in c06e560, all
before any 2022 chip was made. The imagery is NAIP 2022 from Microsoft Planetary Computer (collection `naip`), flown
13 to 21 May 2022 on these coasts (29 quarter-quads), so every scored cell passed the NAIP rule and no chip has grey
pixels. The logs, `results.json` and the chip summary are in `aicr_results/2026-11-28_naip2022_estimate/`.

- Chips (job 1942403, CPU, 2 min 47 s): 9816 kept cells, 166 disagreements, so a census (the cap was 400). 216 chips
  with the 50 decoys; chip set `7e6cda86e4f79144`, key.csv SHA-256 `9d3a4123…85b8`.
- Labels: `hand_labels/naip2022/labels_7e6cda86e4f79144.csv`, committed (361b159) and pushed before the estimate ran.
  One pass of about 36 minutes: Kelp 172, Little kelp 26, No kelp 10, Can't tell 8.
- Estimate (job 1947297, CPU, 20 s, oe-inferencex 1.20.1): the plan's hash check passed.

Main measure and decision: **Kelpwatch closer to NAIP.** Of the 166 disagreements, OlmoEarth matches NAIP on 17,
Kelpwatch on 129, and 20 are `?`. Counting each `?` both ways, the difference in accuracy (OlmoEarth minus Kelpwatch)
over the 9816 cells lies between -1.34 and -0.94 points, and oe-inferencex gives the same bounds and verdict.

Also reported, with no decision attached:
- By direction. Kelpwatch kelp, OlmoEarth none (135 disagreements): Kelp 128, Little kelp 4, Can't tell 3, No kelp 0.
  OlmoEarth kelp, Kelpwatch none (31): Kelp 17, Little kelp 13, No kelp 1. In 2024 the split ran the other way
  (180 and 38).
- By coast. Middle, 105 disagreements: OlmoEarth right on 13, Kelpwatch on 75, `?` 17 (-1.69 to -0.96 points). Far,
  61: 4, 54 and 3 (-1.03 to -0.91).
- Base runs, right on the 166 (a `?` counted wrong, then right): ts_base_0 33 to 53, ts_base_1 39 to 59, ts_base_2 19
  to 39, ts_base_3 46 to 66, ts_base_4 24 to 44.
- Decoys: a clear label matches the class both maps give on 34 of 36 (94%; the flag is below 80%). Of the 25 where both
  maps say none: Kelp 2, Little kelp 9, No kelp 9, Can't tell 5.
- Near a class line: 12 of the 166. With those moved to `?`: OlmoEarth 13, Kelpwatch 126, `?` 27, and -1.43 to -0.88
  points, so borderline marking does not change the answer.
- Marking: the canopy share of the visible pixels has a median of 60% where only Kelpwatch calls kelp and 22% where
  only OlmoEarth does. By stratum, as for 2024 (the last three columns count the chips that are not Can't tell):

| Stratum | Chips | With a picked color | White share, mean | Canopy share of visible, median | Changed by hand, median | Color marking alone gives another class |
|---|---|---|---|---|---|---|
| OlmoEarth kelp, Kelpwatch none | 31 | 30 | 0% | 22% | 0 px | 4 of 31 |
| Kelpwatch kelp, OlmoEarth none | 135 | 133 | 1.3% | 60% | 0 px | 0 of 132 |
| Decoys, both kelp | 25 | 17 | 0.2% | 90% | 0 px | 8 of 25 |
| Decoys, both none | 25 | 9 | 5.1% | 1% | 0 px | 3 of 20 |

- Beside 2024. The 2024 census found no clear difference (-0.12 to +1.09 points). 2022 on the 8701 cells also kept in
  2024: OlmoEarth 15, Kelpwatch 113, `?` 17 (-1.32 to -0.93).
- Pooled over 2022 and 2024 (19,742 cell-quarters): OlmoEarth 120, Kelpwatch 184, `?` 80, and -0.73 to +0.08 points,
  so no clear difference over the two years together.
- Places seen before: 7 of the 216 chips are on cells shown in 2024. Without them: OlmoEarth 16, Kelpwatch 124, `?` 20
  (-1.34 to -0.92).
- Confidence (exploratory). Each base run's uncertainty 1 - |2P - 1| on its own call, graded against NAIP on the 146
  clear disagreements: AUC 0.11 (0.06 to 0.17), 0.29 (0.21 to 0.38), 0.14 (0.06 to 0.24), 0.18 (0.11 to 0.25) and
  0.17 (0.09 to 0.26), with 100 to 127 errors per run. Every interval is below 0.5: the runs are more sure on the
  cells NAIP says they got wrong than on the ones they got right.

Reading: in 2022 Q2 most disagreements are canopy that Kelpwatch maps and OlmoEarth does not, and NAIP shows clear kelp
on 128 of those 135 cells. So in 2022 OlmoEarth's misses are real. In 2024 the disagreements ran mostly the other way and neither
map was clearly closer. Which map is closer to NAIP depends on the year, and over both years together neither is.
Limits: one labeler, one NAIP snapshot per year, and one OlmoEarth map per year (kelp where at least 3 of the 5 base runs call kelp).

A first look at why (exploratory, after the estimate, from the files already on AICR):
- It is not a broad failure. Against Kelpwatch over all held-out cells of 2022 Q2, the five runs average precision
  0.98, recall 0.93 and F1 0.96. But recall is lower than in 2016 to 2018, 2020, 2021 and 2024 (0.97 to 0.99; only 2019,
  0.68, and 2023, 0.21, a year with almost no canopy, are lower). The 2016 to 2023 maps all came from the same dataset
  and job, so this is not a change of pipeline, and every sea pixel of 2022 was seen in all three months.
- The misses are partial. On the 135 cells only Kelpwatch calls kelp, the runs map 15 to 29% of the cell as kelp on
  average (a cell is called kelp at 50%), with a mean P(kelp) of 0.26 to 0.34; only 11 to 25 cells per run are below
  0.1. On NAIP the median canopy share of these cells is 60%. So OlmoEarth sees part of this canopy, but less of each
  cell than NAIP shows.
- The misses are grouped. The 135 cells fall in 26 blocks of 1 km, and 8 blocks hold 90 of them, so whole parts of a
  few beds are mapped too small, not single cells scattered along the coast.
- What the three Sentinel-2 scenes show (AICR job 1947474, CPU, 23 s; `python -m kelp naip2022-scenes`; outputs in
  `aicr_results/2026-11-28_naip2022_scenes/`). Every window of these beds read the same three scenes: 6 April,
  16 May and 20 June 2022 (NAIP was flown 13 to 21 May). In the 26 blocks, near-infrared minus red on a cell's 30 m
  square (median; open water is about 0):

| 2022 scene | Water blue reflectance | Missed (142 in the blocks, 128 read) | Kelp in both maps (1348 read) | Missed cells above water |
|---|---|---|---|---|
| 6 April | 0.021 | 0.007 | 0.032 | 62% |
| 16 May | 0.095 | 0.021 | 0.051 | 87% |
| 20 June | 0.073 | 0.022 | 0.058 | 80% |

  "Above water" is above the 95th percentile of the cells both maps call none, in the same blocks and scene. 98% of
  the missed cells are above water in at least one scene, against 12% of the cells both maps call none.
- Reading: the scenes do show canopy on almost every missed cell, but a weaker signal than on the beds OlmoEarth
  maps, about a fifth (April) to two fifths (May and June) of it, so this looks like thinner or patchier canopy than
  in the dense beds, which the runs map at 15 to 29% of the cell and so call none. The May and June scenes are also
  bright over open water (blue 0.07 to 0.10, against 0.02 in April), as haze or glint would make them, which lowers the
  contrast the model sees. Most of these places had no kelp in 2024: of the 135 cells, both maps call 78 none in 2024
  and 38 kelp, the maps split on 3, and 16 were not scored. So the misses are canopy that is real on NAIP and visible
  on Sentinel-2, but thinner than what the runs learned to call kelp, mostly in places that were bare in 2024.
  Exploratory; one quarter, three scenes.

**Against AVIRIS-NG** ([aviris.md](aviris.md), preregistered line 2): NASA's imaging spectrometer flew the same
coasts on nine days in April and May 2022, and a fixed rule that saw no label reads its canopy. Where both its rule A
class and the 2022 hand label (sets Y and Q) are clear, they agree on 132 of 134 cells (98.5%), and on 148 of 161
(91.9%) from the flight nearest 17 May. The decoys match wherever rule A is clear (46 of 46; under rule B, 37 of 41).
Most of the cells they read differently are Kelp on NAIP that AVIRIS-NG puts between 3% and 20% cover (69 cells), or
Little kelp it reads as No kelp (12).

## NAIP 2020 (prereg_hand_labels_2020.md; AICR jobs 1971941 and 1974595, 2026-11-29 and 30)

The plan is [`prereg_hand_labels_2020.md`](../protocols/hand_labels/prereg_hand_labels_2020.md), frozen by the commit that adds it (f34171f), with its
chip code in c7632bf and its estimate code in 15c5b13, all before any label was saved. It asks three questions on one
set of labels: OlmoEarth or Kelpwatch (a third census), whether a run's confidence finds its NAIP errors when like is
compared with like (a confirmatory test of the 2024 and 2022 looks), and OlmoEarth or KD. The imagery is NAIP 2020 from
Microsoft Planetary Computer (collection `naip`), flown 21 and 22 May 2020 on these coasts (29 quarter-quads), so every
scored cell passed the NAIP rule and no chip has grey pixels. Scratch had lost the 2020 Sentinel-2 windows, so KD was
computed from the home backup of them. The logs and `results.json` are in `aicr_results/2026-11-30_naip2020_estimate/`.

- Chips (job 1971941, CPU, 5 min 30 s): 10504 kept cells. OlmoEarth and Kelpwatch differ on 190 (only OlmoEarth calls
  kelp on 122, only Kelpwatch on 68), so the Kelpwatch set is a census. OlmoEarth and KD differ on 490 (only KD calls
  kelp on 446, only OlmoEarth on 44), and `oe-inferencex sample` drew 200 of them; 29 of those are also in the
  Kelpwatch set. With 50 decoys where all three maps agree (25 kelp, 25 none): 411 chips, set `890fe267af2e5124`,
  key.csv SHA-256 `190c023d…aed0`.
- Labels: `hand_labels/naip2020/labels_890fe267af2e5124.csv`, committed (615f86d) and pushed before the estimate ran.
  The saved times span 2 hours 7 minutes. Kelp 261, Little kelp 93, No kelp 44, Can't tell 13.
- Estimate (job 1974595, CPU, 33 s, oe-inferencex 1.20.1): the plan's and the labels' hash checks and the 11 tests
  passed.

Decisions:
1. **OlmoEarth closer to NAIP than Kelpwatch.** Of the 190 disagreements, OlmoEarth matches NAIP on 101, Kelpwatch on
   44, and 45 are `?`. Counting each `?` both ways, the accuracy difference (OlmoEarth minus Kelpwatch) over the 10504
   cells lies between +0.11 and +0.97 points, and oe-inferencex gives the same bounds and verdict.
2. **Confidence: no answer.** The test needs every run to have at least 10 errors and 10 right calls in one of the four
   groups (direction by the run's own call). Each run has 40 to 64 errors on the 145 clear cells, but spread over the
   groups, so only 2 of the 5 runs meet the floor. For the record, with no decision: the five AUCs are 0.57 to 0.67,
   mean 0.62 (0.45 to 0.71 over 18 along-shore runs, no resample left out), an interval that includes 0.5.
3. **KD closer to NAIP than OlmoEarth.** On the 200 sampled cells OlmoEarth is right on 14, KD on 121, and 65 are `?`;
   oe-inferencex puts KD ahead by 0.4 to 4.3 points over the 10504 cells (95% interval).

Also reported, with no decision attached:
- Question 1 by direction. Only OlmoEarth calls kelp (122): OlmoEarth right 91, Kelpwatch 10, `?` 21 (+0.57 to +0.97
  points). Only Kelpwatch calls kelp (68): OlmoEarth 10, Kelpwatch 34, `?` 24 (-0.46 to 0.00).
- By coast. Middle, 117 disagreements: OlmoEarth right on 55, Kelpwatch on 31, `?` 31 (-0.14 to +1.10 points over
  its 4986 cells). Far, 73: 46, 13 and 14 (+0.34 to +0.85 over its 5518).
- Base runs, right on the 190 (a `?` counted wrong, then right): ts_base_0 81 to 126, ts_base_1 105 to 150, ts_base_2
  91 to 136, ts_base_3 101 to 146, ts_base_4 91 to 136.
- Near a class line: 15 of the 190 (10 where only OlmoEarth calls kelp). With those moved to `?`: OlmoEarth 95,
  Kelpwatch 43, `?` 52, and 0.00 to +0.99 points. The lower bound then touches 0, so unlike 2024 and 2022, the 2020
  answer rests on how these 15 borderline cells were marked.
- Decoys: a clear label matches the class all three maps give on 42 of 45 (93%; the flag is below 80%).
- Marking: the canopy share of the visible pixels has a median of 37% where only OlmoEarth calls kelp, 24% where only
  Kelpwatch does, 28% where only KD does, and 78% on the kelp decoys. By stratum, as for 2024 (the last three columns
  count the chips that are not Can't tell):

| Stratum | Chips | With a picked color | White share, mean | Canopy share of visible, median | Changed by hand, median | Color marking alone gives another class |
|---|---|---|---|---|---|---|
| OlmoEarth kelp, Kelpwatch none | 122 | 111 | 0.8% | 37% | 0 px | 2 of 120 |
| Kelpwatch kelp, OlmoEarth none | 68 | 57 | 3.2% | 24% | 0 px | 3 of 64 |
| KD set only: KD kelp, OlmoEarth none | 163 | 159 | 0.3% | 28% | 0 px | 1 of 163 |
| KD set only: OlmoEarth kelp, KD none | 8 | 4 | 17.3% | 17% | 0 px | 0 of 4 |
| Decoys, all three kelp | 25 | 21 | 0.6% | 78% | 0 px | 3 of 25 |
| Decoys, all three none | 25 | 4 | 6.1% | 0% | 0 px | 2 of 22 |

- The color marking across the four sets (from each estimate job's `results.json`): the marking alone gives another
  class on 14 of the 100 disagreement chips of the first 2024 set, 21 of 112 in the 2024 census, 4 of 163 in 2022 and
  5 of 184 in the 2020 Kelpwatch set (1 of 167 in its KD set), with a median of 0 pixels changed by hand in every
  stratum; on the decoys, 2 to 8 of each 20 to 25. The labels were made by correcting this marking, so these counts
  show how often the labeler overrode it, not how right the marking is on its own; that would need labels made
  without it.
- Question 2 as the earlier looks measured it (all clear cells pooled, cells resampled): AUC 0.44, 0.53, 0.47, 0.50 and
  0.46, mean 0.48. Within direction: only OlmoEarth calls kelp (101 clear cells) mean 0.66 (0.43 to 0.75), only
  Kelpwatch (44) mean 0.51 (0.33 to 0.67). In 2024 the pooled AUCs were 0.50 to 0.62 and in 2022 0.11 to 0.29.
- Question 3 by direction, sample counts. Only KD calls kelp (182 drawn of 446): OlmoEarth right on 6, KD on 119, `?`
  57. Only OlmoEarth calls kelp (18 drawn of 44): 8, 2 and 8. By coast: middle 133 drawn of 323 (7, 70, 56), far 67 of
  167 (7, 51, 9). Kelpwatch matches a clear label on 18 of the 135 clear KD-set chips.
- KD's 2020 scores against Kelpwatch with the 2024 cutoff: F1 0.92 on the train coast (precision 0.88, recall 0.98),
  0.92 on the middle coast (0.86, 0.99) and 0.74 on the far coast (0.61, 0.94). In 2024 the same cutoff was strict on
  the far coast (recall 0.49), so in 2020 it calls more kelp than Kelpwatch does, not less, and the KD set is mostly
  cells only KD calls kelp, the reverse of what the plan expected. The plan names the older Sentinel-2 processing
  baseline of 2020 as a limit; why the cutoff carries over this way is not tested here.
- Pooled over 2020, 2022 and 2024 (30,246 cell-quarters): OlmoEarth 221, Kelpwatch 228, `?` 125, and -0.44 to +0.39
  points, so no clear difference over the three years together.
- Places seen before: 42 of the 411 chips are on cells shown in 2024 or 2022. Without them: question 1 OlmoEarth 89,
  Kelpwatch 40, `?` 37 (+0.12 to +0.86 points); question 3 OlmoEarth 13, KD 115, `?` 55.

Reading: in 2020, as in 2024, most disagreements are canopy that only OlmoEarth maps, and NAIP shows clear kelp on 91
of those 122 cells, so OlmoEarth is closer. The margin is thin: the lower bound is +0.11 points, and it reaches 0 when
the 15 borderline cells are moved to `?`. Over the three years, which map is closer to NAIP depends on the year, and
pooled, neither is. A fixed index did better than OlmoEarth where the two differ in 2020: KD's extra kelp, which
Kelpwatch and OlmoEarth both call none, is mostly real on NAIP (Kelp 108, Little kelp 51, No kelp 4 of the 163 chips
only KD calls kelp). In the plan's words, this means an untuned index at this cutoff in this year did at least as well,
not that OlmoEarth loses to every simple method. Confidence could not be tested as planned; the looks that could be made
show no relation.

A look across the three years (exploratory, written after the 2020 results were read; no decision): where two maps
disagree, NAIP shows kelp far more often than no kelp, whichever map calls kelp.

| Year | Only OlmoEarth calls kelp: NAIP Kelp, No kelp, `?` | Only Kelpwatch calls kelp: NAIP Kelp, No kelp, `?` |
|---|---|---|
| 2024 | 102, 19, 59 | 36, 1, 1 |
| 2022 | 17, 1, 13 | 128, 0, 7 |
| 2020 | 91, 10, 21 | 34, 10, 24 |

On the 449 clear cells NAIP backs the map that calls kelp on 408 (91%), and on 2020's KD set it backs KD on 108 of 112.
So most disagreements between these 30 m maps are canopy the other map misses, not kelp that is not there, and in a
census of disagreements the map that calls more of this canopy in a year comes out closer. In 2020 the canopy in
these cells is partial (medians of 24 to 37% of the visible pixels, against 78% on the kelp decoys), as at bed edges
or in thin canopy, where a one-day 0.6 m snapshot, a quarterly 30 m map and a small offset between grids can all
differ; the cells only Kelpwatch calls kelp were denser in 2022 (median 60%) and on the 16 such census chips of 2024
(90%). This look does not separate those causes.

The seven hand-label sets (labels, keys and chips) are also in a Hugging Face dataset (labels under CC BY 4.0),
`2imi9/kelpcheck-hand-labels` (1,254 files, 853 MB; the first three uploaded on 2026-11-28 by
`cluster/hf_hand_labels_upload.sh`, the 2020 set added on 2026-11-30 by `cluster/hf_hand_labels_add_2020.sh`, and sets
P, Q and R, below, on 2026-12-02 by `cluster/hf_hand_labels_add_landsat.sh`; its card is
`docs/hf_hand_labels_card.md`). The example figure was added on 2026-11-30.

## Landsat-on-NAIP sets P, Q and R (exploratory_landsat_naip.md; AICR jobs 2005200 and 2012329, 2026-12-01)

The plan is [`exploratory_landsat_naip.md`](../protocols/exploratory/exploratory_landsat_naip.md), frozen by 5e1d0f4,
with its estimate code brought in line with it in 5b2efad before any label was saved. In each year it labels every
kept cell where the 3-of-5 call of a Landsat arm (`s2`, `s2l8` or `l8`) differs from Kelpwatch and no earlier chip
covers the cell, so that with the earlier sets every cell where any of the four OlmoEarth maps differs from Kelpwatch
is labeled. The readings are in [Landsat](landsat.md).

- Chips (job 2005200, CPU, 5 min): 75 cells to label in 2024, 53 in 2022 and 61 in 2020. Each set adds 5 kelp and 5
  no-kelp decoys (cells where Kelpwatch and all four OlmoEarth maps agree and no chip covers the cell) and 10 repeats
  of census cells: 95, 73 and 81 chips, sets `e3f9bdb83eca5a4c` (P), `3351189644ea1cbd` (Q) and `4bda7310e4ff0659`
  (R). They were fetched and drawn as each year's earlier chips were: 2024 from USDA's image service with the first
  set's contrast stretch, 2022 and 2020 from the same Planetary Computer quarter quads with each year's own stretch.
- Labels: `hand_labels/naip2024_landsat/labels_e3f9bdb83eca5a4c.csv`, `naip2022_landsat/labels_3351189644ea1cbd.csv`
  and `naip2020_landsat/labels_4bda7310e4ff0659.csv`, committed (f9bf5b5, cc78729 and 70ee10e) before the estimate
  read any key. The saved times span 12 min 35 s, 8 min 32 s and 7 min 18 s. P: Kelp 66, Little kelp 16, No kelp 7,
  Can't tell 6; Q: 56, 9, 5 and 3; R: 60, 9, 5 and 7.
- Checks (job 2012329): a clear decoy label matched the class all five maps give on 9 of 10 (P), 8 of 8 (Q) and 6 of 8
  (R), 23 of 26 together (88%); a repeat kept its first label's class on 10 of 10, 8 of 10 and 9 of 10, 27 of 30
  together (90%). Neither check flags over the three sets (the flag is below 80%).

## A random sample of the cells where the maps agree (exploratory_random_sample.md; drawn, not labeled)

The plan is [`exploratory_random_sample.md`](../protocols/exploratory/exploratory_random_sample.md), frozen by
72ceed0, with its chip and estimate code in f5e443f (a code review found no error that would change a result). It was
to label a random sample of the kept cells where all five maps agree and no chip covers the cell, to give each map's
match with NAIP on all kept cells rather than only where two maps differ. Chip job 2008899 (CPU, 5 min 30 s, 56 tests
passed) split the 30,246 kept cell-quarters of 2024, 2022 and 2020 into the census (774), cells labeled earlier
(390), all kelp (5,265), near none (4,514; every map calls none, within two cells of a kept cell some map calls kelp)
and far none (19,303). It drew 40, 100 and 100 cells of the last three over the three years together and added 20
repeats per year: sets S (2024, 91 chips, `dd81d06f1e621f9f`), T (2022, 102, `86204b65270e991a`) and U (2020, 107,
`b160fa408ebda3ee`).

On 2026-12-01, after labeling P, Q and R, the owner decided not to label S, T and U. None of their chips is labeled
and none of the plan's lines was computed, so the sample has no result. The chips, keys, plan and code are kept.
