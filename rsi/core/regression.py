"""Which tasks did an edit break? A gain in the mean can hide them, so this counts losses apart from gains.

The quantities follow Li et al., Error Books (arXiv 2612.16674, Section 3.1, Eq. 1-3), written from the paper's
equations; its repair step is not implemented. Reporting only: nothing here feeds a loop or a gate.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .evaluate import EvalResult
from .gates import TIE_EPS
from .stats import bootstrap_ci


def _self_noise(m: np.ndarray) -> np.ndarray:
    """Per task: the loss expected if the parent were compared with a fresh run of itself (paper Eq. 2)."""
    k = m.shape[1]
    s = m.sum(axis=1)
    return ((k - 1) * s - (s**2 - (m**2).sum(axis=1))) / (k * (k - 1))


def regression_report(parent: EvalResult, cand: EvalResult, *, min_change: float = 0.5, reps: int = 5000) -> dict:
    """Compare ``cand`` with ``parent`` task by task and say whether it broke more than re-running the parent would.

    With ``p`` and ``c`` a task's mean score under the parent and the candidate (scores in [0, 1]):

    - ``gain`` = mean of ``c * (1 - p)``, ``loss`` = mean of ``(1 - c) * p``, and ``net`` = ``gain - loss``;
    - ``self_noise``: the loss the unchanged parent shows against itself, from its repeated trials;
    - ``excess_loss`` = ``loss - self_noise``, with a 95% bootstrap interval over tasks (``lo``, ``hi``).

    ``regressed`` is True when the whole interval is above zero, False when it is not (which is not proof that nothing
    broke: a few broken tasks stay inside the interval, and fixing noisy tasks lowers ``excess_loss``), and None when it cannot be judged: one trial per task, or
    scores outside [0, 1]; ``note`` then says why. ``broke`` and ``fixed`` list the tasks whose mean moved by at least
    ``min_change``, largest first; ``fell`` gives each task family whose mean fell, worst first. Read both even when
    ``regressed`` is False: damage confined to one family is easy to miss in a test over all tasks.
    """
    pm, cm = parent.trial_matrix(), cand.trial_matrix()
    if set(parent.task_ids) != set(cand.task_ids):
        raise ValueError("parent and candidate were scored on different tasks")
    order = {t: i for i, t in enumerate(cand.task_ids)}
    cm = cm[[order[t] for t in parent.task_ids]] if len(cm) else cm
    out: dict[str, Any] = {
        "n": len(pm),
        "k": parent.k,
        "net": None,
        "gain": None,
        "loss": None,
        "self_noise": None,
        "excess_loss": None,
        "lo": None,
        "hi": None,
        "regressed": None,
        "broke": [],
        "fixed": [],
        "fell": [],
        "note": "",
    }
    if not len(pm):
        return {**out, "note": "no tasks"}
    if not all(m.min() >= -TIE_EPS and m.max() <= 1 + TIE_EPS for m in (pm, cm)):  # NaN fails too
        return {**out, "note": "scores are not in [0, 1], so losses and gains are not defined"}
    p, c = pm.mean(axis=1), cm.mean(axis=1)
    loss = (1 - c) * p
    out.update(net=float((c - p).mean()), gain=float((c * (1 - p)).mean()), loss=float(loss.mean()))
    fam = {t: trs[0].family if trs else "" for t, trs in parent.trials.items()}
    moved = [
        {"task": t, "family": fam[t], "before": float(a), "after": float(b)} for t, a, b in zip(parent.task_ids, p, c)
    ]
    moved.sort(key=lambda r: -abs(r["after"] - r["before"]))  # stable: ties keep task order
    out["broke"] = [r for r in moved if r["before"] - r["after"] >= min_change - TIE_EPS]
    out["fixed"] = [r for r in moved if r["after"] - r["before"] >= min_change - TIE_EPS]
    by_fam: dict[str, list[dict]] = {}
    for row in moved:
        by_fam.setdefault(row["family"], []).append(row)
    fell = [
        {"family": f, "n": len(rs), **{w: float(np.mean([x[w] for x in rs])) for w in ("before", "after")}}
        for f, rs in by_fam.items()
    ]
    fell = [f for f in fell if f["before"] - f["after"] > TIE_EPS]
    out["fell"] = sorted(fell, key=lambda f: f["after"] - f["before"])
    if parent.k < 2:
        return {**out, "note": "one trial per task: run-to-run noise is unknown, use k >= 2 to judge the losses"}
    noise = _self_noise(pm)
    point, lo, hi = bootstrap_ci(loss - noise, reps=reps)
    out.update(self_noise=float(noise.mean()), excess_loss=point, lo=lo, hi=hi, regressed=bool(lo > TIE_EPS))
    missing = parent.n_missing + cand.n_missing
    if missing:
        out["note"] = f"{missing} missing trials count as 0 and can look like losses or gains"
    return out


def describe_regressions(r: dict) -> str:
    """One line for a console: how many tasks broke, and whether that is more than noise."""
    if r["net"] is None:
        return f"regression check skipped: {r['note']}"
    s = f"broke {len(r['broke'])}, fixed {len(r['fixed'])} of {r['n']} tasks"
    if r["excess_loss"] is not None:
        verdict = "REGRESSED: more than noise explains" if r["regressed"] else "not clearly beyond noise"
        s += f"; excess loss {r['excess_loss']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] ({verdict})"
    if r["broke"] and r["fell"]:
        f = r["fell"][0]
        s += f"; hardest hit: {f['family']} {f['before']:.2f} -> {f['after']:.2f} (n={f['n']})"
    return s + (f"; {r['note']}" if r["note"] else "")
