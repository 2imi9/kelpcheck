# Exploratory: how should a checker spend n labels? (written 2026-11-30, before the run)

**Status: exploratory.** Written after all three NAIP censuses (2024, 2022, 2020) were read, so nothing here is a test
of a prediction. It is fixed before the run, in this file and the code committed with it, so that the budgets, the two
ways of choosing cells and the measures are not chosen after seeing what they give.

## Question

A person with n labels to spend on the cells where OlmoEarth and Kelpwatch disagree wants to know which map matches
NAIP better. Does it matter how the n cells are chosen? The censuses labeled every disagreement, so each year's answer
is known, and any way of choosing cells can be replayed on those labels.

## Data

Each year's census disagreements with their NAIP labels, as the estimate jobs read them: 2024, the 100 first-set and
118 census disagreements (218; N = 9926 kept cells); 2022, 166 (N = 9816); 2020, the 190 of the Kelpwatch set
(N = 10504). For each cell: OlmoEarth's class (at least 3 of the 5 base runs), Kelpwatch's class, the NAIP label (Kelp,
No kelp, or `?` for Little kelp and Can't tell), and the mean over the five base runs of u = 1 - |2P - 1|. The run checks
that its counts equal each census (OlmoEarth right, Kelpwatch right, `?`: 103, 55, 60 in 2024; 17, 129, 20 in 2022;
101, 44, 45 in 2020).

## Two ways to choose n cells, at n = 20, 40 and 80

1. **Random**: a simple random sample of the year's disagreements, as `oe-inferencex sample --other` draws one; 1,000
   samples per year and budget from one numpy `default_rng(0)` per year (budgets drawn in the order 20, 40, 80).
2. **Least sure first**: the n disagreements with the highest mean u (ties in cell order), as a person checking where
   the model is least sure would pick them.

Each set of n labels is read by oe-inferencex's `compare_from_disagreement` (version 1.20.1), as `estimate` reads a
sample: the exact sign test while n is at most a fifth of the disagreements, the 95% interval above that, with each `?`
counted both ways. Least sure first is read the same way, as if it were a random sample; that is the point of the
comparison.

## Measures (no decision attached)

- For random: the share of the 1,000 samples that name OlmoEarth, Kelpwatch or neither, and the share whose interval
  holds the census's whole range of the accuracy difference.
- For least sure first: which map it names, its interval, and whether the interval holds the census's range.
- For least sure first: how many of OlmoEarth's NAIP errors (cells where NAIP backs Kelpwatch) the n cells hold,
  against n times their share among all the disagreements, which is what a random n holds on average.

What would show that the choice matters: random naming the census's map often and the map the census rules out rarely
(oe-inferencex bounds that at 2.5%), while least sure first names a map the census rules out, or an interval that
misses the census range, in some year.

## Limits

One labeler and one NAIP snapshot per year, as in the censuses. The person is assumed to know where the two maps
disagree. Three years only. Least sure first uses the mean u of the five runs, not one run's. A design that uses u to
choose cells and then weights them by how likely each was to be chosen (as in active testing and active statistical
inference) would keep the estimate valid; it is not replayed here.
