"""Exploratory (protocols/exploratory/exploratory_label_budget.md): with n labels to spend on the cells where OlmoEarth
and Kelpwatch disagree, how often does each way of choosing the cells give the NAIP census's answer?

The three censuses (2024, 2022, 2020) labeled every disagreement, so each year's answer is known. Two ways to choose n
cells are replayed on those labels, at n = 20, 40 and 80:
- random: a simple random sample of the disagreements, 1,000 times per year and budget (one numpy default_rng(0) per
  year, budgets in order);
- least sure first: the n disagreements with the highest mean u = 1 - |2P - 1| over the five base runs (ties in cell
  order).
Each set of labels is read by oe-inferencex's compare_from_disagreement, as `estimate` reads a sample (the exact sign
test while n is at most a fifth of the disagreements, the 95% interval above that, each ? counted both ways); least
sure first is read as if it were a random sample. Nothing here changes a label or a frozen result.

Usage on AICR (cluster/slurm/label_budget.sbatch):
    python -m kelp label-budget --out <dir> --key-2024 <first key.csv> --key-2024-census <census key.csv> \
        --key-2022 <key.csv> --key-2020 <key.csv> --results-2024 <census results.json> \
        --results-2022 <results.json> --results-2020 <results.json>
"""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

import numpy as np
import pandas as pd

from kelp.config import ROOT
from kelp.metrics import PRESENT

from kelp.baseline import index as s20
from kelp.handlabels import estimate as s24

PLAN = ROOT / "protocols" / "exploratory" / "exploratory_label_budget.md"
BUDGETS = (20, 40, 80)
N_REP, SEED = 1000, 0
LABELS = {2024: (ROOT / "hand_labels" / "labels_830c1342a72bfe59.csv",
                 ROOT / "hand_labels" / "census" / "labels_94231a9bf0fdcbbb.csv"),
          2022: (ROOT / "hand_labels" / "naip2022" / "labels_7e6cda86e4f79144.csv",),
          2020: (ROOT / "hand_labels" / "naip2020" / "labels_890fe267af2e5124.csv",)}
CENSUS = {2024: (103, 55, 60), 2022: (17, 129, 20), 2020: (101, 44, 45)}  # OlmoEarth right, Kelpwatch right, ?
POPULATION = {2024: 9926, 2022: 9816, 2020: 10504}  # the kept cells of each census, as the plan gives them
INFERENCEX = "1.20.1"  # the version the plan names
NAME = {"a": "OlmoEarth", "b": "Kelpwatch", None: "neither"}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def table(keys, labels):
    """The disagreements of one year's keys (stratum `disagree`, or the 2020 Kelpwatch set) with their labels."""
    parts = []
    for key, lab in zip(keys, labels):
        k = pd.read_csv(key)
        k = k[k.in_kelpwatch_set.astype(str).eq("True")] if "in_kelpwatch_set" in k else k[k.stratum.eq("disagree")]
        lb = pd.read_csv(lab, usecols=["id", "label"])
        parts.append(k.merge(lb, on="id", how="left", validate="one_to_one"))
    d = pd.concat(parts, ignore_index=True)
    assert d.label.notna().all(), "a disagreement has no label"
    assert d.station.is_unique, "a cell appears twice"
    return d


def disagreements(year, keys):
    """One row per census disagreement of the year: OlmoEarth's and Kelpwatch's classes (ca, cb), the NAIP reference
    (1 kelp, 0 none, -1 with unj for Little kelp and Can't tell) and u, the mean of the five base runs' 1 - |2P - 1|."""
    d = table(keys, LABELS[year])
    runs, ref = s20.load_runs(year)
    r = ref.index.get_indexer(d.station)
    assert (r >= 0).all(), "a station is not in the year's cells"
    P = np.column_stack([runs[n].prob.to_numpy(float)[r] for n in s20.BASE])
    calls = np.column_stack([runs[n].pred.to_numpy(float)[r] for n in s20.BASE])
    assert np.isfinite(P).all() and ((P >= 0) & (P <= 1)).all(), "a P(kelp) is missing or out of range"
    assert (calls == d[s20.BASE].to_numpy(float)).all(), "a run's call differs from the key's"
    assert (d.olmoearth.to_numpy() == (calls.sum(axis=1) >= 3)).all(), "OlmoEarth's class differs from the runs"
    assert (d.kelpwatch.to_numpy() == (ref.label.to_numpy()[r] == PRESENT)).all(), \
        "Kelpwatch's class differs from the labels"
    assert (d.olmoearth != d.kelpwatch).all(), "a cell is not a disagreement"
    rc = d.label.map(s24.REF)
    assert rc.notna().all(), "a label is not one of the four classes"
    return pd.DataFrame({"station": d.station.to_numpy(), "coast": d.coast.to_numpy(),
                         "ca": d.olmoearth.to_numpy(int), "cb": d.kelpwatch.to_numpy(int),
                         "ref": rc.map({"1": 1, "0": 0, "?": -1}).to_numpy(int), "unj": rc.eq("?").to_numpy(),
                         "u": (1 - np.abs(2 * P - 1)).mean(axis=1)})


def counts(d):
    """OlmoEarth right, Kelpwatch right and ? over the rows of d."""
    j = ~d.unj.to_numpy()
    return (int((j & (d.ref.to_numpy() == d.ca.to_numpy())).sum()), int((j & (d.ref.to_numpy() == d.cb.to_numpy())).sum()),
            int(d.unj.sum()))


def read(cmp, d, sel, N):
    """oe-inferencex's reading of the labels on rows sel of d, as a sample of the len(d) disagreements."""
    s = d.iloc[sel]
    r = cmp({"indices": np.asarray(sel, int), "n_population": int(N), "n_disagree": len(d)}, s.ca.to_numpy(),
            s.cb.to_numpy(), s.ref.to_numpy(), unjudged=s.unj.to_numpy())
    return {"verdict": r["verdict"], "low": r["difference"]["low"], "high": r["difference"]["high"],
            "rule": r.get("verdict_rule"), "a_right": r["n_a_right"], "b_right": r["n_b_right"], "unjudged": r["n_unjudged"]}


def least_sure(u, n):
    """The n rows with the highest u, ties in row order."""
    return np.sort(np.argsort(-np.asarray(u, float), kind="stable")[:n])


def replay(d, N, cmp, budgets=BUDGETS, n_rep=N_REP, seed=SEED):
    """Both ways of choosing cells at each budget, read against the census of d (all of d labeled)."""
    D = len(d)
    whole = read(cmp, d, np.arange(D), N)
    lo_c, hi_c = whole["low"], whole["high"]
    a, b, u = counts(d)
    rng = np.random.default_rng(seed)
    out = {"n_disagree": D, "n_population": int(N), "census": {**whole, "olmoearth_right": a, "kelpwatch_right": b,
                                                                "unjudged": u}, "budgets": {}}
    for n in budgets:
        named = {"a": 0, "b": 0, None: 0}
        holds = 0
        for _ in range(n_rep):
            r = read(cmp, d, np.sort(rng.choice(D, n, replace=False)), N)
            named[r["verdict"]] += 1
            holds += r["low"] <= lo_c and hi_c <= r["high"]
        ls = read(cmp, d, least_sure(d.u, n), N)
        out["budgets"][n] = {
            "random": {"names_olmoearth": named["a"] / n_rep, "names_kelpwatch": named["b"] / n_rep,
                       "names_neither": named[None] / n_rep, "interval_holds_census": holds / n_rep},
            "least_sure_first": {**ls, "names": NAME[ls["verdict"]],
                                 "interval_holds_census": bool(ls["low"] <= lo_c and hi_c <= ls["high"]),
                                 "olmoearth_naip_errors": ls["b_right"], "random_average_errors": n * b / D}}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    for k in ("key-2024", "key-2024-census", "key-2022", "key-2020", "results-2024", "results-2022", "results-2020"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    version = importlib.metadata.version("olmoearth-inferencex")
    assert version == INFERENCEX, f"oe-inferencex {version}; the plan names {INFERENCEX}"
    from oe_inferencex.estimate.which_map import compare_from_disagreement as cmp

    keys = {2024: (a.key_2024, a.key_2024_census), 2022: (a.key_2022,), 2020: (a.key_2020,)}
    res = {2024: json.loads(Path(a.results_2024).read_text())["main"],
           2022: json.loads(Path(a.results_2022).read_text())["main"],
           2020: json.loads(Path(a.results_2020).read_text())["question_1"]}
    out = {"plan_sha256": sha256(PLAN), "olmoearth_inferencex": version,
           "labels_sha256": {str(y): [sha256(p) for p in ps] for y, ps in LABELS.items()}, "years": {}}
    for year in (2024, 2022, 2020):
        d = disagreements(year, keys[year])
        c = counts(d)
        assert c == CENSUS[year], f"{year}: {c}, the census has {CENSUS[year]}"
        m = res[year]
        assert (m["a_right"], m["b_right"], m["unjudged"]) == c and m["n_disagree"] == len(d), f"{year}: results differ"
        assert m["n_population"] == POPULATION[year], f"{year}: {m['n_population']} cells, the plan has {POPULATION[year]}"
        r = replay(d, m["n_population"], cmp)
        assert np.allclose([r["census"]["low"], r["census"]["high"]], m["difference"], rtol=0, atol=1e-12), \
            f"{year}: oe-inferencex's census bounds differ from the census's"
        out["years"][str(year)] = r
        print(f"== {year}: {len(d)} disagreements of {m['n_population']} cells; census: OlmoEarth right {c[0]}, "
              f"Kelpwatch {c[1]}, ? {c[2]}; {NAME[r['census']['verdict']]} named, "
              f"{100 * r['census']['low']:+.2f} to {100 * r['census']['high']:+.2f} points")
        for n, b in r["budgets"].items():
            rd, ls = b["random"], b["least_sure_first"]
            print(f"  n = {n}: random names OlmoEarth {rd['names_olmoearth']:.1%}, Kelpwatch {rd['names_kelpwatch']:.1%}, "
                  f"neither {rd['names_neither']:.1%}; interval holds the census {rd['interval_holds_census']:.1%}")
            print(f"          least sure first ({ls['rule']}): names {ls['names']}, {100 * ls['low']:+.2f} to "
                  f"{100 * ls['high']:+.2f} points (holds the census: {ls['interval_holds_census']}); OlmoEarth right "
                  f"{ls['a_right']}, Kelpwatch {ls['b_right']}, ? {ls['unjudged']}; OlmoEarth's NAIP errors "
                  f"{ls['olmoearth_naip_errors']} against {ls['random_average_errors']:.1f} for a random {n}")
    o = Path(a.out)
    o.mkdir(parents=True, exist_ok=False)
    (o / "results.json").write_text(json.dumps(out, indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v)))
    print(f"wrote {o / 'results.json'}")


if __name__ == "__main__":
    main()
