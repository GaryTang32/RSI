# MASS: teach a model teamwork by training it on its own best team runs

**Paper:** "Recursive Self-Improvement through Multi-Agent Self-Supervision", Hyunin Lee et al. (UC Berkeley, Sakana AI), arXiv 2610.12176v1, 8 Oct 2026. Code: github.com/SakanaAI/mass (public; we found no licence file, so treat it as not reusable).

**Closest method here:** harness2 (no labels inside the loop). evomap also has several agents, but they share lessons; they are not a team.

**Verdict:** Skip the training half: it changes the agent's model weights, and our methods keep that model frozen. Borrow one idea from the prompt-only half: team plans with clear hand-offs.

## What it does

One model, Qwen3.6-27B, plays three roles: worker, judge and planner. No labels are used.

1. **Search (no training).** For each task the planner writes a *workflow*: a text plan with an orchestrator, subagents, their order, and an *output contract* (what each must return). The model runs it. The judge compares the result with the best so far, and its comments guide the next plan.
2. **Train.** The best plan is run 18 times per task. The judge ranks the runs. The top 15 become training data, with the plan removed from the prompt. *Fine-tuning* (updating weights from examples) teaches the model to work this way unprompted.
3. **Repeat** with the new model in all three roles, for two cycles.

So this does train weights: a LoRA adapter (a small set of added weights), about 19 hours on six H100 GPUs for the first cycle's training alone.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | A text workflow, then the weights | harness2: harness files. evomap: small strategy cards (genes). Neither touches weights |
| Proposals | One new workflow per step, from the judge's comments | harness2: two kinds of candidate from run traces, then a merged one (`rsi/harness2/loop.py`) |
| Keep rule | Judge prefers the new output, on one run | harness2: with k > 1, one blind choice among merged results; at k = 1 no choice (`rsi/harness2/roles.py`). evomap safe mode: own task solved plus validation |
| Noise | None in search; 18 ranked runs before training | harness2: k reference runs, then one run per candidate; no noise band. evomap safe mode: A/B test before adopting a shared gene (`rsi/evomap/quarantine.py`) |
| Held-out use | 3 private test tasks and six public benchmarks | harness2: labels only after the loop (`posthoc_report`) |
| Several agents | A team inside one task | evomap: separate agents share genes through a hub |
| What carries over | The trained weights | harness2: a per-domain library. evomap: the gene library |

## What is new or better in the paper

- It tests whether one training signal, task runs only, also improves planning and judging. Judge agreement with strong outside models rose from 0.73 to 0.93.
- It studies the plan's parts. Over the search, contracts and call order became more task-specific; roles and instructions became less so. This is a text statistic, not proof.

## Where ours is stronger

- No GPUs or open weights needed; API models work.
- harness2 has a guard that stops the run if grader output leaks in (`rsi/harness2/guard.py`).
- evomap (safe mode) tests a shared lesson on the receiver's own tasks first.

## Results

- **Private tests (3 tasks, 10 run pairs each, six AI verdicts per pair):** win rate over the base model was 53.9% after cycle one and 69.9% after cycle two. No intervals. In cycle one, two of the three tasks were below 50%.
- **Public benchmarks, base to cycle two (mean ± standard deviation):**

| Benchmark | Base | Cycle two |
|---|---|---|
| ScienceAgentBench | 28.8 ± 1.5% | 31.7 ± 2.0% |
| MLR-Bench (0-10) | 1.58 ± 0.38 | 2.40 ± 0.28 |
| AstaBench | 0.053 ± 0.002 | 0.067 ± 0.017 |
| DSBench | 0.473 ± 0.029 | 0.482 ± 0.025 |
| Terminal-Bench 2.0 | 37.5 ± 2.2% | 35.2 ± 1.7% |
| SWE-bench Verified | 62.6 ± 1.4% | 61.1 ± 0.6% |

Three trials each, five for MLR-Bench. The headline "1.2-1.6x" is score per output token on the first four only.

## Weak points

**Stated by the authors:**
- The MLR-Bench gain comes with more finished papers (31/60 to 50/60). Among finished papers the mean score fell from 3.07 to 2.88. By trial, p = 0.0053; by task, p = 0.2266.
- No MLR-Bench run used delegation, so teamwork is not shown to be the cause.
- One unchanged workflow won 6-0, then lost 0-6 on the next run.
- The judges gave five of six votes to a run that had changed the physics of its own test.

**Our view of the paper:**
- Much of the behaviour is available by prompting. Told to form a team, the base model delegated in 110 of 110 runs. With that prompt for both models, the cycle-one model won only 53.5%.
- Cycle-one runs won only 17.3% against selected runs prompted with a team plan. Those runs were picked as good ones, so the test is uneven, but it favours prompting.
- The "beats single-agent training" result pools four training tasks with one test task. On that test task it tied the 78-run single-agent model at 48.3%, about level with the base model.
- DSBench and AstaBench gains are no larger than the spread between trials.
- The main text lists 107 MLR-Bench tasks; the appendix says 12 were used.

## What we could take from it

1. **A team-plan option for harness2: small to medium, worth a trial.** Add prompt text to `rsi/harness2/prompts.py` asking for an orchestrator, order and output contracts. The prompts already mention "a separate model call", but not a team. Useful only on long tasks. Compare at equal tokens: the paper's team runs used about 2.4 times as many.
2. **Repeat before trusting a label-free choice: small.** Let the harness2 selector vote several times in shuffled order, or re-run the finalists. Re-running costs more, so keep it optional.
3. **A stronger planner: no code change.** Upgrading planner and judge together sped up search more than upgrading the judge alone. Set `llm_propose`.
4. **Fine-tuning: large, skip.**
