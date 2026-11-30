# Q3 calibration check (exploratory)

Written on 2026-11-26, after the Q3 result (AICR job 1924021) was read and before anything below is run. It is
frozen by the git commit that adds it. It does not change the Q3 plan or its recorded decision; it checks how much
weight that decision can carry.

## Why

The Q3 plan (`prereg_Q3_sst.md`) compares the real alignment of SST and canopy with circular shifts of 8 to 89
quarters, and gives p = (1 + shifts at least as strong) / 83. All three stretches got the smallest value, 1/83 (about
0.012). That value is not as rare as 1 in 83 when SST and canopy are unrelated, by a counting argument that holds by
hand and is also written as a Lean proof (`proofs/KelpProofs/ShiftTest.lean`, checked by its own job):

- Leaving out the shifts near 0 means an alignment is never compared with its neighbours. Since the statistic is the
  largest of 5 lags, the 5 neighbouring alignments whose lag window holds the strongest offset all beat every far
  shift, so all 5 get p = 1/83. Under the null that happens at least 5 times in 97 (more than 1 in 20), for an
  idealized version of the statistic (`q3_floor_rate`).
- Comparing with all 97 alignments instead is valid, but then p can never be below 5/97, about 0.052
  (`full_shift_never_below`). No shift test with this statistic and 97 quarters can reach p < 0.05.

So the real code needs a calibration, and a test that is not limited to 97 alignments.

## What is run

For each stretch, on the main measure of the Q3 plan (same data, same canopy anomaly, lags 0 to 4, the statistic the
largest absolute Spearman correlation over the lags):

A. **The plan's test when nothing is there.** The real SST series is replaced by 1,000 surrogate series that keep its
   autocorrelation but are unrelated to canopy, and the plan's test (`q3.shift_test`, unchanged) is run on each.
   Reported: the share with p < 0.05 (a calibrated test gives at most 0.05), the share at the smallest value 1/83,
   and the calibrated p of the real result, (1 + surrogates with p at most the real p) / (1 + 1,000). Two kinds of
   surrogate: phase-randomized (same Fourier amplitudes, random phases; Ebisuzaki 1997, J. Climate 10, 2147) and
   AR(1) (same mean, spread and lag-1 autocorrelation).
B. **A surrogate test on the real data.** The real statistic against the same statistic for 9,999 surrogate SST
   series of each kind: p = (1 + surrogates at least as strong) / (1 + 9,999). Run on the main measure and on three
   of the plan's checks (without 2014 to 2016, detrended, quarter-to-quarter change), with the surrogates made from
   the SST series that check uses.
C. **Is the phase test itself calibrated here?** 1,000 AR(1) series unrelated to canopy are each tested with the
   phase test (999 surrogates). Reported: the share with p < 0.05.

The missing SST quarters (2023 Q2, 2025 Q4) are filled by straight lines only to make the surrogates, then left out
again, so every surrogate drops the same pairs as the real series. Random draws use numpy `default_rng([1, part,
stretch, ...])`: part A `[1, 0, stretch, kind]`, part B `[1, 1, stretch, check, kind]`, part C `[1, 2, stretch]`, with
stretches west 0, middle 1, east 2, kinds phase 0, AR(1) 1, and checks main 0, without 2014 to 2016 1, detrended 2,
change 3.

## How it is read

Per stretch, in this order:
- **Does not hold after calibration** unless, on the main measure, the phase test (B) gives p < 0.05 and the
  correlation at the strongest lag is negative.
- Otherwise **not settled** if the detrended check does not also give phase p < 0.05 with a negative correlation
  (phase surrogates assume a series without a trend, and SST warms over 2002 to 2026), or if part C finds the phase
  test gives p < 0.05 more than 7.5% of the time.
- Otherwise **holds after calibration**.

The AR(1) test and the calibrated plan p (A) are reported beside it. The three stretches share most of their SST, so
they are reported side by side; whether each main phase p is also below 0.05 / 3 is reported too. The recorded Q3
decision stays as it is; this check is reported next to it.

## Run

`python -m kelp q3-calibration` on AICR (one CPU job, no network). It writes `outputs/q3_calibration/results.json`.
