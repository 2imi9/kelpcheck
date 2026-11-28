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


def test_census_counts_bounds_and_decision():
    from kelp.handlabels import census_estimate as ce
    a, b, u, rc, unj = ce.counts(np.array(["1", "0", "?", "1"]), np.array([1, 1, 0, 0]), np.array([0, 0, 1, 1]))
    assert (a, b, u) == (1, 2, 1) and list(rc) == [1, 0, -1, 1] and list(unj) == [False, False, True, False]
    assert ce.bounds(a, b, u, 10) == pytest.approx((-0.2, 0.0))
    assert ce.decide(0.01, 0.02) == "a" and ce.decide(-0.02, -0.01) == "b" and ce.decide(-0.01, 0.01) is None


def test_census_interval_matches_inferencex():
    from kelp.handlabels import census_estimate as ce
    from oe_inferencex import estimate as est
    rng = np.random.default_rng(1)
    ca = rng.integers(0, 2, 218)
    cb = 1 - ca
    ref = rng.choice(np.array(["1", "0", "?"]), 218, p=[0.4, 0.35, 0.25])
    a, b, u, rc, unj = ce.counts(ref, ca, cb)
    oe = est.compare_from_disagreement({"indices": np.arange(218), "n_population": 9926, "n_disagree": 218},
                                       ca, cb, rc, unjudged=unj)
    lo, hi = ce.bounds(a, b, u, 9926)
    assert oe["difference"]["low"] == pytest.approx(lo, abs=1e-12)
    assert oe["difference"]["high"] == pytest.approx(hi, abs=1e-12)


def test_census_chip_layout():
    from kelp.handlabels import census_sample as cs
    img = cs.draw(np.full((4, 500, 500), 100, np.uint8), np.zeros(4), np.full(4, 200.0))
    assert img.size == (1012, 500)
    px = np.asarray(img)
    assert tuple(px[224, 224]) == (255, 230, 0) and tuple(px[250, 250]) == (127, 127, 127)
    assert tuple(px[250, 505]) == (40, 40, 40)


def test_census_near_line():
    from kelp.handlabels import census_estimate as ce
    # visible 2500: 500 px is 20% (on the line), 420 is 16.8% (out), 25 is 1%, 13 is 0.52% (in), 400 is 16%
    got = ce.near_line([500, 420, 25, 13, 400, 500], [0, 0, 0, 0, 0, 0], ["kelp", "little", "little", "none", "little",
                                                                        "cant"])
    assert list(got) == [True, False, True, True, False, False]


def test_q3_canopy_anomaly_removes_the_seasonal_cycle():
    from kelp import q3
    idx = pd.RangeIndex(q3.q(*q3.START), q3.q(*q3.END) + 1)
    c = pd.Series(np.exp(0.5 * (np.asarray(idx) % 4)) - q3.EPS, index=idx)  # log(c + EPS) is 0.5 x calendar quarter
    assert np.allclose(q3.canopy_anomaly(c), 0, atol=1e-12)


def test_q3_pairs_put_sst_lag_quarters_before_canopy():
    from kelp import q3
    idx = pd.RangeIndex(10, 20)
    x, y = q3.pairs(pd.Series(np.arange(10.0), index=idx), pd.Series(10 * np.arange(10.0), index=idx), 2)
    assert list(x) == list(range(2, 10)) and list(y) == [10 * v for v in range(8)]


def test_q3_spearman_blocks_and_decision():
    from kelp import q3
    from scipy.stats import spearmanr
    rng = np.random.default_rng(3)
    x, y = rng.random(30), rng.random(30)
    assert q3.spearman_rows(x, y) == pytest.approx(spearmanr(x, y)[0])
    idx = q3.block_indices(30, 8, 50, np.random.default_rng(0))
    assert idx.shape == (50, 30) and idx.min() >= 0 and idx.max() <= 29 and (np.diff(idx[:, :8], axis=1) == 1).all()
    assert q3.decide({"p": 0.01, "rho": -0.4}) == "warm water tracks less canopy"
    assert q3.decide({"p": 0.01, "rho": 0.4}) == "warm water tracks more canopy"
    assert q3.decide({"p": 0.2, "rho": -0.9}) == "no clear association"


def test_q3_base_window_and_event_drop():
    from kelp import q3
    idx = pd.RangeIndex(q3.q(*q3.START), q3.q(*q3.END) + 1)
    year = np.asarray(idx) // 4
    inside = (year >= q3.BASE[0]) & (year <= q3.BASE[1])
    a = q3.canopy_anomaly(pd.Series(np.where(inside, 1.0, 5.0), index=idx))
    assert np.allclose(a[inside], 0) and (a[~inside] > 1).all()  # the climatology uses the base years only
    c = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    x, _ = q3.pairs(c, c, 2, drop_event=True)
    gone = set(range(q3.q(2014, 1), q3.q(2016, 4) + 3))  # canopy quarters 2014 Q1 to 2017 Q2 at lag 2
    kept = {int(v) + idx[0] for v in x}
    assert not kept & gone and len(kept) == len(idx) - 2 - len(gone)


def test_q3_shift_test_finds_a_perfect_inverse_and_counts_shifts():
    from kelp import q3
    idx = pd.RangeIndex(0, 40)
    sst = pd.Series(np.random.default_rng(5).normal(size=40), index=idx)
    r = q3.shift_test(-sst, sst)
    assert r["lag"] == 0 and r["rho"] == pytest.approx(-1) and r["n_shifts"] == 40 - 2 * q3.MIN_SHIFT + 1
    assert r["p"] == pytest.approx(1 / (1 + r["n_shifts"]))


def test_q3_surrogates_keep_amplitudes_and_gaps():
    from kelp import q3_calibration as qc
    rng = np.random.default_rng(7)
    w = pd.Series(np.cumsum(rng.normal(size=41)), index=pd.RangeIndex(100, 141))
    w.iloc[[5, 30]] = np.nan
    for kind in qc.KINDS:
        s = qc.SURROGATES[kind](w, 6, np.random.default_rng(0))
        assert s.shape == (6, 41) and np.isnan(s[:, [5, 30]]).all()
        assert np.isfinite(np.delete(s, [5, 30], axis=1)).all()
    x = qc.fill(w)
    full = qc.phase_surrogates(pd.Series(x, index=w.index), 6, np.random.default_rng(0))
    amp = np.abs(np.fft.rfft(full - x.mean(), axis=1))[:, 1:]
    assert np.allclose(amp, np.abs(np.fft.rfft(x - x.mean()))[1:]) and np.allclose(full.mean(axis=1), x.mean())
    even = x[:40]  # an even length has a Nyquist term, which must stay real
    s = qc.phase_surrogates(pd.Series(even), 6, np.random.default_rng(1))
    amp = np.abs(np.fft.rfft(s - even.mean(), axis=1))[:, 1:]
    assert np.allclose(amp, np.abs(np.fft.rfft(even - even.mean()))[1:])
    v = np.zeros(400)  # an AR(1) input with lag-1 autocorrelation near 0.6
    e = rng.normal(size=400)
    for t in range(1, 400):
        v[t] = 0.6 * v[t - 1] + e[t]
    r1 = np.corrcoef(v[:-1], v[1:])[0, 1]
    a = qc.ar1_surrogates(pd.Series(v), 500, np.random.default_rng(2))
    am = a - a.mean(axis=1, keepdims=True)
    lag1 = (am[:, :-1] * am[:, 1:]).sum(axis=1) / (am ** 2).sum(axis=1)
    assert abs(np.median(lag1) - r1) < 0.05


def test_q3_calibration_statistic_matches_the_plan_test():
    from kelp import q3
    from kelp import q3_calibration as qc
    rng = np.random.default_rng(8)
    idx = pd.RangeIndex(q3.q(2012, 1), q3.q(2019, 4) + 1)
    c = pd.Series(rng.normal(size=len(idx)), index=idx)
    c.iloc[3] = np.nan
    w = pd.Series(rng.normal(size=len(idx)) - 0.5 * c.fillna(0).to_numpy(), index=idx)
    w.iloc[10] = np.nan
    for drop in (False, True):
        pos = [qc.positions(c, w, lag, drop) for lag in q3.LAGS]  # checked against q3.pairs inside
        t = qc.max_abs_rho(c, w.to_numpy()[None, :], pos)[0]
        assert t == pytest.approx(np.nanmax(np.abs(q3.rhos(c, w, drop))))
    r = qc.surrogate_test(c, w, False, "phase", 19, np.random.default_rng(0))
    assert r["n_surrogates"] == 19 and round(r["p"] * 20) == pytest.approx(r["p"] * 20)
    assert qc.surrogate_p(1.0, np.array([0.2, 0.5, 1.0])) == 0.5


def test_seed_summary_permutation_and_measures():
    from kelp import seeds
    assert seeds.permutation_p(np.arange(5.0), np.arange(5.0) + 10) == pytest.approx(2 / 252)  # the smallest p
    assert seeds.permutation_p(np.ones(5), np.ones(5)) == 1.0
    s, y = np.array([0.9, 0.8, 0.3, 0.1]), np.array([True, True, False, False])
    m = seeds.measures(s, y, s >= 0.5, 0.5)
    assert m["ap"] == pytest.approx(1) and m["f1_called"] == pytest.approx(1) and m["f1_at_kw"] == pytest.approx(1)


def test_landsat_decision_and_naip():
    from kelp import landsat as ls
    assert ls.decide(0.01, 0.008) == "agrees with Kelpwatch more"
    assert ls.decide(-0.01, 0.04) == "agrees with Kelpwatch less"
    assert ls.decide(0.05, 0.2) == "no clear difference"
    cells = {"r": pd.DataFrame({"pred": [1, np.nan, 1, 0]}, index=[10, 11, 12, 13])}
    naip = pd.DataFrame({"station": [10, 11, 12, 13], "naip": pd.array([1, 1, None, 0], dtype="Int64")})
    # The unlabeled cell is left out; the cell with no call counts as not matching.
    assert ls.naip_right(cells, naip) == ({"r": 2}, {"r": 2}, 3)


def test_landsat_scores_and_q2a():
    from kelp import landsat as ls
    from kelp.metrics import ABSENT, PRESENT
    c = pd.DataFrame({"role": ["val", "val"] + ["test_far"] * 4,
                      "label": [PRESENT, ABSENT, PRESENT, PRESENT, ABSENT, ABSENT],
                      "prob": [0.9, 0.1, 0.8, 0.4, 0.6, 0.1], "pred": [1, 0, 1, 0, 1, 0]})
    ok = pd.Series(True, index=c.index)
    r = ls.scores(c, ok, "test_far")
    # Errors are the 0.4 kelp cell and the 0.6 empty cell, the two least sure: AUC 1; the least sure 10% (1 cell)
    # holds 1 of the 2 errors. AP: kelp at ranks 1 and 3, so (1 + 2/3) / 2.
    assert (r["cells"], r["kelp_cells"]) == (4, 2) and r["auc_conf"] == 1.0 and r["caught10"] == 0.5
    assert r["ap"] == pytest.approx(5 / 6) and r["f1_called"] == pytest.approx(0.5)
    c.loc[c.role == "test_far", "label"] = ABSENT
    assert np.isnan(ls.scores(c, ok, "test_far")["ap"])  # no kelp on the coast that year


def test_independent_planet_classes_prf_sign_flip_and_decision():
    from kelp import independent as ind
    share = np.array([0.0, 0.1, 0.2, 0.6])
    assert list(ind.planet_classes(share, 0.2)) == [0, -1, 1, 1]
    assert list(ind.planet_classes(share, 0.0)) == [0, 1, 1, 1]  # "any": above 0
    assert list(ind.planet_classes(share, 0.5)) == [0, -1, -1, 1]
    r = ind.prf(np.array([1, 1, 0, 0], bool), np.array([1, 0, 1, 0], bool))
    assert (r["tp"], r["fp"], r["fn"]) == (1, 1, 1) and r["f1"] == pytest.approx(0.5)
    assert ind.sign_flip_p(np.ones(8)) == pytest.approx(2 / 256)  # 8 years, all one way: the smallest p
    assert ind.sign_flip_p(np.array([1.0, -1.0])) == 1.0
    # A direction needs both Kelpwatch comparisons below 0.05 and on the same side.
    assert ind.decide([(0.02, 0.01), (0.01, 0.03)]) == "OlmoEarth closer to Planet"
    assert ind.decide([(-0.02, 0.01), (-0.01, 0.03)]) == "Kelpwatch closer to Planet"
    assert ind.decide([(0.02, 0.01), (-0.01, 0.03)]) == "no clear difference"
    assert ind.decide([(0.02, 0.01), (0.01, 0.2)]) == "no clear difference"


def test_independent_maps_take_three_of_five_and_both_kelpwatch_rules():
    from kelp import independent as ind
    idx = pd.Index([1, 2, 3, 4], name="station")
    preds = [[1, 0, 1, 0], [1, 0, 1, 0], [0, 1, np.nan, 0], [0, 1, 1, 0], [0, 1, 1, 0]]  # per run, per cell
    cells = {r: pd.DataFrame({"role": "test_far", "area": [300.0, 100.0, -1.0, 0.0], "pred": p}, index=idx)
             for r, p in zip(ind.RUNS, preds)}
    ok, kelp = ind.maps(cells)
    assert list(ok) == [True, True, False, True]  # a missing call or a missing Kelpwatch value drops the cell
    assert list(kelp["olmoearth"][[0, 1, 3]]) == [False, True, False]  # 2 of 5, 3 of 5, 0 of 5
    assert list(kelp["kelpwatch_20"][[0, 1, 3]]) == [True, False, False]  # a third of the cell, 11%, none
    assert list(kelp["kelpwatch_any"][[0, 1, 3]]) == [True, True, False]


def test_independent_diver_measures(tmp_path):
    from kelp import independent as ind
    # Seasonal survey: one row per plant. Quadrat side A holds two plants (10 and 6 fronds), B none (one 0 row), C a
    # plant with a missing count (left out whole), and an August row that is not April to June.
    s = pd.DataFrame({"YEAR": [2020] * 6, "MONTH": [5, 5, 5, 5, 5, 8], "DATE": ["2020-05-01"] * 5 + ["2020-08-01"],
                      "SITE": ["AQUE"] * 6, "TRANSECT": [1] * 6, "QUAD": [20] * 6,
                      "SIDE": ["A", "A", "B", "C", "C", "A"], "FRONDS": [10, 6, 0, 4, -99999, 50], "AREA": [20] * 6})
    s.to_csv(tmp_path / "s.csv", index=False)
    assert ind.seasonal_fronds(tmp_path / "s.csv").loc[("AQUE", 2020)] == pytest.approx(16 / 40)  # sides A and B
    # Standing crop: April 1.0, May no kelp (canopy share -99999, so canopy 0), June a missing share (dropped).
    c = pd.DataFrame({"SITE": ["MOHK"] * 4, "DATE": ["2020-04-10", "2020-05-10", "2020-06-10", "2020-09-10"],
                      "FSC_DRY": [2.0, 0.0, 4.0, 9.0], "FSC_FRACTION_CANOPY": [0.5, -99999, -99999, 1.0]})
    c.to_csv(tmp_path / "c.csv", index=False)
    assert ind.standing_canopy(tmp_path / "c.csv").loc[("MOHK", 2020)] == pytest.approx(0.5)  # mean of 1.0 and 0


def test_usgs_landsat_wrapper_and_layer(monkeypatch):
    """cluster/usgs_landsat_kelp.py against a stand-in for rslearn's USGS source (the test venv has no rslearn)."""
    import json
    import sys
    import types
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    bands = [f"B{i}" for i in range(1, 12)]
    found = [{"displayId": "LC08_L1TP_042036_20150101_20200910_02_T1"},
             {"displayId": "LO08_L1TP_042036_20150101_20200910_02_T1"},
             {"displayId": "LC08_L1GT_175214_20150101_20200910_02_T2"}, {"entityId": "no product ID"}]

    fails = []  # errors the stand-in's login raises first, one per try

    class Source:  # stand-in for rslearn.data_sources.usgs_landsat.LandsatOliTirs
        def __init__(self, username=None, token=None, sort_by=None, timeout=None, context=None):
            if fails:
                raise fails.pop(0)
            self.bands, self.ingested, self.groups = bands, [], []
            self.client = types.SimpleNamespace(scene_search=lambda *a, **k: list(found))

        def get_items(self, geometries, query_config):
            return self.groups

        def ingest(self, tile_store, items, geometries):
            self.ingested.append(list(items))

    for name, attrs in (("rslearn", {}), ("rslearn.data_sources", {}),
                        ("rslearn.data_sources.data_source", {"DataSourceContext": object}),
                        ("rslearn.data_sources.usgs_landsat", {"LandsatOliTirs": Source})):
        monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(**attrs))
    monkeypatch.delitem(sys.modules, "usgs_landsat_kelp", raising=False)
    monkeypatch.syspath_prepend(str(root / "cluster"))
    m = importlib.import_module("usgs_landsat_kelp")

    assert m.day_oli_tirs("LC09_L1TP_043036_20240412_20240412_02_T1")
    for bad in ("LO08_L1TP_042036_20150101_20200910_02_T1", "LT08_L1GT_042036_20150101_20200910_02_T2",
                "LC08_L1GT_175214_20150101_20200910_02_T2", "LC08_L1TP_04203_20150101", "garbage", None):
        assert not m.day_oli_tirs(bad), bad
    import requests

    def http(code):
        return requests.HTTPError(f"{code} error", response=types.SimpleNamespace(status_code=code))

    waits = []
    fails[:] = [http(500), http(429), requests.ConnectionError("dropped")]
    assert m.retry_login(lambda: Source() and "in", wait=10, sleep=waits.append) == "in" and not fails
    assert len(waits) == 3 and all(10 * 2 ** k * 0.5 <= w <= 10 * 2 ** k * 1.5 for k, w in enumerate(waits))
    for err in (http(401), ValueError("no M2M_TOKEN")):  # a rejected token or a missing setting: no new try
        waits.clear()
        fails[:] = [err]
        with pytest.raises(type(err)):
            m.retry_login(Source, sleep=waits.append)
        assert waits == []
    waits.clear()
    fails[:] = [http(503)] * 3
    with pytest.raises(requests.HTTPError):
        m.retry_login(Source, tries=3, sleep=waits.append)
    assert len(waits) == 2

    monkeypatch.setattr(m.LandsatOliTirsDay, "login_wait", 0)
    fails[:] = [http(500)]
    ds = m.LandsatOliTirsDay(sort_by="cloud_cover")  # the 500 of AICR job 1950426, then a login that works
    assert not fails
    assert [r.get("displayId", r.get("entityId")) for r in ds.client.scene_search()] == [
        "LC08_L1TP_042036_20150101_20200910_02_T1", "no product ID"]

    class Store:
        ready = {("a", b) for b in bands} | {("b", "B1")}

        def is_raster_ready(self, item, band_names):
            return (item, band_names[0]) in self.ready

    ds.ingest(Store(), ["a", "b"], [1, 2])
    ds.ingest(Store(), ["a"], [1])
    assert ds.ingested == [["b"]]  # "a" has all 11 bands: never passed on, so no download links are asked for

    item = types.SimpleNamespace
    ds.groups = [[types.SimpleNamespace(items=[item(name="LC08_L1TP_042036_20150101_20200910_02_T1")])]]
    assert ds.get_items([], None) is ds.groups
    ds.groups = [[types.SimpleNamespace(items=[item(name="LT08_L1GT_042036_20150101_20200910_02_T2")])]]
    with pytest.raises(AssertionError):
        ds.get_items([], None)

    usgs, aws = (json.loads((root / "cluster" / f).read_text()) for f in ("landsat_layer.json", "landsat_layer_aws.json"))
    assert usgs["data_source"]["class_path"] == "usgs_landsat_kelp.LandsatOliTirsDay" and usgs["data_source"]["ingest"]
    for key in ("type", "band_sets", "resampling_method", "compositing_method"):
        assert usgs[key] == aws[key], key
    for key in ("duration", "query_config"):
        assert usgs["data_source"][key] == aws["data_source"][key], key
    assert usgs["data_source"]["init_args"]["sort_by"] == aws["data_source"]["init_args"]["sort_by"] == "cloud_cover"


def test_naip2022_seam_rule_and_grey_pixels():
    from kelp.handlabels import naip2022_sample as ns
    full = np.full((4, 4, 4), 50, np.uint8)
    half = np.zeros((4, 4, 4), np.uint8)
    half[:, :, :2] = 90
    other = np.zeros((4, 4, 4), np.uint8)
    other[:, :, 1:] = 70
    a, valid, used = ns.compose([half, full])  # the whole chip from the first quad that has every pixel
    assert used == [1] and valid.all() and (a == 50).all()
    a, valid, used = ns.compose([half, other])  # none has every pixel: each pixel from the first that has it
    assert used == [0, 1] and valid.all() and (a[:, :, :2] == 90).all() and (a[:, :, 2:] == 70).all()
    a, valid, used = ns.compose([half])
    assert used == [0] and valid.sum() == 8 and (a[:, :, 2:] == 0).all()
    chip = np.full((4, 500, 500), 100, np.uint8)
    chip[:, :, :10] = 0  # pixels no quad has
    img = np.asarray(ns.draw(chip, np.zeros(4), np.full(4, 200.0)))
    assert tuple(img[250, 5]) == (128, 128, 128) and tuple(img[250, 250]) == (127, 127, 127)
    assert tuple(img[224, 224]) == (255, 230, 0)
    lo, hi = ns.stretch([chip])  # the grey pixels are left out of the stretch
    assert (lo == 100).all() and (hi == 100).all()


def test_naip2022_keep_rule_and_decoys():
    import shapely
    from kelp.handlabels import naip2022_sample as ns
    polys = [shapely.box(0, 0, 100, 100), shapely.box(100, 0, 200, 100)]
    keep, when = ns.keep_rule(np.array([50.0, 100.0, 150.0, 300.0]), np.array([50.0] * 4), polys,
                              ["2022-05-13", "2022-07-02"])
    assert list(keep) == [True, False, False, False]  # touching a July quad, or no quad at the centre
    assert when[1] == "2022-05-13;2022-07-02" and when[3] == ""
    kw = np.array([1, 1, 0, 0, 0, 1, 0])
    agree = np.arange(7)
    dk, dn = ns.decoys(agree, kw)  # fewer than 25 in a class: all of them
    assert sorted(dk) == [0, 1, 5] and sorted(dn) == [2, 3, 4, 6]
    dk2, dn2 = ns.decoys(agree, kw)
    assert list(dk2) == list(dk) and list(dn2) == list(dn)


def test_naip2022_warp_copies_values_and_leaves_outside_zero():
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    from kelp.handlabels import naip2022_sample as ns
    src = np.full((4, 600, 600), 77, np.uint8)
    src[:, 300, 300] = 0  # a real all-zero pixel must stay 0, not be nudged to 1
    prof = {"driver": "GTiff", "width": 600, "height": 600, "count": 4, "dtype": "uint8", "crs": "EPSG:26911",
            "transform": from_origin(1000.0, 5000.0, 0.6, 0.6)}
    with MemoryFile() as mf:
        with mf.open(**prof) as d:
            d.write(src)
        with mf.open() as d:
            # the chip grid starts 75 m (125 pixels) left of the quad, so its left quarter lies outside it
            a = ns.warp_array(d, 26911, from_origin(1000.0 - 75.0, 5000.0 - 30.0, 0.6, 0.6))
    assert a.shape == (4, 500, 500)
    # chip pixel (r, c) is source pixel (r + 50, c - 125): the grids align, so nearest neighbour copies exactly
    assert (a[:, :, :125] == 0).all()  # outside the quad
    assert (a[:, 250, 425] == 0).all()  # the real zero, copied as 0
    inside = a[:, :, 125:].copy()
    inside[:, 250, 300] = 77
    assert (inside == 77).all()


def test_naip2022_scenes_square_mean_window_and_groups():
    from rasterio.transform import from_origin

    from kelp.handlabels import naip2022_scenes as sc
    arr = np.zeros((2, 10, 10), dtype=np.uint16)
    arr[0] = np.arange(10)[None, :] + 1  # band 0: column + 1
    arr[1] = (np.arange(10)[:, None] + 1) * 10  # band 1: (row + 1) * 10, row 0 the north edge
    tf = from_origin(1000.0, 2000.0, 10, 10)  # x 1000 to 1100, y 1900 to 2000
    v = sc.square_mean(arr, tf, 1050.0, 1950.0)  # columns and rows 3.5 to 6.5: weights 0.5, 1, 1, 0.5
    assert v[0] == pytest.approx(5.5) and v[1] == pytest.approx(55.0)
    assert sc.square_mean(arr, tf, 1050.0, 1975.0)[1] == pytest.approx(30.0)  # rows 1 to 3, values 20 to 40
    assert sc.square_mean(arr, tf, 1005.0, 1950.0) is None  # reaches past the west edge
    arr[:, 5, 5] = 0
    assert sc.square_mean(arr, tf, 1050.0, 1950.0) is None  # touches a pixel with every band 0
    assert sc.window_name(11, 1280 * 3 + 5, 1280 * 7 + 1279.9) == "z11_3_7"
    assert [sc.group_of(k, o) for k, o in ((1, True), (1, False), (0, True), (0, False), (-1, True))] == \
        ["both_kelp", "missed", "oe_only", "both_none", None]


def test_landsat_census_vote_counts_and_looks(tmp_path):
    from kelp import landsat as ls
    calls = np.array([[1, 1, 1, 0, 0], [1, 1, 0, 0, 0], [1, 1, 1, np.nan, np.nan], [1, 1, 0, 0, np.nan]])
    assert list(ls.vote(calls)) == [1, 0, 1, 0]  # kelp where at least 3 runs call kelp, none everywhere else
    pop = pd.DataFrame({"station": [1, 2, 3, 4, 5, 6, 7], "naip": ["1", "0", "?", "1", "1", "0", "0"],
                        "part": ["kelpwatch_only", "olmoearth_only", "olmoearth_only", "kelpwatch_only",
                                 "olmoearth_only", "kelpwatch_only", "kelpwatch_only"]})
    c = ls.census_counts([1, 1, 1, np.nan, 0, 0, np.nan], pop)
    # Right: cell 1 (kelp on Kelp) and cell 6 (none on No kelp). Wrong: 2 and 5. No call, so not right: 4 and 7.
    assert c["with_call"] == 5 and c["matches"] == 2
    assert (c["kelpwatch_only_cells"], c["kelpwatch_only_called_kelp"], c["kelpwatch_only_naip_kelp"],
            c["kelpwatch_only_naip_none"], c["kelpwatch_only_naip_unsure"]) == (4, 1, 1, 0, 0)
    assert (c["olmoearth_only_cells"], c["olmoearth_only_called_kelp"], c["olmoearth_only_naip_kelp"],
            c["olmoearth_only_naip_none"], c["olmoearth_only_naip_unsure"]) == (3, 2, 0, 1, 1)
    for name, done in (("z11_1_1", 3), ("z11_1_2", 1), ("z11_1_3", 0)):
        for g in range(done):
            d = tmp_path / "windows" / "predict_2022" / name / "layers" / ("landsat" if g == 0 else f"landsat.{g}")
            d.mkdir(parents=True)
            (d / "completed").touch()
        (tmp_path / "windows" / "predict_2022" / name).mkdir(parents=True, exist_ok=True)
    assert ls.landsat_looks(tmp_path, 2022) == {"0": 1, "1": 1, "2": 0, "3": 1}
    assert ls.landsat_looks(tmp_path, 2024) is None
    assert ls.training_looks(tmp_path) is None
    for name, split, done in (("a", "train", 3), ("b", "train", 2), ("c", "val", 3), ("d", "test", 0)):
        w = tmp_path / "windows" / "label_q2" / name
        for g in range(done):
            (w / "layers" / ("landsat" if g == 0 else f"landsat.{g}")).mkdir(parents=True)
            (w / "layers" / ("landsat" if g == 0 else f"landsat.{g}") / "completed").touch()
        w.mkdir(parents=True, exist_ok=True)
        (w / "metadata.json").write_text('{"options": {"split": "%s", "zone": "32610"}}' % split)
    assert ls.training_looks(tmp_path) == {"test": {"0": 1, "1": 0, "2": 0, "3": 0},
                                           "train": {"0": 0, "1": 0, "2": 1, "3": 1},
                                           "val": {"0": 0, "1": 0, "2": 0, "3": 1}}
