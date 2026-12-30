import numpy as np
import pandas as pd
import pytest

from didit import analyze, simulate_panel
from didit.cli import main
from didit.verdict import CREDIBLE, UNTRUSTED


def run(scenario, seed=0, **kw):
    df, truth = simulate_panel(scenario, seed=seed, **kw)
    a = analyze(df, unit="unit", time="period", outcome="outcome", intervention=truth["t0"], treated_col="treated")
    return a, truth


def test_exact_did_on_noiseless_panel():
    # two groups, parallel by construction, effect of exactly 3
    T, t0 = 10, 6
    rows = []
    for u in range(8):
        for t in range(T):
            y = 10 + u + 0.5 * t + (3.0 if (u < 2 and t >= t0) else 0.0)
            rows.append((u, t, y, u < 2))
    df = pd.DataFrame(rows, columns=["unit", "period", "y", "tr"])
    a = analyze(df, unit="unit", time="period", outcome="y", intervention=t0, treated_col="tr")
    assert a.did.estimate == pytest.approx(3.0)
    assert a.synth.estimate == pytest.approx(3.0, abs=0.05)
    assert a.naive > 3.0 + 1.0          # the naive answer also absorbs the underlying +0.5/period trend


def test_recovers_effect_when_assumptions_hold():
    errs = [run("parallel", seed=s)[0].did.estimate - 5.0 for s in range(20)]
    assert abs(np.mean(errs)) < 0.5


def test_diverging_trend_is_flagged():
    flagged = sum(run("diverging_trend", seed=s)[0].verdict == UNTRUSTED for s in range(10))
    assert flagged >= 9


def test_clean_data_rarely_flagged():
    flagged = sum(run("parallel", seed=s)[0].verdict == UNTRUSTED for s in range(20))
    assert flagged <= 2


def test_no_effect_not_called_significant_often():
    false_pos = sum(run("noisy_unrelated", seed=s)[0].did.p_value < 0.05 for s in range(40))
    assert false_pos <= 6


def test_ci_coverage_close_to_nominal():
    hits = 0
    for s in range(60):
        a, truth = run("parallel", seed=100 + s)
        hits += a.did.ci[0] <= truth["effect"] <= a.did.ci[1]
    assert hits / 60 >= 0.88


def test_treated_units_argument_matches_treated_col():
    df, truth = simulate_panel("parallel", seed=2)
    a = analyze(df, unit="unit", time="period", outcome="outcome", intervention=truth["t0"], treated_units=truth["treated_units"])
    b = analyze(df, unit="unit", time="period", outcome="outcome", intervention=truth["t0"], treated_col="treated")
    assert a.did.estimate == pytest.approx(b.did.estimate)


def test_input_validation():
    df, truth = simulate_panel("parallel")
    with pytest.raises(ValueError, match="column"):
        analyze(df, unit="nope", time="period", outcome="outcome", intervention=28, treated_col="treated")
    with pytest.raises(ValueError, match="exactly one"):
        analyze(df, unit="unit", time="period", outcome="outcome", intervention=28)
    with pytest.raises(ValueError, match="at least 2 periods"):
        analyze(df, unit="unit", time="period", outcome="outcome", intervention=0, treated_col="treated")
    with pytest.raises(ValueError, match="more than one row"):
        analyze(pd.concat([df, df.iloc[:1]]), unit="unit", time="period", outcome="outcome", intervention=28, treated_col="treated")


def test_unbalanced_units_are_dropped_with_note():
    df, truth = simulate_panel("parallel")
    df = df[~((df.unit == "U20") & (df.period == 5))]
    a = analyze(df, unit="unit", time="period", outcome="outcome", intervention=28, treated_col="treated")
    assert "U20" not in a.control_units and any("dropped" in n for n in a.notes)


def test_dates_as_time_axis():
    df, truth = simulate_panel("parallel", seed=1)
    df["period"] = pd.Timestamp("2025-01-01") + pd.to_timedelta(df["period"] * 7, unit="D")
    iv = pd.Timestamp("2025-01-01") + pd.Timedelta(days=28 * 7)
    a = analyze(df, unit="unit", time="period", outcome="outcome", intervention=str(iv.date()), treated_col="treated")
    assert a.t0 == 28


def test_single_treated_unit_is_noted():
    df, truth = simulate_panel("parallel", n_treated=1)
    a = analyze(df, unit="unit", time="period", outcome="outcome", intervention=28, treated_col="treated")
    assert a.did.single_treated_note and any("one treated" in n.lower() for n in a.notes)


def test_cli_demo_and_report(tmp_path, capsys):
    out = tmp_path / "r.html"
    assert main(["demo", "--scenario", "diverging_trend", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "Do not trust" in text and "data:image/png;base64" in text
    assert "VERDICT" in capsys.readouterr().out


def test_cli_analyze_csv_roundtrip(tmp_path, capsys):
    csv = tmp_path / "p.csv"
    assert main(["simulate", "--scenario", "parallel", "--out", str(csv)]) == 0
    assert main(["analyze", str(csv), "--unit", "unit", "--time", "period", "--outcome", "outcome",
                 "--intervention", "28", "--treated-col", "treated", "--no-synth"]) == 0
    assert "Diff-in-diff" in capsys.readouterr().out


def test_cli_reports_errors_cleanly(tmp_path, capsys):
    csv = tmp_path / "p.csv"
    main(["simulate", "--out", str(csv)])
    assert main(["analyze", str(csv), "--unit", "unit", "--time", "period", "--outcome", "oops",
                 "--intervention", "28", "--treated-col", "treated"]) == 2
    assert "error:" in capsys.readouterr().err


def test_credible_label_exists_for_clean_run():
    verdicts = {run("parallel", seed=s)[0].verdict for s in range(8)}
    assert CREDIBLE in verdicts


def test_console_output_is_safe_for_windows_codepage():
    # The CLI prints summary(); a character outside cp1252 crashes it on Windows consoles.
    for scenario in ("parallel", "diverging_trend"):
        a, _ = run(scenario)
        a.summary().encode("cp1252")
