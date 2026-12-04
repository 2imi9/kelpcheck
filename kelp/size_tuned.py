"""Model size with tuned training settings (protocols/model_size/prereg_model_size_tuned.md): with each size trained
with the settings its own search chose, does OlmoEarth v1.2 Base rank kelp cells more or less like Kelpwatch than Tiny?
Decision K2: far coast, 2024 Q2, AP, base_t against tiny_t, five runs each, exact permutation over the 252 splits. Also
reported, with no decision: every Kelpwatch measure on both test coasts in 2024, 2022 and 2020 for tiny_t, base_t, s2,
b12 and ts_base, with the permutation p (uncorrected) for base_t against tiny_t, base_t against b12 (what tuning did to
Base), tiny_t against s2 (what tuning did to Tiny), and the rerun, s2 against ts_base, beside them. The NAIP side
(decision N2) is kelp/handlabels/size_tuned_naip_sample.py and size_tuned_naip_estimate.py.

The search (python -m kelp tune, round 2) picked F2 for Tiny and kept C0 for Base. So tiny_t is tu_tiny_0 to tu_tiny_4,
trained with cluster/model_tiny_tuned.yaml, and base_t is b12's own five runs, sz_b12_0 to sz_b12_4: nothing was rerun
for Base, and base_t against b12 compares the same runs (a difference of 0, p 1). Before anything is scored, the job
checks that round 2's picks are these, that each tuned file is its picked file with only its header changed, and that
each tu_tiny run's config is the tuned file with its seed.

Input:  data/processed/predictions/<run>_<year>Q2_cells.csv   python -m kelp score, for tu_tiny_<seed>, sz_b12_<seed>,
                                                              ls_s2_<seed> and ts_base_<seed> (seeds 0 to 4) in 2024,
                                                              2022 and 2020
        outputs/tune/round2/results.json                      the search's picks (python -m kelp tune --round 2)
        --configs                                             the folder of the runs' configs ($PROJ/configs)
Output: outputs/size_tuned/results.json        decision K2 and every Kelpwatch line the plan reports
        outputs/size_tuned/runs_<year>.csv     per run, arm and coast: cells, kelp cells and every measure (base_t's
                                               rows are b12's)

    python -m kelp size-tuned --configs <dir>

Each year is scored on the cells every run of the arms scores that year (one cell set for every line of the year,
decision K2 included), with kelp.landsat.scores, as kelp.size does. Every year needs every run's cells file: a map that
failed its gate needs an amendment before it is scored.
"""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from kelp import config as C
from kelp import landsat as ls
from kelp import size as sz
from kelp import tune

PLAN = "protocols/model_size/prereg_model_size_tuned.md"
TUNED = {"tiny": "cluster/model_tiny_tuned.yaml", "base": "cluster/model_base12_tuned.yaml"}
PICKS = {"tiny": ("F2", "cluster/tune/tiny_f2.yaml"), "base": ("C0", "cluster/model_base12.yaml")}  # round 2's
PICKS_FROM = "outputs/tune/round2/results.json"
FILES = (PLAN, *TUNED.values(), *(f for _, f in PICKS.values()), PICKS_FROM, "kelp/size_tuned.py", "kelp/size.py",
         "kelp/landsat.py", "kelp/seeds.py", "kelp/tune.py")
SEEDS = range(5)
YEARS = sz.YEARS
# tiny_t: the five tuned Tiny runs; base_t: Base kept its settings, so its tuned arm is the b12 runs themselves.
ARMS = {"tiny_t": [f"tu_tiny_{s}" for s in SEEDS], "base_t": sz.ARMS["b12"], "s2": sz.ARMS["s2"],
        "b12": sz.ARMS["b12"], "ts_base": sz.ARMS["ts_base"]}
SAME_RUNS = {"base_t": "b12"}
# The plan's pair, what tuning did to each size, then the rerun (the same recipe twice) as the size of a rerun's gap.
PAIRS = [("base_t", "tiny_t"), ("base_t", "b12"), ("tiny_t", "s2"), ("s2", "ts_base")]
DECISION = {"year": 2024, "coast": "far", "measure": "ap", "arm": "base_t", "against": "tiny_t"}
MEASURES = sz.MEASURES


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def runs_of(arms=ARMS):
    """Every run once, in arm order (base_t's runs are b12's)."""
    return list(dict.fromkeys(n for runs in arms.values() for n in runs))


def missing_files(years=YEARS):
    """The cells files of the arms' runs that are not there, over the years."""
    pred = C.PROCESSED / "predictions"
    return [f"{n}_{y}Q2_cells.csv" for y in years for n in runs_of() if not (pred / f"{n}_{y}Q2_cells.csv").exists()]


def body(text):
    """A config's lines after its header (the comment lines at the top)."""
    lines = text.splitlines()
    return lines[next((i for i, line in enumerate(lines) if not line.startswith("#")), len(lines)):]


def check_picks(results, root=None):
    """Round 2's picks must be the ones the arms stand for, and each tuned file its picked file with only its header
    changed; returns the picks as round 2 gives them."""
    root = Path(root or C.ROOT)
    r = json.loads(Path(results).read_text())
    if r["meta"]["round"] != 2:
        raise SystemExit(f"{results} is not round 2's result")
    got = {z: r["sizes"][z]["pick"] for z in PICKS}
    for z, (cand, path) in PICKS.items():
        if (got[z]["pick"], got[z]["file"]) != (cand, path):
            raise SystemExit(f"round 2 picked {got[z]['pick']} ({got[z]['file']}) for {z}, not {cand} ({path})")
        if body((root / TUNED[z]).read_text()) != body((root / path).read_text()):
            raise SystemExit(f"{TUNED[z]} is not {path} with only its header changed")
    return got


def check_configs(configs, root=None):
    """Each tiny_t run's config must be the tuned Tiny file with its seed, as seed_run.sbatch writes it (the training
    groups are the default, label_q2, so that substitution leaves the line as it is)."""
    text = (Path(root or C.ROOT) / TUNED["tiny"]).read_text()
    bad = [n for s, n in enumerate(ARMS["tiny_t"]) if (Path(configs) / f"{n}.yaml").read_text() != tune.seeded(text, s)]
    if bad:
        raise SystemExit(f"configs of {bad} are not {TUNED['tiny']} with their seeds")


def year_runs(year):
    """Every run of the arms on the cells every one of them scores in the year: per run, arm and coast, the cells,
    kelp cells and every measure (each run scored once; a run in two arms gets a row in each); and the number of cells
    scored."""
    names = runs_of()
    cells, ref, ok = ls.load(names, year)
    got = {(n, role): ls.scores(cells[n], ok, role) for n in names for role in ls.COASTS}
    rows = [{"run": n, "arm": a, "year": year, "coast": coast, **got[n, role]}
            for a, runs in ARMS.items() for n in runs for role, coast in ls.COASTS.items()]
    return pd.DataFrame(rows), int(ok.sum())


def decision_k2(table):
    """The plan's rule on the decision year's far-coast AP difference, base_t mean minus tiny_t mean: agreement with
    Kelpwatch, not accuracy."""
    d = table[DECISION["coast"]]["pairs"][f"{DECISION['arm']} minus {DECISION['against']}"][DECISION["measure"]]
    return {**DECISION, "diff": d["diff"], "p": d["p"], "alpha": ls.ALPHA, "decision": ls.decide(d["diff"], d["p"]),
            "runs": {k: ARMS[DECISION[k]] for k in ("arm", "against")}}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp size-tuned", description=__doc__.splitlines()[0])
    ap.add_argument("--configs", required=True, help="the folder of the runs' configs ($PROJ/configs)")
    a = ap.parse_args(argv)
    missing = missing_files()
    if missing:
        raise SystemExit(f"no cells file for {missing}: a map that failed its gate needs an amendment first")
    out = C.OUTPUTS / "size_tuned"
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    files = {f: sha256(C.ROOT / f) for f in FILES}  # hashed first: a missing file stops the job before any work
    picks = check_picks(C.ROOT / PICKS_FROM)
    check_configs(a.configs)

    years, scored, tables = {}, {}, {}
    for year in YEARS:
        runs, n = year_runs(year)
        tables[year] = runs
        years[str(year)], scored[str(year)] = sz.arm_table(runs, pairs=PAIRS), n
        print(f"{year}: {runs.run.nunique()} runs, cells scored in every run: {n:,}")
    decision = decision_k2(years[str(DECISION["year"])])

    res = {"meta": {"plan": PLAN, "files_sha256": files, "cells_scored": scored, "picks": picks,
                    "same_runs": SAME_RUNS, "arms": ARMS},
           "decision": decision, "years": years}
    text = json.dumps(res, indent=1, allow_nan=True) + "\n"
    out.mkdir(parents=True)  # written only once every year is scored
    for year, runs in tables.items():
        runs.to_csv(out / f"runs_{year}.csv", index=False)
    (out / "results.json").write_text(text)
    print(f"\nDecision K2, far-coast AP in 2024 Q2, base_t mean minus tiny_t mean: {decision['diff']:+.4f} "
          f"(exact permutation p {decision['p']:.3f}): {decision['decision']}")
    print("base_t is b12's own runs (Base kept its settings), so base_t minus b12 is 0 with p 1 by construction")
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
