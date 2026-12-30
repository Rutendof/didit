"""Simulated panels with a *known* true effect, in scenarios that help and hurt each method."""
from __future__ import annotations

import numpy as np
import pandas as pd

SCENARIOS = {
    "parallel": "Treated and control units move in parallel before the change. DiD's assumption holds.",
    "diverging_trend": "Treated units were already trending away from the controls. DiD is biased.",
    "latent_factor": "Units react differently to a shared shock. DiD is biased; synthetic control copes.",
    "few_controls": "Parallel trends hold, but only 4 control units exist. Estimates are noisy.",
    "noisy_unrelated": "Parallel trends hold, no effect, lots of noise. Tests false alarms.",
}


def simulate_panel(
    scenario: str = "parallel",
    effect: float = 5.0,
    n_units: int = 30,
    n_periods: int = 40,
    n_treated: int = 3,
    t0: int = 28,
    seed: int = 0,
) -> tuple[pd.DataFrame, dict]:
    """Return (long DataFrame, truth dict). Outcome is roughly 100 +- noise."""
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario!r}; choose from {sorted(SCENARIOS)}")
    rng = np.random.default_rng(seed)
    if scenario == "few_controls":
        n_units, n_treated = 4 + n_treated, n_treated
    T = n_periods
    t = np.arange(T)
    treated = np.zeros(n_units, bool)
    treated[:n_treated] = True

    unit_fe = rng.normal(100, 10, n_units)
    common = np.cumsum(rng.normal(0, 0.8, T)) + 4 * np.sin(2 * np.pi * t / 12)   # shared shocks + seasonality
    noise_sd = 6.0 if scenario == "noisy_unrelated" else 1.5
    eps = rng.normal(0, noise_sd, (T, n_units))

    Y = unit_fe[None, :] + common[:, None] + eps

    if scenario == "diverging_trend":
        Y[:, treated] += (0.45 * t)[:, None]                    # treated drift upward regardless
    if scenario == "latent_factor":
        factor = np.cumsum(rng.normal(0, 1.2, T))
        load = rng.uniform(0.2, 1.8, n_units)
        load[treated] = rng.uniform(1.6, 2.2, n_treated)        # treated units load more on the factor
        Y += factor[:, None] * (load[None, :] - 1.0) * 3.0

    true_effect = 0.0 if scenario == "noisy_unrelated" else effect
    Y[t0:, treated] += true_effect

    df = pd.DataFrame({
        "unit": np.repeat([f"U{i:02d}" for i in range(n_units)], T),
        "period": np.tile(t, n_units),
        "outcome": Y.T.ravel(),
    })
    df["treated"] = df["unit"].isin([f"U{i:02d}" for i in range(n_treated)])
    truth = {"effect": true_effect, "t0": t0, "scenario": scenario, "treated_units": [f"U{i:02d}" for i in range(n_treated)]}
    return df, truth
