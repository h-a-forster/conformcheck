# MAPIE RAPS: which calibration size does the coverage follow?

Row `mapie/raps/include_last_label=randomized`, cells where MAPIE returned sets in every repetition. Each column tests the covered counts against the exact split law (mean and goodness-of-fit, Bonferroni within the cell) at a candidate calibration size; Holm at 0.05 within each column. Entry: exact coverage / Holm p (**rejected** in bold).

| dgp | n | alpha | n used (adapter) | observed | nominal n | n - ceil(0.1 n) | n - ceil(0.2 n) |
|---|---|---|---|---|---|---|---|
| cls_gauss_inf | 99 | 0.2 | 89 | 0.8013 | **0.8000 / 0.013** | 0.8000 / 0.84 | 0.8000 / 1 |
| cls_gauss_inf | 99 | 0.1 | 89 | 0.9011 | **0.9000 / 2e-10** | **0.9000 / 0.00086** | 0.9000 / 1 |
| cls_gauss_inf | 999 | 0.2 | 899 | 0.8004 | 0.8000 / 1 | 0.8000 / 1 | 0.8000 / 1 |
| cls_gauss_inf | 999 | 0.1 | 899 | 0.9003 | 0.9000 / 1 | 0.9000 / 1 | 0.9000 / 1 |
| cls_gauss_inf | 999 | 0.05 | 899 | 0.9514 | **0.9500 / 3e-46** | **0.9500 / 2.2e-37** | **0.9500 / 2.4e-23** |

Holm rejections per candidate: nominal n: 3 of 5, n - ceil(0.1 n): 2 of 5, n - ceil(0.2 n): 1 of 5
