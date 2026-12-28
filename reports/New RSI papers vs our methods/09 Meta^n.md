# Meta^n: stack small helper layers around a frozen solver, using one fixed improver

**Paper:** "Meta^n: Recursive Self-Improvement through Emergent Depth", Zae Myung Kim et al. (University of Minnesota, Seoul National University), arXiv 2608.24735 v2, 18 Nov 2026, NeurIPS 2026. Code: https://github.com/minnesotanlp/meta-n, MIT licence (both stated in the paper).

**Closest method here:** metaharness (keep everything, show the proposer the full history).

**Verdict:** Borrow one idea, and run one small experiment first. We would not build "method 10" yet: the main ablation does not separate layering from simply trying more candidates.

## What it does

1. A *base solver* tries every task. It is one LLM call or a loop of up to 8 turns.
2. A fixed prompt, Ω, reads the traces and the code of all earlier layers. It writes a new *layer*: a Python pre-process that adds context before each task, plus helper functions the solver may call.
3. Layers stack. The outermost runs first; the solver gets all contexts and all helpers.
4. An *archive* keeps every non-empty stack. Parents with a high score and few children are picked more often.
5. The search stops after P rounds without improvement, or at a round cap.

Ω itself never changes; only its input grows. Two scores are reported: *best chain* (one stack for all tasks) and *archive-best* (the best stack chosen separately for each task).

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | Added layers; the solver is untouched | metaharness, rrsi: any harness file. harness2: a library. dream: its search policy, `method.py` |
| Proposal | One fixed prompt, sees earlier layer code | metaharness: fixed `SKILL_TEXT`, sees all past code, scores and traces |
| Keep rule | None | metaharness: none. rrsi: noise floor and leakage critic |
| Noise | A fixed threshold (0.02), only for deciding when to stop | rrsi: a measured noise band. metaharness: none by default |
| Held-out data | Four of eight benchmarks have no test split | Sealed splits in `rsi/core/tasks.py` |
| Per-task best | Headline score | gepa: used to pick parents. metaharness: a report only |
| Cost | 5.3M tokens (single-shot) or 36.1M (agentic) per CO-Bench run | Set by config; metaharness defaults to 20 iterations × 2 candidates |

## What is new or better in the paper

- **Additive layers.** A bad layer can be overridden without touching the solver. On LawBench, layer 3 lowered the score from 0.807 to 0.773; layer 4 read that code, undid the bad instruction, kept the good helper, and reached 0.833.
- **Isolated effect of the last edit.** From depth 3, Ω sees what the previous layer changed compared with the version before it.
- **Consolidation mode.** Each candidate targets one task while the best results of the others stay frozen.

## Where ours is stronger

- rrsi's noise floor blocks a slow slide of small losses. dream's `GuardedSelector` can require a held-out gain above the noise band. Meta^n archives every non-empty stack.
- Our sealed splits raise an error if the loop reads them.
- dream really changes its search policy; Ω is frozen.

## Results

Mean ± standard deviation over 3 seeds; no confidence intervals in the main tables. CO-Bench has 36 problems.

| Benchmark (model) | Archive-best | Best chain | OpenEvolve | Gödel Agent |
|---|---|---|---|---|
| CO-Bench (Gemma 4 31B) | 0.851 ± 0.014 | 0.782 ± 0.016 | 0.814 ± 0.022 | 0.451 ± 0.023 |
| CO-Bench (GPT-5.2) | 0.870 ± 0.011 | 0.806 ± 0.017 | 0.702 ± 0.025 | 0.527 ± 0.033 |
| LawBench (Gemma) | 0.815 ± 0.013 | 0.796 ± 0.046 | 0.745 ± 0.034 | 0.775 ± 0.023 |
| ARC-AGI-2 dev (GPT-5.2) | 0.331 ± 0.010 | 0.123 (1 seed) | 0.003 ± 0.001 | 0.054 ± 0.006 |

Ablation on CO-Bench validation (Gemma): full 0.845; no helper code 0.825; no context between layers 0.751; one layer only 0.714. On CO-Bench, OpenEvolve had a near-identical token budget.

## Weak points

**Stated by the authors**
- The same model is used as solver and as Ω.
- Symptom2Disease seeds overlap with the baseline; no significance is claimed.
- TerminalBench 2.0 is compared only with its own starting point.
- Deeper is not always better: the mean score peaks at depth 3 (0.726) and falls to 0.602 by depth 6.
- On SWE-Bench the starting solver stayed best, so the layers added nothing.

**Our view of the paper:**
- "Outperforms on all eight" is too strong, given Symptom2Disease and TerminalBench 2.0. Also, on Gemma CO-Bench the best single chain is below OpenEvolve.
- Archive-best takes a maximum over many stacks (29 for agentic CO-Bench, 115 for agentic TerminalBench). Without a held-out split, this biases the score upward. It also gives no single system to use on a new task.
- The GPT-5.2 one-layer control used 4 runs and about 870K tokens per seed; the full system is quoted at 17M. Part of the "recursion" gain may be "more tries". The ablation table has no error bars.
- "Depth set by convergence" is doubtful. Early stopping was off for two benchmarks. For three others the patience (10) was larger than the round cap (6), so it could not trigger.
- The held-out ARC-AGI-2 score is never printed.

## What we could take from it

1. **Show the last edit's effect** in metaharness: code diff plus per-task change against its base. `cli_diff` in `rsi/metaharness/store.py` already computes this, but the loop does not put it in front of the proposer. Small; worth it.
2. **Fair test of layering.** A "layers only" mode in metaharness against its best-of-N mode (`history_mode="seed_only"`), equal tokens, sealed split. Small to medium; do this before any port.
3. **Full port ("method 10").** Medium: our estimate is 1,000–1,500 lines plus tests and docs. It needs:
   - layers stored as `Artifact` files;
   - a new domain hook that accepts added context and importable helpers;
   - the Ω prompt and parser, trace sampler, archive and per-task table;
   - a static check and a smoke test through `rsi/core/sandbox.py`.

   We should add a noise gate and ship the best *single* chain.

**Missing from the paper for a faithful port:** the Ω prompt text, the solver prompts, how contexts are merged into the prompt, the exact summary format, split sizes, and how the per-task winner is chosen for test. The public MIT code may answer these; we did not open it.
