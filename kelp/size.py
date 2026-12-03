"""Model size (protocols/model_size/prereg_model_size.md): does OlmoEarth v1.2 Base, fine-tuned with the Tiny control's
recipe, rank kelp cells more or less like Kelpwatch than Tiny? Decision K: far coast, 2024 Q2, AP, sz_b12 against
ls_s2, five runs each, exact permutation over the 252 splits. Also reported, with no decision: every Kelpwatch measure
on both test coasts for sz_b12, ls_s2 and ts_base in 2024, 2022 and 2020. The NAIP side (decision N) is
kelp/handlabels/size_naip_sample.py and size_naip_estimate.py.

Input:  data/processed/predictions/<run>_<year>Q2_cells.csv   python -m kelp score, for sz_b12_<seed>, ls_s2_<seed>
                                                              and ts_base_<seed> (seeds 0 to 4) in 2024, 2022, 2020
Output: outputs/size/results.json        decision K and every Kelpwatch line the plan reports
        outputs/size/runs_<year>.csv     per run and coast: cells, kelp cells and every measure

    python -m kelp size

Each year is scored on the cells every run of the three arms scores that year (one cell set for every line of the
year), with kelp.landsat.scores: kelp.seeds' measures and Q2a (the AUC of the run's own uncertainty 1 - |2P - 1| for
the cells where its call differs from Kelpwatch, and the share of those cells among the 10% least sure). Every year
needs every run's cells file: a map that failed its gate needs an amendment before it is scored.
"""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from kelp import config as C
from kelp import landsat as ls
from kelp import seeds

PLAN = "protocols/model_size/prereg_model_size.md"
FILES = (PLAN, "cluster/model_base12.yaml", "kelp/size.py", "kelp/landsat.py", "kelp/seeds.py")
SEEDS = range(5)
YEARS = (2024, 2022, 2020)
# The Base runs, the Tiny control (the Landsat plan's Sentinel-2 arm) and the base runs of Q2c.
ARMS = {"b12": [f"sz_b12_{s}" for s in SEEDS], "s2": ls.ARMS["s2"], "ts_base": ls.ARMS["ts_base"]}
# The plan's pair, then the rerun (the same recipe twice) beside it, as the size of difference a rerun alone gives.
PAIRS = [("b12", "s2"), ("s2", "ts_base")]
DECISION = {"year": 2024, "coast": "far", "measure": "ap", "arm": "b12", "against": "s2"}
MEASURES = ls.MEASURES


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def missing_files(years=YEARS):
    """The cells files of the three arms that are not there, over the years."""
    pred = C.PROCESSED / "predictions"
    return [f"{n}_{y}Q2_cells.csv" for y in years for runs in ARMS.values() for n in runs
            if not (pred / f"{n}_{y}Q2_cells.csv").exists()]


def arm_table(runs, measures=MEASURES, pairs=PAIRS):
    """Per coast: each arm's mean and sd over its runs, and each pair's difference of means with its exact permutation
    p over runs (uncorrected)."""
    out = {}
    for coast in ls.COASTS.values():
        r = runs[runs.coast == coast]
        arms = {a: {k: {"mean": float(g[k].mean()), "sd": float(g[k].std(ddof=1))} for k in measures}
                for a, g in r.groupby("arm", sort=False)}
        out[coast] = {"arms": arms, "pairs": {
            f"{x} minus {z}": {k: {"diff": float(r[r.arm == x][k].mean() - r[r.arm == z][k].mean()),
                                   "p": seeds.permutation_p(r[r.arm == x][k].to_numpy(float),
                                                            r[r.arm == z][k].to_numpy(float))}
                               for k in measures}
            for x, z in pairs}}
    return out


def year_runs(year):
    """Every run of the three arms on the cells every one of them scores in the year: per run and coast, the cells,
    kelp cells and every measure; and the number of cells scored."""
    names = [n for runs in ARMS.values() for n in runs]
    arm_of = {n: a for a, runs in ARMS.items() for n in runs}
    cells, ref, ok = ls.load(names, year)
    rows = [{"run": n, "arm": arm_of[n], "year": year, "coast": coast, **ls.scores(c, ok, role)}
            for n, c in cells.items() for role, coast in ls.COASTS.items()]
    return pd.DataFrame(rows), int(ok.sum())


def decision_k(table):
    """The plan's rule on the decision year's far-coast AP difference, sz_b12 mean minus ls_s2 mean: agreement with
    Kelpwatch, not accuracy."""
    d = table[DECISION["coast"]]["pairs"][f"{DECISION['arm']} minus {DECISION['against']}"][DECISION["measure"]]
    return {**DECISION, "diff": d["diff"], "p": d["p"], "alpha": ls.ALPHA, "decision": ls.decide(d["diff"], d["p"]),
            "runs": {k: ARMS[DECISION[k]] for k in ("arm", "against")}}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp size", description=__doc__.splitlines()[0])
    ap.parse_args(argv)
    missing = missing_files()
    if missing:
        raise SystemExit(f"no cells file for {missing}: a map that failed its gate needs an amendment first")
    out = C.OUTPUTS / "size"
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    files = {f: sha256(C.ROOT / f) for f in FILES}  # hashed first: a missing file stops the job before any work

    years, scored, tables = {}, {}, {}
    for year in YEARS:
        runs, n = year_runs(year)
        tables[year] = runs
        years[str(year)], scored[str(year)] = arm_table(runs), n
        print(f"{year}: {runs.run.nunique()} runs, cells scored in every run: {n:,}")
    decision = decision_k(years[str(DECISION["year"])])

    res = {"meta": {"plan": PLAN, "files_sha256": files, "cells_scored": scored}, "decision": decision, "years": years}
    text = json.dumps(res, indent=1, allow_nan=True) + "\n"
    out.mkdir(parents=True)  # written only once every year is scored
    for year, runs in tables.items():
        runs.to_csv(out / f"runs_{year}.csv", index=False)
    (out / "results.json").write_text(text)
    print(f"\nDecision K, far-coast AP in 2024 Q2, sz_b12 mean minus ls_s2 mean: {decision['diff']:+.4f} "
          f"(exact permutation p {decision['p']:.3f}): {decision['decision']}")
    for year, table in years.items():
        for coast, v in table.items():
            print(f"\n{year} {coast}: arm means (sd)")
            for arm, m in v["arms"].items():
                print(f"  {arm:8s} " + ", ".join(f"{k} {m[k]['mean']:.3f} ({m[k]['sd']:.3f})" for k in MEASURES))
            for pair, d in v["pairs"].items():
                print(f"  {pair:18s} " + ", ".join(f"{k} {d[k]['diff']:+.3f} (p {d[k]['p']:.3f})" for k in MEASURES))
    print(f"\nwrote {out / 'results.json'} and runs_<year>.csv")
    return 0


if __name__ == "__main__":
    main()
