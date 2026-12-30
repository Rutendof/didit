"""Public entry point: analyze(df, ...) -> Analysis."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

import numpy as np
import pandas as pd

from .estimators import DiDResult, SynthResult, did, naive_before_after, synth
from .verdict import Check, decide, run_checks


@dataclass
class Analysis:
    outcome: str
    intervention: object
    periods: list
    t0: int
    treated_units: list
    control_units: list
    pre_mean: float
    naive: float
    did: DiDResult
    synth: SynthResult | None
    checks: list[Check]
    verdict: str
    notes: list[str] = field(default_factory=list)
    Y: np.ndarray | None = None
    units: list | None = None

    @property
    def effect(self) -> float:
        """Headline estimate: synthetic control when it fits well, otherwise DiD."""
        if self.synth is not None and self.synth.pre_rmspe_rel <= 0.6 and self.did.pretrend_p is not None and self.did.pretrend_p < 0.2:
            return self.synth.estimate
        return self.did.estimate

    @property
    def relative_effect(self) -> float:
        """Effect as a share of what the outcome would otherwise have been after the change
        (treated post-change average minus the effect) - not of the pre-change average, which is
        misleading when the series trends."""
        tr = [self.units.index(u) for u in self.treated_units]
        counterfactual = float(self.Y[self.t0:][:, tr].mean()) - self.effect
        return self.effect / counterfactual if counterfactual else float("nan")

    def summary(self) -> str:
        d = self.did
        lines = [
            f"Outcome: {self.outcome}   |   change at: {self.intervention}",
            f"Treated units: {len(self.treated_units)}   Comparison units: {len(self.control_units)}   "
            f"Periods before/after: {self.t0}/{len(self.periods) - self.t0}",
            "",
            f"Naive before/after : {self.naive:+.3f}   (ignores everything else that changed)",
            f"Diff-in-diff       : {d.estimate:+.3f}   95% CI [{d.ci[0]:+.3f}, {d.ci[1]:+.3f}]   p = {d.p_value:.3f}",
        ]
        if self.synth is not None:
            p = f"   placebo p = {self.synth.p_value:.3f}" if self.synth.p_value is not None else ""
            lines.append(f"Synthetic control  : {self.synth.estimate:+.3f}{p}")
        lines += ["", f"VERDICT: {self.verdict}"]
        for c in self.checks:
            mark = {"pass": "[ok]  ", "warn": "[warn]", "fail": "[FAIL]"}[c.status]
            lines.append(f"  {mark} {c.name}: {c.message}")
        for n in self.notes:
            lines.append(f"  note: {n}")
        return "\n".join(lines)


def _coerce_time(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
        return s
    try:
        return pd.to_datetime(s)
    except (ValueError, TypeError):
        return s


def analyze(
    df: pd.DataFrame,
    *,
    unit: str,
    time: str,
    outcome: str,
    intervention,
    treated_units: Iterable | None = None,
    treated_col: str | None = None,
    run_synth: bool = True,
) -> Analysis:
    """Estimate the effect of an intervention on `outcome`.

    df             long table: one row per unit and period
    intervention   first period in which treated units are exposed
    treated_units  list of unit ids that were treated, or
    treated_col    boolean column that is True for treated units
    """
    for col in (unit, time, outcome):
        if col not in df.columns:
            raise ValueError(f"column {col!r} not found; columns are {list(df.columns)}")
    if (treated_units is None) == (treated_col is None):
        raise ValueError("give exactly one of treated_units or treated_col")

    data = df[[unit, time, outcome] + ([treated_col] if treated_col else [])].copy()
    data[time] = _coerce_time(data[time])
    data = data.dropna(subset=[outcome])
    if data.duplicated([unit, time]).any():
        raise ValueError("more than one row for some unit and period - aggregate first")

    notes: list[str] = []
    wide = data.pivot(index=time, columns=unit, values=outcome).sort_index()
    complete = wide.columns[wide.notna().all()]
    dropped = wide.shape[1] - len(complete)
    if dropped:
        notes.append(f"{dropped} unit(s) with missing periods were dropped (balanced panel required).")
    wide = wide[complete]

    if treated_col:
        flag = data.groupby(unit)[treated_col].max()
        treated = [u for u in wide.columns if bool(flag.get(u, False))]
    else:
        treated = [u for u in wide.columns if u in set(treated_units)]
    control = [u for u in wide.columns if u not in set(treated)]
    if not treated:
        raise ValueError("no treated units found in the data")
    if len(control) < 2:
        raise ValueError("need at least 2 comparison (untreated) units")

    periods = list(wide.index)
    iv = pd.Series([intervention]).astype(wide.index.dtype if not isinstance(wide.index, pd.DatetimeIndex) else "datetime64[ns]").iloc[0] \
        if not isinstance(wide.index, pd.DatetimeIndex) else pd.Timestamp(intervention)
    t0 = int(np.searchsorted(np.asarray(wide.index), iv, side="left"))
    if t0 < 2 or t0 > len(periods) - 1:
        raise ValueError("the intervention date must leave at least 2 periods before and 1 after")

    Y = wide.to_numpy(dtype=float)
    cols = list(wide.columns)
    tr_idx = [cols.index(u) for u in treated]
    co_idx = [cols.index(u) for u in control]

    d = did(Y, tr_idx, co_idx, t0)
    s = synth(Y, tr_idx, co_idx, t0) if run_synth else None
    naive = naive_before_after(Y, tr_idx, t0)
    checks = run_checks(d, s, n_pre=t0, n_post=len(periods) - t0, naive=naive)
    if d.single_treated_note:
        notes.append("Only one treated unit: the difference-in-differences interval assumes it is as variable as a typical comparison unit. Lean on the synthetic-control placebo p-value.")

    return Analysis(
        outcome=outcome, intervention=intervention, periods=periods, t0=t0,
        treated_units=treated, control_units=control,
        pre_mean=float(Y[:t0][:, tr_idx].mean()), naive=naive, did=d, synth=s,
        checks=checks, verdict=decide(checks), notes=notes, Y=Y, units=cols,
    )
