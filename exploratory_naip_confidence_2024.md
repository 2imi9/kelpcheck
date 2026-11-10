# Exploratory: base-run confidence on the NAIP disagreements (README "Still to do" item 7)

Written on 2026-11-09. Nothing here is preregistered: no number carries a decision, and none changes a label, the
hand-label result or an earlier result.

What was known when it was written:
- The question was first written into README item 7 at 17:36 UTC, before AICR job 1731043 read the hand-label key at
  20:23 UTC. That edit is in this work's session record, not in git; no commit predates the key read.
- The details below were fixed after job 1731043. By then the labels, the main result and each base run's right count
  on the clear cells were known. No summary of P against the labels had been made.

This file's SHA-256 is recorded in README.md, and `cluster/slurm/27_naip_confidence.sbatch` checks it, and every input,
by SHA-256 before anything runs. Any fix goes into a dated amendment file with its own SHA-256; this file stays as it
is. If a check fails, item 7 writes nothing and is not rerun with other settings.

## Cells

- The 100 labeled disagreements (`key.csv` rows with stratum `disagree`), with the labels of
  `hand_labels/labels_830c1342a72bfe59.csv` joined on id, read as script 24 reads them.
- Kelp counts as 1 and No kelp as 0. Little kelp and Can't tell are left out. That leaves 73 clear cells (61 Kelp, 12
  No kelp), both coasts pooled. The decoys are not used.

## Per base local run (ts_base_0 to ts_base_4)

- P is `prob` in the run's 2024 Q2 cells file: the cell's mean P(kelp), as Q2b ranks. Not kelp_frac.
- The call is `pred` (kelp_frac >= 0.5), the run's own call. An error is a call that differs from the NAIP label.
- Uncertainty u = 1 - |2P - 1|.
- Measure: the AUC of u for the errors, ties counted half (script 21's `auc`), checked against oe-inferencex's
  `weighted_auroc` with unit weights.

## Cell sets

An AUC is given only where a set has at least 10 errors and 10 right calls.

1. All 73 clear cells.
2. Where only the OlmoEarth map (3 of 5 runs) calls kelp: 52 cells (41 Kelp, 11 No kelp).
3. Where only Kelpwatch calls kelp: 21 cells (20 Kelp, 1 No kelp).
4. The run's own kelp calls among the 73.
5. The run's own no-kelp calls among the 73.

Sets 1 to 3 are the same cells for every run. Only 12 of the 73 are No kelp, and a run's errors in set 4 plus its right
calls in set 5 are exactly those 12. So at most one of sets 4 and 5 can reach the floor, and set 4 reaches it only for
a run that calls kelp on at least 10 of the 12. Set 3 holds one No kelp cell and will likely fall below it; set 2 can
fall below it for a run that often departs from the 3-of-5 map.

## Interval

- 95% percentile bootstrap over the set's cells: 1,000 resamples, seed 0, as script 20's `segment_ci` with one cell per
  group. Sets 1 to 3 use the same resamples for every run.
- Resamples where a run has no error or no right call are left out and counted.
- Sets 1 to 3, when all five runs pass the floor: the mean of the five AUCs on the same resamples, as a summary. A
  resample where any run's AUC is undefined is left out of the mean.
- No run is tested against 0.5, and none is singled out.

## Also reported, with no interval

- Errors and right calls per run in each set. The errors on the 73 must be 26, 27, 35, 24 and 34 (job 1731043); the
  script stops otherwise.
- Per run on the 73: cells with tied u; cells whose call and P lie on opposite sides of 0.5; the mean u of the errors,
  of the right calls, and of the 27 Little kelp cells.

## Reading

- The 3-of-5 map is wrong on 20 of its 21 no-kelp calls here and on 11 of its 52 kelp calls, so set 1's AUC can be
  above 0.5 just because no-kelp calls are less sure than kelp calls. Sets 4 and 2 hold the call fixed (exactly, or on
  most cells), so they are the ones that say whether confidence finds errors within one kind of call. For a run that
  passes the floor in neither, the data cannot say.
- The cells were drawn where the 3-of-5 map and Kelpwatch disagree, which pulls P toward 0.5. These AUCs are not
  comparable with Q2b's 2024 AUCs (0.955 to 0.985, graded against Kelpwatch on every scored test-coast cell). For a run
  that sides with the 3-of-5 map, an error here means Kelpwatch was right.
- The five runs share cells and labels: they show the spread across seeds, not five replicates.
- The intervals condition on a clear label and cover the 218 disagreements of 2024 Q2 only. They ignore that 100 of the
  218 were labeled, so they are wider than needed, and percentile intervals for a rank statistic are approximate.
  Nothing here speaks to Little kelp cells, other years or other coasts.
- One labeler, who also built the model; the labels are taken as right. NAIP is one snapshot per place (24 May to 25
  June 2024) against April-to-June composites, so a change within the quarter counts as an error no confidence can
  foresee.

## Checks (`scripts/25_naip_confidence.py` stops if one fails)

- The key has the 100 disagreement rows (pairs rows 0 to 99), and the labels join it one to one on id. The labels,
  classes and positions match `estimate/pairs_labeled.csv` row by row.
- The five cells files share stations, x, y, roles and Kelpwatch labels. Every key station is in them, with the key's
  position, coast and Kelpwatch class.
- Each run's `pred` equals the key's call for it, 3 of 5 equals the key's OlmoEarth class, and P is between 0 and 1 on
  all 100 cells.
- The counts: 61 Kelp, 12 No kelp, 27 Little kelp and 0 Can't tell; 41 and 11, then 20 and 1, by direction; the five
  error counts above.

## Outputs

`results/hand_labels_2024/confidence/` on AICR (the job stops if it exists): `confidence_cells.csv` (one row per labeled
disagreement), `confidence_auc.csv` (one row per set and run, plus the means) and `results.json`.

## In the same job, outside item 7

- Copies the 2024 inputs that live only on scratch (purged after 30 days untouched) to `~/kelp_inputs_2024/`, with a
  `SHA256SUMS` file: the five base runs' and the first Studio run's 2024 Q2 cells files, the KD and NDVI cells files,
  `labels_cells.nc`, ts_base_0's 2024 Q2 P(kelp) maps (one 10 m grid per UTM zone), and each predict_2024 window's
  `metadata.json` and `items.json`. Item 7 reads none of these copies.
- Lists the Sentinel-2 scenes the predict_2024 windows used, for the SKeMa job (README item 5).
- The job checks that every source of these copies exists before anything runs. Both steps run even if item 7's script
  fails; the job then ends with an error.
