"""Command line: didit analyze | simulate | demo."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .core import analyze
from .report import build_html
from .simulate import SCENARIOS, simulate_panel


def _analyze(args) -> int:
    df = pd.read_csv(args.csv)
    treated = [t.strip() for t in args.treated_units.split(",")] if args.treated_units else None
    if treated is not None and pd.api.types.is_numeric_dtype(df[args.unit]):
        treated = [type(df[args.unit].iloc[0])(t) for t in treated]
    a = analyze(df, unit=args.unit, time=args.time, outcome=args.outcome, intervention=args.intervention,
                treated_units=treated, treated_col=args.treated_col, run_synth=not args.no_synth)
    print(a.summary())
    if args.out:
        Path(args.out).write_text(build_html(a, args.title), encoding="utf-8")
        print(f"\nReport written to {args.out}")
    return 0


def _simulate(args) -> int:
    df, truth = simulate_panel(args.scenario, seed=args.seed)
    df.to_csv(args.out, index=False)
    print(f"Wrote {args.out}. Truth: {truth}")
    return 0


def _demo(args) -> int:
    df, truth = simulate_panel(args.scenario, seed=args.seed)
    a = analyze(df, unit="unit", time="period", outcome="outcome", intervention=truth["t0"], treated_col="treated")
    print(f"Scenario: {args.scenario} - {SCENARIOS[args.scenario]}\nTrue effect: {truth['effect']:+.1f}\n")
    print(a.summary())
    if args.out:
        Path(args.out).write_text(build_html(a, f"Demo: {args.scenario}"), encoding="utf-8")
        print(f"\nReport written to {args.out}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="didit", description="Did the change actually work?")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="analyse a CSV panel")
    a.add_argument("csv")
    a.add_argument("--unit", required=True)
    a.add_argument("--time", required=True)
    a.add_argument("--outcome", required=True)
    a.add_argument("--intervention", required=True, help="first period in which treated units are exposed")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--treated-units", help="comma-separated ids of treated units")
    g.add_argument("--treated-col", help="boolean column, True for treated units")
    a.add_argument("--no-synth", action="store_true")
    a.add_argument("--out")
    a.add_argument("--title")
    a.set_defaults(fn=_analyze)

    s = sub.add_parser("simulate", help="write a simulated panel with a known effect")
    s.add_argument("--scenario", choices=sorted(SCENARIOS), default="parallel")
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--out", default="panel.csv")
    s.set_defaults(fn=_simulate)

    d = sub.add_parser("demo", help="simulate and analyse in one step")
    d.add_argument("--scenario", choices=sorted(SCENARIOS), default="parallel")
    d.add_argument("--seed", type=int, default=0)
    d.add_argument("--out")
    d.set_defaults(fn=_demo)

    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
