# conformcheck

[![CI](https://github.com/h-a-forster/conformcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/h-a-forster/conformcheck/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

**In plain English:** Conformal prediction is a popular wrapper around any machine-learning model that turns point predictions into prediction intervals or label sets with a mathematical guarantee: ask for 90% coverage, and the true answer should land inside the set at least 90% of the time—no matter what model or data distribution you use. Because that guarantee is exact even on small calibration sets, implementation bugs (off-by-one quantile indices, floating-point rounding, or batch-size quirks) can quietly break the promise without throwing an error.

`conformcheck` tests major Python conformal-prediction libraries against the exact finite-sample probability laws they are supposed to obey, and also ships as a pytest plugin for checking your own code:
- **18 of 37 library-method rows flagged:** Across MAPIE 1.6.0, crepes 0.9.1, puncc 0.9.3, and TorchCP 1.2.1 at `n <= 100`, nearly half of tested rows fail exact conformance—ranging from off-by-one order-statistic shifts and crashes to genuine under-coverage (e.g., MAPIE APS with `include_last_label=False` dropping to ~55%–79% at a 90% target).
- **Zero false alarms on exact controls:** Reference implementations pass **1,329 of 1,329** control cells with 0 Holm rejections, while deliberately broken mutants are caught deterministically.
- **Real upstream impact and broader audits:** The suite produced **7 upstream issues** across MAPIE, puncc, and statsforecast, and extends exact finite-sample checks to prediction-powered inference (`ppi_py` 0.2.3) and time-series conformal wrappers (`statsforecast`, `sktime`, `darts`).

<details>
<summary>Key terms (plain English)</summary>

- **Conformal prediction:** A distribution-free method that uses a held-out calibration set to turn any model's predictions into intervals (regression) or sets of candidate labels (classification) with a guaranteed coverage rate.
- **Finite-sample coverage:** The exact probability that the true outcome falls inside the predicted interval or set for a specific calibration size `n`, rather than only when `n` approaches infinity.
- **Order statistic (`k`-th score):** The `k`-th smallest calibration error score; choosing `k - 1` or `k + 1` by mistake shifts coverage systematically below or above the target.
- **Exchangeability:** The mild statistical assumption that calibration and test points can be reordered without changing their joint distribution (weaker than full independence, satisfied by random splits).
- **APS / RAPS / LAC:** Standard conformal classification methods that build prediction sets by including labels until cumulative predicted probability (or a regularized version of it) crosses a calibrated threshold.
- **Holm FWER control:** A multiple-testing correction that keeps the probability of making *any* false-positive flag across thousands of tested cells below 5%.

</details>

---

## Technical Overview

**Exact finite-sample coverage certification for Python conformal-prediction libraries.**

Split conformal prediction is unusually testable: for `n` exchangeable calibration points and
continuous scores, marginal coverage is **exactly** `k / (n + 1)` with
`k = ceil((n + 1)(1 - alpha))`, and the number of covered points among `m` test points
sharing one calibration set follows `BetaBinomial(m, k, n + 1 - k)` — regardless of the data
distribution or model.

`conformcheck` turns these exact distribution-free laws — together with deterministic order-statistic
recovery, exact FFT count tests, and batch-size invariance checks — into a conformance suite
and pytest plugin. Every finding ships with a standalone repro script that depends only on
numpy, scikit-learn, and the library under test.

### At a glance

- **Core study (37 library-method rows):** [MAPIE](https://github.com/scikit-learn-contrib/MAPIE) 1.6.0,
  [crepes](https://github.com/henrikbostrom/crepes) 0.9.1,
  [puncc](https://github.com/deel-ai/puncc) 0.9.3, and
  [TorchCP](https://github.com/ml-stat-Sustech/TorchCP) 1.2.1 (CPU) across split regression,
  CQR, jackknife+, CV+, LAC, APS, RAPS, and class-conditional sets.
- **Headline finding:** **18 of 37** library-method rows are flagged at `n <= 100`
  (`R = 200` draws × `m = 500` test points, 4,348 statistical cells, Holm FWER 0.05).
- **Validated oracle:** **0 of 1,329** non-PASS cells on exact reference controls
  (0 Holm rejections across 1,010 statistical cells); every split and LAC mutant is caught at
  `n = 999`–`1000` by deterministic rank recovery and bracketing.
- **Upstream impact:** **7 issues filed upstream**
  ([MAPIE #1020](https://github.com/scikit-learn-contrib/MAPIE/issues/1020),
  [#1021](https://github.com/scikit-learn-contrib/MAPIE/issues/1021),
  [#1067](https://github.com/scikit-learn-contrib/MAPIE/issues/1067),
  [#1068](https://github.com/scikit-learn-contrib/MAPIE/issues/1068);
  [puncc #100](https://github.com/deel-ai/puncc/issues/100),
  [#101](https://github.com/deel-ai/puncc/issues/101);
  [statsforecast #1349](https://github.com/Nixtla/statsforecast/issues/1349)), plus
  independent confirmation of [puncc #97](https://github.com/deel-ai/puncc/pull/97).
  See [docs/upstream.md](docs/upstream.md) for current statuses.
- **Extended audits:** exact finite-sample coverage of
  [prediction-powered inference (`ppi_py` 0.2.3)](#prediction-powered-inference-ppi_py) by
  4-cell multinomial enumeration, and [time-series conformal wrappers](#time-series-wrappers-statsforecast-sktime-darts)
  (`statsforecast`, `sktime`, `darts`).

---

## Default study results

The default study ran MAPIE 1.6.0, crepes 0.9.1, puncc 0.9.3, and TorchCP 1.2.1 across
1,412 units and 6,302 cells (3,889 library cells, 4,348 statistical cells). **18 of 37
library-method rows are flagged at `n <= 100`.**

Only one row in the default grid under-covers: **MAPIE APS with `include_last_label=False`**,
whose coverage tracks the classifier rather than `1 - alpha` (under-covering on both synthetic
models, over-covering on `digits`). The remaining flags are +1 order-statistic shifts from
floating-point rounding, a randomized RAPS set rule mismatched to its score, documented
conservatism of `include_last_label=True` (excused in the headline count), refusals of
feasible levels (`k <= n`), and crashes. Full tables, confidence intervals, and limitations
are in [REPORT.md](REPORT.md).

![Default study conformance matrix across all 37 library-method rows and oracle controls](docs/figures/conformance_matrix.png)

### Summary of findings (F1–F13)

Each finding has a standalone repro under
[docs/results/default/repros](docs/results/default/repros) that exits `1` while the issue
reproduces and `0` once fixed.

| ID | Library / method | Kind | Effect & upstream status |
|---|---|---|---|
| **F1** | MAPIE APS (`include_last_label=False`) | Model-dependent coverage (fails law) | At 90% target: ~0.55 (`cls_gauss`) and ~0.79 (`cls_gauss_inf`) under-coverage; ~0.97 on `digits`, every `n`. [MAPIE #1021](https://github.com/scikit-learn-contrib/MAPIE/issues/1021) |
| **F2** | crepes split regression | `k + 1` at integer `(n+1) alpha` for `alpha` in `{0.1, 0.2}` | Float rounding of `1 - 0.9` and `1 - 0.8`: 0.949 vs 0.900 at `n = 19`; rank +1 in 200/200 draws at `n = 999` (`alpha = 0.05` rounds the other way) |
| **F3** | crepes unsmoothed LAC & class-conditional | `k + 1` at the same boundaries | 0.947 vs 0.900 at `n = 19`; detected at `n = 999` by bracketing (`smoothed` passes everywhere) |
| **F4** | MAPIE split, LAC, APS, symmetric & asymmetric CQR | Refuses feasible levels (`OVER_REFUSED`) | Refuses `alpha` in `[1/(n+1), 1/n)` at every `n`; asymmetric CQR refuses `n < 2/alpha` even where `k' <= n`. [MAPIE #1067](https://github.com/scikit-learn-contrib/MAPIE/issues/1067) |
| **F5** | MAPIE CV+ (`K = 5, 10`) | Lower endpoint uses `k + 1` | `n = 999, alpha = 0.05`: lower 951 vs expected 950 in 200/200 draws (caught by rank recovery alone) |
| **F6** | puncc CV+ / jackknife+ | Crashes & `k + 1` at boundaries | Crashes on folds of size 1 (every jackknife+ cell) and at `alpha = 1/(n+1)`; `k + 1` at `n = 99, 999` |
| **F7** | MAPIE APS (all 3 settings) | Crashes on small calibration sets | Raises when a draw contains only 2 of 4 classes despite a prefit 4-class model (`n <= 10`). [MAPIE #1068](https://github.com/scikit-learn-contrib/MAPIE/issues/1068) |
| **F8** | TorchCP split regression & CQR | Crashes where `k > n` | Raises `AttributeError` (`torch.inf` float vs tensor) instead of returning `(-inf, inf)` (classifiers pass) |
| **F9** | MAPIE RAPS | Ignores `size_raps`; raises at small `n` | Resets `size_raps` to `None` (holds out `ceil(0.1 n)`, not `0.2 n`); raises at `n <= 20` (4 classes). [MAPIE #1020](https://github.com/scikit-learn-contrib/MAPIE/issues/1020) |
| **F10** | puncc randomized RAPS (`rand=True`) | Set rule does not match its score | Over-covers: 0.990 (`cls_gauss`, `n = 19`) and 0.917 (`cls_gauss_inf`, `n = 99`) vs 0.900. [puncc #101](https://github.com/deel-ai/puncc/issues/101) |
| **F11** | puncc APS & RAPS *(batch check, outside grid)* | Set size capped at test batch size | One test point at a time: coverage 0.610 vs 0.900; reproduced in all 20 batch-study cells. Confirmed [puncc #97](https://github.com/deel-ai/puncc/pull/97) |
| **F12** | puncc CQR *(batch check, outside grid)* | Crashes on single test point | `DualPredictor` squeezes `(1, 2)` to `(2,)`, raising on every 1-point call. [puncc #100](https://github.com/deel-ai/puncc/issues/100) |
| **F13** | MAPIE randomized RAPS *(`full-aps-raps`, R = 2000)* | Wrong `_compute_v_parameter` denominator for `L >= k* + 2` | Over-covers when negative (`0.9514` vs `0.9500`, Holm `p = 4.4e-36` at `n = 999, alpha = 0.05`; `LAW_MISMATCH` at `n = 99, alpha = 0.1`); under-covers when positive and shrunk (not yet filed) |

![Exact finite-sample law vs observed coverage across F1, F2, and F10](docs/figures/findings_coverage.png)

**MAPIE 1.5.0 vs 1.6.0:** Re-running all 13 MAPIE rows under MAPIE 1.5.0 flags **13 of 13**
rows at `n <= 100` (vs **9 of 13** under 1.6.0): CV+, jackknife+, and split regression with
`allow_infinite_bounds=True` return finite, under-covering intervals where `k > n` (down to
0.828 against 1.0), and LAC, CQR, and randomized APS/RAPS use one order statistic too many in
87 cells. A fresh 1.6.0 run reproduced 324 of 324 committed MAPIE units identically
([REPORT.md](REPORT.md) section 4, [docs/results/mapie-versions](docs/results/mapie-versions/compare.md)).

---

## Beyond the core grid

### High-power APS/RAPS audit (`full-aps-raps`)

Because APS and RAPS lack deterministic rank recovery, the `full-aps-raps` slice runs all 17
APS and RAPS adapters (`cls_gauss_inf`, `n in {99, 999}`) at full statistical power
(`R = 2,000` draws × `m = 1,000` test points; 34/34 units, 124 statistical cells,
**0/40 reference non-PASS cells**; [docs/results/full-aps-raps](docs/results/full-aps-raps)).
Every TorchCP APS/RAPS row (4/4), puncc APS row (2/2), puncc deterministic RAPS, and MAPIE
randomized APS match their default-study PASS/REFUSED verdicts. The high-power run exposes
**F13** in MAPIE 1.6.0 randomized RAPS (`n = 999, alpha = 0.05`: `0.9514` vs `0.9500`,
Holm `p = 4.4e-36`; `n = 99, alpha = 0.1`: `LAW_MISMATCH`, Holm `p = 0.021`), confirmed by
paired causal ablation and standalone repro
([REPORT.md](REPORT.md) sections 4 and 7).

![High-power APS/RAPS coverage audit and MAPIE F13 covered-count tail](docs/figures/aps_raps_high_power.png)

### Prediction-powered inference (`ppi_py`)

The same exact-law philosophy applies to LLM-evaluation confidence intervals. With a binary
truth `Y ~ Bernoulli(pi)` and a binary judge (`sensitivity = specificity = acc`), the
labelled sample is a 4-cell multinomial, so the finite-sample coverage of `ppi_py` 0.2.3's
mean intervals can be computed **exactly by enumeration** (zero Monte Carlo error; at most
`2.5e-11` probability mass left unevaluated per cell), calling the library itself on every
outcome.

Over `n` in `{20, 50, 100, 200}`, judge accuracy `0.7`–`0.95`, and base rates `pi` in
`{0.02, 0.1, 0.3, 0.5}` at nominal 90% (`alpha = 0.1`):

- **Cells > 1 percentage point below nominal (of 64):** PPI (`lam=1`) **29**, PPI++ (default
  `lam=None`) **50**, label-only Wald **48**, Clopper-Pearson **0**.
- **Paradox of a stronger judge:** at `n = 20`, a 95%-accurate judge drives PPI coverage down
  to **0.59–0.62** for `pi < 0.5` (with probability `0.95^20`, no labelled pair disagrees and
  the interval collapses onto the biased judge mean).
- **Rare positives (`pi <= 0.1`):** PPI++ stays below nominal even at `n = 200` in all 8
  cells (`0.853`–`0.889`), and falls below Wald (`0.853` vs `0.890`) when `acc = 0.95`.

![Exact finite-sample coverage of ppi_py 0.2.3 mean intervals across base rates and sample sizes](docs/figures/ppi_coverage_map.png)

Full maps, Monte Carlo cross-checks, and a standalone repro of an unrelated `alternative`
parameter bug in `ppi_mean_ci(..., lam=None)` are in
[docs/results/ppi/README.md](docs/results/ppi/README.md) and [REPORT.md](REPORT.md) section 4.

### Time-series wrappers (`statsforecast`, `sktime`, `darts`)

Feeding i.i.d. calibration residuals through a fixed zero forecaster isolates each
forecasting wrapper's conformal calibration step under the exact `BetaBinomial` law
([docs/results/newlib-2026-11-09/README.md](docs/results/newlib-2026-11-09/README.md)):

| Library | Version | Result (calibration step only; 0/12 reference false alarms in each) |
|---|---|---|
| `statsforecast` | 2.1.1 | Under-covers at small `n` (32/52 cells rejected + all 14 `k > n` cells; no `n + 1` correction in release). Tutorial default `n_windows=2` covers 0.637 at 90% ([statsforecast #1349](https://github.com/Nixtla/statsforecast/issues/1349)) |
| `sktime` | 1.3.0 | Confirms 3 open upstream defects (#10757, #10758, #10766), including `empirical_residual` covering 0.056 at 90% |
| `darts` | 0.48.1 | Exact wherever `k <= n` (0/34 rejected, 0/3,410 rank-scan pairs off); returns finite `n/(n+1)` interval where `k > n` (chosen in PR #3227) |

---

## How the oracle works

- **Exact rational arithmetic (`conformcheck.laws`):** `alpha` is parsed as the exact decimal
  it denotes (`0.1` is `1/10`), eliminating oracle-side floating-point drift when computing
  `k`, the `BetaBinomial` count law, discrete tied-score laws, asymmetric CQR coverage, and
  jackknife+/CV+ bounds (Barber et al. 2021).
- **Deterministic rank recovery & bracketing (`conformcheck.diagnostics`):** for regression,
  the calibration order statistic is read off each interval endpoint separately, catching a
  single-step error even at `n = 1000` where Monte Carlo has no power. For threshold
  classifiers (LAC, class-conditional LAC), bracketing between the largest included and
  smallest excluded test score recovers the order statistic deterministically.
- **Exact statistical layer (`conformcheck.stats`):** FFT convolution power of the exact
  count PMF for the summed-count mean test plus a merged-bin Pearson chi-square GOF test per
  cell, adjusted with Holm (FWER 0.05) across all cells and Benjamini-Yekutieli (FDR 0.05)
  reported alongside.
- **Batch-size invariance (`conformcheck.batch`):** opt-in study key `batch_sizes` re-predicts
  each repetition one point at a time, in chunks, and in shuffled order, flagging any
  batch-dependent output or crash (reproduces F11 in 20/20 cells and discovered F12).
- **Self-validation (`conformcheck.reference`):** exact reference implementations and four
  deliberately broken mutants (`k - 1`, `k + 1`, `n` instead of `n + 1`, linear quantile
  without finite-sample correction) run through the identical pipeline so size and power are
  measured empirically.
- **Deliberate edge cases:** small `n`, pairs of `n` on and off the `(n + 1) alpha` integer
  boundary (`9/10`, `19/20`, `49/50`, `99/100`, `999/1000`), feasible `alpha = 1/(n + 1)`
  (`k = n`), trivial-set `alpha < 1/(n + 1)` (`k > n`), tied scores, randomized sets, and
  random splits of real datasets (`diabetes`, `digits`).

The full specification, formulas, and pre-registered hypotheses are in
[docs/DESIGN.md](docs/DESIGN.md).

---

## Quick start

### Test your own conformal implementation in pytest

```python
from conformcheck.testing import check_split_regressor


def my_split(x_cal, y_cal, x_test, alpha, model):
    """Return (m, 2) intervals; model is a fixed, fitted regressor."""
    scores = abs(y_cal - model.predict(x_cal))
    ...


def test_my_split_is_exact():
    report = check_split_regressor(my_split, n=(9, 19, 99), alpha=(0.1, 0.2), reps=200)
    report.assert_valid(allow_conservative=False)
```

Rank recovery assumes the absolute-residual score: with the default `score="auto"` it runs
whenever intervals have constant half-widths around `model.predict(x_test)`, or pass
`score="other"` for normalized/custom scores (statistical test only) or `score="abs"` to
force it. `check_split_classifier` provides the same interface for set-valued classifiers
(`score="lac"` enables deterministic order-statistic bracketing). Under pytest,
`--conformcheck-reps` and `--conformcheck-seed` override the defaults.

A failing check (a deliberate `k - 1` bug) reports both the exact p-value and the recovered
order-statistic offset:

```text
AssertionError: 1 of 1 conformance cells failed
conformcheck check_split_regressor: 1 cells, R=200, m=500, Holm FWER 0.05
  n=19    alpha=0.1    k=18    FAIL         coverage 0.8507 (exact 0.9000) Holm p=1.4e-17 order statistic -1 (rank recovery)
```

### Run the library study & regenerate figures

```sh
uv run conformcheck plan --study default                                # unit count and time estimate
uv run python scripts/run_study.py --study default --out runs/default   # resumable, ~1 h on 3 workers
uv run conformcheck report runs/default                                 # matrix.md, summary.md, cells.csv
uv run conformcheck repro runs/default --verify                         # standalone repro per finding
uv run python scripts/make_figures.py                                   # regenerate docs/figures/*.png
```

`runs/<name>/progress.log` tracks progress; rerunning resumes from the last checkpointed unit.
Built-in studies: `smoke` (< 1 min), `batch` (batch-size invariance, ~3 min), `default`
(~1 h), `full` (`R = 2000, m = 1000`, hours).

---

## Install

`conformcheck` is not on PyPI. Install from git with [uv](https://docs.astral.sh/uv/):

```sh
# Library only (oracle, testing helpers, pytest plugin: needs only numpy, scipy, scikit-learn)
uv pip install "conformcheck @ git+https://github.com/h-a-forster/conformcheck"

# Full study environment (all libraries under test, CPU torch)
git clone https://github.com/h-a-forster/conformcheck
cd conformcheck
uv sync --all-extras
uv run conformcheck libraries
```

To run the libraries under test, use `uv sync --all-extras` inside a clone. The repository's
lockfile carries dependency overrides (`puncc` declares `numpy<2`; `TorchCP` requires
`torchsort`, which lacks wheels on some platforms). Outside the clone, `puncc` does not
resolve from wheels on Python 3.13 and `torchcp` does not resolve on Windows.
`conformcheck run` refuses to start when a required library is missing unless `--libraries`
or `--allow-missing` is passed.

---

## Validating the oracle & dependency notes

- **Test suite:** `uv run pytest` runs exact law reference values, null-calibration and power
  tests, and documented-usage checks for 27 adapters (every adapter behind a finding).
  `uv run pytest -m "not slow"` is what CI runs across Linux (Python 3.11, 3.13) and Windows
  (Python 3.13).
- **Controls in every study:** reference rows must pass and mutant rows must be caught
  ("Oracle controls" in [REPORT.md](REPORT.md)).
- **`puncc` under `numpy<2`:** `puncc` 0.9.3 pins `numpy<2`, overridden in `uv.lock`. Every
  `puncc` finding was re-verified under `numpy 1.26.4` (Python 3.12) before reporting
  ([recheck log](docs/results/default/repros/puncc_numpy1_recheck.txt)).
- **TorchCP stubs & license:** `import torchcp` pulls in `torchsort`, `torch_geometric`, and
  `transformers` for modules `conformcheck` never calls; missing ones receive inert import
  stubs. TorchCP is LGPL-3.0 and is imported only as an optional dependency, never vendored.

## Documentation

- [REPORT.md](REPORT.md) — default study findings (F1–F13), `full-aps-raps`, MAPIE 1.5.0 vs 1.6.0, time-series wrappers, PPI study, and limitations.
- [docs/DESIGN.md](docs/DESIGN.md) — exact formulas, oracle architecture, study design, and pre-registered hypotheses.
- [docs/results/default](docs/results/default) — conformance matrix, summary, `cells.csv`, and standalone repros.
- [docs/results/full-aps-raps](docs/results/full-aps-raps) — completed high-power (`R = 2000, m = 1000`) APS/RAPS audit and `raps_neff.md`.
- [docs/results/ppi/README.md](docs/results/ppi/README.md) — exact `ppi_py` coverage maps and repros.
- [docs/results/newlib-2026-11-09/README.md](docs/results/newlib-2026-11-09/README.md) — `statsforecast`, `sktime`, and `darts` calibration study.
- [docs/upstream.md](docs/upstream.md) — upstream issues filed and their current GitHub states ([issue texts](docs/upstream/README.md)).
- [CHANGELOG.md](CHANGELOG.md) and [release notes](docs/release-notes-0.2.0.md).
- [AGENTS.md](AGENTS.md) — conventions, architecture map, and operational workflows.

## Citation

If you use `conformcheck`, please cite it via [CITATION.cff](CITATION.cff):

```bibtex
@software{conformcheck,
  title   = {conformcheck: finite-sample coverage certification for conformal-prediction libraries},
  author  = {{conformcheck contributors}},
  year    = {2026},
  url     = {https://github.com/h-a-forster/conformcheck},
  version = {0.2.0}
}
```

## License

MIT. See [LICENSE](LICENSE).
