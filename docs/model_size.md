# Model size: OlmoEarth v1.2 Base against Tiny (prereg_model_size.md and prereg_model_size_tuned.md)

Every run before this used OlmoEarth v1.2 Tiny, so one question was whether the map's habit of following Kelpwatch is
a small model's limit. Two plans ask it. The first,
[`prereg_model_size.md`](../protocols/model_size/prereg_model_size.md), was written on 2026-12-03 before any Base run
was trained: it fine-tunes OlmoEarth v1.2 Base with the training settings used for Tiny. The second,
[`prereg_model_size_tuned.md`](../protocols/model_size/prereg_model_size_tuned.md), was written the same day after the
first plan's Kelpwatch results were known and before any of its own runs: it gives each size its own training settings,
chosen on the validation windows only, and asks the same questions again. Each plan has two decisions, one against
Kelpwatch (K and K2) and one against blind NAIP labels (N and N2). Both Kelpwatch decisions are in; the NAIP decisions
wait for labels (below).

The results are in `aicr_results/2026-12-03_size_results/` (decision K, job 2036481),
`aicr_results/2026-12-03_tune_search/` (the search: fit arrays 2041989 and 2044139, score jobs 2041990 and 2044140) and
`aicr_results/2026-12-03_size_tuned/` (decision K2, job 2045553).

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

## NAIP: decisions N and N2, still to come

Whether the Base map is closer to the blind NAIP labels than a Tiny map is decided on every kept cell where some map
differs from Kelpwatch, pooled over 2020, 2022 and 2024, by the census rule with a 29-cell margin (the largest gap a
rerun's bounds allow). The cells no earlier set covers are drawn as chips, and none is labeled yet:

- Decision N (Base against Tiny): sets L (2024, 155 chips), M (2022, 51) and N (2020, 54), in
  `hand_labels/naip20xx_size/`, each with 10 decoys and 10 repeats.
- Decision N2 (Base against tuned Tiny): sets D (2024, 97 chips), E (2022, 44) and F (2020, 33), made on AICR, with
  decoys and repeats. N2 reads the labels of sets L, M and N too.

Each plan reads its two decisions together by the same table; for example, if NAIP shows no clear difference beyond a
rerun, the reading is "the bigger model follows Kelpwatch less without coming closer to NAIP", and if the Base map is
closer to NAIP, "the bigger model moves from Kelpwatch toward NAIP". Until then, the model-size result is about
agreement with Kelpwatch only.
