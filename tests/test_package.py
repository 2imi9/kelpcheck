"""Core functions of the steps moved into the kelp package (run on AICR: nothing runs on the Mac)."""

import importlib

import numpy as np
import pandas as pd
import pytest

from kelp import cli
from kelp.baseline import confidence as s21
from kelp.baseline import index as s20
from kelp.handlabels import confidence as s25
from kelp.handlabels import estimate as s24


def test_every_command_imports_and_has_main():
    for module, _, _ in cli.COMMANDS.values():
        assert callable(importlib.import_module(module).main), module


def test_cli_lists_and_refuses():
    assert cli.main([]) == 0 and cli.main(["--help"]) == 0
    with pytest.raises(SystemExit):
        cli.main(["no-such-step"])


def test_no_argument_steps_refuse_arguments():
    for module in ("kelp.prep.kelpwatch", "kelp.prep.habitat", "kelp.prep.labels", "kelp.prep.sst",
                   "kelp.baseline.prereg"):
        with pytest.raises(SystemExit):
            importlib.import_module(module).main(["--stray"])


def test_best_cutoff_picks_the_kelp_value_with_best_f1():
    t, f = s20.best_cutoff(np.array([0.1, 0.4, 0.6, 0.9]), np.array([0, 1, 0, 1]))
    assert t == 0.4 and f == pytest.approx(0.8)  # at 0.4: tp 2, fp 1, fn 0


def test_units_and_run_groups():
    c = pd.DataFrame({"block_id": ["10_5", "11_5", "12_5", "13_5"], "stretch": ["west"] * 4})
    u = s20.units(c)
    assert list(u) == ["west_0", "west_0", "west_1", "west_1"]
    assert [list(g) for g in s20.run_groups(u)] == [[0, 1], [2, 3]]


def test_segment_ci_gives_the_statistic_on_all_cells_first():
    x = np.arange(10.0)
    est, lo, hi = s20.segment_ci(lambda i: x[i].mean(), [np.array([j]) for j in range(10)])
    assert est == pytest.approx(4.5) and lo <= est <= hi


def test_auc_and_caught():
    unsure = np.array([0.9, 0.8, 0.1, 0.2])
    err = np.array([True, True, False, False])
    assert s21.auc(unsure, err) == 1.0
    assert np.isnan(s21.auc(unsure, np.ones(4, bool))) and np.isnan(s21.auc(unsure, np.zeros(4, bool)))
    assert s21.caught(unsure, err) == 0.5  # k = ceil(0.4) = 1 cell, one of two errors


def test_naip_confidence_auc_and_bootstrap_match_scripts_20_and_21():
    rng = np.random.default_rng(0)
    u, e = rng.random(40), rng.random(40) < 0.4
    assert s25.auc(u, e) == pytest.approx(s21.auc(u, e))
    ours = s25.boot(lambda i: s25.auc(u[i], e[i]), len(u))[:3]
    theirs = s20.segment_ci(lambda i: s25.auc(u[i], e[i]), [np.array([g]) for g in range(len(u))])
    assert np.allclose(ours, theirs, rtol=0, atol=1e-12, equal_nan=True)


def test_hand_label_class_rule():
    assert s24.class_of(0, 0) == "none"
    assert s24.class_of(24, 0) == "none" and s24.class_of(25, 0) == "little"  # under 1% of the visible pixels
    assert s24.class_of(500, 0) == "kelp"  # a fifth of 2500
    assert s24.class_of(0, 1300) == "cant"  # under half the cell visible


def test_picked_colors():
    assert s24.picks_of("") == []
    assert s24.picks_of("1 2 3 4|255 0 0 9") == [(1, 2, 3, 4), (255, 0, 0, 9)]
    with pytest.raises(AssertionError):
        s24.picks_of("1 2 3")
