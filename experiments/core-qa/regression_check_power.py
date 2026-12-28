"""How often does ``rsi.core.regression_report`` flag an artifact, when nothing broke and when something did?

Simulated tasks: 20% always wrong, 30% noisy (pass rate 0.1-0.9), 50% always right. A candidate may fix ten always-wrong
tasks (all of them, if fewer) and break a share of all tasks, taken from the always-right ones. Offline, under a minute:
``python experiments/core-qa/regression_check_power.py``.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from rsi.core import EvalResult, Trial, regression_report

RUNS = 1000
CASES = [("unchanged", 0.0, 0), ("fixes only", 0.0, 10), ("breaks 5%", 0.05, 10), ("breaks 10%", 0.1, 10)]
CASES.append(("breaks 20%", 0.2, 10))


def _ev(m: np.ndarray) -> EvalResult:
    return EvalResult(
        "a", "s", {str(i): [Trial(str(i), j, float(v)) for j, v in enumerate(r)] for i, r in enumerate(m)}, m.shape[1]
    )


def flag_rate(job: tuple[int, int, float, int]) -> float:
    n, k, share, fixes = job
    rng = np.random.default_rng(0)
    flags = 0
    for _ in range(RUNS):
        kind = rng.choice(3, size=n, p=(0.2, 0.3, 0.5))
        p = np.where(kind == 1, rng.uniform(0.1, 0.9, n), kind == 2)
        c = p.copy()
        c[rng.permutation(np.flatnonzero(kind == 2))[: round(share * n)]] = 0
        c[rng.permutation(np.flatnonzero(kind == 0))[:fixes]] = 1
        parent, cand = (_ev((rng.random((n, k)) < q[:, None]).astype(float)) for q in (p, c))
        flags += regression_report(parent, cand, reps=1000)["regressed"]
    return flags / RUNS


def main() -> None:
    sizes = [(20, 2), (20, 3), (75, 2), (75, 3)]
    jobs = [(n, k, share, fixes) for n, k in sizes for _, share, fixes in CASES]
    with ProcessPoolExecutor() as ex:
        rates = list(ex.map(flag_rate, jobs))
    print("tasks  k  " + "  ".join(f"{name:>10s}" for name, *_ in CASES))
    for i, (n, k) in enumerate(sizes):
        row = rates[i * len(CASES) : (i + 1) * len(CASES)]
        print(f"{n:5d}  {k}  " + "  ".join(f"{r:10.3f}" for r in row))


if __name__ == "__main__":
    main()
