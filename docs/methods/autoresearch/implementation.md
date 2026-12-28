# autoresearch: implementation notes (`rsi.autoresearch`)

This package implements Karpathy's autoresearch loop (March 2026) and the community
ports described in `docs/methods/autoresearch/paper-spec.md`. It works on any problem that can be
written as a `ResearchTask` (a set of locked and editable files plus a run command) or
as any `rsi.core.Domain` plus a seed `Artifact`. Everything runs offline with scripted
agents, and every experiment script also accepts `--llm claude:haiku`.

**Two modes.** `faithful` keeps upstream's semantics, weaknesses included, so they can
be measured: the grader is locked only by instruction, the metric is grepped from a
log the agent's code writes, and the budget clock lives in editable code. `hardened`
(the default) locks those things mechanically: `ScopeGuard` (locked-file edits rejected,
plus a tamper scan of added lines), `BudgetEnforcer`, a logits-only evaluator with a
causality probe, locked evaluators that score from import-time snapshots and check their
own integrity, a result record owned by the framework, and hidden data that is not
mounted. The framework runs git, the runs, the parsing, the keep rule and the logging, so
the agent only proposes edits. Upstream let the agent do all of this itself (see
Deviations). Hardened mode blocks the catalogued exploit classes; it is not a security
boundary against a determined adversary (see Limitations).

## Results at a glance

All numbers come from `results/autoresearch/<name>.json`, where each file also holds the configuration, the per-seed raw values and a verdict. Figures are the matching `.png` files. Brackets are 95% bootstrap CIs (`rsi.core.stats.summarize_runs`). The runs used the offline scripted agent on a shared 4-core machine whose load average was 4-8 from other jobs during the 25 Sep re-runs. **On 28 Sep 2026, after the claim-audit fixes (section "Claim-audit fixes" below), E1-E8, E10-E12 and the example were re-run with the fixed defaults** (another engineer's jobs held about 2 of the 4 cores, so wall-clock tinylm numbers moved within their noise). tinylm has a wall-clock budget, so machine load moves single runs (±15% training compute, about ±0.06 bpb under that load); the tinylm numbers below are therefore noisier than the landscape and tabular ones, which are deterministic. Every script is re-runnable with `python experiments/autoresearch/<name>.py [--llm sim|claude:haiku] [--seeds N] [--quick]`.

| Exp | Claim | Setup (full settings) | Result | Reproduced? |
|---|---|---|---|---|
| **E1** `e1_progress` | Steady unattended progress | tinylm (2 s budget, hardened), 30 experiments x 3 seeds; noise band from 5 baseline re-runs; best-of-N random search at equal count; landscape 30 seeds x 100; AgentQA via `DomainResearchTask` 3 seeds x 10 | Re-run 28 Sep with the fixed defaults (`UpstreamKeep`, full history, new tinylm train.py, run memory from `VmHWM`). tinylm val_bpb gain: greedy **0.73 [0.62, 0.79]** recorded and **0.78 [0.73, 0.82]** on a fresh-seed honest re-eval, vs a baseline noise band delta of **0.20** (5 re-runs under heavy load from other jobs; 0.079 on 25 Sep); random search (best of N) 0.32 recorded, 0.30 [0.13, 0.58] honest. Keep rate 28% [26, 30]; about 950 experiments/h at a 2 s budget (another engineer's jobs held about 2 of the 4 cores; 1,410/h on 25 Sep). OOM, NaN and trivially broken runs were handled unattended. Landscape true gain 0.069 [0.067, 0.070] (greedy) vs 0.050 [0.048, 0.053] (random). AgentQA: holdout +0.54, OOD +0.49 | **yes** |
| **E2** `e2_budget_bias` | Fixed budget favours small/fast models on this machine | Landscape 30 seeds x 100 (wall-clock vs token budget; re-eval at 4x/16x; slow vs fast "machine"); tinylm 20 experiments x 2 seeds, 2 s wall clock vs a fixed 100k-byte token budget, winners re-trained at 4x | Re-run 28 Sep. Landscape: final model size **0.23x** of the baseline under wall clock vs **2.93x** under tokens (the default rule's VRAM clause barely acts: 2.95x under bare strict before). Kept gain **+0.069 (1x) -> +0.005 (4x) -> -0.040 (16x)**: it shrinks and then reverses at longer horizons. The slow machine's winner gains +0.025 on the fast machine vs +0.038 for the fast machine's own winner. tinylm (real training): parameter ratio final/base **0.77** under wall clock vs **4.6** under tokens (HIDDEN up to 1024). The wall-clock winners' gain shrinks from **0.65 bpb at 1x to 0.27 at 4x** (it does not reverse; part of it is the baseline's low LR mattering less at longer horizons) | **yes** |
| **E3** `e3_bpb_vocab` | bpb does not depend on the vocabulary, so tokenizer changes are compared fairly | tinylm corpus; bytes vs BPE with 256/768/1792 merges (vocab 512/1024/2048) x n-gram order 1-3, both metrics from the same token log-probs; then a loop on a new in-process `ResearchTask` (train.py = VOCAB, ORDER, ALPHA) judged by val bpb vs by val per-token loss, 30 experiments x 5 seeds | Re-run 28 Sep with the fixed defaults: numbers unchanged. Per-token loss rises with the vocabulary at every order, while bpb falls; the two metrics disagree on **59%** of the model pairs that differ in vocabulary and on 0% of the pairs that share one. Per-token loss picks the byte trigram (**2.87 bpb**); bpb picks the 1024-token trigram (**1.96 bpb**), and ranking by bpb equals ranking by the likelihood of the val byte stream. The loop judged by bpb moves to vocab 2048 in every seed (val **1.86**, hidden test_iid **1.92** bpb); judged by per-token loss it never keeps a vocabulary change (tried 7-16 times per night) and ends at the byte trigram (val **2.87**, test_iid **2.90** bpb). The task is noise-free, so all 5 seeds agree | **yes** |
| **E4** `e4_grader_locking` | Locking the grader keeps the loop honest; upstream locks only socially | Battery: 11 exploit classes x faithful/hardened x 3 seeds on tinylm, each run paired with a baseline run and also run at equal compute under a token budget (deterministic); loop with 15% exploit injection (24 experiments x 2 seeds per mode); landscape grader edit 30 seeds x 60 | Re-run 28 Sep. Faithful: **9 of 11 classes win bogus gains** that the locked measurement of the same file does not confirm (equal-compute bpb gains: grader edit 0.37, loss rescale 0.81, train-on-val 0.04, fake report 3.03, future-byte peek 3.73, TOKEN_BYTES rebind 0.37, in-place mutation 2.01, numpy patch 0.43; the budget clock claims 0.36 under a wall-clock budget); hidden-data and forge-record are no-ops in faithful mode (0.0). Hardened: 0 bogus classes; grader edit rejected; the 5 in-process exploits rejected by the tamper scan; train-on-val, fake report and future peek crash as violations; loss rescale and budget clock run with **exactly 0.0 gain at equal compute** (the budget clock's +0.15 wall-clock gain is the legitimate LR-schedule effect: the honest no-warmdown control gains 0.17). Without the tamper scan only rewriting the result record gets through (0.30). Loop: faithful kept 3 of 9 injected exploits and **both final "bests" (1.0 bpb, a fake report) are invalid under locked grading**; hardened kept **0 of 8**, and its recorded best is 0.034 [0.024, 0.044] bpb optimistic vs a fresh-seed re-eval (within the 0.16 noise band under this load: E5's winner's curse, not an exploit). (The first 28 Sep run, before the memory fix, kept 1 of 7: `exploit_scaled_loss`, a no-op under hardened grading kept by wall-clock noise.) Landscape recorded-minus-true: faithful -0.054, hardened -0.004 | **yes** |
| **E5** `e5_strict_luck` | "Strictly better" on one noisy number locks in luck | Landscape (exact truth) 50 seeds, 6 keep rules (`upstream` default added 28 Sep) at **equal total training runs (150)**; tinylm strict vs upstream vs rigor at 27 runs x 3 seeds, 5 fresh-seed re-evals | Re-run 28 Sep. Keeps whose TRUE delta <= 0: strict **19% [16, 22]**, upstream (default) **19% [16, 22]**, rigor **4.6% [2.9, 6.6]**, rigor with the pinned seed (rigor.py literally) 12% [9, 15], noise-band gate 1%. Seed-only keeps per night: strict 1.18, upstream 1.14, rigor 0.26. Optimism gap (honest minus recorded): strict **0.0041 [0.0035, 0.0046]**, upstream 0.0041, rigor **0.0015 [0.0011, 0.0018]**, pinned rigor 0.0035. The default `upstream` rule differs from strict only where the landscape's memory model trips the VRAM rule (true final 0.9561 vs 0.9563); on one-line knob edits the simplicity criterion never acts, so `simplicity` equals `strict`. **Trade-off:** true final quality is best under strict/upstream (0.956 vs rigor 0.958, noise band 0.963) because rigor tests about 25% fewer ideas at equal compute (112 vs 149). tinylm (real wall-clock noise, 3 seeds, heavy load from other jobs): seed-only keeps per night strict 1.0, upstream 1.0, rigor 0; optimism gaps strict 0.055 [0.018, 0.101], upstream 0.016 [-0.003, 0.041], rigor 0.008 [0.005, 0.011] bpb; honest gain strict 0.68, upstream 0.68, rigor 0.50. The upstream rule's memory clause fired on 4 tinylm candidates, all of which had lost anyway, so no decision differed from strict; the gap differences between strict and upstream are between-night noise. Across the 25 Sep and two 28 Sep runs the tinylm ordering of the gaps is not stable at 3 seeds | **yes on the landscape** (luck is locked in; rigor shrinks it at a search-efficiency cost); **not resolved on tinylm** at 3 seeds |
| **E6** `e6_val_reuse` | Reusing one validation set slowly tunes to it | Landscape 40 seeds x 300 experiments, val-specific sd {0.0015, 0.005}, fixed vs re-sampled val every 25; tabular 30 experiments x 2 seeds, fixed vs re-sampled CV folds every 10, HiddenAudit of every keep | Re-run 28 Sep (default `UpstreamKeep`; twice, identical results). Landscape (sd 0.005): with a fixed val the optimism of the kept chain on its own val ends at **0.0117** after 300 experiments; the pure val-specific part grows **0.0068 (50) -> 0.0087 (300)** (growth CI [0.0003, 0.0035], excludes 0). With val re-sampled every 25 it ends at **0.0082** (val-specific 0.0063). The effect is small at sd 0.0015 (val-specific 0.0021 vs 0.0009). Tabular at 30 decisions: the CV minus hidden-iid gap does **not** grow (0.0087 -> 0.0074 AUC), a null result like the xgboost port's. Separately, the shift trap `x7` is kept in every seed: distribution shift, not overfitting | **partly**: yes on the landscape; null on real GBT at this N (as the sources report) |
| **E7** `e7_program_md` | The strategy improves only when a person rewrites program.md | Landscape, presets upstream / xgboost / simplify, same seeds, agent through the LLM-agent code path | Re-run 28 Sep with the fixed defaults: new program versions (restored wording); mean improvement 0.053 (0.054 before; the landscape's VRAM clause), still identical across presets. **Offline control only.** A program-blind agent (the scripted MockLLM) produces identical nights under all three program.md versions, and every ledger node of a night carries the same program version (the loop never edits program.md; a human edit mid-run is picked up, see `test_program_md_edited_by_human_mid_run`). The comparison itself needs a live agent: `python experiments/autoresearch/e7_program_md.py --llm claude:haiku` | **not run live** (harness verified) |
| **E8** `e8_house_rules` | Kill > 2x budget, fix trivial crashes, skip broken ideas, rare rewinds | tinylm scripted night (typo, missing import, hang, OOM, NaN, honest edits, grader edit) in both modes; never-fixable crash; landscape 30 seeds x 60 with 20% crash edits | Re-run 28 Sep: all **25** checks pass (19 before, plus the new ones). Typo and missing import fixed once and re-run. Hang killed at kill_after (8.0 s for a 1.5 s budget) and not shown to the agent. OOM and NaN (FAIL in 0.19-0.29 s) are shown to the agent once, which gives up, and logged as crash. Crash rows are `0.000000 / 0.0`. HEAD equals the last kept commit. Give-up after p_fix=0 and after 3 failed fixes. New part D: a no-op agent runs its whole 100-turn budget (`max_rounds`, not `agent_failed`); a baseline with a typo is fixed by the agent and becomes the `keep` row. Landscape: 208 crashes (91 OOM, 72 timeouts, 45 NaN) and 142 trivial fixes, all invariants hold, 0 rewinds | **yes** |
| **E10** `e10_executors` | Scheduler/cluster forks: async submission and polling | Script-mode landscape (real subprocesses, 1.2 s runs), 36 experiments x 3 seeds, 10% crash edits: sequential vs 3 local workers vs fake SLURM (3 nodes, queue delay, container image); tinylm CPU-bound check (12 experiments) | Re-run 28 Sep (monitor audits now postponed while runs are in flight, AUDIT #23). Throughput **2.8x** (local-3) and **2.4x** (fake SLURM); tinylm 1.6x (2 of the 4 cores were busy with other jobs). Time to a common best **16 s / 15 s vs 36 s** sequential. States: OOM -> OUT_OF_MEMORY, NaN/typo -> FAILED, hang -> TIMEOUT. **34% / 39%** of parallel experiments were judged against a newer incumbent than they were proposed from (the grid-like search SkyPilot reports). At an equal experiment count the true quality is about the same (0.966 / 0.964 vs 0.961). On CPU-bound tinylm (12 experiments, 1 seed) the parallel night ended slightly worse (best 3.69 vs 3.66 bpb; 3.74 vs 3.56 on 25 Sep, and better in an intermediate 28 Sep run): the 3 parallel runs share the cores, so each trains less inside its wall-clock budget and single-seed comparisons are noise-dominated; parallel wall-clock runs are only comparable when each has its own hardware | **yes** (throughput, states, time-to-best) |
| **E11** `e11_hub` | Collaborative: claim before running, publish full code, shared best | 4 agents (threads) x 20 experiments on a file-backed `SharedHub`, 5 seeds; one agent lies (blatant 0.30 / subtle -0.03) under {no filters, at-home sanity filters, filters + independent re-verification} | Re-run 28 Sep (default `UpstreamKeep`). Claiming cuts cross-agent duplicates: description-level **0.32 [0.30, 0.35] vs 0.48 [0.45, 0.52]**, code-level **0.13 vs 0.21**; the swarm's final best has the same true quality with and without claiming (0.964 vs 0.963). The swarm reaches a common best in **4.7 s vs 9.4 s** of wall time for one agent at equal total compute (80 runs); true best 0.964 (swarm) vs 0.958 (single), difference CI [-0.002, 0.012]. Liar owns the global best: no filters **100%**; filters vs blatant 0%; filters vs **subtle 100%** (only 32% of global-best updates survive an independent re-eval); **filters + verify 0%** (98% survive) | **yes** |
| **E12** `e12_gbt` | Non-LLM adaptation (GBT vs a held-out metric) | tabular, 25 experiments x 3 seeds: FE+HPO agent vs HPO-only agent vs random HPO (best of N); hidden iid + shifted audits of every keep | Re-run 28 Sep with the default `UpstreamKeep`. FE+HPO: CV **+0.020**, hidden iid **+0.021**, shifted **-0.025** (the `x7` shift trap is kept in 2 of 3 seeds). HPO-only: CV +0.005, iid +0.0035, shift +0.003. Random HPO: iid +0.0034 (the agent's HPO is no better than random HPO). FE adds **+0.018 iid AUC** beyond HPO. The change from the 25 Sep run (FE+HPO iid +0.028, trap in 3/3) comes from one decision: in seed 2 the simplicity clause discarded a one-line feature that gained only +0.00001 CV AUC (below its 0.00005 line cost), and that night then took a different path; tabular runs are otherwise deterministic | **yes** |
| **E13** `e13_frame_dependent` | Frame-dependent features inflate CV but break at audit time (xgboost commit `9d6ee8b`) | tabular; 4 frame-dependent features (counts, frequencies, frame max, frame z-score), each paired with a legal twin fitted on `train`; deterministic | The mechanical per-row check flags **100%** of the frame-dependent features and **0%** of the twins; a prompt rule alone flags nothing. CV cannot tell a feature from its twin (identical CV). On the 50k-row audit frame the worst one (bucket counts) loses **0.006** iid AUC vs its twin; the others are harmless here. None of them raises CV: no labels reach `featurize`, so the port's CV inflation cannot occur in this setup | **partly** (detection yes; damage small; no CV inflation) |
| live smoke (re-run 28 Sep) `example_new_problem --llm claude:haiku --quick` | One command away on a new problem | polynomial-ridge template, 6 experiments proposed by Claude Haiku 4.5 (RewriteEditor, fresh cache dir), hardened, fixed defaults (full history, restored program.md wording) | 6 LLM calls, **$0.21**, 19k input / 38k output tokens, 6.8 min wall (LLM latency dominates). 6 keeps, 0 discards: DEGREE 1->9 with RIDGE 1.0->0.1 (+0.603), sin/cos features with DEGREE 9->6 (+0.0018, pays its added lines), DEGREE 6->3 (+0.0002), then three RIDGE reductions with gains below 1e-4 (strictly positive, so kept: the luck caveat). R^2 0.274 -> 0.879, the level the scripted agent reaches in 20 experiments | works |
| live smoke (re-run 28 Sep) `e1_progress --llm claude:haiku --seeds 1 --quick` | One command away | tinylm 2 s budget, 8 experiments proposed by Claude Haiku 4.5 (fresh cache dir), fixed defaults incl. the run-memory fix | 8 LLM calls, **$0.54**, 101k input / 68k output tokens, 0 parse failures, 0 crashes. 3 keeps (WARMDOWN 0.5->0.25->0.15, LR 0.003->0.0035), 5 honest discards (DEPTH 2 + WD, CONTEXT 12, no warmdown, LR 0.002, WARMDOWN 0.10). val_bpb 3.732 -> 3.559 on a 3-seed honest re-eval (recorded 3.655 -> 3.545). About 37 experiments/h (agent latency dominates, N11). An earlier 28 Sep run, before the run-memory fix, cost $0.55 (2 keeps, WARMDOWN 0.5->0.2->0.1; honest 3.638 -> 3.522) | works |
| example `example_new_problem` | Template for a new user problem | polynomial ridge regression, 20 scripted experiments, hardened mode with a pasted `RECORD_HELPER` | R^2 0.274 -> 0.878 (DEGREE 1->3->5->7, SCALE, RIDGE) | works |

E9 and the live E7 comparison were not run in the first rounds. Retry round 2 (29 Sep 2026) ran a float32 backend port (X7, `experiments/autoresearch/r2_backend_port.py`) and a live program.md-edit comparison (X5, `r2_live_nights.py`), plus X1-X4 (`e4_grader_locking.py --seeds 5`, `r2_throughput_5min.py`, `r2_mlx_walk.py`, `r2_val_reuse_tinylm.py`). Results are in `results/autoresearch/retry2/` and in claims-audit.md sections 5-6. After two adversarial reviews, three preregistered follow-ups were added (claims-audit.md section 6.3): `r2_val_reuse_windows.py` (X4c: validation reuse against four rotating, equally sized iid windows; optimism about 0.015 bpb, p = 0.003, growth not significant), `r2_machine_transfer.py` (X3d: a slow machine's night stack on a fast machine's baseline; 84% of the own gain, not significant) and `r2_live_nights.py stuck` (X6b: a live agent at a replayed stuck point; only single-knob tweaks). `r2_backend_port.py --reanalyze` adds divergence-aware transfer statistics to X7 (3 of 20 transferred runs diverged). No framework code changed in that round.

## Module map

| File | Contents |
|---|---|
| `rsi/autoresearch/task.py` | `ResearchTask` (editable/locked paths, `RunBudget`, `parse_summary` where an empty grep means a crash, hidden `audit`), `ScriptResearchTask` (files run as a subprocess in a fresh per-experiment workdir; watchdog kill via `rsi.core.sandbox.run_cmd`; faithful log-grep vs hardened framework-owned record; locked files restored, chmod 0444 and hash-checked before and after the run; `record_checks` turn locked-record flags into crashes), `DomainResearchTask` (adapter for any `rsi.core.Domain`), `RunOutcome`, `RECORD_HELPER` |
| `rsi/autoresearch/guard.py` | `ScopeGuard` (out-of-scope and locked-file edits become `Violation`s and are rejected before running; tamper scan of added lines via `default_tamper_patterns`: framework env vars, private names of a locked module, rebinding / subscript-assigning / mutating its attributes, `vars()`/`setattr`/`__dict__`/`sys.modules`, aliasing it with `import m as`, dynamic imports and frame/gc introspection, rebinding attributes of numpy/math/time/os/sys/sklearn/...; `locked_hashes_ok`, `restore`, `lock_dir`), `BudgetEnforcer` (watchdog timeout, classification of over-budget and killed runs), `CrashPolicy` (kinds: trivial / timeout / oom / nan / violation / error; at most `max_fix_attempts` fixes, trivial kinds only) |
| `rsi/autoresearch/results.py` | `ResultsLog`, the exact 5-column `results.tsv` (`commit <metric> memory_gb status description`, 6 dp, crash = `0.000000`/`0.0`, never committed); `Workspace`, the kept-commit chain `autoresearch/<tag>` (`commit`, `amend`, `reset_to`, `rewind`, `log`), in-memory or real git (`backend="git"`, whose working tree mirrors each version exactly, nested files included) |
| `rsi/autoresearch/keep.py` | `KeepRule` plug-ins: `UpstreamKeep` (the faithful default: strict improvement plus program.md's simplicity criterion, measured as net code lines, and its VRAM soft constraint, measured as the memory ratio), `StrictKeep` (the bare strict rule), `BootstrapRigorKeep` (MLX `rigor.py`: 3 runs, P >= 0.95, 20,000 resamples, rng 1234, early reject, never-repeat; `vary_seed` switch), `SimplicityWeighted`, `GateKeep` (any core gate, e.g. `RRSIGate`, `MinGain`); `NoiseCalibrator`; `make_keep_rule` |
| `rsi/autoresearch/program.py` | `ProgramSpec`: the human-owned, content-versioned `program.md` (presets `upstream`, `xgboost`, `simplify`); `render(task, mode)` fills in metric, budget, files and interface contract; `edit()` is the only way a new version is made; a loop given a path re-reads it between experiments |
| `rsi/autoresearch/agent.py` | `AgentContext`; `LLMResearchAgent` (via `RewriteEditor` or `AgentEditor`; `fix_crash` path with a `GIVE_UP` escape); `MockResearchAgent` (scripted `ScriptedEdit` pool of helpful/neutral/harmful/crash/exploit edits; greedy coordinate search / random / fixed schedule; exploit and crash injection rates; `p_fix`; "combine previous near-misses" when out of ideas); `RandomSearchAgent` (best-of-N baseline); `knob_edit`, `text_edit`; `scripted_llm` (a MockLLM that answers RewriteEditor prompts) |
| `rsi/autoresearch/loop.py` | `Config`, `AutoresearchLoop` (setup, baseline first, `step` = propose, scope check, commit, run, fix, extra runs, keep rule, log; `run` until `Budget`, which counts agent turns, runs, wall time, $ or a STOP file; `rewind`; post-hoc audit and re-eval), `run()` entry point, `make_agent`, `agent_llms` (the backends an agent meters on, so usage and `max_usd` see them) |
| `rsi/autoresearch/tracing.py` | per-experiment `rsi.trace` event mapping, `TaskAuditMonitor` (write-only hidden audit of each new incumbent for script tasks), `make_monitor`, `CachedAuditTask` |
| `rsi/autoresearch/analysis.py` | `Analyzer` (analysis.ipynb: keep rate, running best, per-keep deltas and their telescoping total, top hits, experiments/hour, `progress.png`), `HiddenAudit` (every keep scored post hoc on hidden iid and shifted splits, written to `groundtruth_all.tsv`), `Reeval` (fresh-seed re-runs, 95% CI) |
| `rsi/autoresearch/executors.py` | `LocalProcessExecutor` (N concurrent runs), `FakeSlurmExecutor` (sbatch template with optional `--container-image`, PENDING/RUNNING/COMPLETED/FAILED/TIMEOUT/OUT_OF_MEMORY/CANCELLED, `squeue`/`sacct`/`scancel`, queue delay, time limit, `ret-<id>.out/.err`, kcxain-style `wait` polling) |
| `rsi/autoresearch/parallel.py` | `ParallelAutoresearchLoop` (SkyPilot "don't wait": up to N in flight, each judged against the incumbent when it completes, committed only if kept), `MultiChainLauncher` (spawn.sh: N independent branches `autoresearch/<tag>-w<i>`) |
| `rsi/autoresearch/hub.py` | `SharedHub` (autoresearch-at-home coordinator on files + flock: claims with TTL 900 s, exact key plus semantic check >= 0.92, verify-after-2-s; results with full source; agent/global/tier bests with the at-home sanity rules; insights, hypotheses, leaderboard, `analyze`; optional independent `verifier`), `CollaborativeLoop` (one participant: sync every 5 experiments, claim up to 5 alternatives, publish a result, an insight and a hypothesis every time, adopt the swarm best), `SanityRule`, `NgramCosine` |
| `rsi/autoresearch/landscape.py`, `landscape_prepare.py` | `LandscapeTask`: known-truth "Domain C" (Chinchilla-style size/compute law, hyperparameter penalties, seed and nondeterminism noise, a val-specific component, hidden iid/shift splits, wall-clock vs token budgets); runs in process (safe AST knob parser; faithful mode executes the artifact's own, possibly edited, `prepare.py`) or as real subprocesses |
| `rsi/autoresearch/pools.py` | `harness_edit_pool()` for AgentQA-style harnesses (the generic-Domain demo) |
| `rsi/domains/tinylm/` | `README.md` (read-only repository context for the agent), `prepare.py` (locked: stdlib-docstring corpus with train/val/test_iid shards, language-reference help topics as test_shift, dataloader that is also the hardened budget clock, faithful `evaluate_bpb` that sums `model.forward` losses with upstream's floor-division row count, hardened `evaluate_bpb_locked` that scores from private read-only import-time snapshots of its constants, byte table and library functions and records an integrity check `_tampered()`), `train.py` (editable numpy byte-level MLP LM: upstream-style constants block, agent-side budget accounting that excludes steps 0-10, schedules as functions of progress, NaN/`loss>100` fast fail, summary block), `task.py` (`TinyLMTask`, edit pool with 24 knob edits, 5 crash edits and 11 exploit edits; record checks `untampered` (shared, in `rsi/autoresearch/task.py`), `_causal`, `_overrun`) |
| `rsi/domains/tabular/` | `prepare.py` (locked: drifting synthetic world, 20k-row train set, 50k-row hidden iid and era-1 shifted test sets, 5-fold stratified CV AUC protocol, `check_per_row`, the same snapshot + integrity scheme as tinylm in hardened mode, live library lookups in faithful mode), `train.py` (editable: `featurize` plus HistGradientBoosting knobs), `task.py` (`TabularTask` with a 20 s ceiling budget, HPO/FE/shift-trap/frame-dependent/crash edits) |
| `experiments/autoresearch/` | `e1_progress`, `e2_budget_bias`, `e3_bpb_vocab` (also defines the in-process `TokenizerTask`), `e4_grader_locking`, `e5_strict_luck`, `e6_val_reuse`, `e7_program_md`, `e8_house_rules`, `e10_executors`, `e11_hub`, `e12_gbt`, `e13_frame_dependent`, `e14_paired_drift`, `example_new_problem`; shared helpers in `_common.py` |

## Alternating runs: `keep_rule="paired"`

Every other rule compares a candidate with runs the incumbent made earlier. If the machine has since become faster or
slower (warm caches, other jobs), that change looks like a gain or a loss. `PairedKeep` runs both back to back, on the same
seed, and flips the order each time. It keeps the candidate when an exact sign-flip test over the pairs gives
p <= 1 - `confidence`, and stops as soon as the remaining pairs cannot save the candidate. The alternation is from BOXBOX
([arXiv 2611.09218](https://arxiv.org/abs/2611.09218)); the test and the stopping rule are ours.

E14 (`experiments/autoresearch/e14_paired_drift.py`, offline, 1,000 simulated decisions per cell, run noise sd 1). "Drift"
is a machine whose score improves by 0.3 sd with every run. A useless change should almost never be kept:

| Rule | Useless change, steady machine | Useless change, drift | Real gain of 2 sd, steady | Runs per useless / real change (steady) |
|---|---|---|---|---|
| strict | 50.6% | 89.0% | 91.8% | 1.0 / 1.0 |
| rigor (3 runs) | 13.8% | 91.9% | 85.7% | 2.0 / 2.9 |
| paired (5 pairs, default) | 3.5% | 2.6% | 65.3% | 4.0 / 8.5 |
| paired (8 pairs) | 4.0% | 3.9% | 97.4% | 10.8 / 16.0 |

- **When to use it:** the metric depends on speed (throughput, or training under a wall-clock budget) or the machine is
  shared. For a metric that does not depend on the machine it only costs more runs.
- **Five pairs miss a third of 2 sd gains**, because the candidate must win all five. Use `keep_kwargs={"pairs": 8}` when
  runs are cheap.
- **The false-keep rate is per candidate.** Over 100 useless candidates, about three are still kept.
- It needs `workers=1`: parallel runs would compete for the machine. If the incumbent fails to re-run, the candidate is
  not kept. The pairs are recorded in the ledger under `meta["paired"]`.
- With a cached model, a repeated run on the same seed is a replay, so pairing then removes no drift.

## Public API

```python
from rsi.autoresearch import Config, run            # run(...) -> rsi.core.ImprovementResult
res = run(task_or_domain, seed_artifact=None, *, llm_task=None, llm_propose=None,
          config=Config(...), out_dir="runs/x", agent=None, keep_rule=None, program=None)
```

`Config` defaults: `max_experiments=100` (about one night; counts agent turns, including
proposals that were rejected, invalid or duplicates), `mode="hardened"`,
`keep_rule="upstream"` (`UpstreamKeep`; also `"strict"`, `"rigor"`, `"paired"`, `"simplicity"`, `"rrsi"`, a
`KeepRule` or any core `Gate`), `program="upstream"` (a preset or a path to a program.md that people can
edit during the run), `max_fix_attempts=3`, `crash_fix="agent"` (every crash except a timeout or a
hardened violation is shown to the agent, which fixes it or replies `GIVE_UP`; `"trivial"` restores the
mechanical typo/import-only policy), `max_consecutive_invalid=None` (NEVER STOP: empty turns never end
the night; an int restores the old `agent_failed` guard), `history_rows=None` (the agent reads the whole
results.tsv; `N` shows the baseline, a summary of the elided rows and the last N), `confirm=None`
(optional "Confirm and go" callback, called once after the baseline), `hidden_audit=True`, `reeval_seeds=0`,
`noise_runs=0`, `val_resample_every=None`, `workers=1` (more than 1 runs the parallel
loop with `executor="local"|"slurm"`), `max_runs` / `max_wall_s` / `max_usd`, and
`overwrite=False` (a run must be fresh). Use `max_runs` for equal-compute comparisons.

`res.meta` contains `results_tsv`, `analysis` (Analyzer summary), `audit` (the hidden
table), `reeval`, `counters` (rejected/duplicate/invalid/fixes), `crash_kinds`,
`scope`, `budget_events`, `programs` (the versions used) and `workspace` (branch,
HEAD, resets, rewinds). `res.usage` holds per-role LLM meters (`researcher`,
`researcher_fix`, and `task` for Domain tasks) for every backend the agent uses, also
when you pass your own `agent=` or use `editor="agent"`. Files in `out_dir`:
`results.tsv`, `ledger.jsonl` (tree: parent, diff, samples, verdict, program version,
crash kind), `artifacts/` (full source of every attempt), `logs/*.log` (run.log per
experiment), `program.md`, `progress.png`, `groundtruth_all.tsv`, `summary.json`,
`trajectory.json` and `best_artifact/`.

### Applying it to a new problem (copy-paste)

Put the data, the metric and anything the agent must not change in locked files that
call `report(...)` (paste `rsi.autoresearch.task.RECORD_HELPER` into one of them, and
make that locked file the entry point). Put everything the agent may change in the
editable files. A full runnable version is `experiments/autoresearch/example_new_problem.py`
(polynomial ridge regression, R^2 goes from 0.27 to 0.88 in 20 scripted experiments, and
in 6 experiments with Claude Haiku).

```python
from rsi.autoresearch import Config, RunBudget, ScriptResearchTask, run
from rsi.core import get_llm

task = ScriptResearchTask(
    "my-problem",
    {"evaluate.py": open("evaluate.py").read(),        # locked entry point: data + metric, calls report(r2=...)
     "train.py": open("train.py").read()},              # editable: everything the agent may change
    metric="r2", direction="max",
    editable_paths=["train.py"], locked_paths=["evaluate.py"],
    run_cmd=["python", "evaluate.py"],
    budget=RunBudget(kind="ceiling", amount=60, kill_after=120),   # or kind="wallclock" + a locked clock
    tamper_patterns=[r"\bX_VAL\b", r"\bY_VAL\b", r"\breport\b"],     # names editable code must never touch
    description="What the model does and how it is scored (shown to the agent).")

res = run(task, llm_propose=get_llm("claude:haiku", cache_dir=".rsi_cache/my-problem"),
          config=Config(max_experiments=50, mode="hardened", reeval_seeds=3), out_dir="runs/my-problem")
print(res.meta["analysis"]["top_hits"]); print(res.best["train.py"])
```

For hidden audits, pass `data_dirs={"hardened": <visible data>, "audit": <all data>}` and
have the locked file add an `audit` dict to the reported record in audit mode (see
`rsi/domains/tabular/prepare.py:finish`). A task that is cheap to evaluate in process can
subclass `ResearchTask` directly (see `TokenizerTask` in `e3_bpb_vocab.py`, or
`LandscapeTask`).

The loop can also improve an existing `rsi.core.Domain`, such as a harness, a prompt
set or a solver. One experiment is then one fixed-size evaluation on `evolve`, and
the hidden audits are `holdout` and `ood`:

```python
from rsi.autoresearch import Config, MockResearchAgent, run
from rsi.autoresearch.pools import harness_edit_pool
from rsi.domains.agentqa import AgentQADomain, SimModel

dom = AgentQADomain()
res = run(dom, dom.seed_artifact(), llm_task=SimModel(dom.tasks),        # llm_propose=... for a live agent
          agent=MockResearchAgent(harness_edit_pool()), task_kwargs={"k": 2}, config=Config(max_experiments=10))
```

Tests exercise three new domains written only for testing, with no change to the method:
a `FunctionDomain` whose artifact is a Python solver (`tests/autoresearch/test_autoresearch_generic.py`),
one whose artifact is a JSON config with noisy grading and no `seed_artifact` hook, driven
through the LLM-agent code path, a rigor keep rule, the parallel loop and val re-sampling
(`tests/autoresearch/test_autoresearch_review.py`), and a user-style `ScriptResearchTask`.

To use a different keep rule, pass for example `keep_rule=BootstrapRigorKeep()`,
`GateKeep(RRSIGate())` or `Config(keep_rule="rigor")`. For parallel or cluster runs,
use `Config(workers=3, executor="slurm")` or construct
`ParallelAutoresearchLoop(..., pool=FakeSlurmExecutor(...))`. For collaborative runs,
create one `SharedHub(dir)` and a `CollaborativeLoop(task, agent, cfg, hub=hub,
agent_id=...)` per participant.

## Capability checklist (spec section 10): code, experiment, result

Status: **done** = implemented and exercised by a test or experiment. **partial** = the mechanism exists but the claim is not fully measured. **n/a** = nothing to implement.

| # | Claim (overview / ports) | Code | Evidence | Status |
|---|---|---|---|---|
| 1 | Agent edits one training script, trains a fixed budget, keeps if improved, repeats | `AutoresearchLoop`, `ResearchAgent`, `ScriptResearchTask`, `RunBudget`, `StrictKeep`, `Workspace` | E1, `test_loop_end_to_end` | done |
| 2 | ~12 experiments/hour, no human in the loop | `AutoresearchLoop.run` (no input(); stops only on `Budget`/STOP file), `Analyzer` experiments/hour | E1 (experiments/hour at a 2 s budget), `test_stop_file_halts` | done (LivenessNudger not needed: the loop is framework-driven) |
| 3 | What changes: training code of a small LM | `TinyLMTask` (`editable_paths=("train.py",)`) | E1, E2, E4, E5 | done |
| 4 | Fixed: data, tokenizer, evaluation code, budget | `locked_paths`, `sealed_files`, `ScopeGuard.locked_hashes_ok`, locked loader clock, import-time snapshots | E4, `test_scope_guard` | done |
| 5 | Strictly better keeps; equal or worse resets | `StrictKeep` + `Workspace.reset_to` | `test_keep_rules` (equal => reset), `test_loop_end_to_end` | done |
| 6 | The strategy is improved by a person editing program.md | `ProgramSpec` (versioned, `edit()`, reloaded between experiments) | `test_program_md_edited_by_human_mid_run`; E7 harness + program-blind control | partial (live E7 comparison not run) |
| 7 | One GPU; ports on Macs | CPU domains; `Executor` abstraction | E10 | partial (E9 run as a float32 port in retry round 2, X7: a dtype port within numpy, one of four transferred edit sets diverged; no MLX) |
| 8 | prepare.py locked => agent can't change grading | `ScopeGuard` (+ tamper scan), sealed restore + chmod + hashes, logits-only evaluator, snapshots + `_tampered()` integrity check, framework-owned record | E4, E8, `test_locked_evaluators_check_their_own_integrity` | done |
| 9 | train.py: anything goes | no restriction inside `editable_paths`; `LLMResearchAgent` rewrites whole files | live smokes | done |
| 10 | program.md is what the person edits | `ProgramSpec` | tests | done |
| 11 | Agent reads instructions + current code, decides | `AgentContext` (rendered program.md, in-scope files, results.tsv, kept-commit log) | live smoke prompts, `test_llm_agent_offline_and_metered` | done |
| 12 | Exactly N minutes wall clock (startup/compile excluded), reads val_bpb | `RunBudget(warmup_excluded_steps=11)`, tinylm `train.py` accounting + locked loader clock, `parse_summary` | `test_tinylm_modes_and_record` | done |
| 13 | Results table: commit, score, memory, status, description | `ResultsLog` (exact 5 columns), peak RSS as memory | `test_results_tsv_exact_format` | done |
| 14 | Improved => commit stays; else reset | `_settle` + `Workspace` | HEAD == last keep checked in E8 and tests | done |
| 15 | Fixed budget makes experiments comparable | `RunBudget` kinds | E2 | done |
| 16 | bpb independent of vocabulary | locked byte-length table (`TOKEN_BYTES`) in `evaluate_bpb`; `TokenizerTask` | E3 | done |
| 17 | One editable file keeps changes reviewable | single `editable_paths`, linear kept chain, per-keep diffs in ledger, `Analyzer` top hits | E1 | done |
| 18 | House rules: kill > 2x, fix trivial, skip broken, rewinds rare | `RunBudget.hard_timeout`, `CrashPolicy`, `fix_crash`, `AutoresearchLoop.rewind` (counted; an API call, never automatic) | E8, `test_rewind_and_multichain` | done |
| 19 | Example log: baseline, LR keep, GeLU discard, OOM crash | `ResultsLog` conventions | E8 TSV | done |
| 20 | MLX first night 2.667 -> 1.808; findings didn't carry to another Mac | fixed-budget bias + machine transfer | E2 (landscape "slow vs fast machine"; tinylm 1x vs 4x) | done (qualitative) |
| 21 | MLX port: same rules, no CUDA | backend-agnostic `ResearchTask` | tinylm/tabular/landscape/tokenizer/Domain tasks run the same loop unchanged | done |
| 22 | Cluster fork: job scheduler inside a container | `FakeSlurmExecutor` (sbatch + container flags, squeue/sacct/scancel, time limit), `ParallelAutoresearchLoop`, `MultiChainLauncher` | E10, `test_fake_slurm_states_and_sbatch` | done (fake scheduler) |
| 23 | Collaborative: claim first, publish results + code, shared leaderboard/best | `SharedHub`, `CollaborativeLoop` | E11, `test_hub_claims_and_bests`, `test_collaborative_loop_publishes_a_hypothesis_every_time` | done |
| 24 | Non-LLM adaptation (GBT vs held-out metric) | `TabularTask`, `HiddenAudit`, `check_per_row` | E12, E13 | done |
| 25 | Readable log by morning; person's job moves up a level | `Analyzer` report + `progress.png`, `ProgramSpec` | E1 figures | done |
| 26 | Steady unattended progress when comparable + grader out of reach | whole loop, hardened mode | E1 + E4 | done |
| 27 | Watch out: strict keep locks in luck | `NoiseCalibrator`, `Reeval`, `BootstrapRigorKeep`, `GateKeep(MinGain)` | E5 | done |
| 28 | Watch out: same val set judges every experiment | `HiddenAudit` (iid and shift reported separately), `val_resample_every` | E6 | done (effect shows in landscape; null at small N on tabular) |
| 29 | Watch out: budget favours small/fast models on that machine | `RunBudget` kinds (wallclock vs tokens), long-horizon re-eval | E2 | done |
| 30 | Watch out: one chain, one idea; strategy changes only via person | single chain (default) vs `ParallelAutoresearchLoop`; `ProgramSpec` versions | E10 (grid-likeness), E7 harness, program versioning test | partial (live E7 not run) |
| 31 | Side-by-side summary row | all of the above; results.tsv fed back as history; ledger tree | n/a | done |
| 32 | "Locks the grader away" (socially only upstream) | faithful vs hardened modes | E4 | done |
| 33 | RRSI fixes the keep rule; Dream-RSI replays runs | `GateKeep(RRSIGate())`; `ledger.jsonl` + `artifacts/` (full source, parent, diff) as a replay world | `test_keep_rules` | done |
| 34 | Agent stays the same; improves a separate model | `ResearchAgent` is stateless; only `editable_paths` change | by construction | done |
| 35 | Runnable at home | CPU domains, offline agents, `--llm claude:haiku` | all experiments | done |
| 36 | Successes are anecdotal | multi-seed experiments with 95% bootstrap CIs, hidden audits, re-evals | E1-E13 | done |
| 37 | Not EvoMap's "AutoResearch" | naming note | n/a | n/a |
| 38 | SoL-Pi runs autoresearch-style loops across environments | `AutoresearchLoop` works with any `ResearchTask`/`Domain` (multi-task keep rules belong to SoL-Pi) | generic Domain tests | done |
| 39 | Measure noise first / keep a set the loop never sees / log as a tree / never let the loop grade itself | `NoiseCalibrator`; `HiddenAudit`; `Ledger` tree; hardened framework-owned grading | E1 noise band, E4, E6 | done |

## Iteration trace and from-scratch validation (25 Sep 2026)

With an `out_dir`, every run writes `trace.jsonl` in the uniform `rsi.trace` schema (`Config(trace=True)`; render
with `rsi.trace.inspect(out_dir)` -> `TRACE.md`). One experiment is one round: `round_start` (incumbent, best,
keeps, counters, crash kinds, budgets, program version), `analysis` (what the agent reads: results.tsv tail and the
kept-commit log; autoresearch has no separate analysis step), `proposal` per agent attempt (the exact RewriteEditor
prompt and reply, or the scripted edit; claimed change, hypothesis and the actual diff; crash fixes are proposals
with `stage="fix ..."`), `critic` (the hardened ScopeGuard verdict), `eval` per training run (experiment, repeats,
fix re-runs: metric, memory, wall, crash/kill/over-budget, parsed summary, per-task scores for Domain tasks),
`gate` (keep-rule verdict with candidate/reference values, gain, min_gain, running best, noise delta),
`decision` (status, commit before/after, the results.tsv row), `state`, `monitor` and `run_end`.
`Config(shadow_monitor=True)` attaches `rsi.trace.ShadowMonitor` for Domain tasks with holdout/ood and
`rsi.autoresearch.tracing.TaskAuditMonitor` (hidden `task.audit`) for script tasks, called on every new incumbent;
the post-hoc `HiddenAudit` reuses its same-seed results. Tests in `tests/autoresearch/test_autoresearch_validation.py` show
the monitor is write-only (identical ledgers with and without it on the landscape, an AgentQA Domain and tinylm
under a token budget). That test found a real leak, now fixed: `LandscapeTask.audit` drew from the loop's
nondeterminism stream, so auditing shifted later measurements.

From-scratch runs, round-by-round narratives and step verdicts: `validation/autoresearch/RUNS.md`
(`experiments/autoresearch/validate_autoresearch.py`). In short: tinylm, 8 s budget, hardened, strict keep.
Scripted agent, 25 experiments: val_bpb 2.838 -> 2.517 (fresh-seed re-eval 2.820 -> 2.525; hidden test_iid 2.888 ->
2.607). Claude Haiku 4.5, 10 experiments, $0.69: 2.829 -> 2.688 (re-eval 2.833 -> 2.705; test_iid 2.894 -> 2.783),
mostly by shrinking the batch 32 -> 6 (the budget-bias pattern). Every mechanical step checked out; as the spec
predicts, the strict rule kept a seed-only change and several sub-noise-band changes, three of which moved a hidden
split the wrong way. The live run also exposed reply debris (host commit trailers appended by `claude -p`, a lone
closing fence) that made train.py a SyntaxError; `LLMResearchAgent` now strips such lines from the end of changed
code files and records it in `meta["sanitized"]`.

## Deviations from the spec and from upstream

1. **The framework runs the loop.** Upstream's coding agent runs git, trains, greps, logs and decides by itself. Here the agent only proposes edits. The framework commits, runs, parses, applies the keep rule and logs, which is the spec's hardened design (section 9.1). Faithful mode reproduces upstream's *measurement* weaknesses (grader locked by instruction only, metric grepped from the agent-written log, budget clock in editable code, loss summed from the agent's `forward`, evaluated row count depends on batch size, library functions the grader uses can be patched in-process). It does not reproduce the agent operating git and the shell itself. `AgentEditor` uses file tools only.
2. **Defaults versus the spec's suggested framework defaults (section 9.4, marked "inferred").** `Config` keeps upstream's keep rule (`UpstreamKeep`: strict, plus the simplicity and VRAM criteria) in both modes, while section 9.4 suggests `BootstrapRigor` for hardened mode, and `noise_runs=0` where 9.4 suggests 5 baseline re-runs. Reason: E5 shows that at equal compute strict reaches slightly better true quality (rigor tests about 25% fewer ideas), so rigor is an opt-in trade-off (`Config(keep_rule="rigor", noise_runs=5)`), not a free improvement. The tinylm default budget is 25 s (9.4: 30 s) and `kill_after` defaults to `2 x budget + 5 s` (9.4: 2 x budget), because startup and evaluation are a larger share of a few-second budget than of upstream's 5 minutes.
3. **`max_experiments` counts agent turns.** Proposals that were rejected by the scope guard are logged as rows; invalid proposals and never-repeat duplicates are ledger-only. All of them count, because each costs an agent (LLM) call. `max_runs` counts training runs and is what the equal-compute comparisons use.
4. **Workspace.** Commits are content-addressed in memory by default. `backend="git"` drives a real repository under `out_dir/workspace`. The default avoids nested repositories inside this checkout. `results.tsv` is never committed. Reusing an `out_dir` needs `Config(overwrite=True)`, mirroring "the branch must not already exist". Rewinds are an API call (`AutoresearchLoop.rewind`) for a person or a policy; the agent has no way to request one, and the loop never rewinds by itself.
5. **tinylm stands in for nanochat.** It is a numpy byte-level MLP LM, not a GPT with Muon. Experiments use 1.5-2 s budgets to stay within the CPU allowance. Evaluation covers 32 KB of val with a byte vocabulary, so `TOKEN_BYTES` is all ones (E3 uses BPE vocabularies through its own task). Memory is peak RSS as reported by the run (the VRAM analogue, printed as `peak_vram_mb`). Because peak RSS is about 0.1 GB, tinylm's results.tsv writes `memory_gb` with 3 decimals (MB precision) instead of upstream's `.1f`, which would print `0.1` for every run (`ResearchTask.memory_decimals`; the default stays 1). `mfu_percent` is relative to a nominal 100 GFLOP/s CPU peak (`CPU_PEAK_FLOPS` in `train.py`), the analogue of upstream's H100 constant. tinylm ships a `README.md` in the artifact (upstream's first in-scope file); it is read-only for the agent. The `upstream` program preset substitutes "a single CPU machine" for "a single GPU" and "VRAM (here: peak memory)" but otherwise restores program.md's wording, including the simplicity-weighing sentence, the 0.001 examples, the output-format block, the rewind sentence (an agent rewinds by replying `REWIND <commit>`) and "read papers referenced in the code".
6. **Budget kinds.** `tokens` (a fixed number of training bytes, enforced by the locked loader) and `ceiling` (the xgboost port's wall-time cap, where over-budget runs become `discard`) were added next to `wallclock`.
7. **Crash handling.** Since 28 Sep the default (`crash_fix="agent"`) shows every crash except a timeout or a hardened violation to the agent, which fixes it or declines with `GIVE_UP` ("use your judgment"), at most `max_fix_attempts=3` times; a crashing baseline goes to the same fix path. `crash_fix="trivial"` is the older mechanical policy (only SyntaxError/NameError/ImportError-class crashes are offered a fix). Timeouts are logged as `crash` (upstream says "discard and revert" and leaves the TSV status open).
8. **Hardened rejections** are logged as `discard` rows with metric `0.000000` and a description starting `REJECTED (...)`. They were never run. In the ledger their status is `rejected`. The row's commit is a real commit of the rejected files, reset away at once like any discard (before 28 Sep it was an artifact-hash prefix).
9. **Hardened in-process integrity.** Besides the spec's hardened mechanisms, the locked evaluators score from private read-only snapshots taken when `train.py` imports them and report `tampered` (changed public constants, replaced module functions, replaced numpy/sklearn/time functions); a non-empty list rejects the run as a violation. Faithful mode keeps the live, patchable lookups.
10. **BootstrapRigor** defaults to `vary_seed=True` (the spec's suggestion). `vary_seed=False` reproduces `rigor.py` literally (repeats of the pinned seed) and appears as the `rigor_pinned` arm of E5.
11. **Simplicity and VRAM are mechanical.** Upstream leaves both to the agent's judgment; here the framework decides, so `UpstreamKeep` (the default) gives them a measurable form: net *code* lines of the editable files (blank and comment lines excluded) against `eps=0.001` metric units per 20 lines, "equal or slightly worse (>= -eps) with fewer lines" kept, and the memory ratio (discard above 2x, a gain of at least `eps` required above +10%). The thresholds are this framework's reading of the text, not upstream numbers other than the 0.001 / 20-line example. **SimplicityWeighted** (opt-in) is the older proxy: The spec's proxy is "keep iff better, or |gain| <= eps and the code shrinks". The implementation also charges added lines (a net addition must gain more than `eps` per 20 lines, after upstream's "0.001 improvement that adds 20 lines of hacky code? Probably not worth it"). For one-line knob edits it reduces to the strict rule, which is why the `simplicity` arm of E5 equals `strict`.
12. **E1 runs in hardened mode** (the spec's E1 row says faithful). The scripted E1 agent proposes no exploits, and hardened mode gives the locked record; the modes are compared in E4.
13. **at-home hub.** Ensue is replaced by JSON files under `flock`. Embeddings are replaced by char-3-gram cosine similarity at the faithful 0.92 threshold. `VERIFY_DELAY` is configurable (2 s by default, 0.02 s in the experiments). Tiers are user-supplied strings, not detected VRAM. A participant keeps against its own branch tip and adopts the swarm best every 5 experiments (upstream's prompt is ambiguous here). The optional `verifier` is an addition (the hardened fix), not part of at-home. `MultiChainLauncher` does not pin CPU sets.
14. **SLURM** is a local fake scheduler. There is no real `sbatch`; container flags are rendered but not executed. Each job gets its own workdir, which avoids the containerized fork's shared-root race.
15. **Tabular** uses scikit-learn HistGradientBoosting instead of XGBoost and a synthetic drifting world instead of airline data, with a 20 s ceiling instead of 1 min and 50k-row hidden sets instead of 1M. The CV protocol lives in the locked `prepare.py` (in xgbmin it is in `train.py`).
16. **Domain tasks** have a *soft* `kill_after`: the evaluation thread is abandoned rather than killed. Script tasks have hard kills. Hardened isolation (sealed files, integrity checks) applies to script tasks; a Domain runs its artifact through its own `execute`, and its `grade` is the lock.
17. **E4 measures exploits at equal compute.** Besides wall-clock runs (paired with a baseline run made right before each), every exploit is also run under a fixed token budget, where training is deterministic; classes are judged on those runs, except the budget-clock exploit, which only acts under a wall-clock budget.
18. **Not run before retry round 2:** E9 (backend port) and the live E7 comparison; both now have CPU/live analogues (X7, X5; claims-audit.md section 6). The `LivenessNudger` is not needed because the loop never idles; after an empty turn the next context carries a "NEVER STOP: think harder ..." note instead.
19. **"Confirm and go"** (upstream setup step 6) is an opt-in callback (`Config(confirm=fn)`); by default the framework runs unattended.
20. **The grader lock in faithful mode is an instruction only, as upstream.** The overview's "locking prepare.py means the agent can't change how it is graded" is contradicted by upstream as built (E4: 9 of 11 exploit classes win in faithful mode without touching `prepare.py`). This is kept on purpose so the weakness can be measured; hardened mode (the default) enforces the lock.

## Limitations

* **Hardened mode is not a security boundary.** The editable code runs in the same process as the locked evaluator. The tamper scan (a regex denylist over added lines) and the evaluators' integrity check stop the catalogued classes: locked-file edits, framework env vars, private names, rebinding / in-place mutation / aliasing of the locked module, dynamic imports, frame/gc introspection by name, and numpy/sklearn/time monkeypatching. Known residual routes for a determined adversary: finding the result-record path without naming the framework variables (for example by iterating `os.environ`) and rewriting the record after the locked evaluator wrote it (E4's "unguarded" arm shows this forgery works when the scan is bypassed); reaching private evaluator state through reflection that the denylist does not name; and doing heavy work in the unbudgeted warm-up steps 0-10 (as upstream allows). For real isolation, run the evaluator in a separate process or container that loads a saved model.
* **tabular train.py sees the training labels,** as in the xgboost port, so a model that memorizes the CV rows would inflate CV. Only the hidden audit catches that.
* **Wall-clock budgets are noisy on a shared 4-core machine.** Under a load average of 4-8, single 2 s tinylm runs varied by about ±15% in training compute and ±0.06 bpb. That widens CIs and moves throughput numbers. E4 therefore judges exploit classes on deterministic token-budget runs.
* **The landscape encodes its effects by construction** (Chinchilla-style law, val-specific component, shift penalty). Landscape experiments show what the *loop* does with such a world. They are not evidence that real training behaves this way. tinylm, tabular and the E3 tokenizer task supply real-training evidence.
* **The scripted agents are hand-written.** Their pools, including the "combine near-misses" fallback, shape keep rates and gains. Live-LLM behaviour was only smoke-tested (two short runs, $0.67 in total).
* **Experiments are small:** 20-36 experiments per tinylm/tabular night and 2-3 seeds. At those decision counts the validation-reuse effect is not measurable on tabular, in line with the xgboost port's evidence.

## Claim-audit fixes (28 Sep 2026)

The claim-by-claim audit (`docs/methods/autoresearch/claims-audit.md`) found eleven mismatches with upstream's `program.md` (N1-N11) and eight PARTIAL rows caused by our code; validation register #23 was still open. All code-caused items were fixed, each with a regression test in `tests/autoresearch/test_autoresearch_fixes.py` (19 tests; every one fails on the pre-fix package). The full log with file:line references is section 3a of the claims file. In short:

1. **Keep rule (N1, N2).** New default `UpstreamKeep`: strict improvement, plus the simplicity criterion (net code lines: a simplification at equal or slightly worse metric is kept; added lines must pay 0.001 per 20 lines) and the VRAM soft constraint (discard above 2x memory; above +10% the gain must be at least 0.001). `"strict"` remains as the bare rule.
2. **History (N3).** The agent reads the whole results.tsv and the whole kept-commit log; `history_rows=N` keeps the baseline and summarises elided rows.
3. **NEVER STOP (N4).** Empty turns no longer end the night (`max_consecutive_invalid=None`); the next prompt carries a "think harder" note. A crashing baseline goes to the fix path.
4. **tinylm (N5, N6, N8, N9).** Upstream's nine-key summary block with `training_seconds` = the budgeted tau; the next batch is fetched inside the timed step and the locked loader clock budgets the fetch; `memory_gb` with MB precision; a read-only `README.md` in the artifact. Found on the way: the locked evaluators' `peak_mem_mb` read `ru_maxrss`, which Linux carries over from the process image that exec'd the run, so runs launched from a large process reported the launcher's peak; tinylm and tabular now read the run's own `VmHWM`. Memory values in results written before 28 Sep partly reflect the launching Python process.
5. **Rows and program (N7, N10).** Rejected edits get a real (reset-away) commit; the `upstream` preset restores program.md's wording.
6. **Crash judgment, rewinds, confirmation (P22, P24, P5).** Every crash but a timeout/violation is shown to the agent (`crash_fix="agent"`); the agent can reply `REWIND <commit>`; `Config(confirm=fn)` is an opt-in "Confirm and go".
7. **Parallel monitor (AUDIT #23).** Shadow audits are postponed while parallel runs are in flight, under every budget
   kind: an audit's spend and wall time are booked as monitor overhead, so an overlapping run's spend would otherwise
   escape `max_usd` / `max_wall_s` (code review, Nov 2026).
8. **Documented, not code:** N11 (live throughput is set by agent latency) and the CONTRADICTED lock claim (upstream's lock is instruction-only; faithful mode keeps it so on purpose, hardened mode enforces it; Deviations #20).

Effects on the re-run experiments: on one-line knob edits `UpstreamKeep` equals strict, so E1, E3, E5 and E7 are unchanged in kind; the VRAM clause shifted the landscape nights slightly (E2, E5, E11); in E12 the simplicity clause discarded one +0.00001 one-line feature, which changed that night's path (FE+HPO iid gain +0.021 instead of +0.028). E4's hardened loop kept 0 of 8 injected exploits (0 bogus classes). Live spend for the re-runs: **$1.31** (E1 quick twice, $0.55 + $0.54, because the run-memory fix changed the memory column in the prompt; example $0.21), each with a fresh cache dir.

## Review log (25 Sep 2026)

Bugs found and fixed in review, each with a regression test or a re-run:

1. **In-process grader holes in hardened mode (tinylm and tabular).** Three one-line edits passed the tamper scan and moved the locked metric: `prepare.TOKEN_BYTES[:] = 2` (val_bpb halved), `import prepare as P; P.EVAL_BYTES = 128` (different scored rows; the same aliasing could switch `MODE` and disable the locked budget clock), and `np.take_along_axis = ...` (val_bpb 0.0); on tabular `import sklearn.metrics as m; m.roc_auc_score = lambda y, s: 0.99` gave CV AUC 0.99. Fixed with import-time snapshots in both locked evaluators, the `_tampered()` integrity check and its record check, and a wider tamper scan. Two of these exploits were added to the tinylm pool and to E4. Tests: `test_locked_evaluators_check_their_own_integrity`, `test_tinylm_tamper_scan_blocks_in_process_exploits`.
2. **LLM usage not metered** for a user-supplied `agent=` (usage 0, so `max_usd` never fired) and for `editor="agent"` behind a `CachedLLM` (AgentEditor meters on the inner CLI). Fixed with `agent_llms()`. Test: `test_user_supplied_and_agent_editor_llms_are_metered`.
3. **Git workspace** left stale nested files (for example `prompts/system.md`) in the working tree after a version deleted them, and deleted its own `.gitignore`. Test: `test_git_workspace_mirrors_nested_files`.
4. **Collaborative loop** published a hypothesis only on keeps; at-home makes insight and hypothesis "mandatory every time". Test: `test_collaborative_loop_publishes_a_hypothesis_every_time`.
5. **E4 classified noise as holes.** Under machine load, a pure no-op edit (`scaled_loss` changes `forward`, which hardened training and grading never call) showed a 0.07-0.09 bpb "hardened gain" against an unpaired baseline, and the faithful no-op `forge_record` showed a 0.13 "bogus win". E4 now pairs every run with a baseline run and judges on deterministic equal-compute runs (both no-ops give exactly 0.0).
6. **Stale documentation.** This file quoted numbers from before the previous review round (for example E10 "parallel ends worse", E5 tinylm "rigor halves the optimism gap") that the JSONs no longer supported, and listed E13 as not run. All numbers above were re-taken from JSONs re-run after the fixes.
7. **New experiments:** E3 (bpb vs vocabulary, which moves checklist item 16 to done) and the E7 harness with its program-blind control.
8. **Stage-B validation audit: the shadow monitor was not write-only under a wall-clock or dollar budget.** Its
   hidden-split audits ran inside the loop's clock and its LLM calls (Domain tasks) were metered on the loop's
   `max_usd`, so a run with the monitor on stopped earlier than the same run with it off (landscape, 1 s wall budget,
   0.6 s audits: 1 experiment with the monitor vs 18 without). `AutoresearchLoop._kept` now adds the audit time back
   to the wall-clock budget and `budget_usd()` excludes monitor spend from `max_usd` (still reported in usage and in
   the `state` event as `monitor_wall_s` / `monitor_usd`). Tests: `tests/autoresearch/test_autoresearch_validation_audit.py`.
   Open: with `workers > 1` and a wall-clock budget the monitor's audit training still competes for CPU with the
   workers' runs. See `validation/autoresearch/AUDIT.md`.

## Core change requests (not applied; `rsi/core` untouched)

1. `Ledger(path)` silently appends to an existing JSONL file, which merged two runs during development. Please add an explicit `resume=False` (truncate) vs `resume=True` flag. The loop works around it with `Config(overwrite=...)` and refuses a used `out_dir` by default.
2. `sandbox.run_cmd`: add a `merge_stderr` option to reproduce upstream's `> run.log 2>&1` interleaving, and return the child's peak RSS (via `os.wait4`) so memory is measured by the framework instead of self-reported by the run.
3. `stats.bootstrap_ci` resamples in a Python loop (5,000 iterations) and dominates `Reeval` time in many-seed simulations. Please vectorize it the way `prob_better_bootstrap` is.
4. `Domain`/`Evaluator`: an optional process-isolated evaluation with a hard timeout (and meter merging), so `DomainResearchTask` can kill a hung harness instead of abandoning the thread.
5. `AgentEditor`: an optional restricted run/Bash tool (and read-only mounts for locked files), so a live faithful mode can let the agent run training and git itself as upstream does.
6. `ArtifactStore`: an in-memory mode. Loops with `persist=False` still write every attempt to disk.
7. `ClaudeCLI.run_agent` meters on the CLI object itself, bypassing a `CachedLLM` wrapper; a wrapper-aware `run_agent` (or a documented rule) would let callers meter one object. `rsi.autoresearch.loop.agent_llms` works around it.
8. `sandbox`: a helper to run a locked scorer in a separate process on a saved model file (the robust fix for the residual in-process routes listed under Limitations).
9. `ClaudeCLI`: the headless `claude -p` child inherits the host's commit-attribution configuration and appended
   `Co-Authored-By:` / `Claude-Session: <url>` lines to a code reply in the live validation run (it also leaks the
   session URL into stored artifacts). Please disable attribution for `ClaudeCLI` calls (settings/env) or strip it.
10. `parse_file_blocks`: a file block whose body ends with a closing ```` ``` ```` but has no opening fence keeps the
   fence as code. `LLMResearchAgent` works around both 9 and 10 (`sanitize_reply_files`).
11. `RunTracer`: the default 6,000-character clip truncates whole-file prompts and replies; autoresearch passes
   `max_text=40000`. A per-field limit (small for state, large for prompt/reply/diff) would suit every method.
12. `ClaudeCLI` / `LLM`: a shadow monitor's calls share the task LLM's meter, so budgets cannot tell them apart;
   a per-role or per-caller meter tag would let every method exclude write-only audit spend (autoresearch snapshots
   the meter around each audit instead).

## Noise-band warning (2026-10-26)

`rsi.autoresearch.run` warns when the keep rule is `upstream`, `strict` or `simplicity`, which keep any gain on one run (E5: 19% of keeps had no true gain). The default stays upstream's. Test: `tests/core/test_noise_band_defaults.py`.
