# Waiting for Gödel: self-edited agents get better at tasks, but not reliably better at improving

**Paper:** "Waiting for Gödel: Do Self-Improving Agents Improve at Improving?", Anja Surina et al. (Inherent Laboratories, EPFL), arXiv 2612.06167v1, 3 Dec 2026. Code link and licence for the authors' own work: not stated.

**Closest method here:** dream. It is the only one of our nine that rewrites code steering its own search.

**Verdict:** Borrow one idea, the "editor swap" test, and use the results as evidence. Do not build a self-editing proposer because of it.

## What it does

An agent is a frozen model plus a **harness** (the code, prompts and tools that run it). The harness has two roles: a task agent solves tasks, and a meta agent (the **editor**) changes a harness.

1. Pick a parent from an archive, favouring high reward, high editor advantage and few children.
2. The parent edits a copy of itself. This makes the child.
3. The child edits a fresh copy of the same parent. **Editor advantage** = score after the child's edit minus score after the parent's own edit. The target is the same, so the difference comes from the editor.
4. Archive the child with both numbers.
5. After the run, compare one evolved editor with the initial editor on 3 shared targets, 3 independent edits each.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | The whole harness, editor included; grading and parent selection are protected | The artifact. Only dream rewrites improver code: its search policy (`rsi/dream/loop.py`) |
| Who proposes | The agent being evolved | A separate proposer with fixed instructions, e.g. `rsi/rrsi/propose.py` |
| Keep rule | Archive; sample parents by rank | Mostly gates. dream deploys the policy with the best replay score |
| Noise | 3 edits × 3 targets, ±1 standard error; one swap per child during search | Optional noise bands (`rsi/core/gates.py`); 95% paired intervals in `transfer_report` |
| Held-out data | Validation mean guides parent choice and is also the reported score | `holdout`, `ood`, `test` are sealed from the loop's evaluator (`rsi/core/tasks.py`) |
| Test of the improver | Editor swap on shared targets | No general tool. Partial checks for dream and harness2 |
| Cost | 6 h per edit, no token or cost limit; money not stated | dream tests policies by replay: no agent or grader calls, but writing them costs model calls |

**Does any of our methods change its own improver?**

- **dream: yes, one level.** It rewrites the policy that decides which attempts to extend. The developer prompt that writes policies stays fixed.
- **skillopt: notes only.** From epoch 2 it rewrites "meta skill" notes, which are added to later optimizer prompts. No gate checks them. The slow-update text is different: it goes into the shipped skill, so it changes the target.
- **harness2: context only.** Later editors read the experience library; their instructions stay fixed.
- **evomap: mostly no.** Genes (short strategy cards) go to the task solver. Gene selection adapts, but the gene writer's instructions are fixed.
- **rrsi, gepa, metaharness, solpi, autoresearch: no.** History grows; the proposer's instructions do not change. autoresearch's `program.md` is human-owned.

**Can we measure it?** Not in general: `transfer_report` compares artifacts, not improvers. For dream, experiment E3 compares evolving with fixed policies, and E9 scores chosen policies on 20 fresh simulated worlds. harness2 has a `library=False` control.

## What is new or better in the paper

- It separates "better editor" from "easier target". A rising score alone cannot, because each self-edit changes both.
- It also selects for editing ability during the search, so the weak result is more telling.
- It retests an earlier positive claim (Hyperagents, another self-editing system) and finds that a weak starting prompt explains much of it.

## Where ours is stronger

- Sealed splits are separate from the data that guides the loop.
- Our dream audit already ran the "strong baseline" check. On synthetic worlds dream beat the default fixed grid by +0.053 [+0.040, +0.067], but a fixed grid tuned in hindsight tied it. This used mock agents.

## Results

Five editor models, three benchmarks: Polyglot (112 validation tasks), Terminal-Bench 2.0 (45), ARC-AGI-3 community games (126). Claude editors were paired with GLM-5.3-Flash as task agent.

- **Tasks:** every model produced agents that beat its initial agent on validation.
- **Editing:** evolved minus initial editor ranged from −0.047 (Kimi-K3, Terminal-Bench) to +0.057 (GLM-5.3-Flash, Terminal-Bench). It was positive in 12 of 15 cases (figure labels; our count). The authors say the gains are "not uniformly distinguishable from zero".
- **Tokens:** evolved editors wrote fewer tokens per edit on average in 13 of 15 cases (our reading of Figure 5).
- **Hyperagents retest, 5 runs, medians, 95% intervals:** with the original prompt, self-editing won clearly. One added sentence giving the path to past results substantially narrowed the gap. A fuller prompt closed it.

## Weak points

**Stated by the authors:** weights, parent selection and evaluation tasks are fixed, so broader self-editing might do better. Results depend on the starting harness. One advantage would not prove a lasting loop.

**Our view of the paper:**
- Error bars are only ±1 standard error (roughly 68%); no significance test is given.
- Validation data picks parents and the evolved editor, then also scores the final comparison.
- The number of independent evolution runs per model and benchmark is not stated; one tree is shown for each.
- On Terminal-Bench one task is worth about 0.022, so a +0.012 advantage is under one task.

## What we could take from it

1. **Editor swap for dream (small, worth it).** Run the initial and final policies from the same starting programs, several seeds each. `run(..., initial_policy=...)` with `Config(dream=False, rounds=1)` already allows this; we checked that it runs offline. It needs a script in `experiments/dream-rsi/`.
2. **Test skillopt's notes (small, worth it).** Compare `meta_skill=True` with `False`. No experiment or test here does so.
3. **A general `improver_report` in `rsi/core` (medium, later).** Fixed targets, several improvers, repeated edits, paired intervals. Only if step 1 or 2 shows a signal.
4. **A rule for our docs (small):** before crediting an evolved improver, give the fixed one the same information.
