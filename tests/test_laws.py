"""Reference values for the exact laws. Hand-derived values are listed in docs/DESIGN.md."""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest

from conformcheck import laws, reference


@pytest.mark.parametrize(
    ("n", "alpha", "k"),
    [
        (5, 0.1, 6),  # k > n: trivial set required
        (5, 0.2, 5),
        (9, 0.1, 9),  # (n+1) alpha = 1, integer boundary
        (10, 0.1, 10),
        (19, 0.05, 19),
        (19, 0.1, 18),
        (19, 0.2, 16),
        (20, 0.1, 19),
        (99, 0.1, 90),
        (100, 0.1, 91),
        (999, 0.1, 900),
        (1000, 0.05, 951),
    ],
)
def test_split_index(n: int, alpha: float, k: int) -> None:
    assert laws.split_index(n, alpha) == k
    assert laws.split_index(n, alpha) == n + 1 - laws.floor_index(n, alpha)


def test_alpha_is_read_as_decimal() -> None:
    assert laws.as_fraction(0.1) == Fraction(1, 10)
    assert laws.as_fraction("1/20") == Fraction(1, 20)
    # The binary double nearest 0.3 is below 3/10; the decimal reading must win.
    assert laws.split_index(9, 0.3) == 7
    with pytest.raises(ValueError):
        laws.as_fraction(1.0)


def test_integer_boundary() -> None:
    assert laws.is_integer_boundary(19, 0.1)
    assert laws.is_integer_boundary(99, 0.2)
    assert not laws.is_integer_boundary(20, 0.1)


def test_marginal_coverage_and_bounds() -> None:
    assert laws.marginal_coverage(19, 0.1) == Fraction(18, 20)
    assert laws.marginal_coverage(10, 0.1) == Fraction(10, 11)
    assert laws.marginal_coverage(5, 0.1) == 1
    assert laws.requires_trivial_set(5, 0.1)
    assert not laws.requires_trivial_set(5, 0.2)
    for n in (5, 9, 10, 19, 20, 49, 50, 99, 100, 999, 1000):
        for alpha in (0.05, 0.1, 0.2):
            if laws.requires_trivial_set(n, alpha):
                continue
            lo, hi = laws.marginal_bounds(n, alpha)
            assert lo <= laws.marginal_coverage(n, alpha) < hi


def test_beta_binomial_moments() -> None:
    k, b = laws.conditional_beta_params(19, 0.1)
    assert (k, b) == (18, 2)
    mean, var = laws.beta_binomial_moments(10, k, b)
    assert mean == pytest.approx(9.0)
    assert var == pytest.approx(10800 / 8400)
    law = laws.split_count_law(19, 0.1, 10)
    assert law.pmf is not None
    assert law.pmf.sum() == pytest.approx(1.0)
    assert law.mean == pytest.approx(9.0)
    assert law.variance == pytest.approx(10800 / 8400)


def test_trivial_count_law() -> None:
    law = laws.split_count_law(5, 0.1, 7)
    assert law.coverage == 1.0
    assert law.pmf is not None and law.pmf[7] == 1.0


def test_empty_calibration_set_is_the_trivial_predictor() -> None:
    # n = 0: k = ceil(1 - alpha) = 1 > n, so the set must be trivial and coverage is 1,
    # as the reference threshold (+inf) already says. Negative or non-integer n is an error.
    for alpha in (0.05, 0.1, "1/2", "0.999"):
        assert laws.split_index(0, alpha) == 1
        assert laws.floor_index(0, alpha) == 0
        assert laws.requires_trivial_set(0, alpha)
        assert laws.marginal_coverage(0, alpha) == 1
        assert not laws.is_integer_boundary(0, alpha)
        assert reference.conformal_threshold(np.array([]), laws.as_fraction(alpha)) == math.inf
    law = laws.split_count_law(0, 0.1, 4)
    assert law.coverage == 1.0 and law.pmf is not None and law.pmf[4] == 1.0
    assert laws.discrete_split_coverage(0, 0.1, np.array([0.5, 0.5])) == 1.0
    assert laws.discrete_count_law(0, 0.1, 3, np.array([0.5, 0.5])).pmf[3] == 1.0
    with pytest.raises(ValueError, match="identically 1"):
        laws.conditional_beta_params(0, 0.1)
    for bad in (-1, 2.0, True, np.float64(3)):
        with pytest.raises(ValueError, match="non-negative integer"):
            laws.split_index(bad, 0.1)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="2 <= K <= n"):
        laws.cv_plus_bound(0, 2, 0.1)


def test_jackknife_and_cv_plus_bounds() -> None:
    assert laws.jackknife_plus_bound(0.1) == Fraction(4, 5)
    # n=100, K=10, alpha=0.1: min(2*0.9/11, 0.9/11) = 0.9/11
    assert laws.cv_plus_bound(100, 10, 0.1) == Fraction(4, 5) - Fraction(9, 110)
    # K = n reduces to the jackknife+ bound
    assert laws.cv_plus_bound(50, 50, 0.1) == laws.jackknife_plus_bound(0.1)
    assert float(laws.cv_plus_bound(100, 5, 0.1)) >= 0.8 - math.sqrt(2 / 100)


def test_asymmetric_cqr_coverage() -> None:
    # n=19, alpha=0.1: k' = ceil(20 * 0.95) = 19 -> (38 - 20) / 20
    assert laws.asymmetric_cqr_coverage(19, 0.1) == Fraction(18, 20)
    # n=10, alpha=0.1: k' = ceil(11 * 0.95) = 11 > 10 -> trivial
    assert laws.asymmetric_cqr_coverage(10, 0.1) == 1


def test_discrete_coverage_matches_simulation() -> None:
    rng = np.random.default_rng(0)
    pmf = np.array([0.2, 0.3, 0.1, 0.25, 0.15])
    n, alpha, reps = 9, 0.2, 40_000
    exact = laws.discrete_split_coverage(n, alpha, pmf)
    k = laws.split_index(n, alpha)
    cal = rng.choice(5, size=(reps, n), p=pmf)
    test = rng.choice(5, size=reps, p=pmf)
    q = np.sort(cal, axis=1)[:, k - 1]
    sim = float(np.mean(test <= q))
    assert abs(sim - exact) < 4 * math.sqrt(exact * (1 - exact) / reps)
    # Ties can only add coverage relative to the continuous case.
    assert exact >= float(laws.marginal_coverage(n, alpha))


def test_discrete_count_law_reduces_to_coverage() -> None:
    pmf = np.array([0.5, 0.25, 0.25])
    law = laws.discrete_count_law(9, 0.2, 20, pmf)
    assert law.pmf is not None and law.pmf.sum() == pytest.approx(1.0)
    assert law.mean / 20 == pytest.approx(laws.discrete_split_coverage(9, 0.2, pmf))


def test_split_count_law_matches_simulation() -> None:
    """A correct split conformal implementation reproduces BetaBinomial(m, k, n+1-k)."""
    rng = np.random.default_rng(1)
    n, alpha, m, reps = 19, 0.1, 25, 20_000
    law = laws.split_count_law(n, alpha, m)
    k = laws.split_index(n, alpha)
    cal = np.sort(rng.normal(size=(reps, n)), axis=1)[:, k - 1]
    counts = np.sum(rng.normal(size=(reps, m)) <= cal[:, None], axis=1)
    assert law.pmf is not None
    observed = np.bincount(counts, minlength=m + 1) / reps
    # Total variation distance between empirical and exact pmf is small.
    assert 0.5 * np.abs(observed - law.pmf).sum() < 0.03
    assert counts.mean() == pytest.approx(law.mean, abs=4 * math.sqrt(law.variance / reps))


def test_cv_plus_bound_proven_for_all_valid_folds() -> None:
    for n, k in ((20, 5), (1000, 10), (19, 5), (999, 10), (3, 2), (15, 10)):
        assert laws.cv_plus_bound_proven(n, k)
    for n, k in ((5, 1), (5, 6), (0, 2)):
        assert not laws.cv_plus_bound_proven(n, k)


@pytest.mark.parametrize(
    ("n", "k_folds", "alpha", "expected"),
    [
        # ell = floor((n+1)*alpha) == 0 -> trivial (-inf, +inf) interval, coverage = 1
        (5, 2, "0.1", Fraction(1)),
        (9, 5, "0.05", Fraction(1)),
        # Large-fold tournament wins (r = K - 1): (r+1) folds of size ceil(n/K)
        # n=19, K=5, a=0.1 -> q=3, r=4, m+=4, ell=2 -> 1 - (2*1 + 4)/(5*4) = 14/20 = 7/10
        (19, 5, "0.1", Fraction(7, 10)),
        # n=99, K=10, a=0.1 -> q=9, r=9, m+=10, ell=10 -> 1 - (2*9 + 10)/(10*10) = 72/100 = 18/25
        (99, 10, "0.1", Fraction(18, 25)),
        # Small-fold tournament wins (r small): (K-r+1) folds of size floor(n/K)
        # n=21, K=5, a=0.1 -> q=4, r=1, m-=4, ell=2 -> 1 - (2*1 + 4)/(5*4) = 7/10
        (21, 5, "0.1", Fraction(7, 10)),
        # n=23, K=10, a=0.1 -> q=2, r=3, m-=2, ell=2 -> 1 - (2*1 + 2)/(8*2) = 3/4
        (23, 10, "0.1", Fraction(3, 4)),
        # Fold-wise p-value averaging wins (large n, small K):
        # n=999, K=5, a=0.1 -> ell=100 -> 1 - 2*(100 + 4)/(999 + 5) = 796/1004 = 199/251
        (999, 5, "0.1", Fraction(199, 251)),
        # Middle split r = K/2: n=25, K=10, a=0.1 -> q=2, r=5, m+=3, ell=2
        # large folds: (2+3)/(6*3) = 5/18; small folds: (2+2)/(6*2) = 1/3 -> 1 - 5/18 = 13/18
        (25, 10, "0.1", Fraction(13, 18)),
    ],
)
def test_cv_plus_bound_unequal_folds_exact_values(
    n: int, k_folds: int, alpha: str, expected: Fraction
) -> None:
    assert n % k_folds != 0
    assert laws.cv_plus_bound(n, k_folds, alpha) == expected


def test_cv_plus_bound_unequal_folds_properties() -> None:
    # For every non-divisible (n, K), the proven bound is in [0, 1] and at least as tight
    # as the universal fold-averaging lower bound 1 - 2*alpha - 2*(1 - 1/K)/(n/K + 1).
    for n, k_folds in ((3, 2), (7, 3), (9, 5), (15, 10), (19, 5), (21, 5), (49, 10), (99, 7)):
        assert n % k_folds != 0
        for alpha in (Fraction(1, 20), Fraction(1, 10), Fraction(1, 5)):
            b = laws.cv_plus_bound(n, k_folds, alpha)
            part_a = 1 - 2 * alpha - 2 * (1 - Fraction(1, k_folds)) / (Fraction(n, k_folds) + 1)
            assert Fraction(0) <= b <= Fraction(1)
            assert b >= part_a


def test_cv_plus_unequal_fold_tournament_bound_combinatorial() -> None:
    # Directly verify the deterministic strange-point count bound on random cross-fold
    # tournaments for non-divisible (n, K) = (7, 3) (folds of sizes 3, 2, 2) and alpha = 0.25.
    rng = np.random.default_rng(7)
    n, k_folds, alpha = 7, 3, Fraction(1, 4)
    q, r = divmod(n, k_folds)  # q=2, r=1 -> sizes [3, 2, 2]
    k_star = laws.split_index(n, alpha)  # ceil(8 * 0.75) = 6
    bound = laws.cv_plus_bound(n, k_folds, alpha)
    # Test both augmentations: adding a fold of size m+=3 (r+1=2 folds) or m-=2 (K-r+1=3 folds).
    for extra_size, same_fold_count in ((q + 1, r + 1), (q, k_folds - r + 1)):
        fold_sizes = [q + 1] * r + [q] * (k_folds - r) + [extra_size]
        total = sum(fold_sizes)
        fold_of = np.repeat(np.arange(len(fold_sizes)), fold_sizes)
        same_size_mask = np.array([fold_sizes[f] == extra_size for f in fold_of])
        assert int(same_size_mask.sum()) == same_fold_count * extra_size
        max_frac = 0.0
        for _ in range(300):
            # Random skew-symmetric tournament between distinct folds (0 within same fold).
            mat = np.zeros((total, total), dtype=int)
            for i in range(total):
                for j in range(i + 1, total):
                    if fold_of[i] != fold_of[j]:
                        if rng.random() < 0.5:
                            mat[i, j] = 1
                        else:
                            mat[j, i] = 1
            strange = mat.sum(axis=1) >= k_star
            frac = float(strange[same_size_mask].mean())
            max_frac = max(max_frac, frac)
        # Coverage >= bound means miscoverage <= 1 - bound; the min across augmentations is <=
        # each individual augmentation's bound, so the sharper augmentation beats 1 - max_frac.
        assert max_frac <= (2 * (n - k_star) + extra_size) / (same_fold_count * extra_size) + 1e-12
    assert bound == Fraction(1, 3)


def test_cv_plus_unequal_folds_empirical_coverage() -> None:
    from sklearn.linear_model import Ridge

    rng = np.random.default_rng(11)
    for n, k_folds in ((9, 5), (19, 5), (21, 5)):
        alpha = Fraction(1, 10)
        bound = float(laws.cv_plus_bound(n, k_folds, alpha))
        covered = 0
        reps = 120
        for _ in range(reps):
            x = rng.normal(size=(n + 1, 2))
            y = 1.5 * x[:, 0] - 0.5 * x[:, 1] + rng.normal(scale=0.5, size=n + 1)
            folds = reference.kfold_indices(n, k_folds, rng)
            iv = reference.cv_plus(
                x[:n], y[:n], x[n:], alpha, lambda: Ridge(alpha=1.0), folds=folds
            )
            covered += int(iv[0, 0] <= y[n] <= iv[0, 1])
        assert covered / reps >= bound - 0.05


def _tv(counts: np.ndarray, pmf: np.ndarray) -> float:
    observed = np.bincount(counts, minlength=len(pmf)) / len(counts)
    return 0.5 * float(np.abs(observed - pmf).sum())


def test_discrete_count_law_matches_simulation() -> None:
    """The full pmf of the tied-score law, not only its mean (it feeds the GOF test)."""
    from scipy import stats

    rng = np.random.default_rng(2)
    pmf = np.array([0.2, 0.3, 0.1, 0.25, 0.15])
    n, alpha, m, reps = 9, 0.2, 20, 40_000
    law = laws.discrete_count_law(n, alpha, m, pmf)
    k = laws.split_index(n, alpha)
    q = np.sort(rng.choice(5, size=(reps, n), p=pmf), axis=1)[:, k - 1]
    counts = np.sum(rng.choice(5, size=(reps, m), p=pmf) <= q[:, None], axis=1)
    assert law.pmf is not None
    assert _tv(counts, law.pmf) < 0.02
    # The check has power: a law with the right mean but the wrong shape fails it.
    wrong = stats.binom.pmf(np.arange(m + 1), m, law.mean / m)
    assert _tv(counts, wrong) > 0.1


def test_class_conditional_law_matches_simulation() -> None:
    """Sum over classes of independent per-class split conformal counts."""
    from scipy import stats

    from conformcheck.study import _class_conditional_law

    rng = np.random.default_rng(3)
    n, alpha, m, n_classes, reps = 19, Fraction(1, 10), 100, 4, 40_000
    cl = _class_conditional_law(n, alpha, m, n_classes)
    k, m_y = laws.split_index(n, alpha), m // n_classes
    counts = np.zeros(reps, dtype=int)
    for c in range(n_classes):  # a different continuous score distribution per class
        scale = 1.0 + c
        q = np.sort(rng.normal(scale=scale, size=(reps, n)), axis=1)[:, k - 1]
        counts += np.sum(rng.normal(scale=scale, size=(reps, m_y)) <= q[:, None], axis=1)
    assert cl.pmf is not None and cl.m == m
    assert _tv(counts, cl.pmf) < 0.03
    assert counts.mean() == pytest.approx(cl.mean, abs=4 * math.sqrt(cl.variance / reps))
    # Power: the marginal law on all m points has the same mean but a wider spread.
    wrong = stats.betabinom.pmf(np.arange(m + 1), m, k, n + 1 - k)
    assert _tv(counts, wrong) > 0.1


def test_input_validation_in_laws() -> None:
    for bad_n in (-1, -2, True, 2.5):
        with pytest.raises(ValueError, match="non-negative integer"):
            laws.marginal_bounds(bad_n, 0.1)  # type: ignore[arg-type]
    for bad_m in (-1, True, 1.5):
        with pytest.raises(ValueError, match="non-negative integer"):
            laws.split_count_law(9, 0.1, bad_m)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="non-negative integer"):
            laws.discrete_count_law(9, 0.1, bad_m, np.array([0.5, 0.5]))  # type: ignore[arg-type]
    for bad_pmf in (np.array([]), np.array([-0.1, 1.1]), np.array([0.3, 0.3])):
        with pytest.raises(ValueError, match="pmf"):
            laws.discrete_count_law(9, 0.1, 10, bad_pmf)
