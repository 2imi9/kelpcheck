"""Tests of the random-sample chip and estimate code (protocols/exploratory/exploratory_random_sample.md), with stand-in data:
no network, no cells files, no chips."""

import numpy as np
import pandas as pd
import pytest
from oe_inferencex.common.hypergeom import hypergeom_interval

from kelp.handlabels import estimate as s24
from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import naip_random_estimate as rse
from kelp.handlabels import naip_random_sample as rs


def test_grid_places_kept_cells_and_refuses_cells_off_it():
    x = 300000 + 30.0 * np.array([0, 1, 5, 2]) + np.array([0.4, -0.3, 0.0, 1.2])
    y = 3800000 - 30.0 * np.array([3, 0, 1, 2]) + np.array([0.0, 0.5, -0.8, 0.1])
    row, col = rs.grid(x, y)
    assert list(col) == [0, 1, 5, 2] and list(row) == [3, 0, 1, 2]
    with pytest.raises(AssertionError):  # 10 m off its square
        rs.grid(x + np.array([0, 0, 10.0, 0]), y)
    with pytest.raises(AssertionError):  # two cells on one square
        rs.grid(np.array([0.0, 0.5, 30.0]), np.array([0.0, 0.2, 0.0]))


def test_near_is_the_5_by_5_block():
    row = np.array([10, 12, 8, 13, 10, 12, 7, 0, 2, 0])
    col = np.array([10, 12, 8, 10, 13, 8, 10, 0, 1, 3])
    some = np.zeros(10, bool)
    some[[0, 7]] = True
    assert list(rs.near(row, col, some)) == [True, True, True, False, False, True, False, True, True, False]
    assert not rs.near(row, col, np.zeros(10, bool)).any()


def test_strata_take_the_first_that_holds():
    kw = np.array([1, 0, 1, 0, 0, 0, 1, 0])
    votes = {m: kw.copy() for m in ns.MAPS}
    votes["l8"][1] = 1  # cell 1: an OlmoEarth map differs from Kelpwatch
    labeled = np.array([False, True, True, True, False, False, False, False])
    col = np.array([0, 10, 20, 30, 22, 40, 60, 12])
    assert list(rs.strata(kw, votes, labeled, np.zeros(8, int), col)) == [
        "all_kelp", "census", "labeled_earlier", "labeled_earlier", "near_none", "far_none", "all_kelp", "near_none"]


def test_draw_is_pooled_fixed_and_takes_a_small_stratum_whole():
    st = {2024: np.array(["all_kelp", "far_none", "near_none"] * 50),
          2022: np.array(["far_none"] * 120 + ["near_none"] * 60),
          2020: np.array(["all_kelp", "near_none"] * 10)}
    d = rs.draw(st)
    assert [len(d[s]) for s in rs.DRAW] == [40, 100, 100]
    for s, cells in d.items():
        assert len(set(cells)) == len(cells) and all(st[y][i] == s for y, i in cells)
    assert rs.draw(st) == d
    rng = np.random.default_rng([2024, 2022, 2020, 31])  # 2024's cells first, then 2022's, then 2020's
    pool = [(y, int(i)) for y in (2024, 2022, 2020) for i in np.flatnonzero(st[y] == "all_kelp")]
    assert d["all_kelp"] == [pool[j] for j in rng.choice(len(pool), 40, replace=False)]
    small = {2024: np.array(["all_kelp"] * 3 + ["near_none"] * 2), 2022: np.array(["far_none"]),
             2020: np.array([], dtype=str)}
    d2 = rs.draw(small)
    assert sorted(d2["all_kelp"]) == [(2024, 0), (2024, 1), (2024, 2)]
    assert sorted(d2["near_none"]) == [(2024, 3), (2024, 4)] and d2["far_none"] == [(2022, 0)]


def test_repeats_leave_out_cells_repeated_before_and_keep_row_order(monkeypatch):
    h = pd.DataFrame({"id": [f"H{i}" for i in range(8)], "station": [10, 11, 12, 13, 14, 15, 16, 17],
                      "stratum": ["disagree"] * 4 + ["decoy_none"] * 2 + ["decoy_kelp"] * 2})
    c = pd.DataFrame({"id": ["C1", "C2", "C3"], "station": [18, 10, 19], "stratum": ["disagree", "repeat", "decoy_none"]})
    p = pd.DataFrame({"id": ["P1", "P2", "P3"], "station": [11, 20, 21], "stratum": ["repeat", "to_label", "decoy_none"]})
    keys = [("h", h), ("c", c), ("p", p)]
    pos_of = {s: i for i, s in enumerate(range(10, 22))}
    pos_of.pop(19)  # cell 19 is not kept
    with monkeypatch.context() as m:
        m.setattr(rs, "REPEATS", {"repeat_census": 3, "repeat_decoy": 2})
        rep, info = rs.repeats(2024, keys, pos_of)
        assert sorted(rep["repeat_census"]) == [2, 3, 8]  # 12, 13, 18: 10 and 11 were repeated before
        assert sorted(rep["repeat_decoy"]) == [4, 5]  # 14, 15: 19 is not kept, and 21 is a decoy of the Landsat set
        assert info["repeat_census"] == {"cells": 5, "repeated_before": 2, "not_kept": 0, "drawn_from": 3}
        assert info["repeat_decoy"] == {"cells": 3, "repeated_before": 0, "not_kept": 1, "drawn_from": 2}
        m.setattr(rs, "REPEATS", {"repeat_census": 3, "repeat_decoy": 3})
        with pytest.raises(AssertionError):  # fewer cells than the plan's number stops the job
            rs.repeats(2024, keys, pos_of)
    big = pd.DataFrame({"id": [f"Y{i}" for i in range(40)], "station": list(range(100, 140)),
                        "stratum": ["disagree"] * 30 + ["decoy_none"] * 10})
    pos = {s: i for i, s in enumerate(range(100, 140))}
    empty = pd.DataFrame({"id": [], "station": [], "stratum": []})
    r1, _ = rs.repeats(2022, [("y", big), ("q", empty)], pos)
    r2, _ = rs.repeats(2022, [("y", big.iloc[::-1]), ("q", empty)], pos)
    assert len(r1["repeat_census"]) == 10 and set(r1["repeat_census"]) <= set(range(30))
    assert sorted(r1["repeat_decoy"]) == list(range(30, 40))
    assert all((r1[k] == r2[k]).all() for k in r1)  # drawn from the cells in row order, whatever the key's order


def test_chip_list_order_and_one_chip_per_cell():
    drawn = {"all_kelp": [(2024, 5), (2022, 1), (2024, 2)], "near_none": [(2020, 3), (2024, 7)],
             "far_none": [(2024, 9)]}
    rep = {"repeat_census": np.array([11]), "repeat_decoy": np.array([12])}
    assert rs.chip_list(2024, drawn, rep) == [(5, "all_kelp"), (2, "all_kelp"), (7, "near_none"), (9, "far_none"),
                                              (11, "repeat_census"), (12, "repeat_decoy")]
    assert rs.chip_list(2022, drawn, {"repeat_census": np.array([], int), "repeat_decoy": np.array([4])}) == [
        (1, "all_kelp"), (4, "repeat_decoy")]
    with pytest.raises(AssertionError):
        rs.chip_list(2024, drawn, {"repeat_census": np.array([5]), "repeat_decoy": np.array([], int)})


def test_count_interval_is_hypergeom_interval_in_counts():
    p, lo, hi = rse.count_interval(3, 40, 900, L=3)
    a, b = hypergeom_interval(3, 40, 900, 1 - 0.05 / 3)
    assert p == pytest.approx(67.5) and lo == pytest.approx(900 * a) and hi == pytest.approx(900 * b)
    p1, lo1, hi1 = rse.count_interval(3, 40, 900)
    assert lo <= lo1 <= p1 <= hi1 <= hi  # a line using three sampled strata takes each at 1 - 0.05 / 3
    assert rse.count_interval(4, 10, 10) == (4.0, 4.0, 4.0)  # a stratum taken whole counts exactly
    assert rse.count_interval(0, 0, 50) == (None, 0.0, 50.0)  # no draw: anything from none to all
    assert rse.count_interval(0, 0, 0) == (0.0, 0.0, 0.0)


def toy():
    """Six cells counted in full and three sampled strata taken whole, so every line is an exact count."""
    fx = pd.DataFrame({"stratum": ["census"] * 4 + ["labeled_earlier"] * 2, "kelpwatch": [1, 0, 0, 1, 1, 0],
                       **{m: [0, 1, 1, 0, 1, 0] for m in ns.MAPS},
                       "label": ["kelp", "kelp", "none", "little", "kelp", "none"],
                       "from": ["H", "H", "C", "P", "H", "C"]})
    samp = {"all_kelp": {"N": 4, "n": 4, "x": {"kelp": 3, "little": 1, "none": 0, "cant": 0}},
            "near_none": {"N": 5, "n": 5, "x": {"kelp": 1, "little": 1, "none": 3, "cant": 0}},
            "far_none": {"N": 10, "n": 10, "x": {"kelp": 0, "little": 0, "none": 9, "cant": 1}}}
    return fx, samp


def test_lines_on_strata_taken_whole_are_exact():
    fx, samp = toy()
    ln = rse.lines(fx, samp, rse.SAMPLED)
    assert ln["cells"] == 25 and ln["L"] == 1
    assert ln["naip"]["kelp"]["point"] == pytest.approx(7) and ln["naip"]["kelp"]["interval"] == pytest.approx([7, 7])
    assert ln["naip"]["little"]["point"] == pytest.approx(3)
    kw, ts = ln["maps"]["kelpwatch"], ln["maps"]["ts_base"]
    assert kw["kelp_cells"] == ts["kelp_cells"] == 7
    assert {c: v["point"] for c, v in kw["its_kelp_as_naip_shows_it"].items()} == pytest.approx(
        {"kelp": 5 / 7, "little": 2 / 7, "none": 0, "cant": 0})
    assert {c: v["point"] for c, v in ts["its_kelp_as_naip_shows_it"].items()} == pytest.approx(
        {"kelp": 5 / 7, "little": 1 / 7, "none": 1 / 7, "cant": 0})
    for v in (kw, ts):  # (2 + 3) / (2 + 1 + 3 + 1 + 0) for both
        assert v["naip_kelp_it_finds"]["point"] == pytest.approx(5 / 7)
        assert v["naip_kelp_it_finds"]["interval"] == pytest.approx([5 / 7, 5 / 7])
    assert kw["match_share"]["interval"] == pytest.approx([19 / 25, 23 / 25])
    assert ts["match_share"]["interval"] == pytest.approx([18 / 25, 22 / 25])
    assert ts["match_share"]["point_unsure_as_miss"] == pytest.approx(18 / 25)
    near = rse.lines(fx, samp, rse.NEAR_ONLY, its_kelp=False)
    assert near["cells"] == 15 and "its_kelp_as_naip_shows_it" not in near["maps"]["kelpwatch"]
    assert near["naip"]["kelp"]["point"] == pytest.approx(7)
    assert near["maps"]["kelpwatch"]["match_share"]["interval"] == pytest.approx([10 / 15, 13 / 15])
    sl = rse.strata_line(fx, samp, {"census": 1, "labeled_earlier": 0, "all_kelp": 4, "near_none": 5, "far_none": 10})
    assert sl["census"] == {"cells": 4, "drawn": 4, "new_chips": 1,
                            "classes": {"kelp": 2, "little": 1, "none": 1, "cant": 0},
                            "first_label_from_set": {"C": 1, "H": 2, "P": 1}}
    assert sl["all_kelp"]["estimated"]["kelp"] == pytest.approx({"point": 3, "low": 3, "high": 3})


def test_line_ends_bracket_their_points():
    fx, _ = toy()
    samp = {"all_kelp": {"N": 400, "n": 40, "x": {"kelp": 38, "little": 2, "none": 0, "cant": 0}},
            "near_none": {"N": 2000, "n": 100, "x": {"kelp": 3, "little": 20, "none": 75, "cant": 2}},
            "far_none": {"N": 6000, "n": 100, "x": {"kelp": 0, "little": 5, "none": 93, "cant": 2}}}
    ln = rse.lines(fx, samp, rse.SAMPLED)
    assert ln["L"] == 3 and rse.lines(fx, samp, rse.NEAR_ONLY)["L"] == 2
    lo, hi = ln["naip"]["kelp"]["interval"]
    assert lo <= ln["naip"]["kelp"]["point"] <= hi
    for v in ln["maps"].values():
        for x in v["its_kelp_as_naip_shows_it"].values():
            assert x["interval"][0] <= x["point"] <= x["interval"][1]
        f, ms = v["naip_kelp_it_finds"], v["match_share"]
        assert f["interval"][0] <= f["point"] <= f["interval"][1]
        assert ms["interval"][0] <= ms["point_unsure_as_miss"] <= ms["point_unsure_as_match"] <= ms["interval"][1]


def test_pooled_sums_the_years():
    fx, samp = toy()
    nc = {s: 1 for s in rs.STRATA}
    f2, s2, n2 = rse.pooled([(fx, samp, nc), (fx, samp, nc)])
    assert len(f2) == 12 and s2["near_none"] == {"N": 10, "n": 10, "x": {"kelp": 2, "little": 2, "none": 6, "cant": 0}}
    assert n2 == {s: 2 for s in rs.STRATA}


def test_repeat_tally_and_flags():
    rep = pd.DataFrame({"station": [1, 2, 3, 4, 5],
                        "stratum": ["repeat_census", "repeat_census", "repeat_decoy", "repeat_decoy", "repeat_census"],
                        "label": ["kelp", "cant", "little", "none", "little"],
                        "first_label": ["kelp", "little", "none", "none", "cant"],
                        "refetched_same": [True, "True", False, np.nan, "true"]})
    t = rse.repeat_tally(rep)
    c, d = t["repeat_census"], t["repeat_decoy"]
    assert (c["chips"], c["same_class"], c["same_read_class"], c["refetched_same"]) == (3, 1, 3, 3)
    assert (d["chips"], d["same_class"], d["same_read_class"], d["refetched_same"]) == (2, 1, 1, 0)
    assert c["by_first_class"]["little"] == {"chips": 1, "same_class": 0, "same_read_class": 1}
    assert d["by_first_class"]["none"] == {"chips": 2, "same_class": 1, "same_read_class": 1}
    three = rse.with_flags(rse.summed([t, t]))
    assert three["repeat_census"]["chips"] == 6 and three["repeat_census"]["flag"] is False
    assert three["repeat_decoy"]["share_read"] == pytest.approx(0.5) and three["repeat_decoy"]["flag"] is True
    assert rse.with_flags({"repeat_census": {"chips": 0, "same_read_class": 0}})["repeat_census"]["flag"] is False


def test_classes_are_the_label_pages():
    assert set(rse.CLASSES) == set(s24.REF)
