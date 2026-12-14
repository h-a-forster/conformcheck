# Upstream reports

Issues filed from conformcheck's findings, with their state read from GitHub on
2026-12-13. The issue texts are in [upstream/](upstream/README.md).

| Project | Issue | Finding | Filed | State on 2026-12-13 | Outcome |
|---|---|---|---|---|---|
| MAPIE | [#1020](https://github.com/scikit-learn-contrib/MAPIE/issues/1020) | F9: RAPS ignores `size_raps` | 2026-11-07 | open (`Bug`, `Medium priority`, `PR in progress`) | Another contributor opened fix PR [#1022](https://github.com/scikit-learn-contrib/MAPIE/pull/1022) (open, not merged on 2026-12-13); triaged 2026-12-07; not in a release (latest 1.6.0) |
| MAPIE | [#1021](https://github.com/scikit-learn-contrib/MAPIE/issues/1021) | F1: APS `include_last_label=False` under-covers | 2026-11-07 | open (`Bug`, `High priority`, assigned) | Independently reproduced 2026-12-01; labelled `Bug` + `High priority` and assigned to maintainer `candicemyt-inria` on 2026-12-07; prior contributor PR #1024 removed (404); not in a release (latest 1.6.0) |
| MAPIE | [#1067](https://github.com/scikit-learn-contrib/MAPIE/issues/1067) | F4: split conformal rejects feasible `confidence_level = 1 - 1/(n+1)` | 2026-12-13 | open | Filed 2026-12-13 against MAPIE 1.6.0 / `master` |
| MAPIE | [#1068](https://github.com/scikit-learn-contrib/MAPIE/issues/1068) | F7: prefit multiclass APS crashes when calibration draw has 2 of K classes | 2026-12-13 | open | Filed 2026-12-13 against MAPIE 1.6.0 / `master` |
| puncc | [#100](https://github.com/deel-ai/puncc/issues/100) | F12: CQR raises for one test point | 2026-11-07 | open | Listed as "resolves #100" in puncc's draft v1.0 refactoring PR [#98](https://github.com/deel-ai/puncc/pull/98) (open, quiet since 2026-11-19); not in a release (latest 0.9.3) |
| puncc | [#101](https://github.com/deel-ai/puncc/issues/101) | F10: randomized RAPS set rule does not match its score | 2026-11-07 | open | Listed as "resolves #101" in the same draft PR [#98](https://github.com/deel-ai/puncc/pull/98) (open, quiet since 2026-11-19); not in a release |
| statsforecast | [#1349](https://github.com/Nixtla/statsforecast/issues/1349) | Tutorial and default `n_windows=2` can cover at most 2/3 ([2026-11-09 study](results/newlib-2026-11-09/README.md)) | 2026-11-09 | closed 2026-11-12 | Closed by a maintainer without a change: `n_windows=2` stays the default as the setting least likely to get in users' way, and users should check coverage for their own setup |

Not filed:

- F11 (puncc APS and RAPS sets capped at the batch size) was already reported in puncc
  pull request [#97](https://github.com/deel-ai/puncc/pull/97) by another contributor. On
  2026-11-04 a maintainer replied that the fix is folded into the puncc v1.0 refactoring;
  #97 is still open on 2026-12-13 and the latest release is 0.9.3.
- F13 (confirmed 2026-12-14, repro `manual__mapie__raps__v_parameter_denominator.py`, not
  yet filed): MAPIE 1.6.0 randomized RAPS (`RAPSConformityScore._compute_v_parameter`)
  uses denominator `p_L - lambda * (L - k* - 1)` instead of `p_L` for `L >= k* + 2`,
  causing over-coverage when negative (`full-aps-raps`: `n = 999, alpha = 0.05`
  CONSERVATIVE, Holm `p = 4.4e-36`; `n = 99, alpha = 0.1` LAW_MISMATCH, Holm `p = 0.021`)
  and under-coverage when positive and shrunk (REPORT section 4, F13).
- crepes F2, F3; MAPIE F5; puncc F6; TorchCP F8 have repros but no filed issue.
- sktime and darts (2026-11-09 study): the sktime defects were already open (#10757,
  #10758, #10766), and darts chose its k > n behaviour in PR #3227.
