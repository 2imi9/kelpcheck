# Handoff: kelp map confidence

The decisions from the planning session (Oct 26 to 27, 2026), as the project started.

## 1. The project in short

- **Title:** Can an Earth Foundation Model Map Kelp Forests, and Know Where It Is Wrong?
- **Subtitle:** Mapping California kelp with OlmoEarth and using its confidence to guide field sampling
- **Region:** Santa Barbara Channel, California (giant kelp; where Kelpwatch was validated)
- A clear answer to each question counts as success, including "no."

**One-paragraph description:**
This pilot fine-tunes OlmoEarth, Ai2's open Earth observation foundation model, to map floating kelp canopy in the Santa Barbara Channel from Sentinel-2, using Kelpwatch labels (2016 to 2024). It tests whether the model beats a simple spectral index, whether its confidence shows where the map is wrong (including on unseen coast), and whether seasonal kelp changes track sea surface temperature anomalies. Confidence is then used to rank 1 km cells by where a field team or robot should check first. Results are checked against independent 3 m Planet kelp maps.

**OlmoEarth Studio project (fine-tuning only):**
- Name: Santa Barbara Kelp Canopy
- Description: Fine-tunes OlmoEarth on Sentinel-2 imagery to map floating kelp canopy in the Santa Barbara Channel, using Kelpwatch seasonal labels (2016 to 2024).

## 2. Decisions already made

- **Labels:** Kelpwatch only. No new field data.
- **Training and hosting:** OlmoEarth Studio does both. No local training of OlmoEarth.
- **Local machine (Mac):** holds inputs, Studio outputs, and analysis. External disk is backup only.
- **Imagery:** Studio fetches Sentinel-2 itself. Only download Sentinel-2 bands locally if Studio cannot export them for the index baseline.
- **Grid:** work on the 30 m Kelpwatch grid. No splitting labels down to 10 m.
- **Split:** train on one stretch, test on a nearby stretch, at least 1 km apart.
- **Region:** Santa Barbara Channel. Monterey Bay is the alternate (labels less directly validated).
- **Temperature data:** NASA MUR SST (about 1 km), not NOAA OISST (about 25 km).

## 3. Research questions and priority

Cut from the bottom if time runs short.

1. **Q1 Mapping:** does fine-tuned OlmoEarth beat a simple Kelp Difference (KD) or NDVI threshold (Mora-Soto et al. 2020)? Report F1 for "kelp present" plus canopy area error.
2. **Q2a Calibration:** does low confidence match real errors? Reliability curve and ECE, only on kelp habitat cells, on both seen and unseen coast.
3. **Q3 Temperature:** do seasonal kelp changes track MUR SST anomalies? One solid plot per coastal segment. Association, not cause.
4. **Q2b Where to check:** rank fixed 1 km cells by confidence, including cells the model maps as empty. With a 10% budget, do least-confident cells hold more errors than random cells? Output a "check here first" map.
5. **Q2c How much data:** add a small batch of labels from the unseen coast vs. the same amount from the seen coast. If local labels close the gap faster, that shows where new field data helps most.

## 4. Label rules (from checking Kelpwatch quality)

Kelpwatch facts that drive these rules (Bell et al. 2020, 2023; SBC LTER protocol 2020):
- Quarterly value = mean canopy area of all clear Landsat passes in that 3-month quarter, per 30 m pixel (fractional cover from MESMA).
- Aerial photo check: r^2 = 0.78. Seawater wrongly called kelp under 1% of the time. Total kelp area missed vs. aerial: about 10%.
- Misses kelp in about 30% of kelp-containing pixels, mostly where canopy covers under about 20% of the pixel.
- Surface canopy only. Coastal strip masked (30 m in the protocol, 120 m in the 2020 paper).
- A quarter is missing for a cell if more than 25% of pixels had no clear image.
- Validated on giant kelp near Santa Barbara (Mohawk and Arroyo Quemado reefs).

Rules:
1. **Kelp present:** canopy fraction of 0.2 or more. **No kelp:** fraction 0 in a habitat cell. **Excluded:** fractions between 0 and 0.2 (not trained, not scored).
2. **Habitat zone:** cells Kelpwatch has ever marked as kelp, plus a small buffer. All training and scoring stays inside it.
3. Skip quarters marked missing.
4. Years 2016 to 2024 (Sentinel-2 and Kelpwatch overlap).
5. Results apply offshore of the masked shore strip only. Say so.
6. Scores mean agreement with Kelpwatch, not true accuracy. Say so.

## 5. Data sources

| Data | What | Format | Notes |
|---|---|---|---|
| Kelpwatch (SBC LTER) | Quarterly kelp canopy area, 30 m, 1984 onward | Quarterly NetCDF | EDI package knb-lter-sbc.74; last updated Nov 2024 per tombell.net. Check the final quarter and variable names on download. The PLOS paper cites DOI 10.6073/pasta/93b47266b20bc1782c8df9c36169e372 (may be an older revision). |
| Planet Dove kelp maps | 3 m kelp canopy, California, every September 2017 to 2024 | Shapefiles (kelp presence + area surveyed), about 153 MB | Zenodo 17644635 (Caltech, UCLA, OPC). Independent check: aggregate to 30 m, compare with the July to September Kelpwatch quarter. Also model-derived, so "independent," not ground truth. |
| NASA MUR SST | Daily SST, about 1 km, 2002 onward | NetCDF | PO.DAAC. Subset to the Channel only (earthaccess or PO.DAAC subsetter). Full global files are about 400 MB per day. |
| Sentinel-2 L2A | Imagery | via Studio | Only needed locally for the KD/NDVI baseline, if Studio cannot export input imagery. Then download only the stretch, only needed bands, seasonal composites. |
| Hand labels | 50 to 100 cells, blind to model output | GeoJSON | Optional if Planet maps cover the check. |

## 6. OlmoEarth Studio facts (from docs.olmoearth.allenai.org)

- **Label upload:** CSV (points only) or GeoJSON (points or polygons, MultiPolygon OK), WGS84 decimal degrees, [lon, lat] order. Each label needs a date or date range and a field (category, number, or true/false).
- **Plan for labels:** one GeoJSON square polygon per 30 m Kelpwatch cell, with the quarter's date range, a `kelp` category (or `canopy_fraction` number), and an `oe_split` field to pin train/val/test.
- **Task types:** segmentation (per-pixel classification), per-pixel regression, window classification and regression, detection. Embedding task is prediction-only.
- **Splits:** `random`, `spatial` (grid_size in pixels), or `field` (reads each annotation's `oe_split`).
- **Temporality:** `period` (observation window = prediction period) fits quarterly labels. Sentinel-2 `sort_by` defaults to cloud cover; `space_mode` is `mosaic` or `contains`.
- **Modalities:** start with Sentinel-2 L2A only (docs recommend this).
- **Training config:** encoder freezing via `freeze_unfreeze` (`unfreeze_at_epoch`), `max_epochs`, AdamW `lr`, `batch_size`, early stopping.
- **Outputs:** raster GeoTIFF fields (segmentation class, per-pixel regression value), optional vectorize to GeoJSON. **No documented per-pixel probability or confidence output.**
- **Embeddings export:** documented. Cloud-Optimized GeoTIFF, 128 bands (current model), int8 (-127 to 127, -128 nodata), 10 to 80 m resolution, 1 to 12 months of temporal context.

**Fallback if Studio cannot export probabilities:** export OlmoEarth embeddings for the stretch from Studio, then train a small logistic regression head locally on Kelpwatch labels. Gives real probabilities, is cheap on a laptop, makes the Q2c label test easy to rerun, and matches the "frozen encoder + light head" design. Earlier confidence work (ECE, reliability diagrams, Nano vs. Base embedding disagreement) applies directly.

## 7. Open questions for Ai2

Ask in the Slack channel `olmoearth-inference-assessment`.

1. Can a Studio prediction export per-pixel class probabilities (maybe through the config escape hatch or rslearn pass-through)?
2. Is there a limit on the number of polygons in one label upload? One stretch over 9 years could be hundreds of thousands of cells.
3. Are unlabeled pixels inside a training window ignored (label_nodata) or treated as "no kelp"?
4. Can Studio export the Sentinel-2 input imagery for the same tiles (for the index baseline)?
5. Can Studio rerun training on label subsets (for Q2c)?

## 8. First coding tasks

1. Download the Kelpwatch NetCDF from EDI (knb-lter-sbc.74). Print variables, units, CRS, quarter definitions, and last quarter available.
2. Clip to the Santa Barbara Channel. Build the habitat mask (ever-kelp cells + buffer).
3. Choose train and test stretches at least 1 km apart. Save as GeoJSON.
4. Convert each habitat cell and quarter (2016 to 2024) to a GeoJSON square with `kelp` (present / absent / excluded), `canopy_fraction`, date range, and `oe_split`. Count features to check upload size.
5. Download the Planet Dove kelp maps (Zenodo 17644635) and aggregate to the 30 m Kelpwatch grid.
6. Subset NASA MUR SST to the Channel, 2016 to 2024, and compute monthly and quarterly anomalies.
7. Write the KD and NDVI threshold baseline (thresholds from Mora-Soto et al. 2020).
8. Write evaluation code: F1 and area error (Q1), reliability curve and ECE (Q2a), 1 km cell ranking with a 10% budget vs. random (Q2b).

## 9. Sources

- OlmoEarth Team (Herzog et al.), "OlmoEarth," arXiv:2511.13655, 2025. https://arxiv.org/abs/2511.13655
- Ai2, OlmoEarth models blog (about 10 TB pretraining data). https://allenai.org/blog/olmoearth-models
- OlmoEarth docs: https://docs.olmoearth.allenai.org/ (fine-tuning, training data, embeddings, config reference)
- Bell et al. 2023, Kelpwatch, PLoS ONE 18(3):e0271477. https://pmc.ncbi.nlm.nih.gov/articles/PMC10035835
- Bell et al. 2020, Three decades of California giant kelp from Landsat, Remote Sensing of Environment. https://par.nsf.gov/servlets/purl/10197663
- SBC LTER Landsat kelp protocol 2020. https://sbclter.msi.ucsb.edu/external/Reef/Protocols/kelp_biomass_landsat/SBC_LTER_Landsat_Protocol_2020.pdf
- Tom Bell public datasets. https://www.tomwbell.net/data.html
- Planet Dove kelp canopy maps, Zenodo 17644635. https://zenodo.org/records/17644635
- Mora-Soto et al. 2020, Remote Sensing 12(4):694 (index baseline, at least 0.88 accuracy for canopies over 1 ha). https://doaj.org/article/4fbc5c9c10ea483687e10bac8c98b78e
- NASA PO.DAAC MUR SST. https://podaac.jpl.nasa.gov/
