"""The SkillOpt loop (paper Sec. 3; reference ``skillopt/engine/trainer.py``).

Per step: the frozen task model runs a batch of training tasks with the current skill; the optimizer reflects on
failure and success minibatches (at most ``L_t`` edits each); the patches are merged hierarchically, failures and
successes separately, then a final merge with failures first; a ranking call keeps the top ``L_t`` edits (the
"textual learning rate", cosine-decayed from ``lr_initial`` to ``lr_min``); the edited skill is scored on the
selection split and accepted only if it beats the current skill (strict: ties reject). An epoch-local buffer of
previous steps, rejected edits included, is fed back to the optimizer. At the end of epoch 1 an empty protected
SLOW_UPDATE region is added; from epoch 2 on, the end of each epoch compares the previous epoch's skill with the
current one, writes guidance into that region (gated by default, as in the paper) and updates the optimizer-side
meta skill. Sealed splits are read only by the write-only shadow monitor.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import time
import warnings
from pathlib import Path

from ..core.artifact import Artifact
from ..core.domain import Domain, Trial
from ..core.evaluate import Evaluator
from ..core.ledger import Ledger, Node
from ..core.llm import LLM, merged_usage
from ..core.run import Budget, ImprovementResult
from ..core.tasks import SEALED_SPLITS
from ..trace import RunTracer, ShadowMonitor
from .config import Config
from .edits import Edit, apply_edits, set_protected, split_protected
from .optimizer import Optimizer, render_rollouts

TEXT_SUFFIXES = (".md", ".txt", ".prompt")


def resolve_skill_file(domain: Domain, seed: Artifact, configured: str | None) -> str:
    """The one file SkillOpt edits: configured, else ``domain.skill_path()``, ``component_paths()[0]``, ``skill.md``
    or ``SKILL.md``, else the first Markdown/text file."""
    if configured:
        return configured
    for hook in ("skill_path", "component_paths"):
        fn = getattr(domain, hook, None)
        if callable(fn):
            v = fn()
            v = v if isinstance(v, str) else (list(v)[0] if v else None)
            if v:
                return v
    for name in ("skill.md", "SKILL.md"):
        if name in seed:
            return name
    texts = [f for f in seed if f.endswith(TEXT_SUFFIXES)]
    if not texts:
        raise ValueError("no skill file: pass config={'skill_file': 'path/in/artifact.md'}")
    return texts[0]


def lr_at(step: int, total: int, cfg: Config) -> int:
    """Edits kept at global ``step`` (1-based) of ``total`` (reference ``optimizer/scheduler.py``)."""
    hi, lo = cfg.lr_initial, cfg.lr_min
    if cfg.lr_schedule == "constant" or total <= 0:
        return hi
    t = min(step, total) / total
    lr = hi - (hi - lo) * t if cfg.lr_schedule == "linear" else lo + 0.5 * (hi - lo) * (1 + math.cos(math.pi * t))
    return max(lo, round(lr))


def _hash(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:16]


class SkillOptEngine:
    def __init__(
        self,
        domain: Domain,
        seed_artifact: Artifact,
        *,
        llm_task: LLM | None,
        llm_propose: LLM,
        config: Config,
        out_dir: str | Path | None = None,
    ) -> None:
        if llm_propose is None:
            raise ValueError("SkillOpt needs an optimizer model: pass llm_propose")
        config.validate()
        self.domain, self.cfg = domain, config
        self.llm_task, self.llm_propose = llm_task, llm_propose
        self.out_dir = Path(out_dir) if out_dir else None
        self.skill_file = resolve_skill_file(domain, seed_artifact, config.skill_file)
        if self.skill_file not in seed_artifact:
            seed_artifact = seed_artifact.with_files({self.skill_file: ""})
        self.seed = seed_artifact
        self.ev = Evaluator(domain, llm_task, workers=config.workers)
        self.tasks = dict(domain.tasks.tasks)
        self.train_ids, self.sel_tasks, self.split_note = self._splits()
        self.opt = Optimizer(
            llm_propose, task_description=domain.describe(), seed=config.seed, merge_batch_size=config.merge_batch_size
        )
        self.tr = RunTracer(self.out_dir if config.trace else None, "skillopt")
        if config.trace and config.shadow_monitor and self.out_dir:
            sealed = config.shadow_splits or [s for s in domain.tasks.splits if s in SEALED_SPLITS]
            if sealed:
                self.tr.monitor = ShadowMonitor(domain, llm_task, splits=sealed, k=config.shadow_k)
        self.ledger = Ledger(self.out_dir / "ledger.jsonl" if self.out_dir else None)
        self.budget = Budget(max_rollouts=config.max_rollouts, max_usd=config.max_usd, max_wall_s=config.max_wall_s)
        self.shadow_usd = 0.0
        # Models are often shared across runs (several seeds on one object), so the cap counts
        # only what this run spends, not what the meters held when it started.
        self.usd_start = float(merged_usage(llm_task, llm_propose)["_total"]["cost_usd"])
        self.stop_reason = ""
        self.state = self._load_state()

    # ------------------------------------------------------------------ splits and state
    def _splits(self) -> tuple[list[str], list, str]:
        cfg, splits = self.cfg, self.domain.tasks.splits
        if cfg.selection_split in SEALED_SPLITS or cfg.train_split in SEALED_SPLITS:
            raise ValueError("train and selection splits must not be sealed (holdout/ood/test are for reporting)")
        train = [t.id for t in self.domain.tasks.split(cfg.train_split)]
        if not train:
            raise ValueError(f"split {cfg.train_split!r} is empty")
        if splits.get(cfg.selection_split):
            sel = list(self.domain.tasks.split(cfg.selection_split))
            overlap = {t.id for t in sel} & set(train)
            if overlap:
                raise ValueError(f"train and selection splits share {len(overlap)} tasks")
            return train, sel, f"selection = split {cfg.selection_split!r}"
        if len(train) < 4:
            raise ValueError(f"no {cfg.selection_split!r} split and too few train tasks to carve one")
        ids = sorted(train)
        random.Random(cfg.split_seed).shuffle(ids)
        n_sel = max(1, int(round(len(ids) * cfg.selection_frac)))
        sel_ids = set(ids[:n_sel])
        warnings.warn(
            f"SkillOpt: no non-empty {cfg.selection_split!r} split; carved {n_sel} of {len(ids)} "
            f"{cfg.train_split!r} tasks as the selection set (split_seed={cfg.split_seed})",
            stacklevel=4,
        )
        return (
            [t for t in train if t not in sel_ids],
            [self.tasks[t] for t in train if t in sel_ids],
            f"selection = {n_sel} tasks carved from {cfg.train_split!r}",
        )

    def _state_path(self) -> Path | None:
        return self.out_dir / "state.json" if self.out_dir else None

    def _load_state(self) -> dict:
        p = self._state_path()
        if p and p.exists():
            st = json.loads(p.read_text())
            if st.get("seed_id") == self.seed.id and st.get("skill_file") == self.skill_file:
                st["resumed"] = True
                return st
        text = self.seed[self.skill_file]
        return {
            "seed_id": self.seed.id,
            "skill_file": self.skill_file,
            "current": text,
            "best": text,
            "current_score": None,
            "best_score": None,
            "seed_score": None,
            "epoch": 1,
            "step_in_epoch": 0,
            "global_step": 0,
            "epoch_start_skill": text,
            "epoch_start_score": None,
            "prev_epoch_skill": None,
            "buffer": [],
            "epoch_accepted": [],
            "epoch_rejected": [],
            "meta": "",
            "sel_cache": {},
            "history": [],
            "n_accepted": 0,
            "n_rejected": 0,
            "consecutive_infra": 0,
            "resumed": False,
        }

    def _save_state(self) -> None:
        p = self._state_path()
        if p:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps({k: v for k, v in self.state.items() if k != "resumed"}, default=str))
            tmp.replace(p)

    # ------------------------------------------------------------------ helpers
    def artifact(self, skill: str) -> Artifact:
        return self.seed if skill == self.seed[self.skill_file] else self.seed.with_files({self.skill_file: skill})

    def usd(self) -> float:
        total = float(merged_usage(self.llm_task, self.llm_propose)["_total"]["cost_usd"])
        return total - self.usd_start - self.shadow_usd

    def _exhausted(self) -> str | None:
        if self.state["consecutive_infra"] >= self.cfg.max_consecutive_infra_failures:
            return "infra_failures"
        return self.budget.exhausted(rollouts=self.ev.n_rollouts, usd=self.usd())

    def _stop(self, reason: str) -> None:
        self.stop_reason = reason
        self.tr.event("stop", self.state["global_step"], reason=reason)

    def selection_score(self, skill: str, rnd: int, label: str) -> float | None:
        """Mean selection score, cached by skill hash; None when infrastructure errors leave it unjudged."""
        h = _hash(skill)
        if h in self.state["sel_cache"]:
            return self.state["sel_cache"][h]
        r = self.ev.evaluate(
            self.artifact(skill), self.sel_tasks, seeds=list(range(self.cfg.selection_k)), label="selection"
        )
        self.tr.evaluation(rnd, label, r, split="selection")
        if r.n_missing:
            return None
        self.state["sel_cache"][h] = r.score
        return r.score

    def _failure_floor(self) -> float:
        if self.cfg.failure_below is not None:
            return self.cfg.failure_below
        return float(getattr(self.domain, "score_range", (0.0, 1.0))[0])

    def _gate(self, cand: float, cur: float) -> tuple[bool, str]:
        margin = self.cfg.noise_margin if self.cfg.acceptance == "noise_margin" else 0.0
        rule = f"S_cand > S_cur + {margin:g}" if margin else "S_cand > S_cur (strict; ties reject)"
        return cand > cur + margin, f"{rule}: {cand:.4f} vs {cur:.4f}"

    def _accept(self, rnd: int, name: str, skill: str, score: float) -> None:
        st = self.state
        st["current"], st["current_score"] = skill, score
        st["n_accepted"] += 1
        if st["best_score"] is None or score > st["best_score"]:
            st["best"], st["best_score"] = skill, score
        if self.tr.monitor is None:
            return
        before, t0 = merged_usage(self.llm_task)["_total"]["cost_usd"], time.time()
        self.tr.kept(rnd, name, self.artifact(skill), decision_score=score)
        self.shadow_usd += merged_usage(self.llm_task)["_total"]["cost_usd"] - before
        self.budget.credit(time.time() - t0)

    # ------------------------------------------------------------------ the loop
    def run(self) -> None:
        st, cfg = self.state, self.cfg
        if st["seed_score"] is None:
            self.tr.event(
                "run_start",
                seed=self.seed.short_id,
                skill_file=self.skill_file,
                splits={"train": len(self.train_ids), "selection": len(self.sel_tasks), "note": self.split_note},
                config=cfg.to_json(),
            )
            s0 = self.selection_score(st["current"], 0, "seed")
            if s0 is None:
                self.tr.event("note", 0, text="the seed could not be scored on the selection split")
                return self._stop("infra_failures")
            st["seed_score"] = st["current_score"] = st["best_score"] = st["epoch_start_score"] = s0
            self.ledger.add(Node("seed", None, 0, "baseline", "keep", s0, artifact_id=self.seed.id))
            self._save_state()
        steps_per_epoch = math.ceil(len(self.train_ids) / cfg.batch_size)
        total = steps_per_epoch * cfg.epochs
        while st["epoch"] <= cfg.epochs:
            order = sorted(self.train_ids)
            random.Random(cfg.seed + 1000 * st["epoch"]).shuffle(order)
            batches = [order[i : i + cfg.batch_size] for i in range(0, len(order), cfg.batch_size)]
            while st["step_in_epoch"] < len(batches):
                if reason := self._exhausted():
                    return self._stop(reason)
                self._step(batches[st["step_in_epoch"]], lr_at(st["global_step"] + 1, total, cfg))
                st["step_in_epoch"] += 1
                st["global_step"] += 1
                self._save_state()
            if reason := self._exhausted():
                return self._stop(reason)
            self._end_epoch()
            st["prev_epoch_skill"] = st["current"]
            st["buffer"], st["epoch_accepted"], st["epoch_rejected"] = [], [], []
            st["epoch"] += 1
            st["step_in_epoch"] = 0
            st["epoch_start_score"] = st["current_score"]
            self._save_state()
        self._stop("epochs_done")

    def _step(self, batch_ids: list[str], L_t: int) -> None:
        st, cfg = self.state, self.cfg
        rnd = st["global_step"] + 1
        cur = st["current"]
        r = self.ev.evaluate(
            self.artifact(cur), [self.tasks[t] for t in batch_ids], seeds=[1000 * st["epoch"] + rnd], label="train"
        )
        trials: list[Trial] = [t for trs in r.trials.values() for t in trs]
        real = [t for t in trials if not (t.error or "").startswith("infra:")]
        if not real:
            st["consecutive_infra"] += 1
            return self._row(rnd, L_t, "skipped", "every rollout was an infrastructure error", r.score)
        st["consecutive_infra"] = 0
        floor = self._failure_floor()
        failures = [t for t in real if t.score <= floor + 1e-9]
        successes = [t for t in real if t.score > floor + 1e-9]
        rng = random.Random(cfg.seed + rnd)
        rng.shuffle(failures)
        rng.shuffle(successes)
        buffer = "\n".join(st["buffer"]) if cfg.step_buffer else ""
        meta = st["meta"] if cfg.meta_skill else ""
        patches: dict[str, list[list[Edit]]] = {"failures": [], "successes": []}
        salt = rnd * 1000
        for kind, group in (("failures", failures), ("successes", successes)):
            for j in range(0, len(group), cfg.minibatch_size):
                salt += 10
                p = self.opt.reflect(
                    cur,
                    group[j : j + cfg.minibatch_size],
                    self.tasks,
                    kind=kind,
                    max_edits=L_t,
                    buffer=buffer,
                    meta=meta,
                    salt=salt,
                )
                patches[kind].append(p)
        mf = self.opt.merge_group(cur, patches["failures"], stage="failures", meta=meta, salt=salt + 100)
        ms = self.opt.merge_group(cur, patches["successes"], stage="successes", meta=meta, salt=salt + 200)
        merged = self.opt.merge_final(cur, mf, ms, meta=meta, salt=salt + 300)
        final = self.opt.rank(cur, merged, L_t, meta=meta, salt=salt + 400)
        cand, applied, failed = apply_edits(cur, final)
        name = f"step{rnd}"
        self.tr.proposal(
            rnd,
            name,
            parent="current",
            prompt=self.opt.last_prompt,
            reply=self.opt.last_reply,
            change="; ".join(e.describe() for e in applied),
            components=[self.skill_file],
            diff=self.artifact(cur).diff(self.artifact(cand)),
            lr=L_t,
            n_failures=len(failures),
            n_successes=len(successes),
            proposed={k: sum(len(p) for p in v) for k, v in patches.items()},
            merged=len(merged),
            skipped_edits=[(e.describe(), why) for e, why in failed],
        )
        entry = f"- step {rnd}: {len(failures)}/{len(real)} failed"
        if not applied or cand == cur:
            st["buffer"].append(entry + "; no edit applied")
            return self._row(rnd, L_t, "no_edit", "no edit applied", r.score)
        if cfg.max_skill_chars and len(cand) > cfg.max_skill_chars:
            st["buffer"].append(entry + "; candidate too long, rejected")
            st["n_rejected"] += 1
            return self._row(rnd, L_t, "rejected", f"longer than max_skill_chars={cfg.max_skill_chars}", r.score)
        s = self.selection_score(cand, rnd, name)
        if s is None:
            self.tr.gate(rnd, name, False, "selection scoring hit infrastructure errors: not judged")
            return self._row(rnd, L_t, "unjudged", "infra errors on selection", r.score)
        before = st["current_score"]
        ok, why = self._gate(s, before)
        self.tr.gate(rnd, name, ok, why, math={"S_cand": s, "S_cur": before, "L_t": L_t})
        change = "; ".join(e.describe() for e in applied)
        self.ledger.add(
            Node(
                name,
                "current",
                rnd,
                "candidate",
                "accepted" if ok else "rejected",
                s,
                change=change,
                artifact_id=self.artifact(cand).id,
                metrics={"S_cur": before, "train_score": r.score, "L_t": L_t},
            )
        )
        if ok:
            self._accept(rnd, name, cand, s)
            st["buffer"].append(entry + f"; accepted ({before:.3f} -> {s:.3f}): {change}")
            st["epoch_accepted"] += [e.describe(120) for e in applied]
        else:
            st["n_rejected"] += 1
            st["buffer"].append(
                entry
                + f"; REJECTED (selection {before:.3f} -> {s:.3f}). Rejected edits: "
                + "; ".join(e.describe(120) for e in applied)
            )
            st["epoch_rejected"] += [e.describe(120) for e in applied]
        self.tr.decision(rnd, kept=name if ok else None, incumbent_before="current", incumbent_after="current", why=why)
        self._row(rnd, L_t, "accepted" if ok else "rejected", why, r.score, s, before, len(applied))

    def _row(self, rnd, L_t, outcome, why, train_score, sel=None, before=None, n_edits=0) -> None:
        st = self.state
        st["history"].append(
            {
                "round": rnd,
                "epoch": st["epoch"],
                "lr": L_t,
                "outcome": outcome,
                "why": why,
                "train_score": train_score,
                "selection_candidate": sel,
                "selection_before": before,
                "selection_current": st["current_score"],
                "n_edits": n_edits,
                "skill_chars": len(st["current"]),
            }
        )

    # ------------------------------------------------------------------ end of epoch
    def _end_epoch(self) -> None:
        st, cfg = self.state, self.cfg
        rnd = st["global_step"]
        if cfg.slow_update:
            if st["epoch"] == 1:  # reference: epoch 1 adds an empty protected block (no gate, no score change)
                _, prot, _ = split_protected(st["current"])
                if not prot:  # assumed score-neutral (an empty comment block); best_skill keeps its own text
                    st["current"] = set_protected(st["current"], "")
                    st["sel_cache"][_hash(st["current"])] = st["current_score"]
            elif st["prev_epoch_skill"] is not None:
                self._slow_update(rnd)
        if cfg.meta_skill and st["epoch"] >= 2:
            st["meta"] = self.opt.meta_update(
                st["meta"],
                st["epoch_start_score"] or 0.0,
                st["current_score"] or 0.0,
                "\n".join(f"- {x}" for x in st["epoch_accepted"]),
                "\n".join(f"- {x}" for x in st["epoch_rejected"]),
                salt=rnd * 1000 + 998,
            )[:6000]
            self.tr.event("meta_skill", rnd, notes=st["meta"], note="optimizer-side only; never shipped")

    def _slow_update(self, rnd: int) -> None:
        st, cfg = self.state, self.cfg
        ids = sorted(self.train_ids)
        random.Random(cfg.seed + 7919 * st["epoch"]).shuffle(ids)
        sample = [self.tasks[t] for t in ids[: cfg.slow_update_tasks]]
        prev, cur = st["prev_epoch_skill"], st["current"]
        seeds = [7000 + st["epoch"]]
        ra = self.ev.evaluate(self.artifact(prev), sample, seeds=seeds, label="slow_prev")
        rb = self.ev.evaluate(self.artifact(cur), sample, seeds=seeds, label="slow_cur")
        floor = self._failure_floor()
        groups: dict[str, list[str]] = {"improved": [], "regressed": [], "persistent_fail": [], "stable_success": []}
        examples = []
        for t in sample:
            a, b = ra.trials[t.id][0], rb.trials[t.id][0]
            g = (
                "improved"
                if b.score > a.score
                else "regressed"
                if b.score < a.score
                else "persistent_fail"
                if b.score <= floor + 1e-9
                else "stable_success"
            )
            groups[g].append(t.id)
            if g in ("regressed", "persistent_fail") and len(examples) < 6:
                examples.append(f"[{g}] " + render_rollouts([b], self.tasks, max_chars=400))
        comparison = (
            f"Mean score: previous {ra.score:.3f}, now {rb.score:.3f}\n"
            + "\n".join(f"- {g}: {len(v)}" for g, v in groups.items())
            + ("\n\n" + "\n".join(examples) if examples else "")
        )
        guidance = self.opt.slow_update(
            prev, cur, comparison, len(sample), meta=st["meta"] if cfg.meta_skill else "", salt=rnd * 1000 + 999
        )
        if not guidance:
            return self._row(rnd, 0, "slow_none", "optimizer wrote no guidance", rb.score)
        cand = set_protected(cur, guidance)
        name = f"slow{st['epoch']}"
        self.tr.proposal(
            rnd,
            name,
            parent="current",
            prompt=self.opt.last_prompt,
            reply=self.opt.last_reply,
            change="slow update (protected region)",
            components=[self.skill_file],
            diff=self.artifact(cur).diff(self.artifact(cand)),
            groups={g: len(v) for g, v in groups.items()},
        )
        if cand == cur:
            return self._row(rnd, 0, "slow_unchanged", "guidance unchanged", rb.score)
        s = self.selection_score(cand, rnd, name)
        if s is None:
            return self._row(rnd, 0, "slow_unjudged", "infra errors on selection", rb.score)
        before = st["current_score"]
        if cfg.slow_update_gated:
            ok, why = self._gate(s, before)
        else:  # reference default: ungated; the selection score is still measured and recorded
            ok, why = True, f"ungated slow update (selection {before:.4f} -> {s:.4f})"
        self.tr.gate(rnd, name, ok, why, math={"S_cand": s, "S_cur": before, "slow": True})
        self.ledger.add(
            Node(name, "current", rnd, "slow_update", "accepted" if ok else "rejected", s, change="slow update")
        )
        if ok:
            if cfg.slow_update_gated:
                self._accept(rnd, name, cand, s)
            else:  # an ungated update becomes current without claiming the best-so-far slot unless it beats it
                st["current"], st["current_score"] = cand, s
                if s > (st["best_score"] if st["best_score"] is not None else float("-inf")):
                    st["best"], st["best_score"] = cand, s
        self._row(rnd, 0, "slow_accepted" if ok else "slow_rejected", why, rb.score, s, before, 1)

    # ------------------------------------------------------------------ result
    def result(self) -> ImprovementResult:
        st = self.state
        meta = {
            "config": self.cfg.to_json(),
            "skill_file": self.skill_file,
            "splits": {"train": len(self.train_ids), "selection": len(self.sel_tasks), "note": self.split_note},
            "seed_selection": st["seed_score"],
            "best_selection": st["best_score"],
            "n_steps": st["global_step"],
            "n_accepted": st["n_accepted"],
            "n_rejected": st["n_rejected"],
            "rollouts": self.ev.n_rollouts,
            "optimizer_calls": self.opt.stats.calls,
            "optimizer_failed": self.opt.stats.failed,
            "optimizer_unparsed": self.opt.stats.unparsed,
            "optimizer_calls_by_kind": dict(self.opt.stats.by_kind),
            "meta_skill": st["meta"],
            "shadow_usd": self.shadow_usd,
            "resumed": st.get("resumed", False),
            "trace": str(self.tr.path) if self.tr.enabled else None,
        }
        return ImprovementResult(
            method="skillopt",
            baseline=self.seed,
            best=self.artifact(st["best"]),
            ledger=self.ledger,
            trajectory=list(st["history"]),
            usage=merged_usage(self.llm_task, self.llm_propose),
            stop_reason=self.stop_reason,
            out_dir=str(self.out_dir) if self.out_dir else None,
            meta=meta,
        )
