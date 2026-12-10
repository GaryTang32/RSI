"""Offline optimizer models for SkillOpt (no API calls): a generic one and one tuned to AgentQA.

They answer the five prompt kinds of :mod:`rsi.skillopt.optimizer` (reflect, merge, rank, slow update, meta skill)
deterministically from the prompt text, so the loop's mechanics can be tested and demonstrated for free. Their
numbers show the loop working, not real gains.
"""

from __future__ import annotations

import hashlib
import json
import random
import re

from ..core.llm import MockLLM
from ..gepa.mocks import DISTRACTORS, SKILLS

_SKILL_KEYS = {"format": "answer:", "step": "step by step", "verify": "verify", "python": "python"}


def _rng(*parts) -> random.Random:
    return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:16], 16))


def _skill(prompt: str) -> str:
    m = re.search(r"## Current skill\n```markdown\n(.*?)\n```", prompt, re.S)
    return m.group(1) if m else ""


def _feedbacks(prompt: str) -> list[tuple[float, str]]:
    out = []
    for score, fb in re.findall(r"### Example \d+ \(score ([0-9.eE+-]+)\).*?\nFeedback: (.*?)\n", prompt, re.S):
        try:
            out.append((float(score), fb.strip()))
        except ValueError:
            pass
    return out


def _patch_edits(prompt: str) -> list[dict]:
    edits: list[dict] = []
    for blob in re.findall(r"### Patch \d+\n```json\n(.*?)\n```", prompt, re.S):
        try:
            edits += [e for e in json.loads(blob) if isinstance(e, dict)]
        except ValueError:
            pass
    return edits


def _reply(edits: list[dict]) -> str:
    return "```json\n" + json.dumps({"reasoning": "offline mock", "edits": edits}) + "\n```"


class GenericSkillOptLM(MockLLM):
    """Turns the first sentence of each failure's feedback into an appended ``Lesson:`` line (any domain)."""

    def __init__(self, name: str = "skillopt-generic") -> None:
        super().__init__(self._respond, name=name)

    def propose(self, prompt: str, skill: str, kind: str, max_edits: int, rng: random.Random) -> list[dict]:
        if kind != "failures":
            return []
        out = []
        for _, fb in _feedbacks(prompt):
            text = re.sub(r"^Score:\s*[0-9.]+\.?\s*", "", fb).strip()
            if not text:
                continue
            lesson = "- Lesson: " + re.split(r"(?<=[.!?])\s", text)[0].strip()
            if lesson not in skill and all(lesson != e["content"] for e in out):
                out.append({"op": "append", "content": lesson})
        return out[:max_edits]

    def _respond(self, prompt, system, seed, i) -> str:
        rng = _rng(prompt, seed)
        head = prompt.split("\n", 1)[0]
        if head.startswith("[SKILLOPT REFLECT"):
            kind = "failures" if "failures" in head else "successes"
            m = re.search(r"Produce AT MOST (\d+) edits", prompt)
            return _reply(self.propose(prompt, _skill(prompt), kind, int(m.group(1)) if m else 4, rng))
        if head.startswith("[SKILLOPT MERGE"):
            seen, out = set(), []
            for e in _patch_edits(prompt):
                key = (e.get("op"), e.get("target", ""), e.get("content", ""))
                if key not in seen:
                    seen.add(key)
                    out.append(e)
            return _reply(out)
        if head.startswith("[SKILLOPT RANK"):
            k = int(re.search(r"Choose the (\d+) most valuable", prompt).group(1))
            n = len(re.findall(r"^\[\d+\] ", prompt, re.M))
            return json.dumps({"reasoning": "offline mock", "selected_indices": list(range(min(k, n)))})
        if head.startswith("[SKILLOPT SLOW UPDATE"):
            return json.dumps(
                {"slow_update_content": "Before replying, re-read the rules above and check the final answer format."}
            )
        if head.startswith("[SKILLOPT META SKILL"):
            return json.dumps({"meta_skill_content": "Appending short, general rules helped; avoid style-only edits."})
        return "{}"


class AgentQASkillOptLM(GenericSkillOptLM):
    """For AgentQA: from failure feedback it appends one of the generic skills (answer format, Python tool, step by
    step, verify) the skill lacks, sometimes a useless distractor instead, so the gate has real work to do."""

    def __init__(self, name: str = "skillopt-agentqa") -> None:
        super().__init__(name=name)

    def propose(self, prompt: str, skill: str, kind: str, max_edits: int, rng: random.Random) -> list[dict]:
        missing = [k for k, key in _SKILL_KEYS.items() if key not in skill.lower()]
        if kind == "successes":
            return [{"op": "append", "content": rng.choice(DISTRACTORS)}] if rng.random() < 0.3 else []
        fbs = [fb for s, fb in _feedbacks(prompt) if s < 1.0]
        if not fbs or not missing:
            return []
        garbled = any(re.search(r"extracted answer '([^0-9'-][^']*)'", fb, re.I) for fb in fbs)
        pref = ["format", "python", "step", "verify"] if garbled else ["python", "step", "verify", "format"]
        order = [k for k in pref if k in missing]
        out = [{"op": "append", "content": SKILLS[order[0]]}]
        if rng.random() < 0.3:
            out.insert(0, {"op": "append", "content": rng.choice(DISTRACTORS)})
        return out[:max_edits]
