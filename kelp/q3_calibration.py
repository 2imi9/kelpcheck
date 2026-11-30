"""Q3 calibration check (protocols/exploratory/exploratory_q3_calibration.md). The Q3 plan's shift test leaves out the shifts near 0, so
its smallest p-value (1/83) can go to several neighbouring alignments at once (proofs/KelpProofs/ShiftTest.lean).
This step measures how often the real code gives that value when SST and canopy are unrelated, and runs a surrogate
test that is not limited to 82 shifts.

Input:  data/processed/canopy_by_stretch.csv, data/processed/sst_quarterly.csv   (as python -m kelp q3)
Output: outputs/q3_calibration/results.json

    python -m kelp q3-calibration
"""

import json

import numpy as np
import pandas as pd

from kelp import config as C
from kelp import q3

KINDS = ("phase", "ar1")  # surrogate kinds, numbered 0 and 1 in the seeds
N_NULL = 1000  # part A: surrogate SST series per stretch and kind, each run through the plan's test
N_SURR = 9999  # part B: surrogates in the surrogate test on the real data
N_SIZE, N_SIZE_SURR = 1000, 999  # part C: AR(1) series, each tested with this many phase surrogates
CHECKS = ("main", "no_event", "detrended", "change")  # part B, numbered 0 to 3 in the seeds
SIZE_LIMIT = 0.075  # part C: above this share of p < 0.05, the phase test is not trusted


def fill(w):
    """The series with its missing quarters filled by straight lines (only to make surrogates)."""
    return w.interpolate(limit_direction="both").to_numpy()


def phase_surrogates(w, m, rng):
    """m series with w's Fourier amplitudes and random phases (Ebisuzaki 1997); w's missing quarters stay missing."""
    x = fill(w)
    n, mu = len(x), x.mean()
    f = np.fft.rfft(x - mu)
    g = np.zeros((m, len(f)), complex)
    g[:, 1:] = np.abs(f[1:]) * np.exp(1j * rng.uniform(0, 2 * np.pi, size=(m, len(f) - 1)))
    if n % 2 == 0:
        g[:, -1] = np.abs(f[-1]) * rng.choice([-1.0, 1.0], size=m)  # the Nyquist term stays real
    s = np.fft.irfft(g, n=n, axis=1) + mu
    s[:, np.isnan(w.to_numpy())] = np.nan
    return s


def ar1_surrogates(w, m, rng):
    """m AR(1) series with w's mean, spread and lag-1 autocorrelation; w's missing quarters stay missing."""
    x = fill(w)
    r = np.corrcoef(x[:-1], x[1:])[0, 1]
    e = rng.standard_normal((m, len(x)))
    z = np.empty((m, len(x)))
    z[:, 0] = e[:, 0]
    for t in range(1, len(x)):
        z[:, t] = r * z[:, t - 1] + np.sqrt(1 - r * r) * e[:, t]
    s = x.mean() + x.std() * z
    s[:, np.isnan(w.to_numpy())] = np.nan
    return s


SURROGATES = {"phase": phase_surrogates, "ar1": ar1_surrogates}


def positions(canopy, sst, lag, drop_event=False):
    """The array positions of the pairs q3.pairs takes: canopy at t, SST at t - lag (checked against q3.pairs)."""
    x, y = canopy.to_numpy(), sst.shift(lag).to_numpy()
    t = canopy.index.to_numpy()
    ok = np.isfinite(x) & np.isfinite(y)
    if drop_event:
        lo, hi = q3.q(*q3.EVENT[0]), q3.q(*q3.EVENT[1])
        ok &= ~((t >= lo) & (t <= hi)) & ~((t - lag >= lo) & (t - lag <= hi))
    pos = np.flatnonzero(ok)
    px, py = q3.pairs(canopy, sst, lag, drop_event)
    assert np.array_equal(px, x[pos]) and np.array_equal(py, sst.to_numpy()[pos - lag]), "positions differ from pairs"
    return pos, pos - lag


def max_abs_rho(canopy, rows, pos):
    """For each row of SST values (on canopy's quarters), the largest |Spearman rho| over the lags in pos."""
    cv = canopy.to_numpy()
    best = np.full(len(rows), -np.inf)
    for ci, si in pos:
        r = q3.spearman_rows(np.broadcast_to(cv[ci], (len(rows), len(ci))), rows[:, si])
        best = np.fmax(best, np.abs(r))  # as np.nanmax over the lags in q3.shift_test
    return best


def surrogate_p(t_obs, t_null):
    return float((1 + (t_null >= t_obs).sum()) / (1 + len(t_null)))


def surrogate_test(canopy, sst, drop_event, kind, m, rng):
    """The real statistic against m surrogate SST series of one kind."""
    pos = [positions(canopy, sst, lag, drop_event) for lag in q3.LAGS]
    t_obs = max_abs_rho(canopy, sst.to_numpy()[None, :], pos)[0]
    t_null = max_abs_rho(canopy, SURROGATES[kind](sst, m, rng), pos)
    obs = q3.rhos(canopy, sst, drop_event)
    rho = float(obs[int(np.nanargmax(np.abs(obs)))])  # the correlation at the strongest lag, with its sign
    return {"t_obs": float(t_obs), "rho": rho, "p": surrogate_p(t_obs, t_null), "n_surrogates": m,
            "null_95th_percentile": float(np.quantile(t_null, 0.95))}


def plan_test_under_null(canopy, sst, kind, m, rng):
    """The plan's test, q3.shift_test unchanged, with m surrogate series in place of the real SST."""
    return np.array([q3.shift_test(canopy, pd.Series(r, index=sst.index))["p"]
                     for r in SURROGATES[kind](sst, m, rng)])


def phase_test_size(canopy, sst, rng):
    """Part C: the share of p < 0.05 from the phase test when SST is an AR(1) series unrelated to canopy."""
    pos = [positions(canopy, sst, lag) for lag in q3.LAGS]
    ps = []
    for f in ar1_surrogates(sst, N_SIZE, rng):
        t_obs = max_abs_rho(canopy, f[None, :], pos)[0]
        t_null = max_abs_rho(canopy, phase_surrogates(pd.Series(f, index=sst.index), N_SIZE_SURR, rng), pos)
        ps.append(surrogate_p(t_obs, t_null))
    return np.array(ps)


def reading(b, size):
    """The plan's reading, in its order: the main measure, then the detrended check and part C."""
    main, det = b["main"]["phase"], b["detrended"]["phase"]
    if not (main["p"] < q3.ALPHA and main["rho"] < 0):
        return "does not hold after calibration"
    if not (det["p"] < q3.ALPHA and det["rho"] < 0) or size > SIZE_LIMIT:
        return "not settled"
    return "holds after calibration"


def main(argv=None):
    if argv:
        raise SystemExit(f"this step takes no arguments, got {argv}")
    raw = q3.series(C.PROCESSED / "canopy_by_stretch.csv", "canopy_km2", "stretch")
    sst = q3.series(C.PROCESSED / "sst_quarterly.csv", "anom", "id", keep=lambda t: t.level == "stretch")
    res = {}
    for i, s in enumerate(q3.STRETCHES):
        c, w = q3.prepare(raw[s], sst[s], q3.VARIANTS["main"])
        plan = q3.shift_test(c, w)
        floor = 1 / (1 + plan["n_shifts"])
        r = {"plan_test": plan, "plan_test_under_null": {}, "surrogate_test": {}}
        for k, kind in enumerate(KINDS):
            ps = plan_test_under_null(c, w, kind, N_NULL, np.random.default_rng([1, 0, i, k]))
            r["plan_test_under_null"][kind] = {
                "n": N_NULL, "floor": floor, "share_p_below_0.05": float((ps < q3.ALPHA).mean()),
                "share_p_at_floor": float((ps <= floor * (1 + 1e-9)).mean()),
                "calibrated_p_of_real_result": float((1 + (ps <= plan["p"] * (1 + 1e-9)).sum()) / (1 + N_NULL))}
        for j, name in enumerate(CHECKS):
            v = q3.VARIANTS[name]
            cv, wv = q3.prepare(raw[s], sst[s], v)
            r["surrogate_test"][name] = {
                kind: surrogate_test(cv, wv, v.get("drop_event", False), kind, N_SURR,
                                     np.random.default_rng([1, 1, i, j, k])) for k, kind in enumerate(KINDS)}
        t_main = r["surrogate_test"]["main"]["phase"]["t_obs"]
        assert np.isclose(t_main, abs(plan["rho"])), "the statistic differs from q3.shift_test's"
        assert np.isclose(r["surrogate_test"]["main"]["phase"]["rho"], plan["rho"]), "the sign differs from q3's"
        ps = phase_test_size(c, w, np.random.default_rng([1, 2, i]))
        r["phase_test_size_under_ar1"] = {"n": N_SIZE, "share_p_below_0.05": float((ps < q3.ALPHA).mean())}
        r["reading"] = reading(r["surrogate_test"], r["phase_test_size_under_ar1"]["share_p_below_0.05"])
        r["phase_p_below_0.05_over_3"] = r["surrogate_test"]["main"]["phase"]["p"] < q3.ALPHA / 3
        res[s] = r
        a = r["plan_test_under_null"]
        print(f"{s}: plan test p {plan['p']:.3f} (lag {plan['lag']}, rho {plan['rho']:+.2f}); under the null it gives "
              f"p < 0.05 in {a['phase']['share_p_below_0.05']:.3f} (phase) / {a['ar1']['share_p_below_0.05']:.3f} "
              f"(AR(1)) and the floor in {a['phase']['share_p_at_floor']:.3f} / {a['ar1']['share_p_at_floor']:.3f}; "
              f"calibrated p {a['phase']['calibrated_p_of_real_result']:.3f} / "
              f"{a['ar1']['calibrated_p_of_real_result']:.3f}")
        for name in CHECKS:
            b = r["surrogate_test"][name]
            print(f"  surrogate test, {name}: p {b['phase']['p']:.4f} (phase), {b['ar1']['p']:.4f} (AR(1)); "
                  f"statistic {b['phase']['t_obs']:.3f}, null 95th percentile {b['phase']['null_95th_percentile']:.3f}")
        print(f"  phase test under AR(1) nulls: p < 0.05 in {r['phase_test_size_under_ar1']['share_p_below_0.05']:.3f}"
              f"; reading: {r['reading']}")

    out = C.OUTPUTS / "q3_calibration"
    out.mkdir(parents=True, exist_ok=True)
    meta = {"plan": "protocols/exploratory/exploratory_q3_calibration.md", "q3_plan": "protocols/q3/prereg_Q3_sst.md",
            "kinds": KINDS, "n_null": N_NULL, "n_surr": N_SURR, "n_size": N_SIZE, "n_size_surr": N_SIZE_SURR, "checks": CHECKS,
            "size_limit": SIZE_LIMIT}
    (out / "results.json").write_text(json.dumps({"meta": meta, "stretches": res}, indent=1) + "\n")
    print(f"wrote {out / 'results.json'}")


if __name__ == "__main__":
    main()
