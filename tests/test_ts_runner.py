"""Time-series conformal wrappers (statsforecast, sktime, darts) as study-runner rows."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from conformcheck import diagnostics, laws, study, tswrappers
from conformcheck.adapters import TS_LIBRARIES, get_adapter, registry
from conformcheck.adapters.base import RegressionInput
from conformcheck.adapters.ts import DartsAdapter, SktimeAdapter, StatsForecastAdapter
from conformcheck.report import write_report
from conformcheck.runner import MissingLibraries, known_libraries, run_study

TS_TOML = """
name = "ts_tiny"
seed = 7
reps = 60
test_points = 60
workers = 1
fwer = 0.05
fdr = 0.05
alphas = ["0.1", "0.2"]
edge_alphas = true

[grids.ts]
n = [9, 19]
dgps = ["reg_gauss"]

[controls]
reference = true
mutants = ["k_minus_1", "k_plus_1"]
"""


def _exact_offsets(
    residuals: np.ndarray, alphas: Sequence[Fraction], *, offset: int = 0
) -> dict[Fraction, tuple[float, float]]:
    scores = np.sort(np.abs(residuals))
    n = len(scores)
    out: dict[Fraction, tuple[float, float]] = {}
    for a in alphas:
        k = laws.split_index(n, a) + offset
        q = float(np.inf) if k > n else float(scores[max(k, 1) - 1])
        out[a] = (-q, q)
    return out


def test_ts_adapters_registered_and_isolated_from_non_ts_studies() -> None:
    reg = registry()
    ts_keys = sorted(k for k, a in reg.items() if a.spec.library in TS_LIBRARIES)
    assert ts_keys == [
        "darts/ts_split/naive_sym_all",
        "darts/ts_split/naive_sym_cal_length",
        "sktime/ts_split/conformal",
        "sktime/ts_split/conformal_bonferroni",
        "sktime/ts_split/empirical",
        "sktime/ts_split/empirical_residual",
        "statsforecast/ts_split/conformal_distribution",
        "statsforecast/ts_split/conformal_error",
    ]
    assert set(TS_LIBRARIES) <= known_libraries()
    for key in ts_keys:
        ad = reg[key]
        assert ad.spec.method == "ts_split"
        assert ad.spec.task == "regression"
        assert ad.spec.law == "split"
        assert isinstance(ad.available(), bool)

    # Non-ts built-in studies must never enumerate ts adapters (preserving fingerprints and
    # avoiding MissingLibraries for optional time-series libraries).
    for name in ("smoke", "default", "full", "batch", "quick", "full-aps-raps"):
        units = study.enumerate_units(study.load_study(name))
        assert not any(u.method == "ts_split" for u in units), name


def test_ts_builtin_study_enumerates_ts_and_reference_controls_only() -> None:
    s = study.load_study("ts")
    units = study.enumerate_units(s)
    libs = {u.adapter.split("/", 1)[0] for u in units}
    assert libs == {"statsforecast", "sktime", "darts", "reference"}
    assert "reference/split_abs/default" in {u.adapter for u in units}
    assert "reference/split_abs/k_minus_1" in {u.adapter for u in units}
    assert "reference/split_abs/k_plus_1" in {u.adapter for u in units}
    # Restricting to one ts library keeps only that library plus reference controls.
    sf_units = study.enumerate_units(s, libraries={"statsforecast", "reference"})
    assert {u.adapter.split("/", 1)[0] for u in sf_units} == {"statsforecast", "reference"}


def test_ts_rank_recovery_applies_only_to_darts_symmetric() -> None:
    y_cal = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    pred_cal = np.zeros(5)
    pred_test = np.zeros(3)
    iv = np.column_stack([-np.full(3, 4.0), np.full(3, 4.0)])
    # darts symmetric rows use |y - f(x)| -> rank recovery returns exact k=4 on both ends.
    ranks = diagnostics.regression_ranks(
        "ts_split", "naive_sym_cal_length", iv, y_cal, pred_cal, pred_test
    )
    assert ranks is not None and len(ranks) == 2
    assert all(r.k_lo == 4 and r.k_hi == 4 for r in ranks)
    # statsforecast / sktime signed-residual rows skip rank recovery.
    assert (
        diagnostics.regression_ranks(
            "ts_split", "conformal_distribution", iv, y_cal, pred_cal, pred_test
        )
        is None
    )
    assert (
        diagnostics.regression_ranks("ts_split", "conformal", iv, y_cal, pred_cal, pred_test)
        is None
    )


def test_ts_adapter_falls_back_per_alpha_when_edge_alpha_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def flaky_offsets(
        r: np.ndarray, method: str, alphas: Sequence[Fraction]
    ) -> dict[Fraction, tuple[float, float]]:
        for a in alphas:
            if laws.requires_trivial_set(len(r), a):
                raise ValueError(f"alpha={a} too small for n={len(r)}")
        return _exact_offsets(r, alphas)

    monkeypatch.setattr(tswrappers, "statsforecast_offsets", flaky_offsets)
    ad = get_adapter("statsforecast/ts_split/conformal_error")
    from conformcheck.models import FixedRegressor

    rng = np.random.default_rng(0)
    x_cal = rng.normal(size=(5, 2))
    y_cal = rng.normal(size=5)
    x_test = rng.normal(size=(4, 2))
    feasible, infeasible = Fraction(1, 5), Fraction(1, 10)  # n=5: k=5 ok, k=6 > n
    inp = RegressionInput(x_cal, y_cal, x_test, [feasible, infeasible], FixedRegressor())
    outs = ad.run(inp)
    assert outs[feasible].status == "ok" and outs[feasible].intervals is not None
    assert outs[infeasible].status == "refused"
    assert "too small" in outs[infeasible].message


def test_ts_study_runner_and_report_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Stub availability and offset computers so the full study runner + report pipeline runs
    # offline without needing statsforecast/sktime/darts installed.
    monkeypatch.setattr(StatsForecastAdapter, "available", lambda self: True)
    monkeypatch.setattr(DartsAdapter, "available", lambda self: True)
    monkeypatch.setattr(SktimeAdapter, "available", lambda self: False)

    # statsforecast: conformal_distribution exact, conformal_error shifted by k - 1 (should FAIL)
    def fake_sf(
        r: np.ndarray, method: str, alphas: Sequence[Fraction]
    ) -> dict[Fraction, tuple[float, float]]:
        return _exact_offsets(r, alphas, offset=-1 if method == "conformal_error" else 0)

    # darts: naive_sym_cal_length exact (with rank recovery), naive_sym_all shifted by k + 1
    def fake_darts(
        r: np.ndarray, cal_length: bool, alphas: Sequence[Fraction]
    ) -> dict[Fraction, tuple[float, float]]:
        return _exact_offsets(r, alphas, offset=0 if cal_length else 1)

    monkeypatch.setattr(tswrappers, "statsforecast_offsets", fake_sf)
    monkeypatch.setattr(tswrappers, "darts_offsets", fake_darts)

    study_path = tmp_path / "ts_tiny.toml"
    study_path.write_text(TS_TOML, encoding="utf-8")
    s = study.load_study(study_path)

    # Without allow_missing, missing sktime is refused before anything runs.
    with pytest.raises(MissingLibraries, match="sktime"):
        run_study(s, tmp_path / "refused", workers=1, echo=None)

    out = tmp_path / "run"
    res = run_study(s, out, workers=1, allow_missing=True, echo=None)
    assert res["missing_libraries"] == ["sktime"]
    assert res["done"] == res["total"] and res["errors"] == 0

    payload = write_report(out)
    rows = {r["row"]: r for r in payload["rows"]}
    assert rows["statsforecast/ts_split/conformal_distribution"]["small_n_status"] == "PASS"
    assert rows["statsforecast/ts_split/conformal_error"]["small_n_status"] == "FAIL"
    assert rows["darts/ts_split/naive_sym_cal_length"]["small_n_status"] == "PASS"
    assert rows["darts/ts_split/naive_sym_all"]["small_n_status"] == "CONSERVATIVE"
    assert rows["reference/split_abs/default"]["small_n_status"] == "PASS"
    assert rows["reference/split_abs/k_minus_1"]["small_n_status"] == "FAIL"
    assert rows["reference/split_abs/k_plus_1"]["small_n_status"] == "CONSERVATIVE"
    assert "sktime" in payload["run"]["missing_libraries"]
