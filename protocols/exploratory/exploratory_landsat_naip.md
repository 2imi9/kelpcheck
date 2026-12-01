# Exploratory: the Landsat runs on NAIP, with 2020 added and every map disagreement labeled (written 2026-12-01)

**Status: exploratory.** Written after the Landsat results were read (AICR job 1993305), amendment 2's census lines
for 2024 and 2022 among them, and before the `ls_s2` and `ls_s2l8` runs have predicted 2020, before any Landsat run's
call has been set beside a 2020 hand label, and before any chip below is made. It changes nothing in the Landsat plan
(`protocols/landsat/prereg_landsat.md` with amendments 1 to 3): neither of its two decisions, nor how amendment 3 words
them. It is frozen by the git commit that adds it. The chip code is committed before the chip job runs, and the
estimate code before any label below is saved.

## Why

The Landsat plan judges the runs against Kelpwatch, and Kelpwatch is made from Landsat. So its finding that adding
Landsat moves the runs closer to Kelpwatch (question 1: far-coast AP 0.935 to 0.982, p = 0.008) cannot show a better
map. Its only check that is not made from Landsat is NAIP, through amendment 2's census lines, and they point opposite
ways: the five `ls_s2l8` runs match the hand labels on 37.4 fewer of 2024's 158 clear cells than the five `ls_s2` runs,
and on 54.4 more of 2022's 146 (p = 0.008 both). Two things limit those lines.

1. **2020 is missing.** A third census, of the 190 cells where the base runs and Kelpwatch differ in 2020 Q2, was
   labeled after amendment 2 was written (`protocols/hand_labels/prereg_hand_labels_2020.md`). The Landsat-only runs
   already have 2020 Q2 calls; the `ls_s2` and `ls_s2l8` runs do not.
2. **Each arm's own disagreements are partly unlabeled.** A census labels only the cells where the base runs and
   Kelpwatch differ. Amendment 2's coverage line counts the kept cells where an arm's 3-of-5 call differs from
   Kelpwatch and the census has no label: in 2024, 13 for `s2`, 34 for `s2l8` and 41 for `l8`; in 2022, 6, 22 and 36.
   In 2024 the unlabeled `s2` and `s2l8` cells (47) are more than the gap in matches (37.4), so they could in
   principle reverse that year's sign.

This plan adds 2020 and labels those cells, so that in each year every cell where two of the maps below differ has a
NAIP label.

## What is known when this is written

- Every result of the Landsat plan: both decisions (question 1, agrees with Kelpwatch more; question 4, the index
  ranks better) and amendment 3's wording of them (closer to Kelpwatch at NAIP's expense in 2024; the index ranks more
  like Kelpwatch while OlmoEarth is closer to NAIP in 2024), and the census lines quoted above.
- Of the arms' own disagreements, only the coverage counts above: no cell list, direction or coast.
- The three censuses of the base runs against Kelpwatch (`docs/hand_labels.md`): 2024 no clear difference, 2022
  Kelpwatch closer, 2020 OlmoEarth closer. In 2020, on 10,504 kept cells, the 190 disagreements are 122 cells only
  OlmoEarth calls kelp (NAIP Kelp 91, No kelp 10, `?` 21) and 68 only Kelpwatch does (34, 10, 24). Over the three
  years, where two maps disagree NAIP backs the map that calls kelp on 408 of the 449 clear cells.
- The Landsat-only runs' 2020 Q2 scores against Kelpwatch (the plan's year table). No Landsat run's 2020 call has been
  compared with a 2020 hand label.
- **What those lines already fix for `s2l8` against `s2` under the census rule below** (worked out from job 1993305's
  3-of-5 lines; no job printed these counts):
  - 2022: on the census cells the `s2l8` map matches 92 clear cells and the `s2` map 24, so A - B = +68, with at most
    20 `?` cells. The 28 cells the two arms add (6 and 22) cannot bring the lower bound to 0, so 2022 reads "`s2l8`
    closer to NAIP" whatever they show.
  - 2024: the two maps match 69 and 107 clear cells (A - B = -38), but they differ on at least 41 `?` cells (canopy
    only OlmoEarth calls: `s2` calls kelp on 58 of those 59 `?` cells, `s2l8` on 17), so the upper bound is above 0.
    2024 reads "no clear difference" unless, among the 47 cells the two arms add (13 and 34), at least 4 more back
    `s2` than back `s2l8` or are `?`.
  - So "`s2` closer over the three years" cannot come out of this plan. What is open is 2020, the cells added in
    2024, and the pooled reading.

## Expectation (written before any of it is computed; not a test)

- **2020.** Landsat moved the calls toward Kelpwatch in 2024 and 2022, and 2020's disagreements are mostly canopy
  only OlmoEarth maps that NAIP shows (91 of 122). So I expect NAIP to back the `s2` map on more clear cells than the
  `s2l8` map in 2020 (B above A), as in 2024. Whether the census rule then reads "`s2` closer" depends on how many `?`
  cells the two maps split.
- **The cells no census labeled.** As in the censuses, I expect NAIP to show kelp on most of them, whichever map calls
  kelp: an arm that newly calls kelp there is then mostly right, and an arm that newly drops kelp mostly wrong.

## The maps

Each year (2024, 2022 and 2020, all April to June) is read on the kept cells of that year's census: 9,926, 9,816 and
10,504.

- **Kelpwatch:** its Q2 class (kelp at 20% canopy or more, no kelp at 0), as in the censuses.
- **Four OlmoEarth maps,** each the 3-of-5 call of five runs (kelp where at least 3 of the 5 call kelp; a run with no
  call counts as not calling kelp), as amendment 2 defines them: `ts_base` (the base runs, the censuses' OlmoEarth
  map), `s2`, `s2l8` and `l8`.
- **2020 calls.** `ts_base` from job 1934136 and `l8` from the plan's extra years, both already scored. `s2` and
  `s2l8` from one new run of `predict_years.sbatch` with `YEARS="2020"`, exactly as amendment 2's 2022 line, with the
  same gate. If any run of an arm fails the gate, that arm is left out of every 2020 line and listed; a run-year that
  fails for another reason (a crash, a time limit) is rerun with the same line.

## Cells to label

- In each year, a kept cell is **to be labeled** if the 3-of-5 call of `s2`, `s2l8` or `l8` differs from Kelpwatch
  there and no chip of that year labels it yet. The chips of a year are all its earlier sets: in 2024 the first set's
  and the census set's 218 disagreements and 100 decoys; in 2022 the 166 disagreements and 50 decoys; in 2020 all 411
  chips (the 190 census cells, the 171 other cells of the KD sample and 50 decoys). A cell labeled twice keeps its
  first label, as in the census estimate.
- With the census cells, these make the year's **completed set**: every kept cell where any of the four OlmoEarth
  maps differs from Kelpwatch. (`ts_base` differs from Kelpwatch exactly on the census cells.) The maps are 0 or 1,
  so two maps can differ only where one of them differs from Kelpwatch: every disagreement between any two of the five
  maps lies in the completed set and is labeled.
- No sample: every such cell gets a chip, or uses its earlier label. 2024 and 2022 have at most 88 and 64; 2020's
  number is known only after the prediction. If a year has more than 300, the chip job stops before any chip is
  made, and this plan is amended first.

## Chips

- One set per year, in `hand_labels/naip2024_landsat/`, `naip2022_landsat/` and `naip2020_landsat/`, with ids P001
  on (2024), Q001 on (2022) and R001 on (2020).
- Each set holds the cells to be labeled; **10 decoys**, 5 kept cells where Kelpwatch and all four OlmoEarth maps call
  kelp and 5 where all call none, drawn from the cells no chip of the year labels yet, in cells-file row order, kelp
  first, with numpy `default_rng([year, 21])`; and **10 repeats**: census cells of the year drawn with
  `default_rng([year, 22])` from the census cells in cells-file row order, each drawn again from its first chip's saved
  pixels and checked pixel for pixel against that chip. The list (cells to be labeled in cells-file row order, then the
  kelp decoys, the no-kelp decoys and the repeats) is shuffled once with `default_rng([year, 23])`.
- Each new chip is fetched and drawn as that year's earlier chips were, so that old and new labels are made on the same
  kind of picture:
  - **2024** from USDA's NAIP image service as the census set fetched it, with the first set's contrast stretch
    (recomputed from its saved pixels and checked against its log, as the census did). A new cell must still be wholly
    imaged in Q2 2024 when the job runs, as the census checked.
  - **2022 and 2020** from Planetary Computer's NAIP quarter quads as their chip jobs read them, with each set's own
    stretch (recomputed from its saved pixels and checked against its `summary.json`), the same quads (each saved quad
    found again in the catalog with the same date, and its footprint read again and checked against `quads.csv`) and
    the same seam rule. Every new cell is a kept cell, so it already passed the year's NAIP rule; the job checks it
    again.
- As a check that the imagery has not changed, each repeat is also fetched again from the source, and the job reports
  how many come back pixel for pixel the same as the saved pixels.
- Before labeling, the log prints only the number of chips per set. Counts by map, direction and coast go to the key
  folders on AICR, which stay there until the labels are committed.

## Labeling

The same labeler, one pass per set, on the same page (`label.html`, unchanged), blind to every map's call, the
stratum, and which chips are repeats or decoys. The three files `labels_<set>.csv` are committed to git before the
estimate job reads any key.

## What is reported (no decision)

Labels are read as before: Kelp 1, No kelp 0, `?` (Little kelp or Can't tell). For each year, and for the three years
pooled:

1. **Each pair of maps where they differ, by the census rule.** For `s2l8` against `s2`, `l8` against `s2`, `s2l8`
   against `l8`, `s2` against `ts_base`, and each of the four OlmoEarth maps against Kelpwatch: on the cells of the
   completed set where the two maps differ, A cells where the first matches NAIP, B where the second does, and U
   `?`. The accuracy difference over the year's N kept cells lies between (A - B - U) / N and (A - B + U) / N. As in
   the censuses, the first map is **closer to NAIP** if the lower bound is above 0, the second if the upper bound is
   below 0, and otherwise there is **no clear difference**. Pooled: A, B and U summed over the three years, with
   N = 30,246. With every label in, these count every cell where the two maps differ. With each pair: its differing
   cells split by which map calls kelp, with NAIP Kelp, No kelp and `?` in each part, and each map's number of kelp
   cells on the kept cells. Where two maps disagree NAIP mostly backs the map that calls kelp (408 of 449 clear
   cells over the three censuses), so these show how far a reading is just which map calls more partial canopy.
2. **Amendment 2's lines, per run,** on the completed set: each run's matches on its clear cells and its cells called
   kelp in each of four parts (only Kelpwatch calls kelp, only `ts_base` does, both do, neither does; the last two are
   the new cells), the mean per arm and the 3-of-5 call, with the permutation p over runs (all 252 splits) for
   amendment 2's four pairs (`s2l8` minus `s2`, `l8` minus `s2`, `s2l8` minus `l8`, `s2` minus `ts_base`),
   uncorrected and read together as a pattern; and the same with matches summed over the three years. These p values
   are descriptive only: the added cells are chosen by the arms' own 3-of-5 calls, so the set of cells is not the
   same under every split of the runs. The exact reading stays with item 3 and with 2024 and 2022 on their census
   cells (job 1993305). Also, per run, the kept cells where that run's own call differs from Kelpwatch and no label
   covers it, since a single run can differ where its arm's 3-of-5 call does not.
3. **2020 on its census cells alone**, as amendment 2 reports 2024 and 2022, so the three years can be set side by
   side as they were.
4. **By coast** (middle, far): A, B and U for `s2l8` against `s2`.
5. **Checks.** `ts_base` against Kelpwatch must give each census's own A, B and U (2024: 103, 55, 60; 2022: 17, 129,
   20; 2020: 101, 44, 45), and amendment 2's 2024 and 2022 lines recomputed here must equal job 1993305's. Also
   reported: how many cells to be labeled already had an earlier label, the repeats fetched again, and two label
   checks, each per set and over the three sets together (30 chips each): the decoys (how often a clear label matches
   the class all five maps give; flag below 80%) and the repeats (how often the class, and the class read as 1, 0 or
   `?`, matches the first label; flag below 80% on the read class). If either flags over the three sets, every
   reading is reported with the note that the old and new labels may not be comparable.

**How it is described.** Each pair is described as which map NAIP backs where the two differ, in that year, not as
either map's accuracy on the coast. The census rule compares two fixed maps, so a reading names the maps ("the `s2l8`
map is closer to NAIP than the `s2` map"), not the effect of Landsat; `s2` against `ts_base`, a rerun with the same
inputs, is reported beside it as the size of difference a rerun alone gives. Over the three years, for `s2l8`
against `s2`: "the `s2l8` map is closer to NAIP" if the pooled reading says so and no year reads `s2` closer; "depends
on the year" if one year reads `s2l8` closer and another `s2` closer (2022 already reads `s2l8` closer, so this is
what 2020 or 2024 reading `s2` closer gives); otherwise "no clear difference over the three years". Every "no clear
difference" is given with A and B (clear cells) and U, so that a split made by `?` cells is not read as a tie. For
2024 this reading and amendment 3's wording ("closer to Kelpwatch at NAIP's expense", from clear-cell matches over
runs) are reported side by side: one counts each `?` cell both ways on the 3-of-5 maps, the other counts clear cells
only. If `s2` or `s2l8` is left out of 2020, the pooled lines and the three-year wording of its pairs are not given,
only the per-year lines, and the 2020 completed set covers the maps that are present. Each result is set beside the
expectation above.

## Known limits

- Exploratory: the question and the cells were chosen after the 2024 and 2022 census lines were read.
- One labeler, who will know the earlier answers and that these chips are where the Landsat arms differ from
  Kelpwatch, with only 10 decoys per set. The repeats show how stable the labeling is between sessions, which matters
  because new and old labels are counted together.
- A census of disagreements says which map NAIP backs where two maps differ; it is not any map's accuracy on the
  coast. Cells where all five maps agree are labeled only as decoys.
- A reading here is largely which map calls more partial canopy: where maps disagree, NAIP mostly shows kelp, and
  NAIP's Kelp class has no 20% floor as Kelpwatch's has. The split by which map calls kelp shows how much.
- Nothing here separates the effect of Landsat from a rerun's beyond the `s2` against `ts_base` yardstick, and the
  census bounds hold the two maps fixed, so they leave out the spread between seeds.
- Per run, the cells where only some of an arm's runs differ from Kelpwatch stay unlabeled; the per-run line counts
  them.
- One NAIP day per year (late May to June 2024, mid-May 2022, 21 and 22 May 2020) against April-to-June composites;
  Kelpwatch is quarterly.
- The index arms are left out. Their own disagreements are many (on the far coast `idx_s2` finds 0.46 of Kelpwatch's
  kelp cells), and amendment 3 leaves a census of where OlmoEarth and an index disagree to a separate plan.

## Run (each AICR job needs the owner's go-ahead with its cost)

1. The 2020 line, on the GPU, as amendment 2's 2022 line:

   ```bash
   sbatch --dependency=singleton --export=ALL,RUNS="ls_s2_0 ls_s2_1 ls_s2_2 ls_s2_3 ls_s2_4 ls_s2l8_0 ls_s2l8_1 ls_s2l8_2 ls_s2l8_3 ls_s2l8_4",YEARS="2020",COVER_LAYER=sentinel2_l2a $T/predict_years.sbatch
   ```

2. `cluster/slurm/landsat_naip_chips.sbatch` (CPU, with network: USDA and Planetary Computer), after the 2020 line:
   the three sets and their keys (`python -m kelp landsat-naip-sample`). Only the blind chips come to the Mac.
3. The owner labels the three sets and commits the three label files.
4. `cluster/slurm/landsat_naip_estimate.sbatch` (CPU, no network): joins every label to the keys and writes the lines
   above (`python -m kelp landsat-naip-estimate`) to `$PROJ/results/landsat_naip`.
