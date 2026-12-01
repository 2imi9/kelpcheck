# Exploratory: masking the training labels the model disputes (written 2026-11-30, before any run)

**Status: exploratory.** Written after the three NAIP censuses, the two label-budget replays and the Landsat runs'
per-run scores were read; the Landsat statistics job (1993305) had not finished. One of the two masks below (M2) was
chosen because of what the censuses showed, so a gain from it on these censuses is weaker evidence than a gain from
M1. Everything here is fixed before any run, in this file and the code committed with it.

## Question

The runs learn Kelpwatch, including its mistakes (README; [hand labels](../../docs/hand_labels.md)). Can the model
itself point out training labels that are likely wrong, so that a second round of training without them gives a map
that matches NAIP better? The runs' confidence does not separate their own errors among the disagreements
([spending labels](../../docs/label_budget.md)), so the masks use only whether an out-of-fold run's call differs from
the label, not how sure the run is.

## The training labels now

label_q2 has 304 train windows (Q2 of 2016 to 2024, 990 m blocks on the west coast), 44 val and 378 test windows,
from `studio_upload/kelp_labels_Q2.csv` (sha256 79b5f9b1...). In each window's `label` raster a 10 m pixel is 1
(Kelpwatch canopy 0.2 or more), 0 (canopy 0) or 255, which the training loss skips: sparse canopy between 0 and 0.2,
and pixels off the habitat cells (`cluster/make_windows.py`, `nodata_value: 255` in `cluster/model_tiny.yaml`). A
pixel takes the label of the 30 m cell holding its centre. The train blocks lie west of 120 W, so their windows are in
EPSG:32610 and the number of pixels per cell varies. Sparse canopy is already left out of training.

## Step 1: out-of-fold calls on the training cells

- **Folds.** The blocks of the 304 train windows (the task name without its quarter, which is the `block_id` of
  `data/processed/habitat_cells.csv`; every one must be found there), sorted by the mean UTM 11N easting (`x`) of
  their habitat cells, are cut into five runs of consecutive blocks whose sizes differ by at most one, larger runs
  first. Every year of a block falls in one fold. Val and test windows are in no fold.
- **Fold runs**, k = 1 to 5: OlmoEarth v1.2 Tiny with `model_tiny.yaml` as in the seed runs, seed 0, trained on the
  train windows of the other four folds, with the checkpoint picked on the 44 val windows as usual (labels unchanged).
  Each run predicts the train windows of its own fold, each window with its own year's Sentinel-2. How a fold run
  selects its windows (window tags or groups) is left to the code; the windows are the ones named here.
- **A training cell's call** is made as `python -m kelp score` calls a cell: the share of the cell mapped as kelp
  (each 10 m pixel's larger class probability, read at the 6 x 6 points per cell of `kelp.rasters.sample_cells`),
  kelp at 0.5 or more (`CALL_KELP`). The cell centres are the label file's points on the UTM 11N 30 m grid.

## Step 2: two masked label sets

Only train windows change. Val and test labels stay as they are, so checkpoint choice and the test split are
unchanged. A masked cell's pixels, the ones `make_windows.py` assigns to it, become 255.

- **M1, every dispute:** each train cell whose out-of-fold call differs from its label is masked. This is the plain
  form of the idea: the model says which labels to drop.
- **M2, absent labels the model calls kelp:** only train cells labeled 0 whose out-of-fold call is kelp are masked.
  Why, and why it is weaker evidence: in all three censuses NAIP backed the map that calls kelp on most clear
  disagreements (408 of 449). So where the two disagree, Kelpwatch's errors are mostly 0 labels on real canopy, and its
  1 labels are mostly right.
- Reported for each mask: the cells and pixels masked per fold and label (1 or 0), and the share of train kelp and
  no-kelp cells left.

## Step 3: retrain and score

- **Arms m1 and m2:** five runs each, seeds 0 to 4, `model_tiny.yaml` with the target layer `label_m1` or `label_m2`
  and nothing else changed, on the experiment dataset (below). Each predicts 2024 Q2 (`seed_run.sbatch`) and 2022 Q2
  (`predict_years.sbatch`, COVER_LAYER sentinel2_l2a; that script fixes its dataset to rsl_landsat, so it first gets
  a dataset option), scored by `python -m kelp score`.
- **Control:** the five ls_s2 runs (seeds 0 to 4, `model_tiny.yaml` on rsl_landsat, trained 2026-11-30): their 2024
  cells from the seed runs and their 2022 cells from amendment 2's line (job 1992395, which must have finished first).
  The experiment dataset copies rsl_landsat's Sentinel-2 and label files byte for byte (checked by md5).
- **Copy check:** one unmasked run on the experiment dataset (seed 0, target `label`), predicted and scored like the
  arms and shown beside ls_s2_0, with no test. If its summed census matches (below) fall outside the range of the five
  ls_s2 runs, the control is trained again on the experiment dataset (seeds 0 to 4) before any arm is read, and that
  new control replaces ls_s2 here.
- The five base runs (ts_base) are shown beside them for reference, with no test.

## Measures

For m1 against the control and m2 against the control. m2 against m1 is reported with its p and no wording.

- **The tested statistic:** per run, the matches on the clear census cells (NAIP Kelp or No kelp) summed over the 2024
  and 2022 censuses (158 + 146 cells), with `census_cells` and `census_counts` from `kelp/landsat.py`; the difference
  of the arms' means, with the exact two-sided permutation p over the 5 and 5 runs (`kelp/seeds.py`).
- **Count-matched control.** The clear census cells are nearly all Kelp (138 of 158 in 2024, 145 of 146 in 2022), so a
  map that calls more kelp anywhere gains matches. For each arm and year, each control run is called again on the
  census's kept cells by its own `prob`, kelp on as many cells as the arm's runs call on average (rounded; highest
  `prob` first, ties by station), and its summed matches are counted again, with p as above.
- **Kept cells called kelp:** per run and year, how many of the census's kept cells (9,926 in 2024, 9,816 in 2022)
  are called kelp.
- **Per census, with no test:** the matches; the cells called kelp in each part (only Kelpwatch kelp, only OlmoEarth
  kelp) with NAIP's classes; the 3-of-5 call; and each arm's own disagreements with Kelpwatch that no census labels.
- **Against Kelpwatch, 2024 Q2, middle and far coasts:** AP, F1 as called, precision and recall (`kelp/seeds.py`, as
  in `runs_2024.csv`), with the same permutation p. These measure agreement with Kelpwatch only.
- **Confidence:** per run, the AUC of u = 1 - |2P - 1| for disagreeing with Kelpwatch (as Q2a), and on the census
  cells for being wrong against NAIP (as in [hand labels](../../docs/hand_labels.md)).
- No p is corrected for the two arms tested.

## Wording, fixed now

- An arm "matches NAIP better than the control" only if its summed matches are higher than the control's and higher
  than the count-matched control's, each with p < 0.05. If it is higher than the control's only, it is written as
  "calls more kelp; the censuses cannot tell this from fewer inherited misses".
- In the mirror case (lower than both, each with p < 0.05) it "matches NAIP worse"; lower than the control's only is
  "calls less kelp" in the same way. Otherwise: "no clear difference on the censuses".
- This adapts the rule amendment 3 uses for question 1's wording (there one test per census) to one summed statistic.
- For m2, "better" is written as "better on the censuses that suggested it; a new census is needed to confirm it".
- The Kelpwatch measures are written as agreement with Kelpwatch.

## What would show what

- If masking removes inherited misses, an arm calls kelp on more of the only-Kelpwatch census cells, where the base
  map called none and NAIP shows Kelp on 36 of 38 in 2024 and 128 of 135 in 2022, keeps the only-OlmoEarth cells, and
  still beats the count-matched control: the gain is not just calling more kelp.
- If an arm beats the control but not the count-matched control, it moved its operating point, not its inherited
  error.
- If m1 does worse than m2, dropping the 1 labels the model misses removed mostly good labels, as the censuses
  suggest.
- If neither arm moves the summed matches beyond run-to-run noise, one round of model-chosen masking does not undo the
  inherited error at this scale.

## Data and jobs

- **Experiment dataset `$PROJ/rsl_mask`:** rsl_landsat's `config.json` and its label_q2, predict_2024 and predict_2022
  windows, with only their Sentinel-2 layers and the `label` layer copied (md5 of every copied file against its source).
  The fold tags (on train windows only) and the `label_m1` and `label_m2` layers are written there, never in
  rsl_landsat, and both layers are added to `rsl_mask/config.json` with the band name `label`. The val and test
  windows get `label_m1` and `label_m2` as exact copies of `label`.
- **Code,** written and tested after this file is committed and before any run: `kelp/mask.py` (folds, out-of-fold
  cell calls, the masked layers and the measures) with tests on stand-in rasters; `cluster/model_tiny_cv.yaml` and
  `model_tiny_m1.yaml`, `model_tiny_m2.yaml`; a fold job; the dataset option of `predict_years.sbatch`; and the jobs
  for each step. Each job's cost is stated and the user's OK given before it is submitted.
- **Cost, estimated:** five fold runs, ten arm runs and one copy-check run, each about 4 to 10 minutes on one B200 or
  RTX GPU; the 2022 predictions of the eleven runs, about 10 minutes; two short CPU jobs (the copy with its checks, and
  the analysis). About 2 to 3 GPU hours in all, plus about 1 more if the control has to be trained again.

## Limits

One round of masking, made by one seed per fold, in five folds; the masks use calls, not confidence. Val keeps
Kelpwatch's labels, so checkpoints are still picked by agreement with Kelpwatch. The censuses label only where the base
runs' 3-of-5 map and Kelpwatch disagree, so a change elsewhere is not judged; it is reported as unlabeled
disagreement. The count-matched control checks the operating point only; a random mask of the same size and labels,
which would separate the choice of cells from the amount masked, is not run. Two censuses (2020's is left out: the
census code in `kelp/landsat.py` covers 2024 and 2022) and one labeler. Sentinel-2 only, to change one thing at a
time. M2 was chosen after the censuses were read.
