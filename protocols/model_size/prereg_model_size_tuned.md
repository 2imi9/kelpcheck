# Model size with tuned training settings (written 2026-12-03)

**Status: preregistered.** Written before any run of the search below and before any tuned model has called a
kelp cell. It is frozen by the git commit that adds it. The search code is committed before its jobs run, the analysis
and chip code before theirs, and the estimate code before any label of the new sets is saved.

## Why

`protocols/model_size/prereg_model_size.md` trained OlmoEarth v1.2 Base with the training settings set for Tiny, the
ones OlmoEarth Studio uses (learning rate 1e-4 with layer decay 0.65, a plateau schedule, early stopping and the
checkpoint on micro validation accuracy). Its decision K came out "agrees with Kelpwatch less", and its known limits
say that settings tuned for Base might do differently. Here each size gets its own training settings, chosen by the
same search on the validation windows only, and five new runs per size use them. The question is whether the size
effect holds when each size is trained with settings chosen for it.

## What is known when this is written

- The first plan's decision K (job 2036481): far-coast AP in 2024 Q2, 0.883 for Base (`sz_b12`, sd 0.020) against
  0.935 for Tiny (`ls_s2`, sd 0.009), -0.053, p 2/252 = 0.008. Its other AP lines, Base minus Tiny: 2024 middle -0.008
  (p 0.008); 2022 far -0.005 (p 0.063), middle 0.000; 2020 far +0.013 (p 0.008), middle +0.001 (p 0.032). A rerun
  alone (`ls_s2` against `ts_base`) moves AP by at most 0.001 in every line.
- Its decision N is not known: sets L, M and N are drawn (155, 51 and 54 chips) and not labeled yet.
- The search below was designed by a separate AI model (Claude Fable), given only the training files under `cluster/`
  and told not to open any held-out result. The person who writes and runs this plan knows the results above.

## Arms

All on the same dataset as the first plan (`rsl_landsat`: the same windows, labels, split tags and Sentinel-2
periods), the same software and the same run steps (`seed_run.sbatch`: fit, Studio's test split, the 2024 Q2
prediction and the score on the 30 m cells; then `predict_years.sbatch` for 2020 and 2022 with the map gate).

| Arm | Runs | Encoder | Training settings |
|---|---|---|---|
| `tiny_t`, Tiny, tuned | `tu_tiny_<seed>` | OlmoEarth v1.2 Tiny | chosen by the search (`cluster/model_tiny_tuned.yaml`) |
| `base_t`, Base, tuned | `tu_base_<seed>` | OlmoEarth v1.2 Base | chosen by the search (`cluster/model_base12_tuned.yaml`) |
| `s2`, Tiny (already run) | `ls_s2_<seed>` | OlmoEarth v1.2 Tiny | `cluster/model_tiny.yaml` |
| `b12`, Base (already run) | `sz_b12_<seed>` | OlmoEarth v1.2 Base | `cluster/model_base12.yaml` |

Seeds 0 to 4 for each tuned arm. If the search keeps a size's current settings, that size's tuned arm is its existing
five runs (`ls_s2` or `sz_b12`) and nothing is rerun for it. If both sizes keep them, decisions K2 and N2 are the first
plan's K and N, nothing else is run, and this plan reports only its search.

## The search

The tuner chose the candidates, the score and the rules below before any search run. They are the same for both
sizes.

**Candidates.** Each changes only training settings of `cluster/model_tiny.yaml` (Tiny) or
`cluster/model_base12.yaml` (Base); one file per candidate and size is in `cluster/tune/`.

| | Learning rate | Layer decay | Schedule | Epochs | Early stopping | Checkpoint on | Clip |
|---|---|---|---|---|---|---|---|
| C0, current | 1e-4 | 0.65 | plateau on the training loss (x0.2, patience 2, cooldown 10) | up to 100 | `val_accuracy`, 20 | `val_accuracy` | none |
| C1 | 1e-4 | 0.65 | as C0 | up to 100 | kelp F1, 20 | kelp F1 | none |
| C2 | 1e-4 | 0.65 | cosine over 50 epochs, to 0 | 50 | none | kelp F1 | 1.0 |
| C3 | 3e-5 | 0.80 | as C2 | 50 | none | kelp F1 | 1.0 |
| C4 | 3e-4 | 0.65 | as C2 | 50 | none | kelp F1 | 1.0 |
| C5 | 1e-4 | 0.80 | as C2 | 50 | none | kelp F1 | 1.0 |

Kelp F1 is `val_present_classwise_f1`, the F1 of the kelp class on the 44 validation windows; micro `val_accuracy`
mostly counts no-kelp pixels. The learning rate moves one 3x step each way, since a bigger encoder often wants a lower
one. Layer decay 0.8 lets the lower encoder layers change more: at 0.65 the lowest get under 1% of the top rate. The
plateau schedule cuts the rate by 5x when an epoch's training loss, a mean of only 13 steps, stalls, so the cuts come at
different times for different seeds; the cosine schedule gives every seed the same full decay. Clipping at 1.0 guards
the new decoder, which starts with no warm-up. Weight decay, the batch size (24) and the precision (32-bit) stay.

**Runs.** Fit only, on the train windows with the validation windows checked after each epoch
(`cluster/slurm/tune_fit.sbatch`): no test split, no prediction, no score on the cells. C0 is not rerun: its runs are
`ls_s2_0` to `ls_s2_4` (Tiny) and `sz_b12_0` to `sz_b12_4` (Base), read from their fit logs. Round 1 runs C1 to C5 for
each size on seeds 0 and 1, 20 runs named `hp_<size>_c<k>_<seed>`, all on B200 nodes (the fit job asks only for them,
and the score records each job's node).

**Score.** Only each run's fit log is read (`lightning_logs/version_0/metrics.csv`; a test log is never read). e* is
the first epoch where the run's own checkpoint metric is at its highest (the epoch its `best.ckpt` holds; for C0 that
metric is `val_accuracy`), and S is the mean kelp F1 over the epochs from e* - 2 to e* + 2 that exist. A candidate's
score is the mean S over its seeds. The noise unit sd is the sample standard deviation of C0's five S values for that
size, at least 0.005. A search fit that fails (a crash, a lost node, running out of GPU memory or the 1-hour limit) is
rerun once with the same seed and settings, its folder kept under a new name; a second failure, or a run whose log has a
NaN loss or a NaN kelp F1 or checkpoint metric, scores 0. This rule alone applies to the search fits. Where
challengers, or the two finalists, are within 0.25 sd of the highest mean S, the earliest in the order C1 to C5, F2
counts as the highest. C0 never enters a tie: the rules below compare it with the others by their own margins. C0's
fit logs and configs date from 2026-11-30 (Tiny) and 2026-12-03 (Base) and scratch purges files untouched for 30
days, so the search is scored before 2026-12-30, and each scoring job keeps a copy of every log and config it reads.

**Round 2.** For each size: if no challenger's round-1 mean S is above C0's five-seed mean, round 2 is skipped and C0
stays. Otherwise the top round-1 challenger is finalist F1 and runs seeds 2, 3 and 4, so it has five seeds like C0. The
tuner may also name one new point F2 per size, with a written reason, run on seeds 0, 1 and 2, from: learning rate
1e-5, 3e-5, 5e-5, 1e-4, 2e-4 or 3e-4; layer decay 0.65, 0.75, 0.8 or 0.9; 50 or 100 epochs; a cosine schedule to 0
over all the epochs with no early stop, or C0's plateau schedule with early stopping on kelp F1 (patience 20); the
encoder frozen for the first 0 or 3 epochs (`SimpleFreeze` on `[model, encoder, 0]` with `unfreeze_at_epoch: 3`);
clipping none or 1.0; the checkpoint on kelp F1. F2 must differ from each of C1 to C5 in at least one of these. For
this choice the tuner sees only `for_tuner.json`: per run (C0's included) the candidate, seed, status, epochs run, e*,
S, the highest kelp F1 and `val_loss` at e*, with its kelp F1 and `val_loss` by epoch; per size each candidate's mean
S, sd and F1; and whether an F2 is allowed. It is not shown this plan's "What is known" numbers, nor any test, map or
Kelpwatch result. Its choice and reason are recorded as given.

**Budget.** One rule: if round 1's fits, reruns included, take more than 100 B200 GPU minutes in all (the sum of their
jobs' elapsed times in sacct), round 2 has no F2. F1 runs in any case, since the pick needs its five seeds. The search
is expected to take up to about 150 minutes; that is an estimate, not a rule. In the earlier runs a Base fit took
about 5 to 6 minutes and a Tiny fit about 3 to 4, with early stopping; C2 to C5 run their 50 epochs without it, so
round 1 may well pass 100 minutes.

**Pick.** For each size, the finalist with the higher mean S (F1 over its five seeds, F2 over its three, ties as
above) replaces C0 only if its mean S is above C0's five-seed mean by more than sd and its S beats C0's on at least 3 of
their 5 shared seeds (2 of 3 for F2). Otherwise C0 stays; if the higher finalist fails, the other is not tried. F1 can
be a challenger whose round-1 mean is not above C0's, when it ties the top one; it runs all the same. The picked file
becomes `cluster/model_tiny_tuned.yaml` or `cluster/model_base12_tuned.yaml`, changed only in its header, and is
committed before the five final runs. The search is scored by `python -m kelp tune` after each round, which writes
every run's numbers, each candidate's mean, sd, round 2's runs and the pick.

## Measures against Kelpwatch

As in the first plan: on the 30 m habitat cells against Kelpwatch (kelp at 20% canopy or more, no kelp at 0, cells in
between left out), on the cells every run of `tiny_t`, `base_t`, `s2`, `b12` and `ts_base` scores in that year (one
cell set for every Kelpwatch line of the year, decision K2 included), computed as in `kelp/seeds.py`: AP, F1 as
called, F1 at Kelpwatch's count, precision, recall, best F1, F1 at the threshold tuned on the val cells, and the AUC of
the run's own uncertainty for the cells where its call differs from Kelpwatch, with the share of those cells among the
10% least sure. Coasts: middle (`test_unseen`) and far (`test_far`).

## Decision K2

Far coast, 2024 Q2, AP: `base_t` against `tiny_t`, five runs each. Exact two-sided permutation test over the 252 ways
of splitting the 10 runs into 5 and 5, on the difference of mean AP. **Agrees with Kelpwatch more** if p < 0.05 and the
difference is positive, **agrees with Kelpwatch less** if p < 0.05 and it is negative, otherwise **no clear
difference**. This is agreement with Kelpwatch, not accuracy.

## Decision N2

Pooled over 2020, 2022 and 2024 on the first plan's kept cells (N = 30,246), the `base_t` map against the `tiny_t` map,
each the 3-of-5 call of its five runs, by the census rule with the first plan's margin: A cells where `base_t` matches
NAIP, B where `tiny_t` does, U labeled `?`. **The `base_t` map is closer to NAIP** if A - B - U > 29, **the `tiny_t` map
is** if A - B + U < -29, otherwise **no clear difference beyond a rerun**. The notes "no larger than a rerun alone
gives" and "the years disagree" are given as in the first plan.

## How the two decisions are read together

The first plan's table, with "the bigger model" read as "Base with its tuned settings, against Tiny with its tuned
settings".

## Also reported, with no decision

1. Every Kelpwatch measure on both coasts and in each year for the five arms, with the permutation p (uncorrected,
   read together as a pattern) for `base_t` against `tiny_t`, `base_t` against `b12` (what tuning did to Base) and
   `tiny_t` against `s2` (what tuning did to Tiny).
2. NAIP, per year and pooled, by the census rule (bounds against 0, and pooled also against the 29-cell margin):
   `base_t` against `tiny_t`, `b12` and Kelpwatch; `tiny_t` against `s2` and Kelpwatch; `s2` against `ts_base` beside
   them as the size of a rerun's gap. Each with A, B and U, the split by which map calls kelp, and each map's number
   of kelp cells on the kept cells.
3. Per run, on the clear cells of the completed set: matches with NAIP, and the kept cells where that run's own call
   differs from Kelpwatch and no label covers it.
4. Confidence against NAIP: per run, the AUC of u for the run's errors against NAIP on the clear cells of the
   completed set, by year and pooled, given only with at least 10 errors and 10 right calls, with the mean per arm and
   the permutation p.
5. By coast (middle, far): A, B and U for `base_t` against `tiny_t`.
6. The search record: every candidate's validation numbers, the tuner's second-round choice as it gave it, and the
   pick.
7. Checks: `ts_base` against Kelpwatch must give each census's A, B and U (2024: 103, 55, 60; 2022: 17, 129, 20; 2020:
   101, 44, 45), `s2` against Kelpwatch and against `ts_base` the Landsat NAIP check's lines (job 2012329), and `b12`
   against `s2` the first plan's estimate, if that has run. The decoy and repeat checks per set and over the three
   sets, flagged below 80%.

## Chips

- One set per year, in `hand_labels/naip2024_tuned/`, `naip2022_tuned/` and `naip2020_tuned/`, with ids D001 on (2024),
  E001 on (2022) and F001 on (2020), letters no earlier set or written plan uses.
- Cells to label: in each year, the kept cells where the `tiny_t` or the `base_t` map differs from Kelpwatch and no
  chip of that year covers them yet. Covered: sets H and C (2024), Y (2022), X (2020), the Landsat sets P, Q and R,
  and the first plan's sets L, M and N, which must be labeled and committed before this plan's estimate job runs.
  A cell labeled twice keeps its first label. If an arm kept its current settings, its map adds no cells.
- **10 decoys**, 5 kept cells where Kelpwatch and all seven OlmoEarth maps (`ts_base`, `s2`, `s2l8`, `l8`, `b12`,
  `tiny_t`, `base_t`) call kelp and 5 where all call none, from the cells no chip of the year covers, in cells-file
  row order, kelp first, with numpy `default_rng([year, 81])`; **10 repeats**, census cells drawn with
  `default_rng([year, 82])`; the list shuffled once with `default_rng([year, 83])`. Fetched and drawn exactly as the
  first plan's sets. If a year has more than 300 cells to label, the chip job stops before any chip is made and this
  plan is amended first.

## Labeling

The same labeler, one pass per set, on the same page (`label.html`, unchanged), blind to every map's call, the
stratum, and which chips are repeats or decoys. The three label files are committed before the estimate job reads any
key.

## Run

Every job needs the owner's go-ahead with its cost; the go-ahead is about cost and timing, not about whether a step
the score calls for runs. If such a step is not run, the search has no pick and this plan reports only what ran. The
search fits follow the failure rule under Score. For the five-seed runs and their maps, failure rules as in the first
plan: a crash or node failure keeps the failed run's folder under a new name and resubmits the same line; a map that
fails the gate, or running out of GPU memory, needs an amendment before anything is scored.

1. Round 1 of the search: one array job (`kt-tune1`) of the 20 fits listed in `cluster/tune/round1.txt` (B200, at
   most 2 at a time, 1 hour per fit at most), then `cluster/slurm/tune_score.sbatch` (CPU) scores it. The fits share
   one output layer, `out_hp_search`, which a fit adds to the dataset config if it is missing (a copy of the config is
   kept) and which fit never writes; the prediction writer only needs it to exist.
2. Round 2, if the score calls for it: `cluster/tune/round2.txt` (F1's seeds 2, 3 and 4, and any F2's seeds 0, 1 and 2)
   and the tuner's F2 files with its choice are committed first; then one array job (`kt-tune2`) of those fits, each of
   which first checks that round 1 called for it and that an F2 file keeps to the menu, and the scoring job again,
   which checks that round 1 comes out the same and the list against it, and gives the pick.
3. The pick, written into `cluster/model_tiny_tuned.yaml` and `cluster/model_base12_tuned.yaml` and committed before
   the five-seed runs.
4. Five runs per tuned arm that changed, one at a time on B200 nodes (`seed_run.sbatch` with `BASE_YAML` set to the
   tuned file), then 2020 and 2022 for them (`predict_years.sbatch`). About 45 B200 GPU minutes for Base and 25 for
   Tiny.
5. Later: the analysis (decision K2, CPU), the chip job (CPU, with network), the labeling, and the estimate job (CPU,
   no network).

## Known limits

- The validation split has 44 windows, so the pick can follow noise; the rule above limits this but cannot remove it.
- C1 to C5 choose their checkpoint by the same kelp F1 the score reads, while C0 chooses it by `val_accuracy`, so the
  score leans toward the challengers. The five-epoch mean and the margin of one sd reduce this, not remove it. The
  picked candidate's validation numbers are optimistic for the same reason; no decision uses them.
- F1 is chosen on seeds 0 and 1, and those seeds count again in its five-seed mean and its seed wins, so the pick
  leans toward F1 (a winner's curse); the margin of one sd and the 3-of-5 rule limit this, not remove it.
- C2 to C5 change the schedule, the epochs and the clipping together, so a win cannot be put down to one setting.
- Tiny's C0 seeds 1 to 4 ran on RTX PRO 6000 GPUs; every other run is on B200s. All used the same software versions
  (torch 2.8.0, rslearn 0.1.19, lightning 2.6.6). The GPU type should change results only through floating-point order.
- An AI model designed the search and chooses any F2. Its inputs and choices are recorded, but another tuner could pick
  differently.
- The search scores agreement with Kelpwatch's validation labels, so it moves each size toward Kelpwatch by design.
  Decision N2 is the only test against an independent reference.
- Only training settings are searched; the data, inputs, decoder and loss stay as they are.
- The person running this plan knows the first plan's results.
- One NAIP day per year against April-to-June composites; NAIP's Kelp class has no 20% floor, so a NAIP reading is
  largely which map calls more partial canopy.
