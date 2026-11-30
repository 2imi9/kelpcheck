<p align="center">
  <img src="./docs/figures/readme/hero.webp" width="100%" alt="KelpCheck, in white over a giant kelp canopy seen from above, redrawn as ASCII strokes that drift with the swell in a seamless loop">
  <br>
  <sub>Animated from an aerial photo of a Macrocystis kelp forest off Monterey, California, &copy; Ralph Pace.</sub>
</p>

A giant kelp map that knows where to check.

Can an Earth foundation model map kelp forests, and know where it is wrong? OlmoEarth Tiny is fine-tuned on
Sentinel-2 imagery with Kelpwatch labels from the west end of the Santa Barbara Channel, then tested on two coasts
it never trained on.

![Map of the habitat cells along the Santa Barbara Channel by role: training on the west coast, tests on the middle and far coasts](docs/figures/study_area.png)

**Figure 1.** Study area. Kelp habitat cells (30 m) along the Santa Barbara Channel by role: the runs train on the
west coast and are tested on the middle and far coasts. Land from Natural Earth (10 m).

## Results so far

| Question | Answer so far |
|---|---|
| Q1: does it beat a simple index (KD, NDVI)? | Not shown |
| SKeMa check: does it beat a kelp model trained elsewhere? | Middle coast: yes. Far coast: no clear difference (exploratory) |
| Q2a: does low confidence mean an error? | Yes (AUC 0.93 to 0.99) |
| Q2b: should a checker start with the least confident cells? | Yes. Better than NDVI in a preregistered test; no clear difference from KD |
| Q2c: do labels from a new coast help more? | No detectable effect |
| NAIP check: where OlmoEarth and Kelpwatch disagree, which matches aerial imagery? | Depends on the year (preregistered censuses). 2024: no clear difference; OlmoEarth right on 103 of 218, Kelpwatch on 55, 60 little kelp or can't tell. 2022: Kelpwatch closer; OlmoEarth right on 17 of 166, Kelpwatch on 129, 20 little kelp or can't tell. Both years together: no clear difference |
| Planet and divers check: against references not made from Landsat, is OlmoEarth closer than Kelpwatch? | No clear difference (preregistered; Planet's September maps, 2017 to 2024). Mean F1 against Planet: OlmoEarth 0.40, between Kelpwatch's two maps (0.37 and 0.45). Diver correlations lean towards OlmoEarth but rest on 3 to 5 sites ([independent references](docs/independent_refs.md)) |
| Q3: is canopy lower when the water is warm? | Yes on all three stretches (preregistered; same quarter, Spearman -0.37 to -0.50). Its p-values were too small, but a calibrated test (exploratory) still finds it on all three, p = 0.003 to 0.009. The middle stretch rests on 2014 to 2016 ([Q3](docs/q3.md)) |

![Error matrices of the 2024 and 2022 NAIP censuses, and the accuracy difference of OlmoEarth and Kelpwatch as bounds](docs/figures/naip.png)

**Figure 2.** NAIP check. (a, b) Every Q2 cell where the two maps disagree, labeled blind on NAIP aerial imagery
(0.6 m; preregistered censuses): rows are the map pattern, columns the NAIP class, and the shading shows which map NAIP
backs. (c) Accuracy of OlmoEarth minus Kelpwatch over all kept cells; each bar runs from every unclear cell counted
for one map to every one counted for the other (a census, so no sampling error).

Every "error" in this table is a disagreement with Kelpwatch, so each disagreement was labeled blind on NAIP aerial
imagery. In 2024 most are kelp only OlmoEarth maps, and NAIP shows kelp on 102 of those 180 cells and none on 19. In
2022 most are kelp only Kelpwatch maps, and NAIP shows kelp on 128 of those 135. By the preregistered rule neither
map is clearly closer in 2024 (on the middle coast OlmoEarth is), Kelpwatch is closer in 2022, and over both years
neither is. On these cells a run's own confidence
does not pick out its NAIP errors: AUC 0.50 to 0.62 on the first 100 of 2024, and 0.11 to 0.29 in 2022, where the runs
are more sure on the cells they got wrong (exploratory).
Details: [hand labels](docs/hand_labels.md), [independent references](docs/independent_refs.md).

![ROC curves of each run's confidence for its errors, and the share of errors found as cells are checked least confident first](docs/figures/confidence.png)

**Figure 3.** Confidence and errors (five local runs, 2024 Q2; an error is a call that disagrees with Kelpwatch).
(a) ROC curves of each run's confidence, 1 − |2P − 1|, as a detector of its errors. (b) Errors found as cells are
checked least confident first; thin lines are runs, thick lines their mean. The first 10% of cells holds 80 to 99% of
the errors.

![Far-coast F1 of every run by training labels, and precision against recall](docs/figures/models.png)

**Figure 4.** Extra labels from either coast change far-coast scores little (2024 Q2, against Kelpwatch, each run at
its own call). (a) F1 by training labels. (b) Precision against recall; grey lines are equal F1.

![F1 and precision by year, and the kelp area the runs call against Kelpwatch's, 2024 to 2026](docs/figures/years.png)

**Figure 5.** By year (five local base runs, Q2; points are means, bars the range over the runs). (a) F1 and precision
against Kelpwatch. (b) Kelp area the runs call, divided by Kelpwatch's. In 2026, a low-kelp year, the runs call about
1.5 times Kelpwatch's area.

## Layout

| Folder | What |
|---|---|
| `kelp/` | The package: data, scoring, baselines, hand labels, SKeMa; one entry point, `python -m kelp` |
| `cluster/` | AICR setup, rslearn tools and Slurm jobs |
| `tests/` | Tests |
| `hand_labels/` | Page for the NAIP check |
| `docs/` | The full record of each step; [code map](docs/code_map.md) from the old scripts to the package |
| `docs/figures/` | The figures on this page; their generators are in `readme/source/` (the hero in the style of [living-ascii](https://github.com/yusen-dev/living-ascii); the photo itself is not in git) |
| `legacy/2026-11/` | The numbered scripts and job files exactly as they ran (also at git tag `ran-2026-11`) |

All computation runs on the AICR cluster (`cluster/README.md`). Data and outputs are not in git.

Full record: [pipeline](docs/pipeline.md) · [Studio runs](docs/studio.md) · [Q2c](docs/q2c.md) ·
[Q1 and Q2b](docs/q1_q2b.md) · [Q3](docs/q3.md) · [hand labels](docs/hand_labels.md) ·
[independent references](docs/independent_refs.md) · [other checks](docs/notes.md)

## Still to do

1. Decide whether to extend past 2024.
2. Done (AICR jobs 1934136 and 1935347): Planet's September maps and SBC LTER divers as independent references
   (`prereg_independent_refs.md`); no clear difference against Planet. See [independent references](docs/independent_refs.md).
3. Done (AICR jobs 1924021 and 1926143): Q3 with the seasonal cycle removed and delays of 0 to 4 quarters tested, then a calibration check of its test; see [Q3](docs/q3.md).
4. Done (commit e40b6ef): the code is one package, `kelp/`, run as `python -m kelp`.
5. Done (exploratory; AICR job 1743757): [SKeMa](https://huggingface.co/m5ghanba/SKeMa), a Sentinel-2 kelp model
   trained in British Columbia, run as released on the scenes each window read. With a cutoff tuned on the west coast
   its F1 against Kelpwatch is 0.878 on the middle coast and 0.767 on the far coast (base local runs: 0.942 to 0.955
   and 0.775 to 0.846). Plan in `exploratory_skema_2024.md`, results in [Q1 and Q2b](docs/q1_q2b.md).
6. Exploratory (noted before the NAIP key was read): compare each hand label with its chip's own water and canopy
   colors (near-infrared minus red, which glint cancels), reported only and never used to change a label; and reuse
   the hand labels, rotated and mirrored, as training data only, with a new blind set for testing.
7. Done (exploratory, noted before the NAIP key was read; AICR job 1734047): does OlmoEarth's confidence pick out the
   labeled disagreements NAIP says it got wrong? Little: AUC 0.50 to 0.62 per run, 0.50 to 0.72 where only OlmoEarth
   calls kelp. Details in `exploratory_naip_confidence_2024.md` and [hand labels](docs/hand_labels.md).
8. Now: add Landsat 8/9 as an input. OlmoEarth was pretrained on Landsat too, and Ai2's Skylight now runs a
   Landsat vessel model built on OlmoEarth v1.2 ([Skylight, 15 November 2026](https://www.skylight.global/news/new-landsat);
   [rslearn_projects](https://github.com/allenai/rslearn_projects/blob/master/docs/landsat_vessels.md)). Landsat 8
   starts in 2013, so it covers the 2014 to 2016 marine heatwave for Q3, and with Sentinel-2 it about doubles the
   clear looks per quarter. But Kelpwatch is itself made from Landsat, so a Landsat-input model agrees with its labels
   by construction even more; any claim beyond Kelpwatch is checked against the same independent references (item 2).
9. Done (AICR job 1933880): all 218 disagreements labeled on NAIP (a census;
   `prereg_hand_labels_2024_amendment4_census.md`); no clear difference overall. See [hand labels](docs/hand_labels.md).
10. Done (AICR jobs 1942403 and 1947297): all 166 disagreements of 2022 Q2 labeled on NAIP 2022 (a census;
   `prereg_hand_labels_2022.md`); Kelpwatch closer to NAIP. A first look (exploratory, job 1947474): the missed canopy
   shows on Sentinel-2 but weaker than the beds OlmoEarth maps, mostly where 2024 had none.
   See [hand labels](docs/hand_labels.md).

<details>
<summary>Frozen files and their SHA-256</summary>

Each was recorded here before the data it governs was read.

| File | Frozen | SHA-256 |
|---|---|---|
| `prereg_Q2b_2025_2026.md` (shared before running) | 2026-11-05 | `4d4326915a3a6b0f3aca68a6e42dda42baf05745a6279015ea555a0ed87856c9` |
| `prereg_hand_labels_2024.md` | 2026-11-06 | `e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490` |
| `prereg_hand_labels_2024_amendment1.md` | 2026-11-06 | `8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c` |
| `prereg_hand_labels_2024_amendment2.md` | 2026-11-06 | `7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5` |
| `prereg_hand_labels_2024_amendment3.md` | 2026-11-09 | `5affc5b50cb3ff87e410946c4a049f2626e8686df3a70381c3a7ef037684a5b3` |
| hand-label `key.csv` (on AICR only, job 1682812) | 2026-11-06 | `b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94` |
| `hand_labels/labels_830c1342a72bfe59.csv` | 2026-11-09 | `b02811706e26981aef67696eee4adaa104c689b0fa760a5c7d3568a5206f3d8f` |
| `exploratory_naip_confidence_2024.md` (item 7, exploratory) | 2026-11-09 | `05abb40338c23f17261b98b2ce8a40cfbf25bf922bed5dd5ccd7331eda245994` |
| `exploratory_skema_2024.md` (item 5, exploratory) | 2026-11-10 | `ab53e3ddf99ba5c415002b6aabaed8160d09ece12c36c652a472d920e9e30496` |

From amendment 4 on, a file is frozen by the git commit that adds it (`git log -- <file>` shows when), not by a hash
in this table.

Details of each step, including what the amendments change and why, are in [docs/](docs/).

</details>
