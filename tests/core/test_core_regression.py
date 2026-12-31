"""rsi.core.regression: which tasks an edit broke, and whether that is more than run-to-run noise."""

import json

import numpy as np
import pytest

from rsi.core import (
    Artifact,
    EvalResult,
    FunctionDomain,
    Task,
    TaskSuite,
    Trial,
    describe_regressions,
    regression_report,
    transfer_report,
)


def _ev(rows, families=None, missing=0):
    trials = {
        t: [Trial(t, j, float(v), family=(families or {}).get(t, "all")) for j, v in enumerate(row)]
        for t, row in rows.items()
    }
    return EvalResult("a", "holdout", trials, k=max((len(r) for r in rows.values()), default=1), n_missing=missing)


def test_a_mean_gain_does_not_hide_broken_tasks():
    parent = _ev({f"t{i}": [1, 1] if i < 10 else [0, 0] for i in range(30)})
    cand = _ev({f"t{i}": [0, 0] if i < 6 else [1, 1] for i in range(30)})
    r = regression_report(parent, cand)
    assert r["net"] == pytest.approx(14 / 30) and r["gain"] == pytest.approx(20 / 30)
    assert r["loss"] == pytest.approx(6 / 30) and r["self_noise"] == 0
    assert r["regressed"] is True and r["lo"] > 0
    assert [x["task"] for x in r["broke"]] == [f"t{i}" for i in range(6)] and len(r["fixed"]) == 20
    assert "REGRESSED" in describe_regressions(r)


def test_quantities_match_the_paper_equations():
    rng = np.random.default_rng(3)
    e = rng.integers(0, 2, (12, 3))
    c = rng.integers(0, 2, (12, 1))
    r = regression_report(_ev({f"t{i}": x for i, x in enumerate(e)}), _ev({f"t{i}": x for i, x in enumerate(c)}))
    n, k = e.shape
    noise = sum(e[i, a] * (1 - e[i, b]) for i in range(n) for a in range(k) for b in range(k) if a != b)
    p = e.mean(1)
    assert r["self_noise"] == pytest.approx(noise / (n * k * (k - 1)))  # Eq. 2
    assert r["loss"] == pytest.approx(np.mean((1 - c[:, 0]) * p))
    assert r["net"] == pytest.approx(r["gain"] - r["loss"])  # Eq. 1
    assert r["excess_loss"] == pytest.approx(r["loss"] - r["self_noise"])  # Eq. 3


def test_an_unchanged_noisy_artifact_is_rarely_flagged():
    rng = np.random.default_rng(0)
    flags = 0
    for _ in range(200):
        p = rng.uniform(0, 1, 40)[:, None]
        a, b = (_ev({f"t{i}": x for i, x in enumerate((rng.random((40, 2)) < p).astype(float))}) for _ in range(2))
        flags += regression_report(a, b, reps=500)["regressed"]
    assert flags <= 12  # 2.5% nominal, one-sided


def test_one_trial_lists_tasks_but_gives_no_verdict():
    r = regression_report(_ev({"a": [1], "b": [1]}), _ev({"a": [0], "b": [1]}))
    assert r["regressed"] is None and r["excess_loss"] is None and "k >= 2" in r["note"]
    assert [x["task"] for x in r["broke"]] == ["a"]
    assert "k >= 2" in describe_regressions(r)


def test_scores_outside_the_unit_interval_are_skipped_not_misjudged():
    r = regression_report(_ev({"a": [-2.8, -2.8]}), _ev({"a": [-2.6, -2.6]}))
    assert r["regressed"] is None and r["loss"] is None and not r["broke"]
    assert describe_regressions(r).startswith("regression check skipped")
    nan = regression_report(_ev({"a": [1, 1]}), _ev({"a": [float("nan"), 1]}))
    assert nan["regressed"] is None and nan["net"] is None


def test_the_hardest_hit_family_is_named_even_without_a_verdict():
    fam = {f"t{i}": "invoice" if i < 3 else "other" for i in range(40)}
    parent = _ev({t: [1, 1] for t in fam}, fam)
    cand = _ev({t: [0, 0] if t in ("t0", "t1") else [1, 1] for t in fam}, fam)
    r = regression_report(parent, cand)
    assert r["regressed"] is False
    assert r["fell"] == [{"family": "invoice", "n": 3, "before": 1.0, "after": pytest.approx(1 / 3)}]
    assert "hardest hit: invoice 1.00 -> 0.33 (n=3)" in describe_regressions(r)


def _masked(k, n_broken, half):
    """20 always-solved tasks of which some break, plus 20 half-solved ones that all get fixed."""
    parent = {f"s{i}": [1] * k for i in range(20)} | {f"h{i}": half for i in range(20)}
    cand = {f"s{i}": [0] * k if i < n_broken else [1] * k for i in range(20)} | {f"h{i}": [1] * k for i in range(20)}
    return _ev(parent), _ev(cand)


def test_fixing_noisy_tasks_no_longer_hides_broken_solid_ones():
    r = regression_report(*_masked(4, 8, [1, 0, 1, 0]))
    assert r["excess_loss"] < 0.05 and r["lo"] < 0  # the overall comparison cannot see it
    assert r["solid"]["n"] == 20 and r["solid"]["loss"] == pytest.approx(8 / 20) and r["solid"]["noise"] == 0
    assert r["solid"]["lo"] > 0 and r["solid"]["regressed"] is True
    assert r["regressed"] is True
    assert "always solved" in describe_regressions(r) and "REGRESSED" in describe_regressions(r)


def test_lucky_passes_are_not_mistaken_for_solid_tasks():
    """Two passes out of two is often luck: comparing against such tasks without a correction flags most null runs."""
    rng = np.random.default_rng(1)
    solid = naive = 0
    for _ in range(200):
        p = rng.uniform(0, 1, 40)[:, None]
        a, b = (_ev({f"t{i}": x for i, x in enumerate((rng.random((40, 2)) < p).astype(float))}) for _ in range(2))
        r = regression_report(a, b, reps=500)
        solid += r["solid"]["regressed"]
        naive += r["solid"]["loss"] > 0.15
    assert solid <= 6 and naive > 100


def test_solid_task_noise_is_the_failure_rate_given_every_other_trial_passed():
    r = regression_report(_ev({"a": [1, 1], "b": [1, 0], "c": [0, 0]}), _ev({"a": [1, 0], "b": [1, 1], "c": [0, 0]}))
    # trials whose sibling passed: a, a, and b's second one, which failed
    assert r["solid"]["noise"] == pytest.approx(1 / 3) and r["solid"]["loss"] == pytest.approx(1 / 2)


def test_no_solid_verdict_without_solid_tasks_or_repeats():
    r = regression_report(_ev({"a": [1, 0], "b": [0, 0]}), _ev({"a": [1, 0], "b": [0, 0]}))
    assert r["solid"]["n"] == 0 and r["solid"]["regressed"] is None and r["regressed"] is False
    assert regression_report(_ev({"a": [1]}), _ev({"a": [0]}))["solid"] is None


def test_task_order_is_irrelevant_and_mismatched_tasks_raise():
    r = regression_report(_ev({"a": [1, 1], "b": [0, 0]}), _ev({"b": [0, 0], "a": [1, 1]}))
    assert r["loss"] == 0 and r["gain"] == 0
    with pytest.raises(ValueError, match="different tasks"):
        regression_report(_ev({"a": [1, 1]}), _ev({"b": [1, 1]}))


def test_missing_trials_are_noted():
    assert "missing" in regression_report(_ev({"a": [1, 1]}), _ev({"a": [0, 0]}, missing=2))["note"]


def test_transfer_report_carries_the_check_for_every_arm_but_the_reference():
    tasks = [Task(f"t{i}", i, i % 2, family="even" if i % 2 == 0 else "odd") for i in range(20)]
    suite = TaskSuite(tasks, {"evolve": [t.id for t in tasks[:10]], "holdout": [t.id for t in tasks[10:]]})
    dom = FunctionDomain(suite, lambda art, t, s, llm: int(art["a"]), lambda t, o: (float(o == t.target), ""))
    rep = transfer_report(dom, None, {"seed": Artifact({"a": "0"}), "new": Artifact({"a": "1"})}, k=2)
    row = rep["splits"]["holdout"]
    assert row["seed"]["regressions"] is None
    r = row["new"]["regressions"]
    assert r["net"] == 0 and r["regressed"] is True and r["fell"][0]["family"] == "even" and len(r["broke"]) == 5
    json.dumps(rep)
