"""Tests of the Landsat-on-NAIP chip and estimate code (protocols/exploratory/exploratory_landsat_naip.md), with stand-in data: no
network, no cells files, no chips."""

import numpy as np
import pandas as pd
import pytest

from kelp.handlabels import landsat_naip_estimate as ne
from kelp.handlabels import landsat_naip_sample as ns


def test_select_takes_any_arm_and_skips_labeled_cells():
    kw = np.array([1, 1, 0, 0, 1, 0])
    votes = {"ts_base": np.array([1, 1, 0, 0, 1, 0]), "s2": np.array([1, 0, 0, 0, 1, 0]),
             "s2l8": np.array([1, 1, 1, 0, 1, 0]), "l8": np.array([1, 1, 0, 0, 0, 1])}
    labeled = np.array([False, False, False, False, False, True])
    new, differ = ns.select(kw, votes, labeled)
    assert list(new) == [1, 2, 4]  # cell 5 differs (l8) but is labeled; ts_base is not one of the arms
    assert sorted(differ) == ["l8", "s2", "s2l8"] and list(differ["l8"]) == [False] * 4 + [True, True]


def test_every_pair_disagreement_lies_where_some_map_differs_from_kelpwatch():
    rng = np.random.default_rng(1)
    kw = rng.integers(0, 2, 500)
    maps = {m: np.where(rng.random(500) < 0.1, 1 - kw, kw) for m in ns.MAPS}
    anyd = np.logical_or.reduce([v != kw for v in maps.values()])
    for x in [*maps, "kelpwatch"]:
        for z in maps:
            vx = kw if x == "kelpwatch" else maps[x]
            assert not ((vx != maps[z]) & ~anyd).any()


def test_decoys_need_kelpwatch_and_every_map_to_agree_and_skip_labeled_cells():
    kw = np.array([1, 1, 1, 0, 0, 0, 1, 0, 1, 0])
    votes = {"ts_base": kw.copy(), "s2": kw.copy(), "s2l8": kw.copy(), "l8": kw.copy()}
    votes["s2"][2] = 0  # cell 2 disagrees
    labeled = np.zeros(10, bool)
    labeled[6] = True  # cell 6 was labeled before
    dk, dn = ns.decoys(kw, votes, labeled, 2024)
    assert sorted(dk) == [0, 1, 8] and sorted(dn) == [3, 4, 5, 7, 9][:ns.DECOYS]
    dk2, dn2 = ns.decoys(kw, votes, labeled, 2024)
    assert list(dk2) == list(dk) and list(dn2) == list(dn)


def test_repeats_are_census_cells_and_fixed_by_the_year():
    census = np.array([40, 3, 17, 8, 22, 5, 31, 12, 9, 50, 61, 2])
    r = ns.repeats(census, 2022)
    assert len(r) == ns.REPEATS and len(set(r)) == ns.REPEATS and set(r) <= set(census)
    assert list(ns.repeats(census[::-1], 2022)) == list(r)  # drawn from the cells in kept-cell order


def test_chip_list_order_and_one_chip_per_cell():
    assert ns.chip_list(np.array([4, 1]), np.array([7]), np.array([9]), np.array([2])) == [
        (4, "to_label"), (1, "to_label"), (7, "decoy_kelp"), (9, "decoy_none"), (2, "repeat")]
    with pytest.raises(AssertionError):
        ns.chip_list(np.array([1]), np.array([1]), np.array([]), np.array([]))


def test_first_chip_stands_and_census_rows():
    k1 = pd.DataFrame({"id": ["H1", "H2", "H3"], "station": ["a", "b", "c"],
                       "stratum": ["disagree", "decoy_kelp", "disagree"]})
    k2 = pd.DataFrame({"id": ["C1", "C2"], "station": ["d", "a"], "stratum": ["disagree", "repeat"]})
    first = ns.first_chips(2024, [("first", k1), ("census", k2)])
    assert first["a"] == ("first", "H1", True) and first["b"] == ("first", "H2", False)
    assert first["d"] == ("census", "C1", True)
    k20 = pd.DataFrame({"id": ["X1", "X2"], "station": ["e", "f"], "stratum": ["kelpwatch_set", "kd_set_only"],
                        "in_kelpwatch_set": [True, False]})
    assert list(ns.is_census(2020, k20)) == [True, False]


def test_parts_and_counts():
    kw = np.array([1, 0, 1, 0, 1])
    base = np.array([0, 1, 1, 0, 0])
    part = ne.part_of(kw, base)
    assert list(part) == ["kelpwatch_only", "olmoearth_only", "both_kelp", "both_none", "kelpwatch_only"]
    naip = np.array(["1", "0", "?", "1", "1"])
    got = ne.counts4(np.array([1, 0, 1, np.nan, 0]), naip, part)
    assert got["with_call"] == 4 and got["matches"] == 2  # cells 0 and 1; cell 3 has no call, cell 2 is ?
    assert got["kelpwatch_only_cells"] == 2 and got["kelpwatch_only_called_kelp"] == 1
    assert got["both_kelp_called_kelp"] == 1 and got["both_kelp_naip_unsure"] == 1


def test_pair_counts_and_the_census_rule():
    naip = np.array(["1", "1", "0", "?", "1", "0"])
    x = np.array([1, 1, 0, 1, 0, 0])
    z = np.array([0, 1, 1, 0, 1, 0])
    a, b, u, n, split = ne.pair_counts(naip, x, z)
    assert (a, b, u, n) == (2, 1, 1, 4)  # cells 0, 2, 3, 4 differ: x right on 0 and 2, z on 4, 3 is ?
    assert split["first_calls_kelp"] == {"cells": 2, "naip_kelp": 1, "naip_none": 0, "naip_unsure": 1}  # cells 0, 3
    assert split["second_calls_kelp"] == {"cells": 2, "naip_kelp": 1, "naip_none": 1, "naip_unsure": 0}  # cells 2, 4
    line = ne.pair_line(a, b, u, 100, "s2l8", "s2", split)
    assert line["difference"] == [0.0, 0.02] and line["reading"] == "no clear difference" and line["split"] == split
    assert ne.pair_line(5, 1, 1, 100, "s2l8", "s2")["reading"] == "s2l8 closer to NAIP"
    assert ne.pair_line(1, 5, 1, 100, "s2l8", "s2")["reading"] == "s2 closer to NAIP"


def test_how_the_two_maps_are_described():
    assert ne.describe({"2024": "a", "2022": None, "2020": None}, "a") == \
        "the s2l8 map is closer to NAIP than the s2 map"
    assert ne.describe({"2024": "b", "2022": None, "2020": "b"}, "b") == \
        "no clear difference over the three years"  # the plan has no "s2 closer" wording
    assert ne.describe({"2024": "b", "2022": "a", "2020": None}, "a") == "depends on the year"
    assert ne.describe({"2024": None, "2022": "a", "2020": None}, None) == "no clear difference over the three years"


def test_label_checks_flag_below_80_percent():
    got = ne.label_checks(*np.array([30, 25, 19, 30, 26, 24]))  # pooled tallies arrive as numpy integers
    assert got["decoys"]["flag"] is True and got["decoys"]["share"] == pytest.approx(0.76)
    assert got["repeats"]["flag"] is False and got["repeats"]["share_read"] == pytest.approx(0.8)


def test_label_checks_flag_when_no_decoy_has_a_clear_label():
    got = ne.label_checks(*np.array([20, 0, 0, 10, 9, 9]))  # every decoy was labeled Little kelp or Can't tell
    assert got["decoys"] == {"chips": 20, "clear": 0, "match": 0, "share": None, "flag": True}
    assert got["repeats"]["flag"] is False and got["repeats"]["share_read"] == pytest.approx(0.9)
    none = ne.label_checks(0, 0, 0, 0, 0, 0)  # no decoy at all: the decoy check has not passed either
    assert none["decoys"] == {"chips": 0, "clear": 0, "match": 0, "share": None, "flag": True}
    assert none["repeats"] == {"chips": 0, "same_class": 0, "same_read_class": 0, "share_read": None, "flag": False}
    assert ne.label_checks(20, 1, 1, 10, 9, 9)["decoys"]["flag"] is False  # one clear decoy, and it matches


def test_maps_left_out_must_be_those_left_out_when_the_chips_were_chosen():
    ne.same_maps(2024, {}, {"maps_left_out": {}})
    ne.same_maps(2020, {"s2": ["ls_s2_3"]}, {"maps_left_out": {"s2": ["ls_s2_3", "ls_s2_4"]}})  # the plan's 2020 case
    with pytest.raises(SystemExit, match=r"2022: maps left out now \['l8'\], when the chips were chosen \[\]"):
        ne.same_maps(2022, {"l8": ["ls_l8_0"]}, {"maps_left_out": {}})  # a cells file lost since then
    with pytest.raises(SystemExit, match=r"2020: maps left out now \[\], when the chips were chosen \['s2'\]"):
        ne.same_maps(2020, {}, {"maps_left_out": {"s2": ["ls_s2_3"]}})  # a map that was left out is there now


def test_gaps_count_a_run_where_it_alone_differs():
    kw = np.array([1, 0, 0, 1])
    calls = {"s2": pd.DataFrame({"ls_s2_0": [1.0, 1.0, 0.0, np.nan], "ls_s2_1": [1.0, 0.0, 0.0, 1.0]})}
    labeled = np.array([False, False, False, True])
    assert ne.gaps(calls, kw, labeled) == {"ls_s2_0": 1, "ls_s2_1": 0}  # cell 3 differs but is labeled
