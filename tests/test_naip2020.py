"""Tests of the NAIP 2020 chip code (prereg_hand_labels_2020.md), with no network and no Sentinel-2 files."""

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
