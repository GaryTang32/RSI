"""The optimizer model's jobs (paper Sec. 3; reference ``skillopt/gradient`` and ``skillopt/optimizer``).

* reflect: one analyst call per failure or success minibatch, at most ``L_t`` edits each;
* merge: patches merged hierarchically in groups of ``merge_batch_size`` until one remains, failures and successes
  separately, then a final merge with failures first (skipped when one side is empty);
* rank: when the merged patch has more than ``L_t`` edits, a ranking call keeps the top ``L_t`` (fallback: the first
  ``L_t``);
* slow update: compare the previous epoch's skill with the current one and write guidance that overwrites the
  protected region;
* meta skill: optimizer-side notes, prepended to reflect, merge and rank prompts, never shipped.

The prompts are this package's own wording of the reference prompts' instructions and output contracts. Replies are
JSON; an unparseable reply falls back to a deterministic result so a bad reply never crashes a step.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from ..core.domain import Trial
from ..core.llm import LLM
from .edits import SLOW_BEGIN, SLOW_END, Edit, dedupe, parse_edits

SYSTEM = (
    "You optimise a reusable skill document: instructions a frozen AI agent reads before every task. "
    "Propose small, general edits that would help on many tasks of this kind. Never copy task-specific "
    "facts, inputs, ids or answers into the skill."
)

EDIT_FORMAT = f"""Respond only with a JSON object:
{{"reasoning": "<short>", "edits": [{{"op": "append" | "insert_after" | "replace" | "delete",
  "target": "<exact existing text, for insert_after / replace / delete>",
  "content": "<markdown, for append / insert_after / replace>"}}]}}
"edits" may be empty if no change is warranted. "target" is copied verbatim from the skill.
Text between {SLOW_BEGIN} and {SLOW_END} is protected: do not propose edits that target, modify or delete it."""

REFLECT = """[SKILLOPT REFLECT {kind}]
## Task description
{task_description}

## Current skill
```markdown
{skill}
```

## Rollouts ({kind}: {n} examples)
{rollouts}
{extra}
## Your job
{job}
The maximum number of edits is L={max_edits}. Produce AT MOST {max_edits} edits.

{fmt}"""

JOB = {
    "failures": "These rollouts failed. Identify the systematic mistakes behind them and propose edits to the skill "
    "that would prevent those mistakes on new tasks.",
    "successes": "These rollouts succeeded. Identify general behaviours that made them work and that the skill does "
    "not yet state, and propose edits that make those behaviours reliable.",
}

MERGE = """[SKILLOPT MERGE {stage}]
## Current skill
```markdown
{skill}
```

## Patches to merge
{patches}
{extra}
## Your job
{job}
No two edits in the merged patch may target the same text region.

{fmt}"""

MERGE_JOB = {
    "failures": "Merge these patches, proposed from failed rollouts, into one patch: combine edits that address the "
    "same problem, keep the best-supported wording, drop contradictions.",
    "successes": "Merge these patches, proposed from successful rollouts, into one patch: combine duplicates and drop "
    "contradictions.",
    "final": "Merge the failure-derived patch (first) and the success-derived patch into one patch. Prefer edits that "
    "fix failures; keep a success-derived edit only if it does not conflict with them.",
}

RANK = """[SKILLOPT RANK]
## Current skill
```markdown
{skill}
```

## Candidate edits
{edits}
{extra}
## Your job
Choose the {k} most valuable edits, judging systematic impact, complementarity, generality and actionability.
Respond only with a JSON object: {{"reasoning": "<short>", "selected_indices": [<0-based indices, best first>]}}"""

SLOW = """[SKILLOPT SLOW UPDATE]
## Skill at the end of the previous epoch
```markdown
{prev}
```

## Skill now
```markdown
{cur}
```

## The same {n} training tasks under both skills
{comparison}
{extra}
## Your job
Write a strategic guidance block (at most about 10 lines) that will OVERWRITE the previous guidance in the protected
section: keep what improved, warn against what regressed, and address persistent failures.
Respond only with a JSON object: {{"reasoning": "<short>", "slow_update_content": "<the exact guidance text>"}}"""

META = """[SKILLOPT META SKILL]
## Your notes so far
{notes}

## This epoch
Selection score at the start of the epoch: {start:.4f}; now: {end:.4f}.
Accepted edits:
{accepted}
Rejected edits:
{rejected}

## Your job
Update your notes for yourself (the optimizer): which kinds of edits helped or hurt on this task, and what to try or
avoid next epoch. These notes are never shown to the agent. At most about 15 lines.
Respond only with a JSON object: {{"meta_skill_content": "<text>"}}"""


def _clip(s, n: int) -> str:
    s = str(s or "")
    return s if len(s) <= n else s[: n - 15] + " ...[truncated]"


def render_rollouts(trials: Sequence[Trial], tasks: dict, *, max_chars: int = 1200) -> str:
    out = []
    for j, t in enumerate(trials, 1):
        task = tasks.get(t.task_id)
        out.append(
            f"### Example {j} (score {t.score:.3g})\n"
            f"Input: {_clip(getattr(task, 'input', ''), max_chars)}\n"
            f"Output: {_clip(t.output, max_chars)}\n"
            f"Feedback: {_clip(t.feedback or t.error or '', max_chars)}\n"
            + (f"Trace: {_clip(t.trace, max_chars)}\n" if t.trace else "")
        )
    return "\n".join(out)


def edits_json(edits: Sequence[Edit]) -> str:
    return json.dumps(
        [{k: v for k, v in e.to_json().items() if v and k in ("op", "target", "content")} for e in edits],
        indent=1,
        ensure_ascii=False,
    )


def parse_object(text: str) -> dict | None:
    """The first JSON object in ``text`` (fenced or bare)."""
    for blob in re.findall(r"```(?:json)?\s*\n(.*?)```", text or "", re.S) + [text or ""]:
        a, b = blob.find("{"), blob.rfind("}")
        if a == -1 or b <= a:
            continue
        try:
            d = json.loads(blob[a : b + 1])
        except ValueError:
            continue
        if isinstance(d, dict):
            return d
    return None


@dataclass
class OptimizerStats:
    calls: int = 0
    failed: int = 0
    unparsed: int = 0
    by_kind: dict = field(default_factory=dict)


class Optimizer:
    def __init__(self, llm: LLM, *, task_description: str = "", seed: int = 0, merge_batch_size: int = 8) -> None:
        self.llm = llm
        self.task_description = task_description
        self.seed = seed
        self.merge_batch_size = max(2, merge_batch_size)
        self.stats = OptimizerStats()
        self.last_prompt = ""
        self.last_reply = ""

    def _call(self, kind: str, prompt: str, salt: int) -> str:
        self.stats.calls += 1
        self.stats.by_kind[kind] = self.stats.by_kind.get(kind, 0) + 1
        r = self.llm.complete(prompt, system=SYSTEM, seed=self.seed * 100003 + salt, role=f"optimizer:{kind}")
        self.last_prompt, self.last_reply = prompt, r.text
        if not r.ok:
            self.stats.failed += 1
            return ""
        return r.text

    @staticmethod
    def _extra(buffer: str, meta: str) -> str:
        out = ""
        if meta:
            out += f"\n## Optimizer notes (meta skill)\n{meta}\n"
        if buffer:
            out += f"\n## Previous Steps in This Epoch\n{buffer}\n"
        return out

    def reflect(
        self,
        skill: str,
        trials: Sequence[Trial],
        tasks: dict,
        *,
        kind: str,
        max_edits: int,
        buffer: str = "",
        meta: str = "",
        salt: int = 0,
    ) -> list[Edit]:
        prompt = REFLECT.format(
            kind=kind,
            task_description=self.task_description or "(none given)",
            skill=skill,
            n=len(trials),
            rollouts=render_rollouts(trials, tasks),
            extra=self._extra(buffer, meta),
            job=JOB[kind],
            max_edits=max_edits,
            fmt=EDIT_FORMAT,
        )
        text = self._call("reflect", prompt, salt)
        edits = parse_edits(text, kind[:-1])
        if text and not edits and parse_object(text) is None:
            self.stats.unparsed += 1
        return edits[:max_edits]

    def _merge_call(self, skill: str, patches: list[list[Edit]], stage: str, meta: str, salt: int) -> list[Edit]:
        rendered = "\n".join(f"### Patch {i + 1}\n```json\n{edits_json(p)}\n```" for i, p in enumerate(patches))
        extra = "\nPatch 1 is the failure-derived patch.\n" if stage == "final" else ""
        text = self._call(
            "merge",
            MERGE.format(
                stage=stage,
                skill=skill,
                patches=rendered,
                extra=extra + self._extra("", meta),
                job=MERGE_JOB[stage],
                fmt=EDIT_FORMAT,
            ),
            salt,
        )
        merged = parse_edits(text, "merge")
        if not merged and parse_object(text) is None:  # unparseable: concatenate in order, deduplicated
            if text:
                self.stats.unparsed += 1
            merged = [e for p in patches for e in p]
        return dedupe(merged)

    def merge_group(self, skill: str, patches: list[list[Edit]], *, stage: str, meta: str = "", salt: int = 0):
        """Merge patches in groups of ``merge_batch_size`` until one patch remains."""
        patches = [p for p in patches if p]
        level = 0
        while len(patches) > 1:
            level += 1
            nxt = []
            for j in range(0, len(patches), self.merge_batch_size):
                group = patches[j : j + self.merge_batch_size]
                nxt.append(group[0] if len(group) == 1 else self._merge_call(skill, group, stage, meta, salt + level))
                salt += 7
            patches = nxt
        return patches[0] if patches else []

    def merge_final(self, skill: str, fail: list[Edit], succ: list[Edit], *, meta: str = "", salt: int = 0):
        if not fail or not succ:
            return fail or succ
        return self._merge_call(skill, [fail, succ], "final", meta, salt)

    def rank(self, skill: str, edits: list[Edit], k: int, *, meta: str = "", salt: int = 0) -> list[Edit]:
        """Keep the top ``k``: unchanged when there are at most ``k``; first ``k`` when the reply is unusable."""
        if len(edits) <= k:
            return edits
        listing = "\n".join(f"[{i}] {e.describe(200)}" for i, e in enumerate(edits))
        text = self._call("rank", RANK.format(skill=skill, edits=listing, k=k, extra=self._extra("", meta)), salt)
        d = parse_object(text) or {}
        idx = [i for i in d.get("selected_indices", []) if isinstance(i, int) and 0 <= i < len(edits)]
        if not idx:
            if text:
                self.stats.unparsed += 1
            return edits[:k]
        return [edits[i] for i in dict.fromkeys(idx)][:k]

    def slow_update(self, prev: str, cur: str, comparison: str, n: int, *, meta: str = "", salt: int = 0) -> str:
        text = self._call(
            "slow", SLOW.format(prev=prev, cur=cur, comparison=comparison, n=n, extra=self._extra("", meta)), salt
        )
        d = parse_object(text)
        if d is None:
            if text:
                self.stats.unparsed += 1
            return ""
        return str(d.get("slow_update_content", "")).strip()

    def meta_update(self, notes: str, start: float, end: float, accepted: str, rejected: str, salt: int = 0) -> str:
        text = self._call(
            "meta",
            META.format(
                notes=notes or "(none yet)",
                start=start,
                end=end,
                accepted=accepted or "(none)",
                rejected=rejected or "(none)",
            ),
            salt,
        )
        d = parse_object(text)
        if d is None:
            if text:
                self.stats.unparsed += 1
            return notes
        return str(d.get("meta_skill_content", notes)).strip()
