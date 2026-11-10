# Exploratory: SKeMa on the same coasts and scenes (README "Still to do" item 5)

Written on 2026-11-10, before the job ran. This file's SHA-256 is recorded in README.md, and
`cluster/slurm/28_skema.sbatch` checks it, the code and every input by SHA-256 before anything runs. Any fix goes into
a dated amendment file with its own SHA-256; this file stays as it is.

Nothing here is preregistered: no number carries a decision, and none changes a label or an earlier result.

What was known when it was written:
- The hand-label key, the labels and both NAIP results had been read (AICR jobs 1731043 and 1734047).
- Job 1734047 listed the Sentinel-2 scenes each predict_2024 window read. No SKeMa output existed.

## Question

SKeMa (Ghanbari et al. 2026, Remote Sensing 18(20):3604) is a Sentinel-2 kelp model trained on ten British Columbia
scenes. Used as released, on the scenes the base local runs read, how well does it agree with Kelpwatch on the middle
and far coasts, next to those runs?

## Model

- SKeMa v0.4.0, Sentinel-2-only model: `skema-kelp==0.4.0` from PyPI (github.com/m5ghanba/skema, tag v0.4.0, MIT).
- Weights: `modelS2Only.pth` from huggingface.co/m5ghanba/SKeMa at commit
  `0fad01a1cf9a0db152ac6c0e8e43d03a8a7e3123` (CC BY 4.0), 134,202,838 bytes, SHA-256
  `cc1fba3bbc7dbc97aade8872e06677d2907b3b92f1cb66d79b18fafb3ec78529`.
- Run on CPU through SKeMa's own `segment()`: 512 px tiles every 256 px, halo 64, batch 8, kelp where the stitched
  probability is above 0.5. Its loader reads the checked weights file and downloads nothing.
- P(kelp) per pixel is read from SKeMa's own stitched sums in that same run (a pass-through on `_process_batch`). The
  job stops unless P > 0.5 equals the map SKeMa wrote at every pixel, which also shows that SKeMa's British Columbia
  masks changed nothing.
- The full models need British Columbia bathymetry and substrate and are not run. Nothing is fine-tuned.
- If the weights do not load with SKeMa's own loader, the job stops; there is no workaround.

## Imagery

- Planetary Computer Sentinel-2 L2A: the scenes rslearn chose for each predict_2024 window and period (each window's
  `items.json`), all processing baseline 05.10.
- A scene is used as the tile of the window's own UTM zone from the same pass: T10SGD in zone 10, T11SKU in zone 11.
  So SKeMa sees unresampled pixels on the window's own 10 m grid.

| Windows | Scenes rslearn read | Scenes SKeMa gets |
|---|---|---|
| 66 in zone 10 | T10SGD: 10 April, 25 May, 19 June | the same |
| 53 in zone 11 (west of about 119.64 W) | T10SGD, reprojected: the same dates | T11SKU of those passes |
| z11_201_2977 | T10SGD, then T11SKU where T10SGD ends (19, then 29 June) | T11SKU: 10 April, 25 May, 19 June (a pixel with no data on 19 June would take 29 June) |
| 19 in zone 11 | T11SKU: 10 April, 25 May, 29 June | the same |
| of those, z11_212_2972 in June | 16 June (orbit 27), then 29 June | the same |
| 14 easternmost, far coast | orbit 27: 2 April (T11SKU or T11SKT), 7 May, 16 June | T11SKU of those passes |

- Ten scenes: T10SGD on 10 April, 25 May and 19 June; T11SKU on 10 April, 25 May, 19 June and 29 June (orbit 70, whole
  tile) and on 2 April, 7 May and 16 June (orbit 27, which covers only the east quarter of the tile). No window read
  T11SKU of 19 June itself; it is `S2A_MSIL2A_20240619T183921_R070_T11SKU_20240620T022222`.
- Each scene is read over a box: the windows that list it, plus at least 5,120 m (one SKeMa tile) on every side, with
  its corner on a multiple of 256 px from the scene's corner. SKeMa cuts tiles every 256 px from the raster's corner,
  so the tiles that reach a window are the ones a whole-scene run would cut, and none of them is padded. The job stops
  if a box cannot keep that margin. 1,324 tiles in all.
- Files as SKeMa's own extraction writes them: B02, B03, B04, B08 at 10 m and B05, B06, B07, B8A, B11, B12 at 20 m;
  raw value minus 1000, clipped at 0; uint16; no nodata tag.
- No cloud, land, depth or glint mask goes into the model.
- Reader check. For every window period whose only item is its own zone's tile, the new B02, B03, B04 and B08 must be
  within 1 DN of the stored ones on at least 99.9% of pixels (rslearn stores a dark valid pixel as 1 where SKeMa's rule
  gives 0). The job stops otherwise, or if fewer than 10 window periods per zone can be checked. For the other window
  periods (the other zone's tile, or more than one item), the median absolute difference is reported only.

## Map

- Per window and period: the period's scenes in rslearn's order; each pixel takes P from the first scene that has
  data there (all five bands above 0).
- Per pixel: the mean P over the periods that have a value; kelp where the mean is above 0.5.
- A second map, fixed here: the same mean over the periods that Sentinel-2's scene classification does not mark as
  cloud shadow, cloud or cirrus (classes 3, 8, 9, 10). A pixel with no such period keeps the plain mean.
- Both are written on the base runs' 10 m grid, one file per UTM zone. The job stops if a pixel of the sea polygon
  gets no value (the check `cluster/export_maps.py` makes for the base runs).
- Cells as script 08, unchanged: kelp_frac, mean P and coverage per 30 m cell, scored where coverage is at least 0.5.

## Comparison with Kelpwatch, 2024 Q2

Cells: Q1's scored cells of the middle (4,928) and far (5,476) coasts, out of its 21,775, and that set's west-coast
train cells for the cutoff. A cell that a SKeMa map does not cover is left out and counted. Per coast, on the
plain-mean map:

1. Main, as Q1's fair comparison: a cell is kelp when its mean P is at or above the cutoff with the best F1 on the
   west coast's train cells. Precision, recall and F1, and the base local runs' mean F1 (own call) minus SKeMa's with
   script 20's 95% interval (1,000 resamples of along-shore runs, seed 0, cutoff held fixed).
2. As released: kelp when at least half the cell is mapped kelp (kelp_frac >= 0.5), the rule every other map uses.
3. Footprint rule: kelp_frac >= 0.2, Kelpwatch's own threshold. SKeMa maps canopy and was not trained on whole cells.
4. Upper limit: the best cutoff on the test coast itself.
5. Without a cutoff: average precision of the cell mean P, beside the base runs' (as script 14).

Also reported:
- Rows 1, 2, 3 and 5 for the cloud-skipping map.
- Rows 1, 2 and 3 on the plain-mean map for the far coast without the cells of the 14 windows that read only
  orbit-27 scenes (cell centre at or east of x = 273,920 m in EPSG:32611).
- Each scene's share of cloud shadow, cloud and cirrus over the windows that list it.

Row 1 on the plain-mean map is the main result. No other row is picked afterwards in its place.

## NAIP cells, counts only

- SKeMa's call by rows 1 and 3, on the plain-mean map, for the 150 hand-labeled cells (the labels call Kelp at 20%
  canopy).
- On the 100 disagreements: which map SKeMa sides with, and how often it matches NAIP (Little kelp counted wrong, then
  right, as for the base runs), by direction. On the decoys, by kind (both maps kelp, both maps none): the same
  counts; 42 of the 50 decoys have a clear label.
- A hand-labeled cell that a SKeMa map does not cover is left out and counted, as above.
- These cells were drawn where OlmoEarth and Kelpwatch disagree, and the key was read before this was planned. They do
  not measure SKeMa's accuracy.

## Not reported

SKeMa's calibration and check-here-first (its P comes from a Tversky loss and is not a calibrated probability);
`oe-inferencex grade` on the 150 cells; single-period maps; other years.

## Reading

- Kelpwatch is the reference, not the truth. The base runs were trained to reproduce Kelpwatch on the neighbouring
  coast and SKeMa was not, so a gap in F1 is a gap in agreement with Kelpwatch.
- SKeMa was trained on ten British Columbia scenes (July to early September, tide below 2 m, bull and giant kelp, only
  tiles that hold kelp, a loss that penalizes misses). Its published precision never counted kelp-free coast. Here it
  sees April to June, giant kelp and long kelp-free stretches.
- Averaging over periods is this thesis's choice; SKeMa maps one scene at a time.
- Orbit-27 scenes end 0.5 to 2 km west of the westernmost of the 14 easternmost windows (by the catalogue
  footprints). For the western part of those windows SKeMa's tiles hold empty pixels, as they would for anyone who
  runs it on those scenes.
- T11SKU in place of T10SGD or T11SKT is the same pass but a separate atmospheric correction.
- One quarter of one year.

## Order of the job (it stops at the first failure)

1. SHA-256 of this note, the code, the reused scripts and every input; the output folders must not exist.
2. Build `$PROJ/venv_skema` (skema-kelp needs numpy below 2), fetch the weights at the pinned commit, check their
   SHA-256, load the model with SKeMa's loader, check that its British Columbia masks leave a square of each zone's
   coast unchanged, and time one batch of 8 tiles. Stop if 1,324 tiles would take over 2 h.
3. Read the ten scenes; reader check.
4. SKeMa on each scene; the P > 0.5 check.
5. Maps; the sea-pixel check.
6. Script 08 on both maps; `scripts/26_skema_compare.py`.

A failed check is not answered by rerunning with other settings.

## Outputs

`$PROJ/results/skema_2024/` on AICR (the job stops if it exists): the scene list and boxes (`scenes.json`), the reader
check, each scene's P and SKeMa's own map, both maps per zone, the cells files, and in `compare/`
`skema_vs_kelpwatch_2024Q2.csv`, `skema_naip_2024.csv`, `skema_naip_cells.csv` and `results.json`; also the venv's
package list and a SHA-256 list. The band files stay on scratch.

## Credit

SKeMa weights: DOI 10.57967/hf/6790. Paper: doi:10.3390/rs18203604. Imagery: contains modified Copernicus Sentinel
data (2024). The thesis must say that P was read through a wrapper, since SKeMa's own tool writes only the 0.5 map.
