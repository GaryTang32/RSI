# RRSI

Harness evolution with seven guards (annealed edit budget, failure memory, forced exploration, leakage critic, noise floor, cost rule, pruning), so kept changes generalize.

**Source:** Xia et al., Regularized Recursive Self-Improvement of Agent Harnesses (arXiv 2609.24972).

## Read in this order

1. [paper-spec.md](paper-spec.md): the method as the paper and reference code describe it. Every fact is tagged with its source.
2. [implementation.md](implementation.md): how `rsi` implements it, the API, how to apply it to a new problem, experiment results and deviations.
3. [claims-audit.md](claims-audit.md): claim-by-claim check against the paper (116 claims after retry round 2 and its review: 63 reproduced, 13 partial, 1 not reproduced, 36 not testable here, 3 contradicted), with a Fix log and the preregistered second attempt on every open claim (§6–7, review follow-ups in §7.1).
4. [Validation audit](https://github.com/GaryTang32/RSI/blob/data/validation/rrsi/AUDIT.md): step-by-step audit of fresh runs from the seed; [RUNS.md](https://github.com/GaryTang32/RSI/blob/data/validation/rrsi/RUNS.md) describes the runs.

## Where everything is

| What | Path |
|---|---|
| Code | [`rsi/rrsi/`](../../../rsi/rrsi) |
| Domains | [`rsi/domains/harnessworld/`](../../../rsi/domains/harnessworld), [`rsi/domains/agentqa/`](../../../rsi/domains/agentqa) (shared) |
| Tests | [`tests/rrsi/`](../../../tests/rrsi) |
| Experiments (scripts) | [`experiments/rrsi/`](../../../experiments/rrsi) |
| Results (JSON, figures) | [`results/rrsi/`](https://github.com/GaryTang32/RSI/tree/data/results/rrsi) |
| Validation runs (traces, TRACE.md) | [`validation/rrsi/`](https://github.com/GaryTang32/RSI/tree/data/validation/rrsi) |

## Run it

```bash
python -m pytest tests/rrsi                       # offline tests
python -m rsi.cli experiments rrsi                 # list experiments
```

## Independent retest: token efficiency (Dec 2026)

[Li et al., arXiv 2612.22689](https://arxiv.org/abs/2612.22689) ran RRSI on five benchmarks with two search runs each
(S01, S02). It asks "does RRSI cut tokens safely?", not "does it raise the score?", and it is not a test of `rsi.rrsi` as
shipped: they keep the *cheapest* variant close to the original quality, replace the noise band with a fixed allowance of
two tasks, use a fixed edit limit instead of the cosine schedule, and score sampled batches instead of the whole evolve
split. The task model was Qwen3.8-27B. We read the paper; we did not rerun it.

Change against the unmodified harness on held-out tasks, mean of both runs, 95% intervals:

| Benchmark | Tasks | Quality (points) | Tokens saved | Runs that passed the authors' selection check |
|---|---|---|---|---|
| ALFWorld | 274 | +0.91 [-0.18, +2.17] | **+22.68%** [+18.12, +27.10] | 2 of 2 |
| HotpotQA | 1,000 | **+1.75** [+0.80, +2.70] | **+6.75%** [+5.18, +8.33] | 1 of 2 |
| τ²-Bench | 60 | -2.50 [-10.34, +5.00] | +5.86% [-1.84, +13.29] | 2 of 2 |
| IFBench | 120 | -3.33 [-9.58, +2.50] | -7.25% [-18.34, +2.90] | 1 of 2 |
| AppWorld | 585 | **-5.21** [-7.35, -3.08] | **+8.19%** [+5.18, +11.10] | 0 of 2 |

- **One benchmark clearly better, one clearly worse.** ALFWorld got cheaper with quality within noise. On AppWorld the only policy tested lost
  10.43 points (53.85 to 43.42); it had already failed the selection check, which would have stopped it from shipping. One HotpotQA run (S02) also gained: +3.50 points
  and 13.55% fewer tokens.
- **Six of ten runs passed selection.** The rest either failed it and were tested for information only, or found no
  finalist and reused the original's results, which pulls the means above towards zero.
- **Passing selection is not proof.** τ²-Bench S01 passed and then lost 13.33 points on 60 held-out tasks; S02 passed
  and gained 8.33. Part of that swing is noise: a HarnessMM policy that sent every τ²-Bench task to the original harness
  still moved by -8.33 points.
- **Search cost is large.** On ALFWorld the search used 161.75M and 151.36M tokens and saved 2,034 and 1,731 tokens per
  task, so it pays for itself after about 79,500 and 87,500 tasks.

What to take from it: use RRSI for token cost only on a task you will run tens of thousands of times, and check held-out
quality before you ship the cheaper harness.
