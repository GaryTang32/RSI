"""The regularized proposer P_reg(. | H_t, F_t, L_t, b_t, E_t, B_t) of Alg. 1 and its done() contract."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence

from ..core.artifact import Artifact, parse_file_blocks
from ..core.editors import Editor, RewriteEditor
from ..core.llm import Usage, extract_json
from .components import Taxonomy

REQUIRED_FIELDS = ("id", "component", "hypothesis", "targets_mode", "predicted_affected", "retroactive_check")
DONE_FILE = "_rrsi_done.json"

SYSTEM_TMPL = """You are a harness engineer agent. You directly modify the source
code of an LLM-agent scaffold (the "harness") to fix recurring failure modes
observed on an evolve set of tasks. The policy LLM is frozen and is a DIFFERENT
model from you: do not assume it shares your capabilities, habits or judgment.
Improve the harness from ITS perspective, using the trajectories as evidence of
how it actually behaves. The ONLY thing you can change is the harness files;
the tool environment, the grader and the task set are frozen.

{domain_brief}

You finish by submitting a done() object together with the changed files:
  {{"action": "done", "summary": "one-line summary of this candidate",
   "edits": [
     {{"id": "C1",
      "component": "one of: {components}",
      "hypothesis": "one sentence: the mechanism and WHY it should move the score",
      "targets_mode": "failure mode / capability gap / habit it targets",
      "why_not_lower_lever": "why a plain instruction edit would NOT fix this (or, for a prompt edit, why prose IS the right lever here)",
      "trigger_condition": "the exact, checkable condition under which the mechanism activates ('always' is almost never right)",
      "predicted_affected": ["<task id>", "..."],
      "retroactive_check": "three-part counterfactual: (corrective) which cited failing tasks would have moved had this existed; (preservative) which success habits could this disrupt and why it won't; (transfer) why it generalizes beyond this evolve set",
      "regression_risk": "what could break outside predicted_affected"}},
     ...]}}

THERE IS NO ABORT ACTION. You must ship a candidate. A round that ships
nothing tests nothing: the history records what was MEASURED, and a mechanism
you declined to build has no measurement behind it. If your best idea violates
a hard rule, it is not your best idea; construct a different one, preferably on
a component the history shows was never exercised.

done() contract:
- An edit = ONE independent, attributable change (it works on its own and can
  answer "which tasks will it move" by itself). Dependent parts are ONE edit.
  Ship at most THIS ROUND'S EDIT BUDGET b_t given in the context, never more.
  Ship fewer if the evidence supports fewer.
- Every edit names its `component` from the fixed vocabulary above. The tag
  is validated against the diff; a mislabelled edit is re-tagged from the diff.
- If the context says a RESERVED EXPLORATION SLOT applies to you, at least one
  edit must be on one of the listed never-exercised components.
- If the context lists COMPONENTS TO PRUNE that hold accepted machinery, an
  edit that removes that machinery is a legitimate edit (component = the
  pruned component, hypothesis = "prune: ..."). Prefer it when the evidence
  says the machinery stopped earning its place.
- predicted_affected lists CONCRETE task ids from this round's traces.
  Predictions are checked against the evaluation and your hit/miss record
  (scoreboard) is shown back to you; over-claiming counts against you.

You must follow the constitution (SKILL.md) in the context: no task-specific
entities, names or values anywhere in code, prompts or state; every edit
targets a reported failure mode, capability gap or habit; keep each edit's
diff scoped to its mechanism; the code runs unattended on every task in the
set, so an unhandled exception kills the whole candidate. The interface
contract (entry points, signatures, output schema) stays unchanged; the model
name, step budget and timeouts are injected externally so editing them has no
effect. All code and comments in English."""

RRSI_EDIT_FORMAT = """--- OUTPUT FORMAT ---
Respond in exactly this format:
1. A ```json fenced block holding the done() object described above
   ({"action": "done", "summary": ..., "edits": [...]}).
2. Then, for every file you change or create, the COMPLETE new file content:
=== FILE: <path> ===
<entire file content>
Files you do not list stay unchanged. To delete a file, emit `=== FILE: <path> ===`
followed by the single line `<<DELETE>>`.
(If you are a file-editing agent instead, edit the files in place and write the done()
object as JSON to `_rrsi_done.json`.)
"""

HISTORY_HDR = (
    "EDIT HISTORY L_t (every measured edit: component, hypothesis, Delta S, Delta C, accepted). "
    "A rejected mechanism is negative evidence; do not redraw it unchanged. An accepted one carries "
    "the gain it produced; refine what has known credit, not what merely preceded a rise."
)
HISTORY_HDR_MODE = {
    "full": HISTORY_HDR,
    "accepted_only": "EDIT HISTORY (the edits accepted into the harness: component, hypothesis, Delta S, Delta C).",
    "none": "EDIT HISTORY (not shown in this run).",
}
SCOREBOARD_HDR = (
    "ATTRIBUTION SCOREBOARD (how past edits' predictions fared; unpredicted_regressions are tasks an edit likely broke)"
)
PRUNE_HDR = (
    "COMPONENTS TO PRUNE B_t (exercised, no strictly improving edit in the recent window; remove the "
    "accepted machinery listed, it has stopped earning its place)"
)
REPORT_HDR = (
    "THREE-LENS ANALYSIS REPORT F_t (failure modes ranked; capability gaps often need tool/plumbing "
    "fixes; success_habits are behaviors your change MUST NOT break)"
)
TASK_TEXT = (
    "Address the highest-impact failure modes / capability gaps within your edit budget. Implement the "
    "change and submit the done() object with the edits array."
)
REPAIR_TEXT = (
    "REPAIR ROUND: your previous edits for this candidate are already in the working tree (reflected in "
    "CURRENT HARNESS SOURCE above). The reviewer raised the objections below. Fix ONLY what the objections "
    "require (remove leaked content, split or re-declare edits, wire up dead code, or delete the offending "
    "part) with minimal additional edits, then submit done() again with the corrected edits array."
)


AGENT_NOTE = """
You are working as a file-editing agent: edit the harness files in place, read the round context
(directives, edit budget, exploration, prune set, history, scoreboard, analysis, traces, TASK) from
the `_context/` directory, and when finished write the done() object as JSON to `_rrsi_done.json`
in the working directory (it is removed before review)."""


class RRSIRewriteEditor(RewriteEditor):
    """Prompt layout: constitution -> context sections -> current harness -> TASK -> output format."""

    def build_prompt(self, artifact, instructions, context, editable) -> str:
        parts = [instructions.strip(), ""]
        ctx = dict(context or {})
        task = ctx.pop("task", None)
        budget = self.max_context_chars
        for name, text in ctx.items():
            chunk = text if len(text) <= budget else text[: max(0, budget)] + "\n...[truncated]"
            budget -= len(chunk)
            parts.append(f"--- CONTEXT: {name} ---\n{chunk}\n")
        parts.append("--- CURRENT HARNESS SOURCE H_t ---")
        parts.append(artifact.render())
        if editable is not None:
            parts.append(f"\nEditable files (glob patterns): {list(editable)}. Other files are locked.")
        if task:
            parts.append(f"\n--- TASK ---\n{task}")
        parts.append("\n" + RRSI_EDIT_FORMAT)
        return "\n".join(parts)


_SECTION = re.compile(r"^--- (?:CONTEXT: (.+?)|(CURRENT HARNESS SOURCE H_t)|(TASK)|(OUTPUT FORMAT)) ---[ \t]*$", re.M)


def parse_sections(prompt: str) -> dict:
    """Split an :class:`RRSIRewriteEditor` prompt into ``{"sections", "files", "task", "directives"}``."""
    out: dict = {"sections": {}, "files": {}, "task": "", "directives": {}}
    marks = list(_SECTION.finditer(prompt or ""))
    for i, m in enumerate(marks):
        body = prompt[m.end() : marks[i + 1].start() if i + 1 < len(marks) else len(prompt)].strip("\n")
        if m.group(1):
            out["sections"][m.group(1).strip()] = body
        elif m.group(2):
            out["files"] = parse_file_blocks(body.split("\nEditable files (glob patterns):")[0])
        elif m.group(3):
            out["task"] = body
    try:
        out["directives"] = json.loads(out["sections"].get("round_directives", "{}"))
    except json.JSONDecodeError:
        out["directives"] = {}
    return out


def parse_done(text: str) -> dict | None:
    """The done()/abort object of a reply (JSON before the first file block)."""
    try:
        d = extract_json((text or "").split("=== FILE:")[0])
    except ValueError:
        return None
    if isinstance(d, list):
        d = next((x for x in d if isinstance(x, dict)), None)
    if not isinstance(d, dict):
        return None
    if d.get("action") in ("done", "abort") or "edits" in d:
        d.setdefault("action", "done")
        return d
    return None


class Proposer:
    """Draft one candidate from the incumbent under the RRSI directives."""

    def __init__(
        self,
        editor: Editor,
        taxonomy: Taxonomy,
        cfg,
        *,
        domain_brief: str = "",
        constitution: tuple[str, str] = ("", ""),
        editable: Sequence[str] | None = None,
        history_mode: str = "full",
    ) -> None:
        self.editor = editor
        self.tax = taxonomy
        self.cfg = cfg
        self.history_hdr = HISTORY_HDR_MODE.get(history_mode, HISTORY_HDR)
        self.system = SYSTEM_TMPL.format(domain_brief=domain_brief, components=" | ".join(taxonomy.K))
        skill_md, patterns_md = constitution
        self.stable = "\n\n".join(
            ["=== CONSTITUTION (SKILL.md) ===", skill_md, "=== PATTERN LIBRARY (PATTERNS.md) ===", patterns_md]
        )
        self.editable = None if editable is None else list(editable) + [DONE_FILE]

    def build_context(
        self,
        *,
        directives: dict,
        variant_brief: str,
        history_rows: list,
        scoreboard: list,
        explore: dict,
        reserved: bool,
        prune_set: list,
        report: dict,
        budget: int,
        digests: list,
        traces_text: str,
        task_text: str,
    ) -> dict[str, str]:
        explore_text = explore.get("text", "") or "(no exploration directives this run)"
        if reserved:
            explore_text += (
                "\n\nRESERVED EXPLORATION SLOT: this variant holds one. At least one of your edits MUST "
                f"be on a never-exercised component from: {explore.get('untried')}."
            )
        return {
            "round_directives": json.dumps(directives, default=str),
            "variant_brief": variant_brief,
            "edit_budget": (
                f"THIS ROUND'S EDIT BUDGET b_t: You may ship AT MOST {budget} independent edit(s) in this "
                f"candidate (the budget anneals over the run: early rounds explore, late rounds make "
                f"single attributable changes). Ship fewer if the evidence supports fewer."
            ),
            "exploration_directives": "EXPLORATION DIRECTIVES E_t\n" + explore_text,
            "components_to_prune": PRUNE_HDR
            + "\n"
            + (json.dumps(prune_set, ensure_ascii=False, indent=1) if prune_set else "(none)"),
            "edit_history": self.history_hdr
            + "\n"
            + json.dumps(history_rows, ensure_ascii=False, indent=1, default=str),
            "attribution_scoreboard": SCOREBOARD_HDR
            + "\n"
            + json.dumps(scoreboard or [], ensure_ascii=False, indent=1),
            "analysis_report": REPORT_HDR + "\n" + json.dumps(report, ensure_ascii=False, indent=1, default=str),
            "per_task_digests": json.dumps(digests or [], ensure_ascii=False, indent=1, default=str),
            "traces": traces_text or "(none)",
            "task": task_text,
        }

    def validate(self, edits: list, n_changes: int, budget: int, reserved: bool, explore: dict) -> list[str]:
        """done() contract problems: empty or over-budget edit list, missing fields, tag outside K, reserved slot."""
        problems = []
        if n_changes > 0 and not edits:
            problems.append("edits array is empty")
        if len(edits) > budget:
            problems.append(f"{len(edits)} edits exceed the budget b_t = {budget}")
        for e in edits:
            if not isinstance(e, dict):
                problems.append(f"edit {e!r} is not an object")
                continue
            miss = [f for f in REQUIRED_FIELDS if not e.get(f)]
            if miss:
                problems.append(f"edit {e.get('id', '?')} missing {miss}")
            comp = self.tax.canonical(e.get("component", ""), strip=False)
            if e.get("component") and comp not in self.tax.K:
                problems.append(f"edit {e.get('id')} component {e['component']!r} not in {self.tax.K}")
        untried = explore.get("untried") or []
        if (
            reserved
            and untried
            and edits
            and not any(
                isinstance(e, dict) and self.tax.canonical(e.get("component", ""), strip=False) in untried
                for e in edits
            )
        ):
            problems.append(
                "this variant holds a RESERVED EXPLORATION SLOT: at least one edit must be on a "
                f"never-exercised component from {untried}"
            )
        return problems

    def propose(
        self,
        base: Artifact,
        *,
        working: Artifact | None = None,
        directives: dict,
        variant_brief: str = "",
        history_rows: list | None = None,
        scoreboard: list | None = None,
        explore: dict | None = None,
        reserved: bool = False,
        prune_set: list | None = None,
        report: dict | None = None,
        budget: int = 1,
        digests: list | None = None,
        traces_text: str = "",
        repair_brief: dict | None = None,
        task_text: str | None = None,
        seed: int = 0,
        capture: bool = False,
    ) -> dict:
        """``{status, edits, n_changes, artifact, log, usage, ...}``; done() violations and aborts are bounced."""
        explore = explore or {}
        turns: list[dict] = []
        working = working or base
        transcript: list[str] = []
        log: list[dict] = []
        usage = Usage()
        aborts_left = self.cfg.max_abort_bounces
        bounces_left = self.cfg.max_done_bounces
        base_task = task_text or (
            (
                REPAIR_TEXT
                + "\n\n=== REVIEWER OBJECTIONS ===\n"
                + json.dumps(repair_brief, ensure_ascii=False, indent=1, default=str)
            )
            if repair_brief
            else TASK_TEXT
        )
        instructions = self.stable if isinstance(self.editor, RewriteEditor) else self.stable + AGENT_NOTE

        def result(**fields) -> dict:
            return {**fields, "log": log, "usage": usage, **({"turns": turns} if capture else {})}

        for turn in range(1 + self.cfg.max_done_bounces + self.cfg.max_abort_bounces):
            turn_text = base_task + ("\n\n=== INTERACTION LOG ===\n" + "\n".join(transcript) if transcript else "")
            ctx = self.build_context(
                directives=directives,
                variant_brief=variant_brief,
                history_rows=history_rows or [],
                scoreboard=scoreboard or [],
                explore=explore,
                reserved=reserved,
                prune_set=prune_set or [],
                report=report or {},
                budget=budget,
                digests=digests or [],
                traces_text=traces_text,
                task_text=turn_text,
            )
            sent = ""
            if capture and isinstance(self.editor, RewriteEditor):
                try:  # capture only; must never affect the proposal
                    sent = self.editor.build_prompt(working, instructions, ctx, self.editable)
                except Exception as e:  # noqa: BLE001
                    sent = f"(prompt capture failed: {e!r})"
            prop = self.editor.edit(
                working,
                instructions,
                context=ctx,
                editable=self.editable,
                system=self.system,
                seed=seed * 100 + turn,
                role="proposer",
            )
            usage = usage + prop.usage
            rec: dict = {
                "turn": turn,
                "prompt": sent,
                "reply": prop.raw,
                "error": prop.error,
                "blocked": list(prop.blocked_files),
                "artifact": None,
                "outcome": "",
            }
            if capture:
                turns.append(rec)
            if prop.error and prop.error.startswith(("llm error", "agent error")) and prop.artifact is None:
                rec["outcome"] = "editor error"
                return result(status="error", reason=prop.error, edits=[], n_changes=0, artifact=None)
            new_art = prop.artifact if prop.artifact is not None else working
            header = None
            if DONE_FILE in new_art:
                try:
                    header = json.loads(new_art[DONE_FILE])
                except json.JSONDecodeError:
                    header = None
                new_art = new_art.with_files({DONE_FILE: None})
            if header is None:
                header = parse_done(prop.raw)
            n_changes = len(base.changed_files(new_art))
            action = (header or {}).get("action")
            log.append(
                {
                    "turn": turn,
                    "action": action,
                    "n_changes": n_changes,
                    "blocked": prop.blocked_files,
                    "error": prop.error,
                }
            )
            rec.update(
                artifact=new_art,
                n_changes=n_changes,
                action=action,
                summary=(header or {}).get("summary"),
                declared_edits=[dict(e) for e in ((header or {}).get("edits") or []) if isinstance(e, dict)],
            )
            working = new_art
            if action == "abort":
                if aborts_left > 0:
                    rec["outcome"] = "bounced: abort (there is no abort action)"
                    aborts_left -= 1
                    transcript.append(
                        "[you] abort\n[result] ERROR: there is no abort action. Pick the most "
                        "defensible mechanism you can build within the hard rules, implement it, and "
                        "call done. A rejection is data; an abort is not."
                    )
                    continue
                rec["outcome"] = "abort (bounce limit reached)"
                return result(status="abort", reason=header.get("reason"), edits=[], n_changes=n_changes, artifact=None)
            edits = list(header.get("edits") or header.get("candidates") or []) if header is not None else []
            if header is None:
                bounce = (
                    "bounced: no done() object",
                    "[you] (no done() object)\n[result] ERROR: submit the done() "
                    "JSON object together with the changed files.",
                )
            elif n_changes == 0 and edits:
                bounce = (
                    "bounced: edits declared but zero file changes",
                    "[you] done\n[result] ERROR: you declared edits but made ZERO file changes. "
                    "Implement them (emit the changed files), then call done.",
                )
            else:
                problems = self.validate(edits, n_changes, budget, reserved, explore)
                bounce = (
                    (
                        f"bounced: done() contract violated: {problems}",
                        f"[you] done\n[result] ERROR: {problems}. Call done again fixed (drop or merge "
                        f"edits if over budget; add the required edit if a slot is reserved).",
                    )
                    if problems and n_changes > 0
                    else None
                )
            if bounce is not None:
                rec["outcome"] = bounce[0]
                transcript.append(bounce[1])
                bounces_left -= 1
                if bounces_left < 0:
                    break
                continue
            for e in edits:
                e["component"] = self.tax.canonical(e.get("component", ""), strip=False)
                e.setdefault("mechanism", e.get("hypothesis"))
            rec["outcome"] = "done: accepted by the done() contract" if n_changes else "done: no file changes"
            return result(
                status="done",
                summary=header.get("summary"),
                edits=edits,
                mechanism=header.get("summary") or "; ".join(str(e.get("hypothesis")) for e in edits)[:200],
                targets_mode=", ".join(str(e.get("targets_mode")) for e in edits)[:200],
                n_changes=n_changes,
                artifact=new_art if n_changes else None,
            )
        return result(status="max_turns", edits=[], n_changes=0, artifact=None)
