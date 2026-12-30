"""Regenerate docs/cover.png (the West Germany chart used at the top of the README).

    python examples/make_figures.py
"""
import base64
from pathlib import Path

import pandas as pd

from didit import analyze
from didit.report import fig_paths

here = Path(__file__).parent
df = pd.read_csv(here / "data" / "west_germany_reunification.csv")
a = analyze(df, unit="country", time="year", outcome="gdp", intervention=1990, treated_units=["West Germany"])
(here.parent / "docs" / "cover.png").write_bytes(base64.b64decode(fig_paths(a)))
print("wrote docs/cover.png")
