# Exploratory: a random sample of the cells where all five maps agree, for each map's match with NAIP (written 2026-12-01)

**Status: exploratory, with no decision.** Written after the three censuses and the Landsat results were read, after
the Landsat-on-NAIP chips were made (sets P, Q and R, `protocols/exploratory/exploratory_landsat_naip.md`) and before
any of them is labeled, and before any chip below is drawn. It changes nothing in earlier plans. It is frozen by the
git commit that adds it. The chip code is committed before the chip job runs, and the estimate code before any label
below is saved.

## Why

Every NAIP check so far labels the cells where two maps differ. That says which map NAIP backs there, not how often
any map, Kelpwatch included, matches NAIP on the coast: the cells where the maps agree are labeled only as decoys and,
in 2020, as part of the KD sample. Those labels suggest the agreeing cells matter. The decoys were drawn at random from
the kept cells where `ts_base` and Kelpwatch agree (in 2020 also KD), and of the 100 drawn where they agree on no kelp,
NAIP shows Kelp on 5 and Little kelp on 23. Most of a year's roughly 10,000 kept cells are cells where the maps agree
on no kelp, so even a few percent of them is more cells than a whole census.

This plan labels a random sample of the unlabeled cells where all five maps agree. With the completed censuses (every
cell where two of the maps differ, labeled in full once sets P, Q and R are) and the agreeing cells labeled earlier, it
gives counts for each map on all kept cells of the three years together, and more roughly for each year: how much of
the map's kelp NAIP confirms, how much of NAIP's kelp the map finds, and how often the map matches NAIP.

## What is known when this is written

- The three censuses of `ts_base` against Kelpwatch (`docs/hand_labels.md`): 2024 no clear difference (A 103, B 55,
  U 60 of 218), 2022 Kelpwatch closer (17, 129, 20 of 166), 2020 OlmoEarth closer (101, 44, 45 of 190). Over the three
  years, where two maps disagree NAIP backs the map that calls kelp on 408 of 449 clear cells.
- Sets P, Q and R are made (95, 73 and 81 chips) and not labeled: no cell where only a Landsat arm differs from
  Kelpwatch has a label.
- The decoys of the earlier sets, each set's 25 kelp and 25 no-kelp decoys drawn at random from the kept cells where
  `ts_base` and Kelpwatch agree (in 2020 also KD):

  | Set | Maps agree on | Kelp | Little kelp | No kelp | Can't tell |
  |---|---|---|---|---|---|
  | 2024 first (H) | kelp | 24 | 1 | 0 | 0 |
  | 2024 first (H) | no kelp | 0 | 7 | 18 | 0 |
  | 2024 census (C) | kelp | 24 | 1 | 0 | 0 |
  | 2024 census (C) | no kelp | 1 | 5 | 18 | 1 |
  | 2022 (Y) | kelp | 25 | 0 | 0 | 0 |
  | 2022 (Y) | no kelp | 2 | 9 | 9 | 5 |
  | 2020 (X) | kelp | 24 | 0 | 1 | 0 |
  | 2020 (X) | no kelp | 2 | 2 | 18 | 3 |

  Where they agree on kelp, NAIP shows Kelp on 97 of 100; where they agree on no kelp, Kelp on 5, Little kelp on 23,
  No kelp on 63 and Can't tell on 9 of 100.
- In 2020 the KD sample labeled 163 cells where KD calls kelp and `ts_base` and Kelpwatch call none: Kelp 108, Little
  kelp 51, No kelp 4. So in 2020 at least 108 cells that both of those maps call none show Kelp on NAIP.
- No stratum size below is known; no cell has been drawn.

## The maps

The five maps of the Landsat-on-NAIP plan, on the same kept cells of each year (2024, 2022 and 2020, all April to
June: 9,926, 9,816 and 10,504 cells, 30,246 cell-quarters together):

- **Kelpwatch:** its Q2 class (kelp at 20% canopy or more, no kelp at 0), as in the censuses.
- **`ts_base`, `s2`, `s2l8` and `l8`:** each the 3-of-5 call of its five runs (kelp where at least 3 of the 5 call
  kelp; a run with no call counts as not calling kelp).

## Strata

Each year's kept cells are split by the five maps' calls and the chip keys of the earlier sets, before any cell is
drawn:

1. **Census:** the completed set of the Landsat-on-NAIP plan, every kept cell where any of the four OlmoEarth maps
   differs from Kelpwatch. Labeled in full by the year's earlier sets with P, Q and R; not sampled.
2. **Labeled earlier:** every other kept cell that a chip of an earlier set covers (H, C, Y, X, P, Q, R): the decoys,
   and in 2020 the cells of the KD sample where all five maps agree. Counted in full; not sampled.
3. **All kelp:** every map calls kelp, and no earlier chip.
4. **Near none:** every map calls none, no earlier chip, and a kept cell where at least one map calls kelp lies within
   two cells of it on the year's 30 m grid (in the 5 x 5 block centred on it, so within about 60 m).
5. **Far none:** every map calls none, no earlier chip, and no kept cell where a map calls kelp is that close.

The maps are 0 or 1, so every disagreement between two maps lies in stratum 1, and strata 2 to 5 hold only cells where
all five agree. On strata 3 to 5 every map makes the same call, so the sample adds the same counts to every map; the
maps differ only on strata 1 and 2, which are counted in full. Only kept cells count for "near": a dropped cell
(Kelpwatch canopy above 0 and below 20%, or not imaged whole) does not make its neighbours near, so far none means far
from kept cells some map calls kelp, not from all kelp. The chip job prints each stratum's size per year before any
chip is made.

## Sample

- Over the three years together: **40 cells from all kelp, 100 from near none and 100 from far none**, each a simple
  random sample without replacement of that stratum's cell-quarters in all three years (2024's in cells-file row
  order, then 2022's, then 2020's), drawn with numpy `default_rng([2024, 2022, 2020, 31])`, one `choice` call per
  stratum in that order. A stratum smaller than its number is taken whole.
- Each drawn cell is chipped in its own year's set. How a stratum's draws fall by year is random; given how many fell
  in a year, they are a simple random sample of that stratum in that year, and each year's lines read them so.
- Why these numbers, at the interval below with L = 3: 40 of 40 Kelp puts all kelp's lower end at about 89%, and 0
  Kelp of 100 bounds far none at about 5% of the stratum. The three years together are the main reading; a year's lines
  rest on about a third of each draw and are wider.
- **20 repeats per set,** drawn with `default_rng([year, 32])` in cells-file row order from cells of the year's sets H
  and C (2024), Y (2022) or X (2020) that no later set has repeated (C, P, Q or R): 10 census cells, then 10 no-kelp
  decoys. Each is drawn again from its first chip's saved pixels and checked pixel for pixel against that chip, and
  also fetched again from the source. The decoy repeats check the line between Little kelp and No kelp on open water,
  which most of the drawn chips turn on; the census repeats check the bed edges.
- **No decoys.** Every drawn cell is one where all five maps agree, so a decoy check (does a clear label match the
  maps?) would be the result itself.
- Each set's list (its drawn cells in the order drawn, then its repeats) is shuffled once with
  `default_rng([year, 33])`. The three sets hold at most 240 + 60 = 300 chips.

## Chips

- One set per year, in `hand_labels/naip2024_random/`, `naip2022_random/` and `naip2020_random/`, with ids S001 on
  (2024), T001 on (2022) and U001 on (2020).
- Each chip is fetched and drawn as the year's earlier chips were, exactly as the Landsat-on-NAIP plan's Chips section
  sets out: 2024 from USDA's NAIP image service with the first set's contrast stretch; 2022 and 2020 from Planetary
  Computer's NAIP quarter quads with each set's own stretch, the same quads and the same seam rule; with the same
  checks.
- Before labeling, the log prints only the stratum sizes and the number of chips per set. Which stratum each chip is
  in stays in the key folders on AICR until the labels are committed.

## Labeling

The same labeler, one pass per set, on the same page (`label.html`, unchanged), blind to every map's call, the stratum,
and which chips are repeats. Sets S, T and U are labeled after P, Q and R. The three files `labels_<set>.csv` are
committed to git before the estimate job reads any key. A cell labeled twice keeps its first label, the sets read in
the order H, C, Y, X, then P, Q, R, then S, T, U.

## What is reported (no decision)

Labels keep their four classes. A map's call **matches** NAIP where it calls kelp and NAIP shows Kelp, or calls none
and NAIP shows No kelp, and **misses** where it calls kelp and NAIP shows No kelp, or calls none and NAIP shows Kelp.
Little kelp and Can't tell are `?`, counted both ways as in the censuses.

**Counts.** On strata 1 and 2 every cell is counted. In a sampled stratum with N cells and n drawn, a class drawn x
times counts N x / n, an unbiased count. A share of a fixed number of cells (line 3.1) is unbiased too. The share of
NAIP's Kelp that a map finds (line 3.2) is a ratio of two estimated counts, so its point is a plug-in value, reported
after its interval.

**Intervals.** Built as oe-inferencex 1.20.1 builds its interval valid at every sample size (`_union_interval` in
`estimate/intervals.py`), but on counts. For each line, each sampled stratum it uses gives one binary count (for
example, NAIP Kelp or not) and that count's exact hypergeometric interval (`hypergeom_interval` in
`common/hypergeom.py`, called directly) at level 1 - 0.05 / L, where L is the number of sampled strata the line uses;
strata 1 and 2 enter at their counts. Every line is monotone in each of those counts, so its lower end takes each
stratum's interval end that makes the line smallest and its upper end the one that makes it largest. A stratum's
interval misses on one side with probability at most 0.025 / L, so each end of a line fails with probability at most
2.5% and the line holds with at least 95%, for every population and allocation.

- For a **match share**, the lower end counts, per stratum, the cells where the map surely matches (NAIP Kelp in all
  kelp, No kelp in the none strata) and the upper end the cells where it surely does not miss (not No kelp in all kelp,
  not Kelp in the none strata): every `?` is a miss at the lower end and a match at the upper end.
- For the **share of NAIP's Kelp a map finds**, the lower end takes all kelp's Kelp count at its lower end and the none
  strata's Kelp counts at their upper ends, and the upper end the reverse.
- Each line is its own 95% statement; nothing is corrected across lines. The estimate job checks that oe-inferencex
  1.20.1 is installed and stops if not.

For the three years together (L = 3, over the pooled strata) and for each year (L = 3, over that year's part of each
stratum):

1. **Strata.** Each stratum's size, cells drawn, new chips and class counts; for each sampled stratum, each class's
   estimated count with its own interval (L = 1).
2. **NAIP's kelp.** The estimated number of kept cells NAIP shows as Kelp, and as Little kelp, with intervals, beside
   each map's number of kelp cells (exact); and each stratum's part, as in line 1.
3. **Each map** (Kelpwatch, `ts_base`, `s2`, `s2l8`, `l8`):
   1. **Its kelp, as NAIP shows it:** of the map's kelp cells, the share NAIP shows as Kelp, Little kelp, No kelp and
      Can't tell (each from all kelp alone, L = 1).
   2. **NAIP's Kelp it finds:** of the cells NAIP shows as Kelp, the share the map calls kelp.
   3. **Match share** on all kept cells, from every `?` counted as a miss to every `?` counted as a match.
4. **Without far none.** Lines 2, 3.2 and 3.3 again on strata 1 to 4 only (L = 2), the kept cells within about 60 m
   of a kept cell some map calls kelp, since far none's interval is wide by design. (Line 3.1 does not use far none.)
5. **Checks.**
   - Stratum 1 must be labeled in full, and stratum 2 too; if any of their cells lacks a label, the job stops.
   - `ts_base` against Kelpwatch on stratum 1 must give each census's A, B and U (2024: 103, 55, 60; 2022: 17, 129,
     20; 2020: 101, 44, 45), and the kept cells must number 9,926, 9,816 and 10,504.
   - The repeats, per set and over the three sets, the census repeats and the decoy repeats apart (30 chips each): how
     often the class, and the class read as 1, 0 or `?`, matches the first label, by first-label class; flag below 80%
     on the read class. If either type flags over the three sets, every line is reported with the note that the old
     and new labels may not be comparable.
   - How many repeats came back pixel for pixel the same when fetched again.

No pair of maps is compared here. On strata 3 to 5 every map makes the same call, so the difference between two maps'
counts is the census line of the Landsat-on-NAIP plan, unchanged.

**How it is described.** The three years together are the main reading. Each line names the map, the years and the
cells: "on the kept cells of the two test coasts in Q2 of 2020, 2022 and 2024, the `s2` map calls kelp on a to b% of
the cells NAIP shows as Kelp". Not "the model's accuracy", and nothing about other places or seasons. Little kelp and
Can't tell are given, never dropped. A difference between two maps is quoted from the census lines, not from these
intervals, which hold for each map's line on its own. Each result is set beside the expectation below.

## Expectation (written before any of it is computed; not a test)

- **All kelp:** NAIP shows Kelp on nearly every cell, as on the kelp decoys (97 of 100).
- **Near none and far none:** NAIP shows Kelp on a few percent and Little kelp on about a fifth, as on the no-kelp
  decoys, more in near none than in far none.
- **What the widths allow.** Line 3.1 should be narrow enough to read, as it uses all kelp alone. Near none's Kelp and
  Little kelp counts should be readable. Far none will be bounded only loosely, so lines 3.2 and 3.3 on all kept
  cells are expected to be wide, mostly from far none and from `?`, and whether NAIP's Kelp count is above a map's
  kelp count may stay open there. The lines without far none are where a gap between NAIP's kelp and the maps' kelp
  should show, if it is there.
- Since strata 3 to 5 add the same to every map, the maps keep the order of the census lines.

## Known limits

- Exploratory: the strata and the numbers were chosen after the censuses and the decoys were seen.
- One labeler, who knows this design and so knows that most chips are cells where the maps agree, and who wrote the
  expectation above. No decoys. The decoy repeats check that the line between Little kelp and No kelp on open water is
  stable, not that it is in the right place, and most counts in the none strata rest on it.
- One NAIP day per year (late May to June 2024, mid-May 2022, 21 and 22 May 2020) against April-to-June maps; a single
  day can show less or more canopy than a quarter.
- The kept cells leave out cells where Kelpwatch shows canopy above 0 and below 20%, cells NAIP did not image whole in
  Q2, and cells without a call from every base run. These lines hold for the kept cells of two test coasts in three
  years.
- Far none is bounded only loosely: a random sample bounds rare kelp in a large stratum only loosely. The lines without
  far none are tighter but cover only the kept cells near mapped kelp.
- The intervals hold at every sample size and can be much wider than a normal approximation; no narrower interval is
  reported. A year's lines are wider than the pooled ones.
- The two-cell line between near and far none was set before the strata sizes were known. Another width would split
  the no-kelp cells differently; it would change the widths, not what the estimates count.

## Run (each AICR job needs the owner's go-ahead with its cost)

1. `cluster/slurm/naip_random_chips.sbatch` (CPU, with network: USDA and Planetary Computer): the three sets and their
   keys (`python -m kelp naip-random-sample`). Only the blind chips come to the Mac.
2. The owner labels P, Q and R, then S, T and U, and commits the label files.
3. `cluster/slurm/naip_random_estimate.sbatch` (CPU, no network), after the Landsat-on-NAIP estimate: joins every
   label to the keys and writes the lines above (`python -m kelp naip-random-estimate`) to
   `$PROJ/results/naip_random`.
