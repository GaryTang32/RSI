# SkillOpt: paper and reference-code spec

Sources: arXiv 2605.23904v2 ("SkillOpt: Executive Strategy for Self-Evolving Agent Skills"; Yifan Yang, Ziyang Gong
and 13 others; Microsoft, Shanghai Jiao Tong University, Tongji University, Fudan University; v1 22 May 2026, v2
25 May 2026; the code README says NeurIPS 2026 Spotlight) and `microsoft/SkillOpt` (MIT; tree `3734a6f`; PyPI
`skillopt` 0.2.0). Read on 10 Dec 2026. The paper was read verbatim through §4.2; Algorithm 1, the appendices and the
cost table were read through a summary and are tagged **(summary)**. `[code:path]` cites the reference code.

## 1. What is optimised

- One Markdown skill document, typically 300-2,000 tokens, exported as `best_skill.md`. The target model is frozen.
  In direct chat the skill is prepended to the system prompt; in the Codex and Claude Code harnesses it is written
  as a per-task `SKILL.md` [paper §1, §3].
- The paper "intentionally optimizes a single portable skill rather than growing a large skill library" (summary).

## 2. The step [paper §3; code:engine/trainer.py, gradient/, optimizer/]

| # | Step | Detail | Source |
|---|---|---|---|
| 1 | Rollout | target runs a batch (40) with the current skill | code:configs/_base_/default.yaml |
| 2 | Split | failure: hard score < 1e-9; success otherwise; each group shuffled, minibatches of 8 | code:gradient/reflect.py |
| 3 | Reflect | one analyst call per minibatch, "Produce AT MOST L edits"; failure and success prompts differ | code:prompts/analyst_error.md |
| 4 | Merge | hierarchical, groups of 8, until one patch; failures and successes separately; final merge failure-first, skipped if one side is empty | code:gradient/aggregate.py |
| 5 | Rank | if more than `L_t` edits: ranking call (`selected_indices`), fallback first `L_t` | code:optimizer/clip.py, prompts/ranking.md |
| 6 | Apply | `append`, `insert_after`, `replace`, `delete`; plain-substring target, first occurrence; `insert_after` falls back to `append`; missing `replace`/`delete` targets skipped; protected-region edits skipped | code:optimizer/skill.py |
| 7 | Gate | `cand_score > current_score` on the whole selection split (strict, ties reject); score cached by skill hash; best-so-far tracked and exported | code:evaluation/gate.py; paper §3 |
| 8 | Buffer | epoch-local record of each step (failures, accepted or rejected edits with scores) fed to later analysts | paper §3.5 |

Edit budget [code:optimizer/scheduler.py]: `L_t = max(min_lr, round(min_lr + 0.5*(max_lr - min_lr)*(1 + cos(pi*t))))`,
`t = min(step, total)/total`, per global step, 1-based; `learning_rate=4`, `min_learning_rate=2`, `cosine`. For 40
steps: 4 for steps 1-13, 3 for 14-26, 2 for 27-40.

## 3. End of epoch

- Epoch 1 adds an empty `<!-- SLOW_UPDATE_START -->` / `<!-- SLOW_UPDATE_END -->` block. From epoch 2 the previous
  epoch's skill and the current one are compared on `slow_update_samples=20` training items, grouped improved /
  regressed / persistent_fail / stable_success, and the optimizer writes `slow_update_content`, which overwrites the
  block [code:optimizer/slow_update.py, prompts/slow_update.md].
- Gating: the paper says the slow-update candidate "is still passed through the validation gate" [paper §3.6]; the
  reference YAML default is `slow_update_gate_with_selection: false`, and its docs say the paper's numbers used the
  gated mode.
- Meta skill: `use_meta_skill: true`; optimizer-side notes (`meta_skill_content`) written from epoch 2, prepended to
  the reflect, merge and ranking prompts, never shipped [code:engine/trainer.py].

## 4. Splits and defaults

- Train / selection / test, deterministic, `split_seed=42` [paper §4]. Ratio: `split_ratio="2:1:7"` in the code
  [code:datasets/base.py]; the paper's Table 2a fixes 4:1:5.
- Defaults: 4 epochs, batch 40, minibatch 8, merge batch 8, analyst workers 16, `seed: 42`, optimizer and target
  `gpt-5.5`, `reasoning_effort: medium`, completion limit 16,384 tokens for analyst/merge/rank/slow calls; no skill
  length cap.

## 5. Reported results

- GPT-5.5, direct chat, six-benchmark average 58.8 (no skill) to 82.3 [paper Table 1]. Codex +24.8 and Claude Code
  +19.1 over no skill; +14.0 and +3.2 over EvoSkill. Best or tied on 52 of 52 model/benchmark/harness cells.
- GEPA on the same table (GPT-5.5, direct chat): SearchQA 84.8, SpreadsheetBench 73.6, OfficeQA 63.9, DocVQA 89.1,
  LiveMath 43.2, ALFWorld 85.8 (our average: 73.4).
- Cross-harness: a Codex-trained spreadsheet skill used in Claude Code lifts 22.1 to 81.8.
- Ablations: without the rejected buffer SearchQA 87.1 -> 85.5, SpreadsheetBench 77.5 -> 72.9, LiveMath 61.3 -> 58.9;
  without meta skill and slow update SpreadsheetBench 77.5 -> 55.0.
- Cost: training tokens only, e.g. SpreadsheetBench 21.4M, SearchQA 213.8M (summary); no dollar or wall-clock figures;
  zero extra inference calls at deployment.

## 6. Open points

- The paper allows "up to three refinement rounds per minibatch" (summary); the reference `reflect.py` has none.
- The number of accepted edits in final skills is given as 11-44 in the introduction and conclusion and as 1-4 in
  Table 6 and the blog.
- No repeated runs, seeds or variance estimates were found in the text read; the gate has no noise band.
- Not read: the success, merge-final and meta-skill prompts; the rewrite modes; the environment adapters.
