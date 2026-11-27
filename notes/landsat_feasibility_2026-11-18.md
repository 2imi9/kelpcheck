# Landsat 8/9 input: is it feasible? (research note, 2026-11-18)

Background for README "Still to do" item 8. Web and source reading only: nothing was run, submitted or changed.

## Short answer

Feasible in our own pipeline on AICR, not yet shown in Studio, and of limited value as evidence. The model we use
(OlmoEarth v1.2 Tiny) was pretrained on Landsat, but on the Level-1 band set, which our no-credential data source does
not provide; and Kelpwatch is built from Landsat surface reflectance, so a Landsat-input model would agree with its
labels almost by construction. The main use would be Q3: extending the maps back to 2013 to cover the 2014 to 2016
heatwave.

## What was checked

**The model accepts Landsat.** OlmoEarth v1.2 Tiny, the encoder of our base local runs (`cluster/model_tiny.yaml`:
`OLMOEARTH_V1_2_TINY`), lists `landsat` among its modalities
([config](https://huggingface.co/allenai/OlmoEarth-v1_2-Tiny/raw/main/config.json)). Its band sets are B8 (stored at
10 m) and B1 to B7, B9, B10, B11 (stored at 20 m), with normalization statistics on the raw 16-bit scale
([constants.py](https://raw.githubusercontent.com/allenai/olmoearth_pretrain/main/olmoearth_pretrain/data/constants.py),
[computed.json](https://raw.githubusercontent.com/allenai/olmoearth_pretrain/main/olmoearth_pretrain/data/norm_configs/computed.json)).
B8 (panchromatic), B9 (cirrus) and B11 (thermal) exist only in Level-1 products, so pretraining most likely used
Level-1; the source does not say so outright. OlmoEarth's docs describe the fine-tuning modality as
`landsat_8_9_c2_l1` (Collection 2 Level-1), as the inferenceX session found in docs.olmoearth.allenai.org.

**Data sources in rslearn 0.1.19** ([data_sources](https://github.com/allenai/rslearn/tree/v0.1.19/rslearn/data_sources)):

| Source | Product | Needs |
|---|---|---|
| `planetary_computer.LandsatC2L2` | Collection 2 Level-2, Landsat 8/9; B1 to B7 and B10 only (asking for B8, B9 or B11 raises an error) | nothing beyond Planetary Computer signing, as now |
| `aws_landsat.LandsatOliTirs` | Collection 2 Level-1, Landsat 8/9, all bands | AWS credentials; the `usgs-landsat` bucket is requester-pays (we pay egress) |
| `usgs_landsat.LandsatOliTirs` | Collection 2 Level-1 via the USGS M2M API | a USGS EROS account and token |
| `gcp_landsat.Landsat` | Level-1 and Level-2, Landsat 1 to 9 | a GCP billing project (requester-pays) |

So matching the pretraining product means an account or billing that only the owner can set up. The free Level-2
route feeds surface reflectance, without three of the model's eleven bands, into a model pretrained on Level-1; how
much fine-tuning absorbs that is not known.

**Kelpwatch's own input.** Landsat 4, 5, 7 and 8 surface reflectance at 30 m; a decision tree on six bands classes
kelp, water, cloud and land, and MESMA on blue, green, red and NIR gives the canopy fraction, averaged by quarter
([Bell et al. 2023 preprint](https://www.biorxiv.org/content/10.1101/2022.07.04.498739v1.full);
[Bell et al. 2020](https://www.sciencedirect.com/science/article/pii/S0034425720306167)). Whether the current
release uses Collection 2 was not verified (EDI's metadata did not load).

**Scenes over the study area** (Planetary Computer `landsat-c2-l2`, Landsat 8, April to June, bbox -120.5, 34.2,
-119.25, 34.5; WRS-2 paths 41 to 43, rows 36 and 37):

| Quarter | Scenes | Under 20% cloud |
|---|---|---|
| 2013 Q2 | 16 | 9 |
| 2014 Q2 | 19 | 8 |
| 2015 Q2 | 23 | 12 |
| 2016 Q2 | 24 | 10 |

The clear scenes are split over three or four path/rows with different dates, so any one place sees only a few per
quarter. Landsat 9 starts in late 2021; Landsat 7 (striped after 2003) was not counted.

## What it would mean for the project

- **Q3 is the real use.** Sentinel-2 maps start in 2015 to 2017; Landsat 8 maps from 2013 would cover the heatwave.
- **Not evidence beyond Kelpwatch.** For 2013 to 2016, a Landsat-input model and Kelpwatch read the same sensor and
  nearly the same bands. Agreement would show the emulation works, not that either is right.
- **Effort.** A new rslearn layer and data config, a choice between the free Level-2 route (missing bands) and a
  Level-1 route (account or billing), new windows for 2013 to 2016, and new training and prediction jobs on AICR,
  each needing approval.
- **Studio.** Its docs list Landsat 8/9, but whether the model wizard lets you tick it today was not checked; the
  olmoearth-agent skill still calls it not selectable.
- **Open.** Whether a public OlmoEarth v1.3 Tiny exists (only v1.3 Base is on Hugging Face); not needed, since our
  runs use v1.2 Tiny.
