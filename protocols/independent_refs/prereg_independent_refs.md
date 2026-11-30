# Independent references plan: Planet September maps and SBC LTER divers

Written on 2026-11-27, before any comparison below is run. It is frozen by the git commit that adds it.

## Questions

1. **Decision.** Against Planet's September kelp maps, which are made from PlanetScope imagery and not from Landsat, is
   OlmoEarth's April to June map closer than Kelpwatch's April to June map on the two coasts no model trained on,
   over 2017 to 2024?
2. **Reported, no decision.** Do OlmoEarth and Kelpwatch track the year-to-year changes that SBC LTER divers measure
   at their reefs?

Both references are independent of Kelpwatch's sensor. Neither is ground truth: Planet is a classifier's output, and
divers count kelp on a few fixed transects, not the canopy over a whole 30 m cell.

## What is known when this is written

- Planet against Kelpwatch on our cells (`docs/notes.md`): mean r = 0.44, F1 = 0.37 with Planet as reference. Planet
  marks any 3 m pixel with canopy, so where both see kelp it fills most of a 30 m cell; each year 230 to 2,140 cells
  have Planet kelp where Kelpwatch has none.
- NAIP census of 2024 (`docs/hand_labels.md`): where only OlmoEarth calls kelp, NAIP shows kelp on 102 cells and none
  on 19; where only Kelpwatch calls kelp, NAIP shows kelp on 36 of 37 clear cells.
- No OlmoEarth map has been compared with Planet or with diver data. The diver tables were downloaded and their
  columns, sites and survey months read (below); no diver value has been set beside a map.

## Data

- **Planet**: September composites, 2017 to 2024, 3 m (Zenodo 17644635), already on the 30 m grid as the share of
  each cell with canopy and the share surveyed (`data/processed/planet_on_kelpwatch_grid.nc`). A cell is used in a
  year only if Planet surveyed at least 99% of it.
- **Kelpwatch**: the April to June quarter, as two kelp maps (cells with no Kelpwatch value are left out):
  - at the label rule's threshold, the map OlmoEarth was trained to reproduce: kelp where canopy covers 20% of the
    cell or more, no kelp otherwise;
  - as a footprint, like Planet's and OlmoEarth's: kelp where Kelpwatch has any canopy in the cell.
- **OlmoEarth**: the five base runs (`ts_base_0` to `ts_base_4`), April to June of each year. A cell is kelp in the
  OlmoEarth map when at least 3 of the 5 runs call it kelp, as in the NAIP check; a cell needs a call from all five.
  The runs have maps for 2024 to 2026; one GPU job predicts 2016 to 2023 with the same checkpoints and the same
  Sentinel-2 windows.
- **Divers** (SBC LTER, CC BY 4.0, downloaded from EDI on 2026-11-27; each table matches the MD5 in its metadata, in
  `data/raw/sbc_lter/`):
  - the seasonal kelp forest survey (knb-lter-sbc.178, version 3; Arroyo Quemado, Naples, Isla Vista, Mohawk,
    Carpinteria; sampled mostly in February, May, August and November): giant kelp fronds per m2 in the April to June
    surveys of each year. Each row is one plant, so fronds are summed over the plants and the area over the distinct
    quadrat sides; a quadrat side with a missing count is left out whole;
  - the monthly standing crop (knb-lter-sbc.112, version 15; Arroyo Burro, Arroyo Quemado, Mohawk): canopy dry mass
    per m2, the frond standing crop times its share in the canopy, averaged over April to June of each year. A month
    with no standing crop has no canopy share (marked -99999); its canopy is 0, not missing. Other missing values
    drop the month.
  Site positions come from the metadata. No diver data exist for April to June 2020.

## Decision: Planet

- Cells: middle (`test_unseen`) and far (`test_far`) coasts together, each year 2017 to 2024, fully surveyed by
  Planet, with an OlmoEarth call and a Kelpwatch value.
- Planet kelp: canopy on 20% of the cell or more; Planet no kelp: no canopy at all. Cells with Planet canopy above 0%
  and under 20% are left out, as in the label rule.
- Measure: F1 of each map's kelp cells against Planet's, per year, both coasts together. A year with fewer than 30
  Planet kelp cells, or without maps from all five runs, is left out and listed.
- Test: per year, OlmoEarth's F1 minus each Kelpwatch map's F1; for each Kelpwatch map, an exact sign-flip
  permutation test on the mean of the yearly differences (all 2^n sign patterns over the n years used, two-sided; with
  8 years the smallest p is 2 / 256 = 0.008).
- **OlmoEarth closer to Planet** if both tests give p < 0.05 with positive differences; **Kelpwatch closer to Planet**
  if both give p < 0.05 with negative differences; otherwise **no clear difference**. Requiring both keeps the answer
  from resting on which rule turns Kelpwatch's cover into a map.

All maps are for April to June and Planet is for September, so canopy that grew or was lost over the summer counts
against every map alike.

## Also reported, with no decision

- The Planet comparison with Planet kelp at any canopy (above 0%) and at 50%; precision and recall beside F1; each
  coast alone; and each year.
- On the 218 NAIP disagreements of 2024: how often Planet's September 2024 map sides with each map, beside NAIP.
- Divers, per site and measure: the Spearman correlation over 2016 to 2026 between the diver measure and each map's
  share of kelp among the cells within 300 m of the site (where every map has a value; a year with values on under
  half of those cells is left out), and the mean over sites. A site is used only if every cell within 300 m lies on
  the middle or far coast (`test_unseen`, `pool_unseen` or `test_far`, none of which the base runs trained on), and a
  site and measure only with 4 or more years.
- The same for the Landsat-only runs of `prereg_landsat.md`, which reach back to 2013, once they exist.

## Known limits

- Neither reference is ground truth. Planet is a classifier whose share is a footprint (3 m pixels with canopy), as
  OlmoEarth's call is (half the cell's 10 m pixels), while Kelpwatch's value is fractional cover. No single rule makes
  the three alike, which is why the decision needs OlmoEarth to differ from Kelpwatch under both rules.
- The test treats years as the unit. The years share the same five checkpoints, the same cells and beds that persist
  from year to year, so they are not independent, and a steady offset between the maps would show in every year. The
  result says nothing about other coasts or other OlmoEarth setups.
- September is not April to June.
- Divers sample a few transects per reef; a 300 m circle of 30 m cells is a much larger area. At most 9 years per
  site (2016 to 2025 without 2020), so the per-site correlations are rough.
- One labeler and one NAIP snapshot for the NAIP part, as before.
- The OlmoEarth map is the five base runs' majority call; other OlmoEarth setups may differ.

## Run

Each AICR job needs the owner's OK with its cost first. First the five base runs on 2016 to 2023 (one GPU job, in the
Landsat dataset `rsl_landsat`, which holds the same Sentinel-2 windows):

```bash
sbatch --export=ALL,RUNS="ts_base_0 ts_base_1 ts_base_2 ts_base_3 ts_base_4",YEARS="2016 2017 2018 2019 2020 2021 2022 2023",COVER_LAYER=sentinel2_l2a ~/kelp_thesis/cluster/slurm/predict_years.sbatch
```

Then one CPU job runs `python -m kelp independent` with the two hand-label folders and label files of the census
(`cluster/slurm/independent.sbatch`). It writes `outputs/independent/results.json` (with the SHA-256 of this plan and
of the code), `planet.csv` and `outputs/figures/independent_planet.png`. No random draws: the sign-flip test is exact.
