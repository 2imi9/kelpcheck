# AVIRIS-NG 2022 as a second fine-scale reference (prereg_aviris_2022.md; AICR jobs 2023511 and 2024400, 2026-12-02)

The plan is [`prereg_aviris_2022.md`](../protocols/independent_refs/prereg_aviris_2022.md), frozen by git commit
`dfd4640` on 2026-12-02 before any AVIRIS-NG pixel was read. The download code (`72dcf4f`) and the reference and
estimate code (`6fe98b5`) were committed before the job that reads the pixels ran. The canopy rule's numbers were set
in the plan before any pixel was read, and none was tuned on a label, a map or an AVIRIS-NG value; Kelpwatch's 1984 to
2026 record only says where the habitat cells are. No AVIRIS-NG image had been viewed when these results were written.
The two job logs, `results.json` and the per-cell tables are in `aicr_results/2026-12-02_aviris_results/`.

## What ran

- **Job 2023511** (CPU, 17 minutes): NASA's catalog listed 109 scenes of April to June 2022 over the kept cells'
  extent, 84 of which touch a kept cell. All 84 were downloaded (92.5 GB) and passed the catalog's SHA-512. They were
  flown on 5, 12, 20 and 29 April and 3, 11, 12, 17 and 29 May. NOAA's tide at Santa Barbara gave 21,840 six-minute
  values, all verified.
- **Job 2024400** (CPU, 2.5 minutes, 71 tests passed): `python -m kelp aviris-reference` read the 84 scenes (all in
  UTM zone 10, moved exactly to zone 11) and used 83; one scene of 11 May had 388 background pixels, under the
  5,000 the rule needs, and was left out. The pooled endmember is 0.0744, from 912,174 interior canopy pixels (by date,
  reported only: from 0.059 on 5 April to 0.085 on 29 May, not steadily). 9,367 of the 11,280 habitat cells of the two
  test coasts were observed on at least one date. `python -m kelp aviris-estimate` found 8,040 of the 9,816 kept cells
  of the 2022 census observed: N = 8,040.

## Checks before the decision

On the observed cells where the base runs and Kelpwatch agree:

| Rule | Both kelp: cells, clear | Clear ones read Kelp | Both none: cells, clear | Clear ones read No kelp | Check |
|---|---|---|---|---|---|
| A, mean pixel cover | 1,818, 1,692 (93%) | 100% | 6,074, 5,270 (87%) | 100% | passes |
| B, share of canopy pixels | 1,818, 1,818 (100%) | 100% | 6,074, 4,361 (72%) | 75.0% | **fails** (under 80%) |

Coverage passes: 4,134 of the middle coast's 4,672 kept cells, 3,906 of the far coast's 5,144, and 148 of the 166
census disagreements are observed.

**Decision: none.** Rule B failed its check, so by the plan no decision is read and NAIP's answer for 2022 (Kelpwatch
closer) stands alone. Rule B counts every pixel with any canopy it can detect, and it reads Kelp on a quarter (1,089)
of the clear cells both maps call empty. In a look made after the check had failed (not a plan line), rule A's mean
cover on those 1,089 cells is 0.046 and it reads none of them Kelp (754 `?`, 335 No kelp), so this is read as rule B
over-calling, the failure its check guards against.

## The census, reported with no decision

| Reference | OlmoEarth right | Kelpwatch right | `?` | N | Difference, points | Bounds' side (no decision) |
|---|---|---|---|---|---|---|
| AVIRIS-NG, rule A | 1 | 81 | 66 | 8,040 | -1.82 to -0.17 | Kelpwatch's |
| AVIRIS-NG, rule B | 22 | 125 | 1 | 8,040 | -1.29 to -1.27 | Kelpwatch's |
| NAIP, the same 8,040 cells (line 1) | 14 | 118 | 16 | 8,040 | -1.49 to -1.09 | Kelpwatch's |
| NAIP census, all kept cells | 17 | 129 | 20 | 9,816 | -1.34 to -0.94 | Kelpwatch's (the 2022 census's decision) |

Both rules' bounds lie on Kelpwatch's side, as NAIP's do. With rule B failing its check, the plan reads no decision
from them, and it cannot be said that two references find Kelpwatch more accurate in 2022. Rule A's side is also not
robust (below).

### Variants (line 8)

| Variant | Rule A | Rule B |
|---|---|---|
| Endmember 0.8 times | -1.77 to -0.87, Kelpwatch's side | (rule A only) |
| Endmember 1.2 times | -1.84 to +0.67, no clear difference | (rule A only) |
| Cells within 0.05 of the 20% line moved to `?` | -1.84 to +0.90, no clear difference | -1.29 to -1.27, Kelpwatch's side |
| Cells observed on 3 dates or more (N 7,920) | -1.83 to -0.19, Kelpwatch's side | -1.30 to -1.28, Kelpwatch's side |
| May dates only (N 8,007) | -1.79 to -0.79, Kelpwatch's side | -1.29 to -1.26, Kelpwatch's side |
| Every pixel centre moved 10 m north (N 8,057) | -1.81 to +0.15, no clear difference | |
| ... south (N 8,025) | -1.79 to +0.10, no clear difference | |
| ... east (N 8,042) | -1.79 to -0.02, Kelpwatch's side | |
| ... west (N 8,035) | -1.84 to +0.07, no clear difference | |
| The four shifts together, range of the bounds | -1.84 to +0.15 | -1.32 to -1.24, every shift on Kelpwatch's side |
| Without the shore cells | same as the main line | same as the main line |

Rule A's side holds with a smaller endmember, with three or more dates and on the May dates, but not with a larger
endmember, with the near-line cells moved to `?`, or in three of the four 10 m shifts. Rule B's holds in every
variant. The shore-cell variant tested nothing: the water polygon reaches 150 m beyond every habitat cell, so no cell
has a neighbouring square outside it and none was removed.

### By date (line 6)

| Date | Cells observed | Tide at the scenes, m above MLLW | Mean rule A cover | Rule A | Rule B |
|---|---|---|---|---|---|
| 5 April | 7,853 | 0.77 to 0.84 | 0.083 | -1.43 to +1.10, no clear difference | -1.25 to -1.02, Kelpwatch's side |
| 12 April | 7,359 | 0.03 to 0.33 | 0.092 | -1.45 to +0.86, no clear difference | -1.45 to -1.10, Kelpwatch's side |
| 20 April | 7,871 | 0.53 to 0.94 | 0.096 | -1.63 to +0.36, no clear difference | -1.52 to -1.30, Kelpwatch's side |
| 29 April | 7,922 | 0.28 to 1.02 | 0.118 | -1.68 to +0.04, no clear difference | -1.22 to -1.17, Kelpwatch's side |
| 3 May | 7,595 | 0.84 to 0.98 | 0.138 | -1.66 to +0.05, no clear difference | -1.37 to -1.21, Kelpwatch's side |
| 11 May | 7,838 | 0.17 to 0.24 | 0.127 | -1.85 to -0.65, Kelpwatch's side | -1.44 to -1.37, Kelpwatch's side |
| 12 May | 7,327 | 0.70 to 0.82 | 0.150 | -1.62 to -0.67, Kelpwatch's side | -1.19 to -1.16, Kelpwatch's side |
| 17 May | 7,865 | 0.82 to 1.10 | 0.144 | -1.61 to -0.62, Kelpwatch's side | -1.39 to -1.28, Kelpwatch's side |
| 29 May | 7,871 | 0.73 to 1.11 | 0.160 | -1.69 to -0.85, Kelpwatch's side | -1.36 to -1.26, Kelpwatch's side |

The mean rule A cover of the observed cells nearly doubles from 5 April to 29 May. Rule A finds no clear difference
on each date to 3 May, and Kelpwatch's side on each later date. The two lowest-tide dates (12 April and 11 May) do not
stand out with higher cover than the dates next to them, so low tide leaves no clear mark here, though the dates also
differ in season and in the cells they observe.

## NAIP against AVIRIS-NG (line 2)

Every 2022 cell with a NAIP label (sets Y and Q), NAIP's class against rule A's class from the Q2 value:

| NAIP | AVIRIS-NG Kelp | `?` | No kelp | Not observed |
|---|---|---|---|---|
| Kelp | 124 | 69 | 2 | 24 |
| Little kelp | 4 | 11 | 12 | 8 |
| No kelp | 0 | 0 | 8 | 6 |
| Can't tell | 1 | 3 | 7 | 0 |

Where both are clear, the instrument and the hand labels agree on 132 of 134 cells (98.5%); from the flight nearest
17 May (NAIP flew 13 to 21 May) on 148 of 161 (91.9%). Under rule B: 199 of 201 (99.0%), and 190 of 196 (96.9%) from
the date nearest 17 May. The decoys, cells the maps call alike (two maps in set Y, five in set Q), match rule A
wherever it is clear: 37 of 37 in set Y and 9 of 9 in set Q. Under rule B, 29 of 33 (87.9%) and 8 of 8, none under the
plan's 80% flag. Most cells the two read differently are Kelp on NAIP with a rule A cover between 3% and 20% (69,
read `?`) or Little kelp read as No kelp (12): thin canopy near a class line. From the single flight nearest 17 May, 13
Kelp cells read No kelp. Where they differ, neither says which is wrong. The tables from the date nearest 17 May are in
`results.json`.

## Other maps (lines 3 and 4)

| Pair | Rule A | Rule B |
|---|---|---|
| `s2l8` against `s2` | -0.11 to +1.03, no clear difference | +0.88 to +0.88, `s2l8`'s side |
| `l8` against `s2` | -0.51 to +0.76, no clear difference | +0.16 to +0.19, `l8`'s side |
| `s2` against `ts_base` | -0.02 to +0.10, no clear difference | +0.05 to +0.05, `s2`'s side |
| KD against `ts_base` | -0.61 to +1.68, no clear difference | +1.31 to +1.41, KD's side |
| `s2` against Kelpwatch | -1.79 to -0.12, Kelpwatch's side | -1.24 to -1.22, Kelpwatch's side |
| `s2l8` against Kelpwatch | -0.88 to -0.11, Kelpwatch's side | -0.36 to -0.34, Kelpwatch's side |
| `l8` against Kelpwatch | -1.16 to -0.51, Kelpwatch's side | -1.08 to -1.03, Kelpwatch's side |
| KD against Kelpwatch | -1.50 to +0.58, no clear difference | +0.04 to +0.11, KD's side |

Rule B, read here as over-calling kelp, favours the maps that call more of it (kelp calls on the 8,040 cells: KD
1,951, Kelpwatch 1,942, `s2l8` 1,919, `l8` 1,859, `s2` 1,846, `ts_base` 1,842); its lines are kept for the record.
Each map's own F1 against rule A's clear classes (7,044 cells): Kelpwatch 1.000 (one missed cell of 1,771, no false
call), KD 0.989, `s2l8` 0.988, `l8` 0.980, `s2` 0.978, `ts_base` 0.977; under rule B (6,326 cells): KD 0.779,
Kelpwatch 0.778, `s2l8` 0.771, `l8` 0.756, `s2` 0.753, `ts_base` 0.752. These favour Kelpwatch: the kept cells leave
out Kelpwatch's own cells between 0 and 20% canopy, and the clear classes leave out the cells near the 20% line.
Precision, recall and each coast alone are in `results.json`.

## Confidence (line 5)

Each base run's AUC of u = 1 - |2P - 1| for its errors against AVIRIS-NG, the mean of the five runs, with each run's
errors and right calls:

| Rule | (a) All clear cells | (b) Census disagreements, pooled | (c) The same, like with like |
|---|---|---|---|
| A | 0.968 (0.959 to 0.981); 7,044 cells, 67 to 97 errors per run | 0.179 (0.089 to 0.237); 82 cells, 66 to 78 errors and 4 to 16 right calls per run; conditions not met | 0.800; conditions not met (579 of 1,000 resamples left out) |
| B | 0.754 (0.710 to 0.807); 6,326 cells, 1,187 to 1,233 errors per run | 0.192 (0.127 to 0.244); 147 cells, 101 to 125 errors and 22 to 46 right calls per run | 0.724 (0.612 to 0.782); conditions not met (608 left out) |

Over all clear cells the runs' confidence ranks their AVIRIS-NG errors well under rule A and less well under rule B.
The plan expected this, guessing that such errors sit on bed edges; where they sit was not measured, and the clear
classes leave out the cells near the 20% line. On the 2022 disagreements alone, pooled, it points away from the errors:
under rule B the conditions of the test are met and the interval lies below 0.5, as against NAIP in 2022 (0.11 to
0.29); rule A's 0.179 points the same way but three runs have fewer than 10 right calls. Like with like the mean AUCs
are above 0.5 (rule A's five runs range from 0.33 to 1.0), but neither line meets the conditions for a test.

## Cover against cover (line 7)

Spearman's rho between Kelpwatch's 2022 Q2 canopy fraction and rule A's Q2 value: 0.75 over the 8,040 kept cells, and
0.84 over the 9,367 observed habitat cells of the two coasts, Kelpwatch's cells between 0 and 20% included.

## The rule's record (line 9)

- Each scene's own background b ran from -0.0024 to +0.0018 and its s from 0.00026 to 0.0024; 5,028 of 141,891
  cell-scene pairs used these (fewer than 2,000 background pixels within 1 km). Over each scene's cells, b ran from
  -0.0056 to +0.0046 and s from 0.00014 to 0.0048 in every scene but one: in a 12 May scene
  (`ang20220512t164509_001`) some cells' s reached 0.086 and b 0.055, above the 0.01 limit, so that scene observes
  none of those cells. The largest s of an observed cell and date is 0.0048.
- At most 6.5% of a scene's background pixels passed the canopy test. The two extra conditions of step 5 (FAI above 0,
  near-infrared above red) removed 42,917 pixels in all. In the worst scenes, 68% of the habitat pixels had no data,
  70% were brighter than the blue limit and 74% than the SWIR-2 limit.
- Kept cells not observed: 538 on the middle coast (460 where both maps call none, 66 both kelp, 7 only OlmoEarth
  kelp, 5 only Kelpwatch kelp) and 1,238 on the far coast (1,230 both none, 2 both kelp, 6 only Kelpwatch kelp). The
  cells observed per coast and date and each scene's pixel counts are in `results.json` and `reference/scenes.csv`.

## Limits

- No decision was reached. 2022 still rests on NAIP alone; AVIRIS-NG's census lies on the same side under both rules,
  undecided.
- Rule A's side is not robust: a larger endmember, the near-line cells, or three of the four 10 m shifts make it no
  clear difference. Rule B's is robust but over-calls kelp.
- The shore-cell variant removed no cells, so only the tide by date speaks to plants exposed at low tide, and only
  loosely.
- As the plan says: AVIRIS-NG sees surface canopy only, on nine days in April and May and none in June, while
  Kelpwatch and Sentinel-2 span April to June; if canopy kept growing into June (rule A's mean cover nearly doubled
  from 5 April to 29 May), this lowers AVIRIS-NG cover against every map that calls kelp. The reference is a rule, not
  ground truth, and it shares the maps' physics. Only 2022 and the two test coasts.
