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

**Figure 1.** Kelp habitat cells (30 m) by role: the runs train on the west coast and are tested on the middle and
far coasts. Land from Natural Earth.

![Quarterly SST anomaly over the Santa Barbara Channel as a 3D cube with kelp cells in green: every quarter, then filtered to warm cells and kelp, next to Kelpwatch canopy on the three stretches](docs/figures/q3_sst_cube.png)

**Figure 2.** Warm quarters and kelp canopy, 2002 Q3 to 2026 Q3, drawn with
[zarr-sql-views](https://github.com/dzole0311/zarr-sql-views).

<details><summary>Figure 2 details</summary>

(a) Quarterly SST anomaly (MUR) as a cube, one layer
per quarter; kelp cells (Kelpwatch) are green and land is grey. (b) The same cube filtered in the browser with SQL to
cells above +1 °C and kelp cells with at least 5 ha. The warm layers are 2014 to 2016, late 2018 and 2026; kelp
columns run through the early years and thin out after 2014. (c) Kelpwatch canopy on the three stretches (12-month
mean, stacked). Bands mark quarters whose Channel-mean anomaly is above +1 °C. Canopy is low in and after each warm
period, and lowest in 2023, which had none. Q3 tests seasonal anomalies ([Q3](docs/q3.md)); the link is an
association, not a cause.

</details>

<details><summary>Animation: the cube built one quarter at a time</summary>

![SST anomaly cube growing one quarter at a time from 2002 Q3 to 2026 Q3, kelp cells in green](docs/figures/q3_sst_cube.webp)

</details>

How it is made: [source](docs/figures/readme/source/q3_sst_cube/).

## Conclusions

1. **Kelpwatch scores do not carry over to aerial imagery.** Landsat and a bigger encoder moved the Kelpwatch
   score; neither brought the map clearly closer to NAIP.
2. **Confidence finds disagreements, not errors.** AUC 0.93 to 0.99 against Kelpwatch, 0.50 to 0.62 against NAIP
   (2024).
3. **Neither map is better on aerial imagery.** OlmoEarth closer in 2020, Kelpwatch in 2022, no clear difference in
   2024. Most disagreements are kelp the other map misses (408 of 449 cells).
4. **Check with a random sample.** With 40 labels, a random sample found 2022's answer 97% of the time; the least sure cells
   could not tell.
5. **Warm water, less canopy.** On all three stretches, Spearman −0.37 to −0.50.

Exploratory, not planned in advance: the NAIP numbers for confidence, the missed-kelp count and the label spending.

<details>
<summary>All questions and answers</summary>

| Question | Answer |
|---|---|
| Q1: does it beat a simple index (KD, NDVI)? | Not shown against Kelpwatch; on NAIP 2020, KD closer where the two differ (preregistered) |
| SKeMa: does it beat a kelp model trained elsewhere? | Middle coast yes, far coast no clear difference (exploratory) |
| Q2a: does low confidence mean an error? | Yes (AUC 0.93 to 0.99) |
| Q2b: should a checker start with the least confident cells? | Yes; better than NDVI, no clear difference from KD |
| Q2c: do labels from a new coast help more? | No detectable effect |
| NAIP: where OlmoEarth and Kelpwatch disagree, which matches aerial imagery? | Depends on the year: OlmoEarth closer in 2020, Kelpwatch closer in 2022, no clear difference in 2024 or over all three (preregistered censuses) |
| Planet and divers: is OlmoEarth closer than Kelpwatch to references not made from Landsat? | No clear difference (preregistered) |
| AVIRIS-NG 2022: on an imaging spectrometer, which map is closer where they disagree? | No decision: the footprint rule failed its check on the cells both maps call empty (75% match, 80% needed), so NAIP's 2022 answer stands alone. Reported only: both rules' bounds lie on Kelpwatch's side, as NAIP's do, the cover rule's not robustly; the NAIP labels agree with AVIRIS-NG on 132 of 134 cells clear in both (preregistered) |
| Landsat: does adding Landsat 8/9 to Sentinel-2 help? | Agrees with Kelpwatch more (far-coast AP +0.047, p 0.008), but not clearly closer to NAIP over 2020, 2022 and 2024; a two-sensor index ranks more like Kelpwatch still (preregistered; NAIP check exploratory) |
| Model size: does a bigger encoder (OlmoEarth v1.2 Base) follow Kelpwatch more? | Less on the far coast in 2024: AP −0.053 against Tiny (p 0.008), and −0.047 after a search for each size's own training settings, which kept Base's (p 0.016); in 2020 and 2022 the gap has no consistent sign. On blind NAIP labels the Base map is further from NAIP than the Tiny map, and shows no clear difference from the tuned Tiny map beyond a rerun (preregistered) |
| Q3: is canopy lower when the water is warm? | Yes on all three stretches (preregistered; Spearman −0.37 to −0.50) |
| How should a checker spend 40 labels on the disagreements? | On a random sample: it found 2022's answer 97% of the time and never named a map a census rules out; the 40 least sure cells could not tell, and 40 chosen by confidence with weights stayed valid but found it only 61% of the time, against 99% for random labels in the same replay (exploratory) |

Every "error" in the table is a disagreement with Kelpwatch, which is why the disagreements were labeled blind on
NAIP. In all three years NAIP shows kelp on most cells where only one map calls kelp, so most disagreements are
canopy the other map misses (408 of 449 clear cells; exploratory).

</details>

<details>
<summary>Result figures (Figures 3 to 6)</summary>

![Error matrices of the 2020, 2022 and 2024 NAIP censuses, and the accuracy difference of OlmoEarth and Kelpwatch as bounds](docs/figures/naip.png)

**Figure 3.** (a to c) Every Q2 disagreement of 2020, 2022 and 2024 labeled on NAIP aerial imagery: rows are the map
pattern, columns the NAIP class, shading the map NAIP backs. (d) Accuracy of OlmoEarth minus Kelpwatch; each bar
counts every unclear cell for one map, then the other.

![ROC curves of each run's confidence for its errors, and the share of errors found as cells are checked least confident first](docs/figures/confidence.png)

**Figure 4.** Confidence finds the disagreements with Kelpwatch (five local runs, 2024 Q2). (a) ROC curves.
(b) Errors found as cells are checked least confident first: the first 10% holds 80 to 99% of them. Against NAIP it
does not (AUC 0.50 to 0.62 in 2024, 0.11 to 0.29 in 2022 and 0.44 to 0.53 in 2020; exploratory). The preregistered
2020 test, comparing like with like, had too few errors per group to run.

![Far-coast F1 of every run by training labels, and precision against recall](docs/figures/models.png)

**Figure 5.** Extra labels from either coast change far-coast scores little (2024 Q2). (a) F1 by training labels.
(b) Precision against recall; grey lines are equal F1.

![F1 and precision by year, and the kelp area the runs call against Kelpwatch's, 2024 to 2026](docs/figures/years.png)

**Figure 6.** By year (five local base runs; bars are the range). (a) F1 and precision. (b) Kelp area called over
Kelpwatch's: about 1.5 times in 2026, a low-kelp year.

</details>

Details: [pipeline](docs/pipeline.md) · [Studio runs](docs/studio.md) · [Q2c](docs/q2c.md) ·
[Q1 and Q2b](docs/q1_q2b.md) · [Q3](docs/q3.md) · [hand labels](docs/hand_labels.md) ·
[independent references](docs/independent_refs.md) · [AVIRIS-NG](docs/aviris.md) · [Landsat](docs/landsat.md) · [model size](docs/model_size.md) · [random test sample](docs/random_test_sample.md) · [spending labels](docs/label_budget.md) · [other checks](docs/notes.md)

## Layout

| Folder | What |
|---|---|
| `kelp/` | The package, run as `python -m kelp` |
| `cluster/` | AICR setup and Slurm jobs; all computation runs there |
| `tests/` | Tests |
| `hand_labels/` | Labeling page for the NAIP check |
| `docs/` | The full record of each step, and the figures with their generators |
| `legacy/2026-11/` | The old scripts exactly as they ran (git tag `ran-2026-11`) |

## Citing

Version 1.0 is archived on Zenodo as [10.5281/zenodo.24771222](https://doi.org/10.5281/zenodo.24771222);
[10.5281/zenodo.24771221](https://doi.org/10.5281/zenodo.24771221) always points to the latest version. The citation
is in [`CITATION.cff`](CITATION.cff).

## License

The code is under the MIT license ([`LICENSE`](LICENSE)). The hand labels are under CC BY 4.0, in the Hugging Face
dataset [`2imi9/kelpcheck-hand-labels`](https://huggingface.co/datasets/2imi9/kelpcheck-hand-labels); its NAIP chips
are USDA imagery in the public domain.

The benchmark files of the [random test sample](docs/random_test_sample.md) are in the dataset
[`2imi9/kelpcheck-benchmark`](https://huggingface.co/datasets/2imi9/kelpcheck-benchmark): labels and tables under
CC BY 4.0, with Sentinel-2 windows that contain modified Copernicus Sentinel data.

<details>
<summary>Frozen files and their SHA-256</summary>

Each was recorded here before the data it governs was read.

| File | Frozen | SHA-256 |
|---|---|---|
| [`prereg_Q2b_2025_2026.md`](protocols/q2b/prereg_Q2b_2025_2026.md) (shared before running) | 2026-11-05 | `4d4326915a3a6b0f3aca68a6e42dda42baf05745a6279015ea555a0ed87856c9` |
| [`prereg_hand_labels_2024.md`](protocols/hand_labels/prereg_hand_labels_2024.md) | 2026-11-06 | `e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490` |
| [`prereg_hand_labels_2024_amendment1.md`](protocols/hand_labels/prereg_hand_labels_2024_amendment1.md) | 2026-11-06 | `8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c` |
| [`prereg_hand_labels_2024_amendment2.md`](protocols/hand_labels/prereg_hand_labels_2024_amendment2.md) | 2026-11-06 | `7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5` |
| [`prereg_hand_labels_2024_amendment3.md`](protocols/hand_labels/prereg_hand_labels_2024_amendment3.md) | 2026-11-09 | `5affc5b50cb3ff87e410946c4a049f2626e8686df3a70381c3a7ef037684a5b3` |
| hand-label `key.csv` (on AICR only, job 1682812) | 2026-11-06 | `b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94` |
| `hand_labels/labels_830c1342a72bfe59.csv` | 2026-11-09 | `b02811706e26981aef67696eee4adaa104c689b0fa760a5c7d3568a5206f3d8f` |
| [`exploratory_naip_confidence_2024.md`](protocols/exploratory/exploratory_naip_confidence_2024.md) (item 7, exploratory) | 2026-11-09 | `05abb40338c23f17261b98b2ce8a40cfbf25bf922bed5dd5ccd7331eda245994` |
| [`exploratory_skema_2024.md`](protocols/exploratory/exploratory_skema_2024.md) (item 5, exploratory) | 2026-11-10 | `ab53e3ddf99ba5c415002b6aabaed8160d09ece12c36c652a472d920e9e30496` |

From amendment 4 on, a file is frozen by the git commit that adds it (`git log --follow -- <file>` shows when), not by a hash
in this table.

Details of each step, including what the amendments change and why, are in [docs/](docs/).

</details>
