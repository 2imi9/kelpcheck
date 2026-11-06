"""Scoring for Q1 (mapping), Q2a (calibration) and Q2b (where to check first).

Label codes follow scripts/03_build_labels.py: 1 present, 0 absent, -1 excluded, -2 missing.
Only present and absent cells are scored. Scores mean agreement with Kelpwatch, not true accuracy.
"""

import numpy as np

PRESENT, ABSENT = 1, 0


def scored(label):
    return (label == PRESENT) | (label == ABSENT)


def f1_scores(label, pred):
    """Q1: precision, recall and F1 for "kelp present". pred is 0/1 per cell."""
    m = scored(label)
    y, p = label[m] == PRESENT, pred[m].astype(bool)
    tp, fp, fn = int((y & p).sum()), int((~y & p).sum()), int((y & ~p).sum())
    precision = tp / (tp + fp) if tp + fp else np.nan
    recall = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else np.nan
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn,
            "tn": int((~y & ~p).sum()), "n": int(m.sum())}


def area_error(true_area_m2, pred_frac, cell_area_m2=900.0):
    """Q1: canopy area error over a set of cells (e.g. one stretch in one quarter).

    true_area_m2: Kelpwatch canopy area per cell (missing < 0 are skipped).
    pred_frac: predicted canopy fraction per cell (e.g. share of 10 m pixels mapped as kelp).
    """
    ok = true_area_m2 >= 0
    true_km2 = true_area_m2[ok].sum() / 1e6
    pred_km2 = (pred_frac[ok] * cell_area_m2).sum() / 1e6
    rel = (pred_km2 - true_km2) / true_km2 if true_km2 > 0 else np.nan
    return {"true_km2": true_km2, "pred_km2": pred_km2, "error_km2": pred_km2 - true_km2, "relative_error": rel}


def reliability(prob, label, n_bins=10):
    """Q2a: reliability curve and expected calibration error for P(kelp present).

    Bins are equal width on [0, 1]. ECE = sum over bins of (bin share) * |observed rate - mean prob|.
    Returns per-bin arrays plus ece and the Brier score.
    """
    m = scored(label)
    p, y = prob[m], (label[m] == PRESENT).astype(float)
    edges = np.linspace(0, 1, n_bins + 1)
    b = np.clip(np.digitize(p, edges[1:-1]), 0, n_bins - 1)
    count = np.bincount(b, minlength=n_bins)
    mean_p = np.bincount(b, weights=p, minlength=n_bins) / np.maximum(count, 1)
    obs = np.bincount(b, weights=y, minlength=n_bins) / np.maximum(count, 1)
    ece = float(np.sum(count / count.sum() * np.abs(obs - mean_p)))
    return {"edges": edges, "count": count, "mean_prob": mean_p, "observed": obs,
            "ece": ece, "brier": float(np.mean((p - y) ** 2)), "n": int(m.sum())}


def uncertainty(prob):
    """1 - confidence of the predicted class: 0 when sure, 0.5 at p = 0.5. Covers cells mapped as empty too."""
    return 1 - np.maximum(prob, 1 - prob)


def check_here_first(prob, label, unit, budget=0.10, n_random=2000, seed=0):
    """Q2b: do the least-confident units hold more errors than random units?

    prob, label, unit: per cell. unit is the ~1 km block id (or block + quarter) each cell belongs to.
    A unit's score is the mean uncertainty of its scored cells; its errors are cells where the
    0.5-thresholded prediction disagrees with Kelpwatch. We pick the top `budget` share of units by
    uncertainty and compare the share of all errors they hold with random picks of the same size.
    """
    m = scored(label)
    u, inv = np.unique(unit[m], return_inverse=True)
    err = ((prob[m] >= 0.5) != (label[m] == PRESENT)).astype(float)
    n_cells = np.bincount(inv)
    unc = np.bincount(inv, weights=uncertainty(prob[m])) / n_cells
    errors = np.bincount(inv, weights=err)
    k = max(1, int(round(budget * u.size)))
    total = errors.sum()

    pick = np.argsort(-unc, kind="stable")[:k]
    captured = errors[pick].sum() / total if total else np.nan
    rng = np.random.default_rng(seed)
    rand = np.array([errors[rng.choice(u.size, k, replace=False)].sum() for _ in range(n_random)]) / max(total, 1)
    return {
        "units": int(u.size), "picked": k, "total_errors": int(total),
        "captured_share": float(captured),
        "random_mean": float(rand.mean()), "random_95": (float(np.quantile(rand, 0.025)), float(np.quantile(rand, 0.975))),
        "enrichment": float(captured / rand.mean()) if rand.mean() > 0 else np.nan,
        "p_value": float((np.sum(rand >= captured) + 1) / (n_random + 1)) if total else np.nan,
        "ranked_units": u[np.argsort(-unc, kind="stable")],
        "unit_uncertainty": dict(zip(u, unc)),
    }
