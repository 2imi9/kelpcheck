# Exploratory: choosing cells by confidence, with weights (written 2026-11-30, before the run)

**Status: exploratory.** Written after all three NAIP censuses and after the first label-budget replay
([`exploratory_label_budget.md`](exploratory_label_budget.md), AICR job 1974787) were read, so nothing here is a test of
a prediction. It is fixed before the run, in this file and the code committed with it.

## Question

The first replay found that the n least sure cells, read as if they were a random sample, can miss the census answer
(2022 at 20 and 40 labels). A checker can still use confidence and stay valid: choose cells with chances that depend on
confidence, then weight each label by the inverse of its chance of being chosen (Kossen et al. 2021; Zrnic and Candès
2024). oe-inferencex has such a design, `sample --design confidence`, and an interval for it that is valid at every
sample size (`estimate --valid`). On the three censuses: does that design hold the census answer as often as it
promises, and does it reach the answer with fewer labels than a random sample?

## Data

As in the first replay: the same disagreements, labels and classes (218 in 2024, 166 in 2022, 190 in 2020), with the
same count checks. Two numbers per cell come from the five base runs: the confidence margin, their mean of |2P - 1|
(that is 1 - u, with u as in the first replay), and the top-1 probability, their mean of max(P, 1 - P) (that is
1 - u/2).

## What is estimated

theta, the share of a year's D disagreements where NAIP backs OlmoEarth. In a disagreement exactly one map is right,
or the label is `?`, so the accuracy difference (OlmoEarth minus Kelpwatch) over the N kept cells is
(D/N)(2 theta - 1). Each `?` counts as Kelpwatch right at the lower end and as OlmoEarth right at the upper end. The
census range of theta is A/D to (A + U)/D (A cells where NAIP backs OlmoEarth, U marked `?`), which is the first
replay's census range of the difference: -0.12 to +1.09 points in 2024, -1.34 to -0.94 in 2022, +0.11 to +0.97 in
2020.

## Three ways, at n = 20, 40 and 80, 1,000 draws per year and budget

1. **Random**: the first replay's draws, unchanged (one numpy `default_rng(0)` per year, budgets in the order 20, 40,
   80). Read by oe-inferencex's `linear_valid` with one group, which is the exact hypergeometric interval at 95%. Also
   read again by `compare_from_disagreement`, which must give the first replay's shares exactly; that checks that the
   data and the draws are the same.
2. **By confidence, weighted**: oe-inferencex's own draw, `sample_for_estimation(margin, n, design="confidence",
   p1=top-1 probability, seed=r)` for r = 0 to 999, on the year's disagreements. It cuts them into five strata at the
   quintiles of the margin, splits the n labels by its Neyman rule from the top-1 probability (no stratum assumed
   better than 98% right, at least 2 labels per stratum, so the least sure strata get the most), and draws a simple
   random sample in each stratum. Each label then stands for D_h/n_h cells of its stratum, the inverse of its chance of
   being chosen. Read by `linear_valid` over the five strata: the betting interval when two or more strata are labeled
   in part, the interval `estimate --valid` gives.
3. **By confidence, unweighted**: the same draws as 2, read by `linear_valid` with one group, as if they were a random
   sample. This is the control: the same labels without the weights.

All with oe-inferencex 1.20.1. A map is named when its interval lies wholly on one side of 0.

## Measures (no decision attached)

- For each way, year and budget: the share of draws that name OlmoEarth, Kelpwatch or neither; the share whose interval
  holds the census range; the mean interval width in points; and the mean estimate at each reading of `?`, against the
  census's two ends, with its Monte Carlo standard error.
- For each year: the five strata's sizes, their census counts (NAIP backs OlmoEarth, backs Kelpwatch, `?`), and the
  labels each budget gives them.

What would show what:
- **Valid**: way 2's interval holds the census range in at least 93.6% of draws in every year and budget (95% less two
  Monte Carlo standard errors at 1,000 draws; the theory says at least 95%), and its mean estimates lie within three
  Monte Carlo standard errors of the census ends.
- **Saves labels**: way 2 names the census's map more often than way 1 at the same budget in 2022 and 2020, with a mean
  width no larger. If not, it stays valid but saves nothing here.
- **The weights matter**: in some year and budget, way 3's mean estimate lies more than three Monte Carlo standard
  errors from a census end, or its interval holds the census range in fewer than 93.6% of draws.

## Limits

As in the first replay: one labeler and one NAIP snapshot per year, the checker is assumed to know where the two maps
disagree, three years. The confidence is the five runs' mean, not one run's. Only oe-inferencex's confidence design is
replayed, with its default five strata; other weightings (a chance proportional to u for each cell, or a
model-assisted estimate) are not. Without `--valid`, `estimate` reads this design with `?` labels by the union bound
over the strata instead; that is not replayed.
