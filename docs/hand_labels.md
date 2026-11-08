# Hand labels on NAIP 2024 (AICR job 1682812; labels not done yet)

Moved from the README as written.

The protocol is `prereg_hand_labels_2024.md` with amendments 1 and 2 (`prereg_hand_labels_2024_amendment1.md`,
`prereg_hand_labels_2024_amendment2.md`). Each chip's cell is marked automatically: a pixel is canopy when its
near-infrared minus red is closer to the chip's kelp level than to the surrounding water's, and white pixels (glare,
foam) count as neither. The labeler checks the marking, corrects it if needed, and the class follows from the canopy
share of the visible pixels. The imagery is NAIP 2024 (0.6 m, four bands) from USDA's NAIP image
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
2. Now: the chips are in `hand_labels/chips/` (150 PNGs and `index.js`, 101 MB; the set digest checked on the Mac).
   Open `hand_labels/label.html` in a browser (amendment 2's checking page, tested on generated stand-in chips, not
   on the real ones), click "Load chips" once and select all files in `hand_labels/chips/`, check every chip, save the
   CSV into `hand_labels/`, and record its SHA-256 in README.md ("Still to do") before the key is read. About 20 to 40 minutes. The first
   page, which judged classes by eye, is kept as `hand_labels/label_by_eye_superseded.html`; it was opened but saved
   no labels. Amendment 1's painting page was replaced in place by amendment 2's and saved no labels either.
3. `scripts/24_hand_label_estimate.py` via `cluster/slurm/26_hand_label_estimate.sbatch` (CPU, no network), written
   before any label existed, and updated for amendments 1 and 2 (the labels file, the check that each class follows
   from its canopy and white pixels, and the extra measures) before any label was saved. It checks the protocol, both
   amendments, the key and the labels against their SHA-256 (amendment 2's and the labels' go into the sbatch), checks
   the key's two maps against the base runs, fills `reference_class`, and runs `oe-inferencex estimate` and the other
   measures in the protocol and the amendments.
