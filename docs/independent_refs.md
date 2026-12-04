# Independent references: Planet September maps and SBC LTER divers (AICR jobs 1934136 and 1935347)

The plan is [`prereg_independent_refs.md`](../protocols/independent_refs/prereg_independent_refs.md), frozen by git commit `dfc6138` on 2026-11-27, before any map was set
beside Planet or the diver data. Both references are independent of Landsat, the sensor Kelpwatch is made from.
Neither is ground truth: Planet is a classifier's output, and divers count kelp on a few transects per reef.
A third reference, NASA's AVIRIS-NG flights of spring 2022, is in [aviris.md](aviris.md).

## What ran

- **Job 1934136** (GPU, 23 minutes): the five base runs (`ts_base_0` to `ts_base_4`) predicted April to June of 2016
  to 2023 with the same checkpoints and the same Sentinel-2 windows. All 40 run-years finished, each with 23,713
  cells, the same count as 2024.
- **Job 1935347** (CPU, 15 seconds): `python -m kelp independent`. Its outputs are on AICR in `results/independent`
  and on the Mac in `aicr_results/2026-11-27_independent/` (not in git).

## Decision: Planet (preregistered)

Middle and far coasts together, each year 2017 to 2024, on cells Planet fully surveyed. Planet kelp: canopy on 20% of
the cell or more; Planet no kelp: no canopy at all. 2018 is left out because Planet had kelp on only 9 of these cells
(the rule needs at least 30), so 7 years are used.

| Map (April to June) | Mean F1 against Planet (September) |
|---|---|
| OlmoEarth (3 of 5 base runs) | 0.400 |
| Kelpwatch, canopy 20% or more | 0.365 |
| Kelpwatch, any canopy | 0.451 |

- OlmoEarth minus Kelpwatch at 20%: +0.034 F1, OlmoEarth better in 6 of 7 years, p = 0.078.
- OlmoEarth minus Kelpwatch at any canopy: -0.051 F1, OlmoEarth better in 1 of 7 years, p = 0.047.

The two differences point opposite ways, so the frozen answer is **no clear difference**.

![F1 against Planet by year for the three maps, on both coasts, the middle coast and the far coast](figures/independent_planet.png)

Against Planet, OlmoEarth sits between Kelpwatch's two maps. Kelpwatch's any-canopy map calls more cells kelp, so it
reaches more of Planet's kelp (in 2022, recall 0.87 against OlmoEarth's 0.65, precision 0.84 against 0.95). That fits
Planet's own map being a footprint too. All three agree only moderately with Planet (F1 about 0.4), and their yearly
F1 rises and falls together, from near 0 to about 0.8. Planet's map is from September, months after April to June.

Also reported, with no decision:

| Planet kelp at | OlmoEarth minus Kelpwatch at 20% | OlmoEarth minus Kelpwatch at any canopy |
|---|---|---|
| any canopy | +0.042 (p = 0.078) | -0.066 (p = 0.031) |
| 20% (the decision) | +0.034 (p = 0.078) | -0.051 (p = 0.047) |
| 50% | +0.023 (p = 0.36) | -0.041 (p = 0.11) |

Each coast alone, at 20%: middle coast mean F1 0.393 (OlmoEarth), 0.356 and 0.436 (Kelpwatch at 20% and at any
canopy); far coast 0.362, 0.349 and 0.456. Every year, coast, precision and recall is in `planet.csv`.

## The 218 NAIP disagreements of 2024, against Planet's September 2024 map

| Group (NAIP census) | Planet kelp | Planet in between | Planet none |
|---|---|---|---|
| Only OlmoEarth calls kelp: 180 (NAIP kelp 102, none 19, ? 59) | 10 | 3 | 167 |
| Only Kelpwatch calls kelp: 38 (NAIP kelp 36, none 1, ? 1) | 12 | 3 | 23 |

Where Planet shows no canopy, NAIP shows kelp on 93 of the 167 cells where only OlmoEarth calls kelp and on 22 of the
23 where only Kelpwatch does. Planet misses kelp that NAIP shows in both groups (its September 2024 map has kelp on
only 40 of the compared middle-coast cells), so it cannot settle these edge cells.

## Divers (reported, no decision)

Spearman correlation, over the years with diver data in 2016 to 2026, between the diver measure and each map's share
of kelp among the cells within 300 m of the site. Every site lies on the middle or far coast, where no base run
trained.

Giant kelp fronds per m2 (seasonal survey, knb-lter-sbc.178, April to June):

| Site | Years | OlmoEarth | Kelpwatch at 20% | Kelpwatch at any canopy |
|---|---|---|---|---|
| Arroyo Quemado | 9 | 0.79 | 0.75 | 0.87 |
| Carpinteria | 9 | 0.79 | 0.73 | 0.72 |
| Isla Vista | 9 | -0.45 | -0.54 | -0.67 |
| Mohawk | 9 | 0.39 | 0.34 | 0.22 |
| Naples | 9 | 0.56 | 0.27 | 0.59 |
| Mean | | 0.42 | 0.31 | 0.35 |

Canopy dry mass per m2 (monthly standing crop, knb-lter-sbc.112, April to June mean):

| Site | Years | OlmoEarth | Kelpwatch at 20% | Kelpwatch at any canopy |
|---|---|---|---|---|
| Arroyo Burro | 9 | 0.73 | 0.55 | 0.59 |
| Arroyo Quemado | 10 | 0.85 | 0.62 | 0.78 |
| Mohawk | 10 | 0.87 | 0.88 | 0.90 |
| Mean | | 0.82 | 0.68 | 0.76 |

OlmoEarth's mean is the highest for both measures, but with 3 to 5 sites and 9 or 10 years per site this is rough.
At Isla Vista every map moves opposite to the divers' frond counts.

## Limits

Neither reference is ground truth. The test treats years as the unit, but the years share the same checkpoints and
the same cells, so they are not independent. September is not April to June. The result covers only the five base
runs on these two coasts. The plan lists these in full.
