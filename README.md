<div align="center">

# didit

**Did the change actually work? Causal effect estimates that tell you when not to trust them**

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![Stack](https://img.shields.io/badge/NumPy%20%C2%B7%20pandas%20%C2%B7%20Matplotlib-no%20other%20dependencies-013243?style=flat-square&logo=numpy&logoColor=white)
![CI](https://img.shields.io/github/actions/workflow/status/Rutendof/didit/ci.yml?branch=main&style=flat-square&label=CI)
![Status](https://img.shields.io/badge/Status-v0.1-E8772E?style=flat-square)

<img src="docs/cover.png" alt="West Germany's GDP per person against a synthetic West Germany built from other countries, diverging after reunification in 1990" width="640">

<sub>West Germany (orange) against the "what would have happened" line built from other countries (dashed). The two track each other for 30 years, then split after reunification.</sub>

</div>

## What it is

You ran a promotion, changed a price, or shipped a feature, and the numbers moved. **Did your change cause that, or would it have happened anyway?** The usual answer, "after minus before", quietly credits the change with everything else that moved too.

`didit` takes a panel of data (several units over time, some treated, some not), estimates the effect three ways, runs checks on whether the data can support a causal claim at all, and gives a plain-language verdict. Saying **"do not trust this number"** is a first-class result, not an error.

```mermaid
flowchart LR
    A[Panel data<br/>units x time] --> B[Three estimates<br/>naive / diff-in-diff / synthetic control]
    B --> C[Checks<br/>pre-trends, placebo dates,<br/>stability, fit, agreement]
    C --> D{Verdict}
    D --> E[Credible]
    D --> F[Use with caution<br/>rely on one method]
    D --> G[Do not trust<br/>+ the reasons]
```

| Method | What it answers | Weakness the checks look for |
|---|---|---|
| **Naive before/after** | "Treated units, after minus before" | Blames the change for everything else that moved |
| **Difference-in-differences** | Compares the treated units' change with the comparison units' change | Wrong if the two groups were already drifting apart |
| **Synthetic control** (demeaned) | Builds a weighted blend of comparison units that mimics the treated units and uses it as "what would have happened" | Wrong if no blend tracks the treated units before the change |

<div align="center">
<img src="docs/verdict-example.png" alt="A report for a simulated case where the treated units were already drifting: verdict Do not trust, with the reasons listed" width="560">
<br><sub>A report for a case where the treated units were already drifting before the change. The tool refuses to give a number worth quoting and says why.</sub>
</div>

## Two real examples

Both use public data from the synthetic-control literature (provenance in [examples/data/README.md](examples/data/README.md)). In both, one region was treated, and a before/after or difference-in-differences comparison gives a misleading answer.

### West German reunification (1990): effect on GDP per person

17 OECD countries, 1960 to 2003. Run `python examples/reunification.py`.

| Method | Estimated effect (USD per person per year) |
|---|---|
| Naive before/after | +16,236 |
| Difference-in-differences | +604 (95% CI -6,149 to +7,357) |
| **Synthetic control** | **-1,459** (placebo p = 0.059); gap in 2003: -3,536 (-10.9%) |

**Verdict: Use with caution.** The naive answer says reunification made West Germany far richer; it just reflects 30 years of growth. Difference-in-differences gets the *sign* wrong because West Germany was already pulling away from the other countries before 1990 (parallel-trends p < 0.001). Synthetic control, which does not need parallel trends, tracks West Germany closely before 1990 (built mostly from Austria and the USA), and then West Germany falls below its synthetic twin. The tool says to rely on that method alone and treat the size as approximate.

![Reunification report](docs/reunification-report.png)

### California Proposition 99 (1989): effect on cigarette sales

39 US states, 1970 to 2000. Run `python examples/prop99.py`.

| Method | Estimated effect (packs per person) |
|---|---|
| Naive before/after | -55.9 |
| Difference-in-differences | -27.3 (95% CI -62.4 to +7.7) |
| **Synthetic control** | **-11.1** (placebo p = 0.077); gap in 2000: -17.4 |

**Verdict: Use with caution.** California's sales were *already* falling faster than other states' before 1989 (the gap went from +2.9 packs in 1970 to -23.7 in 1988), so the simple methods credit the law with a decline that had already started. Synthetic control handles that, and after 1989 California does fall below its synthetic twin, but the effect is much smaller than the simple methods suggest and does not reach p < 0.05 in this outcome-only version.

The original studies also match on predictors (income, prices, investment and more), so exact figures differ from the papers; I have not tried to reproduce them. For both examples the naive and difference-in-differences numbers were checked against an independent pandas calculation and are pinned in the tests.

![Proposition 99 report](docs/prop99-report.png)

## How well does it work? Measured, not claimed

`benchmarks/run_benchmark.py` plants a known effect (+5) in 100 simulated panels per scenario and scores each method. Full tables: [benchmarks/RESULTS.md](benchmarks/RESULTS.md).

| Scenario | Naive right | Diff-in-diff right | Synthetic control right | Verdict said *Do not trust* |
|---|---|---|---|---|
| Assumptions hold (`parallel`) | 40% | 100% | 100% | 2% |
| Treated units already drifting (`diverging_trend`) | 2% | 0% | 0% | **100%** |
| Units react differently to a shared shock (`latent_factor`) | 19% | 16% | 57% | 85% |
| Only 4 comparison units (`few_controls`) | 51% | 100% | 100% | 10% |

"Right" means within ±2 of the true effect. Difference-in-differences' 95% interval contained the truth 96% of the time when its assumptions held.

**Is the verdict worth listening to?** Headline estimates were within tolerance in **94%** of analyses rated *Credible* (200 analyses) and **92%** of those rated *Use with caution* (100), against **28%** of those rated *Do not trust* (200).

### Limitations

- *Use with caution* was right about as often as *Credible* (92% vs 94%) in the simulations, so the two labels are hard to tell apart by accuracy alone. The difference is mostly "thin data" or "rely on one method".
- Synthetic-control placebo p-values are built from random groups of comparison units the same size as the treated group. In no-effect simulations this gave a 7% false-positive rate at the 5% level (difference-in-differences: 4%), close to nominal and within sampling noise at 100 panels per scenario.
- The rule that lets synthetic control carry the verdict when only parallel trends fails was judged on two real datasets and the simulator, not on a large collection of real studies.
- The benchmarks use my own simulator. They show the checks behave as designed, not that real data behaves like the simulator.
- Nothing can detect a hidden event that hit the treated units on the very day of the change. The checks narrow the possibilities; they do not prove causation.
- One intervention date and a binary treatment; no staggered roll-outs.
- With few treated units, intervals assume treated and comparison units are about equally noisy.

## Stack

Python with NumPy, pandas and Matplotlib only. The Student-t distribution, OLS and simplex-constrained least squares (accelerated projected gradient) are implemented in [src/didit/stats.py](src/didit/stats.py) and tested against reference values, so there is no SciPy or statsmodels dependency. A command-line tool, an importable API and a self-contained HTML report. Tests and lint run in GitHub Actions.

## Status and next steps

- Done: three estimators, seven checks, plain-language verdict, HTML report, CLI, simulator, benchmark, two real-data examples, 30 tests.
- Not built: staggered roll-outs, continuous treatments, covariate matching (which the original synthetic-control papers use).
- Next: more real-data cases to test the verdict rules, and a hosted demo that takes an uploaded CSV.

## How to run it

<details>
<summary><b>Install, analyse your own data, run the tests and benchmark</b> (click to open)</summary>

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e ".[dev]"
pytest                          # 30 tests, about 3 minutes (they fit many models)
ruff check .
```

#### Try it without data

```bash
didit demo --scenario diverging_trend --out report.html
```

Scenarios: `parallel`, `diverging_trend`, `latent_factor`, `few_controls`, `noisy_unrelated`. Each plants a known effect so you can see which method recovers it.

#### Your own data

One row per unit and period, with some units treated and some not.

```bash
didit analyze sales.csv --unit store --time week --outcome revenue \
       --intervention 2026-03-02 --treated-units "Store A,Store B" --out report.html
```

```python
from didit import analyze

a = analyze(df, unit="store", time="week", outcome="revenue",
            intervention="2026-03-02", treated_col="got_promo")
print(a.summary())      # estimates, verdict, and the reasons
```

#### Real-data examples and the benchmark

```bash
python examples/reunification.py
python examples/prop99.py
python benchmarks/run_benchmark.py --n 100      # about 15 minutes
```

Design notes: [docs/design.md](docs/design.md).

</details>
