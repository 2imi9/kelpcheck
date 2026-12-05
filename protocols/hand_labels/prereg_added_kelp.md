# Where a new map differs from Kelpwatch, does NAIP show kelp? Prediction for sets L, M, N, D, E, F (written 2026-12-05)

**Status: a prediction written before the labels it is tested on, and committed after set L was labeled (see the
note at the end).** The pattern it states was first seen in earlier labels, where it is exploratory. This file is
written after the three censuses, the Landsat NAIP check, the AVIRIS-NG results and decisions K and K2 were read,
after the chips of sets L, M, N, D, E and F were made, and before any label of those six sets is saved and before any
of their keys is read. It changes nothing in the two model-size plans (`protocols/model_size/prereg_model_size.md`,
`prereg_model_size_tuned.md`), their decisions or their code. It is frozen by the git commit that adds it. That
commit was meant to come before the first of those labels. It comes after set L's labels and before any label file of
sets M, N, D, E and F exists.

## Why

In the three censuses of the cells where the OlmoEarth base map and Kelpwatch disagree, NAIP mostly shows kelp,
whichever map calls it (`docs/hand_labels.md`). Labels are read as there: Kelp, No kelp, and `?` for Little kelp or
Can't tell.

| Year | Only OlmoEarth calls kelp: Kelp, No kelp, `?` | Only Kelpwatch calls kelp: Kelp, No kelp, `?` |
|---|---|---|
| 2020 | 91, 10, 21 | 34, 10, 24 |
| 2022 | 17, 1, 13 | 128, 0, 7 |
| 2024 | 102, 19, 59 | 36, 1, 1 |
| Pooled | 210, 30, 93 | 198, 11, 32 |

On the 449 clear cells NAIP shows Kelp on 408. On the cells that only OlmoEarth calls kelp, Kelpwatch's canopy is 0, and
by the census rule a map that added those cells to Kelpwatch would be closer to NAIP than Kelpwatch in each year: Kelp
minus No kelp minus `?` is 60, 3 and 24 cells in 2020, 2022 and 2024. The 2022 margin is three cells.

That reading was made after those labels were read. The same labels cannot both suggest a pattern and test it. Sets L,
M, N, D, E and F are not labeled yet, and their cells are places where a new map differs from Kelpwatch. This file
states, before those labels exist, what the pattern predicts for them, so that they test it.

## What is known when this is written

- The table above, and the decoys of the earlier sets: a clear label matched the class the maps agree on in 42 of 42,
  42 of 43, 34 of 36 and 42 of 45 (`docs/hand_labels.md`).
- AVIRIS-NG in 2022 (`docs/aviris.md`) agrees with the NAIP labels on 132 of 134 cells clear in both, but it does not
  confirm the base map's added kelp: with its cover rule in NAIP's place, OlmoEarth matches on 1 of the 148 observed
  disagreements, Kelpwatch on 81, and 66 are unclear. Of the cells labeled Kelp on NAIP, 69 have a cover between 3% and
  20%, which that rule reads as unclear.
- Decisions K and K2 (`docs/model_size.md`): against Kelpwatch on the far coast in 2024, the v1.2 Base map `b12` has
  precision 0.942 and recall 0.630, and the tuned Tiny map `tiny_t` 0.798 and 0.901. So `b12` differs from Kelpwatch
  mostly by calling less kelp, and many of the new cells are likely cells where Kelpwatch calls kelp and a new map
  does not.
- The six sets hold 434 chips: L 155, M 51, N 54 (first plan) and D 97, E 44, F 33 (second plan), each with 10 decoys
  and 10 repeats by its plan, which leaves 314 cells to label.
- Sets L, M and N are the kept cells where `b12` differs from Kelpwatch and no earlier chip covers the cell, so on
  them the four earlier OlmoEarth maps (`ts_base`, `s2`, `s2l8`, `l8`) agree with Kelpwatch. Sets D, E and F are the
  kept cells where `tiny_t` differs from Kelpwatch and no chip covers the cell, sets L, M and N included (`base_t` is
  `b12`'s own runs and adds none), so on them those four maps and `b12` agree with Kelpwatch.
- Not known: no label of the six sets is saved and no key has been read. How the cells split between the two groups
  below, by year, coast or map, has not been read, nor whether any decoy of sets L, M or N is a cell where `tiny_t`
  differs from Kelpwatch.

## The cells and the two groups

- **New cells:** every row of the second plan's estimate tables (`cells_2020.csv`, `cells_2022.csv`,
  `cells_2024.csv`) whose `source` is `size` or `tuned`. These are the kept cells where `b12` or `tiny_t` differs from
  Kelpwatch and whose first label is in one of the six sets: the 314 cells to label, and any decoy of sets L, M or N
  on which `tiny_t` differs from Kelpwatch (a `size` row where `b12` equals `kelpwatch`). Such a decoy was drawn as a
  cell where the first plan's maps agree with Kelpwatch, before `tiny_t` existed, and is labeled like any other chip.
  It is counted in its group and also given apart. The number of new cells found is reported.
- A kept cell has a Kelpwatch class of kelp or none, and each new cell differs from Kelpwatch on `b12` or `tiny_t`.
  So each new cell is in one of two groups:
  - **added:** Kelpwatch calls none (`kelpwatch` 0) and a new map calls kelp. Kelp a new map adds to Kelpwatch, on
    cells where the earlier maps did not.
  - **dropped:** Kelpwatch calls kelp (`kelpwatch` 1) and a new map calls none. Kelp a new map drops, on cells where
    the earlier maps kept it.
- In each group, pooled over the three years: a cells labeled Kelp, b No kelp and u `?`, as the estimates read the
  labels (`naip` 1, 0 and `?`).

## The predictions

Each group is read by the census rule on its own cells: **mostly kelp on NAIP** if a - b - u > 0, **mostly not kelp on
NAIP** if a - b + u < 0, and otherwise **not determined**. Every `?` counts against the reading it could overturn.

- **P1 (main): the added group is mostly kelp on NAIP.** The kelp a new map adds to Kelpwatch is canopy on NAIP.
- **P2 (second): the dropped group is mostly kelp on NAIP.** The kelp a new map drops is canopy on NAIP.

Rules fixed now:

- A group with fewer than 20 cells over the three years is reported and not read.
- If either plan's estimate flags its decoy check or its repeat check over its three sets (below 80%), P1 and P2 are
  given with that note and are not read either way.
- The no-kelp decoys guard against a lean toward Kelp. Of the six sets' decoys on which Kelpwatch and all seven maps
  call none (30 by the plans, less any that is a new cell), if 20% or more are labeled Kelp, P1 and P2 are given with
  that note and are not read either way.
- Each year's counts are given beside the pooled ones, with a reading for each year that has at least 20 cells in the
  group. If one year reads mostly kelp and another mostly not kelp, the reading carries the note "the years disagree".
  The years do not change the pooled reading.
- Nothing here changes decisions N or N2 or how they are read.

## Also reported, with no reading

1. For each group: a, b and u per year, per coast and per source (`size`, `tuned`); Little kelp and Can't tell apart;
   the share of Kelp among the clear cells; Kelp and Little kelp together against No kelp; and both groups together.
2. For each group, the cells where `b12` differs from Kelpwatch and those where `tiny_t` does, each with a, b and u.
3. The combined maps, old and new labels together, as arithmetic on the estimates' own lines `b12 against kelpwatch`
   and `tiny_t against kelpwatch`, per year and pooled. A map that calls kelp where the model map or Kelpwatch does
   differs from Kelpwatch on the cells only the model map calls kelp, and from the model map on the cells only
   Kelpwatch calls kelp; each part's Kelp, No kelp and `?` give its bounds by the census rule. Most of these cells were
   labeled before this file was written, so these lines are exploratory.
4. AVIRIS-NG, 2022 only: the new 2022 cells (sets M and E) joined by `station` to the AVIRIS-NG estimate's cells table
   (`cells.csv` of job 2024400), with the cover rule's class over all its dates (`class_a`: 1, 0, `?`, or empty where
   not observed) in each group. This is the class behind the 132 of 134. And, on the new 2022 cells where the label
   and that class are both clear, how often they agree, flagged below 80% if there are at least 10.
5. The six sets' decoys: the labels of those drawn where the maps agree on none and of those drawn where they agree on
   kelp (30 and 30 by the plans), with any first-plan decoy that is a new cell shown apart.

## What a result would and would not mean

- If P1 holds: on cells labeled after it was written down, the kelp that the Base map or the tuned Tiny map adds to
  Kelpwatch is mostly canopy on NAIP. That supports reading the census pattern as real for these maps, and with it the
  combined maps of line 3. This is a harder case than the censuses: on these cells four earlier maps sided with
  Kelpwatch.
- If P1 is not determined or reads the other way: the pattern does not carry to these cells, and the combined-map
  reading of the censuses stays exploratory.
- If the added group has fewer than 20 cells, P1 is not tested here, and that is what is reported.
- Either way this is not accuracy. "Kelp on NAIP" is canopy on at least 20% of a cell's visible pixels at 0.6 m on one
  day, marked by one labeler. Kelpwatch's line is a canopy fraction of 20% of a 30 m cell over a quarter, and
  AVIRIS-NG's cover rule reads much thin canopy as unclear.

## Expectation (written before any of it is computed; not a test)

Kelp is well ahead of No kelp in both groups. The added group is the smaller one and holds much Little kelp, as the
cells only OlmoEarth calls kelp did (93 `?` of 333), so P1 holds narrowly or comes out not determined. P2 holds. On the
new 2022 cells AVIRIS-NG's cover rule reads most of the added group as unclear.

## Known limits

- The pattern came from the earlier labels. Only the new cells test it; line 3 mixes old and new labels.
- One labeler, who knows this prediction and that most chips are cells where a map differs from Kelpwatch. Both
  predictions expect Kelp, so a lean toward Kelp would help both. The labeler does not see a chip's Kelpwatch class,
  any map's call, or which chips are decoys or repeats. The set letter is known, and it tells which map differs
  (`b12` in sets L, M and N; `tiny_t` and not `b12` in sets D, E and F). With the scores above, that hints at the
  group: `b12` mostly drops kelp. The no-kelp decoys, with their rule above, and AVIRIS-NG in 2022 are the guards
  against such a lean.
- The class follows from the canopy share of the pixels the marking covers, on the same page as before, but the
  labeler picks the colors.
- The new cells are not a sample. They are every cell where one of two new maps differs from Kelpwatch and no label
  existed, so the counts are the result and no interval is given. About two thirds of the cells to label are from
  2024 (212 of 314).
- A map that calls more kelp near the beds gains from this pattern whether or not it places kelp better. That is not
  tested here.
- Two maps, both trained on Kelpwatch's labels, on two coasts in three years. Nothing here speaks for other models,
  places or years.

## Run

1. This file is committed before any label of the six sets is saved. (Not kept for set L: see the note below.)
2. The six sets are labeled and their label files committed as the two plans set out, before any key is read.
3. The two estimate jobs run as planned, each with the owner's go-ahead.
4. The counts above are a filter and a tally of the rows of the second plan's three estimate tables (columns
   `station`, `source`, `kelpwatch`, `naip`, `coast`, `b12`, `tiny_t`, `label`), and for line 4 a join with the
   AVIRIS-NG cells table. The decoy rule and line 5 are a tally of the six label files joined to their keys, which
   mark each decoy and its class; the keys are read only after the label files are committed. No new run and no new
   label. The commands used are recorded with the result in `docs/model_size.md`.

## Note added at the commit: set L was labeled first

The text above was finished on 2026-12-05 at 05:33 UTC (the file's last change before this note) and was to be
committed before any labeling. It was not. Set L was labeled first: 155 chips, the first label at 05:44 UTC and the
last at 19:45 UTC the same day, by the label file's own times. This file is committed after that. Since 05:33 UTC only
the status paragraph, Run step 1 and this note have changed; the predictions and the rules have not.

What this leaves:

- For set L, the order of prediction and labels rests on file times, not on a commit. That is weaker evidence.
- When this file is committed, set L's key has not been read, and its labels have not been tallied or compared with
  anything. Of the label file, only the number of rows, the column names and the label times were read.
- The labeler knew the prediction when labeling set L, as Known limits says.
- No label file of sets M, N, D, E or F exists when this file is committed.
- Added because of this: P1 and P2 are also given on sets M, N, D, E and F alone, by the same rules. The reading over
  all six sets stays the main one, with this note; if the two readings differ, both are stated.
