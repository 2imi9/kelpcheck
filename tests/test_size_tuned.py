"""Tests of the tuned model-size analysis, chips and estimate (protocols/model_size/prereg_model_size_tuned.md), with
stand-in data: no cells files, no network, no chips, no labels."""

import argparse
import json

import numpy as np
import pandas as pd
import pytest

from kelp import size as sz
from kelp import size_tuned as st
from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import size_naip_estimate as sne
from kelp.handlabels import size_naip_sample as sns
from kelp.handlabels import size_tuned_naip_estimate as stne
from kelp.handlabels import size_tuned_naip_sample as stn


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_arms_pairs_and_decision_k2_are_the_plans():
    assert st.ARMS["tiny_t"] == [f"tu_tiny_{s}" for s in range(5)]
    assert st.ARMS["base_t"] == st.ARMS["b12"] == sz.ARMS["b12"] and st.SAME_RUNS == {"base_t": "b12"}
    assert st.ARMS["s2"] == sz.ARMS["s2"] and st.ARMS["ts_base"] == sz.ARMS["ts_base"]
    assert st.PAIRS == [("base_t", "tiny_t"), ("base_t", "b12"), ("tiny_t", "s2"), ("s2", "ts_base")]
    assert st.DECISION == {"year": 2024, "coast": "far", "measure": "ap", "arm": "base_t", "against": "tiny_t"}
    assert st.runs_of() == [*st.ARMS["tiny_t"], *sz.ARMS["b12"], *sz.ARMS["s2"], *sz.ARMS["ts_base"]]
    assert st.YEARS == (2024, 2022, 2020) and st.MEASURES == sz.MEASURES


def test_missing_cells_files_are_listed_once_per_run(tmp_path, monkeypatch):
    monkeypatch.setattr(st.C, "PROCESSED", tmp_path)
    for n in st.runs_of()[:-1]:
        write(tmp_path / "predictions" / f"{n}_2024Q2_cells.csv", "")
    assert st.missing_files((2024,)) == ["ts_base_4_2024Q2_cells.csv"]
    (tmp_path / "predictions" / "sz_b12_0_2024Q2_cells.csv").unlink()  # a b12 run: listed once, not once per arm
    assert st.missing_files((2024,)) == ["sz_b12_0_2024Q2_cells.csv", "ts_base_4_2024Q2_cells.csv"]


def test_year_runs_scores_each_run_once_and_gives_base_t_the_b12_rows(monkeypatch):
    scored = []

    def load(names, year):
        assert names == st.runs_of() and year == 2022
        return {n: n for n in names}, None, np.array([True, True, False])

    def scores(c, ok, role):
        scored.append((c, role))
        return {"cells": int(ok.sum()), "ap": int(c.rsplit("_", 1)[1]) / 100}

    monkeypatch.setattr(st.ls, "load", load)
    monkeypatch.setattr(st.ls, "scores", scores)
    runs, n = st.year_runs(2022)
    assert n == 2 and len(scored) == len(set(scored)) == 2 * len(st.runs_of())
    assert len(runs) == 2 * 25 and list(dict.fromkeys(runs.arm)) == list(st.ARMS) and set(runs.year) == {2022}
    b, t = runs[runs.arm == "base_t"], runs[runs.arm == "b12"]
    assert list(b.run) == list(t.run) == [n for n in sz.ARMS["b12"] for _ in range(2)] and list(b.ap) == list(t.ap)


def test_arm_table_and_decision_k2():
    base = {"tiny_t": 0.95, "b12": 0.92, "s2": 0.93, "ts_base": 0.93}
    rows = [{"run": f"{a}_{s}", "arm": a, "coast": c, **{m: base[a] + s / 1000 for m in st.MEASURES}}
            for a in base for s in range(5) for c in ("middle", "far")]
    rows += [{**r, "arm": "base_t"} for r in rows if r["arm"] == "b12"]
    t = sz.arm_table(pd.DataFrame(rows), pairs=st.PAIRS)
    d = t["far"]["pairs"]["base_t minus tiny_t"]["ap"]
    assert d["diff"] == pytest.approx(-0.03) and d["p"] == pytest.approx(2 / 252)  # the 5 and 5 apart
    assert t["far"]["pairs"]["base_t minus b12"]["ap"] == {"diff": pytest.approx(0), "p": 1.0}  # the same runs
    assert t["far"]["pairs"]["tiny_t minus s2"]["ap"]["diff"] == pytest.approx(0.02)
    k = st.decision_k2(t)
    assert k["decision"] == "agrees with Kelpwatch less" and (k["year"], k["coast"], k["measure"]) == (2024, "far", "ap")
    assert k["runs"] == {"arm": sz.ARMS["b12"], "against": st.ARMS["tiny_t"]}


def test_body_drops_only_the_header():
    assert st.body("# a\n# b\nx: 1\n# c\ny: 2\n") == ["x: 1", "# c", "y: 2"]
    assert st.body("# only a header\n") == []


def test_check_picks_needs_round_2s_picks_and_only_header_changes(tmp_path):
    body = "seed_everything: 0\nmodel: {a: 1}\n"
    for f in (*st.TUNED.values(), *(f for _, f in st.PICKS.values())):
        write(tmp_path / f, f"# header of {f}\n" + body)
    sizes = {"tiny": {"pick": {"pick": "F2", "file": "cluster/tune/tiny_f2.yaml"}},
             "base": {"pick": {"pick": "C0", "why": "no challenger", "file": "cluster/model_base12.yaml"}}}
    res = tmp_path / "results.json"
    res.write_text(json.dumps({"meta": {"round": 2}, "sizes": sizes}))
    assert st.check_picks(res, tmp_path) == {z: s["pick"] for z, s in sizes.items()}
    write(tmp_path / st.TUNED["tiny"], "# another header\n# of two lines\n" + body)
    assert st.check_picks(res, tmp_path)  # only the header changed
    write(tmp_path / st.TUNED["tiny"], "# header\n" + body.replace("a: 1", "a: 2"))
    with pytest.raises(SystemExit, match="only its header"):
        st.check_picks(res, tmp_path)
    write(tmp_path / st.TUNED["tiny"], "# header\n" + body)
    res.write_text(json.dumps({"meta": {"round": 2}, "sizes": {**sizes, "base": {"pick": {
        "pick": "C5", "file": "cluster/tune/base_c5.yaml"}}}}))
    with pytest.raises(SystemExit, match="picked C5"):
        st.check_picks(res, tmp_path)
    res.write_text(json.dumps({"meta": {"round": 1}, "sizes": sizes}))
    with pytest.raises(SystemExit, match="not round 2"):
        st.check_picks(res, tmp_path)


def test_check_configs_needs_the_tuned_file_with_each_seed(tmp_path):
    text = "# tuned\nseed_everything: 0\ntrainer: {max_epochs: 50}\n"
    write(tmp_path / st.TUNED["tiny"], text)
    cfg = tmp_path / "configs"
    for s, n in enumerate(st.ARMS["tiny_t"]):
        write(cfg / f"{n}.yaml", text.replace("seed_everything: 0", f"seed_everything: {s}"))
    st.check_configs(cfg, tmp_path)
    write(cfg / "tu_tiny_3.yaml", text.replace("seed_everything: 0", "seed_everything: 3").replace("50", "100"))
    with pytest.raises(SystemExit, match="tu_tiny_3"):
        st.check_configs(cfg, tmp_path)
    write(cfg / "tu_tiny_3.yaml", text)  # seed 0 in seed 3's config
    with pytest.raises(SystemExit, match="tu_tiny_3"):
        st.check_configs(cfg, tmp_path)


def test_the_committed_tuned_files_are_their_picks():
    for z, (_, f) in st.PICKS.items():
        assert st.body((st.C.ROOT / st.TUNED[z]).read_text()) == st.body((st.C.ROOT / f).read_text())


def test_chip_maps_letters_and_seeds():
    assert stn.MAPS == ("ts_base", "s2", "s2l8", "l8", "b12", "tiny_t", "base_t") and stn.NEW == ("tiny_t", "base_t")
    assert stn.ARMS["tiny_t"] == st.ARMS["tiny_t"] and stn.ARMS["base_t"] == stn.ARMS["b12"] == sz.ARMS["b12"]
    assert stn.OLD == sns.MAPS and stn.SEED == 81 and (stn.DECOYS, stn.REPEATS, stn.CAP) == (5, 10, 300)
    used = {*ns.PREFIX.values(), *sns.PREFIX.values(), "H", "C", "Y", "X", "K", "V", "W", "S", "T", "U"}
    assert stn.PREFIX == {2024: "D", 2022: "E", 2020: "F"} and not set(stn.PREFIX.values()) & used


def test_earlier_adds_the_first_size_plans_set_last_with_no_census_rows(tmp_path, monkeypatch):
    base = [("first", pd.DataFrame({"id": ["H1", "H2"], "station": ["a", "e"]}), np.array([True, False])),
            ("landsat", pd.DataFrame({"id": ["P1"], "station": ["b"]}), np.zeros(1, bool))]
    monkeypatch.setattr(stn.sns, "earlier", lambda year, a: list(base))
    write(tmp_path / "2024" / "key" / "key.csv", "id,station\nL001,c\nL002,a\n")
    a = argparse.Namespace(size=str(tmp_path))
    keys = stn.earlier(2024, a)
    assert [k[0] for k in keys] == ["first", "landsat", tmp_path / "2024"] and not keys[-1][2].any()
    first = sns.first_chips(keys)
    assert first["a"] == ("first", "H1", True) and first["c"] == (tmp_path / "2024", "L001", False)  # a: first stands
    got = stn.source_of(first, ["a", "e", "b", "c", "d"], keys[-2][0], keys[-1][0])
    assert list(got) == ["census", "earlier", "landsat", "size", ""]
    write(tmp_path / "2022" / "key" / "key.csv", "id,station\nL001,c\n")  # 2024's letter in the 2022 folder
    with pytest.raises(AssertionError, match="2022"):
        stn.earlier(2022, a)


def test_decoys_need_all_seven_maps_to_agree_and_use_seed_81():
    kw = np.array([1, 1, 1, 0, 0, 0, 1, 0, 1, 0, 1, 1, 1, 0, 0, 0])
    votes = {m: kw.copy() for m in stn.MAPS}
    votes["tiny_t"][2] = 0  # cell 2: only the tiny_t map differs
    votes["base_t"][3] = 1  # cell 3: only the base_t map differs
    labeled = np.zeros(len(kw), bool)
    labeled[6] = True
    dk, dn = stn.decoys(kw, votes, labeled, 2024)
    rng = np.random.default_rng([2024, 81])
    assert list(dk) == list(rng.choice(np.array([0, 1, 8, 10, 11, 12]), 5, replace=False))
    assert list(dn) == list(rng.choice(np.array([4, 5, 7, 9, 13, 14, 15]), 5, replace=False))
    assert [list(x) for x in stn.decoys(kw, votes, labeled, 2024)] != [list(x) for x in sns.decoys(kw, votes, labeled, 2024)]


def test_repeats_use_seed_82_on_census_cells_in_order():
    census = np.array([40, 3, 17, 8, 22, 5, 31, 12, 9, 50, 61, 2])
    r = stn.repeats(census, 2020)
    pos = np.sort(census)
    assert list(r) == list(pos[np.random.default_rng([2020, 82]).choice(len(pos), 10, replace=False)])
    assert list(stn.repeats(census[::-1], 2020)) == list(r)


def test_selection_takes_the_tuned_maps_only():
    kw = np.array([1, 0, 1, 0, 1])
    b12 = np.array([1, 1, 1, 0, 1])
    votes = {"ts_base": kw.copy(), "b12": b12, "base_t": b12.copy(), "tiny_t": np.array([0, 0, 1, 1, 1])}
    labeled = np.array([False, True, False, False, False])
    new, differ = ns.select(kw, votes, labeled, arms=stn.NEW)
    assert list(new) == [0, 3] and list(differ) == ["tiny_t", "base_t"]  # cell 1: base_t differs, but a chip covers it


def test_n2_pairs_maps_and_words_are_the_plans():
    assert stne.MAPS == stn.MAPS and stne.DECISION == ("base_t", "tiny_t") and stne.PAIRS[0] == stne.DECISION
    reported = {("base_t", "b12"), ("base_t", "kelpwatch"), ("tiny_t", "s2"), ("tiny_t", "kelpwatch"), ("s2", "ts_base")}
    assert {stne.DECISION} | reported | set(sne.CHECKED) | set(stne.FIRST_PLAN) == set(stne.PAIRS)
    assert len(stne.PAIRS) == len(set(stne.PAIRS)) == 9
    assert stne.FIRST_PLAN == [sne.DECISION] and stne.CHECKED == sne.CHECKED
    assert stne.RUN_PAIRS == [("base_t", "tiny_t"), ("tiny_t", "s2"), ("s2", "ts_base")]
    assert (stne.MARGIN, stne.EXPECT_N) == (29, 30246) and stne.SOURCES == (*stn.SOURCES, "tuned")
    assert stne.READING is sne.READING and stne.PLAN == st.PLAN
    assert stne.N_WORDS[sne.decide_n(60, 20, 10, 30246)[0]] == "the base_t map is closer to NAIP"
    assert stne.N_WORDS[sne.decide_n(10, 50, 10, 30246)[0]] == "the tiny_t map is closer to NAIP"
    assert stne.N_WORDS[sne.decide_n(59, 20, 10, 30246)[0]] == "no clear difference beyond a rerun"
    assert all((st.C.ROOT / f).exists() for f in stne.FILES)


def test_n2_earlier_labels_add_the_first_size_plans_set_last(monkeypatch):
    first = pd.DataFrame({"id": ["H1", "P1"], "stratum": ["census", "to_label"], "label": ["Kelp", "No kelp"],
                          "census": [True, False], "source": ["census", "landsat"]},
                         index=pd.Index(["a", "b"], name="station"))
    size = pd.DataFrame({"id": ["L001", "L002", "L003"], "station": ["c", "a", "d"],
                         "stratum": ["to_label", "repeat", "decoy_kelp"], "label": ["Kelp", "No kelp", "Kelp"]})
    monkeypatch.setattr(stne.sne, "earlier_labels", lambda year, a: first.copy())
    monkeypatch.setattr(stne.ne, "labeled_set", lambda job, labels: (size.copy(), "set"))
    a = argparse.Namespace(size="chips", size_labels_2024="labels.csv")
    got = stne.earlier_labels(2024, a)
    assert list(got.index) == ["a", "b", "c", "d"]
    assert (got.loc["a", "label"], got.loc["a", "source"]) == ("Kelp", "census")  # the repeat's label does not stand
    assert list(got.loc[["c", "d"], "source"]) == ["size", "size"] and not got.loc[["c", "d"], "census"].any()
    size.loc[0, "id"] = "D001"  # this plan's letter in the first plan's folder
    with pytest.raises(AssertionError, match="first model-size"):
        stne.earlier_labels(2024, a)


def test_n2_new_cells_are_the_tuned_maps_uncovered_disagreements():
    stations = pd.Index(["a", "b", "c", "d", "e"])
    kw = np.array([1, 0, 1, 0, 1])
    b12 = np.array([1, 1, 1, 0, 1])
    votes = {"ts_base": kw.copy(), "b12": b12, "base_t": b12.copy(), "tiny_t": np.array([0, 0, 1, 1, 1])}
    assert stne.new_cells(stations, votes, kw, pd.Index(["b"])) == {"a", "d"}  # b: base_t differs, a label covers it
    assert stne.new_cells(stations, votes, kw, pd.Index(["a", "b", "d"])) == set()


def test_n2_reads_decision_k2_of_this_plan_only():
    res = {"meta": {"plan": st.PLAN},
           "decision": {**st.DECISION, "diff": -0.047, "p": 0.016, "decision": "agrees with Kelpwatch less"}}
    k = stne.k2_of(res)
    assert stne.READING[(stne.K_SHORT[k["decision"]], None)] == \
        "The bigger model follows Kelpwatch less without coming closer to NAIP"
    for bad in ({**res, "meta": {"plan": sz.PLAN}}, {**res, "decision": {**res["decision"], "coast": "middle"}},
                {**res, "decision": {**res["decision"], "decision": "closer"}}):
        with pytest.raises(AssertionError, match="not decision K2"):
            stne.k2_of(bad)


def test_n2_run_and_confidence_lines_use_this_plans_pairs():
    naip = np.array(["1", "0", "?", "1"])
    part = np.array(["kelpwatch_only", "olmoearth_only", "both_kelp", "both_none"])
    calls = {m: pd.DataFrame({f"{m}_{s}": [1.0, 0.0, 1.0, 1.0] for s in range(2)})
             for m in ("base_t", "tiny_t", "s2", "ts_base")}
    calls["tiny_t"]["tiny_t_1"] = [1.0, 1.0, 1.0, 0.0]
    votes = {m: np.array([1, 0, 1, 1]) for m in calls}
    out, matches = stne.run_lines(calls, votes, naip, part)
    assert list(out["pairs"]) == ["base_t minus tiny_t", "tiny_t minus s2", "s2 minus ts_base"]
    assert list(matches["tiny_t"]) == [3.0, 1.0] and out["pairs"]["base_t minus tiny_t"]["diff"] == 1.0
    u = np.random.default_rng(0).random(40)
    e = np.r_[np.ones(15, int), np.zeros(25, int)]
    sets = {n: (u, e) for c in calls.values() for n in c.columns}
    sets["tiny_t_0"] = (u, np.r_[np.ones(5, int), np.zeros(35, int)])  # too few errors for an AUC
    got = stne.conf_lines(sets, {m: list(c.columns) for m, c in calls.items()})
    assert list(got["pairs"]) == list(out["pairs"]) and got["pairs"]["s2 minus ts_base"] == {"diff": 0.0, "p": 1.0}
    assert got["runs"]["tiny_t_0"]["auc"] is None and got["pairs"]["base_t minus tiny_t"] == {"diff": None, "p": None}


def test_n2_label_note_flags_on_either_plans_sets():
    ok = stne.ne.label_checks(10, 10, 9, 10, 9, 9)  # 90% of clear decoys match, 90% of repeats read the same
    low = stne.ne.label_checks(10, 10, 9, 10, 7, 7)  # 70% of repeats read the same: flags
    assert not (ok["decoys"]["flag"] or ok["repeats"]["flag"]) and low["repeats"]["flag"]
    assert stne.label_note(ok, ok) is None
    assert stne.label_note(ok, low) == stne.label_note(low, ok) == sne.LABEL_NOTE  # the first plan's sets count too
