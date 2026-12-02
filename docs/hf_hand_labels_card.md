---
pretty_name: KelpCheck hand labels on NAIP
license: cc-by-4.0
size_categories:
- 1K<n<10K
task_categories:
- image-classification
- image-segmentation
tags:
- remote-sensing
- kelp
- naip
- aerial-imagery
- santa-barbara-channel
configs:
- config_name: naip2024_first
  data_files: naip2024_first/labels_830c1342a72bfe59.csv
- config_name: naip2024_census
  data_files: naip2024_census/labels_94231a9bf0fdcbbb.csv
- config_name: naip2022
  data_files: naip2022/labels_7e6cda86e4f79144.csv
- config_name: naip2020
  data_files: naip2020/labels_890fe267af2e5124.csv
- config_name: naip2024_landsat
  data_files: naip2024_landsat/labels_e3f9bdb83eca5a4c.csv
- config_name: naip2022_landsat
  data_files: naip2022_landsat/labels_3351189644ea1cbd.csv
- config_name: naip2020_landsat
  data_files: naip2020_landsat/labels_4bda7310e4ff0659.csv
---

# KelpCheck hand labels on NAIP

Hand labels of floating giant kelp canopy on NAIP aerial images (0.6 m) in the Santa Barbara Channel, made for the
KelpCheck project. Each chip is centred on one 30 m cell where a kelp map from OlmoEarth (a Sentinel-2 model
fine-tuned on Kelpwatch labels) and Kelpwatch disagree in the second quarter (April to June) of a year, plus decoy
cells where the two maps agree. In 2020 the chips also cover cells where OlmoEarth and a simple Sentinel-2 index
(KD, band 6 minus band 4) disagree, and the decoys are cells where all three maps agree. Sets P, Q and R (2024, 2022
and 2020) add every cell where one of three more OlmoEarth maps, made for a Landsat comparison (Sentinel-2 alone,
Sentinel-2 with Landsat 8/9, Landsat 8/9 alone), differs from Kelpwatch and no earlier chip covers it. One labeler (the
author) marked the canopy pixels in each cell without seeing any map's call, the chip's stratum, or any other
information about the cell.

The labels and keys are released under CC BY 4.0. The chips are NAIP imagery (USDA), which is in the public domain.

## Example

![Four chips, one per class, each shown in true color and color infrared, with the labeling view of its 30 m cell](figures/hand_label_examples.png)

One chip per class, chosen from the label files alone by fixed rules over the first four sets, not by eye. Kelp: no white
pixels, the canopy in one piece, its share of the cell closest to half (H024, 2024). Little kelp: no white pixels, the
canopy in one patch, its share closest to 10% (Y107, 2022). No kelp: no canopy or white pixels, the first in id order
in the 2024 first set (H028). Can't tell: the most white pixels (Y066, 2022), which cover 67% of the cell, so less than
half of it can be read. (a) True color, 300 m across, with the labeled 30 m cell outlined in yellow. (b) Color
infrared (near-infrared, red, green), where canopy shows red. (c) The view the labeling page showed: the cell (50 x 50
pixels at 0.6 m) and 9 m around it, in color infrared, each pixel drawn as a block as on the page. Pixels marked as
canopy are filled light green with a green outline, white pixels (glare or foam, counted as neither) are light blue,
and the dashed lines are the Sentinel-2 10 m pixel edges. Cell centres sit on multiples of 30 m in UTM zone 11N and
those edges on multiples of 10 m, so the edges fall 5 m inside each cell edge: a cell holds two whole Sentinel-2
pixels and two halves each way. Only the cell in the middle of each chip is labeled.
The figure is made by `docs/figures/readme/source/make_hand_label_examples.py` in the KelpCheck code.

## The sets

| Folder | NAIP year | Chips | What they are | Protocol |
|---|---|---|---|---|
| `naip2024_first/` | 2024 | 150 (ids `H001` on) | A sample of 100 of the 218 disagreements of 2024 Q2, with 50 decoys | `prereg_hand_labels_2024.md`, amendments 1 to 3 |
| `naip2024_census/` | 2024 | 188 (ids `C001` on) | The other 118 disagreements of 2024 Q2 (a census with the first set), 50 new decoys and 20 repeats of first-set chips | amendment 4 |
| `naip2022/` | 2022 | 216 (ids `Y001` on) | All 166 disagreements of 2022 Q2 (a census) and 50 decoys | `prereg_hand_labels_2022.md` |
| `naip2020/` | 2020 | 411 (ids `X001` on) | All 190 OlmoEarth and Kelpwatch disagreements of 2020 Q2 (a census), 171 more from a sample of 200 of the 490 OlmoEarth and KD disagreements (the other 29 are in both), and 50 decoys | `prereg_hand_labels_2020.md` |
| `naip2024_landsat/` | 2024 | 95 (ids `P001` on) | Set P: the 75 cells where a Landsat-comparison map differs from Kelpwatch and no earlier chip covers it, 5 kelp and 5 no-kelp decoys, and 10 repeats of earlier chips of census cells | `exploratory_landsat_naip.md` |
| `naip2022_landsat/` | 2022 | 73 (ids `Q001` on) | Set Q: 53 such cells, 10 decoys and 10 repeats | `exploratory_landsat_naip.md` |
| `naip2020_landsat/` | 2020 | 81 (ids `R001` on) | Set R: 61 such cells, 10 decoys and 10 repeats | `exploratory_landsat_naip.md` |

The protocols are in `protocols/`. Each was frozen before its chips were made.

## Files

Each set folder holds:

- `labels_<set>.csv`: the labels as saved by the labeling page. `<set>` is the first 16 hex digits of the SHA-256 of the
  set's PNGs joined in `chips/index.js` order, so a label file names the exact chips it was made on.
- `key.csv`: what the labeler did not see, one row per chip.
- `chips/`: the chips as PNGs, and `index.js` with the chip order and the set id.
- `naip2022/` and `naip2020/` also have `quads.csv` (the NAIP quarter-quads used, with dates and footprints). They and
  the three Landsat sets have `summary.json` (the chip job's counts and the display stretch).

`tools/label.html` is the labeling page. It expects the chips in a `chips/` folder next to it, with `chips/data/`
holding each PNG as base64 JavaScript, which is not included here.

### Chips

Each PNG has two panels of 500 × 500 pixels (300 m at 0.6 m), 12 pixels apart: true color on the left and color
infrared (near-infrared, red, green) on the right. The 30 m cell (50 × 50 pixels) in the middle is outlined in yellow.
The colors are stretched for display, as each protocol says; each Landsat set is drawn as its year's earlier chips.
In 2022 and 2020 a pixel with no NAIP would be grey; no chip of either year has any.

### Label columns

| Column | Meaning |
|---|---|
| `id` | Chip id |
| `label` | `kelp`, `little` (little kelp), `none` (no kelp) or `cant` (can't tell) |
| `kelp_px` | Canopy pixels in the cell (of 2500) |
| `white_px` | White pixels in the cell (glare or foam: red, green and blue all at least 150 on the display), which count as neither |
| `picks` | The canopy colors the labeler clicked, `r g b n` display values 0 to 255, picks separated by vertical bars |
| `tolerance` | The color distance (over the four values) within which a pixel counts as a picked color |
| `color_px` | Cell pixels marked by the picked colors alone |
| `changed_px` | Cell pixels the labeler changed by hand after the color marking |
| `labeled_at` | When the chip was marked done or last changed (UTC) |
| `mask` | 2500 digits, 1 = canopy, row by row from the cell's north-west corner |
| `white_mask` | The same layout, 1 = white |

The class follows from the pixels. With v the cell's pixels that are not white: `cant` if v is under half the cell,
else `kelp` if the canopy is at least 20% of v, `none` if it is under 1% of v, and `little` in between. The labeler
could also mark a chip `cant` by hand.

### Key columns

| Column | Meaning |
|---|---|
| `id` | Chip id |
| `station` | The cell's id in the project's 30 m grid |
| `coast` | `middle` or `far`, the two test stretches of coast |
| `stratum` | `disagree`, `decoy_kelp` (the maps all call kelp), `decoy_none` (all none) or `repeat` (the census set and the Landsat sets); in place of `disagree`, `kelpwatch_set` or `kd_set_only` in 2020 and `to_label` in the Landsat sets |
| `in_kelpwatch_set`, `in_kd_set` (2020) | Whether the cell is in the OlmoEarth and Kelpwatch census, or in the sample drawn from the OlmoEarth and KD disagreements |
| `kelpwatch_set_row`, `kd_set_row` (2020) | The cell's place in that set (its order in the cells file for the census, in the draw for the sample), -1 if not in it |
| `pairs_row` / `first_id` | The cell's row in the job's list of disagreements, -1 for a decoy (first set and 2022), or the earlier chip a repeat copies (census and Landsat sets) |
| `olmoearth` | OlmoEarth's call for the quarter: 1 = kelp, where at least 3 of the 5 base runs call kelp (`ts_base` in the Landsat sets) |
| `ts_base`, `s2`, `s2l8`, `l8` (Landsat sets) | Each OlmoEarth map's call, 1 = kelp where at least 3 of its 5 runs call kelp: the base runs, then the Landsat comparison's Sentinel-2 alone, Sentinel-2 with Landsat 8/9, and Landsat 8/9 alone |
| `kelpwatch` | Kelpwatch's call for the quarter: 1 = kelp |
| `kd` (2020) | KD's call for the quarter at the cutoff set on the 2024 train coast: 1 = kelp |
| `ts_base_0` to `ts_base_4` | Each of the 5 OlmoEarth base runs' call |
| `ls_s2_0` to `ls_s2_4`, `ls_s2l8_0` to `ls_s2l8_4`, `ls_l8_0` to `ls_l8_4` (Landsat sets) | Each run's call in the Landsat comparison, -1 where a run has no call |
| `x`, `y` | Cell centre, EPSG:32611 (UTM zone 11N), metres |
| `lon`, `lat` | Cell centre, WGS84 |
| `exposure_dates` (2024) / `quad_dates` (2022, 2020) / `dates` (Landsat sets) | NAIP flight date(s) under the chip |
| `quads_used`, `grey_px` (2022, 2020 and the Landsat sets) | The NAIP quarter-quad(s) the chip was read from (in the Landsat sets, empty for 2024 and for repeats), and its pixels with no NAIP |
| `refetched_same` (Landsat sets) | For a repeat, whether its NAIP pixels fetched again equal its first chip's |

## What the labels found

Where two maps disagree, which one matches NAIP (each `?` counted both ways):

- 2024 Q2, all 218 disagreements: no clear difference. OlmoEarth right on 103, Kelpwatch on 55, 60 little kelp or
  can't tell. Most disagreements were canopy only OlmoEarth mapped.
- 2022 Q2, all 166 disagreements: Kelpwatch closer. OlmoEarth right on 17, Kelpwatch on 129, 20 little kelp or can't
  tell. Most disagreements were canopy only Kelpwatch mapped, and NAIP shows kelp on 128 of those 135 cells.
- 2020 Q2, all 190 disagreements: OlmoEarth closer. OlmoEarth right on 101, Kelpwatch on 44, 45 little kelp or can't
  tell. Most disagreements were canopy only OlmoEarth mapped, and NAIP shows kelp on 91 of those 122 cells. Where
  OlmoEarth and KD disagree (a sample of 200 of 490), KD is closer: OlmoEarth right on 14, KD on 121, 65 little kelp or
  can't tell.
- Sets P, Q and R, with the earlier sets, label every kept cell where any of the four OlmoEarth maps differs from
  Kelpwatch in 2024, 2022 and 2020 (kept: imaged whole by NAIP in the quarter, a call from every base run, and no
  Kelpwatch canopy above 0 and below 20%). Pooled over the three years (30,246 kept cells), where the Sentinel-2 map
  with Landsat 8/9 added and the Sentinel-2-alone map differ, the first is right on 163 cells, the second on 148, and
  106 are little kelp or can't tell: no clear difference (the accuracy difference lies between -0.30 and +0.40
  percentage points). Both maps are closer to NAIP than the Landsat-alone map.

Decoys matched the class the maps give (both maps, or in 2020 all three) on 42 of 42 clear first-set decoys, 42 of 43 census decoys, 34 of 36 2022
decoys and 42 of 45 2020 decoys. The census set's 20 repeats got the same class 19 times. In sets P, Q and R, decoys
matched the class all five maps give (Kelpwatch and the four OlmoEarth maps) on 23 of 26 clear decoys, and repeats
kept their class 27 of 30 times.

## Limits

One labeler; one NAIP snapshot per place and year (late May to June 2024, mid-May 2022, 21 and 22 May 2020), so NAIP shows one day of a
quarter; little kelp is hard to call at 0.6 m; and the chips are only where maps disagree, plus decoys and repeats, so the
labels are not a random sample of the coast. Sets P, Q and R are exploratory: their plan was written after the Landsat
comparison's preregistered results were read.

## Sources

- NAIP imagery: USDA Farm Production and Conservation Business Center. 2024 from USDA's NAIP image service; 2022 and
  2020 from Microsoft Planetary Computer (collection `naip`).
- Kelpwatch: kelpwatch.org (Landsat-based kelp canopy).
- OlmoEarth: Ai2's OlmoEarth Tiny, fine-tuned by the author on Sentinel-2 with Kelpwatch labels (for the Landsat
  comparison also on Landsat 8/9, with and without Sentinel-2).

Author: Ziming Qi (KelpCheck).
