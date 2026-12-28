# BOXBOX: let the agent stop and repair its own harness in the middle of a long task

**Paper:** "BOXBOX: Recursive Harness Self-Improvement for Long-Running Performance Optimization", Yuhao Tan et al. (Nanjing University, Zhejiang University, Birkbeck, Microsoft), arXiv 2611.09218v4, 14 Dec 2026. Project page: aka.ms/boxbox. Code release and licence: not stated in the paper.

**Closest method here:** autoresearch (same kind of job: edit code, measure, repeat). Metaharness and rrsi edit harnesses, but for reuse on other tasks.

**Verdict:** Borrow one idea: compare candidate and incumbent in alternating runs. Agent self-review, the main idea, deserves a small text-only trial in autoresearch.

## What it does

The *harness* is the code around the model: prompts, tools, control flow, memory. The model stays fixed.

1. An agent gets one software project, one workload and four hours. It must make it faster without breaking it.
2. It submits snapshots to an external Judge, which runs hidden correctness tests and returns a verdict and a time.
3. When its own way of working gets in the way, the agent calls a tool named `boxbox()`.
4. A separate program, the *kernel*, pauses the task and opens a review session. The agent reads its history, tests harness changes and commits one, or keeps the current harness. Project code is read-only here.
5. The kernel checks that the new harness loads, swaps it in and resumes with the same conversation, terminal and files. If the swap fails, the old harness returns.

Later reviews run under the revised harness; that is the "recursive" part. The benchmark, PerfRace, is also new: 100 tasks.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | The project and the agent's whole harness, during one task | autoresearch: only the editable project files. `program.md`, the agent's instructions, is human-owned (`rsi/autoresearch/program.py`) |
| When the harness changes | When the agent asks, or after a runtime fault | rrsi, metaharness: once per round, over a task set. harness2: per task, between full attempts. dream: search policy, between live searches (`rsi/dream/loop.py`) |
| Keep rule, harness | The agent's own comparison, then a "does it load" check. No score gate | rrsi: noise floor plus cost rule (`rsi/core/gates.py`). metaharness: no gate, keeps all |
| Keep rule, project | Best correct submission so far | autoresearch: better than the tip on one run by default; `keep_rule="rigor"` uses 3 runs and a bootstrap (`rsi/autoresearch/keep.py`) |
| Noise | Fixed in the benchmark: variation under 10% per task | autoresearch: `noise_runs` measures it (off by default). rrsi: measured delta |
| Held-out use | Hidden tests per task. No transfer needed | Sealed `holdout`/`ood` splits, `transfer_report` |
| Cost | $16.41 average per four-hour run | Set by you: `max_usd`, `max_experiments` |

## What is new or better in the paper

- **Repair during the task.** In autoresearch, the agent's own tools and instructions never improve during a run.
- **Safe swapping.** The kernel sits outside the editable code and can roll back.
- **Cheap reviews.** Medians per run: five reviews, 2.1% of the time budget, 13.8% of the cost.
- **Agents found the noise problem themselves.** In one run a 9.4% gain vanished when old and new versions were run in turns. The agent then built that check in.

## Where ours is stronger

- Autoresearch can require repeated runs before keeping a change, and can re-measure the final best on fresh seeds (`reeval_seeds`). The paper scores the best of many submissions and does not report re-measuring it.
- We can test a harness on unseen tasks. BOXBOX does not try to transfer its revisions.

## Results

50 test tasks, three runs each, GPT-5.6 Luna, starting harness Terminus-KIRA:

| Method | Speedup at 4 h | Cost per run |
|---|---|---|
| Frozen harness | 1.442x | $23.21 |
| Harness Evolution (trained offline, then fixed) | 1.281x | $24.56 |
| Harness Scaling (outside controller revises it) | 1.539x | $12.98 |
| BOXBOX | 1.702x | $16.41 |

- Figure 1 has 95% bands, but no interval is given in numbers. By eye, the BOXBOX and Harness Scaling bands barely separate at hour four.
- Ablations (14 tasks): full 1.584x; reviews every 30 minutes 1.508x; edits limited to one area per review 1.349x. No intervals.
- Same 14 tasks, against frozen: Grok 4.6 +9.0%; OpenHands harness +8.0%.
- EdgeBench: better on four of five tasks, cheaper on all five.

## Weak points

**Stated by the authors:** a research prototype; self-edited code can weaken safeguards; rollback is not a complete security boundary.

**Our view of the paper:**
- The bands resample runs over a fixed task set, so they do not show uncertainty about new tasks.
- "Best so far" picks the luckiest measurement. Submitting more often may help; submission counts are not reported.
- A better starting harness mattered more. On the 14 tasks, frozen OpenHands reached 1.7317x; BOXBOX from Terminus-KIRA reached 1.584x.
- Harness Evolution appears to be one training run, validated on 10 tasks. It warns about rrsi and metaharness but does not test them.

## What we could take from it

1. **Alternating comparison: small to medium, worth it.** `rigor` re-runs only the candidate and compares it with the incumbent's stored runs, so a change in machine load can look like a gain. Add a `paired` rule in `rsi/autoresearch/keep.py` and alternate runs in `_settle` (`loop.py`). The price is extra incumbent runs.
2. **Self-review notes: medium, try it as an experiment.** Let the autoresearch agent ask for a review that edits a separate notes file, never `program.md`, the grader or the keep rule. Prompt rules were the most common revision (266), so text alone is a fair first test. Compare with notes off at equal spend.
3. **Full hot reload of agent code: large, not now.** It needs a kernel and stronger sandboxing.
4. **A lesson for gates.** Offline training added a check that looked in the wrong folder and blocked 473 submissions in one run. Learned gates need an escape route.
