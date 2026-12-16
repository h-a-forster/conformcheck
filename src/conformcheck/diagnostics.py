"""Deterministic checks that need no hypothesis test (docs/DESIGN.md, section 3.3).

* :func:`rank_range`: the order statistic a library used, read off its threshold. For a
  threshold ``q`` and calibration scores ``s`` the result is the range
  ``[#{s < q - tol} + 1, #{s <= q + tol}]``. A correct split method has ``k`` in that
  range. When the range is empty (``k_lo = k_hi + 1``) the threshold lies strictly
  between two order statistics: the library interpolates.
* :func:`regression_ranks`: per method, how the threshold is read off the returned
  intervals and which calibration scores it is compared with (split absolute residual,
  symmetric and asymmetric CQR, jackknife+ / CV+ with the constant model).
* :func:`bracket_rank`: for LAC-type scores (LAC, crepes hinge, Mondrian LAC per class)
  the largest included and smallest excluded test score bracket the threshold, which
  gives a range for the order statistic. Over many test labels and repetitions this
  detects a one-step error at any ``n`` (rank recovery for classification).
* :func:`is_trivial`: when ``k > n`` every interval must be infinite and every set full.
* :func:`compare_to_reference`: maximum endpoint difference or set disagreement rate.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

REL_TOL = 1e-6  # relative to the magnitude of the values a threshold was computed from
# A float32 library (TorchCP) returns endpoints rounded to about 6e-8 relative to their
# own magnitude, so a threshold read off as ``endpoint - prediction`` carries an error of
# that order times ``|endpoint|``, not times ``|q|``. ``scale`` passes that magnitude.


@dataclass(frozen=True)
class RankRange:
    """Range of order statistics consistent with a threshold."""

    k_lo: int
    k_hi: int
    spread: float = 0.0  # max - min of the per-test-point threshold estimates

    @property
    def interpolated(self) -> bool:
        return self.k_lo > self.k_hi

    def offset(self, k: int) -> float:
        """0 when ``k`` is consistent; ``-j`` when the threshold is ``j`` order statistics
        too low (under-coverage) and ``+j`` when too high (over-coverage). An interpolated
        threshold strictly between ``s_(j)`` and ``s_(j+1)`` has offset ``j + 0.5 - k``."""
        if self.interpolated:
            return self.k_hi + 0.5 - k
        if k < self.k_lo:
            return self.k_lo - k
        if k > self.k_hi:
            return self.k_hi - k
        return 0


def rank_range(
    scores: NDArray[np.float64], q: float, rel_tol: float = REL_TOL, scale: float = 1.0
) -> RankRange:
    """Order statistics ``j`` with ``s_(j)`` equal to ``q`` within tolerance (see module doc).

    The tolerance is ``rel_tol * max(1, |q|, scale)``. ``q = +inf`` maps to ``n + 1``
    (trivial set) and ``q = -inf`` to ``0``.
    """
    s = np.asarray(scores, dtype=float)
    n = s.size
    if math.isinf(q):
        j = n + 1 if q > 0 else 0
        return RankRange(j, j)
    if math.isnan(q):
        return RankRange(0, -1)
    tol = rel_tol * max(1.0, abs(q), scale)
    k_lo = int(np.sum(s < q - tol)) + 1
    k_hi = int(np.sum(s <= q + tol))
    return RankRange(k_lo, k_hi)


def _threshold(estimates: NDArray[np.float64]) -> tuple[float, float]:
    e = np.asarray(estimates, dtype=float)
    if np.all(np.isposinf(e)):
        return math.inf, 0.0
    if np.all(np.isneginf(e)):
        return -math.inf, 0.0
    finite = e[np.isfinite(e)]
    if finite.size != e.size:
        return math.nan, math.inf
    return float(np.median(finite)), float(finite.max() - finite.min())


def _with_spread(r: RankRange, spread: float) -> RankRange:
    return RankRange(r.k_lo, r.k_hi, spread)


def _scale(*arrays: NDArray[np.float64]) -> float:
    """Largest finite magnitude among the values a threshold was computed from."""
    m = 1.0
    for a in arrays:
        v = np.abs(np.asarray(a, dtype=float))
        v = v[np.isfinite(v)]
        if v.size:
            m = max(m, float(v.max()))
    return m


def regression_ranks(
    method: str,
    variant: str,
    intervals: NDArray[np.float64],
    y_cal: NDArray[np.float64],
    pred_cal: NDArray[np.float64] | None = None,
    pred_test: NDArray[np.float64] | None = None,
    q_cal: tuple[NDArray[np.float64], NDArray[np.float64]] | None = None,
    q_test: tuple[NDArray[np.float64], NDArray[np.float64]] | None = None,
) -> list[RankRange] | None:
    """Rank recovery for one repetition and alpha; None when the method has none.

    * ``split_abs``: ``q = f(x) - lo`` and ``q = hi - f(x)`` (one range per endpoint);
      scores ``|y - f(x)|``.
    * ``cqr`` symmetric: ``q = q_lo(x) - lo`` (and ``hi - q_hi(x)``); scores
      ``max(q_lo - y, y - q_hi)``. Asymmetric: the two sides separately, scores
      ``q_lo - y`` and ``y - q_hi``. Two ranges (lower, upper endpoint) are returned.
    * ``jackknife_plus`` / ``cv_plus`` with the constant model: ``q = -lo`` and
      ``q = hi``; scores ``|y|`` (pass ``pred_cal`` and ``pred_test`` = zeros).
    """
    iv = np.asarray(intervals, dtype=float)
    lo, hi = iv[:, 0], iv[:, 1]
    y = np.asarray(y_cal, dtype=float)
    if method in ("split_abs", "jackknife_plus", "cv_plus") or (
        method == "ts_split" and variant.startswith("naive_sym")
    ):
        if pred_cal is None or pred_test is None:
            return None
        pt = np.asarray(pred_test, dtype=float)
        scores = np.abs(y - np.asarray(pred_cal, dtype=float))
        with np.errstate(invalid="ignore"):
            q_lo, s_lo = _threshold(pt - lo)
            q_hi, s_hi = _threshold(hi - pt)
        # each endpoint separately: an asymmetric off-by-one shows up on one side only
        sc = _scale(lo, hi, pt, y)
        return [
            _with_spread(rank_range(scores, q_lo, scale=sc), s_lo),
            _with_spread(rank_range(scores, q_hi, scale=sc), s_hi),
        ]
    if method == "cqr":
        if q_cal is None or q_test is None:
            return None
        lo_c, hi_c = q_cal
        lo_t, hi_t = q_test
        with np.errstate(invalid="ignore"):
            q_lo, s_lo = _threshold(lo_t - lo)
            q_hi, s_hi = _threshold(hi - hi_t)
        sc = _scale(lo, hi, lo_t, hi_t, lo_c, hi_c, y)
        if variant == "asymmetric":
            return [
                _with_spread(rank_range(lo_c - y, q_lo, scale=sc), s_lo),
                _with_spread(rank_range(y - hi_c, q_hi, scale=sc), s_hi),
            ]
        scores = np.maximum(lo_c - y, y - hi_c)
        return [
            _with_spread(rank_range(scores, q_lo, scale=sc), s_lo),
            _with_spread(rank_range(scores, q_hi, scale=sc), s_hi),
        ]
    return None


def bracket_rank(
    cal_scores: NDArray[np.float64],
    test_scores: NDArray[np.float64],
    sets: NDArray[np.bool_],
) -> RankRange | None:
    """Range of order statistics consistent with a set-valued output (LAC-type scores).

    A threshold set is ``{y : score_y <= q}``, so ``a <= q < b`` with ``a`` the largest
    included and ``b`` the smallest excluded test score. A method that uses ``s_(j)`` is
    consistent when ``a <= s_(j) < b``, i.e. ``#{s < a} + 1 <= j <= #{s < b}``; both
    ends are widened by the tolerance (float32 libraries). ``j = 0`` (nothing included)
    and ``j = n + 1`` (everything included) are the infinite thresholds.

    Returns None when there are no test scores. When the sets are not threshold sets of
    these scores (``a > b`` beyond the tolerance, e.g. a randomized rule) the returned
    range is empty (``k_lo > k_hi``); callers must not read an offset from it.
    """
    ts = np.asarray(test_scores, dtype=float)
    st = np.asarray(sets, dtype=bool)
    s = np.asarray(cal_scores, dtype=float)
    inc = ts[st]
    exc = ts[~st]
    if inc.size == 0 and exc.size == 0:
        return None
    a = float(inc.max()) if inc.size else -math.inf
    b = float(exc.min()) if exc.size else math.inf
    if math.isfinite(a):
        tol_a = REL_TOL * max(1.0, abs(a))
        k_lo = int(np.sum(s < a - tol_a)) + 1
    else:
        k_lo = 0
    if math.isfinite(b):
        tol_b = REL_TOL * max(1.0, abs(b))
        k_hi = int(np.sum(s < b + tol_b))
        if math.isfinite(a) and a > b + max(tol_a, tol_b):
            return RankRange(1, 0)  # not a threshold set of these scores
    else:
        k_hi = s.size + 1
    return RankRange(k_lo, k_hi)


def worst_offset(offsets: list[float] | list[int]) -> float:
    """Most severe order-statistic offset among endpoints or classes.

    Any negative offset (under-coverage) outranks non-negative offsets; within the same
    sign, the largest magnitude wins.
    """
    return max(offsets, key=lambda o: (o < 0, abs(o)))


def bracket_offset(br: RankRange, k: int) -> int | None:
    """Order-statistic offset of a bracket (see :meth:`RankRange.offset`); None when the
    sets are not threshold sets (empty range)."""
    if br.interpolated:
        return None
    if br.k_lo <= k <= br.k_hi:
        return 0
    return br.k_lo - k if k < br.k_lo else br.k_hi - k


def is_trivial(intervals: NDArray[np.float64] | None, sets: NDArray[np.bool_] | None) -> bool:
    """True when every interval is ``(-inf, inf)`` or every set holds all labels."""
    if intervals is not None:
        iv = np.asarray(intervals, dtype=float)
        return bool(np.all(np.isneginf(iv[:, 0])) and np.all(np.isposinf(iv[:, 1])))
    if sets is not None:
        return bool(np.all(np.asarray(sets, dtype=bool)))
    return False


def compare_to_reference(out: NDArray | None, ref: NDArray | None, kind: str) -> float | None:
    """Max absolute endpoint difference (intervals) or set disagreement rate (sets)."""
    if out is None or ref is None:
        return None
    a = np.asarray(out)
    b = np.asarray(ref)
    if a.shape != b.shape:
        return math.inf
    if kind == "intervals":
        a = a.astype(float)
        b = b.astype(float)
        same_inf = np.isinf(a) & np.isinf(b) & (np.sign(a) == np.sign(b))
        with np.errstate(invalid="ignore"):
            diff = np.where(same_inf, 0.0, np.abs(a - b))
        return float(np.max(np.where(np.isnan(diff), np.inf, diff))) if diff.size else 0.0
    return float(np.mean(a.astype(bool) != b.astype(bool)))
