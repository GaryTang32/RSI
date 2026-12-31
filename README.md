<h1 align="center">RSI</h1>

<p align="center"><b>Recursive self-improvement in one skill.<br>
Point Claude at your prompt, agent, skill file or training script, and keep only the changes that prove themselves.</b></p>

<p align="center">Nine RSI methods from recent papers and repos (GEPA, RRSI, SkillOpt, autoresearch and five more) behind one
command, <code>/rsi-improve</code>. Prototype an idea in minutes, measure it honestly on tasks the loop never saw, and
ship only what beats the noise.</p>

<p align="center">
  <a href="https://github.com/GaryTang32/RSI/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/GaryTang32/RSI/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="python" src="https://img.shields.io/badge/python-3.11%2B-3776ab">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-2e7d4f">
  <a href="docs/reports/claims-summary.md"><img alt="paper claims audited" src="https://img.shields.io/badge/paper%20claims%20audited-475-b8860b"></a>
  <a href="docs/skill-claims/README.md"><img alt="skill claims verified" src="https://img.shields.io/badge/skill%20claims%20verified-2%2C442-2f5d8a"></a>
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#adopt-rsi-step-by-step">Adopt</a> ·
  <a href="#results-at-a-glance">Results</a> ·
  <a href="#choose-a-method">Methods</a> ·
  <a href="#5-how-to-use">How to use</a> ·
  <a href="https://garytang32.github.io/RSI/">Docs</a> ·
  <a href="demo/gallery.html">66 charts</a>
</p>

<p align="center"><img src="demo/figures/seed_vs_final.png" alt="Seed vs improved harness on four AgentQA runs with Claude Haiku, re-scored on sealed tasks with fresh trials" width="720"></p>

## Quick start

From idea to evidence in one session: one skill picks the method, runs it with a spend cap and reports the result on
sealed held-out tasks.

1. In Claude Code, add the skill: `/plugin install rsi --marketplace GaryTang32/RSI`
2. Ask in your own words: *"Self-improve the prompts in `prompts/` against the labelled examples in `data/eval.csv`."*
3. Answer a few setup questions (model, spend limit). Claude measures the noise, picks a method, runs it, and reports
   the result on held-out tasks, including "no change beat the noise; your original is kept" when that is the truth.

No Claude Code? Try the loop offline in about 10 seconds, no API key:

```bash
pip install "rsi @ git+https://github.com/GaryTang32/RSI"
rsi improve --method rrsi --problem agentqa --llm sim --out runs/demo   # ~10 s, simulated model
```

## Adopt RSI: step by step

Three ways in. Most people need only the first.

**A. Install the skill and use it on your project (recommended)**

1. **Check the prerequisites.** Python 3.11+, Claude Code, and a model for live runs: the `claude` CLI logged in (uses
   your Claude plan) or `ANTHROPIC_API_KEY` (billed per token). See [Prerequisites](#4-prerequisites).
2. **Install the package** where your project's Python lives:
   `pip install "rsi @ git+https://github.com/GaryTang32/RSI"`.
3. **Add the skill** in Claude Code: `/plugin marketplace add GaryTang32/RSI`, then `/plugin install rsi@rsi`. The
   skill is `/rsi:rsi-improve`.
4. **Check the wiring offline** (about 10 s, no key, simulated model):
   `rsi improve --method rrsi --problem agentqa --llm sim --out runs/check`, then `rsi inspect runs/check`.
5. **Prepare your problem**, the only real work:
   - **the artifact**: the files the loop may change (`prompts/`, `agent/`, a skill file, `train.py`); everything
     else stays frozen;
   - **the tasks**: about 20 practice examples plus held-out examples the loop never sees (a labelled CSV is enough
     for prompts);
   - **the grader**: a check outside the artifact, deterministic if possible (exact match, unit tests, a printed
     metric).
6. **Ask for it** in Claude Code, in that project: *"Self-improve the prompts in `prompts/` against the labelled
   examples in `data/eval.csv`. Keep spend under $2."* Claude asks for the model, spend limit and output folder, then
   measures the noise, picks a method, runs it and reports on the held-out tasks.
7. **Start small.** Do a $2 smoke run first, then a real budget. An interrupted run resumes from the cache for free.
8. **Read the result** in `runs/<name>/`: `transfer.json` (before vs after on held-out tasks, with a 95% interval),
   `best_artifact/` (diff it against your files) and `TRACE.md` (every proposal and why it was kept or rejected).
   Adopt a change only if it beats the noise on held-out tasks and its edits are generic (no copied answers or task
   ids). "Nothing beat the noise, original kept" is a valid outcome.

Details: [Install the skill](#3-install-the-skill) and [How to use](#5-how-to-use).

**B. Vendor it into your own (private) repository.** Copy `.claude/skills/rsi-improve/`, `rsi/`, `pyproject.toml`
and `LICENSE` into your repository, optionally trim `rsi/domains/`, point `pyproject.toml` and the skill's install
step at your copy, then `pip install -e ".[science]"` and run the offline check above. Exact commands:
[Adopt it in your own project](#6-adopt-it-in-your-own-project).

**C. Use it from Python, without the skill.** Wrap your problem as a `Domain` with `execute` (run the artifact on one
task) and `grade` (score plus feedback text), then call `rsi.improve(...)`. See
[Bring your own problem](#bring-your-own-problem) and the templates in `experiments/*/example_new_problem.py`.

Not sure which method fits? A prompt or a single skill file usually suits GEPA or SkillOpt, an agent harness RRSI or
Meta-Harness, a training script with a metric autoresearch, and a task with no grader Harness². `rsi methods` lists
all nine; see [Choose a method](#choose-a-method).

## Results at a glance

Live runs with Claude Haiku as agent and proposer, scored on sealed tasks the loop never saw
([details](#results-with-a-real-model)):

| Your artifact | Method | Before → after, held-out | Cost |
|---|---|---|---:|
| Agent harness (AgentQA) | RRSI | 0.50 → **0.94** | $2.76 |
| Agent harness (AgentQA) | Meta-Harness | 0.31 → **0.75** | $1.71 |
| Training script (tinylm, val_bpb ↓) | autoresearch | 2.905 → **2.682** | $0.70 |
| Harness, no grader at all | Harness² (k = 3) | 0.50 → **0.95** | $13.83 |
| Skill / prompt file (support-ticket routing) | SkillOpt, 3 seeds | 0.846 → **0.991** | ~$1.20 per run |
| Skill / prompt file (support-ticket routing) | GEPA, 3 seeds | 0.846 → **0.991** | ~$0.80 per run |

Small task sets (6-39 held-out tasks), so read these as demonstrations, not benchmarks. **Why trust a kept change:** the grader
is locked, a gain must beat the measured noise, and the held-out tasks stay sealed during the run. A plain "keep it if
the score went up" loop keeps an unchanged artifact about half the time.

---

## 1. What this repo is

Every few weeks a new paper shows a model improving its own prompts, harness or training code. This repo turns those
recursive self-improvement (RSI) papers into tools you can use on your own task:

- **A Python package, `rsi`.** Nine methods (RRSI, GEPA, autoresearch, Meta-Harness, SoL-Pi, Dream-RSI, EvoMap,
  Harness², SkillOpt) rebuilt from their papers on one shared core, so they can be compared on the same tasks, grader and budget.
- **A Claude Code skill, `rsi-improve`.** It tells Claude how to apply any of those methods to your problem: set it
  up, measure the noise first, pick a method, run it with an audit trail, and report the result honestly.
- **The evidence.** Every factual claim in the skill is paired with a verbatim quote from its paper or code
  ([2,466 claims checked](docs/skill-claims/README.md); SkillOpt's paper citations are not yet in the ledger), and each paper's claims were tested against the code
  ([475 claims audited](docs/reports/claims-summary.md)).

## 2. Methodology

<!-- --8<-- [start:methodology] -->

**From paper to skill.** Each paper (for autoresearch, the upstream repo) is read in full and rebuilt as code on a shared
core, with the paper's defaults and every place our code differs written down. The skill's description of each method
(what one round does, what it reads, how many changes it makes, its keep rule) is then checked line by line against the
paper and the code.

**One guarded loop for every method.** Self-improvement gains are hard to trust: the model grades its own work, a score
moves by luck, or a prompt quietly memorises the practice answers, and all three look like progress. A plain "keep it
if the score went up" loop accepts an unchanged artifact almost half the time. Every method here runs inside the same
safeguards:

```mermaid
flowchart LR
    P[Propose a change] --> R[Run it on practice tasks]
    R --> S[Score with a locked grader]
    S --> G{Gain bigger than<br>measured noise?}
    G -- yes --> K[Keep]
    G -- no --> D[Discard]
    K --> P
    D --> P
    K -.-> H[(Sealed held-out<br>and OOD tasks)]
    H -.-> T[Transfer report]
```

- **Locked grader.** The artifact being improved cannot touch how it is scored.
- **Noise band.** A gain must beat the spread of re-scoring the unchanged artifact. Without one, a strict
  "keep if better" rule keeps an unchanged artifact about half the time (45-52% in our runs). RRSI applies it by
  default, GEPA and autoresearch take it as an option, and Meta-Harness, as in its paper, keeps every candidate.
- **Sealed splits.** The loop's evaluator refuses `holdout`, `ood` and `test` tasks. Only write-only monitors and your
  final transfer report read them.
- **Audit trail.** Every round records the proposal, the actual diff, the per-task scores and the keep decision.

**What to expect: the skill may not improve your problem.** With a noise band, a change is kept only when it beats the
noise, so "no change worth keeping" is a common and correct outcome. It is most likely when the starting prompt or
harness is already strong for the model, when the practice set is small or noisy, or when the model proposing changes
is weak. In that case the skill says so first ("no change beat the noise band; the original is kept") and lists what it
tried and why each was rejected, instead of presenting a lucky score as a gain. When a change is kept, the transfer
report shows whether it holds on tasks the loop never saw.

<!-- --8<-- [end:methodology] -->

## 3. Install the skill

<!-- --8<-- [start:install] -->

**Install.** Clone the repo and install the package:
```bash
git clone https://github.com/GaryTang32/RSI && cd RSI
pip install -e ".[science,dev]"        # or, without cloning: pip install "rsi @ git+https://github.com/GaryTang32/RSI"
```

**Add the skill to Claude Code.**
- As a plugin (any project): in Claude Code run `/plugin install rsi --marketplace GaryTang32/RSI`, or
  `/plugin marketplace add GaryTang32/RSI` then `/plugin install rsi@rsi`. The skill is then `/rsi:rsi-improve`.
- In this repo: run `claude` in the clone. Claude Code loads `.claude/skills/` automatically (`/rsi-improve`).
- In another project: copy the skill, either for every project or for one:
  ```bash
  cp -r RSI/.claude/skills/rsi-improve ~/.claude/skills/            # every project
  cp -r RSI/.claude/skills/rsi-improve your-project/.claude/skills/ # one project
  ```

Then follow **How to use** below.

<!-- --8<-- [end:install] -->

## 4. Prerequisites

<!-- --8<-- [start:prerequisites] -->

| Need | For | Notes |
|---|---|---|
| Python 3.11+ and `pip` | everything | the package needs only `numpy`; `[science]` adds scipy, scikit-learn and matplotlib for some domains |
| [Claude Code](https://claude.com/claude-code) | the skill | CLI, desktop, IDE or web |
| A model for live runs, one of: | running a loop for real | not needed for the offline simulator (`--llm sim`) |
| &nbsp;&nbsp;the `claude` CLI, logged in | `claude:<model>` | uses your Claude plan and counts toward its usage limits |
| &nbsp;&nbsp;`ANTHROPIC_API_KEY` and `pip install -e ".[api]"` | `api:<model>` | billed per token |
| Your problem in three parts | using it on your own task | an artifact the loop may change (prompts, a harness, a script); about 20 practice tasks plus held-out tasks it never sees; a grader that does not depend on the artifact, ideally deterministic |
| A spend limit and some patience | live runs | the skill measures the cost of one call before a run; long runs on hard tasks take hours and can stop at a usage limit, then resume from the cache |

<!-- --8<-- [end:prerequisites] -->

## 5. How to use

<!-- --8<-- [start:usage] -->

**1. Ask for it.** Open Claude Code in the project that holds the thing you want to improve, and either type
`/rsi-improve` (`/rsi:rsi-improve` when installed as a plugin) or describe the goal in your own words:

> "Self-improve the prompts in `prompts/` against the labelled examples in `data/eval.csv`."
>
> "Run autoresearch on `train.py`; the metric is `val_loss` printed at the end, lower is better."
>
> "Improve my agent harness in `agent/`. The grader is `tests/grade.py`. Keep the spend under $10."

**2. Answer the setup questions.** The skill checks your environment first and asks only about what it could not
find, in one round of questions:

| Question | Typical answer |
|---|---|
| Install the `rsi` package? (only if it is missing) | clone and install editable |
| Which model runs the loop? | `claude:haiku` through the `claude` CLI, `api:<model>` with an API key, or `sim` offline |
| Spend limit? | a $2 smoke run first, then a real budget |
| Where do runs and the cache go? | `runs/<name>` and `.rsi_cache/<name>` |

**3. Agree on the problem.** Claude then pins down three things with you and writes them into the run notes:

- **the artifact**: the only files the loop may change; everything else is frozen;
- **the tasks**: about 20 practice tasks, plus held-out tasks the loop never sees, and ideally a few of a different
  kind;
- **the grader**: a check that lives outside the artifact, deterministic if possible (exact match, unit tests, a
  metric).

**4. Let it work.** The skill wraps your problem as a `Domain`, scores the original several times to measure the
noise band (the smallest gain worth believing), recommends a method and says why, gives the expected cost, and
runs the loop with a cache so an interrupted run resumes for free.

**5. Read the result.** Each run writes a folder you can inspect:

| File in `runs/<name>/` | What it holds |
|---|---|
| `summary.json` | method, rounds run, why it stopped, first and last scores, tokens and cost |
| `best_artifact/` | the improved files, ready to diff against your original |
| `transfer.json` | seed vs final on the practice, held-out and different-kind tasks, with a paired 95% interval of the gain (`rsi improve` writes it; from Python call `rsi.transfer_report`; Harness² writes `report.json` instead). Also lists the tasks the change broke, under `regressions`, and what each run saves and how many runs pay the search back, under `savings` |
| `trace.jsonl` → `TRACE.md` | every round: what was proposed, the actual diff, per-task scores, the keep/reject arithmetic (`rsi inspect runs/<name>` renders it) |

Claude's report gives seed vs final on the practice, held-out and different-kind tasks with their intervals, the
cost, and what the kept edits were. Trust the held-out numbers over the practice score. If no change beat the noise
band, it says so and keeps your original: that is a valid outcome (see *What to expect* under Methodology).
A higher average can still break tasks that used to work, so the run also prints what broke, what was fixed and which
task family was hit hardest. Use `--k 2` or more so it can tell real damage from noise (3 is much better when your tasks
pass only sometimes), and read the list even when nothing is flagged: with 20 tasks the flag misses most small breakages.
Before adopting a change, diff `best_artifact/` against your files and check that the edits are generic (no task
ids or copied answers).

**Tips**
- Start with `sim` or a $2 smoke run to check the wiring, then spend real money.
- Several short runs that each save their results beat one long run: a usage limit then costs little.
- To continue an interrupted run, ask Claude to rerun it with the same cache directory: finished calls replay from
  the cache at $0, so only the remaining work is paid for.

**Try it without Claude Code.** [`examples/`](examples/README.md) has three short scripts that run offline in under a
minute: a prompt improved on your own CSV of labelled examples (GEPA), an agent harness (RRSI), and a training script
(autoresearch). The same loop from the command line or Python:
```bash
rsi methods                                                                  # what each method does
rsi improve --method rrsi --problem agentqa --llm sim --out runs/rrsi-sim    # offline, ~10 s, no API key
rsi inspect runs/rrsi-sim                                                    # per-round audit trail -> TRACE.md
```
Swap `--llm sim` for `--llm claude:haiku` (the `claude` CLI) or `--llm api:sonnet` (`ANTHROPIC_API_KEY`) to run live.
`sim` is a simulated model: its scores show the loop working, not real gains.

```python
import rsi
from rsi.domains.agentqa import AgentQADomain

dom = AgentQADomain()
res = rsi.improve(dom, method="rrsi", llm_task="claude:haiku", llm_propose="claude:haiku",
                  config={"T": 6}, out_dir="runs/rrsi", cache_dir=".rsi_cache/agentqa")
print(rsi.transfer_report(dom, rsi.get_llm("claude:haiku"), {"seed": res.baseline, "rrsi": res.best}, k=2))
```

<!-- --8<-- [end:usage] -->

## 6. Adopt it in your own project

<!-- --8<-- [start:adopt] -->

To keep the skill and the package inside your own (for example private) repository instead of installing them from
here, copy these from the root of this repo:

| Path | Needed? | Why |
|---|---|---|
| `.claude/skills/rsi-improve/` | required | the skill: `SKILL.md` and the nine method references |
| `rsi/` | required | the package the skill runs (about 3.0 MB). Copy the whole folder; `rsi/domains/` can be trimmed afterwards (see **Slim core** below) |
| `pyproject.toml` | required | makes `pip install -e .` work and installs the `rsi` command; the only dependency is `numpy` |
| `LICENSE` | required | MIT: keep the copyright notice (`rsi/` already carries the EvoMap schema notice) |
| `experiments/` | optional | the `example_new_problem.py` templates the skill points to, and `rsi experiments <method>` |
| `docs/methods/`, `docs/guide/` | optional | the paper specs and implementation notes the method references link to |
| `examples/`, `tests/` | optional | starter scripts, and a way to check the copy works (`pytest -m "not slow"`) |
| `.claude-plugin/` | optional | only to install it with `/plugin install` from your own repository |

Everything else (`demo/`, `docs/reports/`, `docs/skill-claims/`, `mkdocs.yml`, `.github/`, `scripts/`) is this
project's evidence and tooling, and not needed to use the skill.

```bash
DEST=../my-project                                     # your repository
mkdir -p "$DEST/.claude/skills"
cp -r .claude/skills/rsi-improve "$DEST/.claude/skills/"
cp -r rsi pyproject.toml LICENSE "$DEST/"
cp -r experiments examples "$DEST/"                     # optional
mkdir -p "$DEST/docs" && cp -r docs/methods docs/guide "$DEST/docs/"   # optional
find "$DEST" -name __pycache__ -prune -exec rm -rf {} +
```

**Slim core: just enough to run the skill.** If you only want the skill working on your own problems, copy the four
required items and nothing else (skip the two optional lines above). Your own problems go through `rsi.core` and the
method packages, never through `rsi/domains/`, which holds the twelve built-in demo problems. You can delete all of
them except `agentqa/` and `memoclassify/`, which some methods use as offline defaults:
```bash
cd "$DEST/rsi/domains" && ls | grep -vE '^(__init__.py|agentqa|memoclassify)$' | xargs rm -rf
```
That takes `rsi/` from about 3.0 MB to 2.4 MB. What you give up: the built-in demo problems other than AgentQA
(for example `rsi improve --problem bbh` or `bbeh`, and the tiny training script `examples/03_training_script` uses),
plus the `experiments/` templates and the paper notes in `docs/`. The skill, all nine methods, `rsi.improve` on
your own `Domain` and the offline check below keep working. Tested in a clean environment: the slim copy imports
every method, completes the offline check, and runs the bring-your-own-problem templates for GEPA, autoresearch,
Dream-RSI, Meta-Harness and SoL-Pi.

Then make three edits in the copy:

1. **`pyproject.toml`**: point `[project.urls]` at your repository. Its `readme` field names a `README.md`; add one
   or delete that line (the install works either way, but a built package then has no description).
2. **`.claude/skills/rsi-improve/SKILL.md`, step 0**: the install commands clone or install this public repository.
   Replace them with `pip install -e .` (or your repository's git URL), so the skill installs your copy.
3. **`SKILL.md`, the opening link and the closing "References" lines**: point them at your copy, or remove the
   `docs/` and `experiments/` references if you did not copy those folders.

Install the copy and check it with an offline run:
```bash
cd "$DEST" && pip install -e ".[science]"
rsi improve --method rrsi --problem agentqa --llm sim --out runs/check   # about 10 s, no API key
```
Then open Claude Code in that repository: `/rsi-improve` is available and works as described in How to use.

<!-- --8<-- [end:adopt] -->

## Results with a real model

Live runs with Claude Haiku as both the agent and the proposer, from an untouched seed. Held-out and OOD tasks were
sealed during the run and re-scored afterwards with fresh trials. **Bold** = the 95% bootstrap interval of the gain
excludes zero. Details, intervals and every candidate are in [`demo/`](demo/README.md).

| Task | Method | Practice | Held-out | Unseen kinds (OOD) | Cost |
|---|---|---|---|---|---:|
| AgentQA, standard | RRSI | 0.25 → **0.92** | 0.50 → **0.94** | 0.56 → 0.81 | $2.76 |
| AgentQA, standard | Meta-Harness | 0.17 → **0.46** | 0.31 → **0.75** | 0.56 → 0.56 | $1.71 |
| AgentQA, hard | Meta-Harness | 0.69 → 1.00 | 0.58 → 0.92 | 0.42 → 0.75 | $8.80 |
| AgentQA, hard | RRSI | 0.63 → 0.63 (kept the seed) | 0.50 → 0.50 | 0.58 → 0.58 | $7.19 |
| tinylm training script (val_bpb, lower is better) | autoresearch | 2.835 → **2.599** | 2.905 → **2.682** | 2.969 → **2.733** | $0.70 |
| Support-ticket routing (prompt file), 3 seeds | SkillOpt | n/a | 0.846 → **0.991** | n/a | $2.45 (2 new runs; seed 42 replayed) |
| Support-ticket routing (prompt file), 3 seeds | GEPA | n/a | 0.846 → **0.991** | n/a | $2.33 |
| Harder ticket routing (label-only feedback), 3 seeds | SkillOpt | n/a | 0.727 → **0.936** | n/a | ~$2.30 per run |
| Harder ticket routing (label-only feedback), 3 seeds | GEPA | n/a | 0.727 → **0.944** | n/a | ~$1.30 per run |

These are small task sets (6-12 tasks per split for AgentQA and tinylm, 39 held-out tickets for the routing task), so
read them as demonstrations rather than benchmarks. The hard
Meta-Harness gains are large but not significant, and its best harness copied practice answers into its prompts; the
demo page measures what that leak was worth.

**Harness² (no grader, no labels in the loop).** On a 20-task stream of AgentQA's held-out and OOD tasks with Claude
Haiku as agent, improver and selector, accuracy went from 0.50 (the seed harness) to 0.70 at k = 1 (+0.20 [0.00, +0.45])
and **0.95 at k = 3** (+0.45 [+0.25, +0.65]); k = 3 beat k = 1 by +0.25 [+0.10, +0.45]. Total spend $13.83. k = 3 runs 12
agent rollouts per task against the seed's 1; a best-of-n baseline with the same selector gained nothing offline but was
not run live.

**SkillOpt vs GEPA (support-ticket routing).** Example 01's 94 tickets follow three company routing rules the seed
prompt does not state; 22 practice, 33 selection and 39 sealed held-out tickets, Claude Haiku as task model and
optimizer, the same rollout budget for both. Both methods averaged 0.991 on the held-out tickets over three seeds each
(difference +0.000 [-0.026, +0.026]): four of the six runs reached 1.000, so this task is too easy to separate them.
The SkillOpt seed-42 run here was its second live run on these tickets; the first, with a 19-ticket selection split,
reached 0.962 and got the damaged-item refund rule wrong. On a harder task (149 tickets, six unstated house rules,
feedback that gives only the expected label, 75 held-out tickets), neither reached the ceiling: SkillOpt averaged
0.936 and GEPA 0.944 from a seed of 0.727 (difference -0.009 [-0.053, +0.036]). GEPA learned the house rules more
completely but broke more ordinary tickets; SkillOpt kept shorter prompts. Details:
[`docs/methods/skillopt/implementation.md`](docs/methods/skillopt/implementation.md).

**More charts:** [`demo/gallery.html`](demo/gallery.html) has 66 interactive charts covering the live runs, the shared core,
every method's experiments and the verification work. Each chart says what its numbers show, including claims that did not
reproduce. Open it in a browser; it is one self-contained file.

## Choose a method

| Method | What it improves | Keep rule | Reach for it when |
|---|---|---|---|
| **RRSI** [arXiv 2609.24972](https://arxiv.org/abs/2609.24972) | an agent harness (prompts, control flow, tools) | beats the incumbent by more than the noise band, pays for its cost, passes a leakage critic | harness edits must transfer; the safe default |
| **GEPA** [arXiv 2507.19457](https://arxiv.org/abs/2507.19457) | prompts inside a multi-step system | child beats its parent on a 3-task minibatch, then joins a Pareto pool | prompts only, few rollouts, grader explains failures |
| **autoresearch** [karpathy/autoresearch](https://github.com/karpathy/autoresearch) | one script under a fixed compute budget | the metric improves (upstream rule), or a noise-aware `rigor` rule | one file, one metric, many cheap runs |
| **Meta-Harness** [arXiv 2603.28052](https://arxiv.org/abs/2603.28052) | harness code, end to end, by a coding agent | none: every candidate is kept, best on a Pareto frontier | a strong coding agent and rich execution traces |
| **SoL-Pi** [arXiv 2609.20519](https://arxiv.org/abs/2609.20519) | token-saving harness mechanisms | capability within tolerance AND an efficiency gain, then a held-out firewall | tokens or dollars are the bottleneck |
| **Dream-RSI** [arXiv 2609.14858](https://arxiv.org/abs/2609.14858) | the search strategy itself, as code | the policy that replays best over all recorded searches | long, many-attempt discovery searches |
| **EvoMap** [arXiv 2604.15097](https://arxiv.org/abs/2604.15097) | a shared library of strategy "genes" | per-task validation, then hub ranking (naive or SafeHub) | many agents sharing what they learn |
| **Harness²** [arXiv 2610.14224](https://arxiv.org/abs/2610.14224) | an agent harness, per task, with no grader or labels | none: probes contrast executions, an anonymised selector picks the deliverable, and an experience library carries lessons to later tasks | open-ended tasks with no grader, labels or validation set |
| **SkillOpt** [arXiv 2605.23904](https://arxiv.org/abs/2605.23904) | one skill document (`SKILL.md`, system instructions) for a frozen agent | at most `L_t` edits per step (cosine 4 -> 2), kept only if the skill scores strictly higher on a selection split; optional noise margin | one portable skill file for a fixed model and harness, with graded tasks |

Not sure? `rsi.recommend(what_changes="prompts")` (or `"skill"`, `"harness"`, `"script"`) returns a ranked suggestion
with its reason; `rsi recommend --help` lists the same options on the command line.

## How each method works

One loop per method, from its skill reference (`.claude/skills/rsi-improve/methods/*.md`). Dashed arrows go back to the
start of the next round or task.

<details open>
<summary><b>RRSI</b>: a few small edits per round, kept only if they beat the noise floor and pay for their cost</summary>

```mermaid
flowchart LR
    H["Incumbent harness H_t"] --> A["Analyst: failure modes<br>+ edit history"]
    A --> P["Draft m = 2 candidates,<br>each at most b_t edits"]
    P --> C{"Leakage critic:<br>generic edits only?"}
    C -- no --> X["Reject"]
    C -- yes --> E["Score on the evolve split<br>(k trials per task)"]
    E --> G{"Above S* - delta, cost rule ok,<br>domain guards ok?"}
    G -- yes --> W["Best admissible candidate<br>becomes H_t+1"]
    G -- no --> K["Keep H_t"]
    W -.-> H
    K -.-> H
```
Each round, `b_t` shrinks (explore early, refine late) and components whose edits stopped paying are pruned.
</details>

<details>
<summary><b>GEPA</b>: reflect on traces in plain language to rewrite one prompt at a time</summary>

```mermaid
flowchart LR
    F["Candidate pool<br>(Pareto front on D_pareto)"] --> S["Sample a parent"]
    S --> M["Pick one module<br>(round-robin)"]
    M --> R["Run parent on a<br>3-example minibatch"]
    R --> L["LLM reflects on traces<br>+ feedback, rewrites<br>that module's prompt"]
    L --> T{"Child beats parent<br>on the same minibatch?"}
    T -- yes --> V["Score child on D_pareto,<br>add to pool"]
    T -- no --> D["Discard"]
    V -.-> F
```
An optional merge step combines modules from two lineages; `res.best` is the candidate with the best D_pareto mean.
</details>

<details>
<summary><b>autoresearch</b>: one idea per experiment, keep the commit only if the metric improves</summary>

```mermaid
flowchart LR
    T["Branch tip<br>(best train.py so far)"] --> E["Agent edits train.py<br>with one idea, commits"]
    E --> R["Train for a fixed budget<br>(5 minutes upstream)"]
    R --> M["Read val_bpb<br>from the log"]
    M --> K{"Better than the tip?"}
    K -- yes --> A["Advance the branch"]
    K -- no --> B["git reset"]
    A --> L["Append to results.tsv"]
    B --> L
    L -.-> T
```
`keep_rule="rigor"` (repeated runs), `keep_rule="paired"` (old and new run in turns, for a machine whose speed drifts) or a
noise-band gate replaces "better on one run".
</details>

<details>
<summary><b>Meta-Harness</b>: a coding agent reads every past harness, score and trace, then writes new ones</summary>

```mermaid
flowchart LR
    FS[("Filesystem of every past candidate:<br>code, scores, raw traces")] --> P["Coding-agent proposer<br>reads what it chooses"]
    P --> N["Writes k = 2<br>new harnesses"]
    N --> V["Interface check"]
    V --> E["Evaluate on the<br>search set"]
    E --> FS
    E --> PF["Pareto frontier<br>(accuracy vs context cost)"]
```
There is no keep rule: every valid candidate is stored; the final answer is chosen from the frontier.
</details>

<details>
<summary><b>SoL-Pi</b>: research token-saving mechanisms in isolated lineages, keep only those that pass a dual gate</summary>

```mermaid
flowchart LR
    B["Base harness: measure tokens,<br>cost, score + oracle headroom"] --> I["Rank ideas,<br>one lineage each"]
    I --> L["Lineage: rollouts, analysis,<br>implement one mechanism, review"]
    L --> G{"Dual gate: capability within<br>tolerance AND efficiency gain?"}
    G -- no --> L
    G -- yes --> F{"Frozen: held-out<br>firewall, pass/fail"}
    F -- pass --> C["Compose survivors<br>into the new harness"]
    F -- fail --> X["Drop"]
```
The held-out result never feeds back into a lineage; it only accepts or rejects the frozen candidate.
</details>

<details>
<summary><b>Dream-RSI</b>: improve the search policy by replaying past searches, with no new agent calls</summary>

```mermaid
flowchart LR
    P["Deployed search policy"] --> S["Live round: plan the grid,<br>run the agent search"]
    S --> W[("World pool: every<br>recorded search tree")]
    W --> D["Dream: developer rewrites<br>the policy M - 1 times"]
    D --> R["Replay every version on every<br>tree, under each budget rho"]
    R --> Q["Score: hypervolume of<br>calls vs attainment - penalty"]
    Q --> A["Deploy the best version<br>(current one included)"]
    A -.-> P
```
Replay reveals only recorded results, so dreaming costs CPU, not agent calls.
</details>

<details>
<summary><b>EvoMap</b>: agents distil what worked into small strategy genes and share them through a hub</summary>

```mermaid
flowchart LR
    T["Task + signals"] --> G["Select a gene<br>(local store or hub)"]
    G --> S["Solve with the<br>gene injected"]
    S --> V{"Validated?"}
    V -- yes --> K["Solidify: record<br>a capsule"]
    V -- "no, and no local gene fit" --> N["Write a new gene<br>from the failed attempt"]
    K --> H[("Hub, if sharing: naive self-report<br>or SafeHub verified uplift")]
    N --> H
    H -.-> G
```
The harness itself never changes; only the library of genes does.
</details>

<details>
<summary><b>SkillOpt</b>: train one skill document for a frozen agent with bounded, validation-gated edits</summary>

```mermaid
flowchart LR
    S["Current skill<br>(one Markdown file)"] --> R["Run a batch of<br>training tasks"]
    R --> A["Optimizer reflects on failure<br>and success minibatches"]
    A --> M["Merge patches, rank,<br>keep at most L_t edits"]
    M --> G{"Strictly higher on<br>the selection split?"}
    G -- yes --> K["Accept: new current skill"]
    G -- no --> B["Reject: note it in the<br>epoch's step buffer"]
    K -.-> S
    B -.-> S
```
`L_t` decays 4 -> 2 on a cosine schedule; from epoch 2 a slow update rewrites a protected guidance block, gated the same way.
</details>

<details>
<summary><b>Harness²</b>: improve the harness for each task with no grader, and carry lessons to the next task</summary>

```mermaid
flowchart LR
    Q["New task<br>(no labels)"] --> B["k reference rollouts<br>of the seed harness H0"]
    B --> E["INV + DOM editors propose<br>(evidence + library)"]
    E --> P["Probe: run each<br>candidate once"]
    P --> C["Composer: merge, adopt<br>or keep base, re-run"]
    C --> S["Selector picks one of<br>the k deliverables (anonymised)"]
    S --> R["Reflector: lesson to<br>the per-domain library"]
    R -.-> Q
```
Each task restarts from H0; only the library carries over. No score is read inside the loop.
</details>

## Bring your own problem

```python
import rsi
from rsi.core import Artifact, Domain, Execution, Task, TaskSuite

class MyDomain(Domain):
    def execute(self, artifact, task, *, seed, llm):        # run your artifact on one task
        ...
        return Execution(output=answer, trace=log, tokens=n_tokens)
    def grade(self, task, execution):                        # locked grader: score + feedback text
        ok = execution.output == task.target
        return float(ok), "correct" if ok else f"expected {task.target!r}"

suite = TaskSuite.from_tasks(tasks, fractions={"evolve": 0.5, "holdout": 0.5}, by_family={"ood": ["other-kind"]})
res = rsi.improve(MyDomain(suite), Artifact.from_dir("my_harness/"), method="rrsi", llm_task=..., llm_propose=...)
```

Then measure the noise band on your seed, run, and read `rsi.transfer_report`. Templates:
`experiments/{gepa,autoresearch,dream-rsi,metaharness-solpi}/example_new_problem.py`; for SkillOpt on a labelled CSV,
`experiments/skillopt/live_house_rules.py`.

**Using Claude Code?** The bundled skill ([`.claude/skills/rsi-improve`](.claude/skills/rsi-improve/SKILL.md)) walks
an agent through all of this: pin down the problem, build the domain, measure noise, pick a method, run with a spend
cap, audit, and report. Each method has an end-to-end reference (round by round, task by task, keep rule, paper vs
package) written against its paper.

## How we know it works

| Check | Scope | Outcome |
|---|---|---|
| [Claims audit](docs/reports/claims-summary.md) | 475 claims from the papers, each tested against our code and experiments | 257 reproduce, 80 partly, 7 do not, 7 contradicted (mostly by the paper's own data or code), 124 need frontier models, GPUs or the original benchmarks |
| [Step-by-step validation](https://github.com/GaryTang32/RSI/blob/data/validation/README.md) | every method run from its seed, offline and live, every step re-derived by independent auditors | 2,195 of 2,370 steps verified; no keep decision miscomputed |
| [Skill claim ledger](docs/skill-claims/README.md) | every factual claim in the Claude Code skill, paired with a verbatim quote from its paper or code | 2,442 of 2,442 match (SkillOpt: its 32 code claims; its paper citations are not yet ledgered); a script re-checks the quotes |
| Experiments | multiple seeds per claim, 95% bootstrap intervals | claims that failed are reported as failed |

## Repository map

| Method | Docs | Code | Tests | Experiments | Recorded results |
|---|---|---|---|---|---|
| autoresearch | [docs](docs/methods/autoresearch/README.md) | [`rsi/autoresearch`](rsi/autoresearch) | [tests](tests/autoresearch) | [scripts](experiments/autoresearch) | [data branch](https://github.com/GaryTang32/RSI/tree/data/results/autoresearch) |
| RRSI | [docs](docs/methods/rrsi/README.md) | [`rsi/rrsi`](rsi/rrsi) | [tests](tests/rrsi) | [scripts](experiments/rrsi) | [data branch](https://github.com/GaryTang32/RSI/tree/data/results/rrsi) |
| Dream-RSI | [docs](docs/methods/dream-rsi/README.md) | [`rsi/dream`](rsi/dream) | [tests](tests/dream-rsi) | [scripts](experiments/dream-rsi) | [data branch](https://github.com/GaryTang32/RSI/tree/data/results/dream-rsi) |
| EvoMap | [docs](docs/methods/evomap/README.md) | [`rsi/evomap`](rsi/evomap) | [tests](tests/evomap) | [scripts](experiments/evomap) | [data branch](https://github.com/GaryTang32/RSI/tree/data/results/evomap) |
| Harness² | [docs](docs/methods/harness2/README.md) | [`rsi/harness2`](rsi/harness2) | [tests](tests/harness2) | [scripts](experiments/harness2) | [data branch](https://github.com/GaryTang32/RSI/tree/data/results/harness2) |
| GEPA | [docs](docs/methods/gepa/README.md) | [`rsi/gepa`](rsi/gepa) | [tests](tests/gepa) | [scripts](experiments/gepa) | [data branch](https://github.com/GaryTang32/RSI/tree/data/results/gepa) |
| SkillOpt | [docs](docs/methods/skillopt/README.md) | [`rsi/skillopt`](rsi/skillopt) | [tests](tests/skillopt) | [scripts](experiments/skillopt) | in [implementation notes](docs/methods/skillopt/implementation.md) |
| Meta-Harness, SoL-Pi | [docs](docs/methods/metaharness-solpi/README.md) | [`rsi/metaharness`](rsi/metaharness), [`rsi/solpi`](rsi/solpi) | [tests](tests/metaharness-solpi) | [scripts](experiments/metaharness-solpi) | [data branch](https://github.com/GaryTang32/RSI/tree/data/results/metaharness-solpi) |

<details>
<summary>Folder layout</summary>

```
rsi/            the Python package
  core/         LLM backends, Artifact, TaskSuite (sealed splits), Domain, Evaluator,
                stats (noise band, CIs), gates (keep rules), ledger, editors, leakage critic, sandbox
  <method>/     one package per method
  domains/      test problems with known ground truth (agentqa, agentworld, discovery, tinylm, ...) and public
                benchmarks (bbh, bbeh: downloaded on first use, sha256-checked, never committed)
  api.py        rsi.improve(), rsi.recommend()      cli.py  the `rsi` command      trace.py  audit trail
docs/           guide/ (RSI-101, architecture), methods/<slug>/ (paper spec, implementation, claims audit),
                core/, reports/, skill-claims/ (the skill's evidence ledger)
tests/          offline and deterministic; `pytest -m live` for checks against a real model
experiments/    reproduction scripts per method
demo/           live-run page, README and figures
.claude/skills/ the rsi-improve skill for Claude Code
```

Recorded output (`results/`, `validation/`, `demo/runs/`) lives on the
[`data`](https://github.com/GaryTang32/RSI/tree/data) branch. Restore it with
`git fetch origin data && git archive origin/data results validation demo | tar -x`.
</details>

## Limits

- Everything runs on CPU. The papers' GPU-scale experiments (nanochat, KernelBench, frontier benchmark suites) are
  reproduced qualitatively, on small analogues with known ground truth.
- Numbers from simulated domains show that a mechanism behaves as claimed. They are not benchmark results.
- Live results above use 6-39 tasks per split; most intervals are wide.
- SkillOpt (added December 2026) has live runs on two support-ticket routing tasks only, with Claude Haiku and three
  seeds per method; on both it is within noise of GEPA. It has no claims audit yet; its paper citations are not yet in
  the skill claim ledger.
- Some per-method docs (`docs/methods/evomap`, `docs/methods/dream-rsi`) still describe earlier paper versions.
  The skill's method references are checked against the current ones.

## Papers this builds on

Each method here is a reimplementation; the ideas and results belong to their authors. Please cite the papers of the
methods you use.

| Method | Source |
|---|---|
| RRSI | Xia et al., *Regularized Recursive Self-Improvement of Agent Harnesses*, [arXiv:2609.24972](https://arxiv.org/abs/2609.24972) |
| GEPA | Agrawal et al., *GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning*, ICLR 2026, [arXiv:2507.19457](https://arxiv.org/abs/2507.19457) |
| autoresearch | Karpathy, [`karpathy/autoresearch`](https://github.com/karpathy/autoresearch) (repository; no paper) |
| Meta-Harness | Lee et al., *Meta-Harness: End-to-End Optimization of Model Harnesses*, [arXiv:2603.28052](https://arxiv.org/abs/2603.28052) |
| SoL-Pi | Liu, Ye et al., *SoL-Pi: Recursively Scaling Auto-Research Loops for Efficient Agent Harness*, [arXiv:2609.20519](https://arxiv.org/abs/2609.20519) |
| Dream-RSI | Zheng, Wu, Zhang et al., *Dream-RSI: Recursive Self-Improvement through Evolving Worlds*, [arXiv:2609.14858](https://arxiv.org/abs/2609.14858) |
| EvoMap | Wang, Ren, Zhang, *From Procedural Skills to Strategy Genes: Towards Experience-Driven Test-Time Evolution*, [arXiv:2604.15097](https://arxiv.org/abs/2604.15097); with [`EvoMap/evolver`](https://github.com/EvoMap/evolver) |
| Harness² | Xu et al., *Harness²: Recursive Agent Harnessing for an Open World*, [arXiv:2610.14224](https://arxiv.org/abs/2610.14224) |
| SkillOpt | Yang et al., *SkillOpt: Executive Strategy for Self-Evolving Agent Skills*, [arXiv:2605.23904](https://arxiv.org/abs/2605.23904); with [`microsoft/SkillOpt`](https://github.com/microsoft/SkillOpt) |

The benchmark domains use [BIG-Bench Hard](https://github.com/suzgunmirac/BIG-Bench-Hard) (MIT) and
[BIG-Bench Extra Hard](https://github.com/google-deepmind/bbeh) (CC-BY 4.0 data, Apache 2.0 code); both are downloaded on
first use, never redistributed.

## Contributing

Issues and pull requests are welcome. [`CONTRIBUTING.md`](CONTRIBUTING.md) covers setup, tests and the rules that keep
results trustworthy; please also read the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems privately as
described in [`SECURITY.md`](SECURITY.md). Changes are listed in [`CHANGELOG.md`](CHANGELOG.md); what comes next, with
good first issues, is in [`ROADMAP.md`](ROADMAP.md). For questions, see [`SUPPORT.md`](.github/SUPPORT.md).

## Citing

If this software helps your work, cite it with [`CITATION.cff`](CITATION.cff) (GitHub's "Cite this repository" button
gives BibTeX), together with the papers above.

MIT licensed.
