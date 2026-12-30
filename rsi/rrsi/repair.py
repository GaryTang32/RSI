"""Regression repair (``Config.regression_repair``): one repair of a candidate that helped some tasks and broke others.

After Li et al., Error Books (arXiv 2612.16674, Section 4.2), written from the paper. The repaired version joins the
round as an extra candidate (``A`` -> ``Afix``) and faces the same critic and Algorithm 2, in place of the paper's own
acceptance rule. The original stays in the round, so a bad repair costs an evaluation but cannot displace it.
"""

from __future__ import annotations

import json

from ..core.domain import Trial
from ..core.evaluate import EvalResult
from ..core.regression import regression_report
from .evaluate import Measurement

FIX = "fix"  # variant suffix of a repaired candidate
N_BROKE, N_FIXED = 6, 3  # traces shown, as in the paper

TASK = """REGRESSION REPAIR: this candidate is already in the working tree (reflected in the current harness source). It was
evaluated against the incumbent H_t. It solved some tasks the incumbent failed, but lost others the incumbent solved, by more
than the incumbent's own run-to-run noise. The numbers are below; the traces are this candidate's runs on tasks it broke and
on tasks it fixed.

Make the smallest change that restores what broke and keeps what improved: narrow the condition under which the new
behaviour applies, or remove the one edit that causes the damage. Do not go back to the incumbent, and do not add anything
specific to the tasks shown: every hard rule still applies. Then submit done() with the edits array describing the whole
candidate as it now stands.

=== WHAT THIS CANDIDATE CHANGED IN THE SCORES ===
"""


def _eval_result(m: Measurement) -> EvalResult:
    families = {t: (trs[0].get("family") if trs else None) or "default" for t, trs in m.trials.items()}
    trials = {
        t: [Trial(t, j, r, family=families.get(t, "default")) for j, r in enumerate(res.rewards)]
        for t, res in m.per_task.items()
    }
    return EvalResult(m.artifact_id, m.split, trials, m.k, n_missing=m.missing)


def repair_brief(inc: Measurement, cand: Measurement) -> dict | None:
    """Scores and per-family table of a candidate worth repairing, or None.

    Worth repairing: beyond the incumbent's own noise it gained somewhere and lost somewhere, either over all tasks or on
    the tasks the incumbent always solved. Point estimates decide, as in the paper: Algorithm 2 judges the result anyway.
    """
    r = regression_report(_eval_result(inc), _eval_result(cand), reps=200)  # the interval is not used
    if r["excess_loss"] is None:
        return None
    solid = r["solid"]
    lost = r["excess_loss"] > 1e-9 or (solid["n"] > 0 and solid["loss"] - solid["noise"] > 1e-9)
    if not lost or r["gain"] - r["self_noise"] <= 1e-9:
        return None
    im, cm = inc.task_means(), cand.task_means()
    fams: dict[str, list[str]] = {}
    for t, trs in inc.trials.items():
        fams.setdefault((trs[0].get("family") if trs else None) or "default", []).append(t)
    table = [
        {
            "family": f,
            "tasks": len(ts),
            "incumbent": round(sum(im[t] for t in ts) / len(ts), 3),
            "candidate": round(sum(cm[t] for t in ts) / len(ts), 3),
        }
        for f, ts in fams.items()
    ]
    table.sort(key=lambda row: row["candidate"] - row["incumbent"])
    return {
        "gain": round(r["gain"], 4),
        "loss": round(r["loss"], 4),
        "noise_in_each": round(r["self_noise"], 4),
        "always_solved_tasks": {"n": solid["n"], "loss": solid["loss"] and round(solid["loss"], 4)},
        "families_worst_first": table,
    }


def task_text(brief: dict, edits: list[dict]) -> str:
    return TASK + json.dumps({**brief, "your_declared_edits": edits}, ensure_ascii=False, indent=1, default=str)


def evidence(inc: Measurement, cand: Measurement) -> dict[str, dict]:
    """The candidate's worst trial on the tasks that fell most and its best on those that rose most, spread over families."""
    im, cm = inc.task_means(), cand.task_means()

    def pick(sign: int, n: int) -> list[str]:
        moved = sorted((t for t in im if sign * (cm[t] - im[t]) > 1e-9), key=lambda t: -sign * (cm[t] - im[t]))
        rank: dict[str, int] = {}
        order = []
        for i, t in enumerate(moved):
            f = str((cand.trials.get(t) or [{}])[0].get("family"))
            order.append((rank.setdefault(f, 0), i, t))
            rank[f] += 1
        return [t for _, _, t in sorted(order)][:n]

    out: dict[str, dict] = {}
    for tasks, choose in ((pick(-1, N_BROKE), min), (pick(1, N_FIXED), max)):
        for t in tasks:
            if trs := cand.trials.get(t):
                out[t] = dict(choose(trs, key=lambda d: d.get("score", 0.0)), _role="fail" if choose is min else "win")
    return out
