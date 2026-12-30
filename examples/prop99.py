"""Real data: did California's Proposition 99 (1988 tobacco tax + anti-smoking programme) cut cigarette sales?

Data: per-capita cigarette sales (packs) for 39 US states, 1970-2000; California is the only treated
state, from 1989. Source: Abadie, Diamond & Hainmueller (2010), "Synthetic Control Methods for
Comparative Case Studies", JASA 105(490); copy from the `synthdid` research repository
(github.com/synth-inference/synthdid). See examples/data/README.md.

    python examples/prop99.py            # prints the analysis, writes examples/prop99_report.html
"""
from pathlib import Path

import pandas as pd

from didit import analyze
from didit.report import build_html

here = Path(__file__).parent
df = pd.read_csv(here / "data" / "california_prop99.csv", sep=";")

a = analyze(df, unit="State", time="Year", outcome="PacksPerCapita",
            intervention=1989, treated_units=["California"])
print(a.summary())
print("\nSynthetic California is built from:",
      {a.units[k]: round(w, 2) for k, w in sorted(a.synth.weights.items(), key=lambda kv: -kv[1])})
last = a.synth.treated[-1] - a.synth.synthetic[-1]
print(f"Gap in 2000 (actual - synthetic): {last:+.1f} packs per capita")

(here / "prop99_report.html").write_text(build_html(a, "California Proposition 99 (1989)"), encoding="utf-8")
