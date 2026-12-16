# AGENTS.md

Guide for anyone (human or agent) continuing work on conformcheck. Read
`docs/DESIGN.md` first: it is the spec (formulas, oracle, study design, milestones).

## What this is

A conformance suite for Python conformal-prediction libraries (MAPIE, crepes, puncc,
TorchCP). It tests each library method against exact finite-sample laws: the order
statistic `k = ceil((n+1)(1-alpha))`, `BetaBinomial(m, k, n+1-k)` covered counts, and
jackknife+/CV+ bounds. The output is a pass / fail / conservative matrix with
standalone repros, plus a pytest plugin.

## Conventions

- uv + hatchling, `src/` layout, Python 3.11 to 3.13, typed code, line length 100.
- `uv sync --all-extras` installs every library under test (CPU torch from the PyTorch
  CPU index). Plain `uv sync` installs only the core; adapter tests then skip.
- Checks: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`.
- Tests: offline, `tmp_path` for files, Windows-safe (`pathlib`), Monte Carlo tests
  over a few seconds are marked `@pytest.mark.slow`, tests needing a library are
  marked `adapter` and use `pytest.importorskip`.
- Exact arithmetic in the oracle: `alpha` is a `Fraction` read from its decimal repr
  (`laws.as_fraction`). Never compute `k` from floats in oracle code.
- Adapters call public APIs only, pass levels as a user would type them, and never
  reimplement the method (`adapters/base.py` docstring).
- No model or LLM API calls. CPU only. At most 4 worker processes (round 2 used 3).
- Long runs checkpoint each unit to `runs/<name>/units.jsonl` and skip finished units
  on rerun; progress goes to `runs/<name>/progress.log`.
- Scratch work goes in `tmp/` (gitignored). Large or raw outputs stay in `runs/` or
  `data/` (gitignored); only small derived results go in `docs/results/`.
- Do not change `[tool.uv] override-dependencies` without reading DESIGN section 5.
- The repository is public on GitHub; push, tag or release only with the maintainer's go-ahead.
- Statistical honesty: report sizes, seeds and versions; give intervals; use Holm/BY
  across cells. A library "bug" needs a standalone repro and an adapter cross-check
  (DESIGN 8.2) before it is called one.

## Architecture map

```text
src/conformcheck/
  laws.py           exact laws: k, marginal coverage, Beta/BetaBinomial, ties, CV+ bounds   [done]
  stats.py          exact mean test (FFT), chi-square GOF, one-sided test, Holm, BY          [done]
  reference.py      reference implementations + mutants (oracle self-test)                 [done]
  data.py           DGPs with known exchangeability; toy datasets                         [done]
  models.py         fixed-function sklearn models (prefit, deterministic)                  [done]
  adapters/base.py  adapter contract and input/output types                               [done]
  adapters/{mapie,crepes,puncc,torchcp,ts,reference}.py  library adapters + controls    [done]
  adapters/_import_stubs.py  placeholder modules for torchcp's unused heavy deps          [done]
  diagnostics.py    rank recovery, bracketing, trivial-set check, differential check       [done]
  batch.py          batch-size invariance (chunks, one at a time, shuffled; opt-in)       [done]
  study.py          study TOML -> units; cell -> law mapping                              [done]
  runner.py         checkpointed parallel runner                                           [done]
  plan.py           unit count + time estimate by probing                                 [done]
  report.py         conformance matrix, summary                                            [done]
  repro.py          standalone repro scripts + verification                               [done]
  testing.py        public check_* helpers for library authors                            [done]
  pytest_plugin.py  pytest11 plugin: options + conformcheck_settings fixture               [done]
  cli.py            conformcheck libraries | plan | run | report | repro                   [done]
  tswrappers.py     statsforecast, sktime, darts as split regressors (fixed 0 forecaster)  [done]
  living.py         living-audit battery per target, verdicts, comparison with baseline   [done]
  ppi.py            exact coverage of ppi_py mean intervals by enumeration (DESIGN 15)    [done]
  studies/          smoke.toml, default.toml, full.toml, batch.toml (batch-size check),
                    quick.toml (living-audit battery), full-aps-raps.toml (APS/RAPS slice
                    of full; a grid's optional `methods` key keeps only those rows),
                    ts.toml (time-series wrappers on `[grids.ts]`),
                    ppi.toml (`kind = "ppi"`, read by conformcheck.ppi only)
scripts/living.py     living audit: fresh venv per library, newest release, compare, issue
scripts/run_study.py  resume-on-failure wrapper around `conformcheck run`
scripts/raps_neff.py   MAPIE RAPS against candidate calibration sizes (hypothesis 6)
scripts/compare_runs.py  two runs unit by unit and cell by cell (e.g. a library at two versions)
scripts/mapie_versions.sh  default study's MAPIE rows under MAPIE 1.5.0 and 1.6.0 (resumable)
scripts/ppi_study.py  ppi_py study: pinned venv, exact run, Monte Carlo check, report
tests/              laws, stats, reference, adapters, pipeline, testing API, controls
REPORT.md           default study findings; docs/results/default/ holds its outputs
docs/DESIGN.md      the spec
docs/upstream.md    issues filed upstream and their outcomes
docs/upstream/      issue texts for the libraries
```

## How to test

```sh
uv sync --all-extras
uv run pytest                 # everything
uv run pytest -m "not slow"   # what CI runs
uv run ruff check . && uv run ruff format --check .
```

## How to run the study

```sh
uv run conformcheck plan --study default                                  # units + time estimate
uv run python scripts/run_study.py --study default --out runs/default     # about 1 h from scratch, 3 workers
uv run conformcheck report runs/default
uv run conformcheck repro runs/default --verify
# Full size (hours, resumable):
uv run python scripts/run_study.py --study full --out runs/full --attempts 5
```

Watch `runs/<name>/progress.log`. A rerun of the same command resumes.

## Prediction-powered inference study

```sh
uv run python scripts/ppi_study.py --out runs/ppi --to docs/results/ppi   # about 40 min, 4 workers
```

`ppi_py` is not a dependency of this repository: the script installs it, pinned by
`docs/results/ppi/constraints.txt`, in a fresh wheels-only venv (`runs/ppi/venv`) and runs
`python -m conformcheck.ppi run|mc` there; `report` needs only the core. `tests/test_ppi.py`
runs on reference formulas; its `adapter` test needs `ppi_py` and skips without it (run it
with that venv's Python plus pytest). The exact law is in `ppi.py`'s docstring and DESIGN
15. PPI++ costs about 3 ms per outcome whatever the batch size (the N-row temporaries), so
the cost grows with `n_unlabelled`. A changed `ppi.toml` needs a new `--out` or `--force`.

## Living audit

```sh
uv run python scripts/living.py            # newest releases vs docs/results/living/baseline.json
```

One fresh wheels-only venv per target (MAPIE, crepes, puncc: `studies/quick.toml`;
statsforecast, sktime, darts: `tswrappers`), about 40 min on a 4-core laptop, output in
`tmp/living/<date>/`. Exit 0: no verdict changed; 1: a row's verdict (worst status at
n <= 100 / n > 100) changed; 2: a target could not be installed or run. Seeds are fixed,
but numpy, scipy, scikit-learn, pandas and the platform move too: the summary's
"Environment changes" says which, so check them before blaming the library.
`.github/workflows/living.yml` runs it weekly and opens (or comments on) one issue on exit 1;
a manual run does so only with the `notify` input. GitHub disables the schedule after 60
days without a commit: re-enable it in the Actions tab. After a change is checked
against the default study, regenerate the baseline with `--update-baseline` (use `--pin
NAME==VERSION` to rebuild it for the audited versions). Changing the battery (quick.toml,
`tswrappers`, `living.py`) needs a new baseline in the same commit.

## Status and next steps

Status (2026-11-13): **0.2.0 is tagged (`v0.2.0`).** The repository is public. F1, F9,
F10 and F12 are filed upstream (`docs/upstream.md`). The 2026-11-09 study of statsforecast,
sktime and darts is in `docs/results/newlib-2026-11-09/` and REPORT section 4. Open work is
tracked outside the repository.

- 2026-12-14: Completed `full-aps-raps` (34/34 units, fingerprint `5063981f5b1bd3eb`,
  `docs/results/full-aps-raps/`), pinned BLAS/OpenMP/torch threads in parent before
  spawning workers (`runner._pinned_thread_env` + `initializer=_limit_threads`), and
  confirmed **F13** (MAPIE 1.6.0 `RAPSConformityScore._compute_v_parameter` denominator bug
  for `L >= k* + 2`: `n = 999, alpha = 0.05` CONSERVATIVE Holm `p = 4.4e-36`, `n = 99,
  alpha = 0.1` LAW_MISMATCH Holm `p = 0.021`; paired causal ablation + standalone repro
  `manual__mapie__raps__v_parameter_denominator.py`).
- 2026-11-21: exact coverage of `ppi_py` 0.2.3 (DESIGN 15, pre-registered first; results in
  `docs/results/ppi/`, REPORT section 4). The `alternative` bug of `ppi_mean_ci` with
  `lam=None` has a repro there and is not reported upstream.

- 2026-10-30: MAPIE 1.6.0 and puncc 0.9.3 are still the latest releases. The F1, F9 and
  F10 repros give the same output; F1 and F9 also reproduce on MAPIE 1.5.0. New finding
  F11 (puncc APS/RAPS set size capped at the number of test points per call), found in
  code review and outside the study grid, with a manual repro; already reported upstream
  in puncc PR #97 (open). Issue texts for F1, F9, F10 and F12 and a supporting comment
  for puncc #97 are in `docs/upstream/`; F1, F9, F10 and F12 were filed on 2026-11-07.
- Batch-size invariance check (2026-10-30): `batch_sizes` in a study TOML turns it on
  (`batch.py`; runner records a per-mode `batch` dict per alpha; report adds a FAIL, a
  `matrix.md` section and `batch*` csv columns; a separate Holm family for randomized
  rows). Without the key, fingerprints, unit ids and report columns are unchanged (a
  test checks the committed default fingerprint). The `batch` study (86 units, 3.3 min,
  4 workers; `docs/results/batch/`) reproduces F11 in all 20 puncc APS/RAPS cells and
  found candidate F12: puncc CQR raises for one test point (`DualPredictor` squeezes
  `(1, 2)` to `(2,)`); manual repro reproduces under numpy 2.5.4 and 1.26.4. Everything
  else is invariant where it ran.
- MAPIE 1.5.0 vs 1.6.0 study: run 2026-10-30 (`scripts/mapie_versions.sh`, 25 + 16 min,
  4 workers; raw runs in `runs/mapie-versions-default/`, gitignored). Small outputs in
  `docs/results/mapie-versions/`, write-up at the end of REPORT section 4. 1.6.0
  reproduced the committed records (324/324 identical); under 1.5.0 13/13 MAPIE rows are
  flagged at n <= 100 (9/13 under 1.6.0): finite intervals where `k > n` (68 cells) and
  one order statistic too many for LAC, CQR, randomized APS/RAPS (87 cells).

- Round 2 run: `runs/default-r2` (gitignored), fingerprint `cbfed0fa569dc01f`. It was
  seeded with the 779 unaffected v0.1 units (unit ids depend only on unit, R, m, seed),
  then 325 LAC/class-conditional/RAPS units (18.0 min, 3 workers) and 308
  `cls_gauss_inf` units (8.6 min). Total 1412 units. The 205 re-run v0.1 units
  reproduced their counts exactly.
- Results in `docs/results/default/` (matrix, summary, cells.csv, units.jsonl.gz,
  repros, `raps_neff.md`). REPORT.md has F1-F10, hypotheses 1-10 and limitations.
- Headline: 18 of 37 rows flagged at n <= 100. New: F9 (MAPIE RAPS ignores
  `size_raps`, holds out ceil(0.1 n), raises at small n), F10 (puncc randomized RAPS set
  rule does not match its score; over-coverage). F1 extended: MAPIE APS `False`
  under-covers on the Bayes classifier too (hypothesis 8 refuted).
- Oracle controls: 0 Holm rejections in 1010 reference statistical cells, 0 non-PASS in
  1329 reference cells; exact mean test rejects 20 of 562 (3.6%, descriptive).
- Bracketing is now a deterministic status for LAC and class-conditional LAC and catches
  every LAC mutant cell at n = 999/1000. v0.1's `bracket_rank` had a lower-end bug that
  hid positive offsets (fixed, CHANGELOG).
- Review of round 2 (2026-10-24): runner/report fixes (records of earlier configs or
  other versions no longer leak into reports; version-aware reuse), `full.toml` now
  includes `cls_gauss_inf`, documented-usage tests for every finding adapter (23 of 37),
  pmf-level simulation tests for the class-conditional and tied laws, REPORT corrections
  (F3 mechanism is float rounding; hypothesis 2 partly confirmed; regenerated Holm
  p-values; MAPIE uniform-reuse and RAPS-branch limitations). No study results changed:
  the report rebuilt from the committed units is byte-identical apart from a new
  `records_dropped` field in matrix.json.

Notes for whoever continues:

- Rank tolerance is `1e-6 * max(1, |q|, scale)`, where scale is the magnitude of the
  endpoints. Float32 libraries need the scale term (`diagnostics.py`).
- Bracketing (`diagnostics.bracket_rank`): with `a` the largest included and `b` the
  smallest excluded test score, consistent order statistics are
  `#{s < a} + 1 .. #{s < b}`. `RankRange(1, 0)` (`"nt"` in records) means the sets are
  not threshold sets; it is FAIL in `testing` and ignored in the report's rank status.
  It runs only for `runner.BRACKET_METHODS` on exact-law, non-smoothed cells.
- APS/RAPS have no rank recovery: deterministic rules differ by convention, randomized
  ones draw uniforms inside the library.
- MAPIE RAPS: `size_raps` is reset to None by `SplitConformalClassifier`, so the hold-out
  is ceil(0.1 n) (`study.mapie_raps_effective_n`). The adapter records MAPIE's
  `n_samples_` per rep as `effective_n`. If MAPIE fixes this, the cell law must change.
- RAPS parameters are fixed at lambda = 0.1, k_reg = 1 (`reference.RAPS_LAMBDA/KREG`).
- The size check counts rejections of the exact two-sided mean test. It is descriptive:
  alphas of a unit and reference rows on a dgp share draws. No binomial/KS p-value.
- Coverage intervals are empirical t intervals; the law's variance is for the MDE only.
- A documented row is excused only for the statuses in `report.DOCUMENTED_STATUSES`.
- `cls_gauss` is anti-informative (top-1 0.118); `cls_gauss_inf` uses the Bayes
  posterior (top-1 0.708). Laws hold for any fixed model; effect sizes do not.
- `conformcheck run` refuses to start when a needed library is missing; use
  `--libraries` or `--allow-missing`. A changed study config needs `--force` (the
  fingerprint guards it; finished units are still reused by id, but only when the
  versions stored in the record match the current ones: `runner.unit_versions`).
  Records without stored versions (round 2 and earlier) take the versions of the
  `run.json` they were written with.
- `report` and `repro` read records through `runner.study_records`, which keeps only the
  units of the study in `run.json` with matching versions; old records stay in
  `units.jsonl` but are counted as left out.
- MAPIE randomized APS/RAPS reuse the calibration uniforms at test time (int
  `random_state`); a test pins this. MAPIE's randomized RAPS denominator differs from
  the authors' rule for L >= k* + 2, a branch the study barely reaches (REPORT section 7).
- `conformcheck plan` probes smallest, middle and largest n; still treat it as a rough
  estimate.
- `conformcheck repro`: raises-type repros try seeds 0-49 and are split by exception
  message. An unexpected crash exits 2, never 1. Hand-written repros are prefixed
  `manual__`. Cells flagged only by the batch check get no generated repro.
