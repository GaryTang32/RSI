"""rsi.core.savings: does a version use fewer tokens, and after how many runs is the search paid back?"""

import json

import pytest

from rsi.core import (
    Artifact,
    EvalResult,
    Execution,
    FunctionDomain,
    MockLLM,
    Task,
    TaskSuite,
    Trial,
    Usage,
    describe_savings,
    savings_report,
    transfer_report,
)
from rsi.core.llm import loop_total


def _ev(tokens, usd=None):
    """One EvalResult from ``{task: [tokens per trial]}`` (0 = the trial reported none)."""
    trials = {
        t: [Trial(t, j, 1.0, tokens=n, cost_usd=(usd or {}).get(t, [0.0] * len(row))[j]) for j, n in enumerate(row)]
        for t, row in tokens.items()
    }
    return EvalResult("a", "holdout", trials, k=max(len(r) for r in tokens.values()))


def test_saving_and_break_even_are_exact_when_every_task_saves_the_same():
    old, new = _ev({f"t{i}": [1000, 1000] for i in range(8)}), _ev({f"t{i}": [750, 750] for i in range(8)})
    r = savings_report(old, new, {"_total": {"total_tokens": 50_000, "cost_usd": 0.0}})["tokens"]
    assert (r["before"], r["after"], r["saved"], r["n"]) == (1000, 750, 250, 8)
    assert r["saved_frac"] == r["frac_lo"] == r["frac_hi"] == pytest.approx(0.25)
    assert r["search"] == 50_000
    assert r["break_even"] == r["break_even_lo"] == r["break_even_hi"] == 200


def test_an_uncertain_saving_has_no_upper_break_even():
    new = {f"t{i}": [700 if i % 2 else 1200] for i in range(10)}
    r = savings_report(_ev({t: [1000] for t in new}), _ev(new), {"_total": {"total_tokens": 1000}})["tokens"]
    assert r["saved"] == 50 and r["lo"] < 0 < r["hi"]
    assert r["break_even"] == 20 and r["break_even_lo"] < 20 and r["break_even_hi"] is None
    assert "may never" in describe_savings({"tokens": r, "usd": None})


def test_a_version_that_uses_more_never_pays_back():
    old, new = _ev({"a": [100], "b": [100]}), _ev({"a": [150], "b": [130]})
    s = savings_report(old, new, {"_total": {"total_tokens": 10}})
    assert s["tokens"]["saved"] == -40 and s["tokens"]["break_even"] is None
    assert "more tokens" in describe_savings(s) and "not paid back" in describe_savings(s)


def test_trials_and_tasks_that_report_no_tokens_are_left_out_not_counted_as_free():
    old, new = _ev({"a": [100, 100], "b": [100, 100]}), _ev({"a": [80, 0], "b": [0, 0]})
    r = savings_report(old, new)["tokens"]
    assert r["n"] == 1 and r["after"] == 80 and r["saved"] == 20
    assert r["lo"] is None and r["hi"] is None  # one task: no interval
    none = savings_report(_ev({"a": [0]}), _ev({"a": [0]}))
    assert none == {"tokens": None, "usd": None}
    assert describe_savings(none) == "token use not reported"


def test_a_search_that_reports_no_spend_is_unknown_not_free():
    old, new = _ev({"a": [100], "b": [100]}), _ev({"a": [50], "b": [50]})
    for usage in (None, {}, {"_total": {"total_tokens": 0, "cost_usd": 0.0}}):
        r = savings_report(old, new, usage)["tokens"]
        assert r["search"] is None and r["break_even"] is None
    assert "paid back" not in describe_savings(savings_report(old, new))


def test_dollars_are_compared_separately():
    old = _ev({"a": [100], "b": [100]}, {"a": [0.02], "b": [0.02]})
    new = _ev({"a": [120], "b": [120]}, {"a": [0.01], "b": [0.01]})
    s = savings_report(old, new, {"_total": {"total_tokens": 1000, "cost_usd": 0.5}})
    assert s["tokens"]["break_even"] is None and s["usd"]["break_even"] == 50
    assert "$" in describe_savings(s)


def test_a_saving_bought_with_a_lower_score_is_pointed_out():
    s = savings_report(_ev({"a": [100], "b": [100]}), _ev({"a": [50], "b": [50]}))
    assert "score" not in describe_savings(s, {"mean_diff": 0.0})
    assert "score is lower" in describe_savings(s, {"mean_diff": -0.1})


def test_transfer_report_adds_savings_per_arm_and_uses_that_arms_search():
    tasks = [Task(f"t{i}", i, 1) for i in range(12)]
    suite = TaskSuite(tasks, {"evolve": [t.id for t in tasks[:6]], "holdout": [t.id for t in tasks[6:]]})
    dom = FunctionDomain(
        suite, lambda art, t, s, llm: Execution(output=1, tokens=int(art["n"])), lambda t, o: (float(o == 1), "")
    )
    arms = {"seed": Artifact({"n": "100"}), "a": Artifact({"n": "90"}), "b": Artifact({"n": "50"})}
    rep = transfer_report(dom, None, arms, search_usage={"a": {"_total": {"total_tokens": 1000}}})
    row = rep["splits"]["holdout"]
    assert row["seed"]["savings"] is None
    assert row["a"]["savings"]["tokens"]["break_even"] == 100
    assert row["b"]["savings"]["tokens"]["saved"] == 50 and row["b"]["savings"]["tokens"]["break_even"] is None
    json.dumps(rep, allow_nan=False)
    with pytest.raises(ValueError, match="typo"):
        transfer_report(dom, None, arms, search_usage={"typo": {}})


def test_loop_total_counts_each_model_once_without_replays_or_the_monitor():
    task, prop = MockLLM(), MockLLM()
    task.meter.add("task", Usage(1, 100, 10, 0.1))
    task.meter.add("task:cached", Usage(0, 500, 50, 0.0))
    task.meter.add("shadow:task", Usage(1, 900, 90, 0.9))
    prop.meter.add("proposer", Usage(1, 20, 2, 0.2))
    t = loop_total(task, prop, task, None)
    assert (t["calls"], t["total_tokens"]) == (2, 132) and t["cost_usd"] == pytest.approx(0.3)


def test_an_unchanged_version_is_described_as_the_same():
    same = _ev({"a": [100], "b": [120]})
    s = savings_report(same, same, {"_total": {"total_tokens": 10}})
    assert describe_savings(s) == "uses as many tokens per run as before; the search used 10 tokens, not paid back"
