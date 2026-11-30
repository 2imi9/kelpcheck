"""Tests of the weighted label-budget replay (protocols/exploratory/exploratory_label_budget_weighted.md), on made-up
cells."""

from fractions import Fraction

import numpy as np
import pandas as pd
import pytest


def cells(n=90, seed=2):
    rng = np.random.default_rng(seed)
    ca = rng.integers(0, 2, n)
    u = rng.random(n)
    ref = np.where(rng.random(n) < 0.9 - 0.5 * u, ca, 1 - ca)  # OlmoEarth right more often where it is sure
    unj = rng.random(n) < 0.15
    return pd.DataFrame({"station": np.arange(n), "coast": "middle", "ca": ca, "cb": 1 - ca,
                         "ref": np.where(unj, -1, ref), "unj": unj, "u": u})


def test_values_and_confidence():
    from kelp.handlabels import label_budget_weighted as lw
    d = pd.DataFrame({"ca": [1, 0, 1], "cb": [0, 1, 0], "ref": [1, 1, -1], "unj": [False, False, True],
                      "u": [0.1, 0.2, 0.3]})
    lo, hi = lw.values(d)
    assert list(lo) == [1, 0, 0] and list(hi) == [1, 0, 1]  # OlmoEarth right, Kelpwatch right, ?
    margin, p1 = lw.confidence(d)
    assert np.allclose(margin, [0.9, 0.8, 0.7]) and np.allclose(p1, [0.95, 0.9, 0.85])


def test_a_census_reads_as_its_range_with_or_without_strata():
    pytest.importorskip("oe_inferencex")
    from oe_inferencex.estimate.designs import sample_for_estimation
    from oe_inferencex.estimate.valid import linear_valid
    from kelp.handlabels import label_budget as lb
    from kelp.handlabels import label_budget_weighted as lw
    d = cells()
    D, (a, _, u) = len(d), lb.counts(d)
    lo, hi = lw.values(d)
    truth = (float(Fraction(a, D)), float(Fraction(a + u, D)))
    r = linear_valid([D], np.zeros(D, int), lo, hi)
    assert (r["low"], r["high"]) == truth
    margin, p1 = lw.confidence(d)
    s = sample_for_estimation(margin, D, design="confidence", p1=p1, seed=0)
    idx = np.asarray(s["indices"], int)
    r = linear_valid(s["sizes"], np.asarray(s["strata"])[idx], lo[idx], hi[idx])
    assert r["form"] == "census" and (r["low"], r["high"]) == truth


def test_replay_repeats_and_keeps_the_first_replays_draws():
    pytest.importorskip("oe_inferencex")
    from oe_inferencex.estimate.designs import sample_for_estimation
    from oe_inferencex.estimate.valid import linear_valid
    from oe_inferencex.estimate.which_map import compare_from_disagreement as cmp
    from kelp.handlabels import label_budget as lb
    from kelp.handlabels import label_budget_weighted as lw
    d = cells()
    r1 = lw.replay(d, 1000, linear_valid, sample_for_estimation, cmp, budgets=(20, 40), n_rep=30)
    r2 = lw.replay(d, 1000, linear_valid, sample_for_estimation, cmp, budgets=(20, 40), n_rep=30)
    assert r1 == r2
    first = lb.replay(d, 1000, cmp, budgets=(20, 40), n_rep=30)
    assert sum(s["size"] for s in r1["strata"]) == len(d)
    for n in (20, 40):
        b = r1["budgets"][n]
        assert b["random_two_map_test"] == first["budgets"][n]["random"]
        assert sum(b["allocation"]) == n and min(b["allocation"]) >= 2
        for w in lw.WAYS:
            assert abs(b[w]["names_olmoearth"] + b[w]["names_kelpwatch"] + b[w]["names_neither"] - 1) < 1e-12
            assert 0 <= b[w]["interval_holds_census"] <= 1 and b[w]["mean_width_points"] > 0
