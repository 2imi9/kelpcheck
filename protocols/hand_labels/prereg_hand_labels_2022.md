# Preregistration: blind hand labels on NAIP 2022, a second snapshot

Written on 2026-11-28. It is frozen by the git commit that adds it, before any 2022 chip is made. The chip script is
committed before the chip job runs, and the estimate script before any label is saved.

Everything not changed here stays as in `prereg_hand_labels_2024.md`, its amendments 1 to 3, and amendment 4 (the
census): how the two maps are made, the classes, the labeling page and how it marks canopy, the blinding, and the key
kept on AICR until the labels are committed to git.

## Why

The 2024 census is the only check of the disagreements on fine imagery that is not made from Landsat, and it is one
snapshot. NAIP was also flown over both test coasts in May 2022, inside Q2, and the base runs now have 2022 Q2 calls
(job 1934136). A census of the 2022 disagreements, on images the labeler has never seen, tests whether the 2024
pattern holds in another year: where only OlmoEarth calls kelp, NAIP mostly shows canopy, and where only Kelpwatch
calls kelp, OlmoEarth's misses are real.

## What is known when this is written

- Every 2024 result: the first 100 labels, the census of all 218, item 7 and the Planet and diver comparison.
- Job 1934136 wrote the base runs' 2022 Q2 scores against Kelpwatch; only the job's last lines were read. Job 1935347
  compared the 2022 maps with Planet's 2022 map, and its results are known.
- The 2022 disagreements between the two maps have not been counted, and no NAIP 2022 pixel has been read. On
  2026-11-28, metadata queries to Microsoft Planetary Computer's NAIP catalog over the channel returned 67 quarter-quad
  images for 2022, all dated 13 to 29 May (and, for 2016 to 2020, dates only). USDA's NAIP image service, used in 2024,
  serves only 2024 here.
- With 27% of the 2024 census marked `?`, the 2022 bounds will most likely also straddle 0. The counts by direction
  are what this check can sharpen.

## Imagery

- NAIP 2022 at 0.6 m (red, green, blue, near-infrared): the USDA quarter quads as Microsoft Planetary Computer serves
  them for free (STAC collection `naip`, cloud-optimized GeoTIFFs, each read with a freshly requested anonymous access
  token). They are in NAD83, UTM zone 10 or 11. Each quad's coordinates are read as WGS84 UTM of the same zone (no
  datum shift; the difference is about a metre) and then warped to EPSG:32611.
- A quad has a pixel if the pixel lies inside the quad's raster and its four bands are not all 0. A quad's coverage is
  taken from its raster's own bounds, not from the catalog footprint.
- Each quad has one date (its STAC `datetime`). A cell is kept only if a 2022 quad's raster covers its centre and every
  2022 quad whose raster touches its 30 m square is dated 1 April to 30 June 2022. All 67 are dated in May, so this
  should leave no cell out; the job reports it.

## Cells and the two maps

- The 2022 Q2 cells of the middle and far test coasts, by the 2024 rules: Kelpwatch kelp (at least 20% canopy) or no
  kelp (0), coverage of at least 0.5 in every base run, a call from every base run, and the NAIP rule above. N is the
  number of kept cells. Unlike 2024, the east end of the far coast is kept, since it was flown in May 2022.
- OlmoEarth: kelp where at least 3 of the 5 base runs call kelp in 2022 Q2. Kelpwatch: its 2022 Q2 label.
- Once the kept cells are fixed, no cell is dropped. Pixels no quad has are drawn grey; if they hide the cell, the
  labeler marks Can't tell.

## Chips

- **Disagreements:** all of them if there are at most 400 (a census). If there are more, 400 drawn by
  `oe-inferencex sample <OlmoEarth map> --other <Kelpwatch map> --budget 400 --patch 1 --seed 0`, as in 2024. The
  job uses oe-inferencex 1.20.1, as the 2024 checks did, and stops if another version is installed.
- **50 decoys:** 25 where both maps call kelp and 25 where both call none, drawn with numpy `default_rng([2022, 1])`
  from the agreeing kept cells in the row order of `ts_base_0_2022Q2_cells.csv`, kelp first; all of a class if it has
  fewer than 25.
- **No repeats.** The 2024 census measured consistency (the same class on 19 of 20).
- One order shuffled with `default_rng([2022, 2])`, ids Y001 onwards.
- Each chip is the 300 m square around the cell, 500 by 500 pixels on the same EPSG:32611 grid as in 2024, warped
  from the quads by nearest neighbour, so pixel values are copied, not blended. The chip comes whole from the first
  quad, ordered by date and then by name, that has every one of its pixels; only if none does, each pixel comes from
  the first quad that has it. True color and color infrared side by side, with the cell outlined, as before.
- One contrast stretch for all 2022 chips, computed from them as script 23 did (the 0.5 and 99.5 percentiles of every
  4th pixel, grey pixels left out), not the 2024 stretch, because a different year's imagery has different
  brightness.
- Before labeling, the log prints only the number of kept cells and of chips. Counts by direction and by coast, and
  anything that ties a chip id to a place or a class, go only to the key folder on AICR. Every chip file gets one
  modification time.
- The page is `hand_labels/label.html`, copied unchanged into `hand_labels/naip2022/`, with the chips in
  `hand_labels/naip2022/chips/` and their base64 copies in `chips/data/`, which the job writes.

## Labeling

The same labeler, one pass. It may be split across sittings, and a label can change until the file is saved. The
labels are saved as `hand_labels/naip2022/labels_<set>.csv` and committed to git before the estimate job reads the key.

## Main measure and decision

Each label is read as Kelp, No kelp or `?` (Little kelp or Can't tell), as before.
- **Census (at most 400 disagreements):** as in amendment 4. OlmoEarth right on A cells, Kelpwatch on B, `?` on U.
  Over the N kept cells, the accuracy difference, OlmoEarth minus Kelpwatch, lies between (A - B - U) / N and
  (A - B + U) / N. OlmoEarth is closer to NAIP if the lower bound is above 0, Kelpwatch if the upper bound is below 0;
  otherwise no clear difference. oe-inferencex's `compare_from_disagreement` is run on the same counts as a
  cross-check; if it differs, the bounds stand and the difference is reported.
- **Sample (more than 400):** `oe-inferencex estimate` on the labeled disagreements, decided by its own rule, as in
  the first 2024 check.

## Also reported, with no decision

- The same counts by direction and by coast, and each base run's right count (a `?` counted wrong, then right).
- The four classes by stratum, and the marking reports of amendments 1 to 3 by stratum.
- The decoys: how often a clear label matches the class both maps give (flag below 80%).
- Near the class lines, as in amendment 4, and the answer with those cells moved to `?`.
- The number of chips with grey pixels (no ids).
- 2022 beside the 2024 census: once on all 2022 kept cells, and once on the 2022 cells that were also kept in 2024.
- The two years pooled: A, B and U summed, with bounds over both years' kept cell-quarters. In the sample branch, the
  pooled and near-line reports are counts only, and the 2024 census is shown beside inferenceX's 2022 interval.
- Places seen before: the number of 2022 chips whose cell was shown in 2024 (the 318 cells of the 150 first chips
  and the 168 new census chips), and the main counts without them.
- Each base run's confidence on the clear disagreements: whether its uncertainty u = 1 - |2P - 1| is higher on the
  calls NAIP says are wrong (the AUC, with a 1,000-resample bootstrap), as in `exploratory_naip_confidence_2024.md`,
  where a run has at least 10 errors and 10 right calls. P is the `prob` column of the 2022 cells files.

## Known limits

- One labeler, who built the model and now knows the 2024 answer: most disagreements were cells where only OlmoEarth
  calls kelp, decoys tend to look clear, and disagreements tend to sit near the 20% line. The near-line report shows
  how much this could move.
- Many 2022 cells may be places labeled in 2024. The images are new, but the labeler may recognise a place and
  remember its 2024 label; the "places seen before" report shows how much the answer rests on them.
- One snapshot per place (13 to 29 May 2022). Kelpwatch and the runs read April to June.
- The imagery comes by another route than in 2024 (quads warped by nearest neighbour rather than USDA's mosaic
  service), with no datum shift.
- The runs were trained on the west coast only; the test coasts were never used in training in any year.
- As before, this compares the two maps where they differ. It does not give either map's own accuracy.

## Run, after the freeze (each AICR job needs the owner's go-ahead)

1. `cluster/slurm/naip2022_chips.sbatch`: one CPU job with network (Planetary Computer), running
   `python -m kelp naip2022-sample`. It draws the chips and writes a new key on AICR; only the blind chips come to the
   Mac.
2. The owner labels the chips and commits `labels_<set>.csv` to git.
3. `cluster/slurm/naip2022_estimate.sbatch`: one CPU job without network, running `python -m kelp naip2022-estimate`,
   joins the labels to the key and writes the result.
