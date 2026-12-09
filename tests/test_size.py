"""Tests of the model-size code (protocols/model_size/prereg_model_size.md), with stand-in data: no network, no cells
files, no chips."""

import numpy as np
import pandas as pd
import pytest

from kelp import landsat as ls
from kelp import size as sz
from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import size_naip_estimate as sne
from kelp.handlabels import size_naip_sample as sns


def test_runs_maps_letters_and_seeds():
    assert sz.ARMS["b12"] == [f"sz_b12_{s}" for s in range(5)] and sz.ARMS["s2"] == [f"ls_s2_{s}" for s in range(5)]
    assert sz.ARMS["ts_base"] == [f"ts_base_{s}" for s in range(5)]
    assert sns.MAPS == ("ts_base", "s2", "s2l8", "l8", "b12") and sns.ARMS["b12"] == sz.ARMS["b12"]
    assert sns.PREFIX == {2024: "L", 2022: "M", 2020: "N"} and not set(sns.PREFIX.values()) & set(ns.PREFIX.values())
    assert sns.SEED == 71 and (sns.DECOYS, sns.REPEATS, sns.CAP) == (5, 10, 300)


def test_missing_cells_files_are_listed(tmp_path, monkeypatch):
    monkeypatch.setattr(sz.C, "PROCESSED", tmp_path)
    (tmp_path / "predictions").mkdir()
    for n in [*sz.ARMS["s2"], *sz.ARMS["ts_base"], *sz.ARMS["b12"][:4]]:
        (tmp_path / "predictions" / f"{n}_2024Q2_cells.csv").write_text("")
    assert sz.missing_files((2024,)) == ["sz_b12_4_2024Q2_cells.csv"]


def test_arm_table_and_decision_k():
    rows = [{"run": f"{a}_{s}", "arm": a, "coast": c, **{m: base + s / 1000 for m in sz.MEASURES}}
            for a, base in (("b12", 0.95), ("s2", 0.93), ("ts_base", 0.93)) for s in range(5)
            for c in ("middle", "far")]
    t = sz.arm_table(pd.DataFrame(rows))
    d = t["far"]["pairs"]["b12 minus s2"]["ap"]
    assert d["diff"] == pytest.approx(0.02) and d["p"] == pytest.approx(2 / 252)  # the 5 and 5 apart: the extreme split
    assert t["far"]["pairs"]["s2 minus ts_base"]["ap"] == {"diff": pytest.approx(0), "p": 1.0}
    assert t["far"]["arms"]["b12"]["ap"]["mean"] == pytest.approx(0.952)
    k = sz.decision_k(t)
    assert k["decision"] == "agrees with Kelpwatch more" and k["runs"] == {"arm": sz.ARMS["b12"], "against": sz.ARMS["s2"]}
    assert (k["year"], k["coast"], k["measure"]) == (2024, "far", "ap")


def test_decision_stops_when_a_run_has_no_far_coast_ap():
    rows = [{"run": f"{a}_{s}", "arm": a, "coast": c, **{m: base + s / 1000 for m in sz.MEASURES}}
            for a, base in (("b12", 0.95), ("s2", 0.93), ("ts_base", 0.93)) for s in range(5)
            for c in ("middle", "far")]
    runs = pd.DataFrame(rows)
    runs.loc[(runs.run == "b12_2") & (runs.coast == "far"), "ap"] = np.nan  # one run has no AP on the decision coast
    t = sz.arm_table(runs)
    d = t["far"]["pairs"]["b12 minus s2"]["ap"]
    assert np.isfinite(d["diff"]) and np.isnan(d["p"])  # the table still reports the pair, its p with no value
    with pytest.raises(SystemExit, match="no value"):  # not "no clear difference": the plan has no rule for it
        sz.decision_k(t)
    assert t["middle"]["pairs"]["b12 minus s2"]["ap"]["p"] == pytest.approx(2 / 252)  # the other coast is as before
    for diff, p in ((np.nan, 0.01), (0.02, np.nan), (np.nan, np.nan)):
        with pytest.raises(SystemExit, match="no value"):
            ls.decide(diff, p)
    assert ls.decide(0.02, 0.01) == "agrees with Kelpwatch more" and ls.decide(0.02, 0.2) == "no clear difference"


def test_first_chip_stands_and_landsat_rows_are_never_census_rows():
    k1 = pd.DataFrame({"id": ["H1", "H2"], "station": ["a", "b"], "stratum": ["disagree", "decoy_kelp"]})
    k2 = pd.DataFrame({"id": ["P1", "P2", "P3"], "station": ["a", "c", "d"], "stratum": ["repeat", "to_label", "decoy_none"]})
    keys = [("first", k1, np.array([True, False])), ("landsat", k2, np.zeros(3, bool))]
    first = sns.first_chips(keys)
    assert first == {"a": ("first", "H1", True), "b": ("first", "H2", False), "c": ("landsat", "P2", False),
                     "d": ("landsat", "P3", False)}
    assert list(sns.source_of(first, ["a", "b", "c", "e"], "landsat")) == ["census", "earlier", "landsat", ""]


def test_decoys_need_all_five_maps_to_agree_and_use_seed_71():
    kw = np.array([1, 1, 1, 0, 0, 0, 1, 0, 1, 0, 1, 1, 1, 0, 0, 0])
    votes = {m: kw.copy() for m in sns.MAPS}
    votes["b12"][2] = 0  # cell 2: only the b12 map differs
    labeled = np.zeros(len(kw), bool)
    labeled[6] = True
    dk, dn = sns.decoys(kw, votes, labeled, 2024)
    assert len(dk) == len(dn) == sns.DECOYS and not {2, 6} & set(dk) and set(dk) <= {0, 1, 8, 10, 11, 12}
    assert set(dn) <= {3, 4, 5, 7, 9, 13, 14, 15}
    rng = np.random.default_rng([2024, 71])
    assert list(dk) == list(rng.choice(np.array([0, 1, 8, 10, 11, 12]), 5, replace=False))
    assert list(dn) == list(rng.choice(np.array([3, 4, 5, 7, 9, 13, 14, 15]), 5, replace=False))
    assert [list(x) for x in sns.decoys(kw, votes, labeled, 2024)] != [list(x) for x in ns.decoys(kw, votes, labeled, 2024)]


def test_repeats_use_seed_72_on_census_cells_in_order():
    census = np.array([40, 3, 17, 8, 22, 5, 31, 12, 9, 50, 61, 2])
    r = sns.repeats(census, 2022)
    assert len(set(r)) == sns.REPEATS and set(r) <= set(census) and list(sns.repeats(census[::-1], 2022)) == list(r)
    pos = np.sort(census)
    assert list(r) == list(pos[np.random.default_rng([2022, 72]).choice(len(pos), 10, replace=False)])


def test_selection_takes_only_the_b12_map():
    kw = np.array([1, 0, 1, 0])
    votes = {"ts_base": kw.copy(), "s2": np.array([1, 1, 1, 0]), "b12": np.array([0, 0, 1, 1])}
    labeled = np.array([False, True, False, False])
    new, differ = ns.select(kw, votes, labeled, arms=sns.NEW)
    assert list(new) == [0, 3] and list(differ) == ["b12"]  # cell 1 differs in the s2 map only, and is labeled


def test_margin_rule_and_its_notes():
    assert sne.MARGIN == 27 - 11 + 13
    assert sne.decide_n(60, 20, 10, 30246) == ("a", "a", None)  # 60 - 20 - 10 = 30 > 29
    assert sne.decide_n(59, 20, 10, 30246) == (None, "a", "no larger than a rerun alone gives")  # 29: not beyond
    assert sne.decide_n(10, 50, 10, 30246) == ("b", "b", None)  # 10 - 50 + 10 = -30 < -29
    assert sne.decide_n(10, 30, 10, 30246) == (None, "b", "no larger than a rerun alone gives")
    assert sne.decide_n(10, 10, 5, 30246) == (None, None, None)
    assert sne.margin(27, 11, 13) is None  # the rerun itself is not beyond the margin
    assert sne.years_note({"2024": "a", "2022": None, "2020": "b"}) == "the years disagree"
    assert sne.years_note({"2024": "a", "2022": None, "2020": "a"}) is None


def test_reading_table_covers_every_pair_of_decisions():
    assert len(sne.READING) == 9
    for k in sne.K_SHORT:
        for code in ("a", None, "b"):
            assert sne.READING[(sne.K_SHORT[k], code)]
    assert sne.READING[("more", None)] == "The bigger model follows Kelpwatch more without coming closer to NAIP"
    assert sne.READING[("less", "a")] == "The bigger model moves from Kelpwatch toward NAIP"
    assert sne.N_WORDS[None] == "no clear difference beyond a rerun"


def test_confidence_cells_leave_out_unsure_labels_and_missing_calls():
    naip = np.array(["1", "0", "?", "1", "0", "1"])
    calls = {"b12": pd.DataFrame({"sz_b12_0": [1.0, 1.0, 1.0, np.nan, 0.0, 0.0]})}
    probs = {"b12": pd.DataFrame({"sz_b12_0": [0.9, 0.6, 0.8, 0.7, np.nan, 0.2]})}
    u, e = sne.conf_sets(calls, probs, naip)["sz_b12_0"]
    assert list(e) == [0, 1, 1]  # cells 0, 1 and 5: cell 2 is ?, cell 3 has no call, cell 4 no P
    assert list(u) == pytest.approx([0.2, 0.8, 0.4])


def test_confidence_auc_needs_ten_errors_and_ten_right_calls():
    u = np.random.default_rng(0).random(40)
    enough, few = np.r_[np.ones(15, int), np.zeros(25, int)], np.r_[np.ones(5, int), np.zeros(35, int)]
    sets = {"b0": (u, enough), "b1": (u, few), **{n: (u, enough) for n in ("s0", "s1", "t0", "t1")}}
    got = sne.conf_lines(sets, {"b12": ["b0", "b1"], "s2": ["s0", "s1"], "ts_base": ["t0", "t1"]})
    assert got["runs"]["b1"] == {"cells": 40, "errors": 5, "right": 35, "auc": None} and got["floor"] == 10
    assert got["runs"]["b0"]["auc"] is not None and got["arms_mean"]["b12"] is None
    assert got["pairs"]["b12 minus s2"] == {"diff": None, "p": None}  # one run of the arm has no AUC
    assert got["pairs"]["s2 minus ts_base"] == {"diff": 0.0, "p": 1.0}


def test_same_reads_lines_as_json():
    assert sne.same({"a": 1, "difference": [np.float64(0.1), 0.2]}, {"difference": [0.1, 0.2], "a": 1})
    assert not sne.same({"a": 1}, {"a": 2})
