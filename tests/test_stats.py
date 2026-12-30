import numpy as np
import pytest

from didit.stats import norm_cdf, ols_slope, project_simplex, t_cdf, t_ppf, two_sided_p


def test_t_cdf_known_values():
    assert t_cdf(0.0, 7) == pytest.approx(0.5)
    assert t_cdf(2.0, 10) == pytest.approx(0.9633059826, abs=1e-8)
    assert t_cdf(-2.0, 10) == pytest.approx(1 - 0.9633059826, abs=1e-8)


@pytest.mark.parametrize("df,expected", [(5, 2.570581836), (10, 2.228138852), (30, 2.042272456)])
def test_t_ppf_975(df, expected):
    assert t_ppf(0.975, df) == pytest.approx(expected, abs=1e-6)


def test_t_approaches_normal():
    assert t_cdf(1.96, 100000) == pytest.approx(norm_cdf(1.96), abs=1e-4)


def test_two_sided_p():
    assert two_sided_p(2.228138852, 10) == pytest.approx(0.05, abs=1e-6)


def test_ols_slope_exact_line_and_noise():
    _, slope, _, p = ols_slope(np.array([1.0, 3.0, 5.0, 7.0, 9.0]))
    assert slope == pytest.approx(2.0) and p == pytest.approx(0.0, abs=1e-9)
    rng = np.random.default_rng(0)
    _, slope, _, p = ols_slope(rng.normal(size=40))
    assert p > 0.01


def test_project_simplex():
    rng = np.random.default_rng(1)
    for _ in range(50):
        w = project_simplex(rng.normal(size=8) * 3)
        assert w.min() >= 0 and w.sum() == pytest.approx(1.0)
    v = np.array([0.2, 0.3, 0.5])
    assert project_simplex(v) == pytest.approx(v)
