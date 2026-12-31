"""E16: does one repair of candidates that helped some tasks and broke others beat spending the same runs on more rounds?

HarnessWorld, offline, true (analytic) gains. Arms per seed, same rounds unless said: repair off; repair on, where the
simulated proposer drops the edit whose description matches the families that fell; the same but dropping a random edit
(control); and repair off with extra rounds until it has used as many rollouts as "repair on". Fixed before the first
run: repair helps if "on" beats "off, same rollouts" on unseen tasks with a 95% interval above zero.

Run: python experiments/rrsi/e16_regression_repair.py [--quick] [--seeds N] [--workers N]
"""

import json
import math
import shutil
from collections import Counter
from pathlib import Path

from _common import fmt, pairs, parse_args, pmap, run_hw, save, strip_curves, summarize

from rsi.core import ArtifactStore, summarize_runs
from rsi.domains.harnessworld import make_domain

OFF, ON, RANDOM, MATCHED = "off", "on", "on, random edit dropped", "off, same rollouts"
REGIMES = {"default budget (4 -> 1 edits)": {}, "always 4 edits": {"b_min": 4, "b_max": 4}}
METRICS = ("measured_gain", "evolve_gain", "unseen_gain", "token_ratio", "n_rollouts")


def repair_rows(row: dict) -> list[dict]:
    """True change of every evaluated repair against its original and against the incumbent of its round."""
    out, dom = Path(row["out_dir"]), make_domain(seed=row["seed"])
    store = ArtifactStore(out / "artifacts")
    traj = json.loads((out / "frontier.json").read_text())["trajectory"]
    rows = []

    def unseen(aid: str) -> float:
        return sum(dom.expected(store.get(aid), s)["S"] for s in ("holdout", "ood")) / 2

    for p in sorted(out.glob("r*/?fix/prep.json")):
        t, orig = int(p.parts[-3][1:]), p.parts[-2][0]
        prep = json.loads(p.read_text())
        winner = json.loads((out / f"r{t}" / "summary.json").read_text())["winner"]
        rec = {"outcome": prep.get("gate_failure") or "evaluated", "won": winner == p.parts[-2]}
        if not prep.get("gate_failure"):
            u0, u1, u2 = (
                unseen(a)
                for a in (
                    traj[t]["artifact_id"],
                    json.loads((out / f"r{t}" / orig / "prep.json").read_text())["artifact_id"],
                    prep["artifact_id"],
                )
            )
            rec |= {"original": u1 - u0, "repaired": u2 - u0, "change": u2 - u1}
        rows.append(rec)
    return rows


def one_seed(job: dict) -> list[dict]:
    seed, regime, T = job["seed"], job["regime"], job["T"]
    base = {"seed": seed, "arm": "full", "keep": True}
    cfg = {"T": T, **REGIMES[regime]}
    rows = [
        run_hw({**base, "label": OFF, "cfg": cfg}),
        run_hw({**base, "label": ON, "cfg": {**cfg, "regression_repair": True}}),
        run_hw(
            {
                **base,
                "label": RANDOM,
                "cfg": {**cfg, "regression_repair": True},
                "proposer": {"regression_repair": "random"},
            }
        ),
    ]
    longer = max(T, math.ceil(T * rows[1]["n_rollouts"] / rows[0]["n_rollouts"]))  # never fewer than "on"
    rows.append(run_hw({**base, "label": MATCHED, "cfg": {**cfg, "T": longer}}))
    for r in rows:
        r["regime"] = regime
        r["repairs"] = repair_rows(r) if r["label"] in (ON, RANDOM) else []
        shutil.rmtree(r.pop("out_dir"), ignore_errors=True)
    return rows


def main():
    a = parse_args("E16: regression repair", default_seeds=60)
    jobs = [{"seed": s, "regime": g, "T": 8 if a.quick else 20} for g in REGIMES for s in range(a.seeds)]
    rows = [r for rs in pmap(one_seed, jobs, a.procs) for r in rs]
    out = {"experiment": "E16 regression repair", "seeds": a.seeds, "regimes": {}}
    for g in REGIMES:
        rs = [r for r in rows if r["regime"] == g]
        summ = summarize(rs, metrics=METRICS)
        cmp = {f"on - {b}": pairs(rs, b, ON, METRICS) for b in (OFF, MATCHED, RANDOM)}
        print(f"\n== {g} ({a.seeds} seeds)")
        for lab, s in summ.items():
            print(f"{lab:26s} unseen {fmt(s['unseen_gain'])}  rollouts {s['n_rollouts']['mean']:.0f}")
        for name, c in cmp.items():
            d = c["unseen_gain"]
            print(f"{name:26s} unseen {d['mean_diff'] * 100:+.2f} [{d['lo'] * 100:+.2f}, {d['hi'] * 100:+.2f}] points")
        reps = {}
        for lab in (ON, RANDOM):
            rr = [x for r in rs if r["label"] == lab for x in r["repairs"]]
            ev = [x for x in rr if x["outcome"] == "evaluated"]
            reps[lab] = {
                "outcomes": dict(Counter(x["outcome"] for x in rr)),
                "won": sum(x["won"] for x in rr),
                **{k: summarize_runs([x[k] for x in ev]) for k in ("original", "repaired", "change")},
            }
            print(
                f"repairs, {lab}: {reps[lab]['outcomes']}, won {reps[lab]['won']}, change {fmt(reps[lab]['change'], nd=2)}"
            )
        ok = cmp[f"on - {MATCHED}"]["unseen_gain"]["lo"] > 0
        print("VERDICT:", "repair beats more rounds" if ok else "no advantage over more rounds shown")
        out["regimes"][g] = {"summary": summ, "paired": cmp, "repairs": reps, "helps": ok}
    save("e16_regression_repair" + ("_quick" if a.quick else ""), {**out, "rows": strip_curves(rows)})


if __name__ == "__main__":
    main()
