# Foundation models on a random sample, scored against two references

Four frozen geospatial foundation models and a control were trained on Kelpwatch labels and compared with a one-number
NDVI cutoff on two coasts they never saw.

- **Against Kelpwatch, three of the four beat NDVI.** The leads are 0.056 to 0.072 in mIoU.
- **Against hand labels on NAIP photos, none does.** Three show no clear difference from NDVI. For the fourth, NDVI is
  better.
- **So the lead depends on the reference.** On the same pixels, all four do clearly worse relative to NDVI against the
  hand labels than against Kelpwatch.

With coarser features the last point holds for three of the four models. Every other table is on the
[full tables page](random_test_sample_details.md).

The [sample](../protocols/hand_labels/plan_random_test_sample.md) (ccafd6f) and the
[comparison rules](../protocols/hand_labels/plan_random_test_sample_comparisons.md) (afefcc2) were committed before any
score was read. The [models plan](../protocols/hand_labels/plan_random_test_sample_models.md) (171c186) was committed
before any of these models was run, but after the baselines and the earlier fine-tuned maps were scored.

## The data

The sample is 500 cells of 30 m, drawn at random from the middle and far coasts in 2020, 2022 and 2024. One labeler
marked each on a NAIP photo, without seeing any map.

| Hand label | Cells | Scored as |
|---|---|---|
| Kelp (canopy 20% or more) | 162 | kelp |
| No kelp (under 1%) | 227 | none |
| Little kelp | 80 | unclear |
| Can't tell | 31 | unclear |

Of 30 chips shown twice, 25 kept their class. The plan needed 24.

Maps are scored on 10 m pixels:

| Reference | Pixels | Kelp pixels | 990 m blocks |
|---|---|---|---|
| Kelpwatch | 276,506 | 51,772 | 106 |
| Hand labels, unclear cells ignored | 3,502 | 1,458 | 80 |
| Both, only pixels clear in each | 3,142 | 747 in Kelpwatch, 1,125 by hand | 78 |

Pixels where Kelpwatch shows some canopy but under 20% are not scored against Kelpwatch.

## The maps

- **Foundation models:** OlmoEarth v1.2 Tiny and Base, DOFA Base and TerraFM Base. The control is a ResNet-50 trained on
  ImageNet. All are frozen. Only a linear head is trained, on 304 Kelpwatch windows from another stretch of coast, with
  three seeds. The tool is torchgeo's geo-eval-harness (commit f0e5c09).
- **Main setting:** 40 m features for every model. The second setting is each model's preset size, 80 to 91 m.
- **Baselines:** one cutoff each on NDVI and on KD, the kelp difference index, set on the training coast. Last year's
  Kelpwatch map is a third.

## Scores on the new coasts

mIoU, the mean over seeds. Higher is better.

| Map | Kelpwatch | Hand labels | Share of hand-labeled kelp found |
|---|---|---|---|
| OlmoEarth v1.2 Tiny | 0.924 | 0.653 | 55% |
| OlmoEarth v1.2 Base | 0.918 | 0.658 | 56% |
| TerraFM Base | 0.908 | 0.661 | 56% |
| DOFA Base | 0.867 | 0.611 | 50% |
| ResNet-50 ImageNet | 0.701 | 0.535 | 39% |
| KD cutoff | 0.890 | 0.660 | 56% |
| NDVI cutoff | 0.852 | 0.674 | 58% |
| Last year's Kelpwatch | 0.603 | 0.483 | 32% |
| Kelpwatch itself | | 0.627 | 51% |

The four foundation models and both cutoffs call little kelp that the hand labels do not show. With unclear cells
ignored, 97 to 100% of the kelp they call is kelp by hand. If unclear cells count as none, it is 91 to 95%. But they
miss 42 to 50% of the kelp marked by hand. Kelpwatch, their training reference, misses a similar share (49%).

In the row "Kelpwatch itself", cells where Kelpwatch shows canopy between 0 and 20% count as none.

## Lead over NDVI

Difference in mIoU, with the 95% interval from resampling whole 990 m blocks. Bold marks a clear difference. Against
the hand labels, a difference is clear only if the interval leaves out zero on the same side whether unclear cells are
ignored, counted as kelp or counted as none.

| Model, 40 m | Against Kelpwatch | Against the hand labels |
|---|---|---|
| OlmoEarth v1.2 Tiny | **+0.072** (0.054 to 0.096) | -0.021 (-0.049 to 0.003) |
| OlmoEarth v1.2 Base | **+0.066** (0.044 to 0.094) | -0.016 (-0.049 to 0.011) |
| TerraFM Base | **+0.056** (0.036 to 0.084) | -0.013 (-0.044 to 0.015) |
| DOFA Base | +0.015 (-0.012 to 0.051) | **-0.063** (-0.092 to -0.034) |
| ResNet-50 ImageNet | **-0.151** (-0.199 to -0.090) | **-0.139** (-0.204 to -0.060) |

## Does the lead depend on the reference?

A clear lead on one reference and none on the other does not prove that the two leads differ. So the change is tested
directly, on the 3,142 pixels clear in both references. The change is the first lead minus the second.

| Model, 40 m | Lead, Kelpwatch | Lead, hand labels | Change |
|---|---|---|---|
| OlmoEarth v1.2 Tiny | +0.039 | -0.019 | **+0.058** (0.025 to 0.102) |
| OlmoEarth v1.2 Base | +0.055 | -0.013 | **+0.068** (0.030 to 0.119) |
| TerraFM Base | +0.054 | -0.008 | **+0.062** (0.026 to 0.115) |
| DOFA Base | +0.002 | -0.059 | **+0.061** (0.021 to 0.115) |
| ResNet-50 ImageNet | -0.174 | -0.158 | -0.016 (-0.059 to 0.037) |

One possible reason is that the models learn Kelpwatch's own errors along with the kelp. This run does not test that.

## Limits

- "No clear difference" does not mean equal. The hand labels cover 80 blocks, so a small difference can go unseen.
- A frozen model with a linear head is not the best each model can do.
- One labeler marked the cells, and knew the design and the earlier results. Each photo shows one day, and the models
  read images from three months.
- The cells come from Kelpwatch's own list of kelp habitat, on two coasts of one channel. The sample is random within
  that list, not over the whole coast.
- 111 of the 500 cells are unclear and left out of the main reading. That hides mistakes on thin canopy.
- The NDVI cutoff was itself set against Kelpwatch.

More limits of the method, the code and the output folders are on the
[full tables page](random_test_sample_details.md#more-limits).

