"""Tests of the AVIRIS-NG estimate's own functions (kelp/aviris/estimate.py) on made-up cells."""

import numpy as np
import pandas as pd
import pytest

from kelp.aviris import estimate as E


def test_classes():
    assert E.classes([0.0, 0.029, 0.03, 0.199, 0.2, 1.0, np.nan]).tolist() == ["0", "0", "?", "?", "1", "1", "?"]


def test_q2_values_mean_over_observing_dates():
    cd = pd.DataFrame({"station": [1, 1, 2, 1], "shift": ["none", "none", "none", "east"],
                       "date": ["d1", "d2", "d1", "d1"], "value_a": [0.1, 0.3, 0.5, 0.9]})
    v, n = E.q2_values(cd, "value_a")
    assert v.to_dict() == pytest.approx({1: 0.2, 2: 0.5}) and n.to_dict() == {1: 2, 2: 1}
    assert E.q2_values(cd, "value_a", dates=["d2"])[0].to_dict() == {1: 0.3}
    assert E.q2_values(cd, "value_a", shift="east")[0].to_dict() == {1: 0.9}


def test_pair_and_bounds():
    ref = np.array(["1", "0", "?", "1", "0"])
    p = E.pair(ref, np.array([1, 1, 1, 0, 0]), np.array([0, 0, 0, 0, 1]), 100)
    assert (p["a_first_right"], p["b_second_right"], p["unjudged"], p["differ"]) == (2, 1, 1, 4)
    assert p["difference"] == pytest.approx([0.0, 0.02]) and p["code"] is None
    assert E.pair(ref, np.zeros(5), np.zeros(5), 0)["code"] is None


def test_rule_check():
    olm = np.array([1] * 10 + [0] * 10)
    c = E.rule_check(np.array(["1"] * 8 + ["0", "?"] + ["0"] * 9 + ["1"]), olm, olm)
    assert c["passes"] and c["both_kelp_clear"] == 9 and c["both_none_matching"] == pytest.approx(0.9)
    assert not E.rule_check(np.array(["?"] * 6 + ["1"] * 4 + ["0"] * 10), olm, olm)["passes"]  # 4 of 10 clear
    assert not E.rule_check(np.array(["1"] * 10 + ["1"] * 3 + ["0"] * 7), olm, olm)["passes"]  # 7 of 10 none match


def test_coverage():
    coast = np.array(["middle"] * 4 + ["far"] * 4)
    census = np.array([1, 1, 0, 0, 1, 1, 0, 0], bool)
    assert E.coverage(np.array([1, 1, 0, 0, 1, 0, 1, 0], bool), coast, census)["passes"]
    assert not E.coverage(np.array([1, 0, 0, 0, 1, 1, 1, 1], bool), coast, census)["passes"]  # middle 1 of 4
    assert not E.coverage(np.array([0, 0, 1, 1, 0, 0, 1, 1], bool), coast, census)["passes"]  # no disagreement


def test_outcome_and_two_references():
    line = lambda c: {"code": c}
    assert E.outcome({"A": line("b"), "B": line("b")}, True, True) == "b"
    assert E.outcome({"A": line("b"), "B": line(None)}, True, True) is None
    assert E.outcome({"A": line("b"), "B": line("b")}, False, True) == "too little coverage"
    assert E.outcome({"A": line("b"), "B": line("b")}, True, False) == "rule failed"
    assert E.two_references("b", "b").startswith("Kelpwatch was more accurate than OlmoEarth")
    assert "disagree" in E.two_references("b", "a")
    assert "stands alone" in E.two_references("b", None) and "stands alone" in E.two_references("b", "rule failed")


def test_prf():
    p = E.prf(np.array(["1", "1", "0", "0", "?"]), np.array([1, 0, 1, 0, 1]))
    assert (p["tp"], p["fp"], p["fn"], p["clear"]) == (1, 1, 1, 4) and p["f1"] == pytest.approx(0.5)
    assert E.prf(np.array(["1", "0"]), np.array([0, 1]))["f1"] == 0.0


def test_nearest_dates_take_the_earlier_on_a_tie():
    cd = pd.DataFrame({"station": [1, 1, 1, 2], "shift": ["none"] * 4,
                       "date": ["2022-05-12", "2022-05-22", "2022-04-05", "2022-05-29"],
                       "value_a": [0.1, 0.2, 0.3, 0.4]})
    n = E.nearest_dates(cd)
    assert n.loc[1, "date"] == "2022-05-12" and n.loc[2, "date"] == "2022-05-29"


def test_tide_at_rounds_to_six_minutes():
    tide = pd.DataFrame({"time_utc": ["2022-05-17 18:36", "2022-05-17 18:42", "2022-05-17 18:48"],
                         "water_level_m": ["0.5", "0.6", "0.7"], "quality": ["v", "v", "p"]})
    t = E.tide_at(["2022-05-17T18:41:16Z", "2022-05-17T18:38:00Z", "2022-05-18T00:00:00Z",
                   "2022-05-17T18:47:00Z"], tide)
    assert t[:2] == [0.6, 0.5] and np.isnan(t[2]) and np.isnan(t[3])  # missing, and not verified


def test_confidence_returns_question_2_lines():
    rng = np.random.default_rng(0)
    n = 400
    y = rng.integers(0, 2, n)
    P = rng.random((n, 5))
    call = (P >= 0.5).astype(float)
    unit = np.array([f"u{i % 20}" for i in range(n)])
    coast = np.where(np.arange(n) % 20 < 10, "middle", "far")
    r = E.confidence(P, call, y, unit, coast)
    assert {"aucs", "mean", "ci", "testable", "errors"} <= set(r) and len(r["aucs"]) == 5 and r["units"] == 20
    assert len(E.confidence(P, call, y, unit, coast, direction=rng.integers(0, 2, n))["by_group"]) == 20


def test_census_lines_and_clean():
    maps = {"ts_base": np.array([1, 0, 1, 0]), "kelpwatch": np.array([0, 0, 1, 1])}
    line = E.census_lines(np.array(["1", "0", "1", "1"]), maps, np.array([True, True, True, False]))
    line = line["ts_base against kelpwatch"]
    assert line["n_cells"] == 3 and line["a_first_right"] == 1 and line["reading"] == "ts_base closer to AVIRIS-NG"
    assert E.clean({"a": np.float64("nan"), "b": [np.int64(3), (1.5, np.bool_(True))]}) == {"a": None,
                                                                                         "b": [3, [1.5, True]]}


def test_check_windows_stops_without_the_images(tmp_path):
    with pytest.raises(SystemExit):
        E.check_windows(tmp_path)
