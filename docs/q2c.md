# Q2c: where extra labels help

The Studio arms, then five seeds per arm in our pipeline, with the figures made from them. Moved from the README as
written.

## Q2c upload files (`studio_upload/q2c/`, AICR job 1601991, 30 Oct 2026)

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

## Q2c with seeds in our pipeline (AICR, 31 Oct 2026)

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
