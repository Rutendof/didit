# didit: design notes

## What it's for
Answering one question from panel data: did this change (a promotion, a price
change, a feature, a policy) cause the movement in the numbers, or would it have
happened anyway? It estimates the effect, says how sure it is, and says when the
data can't support a causal claim.

## Scope
- One intervention date, one outcome, several units over time, some treated.
- Three estimators side by side: naive before/after, difference-in-differences,
  synthetic control.
- Checks that decide whether to trust the answer: pre-trend test, placebo
  dates, placebo units, leave-one-control-out stability, agreement between
  methods, synthetic-control fit.
- A verdict (Credible / Use with caution / Do not trust) with reasons.
- A benchmark that plants known effects in simulated panels. Every accuracy
  claim in the README comes from it or from the two real-data examples.
- HTML report, CLI and importable API.

Not covered: staggered adoption, continuous treatments, instrumental variables,
covariate matching. It isn't a replacement for a full econometrics package.

## Rule I held myself to
"Do not trust this" has to be a normal, tested result. A tool that always
returns a confident number is the thing I was trying not to build.

## Constraints
- numpy, pandas and matplotlib only. The t distribution, OLS and
  simplex-constrained least squares are implemented in the package and tested
  against reference values.
- Public data only for the examples.

## Alternatives I rejected
1. Wrap statsmodels / scipy / sklearn: quicker, but adds dependencies and hides
   the maths.
2. Bayesian structural time series: heavier and harder to validate.

## Decisions worth knowing
- With one treated unit, inference uses placebo-in-space, and the
  difference-in-differences interval assumes the treated unit is about as noisy
  as the controls. The report says so.
- Verdict thresholds were set from the benchmark, not guessed, and the results
  are reported in the README, including where they are weak.
