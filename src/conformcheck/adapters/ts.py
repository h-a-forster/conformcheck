"""Study-runner adapters for time-series conformal wrappers (statsforecast, sktime, darts).

Each adapter wraps the public-API residual-offset functions in :mod:`conformcheck.tswrappers`
so time-series conformal predictors run through the standard study runner, checkpointing,
diagnostics, report and batch-invariance pipeline on ``[grids.ts]`` studies.

None of these libraries are core or ``--all-extras`` dependencies; importing this module
never imports them.
"""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from functools import partial
from typing import Any

import numpy as np

from conformcheck import tswrappers
from conformcheck.adapters._common import LibraryAdapter, all_guarded, guarded
from conformcheck.adapters.base import AlphaOutput, MethodSpec, RegressionInput


class _TSAdapter(LibraryAdapter):
    """Base adapter for time-series conformal wrappers evaluated on fixed-model residuals."""

    def _offsets(
        self, residuals: np.ndarray, alphas: Sequence[Fraction]
    ) -> dict[Fraction, tswrappers.Interval]:  # pragma: no cover
        raise NotImplementedError

    def run(self, data: RegressionInput) -> dict[Fraction, AlphaOutput]:  # type: ignore[override]
        self.setup()
        model: Any = data.model
        r = np.asarray(data.y_cal - model.predict(data.x_cal), dtype=float)
        p = np.asarray(model.predict(data.x_test), dtype=float)
        alphas = list(data.alphas)

        def call_all() -> dict[Fraction, AlphaOutput]:
            offs = self._offsets(r, alphas)
            return {
                a: AlphaOutput(intervals=np.column_stack([p + offs[a][0], p + offs[a][1]]))
                for a in alphas
            }

        batch_out = all_guarded(call_all, data)
        if len(alphas) <= 1 or all(o.status == "ok" for o in batch_out.values()):
            return batch_out

        # If a multi-alpha call fails (for example on an edge alpha with k > n), retry
        # per alpha so feasible levels in the same repetition are still evaluated.
        def one(alpha: Fraction) -> AlphaOutput:
            lo, hi = self._offsets(r, (alpha,))[alpha]
            return AlphaOutput(intervals=np.column_stack([p + lo, p + hi]))

        return {a: guarded(partial(one, a), data, a) for a in alphas}


class StatsForecastAdapter(_TSAdapter):
    """StatsForecast ``SklearnModel(DummyRegressor(0))`` with ``ConformalIntervals``."""

    module = "statsforecast"
    dist = "statsforecast"

    def __init__(self, method: str) -> None:
        self.method = method
        self.spec = MethodSpec("statsforecast", "ts_split", method, "regression", law="split")

    def _offsets(
        self, residuals: np.ndarray, alphas: Sequence[Fraction]
    ) -> dict[Fraction, tswrappers.Interval]:
        return tswrappers.statsforecast_offsets(residuals, self.method, alphas)


class SktimeAdapter(_TSAdapter):
    """sktime ``ConformalIntervals(ForecastKnownValues(zeros))``."""

    module = "sktime"
    dist = "sktime"

    def __init__(self, method: str) -> None:
        self.method = method
        self.spec = MethodSpec("sktime", "ts_split", method, "regression", law="split")

    def _offsets(
        self, residuals: np.ndarray, alphas: Sequence[Fraction]
    ) -> dict[Fraction, tswrappers.Interval]:
        return tswrappers.sktime_offsets(residuals, self.method, alphas)


class DartsAdapter(_TSAdapter):
    """Darts ``ConformalNaiveModel`` with symmetric quantiles on a fixed 0 forecaster."""

    module = "darts"
    dist = "darts"

    def __init__(self, cal_length: bool) -> None:
        self.cal_length = cal_length
        variant = "naive_sym_cal_length" if cal_length else "naive_sym_all"
        self.spec = MethodSpec("darts", "ts_split", variant, "regression", law="split")

    def _offsets(
        self, residuals: np.ndarray, alphas: Sequence[Fraction]
    ) -> dict[Fraction, tswrappers.Interval]:
        return tswrappers.darts_offsets(residuals, self.cal_length, alphas)


def adapters() -> list[LibraryAdapter]:
    return [
        StatsForecastAdapter("conformal_distribution"),
        StatsForecastAdapter("conformal_error"),
        SktimeAdapter("conformal"),
        SktimeAdapter("conformal_bonferroni"),
        SktimeAdapter("empirical"),
        SktimeAdapter("empirical_residual"),
        DartsAdapter(True),
        DartsAdapter(False),
    ]
