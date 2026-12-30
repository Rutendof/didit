"""Self-contained HTML report (charts embedded as base64 PNG)."""
from __future__ import annotations

import base64
import html
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .core import Analysis  # noqa: E402
from .verdict import CAUTION, CREDIBLE, UNTRUSTED  # noqa: E402

INK, MUTED, TREAT, CTRL, SYN = "#1b1f3b", "#6b7088", "#e4572e", "#4a6fa5", "#17a589"
VERDICT_COLOUR = {CREDIBLE: "#17a589", CAUTION: "#e0a100"}


def _png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTED)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#cfd3e0")


def _period_ticks(ax, a: Analysis):
    """Label the x axis with the real periods (years, dates...) instead of 0..T-1."""
    idx = np.unique(np.linspace(0, len(a.periods) - 1, 6).round().astype(int))
    ax.set_xticks(idx)
    ax.set_xticklabels([str(a.periods[i])[:10] for i in idx])


def _x(a: Analysis):
    return np.arange(len(a.periods)), a.t0 - 0.5


def fig_paths(a: Analysis) -> str:
    x, cut = _x(a)
    tr = [a.units.index(u) for u in a.treated_units]
    co = [a.units.index(u) for u in a.control_units]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for j in co:
        ax.plot(x, a.Y[:, j], color=CTRL, alpha=0.12, lw=1)
    ax.plot(x, a.Y[:, tr].mean(1), color=TREAT, lw=2.6, label="Treated (average)")
    if a.synth is not None:
        ax.plot(x, a.synth.synthetic, color=SYN, lw=2.4, ls="--", label="What would have happened (synthetic control)")
    ax.plot(x, a.Y[:, co].mean(1), color=CTRL, lw=1.8, label="Comparison units (average)")
    ax.axvline(cut, color=INK, lw=1, ls=":")
    ax.text(cut, ax.get_ylim()[1], "  change", va="top", color=INK, fontsize=9)
    ax.set_title("The outcome before and after the change", loc="left", color=INK, fontsize=12, fontweight="bold")
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    _period_ticks(ax, a)
    _style(ax)
    return _png(fig)


def fig_gap(a: Analysis) -> str:
    x, cut = _x(a)
    gap = a.did.gap
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.plot(x, gap, color=TREAT, lw=2)
    ax.axhline(0, color="#cfd3e0", lw=1)
    ax.axvline(cut, color=INK, lw=1, ls=":")
    if a.t0 >= 4:
        b, m = np.polyfit(x[: a.t0], gap[: a.t0], 1)[::-1]
        ax.plot(x, b + m * x, color=MUTED, lw=1.4, ls="--", label="Pre-change trend, extended")
        ax.legend(frameon=False, fontsize=8.5)
    ax.set_title("Treated minus comparison: was the gap already moving?", loc="left", color=INK, fontsize=12, fontweight="bold")
    _period_ticks(ax, a)
    _style(ax)
    return _png(fig)


def fig_placebo(a: Analysis) -> str | None:
    if a.synth is None or not a.synth.placebo_effects:
        return None
    fig, ax = plt.subplots(figsize=(8, 2.8))
    ax.hist(a.synth.placebo_effects, bins=14, color="#cfd3e0")
    ax.axvline(a.synth.estimate, color=TREAT, lw=2.6)
    ax.text(a.synth.estimate, ax.get_ylim()[1], " actual treated", color=TREAT, va="top", fontsize=9)
    ax.set_title("Is the effect unusual? (same method on units that were NOT treated)", loc="left", color=INK, fontsize=12, fontweight="bold")
    _style(ax)
    return _png(fig)


def build_html(a: Analysis, title: str | None = None) -> str:
    colour = VERDICT_COLOUR.get(a.verdict, "#c0392b")
    d = a.did
    sign = "up" if a.effect > 0 else "down"
    if a.verdict == UNTRUSTED:
        headline = (f"The data cannot support a trustworthy estimate of what the change did to <b>{html.escape(a.outcome)}</b>. "
                    f"Taken at face value the methods say {a.effect:+.2f}, but the checks below show why that number should not be quoted.")
    elif a.verdict == CAUTION:
        headline = (f"The change probably moved <b>{html.escape(a.outcome)}</b> {sign} by about <b>{abs(a.effect):.2f}</b> "
                    f"({abs(a.relative_effect):.1%} of what it would otherwise have been), but treat the size as approximate.")
    else:
        headline = (f"The best estimate is that the change moved <b>{html.escape(a.outcome)}</b> {sign} by "
                    f"<b>{abs(a.effect):.2f}</b> ({abs(a.relative_effect):.1%} of what it would otherwise have been).")
    imgs = [fig_paths(a), fig_gap(a), fig_placebo(a)]
    rows = "".join(
        f'<li class="{c.status}"><span>{ {"pass": "OK", "warn": "WATCH", "fail": "PROBLEM"}[c.status] }</span>'
        f'<div><b>{html.escape(c.name)}</b><br>{html.escape(c.message)}</div></li>' for c in a.checks)
    notes = "".join(f"<p class='note'>{html.escape(n)}</p>" for n in a.notes)
    figs = "".join(f'<img alt="" src="data:image/png;base64,{i}">' for i in imgs if i)
    synth_row = (f"<tr><td>Synthetic control</td><td>{a.synth.estimate:+.2f}</td><td>placebo p = "
                 f"{a.synth.p_value:.3f}</td></tr>") if a.synth and a.synth.p_value is not None else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title or 'didit report')}</title>
<style>
body{{font:16px/1.55 system-ui,Segoe UI,sans-serif;color:{INK};max-width:860px;margin:40px auto;padding:0 20px}}
h1{{font-size:1.5rem;margin:0 0 4px}} .sub{{color:{MUTED};margin-bottom:24px}}
.verdict{{border-left:8px solid {colour};background:{colour}14;padding:18px 22px;border-radius:8px;margin:18px 0}}
.verdict h2{{margin:0 0 6px;color:{colour};font-size:1.25rem}}
table{{border-collapse:collapse;width:100%;margin:12px 0}} td,th{{padding:8px 10px;border-bottom:1px solid #e3e6ef;text-align:left}}
ul{{list-style:none;padding:0}} li{{display:flex;gap:14px;padding:10px 0;border-bottom:1px solid #eceef5}}
li span{{flex:0 0 76px;font-size:.72rem;font-weight:700;letter-spacing:.06em;padding-top:3px}}
li.pass span{{color:#17a589}} li.warn span{{color:#b9770e}} li.fail span{{color:#c0392b}}
img{{width:100%;margin:10px 0 22px}} .note{{color:{MUTED};font-size:.9rem}}
</style></head><body>
<h1>{html.escape(title or 'Did it actually work?')}</h1>
<div class="sub">{len(a.treated_units)} treated unit(s) vs {len(a.control_units)} comparison units &middot; {a.t0} periods before, {len(a.periods) - a.t0} after</div>
<div class="verdict"><h2>{a.verdict}</h2><p>{headline}</p></div>
<h3>The estimates</h3>
<table><tr><th>Method</th><th>Effect</th><th>Uncertainty</th></tr>
<tr><td>Naive before/after</td><td>{a.naive:+.2f}</td><td>ignores everything else that changed</td></tr>
<tr><td>Difference-in-differences</td><td>{d.estimate:+.2f}</td><td>95% CI [{d.ci[0]:+.2f}, {d.ci[1]:+.2f}]</td></tr>{synth_row}</table>
<h3>Why this verdict</h3><ul>{rows}</ul>{notes}
<h3>Pictures</h3>{figs}
<p class="note">Generated by didit. Causal claims rest on assumptions no software can verify; the checks above show where the data supports or contradicts them.</p>
</body></html>"""
