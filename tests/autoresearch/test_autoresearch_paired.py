"""keep_rule="paired": candidate and current best run in turns, so machine drift cannot pass for a gain."""

import numpy as np
import pytest
from autoresearch_helpers import candidates, kept, quiet

from rsi.autoresearch import (
    AutoresearchLoop,
    LandscapeTask,
    MockResearchAgent,
    PairedKeep,
    ResearchTask,
    RunOutcome,
    Samples,
    ScriptedEdit,
    make_keep_rule,
)
from rsi.autoresearch.parallel import ParallelAutoresearchLoop
from rsi.core import Artifact


class ClockTask(ResearchTask):
    """A loss set by ``train.py`` plus a drift that changes with every run, like a machine warming up."""

    name, metric, direction = "clock", "loss", "min"
    editable_paths, locked_paths = ("train.py",), ()

    def __init__(self, drift=0.0, crash_after=None, direction="min"):
        base = LandscapeTask()
        self.budget, self.audit_splits, self.run_command = base.budget, (), "python train.py"
        self.drift, self.crash_after, self.direction = drift, crash_after, direction
        self.log = []  # (loss written in the file, seed)

    def seed_artifact(self):
        return Artifact({"train.py": "1.0\n"})

    def sealed_files(self):
        return {}

    def describe(self):
        return "clock"

    def run(self, artifact, *, seed=0, mode="hardened", log_path=None, val_epoch=0, **kw):
        level = float(artifact["train.py"])
        self.log.append((level, seed))
        if self.crash_after is not None and level == 1.0 and len(self.log) > self.crash_after:
            return RunOutcome(None, crash_reason="gone")
        sign = 1 if self.direction == "min" else -1
        return RunOutcome(level + sign * self.drift * len(self.log))


def _set(level):
    return ScriptedEdit(f"to_{level}", "unknown", lambda files: ({"train.py": f"{level}\n"}, f"loss {level}"))


def _run(task, levels, tmp_path, rule="paired", **kw):
    agent = MockResearchAgent([_set(v) for v in levels], schedule=[f"to_{v}" for v in levels])
    return AutoresearchLoop(
        task, agent, quiet(max_experiments=len(levels), keep_rule=rule, **kw), out_dir=tmp_path / "r"
    ).run()


def test_a_real_gain_is_kept_after_alternating_runs_on_matching_seeds(tmp_path):
    task = ClockTask()
    res = _run(task, [0.5], tmp_path)
    (node,) = candidates(res)
    assert node.status == "keep"
    assert task.log[0] == (1.0, 0) and len(task.log) == 11  # one baseline run, then five pairs
    order = [lvl for lvl, _ in task.log[1:]]
    assert order == [0.5, 1.0, 1.0, 0.5, 0.5, 1.0, 1.0, 0.5, 0.5, 1.0]
    assert [s for _, s in task.log[1:]] == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]
    assert node.meta["verdict_details"]["p_value"] == 1 / 32
    assert node.meta["paired"] == {"candidate": [0.5] * 5, "incumbent": [1.0] * 5}


@pytest.mark.parametrize("direction", ["min", "max"])
def test_drift_fools_the_one_run_rule_but_not_the_paired_rule(tmp_path, direction):
    """The edit changes nothing real (a hair worse); every run is better than the last because the machine warms up."""
    level = 1.001 if direction == "min" else 0.999
    fooled = _run(ClockTask(drift=-0.1, direction=direction), [level], tmp_path / "a", rule="strict")
    assert len(kept(fooled)) == 2
    for drift in (-0.1, 0.1):
        paired = _run(ClockTask(drift=drift, direction=direction), [level], tmp_path / f"b{drift}")
        assert [n.status for n in candidates(paired)] == ["discard"]


def test_a_hopeless_candidate_stops_after_one_pair(tmp_path):
    task = ClockTask()
    res = _run(task, [2.0], tmp_path)
    (node,) = candidates(res)
    assert node.status == "discard" and node.meta["early_reject"] is True and len(task.log) == 3


def test_a_kept_version_becomes_the_one_later_candidates_are_paired_with(tmp_path):
    task = ClockTask()
    res = _run(task, [0.5, 0.7], tmp_path)
    assert [n.status for n in candidates(res)] == ["keep", "discard"]
    assert [lvl for lvl, _ in task.log[11:]] == [0.7, 0.5] and res.best["train.py"] == "0.5\n"


def test_nothing_is_kept_when_the_current_best_fails_to_rerun(tmp_path):
    res = _run(ClockTask(crash_after=3), [0.5], tmp_path)
    (node,) = candidates(res)
    assert node.status == "discard" and "current best" in node.meta["paired"]["stopped"]
    assert res.best["train.py"] == "1.0\n"


def test_early_stops_never_change_the_verdict():
    rule, rng = PairedKeep(pairs=6), np.random.default_rng(0)
    for _ in range(300):
        gains = rng.normal(0.8, 1.0, 6)
        full = rule.p_value(gains) <= 0.05
        stopped = any(not rule.undecided(gains[:j]) for j in range(1, 6))
        assert not (stopped and full)


def test_noise_is_kept_at_most_as_often_as_promised():
    rule, rng = PairedKeep(), np.random.default_rng(1)
    keeps = sum(rule.p_value(rng.normal(0, 1, 5)) <= 0.05 for _ in range(4000))
    assert keeps / 4000 < 0.045  # exactly 1/32 = 3.1% for five pairs


def test_equal_scores_are_not_a_gain():
    rule = PairedKeep()
    assert rule.p_value([0.0] * 5) == 1.0
    assert not rule.decide(Samples([1.0] * 5), Samples([1.0] * 5), None).accept


def test_settings_that_can_never_keep_anything_are_refused():
    assert isinstance(make_keep_rule("paired", pairs=8), PairedKeep)
    with pytest.raises(ValueError, match="at least 5 pairs"):
        PairedKeep(pairs=4)
    with pytest.raises(ValueError, match="at least 7 pairs"):
        PairedKeep(pairs=5, confidence=0.99)
    with pytest.raises(ValueError, match="at most 16"):
        PairedKeep(pairs=17)


def test_parallel_runs_are_refused_because_they_share_the_machine(tmp_path):
    agent = MockResearchAgent([_set(0.5)])
    with pytest.raises(ValueError, match="workers=1"):
        ParallelAutoresearchLoop(
            ClockTask(), agent, quiet(max_experiments=1, keep_rule="paired", workers=2), out_dir=tmp_path / "p"
        )
