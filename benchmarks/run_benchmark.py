"""Benchmark: plant a known effect, see which method recovers it and whether the verdict can tell.

    python benchmarks/run_benchmark.py --n 100

Writes benchmarks/results.json and benchmarks/RESULTS.md. Nothing here is tuned per scenario
the
verdict thresholds are the ones in src/didit/verdict.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from didit import SCENARIOS, analyze, simulate_panel  # noqa: E402

TOLERANCE = 2.0   # an estimate within +-2 of a true effect of 5 counts as "right"


def run(n: int) -> dict:
    out = {}
    for sc in SCENARIOS:
        rows = []
        for seed in range(n):
            df, truth = simulate_panel(sc, seed=1000 + seed)
            a = analyze(df, unit="unit", time="period", outcome="outcome",
                        intervention=truth["t0"], treated_col="treated")
            t = truth["effect"]
            rows.append({
                "truth": t, "naive": a.naive, "did": a.did.estimate, "synth": a.synth.estimate,
                "headline": a.effect, "ci_lo": a.did.ci[0], "ci_hi": a.did.ci[1],
                "did_p": a.did.p_value, "synth_p": a.synth.p_value, "verdict": a.verdict,
            })
        out[sc] = rows
        print(f"  {sc}: done", flush=True)
    return out


def summarise(raw: dict) -> dict:
    res = {"scenarios": {}, "verdict_calibration": {}}
    all_rows = []
    for sc, rows in raw.items():
        t = np.array([r["truth"] for r in rows])
        entry = {}
        for m in ("naive", "did", "synth", "headline"):
            e = np.array([r[m] for r in rows]) - t
            entry[m] = {"bias": float(e.mean()), "rmse": float(np.sqrt((e ** 2).mean())),
                        "within_tol": float((np.abs(e) <= TOLERANCE).mean())}
        lo = np.array([r["ci_lo"] for r in rows])
        hi = np.array([r["ci_hi"] for r in rows])
        entry["did_ci_coverage"] = float(((lo <= t) & (t <= hi)).mean())
        if t[0] == 0:
            entry["did_false_positive"] = float(np.mean([r["did_p"] < 0.05 for r in rows]))
            entry["synth_false_positive"] = float(np.mean([(r["synth_p"] or 1) < 0.05 for r in rows]))
        v = [r["verdict"] for r in rows]
        entry["verdicts"] = {k: v.count(k) / len(v) for k in ("Credible", "Use with caution", "Do not trust")}
        res["scenarios"][sc] = entry
        for r in rows:
            all_rows.append({**r, "scenario": sc, "right": abs(r["headline"] - r["truth"]) <= TOLERANCE})

    for verdict in ("Credible", "Use with caution", "Do not trust"):
        sel = [r for r in all_rows if r["verdict"] == verdict]
        res["verdict_calibration"][verdict] = {
            "n": len(sel), "headline_within_tolerance": float(np.mean([r["right"] for r in sel])) if sel else None}
    res["tolerance"] = TOLERANCE
    res["n_per_scenario"] = len(next(iter(raw.values())))
    return res


def markdown(res: dict) -> str:
    L = [f"# Benchmark results ({res['n_per_scenario']} simulated panels per scenario)\n",
         f"True effect is +5 (0 in `noisy_unrelated`). 'Within tolerance' means the estimate is within +-{res['tolerance']} of the truth.\n",
         "## Accuracy by method\n",
         "| Scenario | Naive bias | DiD bias | Synth bias | Naive right | DiD right | Synth right | DiD 95% CI coverage |",
         "|---|---|---|---|---|---|---|---|"]
    for sc, e in res["scenarios"].items():
        L.append(f"| {sc} | {e['naive']['bias']:+.2f} | {e['did']['bias']:+.2f} | {e['synth']['bias']:+.2f} | "
                 f"{e['naive']['within_tol']:.0%} | {e['did']['within_tol']:.0%} | {e['synth']['within_tol']:.0%} | {e['did_ci_coverage']:.0%} |")
    L += ["", "## What the verdict says, per scenario\n", "| Scenario | Credible | Use with caution | Do not trust |", "|---|---|---|---|"]
    for sc, e in res["scenarios"].items():
        v = e["verdicts"]
        L.append(f"| {sc} | {v['Credible']:.0%} | {v['Use with caution']:.0%} | {v['Do not trust']:.0%} |")
    fp = res["scenarios"].get("noisy_unrelated", {})
    if fp:
        L += ["", f"False positives when there is truly no effect (p < 0.05): DiD {fp['did_false_positive']:.0%}, synthetic control {fp['synth_false_positive']:.0%}."]
    L += ["", "## Is the verdict worth listening to?\n",
          "Share of headline estimates that were actually within tolerance, grouped by the verdict the tool gave:\n",
          "| Verdict | Analyses | Headline estimate right |", "|---|---|---|"]
    for k, c in res["verdict_calibration"].items():
        pct = "n/a" if c["headline_within_tolerance"] is None else f"{c['headline_within_tolerance']:.0%}"
        L.append(f"| {k} | {c['n']} | {pct} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    n = ap.parse_args().n
    raw = run(n)
    res = summarise(raw)
    here = Path(__file__).parent
    (here / "results.json").write_text(json.dumps({"summary": res, "raw": raw}, indent=1), encoding="utf-8")
    (here / "RESULTS.md").write_text(markdown(res), encoding="utf-8")
    print(markdown(res))
