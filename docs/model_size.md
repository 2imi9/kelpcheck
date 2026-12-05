# Model size: OlmoEarth v1.2 Base against Tiny (prereg_model_size.md and prereg_model_size_tuned.md)

Every run before this used OlmoEarth v1.2 Tiny, so one question was whether the map's habit of following Kelpwatch is
a small model's limit. Two plans ask it. The first,
[`prereg_model_size.md`](../protocols/model_size/prereg_model_size.md), was written on 2026-12-03 before any Base run
was trained: it fine-tunes OlmoEarth v1.2 Base with the training settings used for Tiny. The second,
[`prereg_model_size_tuned.md`](../protocols/model_size/prereg_model_size_tuned.md), was written the same day after the
first plan's Kelpwatch results were known and before any of its own runs: it gives each size its own training settings,
chosen on the validation windows only, and asks the same questions again. Each plan has two decisions, one against
Kelpwatch (K and K2) and one against blind NAIP labels (N and N2). All four decisions are in. In short: the Base map
agrees with Kelpwatch less than the Tiny maps on the far coast in 2024, and it is not closer to NAIP for it.

The results are in `aicr_results/2026-12-03_size_results/` (decision K, job 2036481),
`aicr_results/2026-12-03_tune_search/` (the search: fit arrays 2041989 and 2044139, score jobs 2041990 and 2044140),
`aicr_results/2026-12-03_size_tuned/` (decision K2, job 2045553), `aicr_results/2026-12-05_size_naip_results/`
(decision N, job 2065588) and `aicr_results/2026-12-05_size_tuned_naip_results/` (decision N2, job 2065589).

## The arms

Five runs each (seeds 0 to 4), on the same dataset (`rsl_landsat`: the same windows, labels, splits and Sentinel-2
periods) and the same steps: fit, Studio's test split, then the 2024, 2022 and 2020 Q2 maps scored on the 30 m cells.

| Arm | Runs | Encoder | Training settings |
|---|---|---|---|
| `s2`, Tiny (control, from the Landsat plan) | `ls_s2_<seed>` | OlmoEarth v1.2 Tiny, 192 wide, 12 layers | Tiny's, as in OlmoEarth Studio (`cluster/model_tiny.yaml`) |
| `b12`, Base | `sz_b12_<seed>` | OlmoEarth v1.2 Base, 768 wide, 12 layers | the same as `s2` (`cluster/model_base12.yaml`) |
| `tiny_t`, Tiny, tuned | `tu_tiny_<seed>` | OlmoEarth v1.2 Tiny | chosen by the search (`cluster/model_tiny_tuned.yaml`) |
| `base_t`, Base, tuned | the `sz_b12` runs | OlmoEarth v1.2 Base | the search kept Base's settings, so nothing was rerun |
| `ts_base` (the base runs) | `ts_base_<seed>` | OlmoEarth v1.2 Tiny | the same recipe as `s2`, run earlier: a rerun's gap |

Tiny's settings are learning rate 1e-4 with layer decay 0.65, a plateau schedule, and early stopping with the
checkpoint on validation accuracy. Only the encoder changes between `s2` and `b12`; the decoder's input width follows
it.

## Decision K: Base agrees with Kelpwatch less

On the far coast in 2024 Q2, the mean AP of Base minus Tiny is -0.053 (0.883 against 0.935), exact permutation p
2/252 = 0.008: all five Base runs rank far-coast cells less like Kelpwatch than all five Tiny runs. The plan expected
"more" or "no clear difference". This is agreement with Kelpwatch, not accuracy.

| Coast | Arm | AP | F1 as called | Precision | Recall | Own-confidence AUC |
|---|---|---|---|---|---|---|
| Far | `s2`, Tiny | 0.935 | 0.818 | 0.733 | 0.930 | 0.981 |
| Far | `b12`, Base | 0.883 | 0.752 | 0.942 | 0.630 | 0.964 |
| Far | `tiny_t`, Tiny tuned | 0.930 | 0.843 | 0.798 | 0.901 | 0.977 |
| Far | `ts_base` | 0.934 | 0.817 | 0.740 | 0.919 | 0.982 |
| Middle | `s2`, Tiny | 0.994 | 0.948 | 0.912 | 0.987 | 0.963 |
| Middle | `b12`, Base | 0.987 | 0.942 | 0.944 | 0.940 | 0.946 |
| Middle | `tiny_t`, Tiny tuned | 0.993 | 0.931 | 0.878 | 0.992 | 0.948 |
| Middle | `ts_base` | 0.994 | 0.949 | 0.915 | 0.986 | 0.964 |

Each value is the mean of five runs, 2024 Q2, on the 21,775 cells every run of every arm scored. On the far coast Base
has higher precision and lower recall against Kelpwatch than either Tiny arm, so it calls fewer cells kelp, and its
lower AP says its ranking of the cells also agrees less, not only its cutoff. Its own confidence finds its
disagreements with Kelpwatch a little less well (AUC 0.964 against 0.981 on the far coast and 0.946 against 0.963 on
the middle coast, p 0.008 for each).

## The training-settings search

Decision K trained Base with the settings set for Tiny, so the second plan let each size have its own. The search was
designed by a separate AI model (Claude Fable) that saw only the training files and no held-out result. Every
candidate changes only training settings, and each is scored on the 44 validation windows alone: S is a run's mean
validation kelp F1 over the five epochs around its checkpoint epoch, and a candidate's score is its mean S over seeds.
A candidate replaces the current settings (C0) only if its mean S beats C0's five-seed mean by more than C0's seed
standard deviation, taken as at least 0.005 (it was 0.005, the floor, for both sizes), and its S beats C0's on most
shared seeds (3 of 5, or 2 of 3 for a new point run on three seeds). These scores only choose settings: they lean
toward the candidates, which pick their checkpoint by the same kelp F1 the score reads (C0 picks it by validation
accuracy), so the picked candidate's score is optimistic, and no decision uses them.

- **Round 1** (C1 to C5 for each size on seeds 0 and 1, 20 fit-only runs, 87.7 B200 GPU minutes). For Base no
  candidate's mean S was above C0's 0.9407 (C1 0.9393, C2 0.9387, C3 0.9405, C4 0.9407, C5 0.9401; C4 was 0.00005
  below), so Base kept its settings and its tuned arm is its existing runs. For Tiny, C0 scored 0.9273 and the best
  candidate, C5 (a cosine schedule over 50 epochs, clipping at 1.0, layer decay 0.8), 0.9398.
- **Round 2** (6 fits, 15.95 B200 GPU minutes). C5 ran seeds 2 to 4 (five-seed mean 0.9391), and the tuner's one new
  point, F2, C5 with layer decay 0.9, ran seeds 0 to 2 (mean 0.9447). F2 beat C0 by 0.017 on 3 of 3 seeds, so tuned
  Tiny is F2: learning rate 1e-4, layer decay 0.9, a cosine schedule to 0 over 50 epochs with no early stop, clipping
  at 1.0, and the checkpoint on validation kelp F1. The tuner's reason is in
  [`cluster/tune/round2_tuner.md`](../cluster/tune/round2_tuner.md).

## Decision K2: with tuned settings, Base still agrees with Kelpwatch less

On the far coast in 2024 Q2, the mean AP of Base (its settings kept) minus tuned Tiny is -0.047 (0.883 against 0.930),
exact permutation p 4/252 = 0.016, in the same direction as decision K; four of the five Base runs rank below every
tuned Tiny run. Tuned Tiny shows no clear difference from Tiny in 2024 (far coast -0.006, p 0.58; middle coast
-0.002, p 0.21).

The other years, with no decision (mean AP differences, uncorrected p, read together as a pattern):

| Year | Coast | Base minus Tiny (K's pair) | Base minus tuned Tiny (K2's pair) | Tuned Tiny minus Tiny |
|---|---|---|---|---|
| 2024 | Far | -0.053 (p 0.008) | -0.047 (p 0.016) | -0.006 (p 0.58) |
| 2024 | Middle | -0.008 (p 0.008) | -0.006 (p 0.008) | -0.002 (p 0.21) |
| 2022 | Far | -0.005 (p 0.063) | +0.002 (p 0.56) | -0.007 (p 0.016) |
| 2022 | Middle | +0.000 (p 0.49) | +0.000 (p 0.40) | -0.000 (p 0.75) |
| 2020 | Far | +0.013 (p 0.008) | -0.012 (p 0.008) | +0.026 (p 0.008) |
| 2020 | Middle | +0.001 (p 0.032) | +0.001 (p 0.040) | +0.000 (p 0.47) |

The far-coast AP of each arm by year:

| Year | `s2`, Tiny | `tiny_t`, Tiny tuned | `b12`, Base | `ts_base` |
|---|---|---|---|---|
| 2024 | 0.935 | 0.930 | 0.883 | 0.934 |
| 2022 | 0.985 | 0.978 | 0.980 | 0.985 |
| 2020 | 0.958 | 0.984 | 0.971 | 0.958 |

Cells: 21,775 in 2024, 20,862 in 2022 and 21,159 in 2020, the cells every run of every arm scored that year. A rerun
alone (`s2` against `ts_base`) moves AP by at most 0.001 in every line. Base's lower far-coast agreement is clear in
2024 and not in 2022; in 2020 its far-coast AP lies between the two Tiny arms'.

## NAIP: decisions N and N2

Whether the Base map is closer to the blind NAIP labels than a Tiny map is decided on every kept cell where some map
differs from Kelpwatch, pooled over 2020, 2022 and 2024 (30,246 kept cells), by the census rule with a 29-cell margin
(the largest gap a rerun's bounds allow). The cells no earlier set covered were drawn as chips and labeled on
2026-12-05:

- Decision N (Base against Tiny): sets L (2024, 155 chips), M (2022, 51) and N (2020, 54), in
  `hand_labels/naip20xx_size/`, each with 10 decoys and 10 repeats.
- Decision N2 (Base against tuned Tiny): sets D (2024, 97 chips), E (2022, 44) and F (2020, 33), in
  `hand_labels/naip20xx_tuned/`, each with 10 decoys and 10 repeats. N2 reads the labels of sets L, M and N too.

The six label files were committed (8d8d616) before either estimate read a key. A is the number of cells where the
first map matches NAIP, B where the second does, and U the cells labeled Little kelp or Can't tell. The bounds are in
points of accuracy.

| Year | `b12` against `s2`: A, B, U | Points | `base_t` against `tiny_t`: A, B, U | Points |
|---|---|---|---|---|
| 2024 | 41, 204, 58 | -2.23 to -1.06 | 42, 211, 62 | -2.33 to -1.08 |
| 2022 | 67, 39, 11 | +0.17 to +0.40 | 49, 24, 18 | +0.07 to +0.44 |
| 2020 | 45, 61, 32 | -0.46 to +0.15 | 48, 36, 33 | -0.20 to +0.43 |
| Pooled | 153, 304, 101 | -0.83 to -0.17 | 139, 271, 113 | -0.81 to -0.06 |

- **Decision N: the Tiny map (`s2`) is closer to NAIP than the Base map (`b12`),** by more than a rerun's margin
  (A - B + U = -50, below -29). The years disagree: the Tiny map is closer in 2024, the Base map in 2022, and 2020
  shows no clear difference. Read with decision K by the plan's table: the bigger model follows Kelpwatch less and is
  further from NAIP.
- **Decision N2: no clear difference beyond a rerun** between the Base map (`base_t`, which is `b12`'s own runs) and
  the tuned Tiny map (`tiny_t`). The census rule alone puts the tuned Tiny map closer, but by no more than a rerun can
  give (A - B + U = -19, inside the 29-cell margin). The years disagree in the same way. Read with decision K2: the
  bigger model follows Kelpwatch less without coming closer to NAIP.

Both decisions rest mostly on 2024. There the Base map calls less kelp than Kelpwatch (1,466 kelp cells against 1,557
on the kept cells; the Tiny map 1,711 and the tuned Tiny map 1,751), and NAIP shows canopy on nearly every cell it
drops (next section). Against Kelpwatch itself, pooled, Kelpwatch is closer to NAIP than the Base map beyond a rerun
(A 153, B 295, U 81: -0.74 to -0.20 points). The tuned Tiny map shows no clear difference from Kelpwatch (207, 217,
136: -0.48 to +0.42) or from the Tiny map (132, 151, 100: -0.39 to +0.27).

Label checks. The clear decoy labels match their class on 24 of 25 in each plan's three sets. The repeats keep their
class as read (Kelp, No kelp or `?`) on 25 of 30 in sets L, M and N and on 24 of 30 in sets D, E and F (80%; the flag
is below 80%), so no check flags over three sets. Set F alone kept 6 of 10. The second estimate recomputed the first
estimate's lines and found them equal.

## A prediction written before these labels

In the earlier censuses, NAIP mostly showed kelp on the cells where a map and Kelpwatch disagree, whichever of the
two called it ([hand labels](hand_labels.md)). That was seen after those labels were read. Before the six new sets
were labeled, the pattern was written down as a prediction for them
([`prereg_added_kelp.md`](../protocols/hand_labels/prereg_added_kelp.md), commit 2a8e73f). The 314 cells first labeled
in the six sets fall in two groups: **added**, where Kelpwatch calls none and a new map (`b12` or `tiny_t`) calls
kelp, and **dropped**, where Kelpwatch calls kelp and a new map calls none. P1, the main prediction, says the added
group is mostly kelp on NAIP; P2 says the dropped group is. Each is read by the census rule on its own cells: mostly
kelp if Kelp - No kelp - `?` is above 0.

One thing did not go as planned. Set L was labeled before the file was committed; the file's end note gives the
times. The predictions and rules were not changed after the first label, but for set L that rests on file times, not
on a commit, so both predictions are also given without set L.

| Group | Sets | Cells | Kelp | No kelp | `?` (Little kelp, Can't tell) | Kelp - No kelp - `?` | Reading |
|---|---|---|---|---|---|---|---|
| Added | all six | 153 | 80 | 24 | 49 (40, 9) | +7 | mostly kelp on NAIP |
| Added | without L | 140 | 68 | 24 | 48 (40, 8) | -4 | not determined |
| Dropped | all six | 161 | 156 | 0 | 5 (2, 3) | +151 | mostly kelp on NAIP |
| Dropped | without L | 39 | 34 | 0 | 5 (2, 3) | +29 | mostly kelp on NAIP |

- **P2 holds.** On the 161 cells where a new map drops Kelpwatch's kelp, NAIP shows Kelp on 156 and No kelp on none.
  It holds without set L too.
- **P1 holds on all six sets by 7 cells, and is not determined without set L.** Kelp is well ahead of No kelp (80
  against 24), but 40 cells are Little kelp and 9 Can't tell, and every `?` counts against the reading. Set L gives
  this group 13 cells, 12 of them Kelp. So the main reading holds, and it does not hold on the five sets whose order
  is recorded by a commit. Both are stated, as the file's note requires.
- By year, the added group reads mostly kelp in 2020 (Kelp 24, No kelp 3, `?` 9) and not determined in 2024 (45, 18,
  27) and 2022 (11, 3, 13). The dropped group reads mostly kelp in 2024 (122, 0, 0) and 2022 (27, 0, 1); 2020 has 11
  cells and is not read. No year reads mostly not kelp.
- The fixed rules did not stop the reading. Neither estimate flags its decoy or repeat check over its three sets, and
  2 of the 30 no-kelp decoys were labeled Kelp (7%; the rule stops the reading at 20%). Of those 30, 18 were labeled
  No kelp, 6 Little kelp and 4 Can't tell. All 30 kelp decoys were labeled Kelp. No first-plan decoy is a new cell.
- The expectation the file wrote down matched: P1 narrow or not determined, P2 holding, and AVIRIS-NG reading most
  of the added 2022 cells as unclear.

Reported with no reading (Kelp, No kelp, `?`):

- By map. Where `b12` adds kelp (59 cells, sets L, M and N): 41, 5, 13. Where only `tiny_t` adds it (94 cells, sets D,
  E and F): 39, 19, 36. Where `b12` drops kelp (141 cells): 139, 0, 2. Where only `tiny_t` drops it (20 cells): 17,
  0, 3.
- By coast. Added: far 16, 2, 14 (32 cells) and middle 64, 22, 35 (121 cells). Dropped: far 91, 0, 2 (93 cells) and
  middle 65, 0, 3 (68 cells).
- Kelp and Little kelp together against No kelp: 120 against 24 in the added group, 158 against 0 in the dropped
  group.
- AVIRIS-NG in 2022 (its cover rule over all dates) on the 55 new 2022 cells. Of the 27 added cells it observed 21
  and read none as kelp (6 as no kelp, 15 as unclear). Of the 28 dropped cells it read 21 as kelp and 7 as unclear.
  Where the label and that class are both clear, they agree on 22 of 23. So in 2022 AVIRIS-NG backs the dropped kelp
  and confirms none of the added kelp, much as for the base map ([AVIRIS-NG](aviris.md)).
- The combined maps, with old and new labels together, so exploratory. A map that calls kelp where `b12` or
  Kelpwatch does is closer to NAIP than Kelpwatch in each year (2024 +0.37 to +0.72 points, 2022 +0.01 to +0.32, 2020
  +0.46 to +0.86; pooled +0.28 to +0.63) and closer than `b12` (pooled +0.84 to +1.02). With `tiny_t` in `b12`'s
  place: against Kelpwatch 2024 +0.19 to +1.58, 2022 -0.09 to +0.34, 2020 +0.43 to +0.75 and pooled +0.18 to +0.89;
  against `tiny_t` pooled +0.47 to +0.66. In 2022 the margin against Kelpwatch is one cell for `b12` and below zero
  for `tiny_t`.

What it means. Kelp that a new map drops from Kelpwatch is canopy on NAIP almost every time, so dropping it is an
error against NAIP. That is why the Base map, which mostly drops kelp in 2024, is further from NAIP. Kelp that a new
map adds is more often canopy than not, but much of it is thin, and by the census rule that is not settled. None of
this is accuracy: "Kelp on NAIP" is canopy on at least 20% of a cell's visible pixels at 0.6 m on one day, marked by
one labeler who knew the prediction.

The counts are filters and tallies of the second estimate's tables, a join with the AVIRIS-NG cells table, and the
six label files joined to their keys. They were run on AICR after the two jobs with
[`cluster/added_kelp_tally.sh`](../cluster/added_kelp_tally.sh); the output is in
`aicr_results/2026-12-05_added_kelp_tally/`.
