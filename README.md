# didit — did the change actually work?

You ran a promotion, changed a price, shipped a feature. The numbers moved.
**Did your change cause that, or would it have happened anyway?**

`didit` estimates the effect with three methods side by side, runs a set of checks on whether the
data can support a causal claim at all, and gives a plain-language verdict:
**Credible**, **Use with caution**, or **Do not trust**. Saying "do not trust this number" is a
first-class result, not an error.

![verdict](docs/verdict-example.png)

## Quick start

```bash
pip install -e .          # numpy, pandas, matplotlib only

didit demo --scenario diverging_trend --out report.html
didit analyze sales.csv --unit store --time week --outcome revenue \
       --intervention 2026-03-02 --treated-units "Store A,Store B" --out report.html
```

```python
from didit import analyze
a = analyze(df, unit="store", time="week", outcome="revenue",
            intervention="2026-03-02", treated_col="got_promo")
print(a.summary())      # estimates, verdict, and the reasons
```

Data format: one row per unit and period (a "panel"), with some units treated and some not.

## What it does

| Method | What it answers | Weakness it exposes |
|---|---|---|
| Naive before/after | "Treated units, after minus before" | Blames the change for everything else that moved |
| Difference-in-differences | Compares treated vs. comparison units' change | Wrong if they were already drifting apart |
| Synthetic control (demeaned) | Builds a weighted blend of comparison units that mimics the treated units, and uses it as "what would have happened" | Wrong if no blend tracks the treated units |

Checks behind the verdict: enough data, parallel pre-trends, sensitivity to pre-trends, placebo
(fake) change dates, stability when one comparison unit is dropped, synthetic-control fit, and
agreement between methods.

## Two real examples

Both use public data from the synthetic-control literature (provenance in
[examples/data/README.md](examples/data/README.md)). In both, a single region was treated, and a
before/after or difference-in-differences comparison gives a misleading answer.

### West German reunification (1990) - effect on GDP per person

17 OECD countries, 1960-2003. `python examples/reunification.py`

| Method | Estimated effect (USD per person per year) |
|---|---|
| Naive before/after | +16,236 |
| Difference-in-differences | +604 (95% CI -6,149 to +7,357) |
| Synthetic control | -1,459 (placebo p = 0.059); gap in 2003: -3,536 (-10.9%) |

**Verdict: Use with caution.** The naive answer says reunification made West Germany far richer -
it just reflects 30 years of growth. Difference-in-differences gets the *sign* wrong because West
Germany was already pulling away from the other countries before 1990 (parallel-trends p < 0.001).
Synthetic control, which does not need parallel trends, tracks West Germany closely before 1990
(built mostly from Austria and the USA) and then West Germany falls below its synthetic twin. The
tool says to rely on that method alone and treat the size as approximate.

![Reunification report](docs/reunification-report.png)

### California Proposition 99 (1989) - effect on cigarette sales

39 US states, 1970-2000. `python examples/prop99.py`

| Method | Estimated effect (packs per person) |
|---|---|
| Naive before/after | -55.9 |
| Difference-in-differences | -27.3 (95% CI -62.4 to +7.7) |
| Synthetic control | -11.1 (placebo p = 0.077); gap in 2000: -17.4 |

**Verdict: Use with caution.** California's sales were *already* falling faster than other
states' before 1989 (the gap went from +2.9 packs in 1970 to -23.7 in 1988), so the simple methods
credit the law with a decline that had already started. Synthetic control handles that, and after
1989 California does fall below its synthetic twin, but the effect is much smaller than the simple
methods suggest and does not reach p < 0.05 in this outcome-only version. The original studies also
match on predictors (income, prices, investment, ...), so exact figures differ from the papers; I
have not tried to reproduce them. For both examples the naive and difference-in-differences numbers
were checked against an independent pandas calculation, and are pinned in the tests.

![Proposition 99 report](docs/prop99-report.png)

## How well does it work? (measured, not claimed)

`benchmarks/run_benchmark.py` plants a known effect (+5) in 100 simulated panels per scenario and
scores each method. Full tables: [benchmarks/RESULTS.md](benchmarks/RESULTS.md).

- **When assumptions hold**, naive before/after is within ±2 of the truth only 40% of the time;
  difference-in-differences and synthetic control are 100%. DiD's 95% interval contains the truth
  96% of the time.
- **When treated units were already drifting** (`diverging_trend`), *every* method is wrong by about
  +9. The verdict flagged **100%** of these as *Do not trust*.
- **When units react differently to a shared shock** (`latent_factor`), DiD is right 16% of the time
  and synthetic control 57%; the verdict flagged 85% as *Do not trust* and 13% as *Use with caution*.
- **Is the verdict worth listening to?** Headline estimates were within tolerance in **94%** of
  analyses rated *Credible* (200 analyses) and **92%** of those rated *Use with caution* (100),
  versus **28%** of those rated *Do not trust* (200).

### Limitations (also measured)

- *Use with caution* was right about as often as *Credible* (92% vs 94%) in the simulations, so
  the two labels are hard to tell apart by accuracy alone; the difference is mostly "thin data" or
  "rely on one method".
- Synthetic-control placebo p-values are built from random groups of comparison units the same size
  as the treated group. In no-effect simulations this gave a 7% false-positive rate at the 5% level
  (DiD: 4%) - close to nominal, with 100 panels per scenario that is within sampling noise.
- The synthetic-control rescue (rely on it when only parallel trends fails) was judged on two real
  datasets and the simulator, not on a large collection of real studies.
- Benchmarks use my own simulator. They show the checks behave as designed, not that real data
  behaves like the simulator.
- Nothing can detect a hidden event that hit the treated units on the very day of the change.
  The checks narrow the possibilities; they do not prove causation.
- One intervention date, binary treatment. No staggered roll-outs.
- With few treated units, intervals assume treated and comparison units are about equally noisy.

## Design

Pure numpy/pandas: the Student-t distribution, OLS, simplex-constrained least squares (accelerated
projected gradient) are implemented in `src/didit/stats.py` and tested against reference values.
See [docs/design.md](docs/design.md).

```bash
pip install -e ".[dev]" && pytest      # 30 tests, ~3 min (they fit many models)
python benchmarks/run_benchmark.py --n 100
```
