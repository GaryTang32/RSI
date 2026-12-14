"""SkillOpt (method 9): edit semantics, the schedule, the gate, splits, the step buffer, budget, resume (offline)."""

from __future__ import annotations

import json
import warnings

import pytest

import rsi
from rsi.core import Artifact, FunctionDomain, MockLLM, Task, TaskSuite
from rsi.domains.agentqa import AgentQADomain, SimModel, make_suite
from rsi.skillopt import (
    SLOW_BEGIN,
    SLOW_END,
    AgentQASkillOptLM,
    Config,
    Edit,
    GenericSkillOptLM,
    SkillOptEngine,
    apply_edit,
    lr_at,
    parse_edits,
    run,
    set_protected,
)

pytestmark = pytest.mark.filterwarnings("ignore:SkillOpt")


# ---------------------------------------------------------------- edits (reference optimizer/skill.py semantics)


def test_insert_after_uses_the_first_occurrence_and_the_end_of_its_line():
    s = "# Skill\n- a rule\n- a rule\n"
    new, status = apply_edit(s, Edit("insert_after", "- new", "a rule"))
    assert status == "applied" and new == "# Skill\n- a rule\n- new\n- a rule\n"


def test_insert_after_a_missing_target_falls_back_to_append():
    new, status = apply_edit("# Skill\n- a\n", Edit("insert_after", "- b", "nowhere"))
    assert status == "applied_insert_after_fallback_append" and new == "# Skill\n- a\n- b\n"


def test_missing_replace_or_delete_target_is_skipped():
    for op in ("replace", "delete"):
        new, status = apply_edit("# Skill\n", Edit(op, "x", "nowhere"))
        assert new == "# Skill\n" and status == f"skipped_{op}_target_not_found"


def test_the_protected_region_cannot_be_edited_and_append_lands_before_it():
    s = set_protected("# Skill\n- a\n", "guidance line")
    assert SLOW_BEGIN in s and SLOW_END in s
    for e in (Edit("delete", "", "guidance line"), Edit("replace", "x", "guidance"), Edit("insert_after", "y", "guid")):
        new, status = apply_edit(s, e)
        assert new == s and status == "skipped_protected_region"
    new, _ = apply_edit(s, Edit("append", "- b"))
    assert new.index("- b") < new.index(SLOW_BEGIN)
    assert set_protected(new, "new guidance").count(SLOW_BEGIN) == 1  # the slow update overwrites the block


def test_parse_edits_accepts_fenced_bare_and_synonym_fields():
    fenced = '```json\n{"edits": [{"op": "append", "content": "- x"}]}\n```'
    bare = '{"reasoning": "r", "edits": [{"op": "add", "text": "- y"}, {"op": "replace", "old": "a", "new": "b"}]}'
    assert [e.op for e in parse_edits(fenced)] == ["append"]
    assert [(e.op, e.content, e.target) for e in parse_edits(bare)] == [("append", "- y", ""), ("replace", "b", "a")]
    assert parse_edits('{"edits": [{"op": "replace", "content": "no target"}]}') == []  # invalid edits dropped
    assert parse_edits("no json here") == []


# ---------------------------------------------------------------- schedule (reference optimizer/scheduler.py)


def test_cosine_schedule_matches_the_reference_for_40_steps():
    cfg = Config()  # L0 = 4, Lmin = 2, cosine
    got = [lr_at(s, 40, cfg) for s in range(1, 41)]
    assert got[:13] == [4] * 13 and got[13:26] == [3] * 13 and got[26:] == [2] * 14
    assert lr_at(5, 40, Config(lr_schedule="constant")) == 4
    assert lr_at(40, 40, Config(lr_schedule="linear")) == 2


# ---------------------------------------------------------------- a tiny graded domain


RULES = {"color": "Answer colours in lowercase.", "unit": "Give lengths in metres.", "polite": "Start with 'Sure'."}


def _domain(n=12, val=4, test=4):
    """A task passes when the skill contains its family's rule; feedback names the rule (offline, deterministic)."""
    fams = list(RULES)
    tasks = [
        Task(f"{fams[i % 3]}-{i:02d}", f"q{i}", RULES[fams[i % 3]], family=fams[i % 3]) for i in range(n + val + test)
    ]
    ids = [t.id for t in tasks]
    splits = {"evolve": ids[:n], "val": ids[n : n + val], "holdout": ids[n + val :]}

    def execute(art, task, seed, llm):
        return art["skill.md"]

    def grade(task, out):
        ok = task.target in out
        return float(ok), ("correct" if ok else f"{task.target} was not followed.")

    return FunctionDomain(TaskSuite(tasks, splits), execute, grade, name="rules")


SEED = Artifact({"skill.md": "# Skill\n", "agent.py": "frozen"})


class RecordingLM(GenericSkillOptLM):
    def __init__(self):
        super().__init__()
        self.prompts = []

    def _respond(self, prompt, system, seed, i):
        self.prompts.append(prompt)
        return super()._respond(prompt, system, seed, i)


def test_run_learns_the_rules_and_changes_only_the_skill_file(tmp_path):
    dom = _domain()
    res = run(dom, SEED, llm_propose=GenericSkillOptLM(), config=Config(batch_size=6, epochs=2), out_dir=tmp_path)
    assert res.meta["best_selection"] > res.meta["seed_selection"]
    assert res.best["agent.py"] == "frozen" and set(res.best.files) == set(SEED.files)
    assert (tmp_path / "best_skill.md").read_text() == res.best["skill.md"]
    assert res.stop_reason == "epochs_done" and (tmp_path / "trace.jsonl").exists()


def test_the_gate_is_strict_and_the_noise_margin_raises_the_bar():
    eng = SkillOptEngine(_domain(), SEED, llm_task=None, llm_propose=GenericSkillOptLM(), config=Config())
    assert eng._gate(0.5, 0.5)[0] is False  # ties reject
    assert eng._gate(0.51, 0.5)[0] is True
    eng.cfg.acceptance, eng.cfg.noise_margin = "noise_margin", 0.1
    assert eng._gate(0.55, 0.5)[0] is False and eng._gate(0.61, 0.5)[0] is True


def test_rollouts_and_prompts_never_touch_sealed_tasks():
    dom = _domain()
    lm = RecordingLM()
    run(dom, SEED, llm_propose=lm, config=Config(batch_size=6, epochs=2))
    held = [t.input for t in dom.tasks.split("holdout", allow_sealed=True)]
    text = "\n".join(lm.prompts)
    assert not any(f"Input: {q}\n" in text for q in held)


def test_selection_split_is_carved_when_missing_and_must_not_be_sealed():
    dom = _domain()
    with pytest.raises(ValueError, match="sealed"):
        SkillOptEngine(
            dom, SEED, llm_task=None, llm_propose=GenericSkillOptLM(), config=Config(selection_split="holdout")
        )
    with pytest.warns(UserWarning, match="carved"):
        eng = SkillOptEngine(
            dom, SEED, llm_task=None, llm_propose=GenericSkillOptLM(), config=Config(selection_split="nope")
        )
    assert len(eng.sel_tasks) == 4 and not {t.id for t in eng.sel_tasks} & set(eng.train_ids)


def test_rejected_edits_are_fed_back_through_the_step_buffer():
    class Distractor(RecordingLM):
        def propose(self, prompt, skill, kind, max_edits, rng):
            return [{"op": "append", "content": "- Use British spelling."}] if kind == "failures" else []

    lm = Distractor()
    res = run(_domain(), SEED, llm_propose=lm, config=Config(batch_size=6, epochs=1, slow_update=False))
    assert res.best == SEED and res.meta["n_rejected"] >= 1
    later = [p for p in lm.prompts if "## Previous Steps in This Epoch" in p]
    assert later and "REJECTED" in later[-1] and "British spelling" in later[-1]


def test_rank_keeps_at_most_L_t_edits():
    class Many(RecordingLM):
        def propose(self, prompt, skill, kind, max_edits, rng):
            if kind != "failures":
                return []
            tag = rng.randrange(10**6)  # distinct per minibatch, so the merge cannot collapse them
            return [{"op": "append", "content": f"- rule {tag}-{j}"} for j in range(max_edits)]

    cfg = Config(batch_size=12, minibatch_size=2, epochs=1, lr_initial=2, lr_min=1, slow_update=False)
    eng = SkillOptEngine(_domain(), SEED, llm_task=None, llm_propose=Many(), config=cfg)
    eng.run()
    assert eng.opt.stats.by_kind.get("rank") == 1
    assert all(r["n_edits"] <= 2 for r in eng.state["history"])


def test_budget_stops_and_a_rerun_resumes(tmp_path):
    dom = _domain()
    cfg = Config(batch_size=4, epochs=2, max_rollouts=10)
    first = run(dom, SEED, llm_propose=GenericSkillOptLM(), config=cfg, out_dir=tmp_path)
    assert first.stop_reason == "max_rollouts"
    steps = first.meta["n_steps"]
    cfg2 = Config(batch_size=4, epochs=2)
    second = run(dom, SEED, llm_propose=GenericSkillOptLM(), config=cfg2, out_dir=tmp_path)
    assert second.meta["resumed"] and second.meta["n_steps"] > steps and second.stop_reason == "epochs_done"


def test_the_spend_cap_counts_only_this_run_on_a_shared_model(tmp_path):
    """Seeds often share one model object; spend from an earlier run must not eat the next run's cap."""
    from rsi.core.llm import Usage

    lm = GenericSkillOptLM()
    lm.meter.add("earlier_run", Usage(cost_usd=5.0))
    res = run(_domain(), SEED, llm_propose=lm, config=Config(batch_size=6, epochs=1, max_usd=1.0), out_dir=tmp_path)
    assert res.stop_reason == "epochs_done"


def test_sustained_infrastructure_failures_stop_the_run():
    tasks = [Task(f"t{i}", i, i) for i in range(10)]
    suite = TaskSuite(tasks, {"evolve": [f"t{i}" for i in range(6)], "val": [f"t{i}" for i in range(6, 10)]})
    calls = {"n": 0}

    def execute(art, task, seed, llm):
        calls["n"] += 1
        if calls["n"] > 4:  # the selection scoring of the seed works, then the service goes down
            raise RuntimeError("infra: service unavailable")
        return "x"

    dom = FunctionDomain(suite, execute, lambda t, o: 0.0)
    res = run(dom, Artifact({"skill.md": ""}), llm_propose=GenericSkillOptLM(), config=Config(batch_size=2))
    assert res.stop_reason == "infra_failures" and res.best["skill.md"] == ""


def test_an_ungated_slow_update_is_recorded_but_does_not_claim_best():
    cfg = Config(batch_size=6, epochs=2, slow_update_gated=False)
    eng = SkillOptEngine(_domain(), SEED, llm_task=None, llm_propose=GenericSkillOptLM(), config=cfg)
    eng.run()
    slow = [r for r in eng.state["history"] if r["outcome"].startswith("slow")]
    assert slow and slow[-1]["outcome"] == "slow_accepted" and "ungated" in slow[-1]["why"]


# ---------------------------------------------------------------- the unified API and CLI


def test_improve_and_recommend_know_skillopt(tmp_path):
    suite = make_suite(seed=0)
    dom = AgentQADomain(suite)
    res = rsi.improve(
        dom,
        method="skillopt",
        llm_task=SimModel(suite),
        llm_propose=AgentQASkillOptLM(),
        config={"batch_size": 8, "epochs": 1},
        out_dir=tmp_path,
    )
    assert res.method == "skillopt" and res.meta["skill_file"] == "prompts/system.md"
    assert res.best["harness.py"] == res.baseline["harness.py"]
    assert rsi.recommend(skill_file=True)[0][0] == "skillopt"
    assert rsi.recommend(what_changes="skill")[0][0] == "skillopt"
    assert json.loads((tmp_path / "summary.json").read_text())["method"] == "skillopt"


def test_the_paper_gate_warns_without_a_noise_band():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        run(_domain(), SEED, llm_propose=GenericSkillOptLM(), config=Config(epochs=1, batch_size=12))
        assert any("noise_margin" in str(x.message) for x in w)
        w.clear()
        run(
            _domain(),
            SEED,
            llm_propose=GenericSkillOptLM(),
            config=Config(epochs=1, batch_size=12, acceptance="noise_margin", noise_margin=0.1),
        )
        assert not any("noise_margin" in str(x.message) for x in w)


def test_a_failed_optimizer_call_skips_the_step_without_crashing():
    class Down(MockLLM):
        def __init__(self):
            super().__init__(lambda *a: "", name="down")

    res = run(_domain(), SEED, llm_propose=Down(), config=Config(epochs=1, batch_size=12))
    assert res.best == SEED and res.stop_reason == "epochs_done"
