"""E14: does running the candidate and the incumbent in turns stop machine drift from passing for a gain? (offline)

One candidate is judged against an incumbent whose recorded runs came first, as in the loop. Every run's score is
``level + drift * (run number) + noise`` (noise sd 1, lower is better). ``drift < 0`` is a machine that keeps getting
better, ``drift > 0`` one that keeps getting worse. ``keep`` is how often each rule keeps the candidate, and ``runs``
how many runs it spends on it. The rules are the package's own, driven as the loop drives them.

Usage: python experiments/autoresearch/e14_paired_drift.py [--reps 1000]
"""

from __future__ import annotations

import argparse
import json

import numpy as np

from rsi.autoresearch import KeepContext, Samples, make_keep_rule

RULES = {"strict": {}, "rigor": {"reps": 2000}, "paired": {}, "paired8": {"pairs": 8}}
DRIFTS = (0.0, -0.3, 0.3)
GAINS = {"no real change": 0.0, "real gain of 2 sd": 2.0}


def judge(rule, gain: float, drift: float, rng, gap: int = 5) -> tuple[bool, int]:
    """One decision: ``(kept, runs spent on the candidate)``; ``gap`` runs passed since the incumbent was scored."""
    clock = 0

    def run(level: float) -> float:
        nonlocal clock
        clock += 1
        return level + drift * clock + rng.normal()

    n, ctx = rule.repeats, KeepContext(direction="min")
    if rule.paired:
        clock += gap
        cand, inc = [], []
        for i in range(n):
            for side in ("c", "i") if i % 2 == 0 else ("i", "c"):
                (cand if side == "c" else inc).append(run(-gain if side == "c" else 0.0))
            if i + 1 < n and not rule.undecided(rule.gains(cand, inc, "min")):
                return False, 2 * (i + 1)
        return rule.decide(Samples(cand), Samples(inc), ctx).accept, 2 * n
    inc = Samples([run(0.0) for _ in range(n)])
    clock += gap
    cand = [run(-gain)]
    if n > 1 and rule.early_reject(cand[0], inc, "min"):
        return False, 1
    cand += [run(-gain) for _ in range(n - 1)]
    return rule.decide(Samples(cand), inc, ctx).accept, n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=1000)
    reps = ap.parse_args().reps
    out = []
    for what, gain in GAINS.items():
        for drift in DRIFTS:
            for name, kw in RULES.items():
                rule = make_keep_rule(name.rstrip("8"), **kw)
                rng = np.random.default_rng(0)
                res = [judge(rule, gain, drift, rng) for _ in range(reps)]
                row = {
                    "case": what,
                    "drift": drift,
                    "rule": name,
                    "keep": float(np.mean([k for k, _ in res])),
                    "runs": float(np.mean([r for _, r in res])),
                }
                out.append(row)
                print(f"{what:18s} drift {drift:+.1f}  {name:8s} keeps {row['keep']:6.1%}  runs {row['runs']:.1f}")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
