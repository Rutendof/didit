from pathlib import Path

import pandas as pd
import pytest

from didit import analyze
from didit.verdict import CREDIBLE

DATA = Path(__file__).parents[1] / "examples" / "data" / "west_germany_reunification.csv"


@pytest.fixture(scope="module")
def germany():
    df = pd.read_csv(DATA)
    return df, analyze(df, unit="country", time="year", outcome="gdp", intervention=1990, treated_units=["West Germany"])


def test_dataset_shape_is_as_documented(germany):
    df, _ = germany
    assert df.shape == (748, 11) and df.country.nunique() == 17 and df.gdp.notna().all()


def test_matches_independent_pandas_calculation(germany):
    df, a = germany
    w = df.pivot(index="year", columns="country", values="gdp")
    pre, post = w.loc[:1989], w.loc[1990:]
    co = [c for c in w.columns if c != "West Germany"]
    naive = post["West Germany"].mean() - pre["West Germany"].mean()
    assert a.naive == pytest.approx(naive)
    assert a.did.estimate == pytest.approx(naive - (post[co].mean() - pre[co].mean()).mean())


def test_synthetic_control_finds_a_loss_and_is_trusted_only_with_caution(germany):
    _, a = germany
    assert a.synth.estimate < -500            # reunification lowered West German GDP per capita
    assert a.did.estimate > 0                  # difference-in-differences gets the sign wrong
    assert a.did.pretrend_p < 0.01
    assert a.verdict != CREDIBLE
