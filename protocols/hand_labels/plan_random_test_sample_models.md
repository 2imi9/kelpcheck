# Foundation models on the random test sample (2026-12-17)

Adds to [`plan_random_test_sample_comparisons.md`](plan_random_test_sample_comparisons.md) (commit afefcc2) and changes
nothing in it. The git commit that adds this file freezes it, before any model below has been run on this data.

Known when written: the scores of the baselines and of earlier OlmoEarth Tiny maps, which were fine-tuned. Against
Kelpwatch those maps beat the NDVI cutoff on the new coasts (mIoU difference +0.073, 0.051 to 0.103). Against the hand
labels there was no clear difference (+0.001, -0.032 to 0.030).

## Question

A foundation model is trained on Kelpwatch labels. Does its lead over NDVI depend on which reference scores it, and is
that so for models from other groups too?

## Models

| Model | Preset in the scoring tool |
|---|---|
| OlmoEarth v1.2 Tiny | `olmoearth_v1_2_tiny` |
| OlmoEarth v1.2 Base | `olmoearth_v1_2_base` |
| DOFA Base | `torchgeo/dofa_base` |
| TerraFM Base | `terrafm/base_s2` |
| ResNet-50 trained on ImageNet, as a control | `timm/resnet50` |

All five get the same 12 Sentinel-2 bands and the same three dates. The tool reads each date alone and averages the
features, from the four layers its preset names. OlmoEarth scales the bands its own way. The other three get each band
scaled by its mean and spread over the training windows, the tool's default.

## Training

- The model is frozen. Only the tool's `linear` head is trained, on the 304 training windows, against Kelpwatch.
- 50 epochs, batches of 16, the tool's optimizer and cosine schedule.
- Four learning rates: 0.0003, 0.001, 0.003, 0.01. The rate and the epoch with the best mIoU on the 44 validation
  windows are kept. Of equal scores the lower rate and the earlier epoch win.
- Seeds 0, 1 and 2. They change the head's start and the order of the batches, not the frozen model.
- A pixel is kelp where P(kelp) is over 0.5.

## Two feature sizes

- **Main: 40 m.** The finest feature grid is 32 by 32 for every model, so none sees the coast in more detail. OlmoEarth
  uses patch size 4. DOFA and TerraFM get the window enlarged to 512 pixels. ResNet-50's first layer is 40 m already.
- **Second: the preset's own size**, 80 to 91 m. OlmoEarth uses patch size 8. DOFA and TerraFM get 224 pixels.
  ResNet-50 has no second run.

The main run answers the question. The second shows whether the answer depends on the feature size.

## Scoring

The frozen rules apply: the same pixels for both maps, 990 m blocks, three readings of the unclear cells. The baselines
are computed as before. Every pixel has a model value here, so a few more pixels are scored than in the first table.

Pairs, 22 in all:

- Every model, at both sizes, against last year's map and against NDVI (18).
- At 40 m, OlmoEarth Tiny against each of the other four (4).

**Change of reference.** For each model, its lead over NDVI against Kelpwatch minus its lead against the hand labels, on
the pixels clear in both. The interval resamples the same blocks for both leads. The lead depends on the reference if
the interval leaves out zero. This is needed because a clear lead on one reference and none on the other does not by
itself show that the two leads differ.

All results are reported, whichever way they fall.

## Limits

- A frozen model with a small head is not the best each model can do. The earlier OlmoEarth maps were fine-tuned.
- The tool gives OlmoEarth one fixed date, 15 June, for all images.
- Enlarging the window feeds DOFA and TerraFM images smoother than those they were trained on.
