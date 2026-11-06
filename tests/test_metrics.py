"""Checks the scoring code on synthetic data where the right answer is known. Run: .venv/bin/python -m pytest"""

import numpy as np

from kelp.indices import aggregate_to_cells, tune_threshold
from kelp.metrics import area_error, check_here_first, f1_scores, reliability

rng = np.random.default_rng(1)


def test_f1_ignores_excluded_and_missing():
    label = np.array([1, 1, 0, 0, -1, -2])
    pred = np.array([1, 0, 1, 0, 1, 1])
    r = f1_scores(label, pred)
    assert (r["tp"], r["fp"], r["fn"], r["tn"], r["n"]) == (1, 1, 1, 1, 4)
    assert np.isclose(r["f1"], 0.5)


def test_area_error_skips_missing():
    r = area_error(np.array([900.0, 450.0, -1.0]), np.array([1.0, 1.0, 1.0]))
    assert np.isclose(r["true_km2"], 1350 / 1e6) and np.isclose(r["pred_km2"], 1800 / 1e6)
    assert np.isclose(r["relative_error"], 1 / 3)


def test_calibrated_probs_give_small_ece():
    p = rng.uniform(size=200_000)
    label = (rng.uniform(size=p.size) < p).astype(int)
    assert reliability(p, label)["ece"] < 0.01


def test_overconfident_probs_give_large_ece():
    p = rng.uniform(size=200_000)
    label = (rng.uniform(size=p.size) < p).astype(int)
    sharp = np.where(p > 0.5, 0.99, 0.01)
    assert reliability(sharp, label)["ece"] > 0.2


def test_informative_uncertainty_beats_random():
    # 200 units of 50 cells; the first 20 units are hard (p near 0.5, many errors).
    unit = np.repeat(np.arange(200), 50)
    label = rng.integers(0, 2, unit.size)
    hard = unit < 20
    p = np.where(label == 1, 0.95, 0.05)
    p[hard] = rng.uniform(0.4, 0.6, hard.sum())
    r = check_here_first(p, label, unit, budget=0.10, n_random=500)
    assert r["captured_share"] > 0.9 and r["enrichment"] > 5 and r["p_value"] < 0.01


def test_uninformative_uncertainty_matches_random():
    unit = np.repeat(np.arange(200), 50)
    label = rng.integers(0, 2, unit.size)
    p = rng.uniform(size=unit.size)
    r = check_here_first(p, label, unit, budget=0.10, n_random=500)
    assert 0.5 < r["enrichment"] < 1.6


def test_aggregate_to_cells_half_pixel_offset():
    # 10 m raster with pixel edges at multiples of 10; Kelpwatch cell centered at x = 30, y = 30
    # spans [15, 45] x [15, 45]: pixels 10-20 and 40-50 count half on each axis.
    res, x_left, y_top = 10.0, 0.0, 60.0
    cols = np.arange(6)
    raster = np.tile(cols * 1.0, (6, 1))  # value = column index
    out = aggregate_to_cells(raster, x_left, y_top, res, np.array([30.0]), np.array([30.0]))
    expected = (0.5 * 1 + 2 + 3 + 0.5 * 4) / 3
    assert np.isclose(out[0], expected)


def test_tune_threshold_finds_separating_value():
    label = np.r_[np.zeros(500, int), np.ones(500, int)]
    index = np.r_[rng.uniform(-0.2, 0.1, 500), rng.uniform(0.2, 0.6, 500)]
    t, f1 = tune_threshold(index, label)
    assert 0.1 <= t <= 0.2 and f1 == 1.0
