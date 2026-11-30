# How should a checker spend n labels? (exploratory; AICR jobs 1974787 and 1980697, 2026-11-30)

Plan: [`exploratory_label_budget.md`](../protocols/exploratory/exploratory_label_budget.md), committed with its code
(2c020e3) before the run and written after all three NAIP censuses were read, so this is exploratory. Code:
`python -m kelp label-budget` (`kelp/handlabels/label_budget.py`) via `cluster/slurm/label_budget.sbatch`; CPU, 14 s,
oe-inferencex 1.20.1. The log and `results.json` are in `aicr_results/2026-11-30_label_budget/`.

The three censuses labeled every cell where OlmoEarth and Kelpwatch disagree (218 in 2024, 166 in 2022, 190 in 2020),
so each year's answer is known. Two ways of spending n labels on those cells were replayed on the census labels:

- **Random**: a simple random sample of the disagreements, 1,000 times per year and budget.
- **Least sure first**: the n cells where the five base runs are least sure (highest mean u = 1 - |2P - 1|).

Each set of labels was read by oe-inferencex's `compare_from_disagreement`, as `oe-inferencex estimate` reads a
sample (the exact sign test while n is at most a fifth of the disagreements, the 95% interval above that, each `?`
counted both ways). Least sure first was read as if it were a random sample. The run first checked that its counts
and oe-inferencex's census bounds equal each census.

| Year, census answer | n | Random names OlmoEarth, Kelpwatch, neither | Random interval holds the census | Least sure first names (interval, points) | Holds the census | OlmoEarth's NAIP errors in the n cells: least sure first (random average) |
|---|---|---|---|---|---|---|
| 2024, neither (-0.12 to +1.09) | 20 | 1.0%, 0%, 99.0% | 97.9% | neither (-1.07 to +2.18) | yes | 1 (5.0) |
| | 40 | 0.3%, 0%, 99.7% | 98.2% | neither (-0.83 to +1.87) | yes | 7 (10.1) |
| | 80 | 0.3%, 0%, 99.7% | 98.4% | neither (-0.87 to +1.59) | yes | 17 (20.2) |
| 2022, Kelpwatch (-1.34 to -0.94) | 20 | 0%, 74.0%, 26.0% | 99.4% | neither (-1.06 to +0.65) | no | 11 (15.5) |
| | 40 | 0%, 97.0%, 3.0% | 98.6% | neither (-1.18 to +0.12) | no | 25 (31.1) |
| | 80 | 0%, 100%, 0% | 99.4% | Kelpwatch (-1.34 to -0.45) | yes | 58 (62.2) |
| 2020, OlmoEarth (+0.11 to +0.97) | 20 | 4.5%, 0%, 95.5% | 98.7% | neither (-0.55 to +1.28) | yes | 7 (4.6) |
| | 40 | 3.0%, 0%, 97.0% | 98.1% | neither (-0.42 to +1.05) | yes | 14 (9.3) |
| | 80 | 3.9%, 0%, 96.1% | 98.4% | neither (-0.04 to +1.26) | yes | 18 (18.5) |

"Holds the census" means the interval contains the census's whole range of the accuracy difference (OlmoEarth minus
Kelpwatch), which is a range because the `?` cells could go either way.

Reading:
- Random samples never named a map the census rules out (0 of 1,000 at every budget in 2022 and 2020), and their
  intervals held the census range 98 to 99% of the time, above the 95% they promise.
- With 40 random labels the 2022 answer (Kelpwatch closer) came out 97% of the time. The 2020 answer came out only 3 to
  5% of the time even with 80 labels, because the 2020 difference is small; "neither" is then the honest answer, and a
  small difference needs more labels. In 2024 the census names neither map, and random samples said so 99% of the
  time.
- Least sure first never named a wrong map, but in 2022, with 20 and 40 labels, it could not tell, and its interval
  reached above 0 (+0.65 and +0.12 points) where the census puts the difference at -1.34 to -0.94. It agreed with the
  census only at 80 labels.
- The least sure cells did not hold more of OlmoEarth's NAIP errors than random cells: fewer in 2024 and 2022 (1
  against 5.0 at 20 labels in 2024; 25 against 31.1 at 40 in 2022), a few more in 2020 at 20 and 40 labels, the same at
  80.

So on these three censuses, where the runs are least sure is not where OlmoEarth's real errors are, and reading the
least sure cells as a sample can mislead, while a random sample of the disagreements read by oe-inferencex stays
valid. A design that chooses cells by confidence and weights each label by the inverse of its chance of being chosen
would keep the estimate valid too (Zrnic and Candès 2024; Kossen et al. 2021; see `reading_list.md`); the next section replays one.

Limits: as the plan says. One labeler and one NAIP snapshot per year; the checker is assumed to know where the two maps
disagree; three years; least sure first uses the mean u of the five runs.

## Choosing by confidence, with weights (exploratory; AICR job 1980697, 2026-11-30)

Plan: [`exploratory_label_budget_weighted.md`](../protocols/exploratory/exploratory_label_budget_weighted.md),
committed with its code (6ea6f95) before the run and written after the first replay was read, so this is exploratory
too. Code: `python -m kelp label-budget-weighted` (`kelp/handlabels/label_budget_weighted.py`) via
`cluster/slurm/label_budget_weighted.sbatch`; CPU, 40 s, oe-inferencex 1.20.1. The log and `results.json` are in
`aicr_results/2026-11-30_label_budget_weighted/`.

Confidence can choose the cells and the answer can still be valid, if each label is weighted by the inverse of its
chance of being chosen. oe-inferencex's confidence design (`sample --design confidence`) does this: it cuts the
disagreements into five strata by the runs' confidence, splits the labels by its Neyman rule so that the less sure
strata get more, and reads them with weights (each label stands for D_h/n_h cells of its stratum) by its interval valid
at every sample size (`estimate --valid`). Three ways were replayed at 20, 40 and 80 labels, 1,000 draws each:

- **Random**: the first replay's draws, read by oe-inferencex's exact interval. Read again by the two-map test, they
  gave the first replay's shares exactly, so the data and the draws are the same.
- **Weighted**: the confidence design, read with its weights by the valid interval.
- **Unweighted**: the same draws read as if they were a random sample.

| Year, census answer | n | Labels per stratum, least sure first | Gives the census's answer: random, weighted | Interval holds the census: random, weighted | Mean width in points: random, weighted |
|---|---|---|---|---|---|
| 2024, neither (-0.12 to +1.09) | 20 | 5, 4, 4, 3, 4 | 99.0%, 99.9% | 97.9%, 99.9% | 2.77, 3.96 |
| | 40 | 9, 8, 8, 7, 8 | 99.7%, 100% | 94.6%, 100% | 2.32, 3.47 |
| | 80 | 17, 17, 17, 15, 14 | 99.5%, 100% | 96.1%, 100% | 1.91, 2.56 |
| 2022, Kelpwatch (-1.34 to -0.94) | 20 | 4, 4, 4, 4, 4 | 74.0%, 22.5% | 99.4%, 100% | 1.40, 2.02 |
| | 40 | 8, 8, 8, 8, 8 | 99.0%, 60.9% | 97.5%, 99.9% | 1.08, 1.61 |
| | 80 | 17, 17, 17, 15, 14 | 100%, 100% | 96.9%, 100% | 0.80, 1.19 |
| 2020, OlmoEarth (+0.11 to +0.97) | 20 | 4, 4, 4, 4, 4 | 4.5%, 0% | 96.7%, 100% | 2.16, 3.13 |
| | 40 | 8, 8, 8, 8, 8 | 7.6%, 0.1% | 97.0%, 100% | 1.74, 2.66 |
| | 80 | 17, 17, 16, 16, 14 | 7.3%, 0% | 96.9%, 100% | 1.41, 1.92 |

The exact interval is narrower than the two-map test's union bound used in the first replay, so here random gives
2022's answer at 40 labels 99.0% of the time, against 97.0% there. No way named a map the census rules out in 2022 or
2020.

What the census labels hold in each fifth of the disagreements by confidence (NAIP backs OlmoEarth / backs Kelpwatch /
`?`):

| Year | Least sure fifth | 2nd | 3rd | 4th | Surest fifth |
|---|---|---|---|---|---|
| 2024 | 21 / 8 / 15 | 13 / 12 / 18 | 21 / 11 / 12 | 19 / 14 / 10 | 29 / 10 / 5 |
| 2022 | 10 / 20 / 3 | 1 / 27 / 5 | 4 / 24 / 5 | 2 / 28 / 3 | 0 / 30 / 4 |
| 2020 | 21 / 13 / 4 | 25 / 5 / 8 | 20 / 7 / 11 | 16 / 11 / 11 | 19 / 8 / 11 |

Reading:
- Valid: the weighted reading held the census range in 99.9 to 100% of draws in every year and budget, and its mean
  estimate matched the census (within 2.3 Monte Carlo standard errors at both ends), as the theory says.
- No labels saved: its intervals were 1.3 to 1.5 times as wide as the random sample's, so it gave the census's answer
  less often: in 2022, 61% against 99% at 40 labels and 22.5% against 74% at 20 (both 100% at 80); in 2020, at most
  0.1% against 4.5 to 7.6%.
- Why: the split was close to even. Even the surest fifth of the disagreements is not very sure (mean u 0.22 to 0.33),
  so oe-inferencex's Neyman rule, which reads the expected error from the runs' own probabilities, saw little
  difference between the fifths, and it gives leftover labels to the strata with the most cells left. Most of the gap
  is then the interval's. In 2020 at 20 and 40 labels the split was exactly in proportion to the strata, so the
  weighted and unweighted estimates were the same number, yet the interval valid for a stratified draw was 1.45 to 1.53
  times as wide as the exact interval on the same labels (3.13 against 2.16 points at 20, 2.66 against 1.74 at 40).
- Tilting harder toward the unsure cells would not have helped: the runs' confidence does not point at OlmoEarth's
  errors among the disagreements. In 2022 the surest fifth was wrong in 30 of its 34 cells (NAIP backs Kelpwatch) and
  the least sure fifth in 20 of 33; in 2024 the least sure fifth held the fewest such cells (8 of 44). Only in 2020 did
  it hold the most (13 of 38, against 5 to 11).
- The weights matter, a little here: without them the same labels gave a mean estimate 6.0 to 6.5 standard errors off
  the census at 80 labels (2024 at the lower end, 2022 at both ends), but only by 0.02 to 0.04 points, since the split
  was close to even; their intervals still held the census 95.0 to 99.6% of the time.

So on these censuses, choosing cells by confidence with weights stays valid but saves no labels: the confidence does
not separate OlmoEarth's errors among the disagreements, and the interval valid for a stratified draw costs width. A
random sample of the disagreements, read by oe-inferencex, stays the cheaper valid check here.

Limits: as the plan says. Only oe-inferencex's confidence design with its five strata was replayed; a chance
proportional to each cell's u, or a model-assisted estimate, was not. The confidence is the five runs' mean.
