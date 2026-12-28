# Improving the Improver: evolved improvers can beat the first one, but gains do not build up

**Paper:** "Improving the Improver: Does Recursive Harness Improvement Emerge in Web Search Agents?", Yi Lu, Jinglan Yang, Yuyi Ao (equal contribution, Carnegie Mellon University), arXiv 2612.14010v2, 11 Dec 2026. Code link and licence: not stated.

**Closest method here:** metaharness for the fixed-improver version; dream for the idea of also changing the improver.

**Verdict:** Use as evidence, and borrow one habit: score every generation of an improver, not only the first and last. Too small to justify a new method.

## What it does

A **harness** is the prompts, tools and control code around a frozen model. An **executor** does web search tasks. A **creator** edits harnesses. Both use the same model.

1. Run the executor on 40 evolution tasks; collect traces and scores.
2. The creator edits the executor's harness. The new executor is run and scored.
3. The same creator then edits its own harness, which gives the next creator.
4. Repeat for 8 rounds. Every edit is kept, even a bad one, because the authors want to see whether the creator can recover.
5. Afterwards, test each saved creator (C0 to C8). Each makes one edit to the same reference executor, using 40 adaptation tasks. The result is scored on those and on 40 unseen test tasks.

The authors call the hoped-for effect Recursive Harness Improvement (RHI): each generation is a better improver than the one before.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | Executor harness and creator harness | The artifact. dream also rewrites its search policy (`rsi/dream/loop.py`) |
| Who proposes | A creator that edits itself | Fixed instructions: `SKILL_TEXT` in `rsi/metaharness/proposer.py`, `SYSTEM_TMPL` in `rsi/rrsi/propose.py` |
| Keep rule | None; regressions stay | Gates in most methods. metaharness also keeps all valid candidates, but reports the best |
| Noise | No intervals or repeat runs reported | Noise bands (`rsi/core/stats.py`); paired 95% intervals in `transfer_report` |
| Held-out data | Separate evolution, adaptation and test tasks | Sealed `holdout`, `ood`, `test` (`rsi/core/tasks.py`) |
| Feedback | Traces, all metrics, past edits | Similar in metaharness; rrsi adds an edit scoreboard (`rsi/rrsi/attribution.py`) |
| Cheating check | A model reads the run and the harness; cheating gets the worst score | `LeakageCritic` reads the edit's diff, not the run (`rsi/core/critic.py`) |
| Test of the improver | One edit per creator on one fixed reference | None in general |

**Do our improvers change?** dream's policy does; the prompt that rewrites it does not. skillopt's optimizer notes and harness2's library change what the improver reads, not its instructions. evomap's genes go to the task solver. The rest use fixed proposers. Details: the 2612.06167 report.

**Can we see "improvement at improving"?** We have no tool that scores successive improvers on one fixed target. dream records a replay score for every policy version, but the recorded searches grow each round, so those scores do not form a clean curve.

## What is new or better in the paper

- It scores all nine creators, so it can see gains that appear and then vanish.
- It tests creators on unseen tasks and on other benchmarks.
- It tests a middle option: evolve the creator for 4 rounds, then freeze it.
- It describes good creators: small harnesses, diagnostic tools, and a measured record of each edit.

## Where ours is stronger

- Most of our methods can reject an edit. Here bad edits stay.
- `transfer_report` gives paired intervals and lists broken tasks. The paper gives single averages.
- rrsi already has much of what the paper praises: measured edit history, predictions checked per edit, and a prune list (`rsi/rrsi/history.py`).

## Results

Models: DeepSeek-V4.1-Flash on all three benchmarks; GPT-6 Luna and Claude Haiku 5.5 on BrowseComp-Plus only. With 40 test tasks, one task is worth 0.025 accuracy.

**Creators: change against the reference executor, test tasks**

| Run | C0 | Best later creator | C8 |
|---|---|---|---|
| BrowseComp-Plus accuracy, DeepSeek | −0.050 | +0.075 (C1, C3, C8) | +0.075 |
| BrowseComp-Plus accuracy, GPT-6 Luna | +0.025 | +0.100 (C7) | +0.050 |
| BrowseComp-Plus accuracy, Haiku 5.5 | +0.225 | +0.225 (C8) | +0.225 |
| WideSearch Item-F1, DeepSeek | −0.023 | +0.014 (C8) | +0.014 |
| DeepSearchQA F1, DeepSeek | +0.041 | +0.040 (C2) | +0.022 |

No run shows a steady climb. Transfer to other benchmarks was limited.

**Final executors, test tasks, DeepSeek**

| Setting | BrowseComp-Plus accuracy | Recall | Searches | WideSearch Item-F1 |
|---|---|---|---|---|
| No changes | 90.0% | 83.8% | 65.1 | 0.663 |
| Fixed creator | 95.0% | 82.3% | 21.4 | 0.646 |
| Creator frozen after round 4 | 97.5% | 92.2% | 14.8 | 0.685 |
| Creator evolves throughout | 92.5% | 92.0% | 16.4 | 0.726 |

Evolving the creator helped recall. Full evolution had lower accuracy than a fixed creator on BrowseComp-Plus, by one task in 40. The authors conclude that RHI did not emerge.

## Weak points

**Stated by the authors:** creators judge edits only within a round, so they miss side effects that build up. Accuracy gains are small (within three of 40 tasks). Cost forced a sample of 120 tasks per benchmark.

**Our view of the paper:**
- With no repeats or intervals, a jump between two creators may be luck. "No steady climb" is safe to say; "this creator is better" is not.
- Each creator is tested with one edit on one reference executor.
- "Frozen" and "full" share the same path up to round 5 (Figure 2), so their gap comes from three rounds, with no repeats reported.
- On its own evolution tasks, the fully evolved executor ends below the unchanged one in accuracy (about 0.78 against 0.88, read from Figure 2).
- DeepSeek-V4.1-Flash is the model judge everywhere, including for its own runs.

## What we could take from it

1. **Per-generation curve for dream (small, worth it).** In the editor-swap script proposed for 2612.06167, test every deployed policy, not just the last. Policies are already saved under `history/`.
2. **A "stop dreaming after round t" option (small, wait).** One field in `rsi/dream/loop.py`. Only if that curve goes flat.
3. **A cheating check that reads runs (medium, worth considering).** Extend `rsi/core/critic.py` to read traces of kept candidates. It helps most in metaharness, whose leak screen is off by default.
4. **Self-editing creators: skip for now.** The evidence does not show a dependable gain.
