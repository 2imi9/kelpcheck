"""The random sample (protocols/exploratory/exploratory_random_sample.md, exploratory), step 3: every label of 2024, 2022 and
2020 joined to its key, and each of the five maps set against NAIP on all kept cells, over the three years together and
in each year: the share of its kelp NAIP shows as each class, the share of NAIP's Kelp it finds, and how often it
matches NAIP.

Input:  --first, --census, --first-labels, --labels     the 2024 census sets (H, C) and their label files
        --chips-2022, --labels-2022                     the 2022 set (Y) and its label file
        --chips-2020, --labels-2020                     the 2020 set (X) and its label file
        --landsat, --landsat-labels-2024, --landsat-labels-2022, --landsat-labels-2020
                                                        python -m kelp landsat-naip-sample's folder (sets P, Q, R) and
                                                        their label files
        --random, --random-labels-2024, --random-labels-2022, --random-labels-2020
                                                        python -m kelp naip-random-sample's folder (sets S, T, U) and
                                                        their label files
        data/processed/predictions/<run>_<year>Q2_cells.csv   ls_s2_*, ls_s2l8_*, ls_l8_*, ts_base_* in the three years
Output: outputs/naip_random/results.json                every line the plan reports
        outputs/naip_random/cells_<year>.csv            each labeled kept cell: its stratum, the five maps, its first
                                                        label and the chip it comes from

    python -m kelp naip-random-estimate --first <dir> --census <dir> --first-labels <csv> --labels <csv>
        --chips-2022 <dir> --labels-2022 <csv> --chips-2020 <dir> --labels-2020 <csv>
        --landsat <dir> --landsat-labels-2024 <csv> --landsat-labels-2022 <csv> --landsat-labels-2020 <csv>
        --random <dir> --random-labels-2024 <csv> --random-labels-2022 <csv> --random-labels-2020 <csv>

The strata, the draw and the repeats are made again as the chip job made them and must match its keys. A cell's first
label of the year stands (the sets read H, C, Y, X, then P, Q, R, then S, T, U), and labels keep their four classes. On
the census and labeled-earlier strata every cell is counted; in a sampled stratum of N cells with n drawn, a class drawn
x times counts N x / n. Intervals are built as oe-inferencex 1.20.1 builds its interval valid at every sample size
(_union_interval), on counts: for each sampled stratum a line uses, one class count and its exact hypergeometric
interval (hypergeom_interval) at 1 - 0.05 / L, L the number of sampled strata the line uses; the line's lower end takes
each stratum's end that makes the line smallest, and its upper end the one that makes it largest.
"""

import argparse
import importlib.metadata
import json
from pathlib import Path

import numpy as np
import pandas as pd
from oe_inferencex.common.hypergeom import hypergeom_interval

from kelp import config as C
from kelp.handlabels import estimate as s24
from kelp.handlabels import landsat_naip_estimate as ne
from kelp.handlabels import landsat_naip_sample as ns
from kelp.handlabels import naip_random_sample as rs

PLAN = rs.PLAN
FILES = (PLAN, "kelp/handlabels/naip_random_sample.py", "kelp/handlabels/naip_random_estimate.py",
         "kelp/handlabels/landsat_naip_sample.py", "kelp/handlabels/landsat_naip_estimate.py")
INFERENCEX = "1.20.1"
ALPHA = 0.05
YEARS = rs.YEARS
CLASSES = ("kelp", "little", "none", "cant")  # the label page's Kelp, Little kelp, No kelp and Can't tell
FIXED = rs.STRATA[:2]  # census and labeled earlier: counted in full
SAMPLED = tuple(rs.DRAW)
NEAR_ONLY = SAMPLED[:2]  # the lines without far none
# On a sampled stratum every map makes the same call (kelp on all kelp, none on the others): the NAIP classes where
# it surely matches NAIP, and where it surely does not miss (Little kelp and Can't tell are ?).
SURE = {"all_kelp": ("kelp",), "near_none": ("none",), "far_none": ("none",)}
NOT_MISS = {"all_kelp": ("kelp", "little", "cant"), "near_none": ("none", "little", "cant"),
            "far_none": ("none", "little", "cant")}
EXPECT = {  # the plan's expectation, written before any of it was computed (not a test)
    "all_kelp": "NAIP shows Kelp on nearly every cell, as on the kelp decoys (97 of 100)",
    "near_none_and_far_none": "NAIP shows Kelp on a few percent and Little kelp on about a fifth, as on the no-kelp "
                              "decoys, more in near none than in far none",
    "widths": "line 3.1 narrow enough to read; near none's Kelp and Little kelp counts readable; far none bounded only "
              "loosely, so lines 3.2 and 3.3 on all kept cells wide; the lines without far none are where a gap "
              "between NAIP's kelp and the maps' kelp should show, if it is there",
    "order": "the maps keep the order of the census lines"}


def count_interval(k, n, N, L=1):
    """A sampled stratum's count of a kind of cell, k of its n drawn cells being of the kind, of N cells: the point
    N k / n (None with no draw) and the exact hypergeometric interval at 1 - ALPHA / L (hypergeom_interval, as shares
    of N) as counts. An empty stratum counts 0; a stratum taken whole counts exactly."""
    if N == 0:
        return 0.0, 0.0, 0.0
    lo, hi = hypergeom_interval(int(k), int(n), int(N), 1 - ALPHA / L)
    return (N * k / n if n else None), lo * N, hi * N


def part(s, kinds, L):
    """A sampled stratum's count of the cells whose NAIP class is one of `kinds`: (point, low, high)."""
    return count_interval(sum(s["x"][c] for c in kinds), s["n"], s["N"], L)


def n_sampled(samp, used):
    """L for a line: the sampled strata it uses, less any taken whole (at least 1), as _union_interval counts them."""
    return max(1, sum(samp[h]["n"] < samp[h]["N"] for h in used))


def total(exact, parts):
    """A count made of an exact part and sampled strata's counts: its point (None if a stratum has no draw) and its
    interval, each end the sum of the strata's same ends."""
    pts = [p for p, _, _ in parts]
    return {"point": None if any(p is None for p in pts) else float(exact + sum(pts)),
            "interval": [float(exact + sum(lo for _, lo, _ in parts)), float(exact + sum(hi for _, _, hi in parts))]}


def share(t, d):
    """A count over a fixed number of cells d, as shares."""
    if not d:
        return {"point": None, "interval": [None, None]}
    return {"point": None if t["point"] is None else t["point"] / d, "interval": [v / d for v in t["interval"]]}


def lines(fx, samp, used, its_kelp=True):
    """Lines 2 and 3 on the fixed strata's cells (fx: one row per cell, with the five maps' calls and its NAIP class)
    and the sampled strata `used`: NAIP's Kelp and Little kelp counts beside each map's kelp cells; then per map the
    share of its kelp NAIP shows as each class (if its_kelp; all kelp alone, L = 1), the share of NAIP's Kelp it finds,
    and its match share from every ? counted as a miss to every ? counted as a match."""
    L = n_sampled(samp, used)
    cells = int(len(fx) + sum(samp[h]["N"] for h in used))
    cls = fx.label.to_numpy(object)
    out = {"cells": cells, "L": int(L),
           "naip": {c: total(int((cls == c).sum()), [part(samp[h], (c,), L) for h in used]) for c in ("kelp", "little")},
           "maps": {}}
    ak = samp["all_kelp"]
    for m in rs.MAPS:
        kelp, none = (fx[m] == 1).to_numpy(), (fx[m] == 0).to_numpy()
        n_kelp = int(kelp.sum()) + ak["N"]  # every map calls kelp on all of all kelp and on none of the none strata
        line = {"kelp_cells": n_kelp}
        if its_kelp:
            line["its_kelp_as_naip_shows_it"] = {
                c: share(total(int((kelp & (cls == c)).sum()), [part(ak, (c,), 1)]), n_kelp) for c in CLASSES}
        # The share of NAIP's Kelp it finds, (e1 + K3) / (e1 + e2 + K3 + K4 + K5): rising in all kelp's Kelp count K3
        # and falling in the none strata's, so each end takes K3 at that end and the others at the opposite one.
        e1, e2 = int((kelp & (cls == "kelp")).sum()), int((none & (cls == "kelp")).sum())
        k3 = part(ak, ("kelp",), L)
        rest = [part(samp[h], ("kelp",), L) for h in used if h != "all_kelp"]

        def found(a3, others):
            d = e1 + e2 + a3 + sum(others)
            return (e1 + a3) / d if d > 0 else None

        pts = [k3[0]] + [r[0] for r in rest]
        line["naip_kelp_it_finds"] = {
            "interval": [found(k3[1], [r[2] for r in rest]), found(k3[2], [r[1] for r in rest])],
            "point": None if any(v is None for v in pts) else found(k3[0], [r[0] for r in rest])}
        sure = int(((kelp & (cls == "kelp")) | (none & (cls == "none"))).sum())
        no_miss = int(((kelp & (cls != "none")) | (none & (cls != "kelp"))).sum())
        lo = total(sure, [part(samp[h], SURE[h], L) for h in used])
        hi = total(no_miss, [part(samp[h], NOT_MISS[h], L) for h in used])
        line["match_share"] = {
            "interval": [lo["interval"][0] / cells, hi["interval"][1] / cells],
            "point_unsure_as_miss": None if lo["point"] is None else lo["point"] / cells,
            "point_unsure_as_match": None if hi["point"] is None else hi["point"] / cells}
        out["maps"][m] = line
    return out


def strata_line(fx, samp, new_chips):
    """Line 1: each stratum's size, cells drawn (all, on the strata counted in full), new chips (this plan's, repeats
    included) and class counts; for a sampled stratum, each class's estimated count with its own interval (L = 1)."""
    out = {}
    for s in FIXED:
        f = fx[fx.stratum == s]
        out[s] = {"cells": int(len(f)), "drawn": int(len(f)), "new_chips": int(new_chips[s]),
                  "classes": {c: int((f.label == c).sum()) for c in CLASSES},
                  "first_label_from_set": {k: int(v) for k, v in f["from"].value_counts().sort_index().items()}}
    for h in SAMPLED:
        v = samp[h]
        out[h] = {"cells": v["N"], "drawn": v["n"], "new_chips": int(new_chips[h]), "classes": dict(v["x"]),
                  "estimated": {c: dict(zip(("point", "low", "high"), count_interval(v["x"][c], v["n"], v["N"])))
                                for c in CLASSES}}
    return out


def scope_lines(fx, samp, new_chips, words):
    """Every line for one reading: the three years together, or one year."""
    return {"cells": words, "strata": strata_line(fx, samp, new_chips), "all_kept": lines(fx, samp, SAMPLED),
            "without_far_none": lines(fx, samp, NEAR_ONLY, its_kelp=False)}


def labeled_sets(year, a):
    """Every chip of the year with its label, the sets in the plan's order (H and C, Y, or X; then P, Q or R; then S,
    T or U), each checked as every census checks a label file against its chips; and the sets' ids."""
    files = {2024: [a.first_labels, a.labels], 2022: [a.labels_2022], 2020: [a.labels_2020]}[year]
    files = files + [getattr(a, f"landsat_labels_{year}"), getattr(a, f"random_labels_{year}")]
    jobs = [job for job, _ in ns.earlier(year, a)] + [Path(a.landsat) / str(year), Path(a.random) / str(year)]
    assert len(jobs) == len(files)
    chips, ids = [], []
    for job, f in zip(jobs, files):
        kk, chip_set = ne.labeled_set(job, f)
        chips.append(kk.assign(chip_set=chip_set))
        ids.append(chip_set)
    return pd.concat(chips, ignore_index=True), ids


def year_cells(year, p, drawn, a):
    """One year's labels joined to its kept cells and checked against the chip job's key and the plan: (the fixed
    strata's cells with their maps and labels, the sampled strata's counts, this plan's new chips per stratum, the
    labeled cells' table, the repeats with their labels and first labels, the year's chip sets)."""
    ref, k, st = p["ref"], p["k"], p["strata"]
    stations = ref.index[k]
    chips, ids = labeled_sets(year, a)
    first = chips.drop_duplicates("station", keep="first").set_index("station")
    new = chips[chips.chip_set == ids[-1]]

    # The chip job's draw and repeats, made again from the same cells files and keys.
    want = [(str(stations[i]), s) for s, v in drawn.items() for y, i in v if y == year]
    want += [(str(stations[i]), kind) for kind, v in p["repeats"].items() for i in v]
    assert sorted(want) == sorted(zip(new.station.astype(str), new.stratum)), \
        f"{year}: the new chips are not the plan's draw and repeats"
    rep = new[new.stratum.isin(list(rs.REPEATS))]
    want_first = [str(p["first"][s][1]) for s in rep.station]
    assert list(rep.first_id.astype(str)) == want_first and list(first.loc[rep.station, "id"].astype(str)) == \
        want_first, f"{year}: a repeat is not of its cell's first chip"
    pos_of = {s: i for i, s in enumerate(stations)}
    new_chips = {s: 0 for s in rs.STRATA}
    for s in new.station:
        new_chips[str(st[pos_of[s]])] += 1

    # Each kept cell's first label: every cell of the census and labeled-earlier strata has one, and in a sampled
    # stratum exactly the drawn cells do.
    lab = first.label.reindex(stations).to_numpy(object)
    has = pd.notna(lab)
    fixed = np.isin(st, FIXED)
    assert has[fixed].all(), f"{year}: a cell of the census or labeled-earlier stratum has no label"
    is_drawn = np.zeros(len(k), bool)
    is_drawn[[i for v in drawn.values() for y, i in v if y == year]] = True
    assert (has[~fixed] == is_drawn[~fixed]).all(), f"{year}: a sampled stratum's labeled cells are not its drawn cells"
    naip = pd.Series(lab, dtype=object).map(s24.REF).to_numpy(object)
    cen = st == "census"
    a_, b_, u_, _, _ = ne.pair_counts(naip[cen], p["maps"]["ts_base"][cen], p["maps"]["kelpwatch"][cen])
    assert (a_, b_, u_) == ne.EXPECT_TS[year], \
        f"{year}: the base runs against Kelpwatch give {(a_, b_, u_)}, the census {ne.EXPECT_TS[year]}"

    src = first.id.reindex(stations).to_numpy(object)
    fx = pd.DataFrame({"stratum": st[fixed], **{m: np.asarray(p["maps"][m])[fixed] for m in rs.MAPS},
                       "label": lab[fixed], "from": [str(i)[0] for i in src[fixed]]})
    samp = {h: {"N": int((st == h).sum()), "n": int(((st == h) & is_drawn).sum()),
                "x": {c: int(((st == h) & is_drawn & (lab == c)).sum()) for c in CLASSES}} for h in SAMPLED}
    assert all(sum(v["x"].values()) == v["n"] for v in samp.values()), f"{year}: a drawn cell has an unknown class"
    table = pd.DataFrame({"station": stations[has], "coast": p["coast"][k][has], "stratum": st[has],
                          **{m: np.asarray(p["maps"][m])[has] for m in rs.MAPS},
                          "id": src[has], "label": lab[has], "naip": naip[has]})
    rep = rep.assign(first_label=first.loc[rep.station, "label"].to_numpy())
    return fx, samp, new_chips, table, rep, ids


def repeat_tally(rep):
    """Per kind of repeat: chips, how many have the same class as the cell's first label and the same class read as 1,
    0 or ?, also by first-label class, and how many came back pixel for pixel the same when fetched again."""
    out = {}
    for kind in rs.REPEATS:
        r = rep[rep.stratum == kind]
        old, new = r.first_label.to_numpy(object), r.label.to_numpy(object)
        same = old == new
        read = pd.Series(old, dtype=object).map(s24.REF).to_numpy() == pd.Series(new, dtype=object).map(s24.REF).to_numpy()
        out[kind] = {"chips": int(len(r)), "same_class": int(same.sum()), "same_read_class": int(read.sum()),
                     "refetched_same": int(r.refetched_same.astype(str).str.lower().eq("true").sum()),
                     "by_first_class": {c: {"chips": int((old == c).sum()), "same_class": int((same & (old == c)).sum()),
                                            "same_read_class": int((read & (old == c)).sum())} for c in CLASSES}}
    return out


def summed(tallies):
    """Repeat tallies summed over sets."""
    out = {}
    for kind in rs.REPEATS:
        vs = [t[kind] for t in tallies]
        out[kind] = {f: sum(v[f] for v in vs) for f in ("chips", "same_class", "same_read_class", "refetched_same")}
        out[kind]["by_first_class"] = {c: {f: sum(v["by_first_class"][c][f] for v in vs)
                                           for f in ("chips", "same_class", "same_read_class")} for c in CLASSES}
    return out


def with_flags(t):
    """A repeat tally with each kind's share read alike and its flag (below 80%, estimate.DECOY_MIN)."""
    out = {}
    for kind, v in t.items():
        s = v["same_read_class"] / v["chips"] if v["chips"] else None
        out[kind] = {**v, "share_read": s, "flag": bool(s is not None and s < s24.DECOY_MIN)}
    return out


def pooled(parts):
    """The three years' fixed cells, sampled strata and new chips together."""
    fx = pd.concat([f for f, _, _ in parts], ignore_index=True)
    samp = {h: {"N": sum(s[h]["N"] for _, s, _ in parts), "n": sum(s[h]["n"] for _, s, _ in parts),
                "x": {c: sum(s[h]["x"][c] for _, s, _ in parts) for c in CLASSES}} for h in SAMPLED}
    return fx, samp, {s: sum(n[s] for _, _, n in parts) for s in rs.STRATA}


def pct(v):
    return "n/a" if v is None else f"{100 * v:.1f}%"


def num(v):
    return "n/a" if v is None else f"{v:.0f}"


def show(name, sc):
    """Print one reading."""
    print(f"\n{name}: {sc['cells']}")
    for s, v in sc["strata"].items():
        est = "".join(f"; {c} {num(e['point'])} ({num(e['low'])} to {num(e['high'])})"
                      for c, e in v["estimated"].items()) if "estimated" in v else ""
        print(f"  {s:16s} {v['cells']} cells, {v['drawn']} drawn, {v['new_chips']} new chips: {v['classes']}{est}")
    for scope in ("all_kept", "without_far_none"):
        ln = sc[scope]
        nk, nl = ln["naip"]["kelp"], ln["naip"]["little"]
        print(f"  {scope} ({ln['cells']} cells, L {ln['L']}): NAIP Kelp {num(nk['point'])} ({num(nk['interval'][0])} "
              f"to {num(nk['interval'][1])}), Little kelp {num(nl['point'])} ({num(nl['interval'][0])} to "
              f"{num(nl['interval'][1])})")
        for m, v in ln["maps"].items():
            f, ms = v["naip_kelp_it_finds"], v["match_share"]
            its = ""
            if "its_kelp_as_naip_shows_it" in v:
                its = "; its kelp: " + ", ".join(f"{c} {pct(x['interval'][0])} to {pct(x['interval'][1])}"
                                                 for c, x in v["its_kelp_as_naip_shows_it"].items())
            print(f"    {m:9s} kelp cells {v['kelp_cells']}{its}; finds {pct(f['interval'][0])} to "
                  f"{pct(f['interval'][1])} of NAIP's Kelp; matches {pct(ms['interval'][0])} to "
                  f"{pct(ms['interval'][1])}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp naip-random-estimate", description=__doc__.splitlines()[0])
    for f in ("--first", "--census", "--first-labels", "--labels", "--chips-2022", "--labels-2022", "--chips-2020",
              "--labels-2020", "--landsat", "--landsat-labels-2024", "--landsat-labels-2022", "--landsat-labels-2020",
              "--random", "--random-labels-2024", "--random-labels-2022", "--random-labels-2020"):
        ap.add_argument(f, required=True)
    a = ap.parse_args(argv)
    ver = importlib.metadata.version("olmoearth-inferencex")
    if ver != INFERENCEX:
        raise SystemExit(f"oe-inferencex {ver} is installed; the plan builds its intervals as {INFERENCEX} does")
    out = C.OUTPUTS / "naip_random"
    if out.exists():
        raise SystemExit(f"{out} exists; rename it to keep it")
    plans = {y: rs.plan_year(y, a) for y in YEARS}
    drawn = rs.draw({y: p["strata"] for y, p in plans.items()})

    years, parts, tallies, chip_sets, tables = {}, [], {}, {}, {}
    for y in YEARS:
        fx, samp, new_chips, tables[y], rep, ids = year_cells(y, plans[y], drawn, a)
        parts.append((fx, samp, new_chips))
        tallies[y], chip_sets[str(y)] = repeat_tally(rep), ids
        years[str(y)] = scope_lines(fx, samp, new_chips, f"the kept cells of the two test coasts in Q2 of {y}")
    fx, samp, new_chips = pooled(parts)
    assert len(fx) + sum(v["N"] for v in samp.values()) == sum(ns.EXPECT_KEPT.values()), "the kept cells do not add up"
    together = scope_lines(fx, samp, new_chips, "the kept cells of the two test coasts in Q2 of 2020, 2022 and 2024")

    three = with_flags(summed(list(tallies.values())))
    note = ("the old and new labels may not be comparable (a repeat check flags over the three sets)"
            if any(v["flag"] for v in three.values()) else None)
    if note:  # the plan: every line is reported with the note
        for sc in (together, *years.values()):
            sc["note"] = note
    checks = {"kept": {str(y): int(len(p["k"])) for y, p in plans.items()},
              "census_ts_base_against_kelpwatch_a_b_u": {str(y): list(ne.EXPECT_TS[y]) for y in YEARS},
              "census_and_labeled_earlier_labeled_in_full": True,
              "repeats": {"per_set": {str(y): with_flags(t) for y, t in tallies.items()}, "three_sets": three},
              "note": note}
    labels = [a.first_labels, a.labels, a.labels_2022, a.labels_2020, a.landsat_labels_2024, a.landsat_labels_2022,
              a.landsat_labels_2020, a.random_labels_2024, a.random_labels_2022, a.random_labels_2020]
    meta = {"plan": PLAN, "files_sha256": {f: ns.sha256(C.ROOT / f) for f in FILES},
            "labels_sha256": {str(f): ns.sha256(f) for f in labels}, "chip_sets": chip_sets,
            "olmoearth_inferencex": ver, "alpha": ALPHA, "expectation": EXPECT}
    res = {"meta": meta, "three_years": together, "years": years, "checks": checks}
    out.mkdir(parents=True)  # only once every check has passed, so a failed check leaves no folder behind
    for y, t in tables.items():
        t.to_csv(out / f"cells_{y}.csv", index=False)
    (out / "results.json").write_text(json.dumps(res, indent=1) + "\n")

    show("Three years together", together)
    for y, sc in years.items():
        show(y, sc)
    for kind, v in three.items():
        print(f"\nrepeats over the three sets, {kind}: {v['chips']} chips, same class {v['same_class']}, same read "
              f"class {v['same_read_class']} ({pct(v['share_read'])}{', FLAG' if v['flag'] else ''}), fetched again "
              f"the same {v['refetched_same']}")
    if note:
        print(f"NOTE: {note}")
    print(f"wrote {out / 'results.json'} and cells_<year>.csv")
    return 0


if __name__ == "__main__":
    main()
