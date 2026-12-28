# RSI for Token Efficiency: self-improvement can cut agent tokens, but rarely without losing quality, and the search can cost more than it saves

**Paper:** "Evaluating Recursive Self-Improvement for Agent Token Efficiency", Junle Li, Weijian Deng, Hehe Fan (Zhejiang University; Tsinghua University), arXiv 2612.22689v1, 14 Dec 2026. Code: github.com/junle-li/RSI-Efficiency; licence Apache-2.0 (from the repository; the paper does not state one).

**Closest method here:** `solpi` (same goal: fewer tokens at near-equal quality). `rrsi` and `gepa` are two of the five methods tested, both in changed form.

**Verdict:** Use as evidence, and borrow one idea: report the break-even point (how many tasks until the savings repay the search).

## What it does

The task model stays fixed; only the harness (prompts, workflow code, tools around the model) changes. Each method runs twice (S01, S02) on up to five benchmarks.

1. A method reads 10 tasks and proposes a change, tested on the same 10.
2. If it passes, it is tested on 30 to 90 more.
3. Afterwards, all survivors run on a separate Selection split. The cheapest one that loses at most two tasks and costs no more than the original wins.
4. Only that one runs on the held-out Test split.

| Method | What it edits | Closest here |
|---|---|---|
| GEPA-P | one short instruction | `gepa` |
| ACE | a playbook (list of lessons), at most 24 entries | none; `skillopt` and the `harness2` library are nearest |
| RRSI | stage prompts, small helpers, skills, memory | `rrsi` |
| AFlow | workflow code, 1-5 lines per edit | none; `metaharness` also rewrites harness code |
| HarnessMM | "action banks": decisions stored for reuse, to skip model calls | none; `solpi` has other call-saving tricks |

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| Goal | cheapest harness near original quality | `rrsi`: best score, cost as a limit. `solpi`: lower cost above a quality floor |
| RRSI winner | cheapest passing variant | highest score among passing variants (`rsi/rrsi/selection.py`) |
| RRSI edit limit | fixed steps: 4, 3, then 2 edits | cosine schedule from `b_max=4` |
| GEPA | single instruction, no merging, small cost bonus when picking parents | any number of prompt parts, optional merge, no cost term by default (`rsi/gepa`) |
| Noise | fixed allowance of two tasks; one run per task and seed | `rrsi` measures a noise band, k=2. `solpi` has a fixed 2% tolerance, k=1, no band |
| Test batch | sampled 40-100 tasks | `rrsi`, `solpi`: the whole evolve split |
| Held-out data | Selection picks the winner; Test is only reported | sealed splits; `solpi` gives each frozen candidate one pass/fail holdout check |
| Search cost | reported, with break-even | usage recorded; no break-even figure |

So this is not a test of our `rrsi` as shipped.

## What is new or better in the paper

- **Whole-task token counting.** A "be brief" prompt cut output per call by 11.66% but used 104.55% more tokens per task, because the agent made more calls.
- **Five methods under one quality rule**, with paired tasks and seeds.
- **Break-even accounting**, which we lack.
- **It shows where savings come from.** AFlow stopped resending examples on every call. RRSI told the code checker to answer only with its decision once a local syntax check passed.

## Where ours is stronger

- `rrsi` measures noise before judging. The paper's two-task allowance is 20 points on the first 10 tasks.
- `solpi` can require the quality floor in every task family (`mode="per_family"`); the paper checks totals only.
- `transfer_report` names the tasks a change broke.

## Results

Task model qwen3.8-27b, improver gpt-6.1-sol. Change against the original harness on Test, mean of two runs, 95% intervals:

| Method, benchmark (tasks) | Tokens saved | Quality, points |
|---|---|---|
| AFlow, HotpotQA (1,000) | 79.70% [79.22, 80.17] | +0.90 [-0.55, 2.30] |
| AFlow, IFBench (120) | 17.32% [8.40, 25.61] | -2.50 [-9.17, 4.17] |
| RRSI, ALFWorld (274) | 22.68% [18.12, 27.10] | +0.91 [-0.18, 2.17] |
| RRSI, AppWorld (585) | 8.19% [5.18, 11.10] | -5.21 [-7.35, -3.08] |
| GEPA-P, ALFWorld | 9.62% [6.28, 12.28] | -0.73 [-1.81, 0.36] |
| GEPA-P, HotpotQA | -2.62% [-6.66, 1.37] | +3.70 [2.00, 5.45] |
| ACE, ALFWorld | 6.83% [3.57, 9.84] | -0.55 [-1.95, 0.56] |
| ACE, HotpotQA | -2.80% [-6.56, 1.26] | +3.80 [2.15, 5.55] |
| HarnessMM, ALFWorld | -1.89% [-4.61, 0.77] | -0.55 [-1.57, 0.36] |

The AppWorld row averages one policy that had failed Selection (-10.43 points) with one run that found nothing (counted as zero).

- Three of 15 pairs saved tokens at equal or better mean quality: AFlow on HotpotQA, RRSI on ALFWorld, GEPA-P on τ²-Bench (1.48%, interval includes zero).
- HarnessMM replaced six model calls in all its test runs.
- Break-even: 841 and 915 tasks for AFlow on HotpotQA; 79,542 and 87,461 for RRSI on ALFWorld.

## Weak points

**Stated by the authors:** one task model and two search seeds; intervals ignore multiple comparisons; methods had different edit rights and no common token budget; single edits were not isolated; no test against direct edits at equal cost; tokens are not price or latency.

**Our view of the paper:**
- τ²-Bench is too noisy to judge. In HarnessMM S01 every task went to the original harness, yet quality moved -8.33 points and tokens 5.33%. GEPA-P's 1.48% "win" is inside that.
- The "three of 15" count drops pairs where one run found no candidate. That leaves out RRSI on HotpotQA S02: +3.50 points and 13.55% fewer tokens.

## What we could take from it

1. **Break-even and a token-saving interval** in `transfer_report` (`rsi/core/run.py`), which today gives an interval for score only. Small. Worth it.
2. **A "cheapest passing" option for `rrsi`** (`select_round` in `rsi/rrsi/selection.py`; the core `select` already takes a `key`). Small. Useful only for cost runs; `solpi` is the first choice there.
3. **Two starter ideas for `solpi`**: send examples only on the first call; let a checker reply with its decision only. Small. Worth trying on multi-call agents.
4. **HarnessMM-style reuse**: skip; it saved nothing reliable here.
