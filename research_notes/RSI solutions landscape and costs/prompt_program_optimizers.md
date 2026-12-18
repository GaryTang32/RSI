# Prompt / program / skill optimizers for LLM systems (no weight updates), as of Dec 2026

Scope: methods and libraries that improve a text artifact (prompt, multi-module program's instructions and demos, skill/context/playbook file) while the LLM stays frozen. Research done 2026-12-16. GitHub REST/GraphQL was blocked in this session, so star counts come from GitHub web pages fetched on 2026-12-16 and read by a summarizer (approximate, rounded as GitHub shows them). Items tagged **[not re-verified 2026-12]** come from primary sources I know but could not re-fetch this session; the report writer should treat them as older information and check them.

## 1. Who maintains each method, what license, and how active and widely adopted is it (late 2026)?

### Takeaway
DSPy (with GEPA inside it) and standalone GEPA are clearly the most adopted, and both are MIT-licensed. GEPA was an ICLR 2026 oral and lists 50+ production users. In 2026 the newest active area is skill-file optimizers, led by Microsoft's SkillOpt (MIT, May 2026, v0.2.0 in July 2026) and ACE (SambaNova/Stanford/Berkeley, ICLR 2026). TextGrad and Trace are mature research libraries with slower development, and promptim (LangChain) is still labelled experimental.

### Cited Findings
**DSPy (Stanford NLP; Databricks contributors)**
- Repo stanfordnlp/dspy: ~39.5k stars, ~3.6k forks, MIT license. The page did not show a releases count. — [GitHub stanfordnlp/dspy](https://github.com/stanfordnlp/dspy)
- DSPy paper: Khattab et al., "DSPy: Compiling Declarative Language Model Calls into Self-Improving Pipelines", ICLR 2024. **[not re-verified 2026-12]** — [arXiv 2310.03714](https://arxiv.org/abs/2310.03714)
- MIPROv2 paper: Opsahl-Ong et al., "Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs" (EMNLP 2024). It reports MIPROv2 beating baselines on 5 of 7 programs, by up to 13% accuracy with Llama-3-8B. **[not re-verified 2026-12]** — [arXiv 2406.11695](https://arxiv.org/abs/2406.11695)
- DSPy optimizers: BootstrapFewShot, BootstrapFewShotWithRandomSearch, KNNFewShot, LabeledFewShot, COPRO, MIPROv2, SIMBA (Stochastic Introspective Mini-Batch Ascent), GEPA, BootstrapFinetune and BetterTogether (the last two update weights, so they are out of scope). **[not re-verified 2026-12]**: the docs page fetch only returned a redirect stub. — [DSPy optimizers docs](https://dspy.ai/learn/optimization/optimizers/)

**GEPA (gepa-ai; Agrawal et al.; UC Berkeley, Stanford, Databricks, MIT, Notre Dame, BespokeLabs)**
- The paper has 17 authors, including Lakshya A Agrawal, Koushik Sen, Ion Stoica, Dan Klein, Matei Zaharia, Christopher Potts, Alexandros Dimakis and Omar Khattab. v1 appeared 2025-07-25 and v2 on 2026-02-14. — [arXiv 2507.19457](https://arxiv.org/abs/2507.19457)
- The paper was accepted as an ICLR 2026 Oral. — [ICLR 2026 oral page](https://iclr.cc/virtual/2026/oral/10009494); [ICLR proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/0e9e708b6f48e14fd0ac29e167413f76-Abstract-Conference.html)
- Repo gepa-ai/gepa: ~7.9k stars, 664 forks, MIT. It offers the `gepa.optimize`, `dspy.GEPA` and `optimize_anything` APIs. — [GitHub gepa-ai/gepa](https://github.com/gepa-ai/gepa)
- Adoption claims from the README (self-reported): "50+ production uses", including Shopify, Databricks, Dropbox, OpenAI, Pydantic, MLflow and Comet ML. Integrations include DSPy, MLflow, Comet Opik, Pydantic AI and Google ADK. Named users are Microsoft AI (MAI-Thinking-1) and Nubank. — [GitHub gepa-ai/gepa](https://github.com/gepa-ai/gepa)

**SkillOpt (Microsoft Research with SJTU, Tongji and Fudan)**
- Paper: "SkillOpt: Executive Strategy for Self-Evolving Agent Skills", arXiv 2605.23904, May 2026. Corresponding authors are Yifan Yang (Microsoft) and Xue Yang (SJTU), and Chong Luo and Dongdong Chen are among the Microsoft authors. — [arXiv 2605.23904 HTML](https://arxiv.org/html/2605.23904v1); [MSR publication page](https://www.microsoft.com/en-us/research/publication/skillopt-executive-strategy-for-self-evolving-agent-skills/)
- Repo microsoft/SkillOpt: MIT license. v0.2.0 was released 2026-07-02 on PyPI (`pip install skillopt`, Python 3.10+). v0.2.0 adds integration shells for Claude Code, Codex, Copilot and Devin. Backends include `claude_code_exec`, `codex_exec`, `cursor_exec` and `copilot_exec`, and there is an optional WebUI. The page showed **~20.0k stars and 1.9k forks**. That is very high for a repo only about 7 months old, so the figure should be re-checked. — [GitHub microsoft/SkillOpt](https://github.com/microsoft/SkillOpt)

**ACE, Agentic Context Engineering (SambaNova Systems, Stanford, UC Berkeley)**
- Authors are Qizheng Zhang, Changran Hu, … Urmish Thakker, James Zou, Kunle Olukotun. The paper is arXiv 2510.04618 (CC BY 4.0) and appeared at ICLR 2026. Code is at ace-agent/ace. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3); [ICLR 2026 poster](https://iclr.cc/virtual/2026/poster/10008343); [GitHub ace-agent/ace](https://github.com/ace-agent/ace)
- A Microsoft Research publication page also lists the ACE paper. — [MSR page](https://www.microsoft.com/en-us/research/publication/agentic-context-engineering-evolving-contexts-for-self-improving-language-models/)

**TextGrad (Stanford, James Zou lab)**
- Repo zou-group/textgrad: ~3.8k stars, 297 forks, MIT, 140 commits on main. It has a new "experimental" litellm-based engine, and the older engines are slated for deprecation. The repo announced on 2025-03-19 that TextGrad was published in Nature (vol. 639, pp. 609–616, 2025). — [GitHub zou-group/textgrad](https://github.com/zou-group/textgrad)
- Paper: Yuksekgonul et al., "TextGrad: Automatic 'Differentiation' via Text". — [arXiv 2406.07496](https://arxiv.org/pdf/2406.07496)

**Trace / OptoPrime (Microsoft Research; Ching-An Cheng, Allen Nie, Adith Swaminathan)**
- Repo microsoft/Trace: ~769 stars, 68 forks, MIT, 447 commits. It describes itself as "a beta version" and says it "was implemented and maintained by the authors while they were at Microsoft". The newest dated README update is 2025-02-07, so activity looks low in 2026. It ships OPRO, TextGrad and OptoPrime as optimizers. — [GitHub microsoft/Trace](https://github.com/microsoft/Trace)
- Paper: "Trace is the Next AutoDiff" (NeurIPS 2024). **[not re-verified 2026-12]** — [arXiv 2406.16218](https://arxiv.org/abs/2406.16218)

**OPRO (Google DeepMind)**
- Yang et al., "Large Language Models as Optimizers" (ICLR 2024). The code is in google-deepmind/opro. **[not re-verified 2026-12; star count and license not fetched]** — [arXiv 2309.03409](https://arxiv.org/abs/2309.03409); [GitHub google-deepmind/opro](https://github.com/google-deepmind/opro)

**Promptbreeder (Google DeepMind)**
- Fernando et al., "Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution" (2023). I know of no official code release. **[not re-verified 2026-12]** — [arXiv 2309.16797](https://arxiv.org/abs/2309.16797)

**EvoPrompt (Tsinghua and Microsoft; Guo et al., ICLR 2024)**
- Connects LLMs with evolutionary algorithms (GA and DE). The repo is beeevita/EvoPrompt. **[not re-verified 2026-12]** — [arXiv 2309.08532](https://arxiv.org/abs/2309.08532)

**APE (University of Toronto / Vector; Zhou et al., ICLR 2023)**
- "Large Language Models Are Human-Level Prompt Engineers". The repo is keirp/automatic_prompt_engineer. **[not re-verified 2026-12]** — [arXiv 2211.01910](https://arxiv.org/abs/2211.01910)

**AdalFlow (SylphAI; Li Yin)**
- A PyTorch-like library with "LLM-AutoDiff" textual-gradient optimization of prompts and demos across graph pipelines. **[not re-verified 2026-12; star count not fetched]** — [arXiv 2501.16673](https://arxiv.org/abs/2501.16673); [GitHub SylphAI-Inc/AdalFlow](https://github.com/SylphAI-Inc/AdalFlow)

**promptim (LangChain)**
- Launched 2024-11-13 as "an experimental prompt optimization library". It is tied to LangSmith for datasets, prompts and tracking. PyPI releases go up to 0.0.6, which is still pre-1.0. — [LangChain blog](https://blog.langchain.com/promptim); [PyPI promptim](https://pypi.org/project/promptim/)

**Dynamic Cheatsheet (Stanford/Together; Suzgun et al. 2025)**
- A test-time adaptive memory, or "cheatsheet", for a black-box LM. **[not re-verified 2026-12]** — [arXiv 2504.07952](https://arxiv.org/abs/2504.07952)

**Reflexion (Shinn et al., NeurIPS 2023)**
- Verbal reinforcement: the agent stores self-reflections in an episodic memory buffer. **[not re-verified 2026-12]** — [arXiv 2303.11366](https://arxiv.org/abs/2303.11366)

**Newer 2026 skill and prompt optimizers found**
- Trace2Skill (arXiv 2603.25158, March 2026, Alibaba-affiliated) runs a parallel fleet of sub-agents that analyse a pool of trajectories. It can deepen human-written skills or create new ones. — [arXiv 2603.25158](https://arxiv.org/html/2603.25158v1)
- SkillGrad (arXiv 2605.27760, May 2026) is a gradient-descent-inspired skill optimizer and uses EvoSkill and Trace2Skill as baselines. — [arXiv 2605.27760](https://arxiv.org/html/2605.27760)
- SkillOpt-Lite (arXiv 2607.03451, July 2026; LMMs-Lab/NTU with a Microsoft co-author) frames skill optimization as zeroth-order optimization. It says its minimal pipeline extends to whole-harness optimization ("HarnessOpt"), and search summaries say it reports gains over full SkillOpt (not verified). — [arXiv 2607.03451](https://arxiv.org/abs/2607.03451)
- Other titles seen but not read: "Self-Supervised Skill Optimization" (arXiv 2607.28777), GraphSkillEvo (2609.21749), GraphSkillAA (2609.20455), "Learning When Skills Work: Boundary-Aware Composition" (2611.36142), AgentGrad (2609.08572, multi-agent prompt optimization), HERO (2610.19184), and PrefPO (label-free; compared against GEPA, MIPRO and TextGrad). — [2607.28777](https://arxiv.org/pdf/2607.28777); [2609.21749](https://arxiv.org/pdf/2609.21749); [2609.20455](https://arxiv.org/pdf/2609.20455); [2611.36142](https://arxiv.org/pdf/2611.36142); [AgentGrad 2609.08572](https://arxiv.org/html/2609.08572); [HERO 2610.19184](https://arxiv.org/pdf/2610.19184)
- EvoSkill is used as a baseline in the SkillOpt and SkillGrad papers, but I did not find its own paper. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)

### Inferences
- By late 2026, "GEPA-style reflective evolution" has become the default prompt-optimization recipe. DSPy exposes it, several agent frameworks integrate it, and SkillOpt and AgentGrad use it as the baseline to beat.
- The 2026 research frontier has moved from single prompts to persistent skill and playbook files (SkillOpt, ACE, Trace2Skill, SkillGrad, SkillOpt-Lite). These are often evaluated inside Claude Code and Codex harnesses.
- Trace, promptim and the 2023-era methods (APE, OPRO, Promptbreeder, EvoPrompt) now matter mostly as ideas and baselines, not as tools under active development.

### Gaps
- I could not get exact star counts, release dates or last-commit dates for OPRO, EvoPrompt, APE, AdalFlow, promptim, ACE, Dynamic Cheatsheet or Reflexion, because the GitHub API was blocked.
- The ~20k-star figure for microsoft/SkillOpt is unverified and seems surprisingly high.
- I found no independent download or usage statistics (PyPI downloads) for any of these libraries.

## 2. What does each optimize, and what does it need (data, metric, feedback)?

### Takeaway
The methods split into four groups:
- **Single-prompt search:** APE, OPRO, Promptbreeder, EvoPrompt, promptim. These need a scored dev set.
- **Multi-module program optimizers:** DSPy MIPROv2/COPRO/SIMBA/Bootstrap*, GEPA, TextGrad, Trace, AdalFlow. These optimize per-module instructions and/or few-shot demos and need a metric. GEPA, TextGrad and Trace also exploit textual feedback.
- **Skill / context-file optimizers:** SkillOpt, ACE, Trace2Skill, SkillGrad. These edit a persistent .md skill or playbook from trajectories, under train/selection/test splits.
- **Online memory methods:** Reflexion, Dynamic Cheatsheet, online ACE. These update context at test time, sometimes without labels.

### Cited Findings
- **GEPA** optimizes any text component of a system, such as DSPy module instructions or arbitrary text via `optimize_anything`. It needs a seed artifact, an evaluator returning a score, and optional diagnostic text via `oa.log()` that feeds into reflection. — [GitHub gepa-ai/gepa](https://github.com/gepa-ai/gepa)
- GEPA uses Pareto-based candidate selection, keeping candidates that are best on at least one task instance. On Qwen3-8B this gave +12.44 aggregate, versus +6.05 for always-select-best and +5.11 for beam search. — [arXiv 2507.19457v2](https://arxiv.org/html/2507.19457v2)
- **SkillOpt** optimizes a single skill document (`best_skill.md`, "roughly 300–2,000 tokens") for a frozen target. A separate optimizer model turns scored rollouts into bounded add/delete/replace edits, and an edit is kept only if it improves the held-out selection split. It uses train/selection/test splits; the paper gives inconsistent defaults ("2:1:7" in Appendix C, "4:1:5" in the Table 2 caption). Example sizes: ALFWorld 39 train / 140 selection / 134 test; LiveMath 35 train items per epoch. It needs automatic verifiers or reliable feedback. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- SkillOpt's stability mechanisms are a textual learning-rate budget, a rejected-edit buffer and an epoch-wise slow/meta update. Deployment adds zero inference-time calls. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1); [GitHub microsoft/SkillOpt](https://github.com/microsoft/SkillOpt)
- **ACE** optimizes an evolving "playbook" context using Generator → Reflector → Curator roles with incremental delta updates ("grow-and-refine"). It works offline (on a train split) or online (sequentially per sample), and with or without labels; without labels it uses execution feedback such as code success. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- **promptim** optimizes a single prompt in LangSmith. It evaluates on a dev split, or on the full dataset if there is none, and for each minibatch a metaprompt proposes edits. It needs a dataset plus evaluator(s). — [LangChain blog](https://blog.langchain.com/promptim)
- **TextGrad** backpropagates natural-language "gradients" (LLM critiques) through a computation graph to optimize prompts, solutions, code or molecules. **[not re-verified 2026-12]** — [arXiv 2406.07496](https://arxiv.org/abs/2406.07496)
- **Trace/OptoPrime** optimizes heterogeneous parameters (prompts, code, hyperparameters) of a traced workflow graph using execution traces plus feedback. It also wraps OPRO and TextGrad as alternative optimizers. — [GitHub microsoft/Trace](https://github.com/microsoft/Trace)
- **OPRO** uses a meta-prompt containing past solutions and their scores to get the LLM to propose new instructions. It needs a scored training set. **[not re-verified 2026-12]** — [arXiv 2309.03409](https://arxiv.org/abs/2309.03409)
- **Promptbreeder** evolves task prompts and also the mutation-prompts that mutate them (self-referential). **[not re-verified 2026-12]** — [arXiv 2309.16797](https://arxiv.org/abs/2309.16797)
- **APE** generates candidate instructions from input/output demos and selects them by score. **[not re-verified 2026-12]** — [arXiv 2211.01910](https://arxiv.org/abs/2211.01910)
- **DSPy Bootstrap\*** methods select or bootstrap few-shot demos from program traces that pass the metric. **MIPROv2** jointly proposes instructions and demos and searches them with Bayesian optimization. **COPRO** does coordinate-ascent instruction search. **SIMBA** uses mini-batch introspection to add rules or demos. **[not re-verified 2026-12]** — [DSPy optimizers docs](https://dspy.ai/learn/optimization/optimizers/); [arXiv 2406.11695](https://arxiv.org/abs/2406.11695)
- **DCPS**, a deliberately simple control, freezes the generator, samples random demonstrations, scores candidates on validation and keeps the best, with no reflection or evolution. — [arXiv 2611.22605](https://arxiv.org/html/2611.22605)

### Inferences
- Methods that read textual feedback (GEPA, TextGrad, Trace, ACE, SkillOpt) can use rich evaluator output such as error traces, test failures and judge rationales. Scalar-only methods (MIPROv2 BO, OPRO, DCPS) cannot. Rich feedback is what lets GEPA-family methods be sample-efficient.
- For Claude Code / agent skills specifically, SkillOpt is the only reviewed method with first-class harness backends (`claude_code_exec`). ACE is the main alternative for agent playbooks.

### Gaps
- I could not re-verify the DSPy docs' guidance on how many examples suit which optimizer (the docs page returned only a redirect stub).

## 3. What do they cost (metric calls, rollouts, dollars, wall time)?

### Takeaway
A typical GEPA run uses 100–500 metric calls in the README examples, but paper-scale runs used about 1.8k–7k rollouts per task, versus 24k for GRPO. Reported dollar costs for one optimization run with GPT-4.1-mini-class models fall in the roughly $1–$100 range. SkillOpt reports token volume (21M–214M training tokens per benchmark with GPT-5.5 as optimizer) but no dollar or wall-clock figures. ACE reports large latency and cost cuts against GEPA and Dynamic Cheatsheet.

### Cited Findings
**GEPA**
- README examples set `max_metric_calls=150` for `gepa.optimize`/`dspy.GEPA` and 100 for `optimize_anything`. The README says GEPA needs "100–500 evaluations" versus "5,000–25,000+" for GRPO. — [GitHub gepa-ai/gepa](https://github.com/gepa-ai/gepa)
- Paper budgets on Qwen3-8B, GEPA(+Merge) versus 24,000 GRPO rollouts (LoRA): — [arXiv 2507.19457v2](https://arxiv.org/html/2507.19457v2)

  | Task | GEPA(+Merge) rollouts |
  |---|---|
  | HotpotQA | 6,871 |
  | IFBench | 3,593 |
  | HoVer | 7,051 |
  | PUPA | 2,426 |
  | AIME-2025 | 1,839 |
  | LiveBench-Math | 1,839 |

- GEPA matched GRPO's best validation score after 243–1,179 rollouts, depending on task, which the paper calls "up to 78× greater sample efficiency". It needed only 32–179 train rollouts for four tasks, and on IFBench it found its best prompt "after just 678 rollouts". The authors say most of GEPA's budget goes to validation rollouts used only for candidate selection. — [arXiv 2507.19457v2](https://arxiv.org/html/2507.19457v2)
- Dollar costs with GPT-4.1-mini, as summarized from the GEPA paper by a search result (not directly fetched): GEPA $86, GEPA+Merge $67, MIPROv2 $76, Trace and TextGrad $172 combined. — [GEPA ICLR camera-ready PDF mirror](https://cspaper.org/openprint/20260416.0001v1.pdf)

**SkillOpt**
- Default configuration: 4 epochs, rollout batch 40, reflection minibatch 8, textual learning rate 4 with cosine decay to 2, 20 slow-update samples per epoch, GPT-5.5 as optimizer. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- Training tokens per benchmark (Table 6): SearchQA 213.8M, SpreadsheetBench 21.4M, OfficeQA 20.8M, DocVQA 188.2M, LiveMath 23.2M, ALFWorld 59.3M. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- Accepted edits per benchmark are 1–4 in Table 6, but Section 4.4 says "11–44 accepted edits", so the paper is internally inconsistent. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- The paper does not report total rollouts, optimizer call counts, dollar cost or wall time. It says the training cost is "amortized when the same skill is reused". — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)

**ACE**
- AppWorld offline versus GEPA: latency fell from 53,898 s to 9,517 s (−82.3%) and rollouts from 1,434 to 357 (−75.1%). Input tokens fell 80.8% and output tokens 83.6%. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- FiNER online versus Dynamic Cheatsheet: latency fell from 65,104 s to 5,503 s (−91.5%) and token cost from $17.7 to $2.9 (−83.6%). — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- Serving cost: with GPT-5.1 prompt caching, 91.8% of the playbook's input tokens were cache hits, cutting billed input cost by 82.6%. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)

**Third-party cost comparisons**
- "Simplicity Goes Far" audit (GPT-4.1-mini, DSPy compound systems, single seed):
  - Dollar cost: DCPS $7.70, GEPA $11.34, MIPROv2-Heavy $10.84, GEPA-Merge $9.63, unoptimized $0.43.
  - Macro rollouts: DCPS 1,761 versus 3,936 for the others.
  - HotpotQA: DCPS 1,020 rollouts versus GEPA 6,871.
  - — [arXiv 2611.22605](https://arxiv.org/html/2611.22605)
- "Prompt Optimization for Decision Models" (arXiv 2612.23206), per search summary, not fetched:
  - Optimizer-LLM calls per run: GEPA 37–53, TextGrad 102–180, MIPROv2 41.
  - Spend: GEPA ~$0.93–5.95, MIPROv2 ~$3.37–5.32, TextGrad ~$6.87–10.46.
  - — [arXiv 2612.23206](https://arxiv.org/html/2612.23206)
- AgentGrad (multi-agent systems), per search summary, not fetched: average optimization cost GEPA $34.73, MIPROv2 $54.54, TextGrad $96.82. — [arXiv 2609.08572](https://arxiv.org/html/2609.08572)

### Inferences
- In all three independent comparisons, TextGrad was the most expensive per run (most optimizer calls). GEPA and MIPROv2 cost about the same, within roughly 1.5×.
- Budgets scale with validation-set size × number of candidates, so shrinking or subsampling the validation set is the main cost lever. That is also where the overfitting risk comes from (see section 4).
- For skill-file optimizers on agentic harnesses, token volume reaches tens to hundreds of millions per run. At frontier-model prices this likely means hundreds to thousands of dollars, but SkillOpt does not report dollars, so this is an inference only.

### Gaps
- I did not obtain dollar or wall-time costs for SkillOpt, Trace/OptoPrime, AdalFlow, promptim, OPRO, Promptbreeder, EvoPrompt or APE in this session.
- I could not re-verify MIPROv2 `auto=light/medium/heavy` trial counts or the DSPy docs' example run cost.

## 4. What gains do they report, and what are their known failure modes?

### Takeaway
Reported gains are large: GEPA beats GRPO by about 6pp on average and MIPROv2 by more than 10pp. SkillOpt adds about +19 to +25pp to GPT-5.5 inside agent harnesses. ACE adds +10.6pp on AppWorld and +8.6pp on finance. Nearly all of these numbers are self-reported, single-seed and budget-mismatched. A 2026 audit finds a trivial generate-and-select baseline ties GEPA on macro average, and it documents validation-to-test gaps of 11–45pp. Overfitting to small validation sets is the dominant failure mode.

### Cited Findings
**Reported gains**
- GEPA (v2/camera-ready) beats GRPO by "6% on average and by up to 20%" (Observation 1 says "up to 19%") with "up to 35× fewer rollouts", and beats MIPROv2 by more than 10%, including +12% on AIME-2025. v1 had claimed +10% average over GRPO and +14% over MIPROv2. — [arXiv 2507.19457](https://arxiv.org/abs/2507.19457); [ICLR oral page](https://iclr.cc/virtual/2026/oral/10009494)
- GEPA versus MIPROv2 versus GRPO on Qwen3-8B (test): — [arXiv 2507.19457v2](https://arxiv.org/html/2507.19457v2)

  | Task | GEPA | MIPROv2 | GRPO |
  |---|---|---|---|
  | HotpotQA | 62.33 | 55.33 | 43.33 |
  | HoVer | 52.33 | 47.33 | 38.67 |
  | PUPA | 32.00 | 20.00 | **38.00** (GRPO wins) |
  | Aggregate | 54.85 | 47.84 | 48.91 |

  GEPA+Merge aggregate was 52.40.
- GEPA prompts are "up to 9.2× shorter" than MIPROv2's. — [arXiv 2507.19457v2](https://arxiv.org/html/2507.19457v2)
- GEPA README showcase claims (self-reported):
  - AIME-2025 with GPT-4.1-mini: 46.6% → 56.6%
  - DSPy full-program MATH: 67% → 93%
  - ARC-AGI agent: 32% → 89%
  - Nubank: 68.88% → 88.89%
  - MEDEC with GPT-5: 0.669 → 0.785
  - Databricks: open models plus GEPA beat Claude Opus 4.1 at "90× cheaper"
  - — [GitHub gepa-ai/gepa](https://github.com/gepa-ai/gepa)
- SkillOpt with GPT-5.5 direct chat: the six-benchmark average rose from 58.8 to 82.3 (+23.5), against a best-baseline average of 76.9. Over no skill, it added +24.8 in Codex and +19.1 in Claude Code. Over EvoSkill it was +14.0 in Codex and +3.2 in Claude Code. It was "best or tied-best" in 52 of 52 cells. Baselines were human skill, one-shot LLM skill, Trace2Skill, TextGrad, GEPA and EvoSkill; MIPRO, ACE and DSPy were not included. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- SkillOpt skills transfer across model scales, between Codex and Claude Code, and from OlympiadBench to Omni-MATH. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- ACE on AppWorld (base ReAct 42.4): ACE offline 59.4, ACE online without labels 59.5, GEPA 46.4, ICL 46.0, Dynamic Cheatsheet 51.9. ACE with DeepSeek-V3.1 matches the top-ranked production agent (IBM-CUGA, GPT-4.1) on average and surpasses it on test-challenge. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- ACE on finance (base 69.1): ACE offline 81.9, GEPA 72.5, MIPROv2 70.9, ICL 69.6. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- OPRO: optimized prompts beat human-designed ones by up to 8% on GSM8K and up to 50% on BBH. **[not re-verified 2026-12]** — [arXiv 2309.03409](https://arxiv.org/abs/2309.03409)
- EvoPrompt: up to 25% on BBH over human-engineered prompts. **[not re-verified 2026-12]** — [arXiv 2309.08532](https://arxiv.org/abs/2309.08532)
- TextGrad: GPT-4o zero-shot accuracy on Google-Proof QA rose from 51% to 55%, with a 20% relative gain on LeetCode-Hard. **[not re-verified 2026-12]** — [arXiv 2406.07496](https://arxiv.org/abs/2406.07496)
- Dynamic Cheatsheet: Claude 3.5 Sonnet's AIME accuracy more than doubled, and GPT-4o on Game of 24 went from about 10% to 99%. **[not re-verified 2026-12]** — [arXiv 2504.07952](https://arxiv.org/abs/2504.07952)
- Reflexion: 91% pass@1 on HumanEval versus 80% for GPT-4. **[not re-verified 2026-12]** — [arXiv 2303.11366](https://arxiv.org/abs/2303.11366)
- "Prompt Optimization for Decision Models" (per search summary): TextGrad gave the largest held-out gain, GEPA was second and MIPROv2 was essentially flat. That ordering is the reverse of GEPA's own paper. — [arXiv 2612.23206](https://arxiv.org/html/2612.23206)
- An independent Medium analysis notes GEPA beat MIPROv2 on one classification task but lost on PUPA PII. It also says no clean single benchmark compares SPO, MIPROv2 and GEPA under identical settings. — [Medium, M. Lanham](https://medium.com/@Micheal-Lanham/self-supervised-prompt-optimization-and-the-real-fate-of-the-labeled-data-tax-d3234da40f9d)

**Failure modes**
- *Simple baselines tie heavy optimizers.* The DCPS control matches GEPA on GPT-4.1-mini compound systems (macro 61.14 versus 61.14). GEPA wins on HotpotQA (65.00 vs 59.00) and LiveBench-Math. DCPS wins on IFBench (51.53 vs 49.83) and PUPA (94.09 vs 90.10). — [arXiv 2611.22605](https://arxiv.org/html/2611.22605)
- *Overfitting to small validation sets.*
  - Validation-to-test gaps: 44–45pp on IFBench, 32.0pp on AIME-2025 (GPT-4.1-mini), 11.4pp on AIME (Qwen3-8B).
  - A fixed head slice of AIME gave 73.3 on validation but 46.0 on test.
  - On LiveBench-Math, more rollouts raised validation but lowered held-out accuracy.
  - — [arXiv 2611.22605](https://arxiv.org/html/2611.22605)
- *Self-reported, single-seed evaluation.* The audit's compound results are single-seed with one budget per cell. SkillOpt relies on the authors' own harness adapters and evaluators and omits some ALFWorld harness cells. — [arXiv 2611.22605](https://arxiv.org/html/2611.22605); [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- *Merge or crossover instability.* GEPA+Merge hurt on Qwen3-8B (IFBench fell from 38.61 to 28.23). — [arXiv 2507.19457v2](https://arxiv.org/html/2507.19457v2)
- *Context collapse.* When an LLM rewrites the whole context, a Dynamic Cheatsheet context shrank from 18,282 tokens to 122 tokens, and accuracy fell from 66.7 to 57.1, below the 63.7 baseline. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- *Brevity bias.* Optimizers that favour short prompts can drop domain heuristics and tool-use guidance (ACE's critique of GEPA-style prompts). — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- *Bloat and inference cost.* The opposite risk applies to long playbooks, which add inference tokens; ACE relies on prompt caching to offset this. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- *Noisy or absent feedback.* Without labels, Dynamic Cheatsheet fell 3.7pp on finance, and ACE degrades when the Reflector cannot extract useful lessons. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- *Need for a verifier.* SkillOpt needs automatic verifiers. Its skills can encode heuristics specific to the training distribution, and it optimizes one skill rather than a library. — [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- *Unscored requirements.* A 2026 preregistered study asks whether optimizers break requirements they are not scored on. I saw only the title and did not read the findings. — [arXiv 2610.13287](https://arxiv.org/pdf/2610.13287)

### Inferences
- Headline gains of +10 to +25pp are real in the authors' setups, but independent audits shrink them, sometimes to zero against a random-demo-search control. Any adoption decision should include a cheap baseline (best-of-N demos or instructions) and a held-out test split with random rather than head-slice sampling.
- GEPA (short prompts) and ACE (long playbooks) pull in opposite directions on length. Which one wins depends on whether the task needs a compact rule or accumulated domain knowledge, as ACE itself notes about HotPotQA and Game of 24.

### Gaps
- I found no independent replication of SkillOpt's 52/52 claim or of ACE's AppWorld numbers.
- I have no variance or seed statistics for most headline results.
- I did not read the findings of the preregistered requirements-breaking study (2610.13287).

## 5. Which optimizer should you use for which case?

### Takeaway
- **Multi-step LLM program with a metric and roughly 50+ examples:** DSPy with GEPA, falling back to MIPROv2. Use GEPA if the evaluator can emit text feedback.
- **Single prompt, little infrastructure:** GEPA `optimize_anything` or promptim (LangSmith users).
- **Claude Code / Codex skill files with verifiable tasks:** SkillOpt.
- **Long-horizon agents that should accumulate domain playbooks, possibly online and label-free:** ACE.
- **Arbitrary computational graphs including code:** TextGrad or Trace, which are costlier and less actively maintained.
- **In every case:** hold out a test split and compare against a simple best-of-N baseline.

### Cited Findings
- GEPA reaches GRPO-level validation scores in hundreds of rollouts versus 24k for GRPO. That makes it the cheaper choice when you cannot or will not fine-tune, but GRPO still won on PUPA. — [arXiv 2507.19457v2](https://arxiv.org/html/2507.19457v2)
- GEPA is integrated into DSPy (`dspy.GEPA`), MLflow, Opik, Pydantic AI and Google ADK, so it can be adopted inside existing stacks. — [GitHub gepa-ai/gepa](https://github.com/gepa-ai/gepa)
- SkillOpt targets agent harnesses directly (`claude_code_exec`, `codex_exec`, Copilot, Devin shells). Its output is a deployable `best_skill.md` with zero inference-time overhead. Edits are validation-gated, so the artifact cannot get worse on the selection split. — [GitHub microsoft/SkillOpt](https://github.com/microsoft/SkillOpt); [arXiv 2605.23904](https://arxiv.org/html/2605.23904v1)
- ACE works without labels by using execution feedback, supports online adaptation, and was much cheaper than GEPA and Dynamic Cheatsheet in its own benchmarks. The authors also say rich contexts help little on tasks needing only concise instructions. — [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)
- A cheap demo-search control matched GEPA on structured and instruction-following tasks but not on reasoning-heavy ones. Use heavier optimizers mainly for reasoning and multi-hop tasks. — [arXiv 2611.22605](https://arxiv.org/html/2611.22605)
- Trace self-describes as beta, with authors no longer at Microsoft. TextGrad is moving engines to litellm. Both cost the most per run in the comparisons above. — [GitHub microsoft/Trace](https://github.com/microsoft/Trace); [GitHub zou-group/textgrad](https://github.com/zou-group/textgrad); [GEPA camera-ready](https://cspaper.org/openprint/20260416.0001v1.pdf)
- promptim remains "experimental" at version 0.0.x and is tied to LangSmith. — [LangChain blog](https://blog.langchain.com/promptim); [PyPI](https://pypi.org/project/promptim/)

### Inferences
- Practical decision rule:
  1. Is there an automatic verifier or metric? If not, use ACE online or Reflexion-style memory, carefully, because feedback noise hurts.
  2. Is the artifact a persistent skill file used inside an agent CLI? If so, use SkillOpt, or ACE when knowledge must keep accumulating.
  3. Is it a multi-module program? Use DSPy+GEPA, or MIPROv2 when only scalar metrics exist.
  4. Is it a single prompt? Use GEPA `optimize_anything` with roughly 100–500 metric calls.
- Budget rule of thumb from the cited figures: expect roughly $1–$100 per prompt or program optimization run with mini-class models, and tens to hundreds of millions of tokens for agentic skill optimization with frontier optimizers.
- Guardrails for every method:
  - Use a random, sufficiently large held-out test set.
  - Report multiple seeds.
  - Compare against a best-of-N demo or instruction baseline.
  - Watch prompt length: bloat raises cost, while brevity can drop domain heuristics.
  - Check requirements the metric does not score.

### Gaps
- I found no head-to-head benchmark that includes SkillOpt, ACE, GEPA and MIPROv2 on the same tasks and budget.
- I found no practitioner cost reports for SkillOpt in production.
- I could not verify the DSPy docs' guidance on example counts per optimizer this session.
