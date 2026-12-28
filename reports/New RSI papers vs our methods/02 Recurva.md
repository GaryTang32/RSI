# Recurva: a runtime that makes "improving the improver" explicit, plus a useful independent rebuild of Harness²

**Paper:** "Explicit Recursive Self-Improvement via Nested Loops", Yilong Xu et al. (LARK at HKUST(GZ), Ant International, University of Cambridge and others), arXiv 2612.29132v2, 19 Dec 2026. Code: github.com/LARK-AI-Lab/Recurva, public, Apache-2.0 (from the repository; the paper does not state a licence).

**Closest method here:** `harness2` (they rebuild it). As infrastructure: the shared core (`rsi/core`) and `rsi.improve`.

**Verdict:** Use as evidence for when `harness2` helps, and borrow its per-candidate reporting. Do not adopt the nested runtime now: the paper does not show that nesting itself improves results.

## What it does

Recurva is a framework, not a new improvement method.

1. A **loop layer** is one complete improvement loop: what may change, a method, evaluators and a budget.
2. An **outer layer** changes how the inner loop improves things. It tests each change by running the inner loop.
3. Feedback has two channels. **X** is what the method may read. **Y** is held-out scores: hidden from the method, used by the runtime to decide what to keep.
4. A **nesting policy** says what the outer layer may change, see and spend.
5. Budgets add up from inner to outer runs. Every step is logged; finished inner runs are reused after a crash.

They then rebuild Harness² as two layers (one task; the library of lessons across tasks), with k = 1: one base run, two edited harnesses, one merged harness whose output is submitted.

## How our methods differ

| Aspect | The paper | Ours |
|---|---|---|
| Levels of improvement | any depth; the outer loop runs the inner loop | `rsi.improve` runs one method. `dream` is nearest: it improves a search policy, scored by replaying past searches |
| Who uses held-out scores | the runtime, to keep candidates; the method never sees them | sealed splits raise an error in the loop; most methods keep on `evolve` or `val` (`rsi/core/tasks.py`) |
| Budget | per layer, added up across nested runs; hard, warning or observe-only | one flat `Budget` per run (`rsi/core/run.py`); not all methods stop on dollars |
| Recovery | event log; finished child runs reused | cached model replies; `harness2` itself has no resume |
| Harness² keep rule, k = 1 | merged harness always submitted | same (`rsi/harness2/loop.py`) |
| Harness² lessons | P1 keeps all; P2 keeps those that beat the base on held-out tasks | kept only if the reflector gives a cue, lesson and evidence; never a score (`rsi/harness2/library.py`) |
| Noise | P2 needs gain > 0 | `MinGain` needs gain > noise band; `harness2` does not use it |

## What is new or better in the paper

- **A clear test for "recursive".** Change only the improver, keep start, tasks and budget equal, then compare.
- **Rules between layers**: what an outer loop may read, and one budget for the whole tree.
- **A large outside check of Harness²**: 1,507 CyberGym tasks.
- **Diagnosis, not only scores**: they score all four candidates per task, results by position in the stream, and whether the library is read.

## Where ours is stronger

- **Noise-aware keep rules exist already** (`MinGain`, `NoiseFloor` in `rsi/core/gates.py`). The paper's P2 threshold of zero sat inside the noise.
- **An equal-cost baseline**: `best_of_n` (`rsi/harness2/baselines.py`) gives the original harness the same number of runs.
- **A stricter guard**: in our `harness2`, calling the grader inside the loop raises an error.

## Results

Solver: DeepSeek-V4.1-Flash. No repeated runs are mentioned for these two benchmarks; intervals are bootstraps over tasks.

| Benchmark (tasks) | Original | Harness² | Change, points |
|---|---|---|---|
| CyberGym, solved (1,507) | 28.47% | 42.87% | +14.40 [+12.21, +16.59] |
| Harvey LAB, partial score (100) | 87.99% | 89.03% | +1.04 [-1.08, +3.98] |
| Harvey LAB, all checks passed (100) | 13.00% | 8.00% | -5.00 [-11.00, +1.00] |

- **Editing did most of the work.** On CyberGym the base run solved 29.53%, the two edited harnesses 40.35% and 40.94%, the merged one 42.87%.
- **The final pick loses gains.** On 11.55% of tasks the merged harness failed but another candidate succeeded. A perfect pick would reach 54.41%.
- **The library was not read** by the solver on Harvey LAB: 0 verified reads in 252 runs.
- **Lesson filter** (WorkBuddy Bench Office, 20 test tasks): original 0.639, keep all 0.675, keep winners 0.684. The difference between the last two is [-0.042, +0.061]; intervals against the original also include zero. Of 11 lessons kept, 7 were within one standard deviation of noise.
- **Edits did not carry over**: in the P2 run the mean gain was +0.022 on the task itself and -0.000 on held-out tasks.

## Weak points

**Stated by the authors:** their adapter, sandbox and verifier may differ from the original Harness²; on WorkBuddy one run per setting; the filter cannot fix edits that do not generalise.

**Our view of the paper:**
- The paper says all arms had identical budgets, but the base makes one attempt per task and Harness² makes four, plus editing. Part of the +14.40 could be extra tries. Token and dollar costs are not reported.
- Only two layers are tested, and no result shows a better improver from nesting. The one outer-layer change gave no clear gain.
- Y selects candidates, so it is a selection set. A third, untouched test set is still needed (their WorkBuddy study has one).

## What we could take from it

1. **Score every candidate after the run.** `posthoc_report` (`rsi/harness2/api.py`) grades only the base and the submitted output, but all four runs are stored. Add per-candidate scores, the perfect-pick score and results by stream position. Small. Worth it.
2. **Use objective task signals in the final pick**, such as "the program crashed". At k = 1 we also submit the merged output unchecked. Needs an optional domain hook in `rsi/harness2/loop.py`, off by default. Medium. Worth it only for tasks with such a signal.
3. **Nested runs with a shared budget** in `rsi/core`. Large. Not worth it until we have a case where tuning a method's settings by running it pays off.
