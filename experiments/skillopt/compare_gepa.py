"""SkillOpt vs GEPA on a ticket-routing task, several seeds each, scored on the same sealed holdout.

``--task tickets`` (default) is example 01's 94 house-rule tickets, whose grader feedback states each rule;
``--task hard`` is ``hard_tickets.py``: 149 tickets, 13 types, 6 counterintuitive house rules, and label-only feedback.

Both methods edit the same one-line ``prompt.md`` with the same model as task model and optimizer, on the same split
(``--selection-size``: 22 evolve / 33 val / 39 holdout by default). SkillOpt runs the paper's defaults (strict gate);
GEPA runs with this repo's noise margin (delta from 3 trials of the seed on evolve) and the rollout budget SkillOpt
used (``--rollouts``, default 262). The holdout is read only by the final report.

    python experiments/skillopt/compare_gepa.py run --method skillopt --seeds 42 1 2 --out DIR [--cache C]
    python experiments/skillopt/compare_gepa.py run --method gepa --seeds 0 1 2 --out DIR [--cache C]
    python experiments/skillopt/compare_gepa.py report --out DIR [--cache C]
Add ``--task hard`` (and ``--batch-size 19``) for the harder task; offline mechanics check: add ``--llm offline``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

import rsi
from rsi.core import Artifact, Evaluator, MockLLM, describe_regressions, noise_from_trials
from rsi.core.stats import paired_diff_ci
from rsi.gepa import GenericReflectionLM
from rsi.skillopt import GenericSkillOptLM

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hard_tickets  # noqa: E402
from live_house_rules import load_example, make_domain  # noqa: E402


def rule_of(text: str, label: str) -> str:
    t = text.lower()
    if label == "shipping" and re.search(r"refund|money back|return my money", t):
        return "refund (damaged item) -> shipping"
    if label == "account" and re.search(r"log ?in|sign|2fa|two-factor|password|authenticat|session", t):
        return "login / 2FA -> account"
    if label == "account" and re.search(r"cancel|pause|subscription|plan|membership|renewal|premium", t):
        return "cancel / pause -> account"
    return "other"


def setup(a):
    """(domain, seed artifact, group(task) for the report, offline task model) for ``--task``."""
    if a.task == "hard":
        dom = hard_tickets.make_domain()
        seed = Artifact({"prompt.md": hard_tickets.SEED_PROMPT})
        house = set(hard_tickets.HOUSE_RULES)
        return (
            dom,
            seed,
            (lambda t: "house rules" if t.family in house else "ordinary"),
            hard_tickets.offline_classifier,
        )
    ex = load_example()
    dom = make_domain(ex, a.selection_size)
    seed = Artifact({"prompt.md": (ex.HERE / "prompt.md").read_text()})
    return dom, seed, (lambda t: rule_of(t.input, t.target)), ex.offline_classifier


def models(llm: str, method: str, cache: str, offline_fn=None):
    if llm == "offline":
        task = MockLLM(offline_fn, name="offline-classifier")
        return task, (GenericSkillOptLM() if method == "skillopt" else GenericReflectionLM())
    m = rsi.get_llm(llm, cache_dir=cache)
    return m, m


def cmd_run(a) -> None:
    dom, seed, _, offline_fn = setup(a)
    llm_task, llm_opt = models(a.llm, a.method, a.cache, offline_fn)
    delta = 0.0
    if a.method == "gepa":
        base = Evaluator(dom, llm_task, workers=8).evaluate(seed, "evolve", k=3)
        delta = noise_from_trials(base.trial_matrix(), small_k_correction=True).delta
        print(f"seed on evolve: {base.score:.3f}  noise band delta: {delta:.3f}")
    for s in a.seeds:
        out = Path(a.out) / f"{a.method}_s{s}"
        if a.method == "skillopt":
            cfg = {"epochs": a.epochs, "batch_size": a.batch_size, "max_usd": a.max_usd, "workers": 8, "seed": s}
        else:
            cfg = {
                "max_metric_calls": a.rollouts,
                "acceptance": "noise_margin",
                "noise_margin": delta,
                "seed": s,
                "workers": 8,
            }
        res = rsi.improve(dom, seed, method=a.method, llm_task=llm_task, llm_propose=llm_opt, config=cfg, out_dir=out)
        print(f"{a.method} seed {s}: stop={res.stop_reason} rollouts={res.meta.get('rollouts')} -> {out}")
    print(f"spend so far on this model object: ${llm_task.meter.total().cost_usd:.2f}")


def cmd_report(a) -> dict:
    dom, seed, group, offline_fn = setup(a)
    arms = {"seed": seed}
    for d in sorted(Path(a.out).glob("*_s*")):
        if (d / "best_artifact" / "prompt.md").exists():
            arms[d.name] = Artifact.from_dir(d / "best_artifact")
    llm_task, _ = models(a.llm, "skillopt", a.cache, offline_fn)
    rep = rsi.transfer_report(dom, llm_task, arms, splits=("holdout",), k=2, reference="seed", seed_offset=100)
    ev = Evaluator(dom, llm_task, workers=8, allow_sealed=True, seed_offset=100)  # replays the report's trials
    per_task = {name: ev.evaluate(art, "holdout", k=2).task_scores() for name, art in arms.items()}
    tasks = dom.tasks.tasks
    ids = sorted(per_task["seed"])
    rules = sorted({group(tasks[t]) for t in ids})
    out: dict = {"arms": {}, "methods": {}, "rules": rules}
    print(f"\n{'arm':14s} {'holdout':>8s}  gain vs seed [95% CI]   " + "  ".join(r.split(" ->")[0][:12] for r in rules))
    for name in arms:
        row = rep["splits"]["holdout"][name]
        d = row.get("vs_reference") or {}
        by_rule = {r: float(np.mean([per_task[name][t] for t in ids if group(tasks[t]) == r])) for r in rules}
        fams = sorted({tasks[t].family for t in ids})
        by_family = {f: float(np.mean([per_task[name][t] for t in ids if tasks[t].family == f])) for f in fams}
        out["arms"][name] = {
            "S": row["S"],
            "vs_seed": d,
            "rules": by_rule,
            "families": by_family,
            "regressions": row["regressions"],
            "prompt": arms[name]["prompt.md"],
        }
        gain = f"{d['mean_diff']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}]" if d else "-"
        print(f"{name:14s} {row['S']:8.3f}  {gain:24s} " + "  ".join(f"{by_rule[r]:12.2f}" for r in rules))
    print()
    for name in arms:
        if name != "seed":
            print(f"{name:14s} {describe_regressions(out['arms'][name]['regressions'])}")
    for method in ("skillopt", "gepa"):
        names = [n for n in arms if n.startswith(method + "_")]
        if not names:
            continue
        scores = [out["arms"][n]["S"] for n in names]
        mean_task = [float(np.mean([per_task[n][t] for n in names])) for t in ids]
        out["methods"][method] = {
            "seeds": names,
            "mean": float(np.mean(scores)),
            "sd": float(np.std(scores, ddof=1)) if len(scores) > 1 else 0.0,
            "vs_seed": paired_diff_ci([per_task["seed"][t] for t in ids], mean_task),
            "per_task_mean": mean_task,
        }
    if {"skillopt", "gepa"} <= set(out["methods"]):
        sk, ge = out["methods"]["skillopt"]["per_task_mean"], out["methods"]["gepa"]["per_task_mean"]
        out["skillopt_minus_gepa"] = paired_diff_ci(ge, sk)
    print()
    for method, m in out["methods"].items():
        v = m["vs_seed"]
        print(
            f"{method:9s} mean {m['mean']:.3f} (sd {m['sd']:.3f}, {len(m['seeds'])} seeds); seed-averaged gain "
            f"{v['mean_diff']:+.3f} [{v['lo']:+.3f}, {v['hi']:+.3f}]"
        )
    if "skillopt_minus_gepa" in out:
        v = out["skillopt_minus_gepa"]
        print(
            f"skillopt - gepa (seed-averaged, paired over tickets): {v['mean_diff']:+.3f} [{v['lo']:+.3f}, {v['hi']:+.3f}]"
        )
    for m in out["methods"].values():
        m.pop("per_task_mean")
    out["report_usd"] = float(llm_task.meter.total().cost_usd)
    (Path(a.out) / "comparison.json").write_text(json.dumps(out, indent=1, default=float))
    print(f"report spend ${out['report_usd']:.2f}")
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("run", "report"))
    ap.add_argument("--method", choices=("skillopt", "gepa"))
    ap.add_argument("--seeds", type=int, nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--llm", default="claude:haiku")
    ap.add_argument("--task", choices=("tickets", "hard"), default="tickets")
    ap.add_argument("--selection-size", type=int, default=33, help="tickets task only")
    ap.add_argument("--epochs", type=int, default=2, help="SkillOpt epochs")
    ap.add_argument("--batch-size", type=int, default=11, help="SkillOpt rollout batch")
    ap.add_argument("--rollouts", type=int, default=262, help="GEPA max_metric_calls")
    ap.add_argument("--max-usd", type=float, default=3.0, help="SkillOpt spend cap per run")
    a = ap.parse_args(argv)
    a.cache = a.cache or str(Path(a.out) / "cache")
    if a.cmd == "run":
        if not a.method or not a.seeds:
            ap.error("run needs --method and --seeds")
        cmd_run(a)
    else:
        cmd_report(a)


if __name__ == "__main__":
    main()
