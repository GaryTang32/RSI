# HarnessWorld: predict which harness edit is best, then run only that one

**Paper:** "HarnessWorld: Learning to Look Ahead for Efficient Recursive Self-Improvement of Agent Harnesses", Jiakang Yu et al. (Southern University of Science and Technology, Jianghan University, Shanghai University of Finance and Economics, Beihang University), arXiv 2612.15249v1, 9 Dec 2026. Code link and licence: not stated.

**Closest method here:** rrsi and metaharness (same goal: improve a harness). dream also tries to save real runs.

**Verdict:** skip the trained model; borrow one idea at most: rank several drafts before paying to test one. The results are promising, but repeated runs are not reported.

**Name clash: not related.** Our `rsi/domains/harnessworld/` is a different thing. It is a synthetic test world for our RRSI experiments: made-up tasks and a catalogue of edits with known true effects, so methods can be tested offline. The paper's HarnessWorld is an *improvement method*: a language model predicts the effect of real edits on real benchmarks. Neither cites the other, and ours was committed on 25 Sep 2026, before the paper.

## What it does

1. Run the current harness. A model summarises how the agent behaves.
2. A proposer drafts up to 4 edits.
3. A **world model** (a language model that predicts results) predicts the behaviour and score after each edit.
4. **Lookahead:** from each predicted state, the proposer drafts a follow-up edit, and the model predicts again, up to 4 steps (3 on ScienceWorld).
5. Each path gets a weighted average of predicted scores. Only the first edit of the best path is really tested.
6. Keep it if neither split gets worse and at least one improves.
7. Train the world model (a small LoRA adapter, i.e. a few added weights) on the observed result, kept or not.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | Prompts, tools, middleware, subagents, skills, permissions | rrsi, metaharness: harness files. solpi: one token-saving mechanism. dream: the search policy |
| Which edits get a real test | 1 of up to 4 per round, chosen by prediction | rrsi: all that pass screening (default 2). metaharness: every valid one (default 2). solpi: one per step |
| Prediction before a run | Learned, with lookahead | solpi ranks ideas by avoidable work in recorded runs. rrsi's proposer names the tasks it expects to help; this is checked later, not used to choose |
| Reuse of past runs | Trains the predictor | dream replays recorded search trees exactly, but cannot score an edit nobody ran |
| Keep rule | No drop on two splits, one strict gain | rrsi: noise floor and cost rule (`gates.py`). metaharness: none, Pareto frontier. solpi: score floor plus token saving |
| Noise | 2 rollouts per task; no noise band | rrsi: measured noise band |
| Held-out data | Read every round to accept edits | `holdout`/`ood` sealed; solpi uses `holdout` once per frozen candidate |
| Cost | Fewer task runs, extra GPU work for predictions and training | Task runs and proposal calls; no training |

## What is new or better in the paper

- It scores an **unseen** edit without running it. dream cannot.
- It values an edit for what it makes possible next, not only for its immediate gain.
- It trains on rejected edits too. rrsi keeps them only as text for the proposer.

## Where ours is stronger

- rrsi measures run-to-run noise and uses it in its keep rule. It also screens edits for leaked answers. The paper describes neither.
- Our sealed splits never affect rrsi or metaharness decisions, so the final check is cleaner.
- Our methods work with hosted models. The paper's needs a model whose weights you can train.

## Results

All four roles use Qwen3.8-27B; 10 rounds. "Full Evaluation" tests every candidate. It is the paper's own baseline, not Meta-Harness or RRSI.

| | HarnessWorld | Full Evaluation | Start |
|---|---|---|---|
| AppWorld overall (147 tasks) | 63.6% | 61.9% | 33.0% |
| AppWorld held-out (57) | 71.1% | 71.9% | 38.6% |
| ScienceWorld overall (180) | 49.5 | 48.6 | 38.0 |
| ScienceWorld held-out (60) | 45.1 | 46.9 | 34.5 |
| Task runs, AppWorld | 3,234 | 8,634 | |
| GPU hours, AppWorld | 90.7 | 162.6 | |

- ScienceWorld: 3,960 vs 10,440 task runs, and 48.1 vs 84.2 GPU hours.
- Unseen AppWorld test (168 tasks): 58.9% vs 34.8% at the start. Full Evaluation is not reported there.
- With a smaller model (Qwen3.5-9B) that test gave 18.2% vs 11.0%.
- Seeds, repeated runs and intervals: not stated.

## Weak points

**Stated by the authors:** they have not measured how often deeper lookahead changes the chosen edit, or whether that pays for its GPU cost.

**Our view of the paper:**
- The lead is small. On AppWorld, 63.6% vs 61.9% is about 5 of 294 rollouts. On held-out tasks it is behind on both benchmarks.
- The saving depends on when you stop. In Figure 3, Full Evaluation reached its final AppWorld score in round 5, at about 85 GPU hours; HarnessWorld reached its own in round 9, at about 82. The 44.2% saving includes five later rounds where Full Evaluation gained nothing.
- The predictor is weak: rank correlation 0.22, average error 8.39 points. It picked the best edit in 6 of 10 pools, against 5 for the untrained version. Training cut regret (points lost by a wrong pick) by only 0.33.
- Lookahead depths 2 to 5 gave 56.8, 61.9, 63.6 and 59.5%. The ups and downs could be noise.
- "Overall" mixes two splits that were both used to accept edits.

## What we could take from it

1. **Say in our docs that the names are unrelated (done with this report)**, in `docs/methods/rrsi/implementation.md` §4.
2. **Draft more, test fewer in rrsi (medium, only as an experiment).** Draft 4 candidates, let a model rank them using the edit history, test the top 1 or 2. This needs no training. Expect less than the paper: its version with past results in the prompt reached 50.0% overall, and its untrained one-step version 43.2%, against 61.9% for testing everything. With our default of 2 there is little to save.
3. **Not for metaharness.** Its proposer learns from the traces of every tested candidate, so skipping tests removes its main input.
4. **The trained world model (large, no).** It needs GPUs and open weights, and our package depends only on numpy.
