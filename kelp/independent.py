"""Independent references (protocols/independent_refs/prereg_independent_refs.md): against Planet's September kelp maps, made from PlanetScope and
not from Landsat, is OlmoEarth's April to June map closer than Kelpwatch's on the two coasts no model trained on, over
2017 to 2024? Also reported, with no decision: other Planet thresholds, each coast alone, Planet on the 218 NAIP
disagreements, and how well each map tracks the SBC LTER diver measures from year to year near the diver sites.

Input:  data/processed/planet_on_kelpwatch_grid.nc            Planet canopy and surveyed share per cell and year
        data/processed/predictions/ts_base_<s>_<year>Q2_cells.csv   python -m kelp score, the five base runs
        data/raw/sbc_lter/                                    SBC LTER diver tables and their metadata (sites)
        --first, --census: the two hand-label folders (key/key.csv), --first-labels, --labels: their label files
Output: outputs/independent/results.json    the decision and every number the plan reports
        outputs/independent/planet.csv      per threshold, year and coast: precision, recall and F1 of each map
        outputs/figures/independent_planet.png

    python -m kelp independent --first <dir> --census <dir> --first-labels <csv> --labels <csv>
"""

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer
from scipy.stats import spearmanr

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from kelp import config as C

RUNS = [f"ts_base_{s}" for s in range(5)]
YEARS = range(2017, 2025)  # the Planet September maps
COASTS = {"test_unseen": "middle", "test_far": "far"}  # coasts no run trained on
FULLY_SURVEYED = 0.99  # a cell counts in a year only if Planet surveyed at least this share of it
THRESHOLDS = {"main": 0.2, "any": 0.0, "half": 0.5}  # Planet kelp at this canopy share or more ("any": above 0)
MIN_PLANET_KELP = 30  # a year with fewer Planet kelp cells (both coasts together) is left out and listed
MAPS = ("olmoearth", "kelpwatch_20", "kelpwatch_any")
ALPHA = 0.05
FILES = ("protocols/independent_refs/prereg_independent_refs.md", "kelp/independent.py")
# SBC LTER divers (CC BY 4.0), downloaded from EDI on 2026-11-27; both tables match the MD5 in their metadata.
SBC = C.RAW / "sbc_lter"
SEASONAL = SBC / "knb-lter-sbc.178.3" / "SBS_Kelp_All_Years_20260311.csv"
STANDING = SBC / "knb-lter-sbc.112.15" / "Macrocystis pyrifera standing crop plant density and loss rates with SE_2026-09-09.csv"
EMLS = (SBC / "knb-lter-sbc.178.3" / "knb-lter-sbc.178.3.xml", SBC / "knb-lter-sbc.112.15" / "knb-lter-sbc.112.15.xml")
Q2_MONTHS = (4, 5, 6)
RADIUS = 300  # m around a diver site
DIVER_YEARS = range(2016, 2027)  # years with Sentinel-2 maps of the base runs
MIN_YEARS = 4  # a site and measure needs at least this many years with both a diver value and the maps
# A diver site is used only if every cell near it is on the middle or far coast; pool_unseen cells are middle-coast cells
# the base runs never trained on (held back for Q2c).
DIVER_ROLES = {"test_unseen", "pool_unseen", "test_far"}


def planet_classes(share, t):
    """Planet per cell: 1 kelp (canopy share >= t, or > 0 when t is 0), 0 none (share exactly 0), -1 in between."""
    kelp = share > 0 if t == 0 else share >= t
    return np.where(kelp, 1, np.where(share == 0, 0, -1))


def maps(cells):
    """The maps on one year's cells, and the cells where every map has a value: OlmoEarth kelp where at least 3 of the
    5 base runs call kelp (all five must call); Kelpwatch kelp at canopy 20% or more of the cell (the label rule's
    threshold) and, as a footprint, at any canopy above 0."""
    ref = cells[RUNS[0]]
    for r, c in cells.items():
        assert c.index.equals(ref.index) and c.role.equals(ref.role) and c.area.equals(ref.area), f"{r}: cells differ"
    calls = np.column_stack([cells[r].pred.to_numpy(float) for r in RUNS])
    area = ref.area.to_numpy(float)
    ok = np.isfinite(calls).all(axis=1) & (area >= 0)
    frac = area / C.PIXEL_AREA_M2
    return ok, {"olmoearth": np.nansum(calls, axis=1) >= 3,
                "kelpwatch_20": frac >= C.PRESENT_MIN_FRACTION, "kelpwatch_any": frac > 0}


def prf(call, truth):
    tp, fp, fn = int((call & truth).sum()), int((call & ~truth).sum()), int((~call & truth).sum())
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": tp / (tp + fp) if tp + fp else np.nan,
            "recall": tp / (tp + fn) if tp + fn else np.nan,
            "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else np.nan}


def sign_flip_p(d):
    """Exact two-sided p for the mean of paired differences: every one of the 2^n sign patterns."""
    d = np.asarray(d, float)
    signs = ((np.arange(2 ** len(d))[:, None] >> np.arange(len(d))) & 1) * 2 - 1
    return float(np.mean(np.abs((signs * d).mean(axis=1)) >= abs(d.mean()) - 1e-12))


def decide(tests):
    """The plan's rule over the two comparisons (OlmoEarth against Kelpwatch at 20% and at any canopy), each a
    (mean difference, p) pair: a direction only if both have p < ALPHA and the same sign."""
    signs = {np.sign(d) for d, _ in tests}
    if all(p < ALPHA for _, p in tests) and len(signs) == 1 and 0 not in signs:
        return "OlmoEarth closer to Planet" if signs == {1.0} else "Kelpwatch closer to Planet"
    return "no clear difference"


def have_year(year):
    return all((C.PROCESSED / "predictions" / f"{r}_{year}Q2_cells.csv").exists() for r in RUNS)


def load_year(year):
    pred = C.PROCESSED / "predictions"
    return {r: pd.read_csv(pred / f"{r}_{year}Q2_cells.csv").set_index("station") for r in RUNS}


def planet_year(pl, year, index):
    i = int(np.flatnonzero(pl.year.values == year)[0])
    share = pd.Series(pl.planet_fraction.values[i], index=pl.station.values).reindex(index).to_numpy(float)
    surv = pd.Series(pl.surveyed_fraction.values[i], index=pl.station.values).reindex(index).to_numpy(float)
    return share, surv


def disagreements(first, census, first_labels, labels):
    """The 218 NAIP disagreements: station, coast, which map calls kelp, and the NAIP read (kelp, none or ?)."""
    parts = []
    for key, lab in ((Path(first) / "key" / "key.csv", first_labels), (Path(census) / "key" / "key.csv", labels)):
        k = pd.read_csv(key)
        k = k[k.stratum == "disagree"].merge(pd.read_csv(lab, dtype=str, keep_default_na=False)[["id", "label"]],
                                             on="id", how="left", validate="one_to_one")
        parts.append(k[["station", "coast", "olmoearth", "kelpwatch", "label"]])
    d = pd.concat(parts, ignore_index=True)
    assert len(d) == 218 and d.station.is_unique and d.label.notna().all(), "not the 218 labeled disagreements"
    d["only"] = np.where(d.olmoearth == 1, "only OlmoEarth calls kelp", "only Kelpwatch calls kelp")
    d["naip"] = d.label.map({"kelp": "kelp", "none": "none"}).fillna("?")
    return d


def site_coords(emls):
    """Site code -> (x, y) in the 30 m grid's UTM zone, from the geographic coverage of the SBC LTER metadata."""
    to_utm = Transformer.from_crs("EPSG:4326", C.UTM_CRS, always_xy=True)
    sites = {}
    for f in emls:
        for g in ET.parse(f).getroot().iter("geographicCoverage"):
            code = (g.findtext("geographicDescription") or "").split(":")[0].strip()
            lon = float(g.findtext("boundingCoordinates/westBoundingCoordinate"))
            lat = float(g.findtext("boundingCoordinates/northBoundingCoordinate"))
            if code:
                xy = to_utm.transform(lon, lat)
                assert sites.get(code, xy) == xy, f"{code}: two positions"
                sites[code] = xy
    return sites


def seasonal_fronds(path):
    """Giant kelp fronds per m2 per site and year in the April to June surveys. Each row is one plant (FRONDS is that
    plant's fronds; a quadrat side with no plants is one row with 0 fronds), so fronds are summed over the rows and
    the area over the distinct quadrat sides. A quadrat side with any missing value is left out whole."""
    s = pd.read_csv(path)
    s = s[s.MONTH.isin(Q2_MONTHS)]
    side = ["DATE", "SITE", "TRANSECT", "QUAD", "SIDE"]
    bad = s[(s.FRONDS < 0) | (s.AREA <= 0)][side].drop_duplicates()
    s = s.merge(bad.assign(_bad=True), on=side, how="left")
    s = s[s._bad.isna()]
    area = s.drop_duplicates(side).groupby(["SITE", "YEAR"]).AREA.sum()
    fronds = s.groupby(["SITE", "YEAR"]).FRONDS.sum()
    return (fronds / area).rename("fronds_per_m2")


def standing_canopy(path):
    """Canopy dry mass per m2 (frond standing crop times the share of it in the canopy), mean of the April to June
    months, per site and year. A month with no standing crop (FSC_DRY 0) has no canopy share, which SBC LTER marks
    -99999; its canopy is 0. Other missing values drop the month."""
    s = pd.read_csv(path)
    s = s[pd.to_datetime(s.DATE).dt.month.isin(Q2_MONTHS).to_numpy()]
    canopy = np.where(s.FSC_DRY == 0, 0.0, s.FSC_DRY * s.FSC_FRACTION_CANOPY)
    keep = (s.FSC_DRY == 0) | ((s.FSC_DRY > 0) & (s.FSC_FRACTION_CANOPY >= 0))
    s = s.assign(YEAR=pd.to_datetime(s.DATE).dt.year, canopy=canopy)[keep.to_numpy()]
    return s.groupby(["SITE", "YEAR"]).canopy.mean().rename("canopy_dry_per_m2")


def near_site(ref, sites):
    """Per site: the cells within RADIUS m of it and the coasts (roles) those cells belong to."""
    x, y = ref.x.to_numpy(float), ref.y.to_numpy(float)
    out = {}
    for code, (sx, sy) in sites.items():
        m = np.hypot(x - sx, y - sy) <= RADIUS
        out[code] = (m, sorted(set(ref.role[m])))
    return out


def site_shares(ok, kelp, near):
    """Per site: each map's share of kelp among the cells near it where every map has a value; NaN when those cells
    are under half of the site's cells (a cloudy or patchy year)."""
    out = {}
    for code, (m, _) in near.items():
        n, k = int(m.sum()), int((ok & m).sum())
        enough = n > 0 and k >= n / 2
        out[code] = {"cells": n, "ok": k,
                     **{name: float((v & ok & m).sum() / k) if enough else np.nan for name, v in kelp.items()}}
    return out


def divers(sites_used, measures, map_years):
    """Per diver measure and site: Spearman correlation over years between the measure and each map's kelp share near
    the site (years where the diver value and every map share exist; at least MIN_YEARS), and the mean over sites."""
    res = {}
    for name, series in measures.items():
        per_site = {}
        for code in sorted(set(series.index.get_level_values(0)) & set(sites_used)):
            s = series.loc[code]
            yrs = [y for y in map_years if y in s.index and np.isfinite(s.loc[y])
                   and all(np.isfinite(map_years[y][code][m]) for m in MAPS)]
            if len(yrs) < MIN_YEARS:
                per_site[code] = {"years": len(yrs), "left_out": f"under {MIN_YEARS} years"}
                continue
            diver = s.loc[yrs].to_numpy(float)
            row = {"years": len(yrs)}
            for m in MAPS:
                v = np.array([map_years[y][code][m] for y in yrs], float)
                row[m] = float(spearmanr(diver, v)[0]) if np.ptp(v) > 0 and np.ptp(diver) > 0 else np.nan
            per_site[code] = row
        used = [r for r in per_site.values() if "left_out" not in r]
        res[name] = {"sites": per_site,
                     **{f"mean_{m}": float(np.nanmean([r[m] for r in used])) if used else np.nan for m in MAPS}}
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kelp independent", description=__doc__.splitlines()[0])
    for a in ("--first", "--census", "--first-labels", "--labels"):
        ap.add_argument(a, required=True)
    args = ap.parse_args(argv)
    out = C.OUTPUTS / "independent"
    out.mkdir(parents=True, exist_ok=True)
    pl = xr.open_dataset(C.PROCESSED / "planet_on_kelpwatch_grid.nc", engine="h5netcdf")

    # Planet: per threshold, year and coast (and both coasts together), each map's precision, recall and F1.
    rows, missing_years = [], [y for y in YEARS if not have_year(y)]
    for year in YEARS:
        if year in missing_years:
            continue
        cells = load_year(year)
        ref = cells[RUNS[0]]
        ok, kelp = maps(cells)
        share, surv = planet_year(pl, year, ref.index)
        role = ref.role.to_numpy()
        for name, t in THRESHOLDS.items():
            pc = planet_classes(share, t)
            for coast, roles in (("both", list(COASTS)), *((c, [r]) for r, c in COASTS.items())):
                m = ok & np.isin(role, roles) & (surv >= FULLY_SURVEYED) & (pc >= 0)
                truth = pc[m] == 1
                row = {"threshold": name, "year": year, "coast": coast, "cells": int(m.sum()),
                       "planet_kelp": int(truth.sum())}
                for mp, v in kelp.items():
                    row.update({f"{mp}_{k}": x for k, x in prf(v[m], truth).items()})
                rows.append(row)
    table = pd.DataFrame(rows)

    # The decision and the other thresholds: years (both coasts together) with enough Planet kelp, each year one
    # difference per Kelpwatch map, exact sign-flip test over the years.
    res = {}
    for name in THRESHOLDS:
        t = table[(table.threshold == name) & (table.coast == "both")]
        kept = t[t.planet_kelp >= MIN_PLANET_KELP]
        tests = {}
        for kw in ("kelpwatch_20", "kelpwatch_any"):
            d = (kept.olmoearth_f1 - kept[f"{kw}_f1"]).to_numpy(float)
            assert np.isfinite(d).all(), f"{name}: an F1 is undefined in a kept year"
            tests[kw] = {"mean_f1_diff": float(d.mean()), "p": sign_flip_p(d), "olmoearth_better_years": int((d > 0).sum())}
        res[name] = {"years_used": [int(y) for y in kept.year], "years_too_few_planet_kelp":
                     [int(y) for y in t.year[t.planet_kelp < MIN_PLANET_KELP]], "against": tests,
                     "mean_f1": {mp: float(kept[f"{mp}_f1"].mean()) for mp in MAPS},
                     "by_coast_mean_f1": {c: {mp: float(g[f"{mp}_f1"].mean()) for mp in MAPS}
                                          for c, g in table[(table.threshold == name) & (table.coast != "both")
                                                            & table.year.isin(kept.year)].groupby("coast")}}
    m = res["main"]
    decision = {"planet_threshold": THRESHOLDS["main"], "years_used": m["years_used"], "missing_years": missing_years,
                "against": m["against"], "alpha": ALPHA,
                "decision": decide([(v["mean_f1_diff"], v["p"]) for v in m["against"].values()])}
    table.to_csv(out / "planet.csv", index=False)
    print(f"Decision (Planet kelp at 20% or more, {len(m['years_used'])} years, both coasts together): "
          + "; ".join(f"OlmoEarth minus {k} F1 {v['mean_f1_diff']:+.3f} (p {v['p']:.4f})" for k, v in m["against"].items())
          + f": {decision['decision']}")

    # Planet's September 2024 map on the 218 NAIP disagreements.
    d = disagreements(args.first, args.census, args.first_labels, args.labels)
    share, surv = planet_year(pl, 2024, d.station)
    pc = planet_classes(share, THRESHOLDS["main"])
    d["planet"] = np.where(~(surv >= FULLY_SURVEYED), "not surveyed",
                           np.select([pc == 1, pc == 0], ["kelp", "none"], "in between"))
    naip = {only: {"planet": g.planet.value_counts().to_dict(),
                   "naip_by_planet": {pv: gg.naip.value_counts().to_dict() for pv, gg in g.groupby("planet")}}
            for only, g in d.groupby("only")}

    # Divers: each map's kelp share near each site, every year with all five base-run maps.
    sites = site_coords(EMLS)
    map_years, near, used, diver_missing = {}, None, [], []
    for year in DIVER_YEARS:
        if not have_year(year):
            diver_missing.append(year)
            continue
        cells = load_year(year)
        ok, kelp = maps(cells)
        if near is None:
            near = near_site(cells[RUNS[0]], sites)
            used = [c for c, (mm, roles) in near.items() if mm.any() and set(roles) <= DIVER_ROLES]
        map_years[year] = site_shares(ok, kelp, near)
    diver = divers(used, {"fronds_per_m2 (knb-lter-sbc.178, April to June surveys)": seasonal_fronds(SEASONAL),
                          "canopy_dry_per_m2 (knb-lter-sbc.112, April to June mean)": standing_canopy(STANDING)},
                   map_years)
    diver_out = {"radius_m": RADIUS, "sites_used": used, "years_missing": diver_missing,
                 "site_roles": {c: roles for c, (_, roles) in near.items()}, "measures": diver,
                 "map_shares": {str(y): v for y, v in map_years.items()}}

    t = table[(table.threshold == "main")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6), sharey=True)
    for ax, coast in zip(axes, ("both", "middle", "far")):
        g = t[t.coast == coast]
        ax.plot(g.year, g.olmoearth_f1, "o-", label="OlmoEarth (3 of 5 base runs)")
        ax.plot(g.year, g.kelpwatch_20_f1, "s--", color="k", label="Kelpwatch, canopy 20% or more")
        ax.plot(g.year, g.kelpwatch_any_f1, "^:", color="0.5", label="Kelpwatch, any canopy")
        ax.set_title("both coasts" if coast == "both" else f"{coast} coast")
        ax.set_xlabel("year (maps April to June, Planet September)")
    axes[0].set_ylabel("F1 against Planet (kelp at 20% or more)")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    (C.OUTPUTS / "figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(C.OUTPUTS / "figures" / "independent_planet.png", dpi=150)
    plt.close(fig)

    digest = {f: hashlib.sha256((C.ROOT / f).read_bytes()).hexdigest() for f in FILES}
    result = {"meta": {"plan": FILES[0], "files_sha256": digest}, "decision": decision, "planet": res,
              "naip_disagreements_planet_2024": naip, "divers": diver_out}
    (out / "results.json").write_text(json.dumps(result, indent=1, default=int) + "\n")
    for name, r in res.items():
        print(f"  Planet at {name}: years {r['years_used']}; mean F1 " +
              ", ".join(f"{mp} {v:.3f}" for mp, v in r["mean_f1"].items()) + "; " +
              "; ".join(f"vs {k} {v['mean_f1_diff']:+.3f} (p {v['p']:.4f})" for k, v in r["against"].items()))
    for only, v in naip.items():
        print(f"  NAIP disagreements, {only}: Planet {v['planet']}")
    print(f"  Divers: sites used {used} (within {RADIUS} m, middle or far coast only); years missing {diver_missing}")
    for name, r in diver.items():
        print(f"    {name}: mean Spearman " + ", ".join(f"{mp} {r[f'mean_{mp}']:.2f}" for mp in MAPS))
    print(f"wrote {out / 'results.json'}, planet.csv and outputs/figures/independent_planet.png")
    return 0
