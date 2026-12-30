"""The three estimators: naive before/after, difference-in-differences, synthetic control.

All work on a *wide* panel: Y has shape (T periods, N units), columns split into
treated and control units, rows split at `t0` (first treated period)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .stats import ols_slope, project_simplex, t_ppf, two_sided_p


@dataclass
class DiDResult:
    estimate: float
    se: float
    df: float
    ci: tuple[float, float]
    p_value: float
    n_treated: int
    n_control: int
    single_treated_note: bool
    gap: np.ndarray                      # treated mean - control mean, per period
    pretrend_slope: float | None
    pretrend_p: float | None
    trend_adjusted: float | None         # effect after removing the pre-period gap trend
    loo_range: tuple[float, float]       # min / max estimate leaving one control out
    placebo_time: list[float] = field(default_factory=list)  # p-values of fake effects at earlier dates (should look unremarkable)


def naive_before_after(Y: np.ndarray, tr: list[int], t0: int) -> float:
    """What most people do: treated units, after minus before. Ignores everything else."""
    return float(Y[t0:, tr].mean() - Y[:t0, tr].mean())


def _did_core(Y: np.ndarray, tr: list[int], co: list[int], t0: int) -> tuple[float, float, float]:
    dT = Y[t0:, tr].mean(0) - Y[:t0, tr].mean(0)
    dC = Y[t0:, co].mean(0) - Y[:t0, co].mean(0)
    est = float(dT.mean() - dC.mean())
    nt, nc = len(tr), len(co)
    # Pooled variance: with few treated units their own spread is estimated from a handful of
    # numbers and can come out tiny by chance, which would shrink the interval and invite false
    # alarms. Pooling assumes treated and comparison units are about equally noisy (stated in docs).
    if nt >= 2:
        s2 = ((nt - 1) * dT.var(ddof=1) + (nc - 1) * dC.var(ddof=1)) / (nt + nc - 2)
        df = nt + nc - 2
    else:
        s2 = dC.var(ddof=1)
        df = nc - 1
    return est, float(np.sqrt(s2 * (1.0 / nt + 1.0 / nc))), float(df)


def did(Y: np.ndarray, tr: list[int], co: list[int], t0: int) -> DiDResult:
    est, se, df = _did_core(Y, tr, co, t0)
    q = t_ppf(0.975, df)
    gap = Y[:, tr].mean(1) - Y[:, co].mean(1)

    slope = p_slope = adj = None
    if t0 >= 4:
        _, slope, _, p_slope = ols_slope(gap[:t0])
        a, b, _, _ = ols_slope(gap[:t0])
        trend = a + b * np.arange(len(gap))
        adj = float((gap[t0:] - trend[t0:]).mean())

    loo = [_did_core(Y, tr, [c for c in co if c != drop], t0)[0] for drop in co] if len(co) > 2 else [est]

    placebo = []
    if t0 >= 6:
        for fake in range(max(3, t0 // 2), t0 - 1):
            e, s_e, df_e = _did_core(Y[:t0], tr, co, fake)   # each fake date judged against its own uncertainty
            if s_e > 0:
                placebo.append(two_sided_p(e / s_e, df_e))

    return DiDResult(
        estimate=est, se=se, df=df, ci=(est - q * se, est + q * se),
        p_value=two_sided_p(est / se if se > 0 else np.inf, df),
        n_treated=len(tr), n_control=len(co), single_treated_note=len(tr) < 2,
        gap=gap, pretrend_slope=slope, pretrend_p=p_slope, trend_adjusted=adj,
        loo_range=(float(min(loo)), float(max(loo))), placebo_time=placebo,
    )


# ----------------------------------------------------------------------------
# Synthetic control
# ----------------------------------------------------------------------------

def _fit_weights(y: np.ndarray, X: np.ndarray, iters: int = 1500) -> np.ndarray:
    """min_w ||y - X w||^2  s.t. w >= 0, sum(w) = 1, by accelerated projected gradient."""
    scale = y.std() or 1.0
    y, X = y / scale, X / scale
    n = X.shape[1]
    L = 2.0 * np.linalg.norm(X, 2) ** 2 + 1e-12
    w = np.full(n, 1.0 / n)
    z, tk = w.copy(), 1.0
    for _ in range(iters):
        grad = 2.0 * X.T @ (X @ z - y)
        w_new = project_simplex(z - grad / L)
        t_new = 0.5 * (1.0 + np.sqrt(1.0 + 4.0 * tk * tk))
        z = w_new + ((tk - 1.0) / t_new) * (w_new - w)
        w, tk = w_new, t_new
    return w


def _rmspe(a: np.ndarray) -> float:
    return float(np.sqrt(np.mean(a ** 2)))


@dataclass
class SynthResult:
    estimate: float
    weights: dict[int, float]
    synthetic: np.ndarray
    treated: np.ndarray
    pre_rmspe: float
    pre_rmspe_rel: float          # pre-fit error relative to the spread of the treated series
    ratio: float                  # post/pre RMSPE
    placebo_ratios: list[float]
    placebo_effects: list[float]
    p_value: float | None         # rank-based placebo-in-space p value
    fit_ratio: float | None = None  # treated pre-fit error / median pre-fit error of the placebo units


def synth(Y: np.ndarray, tr: list[int], co: list[int], t0: int, placebo: bool = True) -> SynthResult:
    """Demeaned synthetic control: every unit is measured relative to its own pre-change average, so
    the treated units do not have to sit inside the range of the comparison units' levels."""
    Yd = Y - Y[:t0].mean(0)
    y1 = Yd[:, tr].mean(1)
    X = Yd[:, co]
    w = _fit_weights(y1[:t0], X[:t0])
    gap = y1 - X @ w
    pre = _rmspe(gap[:t0])
    ratio = _rmspe(gap[t0:]) / max(pre, 1e-9 * (y1.std() or 1.0))
    est = float(gap[t0:].mean())
    level = float(Y[:t0][:, tr].mean())

    # Placebo-in-space. The treated series is an average of len(tr) units, which is smoother than any
    # single unit, so each placebo is built the same way: a random group of len(tr) comparison units
    # (all of them one by one when there is a single treated unit), fitted from the remaining units.
    ratios, effects, placebo_pre = [], [], []
    if placebo and len(co) >= 4 + len(tr):
        nt = len(tr)
        rng = np.random.default_rng(12345)
        if nt == 1:
            groups = [[j] for j in range(len(co))]
        else:
            groups = [sorted(rng.choice(len(co), nt, replace=False).tolist()) for _ in range(max(40, len(co)))]
        for g in groups:
            donors = [k for k in range(len(co)) if k not in g]
            yj = X[:, g].mean(1)
            wj = _fit_weights(yj[:t0], X[:t0][:, donors], iters=700)
            gj = yj - X[:, donors] @ wj
            placebo_pre.append(_rmspe(gj[:t0]))
            ratios.append(_rmspe(gj[t0:]) / max(_rmspe(gj[:t0]), 1e-9 * (yj.std() or 1.0)))
            effects.append(float(gj[t0:].mean()))
    p = None
    if ratios:
        p = (1 + sum(r >= ratio for r in ratios)) / (len(ratios) + 1)

    return SynthResult(
        estimate=est, weights={co[i]: float(w[i]) for i in range(len(co)) if w[i] > 1e-3},
        synthetic=X @ w + level, treated=Y[:, tr].mean(1), pre_rmspe=pre,
        pre_rmspe_rel=pre / (y1[:t0].std() or 1.0), ratio=ratio,
        placebo_ratios=ratios, placebo_effects=effects, p_value=p,
        fit_ratio=(pre / max(float(np.median(placebo_pre)), 1e-12)) if placebo_pre else None,
    )
