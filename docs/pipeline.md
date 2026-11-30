# Data pipeline

How the labels and inputs were built, and what is in `data/`. Moved from the README as written. The script and job paths here are as they ran; those files are now in `legacy/2026-11/`, and `docs/code_map.md` gives the command for each step still in use.

## Run

```bash
uv sync
.venv/bin/python scripts/01_kelpwatch_subset.py     # needs the raw Kelpwatch file, see below
.venv/bin/python scripts/02_habitat_stretches.py
.venv/bin/python scripts/03_build_labels.py
.venv/bin/python scripts/04_planet_on_grid.py
.venv/bin/python scripts/05_sst_anomalies.py
.venv/bin/python scripts/06_export_studio_upload.py
.venv/bin/python scripts/07_prediction_areas.py
.venv/bin/python -m pytest -q tests
```

Scoring a Studio prediction (needs `uv sync --extra raster` once):

```bash
.venv/bin/python scripts/08_score_predictions.py inspect ~/Downloads/<prediction>.zip
.venv/bin/python scripts/08_score_predictions.py score ~/Downloads/<prediction>.zip --year 2024 --name tiny_q2_p4 --prob confidence
.venv/bin/python scripts/09_review_list.py tiny_q2_p4_2024Q2   # blocks to check by eye, worst first
.venv/bin/python scripts/10_studio_to_prob.py ~/Downloads/<prediction>.zip --year 2024 --name tiny_q2_p4   # P(kelp) maps
.venv/bin/python scripts/11_inferencex.py tiny_q2_p4_2024Q2   # olmoearth-inferencex: review sets, error rate, certified zone
```

From 28 October 2026 all computation runs on the AICR cluster as Slurm jobs, not on the Mac (the owner's rule).
Our own runs with no pixel filter over the ocean (Studio's weights, a retrained Tiny, and OlmoEarth v1.3 Base) are
in `cluster/`; its README has the stages, the costs and the layout. On AICR this project lives in `~/kelp_thesis`
(code) and `/scratch/qi_zim_neu/kelp_thesis` (data, environments, runs, outputs).

Scripts 02 to 05 run from files already in `data/`. Script 01 only needs rerunning if Kelpwatch is updated.
The 2.45 GB raw Kelpwatch file was deleted after the Channel was cut out (the disk is nearly full).
`kelp/config.py` holds its URL and SHA-1 to fetch the identical file again.

## What is in `data/`

| File | What |
|---|---|
| `raw/mur/jplMURSST41mday_sbc_200206_202609.nc` | MUR monthly SST, Channel box, Jun 2002 to Sep 2026 |
| `raw/planet/*.zip` | Planet Dove September kelp polygons, 2017 to 2024 |
| `interim/kelpwatch_sbc.nc` | Kelpwatch, Channel box, all 171 quarters (1984 Q1 to 2026 Q3) |
| `processed/habitat_cells.csv` | 23,712 habitat cells with block, stretch and role |
| `processed/blocks.geojson`, `stretches.geojson` | 990 m blocks and stretch outlines, for QGIS |
| `processed/studio_labels_base.geojson` | Train, val, test_unseen with all bookkeeping fields (source of `studio_upload/`) |
| `processed/labels_holdout.geojson` | test_seen and test_far, scored locally only |
| `processed/labels_pools.geojson` | pool_seen and pool_unseen, held back for Q2c |
| `processed/labels_cells.nc` | Every habitat cell and quarter (2016 to 2024) with its label code |
| `processed/planet_on_kelpwatch_grid.nc` | Planet kelp fraction on the 30 m grid |
| `processed/sst_monthly.csv`, `sst_quarterly.csv` | SST and anomaly per block and per stretch |

`kelp/metrics.py` has the scoring for Q1, Q2a and Q2b. The Q1 index baseline (KD and NDVI) is
`scripts/20_index_baseline.py`; `kelp/indices.py` is an older NDVI-only helper (its KD is unimplemented) that script 20
does not use.

## Changes from docs/handoff.md

1. **Kelpwatch is newer than we thought.** Revision 35 (published 2026-10-25) runs to 2026 Q3, not 2024.
   New DOI: 10.6073/pasta/199e039caf48cfd56b4504a67de83b86. EDI now requires a login even for public data,
   so the file comes from the LTER DataONE mirror (same file, checksum verified).
2. **No habitat buffer.** Kelpwatch only stores pixels that had kelp at least once in 1984 to 2026, so the
   station list already is the habitat zone. Cells outside it have no record; on the shore side they sit in
   the masked strip, where "no record" does not mean "no kelp". Every station is used (99.6% had kelp in 3 or
   more quarters, so one-off false detections are rare).
3. **Stretches.** Kelp in 2016 to 2024 sits mostly west of Goleta, so the split is:
   train coast Point Conception to Gaviota; test coast Refugio to Goleta Point (6.6 km away, across a natural
   gap with almost no kelp; includes Arroyo Quemado); optional far test Santa Barbara to Ventura (low kelp,
   includes Mohawk). Islands and the coast north of Point Conception are left out for now.
4. **Blocks are 990 m**, not 1 km: 33 x 33 Kelpwatch cells, aligned so no cell is split.
5. **Kelpwatch grid.** Cell centers sit exactly on a UTM 11N 30 m grid. Planet agrees best with the
   "centers" reading, so each label square is center plus or minus 15 m.
6. **SST** comes from NOAA CoastWatch ERDDAP (MUR monthly means, same data as PO.DAAC, no login).
   Anomalies are against a 2003 to 2024 monthly climatology.

## Label counts (2016 to 2024, cell-quarters)

| Role | Present (>= 0.2) | Absent (0) | Upload |
|---|---|---|---|
| train | 19,515 | 232,972 | base file, `oe_split=train` |
| val | 2,392 | 13,156 | base file, `oe_split=val` |
| test_unseen | 21,020 | 152,380 | base file, `oe_split=test` |
| test_seen | 3,193 | 66,832 | local only |
| test_far | 5,112 | 191,034 | local only |
| pool_seen / pool_unseen | 1,725 / 2,762 | 23,137 / 25,937 | Q2c only |

Kelp is 7.7% of training labels. Only 360 of 1,220 training tasks contain any kelp. (34 blocks x 36 quarters
would be 1,224, but one 2-cell block has no usable label in four quarters.) Val has 179 tasks, test 1,512.
