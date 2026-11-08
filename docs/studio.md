# Studio runs

Uploads to OlmoEarth Studio, its settings, the models it trained, how they were scored, and the questions for Ai2.
Moved from the README as written.

## Files to upload to Studio

`studio_upload/` holds the labels in the same layout as OlmoEarth's sample files
(`task_name`, `observation_time`, then label fields).

| File | What | Size |
|---|---|---|
| `studio_upload/kelp_labels_Q2.geojson` | **Use this now.** April to June labels only, 2016 to 2024 (1,056 MultiPolygons) | 2.8 MB |
| `studio_upload/kelp_labels_Q2.csv` | Same Q2 labels as points at 30 m cell centers (109,470 rows) | 10.8 MB |
| `studio_upload/kelp_labels.geojson` | All four quarters (3,773 MultiPolygons), for one model per quarter later | 10.3 MB |
| `studio_upload/kelp_labels.csv` | All four quarters as points (441,435 rows) | 43.4 MB |
| `studio_upload/prediction_area.geojson` | **Area for "Run model"** (one MultiPolygon; Studio rejects several features). `prediction_areas_by_stretch.geojson` has the stretches separately: west (train coast, 81 km²), middle (test coast, 88 km²), east (far test, 127 km²). Every habitat cell is inside | 9 kB |

Fields: `task_name` (block and quarter), `observation_time` (first day of the quarter, noon UTC),
`observation_end_time` (last day, noon UTC), `kelp` (category: present, absent), `kelp_value`
(number: 1 or 0), `oe_split` (train, val, test). All files hold train, val and test_unseen labels.

**Why one quarter per model.** Studio's "state" mode pairs every label with one fixed calendar window, and
the label's date only picks the year. A model trained on all four quarters would see the same imagery
with conflicting labels (absent in Q1, present in Q3). So each model uses one quarter. Q2 has by far the
most kelp in 2016 to 2024 (train 9,969 kelp cells in 132 tasks, val 1,312, test 11,513).
Noon UTC times: midnight UTC on 1 January is still 31 December in California, and Studio's preview then
showed the wrong year.

Rebuild with `.venv/bin/python scripts/06_export_studio_upload.py --quarter 2` (or leave out `--quarter`).

## How much data goes into Studio

Studio takes CSV (points only) or GeoJSON (points or polygons). Our labels are 30 m squares, so GeoJSON.
The docs and the public API give no upload limit. One polygon per cell and quarter would be about 441,000
features, so each feature is instead one class in one block in one quarter (a MultiPolygon of 30 m squares).
The base file is **3,773 features in 2,911 tasks, 10.6 MB**, and still carries all 441,000 labeled
cell-quarters. For scale, the docs report crop mapping at F1 0.79 with 1,000 labels and 0.92 with 3,000,
and mangroves at 0.969 with 10,000 vs 0.981 with 100,000. Our 1,220 training tasks sit in that range,
with far more labeled pixels per task. Spread across coast and seasons matters more than raw volume.

If Studio struggles, cut in this order: drop about two thirds of the all-absent training tasks (also fixes
class balance), then keep only Q2 and Q3 (the canopy season).

## Studio upload settings

Import: time range with start `observation_time` and end `observation_end_time`; `kelp` as Category,
`kelp_value` as Number, `oe_split` as Category (Studio marks it as the split field), `task_name` as
freeform text.

Model wizard, first run:

| Step | Setting | Why |
|---|---|---|
| Model | Fine-tuned model, Sentinel-2 only, **Tiny** | Ai2 advises starting small; Base once the setup works. Landsat stays off because Kelpwatch is made from Landsat |
| Training data | Label `kelp`, **Pixel based**; train only on the Q2 dataset | Full kelp map; other quarters would get the wrong season |
| Split | **Use a metadata field: `oe_split`** (not Spatial) | Spatial would put about 75% of the test coast into training |
| Spatial context | **Large (1280 m), patch size 4**, overlap auto | Each task spans up to ~1 km; 40 m tokens for 50 to 500 m wide beds |
| Temporal context | **A state, April to June (3 months)**, one image every 30 days | Matches the quarterly Kelpwatch average |

OlmoEarth v1.3 (October 2026) is the current release. It is Base only and embeddings-focused, but Ai2
says it fine-tunes well too. The Nano vs Base comparison would need v1.2 Nano.

## Models trained

| Name | Built | Encoder | Setup | Checkpoint |
|---|---|---|---|---|
| Santa Barbara Kelp Q2 Tiny 1280m p4 | 2026-10-27 | OlmoEarth **Tiny v1.2** (Studio's model page) | Per-pixel classification on `kelp`, Q2 file, split by `oe_split`, Sentinel-2, April to June (3 x 30 days), 1280 m, patch 4, ~2 compute units | Lightning 2.5.1, `epoch=55-step=728` (13 steps per epoch), weights plus optimizer state, no config inside. 102 MB zip, kept outside the project |

Studio's test scores (Performance Evaluations tab, `oe_split=test`, i.e. the middle coast, 2016 to 2024 Q2):
kelp precision 96.3%, recall 87.2%, **F1 91.5%**; absent F1 97.0%; accuracy 95.6%.
Confusion matrix (10 m pixels): 123,439 kelp hit, 18,197 kelp missed, 4,713 false kelp, 369,465 no kelp hit.
Studio counts 515,814 test pixels where our labels cover 392,823 (43,647 cells x 9), so pixels in overlapping
windows are counted about 1.3 times. `scripts/08_score_predictions.py` scores each 30 m cell once, splits the
held-out coast by role (test_unseen, test_seen, test_far, pools), and adds area, calibration and
"check here first". Those are the numbers to compare with the index baseline.

First prediction (2026 Q2, a year the model never saw; run with the land-including area, so its outputs were deleted
and it needs rerunning with the water area; numbers kept here for the record): only 34% of
habitat cells got a prediction (see Ai2 question 9), so these numbers are partial. Held-out F1 0.74 (precision 0.60,
recall 0.97): the model finds the kelp but over-calls it, with a footprint 4x Kelpwatch's and 63% of sparse
(0 < fraction < 0.2) cells called kelp. test_unseen F1 0.68, test_far 0.85. ECE 0.08. "Check here first": the 10% of
blocks with the least confident cells hold 78% of the errors vs 10% for random blocks (p < 0.001).

Second prediction (2024 Q2, water-only area; `outputs/scores_tiny_q2_p4_2024Q2.csv`). 2024 is a training year, but
the held-out coast was never trained on. Still only 35% of habitat cells (27 to 29% of the water area) got a
prediction, and the gap is not random: 95% of Kelpwatch kelp cells and 97% of sparse cells have a value, but only
22% of no-kelp cells (2026: 100%, 99%, 26%). Kelp on land fell to 0.34 km2 because the area no longer has land.
Held-out F1 0.89 (precision 0.98, recall 0.81), footprint 1.49 vs 1.61 km2; test_unseen F1 0.93, test_far 0.54
(recall 0.38), pool_unseen 0.88. ECE 0.07. "Check here first" 35% of errors vs 10% random (p = 0.001).
**Small kelp is the weak spot:** held-out recall is 0.56 for cells with 20 to 40% canopy, 0.90 at 40 to 60%, 0.99
above 60%, and only 18% of sparse (< 20%) cells are called kelp. The far coast, where beds are thin, has the lowest
recall. 2024 under-calls thin kelp while 2026 over-called it, so the threshold does not carry across years.
Full coverage (AICR job 1588034, `cluster/canopy_recall.py`, bins [lo, hi), so 40 to 60% reads 0.89 here): the same
model with every pixel gives 0.56 / 0.89 / 0.99 and 18% sparse, so these figures held. By stretch at 20 to 40%: east
(test_far) 0.26 of 151 cells, middle (test_unseen) 0.64 of 373. 173 of the 276 missed thin cells have no pixel mapped
as kelp, and in that bin confidence does not separate misses from hits (AUC 0.47; 0.81 at 40 to 60%).
Kelp outside the habitat cells (AICR job 1588467, `cluster/outside_habitat.py`, ESA WorldCover 2021): of script 08's
12 to 41 km² a year, 11.9 to 41.0 km² is land (mostly grass, then trees), 0.02 to 0.18 km² open water beyond 150 m of
the habitat cells, 0.004 to 0.43 km² sea within 150 m, and at most 0.06 km² other Kelpwatch cells. Inside matches 08
in every year. So the model calls land vegetation kelp but rarely open water; clip maps to the sea.

Q2 with `olmoearth-inferencex` (Qi, 2026; installed with the `raster` extra). Script 10 turns Studio's output into
P(kelp) per 10 m pixel and rasterizes Kelpwatch as the reference; script 11 runs `assess`, `sample`, `estimate` and
`certify` on 30 m windows (3 px) of the held-out pixels Kelpwatch can judge, one map per UTM zone (zone 11 is the
middle and east coast, 3,680 windows; zone 10 the west end of the test coast and the pools, 828). Settings fixed
before any label was read: 400 random windows, seed 0, alpha 0.05, delta 0.1, prefix rule. Kelpwatch is the
reviewer, so "wrong" means "disagrees with Kelpwatch". 2024 Q2 (`outputs/inferencex_tiny_q2_p4_2024Q2.csv`):

| zone | errors caught by the least confident 5 / 10 / 20% of windows | error rate (exact 95% interval) | certified zone at alpha 0.05 |
|---|---|---|---|
| 11 | 23% / 46% / 75% | 8.2% (5.9 to 11.2%), 33 of 400 wrong, 31 of them misses | the 80% most confident windows (margin >= 0.68) |
| 10 | 29% / 56% / 85% | 6.8% (5.2 to 8.8%), 27 wrong, 23 misses | the 90% most confident windows (margin >= 0.52) |

So the confidence does rank the errors (a random 10% would catch 10%), and the model's confident 80 to 90% of the
coast can be certified as wrong at most 5% of the time against Kelpwatch; the remaining 10 to 20% is where to look,
and nearly every error there is a missed thin bed. Two cautions: Studio's uint8 scores saturate at 255, so many
windows tie at the top and are ordered by position; and an `--alpha 0.10` rerun (zone 11: 95% certified) was a second
test after seeing the labels, so it is not a guarantee.

How the scorer works: each 30 m cell is sampled at 6 x 6 points (`kelp/rasters.py`), so rasters in UTM zone 10
(west of 120 W, which includes part of the test coast) or zone 11, in tiles or a zip, all land on the Kelpwatch
grid. A cell is called kelp when at least half its area is mapped as kelp. It also checks for an inverted class
coding, a shifted map (F1 with the cells read up to 30 m away), and kelp mapped outside the habitat cells.
Tested on a fake prediction built from the 2024 labels: held-out F1 0.999 (the 10 m to 30 m edge effect costs about
1% recall), a 20 m shift was caught and measured, and swapped class values were flagged.

## Questions for Ai2 (updated)

1. Can a prediction export per-pixel class probabilities? (Fallbacks: per-pixel regression on `kelp_value`,
   or embeddings plus a logistic head.)
2. Upload limits: is 3,773 MultiPolygon features / 10.6 MB fine? Any vertex limit per feature?
3. With `per_group` windows, are pixels outside the annotations set to `label_nodata`? (The config docs say
   so for buffered windows.)
4. Can Studio export the Sentinel-2 input imagery for the same windows (for the index baseline)?
5. Q2c: `choose_n` samples random tasks. Can one project train on base plus one chosen pool, or should each
   pool be a separate dataset upload?
6. Fine-tuning Tiny used v1.2 (shown on the model page). Does choosing Base fine-tune v1.3 Base? Is the
   128-dimension embeddings export also v1.3?
7. For quarterly labels, is a single `observation_time` (quarter start) enough, or should `observation_end_time`
   be mapped as a date range?
8. Prediction GeoTIFFs: which raster value is "absent" and which "present", what is the nodata value (0 would
   collide with a class), and what exactly are the confidence bands (top-k softmax, dtype, scale)? Not in the docs;
   the API's `result_metadata.classification_fields` holds the legend. The scorer ignores a nodata tag that equals a
   class value and prints a warning. (Answered for the first run by the README in the download: band 1 class, band 2
   score, probability = (value - 1) / 254, nodata 255 on band 1 only.)
9. The 2026 Q2 run predicted only about 40% of the area we gave it: inside each column, the landward part of the
   polygon has predictions and the seaward part is nodata, so only 8,037 of 23,712 habitat cells got a value. Why?
   Missing imagery over water (marine layer, the June gap), or a rule in Studio? It also maps kelp on land (26 km2).
   The 2024 run with a water-only area has the same gap (35% of cells), and the nodata follows the kelp: 95% of
   kelp cells have a value but only 22% of no-kelp water cells. Clouds would not pick out kelp. Is the output
   masked to some footprint (labels, a vegetation index, a confidence cut)? Until we know, precision and the
   footprint are measured only where Studio chose to predict.
   The gap also eats the densest kelp: in 2024 the share of a cell's 10 m pixels with a prediction falls from 0.99
   at 20 to 40% canopy to 0.89 at 60 to 80% and 0.79 at 80 to 100%, and 30% of the densest cells have holes
   (visible in the data viewer as black patches inside the beds). Dense canopy is dark in the visible bands, like
   deep water, so a rule that drops dark pixels before the model runs removes the open sea and the best kelp alike.
   It is not the model: those cells, where predicted, are 99% kelp.
   **Answered (Ai2, Patrick J, on Slack):** a bug in Studio's export with top-k 2. The file then has 4 bands (rank-1
   class, rank-1 score, rank-2 class, rank-2 score, per the README in the download), and GDAL treats band 4 as an
   alpha band. Where the model is confident the rank-2 score is near 0, so those pixels become transparent: the
   most confident pixels (open water, dense kelp) are the ones dropped. A fix is coming, and the prediction must be
   rerun to get it; top-k 1 or confidence off avoids it. Patrick later said on Slack that the fix is in prod;
   no rerun yet. The dark-pixel explanation above is wrong: Studio's
   inference has run rslearn with the harmonization fix for months. All 2024 and 2026 numbers in the README at the time are on
   the pixels Studio kept, which are the model's less confident ones, so they need recomputing on full coverage.
   The AICR smoke test agrees: Studio's own weights in our pipeline give a value at every pixel.
