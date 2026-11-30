"""Tests of the NAIP 2020 chip code (protocols/hand_labels/prereg_hand_labels_2020.md), with no network and no Sentinel-2 files."""

import numpy as np
import pytest


def test_kd_class_needs_coverage_value_and_cutoff():
    from kelp.handlabels import naip2020_sample as ns
    kd = np.array([0.02, 0.02, 0.005, -np.inf, np.nan, 0.01157])
    cover = np.array([1.0, 0.4, 1.0, 1.0, 0.0, 0.5])
    # above the cutoff; too little coverage; below; at least half masked; unseen; exactly at the cutoff
    assert list(ns.kd_class(kd, cover, 0.01157)) == [1, 0, 0, 0, 0, 1]


def test_decoys_need_all_three_maps_to_agree():
    from kelp.handlabels import naip2020_sample as ns
    k = np.arange(8)
    olm = np.array([1, 1, 1, 0, 0, 0, 1, 0], np.uint8)
    kw = np.array([1, 1, 0, 0, 0, 1, 1, 0], np.uint8)
    kd = np.array([1, 0, 1, 0, 0, 0, 1, 0], np.uint8)
    dk, dn = ns.decoys3(k, olm, kw, kd)  # all three agree on 0 and 6 (kelp), 3, 4 and 7 (none)
    assert sorted(dk) == [0, 6] and sorted(dn) == [3, 4, 7]
    dk2, dn2 = ns.decoys3(k, olm, kw, kd)
    assert list(dk2) == list(dk) and list(dn2) == list(dn)


def test_chip_list_order_and_one_chip_per_cell():
    from kelp.handlabels import naip2020_sample as ns
    picked = ns.chip_list(np.array([5, 2, 9]), np.array([9, 7, 2, 4]), np.array([11]), np.array([12, 13]))
    assert picked == [(5, "kelpwatch_set"), (2, "kelpwatch_set"), (9, "kelpwatch_set"), (7, "kd_set_only"),
                      (4, "kd_set_only"), (11, "decoy_kelp"), (12, "decoy_none"), (13, "decoy_none")]
    with pytest.raises(AssertionError):
        ns.chip_list(np.array([1]), np.array([]), np.array([1]), np.array([]))


def test_census_up_to_the_cap(tmp_path):
    from kelp.handlabels import naip2020_sample as ns
    differ = np.array([3, 8, 1])
    cells, census = ns.draw_set(tmp_path, "kd", tmp_path / "kd.tif", 3, 1, differ, None, None, None, None, None)
    assert census and list(cells) == [3, 8, 1]  # a census keeps the cells-file order


def test_backup_check_stops_on_a_missing_image(tmp_path):
    from kelp.handlabels import naip2020_sample as ns
    for w in range(ns.WINDOWS):
        for mth in range(ns.IMAGES - (w == 7)):  # window 7 lacks one image
            d = tmp_path / "windows" / ns.GROUP / f"w{w:03d}" / "layers" / f"sentinel2_l2a.{mth}" / "B04_B06_B08_B11"
            d.mkdir(parents=True)
            (d / "geotiff.tif").write_bytes(b"")
    with pytest.raises(SystemExit):
        ns.check_backup(tmp_path)
    (tmp_path / "windows" / ns.GROUP / "w007" / "layers" / "sentinel2_l2a.2" / "B04_B06_B08_B11").mkdir(parents=True)
    (tmp_path / "windows" / ns.GROUP / "w007" / "layers" / "sentinel2_l2a.2" / "B04_B06_B08_B11" / "geotiff.tif"
     ).write_bytes(b"")
    ns.check_backup(tmp_path)  # all 153 windows with 3 images each


def test_naip2022_defaults_unchanged():
    import shapely
    from kelp.handlabels import naip2022_sample as n22
    polys = [shapely.box(0, 0, 100, 100)]
    keep, _ = n22.keep_rule(np.array([50.0]), np.array([50.0]), polys, ["2022-05-13"])
    assert list(keep) == [True]
    keep, _ = n22.keep_rule(np.array([50.0]), np.array([50.0]), polys, ["2022-05-13"], ("2020-04-01", "2020-06-30"))
    assert list(keep) == [False]  # a 2022 quad is not in 2020 Q2


def test_strat_auc_matches_roc_auc_in_one_group():
    from sklearn.metrics import roc_auc_score
    from kelp.handlabels import naip2020_estimate as ne
    rng = np.random.default_rng(3)
    u = np.round(rng.random(60), 1)  # ties included
    e = rng.random(60) < 0.4
    assert abs(ne.strat_auc(u, e, np.zeros(60, int)) - roc_auc_score(e, u)) < 1e-12


def test_strat_auc_pools_pairs_within_groups_only():
    from kelp.handlabels import naip2020_estimate as ne
    u = np.array([0.9, 0.1, 0.2, 0.1, 0.1, 0.1, 0.5, 0.3, 0.3])
    e = np.array([1, 0, 0, 1, 1, 1, 0, 1, 0], bool)
    g = np.array([0, 0, 0, 1, 1, 1, 1, 2, 2])
    # group 0: 2 wins of 2 pairs; group 1: 0 of 3; group 2: a tie, 0.5 of 1; cross-group pairs never count
    assert ne.strat_auc(u, e, g) == (2 + 0 + 0.5) / 6
    assert np.isnan(ne.strat_auc(u[:3], np.ones(3, bool), g[:3]))


def test_relation_needs_the_interval_and_all_five():
    from kelp.handlabels import naip2020_estimate as ne
    assert ne.relation([0.6] * 5, 0.52, 0.7) == "points to the errors"
    assert ne.relation([0.6] * 4 + [0.49], 0.52, 0.7) == "no clear relation"
    assert ne.relation([0.3] * 5, 0.2, 0.45) == "points away from the errors"
    assert ne.relation([0.3] * 5, 0.2, 0.55) == "no clear relation"


def test_q2_conditions_and_repeatability():
    from kelp.handlabels import naip2020_estimate as ne
    rng = np.random.default_rng(5)
    n = 240
    unit = np.array([f"s{i % 12}" for i in range(n)])
    coast = np.where(np.array([i % 12 for i in range(n)]) < 6, "middle", "far")
    call = (rng.random((n, 5)) < 0.5).astype(float)
    U = rng.random((n, 5))
    E = rng.random((n, 5)) < 0.4
    d = (rng.random(n) < 0.7).astype(int)
    a, b = ne.q2(U, E, call, d, unit, coast), ne.q2(U, E, call, d, unit, coast)
    assert a == b and a["units"] == 12 and a["testable"] and len(a["aucs"]) == 5
    assert a["ci"][0] <= a["mean"] <= a["ci"][1]
    few = ne.q2(U[:30], E[:30], call[:30], d[:30], unit[:30], coast[:30])  # too few errors and right calls per group
    assert not few["testable"] and not all(few["floor_met"])


def test_q2_resamples_whole_runs_and_counts_those_left_out():
    from kelp.handlabels import naip2020_estimate as ne
    # Two along-shore runs per coast; every error lies in run m0, so a resample that misses m0 has no pair.
    unit = np.repeat(["m0", "m1", "f0", "f1"], 30)
    coast = np.repeat(["middle", "middle", "far", "far"], 30)
    E = np.zeros((120, 5), bool)
    E[:15] = True
    U = np.tile(np.linspace(0, 1, 120)[:, None], (1, 5))
    call = np.zeros((120, 5))
    r = ne.q2(U, E, call, np.zeros(120, int), unit, coast)
    assert 150 < r["resamples_left_out"] < 350  # m0 is missed in about a quarter of the resamples
    assert r["units"] == 4 and not r["testable"]  # fewer than 10 runs, and more than 100 left out
    assert np.isfinite(r["ci"]).all()
