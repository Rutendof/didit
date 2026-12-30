from pathlib import Path

import pandas as pd
import pytest

from didit import analyze
from didit.verdict import CREDIBLE

DATA = Path(__file__).parents[1] / "examples" / "data" / "california_prop99.csv"


@pytest.fixture(scope="module")
def prop99():
    df = pd.read_csv(DATA, sep=";")
    return df, analyze(df, unit="State", time="Year", outcome="PacksPerCapita",
                       intervention=1989, treated_units=["California"])


def test_dataset_shape_is_as_documented(prop99):
    df, _ = prop99
    assert df.shape == (1209, 4) and df.State.nunique() == 39
    assert df[df.treated == 1].State.unique().tolist() == ["California"]


def test_matches_independent_pandas_calculation(prop99):
    df, a = prop99
    w = df.pivot(index="Year", columns="State", values="PacksPerCapita")
    pre, post = w.loc[:1988], w.loc[1989:]
    co = [c for c in w.columns if c != "California"]
    naive = post["California"].mean() - pre["California"].mean()
    did = naive - (post[co].mean() - pre[co].mean()).mean()
    assert a.naive == pytest.approx(naive)
    assert a.did.estimate == pytest.approx(did)


def test_real_data_is_not_called_credible(prop99):
    _, a = prop99
    assert a.synth.estimate < 0                 # California falls below its synthetic twin
    assert a.did.pretrend_p < 0.01              # already trending down before the law
    assert a.verdict != CREDIBLE
