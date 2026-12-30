# Benchmark results (100 simulated panels per scenario)

True effect is +5 (0 in `noisy_unrelated`). 'Within tolerance' means the estimate is within +-2.0 of the truth.

## Accuracy by method

| Scenario | Naive bias | DiD bias | Synth bias | Naive right | DiD right | Synth right | DiD 95% CI coverage |
|---|---|---|---|---|---|---|---|
| parallel | -0.30 | +0.04 | +0.04 | 40% | 100% | 100% | 96% |
| diverging_trend | +8.70 | +9.04 | +9.00 | 2% | 0% | 0% | 0% |
| latent_factor | -0.52 | -0.35 | +0.10 | 19% | 16% | 57% | 6% |
| few_controls | -0.17 | -0.04 | -0.05 | 51% | 100% | 100% | 98% |
| noisy_unrelated | -0.25 | +0.14 | +0.15 | 32% | 87% | 81% | 96% |

## What the verdict says, per scenario

| Scenario | Credible | Use with caution | Do not trust |
|---|---|---|---|
| parallel | 84% | 14% | 2% |
| diverging_trend | 0% | 0% | 100% |
| latent_factor | 2% | 13% | 85% |
| few_controls | 30% | 60% | 10% |
| noisy_unrelated | 84% | 13% | 3% |

False positives when there is truly no effect (p < 0.05): DiD 4%, synthetic control 7%.

## Is the verdict worth listening to?

Share of headline estimates that were actually within tolerance, grouped by the verdict the tool gave:

| Verdict | Analyses | Headline estimate right |
|---|---|---|
| Credible | 200 | 94% |
| Use with caution | 100 | 92% |
| Do not trust | 200 | 28% |
