# conformcheck default study: report

This report covers the `default` study as of round 2 (2026-10-24). It runs four Python
conformal-prediction libraries (37 library-method rows) and a set of reference and mutant
rows through the exact finite-sample laws of split conformal prediction. All numbers
below come from [docs/results/default](docs/results/default), except where a section
names another source (the batch-size check, the MAPIE version comparison, the
time-series wrappers, prediction-powered inference and the completed `full-aps-raps`
slice at the end of section 4, and the repros of F11, F12 and F13). Each finding has a standalone repro script in
[docs/results/default/repros](docs/results/default/repros). The scripts depend only on
numpy, scikit-learn and the library concerned, and exit 1 while the problem reproduces.

The design, the formulas and the pre-registered hypotheses are in
[docs/DESIGN.md](docs/DESIGN.md); section 14 there is the round-2 addendum, committed
before the round-2 run.

**Round 2 in brief.** RAPS rows were added (hypothesis 6 is now tested), bracketing
became rank recovery for classification (one-step classifier errors are now caught at any
`n`), and a synthetic DGP with an informative classifier was added. There are two new
findings (F9, F10), F1 and F3 are extended, and one round-2 hypothesis is refuted
(section 5).

## 1. What ran

| | |
|---|---|
| Study | `default` (`src/conformcheck/studies/default.toml`), fingerprint `cbfed0fa569dc01f` |
| Repetitions | R = 200 calibration draws per cell, m = 500 test points per draw (capped by the pool on the toy datasets) |
| Seed | 20261023; common random numbers across libraries (`SeedSequence([seed, crc32(dgp), n, rep])`) |
| n | 5, 9, 10, 19, 20, 49, 50, 99, 100, 999, 1000 (split); 9 to 99 (jackknife+); 19 to 1000 (CV+, K = 5, 10); 5 to 99 per class (class-conditional); 10, 19, 50, 99 (toy data) |
| alpha | 0.05, 0.1, 0.2, plus the edge levels 1/(n+1) (k = n) and 0.9/(n+1) (k = n + 1, trivial set required) |
| DGPs | Gaussian and heteroscedastic-t regression, tied scores, constant model (jackknife+/CV+), four-class Gaussian classification with two fixed models (`cls_gauss`: anti-informative; `cls_gauss_inf`: Bayes posterior), random splits of scikit-learn's diabetes and digits |
| Size | 1412 units, 6302 cells (3889 library cells), 4348 statistical cells |
| Multiple testing | Holm at FWER 0.05 over all 4348 statistical cells; Benjamini-Yekutieli at FDR 0.05 reported alongside |
| Versions | Python 3.13.1, numpy 2.5.4, scipy 1.18.1, scikit-learn 1.9.1, MAPIE 1.6.0, crepes 0.9.1, puncc 0.9.3, TorchCP 1.2.1, torch 2.14.1+cpu |
| Hardware | Windows 11, AMD64, CPU only |

**How the run was assembled.** Unit ids depend only on the unit, `R`, `m` and the seed,
and every unit is deterministic given its seed. The round-2 run directory therefore
started from the 779 v0.1 units (2026-10-23; 4 workers, 45.2 min plus 2.4 min for the
whole v0.1 run) that no round-2 change touches. Then, with 3 workers:

1. 205 LAC and class-conditional units were re-run for the corrected bracketing, plus 120
   new RAPS units: 18.0 min. Every re-run unit reproduced its v0.1 covered counts and
   error counts exactly (205 of 205).
2. 308 units on the new `cls_gauss_inf` DGP: 8.6 min.

`conformcheck plan` now also probes the middle `n` of each group (v0.1 probed only the
smallest and largest and estimated 20 min for a 45 min run). To repeat the whole study
from scratch, see section 8.

### Statuses

Each cell gets one of the following statuses. When several apply, the most severe wins
(listed from most to least severe):

- **ERROR**: the library crashed.
- **FAIL**: under-coverage (statistical rejection, or a rank deficit found by rank
  recovery or bracketing), or, in a study with `batch_sizes`, sets or intervals that
  change with the batch (end of section 4).
- **LAW_MISMATCH**: the distribution of covered counts differs from the law although
  the mean test alone does not reject.
- **CONSERVATIVE**: over-coverage (statistical rejection, or a rank surplus found by
  rank recovery or bracketing).
- **OVER_REFUSED**: the library raised at a level where a finite valid set exists
  (`k <= n`).
- **REFUSED**: the library raised where `k > n`, which is a valid choice.
- **PASS**: none of the above.

## 2. Headline

At n <= 100, **18 of the 37 library-method rows are flagged** in at least one cell:
the same 15 of the 31 v0.1 rows, plus 3 of the 6 new RAPS rows. Flagged means FAIL,
CONSERVATIVE, LAW_MISMATCH, OVER_REFUSED or ERROR. Behaviour the library documents is
excused, and only that behaviour: MAPIE documents `include_last_label=True` as
conservative, so the CONSERVATIVE cells of the APS and RAPS rows with that setting do not
count. Both rows still count, because they also crash or refuse feasible levels, which
MAPIE does not document.

Of the 3889 library cells:

| Status | Cells |
|---|---|
| PASS | 2533 |
| REFUSED | 572 |
| ERROR | 344 |
| CONSERVATIVE | 235 |
| OVER_REFUSED | 155 |
| FAIL | 48 |
| LAW_MISMATCH | 2 |

Only one row under-covers: MAPIE APS with `include_last_label=False`, which accounts for
all 48 FAIL cells (25 on `cls_gauss`, 23 on `cls_gauss_inf`). On the digits data the same
row over-covers (F1). The other flags are of these kinds:

- over-coverage by exactly one order statistic, from floating-point arithmetic on
  `alpha` or from a non-randomized p-value;
- a randomized set rule that does not match its own score (F10), or the documented
  conservatism of `include_last_label=True`;
- a refusal of a feasible level;
- a crash.

The status columns are the worst status over the row's cells with n <= 100 and n > 100,
copied from [matrix.md](docs/results/default/matrix.md).

| Row | Small n | Large n | What |
|---|---|---|---|
| `mapie/aps/include_last_label=False` | ERROR | FAIL | model-dependent coverage: 0.52-0.57 on `cls_gauss`, 0.74-0.87 on `cls_gauss_inf` (FAIL), 0.96-0.98 on digits (CONSERVATIVE) (F1); also F4 and F7 |
| `mapie/aps/include_last_label=True` | ERROR | CONSERVATIVE | conservative, as documented (0.971 vs 0.900 at n = 1000); also crashes (F7) and refuses feasible levels (F4), which are not documented |
| `mapie/aps/include_last_label=randomized` | ERROR | OVER_REFUSED | matches the exact law where it runs (not rejected; see the uniform-reuse caveat in section 7); crashes when a class is missing from a small calibration set (F7); F4 |
| `mapie/raps/include_last_label=True` | ERROR | CONSERVATIVE | conservative, as documented (0.961 vs 0.900 at n = 1000 on `cls_gauss_inf`); raises at n <= 20 with 4 classes and refuses feasible levels (F9) |
| `mapie/raps/include_last_label=randomized` | ERROR | REFUSED | matches the exact law at its effective calibration size where it runs (not rejected; two caveats in section 7); raises at small n and refuses feasible levels (F9) |
| `mapie/split_abs/default`, `mapie/lac/default`, `mapie/cqr/symmetric` | OVER_REFUSED | OVER_REFUSED | raises for alpha in [1/(n+1), 1/n) (F4) |
| `mapie/cqr/asymmetric` | OVER_REFUSED | REFUSED | raises when n < 2/alpha although the per-side index k' <= n: 5 cells, at n = 9, alpha = 0.2 and n = 19, alpha = 0.1 (F4) |
| `mapie/cv_plus/K=5`, `K=10` | PASS | CONSERVATIVE | lower endpoint one order statistic too high at n = 999, alpha = 0.05 (F5) |
| `crepes/split_abs/default` | CONSERVATIVE | CONSERVATIVE | k + 1 at integer boundaries (F2) |
| `crepes/lac/unsmoothed` | CONSERVATIVE | CONSERVATIVE | same boundary effect for sets, now also seen by bracketing at n = 99 and 999 (F3) |
| `crepes/class_conditional/unsmoothed` | CONSERVATIVE | - | same boundary effect for sets (F3); run at n <= 99 per class only |
| `puncc/raps/rand=True` | LAW_MISMATCH | CONSERVATIVE | the randomized set rule does not match puncc's own RAPS score: 0.990 vs 0.900 on `cls_gauss`, 0.917 vs 0.900 on `cls_gauss_inf` (F10) |
| `puncc/jackknife_plus/K=n` | ERROR | - | crashes on folds of size one, so every cell (F6) |
| `puncc/cv_plus/K=5`, `K=10` | ERROR | ERROR | crash at alpha = 1/(n+1) and on folds of size one; k + 1 at n = 99, 999 (4 CONSERVATIVE cells each) (F6) |
| `torchcp/split_abs/default`, `torchcp/cqr/default` | ERROR | ERROR | crash where k > n instead of returning a trivial interval (F8) |

These rows pass every cell. Some refuse only where `k > n`, which is valid.

- MAPIE jackknife+.
- crepes smoothed LAC and smoothed class-conditional.
- puncc split, CQR, LAC, APS (both settings), deterministic RAPS and class-conditional
  LAC. Its APS and RAPS sets are wrong when fewer test points than classes are
  predicted in one call, which the study grid does not do (F11), and its CQR raises for
  a single test point (F12, a candidate found by the batch-size check).
- TorchCP LAC, APS (both settings), RAPS (both settings) and class-conditional LAC.

## 3. Oracle controls

The reference implementations run through the same adapters, statistics and report
code as the libraries.

**Size.** The reference rows produce:

- 0 Holm rejections in 1010 statistical cells;
- 0 non-PASS cells in 1329 cells (rank recovery, bracketing and the trivial-set checks
  included).

The cell p-value is `2 min(p_mean, p_gof)` of two discrete tests, so it is conservative
by construction and not uniform under the null. The calibration check therefore uses the
exact two-sided mean test alone. It rejects at 0.05 in 20 of 562 exact-law reference
cells (3.6%), against a nominal 5%. This count is descriptive. The cells are not
independent: the alphas of one unit and the reference rows on one DGP use the same
calibration draws (common random numbers), so a binomial test on the count would not
give a valid p-value. The 0 Holm rejections above do not depend on independence.

**Power.** Four deliberately wrong mutants of split regression and of LAC are run. Cells
where a mutant happens to use the correct order statistic are excluded. Examples:
`ceil(n(1-alpha)) = ceil((n+1)(1-alpha))` at n = 9, 19, 99, 999 for alpha = 0.1 and
0.2. The counts below are detections / cells by the Holm test alone and, in brackets, by
any check (adding rank recovery for regression and bracketing for LAC):

| Mutant | n = 5-10 | n = 19-20 | n = 49-50 | n = 99-100 | n = 999-1000 |
|---|---|---|---|---|---|
| split `k_minus_1` | 23/23 (23) | 20/23 (23) | 16/26 (20) | 12/26 (20) | 4/16 (16) |
| split `k_plus_1` | 20/23 (23) | 17/23 (23) | 16/26 (22) | 9/26 (22) | 4/16 (16) |
| LAC `k_minus_1` | 16/16 (16) | 16/16 (16) | 17/18 (18) | 11/18 (18) | 4/16 (16) |
| LAC `k_plus_1` | 16/16 (16) | 16/16 (16) | 17/18 (18) | 10/18 (18) | 4/16 (16) |
| LAC `no_correction_linear` | 16/16 (16) | 14/16 (16) | 13/18 (18) | 9/18 (18) | 4/16 (16) |
| LAC `n_instead_of_n_plus_1` | 8/8 (8) | 6/6 (6) | 9/10 (10) | 2/6 (6) | 0/6 (6) |

The per-n counts for every mutant are in [summary.md](docs/results/default/summary.md).
The statistical test alone loses power above n = 100: one order statistic moves coverage
by 1/(n+1), about 0.001 at n = 999, while the 95% interval half-width there is about
0.0024.

- **Regression.** Rank recovery reads the order statistic off an interval. On the
  continuous-score DGPs it catches every regression mutant cell at every n, including
  n = 1000. On the tied-score DGP a one-step error often selects the same tied value, so
  the output is identical and nothing can detect it; those cells are the gaps in the
  bracketed counts.
- **Classification (new in round 2).** Bracketing places the threshold between the
  largest included and the smallest excluded `1 - p` score among all labels of all test
  points, and maps that to a range of calibration order statistics. A one-step error is
  visible in a repetition whenever a test score falls between `s_(k)` and its neighbour.
  At n = 999-1000 that happened in roughly half of the 200 repetitions, so every LAC
  mutant cell is caught. In v0.1 bracketing was diagnostic only, and a bug hid positive
  offsets (section 6).

## 4. Findings

The coverage figures below are the mean over 200 draws × 500 test points (fewer test
points on the toy datasets), with a 95% t interval from the empirical spread of the 200
covered counts. Holm p-values are adjusted over all 4348 statistical cells, except in
the MAPIE 1.5.0 vs 1.6.0 comparison at the end of this section, which uses its own runs'
family.

Re-check on 2026-10-30: MAPIE 1.6.0 and puncc 0.9.3 are still the latest releases, and
the repros of F1, F9 and F10 give the same output as in round 2. F1 and F9 also
reproduce on MAPIE 1.5.0 (`docs/upstream/` has the issue texts). F11 was found in code
review after round 2; it was already reported upstream in puncc pull request #97. The
batch-size invariance check added afterwards reproduces F11 and found F12; both are
outside the default grid. How MAPIE 1.5.0 differs from 1.6.0 across the whole grid is at
the end of this section.

### F1. MAPIE APS `include_last_label=False` does not follow the law; its coverage follows the model

On the synthetic `cls_gauss` data (anti-informative classifier, see below) it
under-covers by 0.27-0.39 (target minus coverage over its 25 FAIL cells):

| n | alpha | Exact | Observed [95% CI] |
|---|---|---|---|
| 10 | 0.2 | 0.818 | 0.530 [0.524, 0.537] |
| 19 | 0.1 | 0.900 | 0.554 [0.550, 0.558] |
| 99 | 0.05 | 0.950 | 0.572 [0.568, 0.575] |
| 1000 | 0.1 | 0.900 | 0.560 [0.557, 0.563] |

On `cls_gauss_inf` (the same data distribution with the Bayes-posterior classifier, top-1
accuracy 0.708) it still under-covers, by 0.05-0.11, in all 23 cells where it runs on the
base alphas (the cells at n <= 10 are ERROR, F7):

| n | alpha | Exact | Observed [95% CI] | Holm p |
|---|---|---|---|---|
| 19 | 0.2 | 0.800 | 0.750 [0.745, 0.755] | 2e-62 |
| 20 | 0.1 | 0.905 | 0.811 [0.803, 0.818] | 4e-110 |
| 100 | 0.05 | 0.950 | 0.855 [0.850, 0.860] | 0 |
| 999 | 0.1 | 0.900 | 0.792 [0.789, 0.795] | 0 |

On the digits data (top-1 accuracy about 0.96) it over-covers in all 8 cells:

| n | alpha | Exact | Observed [95% CI] | Holm p |
|---|---|---|---|---|
| 10 | 0.2 | 0.818 | 0.964 [0.962, 0.966] | 4e-303 |
| 19 | 0.1 | 0.900 | 0.974 [0.972, 0.976] | 2e-121 |
| 50 | 0.1 | 0.902 | 0.972 [0.971, 0.974] | 0 |
| 99 | 0.2 | 0.800 | 0.959 [0.958, 0.960] | 0 |

Every FAIL cell has Holm p below 1e-60. Coverage does not move with n in any of the three
settings, so this is not a finite-sample effect. On `cls_gauss` and digits it barely
moves with alpha either; on `cls_gauss_inf` it rises with 1 - alpha (0.74, 0.79, 0.85
for alpha = 0.2, 0.1, 0.05 at n = 999) but stays 0.05-0.11 below it.

**Mechanism.** We checked it on the same data against an independent computation and
in MAPIE's source (`conformity_scores/sets/utils.py`). MAPIE's APS calibration scores
are randomized: the cumulative probability up to the true label minus
`U × p(true label)`. With `False`, the test-time rule is deterministic: it keeps the
labels whose cumulative probability stays at or below the threshold, but it always keeps
the top label, since the cut-off is `max(q, smallest cumulative probability)`. The
calibration scores and the prediction rule therefore do not match, and nothing ties
coverage to the order statistic. Dropping the label that crosses the threshold loses
coverage; always keeping the top label adds it. Which effect wins depends on how often
the true label is ranked first:

- with the `cls_gauss` classifier the true label is often ranked low (see below), so the
  rule drops it far more often than alpha allows;
- with the Bayes-posterior classifier the true label is first 71% of the time, and the
  rule still drops it too often, by less;
- with the digits model the sets are mostly the top label alone, so coverage is roughly
  the top-1 accuracy, well above 1 - alpha.

The installed docstring says that `True` and `False` "may result in a coverage higher
than 1 - alpha". The digits cells fit that sentence. The two synthetic settings do not:
there `False` gives lower coverage, which a user cannot know in advance without
evaluating the model. Round-2 hypothesis 8 predicted over-coverage on `cls_gauss_inf`;
it is refuted (section 5).

**The `cls_gauss` classifier is anti-informative.** Its fixed weights
(`models.FixedClassifier`) do not line up with the class means of the DGP
(`data.CLS_MEANS`). On 100,000 test draws its top-1 accuracy is 0.118, below the 0.25 of
chance. The true label is ranked first, second, third and last in 11.8%, 23.1%, 23.1% and
42.0% of draws. The exact laws hold for any fixed model, so the law-based findings are
unaffected, but this choice maximizes the size of model-dependent effects (F1, F10).
`cls_gauss_inf` was added in round 2 for that reason: it ranks the true label first,
second, third and last in 70.8%, 21.3%, 5.4% and 2.5% of draws.

**Related settings.**

- `include_last_label=True` is CONSERVATIVE in every cell where it runs: 0.971
  [0.970, 0.972] against 0.900 at n = 1000 on `cls_gauss`, 0.958 [0.956, 0.959] on
  `cls_gauss_inf`, and 0.992 against 0.900 at n = 99 on digits. MAPIE documents this.
- `"randomized"` matches the exact law wherever it runs, on all three datasets: 0.901
  [0.899, 0.904] against 0.900 at n = 999 on `cls_gauss`, 0.900 [0.898, 0.903] at
  n = 1000 on `cls_gauss_inf`, and 0.900 [0.896, 0.905] at n = 99 on digits.

Repros: `mapie__aps__include_last_label-False__coverage.py` and
`mapie__aps__include_last_label-True__coverage.py` (on `cls_gauss`).

### F2. crepes regression uses order statistic k + 1 at integer boundaries (over-coverage)

`WrapRegressor.predict_int` computes the index as `int((1 - confidence)(n + 1))` in
floating point, and `1 - 0.9` evaluates to `0.09999999999999998`. Wherever
`(n + 1) × alpha` is an integer, the index is one too small. The interval then uses the
(k+1)-th smallest score instead of the k-th.

On the continuous-score data (`reg_gauss`, `reg_hetero_t`, diabetes), rank recovery saw
this in 200 of 200 draws in every cell where `(n + 1) alpha` is an integer and alpha is
0.1 or 0.2:

- n = 9, 19, 49, 99, 999 (diabetes: n = 19, 99, the toy sizes);
- the edge level alpha = 1/(n+1) at n = 5 and n = 1000.

On the tied-score DGP (`reg_tied`) the k-th and (k+1)-th smallest scores are often the
same value, so the error is visible only in the draws where they differ: 200 of 200 at
n = 5 (edge level) and n = 9, alpha = 0.1, but only 2 to 29 of 200 in the other
flagged cells (for example 20 of 200 at n = 19, alpha = 0.2), and in none at n = 49 and
99 with alpha = 0.1. There, crepes returns infinite intervals where the k = n-th score
gives a finite valid one.

It did not appear at the paired n = 10, 20, 50, 100, 1000, or at alpha = 0.05.
`1 - 0.95` rounds upward, so alpha = 0.05 is unaffected.

The over-coverage is 1/(n+1). Examples:

| n | alpha | Exact | Observed [95% CI] | Holm p |
|---|---|---|---|---|
| 19 | 0.1 | 0.900 | 0.949 [0.943, 0.956] | 3e-43 |
| 9 | 0.2 | 0.800 | 0.901 [0.886, 0.915] | 6e-64 |
| 999 | 0.1 | 0.900 | 0.903 [0.900, 0.905] | 1 (rank recovery only) |

The cells are flagged as CONSERVATIVE, not FAIL: the intervals remain valid but are
wider than necessary. The pattern matches DESIGN hypothesis 1 exactly.

Repro: `crepes__split_abs__default__rank.py`. At n = 9, alpha = 0.2 it uses order
statistic 9 instead of 8.

### F3. crepes unsmoothed classification is conservative at the same boundaries

`crepes/lac/unsmoothed` and `crepes/class_conditional/unsmoothed` are CONSERVATIVE at
the same integer boundaries. Examples on the synthetic data:

| Row | n | alpha | Exact | Observed [95% CI] |
|---|---|---|---|---|
| `crepes/lac/unsmoothed` | 19 | 0.1 | 0.900 | 0.947 [0.940, 0.954] |
| `crepes/lac/unsmoothed` | 9 | 0.2 | 0.800 | 0.894 [0.881, 0.908] |
| `crepes/class_conditional/unsmoothed` (n per class) | 19 | 0.1 | 0.900 | 0.949 [0.946, 0.953] |

On the digits data at n = 19, alpha = 0.1, `crepes/lac/unsmoothed` gives 0.948.

**Mechanism.** The unsmoothed set is `{y : p(y) >= 1 - confidence}`, computed in
floating point, with the non-randomized p-value `p = (#{s_i >= s} + 1)/(n + 1)`. In
exact arithmetic, wherever `(n + 1) alpha` is an integer, `p >= alpha` keeps every label
whose score is at most the (k+1)-th smallest calibration score, one more than the law's
k-th. In floating point the comparison is against `1 - confidence`, and which boundary
cells are affected depends on how that rounds:

- `1 - 0.9 = 0.09999999999999998` and `1 - 0.8 = 0.19999999999999996` fall below alpha,
  so the boundary cells at alpha = 0.1 and 0.2 (n = 9, 19, 49, 99, 999) use k + 1.
- `1 - 0.95 = 0.050000000000000044` lies above 0.05, which excludes the p-values that sit
  exactly at 0.05. The boundary cells at alpha = 0.05 (n = 19, 99, 999) therefore use
  the correct k and PASS, with bracketing offset 0 in every draw. Exact arithmetic would
  affect them too.
- At the edge level alpha = 1/(n+1) (k = n), `1 - confidence` falls below alpha at
  n = 5, 9 and 1000 in this grid, and those cells use k + 1. At the other n it lies
  above, and the cells PASS.

So the flagged cells are decided by floating-point rounding, as in F2, on top of the
non-strict inequality. The smoothed rows pass every cell, for example 0.900 at n = 999,
alpha = 0.1.

**Bracketing (round 2).** The order statistic is now also read off the sets. It is
k + 1 in exactly the cells the mechanism above predicts, and 0 in every draw elsewhere:

- in 168 to 200 of 200 draws at n <= 99 (per class for the class-conditional row). The
  lowest counts are on digits at n = 99 (168 at alpha = 0.2, 182 at alpha = 0.1); the
  synthetic datasets give 183 to 200.
- in 94 to 147 of 200 draws at n = 999, alpha in {0.1, 0.2}, where the statistical test
  has no power (Holm p = 1; for example 0.8996 against 0.9000 on `cls_gauss`), and in
  116 and 200 of 200 at the edge level n = 1000 on `cls_gauss` and `cls_gauss_inf`. The
  other draws show no offset because no test score fell between the two order
  statistics, not because the right one was used.

Repro: `crepes__lac__unsmoothed__coverage.py` (n = 9, alpha = 0.2).

### F4. MAPIE refuses feasible levels alpha in [1/(n+1), 1/n)

MAPIE's split regressor, LAC and APS classifiers and symmetric CQR raise ValueError
("Number of samples of the score is too low ... must be lower than the number of
samples") at alpha = 1/(n+1). That level has `k = n`, and a finite valid set exists. The
cause is a check that requires `n >= 1/alpha` rather than `(n+1)(1-alpha) <= n`.

For the split regressor, LAC and symmetric CQR this is OVER_REFUSED at alpha = 1/(n+1)
at every n from 5 to 1000. The three APS rows are OVER_REFUSED there from n = 10 to
1000. At n = 5 and 9, and at n = 10 on one of the two synthetic DGPs, the APS cell is
ERROR instead, because the crash of F7 is the more severe status. The refusal is not
unsafe, but the user gets no set at all.

The asymmetric CQR variant is different. It applies the check to alpha/2, so it raises
whenever n < 2/alpha. At alpha = 1/(n+1) the per-side index k' exceeds n, so its
refusal there is valid (REFUSED). It over-refuses only when 1/(n+1) <= alpha/2 < 1/n,
where `k' = ceil((n+1)(1 - alpha/2)) = n` is feasible. In this grid that is 5 cells:
n = 9 with alpha = 0.2, and n = 19 with alpha = 0.1, on the DGPs where those sizes run.

**Related: `allow_infinite_bounds=True`.** `SplitConformalRegressor.predict_interval`
documents this option as allowing infinite bounds. With it set, the MAPIE 1.6.0 split
regressor still raises where k > n instead of returning (-inf, inf). The message says to
"set unbounded=True", which is an internal argument the public option does not forward
to. This is REFUSED, not unsafe. (MAPIE 1.5.0 instead returns finite, under-covering
intervals there: FAIL, see "MAPIE 1.5.0 vs 1.6.0" below.) `CrossConformalRegressor`
honours the option.

Repros:

- `mapie__split_abs__default__raises.py`
- `mapie__lac__default__raises.py`
- `mapie__cqr__symmetric__raises.py`
- `mapie__cqr__asymmetric__raises.py`
- `mapie__aps__include_last_label-*__raises-2.py`
- `manual__mapie__split_abs__allow_infinite_bounds.py` (hand-written)

### F5. MAPIE CV+ lower endpoint off by one at n = 999, alpha = 0.05 (over-coverage)

With the constant model, CV+ is exactly split conformal on all n points (DESIGN 3.4), so
both endpoints must use the k-th smallest |y|. At n = 999, alpha = 0.05, for both K = 5
and K = 10, the lower endpoint uses 951 instead of 950 in 200 of 200 draws. The upper
endpoint is correct.

Coverage is 0.9508 [0.9491, 0.9526] against 0.9500. Monte Carlo cannot see this; only
rank recovery does.

The likely cause is floating point in MAPIE's lower-quantile level
`alpha_ref = (1 - 2 alpha) × reverse + alpha` used for the two-sided "plus" quantiles.
No other cell of either row is affected, and jackknife+ passes everywhere.

Repro: `mapie__cv_plus__K-5__rank.py` and `K-10`, deterministic. It prints lower 951,
upper 950, expected 950.

### F6. puncc CV+ and jackknife+ crash in three settings and are off by one at boundaries

- **Every fold of size one crashes.** `CVPlus` raises
  `TypeError: object of type 'numpy.float64' has no len()` whenever a fold holds a
  single point. That covers `K = n` (jackknife+), so all 66 jackknife+ cells are ERROR,
  and also `K = 10` at n = 19.
- **alpha = 1/(n+1) crashes.** At that level the quantile level `(1 - alpha)(1 + 1/n)`
  equals 1, and puncc raises
  `ValueError: All coordinates of [q] must be in the open interval (0, 1)`. This happens
  at n = 20, 49, 50, 99, 100, 999 for K = 5 and K = 10, although k = n is feasible.
- **One order statistic too high.** At n = 99 and n = 999 with alpha in {0.1, 0.2}, both
  endpoints use k + 1 in 200 of 200 draws. The likely cause is floating point in
  `(1 - alpha)(1 + 1/n)`, as in F2. Coverage moves by 1/(n+1), for example 0.909
  [0.905, 0.914] against 0.900 at n = 99.

All six puncc repros were re-run under puncc's declared `numpy<2` (Python 3.12, numpy
1.26.4) and reproduce there; see `puncc_numpy1_recheck.txt`.

Repros:

- `puncc__jackknife_plus__K-n__raises.py`
- `puncc__cv_plus__K-10__raises.py` (fold of size one)
- `puncc__cv_plus__K-5__raises.py` and `puncc__cv_plus__K-10__raises-2.py` (q = 1)
- `puncc__cv_plus__K-5__rank.py` and `puncc__cv_plus__K-10__rank.py`

### F7. MAPIE APS crashes when a class is missing from a small calibration set

At n = 5 (33 of 200 draws on `cls_gauss`, 32 on `cls_gauss_inf`), n = 9 (1 and 3 of 200)
and n = 10 (0 and 1 of 200), the calibration labels can contain only two of the four
classes. MAPIE then infers a binary target and raises "Invalid conformity score for
binary target". It does this although the prefit classifier declares four classes. One
failed draw marks the whole cell ERROR.

Repro: `mapie__aps__include_last_label-*__raises.py`. Seed 3 at n = 5 raises.

### F8. TorchCP split regression and CQR crash where k > n

At every cell with k > n, for example n = 19, alpha = 0.045, `SplitPredictor.predict`
raises `AttributeError: 'float' object has no attribute 'shape'`. The threshold is the
Python float `torch.inf`, not a tensor.

The design predicted a trivial interval with a warning (hypothesis 4). TorchCP's
classifiers return full sets correctly in the same situation. Everywhere else, both
TorchCP regression rows are exact, including on the diabetes data.

Repros: `torchcp__split_abs__default__raises.py` and `torchcp__cqr__default__raises.py`.

### F9. MAPIE RAPS ignores `size_raps`, calibrates on n - ceil(0.1 n) points and needs n >= 31 with 4 classes (round 2)

`RAPSConformityScore` documents `size_raps` (default 0.2) as the share of the
conformalization data held out to tune lambda and k_reg. In MAPIE 1.6.0,
`SplitConformalClassifier.conformalize` calls `set_external_attributes` without it, which
resets `size_raps` to None. scikit-learn's `StratifiedShuffleSplit` then uses its default
test share, 0.1. A user who passes `RAPSConformityScore(size_raps=0.5)` gets a hold-out of
10 points at n = 100, not 50, and finds `size_raps` set to None on their own object.
Repro: `manual__mapie__raps__size_raps_ignored.py` (deterministic; it reads only public
attributes of the user's score object).

Consequences seen in the study:

- **Effective calibration size.** In every repetition MAPIE calibrated on exactly
  `n - ceil(0.1 n)` points (89 at n = 99, 900 at n = 1000; column `effective_n` in
  `cells.csv`). The randomized rule matches the exact law at that size in all 26 cells
  where it runs, on all three datasets (for example 0.9005 [0.8982, 0.9029] against
  0.9001 at n = 1000 on `cls_gauss_inf`). Hypothesis 6 is discussed in section 5.
- **It raises at small n.** The stratified hold-out needs at least one point per class
  and at least two points per class overall. With 4 classes it raises in every
  repetition at n <= 20 ("The test_size = 2 should be greater or equal to the number of
  classes = 4", or "The least populated classes in y have only 1 member"), and with the
  10 digits classes at n <= 50. These exceptions come from scikit-learn and do not name
  the cause in MAPIE's terms; the matrix records them as ERROR (52 cells per row).
- **It refuses levels that are feasible.** MAPIE's level check runs on the hold-out
  size: it requires `1/alpha <= ceil(0.1 n)`. That refuses alpha = 0.1 and 0.05 at
  n = 49 and 50, and alpha = 0.05 at n = 99 and 100, although `k_eff <= n_eff`. These
  are 12 OVER_REFUSED cells per row on the two synthetic DGPs: 8 at n = 49-50 and 4 at
  n = 99-100.
- `include_last_label=True` is conservative, as for APS and as documented: 0.961
  [0.960, 0.963] against 0.900 at n = 1000 on `cls_gauss_inf`.

None of this makes MAPIE's RAPS sets invalid where they are returned. The finding is a
silently ignored parameter, plus a minimum sample size that the user meets as a
scikit-learn error.

Generated repros: `mapie__raps__include_last_label-*__raises*.py` (the level check and
the two scikit-learn errors) and `mapie__raps__include_last_label-True__coverage.py`.

### F10. puncc randomized RAPS: the set rule does not match puncc's own score (over-coverage, round 2)

`puncc/raps/rand=True` (lambda = 0.1, k_reg = 1) is CONSERVATIVE in 63 cells and
LAW_MISMATCH in 2, and the size of the effect depends on the model:

| Data | n | alpha | Exact | Observed [95% CI] | Holm p |
|---|---|---|---|---|---|
| `cls_gauss` | 19 | 0.1 | 0.900 | 0.990 [0.988, 0.992] | 0 |
| `cls_gauss` | 1000 | 0.2 | 0.800 | 0.980 [0.979, 0.980] | 0 |
| `cls_gauss_inf` | 99 | 0.1 | 0.900 | 0.917 [0.913, 0.921] | 1e-10 |
| `cls_gauss_inf` | 1000 | 0.2 | 0.800 | 0.827 [0.824, 0.830] | 6e-103 |
| digits | 99 | 0.1 | 0.900 | 0.903 [0.898, 0.907] | 1 |

**Mechanism.** puncc's calibration score (`api.nonconformity_scores.raps_score`) is the
regularized cumulative mass up to the true label minus `U × p(label)`: only the
probability term is randomized. The prediction rule (`api.prediction_sets.raps_set`)
removes the last candidate label with probability
`excess / (p_L + lambda × 1[L > k_reg])`. The extra `lambda` in the denominator makes
the removal less likely than the score implies whenever the boundary label is ranked
beyond `k_reg`, so labels enter the set more often than `score <= tau` allows. The
reference implementation by the RAPS authors (github.com/aangelopoulos/conformal_classification,
`conformal.py`, function `gcq`) divides by `p_L` alone. The effect is largest with the
anti-informative `cls_gauss` model, where the boundary label is often ranked low, and
vanishes on digits, where the boundary label is usually ranked first. With lambda = 0
(APS) the two rules agree, and `puncc/aps/rand=True` passes every cell.

**Adapter cross-check.** The standalone repro
`manual__puncc__raps__set_rule_vs_score.py` calls the two public puncc functions directly
with one probability vector `(0.45, 0.30, 0.15, 0.10)` and `tau = 0.95`. Over 200,000
uniforms, label 2 is in `raps_set` 40.1% of the time, while `raps_score(label 2) <= tau`
never holds (its score lies in [0.95, 1.10] and equals 0.95 only at U = 1). It reproduces
under numpy 2.5.4 and under puncc's declared `numpy<2` (numpy 1.26.4, Python 3.12). The
sets remain valid (they over-cover), but they are larger than RAPS needs, which works
against the purpose of the regularization. TorchCP's randomized RAPS, whose set is
`score <= tau` with the same score, passes every cell.

Repros: `manual__puncc__raps__set_rule_vs_score.py` and the generated
`puncc__raps__rand-True__coverage.py` (0.954 against 0.833 at n = 5, alpha = 0.2); both
were re-checked under `numpy<2`.

### F11. puncc APS and RAPS sets are capped at the number of test points (found 2026-10-30, outside the study grid)

Already reported upstream: puncc pull request
[#97](https://github.com/deel-ai/puncc/pull/97), opened 2026-10-07 by another contributor
and open on 2026-10-30, describes the same line and fix. conformcheck found it
independently; `docs/upstream/` holds a supporting comment for #97, not a new issue.

`deel.puncc.api.prediction_sets.raps_set`, which `APS` and `RAPS` use for prediction with
and without randomization, sets the number of labels to
`min(#{labels below tau} + 1, pred_len)`, where `pred_len` is the number of test points
in the call, not the number of classes. Two consequences:

- **One test point gets at most the top label.** Predicting points one at a time (as in
  online use) returns the top label alone without randomization, and the top label or an
  empty set with randomization. In the repro (a fitted `LogisticRegression` on four Gaussian
  classes, n = 1000, alpha = 0.1, 200 test points), `APS(rand=False)` and
  `RAPS(rand=False)` give coverage 0.610 one point at a time against 1.000 and 0.985 for
  the same points predicted in one batch; 0 of 200 sets agree.
- **Crash with large tau.** When every label is below tau and the batch has more points
  than classes, the index `L - 1` equals the number of classes and the randomized branch
  raises `IndexError` (for example `raps_set` with tau = 5 on 10 points of 4 classes).

The study did not see this: it predicts 500 test points per call, more than the number
of classes, and a tau above every label's regularized mass needs `k > n`, where puncc
refuses the level. The PASS results of puncc APS and deterministic RAPS (section 2) hold
only for batches larger than the number of classes. The fix is to cap `L` at the number
of classes. The repro `manual__puncc__aps_raps__set_size_capped_by_batch.py` uses only
the public `deel.puncc.classification` API; it reproduces under numpy 2.5.4 and under
`numpy<2` (numpy 1.26.4, Python 3.12).

### F12. puncc CQR raises for a single test point (candidate, found 2026-10-30 by the batch-size check)

`CQR.predict` on one test point raises `RuntimeError: Each Y_pred must contain lower
and higher quantiles predictions, respectively.` The same point predicted together with
at least one other works. `DualPredictor.predict` (`deel/puncc/api/prediction.py`)
stacks the two quantile predictions into an `(m, 2)` array and then calls `squeeze`, so
`m = 1` gives shape `(2,)`; `cqr_interval` (`api/prediction_sets.py`) requires a 2-D
array with two columns. Online use, one point at a time, is impossible with the
documented `DualPredictor` pattern. Coverage is not affected: the call fails loudly.

The repro `manual__puncc__cqr__single_test_point.py` uses only the public API
(`DualPredictor`, `deel.puncc.regression.CQR`, two scikit-learn `QuantileRegressor`
models) and reproduces under numpy 2.5.4 and under `numpy<2` (numpy 1.26.4, Python
3.12; `repros/puncc_numpy1_recheck.txt`). A search of puncc's issues and pull requests
(terms "Y_pred", "squeeze", "single", "CQR") on 2026-10-30 found no report of it. It is
labelled a candidate because the mechanism was read off the source and the repro, not
discussed with the maintainers. Filed as puncc#100 on 2026-11-07
([docs/upstream.md](docs/upstream.md)).

### F13. MAPIE randomized RAPS `_compute_v_parameter` denominator is wrong for `L >= k* + 2` (confirmed 2026-12-14 in `full-aps-raps`)

In the completed high-power `full-aps-raps` slice (`R = 2000`, `m = 1000`, `cls_gauss_inf`,
`n in {99, 999}`; [docs/results/full-aps-raps](docs/results/full-aps-raps)),
`mapie/raps/include_last_label=randomized` rejects its exact `n_eff = n - ceil(0.1 n)`
`BetaBinomial` law in two cells:

| n | n_eff | alpha | Exact | Observed [95% CI] | p_mean | p_gof | Holm p (124 cells) | Status |
|---|---|---|---|---|---|---|---|---|
| 99 | 89 | 0.1 | 0.9000 | 0.9011 [0.8996, 0.9026] | 0.14 | 1.1e-4 | 0.021 | LAW_MISMATCH |
| 999 | 899 | 0.05 | 0.9500 | 0.9514 [0.9510, 0.9519] | 7.8e-11 | 2.2e-38 | 4.4e-36 | CONSERVATIVE |

The default study (`R = 200`, `m = 500`) measured the same `0.9514` mean at `n = 999,
alpha = 0.05` without the power to reject it. At `n = 999, alpha = 0.05`, the covered-count
distribution exhibits a heavy right tail (`std = 10.97` vs exact `10.01`; draws with
`>= 975` covered: 40 observed vs 5.46 expected; `>= 980`: 13 observed vs 0.48 expected).

**Mechanism.** MAPIE's RAPS calibration score (`conformity_scores/sets/aps.py` and
`raps.py`) for a true label at 1-based rank `o` is
`sum_{j<=o} p_(j) + lambda * max(0, o - k*) - U * p_(o)`: only `p_(o)` is randomized. The
exact test-time removal threshold matching this score is `V = (score_L - tau) / p_L`.
Instead, `RAPSConformityScore._compute_v_parameter` (`raps.py`, lines 509-514) divides by
`p_L - lambda * max(0, L - k*) + lambda * 1[L > k*]`. For `L <= k* + 1` the two extra
terms cancel and the denominator equals `p_L`. For `L >= k* + 2` it drops to
`p_L - lambda * (L - k* - 1)`, which produces two distinct failure modes:

- **Negative denominator (over-coverage).** When `p_L < lambda * (L - k* - 1)`, the
  denominator is negative, so `V < 0` and `V - U <= eps` always holds: MAPIE never drops
  the boundary label. On `cls_gauss_inf` MAPIE tunes `lambda* = 0.5` in every draw; at
  `n = 999, alpha = 0.05`, whenever the 100-point tuning hold-out selects `k* = 2` (9.4%
  of draws), test points reaching `L = 4` hit `denom = p_4 - 0.5 < 0`, shifting coverage
  in those draws up by ~1.2 percentage points and creating the heavy right tail. At
  `n = 99, alpha = 0.1`, the 10-point hold-out selects `k* = 1` (3.2% of draws) or
  `k* = 2` (39.9%), shifting `k* = 1` draws up by +3.57 percentage points.
- **Shrunk positive denominator (under-coverage).** When
  `0 < p_L - lambda * (L - k* - 1) < p_L`, the denominator is positive but smaller than
  `p_L`, inflating `V` so MAPIE drops the boundary label too often (violating the `1 - alpha`
  guarantee).

**Causal ablation and cross-check.** Re-running MAPIE 1.6.0 on the identical `R = 2000`
draws with ONLY `_compute_v_parameter` replaced by `(score_L - tau) / p_L` eliminates
both rejections completely, ruling out the oracle's `n_eff` law, the stratified hold-out
split, and uniform reuse as causes:

- `n = 999, alpha = 0.05` (study seed `20261023`, `R = 2000`): original MAPIE `0.951446`
  (`std = 10.97`, `p_mean = 7.8e-11`, `p_gof = 2.2e-38`) vs fixed `V` `0.950341`
  (`std = 10.12`, `p_mean = 0.13`, `p_gof = 0.32`). Draws with `k* >= 3` (1813/2000) are
  bit-for-bit identical; draws with `k* = 2` (187/2000) drop from `0.962439` to `0.950626`
  (`-0.0118`).
- `n = 999, alpha = 0.05` (fresh independent seed `20261214`, `R = 2000`): original MAPIE
  `0.951746` (`p_mean = 1.2e-14`, `p_gof = 1.3e-32`) vs fixed `V` `0.950474`
  (`p_mean = 0.034`, `p_gof = 0.40`); `k* >= 3` (1802/2000) bit-for-bit identical, `k* = 2`
  (198/2000) drops from `0.963121` to `0.950283` (`-0.0128`).
- `n = 99, alpha = 0.1` (study seed `20261023`, `R = 2000`): original MAPIE `0.90109`
  (`std = 33.84`, `p_mean = 0.14`, `p_gof = 1.1e-4`) vs fixed `V` `0.89954`
  (`std = 32.58`, `p_mean = 0.53`, `p_gof = 0.67`); `k* >= 3` (1140/2000) bit-for-bit
  identical, `k* = 1` (63/2000) drops from `0.92862` to `0.89290` (`-0.0357`).

In the DESIGN 8.2 adapter cross-check, passing the string shorthand
`conformity_score="raps"` to `SplitConformalClassifier` produces identical arrays to
`RAPSConformityScore()` in 30 of 30 draws (including `k* = 2` draws; also pinned in
`tests/test_adapters.py`). The standalone repro
`manual__mapie__raps__v_parameter_denominator.py` demonstrates both branches directly
(over-coverage: `1.0000` vs `0.5855` at `lam = 0.5, k* = 2, L = 4, tau = 1.95`;
under-coverage: `0.3347` vs `0.6021` at `lam = 0.1, k* = 1, L = 3, tau = 1.00`) and
end-to-end through `SplitConformalClassifier` (`n = 999, alpha = 0.05`: 1,315 of 20,000
test sets differ from MAPIE's own calibration score rule, shifting coverage from `0.9465`
to `0.9559`). Not yet filed upstream.

### Batch-size invariance check (run 2026-10-30)

A conformal method must give a test point the same set whichever other test points share
the call. The study runner can now check this (`conformcheck.batch`, DESIGN section 3.3,
item 5): with `batch_sizes` set, each repetition's test points are predicted again in
consecutive chunks of each size and in one shuffled call, and compared with the full
batch. Deterministic rows must match exactly (intervals within the rank tolerance);
randomized rows get a fresh seed per chunk and a paired t-test per mode on the
per-repetition differences in mean set size and coverage, with Holm across the 60
randomized cells. A status that changes (a chunk raises where the full batch does not)
counts as a difference in both.

The built-in study `batch` (`src/conformcheck/studies/batch.toml`; fingerprint
`6d65bfbb8486cd53`, seed 20261030) ran every adapter with R = 20 draws × m = 20 test
points, chunk sizes 1, 3 and 7 plus a shuffled call, on `reg_gauss` and `cls_gauss`:
split rows at n = 9 and 100, jackknife+ at n = 10, CV+ (K = 5, 10) at n = 20 and
class-conditional rows at 9 points per class, alphas 0.1, 0.2 and the edge levels. 86
units, 3.3 min on 4 workers, same versions as section 1. Results are in
[docs/results/batch](docs/results/batch) (`matrix.md`, section "Batch-size
invariance"). Its coverage cells are far too small to be a conformance result and are
not used here.

- **235 cells had an output to compare; 25 are not invariant, all in puncc.**
- **F11 reproduced** in all 20 cells of puncc APS and RAPS, deterministic and
  randomized. One point at a time, the deterministic sets differ from the full batch in
  every point of every draw (400 of 400 in each of the 10 cells), with mean set size
  2.98 to 3.00 labels smaller and coverage 0.87 to 0.89 lower. Chunks of 3 (fewer points
  than the 4 classes) cut the mean size by 1.08 to 1.10. Chunks of 7 and the shuffled
  call give identical sets: every chunk of 7 holds at least 4 points. The randomized
  rows show the same pattern (size 2.54 to 3.00 smaller
  one point at a time; Holm p at most 5.2e-14), while chunks of 7 and the shuffled call
  moved the mean set size by at most 0.08.
- **New: F12.** puncc CQR raises in 20 of 20 draws when predicting one point at a time,
  in all 5 of its cells; chunks of 3 and 7 and the shuffled call match the full batch.
- **Invariant:** every MAPIE, crepes and TorchCP row, puncc split, LAC,
  class-conditional and CV+, and every reference row. None of the 50 other randomized
  cells was rejected (the smallest Holm-adjusted p is 0.35, a reference APS cell).
- **Not compared:** cells where the full batch and every mode refuse or raise. MAPIE's
  split and classification rows had an output in 2 to 5 of their 7 cells (refusals at
  n = 9 and at the edge levels, F4 and F9); puncc jackknife+ in none (it crashes, F6);
  puncc CV+ in 2 of 4.

With 20 draws the randomized test resolves a change in mean set size of a few tenths of
a label, not a small one; the deterministic comparison has no such limit.

### MAPIE 1.5.0 vs 1.6.0 (run 2026-10-30)

The default study's 13 MAPIE rows ran again under MAPIE 1.5.0 and 1.6.0, in two venvs
pinned from `uv.lock` that differ only in the mapie pin (`scripts/mapie_versions.sh`;
865 units each, 0 errors). The fresh 1.6.0 run reproduced the committed round-2 records:
324 of 324 MAPIE units have identical raw results. (Of the 541 reference-control units,
10 differ, all in the rank diagnostics of deliberately broken `split_abs` controls; their
covered counts and statuses are unchanged.) Each version run contains only the MAPIE
and reference rows, so its Holm family, and "Holm-rejected" below, is that run's 2590
statistical cells (788 MAPIE, 1802 reference and mutant controls), not the 4348 of the
full study. With that smaller family the 1.6.0 MAPIE statuses equal the committed
full-family ones (0 cells change status). Under 1.5.0, 161 of the 324 units differ, 156
cells change status, and **13 of 13 MAPIE rows are flagged at n <= 100, against 9 of 13
under 1.6.0** (results in `docs/results/mapie-versions/`):

- **Finite intervals where k > n (25 + 43 cells, FAIL under 1.5.0).** CV+ (K = 5, 10)
  and jackknife+ with the constant model, and the split regressor with
  `allow_infinite_bounds=True`, returned finite intervals where only (-inf, inf) is
  valid. The lowest coverage was 0.828 against 1 (split, `reg_gauss`, n = 5,
  alpha = 0.1); jackknife+ covered 0.902 at n = 9, alpha = 0.05. MAPIE 1.6.0 returns
  infinite bounds for CV+ and jackknife+ (PASS) and raises for the split regressor
  (REFUSED, F4). These four rows are the ones 1.6.0 no longer flags. The change comes
  from a rewrite of `_compute_regression_quantile` in `mapie/utils.py`, which the 1.6.0
  release notes do not mention.
- **One order statistic too high (87 cells, CONSERVATIVE under 1.5.0).** LAC (26 cells,
  bracket +1), symmetric and asymmetric CQR (26 and 17, rank +1 in 199-200 of 200 draws),
  and randomized APS and RAPS (14 and 4, Holm-rejected) over-covered; all PASS under
  1.6.0. The largest excess was 0.909 against 0.800 (asymmetric CQR, `diabetes`, n = 19,
  alpha = 0.2), and LAC covered 0.894 and 0.905 against 0.800 at n = 9. The study does
  not record interval widths; a rank +1 means every interval used the next larger score,
  so 1.5.0's sets and intervals were one order statistic wider.
- **Unchanged:** F1 (one cell is LAW_MISMATCH under 1.5.0, coverage 0.774 against
  0.800, and FAIL under 1.6.0 at 0.750), F4 apart from its `allow_infinite_bounds`
  paragraph (FAIL under 1.5.0, first bullet), F5, F7 and F9, and the documented
  conservatism of `include_last_label=True`.

### Time-series wrappers: statsforecast, sktime, darts (run 2026-11-09)

Outside the default grid, `conformcheck.testing.check_split_regressor` was run through
small adapters for three forecasting libraries. Each adapter gives the library the
calibration residuals as an i.i.d. series and a forecaster that always returns 0, so the
exact BetaBinomial law applies; this tests the calibration step only, not serial
dependence. Scripts, cell records and per-cell tables are in
[docs/results/newlib-2026-11-09](docs/results/newlib-2026-11-09/README.md). In every
library 0 of 12 reference cells were rejected and all 12 `k - 1` mutant cells were caught.

- **statsforecast 2.1.1 under-covers at small n.** 32 of 52 library cells rejected (Holm
  over 76), plus all 14 cells with k > n; n = 9, alpha = 0.1: 0.821 against 0.900. The
  quantile has no (n + 1) correction; the fix (PR #1246) is on `main` but in no release.
  With the tutorial's `n_windows=2`, 20,000 i.i.d. series cover 0.637 at 90%. Filed as
  statsforecast#1349, closed by a maintainer on 2026-11-12 without a change.
- **sktime 1.3.0**: three known open defects reproduce on the release (#10757, #10758,
  #10766), including `empirical_residual` covering 0.056 at 90%.
- **darts 0.48.1 is exact where k <= n** (0 of 34 cells rejected, 0 of 3,410 rank-scan
  pairs off). Where k > n it returns a finite interval covering n/(n + 1) without an
  error, a low-severity defect by the rule applied to MAPIE 1.5.0; darts chose it in
  PR #3227.

### Prediction-powered inference: ppi_py (run 2026-11-21)

A study outside the conformal grid, pre-registered in DESIGN section 15: the exact
finite-sample coverage of `ppi_py` 0.2.3's mean intervals when 20-200 human labels are
combined with judge labels, as in LLM evaluations. Truth `Y ~ Bernoulli(pi)`, a binary judge
with sensitivity = specificity = `acc`, and N = 10,000 unlabelled judge labels whose mean is
exactly the judge's expected rate. The labelled sample is then a 4-cell multinomial, so the
coverage is exact: every outcome's interval is computed by the library and the probabilities
of the covering outcomes are summed as exact rationals (at most 2.5e-11 left unevaluated per
cell). Grid: n in {20, 50, 100, 200}, acc in {0.7, 0.8, 0.9, 0.95}, pi in {0.02, 0.1, 0.3,
0.5}, alpha in {0.1, 0.05}. Results, the full map and repros are in
[docs/results/ppi](docs/results/ppi/README.md).

That normal intervals under-cover near 0 and 1 at small n is known (Brown, Cai and
DasGupta 2001 for Wald), and the PPI and PPI++ guarantees are asymptotic. The contribution
is the exact map of where it happens at these label counts. Cells below nominal by more than
one point, of 64 per method:

| alpha | PPI (`lam=1`) | PPI++ (default `lam=None`) | Wald (labels only) | Clopper-Pearson (labels only) |
|---|---|---|---|---|
| 0.1 | 29 | 50 | 48 | 0 |
| 0.05 | 28 | 45 | 40 | 0 |

- **PPI** is below nominal at n = 20 in 14 of 16 (acc, pi) cells and, for judges with
  accuracy up to 0.9, covers 0.899 or more by n = 200. A better judge makes small samples
  worse: with acc = 0.95 and pi < 0.5, coverage at 90% is 0.59-0.62 at n = 20, and at
  pi = 0.02 still 0.849 at n = 100 and 0.884 at n = 200. With probability `acc^n` no
  labelled pair disagrees; the rectifier then has zero variance and the interval collapses onto the
  judge mean, which misses `pi` whenever the judge is biased.
- **PPI++** is lower than PPI in 62 of 64 cells with pi <= 0.1 and below nominal at n = 200
  in all 8 of them (0.853-0.889 at 90%). When every label is 0 its tuned lambda is 0 (up to
  rounding) and the interval collapses onto 0, so coverage is at most `1 - (1 - pi)^n`
  (0.33 at n = 20, pi = 0.02). At pi = 0.02 it tracks the label-only Wald interval, and
  with acc = 0.95 falls below it (0.853 vs 0.890 at n = 200).
- **Wald** is below nominal in 48 of 64 cells at 90% (12 of 16 (n, pi) cells; it ignores
  the judge), including pi = 0.1 at n = 200 (0.880); **Clopper-Pearson** in none.

A Monte Carlo check (20,000 raw draws passed one at a time to the library, six cells fixed
before the run) agrees with the exact values in all 18 comparisons. With the unlabelled
judge count drawn from Binomial(N, mu) instead of fixed at its expectation, coverage
moves by at most 0.005 in five of the six cells; at n = 20, acc = 0.95, pi = 0.5 it drops
from 0.983 to 0.946 (PPI) and from 0.890 to 0.859 (PPI++). Holding the judge mean fixed
can therefore overstate coverage where the interval rests on the unlabelled term alone
(no labelled disagreement, unbiased judge). Shortfalls of several points do not come from
it; cells within half a point of the threshold could change status (only six cells were
checked).

One library bug turned up while reading the source, outside the study: with the default
`lam=None`, `ppi_mean_ci(..., alternative="larger")` returns the two-sided interval (the
recursive call drops `alternative`); a standalone repro is in
`docs/results/ppi/repros/manual__ppi_alternative.py`. Not reported upstream.

## 5. Pre-registered hypotheses

| # | Hypothesis | Verdict |
|---|---|---|
| 1 | crepes regression is conservative by one order statistic at integer boundaries | **Confirmed** (F2). Exactly the predicted cells (n in {9, 19, 49, 99, 999}, alpha in {0.1, 0.2}), not the paired n, plus the edge level alpha = 1/(n+1) at n = 5 and 1000. |
| 2 | crepes unsmoothed classification is conservative at integer boundaries | **Partly confirmed** (F3). Conservative at the boundary cells with alpha = 0.1 and 0.2, and the smoothed rows pass. The hypothesis said the effect "holds in exact arithmetic too". That is true of the rule, but the prediction failed at alpha = 0.05: floating-point rounding of `1 - 0.95` spares the boundary cells there (n = 19, 99, 999), and they PASS. Which cells are flagged is decided by rounding, as for hypothesis 1. |
| 3 | MAPIE APS `True` conservative, `False` under-covers, `"randomized"` passes | **Partly refuted: model-dependent** (F1). `True` is conservative and `"randomized"` passes in every cell where they run (both are also affected by F4 and F7). "Passes" means not rejected: MAPIE reuses its calibration uniforms at test time, which this design cannot detect (section 7). `False` under-covers on both synthetic models but over-covers on digits. It does not follow the law in either direction. |
| 4 | k > n behaviour differs, and all libraries are valid | **Partly refuted.** puncc refuses (valid). crepes returns trivial sets (valid, with a warning). MAPIE refuses even with `allow_infinite_bounds=True` on the split regressor (F4). TorchCP regression crashes (F8), while its classifiers return full sets. |
| 5 | MAPIE asymmetric CQR has coverage (2k' - (n+1))/(n+1) | **Confirmed where it runs.** For example 0.9177 [0.9124, 0.9230] against 0.92 at n = 49, alpha = 0.1, with rank recovery exact per side. It over-refuses some feasible levels (F4). |
| 6 | MAPIE RAPS follows the law with n_eff = n - ceil(0.2 n) | **Refuted in its number, confirmed in its form once F13 is accounted for** (F9, F13). MAPIE holds out ceil(0.1 n), not ceil(0.2 n), because `size_raps` is ignored (DESIGN 14.1, confirmed by `effective_n` in every draw). In the default study (`R = 200`), 0 of 26 cells reject any of the three candidate sizes (`raps_neff.md`). In the completed `full-aps-raps` slice (`R = 2000, m = 1000`, `docs/results/full-aps-raps/raps_neff.md`), `n = 99, alpha = 0.2` rejects nominal `n = 99` (Holm `p = 0.013`) while passing `n_eff = 89` (`p = 0.84`). The two cells that reject `n_eff` (`n = 99, alpha = 0.1` and `n = 999, alpha = 0.05`) are caused by MAPIE's `_compute_v_parameter` denominator bug (F13): fixing only that denominator restores exact `BetaBinomial` agreement at `n_eff = n - ceil(0.1 n)` (`p_gof = 0.67` and `0.32`). |
| 7 | TorchCP float32 creates ties at large n | **No evidence.** TorchCP LAC, APS and RAPS pass at n = 1000 (and at R = 2000 in `full-aps-raps`), and LAC bracketing (which now sees both directions) gives offset 0 in every draw. |
| 8 (round 2) | MAPIE APS `False` over-covers on `cls_gauss_inf` | **Refuted** (F1). It under-covers by 0.05-0.11 in all 23 cells where it runs. |
| 9 (round 2) | Randomized RAPS passes in puncc and TorchCP; MAPIE `randomized` passes against n - ceil(0.1 n); MAPIE `True` is conservative | **Partly refuted.** TorchCP passes everywhere (including `full-aps-raps`), MAPIE `True` is conservative, puncc's randomized RAPS over-covers (F10), and MAPIE `randomized` fails its `n_eff` law in `full-aps-raps` at `n = 99, alpha = 0.1` and `n = 999, alpha = 0.05` due to the `_compute_v_parameter` denominator bug (F13). |
| 10 (round 2) | Bracketing confirms the crepes boundary effect at large n and finds no offset in the other LAC rows | **Confirmed** (F3). k + 1 in the boundary cells with alpha in {0.1, 0.2}, including n = 999 (not at alpha = 0.05, see hypothesis 2); offset 0 in every draw of MAPIE, puncc and TorchCP LAC and of the reference. |
| 11 (ppi) | PPI is below nominal wherever no judge disagreement is likely (`acc^n >= alpha`, pi != 0.5), and never at pi = 0.5 | **Partly confirmed.** All 15 predicted cells are below nominal, but PPI at pi = 0.5 also falls below in 6 of 32 cells (n <= 50, acc <= 0.9; lowest 0.8675 at 90%). |
| 12 (ppi) | PPI++ inherits Wald's zero-count failure: below nominal at pi = 0.02 for n <= 100, and lower than PPI in most cells with pi <= 0.1 | **Confirmed.** 24 of 24 cells below nominal; the bound `1 - (1 - pi)^n` holds in all 128 cells; lower than PPI in 62 of 64. |
| 13 (ppi) | Wald is below nominal at pi = 0.02 for every n and at pi = 0.1 for n <= 50; Clopper-Pearson never below 1 - alpha | **Partly confirmed.** Wald at pi = 0.02 is below nominal in 28 of 32 cells; the other 4 are one (n, alpha) cell, n = 200 and alpha = 0.1, repeated over acc (Wald ignores the judge); it covers 0.8904, short by 0.0096, inside the one-point margin. pi = 0.1, n <= 50: 16 of 16. Clopper-Pearson is never below (lowest margin +0.005). |
| 14 (ppi) | At pi in {0.3, 0.5} and n >= 100, PPI and PPI++ are within a point of nominal | **Partly refuted.** PPI fails in 1 of 32 cells (0.879 at n = 100, acc = 0.95, pi = 0.3), PPI++ in 3 of 32 (0.886-0.890 at n = 100, pi = 0.3). |

## 6. Checks against adapter mistakes

- **Documented usage.** `tests/test_adapters.py` compares the adapter's output with the
  library's documented usage, written out by hand, on the same data. This covers 27 of
  the 37 adapters, including every adapter behind a finding:
  - MAPIE: split regression (both modes), LAC, APS (all three settings), RAPS (both
    settings), symmetric and asymmetric CQR, CV+ (K = 5, 10);
  - crepes: split regression, unsmoothed LAC, unsmoothed class-conditional;
  - puncc: split regression, CQR, CV+ (K = 5, 10), jackknife+ (the documented call raises
    the same `TypeError`), APS and RAPS (both settings). CQR and APS/RAPS are also compared
    on a single test point (F11, F12);
  - TorchCP: LAC, split regression, CQR.

  The other 10 adapters are checked for shapes, determinism and, for the cross methods,
  the order statistic with a constant model. A hand-written call follows the same
  documented pattern as the adapter, so this check shows that the adapter adds no
  slicing, seeding or label-mapping mistake; it is not an independent check of the
  library. The generated repros reuse the same call patterns, so they are not an
  independent check either. The independent checks are the laws, the reference rows and
  the cross-checks below.
- **Standalone repros.** Every finding was reproduced by a script that does not import
  conformcheck. Those scripts call the public API directly with a fixed model.
- **F1 cross-check.** MAPIE's sets were compared with an independent APS computation on
  the same data, and the randomized calibration scores were inspected directly.
- **F9, F10 and F13 cross-checks.** F9 is read off the user's own `RAPSConformityScore`
  object. F10 compares two public puncc functions with each other on fixed inputs, so it
  does not depend on how the adapter calls `RAPS`. F13 is verified against MAPIE's string
  shorthand `conformity_score="raps"` (30/30 identical draws, pinned in
  `tests/test_adapters.py`), by paired causal ablation on two independent seeds
  (`R = 2000` each), and by a standalone score-vs-set repro.
- **Determinism.** The 205 units re-run in round 2 reproduced their v0.1 covered counts
  exactly, so one run directory can hold v0.1 and round-2 units. A rerun of the `batch`
  study on 2026-11-06 wrote the same results in all 86 units, randomized rows included.
- **Bracketing bug (round 2).** `diagnostics.bracket_rank` put the lower end of the
  bracket at `#{s <= a}` instead of `#{s < a} + 1` (with `a` the largest included test
  score). It could never report a positive offset: in v0.1 the `k_plus_1` LAC mutant had
  offset 0 in every draw. Bracketing was diagnostic only in v0.1, so no published status
  depended on it. It is fixed and tested in both directions, and the LAC units were
  re-run.
- **TorchCP CQR artifact (v0.1).** The first v0.1 report showed 7 FAIL cells for
  `torchcp/cqr` on the diabetes data. They came from conformcheck's rank tolerance
  (`1e-6 × |q|`), which was too tight for a float32 interval endpoint near 150 minus a
  float64 prediction. The tolerance now scales with the magnitude of the endpoints, and
  those cells pass. This was a bug in conformcheck, not in TorchCP.
- **Review corrections (v0.1).** Coverage intervals are empirical t intervals; the
  headline excuses a documented row only for its documented status; the size check is a
  count without a binomial p-value. Two earlier pipeline errors (hidden one-sided
  off-by-ones in interval half-widths; a zero-variance t-test) were fixed before the v0.1
  run. See CHANGELOG and the git history.

## 7. Limitations

- **Monte Carlo power falls with n.** With R = 200 and m = 500, a one-order-statistic
  error is statistically invisible above roughly n = 100 (section 3). Rank recovery
  covers split regression, CQR and CV+/jackknife+ with the constant model; bracketing now
  covers LAC and class-conditional LAC. APS and RAPS have neither: their deterministic
  set rules differ between libraries (whether the label that crosses the threshold is
  included), so an offset would grade a convention, and their randomized rules use
  uniforms drawn inside the library. A one-step error in an APS or RAPS implementation at
  n = 1000 would be missed. The `full` study (R = 2000, m = 1000) has more power but was
  not run in full. Its APS and RAPS slice is the built-in study `full-aps-raps`
  (n = 99 and 999, `cls_gauss_inf`; cuts listed in its header), completed across all 34 of
  34 units (21 units on 2026-11-21 plus the 13 remaining `n = 99` units resumed under the
  identical locked Python 3.12.10 environment on 2026-12-14, fingerprint
  `5063981f5b1bd3eb`; [docs/results/full-aps-raps](docs/results/full-aps-raps)). Across
  all 124 statistical cells, the 4 reference control rows have 0 non-PASS cells in 40
  cells (0 Holm rejections in 32 statistical cells). Because `full-aps-raps` has no mutant
  controls, its power is computed, not measured: the 80%-power shift at n = 999 and
  alpha = 0.05 to 0.2 is about 0.00095 to 0.00175 against a one-step shift of 0.0010, so a
  one-step error is detectable at alpha = 0.05 but not reliably at 0.1 or 0.2. At this
  resolution, every TorchCP APS/RAPS row (4/4), every puncc APS row (2/2), puncc
  deterministic RAPS, and MAPIE randomized APS match their default-study PASS/REFUSED
  verdicts across both `n = 99` and `n = 999`. The sole departure from the default study
  is `mapie/raps/include_last_label=randomized`, which is flagged in two cells:
  `n = 99, alpha = 0.1` (`LAW_MISMATCH`, coverage `0.9011` vs `0.9000`, Holm `p = 0.021`)
  and `n = 999, alpha = 0.05` (`CONSERVATIVE`, coverage `0.9514` vs `0.9500`, Holm
  `p = 4.4e-36`). Both are now resolved and confirmed as **F13** (section 4).
- **Tests on the mean.** The exact law is tested through the mean of covered counts and
  a goodness-of-fit test on their distribution. Rows whose law is only a bound (CV+ and
  jackknife+ with a real model) or a mean (asymmetric CQR, smoothed p-values) get a
  one-sided t-test or a mean test only. A library could have the right mean and the
  wrong spread there.
- **One-sided cells cannot flag over-coverage.** Deterministic APS and RAPS have atoms
  in their score distributions, so they are tested one-sided. This hides large
  over-coverage, for example at n = 1000, alpha = 0.1 on `cls_gauss_inf`:
  - puncc APS `rand=False` covers 0.995;
  - puncc RAPS `rand=False` covers 0.982.

  Both are valid. TorchCP's deterministic APS and RAPS cover 0.898 and 0.900 in the same
  cell, so puncc's deterministic sets are much wider than needed, but the oracle does not
  grade this.
- **The model shapes effect sizes, and for F1 the direction.** Laws hold for any fixed
  model, so the law-based findings do not depend on the classifier. The two
  model-dependent findings (F1, F10) were run on three models: anti-informative,
  Bayes-optimal and an accurate logistic regression on digits. Their sizes differ by an
  order of magnitude between them.
- **MAPIE RAPS law caveat.** MAPIE's hold-out split is stratified by label, so the kept
  calibration points are not a uniformly random subset of the n points, and the n_eff
  law is exact only up to the effect of fixed class counts. No cell rejected it.
- **MAPIE reuses its uniforms (randomized APS and RAPS).** With an integer
  `random_state`, which is how the adapter and most users call it, MAPIE draws the
  calibration uniforms from a fresh `RandomState(seed)` and the test-time tie-break
  uniforms from another fresh `RandomState(seed)`. Test point i therefore reuses
  calibration point i's U, for i < min(n, m). This is checked directly by
  `test_mapie_aps_reuses_calibration_uniforms_at_test_time`. The exact law assumes
  independent uniforms, so it is only approximately MAPIE's law. In a scratch simulation
  of randomized APS on `cls_gauss_inf` (60,000 draws per setting) in which every test
  point shares its U with a calibration point, coverage was 0.844 against 0.833 at
  n = 5, alpha = 0.2, 0.808 against 0.800 at n = 9, alpha = 0.2, and 0.902 against 0.900
  at n = 19, alpha = 0.1; with independent uniforms it matched the law. In the study at most
  min(n, m) of the m = 500 test points share a U, and the effect is far below what
  R = 200 resolves. For these rows, "matches the exact law" means "not rejected", not
  "exact".
- **MAPIE randomized RAPS: `k_star = int(lambda)` during lambda tuning.** The
  `L >= k* + 2` denominator bug in `RAPSConformityScore._compute_v_parameter` (noted as
  untested in round 2) is now confirmed in `full-aps-raps` and documented as **F13**
  (section 4). Separately, we note without having traced its full effect that during
  `_find_lambda_star`, MAPIE sets `k_star = int(lambda)` (`raps.py`, `_add_regularization`
  line 470), which evaluates to `0` for every candidate `lambda in [0.001, 0.01, 0.1,
  0.2, 0.5]`.
- **CV+ bounds where K does not divide n.** Barber et al. (2021, Thm 4) assume folds of
  equal size n/K. The `lower` cells of CV+ with a real model at n = 19, 49, 99 and 999
  apply the same formula with n/K as a fraction, which is an extrapolation. All of those
  cells pass, so no result depends on it.
- **A single seed.** The run uses one seed and one machine (Windows, CPU). The
  deterministic findings (F2, F4, F5, F6, F8, F9 and the F10 mechanism) do not depend on
  the seed. The statistical ones have Holm p far below the threshold.
- **Batch-size invariance was checked at a small size only.** The check is opt-in
  (`batch_sizes`); the default study ran without it, and the `batch` study covers two
  synthetic DGPs, a few `n` and 20 draws of 20 points. A batch dependence that appears
  only at other sizes, on other data or in a branch these draws do not reach would be
  missed.
- **puncc under numpy 2.** puncc declares `numpy<2`, and the main run used numpy 2.5.4
  through a lockfile override. Every puncc finding was re-checked under numpy 1.26.4, but
  the PASS cells of puncc were not.
- **Not covered:**
  - time-series methods (ACI, EnbPI), weighted conformal and conformal risk control;
  - GPU runs;
  - class-conditional methods on the digits data;
  - Mondrian/conditional regression;
  - RAPS with lambda and k_reg other than 0.1 and 1 (puncc, TorchCP).
- **CI before 0.2.0.** Before the 0.2.0 release no CI run had happened (no pull
  request or manual run), so the results up to 0.2.0 were tested locally only. The
  workflow has run on every push to `main` since (Linux Python 3.11 and 3.13, Windows
  Python 3.13).
- **Library versions move.** These are statements about MAPIE 1.6.0, crepes 0.9.1,
  puncc 0.9.3 and TorchCP 1.2.1. Re-run `conformcheck repro --verify` against newer
  versions before citing a finding.
- **Prediction-powered inference study.** One judge model (sensitivity = specificity,
  independent of anything else), the judge mean held at its expectation with N = 10,000
  (section 4 gives the size of that effect on six cells), two-sided mean intervals only,
  `ppi_py` 0.2.3 only. The exact numbers are conditional on these choices; a judge whose
  errors depend on the item, or other estimands (quantiles, regression), are not covered.

## 8. Reproducing

From scratch (about an hour of wall time on 3 to 4 workers; resumable):

```sh
uv sync --all-extras
uv run conformcheck plan --study default
uv run python scripts/run_study.py --study default --out runs/default --workers 3
uv run conformcheck report runs/default
uv run conformcheck repro runs/default --verify
uv run python scripts/raps_neff.py runs/default --out runs/default/raps_neff.md
```

The MAPIE 1.5.0 vs 1.6.0 comparison (about 45 minutes on 4 workers; resumable):
`bash scripts/mapie_versions.sh`, which writes `runs/mapie-versions-default/`.

The ppi_py study (about 40 minutes on 4 workers; resumable):
`uv run python scripts/ppi_study.py --out runs/ppi --to docs/results/ppi`.

The batch-size invariance study (about 4 minutes on 4 workers):
`uv run python scripts/run_study.py --study batch --out runs/batch --workers 4`, then
`uv run conformcheck report runs/batch`.

To rebuild the report from the committed per-unit records without re-running, gunzip
`docs/results/default/units.jsonl.gz` into `runs/default/units.jsonl`, copy
`run.json` next to it, and run `conformcheck report runs/default`.
