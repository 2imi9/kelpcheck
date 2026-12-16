# Comparison rules for the random test sample (2026-12-16)

Adds to [`plan_random_test_sample.md`](plan_random_test_sample.md) (commit ccafd6f) and changes nothing in it. Written
before any cell is drawn or labeled. The git commit that adds this file freezes it.

Known when written: against Kelpwatch in 2024, an NDVI cutoff is about level with the OlmoEarth runs (F1 0.939 and
0.949 on the middle coast, 0.830 and 0.817 on the far coast).

## 1. Seeds

Every trained model runs with at least three seeds (0, 1, 2; more if they exist). Its score is the mean over its
seeds. The lowest and highest seed are reported beside it.

## 2. Comparing two maps

- Both maps are scored on the same pixels. Main score: mIoU. Kelp F1 is reported beside it.
- The difference is the first map's mean score minus the second's, from counts pooled over the whole sample.
- **Interval:** resample 990 m blocks with replacement, within each coast, among blocks that hold a scored cell. A
  block brings all its cells from all years, for both maps and every seed.
- 10,000 resamples, numpy `default_rng([2024, 2022, 2020, 74])`, the 2.5 and 97.5 percentiles. A resample where a
  score is undefined is drawn again, and the number of those is reported.
- A comparison with a model trained on NAIP-made labels uses the 2024 cells only.

## 3. When one map is called better

- **Against the hand labels:** only if the mIoU interval leaves out zero, on the same side, under all three readings
  of the unclear cells (ignored, counted as kelp, counted as none). Otherwise: no clear difference.
- **Against Kelpwatch:** only if the interval leaves out zero. There are no unclear cells there.
- Each statement names its reference. If the two references disagree, both are given and neither is picked.
- Each interval is its own 95% statement. Nothing is corrected for many pairs, and the number of pairs is reported.

## 4. Baselines without a trained model

| Baseline | Rule |
|---|---|
| All none | every cell is no kelp |
| All kelp | every cell is kelp |
| Last year's map | Kelpwatch, April to June of the year before (2019, 2021, 2023): kelp at 20% canopy or more, else none |
| NDVI and KD | one cutoff each, tuned on the training coast against Kelpwatch |

- Cells with no Kelpwatch value the year before are dropped for both maps in comparisons with last year's map.
- Every trained model is compared with last year's map and with NDVI. These two results are always reported, whichever
  way they fall.

## Limits

- Resampling blocks allows for likeness within a block, not between neighbouring blocks.
- Seeds show the spread from training, not from the choice of training data.
- With about 100 blocks on two coasts, the percentile interval is approximate.
