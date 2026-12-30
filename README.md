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

## How well does it work? (measured, not claimed)

`benchmarks/run_benchmark.py` plants a known effect (+5) in 100 simulated panels per scenario and
scores each method. Full tables: [benchmarks/RESULTS.md](benchmarks/RESULTS.md).

- **When assumptions hold**, naive before/after is within ±2 of the truth only 40% of the time;
  difference-in-differences and synthetic control are 100%. DiD's 95% interval contains the truth
  96% of the time.
- **When treated units were already drifting** (`diverging_trend`), *every* method is wrong by about
  +9. The verdict flagged **100%** of these as *Do not trust*.
- **When units react differently to a shared shock** (`latent_factor`), DiD is right 16% of the time
  and synthetic control 57%; the verdict flagged 94% as *Do not trust*.
- **Is the verdict worth listening to?** Headline estimates were within tolerance in **94%** of
  analyses rated *Credible* versus **31%** of those rated *Do not trust*.

### Limitations (also measured)

- *Use with caution* was right 92% of the time — about as often as *Credible* — so that middle
  category is weak. It mostly means "thin data".
- The synthetic-control placebo test false-alarms in 14% of no-effect panels (DiD: 4%) because a
  treated *average* is compared with single-unit placebos. Treat its p-value as optimistic.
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
pip install -e ".[dev]" && pytest      # 23 tests, ~7 min (they fit many models)
python benchmarks/run_benchmark.py --n 100
```
