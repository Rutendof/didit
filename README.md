<div align="center">

# didit

**Did the change actually work? A causal-effect tool that tells you when its own answer isn't reliable.**

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![Deps](https://img.shields.io/badge/NumPy%20%C2%B7%20pandas%20%C2%B7%20Matplotlib-only-013243?style=flat-square&logo=numpy&logoColor=white)
![CI](https://img.shields.io/github/actions/workflow/status/Rutendof/didit/ci.yml?branch=main&style=flat-square&label=CI)

<img src="docs/cover.png" alt="West Germany's GDP per person against a synthetic West Germany built from other countries, diverging after reunification in 1990" width="640">

<sub>West Germany (orange) and the "what would have happened" line built from other countries (dashed). They track each other for 30 years, then split after reunification.</sub>

</div>

## Why I built it

When a promotion runs or a price changes and the numbers move, the usual move is to compare after with before. That credits the change with everything else that moved at the same time. I wanted to see how far off that gets on real data, and to build something that says so when the data can't support a causal claim, instead of always returning a confident number.

`didit` takes a panel (several units over time, some treated, some not) and estimates the effect three ways. It runs a set of checks on the data and gives a verdict: **Credible**, **Use with caution** or **Do not trust**, with the reasons.

```mermaid
flowchart LR
    A[Panel data] --> B[Naive / diff-in-diff / synthetic control]
    B --> C[Checks: pre-trends, placebo dates,<br/>stability, fit, agreement]
    C --> D{Verdict}
    D --> E[Credible]
    D --> F[Use with caution]
    D --> G[Do not trust + reasons]
```

| Method | What it does | Where it breaks |
|---|---|---|
| Naive before/after | Treated units, after minus before | Counts everything else that changed |
| Difference-in-differences | Treated change minus comparison change | Treated and comparison units were already drifting apart |
| Synthetic control (demeaned) | Blends comparison units to mimic the treated ones, uses the blend as the counterfactual | No blend tracks the treated units before the change |

<div align="center">
<img src="docs/verdict-example.png" alt="A report for a simulated case where the treated units were already drifting: verdict Do not trust, with the reasons listed" width="560">
<br><sub>Simulated case where the treated units were already drifting. The report declines to give a number and lists why.</sub>
</div>

## Two real examples

Both use public data from the synthetic-control literature (sources in [examples/data/README.md](examples/data/README.md)). In each, one region was treated and the simple comparisons give a misleading answer.

### West German reunification, 1990 (GDP per person)

17 OECD countries, 1960-2003. `python examples/reunification.py`

| Method | Estimate (USD per person per year) |
|---|---|
| Naive before/after | +16,236 |
| Difference-in-differences | +604 (95% CI -6,149 to +7,357) |
| Synthetic control | -1,459 (placebo p = 0.059); gap in 2003 -3,536 (-10.9%) |

Verdict: **Use with caution.** The naive number just reflects 30 years of growth. Difference-in-differences gets the sign wrong because West Germany was already pulling away from the other countries before 1990 (parallel-trends p < 0.001). Synthetic control doesn't need parallel trends and tracks West Germany closely before 1990 (mostly from Austria and the USA), then West Germany drops below its twin. The tool says to rely on that method alone and treat the size as approximate.

![Reunification report](docs/reunification-report.png)

### California Proposition 99, 1989 (cigarette sales)

39 US states, 1970-2000. `python examples/prop99.py`

| Method | Estimate (packs per person) |
|---|---|
| Naive before/after | -55.9 |
| Difference-in-differences | -27.3 (95% CI -62.4 to +7.7) |
| Synthetic control | -11.1 (placebo p = 0.077); gap in 2000 -17.4 |

Verdict: **Use with caution.** California's sales were already falling faster than other states' before 1989 (the gap went from +2.9 packs in 1970 to -23.7 in 1988), so the simple methods credit the law with a decline that had started earlier. Synthetic control handles that. California does fall below its twin after 1989, but the effect is much smaller than the simple methods suggest and doesn't reach p < 0.05 here.

The original studies also match on predictors such as income and prices, so my numbers differ from the papers. I haven't tried to reproduce theirs. The naive and difference-in-differences figures above were checked against a separate pandas calculation and are pinned in the tests.

![Proposition 99 report](docs/prop99-report.png)

## Does it work?

`benchmarks/run_benchmark.py` plants a known effect (+5) in 100 simulated panels per scenario and scores each method. Full tables in [benchmarks/RESULTS.md](benchmarks/RESULTS.md).

| Scenario | Naive right | Diff-in-diff right | Synthetic control right | Verdict was "Do not trust" |
|---|---|---|---|---|
| Assumptions hold (`parallel`) | 40% | 100% | 100% | 2% |
| Treated units already drifting (`diverging_trend`) | 2% | 0% | 0% | 100% |
| Units react differently to a shared shock (`latent_factor`) | 19% | 16% | 57% | 85% |
| Only 4 comparison units (`few_controls`) | 51% | 100% | 100% | 10% |

"Right" means within ±2 of the true effect. When its assumptions held, difference-in-differences' 95% interval contained the truth 96% of the time.

Is the verdict worth listening to? The headline estimate was within tolerance in 94% of analyses rated Credible (200), 92% of those rated Use with caution (100) and 28% of those rated Do not trust (200).

### Limitations

- Use with caution was right about as often as Credible (92% vs 94%), so accuracy alone doesn't separate them. In practice the difference is thin data or relying on one method.
- Synthetic-control placebo p-values come from random groups of comparison units the same size as the treated group. In no-effect simulations that gave a 7% false-positive rate at the 5% level (difference-in-differences: 4%).
- The rule that lets synthetic control carry the verdict when only parallel trends fails was tuned on two real datasets and the simulator. That is not a large sample of real studies.
- The simulator is mine, so the benchmarks show the checks behave as designed, not that real data behaves like the simulator.
- Nothing can detect a hidden event that hit the treated units on the day of the change.
- One intervention date and a binary treatment. No staggered roll-outs, no covariate matching.
- With few treated units, the intervals assume treated and comparison units are about equally noisy.

## Implementation

Plain Python with NumPy, pandas and Matplotlib. The Student-t distribution, OLS and simplex-constrained least squares (accelerated projected gradient) are written out in [src/didit/stats.py](src/didit/stats.py) and tested against reference values, so there is no SciPy or statsmodels dependency. It ships as a command-line tool, an importable API and a self-contained HTML report. Tests and lint run in GitHub Actions.

Still to do: staggered roll-outs, covariate matching, more real cases to test the verdict rules, and a small hosted demo that takes a CSV.

## Running it

<details>
<summary>Install, analyse your own data, run the tests and benchmark</summary>

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e ".[dev]"
pytest                          # 30 tests, about 3 minutes (they fit many models)
ruff check .
```

Without data:

```bash
didit demo --scenario diverging_trend --out report.html
```

Scenarios: `parallel`, `diverging_trend`, `latent_factor`, `few_controls`, `noisy_unrelated`. Each plants a known effect so you can see which method recovers it.

With your own data (one row per unit and period, some units treated):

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

Examples and benchmark:

```bash
python examples/reunification.py
python examples/prop99.py
python benchmarks/run_benchmark.py --n 100      # about 15 minutes
```

Design notes: [docs/design.md](docs/design.md).

</details>
