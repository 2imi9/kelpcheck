"""Tests of the training-settings search code (protocols/model_size/prereg_model_size_tuned.md), with stand-in fit logs
and configs: no GPU and no run folders."""

import copy
import json
import shutil

import numpy as np
import pandas as pd
import pytest
import yaml

from kelp import config as C
from kelp import tune as tn

F1 = tn.KELP_F1
COSINE50 = {"class_path": tn.COSINE, "init_args": {"T_max": 50, "eta_min": 0}}


def write_log(path, f1, acc=None, loss=None, train=None):
    """A Lightning CSV fit log laid out as rslearn's: per epoch an lr row, a validation row and a training row."""
    n = len(f1)
    acc, loss, train = acc or [0.9] * n, loss or [0.3] * n, train or ["0.2"] * n
    rows = []
    for e in range(n):
        rows.append({"lr-AdamW/pg1": "0.0001"})
        rows.append({"epoch": str(e), "step": str(13 * e + 12), "val_accuracy": repr(acc[e]), "val_loss": repr(loss[e]),
                     F1: repr(f1[e])})
        rows.append({"epoch": str(e), "step": str(13 * e + 12), "train_cls": "0.2", "train_loss": train[e]})
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["epoch", "lr-AdamW/pg1", "step", "train_cls", "train_loss", "val_accuracy", "val_loss", F1]
    pd.DataFrame(rows, columns=cols).to_csv(path, index=False)


def f2_text(size, lr=5e-5, decay=0.75, epochs=100, cosine=True, freeze=True, clip=1.0, extra=None):
    """An F2 file: the size's current file with training settings from the menu."""
    cfg = yaml.safe_load((C.ROOT / tn.CURRENT[size]).read_text())
    m, t = cfg["model"]["init_args"], cfg["trainer"]
    m["optimizer"]["init_args"].update(lr=lr, layer_decay_rate=decay)
    m["scheduler"] = ({"class_path": tn.COSINE, "init_args": {"T_max": epochs, "eta_min": 0}} if cosine
                      else copy.deepcopy(tn.PLATEAU))
    t["max_epochs"] = epochs
    if clip is not None:
        t["gradient_clip_val"] = clip
    t["callbacks"][1]["init_args"] = {"monitor": F1, "mode": "max", "patience": epochs if cosine else 20}
    t["callbacks"][2]["init_args"] = {"monitor": F1, "mode": "max"}
    if freeze:
        t["callbacks"].append(copy.deepcopy(tn.FREEZE))
    if extra:
        extra(cfg)
    return yaml.safe_dump(cfg)


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A copy of the files python -m kelp tune reads under the repository root, where lists and F2 files can be
    written; outputs go there too."""
    r = tmp_path / "root"
    for f in [tn.PLAN, "kelp/tune.py", *tn.CURRENT.values(), tn.LISTS[1],
              *[f"cluster/tune/{z}_c{k}.yaml" for z in tn.SIZES for k in range(1, 6)]]:
        (r / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(C.ROOT / f, r / f)
    monkeypatch.setattr(tn.C, "ROOT", r)
    monkeypatch.setattr(tn.C, "OUTPUTS", r / "outputs")
    return r


def test_constants_and_the_round1_list():
    assert tn.C0_RUNS == {"tiny": [f"ls_s2_{s}" for s in range(5)], "base": [f"sz_b12_{s}" for s in range(5)]}
    assert tn.ORDER == ("C0", "C1", "C2", "C3", "C4", "C5", "F2") and tn.CHALLENGERS == ("C1", "C2", "C3", "C4", "C5")
    assert (tn.SD_FLOOR, tn.TIE, tn.F2_MAX_ROUND1_MINUTES) == (0.005, 0.25, 100)
    assert (tn.ROUND1_SEEDS, tn.F1_SEEDS, tn.F2_SEEDS) == ((0, 1), (2, 3, 4), (0, 1, 2))
    assert tn.F2_LR == (1e-5, 3e-5, 5e-5, 1e-4, 2e-4, 3e-4) and tn.F2_DECAY == (0.65, 0.75, 0.8, 0.9)
    runs = tn.read_list(C.ROOT / tn.LISTS[1])
    assert [(r["size"], r["cand"], r["seed"]) for r in runs] == [(z, c, s) for z in tn.SIZES for c in tn.CHALLENGERS
                                                                  for s in (0, 1)]
    assert all((C.ROOT / r["file"]).exists() for r in runs)


@pytest.mark.parametrize("size", tn.SIZES)
def test_candidates_change_only_the_planned_training_settings(size):
    base = yaml.safe_load((C.ROOT / tn.CURRENT[size]).read_text())
    assert tn.training_settings(base) == {
        "opt": {"lr": 1e-4, "layer_decay_rate": 0.65, "num_layers": 12}, "sched": tn.PLATEAU, "epochs": 100,
        "clip": None, "stop": {"monitor": "val_accuracy", "mode": "max", "patience": 20},
        "ck": {"monitor": "val_accuracy", "mode": "max"}, "freeze": None}
    plan = {"c1": (1e-4, 0.65, False), "c2": (1e-4, 0.65, True), "c3": (3e-5, 0.8, True), "c4": (3e-4, 0.65, True),
            "c5": (1e-4, 0.8, True)}
    for c, (lr, decay, cosine) in plan.items():
        cfg = yaml.safe_load((C.ROOT / f"cluster/tune/{size}_{c}.yaml").read_text())
        assert tn.training_settings(cfg) == {
            "opt": {"lr": lr, "layer_decay_rate": decay, "num_layers": 12},
            "sched": COSINE50 if cosine else tn.PLATEAU, "epochs": 50 if cosine else 100,
            "clip": 1.0 if cosine else None, "stop": {"monitor": F1, "mode": "max", "patience": 50 if cosine else 20},
            "ck": {"monitor": F1, "mode": "max"}, "freeze": None}, c
        assert cfg == base, c  # everything else as in the current file


def test_fit_log_gives_e_star_and_s(tmp_path):
    p = tmp_path / "metrics.csv"
    f1 = [0.1, 0.5, 0.6, 0.7, 0.65, 0.4]
    write_log(p, f1, acc=[0.90, 0.95, 0.94, 0.93, 0.95, 0.92])
    log, nan = tn.fit_log(p, "val_accuracy")
    assert nan is False and list(log.epoch) == list(range(6))
    s = tn.score_run(log)
    assert s["e_star"] == 1 and s["S"] == pytest.approx(np.mean(f1[:4]))  # the first of two equal highs; 0 to 3 exist
    assert s["max_kelp_f1"] == 0.7 and s["epochs"] == 6
    s = tn.score_run(tn.fit_log(p, F1)[0])
    assert s["e_star"] == 3 and s["S"] == pytest.approx(np.mean(f1[1:6]))
    write_log(p, [0.1, 0.2, 0.3, 0.4], acc=[0.1, 0.2, 0.3, 0.4], loss=[0.5, 0.4, 0.3, 0.2])
    s = tn.score_run(tn.fit_log(p, "val_accuracy")[0])
    assert s["e_star"] == 3 and s["S"] == pytest.approx(0.3) and s["val_loss_at_e_star"] == 0.2  # epochs 1 to 3


def test_nan_comes_from_the_text_never_from_empty_cells(tmp_path):
    p = tmp_path / "metrics.csv"
    write_log(p, [0.5, 0.6, 0.7])
    assert tn.fit_log(p, F1)[1] is False  # the lr and training rows' empty cells are not NaN
    write_log(p, [0.5, 0.6, 0.7], train=["0.2", "nan", "nan"])
    assert tn.fit_log(p, F1)[1] is True
    write_log(p, [0.5, float("nan"), 0.7])
    assert tn.fit_log(p, "val_accuracy")[1] is True
    write_log(p, [0.5, 0.6, 0.7], loss=[0.3, float("nan"), 0.3])
    assert tn.fit_log(p, F1)[1] is True


def test_test_logs_and_missing_epochs_are_refused(tmp_path):
    p = tmp_path / "metrics.csv"
    pd.DataFrame({"epoch": ["0"], "test_loss": ["0.3"], F1: ["0.5"], "val_loss": ["0.3"],
                  "train_loss": [""]}).to_csv(p, index=False)
    with pytest.raises(ValueError):
        tn.fit_log(p, F1)
    write_log(p, [0.5, 0.6, 0.7])
    raw = pd.read_csv(p, dtype=str, keep_default_na=False)
    raw[raw.epoch != "1"].to_csv(p, index=False)
    with pytest.raises(ValueError):
        tn.fit_log(p, F1)


def test_run_config_seed_line_and_list_lines(tmp_path):
    cfg = {"seed_everything": 3, "trainer": {"callbacks": [
        {"class_path": "lightning.pytorch.callbacks.EarlyStopping",
         "init_args": {"monitor": F1, "mode": "max", "patience": 20}},
        {"class_path": "rslearn.train.callbacks.checkpointing.ManagedBestLastCheckpoint",
         "init_args": {"monitor": F1, "mode": "max"}}]}}
    p = tmp_path / "run.yaml"
    p.write_text(yaml.safe_dump(cfg))
    assert tn.run_config(p) == (3, F1)
    cfg["trainer"]["callbacks"][1]["init_args"]["mode"] = "min"
    p.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError):
        tn.run_config(p)
    assert tn.seeded("a: 1\nseed_everything: 0\nb: 2\n", 4) == "a: 1\nseed_everything: 4\nb: 2\n"
    with pytest.raises(ValueError):
        tn.seeded("seed_everything: 1\n", 4)
    lst = tmp_path / "round.txt"
    lst.write_text("hp_base_c3_2 2 cluster/tune/base_c3.yaml\nhp_tiny_f2_0 0 cluster/tune/tiny_f2.yaml\n")
    assert [(r["size"], r["cand"], r["seed"]) for r in tn.read_list(lst)] == [("base", "C3", 2), ("tiny", "F2", 0)]
    line = "hp_base_c3_2 2 cluster/tune/base_c3.yaml"
    for bad in ("hp_base_c3_2 1 cluster/tune/base_c3.yaml", "hp_base_c3_2 2 cluster/tune/base_c4.yaml",
                "hp_base_c6_2 2 cluster/tune/base_c6.yaml", "", f"{line}\n{line}"):
        lst.write_text(bad + "\n")
        with pytest.raises(ValueError):
            tn.read_list(lst)


def test_f2_must_stay_on_the_menu(root, tmp_path):
    p = tmp_path / "tiny_f2.yaml"
    p.write_text(f2_text("tiny"))
    s = tn.check_f2(p, "tiny")
    assert s["freeze"] == tn.FREEZE and s["epochs"] == 100 and s["stop"]["patience"] == 100
    p.write_text(f2_text("tiny", lr=3e-5, decay=0.9, epochs=50, cosine=False, freeze=False, clip=None))
    assert tn.check_f2(p, "tiny")["sched"] == tn.PLATEAU
    bad = [f2_text("tiny", lr=7e-5),  # not on the menu
           f2_text("tiny", lr=3e-5, decay=0.8, epochs=50, freeze=False),  # C3 again
           f2_text("tiny", extra=lambda c: c["data"]["init_args"].update(batch_size=32)),  # not a training setting
           f2_text("tiny", extra=lambda c: c["trainer"]["callbacks"][1]["init_args"].update(patience=20)),  # stops
           f2_text("base")]  # the other size's encoder
    for text in bad:
        p.write_text(text)
        with pytest.raises(SystemExit):
            tn.check_f2(p, "tiny")


def test_ties_go_to_the_earlier_candidate():
    assert tn.top({"C1": 0.705, "C3": 0.71, "C4": 0.69}, sd=0.04) == "C1"  # C1 is within 0.01 of the highest
    assert tn.top({"C1": 0.69, "C3": 0.71}, sd=0.04) == "C3"
    assert tn.top({"C3": 0.70, "F2": 0.705}, sd=0.04) == "C3" and tn.top({"C3": 0.70, "F2": 0.72}, sd=0.04) == "F2"
    assert tn.noise_sd(dict.fromkeys(range(5), 0.6)) == 0.005


def test_round1_keeps_c0_or_names_f1():
    c0 = dict(enumerate([0.60, 0.61, 0.62, 0.63, 0.64]))  # mean 0.62, sd 0.0158
    low = {c: {0: 0.62, 1: 0.62} for c in tn.CHALLENGERS}  # equal to C0's mean is not above it
    r = tn.round1({"C0": c0, **low}, "base", True)
    assert r["round2"] is False and r["pick"]["pick"] == "C0"
    up = {**low, "C2": {0: 0.66, 1: 0.66}, "C4": {0: 0.665, 1: 0.66}}
    r = tn.round1({"C0": c0, **up}, "base", False)
    assert r["sd"] == pytest.approx(np.std(list(c0.values()), ddof=1)) and r["round2"]
    assert r["F1"] == "C2"  # C4 is higher by 0.0025, within 0.25 sd
    assert r["F1_runs"] == ["hp_base_c2_2", "hp_base_c2_3", "hp_base_c2_4"] and r["f2_allowed"] is False


def test_pick_needs_the_margin_and_the_seed_wins():
    c0 = dict(enumerate([0.60, 0.61, 0.62, 0.63, 0.64]))
    sd = tn.noise_sd(c0)
    win = dict(enumerate([0.65, 0.66, 0.60, 0.61, 0.68]))  # mean 0.64, +0.02 > sd; beats C0 on seeds 0, 1 and 4
    p = tn.pick({"C0": c0, "C3": win}, sd, "C3", False)
    assert p["pick"] == "C3" and (p["wins"], p["of"], p["need"]) == (3, 5, 3) and p["margin"] == pytest.approx(0.02)
    small = dict(enumerate([0.61, 0.62, 0.63, 0.64, 0.65]))  # wins on all five, but +0.01 < sd
    assert tn.pick({"C0": c0, "C3": small}, sd, "C3", False)["pick"] == "C0"
    lopsided = dict(enumerate([0.70, 0.75, 0.60, 0.61, 0.62]))  # +0.036 but wins on two seeds only
    assert tn.pick({"C0": c0, "C3": lopsided}, sd, "C3", False)["pick"] == "C0"
    f2 = {0: 0.66, 1: 0.60, 2: 0.70}  # mean 0.653, above F1's by more than 0.25 sd; beats C0 on seeds 0 and 2
    p = tn.pick({"C0": c0, "C3": small, "F2": f2}, sd, "C3", True)
    assert p["higher"] == "F2" and p["pick"] == "F2" and (p["wins"], p["of"], p["need"]) == (2, 3, 2)


def test_gpu_minutes_by_round():
    text = ("9001_1|kt-tune1|COMPLETED|300|b0006\n9001_2|kt-tune1|FAILED|60|b0007\n"
            "9001_[3-20%2]|kt-tune1|PENDING|0|None assigned\n9002_1|kt-tune2|COMPLETED|240|b0010\n")
    minutes, jobs = tn.gpu_minutes(text)
    assert minutes == {1: 6.0, 2: 4.0} and len(jobs) == 4
    with pytest.raises(ValueError):
        tn.gpu_minutes("9003|kt-seed|COMPLETED|10|b0006\n")


def test_round2_list_must_match_round1():
    plans = {"tiny": {"round2": False}, "base": {"round2": True, "F1": "C3", "f2_allowed": True}}
    f1 = [{"size": "base", "cand": "C3", "seed": s} for s in (2, 3, 4)]
    f2 = [{"size": "base", "cand": "F2", "seed": s} for s in (0, 1, 2)]
    assert tn.check_round2(f1, plans) == set() and tn.check_round2(f1 + f2, plans) == {"base"}
    for bad in (f1[:2], f1 + f2[:2], f1 + [{"size": "tiny", "cand": "C1", "seed": 2}]):
        with pytest.raises(SystemExit):
            tn.check_round2(bad, plans)
    plans["base"]["f2_allowed"] = False
    with pytest.raises(SystemExit):
        tn.check_round2(f1 + f2, plans)


def test_a_search_run_needs_its_finished_fit(tmp_path):
    r = {"run": "hp_tiny_c2_0", "size": "tiny", "cand": "C2", "seed": 0, "file": "cluster/tune/tiny_c2.yaml"}
    rec = {k: r[k] for k in ("run", "size", "cand", "seed")}
    with pytest.raises(SystemExit):
        tn.load_run(r, tmp_path, tmp_path, set())
    assert tn.load_run(r, tmp_path, tmp_path, {"hp_tiny_c2_0"}) == {**rec, "status": "failed twice", "S": 0.0}
    (tmp_path / "hp_tiny_c2_0").mkdir()
    (tmp_path / "hp_tiny_c2_0" / "fit_done.txt").write_text("sacct_id: 9001_3\n")
    with pytest.raises(SystemExit):  # a fit that finished cannot be called failed
        tn.load_run(r, tmp_path, tmp_path, {"hp_tiny_c2_0"})


def bump(b):
    """A kelp F1 series whose highest epoch is 4 and whose mean over epochs 2 to 6 is b."""
    return [b - 0.3, b - 0.2, b, b, b + 0.05, b - 0.05, b, b]


def make_run(root, runs, configs, run, file, seed, b, job=None, nan=False):
    """A stand-in run: its config (its listed file with its seed), its fit log and, for a search run, fit_done.txt."""
    (configs / f"{run}.yaml").write_text(tn.seeded((root / file).read_text(), seed))
    acc = [0.90, 0.91, 0.92, 0.93, 0.95, 0.95, 0.90, 0.90]  # C0's checkpoint metric: first highest at epoch 4
    write_log(runs / run / "lightning_logs" / "version_0" / "metrics.csv", bump(b), acc=acc,
              train=["nan"] * 8 if nan else None)
    if job:
        sacct_id, k = job
        (runs / run / "fit_done.txt").write_text(
            f"sacct_id: {sacct_id}\njob_name: kt-tune{k}\nlist: {tn.LISTS[k]}\nline: 1\njob: 1\nhost: b0006\n")


def test_two_rounds_end_to_end(root, tmp_path):
    runs, configs = tmp_path / "runs", tmp_path / "configs"
    configs.mkdir()
    s1 = {"tiny": {"C0": [0.60, 0.61, 0.62, 0.63, 0.64], "C1": [0.60, 0.60], "C2": [0.60, 0.60], "C3": [0.70, 0.68],
                   "C4": [0.60, 0.60], "C5": [0.60, 0.60]},
          "base": {"C0": [0.70, 0.71, 0.72, 0.73, 0.74], **{c: [0.70, 0.69] for c in tn.CHALLENGERS}}}
    for z in tn.SIZES:
        for s, b in enumerate(s1[z]["C0"]):
            make_run(root, runs, configs, tn.C0_RUNS[z][s], tn.CURRENT[z], s, b)
    lines = tn.read_list(root / tn.LISTS[1])
    for i, r in enumerate(lines, 1):
        make_run(root, runs, configs, r["run"], r["file"], r["seed"], s1[r["size"]][r["cand"]][r["seed"]],
                 job=(f"9001_{i}", 1), nan=r["run"] == "hp_base_c5_1")
    sacct = tmp_path / "sacct1.txt"
    sacct.write_text("".join(f"9001_{i}|kt-tune1|COMPLETED|270|b0006\n" for i in range(1, 21)))  # 20 x 4.5 minutes
    args = ["--runs", str(runs), "--configs", str(configs), "--sacct", str(sacct)]
    with pytest.raises(SystemExit):  # a scored fit's job left out of the listing
        bad = tmp_path / "short.txt"
        bad.write_text("".join(sacct.read_text().splitlines(keepends=True)[1:]))
        tn.main(["--round", "1", *args[:-1], str(bad)])
    assert tn.main(["--round", "1", *args]) == 0

    out1 = root / "outputs/tune/round1"
    res = json.loads((out1 / "results.json").read_text())
    assert res["meta"]["gpu_minutes"]["1"] == 90 and res["meta"]["f2_allowed"] is True and res["meta"]["b200_only"]
    t, b = res["sizes"]["tiny"], res["sizes"]["base"]
    assert t["round2"] and t["F1"] == "C3" and t["c0_mean"] == pytest.approx(0.62) and "pick" not in t
    assert t["round1_means"]["C3"] == pytest.approx(0.69)
    assert b["round2"] is False and (b["pick"]["pick"], b["pick"]["file"]) == ("C0", "cluster/model_base12.yaml")
    rec = {r["run"]: r for r in res["runs"]}
    assert (rec["hp_tiny_c3_0"]["e_star"], rec["ls_s2_0"]["e_star"]) == (4, 4)  # C0 by val_accuracy, C3 by kelp F1
    assert rec["hp_tiny_c3_0"]["S"] == pytest.approx(0.70) and rec["hp_tiny_c3_0"]["max_kelp_f1"] == pytest.approx(0.75)
    assert rec["hp_base_c5_1"]["status"] == "NaN" and rec["hp_base_c5_1"]["S"] == 0
    tuner = json.loads((out1 / "for_tuner.json").read_text())
    assert len(tuner["runs"]) == 30 and "run" not in tuner["runs"][0] and len(tuner["runs"][0]["series"]["kelp_f1"]) == 8
    assert len(list((out1 / "inputs").iterdir())) == 30 and (out1 / "inputs/hp_tiny_c3_0/fit_done.txt").exists()
    with pytest.raises(SystemExit):  # an earlier result is never overwritten
        tn.main(["--round", "1", *args])

    # Round 2: F1 (C3) on seeds 2 to 4 and an F2 for Tiny; Base kept C0.
    (root / "cluster/tune/tiny_f2.yaml").write_text(f2_text("tiny"))
    two = [("hp_tiny_c3", "cluster/tune/tiny_c3.yaml", (2, 3, 4), (0.66, 0.55, 0.68)),
           ("hp_tiny_f2", "cluster/tune/tiny_f2.yaml", (0, 1, 2), (0.70, 0.70, 0.70))]
    (root / tn.LISTS[2]).write_text("".join(f"{n}_{s} {s} {f}\n" for n, f, seeds, _ in two for s in seeds))
    i = 0
    for n, f, seeds, bs in two:
        for s, b in zip(seeds, bs):
            i += 1
            make_run(root, runs, configs, f"{n}_{s}", f, s, b, job=(f"9002_{i}", 2))
    tn.check_round2_line("hp_tiny_c3_2", out1 / "results.json")
    tn.check_round2_line("hp_tiny_f2_1", out1 / "results.json")
    for run in ("hp_base_c3_2", "hp_tiny_c2_2", "hp_tiny_f2_3"):
        with pytest.raises(SystemExit):
            tn.check_round2_line(run, out1 / "results.json")
    sacct2 = tmp_path / "sacct2.txt"
    sacct2.write_text(sacct.read_text() + "".join(f"9002_{i}|kt-tune2|COMPLETED|300|b0007\n" for i in range(1, 7)))
    args2 = ["--runs", str(runs), "--configs", str(configs), "--sacct", str(sacct2)]
    for extra in (["--failed-twice", "hp_tiny_c1_0"],  # a finished fit
                  ["--sacct", str(tmp_path / "rerun.txt")]):  # round 1's minutes changed
        (tmp_path / "rerun.txt").write_text(sacct2.read_text() + "9003_1|kt-tune1|FAILED|60|b0006\n")
        with pytest.raises(SystemExit):
            tn.main(["--round", "2", *args2, *extra])
    assert tn.main(["--round", "2", *args2]) == 0
    res2 = json.loads((root / "outputs/tune/round2/results.json").read_text())
    p = res2["sizes"]["tiny"]["pick"]
    assert p["finalists"] == {"C3": pytest.approx(0.654), "F2": pytest.approx(0.70)} and p["higher"] == "F2"
    assert (p["pick"], p["file"], p["wins"], p["of"]) == ("F2", "cluster/tune/tiny_f2.yaml", 3, 3)
    assert res2["sizes"]["base"]["pick"]["pick"] == "C0" and res2["meta"]["gpu_minutes"]["2"] == 30
