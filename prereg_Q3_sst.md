# Q3 plan: is kelp canopy lower than normal after warm water?

Written on 2026-11-26, before the analysis below is run. It is frozen by the git commit that adds it.

## Question

Is floating kelp canopy in the Santa Barbara Channel lower than normal for the season during or after quarters with
warmer-than-normal sea surface temperature (SST)? This is an association, not a cause: warm water here usually means
low nitrate, and storms and grazing also remove canopy.

## What is known when this is written

- An early look (`docs/notes.md`): during the 2014 to 2016 warm event, April to June canopy fell on the middle and east
  stretches and came back by 2021, while the west stretch rose in 2015. A same-quarter Spearman correlation of raw
  canopy with the SST anomaly in 2016 to 2024 was weak (-0.05 to -0.17).
- The data: 99 quarters of Kelpwatch canopy per stretch (2002 Q1 to 2026 Q3, none missing under the 10% rule) and 95
  quarters of MUR SST anomaly per stretch. Before freezing, a reviewer counted near-empty canopy quarters per stretch
  (east: 14 under 0.01 km2) and found which SST quarters are missing. Nothing pairing canopy with SST has been computed.

## Data

- Canopy: Kelpwatch canopy area per stretch (west, middle, east) and quarter, `data/processed/canopy_by_stretch.csv`
  (a quarter is missing when more than 10% of its stations are).
- SST: the stretch's quarterly MUR SST anomaly, `data/processed/sst_quarterly.csv` (each month minus that calendar
  month's 2003 to 2024 mean, averaged over the quarter's three months).
- Quarters: from 2002 Q3 (the first full MUR quarter) to 2026 Q3. SST is missing for 2023 Q2 and 2025 Q4 (a month
  missing in MUR), so those pairs drop out.

## Measures

- Canopy anomaly: log(canopy km2 + 0.001), minus the mean of that value for the same calendar quarter over 2003 to
  2024. The 0.001 km2 (about one full Kelpwatch pixel) keeps empty quarters finite. This removes the seasonal cycle.
- Lag L, 0 to 4 quarters: the canopy anomaly in quarter t paired with the SST anomaly in quarter t - L.
- Association: Spearman correlation over all quarters where both values exist.

## Decision, per stretch

One test per stretch, on the strongest lag, so that the five lags need no further correction:
- The statistic is the largest absolute Spearman correlation over lags 0 to 4.
- Its null distribution comes from circular shifts of the SST series against the canopy series, by 8 to n - 8
  quarters (n = 97 quarters, so 82 shifts). A shift keeps each series' own slow changes and breaks their alignment.
- p = (1 + shifts whose statistic is at least the observed one) / (1 + 82).
- **Warm water tracks less canopy** if p < 0.05 and the correlation at the strongest lag is negative; **warm water
  tracks more canopy** if p < 0.05 and it is positive; otherwise **no clear association**.

The three stretches share most of their SST signal, so they are reported side by side and not counted as three
independent tests.

## Also reported, with no decision

- For each lag, the correlation with a 95% moving-block bootstrap interval (blocks of 8 consecutive pairs, 10,000
  resamples). This describes the lag profile; it does not decide.
- The same test and profile in six checks: without the 2014 to 2016 warm event (a pair is dropped when either of its
  quarters falls in 2014 Q1 to 2016 Q4); with both series linearly detrended; with bootstrap blocks of 4 and of 16
  pairs; on the quarter-to-quarter change of the canopy anomaly instead of its level; and with 0.01 km2 instead of
  0.001 km2 added before the log, since the east stretch often has almost no canopy.
- One figure per stretch: the two anomaly series over time, and the lag profile with its intervals.

Random draws use numpy `default_rng([0, stretch, check, lag])`, with stretches numbered west 0, middle 1, east 2, and
checks numbered in the order main 0, no event 1, detrended 2, blocks of 4 3, blocks of 16 4, change 5, 0.01 km2 6. The
circular-shift test uses no random draws.

## Known limits

- About 95 quarters per stretch, strongly autocorrelated, so the effective sample is much smaller. The shift test
  allows for that; the bootstrap intervals only partly do.
- A circular shift joins the end of the SST series to its start, and SST has a slow warming trend; the detrended check
  shows whether that matters.
- Kelpwatch is made from Landsat. The NAIP check found it misses some sparse canopy, so small canopy may be
  undercounted.
- No nitrate, wave or grazing data. SST stands in for the conditions that come with warm water.
- The fine-tuned OlmoEarth maps cover only April to June of 2016 to 2026 (11 values per stretch), too few for this
  test, so Q3 uses Kelpwatch alone.

## Run

`python -m kelp q3` on AICR (one CPU job, no network). It writes `outputs/q3/results.json` (with a hash of this plan
and of the code, written by the code) and `outputs/figures/q3_lags.png`.
