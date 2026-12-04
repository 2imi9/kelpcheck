# Our own kelp runs on AICR: no pixel filter over the ocean

Why: Studio's prediction export leaves most open water and the densest kelp empty (README, Ai2 question 9), so
precision and the open-water false kelp cannot be measured from it. Here every pixel of every window over the sea
polygon gets a float32 P(kelp), and a gate fails the job if any sea pixel is empty.

Three runs, all on the same labels, splits, windows and April to June periods, scored on the same 30 m cells:

| Run | Encoder | What it answers |
|---|---|---|
| `studio_tiny` | Studio's own fine-tuned Tiny v1.2 weights, loaded into our pipeline | Was the gap Studio's export? Same model, no filter. Also checks our pipeline: its test F1 should be near Studio's 0.915. Only if `01_smoke` reports the weights load (exact keys and shapes). |
| `oe12_tiny` | Tiny v1.2, retrained here | Our pipeline vs Studio's, encoder held fixed |
| `oe13_base_p4` | **v1.3 Base** (allenai/OlmoEarth-v1_3-Base, pinned revision) | Does the newer, bigger model help? |

Recipe source: a read of rslearn 0.1.19, olmoearth-pretrain-minimal 0.1.5 and Studio's runner (olmoearth_runner
0.1.14) on 27 Oct 2026. v1.3 Base loads through `olmoearth-pretrain-minimal` 0.1.5 with `embedding_size: 768`
set by hand (rslearn has no v1.3 entry yet). What keeps every pixel: rslearn's Planetary Computer Sentinel-2 source
with `harmonize: true` (clamps dark pixels to 1 instead of 0), `min_matches: 1`, our own writer (no Studio mask, no
uint8 top-k export), float32 outputs, batch 1 at prediction, and `export_maps.py`'s gate.

## Files

| File | What |
|---|---|
| `env.sh` | paths, caches, versions; sourced by every job |
| `config.json` | rslearn dataset: Sentinel-2 L2A 12 bands, 3 x 30 days from 1 April, label and output layers |
| `make_windows.py` | `label_q2` (726 windows, one per Studio task) and `predict_<year>` (1280 m grid over the sea polygon) |
| `check_dataset.py` | gate: never-prepared windows, holes, unfinished groups, zeros and ones per band |
| `model_v13.yaml`, `model_tiny.yaml` | the two encoders; Studio's recipe otherwise (patch 4, UNet decoder, batch 24, lr 1e-4) |
| `model_studio.yaml`, `time_order.py` | Studio's own weights: model_tiny.yaml plus a transform that feeds the periods newest first, the order Studio's older rslearn stored them in |
| `studio_ckpt.py` | puts Studio's checkpoint into an rslearn checkpoint; fails unless every key and shape matches |
| `coverage.py` | which of the 3 periods saw each pixel, on a zone grid |
| `export_maps.py` | P(kelp) per UTM zone for scripts 08, 10, 11; the gate: fails on a missing zone, an empty sea pixel, or a sea pixel no period saw |
| `compare_studio.py` | which rule emptied Studio's map: our confidence and our darkest band on Studio's empty pixels |
| `slurm/00` to `06` | setup, smoke, windows, imagery, check, fit, eval (test + predict) |
| `slurm/seed_run.sbatch` | one training run, its 2024 prediction and score (was `14_seed_run.sbatch`; scores with `python -m kelp score`) |
| `slurm/check_package.sbatch` | checks the `kelp` package: tests, and seven steps rerun from saved inputs against the archived outputs |
| `landsat_layer.json`, `model_tiny_l8.yaml`, `model_tiny_s2l8.yaml`, `landsat_smoke.py`, `slurm/landsat_*.sbatch` | the Landsat plan ([`prereg_landsat.md`](../protocols/landsat/prereg_landsat.md), amendment 1): the layer (USGS M2M; the first, AWS version kept as `landsat_layer_aws.json`), the two new arms, and the dataset copy, smoke test, download and gate jobs. The smoke and download jobs need `~/.usgs_m2m` (mode 600) with `M2M_USERNAME` and `M2M_TOKEN` |
| `slurm/predict_years.sbatch` | trained runs on more years: predict, map with the gate and score (RUNS, YEARS, COVER_LAYER on the submit line) |
| `slurm/independent.sbatch` | the independent-reference comparison ([`prereg_independent_refs.md`](../protocols/independent_refs/prereg_independent_refs.md)): Planet and SBC LTER divers |
| `model_base12.yaml`, `slurm/size_results.sbatch`, `slurm/size_naip_chips.sbatch`, `slurm/size_naip_estimate.sbatch` | the model-size plan ([`prereg_model_size.md`](../protocols/model_size/prereg_model_size.md)): OlmoEarth v1.2 Base with Tiny's recipe (runs `sz_b12_<seed>` through `seed_run.sbatch` and `predict_years.sbatch`), then the Kelpwatch results (`size_results`), the NAIP chips (`size_naip_chips`) and the NAIP estimate (`size_naip_estimate`) |
| `tune/`, `model_*_tuned.yaml`, `slurm/tune_*.sbatch`, `slurm/size_tuned_*.sbatch` | the tuned model-size plan ([`prereg_model_size_tuned.md`](../protocols/model_size/prereg_model_size_tuned.md)): the training-settings search's candidate files and run lists (`tune/`, with the tuner's round-2 choice in `round2_tuner.md`), its fits (`tune_fit`, an array of fit-only runs on B200 nodes) and its score after each round (`tune_score`, `python -m kelp tune`); the picks (`model_tiny_tuned.yaml`, used by the runs `tu_tiny_<seed>` through `seed_run.sbatch`, and `model_base12_tuned.yaml`, which no run uses since Base kept its settings); decision K2 and the Kelpwatch lines (`size_tuned_results`, `python -m kelp size-tuned`); the NAIP chips of sets D, E and F (`size_tuned_naip_chips`, `python -m kelp size-tuned-naip-sample`); decision N2 and the NAIP lines, once the labels of sets L, M, N, D, E and F are committed (`size_tuned_naip_estimate`, `python -m kelp size-tuned-naip-estimate`) |
| `slurm/backup_scratch_update.sbatch` | brings the /home copy of scratch up to date (new and changed files; replaced copies kept as `.pre-2026-11-27`) |

The other numbered jobs (07 and 08 for scoring the first runs, 11 to 28 for the analyses) and the scripts they call
are in `legacy/2026-11/`, as they ran; see `docs/code_map.md`. Older commands in this file name them by those paths.

## Layout on AICR

`~/kelp_thesis` holds the code (this project; `data`, `studio_upload`, `outputs` and `.venv` are links into
scratch). `/scratch/qi_zim_neu/kelp_thesis` holds `stage/` (the transfer), `inputs/` (Studio downloads),
`venv_rsl`, `venv_thesis`, `weights/`, `rsl_dataset/`, `runs/`, `ix/`, `maps/`, `checks/`. Logs: 00_setup writes
`stage/kt-setup-<id>.out` (it starts before the home tree is filled); every other job writes
`~/kelp_thesis/slurm/<job>-<id>.out`. A file 00_setup replaces in the home tree is kept as `<name>.pre-<jobid>`.
Scratch purges files untouched for 30 days: copy results back within the month.

Copies made on 2026-11-12, before the first purge could reach the October files:
- On AICR, `~/kelp_scratch_backup_2026-11-12/` (17 GB; `slurm/29_backup_scratch.sbatch`, job 1756749): everything under
  the scratch folder except `uv-cache`, the venvs, `hf`, `tmp` and `stage`. Each folder's file count and total bytes
  matched scratch. To use a copy after a purge, copy it back to the same place on scratch.
- On the Mac, `aicr_results/2026-11-12_scratch_backup/` (7.3 GB, not in git): `runs/` and `results/`, with the same
  file counts and bytes as on AICR.
- On 2026-11-27 the AICR copy was brought up to date (`slurm/backup_scratch_update.sbatch`, job 1932786): 668 new or
  changed files (the NAIP census results, the Q3 outputs, two data files, the package check), every folder then matching
  scratch. The Landsat dataset `rsl_landsat` is a fresh copy of `rsl_dataset` made the same day (job 1932787).

## Steps, each needing the owner's go-ahead

One ssh connection per stage, and it runs only `sbatch`. Every dependent job has `--kill-on-invalid-dep=yes`, so a
failed stage cancels the rest of its chain instead of leaving it pending.

**Transfer (one Duo push).** One rsync of the project (no `.venv`, no `data/raw`), Studio's checkpoint and its
2024 and 2026 predictions, about 230 MB, into `stage/`. `/scratch/qi_zim_neu/kelp_thesis` already exists. From the
Mac (symlinks become real files through `--copy-links`):

```bash
S=/private/tmp/kt_stage; mkdir -p $S/inputs; ln -sfn "<repo>" $S/thesis
ln -sf ~/Downloads/Santa_Barbara_Kelp_Q2_Tiny_1280m_p4.zip "$HOME/Downloads/Santa_Barbara_Kelp_Q2_Tiny_1280m_p4--04-01-2026--06-30-2026--SBC_Kelp_Coast_(Conception_to_Ventura).zip" "<repo>/data/raw/studio/Santa_Barbara_Kelp_Q2_Tiny_1280m_p4--04-01-2024--06-30-2024.zip" $S/inputs/
rsync -a --copy-links --exclude 'thesis/.venv' --exclude 'thesis/data/raw' --exclude '__pycache__' --exclude '.DS_Store' $S/ aicr:/scratch/qi_zim_neu/kelp_thesis/stage/
```

**Stage A: setup and smoke (2 jobs, 1 connection).** Both scripts come from `stage/`, because `~/kelp_thesis` is
filled by 00 itself.

```bash
ssh aicr 'T=/scratch/qi_zim_neu/kelp_thesis/stage/thesis/cluster/slurm; J0=$(sbatch --parsable $T/00_setup.sbatch) && J1=$(sbatch --parsable -d afterok:$J0 --kill-on-invalid-dep=yes $T/01_smoke.sbatch) && echo "setup $J0 smoke $J1"'
```

Read once when it is done (J0 and J1 are the printed ids):
`ssh aicr 'sacct -j J0,J1 -X -o JobID,Elapsed,State -n; tail -30 /scratch/qi_zim_neu/kelp_thesis/stage/kt-setup-J0.out; tail -60 ~/kelp_thesis/slurm/kt-smoke-J1.out 2>/dev/null'`.
The smoke log says whether Studio's weights load into our pipeline ("STUDIO WEIGHTS RUN IN OUR PIPELINE: yes").

**Stage B: data (3 submissions, 1 connection).** 02, then 03 as an array of 12 tasks (label_q2 plus 2016 to
2026) with two running at a time, then the 04 gate.

```bash
ssh aicr 'T=~/kelp_thesis/cluster/slurm; J2=$(sbatch --parsable $T/02_windows.sbatch) && J3=$(sbatch --parsable -d afterok:$J2 --kill-on-invalid-dep=yes $T/03_materialize.sbatch) && J4=$(sbatch --parsable -d afterok:$J3 --kill-on-invalid-dep=yes $T/04_check.sbatch) && echo "windows $J2 imagery $J3 check $J4"'
```

**Stage C: one model at a time.** Submit a Stage C line only after 04 has passed and the previous Stage C chain has
finished: one GPU at a time, never more than three jobs queued. `E=` must stay inside the quotes, or the job falls
back to the v1.3 defaults. v1.3 Base:

```bash
ssh aicr 'T=~/kelp_thesis/cluster/slurm; J5=$(sbatch --parsable $T/05_fit.sbatch) && J6=$(sbatch --parsable -d afterok:$J5 --kill-on-invalid-dep=yes $T/06_eval.sbatch) && J7=$(sbatch --parsable -d afterok:$J6 --kill-on-invalid-dep=yes $T/07_score.sbatch) && echo "fit $J5 eval $J6 score $J7"'
```

Retrained Tiny control:

```bash
ssh aicr 'T=~/kelp_thesis/cluster/slurm; E=--export=ALL,RUN_NAME=oe12_tiny,MODEL_YAML=/home/qi_zim_neu/kelp_thesis/cluster/model_tiny.yaml,OUTPUT_LAYER=out_oe12_tiny; J5=$(sbatch --parsable $E $T/05_fit.sbatch) && J6=$(sbatch --parsable $E -d afterok:$J5 --kill-on-invalid-dep=yes $T/06_eval.sbatch) && J7=$(sbatch --parsable $E -d afterok:$J6 --kill-on-invalid-dep=yes $T/07_score.sbatch) && echo "fit $J5 eval $J6 score $J7"'
```

Studio's own weights (only if the smoke log says yes; no fit, 2 submissions):

```bash
ssh aicr 'T=~/kelp_thesis/cluster/slurm; E=--export=ALL,RUN_NAME=studio_tiny,MODEL_YAML=/home/qi_zim_neu/kelp_thesis/cluster/model_studio.yaml,OUTPUT_LAYER=out_studio_tiny; J6=$(sbatch --parsable $E $T/06_eval.sbatch) && J7=$(sbatch --parsable $E -d afterok:$J6 --kill-on-invalid-dep=yes $T/07_score.sbatch) && echo "eval $J6 score $J7"'
```

For this run 06 tests both period orders (newest first, as Studio's older rslearn stored them, and oldest first),
prints both test accuracies, and predicts with the better one.

**Scoring Studio reruns (top-k 1).** Ai2 traced Studio's empty pixels to its top-k 2 export: GDAL reads band 4 (the
rank-2 score) as alpha, so confident pixels vanish. Reruns with top-k 1 and confidence on avoid it. Ai2 has since
pushed a fix to prod, so a fresh top-k 2 rerun should also be complete (still 4 bands; the scorer reads bands 1 and
2 either way); give it its own tag with `STUDIO_NAME=tiny_q2_p4_fix sbatch ...` in the ssh line below. Put the
downloads in a new local folder, send them with one rsync (one Duo push) into their own folder on scratch (the
names can equal the old top-k 2 downloads in `inputs/`, which stay untouched), then copy the job and submit in one
plain ssh (no Duo). `08_score_studio.sbatch` runs scripts 08 to 11 under the tag `tiny_q2_p4_k1` and gathers
everything in `results/studio_tiny_q2_p4_k1/` (cpu, 4 CPUs, 16 GB, about 10 to 20 min, 1 h limit):

```bash
K=/private/tmp/kt_studio_k1; mkdir -p $K   # put the two downloads here first
rsync -a $K/ aicr:/scratch/qi_zim_neu/kelp_thesis/inputs/studio_k1/
ssh aicr 'S=~/kelp_thesis/cluster/slurm/08_score_studio.sbatch; I=/scratch/qi_zim_neu/kelp_thesis/inputs/studio_k1; cat > $S && sbatch --parsable $S "$I/<2024 zip>:2024" "$I/<2026 zip>:2026"' < "<repo>/cluster/slurm/08_score_studio.sbatch"
```

**Bring results back (one Duo push).** Each 07 gathers its run's scores, figures, cells, maps (with the gate and
per-pixel period counts) and test logs (the like-for-like F1 against Studio's 0.915) in
`/scratch/qi_zim_neu/kelp_thesis/results/<run>/`. One rsync into a dated folder, so nothing on the Mac is
overwritten:

```bash
D="<repo>/aicr_results/$(date +%Y-%m-%d)"; mkdir -p "$D"
rsync -a aicr:/scratch/qi_zim_neu/kelp_thesis/results "$D/"
```

## Cost (estimates; the smoke job measures the real numbers)

| Job | Partition | CPU | GPU | Memory | Expected / limit | Scratch |
|---|---|---|---|---|---|---|
| 00 setup | cpu | 8 | 0 | 32 GB | 20 to 40 min / 1.5 h | about 12 GB (two venvs, weights 0.8 GB, caches) |
| 01 smoke | b200-devel (interactive) | 8 | 1 | 48 GB | 4 min measured (job 1566589) / 1 h | 3.0 GB measured (checks/smoke/<jobid>) |
| 02 windows | cpu | 4 | 0 | 16 GB | 2 to 5 min / 30 min | 20 MB |
| 03 imagery, 12 tasks, 2 at a time | cpu | 16 each | 0 | 32 GB each | 4 to 8 h in all / 6 h per task | about 4 to 5 GB |
| 04 check | cpu | 8 | 0 | 16 GB | 5 to 15 min / 1 h | none |
| 05 fit (per run) | b200-batch or rtx-batch | 16 | 1 | 96 GB | 0.5 to 2 h / 6 h | about 4 GB of checkpoints |
| 06 test and predict (per run) | b200-batch or rtx-batch | 8 | 1 | 48 GB | 15 to 40 min / 3 h | about 0.4 GB |
| 07 score (per run) | cpu | 8 | 0 | 32 GB | 20 to 40 min / 2 h | about 2 GB |

Totals for all three runs: about 6 to 9 GPU hours, one GPU at a time; about 30 GB of scratch; under 50 MB on /home
(logs and code). At most three submissions per stage (stage B's array has 12 tasks, 2 running at once), at most 40
CPUs at once. Connections: 1 rsync (Duo push) out, 5 ssh for the stages (A, B, and C for each of three runs), one
log read per finished stage, 1 rsync (Duo push) back. Network: Planetary Computer reads (about 0.3 million requests
across all years) and Hugging Face once for the weights. Risks: Planetary Computer rate limits (retries on; a query
that still fails stops 03 and the chain, and resubmitting resumes); scratch purge after 30 days; v1.3 has never run
through rslearn before (the smoke job tests it first).

## Known differences from Studio

- Labels: a 10 m pixel whose centre sits exactly on a 30 m cell edge goes to the east or north cell here, while
  Studio's rasterizer gave it to the west or south cell. Labels match Studio's off cell edges; `make_windows.py
  --ties ignore` sets disagreeing edge pixels to 255 as a check.
- Training hyperparameters Studio does not show (epochs, early stopping, flips) are inferred, so the retrained Tiny
  control can differ from Studio's model; the `studio_tiny` run uses Studio's exact weights.
- Prediction windows that lost a period (allowed here so no pixel is dropped) feed the Tiny models months in shifted
  slots; `export_maps.py` reports how many sea pixels were seen by fewer than 3 periods, and the maps keep a
  `periods_<EPSG>.tif` so they can be scored apart.
