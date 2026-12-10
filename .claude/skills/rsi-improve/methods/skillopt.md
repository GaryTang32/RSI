# SkillOpt: train one skill document for a frozen agent

Method reference for `rsi.improve(..., method="skillopt")`. Primary sources: the paper, Yang et al., "SkillOpt:
Executive Strategy for Self-Evolving Agent Skills", arXiv 2605.23904v2 (Microsoft, with SJTU, Tongji and Fudan; v1
22 May 2026), and the reference code `microsoft/SkillOpt` (MIT, tree `3734a6f`). Citations `[paper §x]` use the arXiv
v2 numbering; `[code:path]` = the reference code; "this package" = `rsi/skillopt/`. "rsi choice" = a decision of
this package only. The paper text after §4.2 and its Algorithm 1 were read through a summary, not verbatim: claims
resting only on those parts are marked "(summary)".

## 1. In one paragraph

SkillOpt treats one Markdown **skill document** as the trainable state of a **frozen** model: the weights never
change, and the skill is prepended to the system prompt (direct chat) or written as a per-task `SKILL.md` (Codex
and Claude Code harnesses) [paper §1, §3]. Each step the target runs a batch of training tasks with the current skill;
an optimizer model reflects on failure and success minibatches and proposes bounded edits (`append`,
`insert_after`, `replace`, `delete`); the edits are merged, ranked, and at most `L_t` are applied, where `L_t`, the
"textual learning rate", decays on a cosine schedule; the edited skill is accepted only if its score on a separate
**selection split** is strictly higher than the current skill's [paper §3; code:optimizer/clip.py,
code:evaluation/gate.py]. Rejected edits feed back through an epoch-local buffer, and from epoch 2 an epoch-wise
"slow update" writes guidance into a protected region [paper §3.5-3.6]. The output is `best_skill.md`. Reported on
GPT-5.5 direct chat: six-benchmark average 58.8 (no skill) to 82.3, best or tied on 52 of 52
model/benchmark/harness cells [paper Table 1].

## 2. Inputs and setup

- **Artifact**: one text file is the skill; every other file is frozen. `Config.skill_file`, else
  `domain.skill_path()`, `domain.component_paths()[0]`, `skill.md`/`SKILL.md`, else the first `.md`/`.txt` file (rsi
  choice). If the file is missing it starts empty. Your `Domain.execute` must read it (e.g. as the system prompt).
- **Splits** [paper §4; code:datasets/base.py]: train (rollouts the optimizer reads), selection (the gate only),
  test (reporting only). Here: `train_split="evolve"`, `selection_split="val"`, and `holdout`/`ood`/`test` stay
  sealed. Without a `val` split, `selection_frac` of `evolve` is carved off with `split_seed=42` and a warning; the
  default 1/3 follows the reference split 2:1:7 (the paper's Table 2a uses 4:1:5).
- **Models**: `llm_task` is the frozen target; `llm_propose` is the optimizer (GPT-5.5 in the paper's headline
  runs). A stronger optimizer than the target is the paper's setting.
- **Grader**: the benchmark's native score in [0, 1]; no LLM judge [paper §4]. Feedback text from `grade` reaches
  the optimizer, so make it say why a task failed.

## 3. Step by step (paper and reference code)

Per epoch (default 4), the train split is shuffled with `random.Random(seed + 1000 * epoch)` and cut into batches
of 40 [code:datasets/base.py]. Per step:

1. **Rollout**: the target runs the batch with the current skill.
2. **Split**: a rollout is a failure when its score is at the bottom (reference: hard score < 1e-9), else a success
   [code:gradient/reflect.py]. Each group is shuffled and cut into minibatches of 8.
3. **Reflect**: one optimizer call per minibatch, told "Produce AT MOST L" edits; failure and success minibatches use
   different prompts [code:prompts/analyst_error.md]. The paper allows up to three refinement rounds per minibatch
   (summary); the reference code has none, and neither does this package.
4. **Merge**: failure patches are merged in groups of 8 until one patch remains, successes the same way, then a final
   merge with the failure patch first; if one side is empty it is used as is [code:gradient/aggregate.py].
5. **Rank**: if the merged patch has more than `L_t` edits, a ranking call keeps the top `L_t` (fallback: the first
   `L_t`) [code:optimizer/clip.py].
6. **Apply**: edits apply in order [code:optimizer/skill.py]: `target` is a plain substring, first occurrence;
   `insert_after` inserts after the end of the target's line and falls back to `append` when the target is missing;
   a missing `replace`/`delete` target skips the edit; `append` goes before the protected region; an edit touching
   the protected region is skipped.
7. **Gate**: the candidate is scored once on the whole selection split (cached by skill hash) and accepted iff
   `cand_score > current_score`, so ties reject; best-so-far is tracked separately and exported
   [code:evaluation/gate.py; paper §3].
8. **Step buffer**: every step's outcome (failures, accepted edits, or rejected edits with the score before and
   after) goes into an epoch-local buffer shown to later analysts as "Previous Steps in This Epoch" [paper §3.5].

End of epoch: epoch 1 adds an empty `<!-- SLOW_UPDATE_START -->` / `<!-- SLOW_UPDATE_END -->` block; from epoch 2,
the previous epoch's skill and the current one are compared on 20 sampled training tasks (grouped improved /
regressed / persistent failure / stable success) and the optimizer writes guidance that overwrites the block
[code:optimizer/slow_update.py]. The paper gates this update [paper §3.6]; the reference YAML's default is
ungated. A **meta skill** (optimizer-side notes) is written from epoch 2 and prepended to the optimizer's prompts; it
is never shipped [code:engine/trainer.py].

## 4. Keep rule

`S_sel(candidate) > S_sel(current)`, strict, on one scoring of the selection split. There is **no noise band**: with
a small selection split this accepts lucky edits (our keep-rule test: a strict rule kept 35-41% of changes that do
nothing). In this package `acceptance="noise_margin", noise_margin=delta` requires `S_cand > S_cur + delta`; measure
`delta` on the seed first (SKILL.md step 3) and use a selection split of 40+ tasks. The run warns while no margin is
set.

## 5. Paper defaults vs this package

| Setting | Paper / reference | `rsi.skillopt.Config` |
|---|---|---|
| epochs | 4 | `epochs=4` |
| rollout batch | 40 | `batch_size=40` |
| reflection minibatch | 8 | `minibatch_size=8` |
| merge group | 8 | `merge_batch_size=8` |
| edit budget `L_t` | `learning_rate` 4 -> `min_learning_rate` 2, cosine | `lr_initial=4`, `lr_min=2`, `lr_schedule="cosine"` |
| schedule formula | `lo + 0.5*(hi-lo)*(1+cos(pi*t))`, `t = step/total`, rounded, floored | same (`lr_at`) |
| gate | strict `>` on selection, ties reject | `acceptance="strict_improvement"` (default) or `"noise_margin"` |
| slow update | gated (paper), ungated (reference YAML) | `slow_update_gated=True` |
| slow update sample | 20 tasks | `slow_update_tasks=20` |
| meta skill | on | `meta_skill=True` |
| split / seed | 2:1:7 (code), 4:1:5 (paper Table 2a); seed 42 | `selection_frac=1/3`, `split_seed=42`, `seed=42` |
| skill length cap | none | `max_skill_chars=None` |

## 6. Where this package differs

- One task model call path (your `Domain`); the reference's Codex / Claude Code executors and rewrite modes
  (`rewrite_from_suggestions`, `full_rewrite_minibatch`) are not ported.
- Prompts are this package's own wording of the reference prompts' instructions and JSON contracts.
- Budget stops on fresh rollouts, dollars and wall clock (`max_rollouts`, `max_usd`, `max_wall_s`) and after
  `max_consecutive_infra_failures` steps whose rollouts all failed as infrastructure errors; a selection score with
  infrastructure errors is never cached and never accepted (rsi choices).
- The empty protected block added after epoch 1 is assumed score-neutral and is not re-scored; `best_skill.md` keeps
  its own text until an edit is accepted (rsi choice).
- A write-only shadow monitor scores each accepted skill on sealed splits into `trace.jsonl`; the loop never reads it.

## 7. Applying it with rsi

```python
import rsi
from rsi.core import noise_from_trials, Evaluator

ev = Evaluator(dom, llm, workers=8)
delta = noise_from_trials(ev.evaluate(seed, "val", k=3).trial_matrix(), small_k_correction=True).delta
res = rsi.improve(dom, seed, method="skillopt", llm_task=llm, llm_propose="claude:sonnet",
                  config={"skill_file": "SKILL.md", "acceptance": "noise_margin", "noise_margin": delta,
                          "max_usd": 20}, out_dir="runs/skillopt")
report = rsi.transfer_report(dom, llm, {"seed": res.baseline, "skillopt": res.best}, k=2)
```

- **Cost**: per step, `batch_size` rollouts, one reflect call per minibatch (about 5 at the defaults), merge and
  rank calls, and one selection pass; with the defaults that is about 40 train rollouts plus a full selection pass
  per step. The paper reports training tokens only (e.g. 21.4M for SpreadsheetBench, 213.8M for SearchQA; summary).
  Start with `epochs=1`, a small `batch_size` and `max_usd`.
- **Read the result**: `best_skill.md` is the skill to deploy; `trace.jsonl` (render with `rsi inspect`) has each
  step's proposal, actual diff, gate arithmetic and rejected edits. Check that kept edits are general rules, not
  task facts, and judge the gain on sealed splits with `transfer_report`.
- **Offline check**: `rsi improve --method skillopt --problem agentqa --llm sim` uses a scripted optimizer
  (`AgentQASkillOptLM`); its numbers show the loop working, not real gains.
- **Live check in this repo**: `experiments/skillopt/live_house_rules.py` (Claude Haiku, house-rule tickets, one run):
  held-out 0.846 -> 0.962; the 19-task selection split hit 1.000 after one edit, after which every edit tied and was
  rejected. Use a selection split large enough not to saturate.
