---
pretty_name: KelpCheck benchmark, kelp canopy on new coasts with two references
license: cc-by-4.0
size_categories:
- n<1K
task_categories:
- image-segmentation
tags:
- remote-sensing
- kelp
- sentinel-2
- naip
- label-noise
- santa-barbara-channel
---

# KelpCheck benchmark: kelp canopy on new coasts, with two references

Sentinel-2 windows of the Santa Barbara Channel coast with two sets of labels for floating giant kelp canopy. A model
trains on one stretch of coast and is tested on two others. The test maps are scored twice: against Kelpwatch, the
Landsat product the training labels come from, and against hand labels on NAIP aerial photos.

The point of the second reference is to see whether a lead measured against the training product is still there
against labels the model never learned from.

## Splits

| Split | Coast | Years | Windows |
|---|---|---|---|
| `train` | training coast, Point Conception to Gaviota | 2016 to 2024 | 304 |
| `val` | training coast, 5 other blocks | 2016 to 2024 | 44 |
| `test_same_coast` | training coast, 6 blocks kept for testing | 2016 to 2024 | 54 |
| `test_new_coasts` | middle and far coasts, Refugio to Ventura | 2020, 2022, 2024 | 318 |

A window is 128 by 128 pixels of 10 m and holds the labels of one 990 m block. Every cell is in exactly one window a
year. No block is in two splits.

## Files

| File | Shape and type | Content |
|---|---|---|
| `<split>_s2.npy` | (windows, 3, 12, 128, 128) uint16 | Sentinel-2 Level-2A, three 30-day periods from 1 April, oldest first. 0 is no data |
| `<split>_mask.npy` | (windows, 128, 128) uint8 | Kelpwatch: 1 kelp, 0 none, 255 ignored |
| `<split>_classes.npy` | (windows, 128, 128) uint8 | Kelpwatch: 0 none, 1 kelp, 2 canopy between 0 and 20%, 3 no value, 255 outside the block |
| `test_new_coasts_naip_mask.npy` | (318, 128, 128) uint8 | Hand labels: 1 kelp, 0 none, 255 ignored |
| `test_new_coasts_naip_classes.npy` | (318, 128, 128) uint8 | Hand labels: 0 none, 1 kelp, 2 Little kelp, 3 Can't tell, 255 outside a drawn cell |
| `test_new_coasts_last_year_classes.npy` | (318, 128, 128) uint8 | Kelpwatch one year earlier, a baseline map that needs no model |
| `windows.csv` | 720 rows | One row per window in file order: split, block, coast, year, place, image dates |
| `naip_cells.csv` | 500 rows | The hand-labeled cells with both references |
| `summary.json` | | Counts, checks and the band statistics of the train split |

The band order is B02, B03, B04, B08, B05, B06, B07, B8A, B11, B12, B01, B09.

```python
import numpy as np

x = np.load("test_new_coasts_s2.npy")          # (318, 3, 12, 128, 128)
kelpwatch = np.load("test_new_coasts_mask.npy")
hand = np.load("test_new_coasts_naip_mask.npy")
```

## The two references

**Kelpwatch.** Each 30 m cell has the mean canopy area of April to June from Landsat. A cell is kelp at 20% canopy or
more and none at zero. Cells in between are not scored. The 30 m cell is copied to its 10 m pixels.

**Hand labels.** 500 cells were drawn at random from the two test coasts in 2020, 2022 and 2024, without using any
map. One labeler marked the canopy in each cell on a NAIP photo (0.6 m), without seeing any map's call. 23 cells
already had a label from an earlier set and kept it.

| Hand label | Cells | Scored as |
|---|---|---|
| Kelp (canopy 20% or more) | 162 | kelp |
| No kelp (under 1%) | 227 | none |
| Little kelp | 80 | unclear |
| Can't tell | 31 | unclear |

Of 30 chips shown twice, 25 kept their class.

| Reference on the new coasts | Pixels scored | Kelp pixels | 990 m blocks |
|---|---|---|---|
| Kelpwatch | 276,506 | 51,772 | 106 |
| Hand labels, unclear cells ignored | 3,502 | 1,458 | 80 |

## How to score

The rules were written down before any score was read.

- **Metric:** mIoU over the two classes, on the pixels a reference scores.
- **Intervals:** resample whole 990 m blocks within each coast, 10,000 times, with both maps of a pair on the same
  blocks.
- **Unclear cells:** score three ways, with unclear cells ignored, counted as kelp and counted as none. Against the
  hand labels a difference is clear only if its interval leaves out zero on the same side all three ways.

## First scores

Frozen models with a linear head trained on `train`, three seeds, 40 m features. mIoU on `test_new_coasts`.

| Map | Kelpwatch | Hand labels |
|---|---|---|
| OlmoEarth v1.2 Tiny | 0.924 | 0.653 |
| OlmoEarth v1.2 Base | 0.918 | 0.658 |
| TerraFM Base | 0.908 | 0.661 |
| DOFA Base | 0.867 | 0.611 |
| ResNet-50 ImageNet | 0.701 | 0.535 |
| KD cutoff | 0.890 | 0.660 |
| NDVI cutoff | 0.852 | 0.674 |
| Last year's Kelpwatch | 0.603 | 0.483 |
| Kelpwatch itself | | 0.627 |

Against Kelpwatch, OlmoEarth Tiny, OlmoEarth Base and TerraFM beat the NDVI cutoff. Against the hand labels no model
does. The full tables and intervals are on the
[results page](https://github.com/2imi9/kelpcheck/blob/main/docs/random_test_sample.md).

## Limits

- **Few hand-labeled pixels.** 3,502 pixels in 80 blocks, so the intervals against the hand labels are wide.
- **One labeler.** No second person checked the labels. The repeat check covers 30 chips.
- **One place and one season.** One stretch of the California coast, April to June.
- **Different dates.** A NAIP photo is one day. Kelpwatch and the Sentinel-2 windows cover the quarter.
- **Where the cells come from.** Kelpwatch's own list of kelp habitat. The sample is random within that list.
- **Unclear cells.** 111 of the 500 cells are Little kelp or Can't tell.
- **Cell size.** A hand-labeled cell covers 8 to 10 Sentinel-2 pixels, and the cell edges fall inside pixels.

## Sources and licenses

- **Labels and tables:** CC BY 4.0.
- **Sentinel-2:** Level-2A images from the Microsoft Planetary Computer, cut into windows. Contains modified
  Copernicus Sentinel data 2016 to 2024. The Copernicus legal notice allows copying, changing and sharing the data,
  asks that the source be named, and gives no warranty.
- **Kelpwatch:** Bell, T.W., Cavanaugh, K.C., Siegel, D.A. (2026). SBC LTER: Time series of quarterly NetCDF files of
  kelp biomass in the canopy from Landsat 5, 7 and 8, since 1984 (ongoing), ver 35. Environmental Data Initiative.
  https://doi.org/10.6073/pasta/199e039caf48cfd56b4504a67de83b86. CC BY 4.0. The masks here are made from it.
- **NAIP:** The hand labels were made by eye on National Agriculture Imagery Program (NAIP) photos from the USDA
  Aerial Photography Field Office, read through the Microsoft Planetary Computer. The photos are not in this dataset.
  Their metadata sets no limit on use and asks for credit in products made from them.
- **Code:** https://github.com/2imi9/kelpcheck
