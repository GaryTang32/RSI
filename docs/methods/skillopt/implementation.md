# SkillOpt: implementation notes (`rsi/skillopt`)

## Module map

| File | What it does |
|---|---|
| `config.py` | `Config`: splits, loop sizes, edit budget, gate, budget stops, trace; defaults from the paper and reference code |
| `edits.py` | `Edit`, `parse_edits` (JSON, fenced or bare, synonym fields), `apply_edit(s)` with the reference semantics, the protected `SLOW_UPDATE` region |
| `optimizer.py` | the optimizer model's calls: reflect, hierarchical merge, final merge, rank, slow update, meta skill; deterministic fallbacks for unusable replies |
| `engine.py` | `SkillOptEngine`: splits (carving a selection set when `val` is missing), the step, the gate, the step buffer, end-of-epoch work, budget, resume (`state.json`), trace, ledger |
| `mocks.py` | offline optimizers: `GenericSkillOptLM` (any domain) and `AgentQASkillOptLM` (AgentQA) |
| `__init__.py` | `run()`, the entry point behind `rsi.improve(..., method="skillopt")`; writes `best_skill.md` |

## API

```python
res = rsi.improve(domain, seed, method="skillopt", llm_task=task_llm, llm_propose=optimizer_llm,
                  config={"skill_file": "SKILL.md", "acceptance": "noise_margin", "noise_margin": delta},
                  out_dir="runs/skillopt")
```

`res.best` differs from `res.baseline` only in the skill file. `res.meta` has the selection scores (seed, best),
accepted and rejected counts, rollouts, optimizer calls by kind, the meta skill and the split note. `res.trajectory`
has one row per step and per slow update. Calling again with the same `out_dir` resumes from `state.json`.

## Deviations from the reference

- The task model runs through your `Domain`; the Codex / Claude Code executors and the rewrite modes are not ported.
- Prompts are our wording of the reference prompts' instructions and JSON contracts (`edits`, `selected_indices`,
  `slow_update_content`, `meta_skill_content`).
- The slow update is gated by default, as in the paper (`slow_update_gated=False` gives the reference YAML default).
- Budget stops (`max_rollouts`, `max_usd`, `max_wall_s`), an infrastructure-failure stop, never caching or accepting a
  selection score that had infrastructure errors, and the write-only shadow monitor are rsi additions.
- The empty protected block added after epoch 1 is not re-scored, and `best_skill.md` keeps its own text until an
  edit is accepted.
- Optional `acceptance="noise_margin"` adds a noise band to the gate; the default is the paper's strict rule, with a
  warning.

## Tests

`tests/skillopt/test_skillopt.py` (offline): edit semantics against the reference rules, the cosine schedule for 40
steps, the strict gate and the noise margin, carving and sealing of splits, sealed tasks never reaching a prompt, the
rejected-edit buffer, ranking down to `L_t`, budget stop and resume, the infrastructure-failure stop, the ungated slow
update, `rsi.improve` / `recommend` integration, and a failed optimizer call.

## Limitations

- Checked offline only; no live run yet.
- One optimizer prompt set; the success, merge-final and meta prompts of the reference were not read, so ours are
  written from the paper's description.
- The strict gate on a small selection split accepts lucky or bundled edits; the offline AgentQA demo shows a
  distractor line kept together with a real fix on a 7-task selection set.
