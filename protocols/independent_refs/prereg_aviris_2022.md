# Preregistration: AVIRIS-NG 2022 as a second fine-scale reference

Written on 2026-12-02, before any AVIRIS-NG pixel is read. It is frozen by the git commit that adds it.

## Why

Every check of the maps on fine imagery so far rests on NAIP: one snapshot a year, read by eye by one labeler. A map
trained or tuned on NAIP labels can only be shown closer to NAIP when it is judged on NAIP. NASA's SHIFT campaign flew
AVIRIS-NG, an imaging spectrometer (425 bands from 380 to 2500 nm, pixels of about 4.8 m), over both test coasts on
nine days in April and May 2022. Read by a fixed rule that no label and no map shaped, its canopy is a second reference
for 2022 that is not made from Landsat, Sentinel-2 or NAIP and needs no labeling. It covers whole coasts, so it can
judge every kept cell it observes, not only the cells where two maps differ.

## What is known when this is written

- The three NAIP censuses (`docs/hand_labels.md`). In 2022, on 9,816 kept cells, the base runs (3 of 5) and Kelpwatch
  differ on 166: OlmoEarth right on 17, Kelpwatch on 129, `?` on 20, so Kelpwatch is closer to NAIP (-1.34 to -0.94
  points). Where only Kelpwatch calls kelp, NAIP shows Kelp on all 128 clear cells. In the 2022 Landsat-on-NAIP lines
  (`docs/landsat.md`), the `s2l8` map is closer to NAIP than the `s2` map (+0.55 to +0.90 points) and Kelpwatch is
  closer than `s2l8` (-0.55 to -0.16). Against Planet and the divers, no clear difference between OlmoEarth and
  Kelpwatch.
- Of AVIRIS-NG, only metadata and documents. NASA's catalog (CMR, collection C3834287411-ORNL_CLOUD) lists 36 scenes
  over the middle coast's extent and 79 over the far coast's from April to June 2022: 102 distinct scenes with 107 GB of
  reflectance files, flown on 5, 12, 20 and 29 April and 3, 11, 12, 17 and 29 May, none in June. The extents are
  rectangles, so some of these scenes may hold no kept cell. The ORNL DAAC user guide gives the file layout used below.
  To test the access token, the first 1 KB of one scene's YAML file and of its quicklook GeoTIFF was fetched and thrown
  away unread. No AVIRIS-NG image (reflectance, quicklook or the public browse JPEGs) has been viewed.

## Data

- **AVIRIS-NG:** SHIFT: AVIRIS-NG L2A Orthorectified Surface Reflectance, V2 (Brodrick et al. 2025, ORNL DAAC,
  doi:10.3334/ORNLDAAC/2431), free with an Earthdata login. Each scene's `RFL_ORT.nc` holds `reflectance` (425 bands),
  `wavelength`, `easting` and `northing` (pixel centres in UTM, WGS84) and `transverse_mercator`; no data is -9999. The
  reflectance comes from ISOFIT's optimal estimation. Every scene dated 1 April to 30 June 2022 whose catalog footprint
  touches a kept cell is used. Each file is checked against its catalog SHA-512; a file that fails is downloaded once
  more, and if it fails again, or the catalog gives no checksum, the scene is left out and listed. The training coast is
  not used.
- **Cells:** the 9,816 kept cells of the 2022 census, on the middle and far coasts, where no run trained.
- **Maps,** all for 2022 Q2 on those cells:
  - Kelpwatch: its class (kelp at 20% canopy or more, no kelp at 0), as in the census;
  - `ts_base`, `s2`, `s2l8` and `l8`: the 3-of-5 calls of `protocols/exploratory/exploratory_landsat_naip.md` (a run
    with no call counts as not calling kelp);
  - KD: Q1's index for 2022 Q2, computed from the `predict_2022` windows exactly as
    `protocols/hand_labels/prereg_hand_labels_2020.md` computes the 2020 KD map, with the same cutoff (0.01157).
- **NAIP hand labels of 2022:** sets Y and Q, joined to their cells through the keys on AICR (where a cell was shown
  twice, its first label).
- **Tide:** NOAA CO-OPS station 9411340 (Santa Barbara), verified six-minute water level above MLLW, free.

## The canopy rule

Its numbers were chosen here, before any pixel was read, and none is tuned on a label, a map or an AVIRIS-NG value.
Kelpwatch's 1984 to 2026 record is used only to say where kelp has ever been mapped: the background lies outside its
habitat cells and the endmember inside them. No 2022 value of any map sets anything.

1. **Bands.** For each window, the mean reflectance of the bands whose centre wavelength falls in it: blue 440 to 460
   nm, red 655 to 675, near-infrared (NIR) 845 to 875, SWIR-1 1230 to 1250 and SWIR-2 1590 to 1610. A window's
   wavelength is the mean of those centres.
2. **Valid pixels:** no -9999 in any window, blue at most 0.15 (not cloud, foam, a boat or sand) and SWIR-2 at most
   0.15 (not land, cloud or strong glint). Floating canopy is dark in blue and, being wet, in SWIR-2.
3. **Floating algae index** (FAI; Hu 2009): FAI = NIR - [red + (SWIR-1 - red) x (wl_NIR - wl_red) / (wl_SWIR-1 -
   wl_red)], the near-infrared above a straight line from red to SWIR-1. Water sits below that line (its FAI is about
   -0.66 times its red, since its near-infrared and SWIR-1 are near 0) and floating canopy above it. No map compared
   here uses this index.
4. **Background.** Background pixels are valid pixels 150 to 600 m from the nearest habitat cell's centre and south of
   that cell's square. The coast here faces south, so they lie offshore of the beds, away from the surf and from the
   shore strip that Kelpwatch masks, where no record does not mean no kelp. For each cell, b is the median FAI of the
   scene's background pixels within 1 km of the cell's centre and s = 1.4826 x their median absolute deviation from b;
   with fewer than 2,000 such pixels, all of the scene's background pixels are used. A scene with fewer than 5,000
   background pixels is left out and listed.
5. **Canopy pixels:** valid pixels with FAI above both 0 and b + 5s, and NIR above red. Water, glint, haze and foam
   have NIR at or below red; floating canopy has it well above red even when it covers part of a pixel.
6. **Endmember:** one value, e, the 90th percentile of FAI - b among interior canopy pixels (canopy pixels whose eight
   neighbours are canopy pixels), pooled over all dates and all scenes that pass step 4, and taken only inside habitat
   cells whose eight neighbouring 30 m squares are habitat cells too (bed interiors, away from the shore). With fewer
   than 2,000 such pixels, the job stops.
7. **Pixel cover:** 0 for a pixel that is not a canopy pixel, otherwise min(1, (FAI - b) / e).
8. **Pixels to cells:** a pixel belongs to the cell whose 30 m square, centred on the cell's x and y in EPSG:32611 as
   the NAIP chips use them, holds the pixel's centre after an exact transform from the scene's UTM zone. A scene
   observes a cell if the square holds at least 25 pixel centres, none of them -9999 in any window, at least 75% of
   them valid, and the cell's s is at most 0.01. When several scenes of one date observe a cell, the one with the most
   valid pixels there counts (ties: the earlier).
9. **Two values per cell and date:** rule A, the mean pixel cover over the valid pixels, a fractional cover like
   Kelpwatch's; rule B, the share of the valid pixels that are canopy pixels, a footprint like Planet's. Near the 20%
   line, A is strict and B generous.
10. **Q2 class:** under each rule, the mean of the cell's values over the dates that observe it (Kelpwatch's Q2 value
    is likewise a mean of clear passes). Kelp if it is 0.20 or more, No kelp if it is under 0.03 (less than about one
    pixel of canopy), `?` in between. N is the number of kept cells observed on at least one date; a kept cell that no
    date observes is left out of every line below.

## Checks, before the decision is read

- **The rule:** on the N cells where the base runs and Kelpwatch agree, under each rule, the AVIRIS-NG class must match
  the maps' class on at least 80% of the clear both-kelp cells and on at least 80% of the clear both-none cells, and at
  least half of the both-kelp cells must be clear. These cells cannot enter A - B, so the check leans toward neither
  map. If either rule fails, the result is that the AVIRIS-NG rule failed its check.
- **Coverage:** N must hold at least half of each coast's kept cells and at least half of the 166 census
  disagreements. Otherwise the result is too little coverage.

In either case no decision is read, every line below is still reported, and NAIP's answer for 2022 stands alone.

## Main measure and decision

Over the N cells, the census of the base runs against Kelpwatch, as in amendment 4 of the 2024 hand-label plan but with
AVIRIS-NG in NAIP's place. On the cells where the two maps differ, OlmoEarth is right on A cells (the AVIRIS-NG class is
the one OlmoEarth gives), Kelpwatch on B cells, and U cells are `?`. The difference in accuracy, OlmoEarth minus
Kelpwatch, lies between (A - B - U) / N and (A - B + U) / N.

- **OlmoEarth closer to AVIRIS-NG** if the lower bound is above 0 under both rules; **Kelpwatch closer** if the upper
  bound is below 0 under both; otherwise **no clear difference**. Requiring both keeps the answer from resting on how
  pixels are turned into cover.
- **Two references,** read now: NAIP named Kelpwatch for 2022. If AVIRIS-NG names Kelpwatch too, Kelpwatch was more
  accurate than OlmoEarth on the N observed cells in 2022 by two fine references made from neither map's sensor. If it
  gives no clear difference, NAIP's answer stands alone. If it names OlmoEarth, the two references disagree and 2022
  has no answer.

## Also reported, with no decision

Every line is given under both rules unless it says otherwise.

1. **NAIP on the same cells:** the 2022 census restricted to the N cells, beside the line above.
2. **NAIP against AVIRIS-NG** on every 2022 cell with a NAIP label: the four NAIP classes against the three AVIRIS-NG
   classes, from the Q2 value and from the observing date nearest 17 May (NAIP flew 13 to 21 May on these coasts; ties:
   the earlier); the share that agree where both are clear; and on the decoys, how often a clear AVIRIS-NG class
   matches the class the maps give, for set Y (two maps) and set Q (five maps) apart, flagged below 80%.
3. **Other pairs,** by the same census: `s2l8` against `s2`, `l8` against `s2`, `s2` against `ts_base`, KD against
   `ts_base`, and `s2`, `s2l8`, `l8` and KD each against Kelpwatch.
4. **Each map's own accuracy:** precision, recall and F1 against AVIRIS-NG's Kelp and No kelp (`?` left out), both
   coasts together and each alone.
5. **Confidence:** for each base run, the AUC of u = 1 - |2P - 1| for its errors against AVIRIS-NG (clear cells; its
   call is `pred` and P the `prob` column of `ts_base_<i>_2022Q2_cells.csv`), three ways: (a) over all clear cells,
   comparable with Q2b only; (b) over the clear cells among the 166 census disagreements, pooled, comparable with
   NAIP's 2022 line (0.11 to 0.29); (c) on those cells, like with like, as question 2 of
   `prereg_hand_labels_2020.md`. Intervals, and the conditions for giving a line (at least 10 errors and 10 right
   calls, 10 along-shore runs, at most 100 resamples left out), as that question 2. Every AUC is printed with its error
   count.
6. **By date:** the main census from each date alone, for dates that observe at least half of the N cells, with the
   tide at each of that date's scenes (at its catalog start time, to the nearest six minutes) and the mean rule A cover
   of the cells it observes.
7. **Cover against cover:** Spearman's rho between Kelpwatch's 2022 Q2 canopy fraction and the rule A Q2 value, over
   the N cells and over every observed habitat cell of the two coasts with a Kelpwatch value (the cells between 0 and
   20% included).
8. **Variants of the main census:** rule A with the endmember at 0.8 and at 1.2 times its value; every cell whose Q2
   value lies within 0.05 of 0.20 moved to `?`; only the cells observed on at least three dates; only the May dates (3
   to 29 May, around NAIP's 13 to 21 May); without the kept cells that have a neighbouring 30 m square outside the
   water polygon (the shore cells); and with every pixel centre moved 10 m north, south, east and west in turn (four
   runs; the range of the bounds is given).
9. **The rule's record:** per scene, the spread of b and s over its cells, the pixel counts, the share of background
   pixels that pass step 5, the pixels the two extra conditions of step 5 remove, and the scenes left out with the
   reason; the endmember per date (reported only) beside the pooled one, with pixel counts; the cells observed per coast
   and date; the kept cells not observed, by coast and by census group (both kelp, both none, only OlmoEarth kelp, only
   Kelpwatch kelp); and the share of habitat pixels failing each limit of step 2.

## Later maps

A later map is judged by the same census and the same both-rules decision, against Kelpwatch and against `ts_base`,
on the same N cells. It is a preregistered line only if its own plan and this pairing are named in an amendment
committed before the reference job runs; a map frozen later is judged as exploratory. The AVIRIS-NG values are never
used to train, tune or choose any map, checkpoint or cutoff. For runs whose labels come from a rule tuned on the 2022
hand labels, each line is also given without the 2022 labeled cells (sets Y and Q). The rule above does not change for
any map.

## Blinding

No one views AVIRIS-NG imagery of the channel (reflectance, the quicklook GeoTIFFs or the public browse JPEGs) before
the results are committed to git. The reference code is written and tested on synthetic scenes only, no AVIRIS-NG pixel
is read before job 2 below, and no job draws an image of a scene.

## Expectation (written before any of it is computed; not a test)

AVIRIS-NG shows canopy on most cells only Kelpwatch calls kelp, as NAIP did, so Kelpwatch comes out closer under both
rules. Where NAIP and AVIRIS-NG are both clear they mostly agree, and they differ most on thin canopy near the 20%
line. Over all clear cells (line 5a) the runs' confidence finds their AVIRIS-NG errors, since errors sit on bed edges
where every map is unsure; on the disagreements (5b and 5c) it points to them weakly or not at all, as on NAIP in 2022.

## Known limits

- Like NAIP, AVIRIS-NG sees only canopy at the surface, through tides and currents, on nine days in April and May.
  Kelpwatch and Sentinel-2 span April to June and no June day was flown; if canopy grew into June, this lowers
  AVIRIS-NG cover against every map that calls kelp.
- The reference is a rule, not ground truth. Its background, its conditions, the endmember and the class lines move the
  cover; the two rules and the variants show by how much. Canopy just under the surface is missed by every optical
  reference alike, so agreement among them is not proof.
- It reads the same physics as the maps (canopy brighter than water in the near-infrared), at 4.8 m instead of 10 or
  30 m.
- Intertidal plants exposed at low tide (surfgrass, algae on rock) read as canopy. The shore-cell variant and the tide
  by date show how much this matters.
- The user guide reports one- to two-pixel shifts between dataset versions and gives no absolute accuracy. The shifted
  variants show what a 10 m offset does.
- The guide does not describe how glint over water is handled. The local background, the conditions of step 5 and the
  bright-pixel limits are the guard, and a cell with a wide background is not observed.
- Kept cells leave out the cells where Kelpwatch's cover is above 0 and under 20%, and none for OlmoEarth, so each
  map's own accuracy here favours Kelpwatch, as in the censuses.
- Only 2022, only the two test coasts, only the census's kept cells.
- Where NAIP and AVIRIS-NG differ, neither can say which is wrong.

## Run, after the freeze (each AICR job needs the owner's go-ahead with its cost)

1. `cluster/slurm/aviris_download.sbatch`, one CPU job with network, running `python -m kelp aviris-download`: lists
   from NASA's catalog the scenes of 1 April to 30 June 2022 whose footprints touch a kept cell, downloads each
   `RFL_ORT.nc` with the Earthdata token in `~/.earthdata` (mode 600, read as text and never printed), checks it
   against the catalog's SHA-512, and fetches the tide series. It reads no pixel. About 100 scenes and 107 GB, to
   scratch.
2. `cluster/slurm/aviris_estimate.sbatch`, one CPU job without network. It first checks its inputs (the 2022 Q2 cells
   files of the 20 runs of `ts_base`, `s2`, `s2l8` and `l8`, the `predict_2022` windows for KD, the keys of sets Y and
   Q, and the tide series) and stops before reading any scene if one is missing. Then `python -m kelp aviris-reference`
   applies the rule and writes the two values per cell and date, and `python -m kelp aviris-estimate` computes the KD
   map, joins the maps, the NAIP labels and their keys, and writes `outputs/aviris/results.json` (with the git commits
   of this plan and of the code) and `cells.csv`. The only random draws are the bootstrap's, seeded as above.

The reference and estimate code is committed before job 2. A job that crashes is rerun with the same commit. If a bug
is fixed after any result has been read, both results are reported and the first is named.
