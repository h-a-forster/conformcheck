# Results

Committed outputs of study runs. Only small derived files are kept here; the raw run
directories (`runs/`) are gitignored.

## default/

The `default` study as of round 2 (2026-10-24), reported in [REPORT.md](../../REPORT.md).
The run reused the 779 v0.1 units (2026-10-23) that round 2 did not change, and re-ran or
added the rest (REPORT section 1).

| File | Contents |
|---|---|
| `run.json` | Study configuration, fingerprint, versions, platform, timing |
| `summary.md` | Headline, oracle controls (size and power), flagged cells per row |
| `matrix.md` | Row summary, status grid per n, and every non-PASS cell |
| `matrix.json` | The same data in machine-readable form |
| `cells.csv` | One line per (row, dgp, n, alpha) cell: coverage, interval, p-values (raw, Holm, BY), rank offsets, status |
| `units.jsonl.gz` | The per-unit checkpoint records the report is built from (gunzip into `runs/default/units.jsonl` and copy `run.json` beside it to rebuild the report) |
| `raps_neff.md` | MAPIE RAPS cells tested against the laws at candidate calibration sizes (hypothesis 6) |
| `repros/` | One standalone script per finding, with its captured output (`*.out.txt`); `index.json` lists them with exit codes |
| `repros/puncc_numpy1_recheck.txt` | The puncc repros re-run under puncc's declared `numpy<2` (Python 3.12, numpy 1.26.4) |
| `repros/manual__*.py` | Hand-written repros for behaviour the generator does not cover |

The repro scripts exit 1 while the finding reproduces, 0 when it no longer does, and 2
on an unexpected crash.

## batch/

The built-in `batch` study (batch-size invariance, run 2026-10-30; REPORT section 4,
"Batch-size invariance check"). Only the batch-size results are findings: its coverage
cells (R = 20, m = 20) are far too small to be a conformance result.

| File | Contents |
|---|---|
| `run.json` | Study configuration (with `batch_sizes`), fingerprint, versions, timing |
| `matrix.md` | The usual matrix; the section "Batch-size invariance" lists every cell whose sets or intervals change with the batch |
| `matrix.json`, `summary.md` | As for `default/`; `matrix.json` has a `batch` block with the cell counts |
| `units.jsonl.gz` | The per-unit records, each alpha with its per-mode batch comparison |

## mapie-versions/

The default study's MAPIE rows (and the reference rows) under MAPIE 1.5.0 and 1.6.0, run
2026-10-30 by `scripts/mapie_versions.sh` (REPORT section 4).

| File | Contents |
|---|---|
| `compare.md` | 1.5.0 vs 1.6.0: raw results per unit, status counts per row, every changed cell (statuses use each run's Holm family of 2590 MAPIE and reference-control cells, not the full study's 4348) |
| `reproduce-committed.md` | The fresh 1.6.0 run against `default/` (identical raw results) |
| `1.5.0/`, `1.6.0/` | `run.json` and `summary.md` of each run |
| `1.5.0/units.jsonl.gz` | The 1.5.0 per-unit records (the 1.6.0 MAPIE records equal those in `default/`) |

## full-aps-raps/

The completed run of the built-in `full-aps-raps` study (APS and RAPS on `cls_gauss_inf`
at R = 2000, m = 1000, n in {99, 999}, Python 3.12.10 on Windows, fingerprint
`5063981f5b1bd3eb`): all 34 of 34 units (21 units run 2026-11-21, remaining 13 `n = 99`
units resumed and finished 2026-12-14 under the identical locked environment; REPORT
sections 4 and 7). Same file layout as `batch/`, plus `cells.csv` and `raps_neff.md`
(MAPIE randomized RAPS tested against candidate calibration sizes). To rebuild the report
without re-running, gunzip `units.jsonl.gz` into `runs/full-aps-raps/units.jsonl`, copy
`run.json` beside it and run `conformcheck report runs/full-aps-raps`.

## newlib-2026-11-09/

statsforecast, sktime and darts through `conformcheck.testing` with a fixed zero forecaster
(run 2026-11-09; REPORT section 4, "Time-series wrappers"). Its own
[README](newlib-2026-11-09/README.md) has the design, results, file list and how to rerun.

## ppi/

Exact coverage of `ppi_py` 0.2.3's mean intervals (PPI, PPI++) and two label-only baselines
with a binary judge, run 2026-11-21 by `scripts/ppi_study.py` (DESIGN 15, REPORT section 4).
Its own [README](ppi/README.md) has the design, results, file list and how to rerun.
