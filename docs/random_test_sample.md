# Foundation models on a random sample, scored against two references

Four frozen geospatial foundation models and a control were trained on Kelpwatch labels and compared with a one-number
NDVI cutoff on two coasts they never saw.

- **Against Kelpwatch, three of the four beat NDVI.** The leads are 0.056 to 0.072 in mIoU.
- **Against hand labels on NAIP photos, none does.** Three show no clear difference from NDVI. For the fourth, NDVI is
  better.
- **So the lead depends on the reference.** On the same pixels, all four do clearly worse relative to NDVI against the
  hand labels than against Kelpwatch.

With coarser features the last point holds for three of the four models.

The [sample](../protocols/hand_labels/plan_random_test_sample.md) (ccafd6f) and the
[comparison rules](../protocols/hand_labels/plan_random_test_sample_comparisons.md) (afefcc2) were committed before any
score was read. The [models plan](../protocols/hand_labels/plan_random_test_sample_models.md) (171c186) was committed
before any of these models was run, but after the baselines and the earlier fine-tuned maps were scored.

## The data

The sample is 500 cells of 30 m, drawn at random from the middle and far coasts in 2020, 2022 and 2024. One labeler
marked each on a NAIP photo, without seeing any map. 23 of the cells already had a label from an earlier set and kept
it, as the plan says.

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

Pixels where Kelpwatch shows some canopy but under 20% are not scored against Kelpwatch. A hand-labeled cell holds 9
pixels (496 cells), 8 (2 cells) or 10 (2 cells).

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

In the row "Kelpwatch itself", cells where Kelpwatch shows canopy between 0 and 20% count as none. Without those cells
(3,142 pixels), Kelpwatch scores 0.753 against the hand labels and finds 66% of the hand-labeled kelp. On the same
pixels NDVI scores 0.733 and the four foundation models 0.673 to 0.725. No interval was planned for these.

Last year's map is scored on 276,452 Kelpwatch pixels, not 276,506. The other 54 had no value the year before.

The plans also name a model trained on labels made from NAIP, to be scored on 2024 only. No such model has been
trained, so none is scored here.

<details>
<summary>Seed range, kelp F1 and the plain baselines</summary>

mIoU with the lowest and highest seed, and the F1 of the kelp class. Unclear cells are ignored.

| Map | Kelpwatch, mIoU | Kelp F1 | Hand labels, mIoU | Kelp F1 |
|---|---|---|---|---|
| OlmoEarth v1.2 Tiny | 0.924 (0.917 to 0.927) | 0.934 | 0.653 (0.643 to 0.659) | 0.711 |
| OlmoEarth v1.2 Base | 0.918 (0.915 to 0.920) | 0.929 | 0.658 (0.653 to 0.663) | 0.715 |
| TerraFM Base | 0.908 (0.902 to 0.914) | 0.920 | 0.661 (0.658 to 0.666) | 0.720 |
| DOFA Base | 0.867 (0.857 to 0.878) | 0.879 | 0.611 (0.590 to 0.631) | 0.659 |
| ResNet-50 ImageNet | 0.701 (0.644 to 0.738) | 0.678 | 0.535 (0.476 to 0.579) | 0.549 |
| KD cutoff | 0.890 | 0.904 | 0.660 | 0.717 |
| NDVI cutoff | 0.852 | 0.867 | 0.674 | 0.735 |
| Last year's Kelpwatch | 0.603 | 0.530 | 0.483 | 0.473 |
| Every pixel none | 0.406 | 0.000 | 0.292 | 0.000 |
| Every pixel kelp | 0.094 | 0.315 | 0.208 | 0.588 |

Kelp F1 against the hand labels under the other two readings of unclear cells:

| Map | Unclear as kelp | Unclear as none |
|---|---|---|
| OlmoEarth v1.2 Tiny | 0.518 | 0.695 |
| OlmoEarth v1.2 Base | 0.526 | 0.696 |
| TerraFM Base | 0.524 | 0.704 |
| DOFA Base | 0.480 | 0.644 |
| ResNet-50 ImageNet | 0.420 | 0.524 |
| KD cutoff | 0.518 | 0.704 |
| NDVI cutoff | 0.539 | 0.717 |
| Last year's Kelpwatch | 0.359 | 0.454 |
| Kelpwatch itself | 0.479 | 0.669 |

Kelpwatch itself has kelp F1 0.678 with unclear cells ignored. Its mIoU is 0.432 with unclear cells as kelp and 0.653
with unclear cells as none.

The models at their preset feature size, unclear cells ignored:

| Model, 80 to 91 m | Kelpwatch, mIoU | Kelp F1 | Hand labels, mIoU | Kelp F1 |
|---|---|---|---|---|
| OlmoEarth v1.2 Tiny | 0.896 (0.887 to 0.901) | 0.908 | 0.649 (0.620 to 0.669) | 0.704 |
| OlmoEarth v1.2 Base | 0.893 (0.889 to 0.895) | 0.906 | 0.661 (0.650 to 0.679) | 0.718 |
| TerraFM Base | 0.849 (0.844 to 0.858) | 0.865 | 0.698 (0.689 to 0.711) | 0.762 |
| DOFA Base | 0.831 (0.820 to 0.837) | 0.841 | 0.583 (0.568 to 0.598) | 0.620 |

No resample had to be drawn again in any comparison.

</details>

<details>
<summary>Kelp precision and recall three ways, and the class averages</summary>

Precision and recall of the kelp class against the hand labels, as fractions. Each cell gives three values: unclear
cells ignored, counted as kelp, counted as none.

| Map | Precision | Recall |
|---|---|---|
| OlmoEarth v1.2 Tiny | 0.988, 0.989, 0.928 | 0.555, 0.351, 0.555 |
| OlmoEarth v1.2 Base | 0.995, 0.995, 0.922 | 0.559, 0.358, 0.559 |
| TerraFM Base | 0.993, 0.994, 0.934 | 0.564, 0.356, 0.564 |
| DOFA Base | 0.974, 0.976, 0.908 | 0.499, 0.318, 0.499 |
| ResNet-50 ImageNet | 0.959, 0.965, 0.821 | 0.388, 0.270, 0.388 |
| OlmoEarth v1.2 Tiny, preset size | 0.998, 0.999, 0.926 | 0.544, 0.348, 0.544 |
| OlmoEarth v1.2 Base, preset size | 0.995, 0.996, 0.902 | 0.562, 0.369, 0.562 |
| TerraFM Base, preset size | 0.982, 0.984, 0.896 | 0.622, 0.405, 0.622 |
| DOFA Base, preset size | 0.989, 0.990, 0.932 | 0.452, 0.285, 0.452 |
| KD cutoff | 0.996, 0.997, 0.947 | 0.560, 0.350, 0.560 |
| NDVI cutoff | 0.991, 0.991, 0.928 | 0.584, 0.370, 0.584 |
| Last year's Kelpwatch | 0.897, 0.910, 0.776 | 0.321, 0.224, 0.321 |
| Kelpwatch itself | 1.000, 1.000, 0.965 | 0.512, 0.315, 0.512 |

F1, precision and recall averaged over the two classes, in that order. Unclear cells are ignored.

| Map, 40 m | Against Kelpwatch | Against the hand labels |
|---|---|---|
| OlmoEarth v1.2 Tiny | 0.960, 0.964, 0.956 | 0.786, 0.873, 0.775 |
| OlmoEarth v1.2 Base | 0.956, 0.958, 0.955 | 0.789, 0.877, 0.778 |
| TerraFM Base | 0.951, 0.954, 0.948 | 0.792, 0.878, 0.781 |
| DOFA Base | 0.927, 0.944, 0.911 | 0.752, 0.855, 0.745 |
| ResNet-50 ImageNet | 0.809, 0.865, 0.778 | 0.682, 0.827, 0.688 |
| KD cutoff | 0.941, 0.941, 0.941 | 0.791, 0.879, 0.779 |
| NDVI cutoff | 0.918, 0.911, 0.925 | 0.802, 0.881, 0.790 |
| Last year's Kelpwatch | 0.723, 0.788, 0.693 | 0.632, 0.782, 0.647 |

</details>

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

<details>
<summary>At the preset feature size</summary>

| Model, 80 to 91 m | Lead over NDVI, Kelpwatch | Lead over NDVI, hand labels | Change on shared pixels |
|---|---|---|---|
| OlmoEarth v1.2 Tiny | **+0.044** (0.025 to 0.064) | -0.025 (-0.054 to -0.002) | **+0.056** (0.024 to 0.096) |
| OlmoEarth v1.2 Base | **+0.041** (0.020 to 0.066) | -0.014 (-0.046 to 0.015) | **+0.071** (0.034 to 0.123) |
| TerraFM Base | -0.003 (-0.029 to 0.022) | +0.024 (-0.017 to 0.061) | +0.020 (-0.026 to 0.072) |
| DOFA Base | -0.021 (-0.048 to 0.012) | **-0.091** (-0.122 to -0.057) | **+0.047** (0.007 to 0.094) |

OlmoEarth Tiny's interval against the hand labels leaves out zero when unclear cells are ignored, but not when they
count as kelp (-0.035 to 0.007). By the rule that is no clear difference.

TerraFM Base is the exception. At this size it no longer leads NDVI against Kelpwatch, and its change is not clear.

</details>

<details>
<summary>Against last year's map, and OlmoEarth Tiny against the other models</summary>

**Last year's Kelpwatch.** Against Kelpwatch, all nine model maps are better. Against the hand labels, seven are. The
ResNet-50 and DOFA at its preset size show no clear difference.

| Map minus last year's map, 40 m | Against Kelpwatch | Against the hand labels |
|---|---|---|
| OlmoEarth v1.2 Tiny | **+0.320** (0.283 to 0.355) | **+0.171** (0.101 to 0.223) |
| OlmoEarth v1.2 Base | **+0.314** (0.277 to 0.349) | **+0.175** (0.098 to 0.235) |
| TerraFM Base | **+0.305** (0.268 to 0.339) | **+0.179** (0.105 to 0.236) |
| DOFA Base | **+0.264** (0.230 to 0.297) | **+0.128** (0.068 to 0.175) |
| ResNet-50 ImageNet | **+0.098** (0.052 to 0.154) | +0.052 (0.004 to 0.112) |

The ResNet-50's interval includes zero when unclear cells count as none (-0.001 to 0.095).

| Map minus last year's map, preset size | Against Kelpwatch | Against the hand labels |
|---|---|---|
| OlmoEarth v1.2 Tiny | **+0.292** (0.250 to 0.329) | **+0.166** (0.094 to 0.221) |
| OlmoEarth v1.2 Base | **+0.290** (0.249 to 0.324) | **+0.178** (0.102 to 0.236) |
| TerraFM Base | **+0.246** (0.195 to 0.288) | **+0.216** (0.135 to 0.277) |
| DOFA Base | **+0.228** (0.191 to 0.259) | +0.100 (0.024 to 0.161) |

DOFA's interval includes zero when unclear cells count as kelp (-0.001 to 0.093).

**OlmoEarth v1.2 Tiny minus another model, 40 m:**

| Other model | Against Kelpwatch | Against the hand labels |
|---|---|---|
| OlmoEarth v1.2 Base | +0.006 (-0.003 to 0.016) | -0.005 (-0.023 to 0.010) |
| TerraFM Base | **+0.016** (0.008 to 0.025) | -0.008 (-0.024 to 0.005) |
| DOFA Base | **+0.057** (0.037 to 0.078) | **+0.042** (0.019 to 0.062) |
| ResNet-50 ImageNet | **+0.223** (0.175 to 0.262) | +0.118 (0.032 to 0.186) |

The last line is not a clear difference, because the interval includes zero when unclear cells count as kelp (-0.001 to
0.109).

</details>

<details>
<summary>The earlier OlmoEarth Tiny maps, fine-tuned</summary>

Five OlmoEarth v1.2 Tiny maps from the earlier runs, whose encoder was fine-tuned, were scored first by the same rules.
They too lead NDVI clearly against Kelpwatch and not against the hand labels. Their change of reference was not tested,
so this does not show that the two leads differ.

| Difference in mIoU | Against Kelpwatch | Against the hand labels |
|---|---|---|
| Fine-tuned Tiny minus NDVI | **+0.073** (0.051 to 0.103) | +0.001 (-0.032 to 0.030) |
| Fine-tuned Tiny minus KD | **+0.034** (0.020 to 0.052) | +0.015 (-0.010 to 0.042) |
| Fine-tuned Tiny minus last year's map | **+0.321** (0.284 to 0.357) | **+0.192** (0.115 to 0.258) |
| NDVI minus last year's map | **+0.249** (0.195 to 0.292) | **+0.192** (0.128 to 0.242) |

Their mIoU is 0.925 against Kelpwatch (seeds 0.920 to 0.929, kelp F1 0.935) and 0.675 against the hand labels (0.665
to 0.689, kelp F1 0.736).

</details>

<details>
<summary>On the training coast, in the six blocks kept for testing</summary>

Scored against Kelpwatch only, on 153,398 pixels from 2016 to 2024. No comparison was planned here.

| Map | mIoU, 40 m | mIoU, preset size |
|---|---|---|
| OlmoEarth v1.2 Tiny | 0.931 | 0.902 |
| OlmoEarth v1.2 Base | 0.944 | 0.912 |
| TerraFM Base | 0.943 | 0.882 |
| DOFA Base | 0.927 | 0.895 |
| ResNet-50 ImageNet | 0.861 | |
| KD cutoff | 0.855 | |
| NDVI cutoff | 0.780 | |

</details>

<details>
<summary>A check with the scoring tool's own command</summary>

The scores above come from our own script, which calls the tool's parts and saves every prediction. As a check, the
tool's own command (`geo-eval-harness run`) was run on the same data with the same settings. Its mean mIoU over three
seeds is given first, ours second. This check was not in the plans. It was added after the scores above were read.

| Run | Training coast | New coasts, Kelpwatch | New coasts, hand labels |
|---|---|---|---|
| OlmoEarth v1.2 Tiny, 40 m | 0.937, 0.931 | 0.921, 0.924 | 0.646, 0.653 |
| OlmoEarth v1.2 Base, 40 m | 0.941, 0.944 | 0.924, 0.918 | 0.656, 0.658 |
| DOFA Base, 40 m | 0.926, 0.927 | 0.849, 0.867 | 0.576, 0.611 |
| ResNet-50 ImageNet, 40 m | 0.861, 0.861 | 0.668, 0.701 | 0.516, 0.535 |
| OlmoEarth v1.2 Tiny, preset size | 0.899, 0.902 | 0.895, 0.896 | 0.647, 0.649 |
| OlmoEarth v1.2 Base, preset size | 0.908, 0.912 | 0.886, 0.893 | 0.652, 0.661 |
| DOFA Base, preset size | 0.892, 0.895 | 0.826, 0.831 | 0.579, 0.583 |
| TerraFM Base, preset size | 0.882, 0.882 | 0.844, 0.849 | 0.700, 0.698 |

- Twenty of the 24 pairs differ by less than 0.01. The largest gaps are for DOFA Base at 40 m and the ResNet-50, whose
  seeds also vary most against Kelpwatch.
- The pattern is the same. By the command's scores, OlmoEarth Tiny and Base lead NDVI against Kelpwatch (+0.069 and
  +0.072) and not against the hand labels (-0.029 and -0.018). These are plain differences with no interval.
- The two runs do not train the same heads, so this shows that the mean scores agree, not that each pixel does.
- The command cannot try several learning rates with this head, so each seed used the rate our run kept. It also cannot
  run TerraFM at 40 m.

</details>

## Limits

- "No clear difference" does not mean equal. The hand labels cover 80 blocks, so a small difference can go unseen.
- A frozen model with a linear head is not the best each model can do.
- OlmoEarth Tiny kept the highest learning rate tried (0.01) for all three seeds at 40 m, and six other seeds kept it
  too. A higher one might have done slightly better.
- The models run made 22 comparisons and nine tests of the change, and the baselines run four comparisons. No interval
  is corrected for that.
- One labeler marked the cells, and knew the design and the earlier results. Each photo shows one day, and the models
  read images from three months.
- The cells come from Kelpwatch's own list of kelp habitat, on two coasts of one channel. The sample is random within
  that list, not over the whole coast.
- 111 of the 500 cells are unclear and left out of the main reading. That hides mistakes on thin canopy.
- The NDVI cutoff was itself set against Kelpwatch.
- The intervals resample blocks as if neighbours were unrelated, and are approximate. The seeds show the spread from
  training the head, not from the choice of training data.
- The tool gives OlmoEarth one fixed date, 15 June, for all three images.
- DOFA and TerraFM were fed enlarged windows at 40 m, which are smoother than the images they were trained on.

## Files

| Step | Code | Output in `aicr_results/` |
|---|---|---|
| Package the windows and masks | `kelp/benchmark.py`, job 2226933 | `2026-12-17_benchmark_baselines/kelp_benchmark/` |
| Score the baselines and the fine-tuned maps | `kelp/benchmark_score.py`, job 2242391 | `2026-12-17_benchmark_baselines/kelp_benchmark_scores/` |
| Train the heads and save the predictions | `cluster/benchmark_models.py`, job 2243089 (6 min 39 s on one GPU) | `2026-12-17_benchmark_models/kelp_benchmark_predictions/` |
| Score the models | `kelp/benchmark_model_score.py`, job 2243090 | `2026-12-17_benchmark_models/kelp_benchmark_model_scores/` |
| Check with the tool's own command | `cluster/slurm/benchmark_harness_check.sbatch`, job 2247818 (14 min on one GPU) | `2026-12-18_benchmark_harness_check/` |

The label files are `hand_labels/naip2024_test/`, `naip2022_test/` and `naip2020_test/`.
