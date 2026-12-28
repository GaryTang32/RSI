"""Does a version use fewer tokens, and after how many runs is the search paid back? Reporting only.

The break-even count is the one used by arXiv 2612.22689: what the search spent, divided by what each run now saves.
The intervals are ours.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .evaluate import EvalResult


def _task_means(r: EvalResult, field: str) -> dict[str, float]:
    """Mean use per run of each task, over the trials that reported any (a crash reports 0 and is not a saving)."""
    out = {}
    for tid, trials in r.trials.items():
        used = [float(getattr(t, field)) for t in trials if getattr(t, field)]
        if used:
            out[tid] = float(np.mean(used))
    return out


def _compare(parent: EvalResult, cand: EvalResult, field: str, search: float, reps: int) -> dict[str, Any] | None:
    a, b = _task_means(parent, field), _task_means(cand, field)
    ids = [t for t in a if t in b]
    if not ids:
        return None
    p, c = np.array([a[t] for t in ids]), np.array([b[t] for t in ids])
    before, after = float(p.mean()), float(c.mean())
    saved = before - after
    lo = hi = frac_lo = frac_hi = None
    if len(ids) > 1:  # one task has no spread to resample
        idx = np.random.default_rng(0).integers(0, len(ids), (reps, len(ids)))
        bp, bc = p[idx].mean(axis=1), c[idx].mean(axis=1)
        lo, hi = (float(q) for q in np.quantile(bp - bc, [0.025, 0.975]))
        frac_lo, frac_hi = (float(q) for q in np.quantile(1 - bc / bp, [0.025, 0.975]))

    def runs(per_run: float | None) -> float | None:
        return search / per_run if search > 0 and per_run is not None and per_run > 0 else None

    return {
        "n": len(ids),
        "before": before,
        "after": after,
        "saved": saved,
        "lo": lo,
        "hi": hi,
        "saved_frac": saved / before,
        "frac_lo": frac_lo,
        "frac_hi": frac_hi,
        "search": search if search > 0 else None,
        "break_even": runs(saved),
        "break_even_lo": runs(hi),
        "break_even_hi": runs(lo),
    }


def savings_report(parent: EvalResult, cand: EvalResult, usage: dict | None = None, *, reps: int = 5000) -> dict:
    """Compare what ``cand`` and ``parent`` spend per run of a task, paired by task.

    ``usage`` is the ``usage`` of the :class:`~rsi.core.run.ImprovementResult` that produced ``cand``.

    Returns:
        ``{"tokens": row, "usd": row}``; a row is None when no task reported that unit in both versions. In a row,
        ``saved`` is the mean saving per run with a 95% bootstrap interval over tasks (``lo``, ``hi``; None for a
        single task) and ``saved_frac`` the same as a share. ``break_even`` is the number of runs after which
        ``search`` (what the search spent) is paid back: None when nothing is saved or the spend is unknown.
        ``break_even_lo`` and ``break_even_hi`` follow from the interval; ``break_even_hi`` is None when the interval
        reaches zero, because the search may then never pay back.

    A saving says nothing about quality: read it next to the score.
    """
    total = (usage or {}).get("_total") or {}
    tokens = total.get("total_tokens") or total.get("input_tokens", 0) + total.get("output_tokens", 0)
    return {
        "tokens": _compare(parent, cand, "tokens", float(tokens), reps),
        "usd": _compare(parent, cand, "cost_usd", float(total.get("cost_usd") or 0.0), reps),
    }


def _describe(r: dict, unit: str) -> str:
    def amount(x: float) -> str:
        return f"${x:,.4g}" if unit == "usd" else f"{x:,.0f} tokens"

    if r["saved"] == 0:
        s = f"{'costs as much' if unit == 'usd' else 'uses as many tokens'} per run as before"
    elif r["saved"] > 0:
        s = f"saves {amount(r['saved'])} per run ({r['saved_frac']:.1%}"
    elif unit == "usd":
        s = f"costs {amount(-r['saved'])} more per run ({-r['saved_frac']:.1%}"
    else:
        s = f"uses {-r['saved']:,.0f} more tokens per run ({-r['saved_frac']:.1%}"
    if r["saved"] == 0:
        pass
    elif r["lo"] is None:
        s += ", one task)"
    else:
        ends = (r["frac_lo"], r["frac_hi"]) if r["saved"] > 0 else (-r["frac_hi"], -r["frac_lo"])
        s += f" [{ends[0]:.1%}, {ends[1]:.1%}])"
    if r["search"] is None:
        return s
    s += f"; the search used {amount(r['search'])}, "
    if r["break_even"] is None:
        return s + "not paid back"
    s += f"paid back after about {np.ceil(r['break_even']):,.0f} runs"
    if r["lo"] is not None:
        if r["break_even_hi"] is None:
            s += f" (at least {np.ceil(r['break_even_lo']):,.0f}; it may never be)"
        else:
            s += f" [{np.ceil(r['break_even_lo']):,.0f}, {np.ceil(r['break_even_hi']):,.0f}]"
    return s


def describe_savings(s: dict, vs_reference: dict | None = None) -> str:
    """One line for a console; ``vs_reference`` (the score comparison) adds a warning when the score fell."""
    parts = [_describe(s[u], u) for u in ("tokens", "usd") if s[u] is not None]
    if not parts:
        return "token use not reported"
    if vs_reference and vs_reference["mean_diff"] < 0:
        parts.append("the score is lower too, so this is not a like-for-like saving")
    return "; ".join(parts)
