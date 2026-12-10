"""Bounded skill edits: ``append``, ``insert_after``, ``replace`` and ``delete`` on one Markdown skill document.

The document may hold a protected region between :data:`SLOW_BEGIN` and :data:`SLOW_END`. Only the epoch-wise slow
update writes there; a step edit whose target touches it is skipped (paper Sec. 3.6; reference ``optimizer/skill.py``).
Semantics follow the reference code: ``target`` is a plain substring and the first occurrence is used;
``insert_after`` inserts after the end of the line holding the target and falls back to ``append`` when the target is
missing; a missing ``replace``/``delete`` target skips the edit; ``append`` adds before the protected region.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

SLOW_BEGIN = "<!-- SLOW_UPDATE_START -->"
SLOW_END = "<!-- SLOW_UPDATE_END -->"
OPS = ("append", "insert_after", "replace", "delete")
# field names the optimizer may use for the text an edit locates, and for the new text
_TARGET_KEYS = ("target", "anchor", "old", "find", "match")
_CONTENT_KEYS = ("content", "new", "text", "replacement")


@dataclass
class Edit:
    op: str
    content: str = ""
    target: str = ""  # the existing text an insert_after / replace / delete locates (verbatim)
    rationale: str = ""
    source: str = ""  # "failure" | "success" | "merge" | "slow"

    def key(self) -> tuple[str, str, str]:
        return (self.op, _norm(self.target), _norm(self.content))

    def to_json(self) -> dict:
        return asdict(self)

    def describe(self, n: int = 80) -> str:
        t = f" {self.target[:n]!r}" if self.target else ""
        c = f" -> {self.content[:n]!r}" if self.content else ""
        return f"{self.op}{t}{c}"


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def edit_from_dict(d: dict, source: str = "") -> Edit | None:
    """An :class:`Edit` from an optimizer's JSON object, or None if it names no valid operation."""
    if not isinstance(d, dict):
        return None
    op = str(d.get("op") or d.get("operation") or d.get("type") or "").strip().lower().replace("-", "_")
    op = {"add": "append", "insert": "insert_after", "remove": "delete", "modify": "replace"}.get(op, op)
    if op not in OPS:
        return None
    target = next((str(d[k]) for k in _TARGET_KEYS if d.get(k)), "")
    content = next((str(d[k]) for k in _CONTENT_KEYS if d.get(k)), "")
    if op in ("append", "insert_after", "replace") and not content.strip():
        return None
    if op in ("insert_after", "replace", "delete") and not target.strip():
        return None
    return Edit(op, content.strip("\n"), target.strip("\n"), str(d.get("rationale") or d.get("reason") or ""), source)


def parse_edits(text: str, source: str = "") -> list[Edit]:
    """Edits from a reply holding a JSON list, or an object with an ``edits`` list (fenced or bare)."""
    for blob in _json_blobs(text or ""):
        try:
            obj = json.loads(blob)
        except ValueError:
            continue
        items = obj.get("edits") if isinstance(obj, dict) else obj
        if isinstance(items, list):
            return [e for e in (edit_from_dict(x, source) for x in items) if e is not None]
    return []


def _json_blobs(text: str) -> list[str]:
    fenced = re.findall(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    out = [b.strip() for b in fenced]
    for open_, close in (("{", "}"), ("[", "]")):
        a, b = text.find(open_), text.rfind(close)
        if a != -1 and b > a:
            out.append(text[a : b + 1])
    return out


def split_protected(skill: str) -> tuple[str, str, str]:
    """``(before, protected, after)``; ``protected`` keeps its markers and is "" when there is no region."""
    a = skill.find(SLOW_BEGIN)
    b = skill.find(SLOW_END, a + 1) if a != -1 else -1
    if a == -1 or b == -1:
        return skill, "", ""
    b += len(SLOW_END)
    return skill[:a], skill[a:b], skill[b:]


def set_protected(skill: str, guidance: str) -> str:
    """Write ``guidance`` into the protected region, creating it at the end of the document if missing."""
    block = f"{SLOW_BEGIN}\n{guidance.strip()}\n{SLOW_END}"
    before, prot, after = split_protected(skill)
    if not prot:
        return skill.rstrip("\n") + ("\n\n" if skill.strip() else "") + block + "\n"
    return before + block + after


def apply_edit(skill: str, e: Edit) -> tuple[str, str]:
    """``(new skill, status)``; status starts with ``applied`` or ``skipped`` (the skill is unchanged when skipped)."""
    before, prot, after = split_protected(skill)
    if e.op == "append" or (e.op == "insert_after" and e.target not in before + after):
        status = "applied" if e.op == "append" else "applied_insert_after_fallback_append"
        if e.op == "insert_after" and prot and e.target in prot:
            return skill, "skipped_protected_region"
        body = e.content.rstrip("\n")
        if prot:
            head = before.rstrip("\n")
            return head + ("\n" if head else "") + body + "\n\n" + prot + after, status
        return skill.rstrip("\n") + ("\n" if skill.strip() else "") + body + "\n", status
    if SLOW_BEGIN in e.target or SLOW_END in e.target or (prot and e.target in prot):
        return skill, "skipped_protected_region"
    region = "before" if e.target in before else ("after" if e.target in after else None)
    if region is None:
        return skill, f"skipped_{e.op}_target_not_found"
    text = before if region == "before" else after
    i = text.find(e.target)
    if e.op == "insert_after":
        end = i + len(e.target)
        if not e.target.endswith("\n"):
            nl = text.find("\n", end)
            end = len(text) if nl == -1 else nl
        text = text[:end] + "\n" + e.content.rstrip("\n") + ("\n" if end == len(text) else "") + text[end:]
    elif e.op == "replace":
        text = text.replace(e.target, e.content, 1)
    else:
        text = re.sub(r"\n{3,}", "\n\n", text.replace(e.target, "", 1))
    new = text + prot + after if region == "before" else before + prot + text
    return new, "applied"


def apply_edits(skill: str, edits: list[Edit]) -> tuple[str, list[Edit], list[tuple[Edit, str]]]:
    """Apply in order; ``(new skill, applied, [(skipped edit, status)])``. A skipped edit is not fatal."""
    applied, failed = [], []
    for e in edits:
        new, status = apply_edit(skill, e)
        if status.startswith("skipped"):
            failed.append((e, status))
        else:
            skill = new
            applied.append(e)
    return skill, applied, failed


def dedupe(edits: list[Edit]) -> list[Edit]:
    """Drop exact duplicates (normalised op/target/content), keeping the first."""
    seen, out = set(), []
    for e in edits:
        if e.key() not in seen:
            seen.add(e.key())
            out.append(e)
    return out
