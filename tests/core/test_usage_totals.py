"""``ImprovementResult.usage["_total"]`` means the same for every method: all the loop's model use, once, no replays."""

import pytest

import rsi
from rsi.autoresearch import MockResearchAgent
from rsi.autoresearch.pools import harness_edit_pool
from rsi.cli import load_problem, offline_proposer
from rsi.core.llm import loop_total
from rsi.domains.discovery.agentqa_agent import agentqa_mock_agent

SMALL = {
    "rrsi": {"T": 2},
    "gepa": {"max_metric_calls": 60},
    "autoresearch": {"max_experiments": 2, "plot": False},
    "metaharness": {"iterations": 2},
    "solpi": {},
    "dream": {"rounds": 1},
    "evomap": {},
    "skillopt": {"epochs": 1},
}


@pytest.mark.parametrize("method", sorted(SMALL))
def test_total_covers_the_task_model_and_the_proposer(method, tmp_path):
    dom, seed, llm = load_problem("agentqa", seed=0)
    prop = offline_proposer(method, "agentqa")
    kw = {}
    if method == "autoresearch":
        kw["agent"] = MockResearchAgent(harness_edit_pool(), seed=0)
    elif method == "dream":
        kw["agent"] = agentqa_mock_agent()
    res = rsi.improve(
        dom, seed, method=method, llm_task=llm, llm_propose=prop, config=SMALL[method], out_dir=tmp_path, **kw
    )
    spent = loop_total(llm, prop)
    assert spent["total_tokens"] > 0
    total = res.usage["_total"]
    assert total["input_tokens"] + total["output_tokens"] >= spent["total_tokens"]
    assert total["calls"] >= spent["calls"]


def test_replayed_calls_are_not_counted_as_spend():
    from rsi.core import MockLLM, Usage
    from rsi.gepa.engine import llm_usage
    from rsi.rrsi.driver import merged_usage

    llm = MockLLM()
    llm.meter.add("task", Usage(1, 100, 10, 0.1))
    llm.meter.add("task:cached", Usage(0, 500, 50, 0.0))
    for usage in (llm_usage(llm), merged_usage([llm])):
        assert usage["_total"]["total_tokens"] == 110 and usage["task:cached"]["input_tokens"] == 500


def test_usage_reported_by_a_custom_proposer_is_added_once(tmp_path):
    from rsi.core import Usage
    from rsi.metaharness import Config, make_proposer
    from rsi.metaharness import run as mh_run
    from rsi.solpi.driver import run as sp_run
    from rsi.solpi.mocks import AgentQAEditProposer

    dom, seed, llm = load_problem("agentqa", seed=0)
    prop = make_proposer(dom, None, Config(iterations=2))
    inner, calls = prop.propose, []

    def propose(**kw):
        batch = inner(**kw)
        batch.usage = Usage(1, 1000, 0, 0.5)
        calls.append(1)
        return batch

    prop.propose = propose
    res = mh_run(dom, seed, llm_task=llm, proposer=prop, config=Config(iterations=2), out_dir=tmp_path / "mh")
    total = res.usage["_total"]
    assert calls and total["total_tokens"] == loop_total(llm)["total_tokens"] + 1000 * len(calls)
    assert total["cost_usd"] == pytest.approx(loop_total(llm)["cost_usd"] + 0.5 * len(calls))

    class Paid(AgentQAEditProposer):
        def propose(self, *a):
            p = super().propose(*a)
            p.usage = Usage(1, 1000, 0, 0.5)
            return p

    dom, seed, llm = load_problem("agentqa", seed=0)
    res = sp_run(dom, seed, llm_task=llm, proposer=Paid(), out_dir=tmp_path / "sp")
    paid = res.usage["research"]["total_tokens"]
    assert paid >= 1000 and res.usage["_total"]["total_tokens"] == loop_total(llm)["total_tokens"] + paid
