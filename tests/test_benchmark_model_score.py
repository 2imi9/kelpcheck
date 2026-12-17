"""Tests of the foundation models' scoring (kelp/benchmark_model_score.py), with stand-in arrays."""

import json

import numpy as np
import pandas as pd
import pytest

from kelp import benchmark as b
from kelp import benchmark_model_score as m
from kelp import benchmark_score as s


def stacked(*rows):
    return np.stack([np.stack(rows, 1)]).astype(int)


def test_change_is_zero_when_both_references_agree_and_found_when_they_do_not(monkeypatch):
    monkeypatch.setattr(s, "N_BOOT", 300)
    rng = np.random.default_rng(1)
    n = 60
    block, coast = [f"b{i // 3}" for i in range(n)], ["far" if i < 30 else "middle" for i in range(n)]
    kelp, none, one = rng.integers(8, 30, n), rng.integers(8, 30, n), np.ones(n)
    good, poor = stacked(kelp - 1, one, one, none - 1), stacked(kelp - 5, 5 * one, 5 * one, none - 5)
    assert m.interval_of_change((good, poor), (good, poor), block, coast)[:3] == pytest.approx((0, 0, 0))
    d, low, high, blocks, again = m.interval_of_change((good, poor), (poor, poor), block, coast)
    assert d == pytest.approx(s.miou(good[0].sum(0)) - s.miou(poor[0].sum(0))) and 0 < low < d < high and blocks == 20
    # with no lead on the second reference the change is the plain difference, on the same draws
    assert (d, low, high, blocks, again) == pytest.approx(s.interval(good, poor, block, coast))
    with pytest.raises(AssertionError, match="same pixels"):
        m.interval_of_change((good, poor), (good, poor + 1), block, coast)


def test_pairs_are_the_plans():
    assert len(m.RUNS) == 9 and len(m.PAIRS) == len(set(m.PAIRS)) == 22
    assert m.SECOND["oe_tiny_preset"] == "OlmoEarth v1.2 Tiny, preset size"


def test_a_full_run_on_stand_in_files(tmp_path, monkeypatch, capsys):
    """Two windows a split. OlmoEarth Tiny at 40 m is Kelpwatch itself; NAIP is its opposite in one corner."""
    monkeypatch.setattr(s, "N_BOOT", 100)
    data, pred = tmp_path / "data", tmp_path / "pred"
    data.mkdir()
    rng = np.random.default_rng(0)
    rows, truth = [], {}
    for split in ("train", "test_same_coast", "test_new_coasts"):
        kelp = rng.random((2, 8, 8)) < 0.4
        kelp[:, 0, :2] = [True, False]
        s2 = np.full((2, 3, 12, 8, 8), 100, np.uint16)
        s2[:, :, b.BANDS.index("B08")] = np.where(kelp, 400, 90)[:, None]
        s2[:, :, b.BANDS.index("B06")] = np.where(kelp, 300, 100)[:, None]
        np.save(data / f"{split}_s2.npy", s2)
        np.save(data / f"{split}_mask.npy", kelp.astype(np.uint8))
        np.save(data / f"{split}_classes.npy", kelp.astype(np.uint8))
        truth[split] = kelp
        rows += [{"split": split, "window": i, "block_id": f"{split}{i}", "year": 2020 + 2 * i,
                  "coast": ["middle", "far"][i] if split == "test_new_coasts" else "training"} for i in range(2)]
    pd.DataFrame(rows).to_csv(data / "windows.csv", index=False)
    naip = np.full((2, 8, 8), 255, np.uint8)
    naip[:, :3] = truth["test_new_coasts"][:, :3]
    naip[:, 2] = 1 - naip[:, 2]
    naip[:, 1, 7] = 3
    np.save(data / "test_new_coasts_naip_classes.npy", naip)
    np.save(data / "test_new_coasts_last_year_classes.npy", np.zeros((2, 8, 8), np.uint8))
    for run in m.RUNS:
        (pred / run).mkdir(parents=True)
        for seed in m.SEEDS:
            calls = {f"{t}_call": (truth[t] if run == "oe_tiny_40m" else np.zeros((2, 8, 8))).astype(np.uint8)
                     for t in ("test_same_coast", "test_new_coasts")}
            np.savez_compressed(pred / run / f"seed{seed}.npz", **calls)
            (pred / run / f"seed{seed}.json").write_text(json.dumps({"run": run, "seed": seed, "check": False}))
    m.main(["--data", str(data), "--pred", str(pred), "--out", str(tmp_path / "out")])
    t = pd.read_csv(tmp_path / "out" / "scores.csv", keep_default_na=False, na_values=[""])
    top = t[(t.test == "test_new_coasts") & (t.reference == "Kelpwatch") & (t.group == "all")].set_index("map")
    assert top.miou[m.FIRST] == 1 and top.seeds[m.FIRST] == 3 and top.pixels[m.FIRST] == 128
    assert top.miou["DOFA Base"] == pytest.approx(top.miou["All none"])
    c = pd.read_csv(tmp_path / "out" / "comparisons.csv")
    assert len(c) == 22 * 4
    h = pd.read_csv(tmp_path / "out" / "changes.csv").set_index("map")
    assert len(h) == 9 and h.change[m.FIRST] == pytest.approx(0) and h.pixels[m.FIRST] == 46  # NDVI equals it here
    assert h.change["DOFA Base"] == pytest.approx(h.lead_kelpwatch["DOFA Base"] - h.lead_naip["DOFA Base"])
    assert h.change["DOFA Base"] < 0
    assert len(json.loads((tmp_path / "out" / "summary.json").read_text())["verdicts"]) == 22 * 2
    (pred / "oe_tiny_40m" / "seed0.json").write_text(json.dumps({"run": "oe_tiny_40m", "seed": 0, "check": True}))
    with pytest.raises(AssertionError, match="try-out"):
        m.load_calls(pred, "test_new_coasts", (2, 8, 8))
