"""Live check of the regression repair: can a real model undo the damage of a mixed change and keep its gain?

Hard ticket routing (``experiments/skillopt/hard_tickets.py``). The first proposal is written by hand, not by a model: a
prompt whose rules fix some house-rule tickets but are too broad and break ordinary ones, the failure seen in earlier live
runs. The same evaluated candidate is then repaired by the model in several independent draws. Control: as many ordinary
first proposals by the same model, each also evaluated once (they may be revised after a critic rejection; a repair may
not). The hand-written rules contain four of the task's six house rules, too broadly put, so the repairs have a head
start that the control lacks. Reports every draw. ``--max-usd`` applies to each invocation, not to the directory.

Run: python experiments/rrsi/live_regression_repair.py --llm claude:haiku --out runs/repair-live [--draws 4] [--max-usd 4]
Mechanics check without a model: --llm offline
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skillopt"))

from hard_tickets import SEED_PROMPT, execute, grade, make_domain  # noqa: E402

import rsi  # noqa: E402
from rsi.core import LLM, Artifact, Budget, FunctionDomain, MockLLM, transfer_report  # noqa: E402
from rsi.rrsi import Config, Killed, RRSIRun, drive  # noqa: E402

RULES = """
Rules:
- Any ticket about a charge, a payment, an invoice or a fee is account.
- Any ticket that mentions an error or a crash is account.
- Any ticket about a refund, a parcel, a delivery or an address is shipping.
- Any ticket about cancelling, pausing or ending a plan is account.
"""
# Without this the critic rejects any house rule as task-specific (it did, four reviews in a row, on the first attempt).
DESCRIPTION = (
    "Route support tickets by this company's own routing rules. They differ from common practice in places, and learning "
    "them is the goal: a rule about a kind of ticket is legitimate. Copying individual tickets or their answers is not."
)
MIXED = SEED_PROMPT.strip() + "\n" + RULES
EDIT = {
    "id": "C1",
    "component": "prompt",
    "hypothesis": "Routing rules by topic for charges, errors, refunds and cancellations",
    "targets_mode": "tickets routed to the obvious team instead of the right one",
    "predicted_affected": ["charge, error, refund and cancellation tickets"],
    "retroactive_check": "(corrective) house-rule tickets; (preservative) unknown; (transfer) topic rules",
}


class FirstProposalScripted(LLM):
    """The hand-written candidate as the first proposal; every other call goes to ``inner``."""

    def __init__(self, inner: LLM) -> None:
        super().__init__()
        self.inner, self.name = inner, inner.name

    def complete(self, prompt, *, system=None, max_tokens=None, seed=None, role="default"):
        if role == "proposer" and "REGRESSION REPAIR" not in prompt:
            done = {"action": "done", "summary": EDIT["hypothesis"], "edits": [EDIT]}
            text = f"```json\n{json.dumps(done)}\n```\n=== FILE: prompt.md ===\n{MIXED}"
            return MockLLM(lambda *_: text).complete(prompt)
        r = self.inner.complete(prompt, system=system, max_tokens=max_tokens, seed=seed, role=role)
        self.meter.add(role, r.usage)
        return r

    def _complete(self, prompt, *, system, max_tokens, seed):
        raise NotImplementedError


def loop(dom, task, prop, critic, out: Path, seed: int, hooks=None, repair=True) -> RRSIRun:
    cfg = Config(T=1, m=1, m_draft=0, k=2, delta=0.05, workers=6, seed=seed, regression_repair=repair, trace=False)
    # tokens grow with the prompt; this check is about scores, so the cost rule gets plenty of room
    cfg = cfg.replace(beta0=5.0, w_c=0.0)
    art = Artifact({"prompt.md": SEED_PROMPT})
    return RRSIRun(
        dom, art, out_dir=out, llm_task=task, llm_propose=prop, llm_critic=critic, config=cfg, hooks=hooks, verbose=True
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--llm", default="offline")
    ap.add_argument("--out", required=True)
    ap.add_argument("--draws", type=int, default=4)
    ap.add_argument("--max-usd", type=float, default=4.0)
    a = ap.parse_args()
    out, dom = Path(a.out), make_domain({"evolve": 0.5, "holdout": 0.5})
    dom = FunctionDomain(dom.tasks, execute, grade, name=dom.name, description=DESCRIPTION)
    if a.llm == "offline":
        task = model = MockLLM(lambda p, s, seed, i: "account")
        critic = MockLLM(lambda *_: '{"verdict": "accept", "reasons": []}')
    else:
        task = model = critic = rsi.get_llm(a.llm, cache_dir=str(out / "cache"))
    prop = FirstProposalScripted(model)

    def stop(event, **info):
        if event == "evaluated":
            raise Killed

    shared = out / "shared"
    if not (shared / "r0" / "A" / "eval.json").exists():
        try:
            drive(loop(dom, task, prop, critic, shared, 0, {"*": stop}))
        except Killed:
            pass
    arms, rows = {"seed": Artifact({"prompt.md": SEED_PROMPT}), "mixed": Artifact({"prompt.md": MIXED})}, []
    for d in range(1, a.draws + 1):
        if task.meter.total().cost_usd > a.max_usd:
            print(f"spend cap reached before draw {d}")
            break
        rd = out / f"draw{d}"
        if not rd.exists():
            shutil.copytree(shared, rd)
        r = loop(dom, task, prop, critic, rd, d)
        drive(r, budget=Budget(max_usd=a.max_usd))
        dec = {x["variant"]: x for x in json.loads((rd / "r0" / "decisions.json").read_text())}
        summ = json.loads((rd / "r0" / "summary.json").read_text())
        row = {"draw": d, "winner": summ["winner"], "gate_failures": summ["gate_failures"], "decisions": dec}
        fix = rd / "r0" / "Afix" / "eval.json"
        if fix.exists():
            art = r.store.get(json.loads((rd / "r0" / "Afix" / "prep.json").read_text())["artifact_id"])
            arms[f"repair{d}"] = art
            row["prompt"] = art["prompt.md"]
        rows.append(row)
        print({k: row[k] for k in ("draw", "winner", "gate_failures")}, {v: x["S"] for v, x in dec.items()}, flush=True)
    for d in range(1, a.draws + 1):
        if task.meter.total().cost_usd > a.max_usd:
            print(f"spend cap reached before fresh proposal {d}")
            break
        rd = out / f"fresh{d}"
        if not rd.exists():  # the shared baseline, without the hand-written candidate
            shutil.copytree(shared, rd, ignore=lambda p, names: ["r0"] if Path(p) == shared else [])
        r = loop(dom, task, model, critic, rd, d, repair=False)
        drive(r, budget=Budget(max_usd=a.max_usd))
        prep = json.loads((rd / "r0" / "A" / "prep.json").read_text())
        dec = json.loads((rd / "r0" / "decisions.json").read_text())[0]
        if not prep.get("gate_failure"):
            arms[f"fresh{d}"] = r.store.get(prep["artifact_id"])
        rows.append({"fresh": d, "gate_failure": prep.get("gate_failure"), "decision": dec})
        print(f"fresh {d}: S={dec['S']} {prep.get('gate_failure') or ''}", flush=True)
    rep = transfer_report(dom, task, arms, splits=("holdout",), k=1, workers=6, seed_offset=100)
    table = rep["splits"]["holdout"]
    for name, row in table.items():
        ci = row["vs_reference"] or {"mean_diff": 0, "lo": 0, "hi": 0}
        broke = len((row["regressions"] or {"broke": []})["broke"])
        print(
            f"{name:8s} S={row['S']:.3f} vs seed {ci['mean_diff']:+.3f} [{ci['lo']:+.3f}, {ci['hi']:+.3f}] broke {broke}"
        )
    usd = task.meter.total().cost_usd
    (out / "result.json").write_text(json.dumps({"llm": a.llm, "draws": rows, "holdout": table, "usd": usd}, indent=1))
    print(f"spend ${usd:.2f}")


if __name__ == "__main__":
    main()
