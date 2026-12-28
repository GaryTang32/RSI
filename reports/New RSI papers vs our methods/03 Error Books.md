# Error Books: after a change is tested, repair what it broke before deciding to keep it

**Paper:** "Better at Tasks, Better at Self-Improvement? Controlling Collateral Regressions in Recursive Self-Improvement via Error Books", Yizhuo Li et al. (Harbin Institute of Technology, its Beijing Research Institute, Tencent), arXiv 2612.16674v1, 10 Dec 2026. Code: https://github.com/zampttt/rsi-recursion-audit. That link returned "not found" on 28 Dec 2026, so we could not see the code or its licence.

**Closest method here:** rrsi, plus the shared report in `rsi/core/regression.py`, which already computes this paper's Eq. 1-3.

**Verdict:** borrow one idea: one repair call after evaluation, driven by loss statistics. Skip the meta-level for now.

## What it does

1. Run the current agent (the parent) 2 or 3 times per task. Test the candidate.
2. Split the score change into **gain** (newly solved) and **loss** (newly broken).
3. Measure **self-noise**: the loss the unchanged parent shows against its own reruns. **Excess loss** = loss minus self-noise.
4. If the candidate is infeasible or excess loss is above zero, build an **Error Book**: these numbers, a per-class table, up to 6 broken examples and up to 3 fixed ones.
5. One model call repairs the candidate. The repair is evaluated and checked, then a gate decides.

EB-Task applies this to a task agent. EB-Meta applies it to the program that improves agents.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| What changes | Task-agent code; in EB-Meta, the improver's code | rrsi: harness files. Only dream changes part of the improver (its search policy) |
| Proposal | Draft, then one repair after evaluation | rrsi repairs only before evaluation (critic objections). solpi can revise after a failed gate, up to 4 steps |
| Keep rule | Loss at most self-noise + 5 pp, then t > 1.0 or a clean low-loss step | rrsi (`gates.py`): score floor and token-cost rule on averages; no loss term |
| Noise | Reruns of the parent, per task | rrsi: one noise band on the mean score |
| Broken tasks | Drive the repair and the gate | rrsi lists "unpredicted regressions" for the next proposal, with no noise correction. |
| Held-out data | Separate blind splits | `holdout`/`ood` are sealed from the loop |
| Cost | One extra call and evaluation per repair; tokens and dollars not stated | rrsi: 2 candidates x all evolve tasks x 2 trials per round |

**We have (report only):** gain, loss and net (Eq. 1), self-noise (Eq. 2), excess loss (Eq. 3). The interval, the `regressed` flag and the family list are ours.

**We do not have:** the flip rate, the Error Book prompt, the repair call and its check (gain may drop at most 3 pp), the loss gate, protection against drift from the seed, or any of EB-Meta.

## What is new or better in the paper

- It uses losses to fix a good but harmful change. Rejection alone stalled in their test.
- Statistics may be enough: repair without examples scored 71.0%, with examples 68.7%. The authors link this to one shared bias in that task (accepting too much).

## Where ours is stronger

- rrsi screens each diff for leaked answers. The paper describes such a check (banned domain words) only for EB-Meta.
- rrsi charges for extra tokens. The paper's gate has no cost term.
- Our report gives an interval for excess loss; the paper compares a point value with zero.

## Results

Models: gpt-6.1-sol improves, gpt-6-luna does the tasks. P-values are one-sided. The IMO and Peer Review comparisons have no confidence intervals.
- **Audit of HyperAgents**, an earlier self-improving agent (100 tasks, 5 runs per cell): the evolved improver beat the original by 5.6 pp (95% CI 2.4 to 8.8, p=0.0159). Both ended below the 62.7% start.
- **IMO grading** (156 tasks, 10 paired runs): 63.9% vs 60.3% for greedy selection, 8 wins, 2 ties, 0 losses (p=0.0039).
- **Peer Review** (200 papers, 10 runs): loss 8.3% vs 12.3% (p=0.0039). Accuracy 77.0% vs 75.3% is **not significant** (p=0.1211).
- **Repair alone** (40 candidates): +2.3 pp accuracy (95% CI 0.6 to 4.0); loss fell from 27.5% to 6.8%. Only 46.7% of the gain was kept.
- **EB-Meta** (one 3-generation run per arm): excess loss 0.6 vs 5.9 pp on 4 unseen Peer Review agents.

## Weak points

**Stated by the authors:** it needs checkable answers; two domains, one model pair, three meta generations; 7 of 9 repairs in one generation broke the output format and were redone.

**Our view of the paper:**
- The pre-registered controller, "EB-Task (init)", did not beat greedy on average: 58.9 vs 58.9 and 61.0 vs 61.7. The headline uses a later refinement; only two of its runs were new blind tests.
- EB-Meta did not improve the 4 unseen Peer Review agents: net -0.8 pp. Greedy meta-search did better there on accuracy (72.3% vs 71.8%) and excess loss (-0.3 vs +0.6 pp).
- Its IMO transfer (+3.4 pp on 3 agents) includes +5.3 pp on an agent it did not modify, which is noise. The paper's corrected figure is +1.7 pp, against +1.4 for the original improver.
- The 40 repair candidates were chosen for high gain and high loss, so ordinary ones may benefit less.

## What we could take from it

1. **A weakness we share with the paper: masking (documented; a fix is small to medium).** Fixing noisy tasks lowers excess loss, so it can hide breakage. In our check, 4 of 20 solid tasks broke and were flagged. Adding 20 noisy tasks that the candidate fixed gave excess loss -0.15 and no flag. This comes from the paper's Eq. 3. `broke` still lists the 4 tasks. A second flag that looks only at tasks the original always solved would catch it.
2. **Doc corrections (done with this report).** Our docs described `loss` as a share of the original's successes; it is an average over all tasks. They also used the name "Error Book" for Eq. 1-3; in the paper it is the repair prompt built from them.
3. **Repair option in rrsi (medium, worth a trial).** When a candidate has both gain and excess loss, make one repair call with the numbers and family table, not task text. Rerun the leakage critic, re-evaluate, then use the existing gate. Off by default; compare at equal rollouts.
4. **EB-Meta (large, not now).** The evidence is one run and 7 unseen agents.
