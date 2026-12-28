# How ten new RSI papers differ from the nine methods in this repo

28 December 2026. There is one report per paper; this page is the summary.

## The short answer

- **None of the ten papers makes one of our nine methods obsolete, and none is ready to become method 10.** Meta^n is the closest candidate, but it needs one cheap test first.
- **The biggest difference is what may change.** Several new papers let the *improver* (the part that proposes changes) rewrite itself. Our improvers mostly stay fixed. Dream rewrites its search policy, and SkillOpt rewrites notes for its optimizer; the other seven use fixed instructions.
- **That difference has not paid off reliably yet.** The two papers that test it directly found that agents get better at tasks, but not dependably better at improving.
- **Our main strength is careful testing.** Most of these papers have no noise band, and several choose and score on the same data. Our sealed splits and noise-aware keep rules are stricter.
- **Our main gap is measurement around the loop.** We do not report when a search pays for itself, cannot say whether an improver got better, and usually discard a good change that breaks something instead of repairing it (SoL-Pi can revise).

## The ten papers at a glance

"Evidence" is our judgement of how far the paper's own results can be trusted.

| Report | Closest method here | How ours differs | Special in the paper | Evidence | Verdict |
|---|---|---|---|---|---|
| [01 Token efficiency](01%20Token%20efficiency%20of%20RSI.md) | SoL-Pi, RRSI, GEPA | RRSI aims for score with a cost limit; they pick the cheapest version that keeps quality | Shows how many tasks it takes to repay the search | Good: five benchmarks, intervals; only two runs | Borrow the break-even figure |
| [02 Recurva](02%20Recurva.md) | Harness², shared core | We run one loop; they nest loops, with a budget for the whole tree | Large outside check of Harness² (1,507 tasks) | Good for the retest; none that nesting helps | Use as evidence |
| [03 Error Books](03%20Error%20Books.md) | RRSI, regression check | We list broken tasks; they repair the change, then decide | Keeps a useful change by fixing what it broke | Mixed: repair works, the wider claims are weak | Borrow the repair step |
| [04 HarnessWorld](04%20HarnessWorld.md) | RRSI, Meta-Harness | We test every candidate that passes screening; they predict and test one | Scores a change without running it | Weak: no repeats or intervals | Skip the trained model |
| [05 Waiting for Gödel](05%20Waiting%20for%20Godel.md) | Dream | We have no general test of an improver | "Editor swap": two improvers edit the same target | Fair: wide coverage, small effects | Borrow the test |
| [06 Improving the Improver](06%20Improving%20the%20Improver.md) | Meta-Harness, Dream | We can reject bad edits; they keep all, on purpose | Scores every generation of the improver | Weak: 40 test tasks, no repeats | Use as evidence |
| [07 BOXBOX](07%20BOXBOX.md) | autoresearch | Our agent's own tools never change during a run | Repairs its own harness in the middle of a four-hour task | Fair: 50 tasks, three runs | Borrow alternating comparisons |
| [08 Multi-Agent Self-Supervision](08%20Multi-Agent%20Self-Supervision.md) | Harness², EvoMap | They train the model's weights; we never do | One model learns to work as a team, with no labels | Mixed: some gains are within noise | Skip the training |
| [09 Meta^n](09%20Meta%5En.md) | Meta-Harness | We edit the harness; they add layers on top and leave the solver alone | A bad layer can be undone by a later one | Mixed: may partly be more tries | Test first, then decide |
| [10 Hyperagents](10%20Hyperagents.md) | Meta-Harness, Dream | Our proposer's instructions are fixed; theirs can be rewritten | The improver is part of what is improved | Fair: five runs, few tasks | Borrow the improver test; do not copy code |

## What to add, in order

1. **Break-even and token-saving interval in `transfer_report`.** Small. It answers "is this run worth paying for?" In paper 01, RRSI on ALFWorld needed about 80,000 tasks to repay its search; AFlow on HotpotQA needed about 900.
2. **Alternating comparison for autoresearch.** Small to medium. Run the old and new versions in turns, so a slower or faster machine cannot look like a gain. From paper 07.
3. **Test our own improvers.** Small scripts, but model runs cost money. Swap Dream's first and last policies on the same starting points, and run SkillOpt with its notes on and off. From papers 05 and 10. Do this before claiming that any of our improvers gets better.
4. **One repair attempt in RRSI**, off by default. Medium. When a change helps but breaks tasks, try to fix it before rejecting it. From paper 03.
5. **Score every candidate after a Harness² run.** Small. It shows how much the final pick loses: in paper 02, 42.87% against a possible 54.41%.
6. **A "layers only" mode in Meta-Harness**, compared with best-of-N at equal tokens. Small to medium. If layering wins, port Meta^n as method 10; if not, skip it.

**Not worth it now:** the trained predictor of paper 04 (needs GPUs), the weight training of paper 08, the nested runtime of paper 02, and self-editing agents as in paper 10 (costly, and our sandbox is not built for security).

## Three lessons across the papers

- **Give the simple baseline the same information and budget.** Paper 05 re-ran the main Hyperagents comparison. One extra sentence in the fixed improver's prompt narrowed the gap a lot, and a fuller prompt closed it. In paper 02 the original harness made one attempt per task and Harness² made four.
- **Small gains are often noise.** In paper 02, 7 of 11 accepted lessons were within measurement noise. In paper 01, one policy that changed nothing still moved by 8.33 points.
- **A filter cannot rescue weak ideas.** In paper 02 a stricter keep rule gave no clear gain, because the edits themselves did not carry over to new tasks.

## How this was checked

- Every paper was read in full, appendices included, by an AI reader working from the PDF text. We did not run any paper's code.
- Each number is backed by a quote that a script matched against the paper's text. The quotes are in `research_notes/New RSI papers vs our methods/`. Numbers read from charts are marked in the reports; we checked the main ones by eye.
- Statements about our methods were checked against the code in `rsi/`.
- Scores from different papers use different models and tasks. Do not compare them with each other or with ours.
- Sizes (small, medium, large) are estimates.
