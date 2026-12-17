# Code map: from the numbered scripts to the package

Until November 2026 each step was a numbered script in `scripts/`, run by a numbered job in `cluster/slurm/`. Those
files are kept, unchanged, in `legacy/2026-11/` and at git tag `ran-2026-11`; the frozen protocols, the job logs and
the rest of `docs/` name them as they ran. The steps still in use now live in the `kelp` package, with the same code,
and run through one entry point from the repository root:

```bash
python -m kelp                 # list the commands
python -m kelp <command> --help
```

| Command | Module | Was |
|---|---|---|
| `kelpwatch` | `kelp/prep/kelpwatch.py` | `scripts/01_kelpwatch_subset.py` |
| `habitat` | `kelp/prep/habitat.py` | `scripts/02_habitat_stretches.py` |
| `labels` | `kelp/prep/labels.py` | `scripts/03_build_labels.py` |
| `sst` | `kelp/prep/sst.py` | `scripts/05_sst_anomalies.py` |
| `inspect`, `score` | `kelp/score.py` | `scripts/08_score_predictions.py inspect`, `score` |
| `index-baseline` | `kelp/baseline/index.py` | `scripts/20_index_baseline.py` (Q1) |
| `index-confidence` | `kelp/baseline/confidence.py` | `scripts/21_index_confidence.py` (Q2b control) |
| `prereg-pool` | `kelp/baseline/prereg.py` | `scripts/22_prereg_pool.py` (preregistered Q2b) |
| `handlabel-sample` | `kelp/handlabels/sample.py` | `scripts/23_hand_label_sample.py` |
| `handlabel-estimate` | `kelp/handlabels/estimate.py` | `scripts/24_hand_label_estimate.py` |
| `naip-confidence` | `kelp/handlabels/confidence.py` | `scripts/25_naip_confidence.py` (item 7) |
| `skema-compare` | `kelp/skema.py` | `scripts/26_skema_compare.py` (item 5) |
| `census-sample` | `kelp/handlabels/census_sample.py` | new: the NAIP census chips (amendment 4) |
| `census-estimate` | `kelp/handlabels/census_estimate.py` | new: the NAIP census result (amendment 4) |
| `q3` | `kelp/q3.py` | new: Q3, SST against canopy ([`prereg_Q3_sst.md`](../protocols/q3/prereg_Q3_sst.md)) |
| `q3-calibration` | `kelp/q3_calibration.py` | new: how far the Q3 shift test can be trusted ([`exploratory_q3_calibration.md`](../protocols/exploratory/exploratory_q3_calibration.md)) |
| `seed-summary` | `kelp/seeds.py` | `scripts/18_seed_summary.py` (Q2c with seeds; moved for the Landsat plan) |
| `landsat` | `kelp/landsat.py` | new: Landsat against Sentinel-2 ([`prereg_landsat.md`](../protocols/landsat/prereg_landsat.md)) |
| `independent` | `kelp/independent.py` | new: Planet September maps and SBC LTER divers ([`prereg_independent_refs.md`](../protocols/independent_refs/prereg_independent_refs.md)) |
| `benchmark` | `kelp/benchmark.py` | new: packages the random test sample ([`plan_random_test_sample.md`](../protocols/hand_labels/plan_random_test_sample.md), [results](random_test_sample.md)) |
| `benchmark-score` | `kelp/benchmark_score.py` | new: scores the baselines on it ([`plan_random_test_sample_comparisons.md`](../protocols/hand_labels/plan_random_test_sample_comparisons.md)) |
| `benchmark-model-score` | `kelp/benchmark_model_score.py` | new: scores the foundation models on it ([`plan_random_test_sample_models.md`](../protocols/hand_labels/plan_random_test_sample_models.md)) |

What changed in each module: the path hacks and file-path imports became package imports (`kelp.baseline.index`
is what the scripts loaded as `s20`, and so on), the main block became `main(argv)`, and the usage lines in the
docstrings name the new commands. The steps that take no arguments now refuse stray ones. Nothing else changed: the
same inputs give the same outputs. `cluster/slurm/check_package.sbatch` reruns seven steps from saved inputs on AICR
and compares their outputs with the archived ones byte for byte. Run on 2026-11-19 as AICR job 1854329 (2 min 12 s):
22 tests passed, all 13 commands imported, and all 14 output files and 4 results files equal the archived ones (the
results files once their recorded input paths are set aside). The log is in `aicr_results/2026-11-19_package_check/`.

Kept only in `legacy/2026-11/`, since those analyses are finished: Planet on the grid (04), the Studio uploads and
areas (06, 07), the review list (09), Studio maps for inferenceX (10, 11), Q2c and the seed analyses (12 to 18) and
the brainstorm figures (19). Copy one back into the package if it is needed again.

Job files: the ones that call no numbered script stay in `cluster/slurm/` (setup, smoke, windows, imagery, check,
fit, eval, canopy recall, kelp outside habitat, scratch backup). The rest moved to `legacy/2026-11/cluster/slurm/`.
`cluster/slurm/seed_run.sbatch` is `14_seed_run.sbatch` with its scoring line now `python -m kelp score`; it is the
template for new training runs. The cluster tools (`cluster/*.py`) run in the rslearn and SKeMa environments and stay
where they are.

`kelp/config.py`, `metrics.py`, `rasters.py` and `indices.py` are unchanged, so the SHA-256 checks in the legacy job
files still hold for them.

`cluster/slurm/00_setup.sbatch` now syncs the `ml` extra too (scikit-learn), which the package and its tests import;
the environment on AICR already has it.
