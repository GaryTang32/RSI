"""Regression repair (Config.regression_repair): one repair of a candidate that helped some tasks and broke others."""

import json

import pytest
from rrsi_helpers import ACCEPT, accepting, edit, fn_domain, hw_run, read_json, read_jsonl, reply, snapshot

from rsi.core import Artifact, MockLLM, Task
from rsi.rrsi import Config, Killed, RRSIRun, drive, result
from rsi.rrsi.audit import audit_run
from rsi.rrsi.repair import repair_brief

REPAIR = "REGRESSION REPAIR"
GOOD, MIXED = "solve new", "solve new\nskip old2"


def domain():
    """Twelve tasks: `new` ones fail until the rule is added; `old2` ones pass until a change skips them."""
    tasks = [Task(f"q{i}", f"input {i}", 1, family=f) for i, f in enumerate(["new"] * 6 + ["old1"] * 3 + ["old2"] * 3)]

    def execute(art, task, seed, llm):
        rules = art["prompts/rules.md"]
        return int("solve new" in rules) if task.family == "new" else int(f"skip {task.family}" not in rules)

    return fn_domain(tasks, execute, description="toy")


def loop(out, repaired=GOOD, first=MIXED, critic=None, prompts=None, hooks=None, dom=None, **cfg):
    def respond(prompt, system, seed, i):
        if "strict reviewer" in (system or ""):
            return critic(prompt) if critic else ACCEPT
        if prompts is not None:
            prompts.append(prompt)
        text = repaired if REPAIR in prompt else first
        return reply({"prompts/rules.md": text}, [edit(hypothesis="add a rule")])

    kw = {"T": 1, "k": 2, "m": 1, "m_draft": 0, "delta": 0.01, "workers": 1, "record_timestamps": False, **cfg}
    dom = dom or domain()
    seed_art = Artifact({"prompts/rules.md": "start\n"})
    return RRSIRun(dom, seed_art, out_dir=out, llm_propose=MockLLM(respond), config=Config(**kw), hooks=hooks)


def test_a_repaired_candidate_wins_when_it_keeps_the_gain_and_undoes_the_damage(tmp_path):
    prompts = []
    r = loop(tmp_path, prompts=prompts, regression_repair=True)
    res = result(r, drive(r))
    assert res.trajectory[-1]["winner"] == "Afix" and res.trajectory[-1]["S"] == 1.0
    assert res.best["prompts/rules.md"].strip() == GOOD
    dec = {d["variant"]: d for d in read_json(tmp_path / "r0" / "decisions.json")}
    assert dec["A"]["S"] == pytest.approx(0.75) and dec["A"]["admissible"] and dec["Afix"]["S"] == 1.0
    assert {n.id: n.status for n in res.ledger.nodes()} == {"H0": "keep", "r0A": "LOST", "r0Afix": "ACCEPTED"}
    task = prompts[1].split("--- TASK ---")[1]
    assert '"family": "old2"' in task and '"family": "new"' in task  # what to fix, and what to keep
    assert "=== TASK q9 (family=old2" in prompts[1]  # evidence: a broken task's own trace
    assert "skip old2" in prompts[1]  # the candidate, not the incumbent, is in the working tree


def test_off_by_default_and_needs_two_trials(tmp_path):
    prompts = []
    drive(loop(tmp_path / "off", prompts=prompts))
    assert not Config().regression_repair and not any(REPAIR in p for p in prompts)
    assert not (tmp_path / "off" / "r0" / "Afix").exists()
    with pytest.raises(ValueError, match="k >= 2"):
        loop(tmp_path / "k1", regression_repair=True, k=1)


@pytest.mark.parametrize("first", [GOOD, "skip old2"], ids=["gain only", "loss only"])
def test_a_candidate_without_both_a_gain_and_a_loss_is_not_repaired(tmp_path, first):
    prompts = []
    drive(loop(tmp_path, first=first, prompts=prompts, regression_repair=True))
    assert not any(REPAIR in p for p in prompts)


def test_a_worse_repair_loses_to_the_original(tmp_path):
    r = loop(tmp_path, repaired="solve new\nskip old1\nskip old2", regression_repair=True)
    assert result(r, drive(r)).trajectory[-1]["winner"] == "A"


@pytest.mark.parametrize("repaired", [MIXED, "start"], ids=["unchanged", "reverted to the incumbent"])
def test_a_repair_that_changes_nothing_gets_no_second_evaluation(tmp_path, repaired):
    r = loop(tmp_path, repaired=repaired, regression_repair=True)
    res = result(r, drive(r))
    assert res.trajectory[-1]["winner"] == "A" and res.trajectory[-1]["gate_failures"] == {"Afix": "no_proposal"}
    assert res.meta["n_rollouts"] == 2 * 12 * 2  # the baseline and r0A only


def test_a_repair_the_critic_rejects_is_dropped_after_one_review(tmp_path):
    seen = []

    def critic(prompt):
        diff = prompt.split("=== DIFF ===")[-1]
        seen.append(diff)
        bad = "skip old2" not in diff
        return json.dumps({"verdict": "reject" if bad else "accept", "reasons": ["leak"], "risk_notes": []})

    r = loop(tmp_path, critic=critic, regression_repair=True)
    res = result(r, drive(r))
    assert res.trajectory[-1]["winner"] == "A" and res.trajectory[-1]["gate_failures"] == {"Afix": "critic_reject"}
    assert len(seen) == 2


@pytest.mark.parametrize("event,variant", [("evaluated", "A"), ("drafted", "Afix"), ("evaluated", "Afix")])
def test_resume_repeats_nothing(tmp_path, event, variant):
    drive(loop(tmp_path / "ref", regression_repair=True))

    def kill(ev, **info):
        if (ev, info.get("variant")) == (event, variant):
            raise Killed

    with pytest.raises(Killed):
        drive(loop(tmp_path / "cut", regression_repair=True, hooks={"*": kill}))
    prompts = []
    drive(loop(tmp_path / "cut", regression_repair=True, prompts=prompts))
    assert snapshot(tmp_path / "cut") == snapshot(tmp_path / "ref")
    assert len(prompts) == (variant == "A")


def test_readjudication_and_reevaluation_include_the_repaired_candidate(tmp_path):
    r = loop(tmp_path, regression_repair=True)
    drive(r)
    assert [d.variant for d in r.readjudicate(0)] == ["A", "Afix"]
    assert [d.variant for d in r.reevaluate(0)] == ["A", "Afix"]
    assert r.frontier.load()["incumbent"]["variant"] == "Afix"


def test_history_says_which_candidate_was_repaired(tmp_path):
    drive(loop(tmp_path, regression_repair=True))
    rows = {h["variant"]: h for h in read_jsonl(tmp_path / "history.jsonl") if h.get("edit_id")}
    assert rows["Afix"]["detail"].startswith("[repair of A]") and "repair" not in rows["A"]["detail"]


def test_simulated_run_with_repairs_passes_the_audit(tmp_path):
    dom, res = hw_run(tmp_path, T=6, m=2, regression_repair=True)
    fixes = [d for row in res.trajectory for d in row.get("decisions", []) if d["variant"].endswith("fix")]
    assert fixes, "the simulated run never repaired anything"
    summary = audit_run(tmp_path, domain=dom, write=False)["summary"]
    assert summary["fail"] == 0 and summary["pass"] > 0


def test_json_actions_proposer_gets_the_same_brief(tmp_path):
    """The multi-turn proposer reads its task text from the same place."""
    prompts = []

    def respond(prompt, system, seed, i):
        prompts.append(prompt)
        return json.dumps({"action": "abort", "reason": "test"})

    cfg = {"proposer_protocol": "json_actions", "regression_repair": True}
    r = loop(tmp_path, **cfg)
    r.proposer.llm = MockLLM(accepting(respond))
    art = Artifact({"prompts/rules.md": MIXED})
    r.proposer.propose(r.seed_artifact, working=art, task_text=REPAIR + " do it")
    assert REPAIR + " do it" in prompts[0]


def test_brief_is_none_when_scores_cannot_be_judged():
    from rsi.rrsi.evaluate import TaskResult, aggregate

    a = aggregate("a", 2, {"t": TaskResult([-3.0, -2.0])})
    assert repair_brief(a, aggregate("b", 2, {"t": TaskResult([-1.0, -2.0])})) is None


def _bundle_reply(**profile):
    """What the simulated proposer does with a two-edit bundle whose `plan` family fell and `extract` family rose."""
    from rrsi_helpers import hw_domain

    from rsi.domains.harnessworld import HarnessWorldMockLLM, ProposerProfile
    from rsi.rrsi.repair import task_text

    dom = hw_domain()
    a, b = [m for m in dom.world.catalog.values() if m.kind == "generic"][:2]
    edits = [
        {"mechanism_id": a.id, "hypothesis": f"[{a.id}] aimed at extract tasks."},
        {"mechanism_id": b.id, "hypothesis": f"[{b.id}] aimed at plan tasks."},
    ]
    fams = [{"family": f, "incumbent": 0.5, "candidate": c} for f, c in (("plan", 0.3), ("extract", 0.8))]
    prompt = "--- TASK ---\n" + task_text({"families_worst_first": fams}, edits)
    llm = HarnessWorldMockLLM(dom.world, ProposerProfile(**profile))
    text = llm.complete(prompt, system="You are a harness engineer agent", seed=0).text
    return a, b, text


def test_the_simulated_repair_reads_only_the_prompt():
    a, b, text = _bundle_reply()
    assert f"=== FILE: {b.path} ===\n<<DELETE>>" in text and a.path not in text
    assert "<<DELETE>>" not in _bundle_reply(regression_repair="none")[2]
