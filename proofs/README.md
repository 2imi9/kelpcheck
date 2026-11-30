# Proofs

Machine-checked proofs, in [Lean 4](https://lean-lang.org) with the Mathlib library, of the counting facts that two
of the project's decisions rest on. The Lean checker accepts a proof only if every step follows, so these hold for any
data, not just the cases tried. They are checked on AICR by `cluster/slurm/lean_proofs.sbatch`; the record of each
check is at the end of this page.

## The NAIP census (`KelpProofs/Census.lean`)

Over all 9,926 cells, "cells OlmoEarth gets right minus cells Kelpwatch gets right" comes only from the 218 cells
where the maps disagree. With A and B the labeled disagreements each map gets right, and U the ones labeled "?":

- `census_bounds`: whatever the truth on the "?" cells, the difference lies between A - B - U and A - B + U.
- `census_bounds_tight`: both ends can happen, so the labels alone give no narrower range.
- `census_decides_a`, `census_decides_b`: when the plan's rule picks a map, that map is right on more cells.

This takes the hand label as the truth on each labeled cell; whether the labels are right is a separate question
(the decoys and repeats in amendment 4 check that).

## The Q3 shift test (`KelpProofs/ShiftTest.lean`)

The Q3 plan compares the real alignment of SST and canopy with shifts of 8 to 89 quarters and gives
p = (1 + shifts at least as strong) / 83.

- `full_rank_count`: comparing each alignment with all of them is a valid test (at most c alignments can get
  p = c / total or less).
- `window_rank_count`, `q3_window_rate`: leaving out the shifts near 0, as the plan does, weakens that guarantee:
  with 97 quarters, no more than 18 alignments in 97 can get p < 0.05 (a valid test would allow 4). The next item
  shows the guarantee is in fact broken.
- `q3_floor_count`, `q3_floor_rate`: the statistic is the largest of 5 lags, so the 5 neighbouring alignments whose
  lags reach the strongest offset all beat every far shift and all get the smallest p, 1/83. Under the null that
  value comes up at least 5 times in 97, more than 1 in 20, not 1 in 83.
- `full_shift_never_below`: comparing with all 97 alignments is valid but then p is never below 5/97 (about 0.052).

These use an idealized statistic: in the code each lag drops its first quarters and the two missing SST quarters, so
the five values only nearly tie. [`exploratory_q3_calibration.md`](../protocols/exploratory/exploratory_q3_calibration.md) measures what the real code does.

## Not covered

The bootstrap intervals (Q2a, Q2b, the Q3 lag profile) and the first NAIP check's interval (from oe-inferencex) are
approximations that hold as samples grow; Lean does not help there. Each is described with its method in `docs/`.

## Check record

- AICR job 1927580 (2026-11-26; Lean v4.19.0, Mathlib v4.19.0): both files pass. Every result above is checked, with
  no `sorry` and only Lean's standard axioms (`propext`, `Classical.choice`, `Quot.sound`).
- The run before it (job 1926915) passed `ShiftTest.lean` but failed one step of `Census.lean`: in `hits_split`, a
  rewrite matched the wrong sum. That step now names the set it applies to.
