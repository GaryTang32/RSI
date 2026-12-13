"""Live check of SkillOpt on example 01's house-rule tickets: the paper's strict gate vs a noise-margin gate.

The skill is example 01's one-line ``prompt.md``; the 94 tickets keep example 01's splits (36 evolve = SkillOpt's
train split, 19 val = its selection split, 39 sealed holdout). Both arms use the same model as task model and
optimizer. The holdout is read only by ``transfer_report`` after both runs.

Run: python experiments/skillopt/live_house_rules.py --out runs/skillopt-live [--llm claude:haiku] [--max-usd 3]
     [--selection-size 33] [--cache DIR]
``--selection-size N`` re-divides the 55 non-holdout tickets into N selection and 55 - N train tickets
(``random.Random(42)``); the 39 holdout tickets never change, so results stay comparable across runs.
Offline mechanics check: --llm offline (the example's keyword classifier and SkillOpt's generic mock optimizer).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
from pathlib import Path

import rsi
from rsi.core import Artifact, Evaluator, FunctionDomain, MockLLM, TaskSuite, noise_from_trials
from rsi.skillopt import Config, GenericSkillOptLM

REPO = Path(__file__).resolve().parents[2]


def load_example():
    path = REPO / "examples" / "01_prompt_from_csv" / "improve_prompt.py"
    spec = importlib.util.spec_from_file_location("rsi_example_01", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_domain(ex, selection_size: int | None = None) -> FunctionDomain:
    """Example 01's tickets as a domain; ``selection_size`` re-divides evolve+val (holdout fixed, Random(42))."""
    suite = ex.load_suite(ex.HERE / "tickets.csv")
    if selection_size:
        pool = sorted(suite.splits["evolve"] + suite.splits["val"])
        random.Random(42).shuffle(pool)
        if not 4 <= selection_size <= len(pool) - 4:
            raise SystemExit(f"--selection-size must be between 4 and {len(pool) - 4}")
        splits = {
            "evolve": sorted(pool[selection_size:]),
            "val": sorted(pool[:selection_size]),
            "holdout": suite.splits["holdout"],
        }
        suite = TaskSuite(list(suite.tasks.values()), splits, name="tickets-resplit")
    return FunctionDomain(suite, ex.execute, ex.grade, name="ticket-routing", description="Route support tickets.")


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="runs/skillopt-live")
    ap.add_argument("--llm", default="claude:haiku")
    ap.add_argument("--max-usd", type=float, default=3.0, help="spend cap per SkillOpt run")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=18)
    ap.add_argument("--selection-size", type=int, default=None, help="re-divide evolve+val: N selection tickets")
    ap.add_argument("--cache", default=None, help="model reply cache (default <out>/cache)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    ex = load_example()
    dom = make_domain(ex, a.selection_size)
    print("splits:", {k: len(v) for k, v in dom.tasks.splits.items()})
    seed = Artifact({"prompt.md": (ex.HERE / "prompt.md").read_text()})
    if a.llm == "offline":
        llm_task, llm_opt = MockLLM(ex.offline_classifier, name="offline-classifier"), GenericSkillOptLM()
    else:
        llm_task = llm_opt = rsi.get_llm(a.llm, cache_dir=a.cache or str(out / "cache"))

    # noise band on the selection split: 3 trials of the seed
    base = Evaluator(dom, llm_task, workers=8).evaluate(seed, "val", k=3)
    delta = noise_from_trials(base.trial_matrix(), small_k_correction=True).delta
    print(f"seed on val (selection): {base.score:.3f}  noise band delta: {delta:.3f}")

    common = {"epochs": a.epochs, "batch_size": a.batch_size, "max_usd": a.max_usd, "workers": 8}
    arms = {
        "strict": {**common},
        "margin": {**common, "acceptance": "noise_margin", "noise_margin": delta},
    }
    results, best = {}, {"seed": seed}
    for name, cfg in arms.items():
        res = rsi.improve(
            dom,
            seed,
            method="skillopt",
            llm_task=llm_task,
            llm_propose=llm_opt,
            config=Config(**cfg),
            out_dir=out / name,
        )
        best[name] = res.best
        results[name] = {
            "stop_reason": res.stop_reason,
            "selection": [res.meta["seed_selection"], res.meta["best_selection"]],
            "accepted": res.meta["n_accepted"],
            "rejected": res.meta["n_rejected"],
            "rollouts": res.meta["rollouts"],
            "optimizer_calls": res.meta["optimizer_calls_by_kind"],
            "best_skill": res.best["prompt.md"],
            "trajectory": res.trajectory,
        }
        print(
            f"{name}: {res.stop_reason}, selection {res.meta['seed_selection']:.3f} -> "
            f"{res.meta['best_selection']:.3f}, accepted {res.meta['n_accepted']}, rejected {res.meta['n_rejected']}"
        )

    rep = rsi.transfer_report(
        dom, llm_task, best, splits=("evolve", "val", "holdout"), k=2, reference="seed", seed_offset=100
    )
    usd = float(llm_task.meter.total().cost_usd) + (
        float(llm_opt.meter.total().cost_usd) if llm_opt is not llm_task else 0.0
    )
    summary = {
        "llm": a.llm,
        "splits": {k: len(v) for k, v in dom.tasks.splits.items()},
        "delta": delta,
        "seed_val_k3": base.score,
        "runs": results,
        "report": {
            sp: {
                arm: {"S": v["S"], "vs_seed": v.get("vs_reference"), "families": v.get("families")}
                for arm, v in row.items()
            }
            for sp, row in rep["splits"].items()
        },
        "usd_total": usd,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print(f"\n{'split':8s} {'seed':>6s} {'strict':>7s} {'margin':>7s}")
    for sp, row in rep["splits"].items():
        print(f"{sp:8s} {row['seed']['S']:6.3f} {row['strict']['S']:7.3f} {row['margin']['S']:7.3f}")
    for arm in ("strict", "margin"):
        d = rep["splits"]["holdout"][arm]["vs_reference"]
        print(f"holdout {arm}: {d['mean_diff']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}] n={d['n']}")
    print(f"spend ${usd:.2f}")
    return summary


if __name__ == "__main__":
    main()
