# KelpCheck

**Can an Earth foundation model map kelp forests, and know where it is wrong?**

OlmoEarth Tiny is fine-tuned on Sentinel-2 imagery with Kelpwatch labels from the west end of the Santa Barbara
Channel, then tested on two coasts it never trained on.

![Habitat cells along the Santa Barbara Channel, colored by role: train in the west, test in the middle and far east](docs/figures/study_area.png)

## Results so far

| Question | Answer so far |
|---|---|
| Q1: does it beat a simple index (KD, NDVI)? | Not shown |
| Q2a: does low confidence mean an error? | Yes (AUC 0.93 to 0.99) |
| Q2b: should a checker start with the least confident cells? | Yes. Better than NDVI in a preregistered test; no clear difference from KD |
| Q2c: do labels from a new coast help more? | No detectable effect |
| Q3: does warm water track canopy loss? | Early look only |

Every "error" here is a disagreement with Kelpwatch. A blind check on aerial imagery (NAIP 2024) is under way.

![Share of errors found as cells are checked, least confident first](docs/figures/confidence.png)

Checking the least confident 10% of cells finds 80 to 99% of the errors (2024, local runs).

![Far-coast F1 by training labels, and precision against recall](docs/figures/models.png)

Extra labels from either coast change far-coast F1 little (5 local runs each; "Ours" in the legend means local runs).

![Scores and kelp area by year, 2024 to 2026](docs/figures/years.png)

In 2026, a low-kelp year in Kelpwatch, every run calls about 1.5 times Kelpwatch's kelp area.

## Layout

| Folder | What |
|---|---|
| `kelp/` | Shared code |
| `scripts/` | Steps 01 to 24 |
| `cluster/` | AICR setup and Slurm jobs |
| `tests/` | Tests |
| `hand_labels/` | Page for the NAIP check |
| `docs/` | The full record of each step |

All computation runs on the AICR cluster (`cluster/README.md`). Data and outputs are not in git.

Full record: [pipeline](docs/pipeline.md) · [Studio runs](docs/studio.md) · [Q2c](docs/q2c.md) ·
[Q1 and Q2b](docs/q1_q2b.md) · [hand labels](docs/hand_labels.md) · [other checks](docs/notes.md)

## Still to do

1. Finish the blind NAIP check, then run AICR job 3.
2. Decide whether to extend past 2024.
3. More independent checks: SBC LTER diver counts, Planet Dove maps.
4. Q3 proper: remove the seasonal cycle, test lags against SST.
5. After job 3: reorganize the code into a package.

<details>
<summary>Frozen files and their SHA-256</summary>

Each was recorded here before the data it governs was read.

| File | Frozen | SHA-256 |
|---|---|---|
| `prereg_Q2b_2025_2026.md` (shared before running) | 2026-11-05 | `4d4326915a3a6b0f3aca68a6e42dda42baf05745a6279015ea555a0ed87856c9` |
| `prereg_hand_labels_2024.md` | 2026-11-06 | `e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490` |
| `prereg_hand_labels_2024_amendment1.md` | 2026-11-06 | `8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c` |
| `prereg_hand_labels_2024_amendment2.md` | 2026-11-06 | `7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5` |
| hand-label `key.csv` (on AICR only, job 1682812) | 2026-11-06 | `b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94` |
| `hand_labels/labels_830c1342a72bfe59.csv` | | not yet |

Details of each step, including what the amendments change and why, are in [docs/](docs/).

</details>
