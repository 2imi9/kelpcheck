"""Training-settings search of protocols/model_size/prereg_model_size_tuned.md, scored on the validation windows only.

For each size, candidate C0 is the current training settings, whose five runs exist (ls_s2_<seed> for Tiny, sz_b12_<seed>
for Base); C1 to C5, and in round 2 a possible F2, are cluster/tune/<size>_<candidate>.yaml, fitted by
cluster/slurm/tune_fit.sbatch from cluster/tune/round1.txt and round2.txt (one line per run: name, seed, file).

Each run's fit log gives e*, the first epoch where the run's own checkpoint metric is highest (the epoch best.ckpt holds:
rslearn saves it only on a strict improvement), and S, the mean validation kelp F1 (val_present_classwise_f1) over the
epochs e* - 2 to e* + 2 that exist. A run whose log has a NaN loss, or a NaN kelp F1 or checkpoint metric, scores 0, as
does a run named with --failed-twice. A candidate's score is its mean S, and sd is the sample standard deviation of C0's
five S values, at least 0.005. Where challengers, or the two finalists, are within 0.25 sd of the highest mean, the
earliest in the order C1, ..., C5, F2 counts as the highest.

Round 1: a size whose challengers all have a mean S at or below C0's keeps C0; otherwise its top challenger is finalist
F1, which runs seeds 2, 3 and 4, and the tuner may name an F2 if round 1 took at most 100 GPU minutes. Round 2 checks
that round 1 comes out the same, checks round2.txt and any F2 file against it, and gives the pick: the higher finalist
replaces C0 only if its mean S is above C0's by more than sd and its S beats C0's on at least 3 of their 5 shared seeds
(2 of 3 for F2).

Every run's config must be its listed file with only its seed set, and every scored search fit's job must be in the
sacct listing under its round's name, so that no fit is left out of the GPU minutes.

Input:  <runs>/<run>/lightning_logs/version_0/metrics.csv   each run's fit log (a test log is never read)
        <runs>/<run>/fit_done.txt                            written by tune_fit.sbatch once a search fit returned
        <configs>/<run>.yaml                                 each run's config
        --sacct <file>                                       sacct -X -n -P -o JobID,JobName,State,ElapsedRaw,NodeList
                                                             for every search fit job (named kt-tune1 or kt-tune2)
        outputs/tune/round1/results.json                     in round 2, round 1's result
Output: outputs/tune/round<k>/results.json     every run's numbers, each candidate's mean S, sd, round 2 and the pick
        outputs/tune/round1/for_tuner.json     what the tuner sees for its round-2 choice
        outputs/tune/round<k>/inputs/<run>/    a copy of each fit log, config and fit_done.txt read

    python -m kelp tune --round 1 --runs $MANAGEMENT_DIR/$PROJECT_NAME --configs $PROJ/configs --sacct <file>
"""

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from kelp import config as C

PLAN = "protocols/model_size/prereg_model_size_tuned.md"
LISTS = {1: "cluster/tune/round1.txt", 2: "cluster/tune/round2.txt"}
SIZES = ("tiny", "base")
CURRENT = {"tiny": "cluster/model_tiny.yaml", "base": "cluster/model_base12.yaml"}  # C0's files
C0_RUNS = {"tiny": [f"ls_s2_{s}" for s in range(5)], "base": [f"sz_b12_{s}" for s in range(5)]}
ORDER = ("C0", "C1", "C2", "C3", "C4", "C5", "F2")
CHALLENGERS = ORDER[1:6]
KELP_F1 = "val_present_classwise_f1"
SD_FLOOR, TIE, F2_MAX_ROUND1_MINUTES = 0.005, 0.25, 100
C0_SEEDS, ROUND1_SEEDS, F1_SEEDS, F2_SEEDS = (0, 1, 2, 3, 4), (0, 1), (2, 3, 4), (0, 1, 2)
JOBS = {"kt-tune1": 1, "kt-tune2": 2}  # the fit jobs' names: the round each belongs to
NAME = re.compile(r"hp_(tiny|base)_(c[1-5]|f2)_([0-4])")
# The plan's menu for F2; everything else stays as in the size's current file.
PLATEAU = {"class_path": "rslearn.train.scheduler.PlateauScheduler",
           "init_args": {"factor": 0.2, "patience": 2, "min_lr": 0, "cooldown": 10}}
COSINE = "rslearn.train.scheduler.CosineAnnealingScheduler"
FREEZE = {"class_path": "rslearn.models.olmoearth_pretrain.optimizer.SimpleFreeze",
          "init_args": {"module_selector": ["model", "encoder", 0], "unfreeze_at_epoch": 3}}
F2_LR, F2_DECAY, F2_EPOCHS = (1e-5, 3e-5, 5e-5, 1e-4, 2e-4, 3e-4), (0.65, 0.75, 0.8, 0.9), (50, 100)


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read_list(path):
    """One round's runs: a line 'hp_<size>_<candidate>_<seed> <seed> cluster/tune/<size>_<candidate>.yaml' per run (the
    fit job takes line i as its array task i, so no blank or comment lines)."""
    runs = []
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        parts = line.split()
        m = NAME.fullmatch(parts[0]) if len(parts) == 3 else None
        if not m or parts[1] != m[3] or parts[2] != f"cluster/tune/{m[1]}_{m[2]}.yaml":
            raise ValueError(f"{path} line {i} is not 'hp_<size>_<candidate>_<seed> <seed> <its file>': {line!r}")
        runs.append({"run": parts[0], "size": m[1], "cand": m[2].upper(), "seed": int(m[3]), "file": parts[2]})
    if len({r["run"] for r in runs}) != len(runs):
        raise ValueError(f"{path} lists a run twice")
    return runs


def seeded(text, seed):
    """A listed file's text with its seed line set, as tune_fit.sbatch and seed_run.sbatch write a run's config."""
    out, n = re.subn(r"(?m)^seed_everything: 0$", f"seed_everything: {seed}", text)
    if n != 1:
        raise ValueError("expected one line 'seed_everything: 0'")
    return out


def run_config(path):
    """A run's seed and checkpoint metric, from its config (one ManagedBestLastCheckpoint, which must maximize)."""
    cfg = yaml.safe_load(Path(path).read_text())
    ck = [c.get("init_args") or {} for c in cfg["trainer"]["callbacks"]
          if c["class_path"].endswith(".ManagedBestLastCheckpoint")]
    if len(ck) != 1 or ck[0].get("mode") != "max":
        raise ValueError(f"{path}: expected one ManagedBestLastCheckpoint with mode max")
    return int(cfg["seed_everything"]), ck[0]["monitor"]


def training_settings(cfg):
    """Takes the settings the search may change out of a parsed config, which keeps everything else: the optimizer's
    arguments, the schedule, the epochs, clipping, early stopping's and the checkpoint's arguments, and a SimpleFreeze
    callback if there is one."""
    m, t = cfg["model"]["init_args"], cfg["trainer"]
    freeze = [c for c in t["callbacks"] if c["class_path"] == FREEZE["class_path"]]
    t["callbacks"] = [c for c in t["callbacks"] if c["class_path"] != FREEZE["class_path"]]
    stop = [c for c in t["callbacks"] if c["class_path"] == "lightning.pytorch.callbacks.EarlyStopping"]
    ck = [c for c in t["callbacks"] if c["class_path"].endswith(".ManagedBestLastCheckpoint")]
    if len(stop) != 1 or len(ck) != 1 or len(freeze) > 1:
        raise ValueError("expected one EarlyStopping, one ManagedBestLastCheckpoint and at most one SimpleFreeze")
    return {"opt": m["optimizer"].pop("init_args"), "sched": m.pop("scheduler"), "epochs": t.pop("max_epochs"),
            "clip": t.pop("gradient_clip_val", None), "stop": stop[0].pop("init_args"), "ck": ck[0].pop("init_args"),
            "freeze": freeze[0] if freeze else None}


def check_f2(path, size):
    """An F2 file must be its size's current file with only training settings changed, each from the plan's menu (the
    checkpoint on kelp F1; a cosine schedule to 0 over all the epochs with no early stop, or C0's plateau schedule with
    early stopping on kelp F1 at patience 20), and must differ from each of C1 to C5 in at least one of them."""
    cur, f2 = (yaml.safe_load(Path(p).read_text()) for p in (C.ROOT / CURRENT[size], path))
    training_settings(cur)
    s = training_settings(f2)
    if f2 != cur:
        raise SystemExit(f"{path} changes more than the training settings of {CURRENT[size]}")
    o, e = s["opt"], s["epochs"]
    stop = {"monitor": KELP_F1, "mode": "max"}
    cosine = s["sched"] == {"class_path": COSINE, "init_args": {"T_max": e, "eta_min": 0}} \
        and s["stop"] == {**stop, "patience": e}
    plateau = s["sched"] == PLATEAU and s["stop"] == {**stop, "patience": 20}
    if not (sorted(o) == ["layer_decay_rate", "lr", "num_layers"] and o["lr"] in F2_LR
            and o["layer_decay_rate"] in F2_DECAY and o["num_layers"] == 12 and e in F2_EPOCHS
            and s["clip"] in (None, 1.0) and s["ck"] == stop and s["freeze"] in (None, FREEZE) and (cosine or plateau)):
        raise SystemExit(f"{path} has a setting off the plan's F2 menu: {s}")
    for c in CHALLENGERS:
        if training_settings(yaml.safe_load((C.ROOT / f"cluster/tune/{size}_{c.lower()}.yaml").read_text())) == s:
            raise SystemExit(f"{path} repeats {c}")
    return s


def fit_log(path, monitor):
    """Per epoch, from a Lightning CSV fit log: the kelp F1, val_loss and the checkpoint metric; and whether the log has
    a NaN training or validation loss, or a NaN kelp F1 or checkpoint metric. Read as text, so an empty cell (a row of
    another kind) is never taken for a NaN."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    cols = list(dict.fromkeys(["epoch", "val_loss", KELP_F1, monitor]))
    if "train_loss" not in raw.columns or any(c not in raw.columns for c in cols) \
            or any(str(c).startswith("test_") for c in raw.columns):
        raise ValueError(f"{path} is not a fit log with train_loss and {cols}")
    val = raw[raw["val_loss"] != ""]
    if (val[cols] == "").to_numpy().any():
        raise ValueError(f"{path}: a validation row lacks one of {cols}")

    def num(s):
        return np.array([float(x) for x in s], dtype=float)  # float() reads 'nan' and refuses ''

    log = pd.DataFrame({"epoch": [int(x) for x in val["epoch"]], "kelp_f1": num(val[KELP_F1]),
                        "val_loss": num(val["val_loss"]), "monitor": num(val[monitor])})
    if not len(log) or list(log.epoch) != list(range(len(log))):
        raise ValueError(f"{path}: the validation epochs are not 0, 1, 2, ...")
    train = num(raw.loc[raw["train_loss"] != "", "train_loss"])
    nan = bool(np.isnan(train).any() or log[["kelp_f1", "val_loss", "monitor"]].isna().to_numpy().any())
    return log, nan


def score_run(log):
    """e*, the first epoch at the highest checkpoint metric, and S, the mean kelp F1 over e* - 2 to e* + 2 that exist."""
    i = int(np.argmax(log.monitor.to_numpy()))
    e = int(log.epoch.iloc[i])
    near = log[(log.epoch >= e - 2) & (log.epoch <= e + 2)]
    return {"epochs": len(log), "e_star": e, "S": float(near.kelp_f1.mean()),
            "max_kelp_f1": float(log.kelp_f1.max()), "val_loss_at_e_star": float(log.val_loss.iloc[i])}


def fit_done(path):
    """The 'key: value' lines tune_fit.sbatch writes once a fit returned."""
    return dict(line.split(": ", 1) for line in Path(path).read_text().splitlines() if line.strip())


def load_run(r, runs, configs, failed_twice):
    """One run's record. Its config must be its listed file with its seed; a search run is scored only once its fit
    returned (fit_done.txt), and may be named with --failed-twice only if it never did."""
    rec = {k: r[k] for k in ("run", "size", "cand", "seed")}
    d = Path(runs) / r["run"]
    done = d / "fit_done.txt"
    if r["run"] in failed_twice:
        if done.exists():
            raise SystemExit(f"{r['run']} finished its fit, so it cannot be named with --failed-twice")
        return {**rec, "status": "failed twice", "S": 0.0}
    if r["cand"] != "C0" and not done.exists():
        raise SystemExit(f"{r['run']}: no finished fit. Keep its folder under a new name and rerun its line once; "
                         "after a second failure, name it with --failed-twice")
    cfg = Path(configs) / f"{r['run']}.yaml"
    if cfg.read_text() != seeded((C.ROOT / r["file"]).read_text(), r["seed"]):
        raise ValueError(f"{cfg} is not {r['file']} with seed {r['seed']}")
    monitor = run_config(cfg)[1]
    if monitor != ("val_accuracy" if r["cand"] == "C0" else KELP_F1):
        raise ValueError(f"{r['run']}: its checkpoint metric is {monitor}")
    log, nan = fit_log(d / "lightning_logs" / "version_0" / "metrics.csv", monitor)
    if r["cand"] != "C0":
        rec["fit_done"] = fit_done(done)
    series = {"kelp_f1": log.kelp_f1.tolist(), "val_loss": log.val_loss.tolist()}
    if nan:
        return {**rec, "status": "NaN", "S": 0.0, "epochs": len(log), "series": series}
    return {**rec, "status": "ok", "monitor": monitor, **score_run(log), "series": series}


def by_candidate(recs, size):
    """{candidate: {seed: S}} for one size."""
    out = {}
    for r in recs:
        if r["size"] == size:
            out.setdefault(r["cand"], {})[r["seed"]] = r["S"]
    return out


def mean_over(scores, seeds):
    missing = set(seeds) - set(scores)
    if missing:
        raise ValueError(f"no S for seeds {sorted(missing)}")
    return float(np.mean([scores[s] for s in seeds]))


def noise_sd(c0):
    """The sample standard deviation of C0's five S values, at least 0.005."""
    return max(float(np.std([c0[s] for s in C0_SEEDS], ddof=1)), SD_FLOOR)


def top(means, sd):
    """The candidate with the highest mean, where any within 0.25 sd of the highest ties and the earliest in ORDER
    wins. Only challengers, or the two finalists, are ever compared this way."""
    best = max(means.values())
    return min((c for c, m in means.items() if m >= best - TIE * sd), key=ORDER.index)


def round1(by, size, f2_allowed):
    """After round 1: the size keeps C0 if no challenger's mean S is above C0's five-seed mean; otherwise its top
    challenger is F1, to run seeds 2, 3 and 4."""
    sd, c0 = noise_sd(by["C0"]), mean_over(by["C0"], C0_SEEDS)
    means = {c: mean_over(by[c], ROUND1_SEEDS) for c in CHALLENGERS}
    out = {"c0_mean": c0, "sd": sd, "round1_means": means}
    if not any(m > c0 for m in means.values()):
        return {**out, "round2": False, "pick": {"pick": "C0", "why": "no challenger's round-1 mean S is above C0's"}}
    f1 = top(means, sd)
    return {**out, "round2": True, "F1": f1, "f2_allowed": f2_allowed,
            "F1_runs": [f"hp_{size}_{f1.lower()}_{s}" for s in F1_SEEDS]}


def pick(by, sd, f1, f2):
    """The higher finalist replaces C0 only if its mean S is above C0's by more than sd and its S beats C0's on at least
    3 of their 5 shared seeds (2 of 3 for F2)."""
    c0 = by["C0"]
    fin = {f1: mean_over(by[f1], C0_SEEDS)}
    if f2:
        fin["F2"] = mean_over(by["F2"], F2_SEEDS)
    best = top(fin, sd)
    seeds, need = (F2_SEEDS, 2) if best == "F2" else (C0_SEEDS, 3)
    wins = sum(by[best][s] > c0[s] for s in seeds)
    margin = fin[best] - mean_over(c0, C0_SEEDS)
    return {"finalists": fin, "higher": best, "margin": margin, "sd": sd, "wins": int(wins), "of": len(seeds),
            "need": need, "pick": best if margin > sd and wins >= need else "C0"}


def add_files(sizes):
    """The file each pick stands for: the size's current file for C0, else its candidate file."""
    for z, s in sizes.items():
        if "pick" in s:
            p = s["pick"]["pick"]
            s["pick"]["file"] = CURRENT[z] if p == "C0" else f"cluster/tune/{z}_{p.lower()}.yaml"


def gpu_minutes(text):
    """Minutes per round (one GPU per job) from the sacct listing of the search's fit jobs, and its lines. Seconds are
    summed as integers, so the order of the lines cannot change the total."""
    seconds, jobs = {1: 0, 2: 0}, []
    for line in text.splitlines():
        if not line.strip():
            continue
        job, name, state, secs, nodes = line.split("|")
        if name not in JOBS:
            raise ValueError(f"sacct line of a job that is not a search fit: {line!r}")
        seconds[JOBS[name]] += int(secs)
        jobs.append({"job": job, "name": name, "state": state, "seconds": int(secs), "nodes": nodes})
    return {k: v / 60 for k, v in seconds.items()}, jobs


def check_jobs(recs, rounds, jobs):
    """Every scored search fit's job (its array task, from fit_done.txt) must be in the sacct listing under its round's
    name and must have read its round's list, so that no fit is left out of the GPU minutes."""
    listed = {j["job"]: j["name"] for j in jobs}
    for r in recs:
        d = r.get("fit_done")
        if d is None:
            continue
        k = rounds[r["run"]]
        name = f"kt-tune{k}"
        if d.get("job_name") != name or d.get("list") != LISTS[k] or listed.get(d.get("sacct_id")) != name:
            raise SystemExit(f"{r['run']}: its fit job {d.get('sacct_id')} ({d.get('job_name')}, {d.get('list')}) "
                             f"is not in the sacct listing as a {name} job of {LISTS[k]}")


def check_round2(runs2, plans):
    """round2.txt must hold F1's seeds 2, 3 and 4 for each size that goes on and, only where an F2 is allowed, F2's
    seeds 0, 1 and 2; nothing else. Returns the sizes with an F2."""
    got = {(r["size"], r["cand"], r["seed"]) for r in runs2}
    must = {(z, p["F1"], s) for z, p in plans.items() if p["round2"] for s in F1_SEEDS}
    f2 = {z for z, c, _ in got if c == "F2"}
    may = {(z, "F2", s) for z in f2 if plans[z]["round2"] and plans[z]["f2_allowed"] for s in F2_SEEDS}
    if got != must | may:
        raise SystemExit(f"{LISTS[2]} does not match round 1: it needs {sorted(must)}, and F2 on seeds {F2_SEEDS} "
                         f"only for a size that goes on with an F2 allowed; it has {sorted(got)}")
    return f2


def check_round2_line(run, results):
    """Stops a round-2 fit that round 1 did not call for, or whose F2 file is off the plan's menu; tune_fit.sbatch runs
    this before each round-2 fit, with round 1's results.json."""
    m = NAME.fullmatch(run)
    if not m:
        raise SystemExit(f"{run} is not a search run's name")
    z, cand, seed = m[1], m[2].upper(), int(m[3])
    s = json.loads(Path(results).read_text())["sizes"][z]
    if not (s["round2"] and (run in s["F1_runs"] or (cand == "F2" and s["f2_allowed"] and seed in F2_SEEDS))):
        raise SystemExit(f"{run}: round 1 did not call for it")
    if cand == "F2":
        check_f2(C.ROOT / f"cluster/tune/{z}_f2.yaml", z)


def round1_unchanged(sizes, minutes, recs, r1):
    """In round 2, round 1 recomputed from the same logs, configs and listing must give round 1's result exactly."""
    mine = {r["run"]: {k: v for k, v in r.items() if k != "series"} for r in recs}
    same = (json.loads(json.dumps(sizes)) == r1["sizes"] and r1["meta"]["gpu_minutes"]["1"] == minutes[1]
            and all(json.loads(json.dumps(mine.get(r["run"]))) == r for r in r1["runs"]))
    if not same:
        raise SystemExit("round 1 recomputed here differs from outputs/tune/round1/results.json: check FIT_JOBS, "
                         "FAILED_TWICE and the round-1 logs")


def for_tuner(recs, sizes, f2_allowed):
    """What the tuner sees for its round-2 choice: per run the candidate, seed, status, epochs, e*, S, highest kelp F1
    and val_loss at e*, with its kelp F1 and val_loss by epoch; per size each candidate's mean S, sd and F1."""
    keep = ("size", "cand", "seed", "status", "epochs", "e_star", "S", "max_kelp_f1", "val_loss_at_e_star", "series")
    sz = ("c0_mean", "sd", "round1_means", "round2", "F1")
    return {"f2_allowed": f2_allowed, "sizes": {z: {k: s[k] for k in sz if k in s} for z, s in sizes.items()},
            "runs": [{k: r[k] for k in keep if k in r} for r in recs]}


def keep_inputs(recs, runs, configs, out):
    """A copy of every fit log, config and fit_done.txt read: scratch purges the run folders after 30 days."""
    for r in recs:
        if r["status"] == "failed twice":
            continue
        src, d = Path(runs) / r["run"], out / "inputs" / r["run"]
        d.mkdir(parents=True)
        shutil.copy2(src / "lightning_logs" / "version_0" / "metrics.csv", d / "metrics.csv")
        shutil.copy2(Path(configs) / f"{r['run']}.yaml", d / "config.yaml")
        if (src / "fit_done.txt").exists():
            shutil.copy2(src / "fit_done.txt", d / "fit_done.txt")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp tune", description=__doc__.splitlines()[0])
    ap.add_argument("--round", type=int, choices=(1, 2), required=True)
    ap.add_argument("--runs", required=True, help="the runs' folder, $MANAGEMENT_DIR/$PROJECT_NAME")
    ap.add_argument("--configs", required=True, help="the runs' configs, $PROJ/configs")
    ap.add_argument("--sacct", required=True,
                    help="sacct -X -n -P -o JobID,JobName,State,ElapsedRaw,NodeList of every search fit job")
    ap.add_argument("--failed-twice", nargs="*", default=[], metavar="RUN", help="search runs that failed twice")
    a = ap.parse_args(argv)
    out, r1_path = C.OUTPUTS / "tune" / f"round{a.round}", C.OUTPUTS / "tune" / "round1" / "results.json"
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    if a.round == 1 and (C.ROOT / LISTS[2]).exists():
        raise SystemExit(f"{LISTS[2]} exists before round 1 is scored")
    if a.round == 2 and not r1_path.exists():
        raise SystemExit(f"round 2 needs round 1's {r1_path}")
    runs1 = read_list(C.ROOT / LISTS[1])
    if {(r["size"], r["cand"], r["seed"]) for r in runs1} != {(z, c, s) for z in SIZES for c in CHALLENGERS
                                                              for s in ROUND1_SEEDS}:
        raise SystemExit(f"{LISTS[1]} must list C1 to C5 on seeds 0 and 1 for both sizes, and nothing else")
    runs2 = read_list(C.ROOT / LISTS[2]) if a.round == 2 else []
    files = [PLAN, "kelp/tune.py", *CURRENT.values(), LISTS[1], *([LISTS[2]] if a.round == 2 else [])]
    files += sorted({r["file"] for r in runs1 + runs2})
    sha = {f: sha256(C.ROOT / f) for f in files}  # hashed first: a missing file stops the job before any work
    rounds = {**{r["run"]: 1 for r in runs1}, **{r["run"]: 2 for r in runs2}}
    unknown = set(a.failed_twice) - set(rounds)
    if unknown:
        raise SystemExit(f"--failed-twice names runs that are not in the search: {sorted(unknown)}")

    c0 = [{"run": n, "size": z, "cand": "C0", "seed": s, "file": CURRENT[z]}
          for z in SIZES for s, n in enumerate(C0_RUNS[z])]
    recs = [load_run(r, a.runs, a.configs, set(a.failed_twice)) for r in c0 + runs1 + runs2]
    minutes, jobs = gpu_minutes(Path(a.sacct).read_text())
    if a.round == 1 and any(j["name"] == "kt-tune2" for j in jobs):
        raise SystemExit("a round-2 fit job is listed before round 1 is scored")
    check_jobs(recs, rounds, jobs)
    f2_allowed = minutes[1] <= F2_MAX_ROUND1_MINUTES
    sizes = {z: round1(by_candidate(recs, z), z, f2_allowed) for z in SIZES}
    add_files(sizes)
    if a.round == 2:
        round1_unchanged(sizes, minutes, recs, json.loads(r1_path.read_text()))
        f2 = check_round2(runs2, sizes)
        for z in sorted(f2):
            check_f2(C.ROOT / f"cluster/tune/{z}_f2.yaml", z)
        for z in SIZES:
            if sizes[z]["round2"]:
                sizes[z]["pick"] = pick(by_candidate(recs, z), sizes[z]["sd"], sizes[z]["F1"], z in f2)
        add_files(sizes)

    meta = {"plan": PLAN, "round": a.round, "files_sha256": sha, "gpu_minutes": minutes, "f2_allowed": f2_allowed,
            "fit_jobs": jobs, "failed_twice": sorted(a.failed_twice),
            "b200_only": all(j["nodes"].startswith("b0") for j in jobs if j["seconds"] > 0)}
    res = {"meta": meta, "sizes": sizes, "runs": [{k: v for k, v in r.items() if k != "series"} for r in recs]}
    text = json.dumps(res, indent=1, allow_nan=True) + "\n"
    tuner = json.dumps(for_tuner(recs, sizes, f2_allowed), indent=1, allow_nan=True) + "\n" if a.round == 1 else None
    out.mkdir(parents=True)  # written only once everything is scored
    keep_inputs(recs, a.runs, a.configs, out)
    (out / "results.json").write_text(text)
    if tuner:
        (out / "for_tuner.json").write_text(tuner)

    print(f"GPU minutes: round 1 {minutes[1]:.1f}, round 2 {minutes[2]:.1f}; F2 allowed: {f2_allowed}")
    for r in recs:
        e = f"e* {r['e_star']:>3} of {r['epochs']:>3}" if r["status"] == "ok" else r["status"]
        print(f"  {r['size']:4s} {r['cand']} seed {r['seed']}  {r['run']:14s} {e:14s}  S {r['S']:.4f}")
    for z, s in sizes.items():
        means = ", ".join(f"{c} {m:.4f}" for c, m in s["round1_means"].items())
        print(f"{z}: C0 {s['c0_mean']:.4f}, sd {s['sd']:.4f}; round 1: {means}")
        if "F1" in s:
            print(f"  F1 {s['F1']} (runs {', '.join(s['F1_runs'])})")
        if "pick" in s:
            print(f"  pick: {json.dumps(s['pick'])}")
    print(f"wrote {out / 'results.json'}" + (" and for_tuner.json" if tuner else ""))
    return 0
