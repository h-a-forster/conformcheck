"""Public testing API (milestone M7) and deterministic diagnostics."""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest

from conformcheck import diagnostics, reference
from conformcheck.testing import check_split_classifier, check_split_regressor


def good_split(x_cal, y_cal, x_test, alpha, model):  # type: ignore[no-untyped-def]
    return reference.split_abs(
        y_cal, model.predict(x_cal), model.predict(x_test), Fraction(repr(alpha))
    )


def off_by_one(x_cal, y_cal, x_test, alpha, model):  # type: ignore[no-untyped-def]
    return reference.split_abs(
        y_cal, model.predict(x_cal), model.predict(x_test), Fraction(repr(alpha)), "k_minus_1"
    )


def test_check_split_regressor_reference_passes() -> None:
    rep = check_split_regressor(good_split, n=(9, 19), alpha=(0.1, 0.2), reps=60, test_points=50)
    rep.assert_valid()
    assert rep.ok and len(rep.cells) == 4


def test_check_split_regressor_mutant_fails_readably() -> None:
    rep = check_split_regressor(off_by_one, n=19, alpha=0.1, reps=30, test_points=50)
    with pytest.raises(AssertionError) as exc:
        rep.assert_valid()
    msg = str(exc.value)
    assert "1 of 1 conformance cells failed" in msg
    assert "FAIL" in msg and "order statistic -1" in msg


def test_check_split_regressor_trivial_cell() -> None:
    rep = check_split_regressor(off_by_one, n=5, alpha=0.1, reps=5, test_points=20)
    assert rep.cells[0].status == "FAIL"  # k = 6 > n requires an infinite interval
    rep = check_split_regressor(good_split, n=5, alpha=0.1, reps=5, test_points=20)
    assert rep.ok


def test_check_split_classifier() -> None:
    def lac(x_cal, y_cal, x_test, alpha, model):  # type: ignore[no-untyped-def]
        return reference.lac(
            model.predict_proba(x_cal), y_cal, model.predict_proba(x_test), Fraction(repr(alpha))
        )

    def lac_kp1(x_cal, y_cal, x_test, alpha, model):  # type: ignore[no-untyped-def]
        return reference.lac(
            model.predict_proba(x_cal),
            y_cal,
            model.predict_proba(x_test),
            Fraction(repr(alpha)),
            "k_plus_1",
        )

    check_split_classifier(lac, n=19, alpha=0.1, reps=150, test_points=100).assert_valid()
    rep = check_split_classifier(lac_kp1, n=9, alpha=0.2, reps=150, test_points=100)
    assert rep.cells[0].status == "CONSERVATIVE"
    rep.assert_valid(allow_conservative=True)
    with pytest.raises(AssertionError):
        rep.assert_valid()


def test_shape_errors() -> None:
    with pytest.raises(ValueError):
        check_split_regressor(lambda *a: np.zeros((3, 2)), n=9, alpha=0.1, reps=1)


def test_plugin_settings_drive_defaults(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        """
        from conformcheck.pytest_plugin import current_settings
        def test_it(conformcheck_settings):
            assert conformcheck_settings.reps == 7
            assert current_settings().seed == 3
        """
    )
    res = pytester.runpytest("--conformcheck-reps", "7", "--conformcheck-seed", "3")
    res.assert_outcomes(passed=1)


# --- diagnostics ------------------------------------------------------------------------


def test_rank_range() -> None:
    s = np.array([0.1, 0.5, 0.2, 0.9])
    assert diagnostics.rank_range(s, 0.5) == diagnostics.RankRange(3, 3)
    r = diagnostics.rank_range(s, 0.3)
    assert r.interpolated and r.offset(3) == -0.5 and r.offset(2) == 0.5
    assert diagnostics.rank_range(s, math.inf) == diagnostics.RankRange(5, 5)
    tied = diagnostics.rank_range(np.array([1.0, 1.0, 2.0]), 1.0)
    assert (tied.k_lo, tied.k_hi) == (1, 2) and tied.offset(2) == 0 and tied.offset(3) == -1
    assert diagnostics.RankRange(4, 4).offset(3) == 1


def test_regression_ranks_cqr_and_bracket() -> None:
    y = np.array([0.0, 1.0, -2.0, 3.0])
    lo_c, hi_c = np.full(4, -1.0), np.full(4, 1.0)
    iv = reference.cqr(lo_c, hi_c, y, np.array([0.0]), np.array([1.0]), Fraction(1, 5))
    r = diagnostics.regression_ranks(
        "cqr", "symmetric", iv, y, q_cal=(lo_c, hi_c), q_test=(np.array([0.0]), np.array([1.0]))
    )
    assert r is not None and all(x.offset(4) == 0 for x in r)
    assert diagnostics.regression_ranks("lac", "", iv, y) is None
    cal = np.array([0.1, 0.2, 0.3, 0.4])
    br = diagnostics.bracket_rank(cal, np.array([[0.15, 0.35]]), np.array([[True, False]]))
    # 0.15 included and 0.35 excluded: the threshold is s_(2) = 0.2 or s_(3) = 0.3
    assert br == diagnostics.RankRange(2, 3)
    assert diagnostics.bracket_offset(br, 1) == 1 and diagnostics.bracket_offset(br, 4) == -1


def test_bracket_rank_detects_both_directions() -> None:
    cal = np.array([0.1, 0.2, 0.3, 0.4, 0.5])
    test = np.array([0.05, 0.15, 0.25, 0.35, 0.45, 0.55])
    for j in range(1, 6):  # threshold at s_(j): every test score <= s_(j) is included
        br = diagnostics.bracket_rank(cal, test, test <= cal[j - 1])
        assert br is not None and diagnostics.bracket_offset(br, j) == 0
        if j > 1:
            assert diagnostics.bracket_offset(br, j - 1) == 1  # library used k + 1
        if j < 5:
            assert diagnostics.bracket_offset(br, j + 1) == -1  # library used k - 1
    full = diagnostics.bracket_rank(cal, test, np.ones(6, bool))
    assert full == diagnostics.RankRange(6, 6)  # everything included: q >= 0.55
    empty = diagnostics.bracket_rank(cal, test, np.zeros(6, bool))
    assert empty == diagnostics.RankRange(0, 0)  # nothing included: q < 0.05
    mixed = diagnostics.bracket_rank(cal, test, np.array([1, 0, 1, 0, 0, 0], bool))
    assert mixed is not None and diagnostics.bracket_offset(mixed, 2) is None


def test_is_trivial_and_compare() -> None:
    assert diagnostics.is_trivial(np.array([[-np.inf, np.inf]]), None)
    assert not diagnostics.is_trivial(np.array([[-1.0, np.inf]]), None)
    assert diagnostics.is_trivial(None, np.ones((2, 3), bool))
    a = np.array([[0.0, 1.0], [-np.inf, np.inf]])
    assert diagnostics.compare_to_reference(a, a + 0.0, "intervals") == 0.0
    assert (
        diagnostics.compare_to_reference(np.ones((2, 2), bool), np.eye(2, dtype=bool), "sets")
        == 0.5
    )


def normalized_split(x_cal, y_cal, x_test, alpha, model):  # type: ignore[no-untyped-def]
    """A valid split method with the normalised score |y - f(x)| / (1 + |x0|)."""
    sig_cal = 1.0 + np.abs(x_cal[:, 0])
    sig_test = 1.0 + np.abs(x_test[:, 0])
    scores = np.sort(np.abs(y_cal - model.predict(x_cal)) / sig_cal)
    n = len(scores)
    k = math.ceil((n + 1) * (1 - Fraction(repr(alpha))))
    q = math.inf if k > n else scores[k - 1]
    f = model.predict(x_test)
    return np.column_stack([f - q * sig_test, f + q * sig_test])


def test_check_split_regressor_other_score_is_not_a_false_positive() -> None:
    # Rank recovery must not assume the absolute-residual score; a correct
    # normalised-residual method must not be marked FAIL.
    auto = check_split_regressor(normalized_split, n=(19, 99), alpha=0.1, reps=50, test_points=100)
    assert auto.ok, auto.summary()
    assert all(c.rank_skipped == 50 and not c.rank_offsets for c in auto.cells)
    other = check_split_regressor(
        normalized_split, n=19, alpha=0.1, reps=20, test_points=50, score="other"
    )
    assert other.ok and not other.cells[0].rank_offsets
    forced = check_split_regressor(
        normalized_split, n=19, alpha=0.1, reps=20, test_points=50, score="abs"
    )
    assert not forced.ok  # forcing the wrong score is the caller's choice
    # the absolute-residual reference still gets rank recovery under "auto"
    ref = check_split_regressor(good_split, n=19, alpha=0.1, reps=10, test_points=50)
    assert ref.cells[0].rank_offsets == {0: 10} and ref.cells[0].rank_skipped == 0
    with pytest.raises(ValueError, match="score"):
        check_split_regressor(good_split, n=19, alpha=0.1, reps=2, score="bogus")  # type: ignore[arg-type]


def test_finish_labels_gof_only_rejections_law_mismatch() -> None:
    from conformcheck.testing import CheckCell, _finish

    def cell(p_mean: float, p_gof: float, coverage: float) -> CheckCell:
        c = CheckCell(19, Fraction(1, 10), 18, coverage, 0.9, None)
        c.p_mean, c.p_gof = p_mean, p_gof
        c.p_value = min(1.0, 2 * min(p_mean, p_gof))
        return c

    cells = [cell(0.4, 1e-12, 0.901), cell(1e-12, 0.5, 0.85), cell(1e-12, 0.5, 0.95)]
    rep = _finish("x", cells, 10, 50, 0.05)
    assert [c.status for c in rep.cells] == ["LAW_MISMATCH", "FAIL", "CONSERVATIVE"]
    assert rep.failures(allow_conservative=True) == [rep.cells[0], rep.cells[1]]


def test_worst_offset_prioritizes_undercoverage_over_overcoverage() -> None:
    assert diagnostics.worst_offset([1, -1]) == -1
    assert diagnostics.worst_offset([2, -1]) == -1
    assert diagnostics.worst_offset([-1, -3, 5]) == -3
    assert diagnostics.worst_offset([0, 2, 1]) == 2

    def shifted_split(x_cal, y_cal, x_test, alpha, model):  # type: ignore[no-untyped-def]
        # Lower endpoint uses k + 1 (+1), upper endpoint uses k - 1 (-1): must be FAIL.
        s = np.sort(np.abs(y_cal - model.predict(x_cal)))
        n = len(s)
        k = math.ceil((n + 1) * (1 - Fraction(repr(alpha))))
        q_lo = s[min(k, n - 1)]
        q_hi = s[max(k - 2, 0)]
        p = model.predict(x_test)
        return np.column_stack([p - q_lo, p + q_hi])

    rep = check_split_regressor(shifted_split, n=19, alpha=0.1, reps=10, test_points=40)
    assert rep.cells[0].status == "FAIL"
    assert -1 in rep.cells[0].rank_offsets


def test_compare_to_reference_flags_nan_and_abs_form_rejects_mixed_infs() -> None:
    from conformcheck.testing import _abs_form

    a = np.array([[0.0, np.nan], [1.0, 2.0]])
    b = np.array([[0.0, 1.0], [1.0, 2.0]])
    assert diagnostics.compare_to_reference(a, b, "intervals") == math.inf
    assert diagnostics.compare_to_reference(np.full((2, 2), np.nan), b, "intervals") == math.inf
    mixed = np.array([[-np.inf, np.inf], [np.inf, np.inf]])
    assert not _abs_form(mixed, np.zeros(2))
