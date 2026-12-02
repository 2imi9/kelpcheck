# Landsat 8/9 as a second input (prereg_landsat.md, amendments 1 to 3) and its NAIP check

The plan is [`prereg_landsat.md`](../protocols/landsat/prereg_landsat.md), written on 2026-11-27 before any Landsat
imagery was fetched. Three amendments followed before any Landsat pixel was read:
[amendment 1](../protocols/landsat/prereg_landsat_amendment1_usgs.md) downloads from USGS's free M2M service instead
of AWS, which the account's organization blocks; [amendment 2](../protocols/landsat/prereg_landsat_amendment2_naip.md)
adds the 2024 and 2022 NAIP censuses as checks; [amendment 3](../protocols/landsat/prereg_landsat_amendment3_index.md)
adds a simple index with both sensors as a baseline (question 4) and rules for how a gain against Kelpwatch is
described. The NAIP check with every disagreement labeled is a later, exploratory plan,
[`exploratory_landsat_naip.md`](../protocols/exploratory/exploratory_landsat_naip.md). The logs and `results.json`
are in `aicr_results/2026-12-01_landsat_results/` (job 1993305) and `aicr_results/2026-12-01_landsat_naip_estimate/`
(job 2012329).

## The arms

Three arms of OlmoEarth v1.2 Tiny, five runs each (seeds 0 to 4), with the same recipe, windows and splits. Only the
input differs:

| Arm | Runs | Input |
|---|---|---|
| `s2` (control) | `ls_s2_<seed>` | Sentinel-2 |
| `s2l8` | `ls_s2l8_<seed>` | Sentinel-2 and Landsat 8/9 |
| `l8` | `ls_l8_<seed>` | Landsat 8/9 |

Landsat is Collection 2 Level-1 (all 11 bands, the product OlmoEarth was pretrained on): three 30-day periods from
1 April, on the same window grid as Sentinel-2. Every training, validation, test and prediction window had all three
periods (726 windows for training and testing, 153 for each prediction year from 2013 to 2026). The five base runs of
Q2c (`ts_base`) use the same Sentinel-2 recipe and were run earlier, so `s2` against `ts_base` shows how much a rerun
alone moves a result.

## Preregistered results (job 1993305, 2026-12-01)

**Question 1, the decision: agrees with Kelpwatch more.** On the far coast in 2024 Q2, the mean AP of `s2l8` minus
`s2` is +0.047 (0.982 against 0.935), exact permutation p 0.008, the smallest p five runs per arm allow. By amendment
3's rules this is described as agreement with Kelpwatch only, and as "closer to Kelpwatch at NAIP's expense in 2024"
(see the NAIP lines below).

| Coast | Arm | AP | F1 as called | Precision | Recall | Own-confidence AUC |
|---|---|---|---|---|---|---|
| Far | `s2` | 0.935 | 0.818 | 0.733 | 0.930 | 0.981 |
| Far | `s2l8` | 0.982 | 0.915 | 0.876 | 0.959 | 0.992 |
| Far | `l8` | 0.994 | 0.957 | 0.973 | 0.941 | 0.994 |
| Far | `ts_base` | 0.934 | 0.817 | 0.740 | 0.919 | 0.982 |
| Middle | `s2` | 0.994 | 0.948 | 0.912 | 0.987 | 0.963 |
| Middle | `s2l8` | 0.998 | 0.974 | 0.963 | 0.985 | 0.982 |
| Middle | `l8` | 0.998 | 0.977 | 0.989 | 0.966 | 0.970 |
| Middle | `ts_base` | 0.994 | 0.949 | 0.915 | 0.986 | 0.964 |

Each value is the mean of five runs, on the 21,775 cells every run scored. The Landsat-only arm agrees with Kelpwatch
most, as a map made from the same sensor would. A rerun alone moves almost nothing: `s2` minus `ts_base` is +0.001 AP
on the far coast (p 0.88).

**Question 4 (amendment 3): the index ranks better.** A logistic index on KD, NDVI and Landsat NDVI, fitted on the
training coast, ranks far-coast cells more like Kelpwatch than the `s2l8` runs do: mean AP of `s2l8` minus the index
-0.016 (95% -0.034 to -0.004, along-shore resamples). On the far coast Landsat also helps the index more than it
helps OlmoEarth: the index gains +0.082 AP from it (+0.043 to +0.152), and OlmoEarth's gain minus the index's is
-0.035 (-0.083 to -0.001); the argument for a foundation model predicted the opposite. By the plan's wording rules
this is written as
"the index ranks more like Kelpwatch while OlmoEarth is closer to NAIP in 2024": on the 2024 census all five `s2l8`
runs match NAIP on more cells than the index (64 to 74 against 36), and on the 2022 census all five match fewer (77 to
95 against 108).

**NAIP, amendment 2.** On the census cells labeled Kelp or No kelp, the 3-of-5 maps match NAIP on:

| Census | Clear cells | `ts_base` | `s2` | `s2l8` | `l8` |
|---|---|---|---|---|---|
| 2024 | 158 | 103 | 107 | 69 | 48 |
| 2022 | 146 | 17 | 24 | 92 | 72 |

Over runs, `s2l8` minus `s2` is -37.4 matches in 2024 and +54.4 in 2022 (both p 0.008). Landsat moves the calls toward
Kelpwatch in both years. In 2024 the `s2l8` map calls kelp on 61 of the 180 census cells where only the base map
(`ts_base`) calls kelp, against 177 for `s2`, and NAIP shows 102 of those 180 as Kelp and 19 as No kelp. In 2022 it
calls kelp on 87 of the 135 census cells where only Kelpwatch calls kelp, against 7 for `s2`, and NAIP shows 128 of
the 135 as Kelp. On the first 2024 check (73 clear
disagreements), the share of cells each arm calls as NAIP shows is 0.63 for `s2`, 0.60 for `ts_base`, 0.44 for `s2l8`
and 0.35 for `l8`.

**Question 3: the Landsat-only runs in other years.** The mean over the five `l8` runs; no run trained on 2013 to
2015, 2025 or 2026, or on either test coast. Kelp cells are the cells Kelpwatch counts as kelp.

| Year | Far AP | Far AUC | Far kelp cells | Middle AP | Middle AUC | Middle kelp cells |
|---|---|---|---|---|---|---|
| 2013 | 0.995 | 0.958 | 1515 | 0.999 | 0.971 | 2157 |
| 2014 | 0.994 | 0.967 | 946 | 0.992 | 0.956 | 617 |
| 2015 | 0.939 | 0.999 | 25 | 0.991 | 0.994 | 185 |
| 2016 | 0.788 | 0.883 | 23 | 0.992 | 0.991 | 208 |
| 2017 | 0.997 | 0.991 | 531 | 0.999 | 0.993 | 763 |
| 2018 | 0.978 | 0.948 | 763 | 0.998 | 0.953 | 2404 |
| 2019 | 0.917 | 0.972 | 97 | 0.996 | 0.971 | 1114 |
| 2020 | 0.980 | 0.981 | 307 | 0.998 | 0.973 | 1866 |
| 2021 | 0.995 | 0.979 | 812 | 1.000 | 0.973 | 2254 |
| 2022 | 0.991 | 0.976 | 420 | 0.998 | 0.972 | 1601 |
| 2023 | 0.074 | 0.476 | 24 | 0.867 | 1.000 | 1 |
| 2024 | 0.994 | 0.994 | 256 | 0.998 | 0.970 | 1302 |
| 2025 | 0.992 | 0.994 | 253 | 0.998 | 0.965 | 1898 |
| 2026 | 0.996 | 0.999 | 29 | 0.996 | 0.997 | 172 |

Before Sentinel-2, in 2013 and 2014, the Landsat-only map ranks cells as much like Kelpwatch as in 2024, and its own
confidence still finds its disagreements (AUC 0.96 to 0.97). AP is lowest where a coast had very little kelp: 0.79
and 0.07 on the far coast in 2016 and 2023 (23 and 24 kelp cells) and 0.87 on the middle coast in 2023 (1 kelp cell),
where it rests on a handful of cells. Everywhere else it is 0.92 or more.

## The NAIP check with every disagreement labeled (exploratory; jobs 2005050, 2005200 and 2012329)

Written after the results above, frozen by 5e1d0f4, with its estimate code brought in line before any label was saved
(5b2efad). It adds 2020: the `s2` and `s2l8` runs predicted 2020 Q2 in job 2005050, and all ten run-years passed the
map gate. In each year it makes the NAIP set a census of every kept cell where any of the four OlmoEarth maps differs
from Kelpwatch. The cells no earlier chip covered were labeled blind as sets P (2024, 75 cells), Q (2022, 53) and R
(2020, 61), each with 10 decoys and 10 repeats ([hand labels](hand_labels.md)). The completed sets hold 294, 219 and
261 cells: in 2024, 218 from the census, 1 labeled earlier outside it and 75 new; in 2022, 166 and 53; in 2020, 190,
10 and 61. The first estimate job (2012172) stopped at its tests before reading anything, because the
scratch purge had removed four Python packages; they were reinstalled at their locked versions and job 2012329 ran.

Each pair is read by the census rule. On the cells where the two maps differ, A counts the cells where the first map
matches NAIP, B where the second does, and U where NAIP shows Little kelp or Can't tell. The accuracy difference over
the year's N kept cells lies between (A - B - U) / N and (A - B + U) / N; a map is closer to NAIP when that whole
range is on its side.

**`s2l8` against `s2`: no clear difference over the three years.**

| Year | A (`s2l8` right) | B (`s2` right) | U | Difference, points | Reading |
|---|---|---|---|---|---|
| 2024 | 39 | 85 | 59 | -1.06 to +0.13 | no clear difference |
| 2022 | 86 | 15 | 17 | +0.55 to +0.90 | `s2l8` closer |
| 2020 | 38 | 48 | 30 | -0.38 to +0.19 | no clear difference |
| Pooled (30,246 cells) | 163 | 148 | 106 | -0.30 to +0.40 | no clear difference |

By coast, pooled: middle 102, 101 and 63, far 61, 47 and 43, both no clear difference. By year and coast, `s2` is
closer on the middle coast in 2024 (19, 66, 29) and on the far coast in 2020 (11, 24, 9), and `s2l8` on both coasts
in 2022 (56, 11, 13 and 30, 4, 4); the other two show no clear difference. On the cells where they differ, NAIP
shows kelp on most whichever map calls it: where only `s2l8` calls kelp (190 cells, pooled), Kelp 144, No kelp 5,
`?` 41; where only `s2` does (227), Kelp 143, No kelp 19, `?` 65.

**The other pairs**, pooled, with the 2024, 2022 and 2020 readings:

| Pair | A | B | U | Difference, points | Pooled | 2024, 2022, 2020 |
|---|---|---|---|---|---|---|
| `l8` against `s2` | 134 | 282 | 118 | -0.88 to -0.10 | `s2` closer | `s2`, `l8`, `s2` |
| `s2l8` against `l8` | 193 | 30 | 56 | +0.35 to +0.72 | `s2l8` closer | `s2l8` in all three |
| `s2` against `ts_base` (a rerun) | 27 | 11 | 13 | +0.01 to +0.10 | `s2` closer | none, `s2`, `s2` |
| `ts_base` against Kelpwatch | 221 | 228 | 125 | -0.44 to +0.39 | no clear difference | none, Kelpwatch, `ts_base` |
| `s2` against Kelpwatch | 228 | 219 | 130 | -0.40 to +0.46 | no clear difference | none, Kelpwatch, `s2` |
| `s2l8` against Kelpwatch | 140 | 116 | 72 | -0.16 to +0.32 | no clear difference | none, Kelpwatch, `s2l8` |
| `l8` against Kelpwatch | 58 | 197 | 52 | -0.63 to -0.29 | Kelpwatch closer | Kelpwatch, Kelpwatch, none |

("none" is no clear difference.) The `s2` and `ts_base` maps come from the same recipe, five runs each, yet differ on
51 cells over the three years, and the census rule calls their 0.01 to 0.10 point gap clear; a reading this small is
within what a rerun gives. Kelp cells on the
kept cells in 2024, 2022 and 2020: Kelpwatch 1557, 2021 and 2173; `ts_base` 1699, 1917 and 2227; `s2` 1711, 1923 and
2228; `s2l8` 1608, 2005 and 2212; `l8` 1522, 1940 and 2124.

Also reported, with no decision:
- Each run's matches on the completed sets, summed over the three years: `s2l8` minus `s2` +6.8 (p 0.76), `l8` minus
  `s2` -138.6 (p 0.008), `s2l8` minus `l8` +145.4 (p 0.008), `s2` minus `ts_base` +13.2 (p 0.58). The plan treats
  these p values as descriptive, since the added cells depend on the arms' own calls.
- 2020 on its census cells alone, as amendment 2 reads 2024 and 2022: `s2l8` minus `s2` -1.8 matches (p 0.72), with
  +26.0 cells called kelp where only Kelpwatch mapped kelp and -33.4 where only OlmoEarth did (both p 0.008).
- A single run's own call differs from Kelpwatch, where no label covers the cell, on 1 to 96 kept cells per run and
  year (cells where its arm's 3-of-5 call does not differ).
- Checks: `ts_base` against Kelpwatch reproduced each census (103, 55, 60; 17, 129, 20; 101, 44, 45), and amendment 2's
  2024 and 2022 lines recomputed here equal job 1993305's. Over the three new sets, a clear decoy label matched the
  class all five maps give on 23 of 26 (88%), and a repeat kept its first label's class on 27 of 30 (90%), so neither
  check flags (the flag is below 80%); R's decoys alone were 6 of 8.
- Against the plan's expectation: in 2020 NAIP backs `s2` on more clear cells than `s2l8` (48 against 38), as expected,
  but not clearly; and where the arms differ NAIP mostly shows kelp whichever map calls it, as expected.

## Reading

Adding Landsat to Sentinel-2 makes OlmoEarth agree much more with Kelpwatch on the far coast, and Landsat alone more
still, which fits a reference that is itself made from Landsat. Against NAIP the gain does not carry over. The `s2l8`
map is closer than the `s2` map in 2022, when most disagreements are canopy only Kelpwatch maps; in 2024 and 2020, and
over the three years together, there is no clear difference, and by coast and year it goes both ways. Landsat alone is
clearly further from NAIP than Sentinel-2 alone, except in 2022. A simple index with both sensors ranks cells more
like Kelpwatch than OlmoEarth with both sensors does, and gains more from Landsat. So the second sensor moves the maps
toward Kelpwatch rather than toward the aerial imagery, and agreeing with Kelpwatch and matching NAIP part ways here,
as they did in the censuses.

## Known limits

- The NAIP check is exploratory and was written after the preregistered results. It states what those results already
  fixed: 2022 reads `s2l8` closer whatever the added cells show, and 2024 could move only through its added cells.
- Each reading compares two fixed 3-of-5 maps on the cells where they differ, not either map's accuracy on the coast.
  Where two maps differ NAIP mostly shows kelp, so the map that calls more partial canopy in a year tends to come out
  closer.
- One NAIP day per year against an April-to-June map; one labeler; Little kelp and Can't tell count both ways.
- The kept cells leave out cells where Kelpwatch shows canopy above 0 and below 20%, cells NAIP did not image whole in
  Q2, and cells without a call from every base run.
