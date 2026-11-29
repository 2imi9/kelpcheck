# Preregistration: blind hand labels on NAIP 2020, a third snapshot and two confirmatory tests

Written on 2026-11-29. It is frozen by the git commit that adds it, before any 2020 chip is made. The chip code is
committed before the chip job runs, and the estimate code before any label is saved.

Everything not changed here stays as in `prereg_hand_labels_2022.md` (and, through it, `prereg_hand_labels_2024.md` with
its amendments 1 to 4): the classes, the labeling page and how it marks canopy, the blinding, the chips and their
stretch, oe-inferencex 1.20.1 (the job stops if another version is installed), and the key kept on AICR until the
labels are committed to git.

## Why

Two of the project's findings rest only on exploratory looks or on Kelpwatch:

- Whether the base runs' confidence points at the calls NAIP says are wrong. On the 2024 disagreements it barely did
  (AUC 0.50 to 0.62 per run, `exploratory_naip_confidence_2024.md`). On the 2022 disagreements the runs were more sure
  where NAIP says they were wrong (AUC 0.11 to 0.29). Both looks were set up after the labels were known, and both
  pooled two kinds of cell (where only OlmoEarth calls kelp, and where only Kelpwatch does) whose mix alone can move
  the AUC.
- Whether OlmoEarth is closer to the water than a simple index. Q1 compared them only against Kelpwatch.

NAIP was flown over the channel in May 2020, inside Q2, and the base runs have 2020 Q2 calls. The labeler has never
seen these images. Here the 2024 and 2022 results are used only to write the questions and the chip limits; the
answers come from 2020 alone. The plan asks three things:

1. **OlmoEarth or Kelpwatch** (a third snapshot of the census): where the two maps differ, which matches NAIP.
2. **Confidence** (confirmatory): on those cells, comparing like with like, is a run less sure where NAIP says its
   call is wrong.
3. **OlmoEarth or the KD index** (confirmatory): where OlmoEarth and Q1's Kelp Difference index differ, which matches
   NAIP.

## What is known when this is written

- Every 2024 and 2022 result: both censuses, both confidence looks, the 2022 scene check, and the Planet and diver
  comparisons (these cover 2020 too: Planet's September 2020 map against both maps).
- The base runs' 2020 Q2 scores against Kelpwatch, read in the earlier multi-year results: over all held-out cells of
  2020 Q2 their recall lies in 0.97 to 0.99 (`docs/hand_labels.md`). So the 2020 disagreements are expected to be
  mostly cells only OlmoEarth calls kelp, as in 2024 and unlike 2022. Their number and split have not been counted.
- The 2020 KD index has not been computed. No NAIP 2020 pixel has been read.
- On 2026-11-29 the Sentinel-2 files of the `predict_2020` windows were found purged from AICR's scratch dataset. The
  home backup of 2026-11-12 (`~/kelp_scratch_backup_2026-11-12/rsl_dataset/windows/predict_2020`) holds all 153
  windows with their 459 Sentinel-2 images, the files the runs read. Only file counts were looked at.
- Planetary Computer's NAIP catalog lists 2020 images over the channel (dates only were read, on 2026-11-28), and an
  earlier note gives 21 May 2020. Whether the 2020 quads reach every offshore bed is not known; the job reports the
  number of kept cells.

## Imagery

As in 2022, with 2020 in place of 2022: the NAIP 2020 quarter quads from Microsoft Planetary Computer (STAC collection
`naip`), with the same reading and warping rules. A cell is kept only if a 2020 quad's raster covers its centre and
every 2020 quad whose raster touches its 30 m square is dated 1 April to 30 June 2020.

## Cells and the three maps

- **Kept cells:** the 2020 Q2 cells of the middle and far test coasts kept by the 2022 rules (Kelpwatch kelp, at least
  20% canopy, or no kelp, 0; coverage of at least 0.5 in every base run; a call from every base run; the NAIP rule
  above). N is the number of kept cells. Once they are fixed, no cell is dropped.
- **OlmoEarth:** kelp where at least 3 of the 5 base runs call kelp in 2020 Q2. **Kelpwatch:** its 2020 Q2 label.
- **KD:** Q1's index (`kelp/baseline/index.py`: KD = B6 - B4, B11 >= 0.028 masked, the mean over seen and unmasked
  months), computed with its `window_grids` and `sample_cells` and Q1's rule for masked cells from the backed-up
  `predict_2020` windows above. A kept cell is KD kelp if its Sentinel-2 coverage (the index's `coverage`: the share of
  the cell's sample points seen in at least one month) is at least 0.5, its seen points are less than half masked
  (`masked_share` below 0.5), it has a usable KD value, and that value is at least Q1's cutoff: the exact value
  `cutoffs_2024()` returns from job 1658231's saved 2024 files (0.01157 to 5 decimals), not re-tuned, as in the Q2b
  test of 2025 and 2026. Every other kept cell is KD no kelp. The job stops if the backup lacks any of the 153 windows'
  three Sentinel-2 images, or if the 2024 cutoff checks fail.
- The chip job computes KD itself (not `python -m kelp index`), writes the per-cell values only to the key folder, and
  prints no score. The number of kept cells whose coverage is below 0.5 (expected 0) goes to the key folder's summary.

## Chips

- **Kelpwatch set:** every cell where OlmoEarth and Kelpwatch differ, if there are at most 400 (a census). If there are
  more, 400 drawn by `oe-inferencex sample <OlmoEarth map> --other <Kelpwatch map> --budget 400 --patch 1 --seed 0`,
  as in 2022.
- **KD set:** every cell where OlmoEarth and KD differ, if there are at most 200. If there are more, 200 drawn by
  `oe-inferencex sample <OlmoEarth map> --other <KD map> --budget 200 --patch 1 --seed 1`. The KD map given to
  oe-inferencex is a 0/1 class map on the same 30 m grid as the other two, 255 off the kept cells.
- A sample is written as `key/pairs_kelpwatch.csv` or `key/pairs_kd.csv`, each with its own oe-inferencex sidecar.
- **50 decoys:** 25 where all three maps call kelp and 25 where all three call none, drawn with numpy
  `default_rng([2020, 1])` from those kept cells in the row order of `ts_base_0_2020Q2_cells.csv`, kelp first; all of
  a class if it has fewer than 25.
- One chip per cell. The list before the shuffle: the Kelpwatch set (in cells-file row order in a census, in the
  sample's row order otherwise), then the KD-set cells not already listed (by the same rule), then the kelp decoys and
  the no-kelp decoys as drawn. It is shuffled once with `default_rng([2020, 2])`, ids X001 onwards. No repeats. The
  key holds one row per chip, with a yes/no column for each set and the chip's row in each set's sample.
- With 50 decoys this is at most 650 chips, fewer where the two sets share cells. The 2022 census had 216.
- The chips, their one contrast stretch (computed from the 2020 chips), the grey pixels and the page are as in 2022, in
  `hand_labels/naip2020/`. Before labeling, the log prints only the number of kept cells and of chips; counts by set,
  direction and coast go only to the key folder on AICR.

## Labeling

The same labeler, one pass, as in 2022. The labels are saved as one file for all chips,
`hand_labels/naip2020/labels_<id>.csv`, where `<id>` is the page's chip-set code, and committed to git before the
estimate job reads the key.

## Decisions

Each label is read as Kelp, No kelp or `?` (Little kelp or Can't tell), as before. Each question uses only the chips of
its own set: in a sample branch, a cell counts for a question only if that set's own draw picked it. Each question is
decided on its own at 95%, with no correction for three questions; questions 1 and 3 share cells and labels and are
not independent.

**1. OlmoEarth or Kelpwatch.** As in 2022, on these kept cells and the Kelpwatch set: in a census, OlmoEarth right on
A cells, Kelpwatch on B, `?` on U, and the accuracy difference over the N kept cells lies between (A - B - U) / N and
(A - B + U) / N. OlmoEarth is closer to NAIP if the lower bound is above 0, Kelpwatch if the upper bound is below 0;
otherwise no clear difference. In a sample, `oe-inferencex estimate` decides by its own rule.

**2. Confidence.**
- Cells: the Kelpwatch set's chips labeled Kelp or No kelp. If the Kelpwatch set is a sample, question 2 is reported
  with no decision.
- For each base run, as in the exploratory looks: P is the `prob` column of its 2020 cells file, its call is `pred`, an
  error is a call that differs from the label, and its uncertainty is u = 1 - |2P - 1|.
- Like with like: the cells are split by direction (only OlmoEarth calls kelp, only Kelpwatch calls kelp) and by the
  run's own call (kelp, no kelp). An error and a right call are compared only when they share direction and call. A
  run's AUC is the share of those pairs where the error has the higher u, ties counted half, over all four groups
  together.
- The test statistic is the mean of the five runs' AUCs. Its 95% interval is the percentile interval of 1,000
  resamples (numpy `default_rng(0)`) of along-shore runs. The along-shore runs are `units()` of
  `kelp/baseline/index.py` computed on all rows of `ts_base_0_2020Q2_cells.csv`, as Q1, then restricted to those
  holding at least one of these cells. Each resample draws each coast's runs with replacement, the two coasts
  independently, as Q2b's pooled interval, and the same draws serve all five runs. A resample is left out if any run
  has no pair in it; the number left out is reported.
- The test is made only if every run has at least 10 errors and 10 right calls in one of the four groups, the cells
  lie in at least 10 along-shore runs, and at most 100 of the 1,000 resamples are left out. Otherwise question 2 has
  no answer, and the report says so.
- The test is two-sided, with three outcomes, because the two earlier years pointed different ways. Uncertainty
  **points to the errors** if the interval is above 0.5 and all five AUCs are above 0.5. It **points away from them**
  (the runs are more sure where they are wrong) if the interval is below 0.5 and all five AUCs are below 0.5.
  Otherwise there is no clear relation.

**3. OlmoEarth or KD.** As question 1, on the KD set, with KD in place of Kelpwatch: in a census, OlmoEarth right on
A cells, KD on B, `?` on U, with the same bounds over the same N; in a sample, `oe-inferencex estimate`.

## Also reported, with no decision

- For question 1, as the 2022 plan reports: by direction and by coast, each base run's right count (a `?` counted
  wrong, then right), the four classes and the marking reports by stratum, near the class lines, and the number of
  chips with grey pixels (no ids). In a sample branch, the by-direction, by-coast and near-line reports are counts only.
- The decoys: how often a clear label matches the class all three maps give (flag below 80%).
- Question 2 pooled over all clear cells, as the 2024 and 2022 looks measured it, with their cell resampling, so that
  the three years can be set side by side; and question 2 within each direction.
- Question 3 by coast and by direction (counts only in a sample branch), and how often Kelpwatch matches NAIP on the
  KD set.
- KD's 2020 F1, precision and recall against Kelpwatch on the west train coast and the two test coasts, computed in
  the estimate job after the labels are committed, to show how the 2024 cutoff carried over to 2020.
- The three years of question 1 pooled: A, B and U summed, with bounds over all kept cell-quarters, in the census
  branch only.
- Places seen before: the number of 2020 chips whose cell (station) is in the 2024 first key, the 2024 census key or
  the 2022 key, and A, B and U of questions 1 and 3 without them.

## Known limits

- One labeler, who built the model and now knows two years' answers: in 2024 no clear difference, in 2022 Kelpwatch
  closer, with OlmoEarth sure of its misses. Many 2020 cells will be places labeled before; the "places seen before"
  report shows how much the answers rest on them.
- The direction mix was foreseeable: with recall 0.97 to 0.99 against Kelpwatch, most chips will be cells only
  OlmoEarth calls kelp, and the decoys are a small share (50 of up to 650). So a label is close to a judgement of
  OlmoEarth's kelp calls; the near-line and decoy reports are the only checks on this.
- Question 3 covers only cells where Kelpwatch is 0 or at least 20% canopy. KD's cutoff comes from one year (2024),
  while the runs were trained on west-coast labels of every quarter from 2016 to 2024, 2020 included. The 2020
  Sentinel-2 images come from an older processing baseline than the year the cutoff was set on. On the far coast the
  cutoff was strict in 2024 (recall 0.49 against Kelpwatch), so the KD set may be mostly cells only OlmoEarth calls
  kelp. So "OlmoEarth closer" means closer than this index at this cutoff in this year, not that OlmoEarth beats every
  simple method; "KD closer" or "no clear difference" means a fixed, untuned index did at least as well.
- The disagreements pull P toward 0.5, so question 2's AUC is not comparable with Q2a's (0.93 to 0.99 against
  Kelpwatch on all cells). The five runs share cells and labels; they show the spread across seeds, not replicates.
  Splitting by direction and call removes the mix of kinds of cell, but leaves fewer pairs.
- One snapshot (May 2020) against April-to-June composites. As before, the censuses compare two maps where they
  differ; they do not give either map's own accuracy.

## Run, after the freeze (each AICR job needs the owner's go-ahead)

1. Code: the 2022 chip and estimate code (`kelp/handlabels/naip2022_sample.py`, `naip2022_estimate.py`) made to take
   the year, with the KD map, the KD set and question 2 added, and tests. Committed before the chip job.
2. `cluster/slurm/naip2020_chips.sbatch`: one CPU job with network (Planetary Computer). It computes KD from the
   backed-up windows, draws the chips and writes a new key on AICR; only the blind chips come to the Mac.
3. The owner labels the chips and commits `labels_<id>.csv` to git.
4. `cluster/slurm/naip2020_estimate.sbatch`: one CPU job without network. It joins the labels to the key and writes the
   result.
