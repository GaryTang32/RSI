# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).
Before 1.0, minor versions may change the API.

## [Unreleased]

## [0.1.10] - 2026-12-31

Catches broken tasks that the regression check used to miss, and adds an optional repair step to RRSI. Upgrading from 0.1.9
needs no code changes, but `regressed` can now be True for results it did not flag before; no keep decision depends on it.

### Added

- RRSI: `Config(regression_repair=True)` gives a change that helped some tasks and broke others one repair attempt, judged
  like any other candidate. Off by default and not recommended yet: in simulation it did not beat spending the same
  evaluations on more rounds, and a small live test was inconclusive.

### Fixed

- The regression check could miss broken tasks when the same change also made many unreliable tasks reliable. It now also
  tests the tasks the original always solved (`solid`), and `regressed` is True if either test finds a loss. With two
  trials per task this second test is still weak; three or more work much better.

## [0.1.9] - 2026-12-28

Shows whether a run pays for itself, adds a keep rule for machines whose speed drifts, and corrects token totals.
Upgrading from 0.1.8 needs no code changes, but `res.usage["_total"]` now gives different numbers for five methods (see
Fixed), so do not compare it with totals saved by earlier versions.

### Added

- `transfer_report` and `rsi improve` say what a version saves per run, in tokens and dollars with intervals, and after how
  many runs the search is paid back (`savings`; pass `search_usage={"rrsi": res.usage}` from Python).
- autoresearch: `keep_rule="paired"` runs the candidate and the current best in turns, so a machine that gets faster or
  slower during a run cannot make a useless change look good. Off by default; it needs more runs per idea.

### Fixed

- `res.usage["_total"]` left out the task model for Meta-Harness and SoL-Pi (often reporting 0 tokens), gave no token count
  for Dream, and counted free cache replays for RRSI and GEPA. It now covers every method's task and proposer calls once.
- Skill: the spend-cap advice named two methods that stop on dollars; six do (rrsi, gepa, evomap, harness2, autoresearch,
  skillopt).
- Docs: `loss` in the regression check is an average over all tasks, not a share of the original's successes; fixing noisy
  tasks can hide damage from its flag; and the RRSI and Harness² retest sections now state the retests' other differences
  and intervals.

## [0.1.8] - 2026-12-28

A check that shows which tasks a change broke, sandbox limits that hold from the program's first instruction, and
independent retests of RRSI and Harness² in the docs. Upgrading from 0.1.7 needs no code changes; use `--k 2` or more
to get a verdict from the regression check.

### Added

- **Regression check**: `rsi.core.regression_report` lists the tasks a change broke and says whether the losses exceed
  the original's own run-to-run noise, after the "Error Book" of arXiv 2612.16674. `transfer_report` includes it as
  `regressions`, `rsi improve` prints it, and `experiments/core-qa/regression_check_power.py` measures how often it
  flags. It only reports; no keep rule changed.
- Independent retests of RRSI (arXiv 2612.22689) and Harness² (arXiv 2612.29132) in those methods' READMEs and skill
  references, including the benchmarks where they lost or gained nothing.
- README: "Adopt RSI: step by step". `reports/`: a landscape and cost survey of RSI solutions.

### Fixed

- **Sandbox limits apply before the program starts.** `run_cmd` set the CPU and memory limits just after starting the
  child, so on a busy machine a fast program could run without them for a moment (and one test failed at random). A
  small launcher now sets the limits and then becomes the program. Each sandboxed call takes about 10 ms longer.

## [0.1.7] - 2026-12-16

A harder SkillOpt vs GEPA comparison and a fix to SkillOpt's spend cap. Upgrading from 0.1.6 needs no code changes;
runs that share one model object across several SkillOpt runs now get their full `max_usd` each.

### Added
- `experiments/skillopt/hard_tickets.py`: a harder support-ticket task (149 tickets, 13 types, 6 unstated house rules,
  feedback that gives only the expected label), and `compare_gepa.py --task hard` with per-family accuracy. Live, with
  Claude Haiku and three seeds each, SkillOpt averaged 0.936 and GEPA 0.944 on 75 held-out tickets (seed 0.727);
  difference -0.009 [-0.053, +0.036].

### Fixed
- SkillOpt: `max_usd` counted spend from earlier runs that shared the same model object, so a later seed could stop
  almost at once. The cap now counts only the run's own spend.

## [0.1.6] - 2026-12-14

A README update: a new opening and an audit against the current repo. No library changes; upgrading from 0.1.5 needs
no code changes.

### Changed
- README: it now opens with "Recursive self-improvement in one skill", saying what to point the skill at and why
  (prototype an idea fast, keep only changes that beat the noise on sealed tasks); the Quick start leads with "From
  idea to evidence in one session".
- README: the method table renders again (a blank line had split it, hiding the Harness² and SkillOpt rows); the
  results now include the SkillOpt and GEPA runs on the support-ticket task; the `rsi.recommend` example, package sizes
  and the SkillOpt limit are up to date.

## [0.1.5] - 2026-12-13

A three-seed comparison of SkillOpt with GEPA on the house-rule tickets, and the script that runs it. No library
changes; upgrading from 0.1.4 needs no code changes.

### Added
- `experiments/skillopt/compare_gepa.py`: SkillOpt vs GEPA on example 01's tickets, several seeds each, same split,
  model and rollout budget, scored on the same sealed holdout with per-rule and seed-averaged paired comparisons. With
  Claude Haiku and three seeds each, both averaged 0.991 on the held-out tickets (difference +0.000 [-0.026, +0.026]);
  the task is too easy to separate them. Results are in `docs/methods/skillopt/implementation.md`.

## [0.1.4] - 2026-12-11

A second live check of SkillOpt with a larger selection split, and the experiment script options it needed. No library
changes; upgrading from 0.1.3 needs no code changes.

### Added
- `experiments/skillopt/live_house_rules.py --selection-size N` re-divides the non-holdout tickets (holdout fixed)
  and `--cache` reuses an earlier run's replies. A second live run with a 33-ticket selection split reached 1.000 on
  the held-out tickets (+0.154 [+0.051, +0.269], one run, $1.73) and learned the damaged-item refund rule the first
  run missed; results are in `docs/methods/skillopt/implementation.md`.

## [0.1.3] - 2026-12-10

Adds SkillOpt as the ninth method, with its first live check, and removes two unused internal helpers. Upgrading from
0.1.2 needs no code changes.

### Added
- SkillOpt, method 9 (`rsi.improve(..., method="skillopt")`), rebuilt from Yang et al., arXiv 2605.23904, and its
  reference code `microsoft/SkillOpt`. It trains one skill document for a frozen agent: an optimizer reflects on
  failure and success minibatches, patches are merged and ranked down to an edit budget `L_t` (cosine 4 -> 2), and an
  edit is kept only if the skill scores strictly higher on a selection split. Includes the epoch-local step buffer,
  the protected slow-update region, the optimizer-side meta skill, resume, spend and rollout caps, a write-only shadow
  monitor, `acceptance="noise_margin"`, offline optimizers for tests and the CLI, the skill reference
  `methods/skillopt.md`, docs under `docs/methods/skillopt/`, 32 ledger rows and `rsi recommend --skill`.
- `experiments/skillopt/live_house_rules.py`, a live check of SkillOpt on example 01's tickets. With Claude Haiku the
  held-out score went from 0.846 to 0.962 (+0.115 [+0.013, +0.231], one run, $2.02); results are in
  `docs/methods/skillopt/implementation.md`.

### Changed
- `merged_usage` is defined once, in `rsi.core.llm`. `rsi.evomap` and `rsi.harness2` each carried an identical copy;
  both still export the name, so imports keep working.

### Removed
- `rsi.harness2.guard.find_marker` and `rsi.harness2.mocks.adoption_of`, internal helpers not exported from
  `rsi.harness2`. Nothing in the package, the tests, the experiments or the docs used either.

## [0.1.2] - 2026-11-11

Fixes for the three issues an outside evaluation found: example 01 had nothing to learn with a real model, it spent
its budget anyway, and a noise band from a few repeats was too narrow too often. Upgrading from 0.1.1 needs no code
changes; `noise_from_repeats` with fewer than 5 repeats now warns.

### Added
- `noise_from_repeats(..., small_sample=True)` uses the Student-t quantile with the coverage of z = 2 for R - 1
  degrees of freedom (4.53 at R = 3), so a noise band from a few repeats keeps the false-keep rate near the
  nominal 2.3%.
- Example 01 checks headroom before the loop: if the seed scores within `max(delta, 1/n)` of the top score, it prints
  `STOP no headroom` and exits before spending anything (`--force` runs the loop anyway).
- `docs/rsi-adoption-brief.html`: a brief on the repository, the evaluation's five trials with Claude Haiku and a
  pilot plan for adopting it (also on the docs site).

### Changed
- `noise_from_repeats` warns with fewer than 5 repeats. The band is right on average but noisy itself: with R = 2 its
  width is below 60% of the true width 45% of the time, and in a null test a z = 2 band kept 8.3% of unchanged
  candidates at R = 2 and 5.8% at R = 3 (nominal 2.3%). RRSI with `calibration_repeats` 2-4 shows the warning.
- Example 01 uses 94 support tickets whose labels follow three company routing rules the seed prompt does not state.
  The old 30 tickets were too easy: Claude Haiku scored 1.0 with the seed prompt, so the loop had nothing to learn.
  The GEPA budget default rises from 150 to 300 rollouts.
- The skill recommends R >= 5 repeats (or `small_sample=True`, or k >= 2 trials with the corrected bootstrap)
  instead of R >= 2.

## [0.1.1] - 2026-11-08

Fixes for all 29 findings of the November 2026 code review and three follow-ups, plus README and docs
improvements. Upgrading from 0.1.0 needs no code changes, with the exceptions listed under Changed.

### Fixed
- Spend caps now work for every model on the API backend: prices cover all current Claude models (only Haiku was
  priced, so Sonnet and Opus calls were recorded as $0 and `max_usd` never stopped a run). An unpriced model warns.
- `TaskSuite` rejects repeated task ids. Ids reused across families (`q0, q1` in each) silently moved sealed OOD
  tasks into the loop's `evolve` split. An explicit overlap between a decision split and a sealed split now warns.
- `FunctionDomain` turns a failed model call (outage, usage limit, offline cache miss) into an `infra:` error, so the
  trial counts as missing and is retried instead of being graded and cached as a wrong answer
  (`raise_on_llm_error=False` keeps the old behaviour).
- Caches no longer replay replies made with other backend settings: the `claude` CLI's `effort` and a non-default
  API `max_tokens` are part of the cache key, and the trial cache covers `task.meta`, numpy arrays by value, and ids
  that map to the same cache file. The API backend also reports `stop_reason`, so truncated replies are visible.
- EvoMap's command policy expands combined short flags, so `python -Ic "..."` no longer slips past a blocked `-c`.
  SafeHub rejects bundles whose workspace files would be written outside the scratch directory, runs validation in a
  subprocess by default when its reference model is a real Claude backend, and the in-process simulation executor no
  longer allows `os` or `sys`.
- RRSI's agentic digester shell is read-only and confined to its traces folder: no chaining, redirection, expansion,
  writing options (`find -delete`, `sort -o`, sed `w`/`r`/`e`, awk `system`), or paths outside the folder (the run's
  own trace holds sealed-split shadow scores), and it runs without the caller's environment variables.
- Harness²: in sequential mode both editors of a round see the same snapshot of notes and pool, so the DOM editor no
  longer sees the INV editor's notes from the same round. The leak tripwire ignores verbatim copies of the task's own
  text, so a `"score":` key in user data no longer aborts the stream; a grader score anywhere else still does.
- SoL-Pi: every paid Ralph repair is checked (`max_iters` counts repairs, so up to `max_iters + 1` exit checks); the
  relative capability floor stays below a negative base; "solved" means reaching the top of the domain's
  `score_range` (1 by default).
- Meta-Harness: the leakage screen matches path terms (`/tests`, `results/`) inside paths, screens the configured
  `search_split`, and flags only string tables an edit adds or grows, not ones the seed already had.
- Dream-RSI: `selector="guarded"` no longer crashes when a policy revision is rejected; `llm_develop` given as a
  spec string (`"claude:sonnet"`) is resolved and cached. `rsi.improve` resolves every `llm_*` spec string the same
  way.
- autoresearch: with `workers > 1`, shadow audits wait until no run is in flight, so in-flight spend is no longer
  booked as monitor spend and excluded from `max_usd` / `max_wall_s`.
- RRSI: `reevaluate()` refuses before measuring when later rounds exist, and keeps a stored evaluation unless the
  re-measurement is valid.
- `BootstrapRigor` no longer accepts any gain when an arm has a single sample (a one-value bootstrap has no
  variance); it then accepts only a gain beyond a supplied noise band. `keep_rule="rigor"` with `repeats < 2` warns.
- Diffs split lines on `\n` only, so a form feed or other Unicode line break can no longer hide an added line from
  the leakage critic.
- Traces survive a kill mid-write: a resumed run starts a fresh line, and `rsi inspect` skips (and counts) a torn line.
- `Artifact.to_dir` rejects `.` / empty path components and a name that is also another name's directory before
  writing anything; `rsi improve --set T` without `=` is a usage error.
- autoresearch: `REWIND` to a commit kept before a validation resample re-scores it instead of crashing.
- RRSI: `truncate()` also drops the held-out monitor rows of removed rounds.
- SoL-Pi: ledger node ids include the round from round 2 on (round 1 ids unchanged), candidates dropped by
  `validate_composition` are labelled `composition_dropped`, and byte-identical frozen candidates share one holdout
  verdict instead of crashing the round.
- Harness²: `best_of_n` grades the streamed tasks themselves, so custom tasks no longer crash the report.
- EvoMap: `rsi-taskcheck --n 0` (or a negative n) checks one task instead of crashing.
- RRSI: `readjudicate()` drops the held-out monitor row of a winner it replaces and logs the new winner's score; an
  unchanged winner keeps its row (monitor rows now record their artifact).
- autoresearch: `MultiChainLauncher` refuses to run concurrent chains that share an LLM object when a chain has
  `max_usd` (each chain would count the others' spend), and warns otherwise; build separate LLMs per chain.
- Harness²: the leak tripwire also accepts a marker inside a quotation of the task's own text that is cut off (as in a
  trace that truncates the task), not only an exact copy; a grader score elsewhere is still a leak.

### Changed
Behaviour that may affect code written against 0.1.0:
- `TaskSuite` raises `ValueError` on repeated task ids; give ids a family prefix (`dates-0`, `units-0`).
- `FunctionDomain` raises a failed model call as an `infra:` error (counted missing, retried, never cached); pass
  `raise_on_llm_error=False` to read `LLMResponse.error` yourself.
- Some caches re-run once: trial-cache entries of tasks that have `meta`, and model-call cache entries made with the
  `claude` CLI's `effort` or a non-default API `max_tokens`, now have different keys.
- `BootstrapRigor` with one sample per arm accepts only a gain beyond a supplied noise band, and `keep_rule="rigor"`
  with `repeats < 2` warns because it rejects every candidate (the default is 3).
- SoL-Pi's `max_iters` counts Ralph repairs, so up to `max_iters + 1` exit checks; "solved" follows the domain's
  `score_range` (unchanged for the default 0-1 range).
- `MultiChainLauncher` refuses concurrent chains that share an LLM when a chain has `max_usd`.
- `Artifact.to_dir` rejects `.` / empty path components such as `d//x`, which used to be written as `d/x`.
- SafeHub validates real-model bundles in a subprocess by default, and the in-process simulation executor no longer
  imports `os` or `sys`.
- Parallel autoresearch writes shadow-audit records once no run is in flight.

Project:
- The codebase is formatted and linted with ruff (CI checks both); a pre-commit config runs the same checks.
- Slow tests are marked, so `pytest -m "not slow"` gives a quick local subset.
- README: a new first screen (tagline, results chart, three-step quick start, results at a glance).

### Added
- README section 5, "How to use": what to ask, the setup questions, what the skill does, the files a run writes
  and how to read them (also on the docs site's Install and use page).
- README section 6, "Adopt it in your own project": which files to copy into your own repository, a tested copy
  script, and the three edits to make afterwards.
- README section 6: a "Slim core" option that copies only the skill and the package and trims the built-in demo
  problems (tested in a clean environment).
- `ROADMAP.md` (including the API friction found while writing the examples) and `.github/SUPPORT.md`.
- `examples/`: three runnable examples (a prompt from a CSV with GEPA, an agent harness with RRSI, a training script
  with autoresearch), offline by default, live with `--llm claude:haiku`.
- Claude Code plugin: `/plugin install rsi --marketplace GaryTang32/RSI` installs the skill as `/rsi:rsi-improve`.
- Documentation site (MkDocs Material) with getting started, methodology, every method's docs, the benchmarks, the
  evidence, an API reference and the chart gallery; built on every PR and published to GitHub Pages from `main`.
- Docstrings with arguments, returns and examples for `rsi.improve`, `rsi.recommend`, `transfer_report`,
  `ImprovementResult`, `FunctionDomain` and `TaskSuite.from_tasks`.
- Release workflow can publish to PyPI through trusted publishing (off until configured).
- `scripts/check_versions.py` keeps the version in `pyproject.toml`, the plugin manifest, `CITATION.cff` and the
  changelog in step (run in CI and on release).

### Fixed
- SoL-Pi's `Run` no longer shares one mutable default `Config` across calls.

## [0.1.0] - 2026-11-01

First tagged release.

### Added
- `rsi` package: eight recursive self-improvement methods rebuilt from their papers on one shared core: RRSI, GEPA,
  autoresearch, Meta-Harness, SoL-Pi, Dream-RSI, EvoMap and Harness².
- Shared core: LLM backends (`claude` CLI, Anthropic API, offline simulator) with a reply cache; artifacts; task suites
  with sealed `holdout`, `ood` and `test` splits; a locked grader; noise bands; keep rules; paired bootstrap transfer
  reports; an audit trail per round.
- `rsi.improve()`, `rsi.recommend()`, `rsi.transfer_report()` and the `rsi` command (`methods`, `improve`, `inspect`,
  `recommend`).
- Test domains with known ground truth (`agentqa`, `agentworld`, `discovery`, `tinylm`, ...) and two public benchmarks
  downloaded on first use and checked against a sha256 manifest (`bbh`, `bbeh`).
- The `rsi-improve` Claude Code skill: a question-based setup, per-method references, and a claim ledger pairing 2,410
  claims in the skill with verbatim quotes from the papers and code (`docs/skill-claims/check.py` re-checks them).
- A paper-claims audit (475 claims), per-method paper specs and implementation notes, and a 66-chart gallery.
- Contribution guide, code of conduct, security policy, citation file, issue and PR templates, CI and a release
  workflow.

### Changed
- Requires Python 3.11 or newer (3.10 reached end of life in October 2026; on 3.10 a harness that swallows every
  exception could not be stopped).

### Fixed
- Non-editable installs (`pip install` from git) now include the package's data files: seed-harness prompts, benchmark
  manifests and EvoMap's schemas.

[Unreleased]: https://github.com/GaryTang32/RSI/compare/v0.1.10...HEAD
[0.1.10]: https://github.com/GaryTang32/RSI/compare/v0.1.9...v0.1.10
[0.1.9]: https://github.com/GaryTang32/RSI/compare/v0.1.8...v0.1.9
[0.1.8]: https://github.com/GaryTang32/RSI/compare/v0.1.7...v0.1.8
[0.1.7]: https://github.com/GaryTang32/RSI/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/GaryTang32/RSI/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/GaryTang32/RSI/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/GaryTang32/RSI/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/GaryTang32/RSI/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/GaryTang32/RSI/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/GaryTang32/RSI/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/GaryTang32/RSI/releases/tag/v0.1.0
