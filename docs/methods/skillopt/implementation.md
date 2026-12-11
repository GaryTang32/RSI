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

## Live check (10 Dec 2026)

`python experiments/skillopt/live_house_rules.py --llm claude:haiku`: example 01's 94 house-rule tickets, Claude
Haiku as both task model and optimizer, 2 epochs of 2 steps (batch 18), selection = the 19 `val` tickets, the 39
`holdout` tickets sealed until the transfer report (k = 2). Spend $2.02.

| | Seed | SkillOpt |
|---|---|---|
| selection (val, 19) | 0.895 | 1.000 |
| evolve (36) | 0.931 | 0.931 |
| holdout (39) | 0.846 | **0.962** (+0.115 [+0.013, +0.231]) |

Held-out accuracy by house rule (n = tickets): login and 2FA errors -> account 0.12 -> 1.00 (4); cancel or pause ->
account 0.71 -> 1.00 (7); damaged-item refund -> shipping 0.83 -> 0.67 (3); crash tickets 1.00 -> 0.95 (10); the
rest unchanged at 1.00.

- One edit was accepted (step 1: a category guide naming login, authentication and subscription changes as account).
  After it the selection score was 1.000, so every later edit could only tie and was rejected: a 19-task selection
  split saturates after one good edit, and the strict gate then stops learning.
- The noise-margin arm (delta 0.049 from 3 trials of the seed) made the same decisions: the accepted edit gained
  0.105 on selection, more than delta, and the rest were ties.
- The skill wrote "billing: ... refunds", which contradicts the house rule for damaged-item refunds, the same mistake
  GEPA made in the evaluation's T4 trial. Read the kept skill before deploying it.
- One run, one seed. For comparison on the same tickets with Haiku: the oracle prompt gained +0.115 in T4, GEPA's three
  seeds +0.04 to +0.09 (none significant), and GEPA in example 01's live run +0.090; seed baselines differ between those
  runs (0.846 to 0.910) because of trial noise.

### Second run: a 33-ticket selection split (11 Dec 2026)

`--selection-size 33 --batch-size 11`: the 55 non-holdout tickets re-divided into 22 train and 33 selection
(`random.Random(42)`), the same 39 sealed holdout tickets, the first run's reply cache reused so the seed baseline is
identical. Spend $1.73.

| | Seed | SkillOpt |
|---|---|---|
| selection (33) | 0.909 | 1.000 |
| train (22) | 0.955 | 1.000 |
| holdout (39) | 0.846 | **1.000** (+0.154 [+0.051, +0.269]) |

- Two edits were accepted: step 1 (0.909 -> 0.939, one ticket) and step 2 (-> 1.000). The kept skill states all three
  house rules, including "a damaged item claim is a shipping issue ... not a billing one", which the first run missed;
  it still lists refunds under billing in general. Every held-out ticket is correct.
- The selection split saturated again after step 2, so steps 3-4 and the slow update tied and were rejected. These
  tickets are too easy for Haiku to show more than two steps of learning.
- The noise band from 3 trials of the seed was 0.028, smaller than one selection ticket (0.030), so the noise-margin
  arm accepted the same one-ticket gain at step 1 and made the same decisions as the strict arm.
- Compared with the first run: the larger selection split and the five refund tickets now in the train split go with
  the refund rule being learned, but with one run each the difference is not attributable to the split.


### SkillOpt vs GEPA, three seeds each (11 Dec 2026)

`experiments/skillopt/compare_gepa.py`: the same 22 / 33 / 39 split, the same one-line `prompt.md`, Claude Haiku as task
model and optimizer for both. SkillOpt: paper defaults (strict gate), seeds 42, 1, 2 (262-282 rollouts). GEPA: noise
margin from 3 trials of the seed on evolve and a 262-rollout budget (264 used), seeds 0, 1, 2. Every arm scored on the
39 sealed holdout tickets, k = 2. Spend: SkillOpt $2.45 (seed 42 replayed from the earlier run's cache), GEPA $2.33,
report $0.98.

| Arm | Holdout | Gain vs seed [95% CI] | Login -> account | Cancel -> account | Damaged refund -> shipping | Other |
|---|---|---|---|---|---|---|
| seed | 0.846 | | 0.12 | 0.71 | 0.83 | 1.00 |
| SkillOpt s42 | 1.000 | +0.154 [+0.051, +0.269] | 1.00 | 1.00 | 1.00 | 1.00 |
| SkillOpt s1 | 1.000 | +0.154 [+0.051, +0.269] | 1.00 | 1.00 | 1.00 | 1.00 |
| SkillOpt s2 | 0.974 | +0.128 [+0.013, +0.256] | 1.00 | 1.00 | 1.00 | 0.96 |
| GEPA s0 | 1.000 | +0.154 [+0.051, +0.269] | 1.00 | 1.00 | 1.00 | 1.00 |
| GEPA s1 | 0.974 | +0.128 [+0.026, +0.244] | 1.00 | 1.00 | 0.67 | 1.00 |
| GEPA s2 | 1.000 | +0.154 [+0.051, +0.269] | 1.00 | 1.00 | 1.00 | 1.00 |

- Mean holdout: SkillOpt 0.991 (sd 0.015), GEPA 0.991 (sd 0.015). Seed-averaged gains +0.145 [+0.043, +0.269] and
  +0.145 [+0.051, +0.261]. SkillOpt minus GEPA, paired over tickets: +0.000 [-0.026, +0.026]. **No difference.**
- Both reach the ceiling in four of six runs, so this task cannot separate the methods. Example 01's grader feedback
  states each label's house rule, so either optimizer can copy the rules from it; that is why both learn them so
  reliably here, unlike the evaluation's T4 trial, whose feedback named the rule per ticket subtype and whose GEPA
  seeds gained only +0.04 to +0.09.
- GEPA s1 kept "billing: ... refunds" without the damaged-item exception and missed one of three refund tickets.
  SkillOpt s2 missed one other ticket. Three of the six kept prompts still list refunds under billing.
- GEPA's noise band came out 0.000: the seed scored 0.955 on every one of the 3 evolve trials, so its noise-margin
  gate was effectively strict in these runs.
- To tell the methods apart, the next test needs a task where neither reaches 1.000: harder rules, feedback that does
  not state the rule, or a weaker task model.

## Limitations

- Live runs on one task only (house-rule tickets), where SkillOpt and GEPA both reach the ceiling.
- One optimizer prompt set; the success, merge-final and meta prompts of the reference were not read, so ours are
  written from the paper's description.
- The strict gate on a small selection split accepts lucky or bundled edits; the offline AgentQA demo shows a
  distractor line kept together with a real fix on a 7-task selection set.
