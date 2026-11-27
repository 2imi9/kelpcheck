# Landsat plan: does adding Landsat 8/9 help, and how does a Landsat-only model do before 2016?

Written on 2026-11-27, before any Landsat imagery is fetched or any Landsat model is trained. It is frozen by the git
commit that adds it. Background: `notes/landsat_feasibility_2026-11-18.md`.

## Questions

1. **Decision.** Does adding Landsat 8/9 to Sentinel-2 change how closely OlmoEarth v1.2 Tiny's ranking of kelp cells
   agrees with Kelpwatch on the far coast in April to June 2024?
2. **Reported, no decision.** The same on the middle coast and with the other measures; a Landsat-only model; and the
   NAIP disagreements of the first hand-label check.
3. **Reported, no decision.** Trained on 2016 to 2024, how does a Landsat-only model do in 2013 to 2015, years before
   Sentinel-2 that include the 2014 to 2016 warm event, and does its own confidence still find its errors there?

## What is known when this is written

- Sentinel-2 only, the five base seeds of Q2c (`ts_base_0` to `ts_base_4`, `cluster/model_tiny.yaml`, 2024 Q2,
  `docs/q2c.md`): middle coast F1 0.949 (sd 0.006), AP 0.994; far coast F1 0.817 (sd 0.033), AP 0.934 (sd 0.006), F1
  at Kelpwatch's count 0.843 (sd 0.010). Own confidence finds errors with AUC 0.955 to 0.971 (middle) and 0.977 to
  0.985 (far).
- NAIP 2024 (`docs/hand_labels.md`): of 100 labeled disagreements between the base runs and Kelpwatch, 73 are kelp or
  no kelp and 27 little kelp; the base runs match NAIP on 38 to 49 of the 73.
- Kelpwatch is made from Landsat surface reflectance at 30 m. No Landsat imagery has been read and no model with
  Landsat has been trained.

## Imagery

- Landsat 8 and 9, Collection 2 Level-1 (top of atmosphere, all 11 bands, the product OlmoEarth was pretrained on),
  from the `usgs-landsat` bucket on AWS (rslearn `aws_landsat.LandsatOliTirs`, requester pays). The same three 30-day
  periods from 1 April as Sentinel-2, the least cloudy scene first, mosaicked, on the same 10 m window grid
  (`cluster/landsat_layer.json`).
- Dataset `rsl_landsat`: a copy of `rsl_dataset` (the same windows, labels, split tags and Sentinel-2 periods) with the
  landsat layer and prediction windows for 2013 to 2015 added (`cluster/slurm/landsat_dataset.sbatch`).
- Gate (`landsat_check.sbatch`): every training and prediction window must have at least one Landsat period. If one does
  not, what to do is decided and written as an amendment before any model is trained. The check also counts the
  training, validation and test windows with 1, 2 or 3 Landsat periods (reported with the results). Periods are
  matched by position, so a window without its April period puts May's Landsat beside April's Sentinel-2; if more than
  5% of these windows have fewer than 3 periods, an amendment is written before training.
- Map gate (`export_maps.py`): a map fails if any sea pixel was seen by no period of the gating layer (Landsat for the
  Landsat-only runs, Sentinel-2 otherwise). A year whose map fails is listed with its count of unseen sea pixels and
  left out of the year table; a failed 2024 map needs an amendment before scoring.

## Models

Three arms, five runs each (seeds 0 to 4). All use `model_tiny.yaml`'s recipe and the same training, validation and
test windows; the split tags that Sentinel-2 set (windows with fewer than 3 Sentinel-2 periods are left out) are kept
for every arm. Only the input differs:

| Arm | Runs | Input | Model file |
|---|---|---|---|
| Sentinel-2 only (control) | `ls_s2_<seed>` | Sentinel-2 | `model_tiny.yaml` |
| Sentinel-2 and Landsat | `ls_s2l8_<seed>` | Sentinel-2 and Landsat | `model_tiny_s2l8.yaml` |
| Landsat only | `ls_l8_<seed>` | Landsat | `model_tiny_l8.yaml` |

The control repeats the base seeds in the copied dataset, so the three arms share the dataset and software. Each run
is one `seed_run.sbatch` job: fit, Studio's test split, the 2024 Q2 prediction of every sea pixel, and the score on the
30 m cells. The Landsat-only runs then predict and score 2013 to 2023, 2025 and 2026 (`predict_years.sbatch`, below).

## Measures

On the 30 m habitat cells against Kelpwatch (kelp at 20% canopy or more, no kelp at 0, cells in between left out), on
the cells every run scores, computed as in the Q2c seed runs (`kelp/seeds.py`, moved unchanged from script 18):

- AP: average precision of the cell's mean P(kelp), which does not depend on where the call is set.
- F1 as called, F1 at Kelpwatch's count, precision, recall, best F1, and F1 at the threshold tuned on the val cells.
- Q2a: AUC of the run's own uncertainty, 1 - |2P - 1|, for the cells where its call differs from Kelpwatch, and the
  share of those cells among the 10% least sure.

Coasts: middle (`test_unseen`) and far (`test_far`).

## Decision

Far coast, 2024 Q2, AP: Sentinel-2 and Landsat against Sentinel-2 only (`ls_s2l8` against `ls_s2`, five runs each).

- Exact two-sided permutation test over runs: all 252 ways of splitting the 10 runs into 5 and 5, on the difference of
  mean AP. The smallest possible p is 2 / 252 = 0.008.
- **Agrees with Kelpwatch more** if p < 0.05 and the difference is positive; **agrees with Kelpwatch less** if p < 0.05
  and it is negative; otherwise **no clear difference**.
- This is agreement with Kelpwatch, not accuracy (see Known limits). With the base seeds' sd of 0.006, five runs per
  arm can show a difference of about 0.01 AP; a smaller one would read as no clear difference.

Why this one: the middle coast is near its ceiling (AP 0.994), and in Q2c retraining moved the call (far F1 sd 0.033)
far more than the ranking (far AP sd 0.006), so AP can show a difference that F1 as called would hide.

## Also reported, with no decision

- Every measure on both coasts for the three arms and the base seeds, with the permutation p for each pair of arms
  (uncorrected; read together as a pattern). Control against base seeds shows how much a rerun alone moves the scores.
- NAIP: of the 73 disagreements labeled kelp or no kelp, how many each run's 2024 call matches (and how many it calls
  at all), per arm, with the permutation p for each pair of arms (uncorrected). These cells were picked where the
  Sentinel-2 base runs and Kelpwatch disagree, so they show whether Landsat moves the calls toward Kelpwatch or toward
  NAIP there, not how often an arm is right in general.
- The Landsat-only runs in each year from 2013 to 2026, middle and far coasts: AP, F1 as called, F1 at Kelpwatch's
  count, precision, recall and the Q2a pair, beside the same runs in 2024. 2013 to 2015 and 2025 to 2026 are years no
  run trained on, and no run trained on either coast in any year.
- One figure: per stretch and year, the cells Kelpwatch counts as kelp and the cells the Landsat-only runs call kelp.
  With one value per year, no test.

`python -m kelp landsat` writes all of it to `outputs/landsat/results.json` (with the SHA-256 of this plan and of the
code), `runs_2024.csv`, `years_l8.csv` and `outputs/figures/landsat_years.png`. No random draws: the permutation test
is exact, and the seeds fix the training runs.

## Known limits

- **Not independent of Kelpwatch.** Kelpwatch is made from Landsat. A model that sees Landsat may agree with Kelpwatch
  more because it sees what Kelpwatch saw, not because it finds kelp better, and most of all the Landsat-only arm. The
  NAIP cells are the only independent check here, and they are few and were picked from Sentinel-2's disagreements.
- One year (2024) for the decision; five runs per arm.
- No cloud mask, as for Sentinel-2: the least cloudy scene of each period is used whole.
- Landsat is 30 m (15 m for band 8), resampled to the 10 m windows. Periods are matched by position, not
  by date (`use_legacy_timestamps`): Sentinel-2 training windows all have 3 periods, Landsat ones may have fewer
  (see Gate).
- Level-1 is top of atmosphere, as in OlmoEarth's pretraining; Kelpwatch uses surface reflectance.
- Looks differ by year: Landsat 9 adds a second satellite from 2022, and Landsat 8 began regular imaging in April 2013.

## Run

Each AICR job needs the owner's OK with its cost first. In order: `landsat_dataset` (copy, no network),
`landsat_smoke` (six windows; needs the AWS key), `landsat_materialize` (15 groups), `landsat_check`, the 15 runs,
the extra years, then `python -m kelp landsat --naip <hand_labels_2024>/confidence/confidence_cells.csv` (CPU).

The 15 runs, one `seed_run.sbatch` job each with exactly these settings, run one at a time (`--dependency=singleton`;
each run adds its output layer to the dataset config), for each seed S from 0 to 4:

```bash
T=~/kelp_thesis/cluster/slurm C=/home/qi_zim_neu/kelp_thesis/cluster D=/scratch/qi_zim_neu/kelp_thesis/rsl_landsat
sbatch --dependency=singleton --export=ALL,DATASET=$D,RUN_NAME=ls_s2_$S,SEED=$S,BASE_YAML=$C/model_tiny.yaml $T/seed_run.sbatch
sbatch --dependency=singleton --export=ALL,DATASET=$D,RUN_NAME=ls_s2l8_$S,SEED=$S,BASE_YAML=$C/model_tiny_s2l8.yaml $T/seed_run.sbatch
sbatch --dependency=singleton --export=ALL,DATASET=$D,RUN_NAME=ls_l8_$S,SEED=$S,BASE_YAML=$C/model_tiny_l8.yaml,COVER_LAYER=landsat $T/seed_run.sbatch
```

The extra years, after the five Landsat-only runs:

```bash
sbatch --export=ALL,RUNS="ls_l8_0 ls_l8_1 ls_l8_2 ls_l8_3 ls_l8_4",YEARS="2013 2014 2015 2016 2017 2018 2019 2020 2021 2022 2023 2025 2026",COVER_LAYER=landsat $T/predict_years.sbatch
```
