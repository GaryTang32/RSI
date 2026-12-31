"""How often does ``rsi.core.regression_report`` flag an artifact, when nothing broke and when something did?

Simulated tasks: 20% always wrong, 30% noisy (pass rate 0.1-0.9), 50% always right. A candidate may fix ten always-wrong
tasks (all of them, if fewer) and break a share of all tasks, taken from the always-right ones. The "masked" cases also
make every noisy task reliable, which cancels breakage in the overall comparison. Each cell gives the flag rate of the
overall comparison alone / of the full report (overall or always-solved tasks). Offline, about a minute:
``python experiments/core-qa/regression_check_power.py``.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from rsi.core import EvalResult, Trial, regression_report
from rsi.core.gates import TIE_EPS

RUNS = 1000
CASES = [  # name, share of tasks broken, always-wrong tasks fixed, noisy tasks fixed too
    ("unchanged", 0.0, 0, False),
    ("fixes only", 0.0, 10, False),
    ("breaks 5%", 0.05, 10, False),
    ("breaks 10%", 0.1, 10, False),
    ("breaks 20%", 0.2, 10, False),
    ("masked 0%", 0.0, 10, True),
    ("masked 10%", 0.1, 10, True),
    ("masked 20%", 0.2, 10, True),
]


def _ev(m: np.ndarray) -> EvalResult:
    return EvalResult(
        "a", "s", {str(i): [Trial(str(i), j, float(v)) for j, v in enumerate(r)] for i, r in enumerate(m)}, m.shape[1]
    )


def flag_rate(job: tuple[int, int, float, int, bool]) -> tuple[float, float]:
    n, k, share, fixes, steady = job
    rng = np.random.default_rng(0)
    overall = full = 0
    for _ in range(RUNS):
        kind = rng.choice(3, size=n, p=(0.2, 0.3, 0.5))
        p = np.where(kind == 1, rng.uniform(0.1, 0.9, n), kind == 2)
        c = p.copy()
        c[rng.permutation(np.flatnonzero(kind == 2))[: round(share * n)]] = 0
        c[rng.permutation(np.flatnonzero(kind == 0))[:fixes]] = 1
        if steady:
            c[kind == 1] = 1
        parent, cand = (_ev((rng.random((n, k)) < q[:, None]).astype(float)) for q in (p, c))
        r = regression_report(parent, cand, reps=1000)
        overall += r["lo"] > TIE_EPS
        full += r["regressed"]
    return overall / RUNS, full / RUNS


def main() -> None:
    sizes = [(20, 2), (20, 3), (20, 5), (75, 2), (75, 3), (75, 5)]
    jobs = [(n, k, *case) for n, k in sizes for _, *case in CASES]
    with ProcessPoolExecutor() as ex:
        rates = list(ex.map(flag_rate, jobs))
    print("tasks  k  " + "  ".join(f"{name:>11s}" for name, *_ in CASES))
    for i, (n, k) in enumerate(sizes):
        row = rates[i * len(CASES) : (i + 1) * len(CASES)]
        print(f"{n:5d}  {k}  " + "  ".join(f"{a:5.3f}/{b:5.3f}" for a, b in row))


if __name__ == "__main__":
    main()
