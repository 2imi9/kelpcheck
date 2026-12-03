# Model size: does a bigger OlmoEarth encoder follow Kelpwatch more, or NAIP? (written 2026-12-03)

**Status: preregistered.** Written before any OlmoEarth v1.2 Base run is trained and before any Base model has called
a kelp cell. It is frozen by the git commit that adds it. The analysis code and the chip code are committed before
their jobs run, and the estimate code before any label below is saved.

## Why

So far the fine-tuned map learns Kelpwatch well, including where Kelpwatch is wrong: against Kelpwatch it scores high
and its confidence finds the disagreements, while against blind NAIP labels it is closer in one year, further in
another and not clearly different pooled, and its confidence does not find its NAIP errors. Every run so far uses
OlmoEarth v1.2 Tiny. So the question is whether that is a small model's limit: would a bigger encoder, fine-tuned the
same way on the same labels, follow Kelpwatch even more closely, or come closer to NAIP? OlmoEarth v1.2 Base is the
same release at a larger size (768 wide against Tiny's 192, the same 12 layers), so only the size changes.

## Questions

1. **Decision K (Kelpwatch).** On the far coast in April to June 2024, does the Base arm rank kelp cells more or less
   like Kelpwatch than the Tiny control?
2. **Decision N (NAIP).** Over the three NAIP years pooled (2020, 2022 and 2024), where the Base map and the Tiny map
   differ, does NAIP back one of them by more than a rerun alone gives?
3. **Reported, no decision.** Every other measure on both coasts and in each year, each year's NAIP reading, Base
   against Kelpwatch and against the base runs on NAIP, and whether Base's own confidence finds its errors against
   Kelpwatch and against NAIP.

## What is known when this is written

- The Tiny control, `ls_s2` (five runs, `model_tiny.yaml`, dataset `rsl_landsat`; `docs/landsat.md`), 2024 Q2: far
  coast AP 0.935, F1 as called 0.818, own-confidence AUC 0.981; middle coast AP 0.994, F1 0.948. A rerun alone moves
  far-coast AP by 0.001 (`ls_s2` against `ts_base`, p 0.88).
- The three NAIP censuses of the base runs (`ts_base`) against Kelpwatch: OlmoEarth closer in 2020, Kelpwatch closer in
  2022, no clear difference in 2024 or pooled (-0.44 to +0.39 points). Where two maps disagree, NAIP backs the map that
  calls kelp on 408 of 449 clear cells. The base runs' confidence against NAIP: AUC 0.50 to 0.62 in 2024, 0.11 to 0.29
  in 2022 and 0.44 to 0.53 in 2020.
- The Landsat NAIP check (`protocols/exploratory/exploratory_landsat_naip.md`, job 2012329) labeled every kept cell
  where the `s2`, `s2l8` or `l8` map differs from Kelpwatch (sets P, Q and R). It also read `s2` against `ts_base`, two
  arms with the same recipe and inputs: pooled A, B and U of 27, 11 and 13, +0.01 to +0.10 points, which the census
  rule reads as `s2` closer (no clear difference in 2024, `s2` closer in 2022 and 2020). A census reading that small
  can come from a rerun alone.
- No Base model has been fine-tuned on these labels. A v1.3 Base was set up in October (`cluster/model_v13.yaml`; its
  one-batch smoke test is job 1566589 in `cluster/README.md`) and then put on hold. No Base map has been scored.

## Models

Two arms, five runs each (seeds 0 to 4), on the same dataset (`rsl_landsat`: the same windows, labels, split tags and
Sentinel-2 periods), software and recipe:

| Arm | Runs | Encoder | Model file |
|---|---|---|---|
| `s2`, Tiny (control, already run) | `ls_s2_<seed>` | OlmoEarth v1.2 Tiny, 192 wide | `cluster/model_tiny.yaml` |
| `b12`, Base | `sz_b12_<seed>` | OlmoEarth v1.2 Base, 768 wide | `cluster/model_base12.yaml` |

`model_base12.yaml` is `model_tiny.yaml` with the encoder's model id and width changed and the decoder's input width
set to match (768). Everything else is the same: Sentinel-2 only, patch 4, 128 px crops, three 30-day periods from
1 April, the UNet decoder with one convolution per resolution, cross entropy, batch 24, learning rate 1e-4 with layer
decay 0.65 over 12 layers, the plateau schedule, early stopping and the best checkpoint on validation accuracy, at most
100 epochs, 32-bit floats. The recipe is the one used for Tiny (Studio's); nothing is tuned for Base. The weights are
`allenai/OlmoEarth-v1_2-Base` from Hugging Face at revision `2e99a734a30e9aeb993aaa39946c6dcf554739e0` (`config.json`
and `weights.pth`, 1.03 GB), put into the project's Hugging Face cache on AICR on 2026-12-03, before this plan was
committed. Its config gives 768 wide, 12 layers and 12 heads (Tiny's: 192, 12 and 3), and both files resolve with the
Hub offline, as the runs load them.

Each run is one `seed_run.sbatch` job: fit, Studio's test split, the 2024 Q2 prediction of every sea pixel, and the
score on the 30 m cells. Then `predict_years.sbatch` predicts and scores 2020 and 2022 Q2 for the five Base runs, with
the Sentinel-2 map gate. If a job fails:

- A crash or a node failure: the failed job's run folder and outputs are renamed and kept (with the job id), and the
  same line and the rest of the chain are submitted again.
- A time limit: the same, with a longer limit or `predict_years.sbatch` split by run, after the owner's go-ahead.
- Out of GPU memory at batch 24: the chain stops, and the fix is set by an amendment before any Base run is scored.
- A map that fails the gate: an amendment before it is scored.

## Measures against Kelpwatch

As in the Landsat plan (`protocols/landsat/prereg_landsat.md`), on the 30 m habitat cells against Kelpwatch (kelp at
20% canopy or more, no kelp at 0, cells in between left out), on the cells every run of `sz_b12`, `ls_s2` and
`ts_base` scores in that year (one cell set for every Kelpwatch line of the year, decision K included), computed as in
`kelp/seeds.py`: AP of the cell's mean P(kelp); F1 as called, F1 at Kelpwatch's count, precision, recall, best F1 and
F1 at the threshold tuned on the val cells; and Q2a, the AUC of the run's own uncertainty u = 1 - |2P - 1| for the
cells where its call differs from Kelpwatch, with the share of those cells among the 10% least sure. Coasts: middle
(`test_unseen`) and far (`test_far`).

## Decision K

Far coast, 2024 Q2, AP: `sz_b12` against `ls_s2`, five runs each.

- Exact two-sided permutation test over runs: all 252 ways of splitting the 10 runs into 5 and 5, on the difference of
  mean AP. The smallest possible p is 2 / 252 = 0.008.
- **Agrees with Kelpwatch more** if p < 0.05 and the difference is positive; **agrees with Kelpwatch less** if
  p < 0.05 and it is negative; otherwise **no clear difference**.
- This is agreement with Kelpwatch, not accuracy. With the base runs' far-coast AP sd of 0.006
  (`protocols/landsat/prereg_landsat.md`), five runs per arm can show a difference of about 0.01 AP; a smaller one
  would likely read as no clear difference.

## The NAIP maps and cells

- **Years and cells.** 2024, 2022 and 2020 (April to June), each on the kept cells of that year's census: 9,926, 9,816
  and 10,504, so N = 30,246 pooled. A kept cell is wholly imaged by NAIP in the quarter, has a call from every base
  run, and has no Kelpwatch canopy above 0 and below 20%.
- **Maps.** Kelpwatch's Q2 class, and five OlmoEarth maps, each the 3-of-5 call of its five runs (kelp where at least 3
  of the 5 call kelp; a run with no call counts as not calling kelp): `ts_base`, `s2`, `s2l8` and `l8`, as in the
  Landsat NAIP check, and `b12`.
- **Cells to label.** In each year, a kept cell where the `b12` map differs from Kelpwatch and no labeled chip of that
  year covers it yet. The labeled sets are those in `docs/hand_labels.md` when this plan is committed: in 2024 sets H
  and C, in 2022 set Y, in 2020 set X (with its KD cells), and the Landsat sets P (2024), Q (2022) and R (2020), each
  with its decoys. Sets S, T and U have chips but no labels and are not counted, nor is any set of a later plan. With
  the Landsat check's completed set, this labels every kept cell where any of the five OlmoEarth maps differs from
  Kelpwatch; the maps are 0 or 1, so every cell where two of the maps differ is among them. A cell labeled twice keeps
  its first label.
- No sample: every such cell gets a chip. If a year has more than 300, the chip job stops before any chip is made and
  this plan is amended first.

## Decision N

Pooled over the three years, `b12` against `s2` by the census rule, with a rerun's gap as the margin. Labels are read
as before: Kelp 1, No kelp 0, `?` (Little kelp or Can't tell). On the cells where the two maps differ, A cells are those
where `b12` matches NAIP, B where `s2` does, and U are labeled `?`. The accuracy difference over the N = 30,246 kept
cells lies between (A - B - U) / N and (A - B + U) / N.

- **The `b12` map is closer to NAIP** if A - B - U > 29, **the `s2` map is** if A - B + U < -29, and otherwise there
  is **no clear difference beyond a rerun**.
- 29 cells (0.096 points) is the largest gap the `s2`-against-`ts_base` bounds allow (27 - 11 + 13). A reading whose
  bounds exclude 0 but not the margin is reported as the census rule gives it, with the note "no larger than a rerun
  alone gives".
- Each year's reading (bounds against 0) is reported beside the decision. If one year reads `b12` closer and another
  `s2` closer, the decision carries the note "the years disagree"; the years do not change the decision.
- A, B and U are given with every reading, with the differing cells split by which map calls kelp and NAIP's classes
  in each part.

## How the two decisions are read together

| K | N | Described as |
|---|---|---|
| more | `b12` closer | The bigger model is closer to both Kelpwatch and NAIP |
| more | no clear difference beyond a rerun | The bigger model follows Kelpwatch more without coming closer to NAIP |
| more | `s2` closer | The bigger model follows Kelpwatch more and is further from NAIP |
| no clear difference | `b12` closer | The bigger model is closer to NAIP at the same agreement with Kelpwatch |
| no clear difference | no clear difference beyond a rerun | No clear effect of size on either reference |
| no clear difference | `s2` closer | The bigger model is further from NAIP at the same agreement with Kelpwatch |
| less | `b12` closer | The bigger model moves from Kelpwatch toward NAIP |
| less | no clear difference beyond a rerun | The bigger model follows Kelpwatch less without coming closer to NAIP |
| less | `s2` closer | The bigger model follows Kelpwatch less and is further from NAIP |

Each NAIP reading names fixed maps ("the `b12` map is closer to NAIP than the `s2` map"), not an effect of size in
general.

## Expectation (written before any of it is computed; not a test)

More capacity fits the training labels more closely, so I expect K to read "more" or "no clear difference", and N "no
clear difference beyond a rerun", with each year following which map calls more partial canopy, as in the earlier
checks. I expect Base's confidence against NAIP to stay near or below 0.5, as Tiny's did.

## Also reported, with no decision

1. Every Kelpwatch measure on both coasts for `sz_b12`, `ls_s2` and `ts_base`, in 2024 and in 2020 and 2022, each year
   on its cell set above, with the permutation p for `sz_b12` against `ls_s2` (uncorrected; read together as a
   pattern).
2. NAIP, per year and pooled, by the census rule (bounds against 0, and pooled also against the 29-cell margin): `b12`
   against `s2`, `b12` against `ts_base`, and `b12` against Kelpwatch, each with A, B and U, the split by which map
   calls kelp, and each map's number of kelp cells on the kept cells; `s2` against `ts_base` is given beside them as
   the size of a rerun's gap.
3. Per run, on the clear cells of the completed set: matches with NAIP; and the kept cells where that run's own call
   differs from Kelpwatch and no label covers it, since a single run can differ where its arm's 3-of-5 call does not.
4. Confidence against NAIP: per run, the AUC of u for the run's errors against NAIP on the clear cells of the completed
   set, by year and pooled, with the mean per arm and the permutation p. These cells were chosen where some map differs
   from Kelpwatch, so this AUC is on a selected set, as the earlier NAIP confidence lines were.
5. By coast (middle, far): A, B and U for `b12` against `s2`.
6. Checks. `ts_base` against Kelpwatch must give each census's own A, B and U (2024: 103, 55, 60; 2022: 17, 129, 20;
   2020: 101, 44, 45), and `s2` against Kelpwatch and against `ts_base` the Landsat NAIP check's lines (job 2012329;
   pooled 228, 219, 130 and 27, 11, 13). Also: how many cells to be labeled already had a label, the repeats fetched
   again, and the decoy and repeat checks per set and over the three sets, flagged below 80% as in that check; if
   either flags over the three sets, every reading carries the note that old and new labels may not be comparable.

## Chips

- One set per year, in `hand_labels/naip2024_size/`, `naip2022_size/` and `naip2020_size/`, with ids L001 on (2024),
  M001 on (2022) and N001 on (2020), letters that no earlier set or written plan uses.
- Each set holds the cells to be labeled; **10 decoys**, 5 kept cells where Kelpwatch and all five OlmoEarth maps call
  kelp and 5 where all call none, drawn from the cells no labeled chip of the year covers, in cells-file row order,
  kelp first, with numpy `default_rng([year, 71])`; and **10 repeats**, census cells of the year drawn with
  `default_rng([year, 72])` from the census cells in cells-file row order, each drawn again from its first chip's saved
  pixels and checked pixel for pixel against that chip. The list (cells to be labeled in cells-file row order, then the
  kelp decoys, the no-kelp decoys and the repeats) is shuffled once with `default_rng([year, 73])`. These seeds are not
  used by any earlier set or written plan.
- Each new chip is fetched and drawn as that year's earlier chips were, exactly as in the Landsat NAIP check: 2024 from
  USDA's NAIP image service with the first set's contrast stretch; 2022 and 2020 from Planetary Computer's NAIP quarter
  quads with each set's own stretch, the same quads and the same seam rule. Each repeat is also fetched again from the
  source, and the job reports how many come back pixel for pixel the same.
- Before labeling, the log prints only the number of chips per set; counts by map, direction and coast stay in the key
  folders on AICR until the labels are committed.

## Labeling

The same labeler, one pass per set, on the same page (`label.html`, unchanged), blind to every map's call, the stratum,
and which chips are repeats or decoys. The three label files are committed before the estimate job reads any key.

## Known limits

- Agreement with Kelpwatch is not accuracy. NAIP is the only independent reference here, and its cells are where some
  map differs from Kelpwatch: a census reading says which map NAIP backs there, not either map's accuracy on the coast.
- Both arms use the recipe set for Tiny. A recipe tuned for Base (learning rate, epochs, precision) might do
  differently and is not tried, so a reading here is about Base under this recipe, not about every Base model.
- Five runs per arm and one year for decision K. The census bounds hold the 3-of-5 maps fixed and leave out the spread
  between seeds; the 29-cell margin, from a single rerun, stands in for it as a yardstick, not a test.
- The Tiny control ran on RTX nodes and the Base runs use B200 nodes, for memory. The GPU type should change results
  only through floating-point order, but it is a difference between the arms.
- Where maps disagree NAIP mostly shows kelp, and NAIP's Kelp class has no 20% floor as Kelpwatch's has, so a NAIP
  reading is largely which map calls more partial canopy; the split by which map calls kelp shows how much.
- One labeler, who knows the earlier answers, with 10 decoys per set; the repeats show how stable the labeling is
  between sessions, which matters because new and old labels are counted together.
- One NAIP day per year against April-to-June composites; Kelpwatch is quarterly.

## Run

The owner approved the training chain below and its cost on 2026-12-03: B200 nodes only, at most 4 hours per job, and
any failure stops the chain. Every later job needs the owner's go-ahead with its cost.

1. The weights, once, on the login node: done before this plan was committed (see Models).
2. The five Base runs, one at a time, each only after the previous one succeeds, then 2020 and 2022. About 6 to 15 GPU
   hours in all: a Base fit was estimated in October at 0.5 to 2 GPU hours against 3 to 6 minutes for Tiny, the
   Landsat plan's Tiny jobs took about 3 to 10 minutes each (fit, test, prediction and scoring), and the first run
   measures it.

   ```bash
   T=~/kelp_thesis/cluster/slurm C=/home/qi_zim_neu/kelp_thesis/cluster D=/scratch/qi_zim_neu/kelp_thesis/rsl_landsat
   J=$(sbatch --parsable -p b200-batch --export=ALL,DATASET=$D,RUN_NAME=sz_b12_0,SEED=0,BASE_YAML=$C/model_base12.yaml $T/seed_run.sbatch)
   for S in 1 2 3 4; do
     J=$(sbatch --parsable -p b200-batch -d afterok:$J --kill-on-invalid-dep=yes --export=ALL,DATASET=$D,RUN_NAME=sz_b12_$S,SEED=$S,BASE_YAML=$C/model_base12.yaml $T/seed_run.sbatch)
   done
   sbatch -p b200-batch -t 04:00:00 -d afterok:$J --kill-on-invalid-dep=yes --export=ALL,RUNS="sz_b12_0 sz_b12_1 sz_b12_2 sz_b12_3 sz_b12_4",YEARS="2020 2022",COVER_LAYER=sentinel2_l2a $T/predict_years.sbatch
   ```

3. Later: the analysis (`python -m kelp size`, CPU), committed before it runs; the chip job (CPU, with network) for the
   cells to be labeled; the owner labels the three sets and commits the label files; the estimate job (CPU, no
   network).
