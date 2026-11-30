"""Tests of the label-budget replay (protocols/exploratory/exploratory_label_budget.md), on made-up cells."""

import numpy as np
import pandas as pd
import pytest


def cells(n=60, seed=1):
    rng = np.random.default_rng(seed)
    ca = rng.integers(0, 2, n)
    ref = np.where(rng.random(n) < 0.7, ca, 1 - ca)
    unj = rng.random(n) < 0.2
    return pd.DataFrame({"station": np.arange(n), "coast": "middle", "ca": ca, "cb": 1 - ca,
                         "ref": np.where(unj, -1, ref), "unj": unj, "u": rng.random(n)})


def test_least_sure_picks_the_highest_u_with_ties_in_order():
    from kelp.handlabels import label_budget as lb
    u = [0.2, 0.9, 0.5, 0.9, 0.1]
    assert list(lb.least_sure(u, 2)) == [1, 3]
    assert list(lb.least_sure(u, 3)) == [1, 2, 3]
    assert list(lb.least_sure([0.5, 0.5, 0.5], 2)) == [0, 1]


def test_a_census_reads_as_its_bounds():
    pytest.importorskip("oe_inferencex")
    from oe_inferencex.estimate.which_map import compare_from_disagreement as cmp
    from kelp.handlabels import label_budget as lb
    d = cells()
    a, b, u = lb.counts(d)
    assert a + b + u == len(d)  # in a disagreement exactly one map is right, or the label is ?
    r = lb.read(cmp, d, np.arange(len(d)), 1000)
    assert (r["a_right"], r["b_right"], r["unjudged"]) == (a, b, u)
    assert abs(r["low"] - (a - b - u) / 1000) < 1e-12 and abs(r["high"] - (a - b + u) / 1000) < 1e-12


def test_replay_repeats_and_its_shares_add_up():
    pytest.importorskip("oe_inferencex")
    from oe_inferencex.estimate.which_map import compare_from_disagreement as cmp
    from kelp.handlabels import label_budget as lb
    d = cells()
    r1 = lb.replay(d, 1000, cmp, budgets=(10, 20), n_rep=50)
    r2 = lb.replay(d, 1000, cmp, budgets=(10, 20), n_rep=50)
    assert r1 == r2
    for n, b in r1["budgets"].items():
        rd, ls = b["random"], b["least_sure_first"]
        assert abs(rd["names_olmoearth"] + rd["names_kelpwatch"] + rd["names_neither"] - 1) < 1e-12
        assert 0 <= rd["interval_holds_census"] <= 1
        assert ls["a_right"] + ls["b_right"] + ls["unjudged"] == n
        assert ls["rule"] == ("sign" if 5 * n <= len(d) else "interval")
