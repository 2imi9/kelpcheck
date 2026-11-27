# Hand labels on NAIP 2024 (AICR jobs 1682812, 1731043, 1734047 and the census, 1933880)

Moved from the README as written.

The protocol is `prereg_hand_labels_2024.md` with amendments 1 to 3 (`prereg_hand_labels_2024_amendment1.md`,
`prereg_hand_labels_2024_amendment2.md`, `prereg_hand_labels_2024_amendment3.md`). On each chip the labeler clicks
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

Plan: `prereg_hand_labels_2024_amendment4_census.md`. The 188 new chips (118 disagreements, 50 new decoys, 20 repeats)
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

The details were fixed in `exploratory_naip_confidence_2024.md` (SHA-256 `05abb403…5994`) after the key was read; no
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
