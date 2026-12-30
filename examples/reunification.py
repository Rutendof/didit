"""Real data: what did German reunification (1990) do to West Germany's GDP per capita?

Data: GDP per capita (PPP, USD) for West Germany and 16 other OECD countries, 1960-2003.
Source: Abadie, Diamond & Hainmueller (2015), "Comparative Politics and the Synthetic Control
Method", American Journal of Political Science 59(2). See examples/data/README.md.

    python examples/reunification.py
"""
from pathlib import Path

import pandas as pd

from didit import analyze
from didit.report import build_html

here = Path(__file__).parent
df = pd.read_csv(here / "data" / "west_germany_reunification.csv")

a = analyze(df, unit="country", time="year", outcome="gdp", intervention=1990, treated_units=["West Germany"])
print(a.summary())
print("\nSynthetic West Germany is built from:",
      {a.units[k]: round(w, 2) for k, w in sorted(a.synth.weights.items(), key=lambda kv: -kv[1])})
gap = a.synth.treated[-1] - a.synth.synthetic[-1]
print(f"Gap in 2003 (actual - synthetic): {gap:+.0f} USD ({gap / a.synth.synthetic[-1]:+.1%})")

(here / "reunification_report.html").write_text(build_html(a, "German reunification (1990)"), encoding="utf-8")
