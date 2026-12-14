"""MAPIE 1.6.0: randomized RAPS _compute_v_parameter denominator is wrong for L >= k* + 2.

MAPIE's RAPS calibration score for a label at 1-based rank o is
``sum_{j<=o} p_(j) + lambda * max(0, o - k*) - U * p_(o)`` (only ``p_(o)`` is
randomized), so the exact test-time removal threshold is ``V = (score_L - tau) / p_L``.
``RAPSConformityScore._compute_v_parameter`` instead divides by
``p_L - lambda * max(0, L - k*) + lambda * 1[L > k*]``, which equals ``p_L`` for
``L <= k* + 1`` but drops to ``p_L - lambda * (L - k* - 1)`` for ``L >= k* + 2``:

* When ``p_L < lambda * (L - k* - 1)``, the denominator is negative, ``V < 0``, and
  the boundary label is never removed (over-coverage).
* When ``0 < p_L - lambda * (L - k* - 1) < p_L``, the denominator is too small,
  ``V`` is inflated, and the boundary label is removed too often (under-coverage).

Part 1 tests both branches directly against MAPIE's own calibration score rule.
Part 2 reproduces the over-coverage branch end-to-end through the public
``SplitConformalClassifier(..., conformity_score="raps")`` API at ``n = 999``,
``confidence_level = 0.95``.

Standalone: numpy, scikit-learn and mapie only. Exits 1 while the problem reproduces.
"""

import sys
from importlib.metadata import version

import numpy as np
from mapie.classification import SplitConformalClassifier
from mapie.conformity_scores import RAPSConformityScore
from sklearn.base import BaseEstimator, ClassifierMixin

print("mapie", version("mapie"), "numpy", np.__version__, "scikit-learn", version("scikit-learn"))

# --- Part 1: direct score-vs-set check for both L >= k* + 2 branches --------------------

reps = 200_000
se = np.sqrt(0.25 / reps)
reproduced = False

cases = [
    ("negative denominator (over-coverage)", [0.45, 0.25, 0.18, 0.12], 0.5, 2, 1.95, 3),
    ("shrunk positive denominator (under-coverage)", [0.35, 0.30, 0.25, 0.10], 0.1, 1, 1.00, 2),
]
for name, p_list, lam, k_star, tau, target_label in cases:
    p = np.asarray(p_list, dtype=float)
    sc = RAPSConformityScore()
    sc.lambda_star = lam
    sc.k_star = np.array([k_star])
    sc.quantiles_ = np.array([tau])
    sc.random_state = 0
    probs = np.repeat(p[None, :, None], reps, axis=0)
    sets = sc.get_prediction_sets(
        y_pred_proba=probs,
        conformity_scores=np.zeros(reps),
        alpha_np=np.array([0.05]),
        cv="prefit",
        include_last_label="randomized",
    )[:, :, 0]
    in_set = float(sets[:, target_label].mean())
    rng_u = np.random.RandomState(0)
    u = rng_u.uniform(size=reps)
    cs = np.cumsum(p)
    score_target = cs[target_label] + lam * max(0, (target_label + 1) - k_star) - u * p[target_label]
    in_score = float(np.mean(score_target <= tau))
    gap = in_set - in_score
    print(
        f"[Part 1: {name}] lam={lam}, k*={k_star}, L={target_label + 1}, tau={tau}: "
        f"MAPIE set={in_set:.4f} vs MAPIE score<=tau={in_score:.4f} (gap {gap:+.4f})"
    )
    reproduced |= abs(gap) > 10 * se

# --- Part 2: end-to-end public SplitConformalClassifier("raps") at n = 999, alpha = 0.05 -

MEANS = np.array([[0.0, 0.0], [2.0, 0.0], [0.0, 2.0], [2.0, 2.0]])


class BayesClassifier(ClassifierMixin, BaseEstimator):
    def __init__(self):
        self.classes_ = np.arange(4)
        self.n_features_in_ = 2
        self.is_fitted_ = True

    def fit(self, X, y=None):
        return self

    def predict_proba(self, X):
        z = np.asarray(X, dtype=float) @ MEANS.T - 0.5 * np.sum(MEANS**2, axis=1)
        e = np.exp(z - z.max(axis=1, keepdims=True))
        return e / e.sum(axis=1, keepdims=True)

    def predict(self, X):
        return self.predict_proba(X).argmax(axis=1)


def draw_cls(rng, n):
    y = rng.integers(0, 4, size=n)
    return MEANS[y] + rng.normal(size=(n, 2)), y


model = BayesClassifier()
# Find a calibration draw at n = 999, alpha = 0.05 where MAPIE tunes k_star <= 2
x_test_probe = np.zeros((1, 2))
for trial in range(100):
    rng = np.random.default_rng(1000 + trial)
    x_cal, y_cal = draw_cls(rng, 999)
    sc_fit = RAPSConformityScore()
    clf = SplitConformalClassifier(
        model, confidence_level=0.95, conformity_score=sc_fit, prefit=True, random_state=trial
    )
    clf.conformalize(x_cal, y_cal)
    clf.predict_set(x_test_probe, conformity_score_params={"include_last_label": "randomized"})
    if int(sc_fit.k_star[0]) <= 2:
        k_star_fit = int(sc_fit.k_star[0])
        lam_fit = float(sc_fit.lambda_star)
        tau_fit = float(sc_fit.quantiles_[0])
        x_test, y_test = draw_cls(rng, 20_000)
        _, pred = clf.predict_set(
            x_test, conformity_score_params={"include_last_label": "randomized"}
        )
        sets_mapie = pred[:, :, 0].astype(bool)
        # Recompute exact sets implied by MAPIE's own calibration score, same test uniforms
        proba_test = model.predict_proba(x_test)
        order = np.flip(np.argsort(proba_test, axis=1), axis=1)
        p_sorted = np.take_along_axis(proba_test, order, axis=1)
        reg = np.cumsum(p_sorted, axis=1) + lam_fit * np.maximum(
            0, np.arange(1, 5)[None, :] - k_star_fit
        )
        u_test = np.random.RandomState(trial).uniform(size=(len(x_test), 1))
        scores_sorted = reg - u_test * p_sorted
        inc_sorted = scores_sorted <= tau_fit + 1e-8
        sets_exact = np.take_along_axis(inc_sorted, np.argsort(order, axis=1), axis=1)
        cov_mapie = float(sets_mapie[np.arange(len(y_test)), y_test].mean())
        cov_exact = float(sets_exact[np.arange(len(y_test)), y_test].mean())
        n_diff = int(np.any(sets_mapie != sets_exact, axis=1).sum())
        print(
            f"[Part 2: public SplitConformalClassifier(RAPS), trial={trial}] "
            f"n=999, alpha=0.05, k*={k_star_fit}, lam={lam_fit}, tau={tau_fit:.4f}: "
            f"MAPIE cov={cov_mapie:.4f} vs exact-score cov={cov_exact:.4f} "
            f"({n_diff}/{len(y_test)} test sets differ)"
        )
        reproduced &= n_diff > 0 and (cov_mapie - cov_exact) > 0.005
        break
else:
    raise RuntimeError("did not observe k_star <= 2 in 100 trials")

print("REPRODUCED" if reproduced else "not reproduced")
sys.exit(1 if reproduced else 0)
