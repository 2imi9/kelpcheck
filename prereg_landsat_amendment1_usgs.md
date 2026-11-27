# Landsat plan, amendment 1: download from USGS instead of AWS

Written on 2026-11-27, before any Landsat imagery is fetched. No Landsat scene has been listed or read: the smoke test
(AICR job 1933238) stopped at its AWS check, before any rslearn step. It is frozen by the git commit that adds it and
changes only what is listed below in `prereg_landsat.md`.

## Why

The AWS account the plan meant to use is under an organization rule (a service control policy) that denies every S3
request, including reads of the public `usgs-landsat` bucket. There is no budget for a paid account elsewhere.

## What changes

- **Source.** The same Landsat 8 and 9 Collection 2 Level-1 scenes, all 11 bands, now come from USGS's own
  machine-to-machine (M2M) API (rslearn `usgs_landsat.LandsatOliTirs`, dataset `landsat_ot_c2_l1`) instead of the AWS
  copy of them. It is free and needs a USGS account with M2M access and an application token, kept on AICR in
  `~/.usgs_m2m` (mode 600; two lines, `M2M_USERNAME=` and `M2M_TOKEN=`) and never in git.
- **Only daytime scenes from both sensors.** The USGS dataset also holds OLI-only, TIRS-only and night scenes, which
  lack bands the model needs. A small wrapper (`cluster/usgs_landsat_kelp.py`, class `LandsatOliTirsDay`) lists only
  product IDs starting LC08 or LC09 with a WRS-2 row of 1 to 122 (rows 123 to 248 are night passes), and stops if a
  picked scene is anything else; `landsat_smoke.py` checks the same on the six windows.
- **Download.** This source downloads each band of each picked scene whole into the dataset's tile store
  (`rslearn dataset ingest`) and crops the windows from there; the AWS source read only the windows' part. So the
  layer now has `"ingest": true` (`cluster/landsat_layer.json`), and `landsat_smoke` and `landsat_materialize` run
  prepare, ingest and materialize. `landsat_materialize` runs one window group at a time and stops if another Landsat
  download or smoke job is queued or running, so no scene is written by two jobs at once. The wrapper skips a scene
  already in the tile store before asking USGS for its download links, so a later group or a resubmitted task reuses
  what was downloaded.
- **Files.** The AWS layer is kept as `cluster/landsat_layer_aws.json`. `rsl_landsat/config.json` still holds the AWS
  layer from job 1932787; `landsat_smoke`, after the USGS login works, replaces it with `cluster/landsat_layer.json`
  and keeps the old config as `config.json.pre-<job>`. `landsat_materialize` stops if the two differ.
- **Results record.** `kelp/landsat.py` also records the SHA-256 of this amendment, `cluster/landsat_layer.json` and
  `cluster/usgs_landsat_kelp.py` in `results.json`; nothing else in it changes.

## What stays

Everything else in `prereg_landsat.md`: the three 30-day periods from 1 April, the least cloudy scene first, the
mosaic, the 10 m window grid, the bands and their order, both gates and the 5% trigger, the three arms, the measures,
the decision and the run lines for the models and the extra years. Run order is unchanged; `landsat_smoke` now needs
`~/.usgs_m2m` instead of the AWS key.

## Known differences

- The files are the same Collection 2 Level-1 products the AWS bucket mirrors, and both routes resample to the 10 m
  grid bilinearly. Here the resampling starts from the stored whole-scene file instead of reading the scene in place,
  so pixel values may differ slightly from what the AWS route would have given. No AWS-route imagery exists to compare.
- Scenes are listed by USGS's scene search over each window's bounding box and time range, then matched to the window
  and its periods by rslearn as before; the AWS route listed them from its own scene index. The least cloudy scene is
  picked by USGS's scene cloud cover.
- More data is transferred (whole scenes). The smoke test reports the bytes and times for six windows before the full
  download.
