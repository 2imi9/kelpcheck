# Landsat plan, amendment 2: both NAIP censuses as checks, and 2022 Q2 for the Sentinel-2 arms

Written on 2026-11-28, before any Landsat model is trained and before any Landsat scene is downloaded or read. The
smoke test (AICR job 1942276) listed scenes for its six windows, but USGS refused every download while the account's
M2M access was pending, so no Landsat pixel exists on AICR. It is frozen by the git commit that adds it and changes
only what is listed below in `prereg_landsat.md` (with amendment 1).

## Why

When the plan was written, the only NAIP check was the first 100 of the 2024 disagreements. Since then two censuses
were labeled: all 218 disagreements of 2024 Q2 (`prereg_hand_labels_2024_amendment4_census.md`; no clear difference)
and all 166 of 2022 Q2 (`prereg_hand_labels_2022.md`; Kelpwatch closer). In 2022 most disagreements are canopy only
Kelpwatch maps, NAIP shows kelp on 128 of those 135 cells, and a first look found that canopy visible on Sentinel-2 but
weaker than in the beds OlmoEarth maps (`docs/hand_labels.md`). Whether adding Landsat changes those calls, and whether
it does so without losing the 2024 canopy that only OlmoEarth maps and NAIP confirms, is the natural next question,
and it has to be fixed before any Landsat model is trained.

## What changes

### 2022 Q2 for the two Sentinel-2 arms

After the 15 runs, the five `ls_s2` and five `ls_s2l8` runs also predict and score 2022 Q2 (the Landsat-only runs
already do, in the plan's extra years). With `T` as in the plan, and `--dependency=singleton` so that it never runs
beside the Landsat-only extra-years job (both are named `kt-predict-years` and read the same `predict_2022` windows):

```bash
sbatch --dependency=singleton --export=ALL,RUNS="ls_s2_0 ls_s2_1 ls_s2_2 ls_s2_3 ls_s2_4 ls_s2l8_0 ls_s2l8_1 ls_s2l8_2 ls_s2l8_3 ls_s2l8_4",YEARS="2022",COVER_LAYER=sentinel2_l2a $T/predict_years.sbatch
```

The gate is per run and year, as in `predict_years.sbatch`. If any run of an arm fails the 2022 gate, that arm is left
out of the 2022 census lines and listed as failed; the other arms' lines and all 2024 lines stay. A run-year that
fails for another reason (a crash, a time limit) is rerun with the same line. No further amendment is needed, since
none of these lines carries a decision.

### The census cells and their classes

- **2024 census (218 cells).** The `disagree` rows of the first-check key and of the census key (100 and 118), each
  cell once, with the class of its own chip's label (`hand_labels/labels_830c1342a72bfe59.csv` and
  `hand_labels/census/labels_94231a9bf0fdcbbb.csv`). Decoys and repeats are left out, so a repeat's first label
  stands, as in the census estimate. Labeled Kelp or No kelp: 158 (Kelp 138, No kelp 20).
- **2022 census (166 cells).** The `disagree` rows of the 2022 key, with the class of
  `hand_labels/naip2022/labels_7e6cda86e4f79144.csv`. Labeled Kelp or No kelp: 146 (Kelp 145, No kelp 1).
- **Parts.** Each cell's part (only Kelpwatch calls kelp, or only OlmoEarth does) is taken from the key's `kelpwatch`
  and `olmoearth` columns: 2024, 38 and 180; 2022, 135 and 31.
- The code asserts these counts.

### Also reported, with no decision

Added to the plan's list; the line on the 73 first-check cells stays. The 2024 census is scored with each run's
2024 Q2 calls, the 2022 census with its 2022 Q2 calls. A cell with no call counts as not matching and not kelp, and the
number of census cells with a call is reported per run. An arm's 3-of-5 call is kelp where at least 3 of its 5 runs
call kelp. The arms are `s2`, `s2l8` and `l8` of the plan and the base runs `ts_base_0` to `ts_base_4` (from their
existing 2022 and 2024 cells files), each reported per run, as the arm's mean over its five runs and as its 3-of-5
call.

- **Matches.** Of the cells labeled Kelp or No kelp (158 and 146), how many the call matches.
- **By part and class.** In each of the four parts (two per year), over all cells of the part: how many are called
  kelp, and of those how many NAIP shows as Kelp, as No kelp and as `?`. This is where the question sits: in 2022 the
  135 cells only Kelpwatch calls kelp (NAIP Kelp 128), in 2024 the 180 only OlmoEarth calls kelp (NAIP Kelp 102,
  No kelp 19, `?` 59).
- **Tests.** For each pair in the plan's list (`s2l8` minus `s2`, `l8` minus `s2`, `s2l8` minus `l8`, `s2` minus
  `ts_base`) and for each per-run count above (matches, and called kelp in each part), the exact permutation p over
  runs from `seeds.permutation_p` (252 splits), uncorrected and read together as a pattern.
- **Coverage.** Per census and arm, among the census's kept cells (9,926 in 2024, 9,816 in 2022; the cells
  `census_sample.population` and `naip2022_estimate.population` return), the number of cells where the arm's 3-of-5
  call differs from Kelpwatch's call, and how many of those the census did not label. The census labels only the base
  runs' disagreements, so this shows how much of an arm's own disagreement the labels cover.
- **Landsat looks in 2022.** As `landsat_check` does for the training, validation and test windows, the number of
  `predict_2022` and `predict_2024` windows with 0, 1, 2 or 3 Landsat periods.

### Inputs and run line

The census inputs are the ones the census steps use: the chip jobs' result folders on scratch (with their `key/`
folders and maps) and the three label files in git. If scratch has purged one, it is restored from the home backup
before this step. The code that reads them and writes these lines goes into `kelp/landsat.py` before the first
training run, and is frozen by that commit; `results.json` also records this amendment's SHA-256.

## What stays

Everything else in the plan and amendment 1: the imagery, both gates and the 5% trigger, the three arms and their
settings, the measures against Kelpwatch, the decision (far coast, 2024 Q2, AP, `ls_s2l8` against `ls_s2`), the run
order, and the run lines, except the last one, `python -m kelp landsat`, which gains the census arguments:

```bash
python -m kelp landsat --naip <hand_labels_2024>/confidence/confidence_cells.csv \
  --first $PROJ/results/hand_labels_2024 --census $PROJ/results/hand_labels_2024_census \
  --first-labels hand_labels/labels_830c1342a72bfe59.csv --labels hand_labels/census/labels_94231a9bf0fdcbbb.csv \
  --chips-2022 $PROJ/results/hand_labels_2022 --labels-2022 hand_labels/naip2022/labels_7e6cda86e4f79144.csv
```

## Known limits of these lines

- The census cells were picked where the Sentinel-2 base runs and Kelpwatch disagree, so the counts show which way
  Landsat moves the calls on those cells, not how often an arm is right on the coast. An arm's new disagreements with
  Kelpwatch outside them are unlabeled (the coverage line counts them).
- The cells were picked from the base runs' own calls, so a rerun alone moves calls on them, mostly toward Kelpwatch
  on borderline cells. `ls_s2` is the reference for what Landsat adds, not `ts_base`.
- Kelpwatch is made from Landsat. On the 2022 cells where only Kelpwatch calls kelp, moving toward Kelpwatch also moves
  toward NAIP, so a gain there does not separate seeing more canopy from copying Kelpwatch. The 2024 cells where only
  OlmoEarth calls kelp help to: there, moving toward Kelpwatch moves away from NAIP on the 102 Kelp cells, but toward it
  on the 19 No kelp cells, and the 59 `?` cells say nothing. That check is in another year, so the two are read
  together, not as one test.
- `ls_s2l8`'s maps are gated on Sentinel-2 only, so a prediction window with few or no Landsat periods still gets a
  map; the Landsat-looks line shows how many there are.
- One labeler and one NAIP snapshot per year. Landsat 9 adds looks from 2022, so 2022 and 2024 both have two Landsat
  satellites.
