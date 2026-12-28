# Hyperagents: the agent may rewrite the part of itself that does the improving

**Paper:** "HyperAgents", Jenny Zhang et al. (UBC, Vector Institute, University of Edinburgh, NYU, FAIR at Meta, Meta Superintelligence Labs), arXiv 2603.19461 v2, 1 Nov 2026. Code: https://github.com/facebookresearch/Hyperagents. Licence: CC BY-NC-SA 4.0 (from the repository; the paper does not state one).

**Closest method here:** metaharness for the loop; dream for "the search itself changes".

**Verdict:** Borrow one idea: a test that measures the improver itself (imp@k). Do not port it, and do not copy code: its non-commercial licence does not fit our MIT repo.

## What it does

1. One program holds two parts: a *task agent* (solves tasks) and a *meta agent* (edits code). Together they are a *hyperagent*.
2. The first meta agent is tiny. It has a shell, a file editor, and one instruction: modify any part of the codebase.
3. Each round picks a parent from an *archive* (all valid versions so far). High score raises its chance; many children lower it.
4. The parent's meta agent edits the whole program, including itself. So the next edit may be made in a better way.
5. The child is scored. If it is valid, it joins the archive.

The authors call this DGM-H, because it extends the Darwin Gödel Machine (DGM). The evaluator, task data, model, budget and parent selection stay outside the editable area.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | Task agent and meta agent | metaharness, rrsi: only the harness. dream: only the search policy, `method.py` |
| Improver's instructions | Editable | Fixed text: `SKILL_TEXT` in `rsi/metaharness/proposer.py`, `DEVELOPER_PROMPT` in `rsi/dream/prompts.py` |
| Improver's memory | Invented by the agent itself | Built in: metaharness `reports/`, skillopt `meta_skill` notes |
| Keep rule | Every valid child | metaharness: no filter either. rrsi: noise floor and leakage critic. harness2: never reads a score |
| Noise | No noise band in the loop | `rsi/core/gates.py`, `rsi/core/stats.py` |
| Held-out data | Separate test tasks, final evaluation only | Sealed splits, `rsi/core/tasks.py` |
| Isolation | Docker, no general external network | Subprocess with limits; `rsi/core/sandbox.py` says "no security" |
| Cost | About 33M tokens for self-modification per 100 iterations, plus evaluation | Set by config; metaharness defaults to 20 iterations |

## What is new or better in the paper

- **The improver is part of what is improved.** None of our nine methods lets the loop edit its proposer's prompt or code. The nearest is skillopt, which adds its own notes to the optimizer prompts.
- **It measures the improver separately.** *imp@50* is the gain an improver finds in 50 iterations, starting from a given task agent. dream scores search policies on test worlds, but no method here compares proposers this way.
- **Useful tools appeared without being asked for:** a performance tracker and a persistent memory. This supports the history we already give metaharness.

## Where ours is stronger

- rrsi has a noise band and a leakage critic. The paper's archive has neither.
- `rsi/core/regression.py` reports broken tasks, not only averages.
- dream checks a new policy with a static lint before it runs.

This is about discipline. We have not tested self-editing improvers.

## Results

5 runs per method; median with 95% bootstrap interval; Wilcoxon signed-rank test.

| Test | DGM-H | Compared with |
|---|---|---|
| Paper review (100 test tasks) | 0.710 (0.590–0.750) | start 0.0; static baseline 0.630; hand-customised DGM 0.590 (0.570–0.650) |
| Robotics reward design (one test task) | 0.372 (0.355–0.436) | start 0.060; default reward 0.348; hand-customised DGM 0.348 (0.305–0.385) |
| Polyglot coding, full benchmark | 0.267 (0.231–0.280) | start 0.084; original DGM 0.142 to 0.307 |
| Transfer to Olympiad maths grading, imp@50 | 0.630 (0.540–0.630) | initial improver 0.0 (0.0–0.130) |

- Transfer comes from the meta agent: 0.620 with only the meta agent moved, 0.100 with only the task agent moved.
- Significant (p < 0.05): DGM-H against the original DGM, and against versions with a fixed improver or no archive, on paper review and robotics.
- Not significant: DGM-H against the customised DGM; a transferred start against a fresh start after 200 iterations (0.640 against 0.610).
- Letting the agent also edit parent selection gave 0.491, against 0.532 for the hand-made rule. Also not significant.

## Weak points

**Stated by the authors**
- Parent selection, evaluation and task distribution are fixed.
- Robotics is one robot and two tasks.
- Methods are matched by iterations, not by compute.
- Paper-review scores may be helped by memorised public decisions.
- The paper-review start of 0.0 is an output-format failure, so part of the early gain is learning the format.
- Gains flatten within a few hundred iterations. They do not claim unlimited or accelerating improvement.

**Our view of the paper:**
- The paper-review interval includes the static baseline (0.630).
- With 5 paired runs, a two-sided Wilcoxon test cannot go below p = 0.0625. The reported p < 0.05 needs a one-sided test or another pairing; the paper does not say which.
- The evolved grading prompt contains an expected score distribution ("~35% score 7"). That looks like fitting the benchmark's label mix, not better grading. A leakage critic should look for this.

**Safety, briefly.** Runs were in Docker with resource limits, logs and human oversight. The authors warn that such systems may change faster than people can audit, and that hiding the test tasks prevents direct leakage but not gaming of the training score. Our conclusion: evaluator, gates and splits must never be editable.

## What we could take from it

1. **An imp@k report**: give two improvers the same start and k rounds, then compare on sealed tasks. A template under `experiments/`. Small to medium in code, but costly in runs. Worth it before we claim that any improver got better, for example dream's evolved policies.
2. **An editable proposer prompt.** metaharness's `AgentProposer` already accepts a `skill` argument, so an outer loop could edit it. Medium to large, with high cost and risk. Only as an experiment, after item 1.
3. **Container isolation** is needed before any self-editing code runs. Medium.
