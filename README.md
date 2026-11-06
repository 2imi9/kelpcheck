# KelpCheck: data and code

Code and data for "Can an Earth Foundation Model Map Kelp Forests, and Know Where It Is Wrong?"
Read `HANDOFF.md` first for the plan. This file covers what has been built and what changed.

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

### Q2c upload files (`studio_upload/q2c/`, AICR job 1601991, 30 Oct 2026)

Each file is `kelp_labels_Q2.geojson` byte for byte (val and test unchanged: 557 test, 63 val features), plus pool
Q2 tasks as `oe_split=train`, chosen by `scripts/12_q2c_uploads.py` (seed 0, matched on kelp cells; the record of
which tasks is `q2c_tasks.csv`). 100% = 1,036 kelp cells, all of pool_seen.

| File | Pool | Tasks | Blocks | Kelp cells | Absent cells |
|---|---|---|---|---|---|
| `kelp_labels_Q2_plus_seen_25.geojson` | pool_seen (west) | 15 | 4 | 349 | 1,779 |
| `kelp_labels_Q2_plus_unseen_25.geojson` | pool_unseen (middle) | 8 | 6 | 287 | 460 |
| `kelp_labels_Q2_plus_seen_100.geojson` | pool_seen (west) | 36 | 4 | 1,036 | 5,150 |
| `kelp_labels_Q2_plus_unseen_100.geojson` | pool_unseen (middle) | 46 | 8 | 1,004 | 3,137 |

The 100% pair is matched within 3%; the 25% pair is not (349 vs 287 kelp, 1,779 vs 460 absent), so run the 100%
pair first. Each file is its own dataset, imported and trained exactly like the first model, plus a rerun of
`kelp_labels_Q2.geojson` as the control for run-to-run noise. Score the arms on test_unseen, test_seen and test_far
only: script 08's all_held_out still counts the pools as held out. pool_unseen blocks sit next to test_unseen
blocks, so also report test_unseen away from them (`scripts/13_q2c_compare.py`, `cluster/slurm/12_q2c_compare.sbatch`).

Studio's own test scores cannot be compared across runs: the test pixel count changes from run to run even on
identical data (first model 515,814 pixels, 141,636 kelp; base rerun 526,770, 148,101 kelp; seen 100 512,643;
unseen 100 511,111), so Studio samples the test windows differently each time. Studio present-class F1: first
model 0.915, base rerun 0.897, seen 100 0.894, unseen 100 0.898.

Result, 2024 Q2 on our 30 m cells (top-k 2, water area; AICR jobs 1603739 to 1603741, tags `q2c_base_rerun`,
`q2c_seen100`, `q2c_unseen100`; 23,712 of 23,712 cells covered in each). One training run per model:

| Model | test_unseen F1 (P / R) | test_far F1 (P / R) |
|---|---|---|
| First model (`tiny_q2_p4_fix`, same labels as the base rerun) | 0.931 (0.989 / 0.879) | 0.540 (0.942 / 0.379) |
| Base rerun | 0.901 (0.987 / 0.829) | 0.307 (0.940 / 0.184) |
| Plus seen 100 | 0.892 (0.993 / 0.810) | 0.360 (0.934 / 0.223) |
| Plus unseen 100 | 0.911 (0.993 / 0.841) | 0.501 (0.956 / 0.340) |

test_seen has 2 kelp cells in 2024, so its F1 means nothing. Paired comparison on the same 21,775 cells (AICR job
1603847, `outputs/q2c_compare_2024Q2_vs_q2c_base_rerun.csv`; F1 difference with a 95% interval from 2,000 paired
resamples of along-shore runs, which covers which runs are tested, not retraining):

| Group (runs) | First model minus base rerun (same labels) | Unseen 100 minus base rerun | Unseen 100 minus seen 100 |
|---|---|---|---|
| test_unseen (12) | +0.030 [0.015, 0.120] | +0.010 [-0.004, 0.095] | +0.019 [0.009, 0.043] |
| test_far (22) | +0.233 [0.082, 0.354] | +0.194 [0.107, 0.250] | +0.142 [0.056, 0.231] |
| test_unseen within 1 km of a pool_unseen cell (6) | +0.023 | +0.008 | +0.004 [-0.003, 0.021] |
| test_unseen 1 to 3 km (12) / over 3 km (5) | +0.029 / +0.041 | +0.005 / +0.017 | +0.023 / +0.034 |

Reading: the unseen arm beats the seen arm on these trained models, most on the far coast, which neither arm
trained on. But retraining on the same labels moved F1 more (far coast 0.54 to 0.31), so with one run per arm the
gain cannot be put down to where the labels came from; Q2c needs several runs per arm. The gain is not concentrated
next to the pools (+0.004 within 1 km), so it is not local leakage from neighbouring beds. Precision is 0.93 to
1.00 in every model; all the differences are recall, as if each run picks its own operating point (whether the
missed cells are thin kelp is not yet checked).

Threshold-free check (AICR job 1604259, `scripts/14_q2c_threshold_free.py`, `outputs/q2c_threshold_free_2024Q2.csv`,
`q2c_canopy_recall_2024Q2.csv`; same cells, runs and draws as above). `prob` is the cell's mean P(kelp); F1 at
Kelpwatch's count calls exactly as many cells as Kelpwatch has kelp (precision = recall), a matched operating point
that uses the kelp total but not which cells:

| Far coast (256 kelp cells, chance AP 0.047) | F1 as called | AP of prob | F1 at Kelpwatch's count (prob) |
|---|---|---|---|
| First model | 0.540 | 0.889 | 0.824 |
| Base rerun | 0.307 | 0.805 | 0.754 |
| Plus seen 100 | 0.360 | 0.868 | 0.793 |
| Plus unseen 100 | 0.501 | 0.868 | 0.785 |
| Unseen minus seen (paired) | +0.142 [0.056, 0.231] | -0.001 [-0.017, +0.040] | -0.008 [-0.030, +0.041] |
| First model minus base rerun | +0.233 [0.082, 0.354] | +0.085 [+0.027, +0.175] | +0.070 [+0.018, +0.164] |

Middle coast (1,302 kelp cells): F1 as called 0.89 to 0.93, F1 at Kelpwatch's count 0.93 to 0.95, AP 0.987 to
0.993; unseen minus seen AP -0.000 [-0.001, +0.025].
Reading: (1) the two Q2c arms rank far-coast cells about equally well (a ranking effect up to about +0.04 AP is not
ruled out); the unseen arm's higher F1 as called comes from where it puts its call. The same-labels gap is larger
than any arm difference, so with one run per arm Q2c is neither shown nor ruled out. The far coast got labels from
neither arm; on the middle coast, where the unseen labels came from, every model is near ceiling and the arms differ
as called (+0.019 [0.009, 0.043]) but not at the matched point (-0.002 [-0.008, +0.025]). The arms are matched on
kelp only (the seen arm adds 5,150 no-kelp labels against 3,137), so the label mix may shift the operating point as
much as the coast. (2) On the far coast every model ranks far above chance (AP 0.80 to 0.89 against 0.05) and
reaches F1 0.75 to 0.82 at the matched point, against 0.31 to 0.54 as called, so much of the far-coast gap is where
the call sits; the rest is ranking (AP 0.80 to 0.89 against 0.99 on the middle coast). On the middle coast the call
is near its matched point. With 2026's over-calling, the call carries neither across years nor across coasts.
(3) Retraining moves the ranking too (first model minus base rerun: far-coast AP +0.085 [+0.027, +0.175]); the base
rerun is the low one. (4) kelp_frac (share of 10 m pixels called kelp) is thresholded at the pixel level, so its
"AP" mixes in the operating point; there the arms differ (+0.137 [+0.010, +0.291]). Missed kelp sits in the thin
and middle canopy bins: of the far-coast cells the unseen arm finds and the seen arm misses, 10 are 20 to 40%
canopy, 15 are 40 to 60% and 5 are 60%+. Far-coast kelp sits in 9 of 22 runs and one block (244_3850) holds 57 to
75 of each model's misses, so far-coast results rest on a few beds.

Threshold transfer (AICR job 1604383, `scripts/16_threshold_transfer.py`, `outputs/threshold_transfer*_2024Q2.csv`).
A cell is called kelp when its mean P(kelp) >= t. Far coast (256 kelp cells, 22 runs, 13 of them without kelp):

| Model | as called | t from val (west) | t from the middle coast | 2 labeled far-coast runs | 8 labeled runs | best t |
|---|---|---|---|---|---|---|
| First model | 0.540 | 0.572 (t 0.45) | 0.771 (t 0.23) | 0.739 | 0.780 | 0.830 (t 0.11) |
| Base rerun | 0.307 | 0.189 (t 0.56) | 0.657 (t 0.22) | 0.621 | 0.707 | 0.760 (t 0.08) |
| Plus seen 100 | 0.360 | 0.349 (t 0.45) | 0.741 (t 0.13) | 0.762 | 0.762 | 0.814 (t 0.06) |
| Plus unseen 100 | 0.501 | 0.462 (t 0.47) | 0.745 (t 0.23) | 0.744 | 0.740 | 0.795 (t 0.10) |

Labeled-run columns: median F1 on the runs not labeled, over every pair of runs (231) or 500 random sets of 8, only
draws whose runs hold kelp (66% of pairs, all sets of 8; over all draws the median is 3 kelp cells per pair and 87
per set of 8). The other columns are single whole-coast values. Among pairs with kelp, a local threshold beats the
val threshold in 80 to 100% of pairs (64% for 3 of 4 models when the pair holds only 1 to 9 kelp cells), by a median
+0.17 to +0.52; the 10th percentile over pairs is 0.22 to 0.49. Calling the k runs' kelp share instead (no threshold
search) fails (0.34 to 0.55): kelp is too patchy for a share from a few runs to carry. Middle coast: as called 0.89
to 0.93, val 0.88 to 0.93, best 0.94 to 0.96; local labels add +0.01 to +0.04.
Reading: the threshold that suits the west coast's val cells (t 0.45 to 0.56) is too strict on the far coast (best
t 0.06 to 0.11) and costs only 0.02 to 0.06 F1 on the middle coast (best t 0.13 to 0.23). The middle coast's
threshold recovers most of the far-coast gap (0.66 to 0.77, still 0.05 to 0.10 short of best; for the unseen arm
the middle coast is not a new coast), and labels from 2 runs (about 4 km of shore) recover most of it when the runs
hold kelp, with wide spread. Even at the best t the far coast stays below the middle (0.76 to 0.83 against 0.94 to
0.96), so not all of the gap is the threshold. The low far-coast t may follow from the labels as much as the coast:
Kelpwatch calls kelp from 20% canopy, the call needs half the cell mapped as kelp, and thin kelp (where Kelpwatch is
least certain) is 59% of far-coast kelp against 29% on the middle coast. Training labels (Q2c, from the middle
coast) and threshold labels (far coast) were not tested like for like. Caveats: one year (2024), Kelpwatch as the
reference, one run per model, and the val set is effectively one western run.

Disagreement between retrained models as an error flag (AICR job 1604397, `scripts/17_disagreement.py`,
`outputs/disagreement_studio4_2024Q2.csv`; the four Studio models; flags from the other three models only; AUC for
the target model's errors against Kelpwatch). Over whole coasts the model's own confidence (1 - |2P - 1|) already
ranks its errors very well (AUC 0.93 to 0.96 middle, 0.98 far; 63 to 86% of errors in the 10% least confident
cells on the middle coast, 94 to 97% on the far coast; helped by easy open water, about 95% of far-coast cells).
That includes the far-coast thin misses: at least 91% of them are in the least confident 10%. Disagreement mostly
does not beat own confidence over whole coasts (one exception: base rerun, far coast, others_std +0.009 [+0.001,
+0.020]). Within thin kelp (20 to 40% canopy, where every error is a miss) confidence does not separate misses from
hits: AUC 0.40 to 0.65 middle and 0.12 to 0.19 far, which only says the few thin hits (14 to 32 far-coast cells)
are less confident than the misses. There disagreement beats own confidence in 9 of 24 model-flag rows (e.g. base
rerun, far coast, +0.42 to +0.54), on 9 to 10 runs, so roughly. Reading: confidence says "check here" for thin
kelp, not "this one is a miss". The flags come from three other single runs on three label sets, not seeds. Not yet
tabulated: the P values of the missed cells, and recall by canopy bin at lower thresholds.

### Q2c with seeds in our pipeline (AICR, 31 Oct 2026)

Tiny v1.2 retrained on AICR with `cluster/model_tiny.yaml` (Studio's recipe as far as it is known; checkpoint and
early stopping on val accuracy), 5 seeds per arm: base labels (`label_q2`), plus the seen 100 tasks (`q2c_seen100`)
or the unseen 100 tasks (`q2c_unseen100`), the same pool tasks as the Studio arms (`scripts/15_q2c_pool_csv.py`,
`cluster/slurm/15_q2c_windows.sbatch`, job 1604288: 36 and 46 windows, all with 3 periods). One GPU job per run
(`cluster/slurm/14_seed_run.sbatch`: fit, Studio's test split, 2024 prediction, script 08), runs `ts_<arm>_<seed>`,
jobs 1605188 to 1605903, 3 to 6 min each on one GPU; summary `scripts/18_seed_summary.py` (job 1606098,
`outputs/seed_runs_ts_2024Q2.csv`, `seed_arms_ts_2024Q2.csv`). Two false starts: job 1604287 died at epoch 5 with
"Too many open files" (fixed by raising the soft limit to 131072); job 1604502 shared tensors through the file
system instead, trained normally to epoch 75 in 4 minutes, then hung until its time limit (abandoned). Every run
covers 23,712 of 23,712 cells.

| 2024 Q2, mean (sd) over 5 seeds | Middle F1 as called | Middle AP | Far F1 as called | Far precision / recall | Far AP | Far F1 at Kelpwatch's count |
|---|---|---|---|---|---|---|
| Base | 0.949 (0.006) | 0.994 | 0.817 (0.033) | 0.74 / 0.92 | 0.934 (0.006) | 0.843 (0.010) |
| Plus seen 100 | 0.953 (0.003) | 0.993 | 0.852 (0.022) | 0.87 / 0.84 | 0.939 (0.012) | 0.861 (0.021) |
| Plus unseen 100 | 0.951 (0.002) | 0.993 | 0.830 (0.009) | 0.79 / 0.87 | 0.930 (0.010) | 0.838 (0.017) |

Exact permutation tests over seeds (252 splits, smallest possible p 0.008): no far-coast arm difference in F1 (as
called, at Kelpwatch's count, best, at the val threshold) or AP has p below 0.087 (seen minus unseen F1 +0.022,
p 0.087; AP +0.009, p 0.21). That is weak evidence, not proof of no effect: from the sds, seen-coast labels could
still add up to about 0.08 far F1 over the base (0.034 + 2.3 x 0.0178); for seen against unseen, the Q2c contrast
itself, the same rough estimate gives up to about 0.05 (0.022 + 2.3 to 2.5 x 0.0107). On the middle coast the base arm ranks very slightly better than
both arms (AP +0.001, p 0.016 and 0.024; F1 at the count +0.004, p 0.06 and 0.008), too small to matter; all
middle-coast F1 and AP differences are at most 0.006. Reading: at the 100% budget, in 2024, there is no detectable
effect of the extra labels' coast on F1 or AP on either test coast. The middle coast, the only one the unseen labels
came from, is at ceiling in every arm, and the far coast got labels from neither, so the design cannot show
local-label gains; the 25% budgets were not run. The operating point did move (corrected 31 Oct; this paragraph
first said no far-coast measure had p below 0.087). The seen arm calls kelp more strictly: far precision +0.13 over
the base (p 0.008) and +0.08 over the unseen arm (p 0.016), far recall 0.08 below the base (p 0.032); the unseen
arm's far recall is 0.05 below the base (p 0.024). The seen arm's far best threshold differs from the base's
(p 0.024) and the unseen arm's (p 0.032); base against unseen p 0.17. Middle-coast precision and recall shift the
same way by up to 0.03 (p 0.008 to 0.06). These p-values are uncorrected: script 18 runs 48 tests (8 measures, 3 pairs, 2 coasts), and with 252 splits no p can pass a Bonferroni bar of 0.001, so read the shifts as a consistent pattern, not a proven effect. The seen arm's extra no-kelp labels (5,150 against 3,137) or its coast
could cause the stricter calls (untested); the Studio seen arm did not show them. Base seeds range over 0.071 far F1 (0.775 to 0.846), about 3x tighter than the
0.23 between Studio's two runs on the same labels.

Against the Studio models on the same cells, our retrained Tiny scores higher on the far coast (F1 0.77 to 0.87 and
AP 0.916 to 0.949 in all 15 runs, against 0.31 to 0.54 and 0.805 to 0.889) and slightly on the middle coast (0.94
to 0.96 against 0.89 to 0.93). Most of the far-coast gap is the operating point: our runs trade precision (0.658 to
0.905, against 0.93 to 0.96) for recall, and at each model's best threshold the gap is about 0.06 (0.83 to 0.89
against 0.76 to 0.83). Against Studio's first model, on the same base labels, our base seeds average only 0.024
higher at the best threshold (0.854 against 0.830; 0.019 at Kelpwatch's count, 0.843 against 0.824), and ts_unseen_2
is below it (0.8298 against 0.8302); against the other three Studio models, arm for arm, 0.05 to 0.09. The doc's
claim 2, Figure 9 caption and Question 2 were reworded on this basis after an independent read-only audit (all
numbers had checked out; the framing overstated the gap). Our call is within 0.08 far F1 of its best threshold (median 0.02; far best t 0.41 to 0.73,
val t 0.56 to 0.71; `threshold_transfer*_2024Q2_ts.csv`), so the Studio models' threshold problem is smaller here,
not absent: the val threshold still costs up to 0.15 far F1 (ts_seen_0). The comparison is confounded: Studio's
first model's weights scored 0.54 from Studio's export and 0.63 in our pipeline (an earlier brief, Appendix A), so
about 0.09 is imagery and inference; the rest is training, where Studio's recipe, the imagery trained on, label
rasterization at cell edges and the checkpoint rule (ours: best val accuracy on 44 val windows) all differ. Cost
side: our runs call more kelp. Far-coast footprint about twice Kelpwatch's (ts_base_0: 0.466 against 0.230 km2; 62%
of sparse cells called kelp). Outside the habitat cells, for ts_base_0 in 2024 (`cluster/outside_habitat.py`, job
1605957; one of the two least precise runs, the other 14 not measured): 68.1 km2 on land (grass 38, trees 16,
built 8), 0.64 km2 at sea within 150 m of the beds, 0.54 km2 in open water, against 0.06 km2 of open water for
Studio's weights in 2024. Maps must be clipped to the sea, and open-water false kelp is a cost the cell scores do
not see.

Knowing where it is wrong, seed ensemble (`scripts/17_disagreement.py --tag tsbase`, the 5 base seeds, same labels):
own confidence ranks each run's errors with AUC 0.955 to 0.971 (middle) and 0.977 to 0.985 (far), and 80 to 99% of
errors fall in the 10% least confident cells. Over whole coasts, disagreement between the seeds is worse for every
run and flag (AUC minus own -0.006 to -0.347). Within thin kelp the base seeds' own confidence separates misses from
hits (AUC 0.90 to 0.94 middle, 0.68 to 0.82 far, on 12 to 27 errors), but the seen and unseen runs give 0.82 to
0.91 middle and 0.53 to 0.78 far (19 to 60 errors; `disagreement_tsall_2024Q2.csv`), and the Studio models 0.12 to
0.19 far: within thin kelp the AUC follows where the call sits more than the quality of the confidence. There
disagreement is mixed (one of 15 far-coast thin model-flag rows of the base seeds beats own confidence with an
interval above 0, on 9 runs).

Unseen years (`cluster/slurm/20_seed_years.sbatch`, job 1606156, 5.6 min on one GPU for 5 runs x 2 years; each base
seed's saved checkpoint, no retraining; `outputs/seed_runs_ts_2025Q2.csv`, `seed_runs_ts_2026Q2.csv`), mean (sd):
2025 middle F1 0.973 (0.002, P 0.96, R 0.99), far 0.882 (0.013, P 0.82, R 0.96); 2026 middle 0.801 (0.021, P 0.67,
R 0.99), far 0.794 (0.044, P 0.66, R 1.00). 2026 is over-called by every model so far (Studio's model: held-out
precision 0.605; its weights in our pipeline: 0.682). Kelpwatch shows little kelp that year (middle 0.155 km2
against 1.17 in 2024; far 0.026 km2), so the models over-map a low-kelp year or Kelpwatch misses kelp; it needs an
independent check.

Checkpoint rule (`cluster/model_tiny_kelpf1.yaml`: best checkpoint and early stopping on the validation kelp F1,
`val_present_classwise_f1`, instead of val accuracy; `14_seed_run.sbatch` with `BASE_YAML`; runs `ts_kelpf1_0` to
`_4`, jobs 1606238 to 1606251; summary job 1606252, `outputs/seed_arms_ts_2024Q2_ckpt.csv`): against the base seeds
(same seeds, same labels), far F1 0.816 (0.030) against 0.817 (0.033), precision 0.737 against 0.740, middle F1
0.948 against 0.949; every permutation p is 0.28 or more (smallest 0.286). For Tiny the checkpoint rule does not matter, so it does
not explain our runs' liberal operating point. The metric name works in rslearn 0.1.19, as model_v13.yaml assumes.

Figures for the brainstorm document's October 31 update (Figures 8 to 11 there; the figure numbers below are those old
ones). The brainstorm was later simplified for clarity: the old Figures 1, 2, 4, 5, 6 and 7 (accuracy bars, plan diagram,
sampling sketch, data sketch, Washington MUR example, OlmoEarth architecture) were cut, and the doc now has 8 figures:
1 calibration sketch, 2 Studio screenshots off Isla Vista, 3 threshold, 4 models, 5 confidence, 6 years, 7 Kelpwatch
history, 8 Planet. Script: `scripts/19_brainstorm_figures.py`
through `cluster/slurm/21_brainstorm_figures.sbatch` (CPU, under a minute; final job 1613000; all four figures 9 in wide, uncropped), from the per-cell files
and the CSVs above, written to `outputs/figures/brainstorm_{threshold,models,confidence,years}.png`. The log prints
every number the figures show. Job 1632585 added two charts, with the four above byte-identical:
`brainstorm_planet.png` (doc Figure 9; cells where Planet September and Kelpwatch Q3 call kelp, from
`outputs/planet_vs_kelpwatch.csv`: Planet kelp where Kelpwatch is 0 in 231 to 2,144 cells a year, yearly F1 0.13 to
0.73, 0.52 pooled; the brainstorm's earlier "F1 0.37" matches the mean of the yearly values) and `brainstorm_history.png`
(doc Figure 14; Kelpwatch Q2 canopy by stretch, 1984 to 2026, from `data/processed/canopy_by_stretch.csv`, no year over
25% missing; 2026 over 2024: west 0.32, middle 0.19, far 0.11). Both tables were sent to AICR as
`incoming/brainstorm/`. Packages: SciencePlots 2.2.2 ("science" style without LaTeX, grey scale) for all four
figures, scikit-learn 1.9.1 for AUC (`roc_auc_score`, equal to script 17's Mann-Whitney), SciPy 1.18.1
`stats.bootstrap` for intervals. They are the `figures` and `ml` extras in `pyproject.toml`; the job installs them once
with `uv sync --inexact` (job 1612882 added 6 packages and removed none; the lock before is
`archive/uv.lock.pre-figures-2026-10-31` here and `uv.lock.pre-1612882` on AICR). Two new numbers from the log:
Studio's first model run in our pipeline (`studio_tiny`) has far F1 0.627 (P 0.945, R 0.469); and on the far coast,
checking the cells with the highest P(kelp) first finds about as many errors in the top 10% as checking the least
confident first (95 to 99%), while on the middle coast it finds none.

Figure 10 (rewritten 31 Oct, job 1613000): (a) mean found-curves of the five base seeds; (b, c) rliable-style interval
plots. Intervals: 95% percentile over 1,000 resamples of along-shore runs (2 block columns), a cluster bootstrap with
`scipy.stats.bootstrap` on the run indices, the same resamples for every measure on a set of runs; resamples where a
measure is undefined are left out. Mean of the five base seeds in the first 10% of cells, least confident first: middle
0.856 (0.773 to 0.954, 12 runs), far 0.971 (0.852 to 1.000, 22 runs). Highest P(kelp) first: middle 0.000 (0.000 to
0.993), far 0.975 (0.368 to 1.000); paired difference middle +0.856 (-0.060 to +0.943), far -0.004 (-0.028 to +0.503).
So neither the far-coast tie nor the middle-coast gap holds up across resampled runs, while confidence stays at 77% or
more. The tie is at the 10% budget only: below about 8% the far-coast P(kelp) curves lag the confidence curves (read
off the figure, not computed). AUC of confidence for the errors, seed mean: middle 0.964 (0.953 to 0.978), far 0.982
(0.964 to 0.993). Far-coast thin kelp (151 cells in only 9 runs, so rough): mean AUC ours 0.738 (0.677 to 0.809; 1
resample dropped), Studio's 0.163 (0.061 to 0.280; 27 dropped, a model with no hit), ours minus Studio's +0.575 (+0.436
to +0.702). These intervals cover which runs are tested, not retraining. Earlier versions of these intervals (custom
resampling, jobs 1612611 and 1612634) differ only in the far-coast and thin-kelp draws.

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

## Changes from HANDOFF.md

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

### Studio upload settings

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

### Models trained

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

## Planet check: read this before using it

Planet and Kelpwatch agree only moderately on our cells (mean r = 0.44, F1 = 0.37 with Planet as reference).
It is not a bug: there is no polygon overlap and no position offset. They measure different things.
Planet marks any 3 m pixel with canopy, so where both see kelp Planet fills most of the 30 m cell (median
0.87 to 1.0 in seven of eight years; 0.52 in 2018) while Kelpwatch reports fractional cover (median 0.07 to
0.33). Each year 230 to 2,140 cells have Planet kelp where Kelpwatch says exactly 0, which fits Kelpwatch's
known misses in sparse canopy. So:
compare footprint with footprint when using Planet, and expect some "absent" training labels to be sparse kelp.

## Early look at Q3

`outputs/figures/q3_sst_vs_canopy.png`. The 2014 to 2016 warm event stands out: April to June canopy fell on the
middle and far coasts (Santa Barbara to Ventura 0.40 km2 in 2014, 0.01 in 2016) and came back later (0.40 in 2021),
while the west coast rose in 2015 (`data/processed/canopy_by_stretch.csv`). **2026 Q3 is the warmest quarter in the MUR record for the west stretch
(+2.6 C).** A same-quarter correlation with canopy is weak (Spearman -0.05 to -0.17). The real Q3 analysis
needs the seasonal cycle removed from canopy and lags tested.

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
   inference has run rslearn with the harmonization fix for months. All 2024 and 2026 numbers in this README are on
   the pixels Studio kept, which are the model's less confident ones, so they need recomputing on full coverage.
   The AICR smoke test agrees: Studio's own weights in our pipeline give a value at every pixel.

## Still to do

- Done: KD and NDVI as in Mora-Soto et al. 2020 (B11 >= 0.028 masked, KD = B6 - B4, Table 2 thresholds, checked
  against the paper's text) are in `scripts/20_index_baseline.py`; see "Q1: index baseline" below.
- Decide whether to extend past 2024: Kelpwatch and Sentinel-2 both cover 2025 and 2026 now, and 2026 is a
  record warm year.
- Done: preregistered Q2b test on 2025 and 2026. `prereg_Q2b_2025_2026.md`, frozen 2026-11-05, SHA-256
  `4d4326915a3a6b0f3aca68a6e42dda42baf05745a6279015ea555a0ed87856c9`, shared before running. Result:
  model better; see "Preregistered Q2b test" below.
- Independent check of errors: every "error" so far is a disagreement with Kelpwatch, not with field truth.
  - Started: blind hand labels on NAIP 2024. `prereg_hand_labels_2024.md`, frozen 2026-11-06, SHA-256
    `e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490`. Amendment 1,
    `prereg_hand_labels_2024_amendment1.md` (correct a suggested canopy mask instead of judging the class by eye), written
    before any label, frozen 2026-11-06, SHA-256 `8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c`.
    Amendment 2, `prereg_hand_labels_2024_amendment2.md` (each chip marked from its own contrast between water and
    kelp, glare kept apart; the labeler only checks), written before any label, frozen 2026-11-06, SHA-256
    `7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5`. Chips made (AICR job 1682812); labels next.
    See "Hand labels on NAIP 2024" below.
  - Still open: SBC LTER diver counts at mainland sites (field truth, but only at the scale of a site; Arroyo Quemado
    is on the middle coast and Mohawk on the far coast), and the Planet Dove maps already in hand (September, and also
    model-derived).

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

### Q2b control: model confidence against an index's distance from its cutoff (AICR job 1673218)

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

### Preregistered Q2b test, 2025 and 2026 (AICR job 1678245)

The preregistration is `prereg_Q2b_2025_2026.md`; it is frozen, and its SHA-256 is in "Still to do". The code is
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

### Hand labels on NAIP 2024 (AICR job 1682812; labels not done yet)

The protocol is `prereg_hand_labels_2024.md` with amendments 1 and 2 (`prereg_hand_labels_2024_amendment1.md`,
`prereg_hand_labels_2024_amendment2.md`). Each chip's cell is marked automatically: a pixel is canopy when its
near-infrared minus red is closer to the chip's kelp level than to the surrounding water's, and white pixels (glare,
foam) count as neither. The labeler checks the marking, corrects it if needed, and the class follows from the canopy
share of the visible pixels. The imagery is NAIP 2024 (0.6 m, four bands) from USDA's NAIP image
service (`apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer`). On the two test coasts it
was flown on 24, 27 and 29 May, 9 and 25 June, and 27 July 2024 (USDA's "2024 California Image Dates" layer). The
27 July strip, east of about 119.40 W at the east end of the far coast, falls outside Q2 and is left out. NAIP 2022
(flown 13 to 29 May 2022) is also in Q2, but the runs have no 2022 calls.

Steps:
1. Done: `scripts/23_hand_label_sample.py` via `cluster/slurm/25_hand_label_chips.sbatch` (AICR job 1682812, CPU,
   3 min 35 s, oe-inferencex 1.20.1), run on 2026-11-06 after the freeze. The three files went to AICR as a tar
   stream over plain ssh. Kept: all 4928 scored cells of the middle coast and 4998 of the 5476 of the far coast (the
   rest lie in the 27 July strip). The two maps differ on 218 of the 9926 kept cells (OlmoEarth kelp where Kelpwatch
   has none on 180, the reverse on 38), and `sample --other` drew 100 of them. That is more than a fifth of the
   disagreements, so inferenceX decides by the 95% interval, not the sign test. Chip set `830c1342a72bfe59`; key.csv
   SHA-256 `b19a27b7663976cac1ffd004a0a3dd32fb1e1a3880798fcf4941895845b14e94`. The key is in
   `/scratch/qi_zim_neu/kelp_thesis/results/hand_labels_2024/key/`, with a copy without the raw chips in
   `~/hand_labels_2024_key/` on AICR, and the log is `~/kelp_thesis/slurm/kt-chips-1682812.out` there.
2. Now: the chips are in `hand_labels/chips/` (150 PNGs and `index.js`, 101 MB; the set digest checked on the Mac).
   Open `hand_labels/label.html` in a browser (amendment 2's checking page, tested on generated stand-in chips, not
   on the real ones), click "Load chips" once and select all files in `hand_labels/chips/`, check every chip, save the
   CSV into `hand_labels/`, and record its SHA-256 here before the key is read. About 20 to 40 minutes. The first
   page, which judged classes by eye, is kept as `hand_labels/label_by_eye_superseded.html`; it was opened but saved
   no labels. Amendment 1's painting page was replaced in place by amendment 2's and saved no labels either.
3. `scripts/24_hand_label_estimate.py` via `cluster/slurm/26_hand_label_estimate.sbatch` (CPU, no network), written
   before any label existed, and updated for amendments 1 and 2 (the labels file, the check that each class follows
   from its canopy and white pixels, and the extra measures) before any label was saved. It checks the protocol, both
   amendments, the key and the labels against their SHA-256 (amendment 2's and the labels' go into the sbatch), checks
   the key's two maps against the base runs, fills `reference_class`, and runs `oe-inferencex estimate` and the other
   measures in the protocol and the amendments.
