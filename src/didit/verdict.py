"""Turn diagnostics into a plain-language verdict. Thresholds are deliberately simple
and are evaluated in benchmarks/run_benchmark.py - they are not tuned to look good."""
from __future__ import annotations

from dataclasses import dataclass

CREDIBLE, CAUTION, UNTRUSTED = "Credible", "Use with caution", "Do not trust"


def fp(p: float) -> str:
    """Format a p-value for people: never print 0.000."""
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


@dataclass
class Check:
    name: str
    status: str   # "pass" | "warn" | "fail"
    message: str
    weight: int = 1   # how many warnings this check counts as


def run_checks(did, sc, *, n_pre: int, n_post: int, naive: float) -> list[Check]:
    checks: list[Check] = []

    # 1. enough data
    if n_pre < 4 or did.n_control < 3:
        checks.append(Check("Enough data", "fail",
                            f"Only {n_pre} periods before the change and {did.n_control} comparison units - too little to separate the effect from noise."))
    elif n_pre < 8 or did.n_control < 6 or n_post < 3:
        checks.append(Check("Enough data", "warn",
                            f"{n_pre} periods before, {n_post} after, {did.n_control} comparison units: usable, but thin."))
    else:
        checks.append(Check("Enough data", "pass", f"{n_pre} periods before, {n_post} after, {did.n_control} comparison units."))

    # 2. pre-trends
    if did.pretrend_p is None:
        checks.append(Check("Parallel trends", "warn", "Too few pre-change periods to test whether treated and comparison units moved together."))
    elif did.pretrend_p < 0.05:
        checks.append(Check("Parallel trends", "fail",
                            f"Before the change, the treated units were already drifting away from the comparison units ({fp(did.pretrend_p)}). A simple before/after comparison would blame the change for that drift."))
    elif did.pretrend_p < 0.20:
        checks.append(Check("Parallel trends", "warn",
                            f"There is a hint that treated and comparison units were not moving together before the change ({fp(did.pretrend_p)})."))
    else:
        checks.append(Check("Parallel trends", "pass", f"Treated and comparison units moved together before the change ({fp(did.pretrend_p)})."))

    # 3. trend-adjusted estimate vs plain DiD - only meaningful when the pre-period
    #    gap really does show some trend (otherwise the "trend" is just noise)
    if did.trend_adjusted is not None and did.se > 0 and did.pretrend_p is not None and did.pretrend_p < 0.20:
        shift = abs(did.trend_adjusted - did.estimate) / did.se
        if shift > 2.0:
            checks.append(Check("Sensitivity to trends", "warn",
                                f"Allowing the two groups different pre-change trends moves the estimate from {did.estimate:.2f} to {did.trend_adjusted:.2f} - the answer depends on an assumption the data cannot settle."))
        elif shift > 1.0:
            checks.append(Check("Sensitivity to trends", "warn",
                                f"Allowing different pre-change trends moves the estimate from {did.estimate:.2f} to {did.trend_adjusted:.2f}."))
        else:
            checks.append(Check("Sensitivity to trends", "pass", "The estimate barely changes if the groups are allowed different trends."))

    # 4. placebo in time: pretend the change happened earlier, when nothing did
    if did.placebo_time:
        pmin = min(did.placebo_time)
        k = len(did.placebo_time)
        if pmin < 0.005:
            checks.append(Check("Placebo dates", "fail", f"Pretending the change happened on an earlier date (when nothing did) still 'finds' an effect ({fp(pmin)} across {k} fake dates) - this data produces false alarms."))
        elif pmin < 0.02:
            checks.append(Check("Placebo dates", "warn", f"Pretending the change happened earlier gives a surprisingly clear fake effect ({fp(pmin)} across {k} fake dates)."))
        else:
            checks.append(Check("Placebo dates", "pass", "Fake earlier change dates correctly show no effect."))

    # 5. stability to dropping a comparison unit
    lo, hi = did.loo_range
    if did.se > 0 and did.n_control > 2:
        spread = (hi - lo) / did.se
        if spread > 2.0:
            checks.append(Check("Stability", "fail", f"Dropping a single comparison unit moves the estimate between {lo:.2f} and {hi:.2f} - one unit is driving the result."))
        elif spread > 1.0:
            checks.append(Check("Stability", "warn", f"Dropping one comparison unit moves the estimate between {lo:.2f} and {hi:.2f}."))
        else:
            checks.append(Check("Stability", "pass", "No single comparison unit drives the result."))

    # 6. synthetic control: is it a usable fallback, and do the methods agree?
    sc_fit_ok = False
    if sc is not None:
        if sc.fit_ratio is not None:
            sc_fit_ok = sc.fit_ratio <= 2.0
            if sc_fit_ok:
                checks.append(Check("Synthetic-control fit", "pass",
                                    "A blend of comparison units tracks the treated units before the change about as well as the comparison units track each other."))
            else:
                checks.append(Check("Synthetic-control fit", "warn",
                                    f"Before the change the treated units are tracked {sc.fit_ratio:.1f}x worse than comparison units are tracked by their own blends, so the synthetic control is not a reliable stand-in."))
        else:
            sc_fit_ok = sc.pre_rmspe_rel <= 0.6
            checks.append(Check("Synthetic-control fit", "pass" if sc_fit_ok else "warn",
                                "A blend of comparison units tracks the treated units closely before the change." if sc_fit_ok
                                else "No blend of the comparison units tracks the treated units well before the change."))
        if did.se > 0:
            diff = abs(sc.estimate - did.estimate) / did.se
            if diff > 3.0:
                checks.append(Check("Methods agree", "fail", f"Difference-in-differences says {did.estimate:.2f}, synthetic control says {sc.estimate:.2f}. Two sound methods disagree, so the answer depends on modelling choices."))
            elif diff > 1.5:
                checks.append(Check("Methods agree", "warn", f"Difference-in-differences ({did.estimate:.2f}) and synthetic control ({sc.estimate:.2f}) differ noticeably."))
            elif abs(did.estimate - sc.estimate) > 0.5 * max(abs(sc.estimate), 1e-9):
                checks.append(Check("Methods agree", "pass", f"Difference-in-differences ({did.estimate:.2f}) and synthetic control ({sc.estimate:.2f}) are statistically consistent, but only because difference-in-differences is too imprecise here to confirm the size."))
            else:
                checks.append(Check("Methods agree", "pass", "Difference-in-differences and synthetic control give similar answers."))

    # Difference-in-differences needs parallel trends; synthetic control does not. If only DiD is
    # compromised and synthetic control fits well AND is unusual against its placebos, rely on it -
    # but never rate that better than "use with caution": it is a single method.
    sc_rescues = (sc is not None and sc_fit_ok and sc.p_value is not None and sc.p_value <= 0.10)
    for i, c in enumerate(checks):
        if c.name == "Parallel trends" and c.status == "fail" and sc_rescues:
            checks[i] = Check("Parallel trends", "warn",
                              c.message.replace("A simple before/after comparison would blame the change for that drift.",
                                                "Difference-in-differences is therefore not reliable here. The synthetic control fits well and stands out somewhat against its placebos (placebo p <= 0.10), so rely on it instead - but as a single method, and with the size treated as approximate."),
                              weight=2)

    return checks


def decide(checks: list[Check]) -> str:
    fails = sum(c.status == "fail" for c in checks)
    warns = sum(c.weight for c in checks if c.status == "warn")
    if fails:
        return UNTRUSTED
    if warns >= 2:
        return CAUTION
    return CREDIBLE
