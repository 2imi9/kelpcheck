# Landsat plan, amendment 3: a simple index with both sensors, and how to read a gain against Kelpwatch

Written on 2026-11-28, before any Landsat scene is downloaded or read and before any Landsat model is trained. The
preview job (AICR job 1950586) only searched for scenes: it found 3 Landsat periods for every training, validation,
test and prediction window and 100 scenes to download, but USGS has not yet allowed downloads, so no Landsat pixel
exists on AICR. It is frozen by the git commit that adds it and changes only what is listed below in
`prereg_landsat.md` (with amendments 1 and 2).

## Why

The plan asks whether adding Landsat helps OlmoEarth (`ls_s2l8` against `ls_s2`). It does not ask whether a model
without pretraining would gain just as much from the second sensor. Q1 found that on Sentinel-2 alone the base runs do
not beat a simple index (`docs/q1_q2b.md`), so the case for a foundation model here rests on what it can do that an
index cannot, and reading two sensors with different bands, resolutions and dates in one model is the most direct
candidate. That is only shown if a simple index gets the same two sensors and the same training windows and labels.
The index lines below add that comparison, with the index's design fixed before any Landsat pixel is read.

The plan's decision and amendment 2's census lines are measured against Kelpwatch or on cells picked from Kelpwatch's
disagreements, and Kelpwatch is made from Landsat. This amendment also fixes in advance how a result is described when
the NAIP lines do not back it.

## What is known when this is written

- Q1 (AICR job 1658231, Sentinel-2 only, 2024 Q2, F1 at the training-coast cutoff): the base runs minus KD on the far
  coast +0.161 (95% +0.013 to +0.261), every other pair's interval includes 0; the hypothesis was not supported. Its
  log shows 12 along-shore segments on the middle coast and 22 on the far coast.
- The Q2b control (exploratory): an index's distance from its cutoff finds its own errors nearly as well as the runs'
  confidence.
- The runs train on the 304 `label_q2` windows tagged train, 33 or 34 in each Q2 from 2016 to 2024, with 44 val
  windows (4 or 5 a year).
- Sentinel-2 KD and NDVI cell values exist for the years Q1 and the Q2b test ran. The index models below have not been
  fit, no AP of them has been computed, and no Landsat pixel has been read.

## What changes

### Questions

A fourth question is added:

4. **Decision.** With both sensors, does OlmoEarth rank kelp cells better than a simple index model given the same
   Sentinel-2 and Landsat periods and fit on the same training windows and labels, on the far coast in April to June
   2024?

The plan's decision (question 1) is unchanged. The two decisions ask different questions and are read separately,
with no correction between them.

### The index values

- **Sentinel-2.** KD (B6 - B4) and NDVI ((B8 - B4) / (B8 + B4)) per cell, exactly as Q1 computes them
  (`kelp/baseline/index.py`: B11 >= 0.028 masked, the mean over seen, unmasked months, the cell mean over its unmasked
  points, a cell at least half masked is not kelp).
- **Landsat.** NDVI from band 5 (near infrared, 865 nm, closest to Sentinel-2's B8A; the Sentinel-2 NDVI keeps Q1's
  B8) and band 4 (red) of the same three Landsat periods the runs read (the `landsat` layer of each window). Landsat
  has no band near Sentinel-2's B6, so KD has no Landsat form and Landsat enters the index as NDVI only.
  - The stored Level-1 numbers are rescaled as Collection 2 Level-1 reflectance, 2.0e-5 x DN - 0.1 for every
    reflective band, with no sun-angle term (it cancels in NDVI).
  - A 10 m pixel is seen in a period if bands 4, 5 and 6 are all above 0 there and no pixel within 30 m has DN 0 in
    any of them (bilinear resampling mixes no-data edges into their neighbors).
  - A seen pixel is masked where band 6 (shortwave infrared, 1.6 um, like Sentinel-2's B11) is 0.028 or more on that
    scale. A seen, unmasked pixel has an NDVI in that period only if band 4 plus band 5 is above 0 on that scale.
  - Everything else follows Q1: mean over the periods with an NDVI per 10 m pixel, cell mean over its points with a
    value, a cell at least half masked or unseen on Landsat has no Landsat value.

### The index models

Three index arms, one fit each, with no seeds:

| Index arm | Features (cell values) | Compared with |
|---|---|---|
| `idx_s2` | Sentinel-2 KD and NDVI | `ls_s2` |
| `idx_s2l8` | Sentinel-2 KD and NDVI, Landsat NDVI | `ls_s2l8` |
| `idx_l8` | Landsat NDVI | `ls_l8` |

- **Training cells.** The 30 m cells inside the 304 `label_q2` train windows, each window with its own quarter
  (2016 to 2024 Q2): its own Sentinel-2 and Landsat periods and its own quarter's Kelpwatch label (kelp at 20% canopy
  or more, no kelp at 0, cells in between left out, as the plan's measures), with every feature of the arm finite.
  These are the windows and labels the runs train on.
- **Fit.** A logistic regression with no penalty (scikit-learn `LogisticRegression(penalty=None)`, `lbfgs`, up to
  1,000 iterations) on the features standardized by the training cells' mean and standard deviation. The fitted
  coefficients are reported. `idx_l8` has one feature, so its ranking is Landsat NDVI's own.
- **Score and call.** The model's probability is the index arm's P(kelp). Its call is P at or above the cutoff with
  the best F1 on the training cells (`kelp/baseline/index.py`'s `best_cutoff`, Q1's training-coast cutoff). Its val
  threshold is `kelp/seeds.py`'s `best_threshold` on the 2024 val cells, as the runs'.
- **Scored cells.** The index arms are scored on the plan's cells (the cells every run scores) with `kelp/seeds.py`'s
  `measures`, as the runs. In `idx_s2` and `idx_s2l8`, a cell at least half masked on Sentinel-2, or with no
  Sentinel-2 value, gets P = 0 (not kelp), as in Q1. In `idx_s2l8`, a cell with Sentinel-2 values but no Landsat value
  gets `idx_s2`'s P, as `ls_s2l8` still maps a window with few or no Landsat periods. In `idx_l8`, a cell with no
  Landsat value gets P = 0, as `ls_l8` sees only Landsat. These counts are reported per arm and year.
- **Other years.** The one fit and cutoff per arm are applied unchanged in every year.

### Decision for question 4

Far coast, 2024 Q2, AP: the mean AP of the five `ls_s2l8` runs minus the AP of `idx_s2l8`.

- 95% interval over 1,000 resamples of along-shore runs (2 block columns, about 2 km; seed 0; percentile), with
  `kelp/baseline/index.py`'s `units`, `run_groups` and `segment_ci`, as Q1. The five runs are held fixed in it, so it
  does not hold their seed spread, and the count of resamples with no value is reported.
- **OlmoEarth ranks better** if the interval is above 0 and each of the five runs' AP is above the index's; **the
  index ranks better** if the interval is below 0 and each of the five runs' AP is below the index's; otherwise **no
  clear difference**. The five-run condition stands in for the seed spread the interval leaves out.
- This is agreement with Kelpwatch, for both sides: the index models learn from Kelpwatch's labels as the runs do. The
  index's fit and cutoff are held fixed across resamples, so their own uncertainty is not in the interval either.

Why AP: the plan's reasons (the ranking moves less than the call between reruns), and it does not depend on where
either side sets its call.

### Also reported, with no decision

- **The other pairs, same measure and interval.** `ls_s2` minus `idx_s2` (Q1 again, on AP) and `ls_l8` minus `idx_l8`,
  on both coasts; and on the middle coast the question 4 pair. Each run's own difference is listed beside the mean.
- **What Landsat adds to each.** `idx_s2l8` minus `idx_s2`, and the difference of the two gains: (mean AP of `ls_s2l8`
  minus mean AP of `ls_s2`) minus (AP of `idx_s2l8` minus AP of `idx_s2`), each with the interval above, on both
  coasts. The argument for a foundation model predicts that question 4 favors OlmoEarth while the Sentinel-2 pair
  does not, and that OlmoEarth gains more from Landsat than the index does. These are read together as a pattern, not
  as one test.
- **Every measure of the plan for the three index arms**, on both coasts, in 2024 Q2.
- **The census lines of amendment 2 for the index arms**: on the 2024 and 2022 censuses, the matches and the counts by
  part and class, for `idx_s2` and `idx_s2l8` at their calls. With one fit per arm there is no permutation test; each
  count is shown beside the five runs' range for the matching OlmoEarth arm.
- **Years.** `idx_l8` in every year from 2013 to 2026, middle and far coasts, with the measures the plan reports for
  the Landsat-only runs, beside them. Both are fit on 2016 to 2024, so 2013 to 2015 and 2025 to 2026 are years neither
  was fit on; this shows whether the runs hold up better there than the index.

### How results are described

The decisions keep their names, and by default a result is described only as what it measures: agreement with
Kelpwatch. A map is called better or worse only under these rules, which use amendment 2's census matches (on the
cells labeled Kelp or No kelp, 158 in 2024 and 146 in 2022). If amendment 2's 2022 gate leaves an arm out of the 2022
census, the rules use the 2024 census alone and say so.

- **Question 1** (permutation p over the 10 runs, as amendment 2).
  - "Agrees with Kelpwatch more" is written as Landsat improving OlmoEarth's map only if the `ls_s2l8` runs' matches
    are higher than the `ls_s2` runs' (p < 0.05) on at least one census and lower (p < 0.05) on neither. If they are
    lower on a census, it is written as closer to Kelpwatch at NAIP's expense in that year.
  - "Agrees with Kelpwatch less" is written as Landsat making the map worse only if the matches are lower (p < 0.05)
    on at least one census and higher on neither. If they are higher on a census, it is written as further from
    Kelpwatch but closer to NAIP in that year.
- **Question 4** (one fit against five runs, so by all five runs).
  - "OlmoEarth ranks better" is written as OlmoEarth giving the better map only if all five `ls_s2l8` runs' matches
    are above `idx_s2l8`'s on at least one census and all five are below it on neither. If all five are below on a
    census, it is written as ranking more like Kelpwatch while the index is closer to NAIP in that year.
  - "The index ranks better" is written as the index giving the better map only if all five runs' matches are below
    the index's on at least one census and all five are above it on neither. If all five are above on a census, it is
    written as the index ranking more like Kelpwatch while OlmoEarth is closer to NAIP in that year.
- In any other case, or with "no clear difference", the census lines are reported as they are, with no claim that
  either map is better.

### Inputs, code and run line

The index lines read the Sentinel-2 and Landsat bands of the `label_q2` windows (for the fit) and of the
`predict_<year>` windows (for scoring) from `rsl_landsat`, and the plan's cells files. The code goes into the repo with
tests on stand-in rasters, and is committed before the first job that writes Landsat pixels into the dataset (the
`landsat_smoke` rerun, or the Earth Engine smoke run if that route is taken), so it is frozen before any Landsat pixel
exists. `python -m kelp landsat` writes these lines into
`results.json` beside the plan's, with this amendment's SHA-256, and the index arms' per-cell values to
`outputs/landsat/index_cells_<year>.csv`. It reads the windows through the `--dataset` argument it already takes
(default `$PROJ/rsl_landsat`), so its run line and the run order do not change.

## What stays

Everything else in the plan and amendments 1 and 2: the imagery, both gates and the 5% trigger, the three OlmoEarth
arms and their settings, the measures, question 1's decision (far coast, 2024 Q2, AP, `ls_s2l8` against `ls_s2`), the
census lines, the run order and the run lines.

## Known limits

- **Both sides learn from Kelpwatch.** Question 4 is measured against Kelpwatch, so it shows which model ranks cells
  more like Kelpwatch with the same inputs, not which finds kelp better.
- **The census check leans by design.** Its cells were picked where the Sentinel-2 base runs and Kelpwatch disagree:
  in 2022 mostly canopy only Kelpwatch maps, which favors a map that agrees with Kelpwatch (often the index), and in
  2024 mostly canopy only OlmoEarth maps, which favors OlmoEarth. Matches also depend on each side's call, which the
  AP decision avoids. The index's own disagreements with Kelpwatch outside these cells are unlabeled. A NAIP census of
  cells where OlmoEarth and an index disagree is a separate plan.
- **One simple model.** The index arms are a logistic regression on two or three cell values, the kind of baseline
  Q1 asked about. A stronger model without pretraining (for example a tree ensemble on all bands) could do better; a
  win over this index does not show that pretraining is needed against every such model.
- **Landsat in the index is NDVI only**, from top-of-atmosphere values with no sun-angle term. NDVI does not need it,
  but the band 6 mask does: at these overpasses the values are lower than true reflectance by about 5 to 20%, so the
  0.028 cut, set on Sentinel-2 surface reflectance, masks somewhat less on Landsat.
- **Few segments.** The interval rests on 22 along-shore segments on the far coast (12 on the middle), so it is
  coarse; the seed spread and the index's fit are outside it (the five-run condition covers the first).
- One year (2024) for the decision.
