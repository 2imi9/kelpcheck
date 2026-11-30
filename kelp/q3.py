"""Q3 (protocols/q3/prereg_Q3_sst.md): is kelp canopy lower than normal for the season during or after warmer-than-normal quarters?
The lagged Spearman correlation of the deseasonalized Kelpwatch canopy with the MUR SST anomaly, per stretch. The
decision is one circular-shift test per stretch on the strongest lag; block-bootstrap intervals describe each lag.

Input:  data/processed/canopy_by_stretch.csv   Kelpwatch canopy area per stretch and quarter (python -m kelp sst)
        data/processed/sst_quarterly.csv       MUR SST anomaly per stretch and quarter (python -m kelp sst)
Output: outputs/q3/results.json                every number the plan reports
        outputs/figures/q3_lags.png            per stretch: the two anomaly series, and the lag profile

    python -m kelp q3
"""

import hashlib
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import rankdata

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from kelp import config as C

STRETCHES = ("west", "middle", "east")  # numbered 0, 1, 2 in the seeds
START, END = (2002, 3), (2026, 3)  # first full MUR quarter, last quarter of both files
BASE = (2003, 2024)  # years of the canopy climatology, as for SST
EPS = 0.001  # km2 added before the log: about one full Kelpwatch pixel
LAGS = range(5)  # SST leads canopy by 0 to 4 quarters
ALPHA = 0.05  # the circular-shift test, per stretch
MIN_SHIFT = 8  # quarters: shifts of the SST series closer than this to 0 are not used as surrogates
BLOCK, N_BOOT, LEVEL = 8, 10_000, 0.95  # the descriptive intervals
EVENT = ((2014, 1), (2016, 4))  # the 2014 to 2016 warm event, left out in one check
# The variants, numbered 0 to 6 in the seeds in this order: the main measure first, then the checks with no decision.
VARIANTS = {"main": {}, "no_event": {"drop_event": True}, "detrended": {"detrend": True}, "block4": {"block": 4},
            "block16": {"block": 16}, "change": {"change": True}, "eps_0.01": {"eps": 0.01}}


def q(year, quarter):
    """A quarter as one integer, so that consecutive quarters differ by 1."""
    return 4 * int(year) + int(quarter) - 1


def series(path, value, by, keep=None):
    """One column of a quarterly table as a Series per stretch on the full quarter index START to END."""
    t = pd.read_csv(path)
    if keep is not None:
        t = t[keep(t)]
    full = pd.RangeIndex(q(*START), q(*END) + 1)
    out = {}
    for s in STRETCHES:
        g = t[t[by] == s]
        idx = [q(y, k) for y, k in zip(g.year, g.quarter)]
        assert len(set(idx)) == len(idx), f"{s}: a quarter appears twice in {path.name}"
        out[s] = pd.Series(g[value].to_numpy(float), index=idx).reindex(full)
    return out


def canopy_anomaly(c, eps=EPS):
    """log(canopy + eps) minus its mean for the same calendar quarter over the BASE years."""
    v = np.log(c + eps)
    t = np.asarray(c.index)
    year, qtr = t // 4, t % 4
    base = v[(year >= BASE[0]) & (year <= BASE[1])]
    clim = base.groupby(np.asarray(base.index) % 4).mean()
    assert len(clim) == 4 and clim.notna().all(), "a calendar quarter has no base-year canopy"
    return v - clim.reindex(qtr).to_numpy()


def detrend(s):
    """s minus its least-squares line over time, fitted on the quarters where it exists."""
    ok = s.notna().to_numpy()
    t = s.index.to_numpy(float)
    b = np.polyfit(t[ok], s.to_numpy()[ok], 1)
    return s - np.polyval(b, t)


def prepare(raw, sst, v):
    """The canopy and SST series a variant uses."""
    c = canopy_anomaly(raw, v.get("eps", EPS))
    if v.get("change"):
        c = c.diff()  # quarter-to-quarter change of the canopy anomaly
    if v.get("detrend"):
        c, sst = detrend(c), detrend(sst)
    return c, sst


def pairs(canopy, sst, lag, drop_event=False):
    """(canopy anomaly in quarter t, SST anomaly in quarter t - lag), in time order, where both exist."""
    x, y = canopy.to_numpy(), sst.shift(lag).to_numpy()
    t = canopy.index.to_numpy()
    ok = np.isfinite(x) & np.isfinite(y)
    if drop_event:
        lo, hi = q(*EVENT[0]), q(*EVENT[1])
        ok &= ~((t >= lo) & (t <= hi)) & ~((t - lag >= lo) & (t - lag <= hi))
    return x[ok], y[ok]


def spearman_rows(x, y):
    """Spearman correlation of each row of x with the same row of y (average ranks for ties)."""
    rx, ry = rankdata(x, axis=-1), rankdata(y, axis=-1)
    rx = rx - rx.mean(axis=-1, keepdims=True)
    ry = ry - ry.mean(axis=-1, keepdims=True)
    den = np.sqrt((rx ** 2).sum(axis=-1) * (ry ** 2).sum(axis=-1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return (rx * ry).sum(axis=-1) / den


def block_indices(n, block, n_boot, rng):
    """Moving-block bootstrap: n_boot rows of n positions, each row made of blocks of consecutive positions."""
    k = -(-n // block)
    starts = rng.integers(0, n - block + 1, size=(n_boot, k))
    return (starts[:, :, None] + np.arange(block)).reshape(n_boot, -1)[:, :n]


def rhos(canopy, sst, drop_event=False):
    return np.array([float(spearman_rows(*pairs(canopy, sst, lag, drop_event))) for lag in LAGS])


def lag_profile(canopy, sst, seed, block=BLOCK, drop_event=False):
    """For each lag: n, Spearman rho and its block-bootstrap interval at LEVEL (description only)."""
    out = []
    for lag in LAGS:
        x, y = pairs(canopy, sst, lag, drop_event)
        idx = block_indices(len(x), block, N_BOOT, np.random.default_rng([*seed, lag]))
        boot = spearman_rows(x[idx], y[idx])
        lo, hi = np.nanpercentile(boot, [50 * (1 - LEVEL), 100 - 50 * (1 - LEVEL)])
        out.append({"lag": lag, "n": int(len(x)), "rho": float(spearman_rows(x, y)), "low": float(lo),
                    "high": float(hi), "undefined_resamples": int(np.isnan(boot).sum())})
    return out


def shift_test(canopy, sst, drop_event=False):
    """The strongest lag, T = max over LAGS of |rho|, against circular shifts of the SST series by MIN_SHIFT to
    n - MIN_SHIFT quarters, which keep each series' own autocorrelation and break their alignment.
    Returns the lag, its rho, the p-value (1 + shifts with T at least as large) / (1 + shifts), and the shift count."""
    obs = rhos(canopy, sst, drop_event)
    k = int(np.nanargmax(np.abs(obs)))
    t_obs = abs(obs[k])
    v, n = sst.to_numpy(), len(sst)
    null = [np.nanmax(np.abs(rhos(canopy, pd.Series(np.roll(v, s), index=sst.index), drop_event)))
            for s in range(MIN_SHIFT, n - MIN_SHIFT + 1)]
    p = (1 + sum(t >= t_obs for t in null)) / (1 + len(null))
    return {"lag": k, "rho": float(obs[k]), "p": float(p), "n_shifts": len(null)}


def decide(test):
    if test["p"] < ALPHA:
        return "warm water tracks less canopy" if test["rho"] < 0 else "warm water tracks more canopy"
    return "no clear association"


def plot(canopy, sst, res, path):
    fig, axes = plt.subplots(len(STRETCHES), 2, figsize=(13, 3.2 * len(STRETCHES)),
                             gridspec_kw={"width_ratios": [3, 1]})
    for row, s in zip(axes, STRETCHES):
        t = canopy[s].index / 4 + 0.125
        ax = row[0]
        ax.bar(t, sst[s], width=0.22, color=np.where(sst[s] > 0, "#c0392b", "#2c7fb8"))
        ax.axhline(0, color="k", lw=0.6)
        ax.set_ylabel("SST anomaly (°C)")
        ax2 = ax.twinx()
        ax2.plot(t, canopy[s], color="k", lw=1.1)
        ax2.set_ylabel("canopy anomaly (log)")
        ax.set_title(f"{s} stretch")
        p = res[s]["variants"]["main"]["profile"]
        lags = [v["lag"] for v in p]
        rho = np.array([v["rho"] for v in p])
        err = np.clip([[v["rho"] - v["low"] for v in p], [v["high"] - v["rho"] for v in p]], 0, None)
        row[1].errorbar(lags, rho, yerr=err, fmt="o", color="k", capsize=3)
        row[1].axhline(0, color="0.5", lw=0.8)
        row[1].set_xticks(lags)
        row[1].set_ylim(-1, 1)
        row[1].set_ylabel("Spearman rho (95% block bootstrap)")
        row[1].set_title(f"{res[s]['decision']} (p = {res[s]['variants']['main']['test']['p']:.3f})", fontsize=9)
    axes[-1][0].set_xlabel("year")
    axes[-1][1].set_xlabel("SST leads canopy by (quarters)")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110)


def main(argv=None):
    if argv:
        raise SystemExit(f"this step takes no arguments, got {argv}")
    raw = series(C.PROCESSED / "canopy_by_stretch.csv", "canopy_km2", "stretch")
    sst = series(C.PROCESSED / "sst_quarterly.csv", "anom", "id", keep=lambda t: t.level == "stretch")
    for s in STRETCHES:
        gaps = [f"{t // 4} Q{t % 4 + 1}" for t in sst[s].index[sst[s].isna()]]
        print(f"{s}: {int(raw[s].notna().sum())} canopy quarters, {int(sst[s].notna().sum())} SST quarters "
              f"({START[0]} Q{START[1]} to {END[0]} Q{END[1]}); SST missing: {', '.join(gaps) or 'none'}")

    res, main_canopy = {}, {}
    for i, s in enumerate(STRETCHES):
        res[s] = {"variants": {}}
        for j, (name, v) in enumerate(VARIANTS.items()):
            c, w = prepare(raw[s], sst[s], v)
            if name == "main":
                main_canopy[s] = c
            drop = v.get("drop_event", False)
            prof = lag_profile(c, w, (0, i, j), v.get("block", BLOCK), drop)
            test = shift_test(c, w, drop)
            res[s]["variants"][name] = {"profile": prof, "test": test, "would_decide": decide(test)}
            print(f"{s} {name}: " + ", ".join(f"lag {p['lag']} {p['rho']:+.2f} [{p['low']:+.2f}, {p['high']:+.2f}]"
                                              for p in prof)
                  + f"; strongest lag {test['lag']} (rho {test['rho']:+.2f}), p = {test['p']:.3f}")
        res[s]["decision"] = res[s]["variants"]["main"]["would_decide"]
        print(f"{s} decision: {res[s]['decision']}")

    out = C.OUTPUTS / "q3"
    out.mkdir(parents=True, exist_ok=True)
    digest = {f: hashlib.sha256((C.ROOT / f).read_bytes()).hexdigest()
              for f in ("protocols/q3/prereg_Q3_sst.md", "kelp/q3.py")}
    meta = {"plan": "protocols/q3/prereg_Q3_sst.md", "files_sha256": digest,  # which plan and code made this file
            "start": START, "end": END, "base_years": BASE, "eps_km2": EPS, "lags": list(LAGS), "alpha": ALPHA,
            "min_shift": MIN_SHIFT, "block": BLOCK, "n_boot": N_BOOT, "level": LEVEL, "event": EVENT,
            "variants": VARIANTS}
    (out / "results.json").write_text(json.dumps({"meta": meta, "stretches": res}, indent=1) + "\n")
    plot(main_canopy, sst, res, C.OUTPUTS / "figures" / "q3_lags.png")
    print(f"wrote {out / 'results.json'} and outputs/figures/q3_lags.png")


if __name__ == "__main__":
    main()
