# Harness²

Recursive agent harnessing for an open world (Xu et al., arXiv 2610.14224; code `google-research/harness2`): every task
of a stream is solved by refining the agent harness with Propose–Probe–Compose, guided by contrasts between executions,
with no grader, labels or validation feedback; an anonymised selector picks the deliverable, and an experience library
carries lessons to later tasks.

1. [paper-spec.md](paper-spec.md): the reimplementation spec, every detail tagged with its paper or code source.
2. [implementation.md](implementation.md): module map, API, deviations and limitations of `rsi/harness2`.
3. Experiments: `experiments/harness2/compare_sim.py` (offline) and `compare_live.py` + `merge_live.py` (Claude Haiku);
   results on the [data branch](https://github.com/GaryTang32/RSI/tree/data/results/harness2).

There is no claims audit yet; the skill reference `.claude/skills/rsi-improve/methods/harness2.md` is quote-checked in
`docs/skill-claims/ledger/harness2.jsonl`.

## Independent retest: Recurva (Dec 2026)

[Xu et al., arXiv 2612.29132v2](https://arxiv.org/abs/2612.29132) rebuilt Harness² on their own runtime,
[Recurva](https://github.com/LARK-AI-Lab/Recurva), with k = 1. We read the paper; we did not rerun it.

| Benchmark | Original | Harness² | Change (95% interval) |
|---|---|---|---|
| CyberGym level 1, vulnerabilities reproduced | 28.47% | 42.87% | **+14.40** [+12.21, +16.59] |
| Harvey LAB, macro partial score | 87.99% | 89.03% | +1.04 [-1.08, +3.98] |

- **It works where tasks give objective feedback while they run.** On CyberGym, 269 tasks went from failing to solved
  and 52 went the other way, about five to one.
- **It added almost nothing where they do not.** On Harvey LAB the gain came from two tasks that previously delivered
  nothing. On the 97 tasks both delivered, the score fell from 90.71% to 90.00%. Over all 100 tasks, those passing
  every check fell from 13% to 8% (-5.00 [-11.00, +1.00]).
- **The final pick leaves gains behind.** On 11.55% of CyberGym tasks the submitted answer failed while another
  candidate had solved it; a perfect pick would have reached 54.41%.

**Which lessons to keep.** They also compared keeping every lesson with keeping only those that beat the original on
held-out tasks (WorkBuddy Bench Office, 20 tasks, one run per setting). Mean test reward was 0.639 for the original,
0.675 keeping all and 0.684 keeping the winners; the last two do not differ clearly ([-0.042, +0.061]), and the
intervals against the original also include zero. Of the 11 lessons
the stricter rule kept, 7 had gains within one standard deviation of measurement noise. A "better than zero" rule
therefore keeps luck. A stricter filter cannot repair weak edits, though: their edits gained +0.022 on the task they came
from and -0.000 on held-out ones. If you do filter by score, require a gain larger than the noise band, as the `MinGain` gate in
[`rsi/core/gates.py`](../../../rsi/core/gates.py) does.
