# Q1 and Q2b: index baseline and confidence

Moved from the README as written.

## Q1: index baseline (AICR job 1658231)

`scripts/20_index_baseline.py` via `cluster/slurm/22_index_baseline.sbatch` (CPU, 21 s). Kelp Difference (KD = B6 - B4)
and NDVI from the same April to June 2024 Sentinel-2 L2A mosaics the local runs read (153 predict_2024 windows),
following Mora-Soto et al. 2020 (B11 >= 0.028 masked; Table 2 thresholds KD >= 0.003216, NDVI >= -0.003411, set on L1C).
Per pixel the index is the mean over seen, unmasked months; cells are scored as script 08 (coverage >= 0.5), on the same
21,775 labeled cells. Cutoffs: paper; tuned on west-coast train cells (KD 0.01157, NDVI 0.11910) and applied to the test
coasts (the fair comparison); best on the test coast (upper limit). Reviewed twice by independent agents before running.
Results in `aicr_results/2026-11-04_index_baseline/`.

| F1, 2024 | Middle | Far |
|---|---|---|
| Base local runs, own call (5 seeds) | 0.942 to 0.955 | 0.775 to 0.846 |
| First Studio run, own call | 0.931 | 0.540 |
| KD, training-coast cutoff | 0.955 | 0.656 (precision 0.98, recall 0.49) |
| NDVI, training-coast cutoff | 0.939 | 0.830 |
| KD / NDVI, paper threshold | 0.929 / 0.897 | 0.835 / 0.727 |
| KD / NDVI, best (upper limit) | 0.963 / 0.943 | 0.837 / 0.841 |

Q1 test (base local runs' mean F1 minus index F1 at the training-coast cutoff, 95% over 1,000 resamples of along-shore
runs): middle KD -0.006 (-0.132 to +0.015), NDVI +0.010 (-0.070 to +0.028); far KD +0.161 (+0.013 to +0.261), NDVI
-0.013 (-0.096 to +0.057). The hypothesis (OlmoEarth beats both indices on both coasts) is not supported: only the far
coast against KD clears 0, and that is the same strict-cutoff failure seen in the Studio runs (KD's west-coast cutoff
misses half the far-coast kelp). The cutoff is held fixed across resamples, so its own uncertainty is not in the interval.

## Q2b control: model confidence against an index's distance from its cutoff (AICR job 1673218)

`scripts/21_index_confidence.py` via `cluster/slurm/23_index_confidence.sbatch` (CPU, 59 s), on the same 21,775 cells,
cutoffs and along-shore runs as script 20 (reviewed by an independent agent before running). Exploratory: added after the
Q1 result. Each method ranks a test coast's cells least sure first and is graded on its own errors: the five base local
runs by 1 - |2P - 1| on their own call, an index by -|index - training-coast cutoff| on its training-coast call.
`aicr_results/2026-11-04_index_baseline/index_baseline/index_confidence_2024Q2.csv`.

| 2024 | Middle: AUC / share of errors in least sure 10% | Far: AUC / share |
|---|---|---|
| Base local runs (5) | 0.955 to 0.971 / 0.80 to 0.89 | 0.977 to 0.985 / 0.95 to 0.99 |
| KD | 0.939 / 0.88 | 0.973 / 0.93 |
| NDVI | 0.934 / 0.65 | 0.966 / 0.93 |

Runs' mean minus index (95% over 1,000 resamples of along-shore runs): AUC middle KD +0.024 (-0.006 to +0.110), NDVI
+0.030 (-0.003 to +0.066); far KD +0.009 (-0.002 to +0.022), NDVI +0.016 (-0.005 to +0.036). Share in the least sure
10%: middle KD -0.021 (-0.097 to +0.128), NDVI +0.204 (-0.014 to +0.353); far KD +0.039 (-0.025 to +0.090), NDVI
+0.043 (-0.058 to +0.212). Every method made fewer errors than 10% of the cells, so the share's ceiling did not bind.
Reading: OlmoEarth's confidence finds its own errors very well, but a simple index's distance from its cutoff finds the
index's own errors nearly as well; the runs' AUC is higher in every comparison, but no interval excludes 0.

## Preregistered Q2b test, 2025 and 2026 (AICR job 1678245)

The preregistration is `prereg_Q2b_2025_2026.md`; it is frozen, and its SHA-256 is in README.md ("Still to do"). The code is
`scripts/20_index_baseline.py --year` and `scripts/21_index_confidence.py --year`, then `scripts/22_prereg_pool.py` for
the pooled main measure. All three run through `cluster/slurm/24_prereg_q2b.sbatch` (CPU, 3 min 47 s).

These details were fixed before running, where the preregistration leaves them open:
- The first Studio run has no 2025 or 2026 cells, so only the five base local runs are read for those years.
- The 2024 cutoffs are recomputed from job 1658231's saved files and checked against its log (KD 0.01157, NDVI
  0.11910).
- "Fewer than 10 errors" counts NDVI's errors and each run's own errors. If any one run is below 10, the coast-year is
  left out of the average.
- The pooled interval draws a coast's along-shore runs once per resample and uses that same draw in both years. The
  two coasts are drawn independently.
- An interval inside 0 to +0.02 meets both "model better" and "about the same", so both are reported.
- The coast-year intervals in `outputs/prereg_q2b_2025_2026.csv` use the same draws as the pooled interval. Script
  21's own files keep their own resamples (seed 0).
- If a run's 2025 or 2026 cell file is missing on AICR, the job stops. The preregistration's last line says it would
  rewrite the file with script 08 instead, but job 1606156 already saved all of these files.
- The job first reruns 2024 and stops unless it reproduces jobs 1658231 and 1673218.
- Script 20 also writes the Q1 F1 test for 2025 and 2026. That test is exploratory and is not part of the
  preregistration.

Run on 2026-11-06, after the file was shared; the code was reviewed by an independent agent before
running. The five files went to AICR as a tar stream over plain ssh (no Duo push), and the two scripts they replaced
are kept there as `<name>.pre-prereg`. Results in `aicr_results/2026-11-06_prereg_q2b/` (the log and `prereg_q2b/`).
The 2024 rerun reproduced all four files of jobs 1658231 and 1673218 byte for byte.

| AUC (errors) | Middle 2025 | Middle 2026 | Far 2025 | Far 2026 |
|---|---|---|---|---|
| Base local runs, mean (fewest errors of the five) | 0.976 (92) | 0.964 (73) | 0.986 (56) | 0.993 (11) |
| NDVI | 0.859 (594) | 0.853 (435) | 0.846 (395) | 0.920 (100) |
| KD | 0.963 (59) | 0.953 (106) | 0.979 (66) | 0.995 (9) |
| Runs minus NDVI (95%) | +0.117 (+0.061 to +0.151) | +0.111 (+0.049 to +0.185) | +0.140 (+0.075 to +0.199) | +0.073 (+0.032 to +0.127) |

Main measure (preregistered): the runs' mean AUC minus NDVI's, averaged over all four coast-years (each has at least
10 errors for NDVI and for every run): **+0.110, 95% +0.083 to +0.133. Decision: model better.** The lower end is
above 0, and the interval is not inside -0.02 to +0.02, so not "about the same". Each coast-year's own interval is
also above 0. 955 of the 1,000 draws were usable. The other 45 all come from the far coast in 2026, where the runs
made only 11 to 20 errors: in those draws a method had no errors among the cells drawn, so its AUC could not be
computed, and the draw was dropped as fixed in advance.

Secondary, KD (no decision): far 2026 is left out because KD made 9 errors, so three coast-years: +0.010, 95% -0.007
to +0.030 (1,000 draws). The rules would give unclear.

Reading: in 2024, the year the cutoffs were tuned on, the runs' confidence and NDVI's distance from its cutoff were
close (no interval excluded 0). In 2025 and 2026 the runs' AUC stayed at 0.96 to 0.99, while NDVI's fell to 0.85 to
0.92. NDVI's fixed 2024 cutoff also fits these years badly (training-coast F1 0.37 to 0.87; 100 to 594 errors per
coast-year, against 11 to 116 for the runs), so much of the gap may come from NDVI's cutoff not carrying over between
years, which the preregistration fixed in advance. KD's cutoff carries over better (F1 0.76 to 0.99), and against KD
there is no clear difference. Every error here is still a disagreement with Kelpwatch.

Exploratory, not part of the preregistration: script 20's Q1 F1 test for these years. Runs minus NDVI: +0.109 to
+0.427 on the four coast-years. Runs minus KD: -0.071 to +0.037, with KD ahead on the middle coast in 2025 (-0.011,
95% -0.030 to -0.004). Far 2026 has so few errors that SciPy warned it could not compute some of scripts 20 and 21's
BCa intervals there; the main measure's percentile interval is not affected.
