# How should a checker spend n labels? (exploratory; AICR job 1974787, 2026-11-30)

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
valid. A design that chooses cells by confidence and weights each label by its chance of being chosen would keep the
estimate valid too (Zrnic and Candès 2024; Kossen et al. 2021; see `reading_list.md`); it was not replayed here.

Limits: as the plan says. One labeler and one NAIP snapshot per year; the checker is assumed to know where the two maps
disagree; three years; least sure first uses the mean u of the five runs.
