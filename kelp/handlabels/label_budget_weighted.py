"""Exploratory (protocols/exploratory/exploratory_label_budget_weighted.md): if the cells to check are chosen by
OlmoEarth's confidence and each label is weighted by the inverse of its chance of being chosen, does the reading still
hold the census answer, and does it reach it with fewer labels than a random sample?

The data and the random draws are the first replay's (kelp/handlabels/label_budget.py). Three ways of choosing n of a
year's D disagreements, at n = 20, 40 and 80, 1,000 draws each, are read against the census:
- random: the first replay's draws, read by oe-inferencex's linear_valid with one group (its exact interval), and again
  by compare_from_disagreement, which must give the first replay's shares;
- weighted: oe-inferencex's confidence design (sample_for_estimation, design "confidence", seeds 0 to 999): five
  quantile strata of the margin 1 - u, labels split by its Neyman rule from the top-1 probability 1 - u/2, read by
  linear_valid over the strata (the interval `estimate --valid` gives);
- unweighted: the same draws read by linear_valid with one group, as if they were a random sample.
The quantity is theta, the share of the disagreements where NAIP backs OlmoEarth; the accuracy difference is
(D/N)(2 theta - 1). Each ? counts as Kelpwatch right at the lower end and as OlmoEarth right at the upper end.

Usage on AICR (cluster/slurm/label_budget_weighted.sbatch):
    python -m kelp label-budget-weighted --out <dir> --first <the first replay's results.json> --key-2024 <first key.csv> \
        --key-2024-census <census key.csv> --key-2022 <key.csv> --key-2020 <key.csv> --results-2024 <census results.json> \
        --results-2022 <results.json> --results-2020 <results.json>
"""

import argparse
import importlib.metadata
import json
from fractions import Fraction
from pathlib import Path

import numpy as np

from kelp.config import ROOT
from kelp.handlabels import label_budget as lb

PLAN = ROOT / "protocols" / "exploratory" / "exploratory_label_budget_weighted.md"
WAYS = ("random", "weighted", "unweighted")
DESIGN = {"N_STRATA": 5, "MIN_PER_STRATUM": 2, "Q_FLOOR": 0.02}  # oe-inferencex's confidence design, as the plan gives it


def confidence(d):
    """Each cell's margin and top-1 probability: the five runs' means of |2P - 1| = 1 - u and of max(P, 1 - P) =
    1 - u/2."""
    u = d.u.to_numpy(float)
    return 1 - u, 1 - u / 2


def values(d):
    """Each cell's value at the lower and the upper reading: 1 where NAIP backs OlmoEarth, 0 where it backs Kelpwatch;
    a ? is 0 at the lower reading and 1 at the upper."""
    unj = d.unj.to_numpy(bool)
    right = ~unj & (d.ref.to_numpy() == d.ca.to_numpy())
    return right.astype(float), (right | unj).astype(float)


def zscore(mean, se, truth):
    """How many Monte Carlo standard errors a mean lies from the truth."""
    if se > 0:
        return (mean - truth) / se
    return 0.0 if mean == truth else float("inf")


class Tally:
    """One way's readings at one budget."""

    def __init__(self):
        self.named, self.holds, self.width, self.est = {"a": 0, "b": 0, None: 0}, 0, [], []

    def add(self, r, t_lo, t_hi):
        low, high = r["low"], r["high"]
        self.named["a" if low > 0.5 else "b" if high < 0.5 else None] += 1  # theta = 1/2 is a difference of 0
        self.holds += bool(low <= t_lo and t_hi <= high)
        self.width.append(high - low)
        self.est.append(r["estimate_range"])

    def summary(self, D, N, t_lo, t_hi):
        k, m = 100 * D / N, len(self.width)  # theta to points: the difference is (D/N)(2 theta - 1)
        e = np.asarray(self.est, float)
        mean, se = e.mean(axis=0), e.std(axis=0, ddof=1) / np.sqrt(m)
        return {"names_olmoearth": self.named["a"] / m, "names_kelpwatch": self.named["b"] / m,
                "names_neither": self.named[None] / m, "interval_holds_census": self.holds / m,
                "mean_width_points": float(2 * k * np.mean(self.width)),
                "mean_estimate_points": [float(k * (2 * x - 1)) for x in mean],
                "mc_se_points": [float(2 * k * s) for s in se],
                "estimate_off_by_se": [zscore(float(mean[0]), float(se[0]), t_lo),
                                       zscore(float(mean[1]), float(se[1]), t_hi)]}


def replay(d, N, valid, sample, cmp, budgets=lb.BUDGETS, n_rep=lb.N_REP, seed=lb.SEED):
    """The three ways at each budget, read against the census of d (all of d labeled)."""
    D = len(d)
    a, b, u = lb.counts(d)
    x_lo, x_hi = values(d)
    margin, p1 = confidence(d)
    t_lo, t_hi = float(Fraction(a, D)), float(Fraction(a + u, D))  # the census range of theta, rounded as linear_valid rounds
    whole = lb.read(cmp, d, np.arange(D), N)
    lo_c, hi_c = whole["low"], whole["high"]

    def one(sel):
        return valid([D], np.zeros(len(sel), int), x_lo[sel], x_hi[sel])

    k = 100 * D / N
    out = {"n_disagree": D, "n_population": int(N),
           "census": {"olmoearth_right": a, "kelpwatch_right": b, "unjudged": u, "theta": [t_lo, t_hi],
                      "difference_points": [k * (2 * t_lo - 1), k * (2 * t_hi - 1)]}, "strata": None, "budgets": {}}
    rng = np.random.default_rng(seed)  # the first replay's random draws: one generator per year, budgets in order
    for n in budgets:
        tally = {w: Tally() for w in WAYS}
        named, holds, alloc = {"a": 0, "b": 0, None: 0}, 0, None
        for r in range(n_rep):
            sel = np.sort(rng.choice(D, n, replace=False))
            rc = lb.read(cmp, d, sel, N)
            named[rc["verdict"]] += 1
            holds += rc["low"] <= lo_c and hi_c <= rc["high"]
            tally["random"].add(one(sel), t_lo, t_hi)
            s = sample(margin, n, design="confidence", p1=p1, seed=r)
            idx = np.asarray(s["indices"], int)
            strata = np.asarray(s["strata"], int)
            assert np.array_equal(np.asarray(s["strata_of_population"]), np.arange(D)), "a cell left the population"
            assert idx.size == n == np.unique(idx).size, "the draw is not n distinct cells"
            g = strata[idx]
            assert np.bincount(g, minlength=len(s["sizes"])).tolist() == list(s["allocation"]), "allocation not drawn"
            if alloc is None:
                alloc, sizes, first_strata = list(s["allocation"]), list(s["sizes"]), strata
                assert len(sizes) == DESIGN["N_STRATA"] and min(sizes) > 0, f"strata {sizes}"
            assert list(s["allocation"]) == alloc and np.array_equal(strata, first_strata), "the design moved"
            tally["weighted"].add(valid(sizes, g, x_lo[idx], x_hi[idx]), t_lo, t_hi)
            tally["unweighted"].add(one(idx), t_lo, t_hi)
        if out["strata"] is None:
            rows = []
            for h in range(len(sizes)):
                m = first_strata == h
                rows.append({"size": int(m.sum()), "olmoearth_right": int(x_lo[m].sum()),
                             "kelpwatch_right": int((x_hi[m] == 0).sum()), "unjudged": int((x_hi[m] > x_lo[m]).sum()),
                             "mean_u": float(d.u.to_numpy(float)[m].mean())})
            out["strata"] = rows
        out["budgets"][n] = {"allocation": alloc,
                             **{w: tally[w].summary(D, N, t_lo, t_hi) for w in WAYS},
                             "random_two_map_test": {"names_olmoearth": named["a"] / n_rep,
                                                     "names_kelpwatch": named["b"] / n_rep,
                                                     "names_neither": named[None] / n_rep,
                                                     "interval_holds_census": holds / n_rep}}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    for k in ("first", "key-2024", "key-2024-census", "key-2022", "key-2020", "results-2024", "results-2022",
              "results-2020"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    version = importlib.metadata.version("olmoearth-inferencex")
    assert version == lb.INFERENCEX, f"oe-inferencex {version}; the plan names {lb.INFERENCEX}"
    from oe_inferencex.estimate import designs
    from oe_inferencex.estimate.designs import sample_for_estimation
    from oe_inferencex.estimate.valid import linear_valid
    from oe_inferencex.estimate.which_map import compare_from_disagreement as cmp
    for name, v in DESIGN.items():
        assert getattr(designs, name) == v, f"oe-inferencex's {name} is {getattr(designs, name)}; the plan has {v}"

    first = json.loads(Path(a.first).read_text())
    keys = {2024: (a.key_2024, a.key_2024_census), 2022: (a.key_2022,), 2020: (a.key_2020,)}
    res = {2024: json.loads(Path(a.results_2024).read_text())["main"],
           2022: json.loads(Path(a.results_2022).read_text())["main"],
           2020: json.loads(Path(a.results_2020).read_text())["question_1"]}
    out = {"plan_sha256": lb.sha256(PLAN), "first_replay_plan_sha256": first["plan_sha256"],
           "olmoearth_inferencex": version,
           "labels_sha256": {str(y): [lb.sha256(p) for p in ps] for y, ps in lb.LABELS.items()}, "years": {}}
    assert out["labels_sha256"] == first["labels_sha256"], "the labels differ from the first replay's"
    for year in (2024, 2022, 2020):
        d = lb.disagreements(year, keys[year])
        c = lb.counts(d)
        assert c == lb.CENSUS[year], f"{year}: {c}, the census has {lb.CENSUS[year]}"
        m = res[year]
        assert (m["a_right"], m["b_right"], m["unjudged"]) == c and m["n_disagree"] == len(d), f"{year}: results differ"
        assert m["n_population"] == lb.POPULATION[year], f"{year}: {m['n_population']} cells, the plan has " \
                                                         f"{lb.POPULATION[year]}"
        r = replay(d, m["n_population"], linear_valid, sample_for_estimation, cmp)
        assert np.allclose(r["census"]["difference_points"], [100 * x for x in m["difference"]], rtol=0, atol=1e-10), \
            f"{year}: the census range differs from the census's"
        for n, b in r["budgets"].items():
            assert b["random_two_map_test"] == first["years"][str(year)]["budgets"][str(n)]["random"], \
                f"{year}, n = {n}: the random draws differ from the first replay's"
        out["years"][str(year)] = r
        cen = r["census"]
        print(f"== {year}: {len(d)} disagreements of {m['n_population']} cells; census: OlmoEarth right {c[0]}, "
              f"Kelpwatch {c[1]}, ? {c[2]}; difference {cen['difference_points'][0]:+.2f} to "
              f"{cen['difference_points'][1]:+.2f} points")
        print("   strata (least sure first): " + "; ".join(
            f"{s['size']} cells, mean u {s['mean_u']:.2f}: {s['olmoearth_right']}/{s['kelpwatch_right']}/{s['unjudged']}"
            for s in sorted(r["strata"], key=lambda s: -s["mean_u"])))
        for n, b in r["budgets"].items():
            print(f"  n = {n}: labels per stratum {b['allocation']} (stratum 0 least sure); the two-map test on the "
                  f"random draws matches the first replay")
            for w in WAYS:
                x = b[w]
                print(f"    {w:<10} names OlmoEarth {x['names_olmoearth']:.1%}, Kelpwatch {x['names_kelpwatch']:.1%}, "
                      f"neither {x['names_neither']:.1%}; holds the census {x['interval_holds_census']:.1%}; mean width "
                      f"{x['mean_width_points']:.2f} points; mean estimate {x['mean_estimate_points'][0]:+.2f} to "
                      f"{x['mean_estimate_points'][1]:+.2f} ({x['estimate_off_by_se'][0]:+.1f} and "
                      f"{x['estimate_off_by_se'][1]:+.1f} standard errors off)")
    o = Path(a.out)
    o.mkdir(parents=True, exist_ok=False)
    (o / "results.json").write_text(json.dumps(out, indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v)))
    print(f"wrote {o / 'results.json'}")


if __name__ == "__main__":
    main()
