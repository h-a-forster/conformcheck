"""Generate publication-grade figures for README.md from committed study results.

Reads only committed derived data under ``docs/results/`` and writes PNGs to
``docs/figures/``. Run with::

    uv run python scripts/make_figures.py
"""

from __future__ import annotations

import csv
import gzip
import json
import math
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

from conformcheck import laws
from conformcheck.report import DOCUMENTED_STATUSES, SYMBOL, worst

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs" / "results" / "default"
FULL_APS_RAPS_DIR = ROOT / "docs" / "results" / "full-aps-raps"
PPI_DIR = ROOT / "docs" / "results" / "ppi"
OUT_DIR = ROOT / "docs" / "figures"

# Consistent scientific typography and clean white style
plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.facecolor": "#FFFFFF",
        "figure.facecolor": "#FFFFFF",
        "savefig.facecolor": "#FFFFFF",
        "text.color": "#0F172A",
        "axes.labelcolor": "#1E293B",
        "xtick.color": "#334155",
        "ytick.color": "#334155",
    }
)

# Colorblind-safe, high-contrast status palette for Figure 1
STATUS_STYLE: dict[str, tuple[str, str]] = {
    "PASS": ("#D1FAE5", "#065F46"),
    "REFUSED": ("#E2E8F0", "#475569"),
    "OVER_REFUSED": ("#FEF3C7", "#92400E"),
    "CONSERVATIVE": ("#DBEAFE", "#1E40AF"),
    "LAW_MISMATCH": ("#EDE9FE", "#5B21B6"),
    "FAIL": ("#DC2626", "#FFFFFF"),
    "ERROR": ("#1E293B", "#FFFFFF"),
    "NONE": ("#F8FAFC", "#CBD5E1"),
}

# Finding tags from REPORT.md section 4, mapped to library rows
FINDING_NOTE: dict[str, str] = {
    "mapie/aps/include_last_label=False": "F1, F4, F7",
    "mapie/aps/include_last_label=True": "F4, F7 (C*)",
    "mapie/aps/include_last_label=randomized": "F4, F7",
    "mapie/cqr/asymmetric": "F4",
    "mapie/cqr/symmetric": "F4",
    "mapie/cv_plus/K=10": "F5 (n=999)",
    "mapie/cv_plus/K=5": "F5 (n=999)",
    "mapie/lac/default": "F4",
    "mapie/raps/include_last_label=True": "F9 (C*)",
    "mapie/raps/include_last_label=randomized": "F9",
    "mapie/split_abs/default": "F4",
    "crepes/class_conditional/unsmoothed": "F3",
    "crepes/lac/unsmoothed": "F3",
    "crepes/split_abs/default": "F2",
    "puncc/cv_plus/K=10": "F6",
    "puncc/cv_plus/K=5": "F6",
    "puncc/jackknife_plus/K=n": "F6",
    "puncc/raps/rand=True": "F10",
    "torchcp/cqr/default": "F8",
    "torchcp/split_abs/default": "F8",
}

LIB_TITLES: dict[str, str] = {
    "mapie": "MAPIE 1.6.0",
    "crepes": "crepes 0.9.1",
    "puncc": "puncc 0.9.3",
    "torchcp": "TorchCP 1.2.1",
    "reference": "Oracle controls (subset)",
}

CONTROL_ROWS_SHOWN = (
    "reference/split_abs/default",
    "reference/lac/default",
    "reference/split_abs/k_minus_1",
    "reference/lac/k_plus_1",
)


def _load_default_cells() -> list[dict[str, str]]:
    with (DEFAULT_DIR / "cells.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _pretty_method(row: str) -> str:
    _, method, variant = row.split("/", 2)
    return method if variant == "default" else f"{method} ({variant})"


def make_conformance_matrix(cells: list[dict[str, str]], meta: dict) -> None:
    """Figure 1: full 37-row library conformance matrix + representative oracle controls."""
    ns = sorted({int(c["n"]) for c in cells})
    by_row_n: dict[tuple[str, int], list[str]] = defaultdict(list)
    for c in cells:
        by_row_n[(c["row"], int(c["n"]))].append(c["status"])

    rows_meta = meta["rows"]
    lib_order = ["mapie", "crepes", "puncc", "torchcp"]
    groups: list[tuple[str, list[dict]]] = [
        (lib, [r for r in rows_meta if r["library"] == lib]) for lib in lib_order
    ]
    ctrl_lookup = {r["row"]: r for r in rows_meta if r["library"] == "reference"}
    groups.append(("reference", [ctrl_lookup[k] for k in CONTROL_ROWS_SHOWN]))

    # Build y-positions with small gaps between library blocks
    y_items: list[tuple[float, str, dict]] = []
    y = 0.0
    gap = 0.72
    header_h = 0.78
    for gi, (lib, grp) in enumerate(groups):
        if gi > 0:
            y += gap
        y_items.append((y, "header", {"lib": lib, "count": len(grp)}))
        y += header_h
        for r in grp:
            y_items.append((y, "row", r))
            y += 1.0
    total_h = y

    fig_h = max(11.4, total_h * 0.275 + 2.2)
    fig, ax = plt.subplots(figsize=(11.8, fig_h), dpi=220)

    n_cols = len(ns)
    small_end = sum(n <= 100 for n in ns)
    col_x = [i + (0.28 if i >= small_end else 0.0) for i in range(n_cols)]
    grid_right = col_x[-1] + 1.0
    note_x = grid_right + 0.25

    ax.set_xlim(-4.65, grid_right + 2.35)
    ax.set_ylim(total_h + 0.45, -1.65)
    ax.axis("off")

    # Column headers
    ax.text(
        (col_x[0] + col_x[small_end - 1] + 1.0) / 2,
        -1.35,
        "Small n  (n ≤ 100, headline scope)",
        ha="center",
        va="center",
        fontsize=9.0,
        fontweight="bold",
        color="#334155",
    )
    ax.text(
        (col_x[small_end] + col_x[-1] + 1.0) / 2,
        -1.35,
        "Large n",
        ha="center",
        va="center",
        fontsize=9.0,
        fontweight="bold",
        color="#334155",
    )
    ax.plot(
        [col_x[0] + 0.05, col_x[small_end - 1] + 0.95],
        [-1.02, -1.02],
        color="#CBD5E1",
        lw=1.0,
    )
    ax.plot(
        [col_x[small_end] + 0.05, col_x[-1] + 0.95],
        [-1.02, -1.02],
        color="#CBD5E1",
        lw=1.0,
    )
    ax.text(
        -0.18,
        -0.55,
        "Library / method (variant)",
        ha="right",
        va="center",
        fontsize=9.0,
        fontweight="bold",
        color="#0F172A",
    )
    for x, n in zip(col_x, ns, strict=True):
        ax.text(
            x + 0.5,
            -0.55,
            str(n),
            ha="center",
            va="center",
            fontsize=8.6,
            fontweight="bold",
            color="#334155",
        )
    ax.text(
        note_x,
        -0.55,
        "Finding",
        ha="left",
        va="center",
        fontsize=8.8,
        fontweight="bold",
        color="#0F172A",
    )

    # Vertical separator between small n and large n
    sep_x = col_x[small_end - 1] + 1.14
    ax.plot([sep_x, sep_x], [-1.0, total_h - 0.15], color="#94A3B8", lw=0.9, ls="--", zorder=1)

    for y_pos, kind, payload in y_items:
        if kind == "header":
            lib = payload["lib"]
            label = LIB_TITLES[lib]
            if lib == "reference":
                ctl = meta["controls"]["size"]
                label += (
                    f" — {ctl['reference_nonpass_cells']}/{ctl['reference_cells']:,} "
                    "non-PASS across all reference cells"
                )
            ax.plot(
                [-4.6, grid_right + 2.15],
                [y_pos - 0.15, y_pos - 0.15],
                color="#E2E8F0",
                lw=0.9,
            )
            ax.text(
                -4.6,
                y_pos + 0.30,
                label,
                ha="left",
                va="center",
                fontsize=9.2,
                fontweight="bold",
                color="#0F172A",
            )
            continue

        row_key = payload["row"]
        flagged = payload["library"] != "reference" and payload["small_n_undocumented"] in {
            "FAIL",
            "CONSERVATIVE",
            "LAW_MISMATCH",
            "OVER_REFUSED",
            "ERROR",
        }
        ax.text(
            -0.18,
            y_pos + 0.5,
            _pretty_method(row_key),
            ha="right",
            va="center",
            fontsize=8.4,
            fontweight="bold" if flagged else "normal",
            color="#0F172A" if flagged else "#334155",
        )
        excused = DOCUMENTED_STATUSES.get(row_key, frozenset())
        for x, n in zip(col_x, ns, strict=True):
            sts = by_row_n.get((row_key, n))
            st = worst(sts) if sts else "NONE"
            bg, fg = STATUS_STYLE[st]
            rect = mpatches.FancyBboxPatch(
                (x + 0.06, y_pos + 0.08),
                0.88,
                0.84,
                boxstyle="round,pad=0.0,rounding_size=0.10",
                facecolor=bg,
                edgecolor="#FFFFFF",
                linewidth=0.6,
                zorder=2,
            )
            ax.add_patch(rect)
            sym = "·" if st == "NONE" else SYMBOL[st] + ("*" if st in excused else "")
            ax.text(
                x + 0.5,
                y_pos + 0.5,
                sym,
                ha="center",
                va="center",
                fontsize=7.8 if sym.endswith("*") else 8.2,
                fontweight="bold" if st in {"FAIL", "ERROR", "LAW_MISMATCH"} else "normal",
                color=fg,
                zorder=3,
            )
        note = FINDING_NOTE.get(row_key, "")
        if payload["library"] == "reference":
            note = "control (exact)" if "default" in row_key else "mutant (caught)"
        if note:
            is_fail_note = note.startswith("F1,") or "k_minus_1" in row_key
            ax.text(
                note_x,
                y_pos + 0.5,
                note,
                ha="left",
                va="center",
                fontsize=8.0,
                color="#B91C1C" if is_fail_note else "#475569",
                fontweight="bold" if note.startswith("F1,") else "normal",
            )

    # Title and subtitle
    h = meta["headline"]
    fig.suptitle(
        "Default Study Conformance Matrix (37 Library-Method Rows, Worst Status per n)",
        fontsize=13.0,
        fontweight="bold",
        y=0.985,
        color="#0F172A",
    )
    fig.text(
        0.5,
        0.961,
        f"{h['rows_small_n_flagged']} of {h['rows']} rows flagged at n ≤ 100 "
        f"(R = {meta['study']['reps']}, m = {meta['study']['test_points']}, "
        f"{meta['statistical_cells']:,} statistical cells, Holm FWER {meta['study']['fwer']}; "
        "0/1,329 reference false alarms)",
        ha="center",
        va="center",
        fontsize=9.3,
        color="#475569",
    )

    # Legend strip at bottom
    legend_items = [
        ("P", "PASS", "Pass (exact law)"),
        ("R", "REFUSED", "Refused (valid, k > n)"),
        ("O", "OVER_REFUSED", "Over-refused (feasible k ≤ n)"),
        ("C", "CONSERVATIVE", "Conservative (over-covers / k+1)"),
        ("L", "LAW_MISMATCH", "Law mismatch (spread differs)"),
        ("F", "FAIL", "Fail (under-covers)"),
        ("E", "ERROR", "Error (crash)"),
    ]
    handles = [
        mpatches.Patch(
            facecolor=STATUS_STYLE[st][0],
            edgecolor="#94A3B8",
            linewidth=0.6,
            label=f"{sym}: {desc}",
        )
        for sym, st, desc in legend_items
    ]
    fig.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.022),
        ncol=4,
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#E2E8F0",
        fontsize=8.4,
        handlelength=1.2,
        columnspacing=1.3,
    )
    fig.text(
        0.5,
        0.004,
        "C*: conservative as documented by MAPIE (include_last_label=True); excused only for C. "
        "Dot (·): not run at that n.",
        ha="center",
        va="bottom",
        fontsize=8.0,
        color="#64748B",
    )

    fig.subplots_adjust(top=0.935, bottom=0.075, left=0.02, right=0.98)
    out = OUT_DIR / "conformance_matrix.png"
    fig.savefig(out, dpi=220, bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)
    print(f"wrote {out}")


def _lookup_series(
    cells: list[dict[str, str]], row: str, dgp: str, alpha: str, ns: list[int]
) -> tuple[list[int], list[float], list[float], list[float]]:
    by_n = {
        int(c["n"]): c
        for c in cells
        if c["row"] == row and c["dgp"] == dgp and c["alpha"] == alpha and c["coverage"] != ""
    }
    xs, cov, lo, hi = [], [], [], []
    for idx, n in enumerate(ns):
        if n in by_n:
            c = by_n[n]
            xs.append(idx)
            cov.append(float(c["coverage"]))
            lo.append(float(c["ci_low"]))
            hi.append(float(c["ci_high"]))
    return xs, cov, lo, hi


def _plot_ci(
    ax: plt.Axes,
    xs: list[int],
    cov: list[float],
    lo: list[float],
    hi: list[float],
    *,
    label: str,
    color: str,
    marker: str = "o",
    ls: str = "-",
    lw: float = 1.8,
    ms: float = 5.2,
    zorder: int = 4,
) -> None:
    yerr = [
        [max(0.0, c - l_val) for c, l_val in zip(cov, lo, strict=True)],
        [max(0.0, h_val - c) for c, h_val in zip(cov, hi, strict=True)],
    ]
    ax.errorbar(
        xs,
        cov,
        yerr=yerr,
        label=label,
        color=color,
        marker=marker,
        linestyle=ls,
        linewidth=lw,
        markersize=ms,
        capsize=2.5,
        elinewidth=1.1,
        zorder=zorder,
    )


def make_findings_coverage(cells: list[dict[str, str]]) -> None:
    """Figure 2: three-panel deep dive into F1 (MAPIE APS), F2 (crepes), F10 (puncc RAPS)."""
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 5.0), dpi=220)
    alpha = "1/10"

    # --- Panel A: F1 MAPIE APS include_last_label=False ---
    ax = axes[0]
    ns_a = [10, 19, 20, 49, 50, 99, 100, 999, 1000]
    exact_a = [math.ceil((n + 1) * Fraction(9, 10)) / (n + 1) for n in ns_a]
    ax.plot(
        range(len(ns_a)),
        exact_a,
        color="#0F172A",
        ls="--",
        lw=1.3,
        label="Exact law k/(n+1)",
        zorder=2,
    )
    for row, dgp, label, color, marker, ls in [
        (
            "mapie/aps/include_last_label=randomized",
            "cls_gauss_inf",
            "MAPIE randomized (Bayes)",
            "#0D9488",
            "s",
            "-",
        ),
        (
            "mapie/aps/include_last_label=False",
            "digits",
            "False — digits (top-1 ≈ 0.96)",
            "#2563EB",
            "^",
            "-",
        ),
        (
            "mapie/aps/include_last_label=False",
            "cls_gauss_inf",
            "False — Bayes (top-1 = 0.71)",
            "#EA580C",
            "o",
            "-",
        ),
        (
            "mapie/aps/include_last_label=False",
            "cls_gauss",
            "False — weak (top-1 = 0.12)",
            "#DC2626",
            "D",
            "-",
        ),
    ]:
        xs, cov, lo, hi = _lookup_series(cells, row, dgp, alpha, ns_a)
        _plot_ci(ax, xs, cov, lo, hi, label=label, color=color, marker=marker, ls=ls)
    ax.set_title(
        "A.  MAPIE APS (F1): model-dependent coverage",
        fontsize=10.2,
        fontweight="bold",
        loc="left",
        pad=8,
    )
    ax.set_xticks(range(len(ns_a)))
    ax.set_xticklabels([str(n) for n in ns_a], fontsize=8.3)
    ax.set_xlabel("Calibration size n  (n ≤ 9: ERROR, F7)", fontsize=9.0)
    ax.set_ylabel("Observed coverage  (α = 0.1, 95% CI)", fontsize=9.2)
    ax.set_ylim(0.50, 1.02)
    ax.grid(axis="y", color="#E2E8F0", lw=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="center right",
        bbox_to_anchor=(0.99, 0.35),
        fontsize=7.6,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        framealpha=0.96,
    )

    # --- Panel B: F2 crepes floating-point integer-boundary sawtooth ---
    ax = axes[1]
    ns_b = [9, 10, 19, 20, 49, 50, 99, 100, 999, 1000]
    exact_b = [math.ceil((n + 1) * Fraction(9, 10)) / (n + 1) for n in ns_b]
    kp1_b = [min(1.0, (math.ceil((n + 1) * Fraction(9, 10)) + 1) / (n + 1)) for n in ns_b]
    for idx, n in enumerate(ns_b):
        if (n + 1) % 10 == 0:
            ax.axvspan(idx - 0.36, idx + 0.36, color="#EFF6FF", zorder=0)
    ax.plot(
        range(len(ns_b)),
        exact_b,
        color="#0F172A",
        ls="--",
        lw=1.3,
        label="Exact law k/(n+1)",
        zorder=2,
    )
    ax.plot(
        range(len(ns_b)),
        kp1_b,
        color="#93C5FD",
        ls=":",
        lw=1.4,
        label="Shifted (k+1)/(n+1)",
        zorder=2,
    )
    xs, cov, lo, hi = _lookup_series(cells, "reference/split_abs/default", "reg_gauss", alpha, ns_b)
    _plot_ci(ax, xs, cov, lo, hi, label="Reference split_abs", color="#0D9488", marker="s")
    xs, cov, lo, hi = _lookup_series(cells, "crepes/split_abs/default", "reg_gauss", alpha, ns_b)
    _plot_ci(ax, xs, cov, lo, hi, label="crepes split_abs", color="#2563EB", marker="o")
    ax.annotate(
        "n = 999: rank +1 in 200/200\n(Monte Carlo blind, Holm p = 1)",
        xy=(8, cov[8] + 0.002),
        xytext=(5.8, 0.946),
        fontsize=7.5,
        color="#1E40AF",
        ha="center",
        bbox={"boxstyle": "round,pad=0.25", "facecolor": "#EFF6FF", "edgecolor": "#BFDBFE"},
        arrowprops={"arrowstyle": "->", "color": "#2563EB", "lw": 1.0},
    )
    ax.set_title(
        "B.  crepes (F2): 1 − 0.9 rounding sawtooth",
        fontsize=10.2,
        fontweight="bold",
        loc="left",
        pad=8,
    )
    ax.set_xticks(range(len(ns_b)))
    ax.set_xticklabels([str(n) for n in ns_b], fontsize=8.3)
    ax.set_xlabel("Calibration size n  (shaded: (n+1)α ∈ ℤ)", fontsize=9.0)
    ax.set_ylabel("Observed coverage  (zoomed 0.88–1.01)", fontsize=8.8)
    ax.set_ylim(0.875, 1.015)
    ax.grid(axis="y", color="#E2E8F0", lw=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="upper right",
        fontsize=7.6,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        framealpha=0.96,
    )

    # --- Panel C: F10 puncc randomized RAPS ---
    ax = axes[2]
    ns_c = [9, 10, 19, 20, 49, 50, 99, 100, 999, 1000]
    exact_c = [math.ceil((n + 1) * Fraction(9, 10)) / (n + 1) for n in ns_c]
    ax.plot(
        range(len(ns_c)),
        exact_c,
        color="#0F172A",
        ls="--",
        lw=1.3,
        label="Exact law k/(n+1)",
        zorder=2,
    )
    for row, dgp, label, color, marker in [
        ("puncc/raps/rand=True", "cls_gauss", "puncc RAPS (weak model)", "#7C3AED", "D"),
        ("puncc/raps/rand=True", "cls_gauss_inf", "puncc RAPS (Bayes model)", "#C026D3", "o"),
        ("torchcp/raps/randomized=True", "cls_gauss_inf", "TorchCP RAPS (Bayes)", "#0D9488", "s"),
        ("reference/raps/randomized", "cls_gauss_inf", "Reference RAPS (Bayes)", "#64748B", "^"),
    ]:
        xs, cov, lo, hi = _lookup_series(cells, row, dgp, alpha, ns_c)
        _plot_ci(ax, xs, cov, lo, hi, label=label, color=color, marker=marker)
    ax.set_title(
        "C.  puncc RAPS (F10): set rule ≠ score",
        fontsize=10.2,
        fontweight="bold",
        loc="left",
        pad=8,
    )
    ax.set_xticks(range(len(ns_c)))
    ax.set_xticklabels([str(n) for n in ns_c], fontsize=8.3)
    ax.set_xlabel("Calibration size n  (λ = 0.1, k_reg = 1)", fontsize=9.0)
    ax.set_ylim(0.875, 1.015)
    ax.grid(axis="y", color="#E2E8F0", lw=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="center right",
        bbox_to_anchor=(0.99, 0.54),
        fontsize=7.6,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        framealpha=0.96,
    )

    fig.suptitle(
        "Exact Finite-Sample Law vs Observed Coverage Across Three Key Findings (α = 0.1)",
        fontsize=12.6,
        fontweight="bold",
        y=0.99,
        color="#0F172A",
    )
    fig.text(
        0.5,
        0.925,
        "Default study: R = 200 calibration draws × m = 500 test points per cell "
        "(capped by pool on digits); error bars show 95% empirical t intervals.",
        ha="center",
        va="center",
        fontsize=9.1,
        color="#475569",
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.895), w_pad=2.0)
    out = OUT_DIR / "findings_coverage.png"
    fig.savefig(out, dpi=220, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(f"wrote {out}")


def make_ppi_coverage_map() -> None:
    """Figure 3: exact finite-sample coverage of ppi_py 0.2.3 at nominal 90% (alpha = 0.1)."""
    with (PPI_DIR / "coverage.csv").open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["alpha"] == "0.1"]

    by_key = {(r["method"], int(r["n"]), r["acc"], r["pi"]): float(r["coverage"]) for r in rows}
    below_counts = {
        m: sum(r["below_nominal"] == "True" for r in rows if r["method"] == m)
        for m in ("ppi", "ppi++", "wald", "clopper_pearson")
    }

    ns = [20, 50, 100, 200]
    x_pos = list(range(len(ns)))
    pis = ["0.02", "0.1", "0.3", "0.5"]
    pi_titles = {
        "0.02": "Base rate π = 0.02  (rare positive)",
        "0.1": "Base rate π = 0.10",
        "0.3": "Base rate π = 0.30",
        "0.5": "Base rate π = 0.50  (unbiased judge)",
    }

    fig, axes = plt.subplots(1, 4, figsize=(15.0, 4.7), dpi=220, sharey=True)

    series = [
        ("clopper_pearson", "0.7", "Clopper-Pearson (exact)", "#059669", "s", "-", 2.0),
        ("wald", "0.7", "Wald (labels only)", "#64748B", "x", "--", 1.5),
        ("ppi", "0.7", "PPI (lam=1), judge acc=0.70", "#2563EB", "o", "-", 1.8),
        ("ppi", "0.95", "PPI (lam=1), judge acc=0.95", "#1D4ED8", "o", ":", 2.1),
        ("ppi++", "0.7", "PPI++ (tuned lam), acc=0.70", "#EA580C", "^", "-", 1.8),
        ("ppi++", "0.95", "PPI++ (tuned lam), acc=0.95", "#DC2626", "D", ":", 2.1),
    ]

    for idx, (ax, pi) in enumerate(zip(axes, pis, strict=True)):
        ax.axhspan(0.89, 1.03, color="#F0FDF4", zorder=0)
        ax.axhline(0.90, color="#0F172A", ls="--", lw=1.1, zorder=1)
        ax.axhline(0.89, color="#86EFAC", ls=":", lw=1.0, zorder=1)
        for method, acc, label, color, marker, ls, lw in series:
            ys = [by_key[(method, n, acc, pi)] for n in ns]
            ax.plot(
                x_pos,
                ys,
                label=label,
                color=color,
                marker=marker,
                linestyle=ls,
                linewidth=lw,
                markersize=5.4,
                zorder=3,
            )
        ax.set_title(pi_titles[pi], fontsize=9.6, fontweight="bold", pad=8)
        ax.set_xticks(x_pos)
        ax.set_xticklabels([str(n) for n in ns], fontsize=8.6)
        ax.set_xlabel("Human labels n", fontsize=9.0)
        if idx == 0:
            ax.set_ylabel("Exact finite-sample coverage  (nominal 90%)", fontsize=9.2)
        ax.set_ylim(0.18, 1.03)
        ax.grid(axis="y", color="#E2E8F0", lw=0.7)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    # Concise callouts highlighting the two sharpest findings (straight from by_key)
    v_pp_20 = by_key[("ppi++", 20, "0.95", "0.02")]
    v_pp_200 = by_key[("ppi++", 200, "0.95", "0.02")]
    axes[0].annotate(
        f"PPI++ {v_pp_20:.2f}\n(≤ 1−(1−π)^n = 0.33)",
        xy=(0, v_pp_20),
        xytext=(1.75, 0.27),
        fontsize=7.5,
        color="#B91C1C",
        ha="center",
        bbox={"boxstyle": "round,pad=0.22", "facecolor": "#FEF2F2", "edgecolor": "#FECACA"},
        arrowprops={"arrowstyle": "->", "color": "#DC2626", "lw": 0.9},
    )
    axes[0].annotate(
        f"n=200: {v_pp_200:.3f}",
        xy=(3, v_pp_200),
        xytext=(2.15, 0.70),
        fontsize=7.5,
        color="#B91C1C",
        bbox={"boxstyle": "round,pad=0.22", "facecolor": "#FEF2F2", "edgecolor": "#FECACA"},
        arrowprops={"arrowstyle": "->", "color": "#DC2626", "lw": 0.9},
    )

    v_ppi_095 = by_key[("ppi", 20, "0.95", "0.1")]
    axes[1].annotate(
        f"95% judge → {v_ppi_095:.2f}\n(0 disagreements w.p. 0.95²⁰)",
        xy=(0, v_ppi_095),
        xytext=(1.45, 0.43),
        fontsize=7.5,
        color="#1E3A8A",
        ha="center",
        bbox={"boxstyle": "round,pad=0.22", "facecolor": "#EFF6FF", "edgecolor": "#BFDBFE"},
        arrowprops={"arrowstyle": "->", "color": "#1D4ED8", "lw": 0.9},
    )

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.01),
        ncol=3,
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#E2E8F0",
        fontsize=8.5,
        columnspacing=1.5,
    )

    fig.suptitle(
        "Exact Coverage of Prediction-Powered Mean Intervals "
        "(ppi_py 0.2.3, α = 0.1, N = 10,000 Unlabelled)",
        fontsize=12.2,
        fontweight="bold",
        y=0.995,
        color="#0F172A",
    )
    fig.text(
        0.5,
        0.925,
        "Exact 4-cell multinomial enumeration (no Monte Carlo error). "
        f"Cells > 1 pp below 90% nominal (of 64): PPI {below_counts['ppi']}, "
        f"PPI++ {below_counts['ppi++']}, Wald {below_counts['wald']}, "
        f"Clopper-Pearson {below_counts['clopper_pearson']}.",
        ha="center",
        va="center",
        fontsize=9.0,
        color="#475569",
    )
    fig.tight_layout(rect=(0.0, 0.11, 1.0, 0.895), w_pad=1.0)
    out = OUT_DIR / "ppi_coverage_map.png"
    fig.savefig(out, dpi=220, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(f"wrote {out}")


def make_aps_raps_high_power() -> None:
    """Figure 4: high-power full-aps-raps (R=2000, m=1000, n=999) and F13 tail diagnostic."""
    with (FULL_APS_RAPS_DIR / "cells.csv").open(encoding="utf-8", newline="") as fh:
        cells = list(csv.DictReader(fh))

    # Extract MAPIE randomized RAPS counts at n=999, alpha=1/20 from committed units.jsonl.gz
    counts_f13: np.ndarray | None = None
    with gzip.open(FULL_APS_RAPS_DIR / "units.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            rec = json.loads(line)
            if rec["adapter"] == "mapie/raps/include_last_label=randomized" and rec["n"] == 999:
                counts_f13 = np.asarray(rec["alphas_out"]["1/20"]["counts"], dtype=np.int64)
                break
    assert counts_f13 is not None, "missing MAPIE randomized RAPS n=999 unit"

    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(14.4, 5.1), dpi=220, gridspec_kw={"width_ratios": [1.12, 1.0]}
    )

    # --- Panel A: coverage deviation (pp) at n=999 across exact-law randomized rows ---
    alphas = [
        ("1/5", "α = 0.2\n(target 80%)"),
        ("1/10", "α = 0.1\n(target 90%)"),
        ("1/20", "α = 0.05\n(target 95%)"),
    ]
    by_row_a = {
        (c["row"], c["alpha"]): c for c in cells if int(c["n"]) == 999 and c["coverage"] != ""
    }
    series = [
        ("reference/raps/randomized", "Reference RAPS (control)", "#64748B", "^", -0.25),
        ("torchcp/aps/randomized=True", "TorchCP APS (rand)", "#0D9488", "s", -0.15),
        ("torchcp/raps/randomized=True", "TorchCP RAPS (rand)", "#059669", "D", -0.05),
        ("puncc/aps/rand=True", "puncc APS (rand)", "#2563EB", "v", 0.05),
        ("mapie/aps/include_last_label=randomized", "MAPIE APS (rand)", "#6366F1", "P", 0.15),
        (
            "mapie/raps/include_last_label=randomized",
            "MAPIE RAPS (rand, F13)",
            "#DC2626",
            "o",
            0.25,
        ),
    ]

    ax_a.axhline(0.0, color="#0F172A", ls="--", lw=1.1, zorder=1)
    # +/- 1/(n+1) reference band (0.10 pp)
    ax_a.axhspan(-0.10, 0.10, color="#F8FAFC", zorder=0)
    ax_a.axhline(0.10, color="#CBD5E1", ls=":", lw=0.9, zorder=1)
    ax_a.axhline(-0.10, color="#CBD5E1", ls=":", lw=0.9, zorder=1)

    for row, label, color, marker, dx in series:
        xs, ys, lo_e, hi_e = [], [], [], []
        for idx, (a_str, _) in enumerate(alphas):
            c = by_row_a[(row, a_str)]
            tgt = float(c["target"])
            cov = float(c["coverage"])
            lo = float(c["ci_low"])
            hi = float(c["ci_high"])
            xs.append(idx + dx)
            ys.append((cov - tgt) * 100.0)
            lo_e.append((cov - lo) * 100.0)
            hi_e.append((hi - cov) * 100.0)
        is_f13 = row.endswith("raps/include_last_label=randomized")
        ax_a.errorbar(
            xs,
            ys,
            yerr=[lo_e, hi_e],
            label=label,
            color=color,
            marker=marker,
            linestyle="none",
            markersize=6.4 if is_f13 else 5.2,
            capsize=2.6,
            elinewidth=1.4 if is_f13 else 1.1,
            zorder=5 if is_f13 else 3,
        )

    f13_cell = by_row_a[("mapie/raps/include_last_label=randomized", "1/20")]
    f13_diff = (float(f13_cell["coverage"]) - float(f13_cell["target"])) * 100.0
    ax_a.annotate(
        f"MAPIE RAPS: +{f13_diff:.2f} pp\n(Holm p = 4.4e-36, F13)",
        xy=(2.25, f13_diff),
        xytext=(1.32, 0.215),
        fontsize=8.0,
        fontweight="bold",
        color="#B91C1C",
        ha="center",
        bbox={"boxstyle": "round,pad=0.25", "facecolor": "#FEF2F2", "edgecolor": "#FECACA"},
        arrowprops={"arrowstyle": "->", "color": "#DC2626", "lw": 1.1},
    )
    ax_a.text(
        -0.44,
        0.106,
        "±1/(n+1) = ±0.10 pp",
        fontsize=7.3,
        color="#64748B",
        va="bottom",
        ha="left",
    )
    ax_a.set_title(
        "A.  Randomized APS/RAPS at n = 999 (observed − exact)",
        fontsize=10.2,
        fontweight="bold",
        loc="left",
        pad=8,
    )
    ax_a.set_xticks(range(len(alphas)))
    ax_a.set_xticklabels([lbl for _, lbl in alphas], fontsize=8.8)
    ax_a.set_xlim(-0.48, 2.52)
    ax_a.set_ylim(-0.18, 0.28)
    ax_a.set_ylabel("Coverage − exact target  (percentage points, 95% CI)", fontsize=9.0)
    ax_a.grid(axis="y", color="#E2E8F0", lw=0.7)
    ax_a.spines["top"].set_visible(False)
    ax_a.spines["right"].set_visible(False)
    ax_a.legend(
        loc="lower left",
        ncol=2,
        fontsize=7.6,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        framealpha=0.96,
    )

    # --- Panel B: exact BetaBinomial(1000, 855, 45) vs MAPIE RAPS covered counts ---
    law = laws.split_count_law(899, Fraction(1, 20), 1000)
    assert law.pmf is not None
    x_min, x_max = 916, 988
    bins = np.arange(x_min, x_max + 2, 2) - 0.5  # bin width 2, centered on even/odd pairs
    hist_vals, edges = np.histogram(counts_f13, bins=bins)
    centers = 0.5 * (edges[:-1] + edges[1:])
    tail_mask = centers >= 970
    ax_b.bar(
        centers[~tail_mask],
        hist_vals[~tail_mask],
        width=1.75,
        color="#93C5FD",
        edgecolor="#3B82F6",
        linewidth=0.5,
        alpha=0.82,
        label="Observed MAPIE RAPS (R = 2,000)",
        zorder=2,
    )
    ax_b.bar(
        centers[tail_mask],
        hist_vals[tail_mask],
        width=1.75,
        color="#FCA5A5",
        edgecolor="#DC2626",
        linewidth=0.6,
        alpha=0.9,
        label="Right tail ≥ 970 (k* = 2 mixture)",
        zorder=3,
    )
    # Exact expected counts per width-2 bin
    exp_bin = np.array(
        [
            float(law.pmf[int(math.ceil(lo)) : int(math.floor(hi)) + 1].sum()) * len(counts_f13)
            for lo, hi in zip(edges[:-1], edges[1:], strict=True)
        ]
    )
    ax_b.plot(
        centers,
        exp_bin,
        color="#0F172A",
        lw=2.0,
        label="Exact BetaBinomial(1000, 855, 45)",
        zorder=4,
    )
    obs_970 = int(np.sum(counts_f13 >= 970))
    exp_970 = float(law.pmf[970:].sum() * len(counts_f13))
    obs_975 = int(np.sum(counts_f13 >= 975))
    exp_975 = float(law.pmf[975:].sum() * len(counts_f13))
    ax_b.annotate(
        f"Negative denom (p₄ − 0.5 < 0)\nin 9.4% of draws (k* = 2):\n"
        f"≥ 970: {obs_970} obs vs {exp_970:.1f} exp\n"
        f"≥ 975: {obs_975} obs vs {exp_975:.1f} exp\n"
        f"GOF p = 2.2e-38",
        xy=(973.5, 22),
        xytext=(976.5, 130),
        fontsize=7.6,
        color="#991B1B",
        ha="center",
        bbox={"boxstyle": "round,pad=0.28", "facecolor": "#FEF2F2", "edgecolor": "#FECACA"},
        arrowprops={"arrowstyle": "->", "color": "#DC2626", "lw": 1.0},
    )
    ax_b.set_title(
        "B.  MAPIE randomized RAPS count distribution (n = 999, α = 0.05)",
        fontsize=10.2,
        fontweight="bold",
        loc="left",
        pad=8,
    )
    ax_b.set_xlabel(
        "Covered test points out of m = 1,000  (n_eff = 899, bin width = 2)", fontsize=9.0
    )
    ax_b.set_ylabel("Calibration draws  (out of R = 2,000)", fontsize=9.0)
    ax_b.set_xlim(x_min - 1, x_max + 2)
    ax_b.set_ylim(0, max(float(hist_vals.max()), float(exp_bin.max())) * 1.26)
    ax_b.grid(axis="y", color="#E2E8F0", lw=0.7)
    ax_b.spines["top"].set_visible(False)
    ax_b.spines["right"].set_visible(False)
    ax_b.legend(
        loc="upper left",
        fontsize=7.8,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        framealpha=0.96,
    )

    fig.suptitle(
        "High-Power APS/RAPS Audit (R = 2,000 × m = 1,000, cls_gauss_inf) and MAPIE F13 Mechanism",
        fontsize=12.4,
        fontweight="bold",
        y=0.99,
        color="#0F172A",
    )
    fig.text(
        0.5,
        0.925,
        "Completed full-aps-raps slice (34/34 units, 0/40 reference non-PASS cells). "
        "puncc randomized RAPS (F10) sits off-scale at +1.4 to +2.7 pp (see Figure 2C).",
        ha="center",
        va="center",
        fontsize=9.0,
        color="#475569",
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.895), w_pad=2.0)
    out = OUT_DIR / "aps_raps_high_power.png"
    fig.savefig(out, dpi=220, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(f"wrote {out}")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads((DEFAULT_DIR / "matrix.json").read_text(encoding="utf-8"))
    cells = _load_default_cells()
    make_conformance_matrix(cells, meta)
    make_findings_coverage(cells)
    make_ppi_coverage_map()
    make_aps_raps_high_power()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
