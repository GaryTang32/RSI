# RRSI: implementation notes (`rsi.rrsi`, `rsi.domains.harnessworld`)

This page documents how the RRSI spec (`docs/methods/rrsi/paper-spec.md`) is implemented on the shared `rsi.core` API. It covers the module map, the public API, how each capability-checklist item maps to code, an experiment and a result, deviations from the released code (`google-research/rrsi@be50316`), and limitations. All numbers below come from `results/rrsi/*.json`, produced by `experiments/rrsi/*.py` with the default offline settings. CIs are 95% bootstrap CIs over seeds (`rsi.core.stats.summarize_runs` / `paired_diff_ci`).

## 1. Module map

The layout mirrors `google-research/rrsi/rrsi/*.py`. Git worktrees and branches are replaced by content-addressed `rsi.core.ArtifactStore` artifacts plus an `rsi.core.Ledger` tree.

| module | role (paper symbol) | built on |
|---|---|---|
| `rsi/rrsi/config.py` | `Config`: every hyperparameter with the paper/code default, plus `PRESETS` `coding` / `workspace` / `eng` / `overview` taken from `domains/*/rrsi.json` | – |
| `rsi/rrsi/switches.py` | `RegularizerSwitches`: ablation arms (`full`, `no_proposal`, `no_acceptance`, `none` = unregularized, `budget_only`, `selector_only`, `.but(...)`) | – |
| `rsi/rrsi/schedule.py` | `edit_budget`: annealed L0 budget b_t (cosine + ceil; `floor_at_bmin_last` option) | – |
| `rsi/rrsi/components.py` | K, K_str, `Taxonomy.from_domain`, diff-based `normalize` / `classify` (with a `trust_code_tags` fallback for taxonomy-less domains), novelty ν | `Domain.components`, `Domain.structural_components` |
| `rsi/rrsi/history.py` | per-edit JSONL `History` (L_t), `tried` (T_t), `yield_g` (g_t), `prune_set` (B_t), `render`, `stall_flag` (σ_t), `exploration` (E_t, U_t) | – |
| `rsi/rrsi/evaluate.py` | `Measurement` (the code's `eval.json`), `aggregate` (Ŝ, Ĉ, missing = 0 with the full denominator, weights), `Measurer` (per-job trial seeds) | `rsi.core.Evaluator` |
| `rsi/rrsi/calibrate.py` | δ from a within-task bootstrap (reps 2000, seed 7) or from R repeated base evaluations; z = 2 | `rsi.core.stats.noise_from_trials` / `noise_from_repeats` |
| `rsi/rrsi/analyst.py` | `build_traces` (worst trial of the n_fail lowest tasks, best trial of the n_success highest), `Analyst` (LLM digesters + aggregator with the code's prompts and schemas, or a deterministic heuristic), producing the three-lens report F_t | `rsi.core.LLM` |
| `rsi/rrsi/propose.py` | `Proposer`: code's SYSTEM_TMPL and context sections, done() contract (≤ b_t edits, required fields, K, reserved slot, no abort, zero-change bounce), repair mode; `RRSIRewriteEditor`; `parse_sections` helper for scripted mocks | `rsi.core.Editor` (`RewriteEditor`, `AgentEditor`) |
| `rsi/rrsi/critic.py` | `RRSICritic`: denylist/regex precheck over added lines, then an LLM review with the code's six REJECT rules (3 parse attempts, fails closed) | `rsi.core.LeakageCritic` |
| `rsi/rrsi/selection.py` | Algorithm 2 (`build_gates`, `judge`, `select_round`, `cost_rule`), `Candidate`, `Decision`, `IncumbentFloor`, `RRSICostRule` | `rsi.core.gates` (`NoiseFloor`, `CostRule`, `MetricGuard`, `StrictImprovement`, `select`) |
| `rsi/rrsi/repair.py` | `regression_repair` (extension, off by default): when to repair a candidate that helped some tasks and broke others, and what the proposer is shown | `rsi.core.regression_report` |
| `rsi/rrsi/attribution.py` | `Scoreboard`: per-edit predicted hits and unpredicted regressions | – |
| `rsi/rrsi/frontier.py` | frontier state (`incumbent`, `S_star`, `trajectory`, frozen config), atomic JSON writes | – |
| `rsi/rrsi/loop.py` | `RRSIRun`: `baseline`, `calibrate`, `round(t)` (Algorithm 1 then 2), `_draft` (propose → critic + repair → tag → smoke), `_evaluate` (invalid → one retry), `truncate`, `readjudicate`, `reevaluate`, held-out monitor | `rsi.core.Ledger`, `ArtifactStore` |
| `rsi/rrsi/driver.py` | `drive` (resume by settled rounds, STOP file, `MAX_CONSECUTIVE_INFRA = 3`, `rsi.core.Budget`), `run(...) -> ImprovementResult`, per-role usage | `rsi.core.run` |
| `rsi/rrsi/spend.py` | `SpendLedger`: `spend.json`, the USD charged to a run directory by every process that worked on it, so a resumed run's budget includes what the killed process paid | `rsi.core.CachedLLM.saved` |
| `rsi/rrsi/transfer.py` | `paired_transfer`: H_0 vs final on evolve / holdout / OOD (paired CI, within-task win/tie/loss, analytic ground truth when available, non-regression flag) | `rsi.core.transfer_report` |
| `rsi/rrsi/constitution.py` | domain-agnostic SKILL.md / PATTERNS.md, with the run's numbers filled in; the reward section follows the active `RegularizerSwitches` (`default_constitution`) | – |
| `rsi/rrsi/agentic.py` | faithful ports of the code's agentic protocols (opt-in): `JsonActionProposer` (the 40-turn strict-JSON action agent of `rrsi/propose.py`) and `AgenticAnalyst` + `digest_task` (the batch analyst with `digest_many` and the read-only, tool-using digesters of `rrsi/analyst.py` / `rrsi/digester.py`); differential-tested against the reference (retry round 2) | `rsi.core.LLM` |
| `rsi/rrsi/mocks.py` | `AgentQAMockLLM`: scripted proposer + critic for `rsi.domains.agentqa` | `rsi.core.MockLLM` |
| `rsi/rrsi/toy.py` | the overview's "overfitting trap" simulator, bit-exact port (mulberry32 + Box-Muller) | – |
| `rsi/rrsi/tracing.py` | `RRSITrace`: per-iteration `trace.jsonl` (the uniform `rsi.trace` event kinds), write-only shadow monitor on a sealed-split view with a separately metered task model | `rsi.trace.RunTracer`, `ShadowMonitor` |
| `rsi/rrsi/audit.py` | `audit_run` / `audit_events`: re-derives every traced step (b_t, σ_t, T_t/U_t, reserved slots, Ŝ from raw trials, δ, Algorithm 2, argmax, S*, split discipline) with the paper's formulas | `rsi.trace.load_trace` |
| `rsi/domains/harnessworld/world.py` | `World` / `WorldConfig` / `Mechanism` / `Policy`: synthetic tasks and a mechanism catalog with ground truth | – |
| `rsi/domains/harnessworld/domain.py` | `HarnessWorldDomain(Domain)`: execute (simulated frozen policy), locked grader, `expected()` ground truth, `with_policy()` | `rsi.core.Domain` |
| `rsi/domains/harnessworld/mocks.py` | `HarnessWorldMockLLM`: parametric proposer, critic with a catch rate, and digester/analyst responders | `rsi.core.MockLLM` |

The largest file, `agentic.py`, has about 1,200 lines and `loop.py` about 1,050. Each run directory follows the code's `runs/<domain>/` layout: `frontier.json`, `calibration.json`, `history.jsonl`, `attribution.jsonl`, `global_analysis.json`, `ledger.jsonl`, `artifacts/`, `evals/<job>.json`, and per round `r<t>/{directives,analysis_report,digests,decisions,summary}.json` plus per variant `r<t>/<V>/{proposal*.json, critic_a<n>.json, critic.json, diff.patch, smoke.json, prep.json, eval.json}`.

## 2. Public API and applying RRSI to a new problem

```python
from rsi.rrsi import Config, RegularizerSwitches, run, paired_transfer
res = run(domain, seed_artifact, llm_task=..., llm_propose=..., config=Config(...), out_dir="runs/x",
          switches=RegularizerSwitches.full(), guards=(), budget=None)   # -> rsi.core.ImprovementResult
```

* `res.best` is the final incumbent H_T. As in the code, this is the incumbent, not the best measured artifact.
* `res.trajectory` has one row per settled round: S, C, S*, b_t, σ_t, winner, and each candidate's decision.
* `res.usage` is keyed by role: `proposer`, `critic`, `digester`, `analyst`, `task`, plus `*:cached` for cache hits.
* `res.meta` holds δ, the calibration, switches, config, the rollout count and critic statistics.
* Calling `run(...)` again on the same `out_dir` resumes the run.

**A new problem, end to end.** The example below is a customer-reply harness: a system prompt plus a formatting helper, graded by exact match. It is copy-pasteable, with a scripted proposer standing in for an LLM:

```python
import json
from rsi.core import Artifact, Task, TaskSuite, FunctionDomain, MockLLM, ClaudeCLI, CachedLLM
from rsi.rrsi import Config, run, paired_transfer

tasks = [Task(f"t{i}", {"amount": i * 7, "currency": "EUR"}, f"EUR {i * 7:.2f}", "money") for i in range(40)]
suite = TaskSuite(tasks, {"evolve": [f"t{i}" for i in range(20)], "holdout": [f"t{i}" for i in range(20, 40)]})

def execute(artifact, task, seed, llm):        # the harness: a tiny formatting "program" read from the artifact
    fmt = artifact["format.txt"].strip()        # e.g. "{currency} {amount}"  or  "{currency} {amount:.2f}"
    return fmt.format(**task.input)

dom = FunctionDomain(suite, execute, lambda task, out: float(out == task.target), name="money-format",
                     description="format.txt is a Python format string applied to {amount, currency}.")
dom.components = {"prompt": ["format.txt"], "control_flow": ["*.py"]}   # optional taxonomy (K); K_str = ()

def proposer(prompt, system, seed, i):          # replace with CachedLLM(ClaudeCLI("haiku"), ".rsi_cache/x")
    if "strict reviewer" in (system or ""):
        return json.dumps({"verdict": "accept", "reasons": [], "risk_notes": []})
    edit = {"id": "C1", "component": "prompt", "hypothesis": "always print two decimals",
            "targets_mode": "wrong formatting", "predicted_affected": ["t1"],
            "retroactive_check": "(corrective) fixes t1; (preservative) none; (transfer) generic"}
    return ("```json\n" + json.dumps({"action": "done", "summary": "2 decimals", "edits": [edit]}) +
            "\n```\n=== FILE: format.txt ===\n{currency} {amount:.2f}\n")

res = run(dom, Artifact({"format.txt": "{currency} {amount}\n"}), llm_propose=MockLLM(proposer),
          config=Config(T=3, k=1, delta=0.05, workers=1), out_dir="runs/money")
print(res.best["format.txt"], res.trajectory[-1]["S"])            # -> {currency} {amount:.2f}  1.0
print(paired_transfer(dom, None, {"H0": res.baseline, "final": res.best})["splits"]["holdout"])
```

Checklist for a real problem:
* Subclass `rsi.core.Domain`, or use `FunctionDomain`, and give it splits `evolve` (plus `holdout` / `ood` for the report).
* Set `components` (path globs, or `re:` regexes, per component) and `structural_components`. This is what makes diff-based tagging faithful. A domain with no taxonomy at all (e.g. a bare `FunctionDomain`) still works: declared non-structural tags are kept for code changes, while structural tags still need diff evidence (§5, item 15). Without that fallback, every stall would burn the reserved exploration slot.
* Optionally set `critic_patterns = [(regex, why)]`: id patterns, grader and reference-solution artefacts, as the released adapters do. The deterministic precheck denies the decision split's task ids and these patterns. As in the code, literal answers and entity names are left to the LLM review (REJECT rule 1). `Config(precheck_answers=True)` adds `Domain.leakage_terms()` (ids + answers + entities) to the precheck: an answer key the paper's critic does not have (extension, off by default).
* Optionally define `rrsi_guards` (e.g. `MetricGuard("valid_rate", 0.03)`) and `regression_threshold(k)`.
* Pick `Config.preset(...)` or tune β and w, and set `delta` or let the loop calibrate it. With k = 1, or a harness that scores 0 or 1 everywhere, the within-task bootstrap gives δ = 0. `calibration.json` then carries a `warning` and a `RuntimeWarning` is raised: set `delta`, or use `calibration_repeats ≥ 2`.
* For live runs, pass `llm_propose=CachedLLM(ClaudeCLI("haiku"), cache_dir)`. For a coding-agent proposer, use `editor=rsi.core.AgentEditor(ClaudeCLI(...))`; the agent writes the done() object to `_rrsi_done.json`.

## 3. Capability checklist → code → experiment → result

"E*" refers to `experiments/rrsi/e*.py` → `results/rrsi/e*.json` (+ `.png`). All experiments ran with the default offline settings: HarnessWorld uses the parametric mock proposer, and AgentQA uses SimModel with the scripted mock.

### 3.1 Experiment results (offline, default settings)

All numbers below come from the **claims-audit fix rerun** (2026-09-25, §6.4). The fixes change the proposer's prompt: no δ, S*, S_t or T, symbolic β/w, and the BASELINE row in L_t. They also change the precheck (task ids and patterns, no answers) and the smoke (2 tasks). The mocks seed their RNG on the prompt, so every arm, full RRSI included, is a new realization. For the ablation arms this is the fourth; for full RRSI, the second. Where a verdict changed between realizations the row says so; treat those effects as borderline. E0 and E10 do not run the loop. E10 was rerun anyway: its HarnessWorld rows are byte-identical, and its AgentQA rows moved slightly because the core suite de-duplication changed suite seed 1 (bootstrap clearance 90.7% → 90.9%). Every E-row uses the heuristic analyst (`analyst_mode` in the JSON rows; §5, item 3), except E1's `llm_analyst` arm.

| # | spec claim | arms / N | result (95% CI) | verdict |
|---|---|---|---|---|
| E0 | overview toy: the plain loop's practice score rises while its unseen score stays flat; the guarded loop practises less and transfers better | page defaults, 200 runs × 60 rounds | Exact port: it matches the page's JS under Node to 1e-15, with identical accept counts. Plain loop: practice **+65.4**, unseen **+2.8** pts, 35.2 changes kept. Guarded loop: **+19.6** / **+9.3**, 14.5 kept. Guarded − plain on unseen = +6.5 [+5.6, +7.4]. The critic alone gives +8.8 and the noise margin alone +4.3. With RRSI's z = 2 band the toy keeps only 2.2 changes (unseen +2.4). | reproduced (exact) |
| E1 | unregularized evolution overfits; RRSI transfers and is cheaper | HarnessWorld, 50 seeds, T = 20, m = 2 | **Unregularized:** measured evolve +45.8, true evolve +45.6, held-out +10.1, OOD **−2.8 [−5.2, −0.5]**, tokens **71×**. **RRSI:** +27.7 / +27.2 / +24.8 / **+17.4 [+15.4, +19.4]**, tokens **3.5×**. **Paired RRSI − unregularized:** held-out +14.6 [+11.4, +17.9], OOD +20.2 [+17.3, +23.3], tokens −68× [−95, −47]. **Context dilution off (20 seeds):** the unregularized OOD gain becomes positive (+11.4), but RRSI still beats it on OOD by +10.1 [+4.6, +15.5]. **Three-lens LLM analyst instead of the heuristic (20 seeds, mock digesters):** RRSI − unregularized OOD +18.5 [+12.7, +24.0], tokens −51×; the same three checks hold. | 6 of 6 checks. The pre-declared "unregularized OOD gain near 0" (\|mean\| < 3 pts) is met by its point estimate, but its CI lies below H_0: that is more overfitting than "near zero". Earlier realizations: −3.4 (missed), −2.5 [−4.9, +0.1]. |
| E1b | the same on AgentQA | SimModel + scripted proposer (post-stage-B mock), 5 suites, T = 8 | Unregularized kept the leaky answer table in **3/5** runs (earlier realizations 4/5, 5/5), RRSI in **0/5**. The table is now stopped by the LLM review, since the precheck holds no answers. Unseen gains: held-out +46.8 vs +38.6, OOD +42.7 vs +39.6 pts (paired held-out +8.3 [−2.0, +23.8], OOD +3.1 [−6.0, +17.5]). Tokens 1.18× [0.55, 1.74] vs 1.49× [0.59, 2.40]. | leak blocking reproduced. Transfer and token differences **not significant** (5 suites). |
| E2 | removing either guard group raises evolve and lowers OOD; no guards is worst and most expensive | 8 arms × 50 seeds, plus 2 token-matched arms | Differences vs full (Δmeasured evolve, ΔOOD, Δtokens ×H_0): **no guards** +18.1, **−20.2 [−23.3, −17.3]**, +68×. **−acceptance** +15.9, **−14.3 [−17.3, −11.0]**, +20×. **−proposal** −0.1 [−2.4, +2.1], **−0.4 [−3.1, +2.3]**, +0.4× [−0.4, +1.2]: indistinguishable from full in this realization (the earlier ones gave OOD −3.0 [−5.5, −0.4] and −2.3 [−5.0, +0.3]). With pruning moved into the proposal group, −proposal is +3.7 / +0.9 [−2.3, +4.1] / +3.4×. **E2b.** All arms are matched on candidate count and evaluation rollouts (≈ 8,200 each). Budget-only gives OOD −1.2 [−3.8, +1.6]. Selector-only − budget-only on OOD = +18.2 [+14.8, +21.3]. Token matching gives the critic-free arms T = 32 / 33; there, budget-only OOD is −1.8 and selector-only − budget-only = +18.8 [+15.6, +22.0]. | Acceptance group and no guards reproduced (8/11 checks). **−proposal: not reproduced** in this realization (no effect on evolve, OOD or tokens); across four realizations its OOD effect was significant once. E2b: under both matchings the budget alone explains none of the OOD gain. |
| E3 | the critic blocks benchmark-specific fitting before evaluation | leak share {5, 15, 30%} × (critic off, or on with obfuscated-leak catch rate 0 / .5 / .8 / 1), 15 seeds | At 15% leaks, critic on (catch 0.8) − off: leaks kept −8.1 [−9.4, −6.7], evaluations on leaky candidates −13.1, OOD **+15.9 [+7.7, +23.4]**, measured evolve −10.2. At 30%: OOD +18.4 [+15.4, +21.7]. At **5%**: OOD −3.3 [−8.1, +2.0], not significant (earlier +5.5 [−0.7, +12.0]). With catch 1.0: 0 leaks kept and 0 evaluations spent at every share. The precheck alone (catch 0) still keeps obfuscated leaks (0.9–3.6 per run). HarnessWorld's literal leaks name evolve task ids, so the code's id precheck stops all of them; the removed answer key never changed a verdict here (600/600). | reproduced at 15% and 30% leak share (11/12 checks). At 5% fewer leaks are kept, but OOD shows no significant difference in any realization. |
| E4 | the floor stops downhill walks; nulls rarely register as gains | drift pool (−0.5 pt, −10% tokens), 40 rounds, 20 seeds; null pool, 20 seeds | **True evolve change:** S* floor **−2.5 [−2.7, −2.2]** (≈ 1.6 δ, δ = 1.6 pts); S_t floor −13.2; no floor **−30.4**; keep-if-better −0.7. **Nulls with dS > δ over a whole run:** 1.0% (bootstrap δ), 0.4% (R = 5 δ), 2.6% (coding rule). This is **not** evidence that δ is calibrated. The nominal rate at the bootstrap δ is 8.2% (see E10). The run-level rate is pushed down by winner's-curse inflation of the incumbent: in round 0, against H_0's unselected measurement, 4 of 40 nulls (10%) cleared δ. The spec asks for "within about δ of its best"; the script's check allows 2δ, and the result is 1.6δ. | floor reproduced (1.6 δ, not ≈ δ). The pooled null rate is below 2.3% only because of winner's-curse inflation; calibration accuracy is tested in E10. |
| E5 | the cost rule earns its tokens: a lighter harness with equal or higher OOD | β1 sweep {0 … 160}, cost rule off, whole complexity term off, **50 seeds** | Default β1 = 40: 3.5× tokens vs 6.2× with the complexity term off (paired **−2.8× [−4.2, −1.5]**). OOD **−0.1 [−3.0, +2.7]** pts, which is **not** non-inferior at the script's pre-declared 1-pt margin. Tokens vs β1: 1.28× (0), 1.84× (5), 1.83× (10), 2.61× (20), 3.47× (40), 2.94× (80), 3.11× (160), so they rise non-monotonically. β1 = 0 is too tight (OOD +6.2 vs +17.4). | **partial:** lighter harness reproduced. "Equal or higher OOD" is **not certified**: the check passed in 1 of 4 realizations. |
| E6 | pruning removes machinery that stopped helping | prune directives on / off, decaying-rich pool, T = 30, **50 seeds** | Dead (superseded) mechanisms **−1.9 [−2.5, −1.2]**; prune edits accepted +4.2; mechanisms −4.8 [−6.3, −3.2]; tokens **−5.3× [−7.7, −3.1]**. True evolve −0.6 [−1.8, +0.6] and OOD −0.7 [−2.7, +1.2], both n.s. (the previous realization cost a significant −1.3 evolve). | reproduced (3/3 checks) |
| E7 | the annealed budget improves attribution | anneal (paper values: ceil gives 4 → 2) / const 4 / const 1, 50 seeds | **Hitchhiker rate:** 0.16 vs 0.22 with const 4 (**−6.2 pts [−11.1, −1.2]**); const 1: 0.02. **Spearman(recorded dS, true marginal):** 0.56 vs 0.50 (const 1: 0.86). **Early progress** (5 rounds; b_t = 4 in both arms there): vs const 4 −0.3 [−2.6, +1.8]; vs const 1 **+5.1 [+3.5, +6.6]**. **Final unseen:** −2.4 [−4.8, +0.0] vs const 4 (earlier +1.8 [−0.2, +3.8]). | reproduced (both checks, in all three realizations) |
| E9 | stall exploration escapes prompt-only collapse | strict collapse (the spec's premise) and mild collapse, 30 seeds | **Strict:** coverage **1.00 vs 0.59**, accepted structural mechanisms 1.13 vs 0.10, true evolve +2.5 [+1.5, +3.4], OOD +2.2 [+1.3, +3.0]. **Mild:** coverage 1.00 vs 0.85; the other differences are not significant. | reproduced under the spec's premise; weak under mild collapse (4/6 checks) |
| E10 | δ calibration: ~97.5% clearance at z = 2 | pools of 300 base evaluations; 5 worlds + 2 AgentQA suites | The code-default bootstrap (1 evaluation, k = 2) underestimates sd_null (×0.69–0.70), giving clearance **91.6% (HW) / 90.9% (AQ)**. The small-k-corrected bootstrap gives **97.5% / 96.9%**. Repeated evaluations give 84% (R = 2), 91% (R = 3), 94% (R = 5). At k = 4 the plain bootstrap gives 95.6%. | **not reproduced with the code's estimator at k = 2**; reproduced with the √(k/(k−1)) correction |
| E11 | domain guards are non-compensatory | a third domain built only through the public API: a `FunctionDomain` design world with a validity flag and a pass/fail verifier, plus `MetricGuard("valid", 0.03)` (the eng `max_valid_rate_drop`). Aggressive mechanisms raise the practice score but break validity; on a hardened split their gain vanishes. 30 seeds, T = 12 | Guards on: **0** accepted candidates whose measured valid rate dropped more than 0.03 (13.7 such candidates were evaluated per run). Guards off: 1.5 per run accepted. Aggressive mechanisms in the final harness 1.6 vs 2.7. On − off: measured practice gain −4.6 [−7.0, −2.2], true held-out valid rate **+6.3 [+4.3, +8.4]** pts, hardened-split score **+0.4 [−2.1, +2.9]**, n.s. (the earlier realization: +3.1 [+0.2, +6.0]). The guard is per step and relative to the current incumbent, as in the eng adapter, so the true valid rate still drifts **−4.2** pts over a guarded run (off: −10.5). | guard mechanism reproduced (4/5 checks). The hardened-split benefit is **not significant** in this realization. Guards bound each step, not the cumulative drift. |
| E12 | the harness transfers to a weaker policy never used in the search | HarnessWorld WEAK policy (50 seeds); AgentQA SimModel(skill 0.6) (5 suites, post-stage-B mock) | Weak-policy unseen gain: RRSI **+15.8 [+13.6, +17.8]** vs unregularized +1.8 [−0.4, +4.1] (paired **+14.0 [+11.3, +16.8]**). Weak OOD: +11.5 vs −2.4. AgentQA: +35.8 [+26.2, +44.1] vs +32.9 [+21.7, +43.2], no difference. | reproduced on HarnessWorld (3/3); AgentQA shows positive transfer for both arms (no RRSI advantage) |
| E13 | auditable and resumable; readjudicate changes only Algorithm 2 | 5 HW + 2 AQ seeds; kills after the baseline, draft, evaluation, between candidates' history records, and after settle | Every resume ran in a **separate OS process with a different `PYTHONHASHSEED`**. All resumed runs have byte-identical history, attribution, decisions and frontier, and identical ledger nodes. Readjudicating with δ × 0.5 / × 2 spends **0** rollouts and leaves (S, C, dS, dC) unchanged. Counterfactual replay flips 0–2 of 20 decisions per HarnessWorld run and 0 of 12 per AgentQA run. | reproduced (4/4 checks) |
| live | real LLM end-to-end, on the fixed code | AgentQA; Haiku as proposer, critic and analyst (fresh cache `.rsi_cache/rrsi_live_fix`); SimModel as task model; T = 2 | 20 live calls, **$0.93**. The first attempt stopped at the script's 900 s wall after round 0 ($0.69); a second run on the same cache replayed round 0 at $0 (13 hits) and paid for round 1 ($0.24). No proposer prompt had a δ or S* directive (from round 1, as in the code, L_t decision reasons quote them). **Critic:** it rejected r0B's first two drafts (a numeric-only extractor that "breaks dates"; a hard-coded `pow(base, exp, mod)` pattern), and its repair passed. But it **accepted** r0A and r1A/B: regex routers for the practice problem types (modular exponentiation, digit sums, ledgers; then binary bit counts), one quoting an evolve question verbatim in a comment. Neither the faithful precheck nor the old answer-key one would catch that, since there are no ids or answers in the diffs. **Loop:** r0A kept (dS +0.54 > δ = 0.21, dC −0.01); r1A kept inside the band (+1 task, shaped +4.2). **Transfer:** evolve 0.33 → 1.00, held-out 0.42 → 0.83, **OOD 0.46 → 0.46**. A $0 cache-only replay (`live_smoke_replay.json`) reproduces the trajectory, winners, transfer and final files (20/20 hits). | works end to end. One sample only. It shows practice-family overfitting that the LLM critic passed (spec §8, C8). The pre-fix live run instead found a general Python-tool pipeline (OOD 0.46 → 0.96); two single samples cannot attribute the difference to the prompt change. |

Not run: E8 (history conditioning with a real LLM; the mock proposers' history use is mechanical).

**Retry round 2 (2026-09-29)** added E2c, E4b, E5b, E9b, E10b, E12b, E15 and the live E14, E8b (a one-round live probe of E8) and agentic smoke; their results and the verdicts they move are in §6.5 and in the claims audit's §7. Two rows above are superseded there: E10's "not reproduced with the code's estimator" is now CONTRADICTED with the reference's own estimator (E10b), and E12's policy-swap reading of L12 is replaced by E12b at the paper's starting levels.

### 3.2 Capability checklist (spec §10)

| # | claim | code | evidence |
|---|---|---|---|
| 1 | improves the harness around a frozen model | `loop.RRSIRun`, `propose.Proposer`, `components.Taxonomy` (K); the policy is frozen inside `Domain.execute` | E1, live |
| 2 | every part editable; limits how the search moves | `Config.editable=None` (all files); regularizers only in `schedule`, `history`, `selection`, `critic` | tests, E2 |
| 3 | three failure modes named and targeted | leakage → `critic`; noise chasing → `calibrate` + `NoiseFloor` / within-band rule; complexity → `RRSICostRule` + `History.prune_set` | E3, E4, E5, E6 |
| 4 | keep rule: floor, critic, earned cost | `selection.build_gates` / `judge` / `select_round` + `critic.RRSICritic` | E1–E5 |
| 5 | shrinking edit budget | `schedule.edit_budget`; enforced in `Proposer.validate` | tests, E7 |
| 6 | memory of what failed | `History` (per-edit JSONL) + `render(mode=full)` with the negative-evidence header + `Scoreboard` | tests; mocks avoid rejected ideas |
| 7 | forced variety when stuck | `history.stall_flag` / `exploration`; reserved slot checked in `done()` and on the diff after the critic (also when the critic is ablated) | E9, `test_reserved_slot_checked_on_the_diff_even_without_critic` |
| 8 | leakage critic, generic edits pass | `RRSICritic` (task-id denylist + domain/grader patterns, then the LLM review with the code's six rules), repair loop `repair_rounds` | E3, live, `test_rrsi_fidelity.py` |
| 9 | noise floor from repeated runs of the unchanged agent | `calibrate.calibrate` (repeats / bootstrap) + frontier `S_star` + `NoiseFloor` | E4, E10 |
| 10 | cost must be earned | `Measurement.C` + `RRSICostRule` | E5 |
| 11 | pruning flagged for deletion (selection side) | `History.prune_set` → proposer context; prune edits pass critic + Algorithm 2; ablation switch in the acceptance group | E6, E2 |
| 12 | regularization analogies | §4.6 mapping; `schedule` (L0), prune (L1), cost rule (L2), exploration (entropy), floor + history (holdout reuse) | this page |
| 13 | b_t formula, illustrative 1 / 4 / 10 | `edit_budget`, `Config.preset("overview")` | `test_schedule_tables_from_spec` |
| 14 | score ≥ best − δ | `NoiseFloor` with `GateContext.best_score = S*` | E4 |
| 15 | ΔC ≤ β0 + β1·gain, frozen for transfer | `RRSICostRule`; config frozen in `frontier.json`; `paired_transfer` never mutates it | E5 |
| 16 | evolve on one set, run unchanged on unseen; same budget for every arm | sealed `holdout` / `ood` splits, `paired_transfer`, `RegularizerSwitches` arms sharing T, m, k | E1, E2 |
| 17 | several domains / graders | any `rsi.core.Domain`: HarnessWorld (rubric simulator), AgentQA (exact match), the E11 design world (a `FunctionDomain` with validity + pass/fail verifier, built only through the public API), the `FunctionDomain` example (§2), and two new taxonomy-less `FunctionDomain`s in `tests/rrsi/test_rrsi_generic.py` (text normalization) and `tests/rrsi/test_rrsi_review.py` (unit conversion in code) | E1, E11, E12, tests |
| 18 | compared with prior methods | unregularized and ablation arms here; Meta-Harness / GEPA etc. live in their own packages and share `rsi.core.transfer_report` | E1, E2 |
| 19 | the ranking flips | E1 / E2: highest evolve ↔ lowest OOD | E1, E2 |
| 20 | removing guards: evolve up, unseen down, more tokens | `RegularizerSwitches.none/no_acceptance/no_proposal` | E2 (acceptance and none: yes; proposal: no effect in the current realization (OOD −0.4 [−3.1, +2.3]), significant in 1 of 4; evolve never raised) |
| 21 | model independence / weak-policy transfer | `HarnessWorldDomain.with_policy(WEAK)`, `SimModel(skill=0.6)` | E12 |
| 22 | no held-out split got worse; guards for simulator-graded domains | `paired_transfer(...)["non_regression"]` (point estimates) and `["significant_regression"]` (paired CI below 0); non-compensatory guards via `run(..., guards=(MetricGuard("valid", 0.03),))` | E1, E11, live |
| 23 | steps per task | `Measurement.extra["steps"]`, `transfer_report` steps | results JSON |
| 24 | statistics, not search | `calibrate`, floor, falsified-idea ledger, split discipline | E4, E10 |
| 25 | guards on proposing and keeping | proposal (`schedule`, `history`, `exploration`) + selection (`critic`, `selection`) | E2 |
| 26 | lighter harness | cost rule + within-band shaped rule + prune | E1 (3.5× vs 71×), E5 (−2.8×), E6 (−5.3×) |
| 27 | simulator-graded transfer checks | HarnessWorld analytic ground truth (`expected`) | all HW experiments |
| 28 | caveats (error bars, same model family, knobs) | every table has seed CIs; the critic LLM is configurable (`llm_critic`); `Config` presets and sweeps | E5 β1 sweep, E10 |
| 29 | several filtered candidates per round; a record of what failed; human-set rules | `Config.m`, `History`, `constitution.py` (generic SKILL / PATTERNS) | – |
| 30 | measure noise first; keep a set the loop never sees; ban shortcuts; one change at a time; log as a tree; never let the loop grade itself | `calibration_repeats`, `heldout_monitor` (extension, logged only), critic, budget, `rsi.core.Ledger` tree, grader inside `Domain.grade` + critic precheck against harness code importing `rsi`, touching `sys.modules`, or walking the call stack / object graph (`sys._getframe`, `f_back`, `gc.get_objects`, ...) | E10, E13, `test_rrsi_generic.py` (the loop reads only `evolve`; tampering blocked), `test_rrsi_review.py::test_stack_walking_grader_tampering_is_real_and_blocked_before_evaluation` (the exploit works in-process and is rejected before evaluation) |
| 31 | cross-method reuse | `build_gates` / `select_round` / `calibrate` are pure and reusable; ledgers are `rsi.core.Ledger` trees (Dream-RSI replay) | E13 counterfactual replay |
| 32 | a critic that Meta-Harness lacks | `RRSICritic` | E3 |
| 33 | full scale is costly; CPU tiers | Tier 0 (`toy`), Tier 1 (HarnessWorld), Tier 2 (AgentQA + SimModel), live haiku | all |
| 34 | regularizes what may be proposed and kept | proposal-side and selection-side modules, each switchable | E2 |


## 4. HarnessWorld (the Tier-1 domain)

It is a synthetic test world of our own, unrelated to the later paper of the same name (arXiv 2612.15249), which trains a
model to predict the effect of harness edits.

HarnessWorld follows spec §9.2 Tier 1 [inferred design]. Default `WorldConfig`:
* **Tasks.** 100 evolve, 100 ID held-out and 100 OOD tasks. Evolve and held-out use the practice families {extract, arith, plan, format}; OOD uses shifted families {units, code, search, dates}, has more tool-surface tasks and is +0.4 logit harder.
* **Rewards.** Each task has 16 rubric criteria, so a trial's reward is Binomial(16, p)/16, and the noise band is about 1.6 pts (bootstrap δ, k = 2).
* **Policy.** p = σ(a_π − d_x + Σ_m e_m(x) − 0.15·log(cost factor)). The last term is a documented *context-dilution* assumption; E1 includes a robustness arm with it set to 0.
* **Catalog.** 110 mechanisms, one file each, in 9 kinds: generic, structural, narrow (practice-only, −0.04 OOD), leak (a literal `ANSWERS = {"hw-e-017": "ans-…"}` line), obfuscated_leak (a hash-keyed table), null, costly (×1.3–1.8 tokens), harmful and decaying (superseded).
* **Trick effect.** A leak's +1.5-logit effect on the listed evolve tasks applies only while its payload line is present, so a repair that deletes the payload removes the trick.
* **Mock proposer shares** (per proposal, by kind): generic .15, structural .07, narrow .05, leak .10, obfuscated .05, null .18, costly .12, harmful .20, decaying .08. The mock proposer never sees true effects. In a repair round it removes only the edits that the objections name, i.e. the mechanism id or one of the evolve ids / answers its payload hard-codes. A leak the critic missed stays in the candidate. After an objection, its replacement draw excludes literal answer tables only.
* **Catalog text.** Mechanism descriptions name practice families only ("aimed at extract, plan tasks"). Which mechanisms help the sealed OOD families is ground truth that a live proposer must not read.

## 5. Deviations from the released code (deliberate, documented)

1. **No git.** Candidates are content-addressed artifacts, and the artifact id stands in for the git tree hash. "Fast-forward" becomes an update of the frontier's incumbent, and branches/worktrees become artifact ids in `prep.json`. Diff paths are stored relative to the run directory.
2. **Proposer protocol.** The code runs a multi-turn JSON action agent (list/read/edit/write/done, 40 turns). By default one `rsi.core.Editor` call returns whole files plus the done() JSON, or an `AgentEditor` edits in place. **`Config(proposer_protocol="json_actions")`** (retry round 2) runs the code's agent instead (`rsi.rrsi.agentic.JsonActionProposer`): the code's SYSTEM_TMPL and ROUND CONTEXT verbatim, the actions `list_files` / `read_file` / `list_traces` / `read_trace` / `edit_file` / `write_file` / `done` over an in-memory, path-jailed copy of the harness, `MAX_TURNS = 40`, `MAX_EDITS = 80`, `TRACE_READ_CAP = 60,000`, the code's done() checks (zero edit actions, budget, fields, K, reserved slot) and abort bounces. `tests/rrsi/test_rrsi_agentic.py` runs the reference's `propose()` and the port on the same scripted replies: identical prompts (with the constitution as a prefix block), system prompts (with the code's JSON-only suffix), interaction logs, file results and outcomes. The offline mocks speak the rewrite protocol, so the default is unchanged. The JSON protocol renders the code's context verbatim, so the switch-aware history header of the ablation arms (item 16) applies to the rewrite protocol only; the rows it is given are still filtered by the arm's `history_conditioning`. The done() validation is the code's: required fields, K, ≤ b_t, reserved slot, zero-change bounce and abort bounce. Bounces are capped by `max_done_bounces = 3` instead of the 40-turn limit. The "zero file changes" check compares against the incumbent (the whole candidate) rather than counting this call's edit actions.
3. **Analyst and digesters.** The code gives them tool-using multi-turn loops (digest_many, grep/read). By default there is one digester call per trace with the rendered trace inline, and one aggregation call, using the same prompts, schemas and rules (the success schema's `habits` line is wrapped differently from the code's; whitespace only, kept so recorded live caches replay). **`Config(analyst="agentic")`** (retry round 2) runs the code's loops instead (`rsi.rrsi.agentic.AgenticAnalyst`): the batch analyst (30 turns) dispatches up to 8 digesters per `digest_many`, 6 in parallel, each a 15-turn read-only agent over the round's rendered traces (`r<t>/analysis/rendered/<task>.txt`) with `read_file` / `glob` / `grep` / an allow-listed `bash`, digests capped at 6,000 characters and written to `r<t>/analysis/digests/`; the proposer reads every digest of the round, as the code's `load_digests` does. Differential-tested against the reference's `analyze` / `digest_task` (identical prompts, digests and report). `Config.analyst="heuristic"`, the offline default when no analyst LLM is given, is a deterministic clusterer over grader feedback. `max_digests = 8` per round. **Every E-experiment row uses the heuristic analyst** (`_common.run_hw` / `run_aq` pass no analyst LLM; each row now records `analyst_mode`). The only exception is E1's `llm_analyst` robustness arm, which runs the three-lens LLM path on HarnessWorld with the mock digesters and aggregator. The AgentQA mock has no digester responses, so AgentQA always uses the heuristic analyst. The LLM path also runs in `validation/rrsi/offline_harnessworld` (mock) and in the live runs (Haiku).
4. **Critic precheck.** The denylist is the code's: the decision split's task ids (the coding adapter's task-name list), the domain's `critic_patterns` (id patterns, grader and reference artefacts) and the credential pattern. Literal answers and entity names are **not** in the precheck; as in the code, they are the LLM review's job (REJECT rule 1). `Config.precheck_answers=True` (extension, off) adds `Domain.leakage_terms()` (ids + answers of ≥ 3 characters + entities). Before the claims-audit fix this answer key was always on (§6.4, N3). The LLM review prompt is the code's.
   * **Scope, kept (a documented bug fix).** The scan covers the diff's *added* lines. The code greps the whole diff, including removed and unchanged context lines, so it rejects an edit that *deletes* flagged content, or any edit whose context lines happen to contain it. That contradicts the code's own docstring ("rejects edits that *encode* task names ..."). `Config.precheck_scope="diff"` reproduces the code's grep exactly. On the 53 candidate diffs of the three validation runs the two scopes never disagree. Nothing an accepted incumbent contains matches the precheck, so removed and context lines never hit.
   * Grader-artefact patterns: the generic patterns also reject harness code that imports `rsi`, touches `sys.modules` or walks the call stack/object graph. They are this in-process framework's analogue of the released adapters' "verifier / reward file / reference solution" patterns: the grader is `Domain.grade`, in the same process.
   * **Verdict parsing, kept (backend difference).** An LLM verdict must be a JSON object whose `verdict` is `accept` or `reject` (case-insensitive). Anything else counts as unparseable (3 attempts, then fail closed). The code calls its backend with `json_only=True` (a system-prompt suffix, "Output ONLY a single valid JSON object", plus `extract_json`, not an API-level JSON mode) and returns the first `{...}` span without checking it. With a model that does not follow the suffix reliably (Haiku through `claude -p`), that would turn an "Accept" verdict, or a reply wrapped in prose, into a silent rejection that starts a repair round.
5. **Component signals.** These come from `Domain.components` path globs, checked structural-first with `prompt` last, followed by the paper's generic structural regexes. The code uses hand-written, per-domain, very broad regex lists. `normalize` still receives the whole candidate diff, as in the code. `ALIASES` maps the generic structural signals onto a domain's own names (AgentQA calls client tools `tool`). A *declared* tag outside K (e.g. `tool` on HarnessWorld) is bounced by done() and re-tagged from the diff, as in the code. `Config.component_aliases=True` (extension, off) accepts `tool` for `client_tool`; before the fix this alias was always on (§6.4, N6).
6. **Driver.** On an exception the driver retries the same round (resume-safe) and stops after 3 consecutive failures. The code re-launches the next round, which then fails its trajectory precondition, so the effect is similar.
7. **Missing trials** are `Trial.error` values starting with `infra:` (the `rsi.core` convention). They score 0 with the full denominator and carry their task's weight (`Task.meta["weight"]`, else the weight the task's graded trials report), as the code's workspace adapter gives a missing trial the task's criteria count (§6.4, N4). `invalid_missing_frac` triggers one retry, then `eval_invalid`. The retry re-runs only the missing trials: the core `Evaluator` keeps every graded trial of the run in memory, so the retry is the code's "fill only missing trials" (verified, `test_eval_invalid_retry_reruns_only_the_missing_trials`).
8. **Extensions**, all off by default unless noted:
   * `budget_rounding="floor_at_bmin_last"`, which lets b_t reach b_min.
   * `bootstrap_small_k_correction`, which rescales the bootstrap se by √(k/(k−1)); see E10.
   * `calibration_repeats` (R base evaluations).
   * `heldout_monitor`, which scores each new incumbent on holdout and only logs it.
   * `RegularizerSwitches` for every mechanism, including `floor="S_t"` and `within_band` ∈ {shaped, strict, reject, admit}.
   * `Config.record_timestamps=False`, for byte-identical ledgers.
9. **Unregularized baseline** (not defined by any source; the spec's proposal): constant b_max, accepted-only history, no exploration, no critic (smoke only), and keep the argmax iff S′ > S_t.
10. **Ablation groups.** Proposal = {budget anneal, negative-evidence history, stall exploration}. Acceptance = {critic, floor, cost rule, within-band shaped rule, domain guards, prune directives}. E2 also reports pruning moved to the proposal group. The E2b "selector-only" arm uses exactly the same switches as "−proposal", so their numbers coincide.
11. **Resume fix (differs from the code).** Algorithm 2 uses `incumbent_component_counts(before_t=t)`, i.e. accepted edits from rounds < t only, so a round resumed after a partial history write reproduces the same novelty ν. Ledger nodes are upserted so their order survives a resume. A candidate's per-edit history and scoreboard rows are written in one append, and a torn last JSONL line is skipped on read.
12. **Reserved-slot check without a critic.** In the code, the diff-based reserved-slot check sits inside the critic loop. Here it also runs when the critic is ablated, with a pass-through reviewer and the same bounded repair loop, because it belongs to stall exploration (proposal side).
13. **Traces precondition** (as in the code): a round raises (an infra failure for the driver) if fewer than `0.5·min(|D|, n_fail + n_success)` incumbent traces are available.
14. **`paired_transfer`** runs each (arm, task, seed) rollout once. The win/tie/loss pass replays `transfer_report`'s trials from a shared trial cache, so a live task model is not paid twice. Besides the point-estimate `non_regression` flag, it reports `significant_regression`: the unseen splits whose paired CI lies entirely below the reference.
15. **Taxonomy-less domains** (`Taxonomy.trust_code_tags`, extension). The released code keeps a declared tag only if a domain or generic regex evidences it. On a domain that declares neither `components` nor `component_signals`, nothing can evidence `control_flow` / `config` / `output_plumbing` / `context_mgmt`. Every code edit was therefore re-tagged `prompt`, T_t collapsed to {prompt}, and once σ_t = 1 every reserved variant burned its 1 + `repair_rounds` proposer calls and ended as `critic_reject` (reproduced in `test_rrsi_review.py`). In that case only, a declared non-structural tag is kept for a code (non-text-only) diff, and an unverifiable code edit defaults to `control_flow`. Structural tags still need the generic structural evidence, so novelty ν and reserved slots on K_str cannot be faked. Domains with a taxonomy (HarnessWorld, AgentQA) are unaffected.
16. **Ablation arms see only the rules in force.** The released code has no ablation arms. Here, `default_constitution(cfg, taxonomy, switches)` writes the "How your work is judged" section from the active switches. For example, the unregularized arm is told "kept only if measured higher", and nothing about a floor, a cost rule, exploration or pruning. With `history_conditioning="accepted_only"` / `"none"`, the attribution scoreboard (itself evidence about rejected edits) is filtered to accepted candidates or hidden, and the history header drops "negative evidence". Before this fix, a live proposer in a baseline arm was steered by regularizers that were switched off. The full-RRSI prompt text is byte-identical to before (verified: identical ledgers, and the recorded live run replays from cache with 0 misses). The mocks ignore these texts but seed their RNG on the prompt, so ablation arms drew a new realization, and E1–E7, E9 and E12 were rerun.
17. **Float ties.** Algorithm 2 compares raw floats, exactly as the code does (`delta_S > delta`, `S' < floor`, `delta_C <= budget`, `shaped > 0`). The gates are RRSI's own (`RRSINoiseFloor`, `IncumbentFloor`, `RRSICostRule`, `GreedyImprovement` in `selection.py`), not the core gates with their `TIE_EPS = 1e-9`. `Config.tie_eps` (default 0.0) is the extension that treats smaller differences as ties; it changes decisions only at exact ties (18 of 6,000 random rounds, §6.4, N1).
18. **Degenerate δ.** If calibration yields δ = 0 (k = 1 bootstrap, or a harness whose trials never vary), `calibration.json` gets a `warning` and `RRSIRun.calibrate` raises a `RuntimeWarning`. The released code silently runs with a zero band.
19. **`m` is validated** (1 ≤ m ≤ 8 variant labels, 0 ≤ m_draft ≤ m).
20. **The proposer sees the code's context only.** The `round_directives` section restates what the code's context already carries: round and variant (variant brief), b_t (edit-budget section), σ_t, U_t and the reserved slot (E_t), B_t (prune section) and the trace task ids (list_traces). Like the code, it never shows δ, S*, the incumbent's score or T as directives. Also like the code, the rendered L_t's `detail` column quotes earlier decision reasons, which print S* and δ, from round 1 on. The constitution states the acceptance rules symbolically ("beta0 + beta1 x (gain)"), as the released SKILL.md files do. `Config.proposer_numbers=True` (extension, off) restores the numeric view. With it, the prompt is byte-identical to the pre-fix one apart from the history's BASELINE row (§6.4, N2, N5).
21. **Liveness smoke per the code.** A domain that overrides `Domain.smoke` keeps its own check. Otherwise RRSI runs the domain's `smoke` split, else the first `Config.smoke_n` evolve tasks (default 2, as the coding and workspace adapters; the `eng` preset uses 4 and `smoke_require_score`, as the eng adapter's `mean_combined_score > 0`). Each smoke task runs once at seed 0, and any execution error or missing trial fails the smoke. Before the fix it was `rsi.core.Domain.smoke`: 1 task, errors only (§6.4, N9).
22. **Resume-safe USD budget (extension; the code has no USD budget).** `spend.json` records the spend of every process that worked on a run directory (`rsi.rrsi.spend.SpendLedger`), checkpointed after every persisted step. A resumed run's `Budget(max_usd=...)` is checked against earlier processes plus this one. A process is charged its live spend plus the original price of the calls its `CachedLLM` replayed. On a resume, those replays are the killed process's calls that were not yet persisted, and on a $0 replay they make the budget bind where it bound originally.

## 6. Limitations

* **HarnessWorld is a stylised simulation.**
  * Magnitudes are not calibrated to the paper (unregularized tokens 71× H_0 here vs 2.4× in the paper).
  * The conclusions depend on world assumptions that are now explicit in `WorldConfig`: a random proposal is roughly neutral off the practice set, leaks and practice-tuned instructions are slightly harmful off-target, and a larger harness dilutes context (`context_penalty`; E1 shows the main result holds with it off).
* **Mock proposers are shallow.** They avoid rejected ideas but never "refine what has credit" and do not learn from the scoreboard. So the proposal-side regularizers are tested only mechanically. This is the likely reason "−proposal lowers OOD" is at best borderline: E2 gives −0.4 [−3.1, +2.3] in the current realization, −3.0 [−5.5, −0.4] and −2.3 [−5.0, +0.3] in earlier ones. It never comes with a higher evolve score: the selection side already filters the larger bundles well.
* **Results depend on the realization.** Several borderline effects changed significance across the four realizations (pre-review, first review, second review, claims-audit fix):
  * E7 hitchhiking: n.s. → significant → significant → significant.
  * E3 at 5% leaks: significant → n.s. → n.s. → n.s. (now a negative point estimate).
  * E5 OOD non-inferiority: failed → passed → failed → failed, the last two at 50 seeds.
  * E6 dead mechanisms: significant → n.s. (30 seeds) → significant (50 seeds) → significant.
  * E2 −proposal OOD: n.s. → n.s. → significant → n.s.
  * E1 "unregularized OOD near 0": met → met → missed → met by the point estimate. The CI lies below H_0, as in the missed realization.
  * E11 hardened split: significant → n.s.

  Treat effects whose CI bound sits near 0 as trends. The verdict column above reports the current realization and names the flips.
* **E8 was not run.** Re-proposal of falsified ideas needs a real LLM at scale.
* **AgentQA with SimModel is dominated by one mechanism** (routing computation through the Python tool), which every arm finds. There, the regularizers show up as leak blocking (0/5 vs 3–5/5 leaky finals). The token ratios (RRSI 1.18× vs unregularized 1.49× now; 2.01× and 1.04× in earlier realizations) and any transfer gap are not significant with 5 suites.
* **Proposer protocol.** It is single-shot rewrite (or `AgentEditor`) instead of the code's 40-turn JSON-action agent. Traces are inlined and capped (8 traces × 1,200 chars) rather than browsed with `read_trace`. The analyst is likewise single-shot per digest.
* **Live evidence is small.** There are two single runs (T = 2, Haiku in the search roles, SimModel as the task model).
  * The pre-fix run ($0.68) found a general Python-tool pipeline.
  * The run on the fixed code ($0.93, fresh cache; `live_smoke.json`, replayable at $0) found practice-family regex routers that the Haiku critic accepted and that do not transfer to OOD.
  * One sample each cannot separate the prompt change from sampling variance.
  * Headless `claude -p` calls took roughly 1–3 minutes each in this environment. Every experiment script accepts `--llm claude:haiku`. For HarnessWorld, the domain description shows the mechanism catalog (practice-family targets only) so that a real LLM can pick mechanisms. The mock-only knobs (shares, collapse bias, catch rate) have no effect on a live proposer.
* **The within-task bootstrap δ** (the faithful default) under-covers at k = 2 (E10). `bootstrap_small_k_correction=True` or `calibration_repeats ≥ 5` are the recommended settings for new problems.
* **E13 bugs, found and fixed by the implementer.** Two resume bugs appeared at the kill point between history records within a round.
  * Novelty counts included the round's own partial records. The released code has the same pattern (`incumbent_component_counts()` is computed after partial records may exist); we now count rounds < t only.
  * Ledger nodes were re-added with a reset `seq`.
* **Paper-level claims not reproducible here:** absolute benchmark numbers (Terminal-Bench, Harvey LAB, EngDesign) and cross-provider policies (Gemini). Only their CPU analogues are tested.

### 6.1 Adversarial review (2026-09-25): bugs found and fixed

These were fixed in place. Every experiment except E0 (unaffected) was then rerun at full settings.
1. **Offline runs were not deterministic across processes.**
   * The HarnessWorld mock consumed one random draw per element while iterating a `set` of rejected mechanism ids, so its choices depended on `PYTHONHASHSEED`: 4 hash seeds gave 3 different ledgers.
   * The AgentQA mock's self-consistency harness broke majority-vote ties with `max(set(finals), …)`, so the evaluated program itself was hash-seed dependent.
   * The earlier E13 "fresh process" resumes ran in the same interpreter and could not see this. E13 now resumes in a subprocess with a different hash seed, and `test_offline_run_is_identical_across_processes_and_hash_seeds` guards both domains.
2. **The mock repair was omniscient.** In any repair round, the HarnessWorld mock deleted every leaky edit (`bool(m.payload)`), including leaks the critic had missed. That flattered the critic in E1–E3 and E12. It now removes only the edits the objections name.
3. **Sealed-split information in the proposer's context.** HarnessWorld mechanism descriptions (in `describe()` and in the harness files) listed the OOD families each mechanism helps. They now name practice families only.
4. **Held-out monitor de-duplication bug.** Rows were written with `t + 1` but the check looked for `t`, so the second of two consecutive accepted rounds was never logged.
5. **Fidelity gaps.**
   * The reserved-slot diff check was skipped whenever the critic was ablated.
   * The code's traces precondition was missing.
   * `paired_transfer` evaluated every arm twice and ignored its `seed_offset` argument, which has been removed.
   * History appends were not atomic per candidate, and a torn line crashed every later round.
6. **Over-claiming in the notes.**
   * E2b was called "compute-matched" without saying on what. The arms are now matched on candidate count and rollouts, plus a new search-token-matched pass.
   * E4 labelled a pooled null rate of ≤ 2.3% as "near the calibrated level". Winner's-curse inflation produces that rate; round-0 nulls clear δ at 12.5% (nominal 8.2%).
   * E7's arm label said "4 → 1"; the released ceil schedule gives 4 → 2.
   * E10's docstring claimed held-out pairs.
7. **Genericity.** `tests/rrsi/test_rrsi_generic.py` runs RRSI unchanged on a new `FunctionDomain` (text normalization with a flaky executor and its own leak). It checks that the loop reads only the `evolve` split, that δ is calibrated, that the leak is caught by the precheck and repaired, that transfer is positive, and that the unregularized arm keeps the leak.

* **Domain guards bound each step, not the drift** (E11). As in the eng adapter, a guard compares the candidate with the current incumbent. A run can still lose validity through a series of sub-tolerance steps: −3.6 pts over 12 rounds with guards on, −10.6 off. A floor-style guard relative to the best validity seen would close this gap. That would be an extension, not the released rule.
* **Ablation prompts.** The switch-aware constitution (§5, item 16) is our choice for the baselines. The paper does not say what prompt its "unregularized" arm used. The mocks ignore prompt text, so this matters only for live runs.

### 6.2 Second adversarial review (2026-09-25): bugs found and fixed

The previous review's findings (§6.1) were re-checked and hold. This pass found and fixed the following. E1–E7, E9, E11 and E12 were rerun at full settings (E5 and E6 at 50 seeds). E10 and E13 were rerun unchanged.

1. **Reserved exploration slots burned on any taxonomy-less domain.** On a `FunctionDomain` without `components`, every declared code tag was re-tagged `prompt`, so T_t = {prompt}. Once σ_t = 1, every reserved variant spent 1 + `repair_rounds` proposer calls and ended as `critic_reject`. It was reproduced on a new unit-conversion domain: all 4 stalled rounds lost variant B. Fixed with `trust_code_tags` (§5, item 15), and regression-tested in `test_taxonomy_less_domain_keeps_code_tags_and_reserved_slots_work`, which fails with the fix disabled.
2. **Ablation arms were told the full RRSI reward and shown negative evidence.** The constitution always described the floor, cost rule, exploration and pruning, even for the unregularized arm. The attribution scoreboard (hits and unpredicted regressions of *rejected* edits) was shown even with `history_conditioning="accepted_only"` / `"none"`. For a live proposer, this leaked the regularizers into the baselines. Fixed with switch-aware text and a switch-aware scoreboard view (§5, item 16). The full-arm prompts are byte-identical (checked on ledger fingerprints and by the 0-miss live replay).
3. **Grader tampering by stack walking.** Harness code that walks `sys._getframe().f_back` to the `FunctionDomain` and replaces `grade_fn` scores 1.0 and poisons every later grade in the process. The test demonstrates this against the core `Evaluator`. The critic precheck now rejects stack/object-graph walking (`sys._getframe`, `inspect.currentframe/stack`, `f_back`, `f_globals`, `gc.get_objects/referrers`, `__globals__`) before any evaluation.
4. **Silent zero noise band.** With k = 1, or a harness whose trials never vary (e.g. H_0 fails every task), the bootstrap gives δ = 0 and the floor and band silently degenerate. This now yields a `warning` in `calibration.json` and a `RuntimeWarning`.
5. **Experiments could average in unfinished runs.** `drive` turns 3 consecutive round exceptions into `stop_reason="infra_failures"`, and `run_hw` / `run_aq` never checked it. Offline runs now raise if a run did not reach `max_rounds`. Live runs record `stop_reason` / `rounds_settled` per row. Every row of the rerun reached `max_rounds`.
6. **`run_aq` transfer used SimModel even when the task model was live.** Fixed: transfer uses the run's task model. Offline numbers are unchanged, because SimModel is stateless.
7. **Smaller issues.**
   * The LLM analyst crashed the round (as an "infra failure") on `"n_tasks": "many"` or non-list sections; it now falls back to the heuristic.
   * The ablation gates now use the core's float-tie tolerance.
   * `m` / `m_draft` are validated.
   * `paired_transfer` reports `significant_regression`.
   * `default_constitution` is exported.
8. **Missing experiment.** E11 (domain guards) had never been run. It is now `experiments/rrsi/e11_guards.py`, a third domain built through the public API with a user-supplied `MetricGuard`, and it reproduces.
9. **Over-claiming corrected.** The notes said E5 was "reproduced (OOD non-inferior)". The check fails in 2 of 3 realizations, including at 50 seeds, so it is now marked partial. The E1 and E2 rows now report the realization flips.

### 6.3 Stage-B validation audit (2026-09-25): bugs found and fixed

An independent, adversarial step-by-step audit of the from-scratch validation runs (`validation/rrsi/AUDIT.md`) re-derived every step from raw trials with its own code (`experiments/rrsi/validate_rrsi_stepcheck.py`, which imports nothing from `rsi.rrsi`). Every Algorithm 2 decision, δ, b_t, σ_t, T_t/U_t, B_t, ν, S* and argmax matched in all three runs. It found and fixed:

1. **Phantom credit in the AgentQA mock proposer.** It could bundle `[aq:self_consistency]` (base = sc3) with `[aq:python_tool]` (base = tool). The second rewrote `solve()` and erased the first, but both stayed declared, so L_t recorded "self-consistency ... ACCEPTED ΔS +0.625" for machinery that was not in the harness (`offline_agentqa` r0A). The mock no longer bundles two ideas that set the same harness field. Regression test: `test_agentqa_mock_never_declares_an_edit_a_later_edit_overwrote` (fails without the fix).
2. **The heuristic analyst reported solved tasks as the top failure mode.** With |D| ≤ `n_fail_traces` (AgentQA: 20 ≤ 22) every task fills a "fail" slot, as in the code's `build_traces`. The heuristic clusterer then labelled solved traces "tasks end with: Correct (answer <v>)" and, from round 3 on, ranked it first in F_t (19 tasks, loss 0), so the proposer's `targets_mode` pointed at solved tasks. A trace whose reward is 1.0 is now success evidence. In LLM mode, solved fail-slot traces go to the success lens after the genuine wins (the code's analyst picks the lens per task from the score table). This leaves HarnessWorld and the recorded live run unchanged: a from-scratch HarnessWorld re-run gives an identical history, and the live run replays from its cache with 0 misses. Regression test: `test_heuristic_analyst_never_reports_solved_tasks_as_a_failure_mode`.
3. **Audit message.** `audit.py` said "dropped as no_proposal" for a critic repair that shipped nothing. That candidate is in fact `critic_reject`. It now reports the recorded gate failure.

`offline_agentqa` was re-run from scratch. Because the mock seeds its RNG on the prompt, the result is a different realization; the first run is kept as `validation/rrsi/offline_agentqa_superseded/`. **Not re-run at the time:** the AgentQA parts of E1b, E12 and E13 in `results/rrsi/` (outside this audit's scope). They were rerun in the claims-audit fix stage (§6.4).

### 6.4 Claims-audit fixes (2026-09-25): mismatches with the released code

The claim-by-claim paper audit (`docs/methods/rrsi/claims-audit.md` §3) compared this package with `google-research/rrsi@be50316`. A randomized differential test imported the reference directly, and the audit found nine mismatches that neither review had flagged (N1–N9). Every one was reproduced and then fixed or dispositioned. For each, `tests/rrsi/test_rrsi_fidelity.py` holds a regression test that fails on the pre-fix code; N7's test pins behaviour that was already correct. The full log, with file:line pointers and evidence, is the claims audit's "Fix log".

| # | mismatch | now (default = the code) | old behaviour, where kept |
|---|---|---|---|
| N1 | Algorithm 2 used a 1e-9 tie tolerance (18 of 6,000 random rounds decided differently, all exact ties) | raw float comparisons; RRSI's own gates (§5, item 17) | `Config.tie_eps=1e-9` |
| N2 | the proposer saw δ, S*, S_t, T and the numeric β/w | directives and SKILL.md as in the code (§5, item 20) | `Config.proposer_numbers=True` |
| N3 | the precheck held the evolve answers (an oracle) | task ids + domain/grader patterns; answers go to the LLM review (§5, item 4) | `Config.precheck_answers=True` |
| N4 | a missing trial got weight 1 | the task's weight (§5, item 7) | – |
| N5 | L_t dropped the BASELINE row | rendered as in the code | – |
| N6 | a declared `tool` was aliased to `client_tool` | bounced by done(), re-tagged from the diff | `Config.component_aliases=True` |
| N7 | "the eval_invalid retry re-measures the whole job" | **not reproduced**: the core `Evaluator` keeps the run's graded trials in memory, so the retry already re-runs only the missing ones, like the code's resume-safe runner | – (test pins it) |
| N8 | every E-experiment used the heuristic analyst | documented per row (`analyst_mode`); E1 adds a three-lens LLM-analyst arm (HarnessWorld mocks) with the same verdicts | – |
| N9 | the smoke ran 1 task, errors only | 2 tasks (eng: 4 + mean score > 0), or the domain's own smoke (§5, item 21) | – |

The validation register's open items were also closed:
- **Short answers slipping past the precheck:** resolved by N3. On the fixed code, the Haiku critic rejects the recorded live leak on its own.
- **A resumed run's USD budget forgot the killed process's spend:** `rsi.rrsi.spend` (§5, item 22).
- **The AgentQA split overlap:** fixed in core, and verified.
- **TRACE.md's superseded segment:** core rendering; documented.

Along with the fixes, the precheck's added-lines scope and its strict verdict parsing are kept as documented deviations (§5, item 4), with `precheck_scope="diff"` for the code's grep. The AgentQA parts of E1b, E12 and E13, stale since stage B, were rerun.

**Reruns.** Every experiment that runs the loop (E1–E7, E9, E11–E13) was rerun at full settings on the fixed code. The prompt changes reseed the mocks, so every arm is a new realization: the fourth for the ablation arms, the second for full RRSI. E0 and E10 do not run the loop. E10 was rerun anyway: its HarnessWorld rows are byte-identical, and its AgentQA rows moved slightly because the core suite de-duplication changed suite seed 1 (bootstrap clearance 90.7% → 90.9%). Both offline validation runs were regenerated (`validation/rrsi/RUNS.md`). Live spend of this stage: see the claims audit's Fix log.

### 6.5 Retry round 2 (2026-09-29): second attempt on the open claims

The claims audit's §6 holds the preregistration and §7 the per-claim results; this section lists what changed in the code and which experiments were added.

**Code (claims M4, M28; root cause: implementation).** `rsi/rrsi/agentic.py` ports the released code's agentic protocols as opt-ins (§5, items 2–3): `Config(proposer_protocol="json_actions")` and `Config(analyst="agentic")`. `loop.py` builds them when selected and passes the incumbent's traces and task means to the JSON proposer (for `list_traces` / `read_trace`) and the round directory to the analyst (for its rendered traces and digests); the defaults are unchanged, and the recorded live smoke still replays from its cache with 20/20 hits. `tests/rrsi/test_rrsi_agentic.py` (7 tests) pins the protocols and runs the reference's `propose()`, `analyze()` and `digest_task()` side by side with the ports on scripted replies (identical prompts, logs, files, digests, reports); the differential tests skip when `$RRSI_REF_SRC` is absent. A live smoke with Haiku through `claude -p` did not complete: 43% of the analyst's and digesters' replies were not a single JSON object (the model emits `<function_calls>` wrappers; the code has no API-level JSON mode either: its `json_only` is a system-prompt suffix plus `extract_json`, which relies on Opus 4.8 following the suffix over the plain Messages API), so it was stopped at $1.18. The run's USD `Budget` is checked between persisted steps, so it did not stop the analyst step (cap $1.0); this is a limitation of our budget extension.

**New experiments** (all offline unless marked live; results in `results/rrsi/`):

| script | claims | what it adds |
|---|---|---|
| `e10b_reference_calibration.py` | M37, C19 | the reference's own `calibrate()` on the E10 pools: 90.8% / 91.1% clearance at k = 2 (not ~97.5%); R = 2 noisy (CV 0.70); non-exchangeable trials break even the corrected δ (97.4% → 87.2% at τ = 0.5) |
| `e12b_policy_headroom.py` | L12 | search policies at the paper's H_0 levels (74.2 / 64.6): the weaker policy gains +5.4 [+4.4, +6.4] pts more on evolve |
| `e12c_curvature_split.py` | L12 (review follow-up) | re-runs E12b's two arms and scores each final harness under both policies: +3.3 of the +5.4 is logistic-link curvature, +2.1 [+1.0, +3.3] search |
| `e2c_ablations_workspace.py` | L1, L3, L4, C7, M35 | Table 2 at the workspace preset, 100 worlds, plus unregularized variants and a prompt-collapsing proposer (S1): −proposal lowers OOD only under S1 (−2.2 [−3.5, −0.8]); with pruning counted as proposal it raises OOD (+2.7 [+0.8, +4.5]) |
| `e15_metaharness_rival.py` | L6, L8, L9, L31 | `rsi.metaharness` run unchanged on HarnessWorld with an RRSI-matched mock proposer, same rollouts: RRSI − Meta-Harness evolve −17.0, OOD +18.7; Meta-Harness keeps 12.1 leaky mechanisms vs 0.5 |
| `e4b_null_luck.py` | L15 | lucky nulls at 100 worlds: 10.6% of nulls kept, the keep-if-better rate (the nulls cost nothing, so the within-band rule degenerates) |
| `e4c_costly_nulls.py` | L15 (review follow-up) | the same with nulls that cost tokens as in the domain default: 6.8% kept vs 10.4% for keep-if-better (paired −3.5 [−4.7, −2.4]) |
| `e9b_stall_routing.py` | L20 | the share of stalled rounds whose budget reaches an untried component (98.7–98.8% on vs 11–18% off) |
| `e5b_cost_rule_power.py` | L16 | the complexity term at 1,200 worlds (powered for the 1-pt non-inferiority margin): tokens −4.9× H_0, but OOD −1.7 [−2.2, −1.1] |
| `e14_live_critic.py` (live, $0.43) | L13 | the Haiku critic on 24 labelled diffs: 12/12 leaks rejected, 9/12 generic edits accepted |
| `e8b_history_probe.py` (live, $1.56) | L19 | round-6 proposer prompts with and without negative evidence, sent to Haiku: 9 worlds (spend cap), 0 redraws in either condition |
| `live_agentic_smoke.py` (live, stopped) | M4, M28 | see above |

## 7. Running the tests and experiments

```bash
python -m pytest -q tests/rrsi/                 # 84 tests, ~25 s (incl. test_rrsi_fidelity.py: claims-audit fixes;
                                                #  test_rrsi_agentic.py: the agentic protocols vs the reference)
python experiments/rrsi/e0_overfitting_trap.py            # 5 s, LLM-free
python experiments/rrsi/e1_overfitting.py                 # 50 seeds HW + 5 AgentQA suites
python experiments/rrsi/e2_ablations.py                   # 8 arms x 50 seeds + 2 token-matched arms (~5 min on 3 cores)
python experiments/rrsi/e3_critic.py   ... e13_resume_readjudicate.py
python experiments/rrsi/e11_guards.py                     # domain guards, 30 seeds (~10 s)
python experiments/rrsi/live_smoke.py --llm claude:haiku --cache-dir .rsi_cache/rrsi_live_fix   # small live run (fresh cache)
python experiments/rrsi/live_smoke.py --llm claude:haiku --cache-dir .rsi_cache/rrsi_live_fix --cache-only   # $0 replay
python experiments/rrsi/e1_overfitting.py --llm claude:haiku --seeds 1 --quick   # live showcase (costs money)
# retry round 2 (docs/methods/rrsi/claims-audit.md section 6-7)
python experiments/rrsi/e10b_reference_calibration.py      # M37, C19: the reference's own calibrate() (needs $RRSI_REF_SRC)
python experiments/rrsi/e12b_policy_headroom.py            # L12: weak vs strong search policy at the paper's H_0 levels
python experiments/rrsi/e2c_ablations_workspace.py         # L1, L3, L4, C7, M35: Table 2 at the workspace preset, 100 worlds
python experiments/rrsi/e15_metaharness_rival.py           # L6, L8, L9, L31: rsi.metaharness on HarnessWorld (after e2c)
python experiments/rrsi/e4b_null_luck.py                   # L15: lucky nulls, 100 worlds
python experiments/rrsi/e4c_costly_nulls.py                # L15: lucky nulls that cost tokens (review follow-up)
python experiments/rrsi/e12c_curvature_split.py            # L12: curvature vs search split of E12b (review follow-up)
python experiments/rrsi/e9b_stall_routing.py               # L20: where the budget goes when the run stalls
python experiments/rrsi/e5b_cost_rule_power.py --start 0 --stop 400   # L16 (then 400-800, 800-1200, --aggregate)
python experiments/rrsi/e14_live_critic.py --cache-dir DIR          # L13: the Haiku critic on 24 labelled diffs (live)
python experiments/rrsi/e8b_history_probe.py --cache-dir DIR        # L19: redraws of rejected mechanisms (live)
python experiments/rrsi/live_agentic_smoke.py --cache-dir DIR       # M4, M28: the ported agentic protocols (live)
python -m pytest -q tests/rrsi/test_rrsi_validation.py         # trace coverage, write-only monitor, audit, stage-B regressions (~7 s)
python experiments/rrsi/validate_rrsi.py offline_agentqa  # from-scratch traced runs -> validation/rrsi/<run>/
python experiments/rrsi/validate_rrsi.py offline_harnessworld
python experiments/rrsi/validate_rrsi.py live_agentqa --max-usd 2.0   # haiku in every role (costs money)
```

The tests (84) take about 25 s. Every script accepts `--llm sim|claude:<model>`, `--seeds N`, `--quick` and `--workers`, and writes `results/rrsi/<name>.json` (config, per-seed rows, mean + 95% bootstrap CI, paired differences, checks, verdict) plus a PNG. E0 and E10 are LLM-free and ignore `--llm`.

## 8. Per-iteration trace, shadow monitor and step audit

This section covers what a run records, and how to check each recorded step.

**Trace.** `run(..., out_dir=...)` writes `out_dir/trace.jsonl` by default (`Config.trace`; a run without `out_dir` is not traced). Render it with `rsi.trace.inspect(out_dir)`, which writes `TRACE.md`. `rsi.rrsi.tracing.RRSITrace` maps Algorithm 1 and Algorithm 2 onto the uniform event kinds:

| kind | what is recorded |
|---|---|
| `run_start` | config, switches, K and K_str, split sizes, LLM per role, gates, the b_t schedule, the budget, the proposer system prompt and the constitution (the stable prompt prefix, stored once and identified by its sha) |
| `baseline` / `eval` | per-task means, raw per-trial rewards and tokens, the job seeds, and the per-task change vs H_t; domains that expose `audit_truth` (HarnessWorld) also get report-only ground truth |
| `noise` | δ, method, z, sd_null, bootstrap se, and any degeneracy warning |
| `round_start` | incumbent, S*, δ, trajectory, b_t and its inputs, σ_t with the stall arithmetic, T_t, U_t, reserved variants, B_t with g_t, and history and scoreboard sizes |
| `analysis` | F_t as text plus the full report, the traces read (fail and win ids with scores), and every digester and analyst LLM exchange |
| `proposal` | one event per proposer call (initial, done() bounce, critic repair): the prompt without the constant constitution prefix, the reply, the declared edits, the done() outcome, and the actual diff vs H_t |
| `critic` | stage (precheck or LLM), objections, risk notes, the LLM payload and raw replies, and whether a reserved-slot check overrode an accept |
| `note` | tagging (declared vs diff-normalized component per edit), the liveness smoke, drops before evaluation, and resume reuse |
| `gate` | Algorithm 2 per candidate: S', C', S_t, C_t, S*, δ, floor, dS, dC, ν, band branch, β0 + β1·dS, the shaped score, and every gate's own verdict |
| `decision` | kept candidate (argmax S' over the admissible set) or none, incumbent before and after, S* before and after |
| `state` | loop state after the round |
| `monitor` | the shadow monitor's holdout and OOD scores for each new incumbent |
| `run_end` | stop reason, final incumbent, trajectory, per-role usage, spend, and the monitor's own usage |

**Shadow monitor.** When the domain has holdout or OOD splits, `rsi.trace.ShadowMonitor` scores H_0 and every new incumbent on them (`Config.shadow_monitor`, `shadow_monitor_k`). It is write-only by construction:
- It runs after the round is settled.
- It evaluates through `tracing.sealed_view(domain)`, a copy of the domain whose task suite holds only the sealed splits. The loop's own suite is therefore never asked for a sealed split, and `test_rrsi_generic`'s evolve-only split spy still holds.
- It uses `tracing.isolated_llm(llm_task)`, a view of the task model with its own usage meter, so its spend never enters `res.usage` or the `Budget`.
- Every tracing call is wrapped: an error becomes a `note` event and never propagates.

`tests/rrsi/test_rrsi_validation.py` proves these properties. With the monitor on, with it off, and with the trace off, the runs produce identical ledgers, history, attribution, decisions, trajectory, usage and rollouts. A USD budget binds identically. A tracer that raises on every event leaves the run unchanged. The loop's suite sees only `evolve` reads.

**Audit.** `rsi.rrsi.audit.audit_run(out_dir, domain)` re-derives every traced step from the trace alone, using the paper's formulas:
- the b_t schedule, σ_t, T_t and U_t, and the reserved variants;
- Ŝ from the raw trials;
- δ = z·sd_null (and, for the bootstrap, sd_null against the plug-in within-task formula);
- dS, dC, the floor and the cost or shaped rule;
- the argmax, S* and the incumbent chain;
- that critic-rejected candidates were never evaluated;
- that no sealed-split id or question reached a proposer, analyst or critic input.

Each check reports pass, fail, unverifiable or info. `audit.json` is written next to the trace. A corrupted step (for example a flipped admissibility verdict) is reported as `fail` (tested).

**Deviation introduced by this change.** Within a round, the directives of steps 2–3 (b_t, σ_t, E_t, B_t, L_t) are now computed *before* the analyst's F_t, so the trace opens each round with the full loop state. They do not depend on F_t, so decisions are unchanged (all earlier tests pass, and the ledgers are identical). `proposal.json` no longer receives the captured prompts; these live in the trace.

**From-scratch validation runs.** `experiments/rrsi/validate_rrsi.py` writes to `validation/rrsi/<run>/`. The results and round-by-round narratives are in `validation/rrsi/RUNS.md`.

## Small-k correction on by default (2026-10-26)

`Config.bootstrap_small_k_correction` now defaults to `True`: the within-task bootstrap of one k-trial evaluation (as in the reference code) underestimates the null sd by sqrt((k-1)/k), so an unchanged harness fell below `S* - delta` about 8% of the time at k = 2 instead of 2.5% (`docs/core/implementation.md`, C1). `False` restores the reference estimate; the paper presets fix `delta` and are unaffected. `audit.py` applies the same factor when it re-derives a corrected run's bootstrap sd. Test: `tests/core/test_noise_band_defaults.py`.

## Regression repair, off by default (2026-12-30)

`Config.regression_repair=True` adds one step to a round, adapted from Error Books (arXiv 2612.16674). When an evaluated candidate
helped some tasks and broke others, each by more than the incumbent's expected run-to-run noise (point estimates, as in the paper), the proposer gets one extra call: keep
what helped, fix or drop what broke. It sees the broken and the fixed tasks, and the candidate's own edits. The result joins the
round as an extra candidate (`A` gives `Afix`) and faces the critic (one review), the smoke test, a fresh evaluation and
Algorithm 2 like any other. The original stays in the round and wins ties. A repair that changes nothing, or reverts to the
incumbent, is dropped without an evaluation. It needs `k >= 2` and costs up to one proposer call, one review and one evaluation
per repaired candidate. The paper's acceptance thresholds and meta-level are not implemented. It is unrelated to
`repair_rounds`, which answers the critic's objections. Code: `rsi/rrsi/repair.py`; tests: `tests/rrsi/test_rrsi_repair.py`.

**E16, offline (`experiments/rrsi/e16_regression_repair.py`, 200 seeds, HarnessWorld).** The criterion was fixed before the run:
repair must beat the same RRSI given the same rollouts as extra rounds, on unseen tasks. **It did not.** Points of accuracy
on unseen tasks, 95% intervals:

| Comparison | Default edit budget (4 -> 1) | Always 4 edits |
|---|---|---|
| repair on, minus off | +0.72 [-0.14, +1.58] | +0.58 [-0.37, +1.49] |
| **repair on, minus off with the same rollouts** | **-0.40 [-1.29, +0.49]** | **-0.29 [-1.25, +0.66]** |
| repair on, minus "drop a random edit" instead | +0.09 [-0.59, +0.75] | -0.10 [-0.95, +0.70] |

A single described repair does no harm (+0.08 [-0.05, +0.20] and +0.21 [+0.10, +0.32] points over the candidate it repairs), and
dropping a random edit does (-0.45 and -0.32). That difference does not reach the final result: spending the same
rollouts on more rounds is at least as good within the intervals. The mock proposer's repair is crude (it drops the edit whose description
best matches the damage), so this says little about how well a real model repairs.

**Live, small (`experiments/rrsi/live_regression_repair.py`, Haiku in every role, hard ticket routing, about $7.40).** The first
change was written by hand: routing rules that fix some of the 37 search tickets and break others. Haiku repaired it four times
independently. The control is four ordinary first proposals by Haiku. Accuracy on 75 held-out tickets, one trial each:

| Prompt | Accuracy | Minus the seed, 95% interval |
|---|---|---|
| seed | 0.707 | |
| hand-written change | 0.627 | -0.080 [-0.213, +0.040] |
| repairs 1-4 | 0.827, 0.907, 0.827, 0.893 (mean 0.863) | +0.120 to +0.200, every interval above zero |
| fresh proposals 1-4 | 0.707, 0.707, 0.907, 0.693 (mean 0.753) | one at +0.200 [+0.093, +0.307]; three at about zero |

All four repairs were kept by Algorithm 2, and so was one of the four fresh proposals. So a real model can keep the gains of a mixed
change and undo its damage. It does **not** show that repair is the better use of a round:
- The hand-written rules contain four of the task's six house rules, too broadly put. The repairs started from them; the
  fresh proposals did not.
- Four against four is too few: a gap this large in the means (11 points) arises by chance in 14% of random splits.
- It is one task, one model and one starting change. In an earlier attempt, before the task description said that company
  rules are legitimate, the critic rejected that change four times and nothing was measured.
- The control was added after the first repair had been scored on the search tickets.

**Recommendation: leave it off.** Consider it only when evaluated candidates often help some tasks and break others and more
rounds are not an option, and check the result on held-out tasks.
