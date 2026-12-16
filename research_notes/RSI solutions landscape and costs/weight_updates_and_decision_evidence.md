# Weight-updating self-improvement options for LLM agents, and the evidence for choosing prompt/harness optimization vs fine-tuning/RL

Research date: 2026-12-16. Prices are as shown on the cited pages when fetched in this session, unless marked "secondary" (third-party) or "older". Model names such as "Gemini 3.5 Flash", "gpt-6.2-sol" and "Inkling 2" appear verbatim on the vendor pages fetched on 2026-12-16 and are reported as found.

## Q1. Who offers weight-updating options, with what license, availability and pricing?

### Takeaway
The managed closed-model fine-tuning market contracted sharply in 2026. OpenAI closed self-serve fine-tuning (SFT, DPO and RFT) to new jobs on 2026-12-15. Claude can no longer be fine-tuned anywhere self-serve: Bedrock's only Claude option, Claude 3 Haiku, reached end of life in Sept 2026, and the Anthropic API never offered fine-tuning. Weight updates now mean either Google Vertex (Gemini SFT, plus RL fine-tuning on some Gemini 3.x models), or open-weight models trained through hosted LoRA/RL APIs (Tinker, Bedrock RFT for gpt-oss/Qwen, CoreWeave Serverless RL / ART, Prime Intellect) or self-run open-source stacks (TRL, Unsloth, verl/Agent Lightning, prime-rl/verifiers).

### Cited Findings

**OpenAI (SFT / DPO / RFT): wound down**
- Timeline on the official deprecations page:
  - 2026-05-07: "Organizations that have never run a fine-tuning job can no longer create one."
  - 2026-07-02: "Organizations that haven't run inference on a fine-tuned model in the past 60 days can no longer create training jobs."
  - 2026-12-15: "OpenAI will stop accepting new self-serve fine-tuning jobs", and the Fine-tuning dashboard tab is removed. "This moves the cutoff for new jobs up from January 6, 2027."
  — [OpenAI Deprecations](https://developers.openai.com/api/docs/deprecations)
- The `/v1/fine_tuning/jobs` endpoints, the checkpoint-permission endpoints and `/alpha/graders/run|validate` shut down on 2026-12-15. Existing fine-tuned model IDs stay usable for inference through Chat Completions/Responses until their base model shuts down. OpenAI names no replacement for self-serve fine-tuning, and for evals it points to Promptfoo — [OpenAI Deprecations](https://developers.openai.com/api/docs/deprecations)
- Last published SFT prices, now historical because no new jobs are accepted:

  | Model | Training (per 1M tokens) | Tuned inference, input / output (per 1M tokens) |
  |---|---|---|
  | gpt-4.1 | $25 | $3.00 / $12.00 |
  | gpt-4.1-mini | $5 | $0.80 / $3.20 |
  | gpt-4o | $25 | $3.75 / $15.00 |
  | gpt-4o-mini | $3 | $0.30 / $1.20 |

  The page also states: "Starting December 15, 2026, you can't submit new self-serve fine-tuning jobs." — [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)
- OpenAI RFT (o4-mini, historical) was billed at $100 per hour of core training time, plus grader-model tokens when a model grader was used. Tuned inference was $4 input / $1 cached / $16 output per 1M tokens. The official pricing page fetched today no longer shows RFT, so these figures are secondary — [Spheron blog](https://www.spheron.network/blog/llm-fine-tuning-cost-2026-api-vs-renting-gpus/); [Microsoft Foundry fine-tuning cost management](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning-cost-management)
- Users reported new gpt-4.1-mini SFT/DPO jobs stuck in "validating_files" for days during the wind-down period — [OpenAI community bug thread](https://community.openai.com/t/new-fine-tuning-jobs-dpo-and-sft-stuck-in-validating-files-for-days-on-gpt-4-1-mini-reproduced-in-multiple-orgs/1415754)

**Anthropic Claude (Anthropic API and AWS Bedrock): not available self-serve**
- The Bedrock pricing page lists no customization prices for any Anthropic model. The Anthropic section shows only On-Demand/Batch and Reserved Tier pricing — [AWS Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)
- Claude 3 Haiku was the only Claude model Bedrock ever offered for fine-tuning, and it reached end of life on 2026-09-10 in us-west-2 (Oregon), its only fine-tuning region. Fine-tuned Claude on Bedrock had required hourly Provisioned Throughput. This is a secondary source — [Ertas AI](https://www.ertas.ai/blog/can-you-fine-tune-claude); see also [developersdigest Bedrock page](https://www.developersdigest.tech/models/fine-tuning/amazon-bedrock)
- Anthropic's glossary, as quoted by the source below: "The Claude API does not currently offer fine-tuning, but ask your Anthropic contact if you are interested in exploring this option" — quoted via [Ertas AI](https://www.ertas.ai/blog/can-you-fine-tune-claude) (Anthropic's page not fetched directly)

**AWS Bedrock (non-Claude)**
- Reinforcement fine-tuning (RFT) launched 2025-12-03 with Amazon Nova 2 Lite. AWS claimed "66% accuracy gains on average over base models" (vendor claim) — [AWS What's New](https://aws.amazon.com/about-aws/whats-new/2025/12/bedrock-reinforcement-fine-tuning-66-base-models)
- RFT support for open-weight gpt-oss-20b and Qwen3 32B followed in February 2026 — [AWS ML blog, RFT best practices](https://aws.amazon.com/blogs/machine-learning/reinforcement-fine-tuning-on-amazon-bedrock-best-practices)
- Current RFT and SFT prices — [AWS Bedrock pricing](https://aws.amazon.com/bedrock/pricing/):
  - gpt-oss-20b and Qwen3 32B RFT: $80.00 per training hour (us-east-1 / us-west-2), plus $1.95/month storage. Custom inference is per token: gpt-oss-20b $0.09 in / $0.39 out, Qwen3 32B $0.20 / $0.78 per 1M tokens.
  - Legacy Llama 2 SFT: $1.49 (13B) and $7.99 (70B) per 1M tokens trained, plus $23.50/hour custom inference.
  - On-demand inference for custom Nova models is "priced the same as base Nova inference". The Nova RFT training rate was not found on the page.

**Google Vertex AI (Gemini tuning)**
- Prices are per 1,000 training tokens (equivalent per-1M figure in brackets); "training tokens = dataset tokens × epochs" — [Vertex Gemini pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)

  | Model | Tuning types | Per 1K training tokens | Per 1M training tokens |
  |---|---|---|---|
  | Gemini 3.8 Flash | SFT | $0.01 | $10 |
  | Gemini 3.5 Flash | SFT and RL fine-tuning | $0.01 | $10 |
  | Gemini 3.5 Flash Lite | SFT | $0.003 | $3 |
  | Gemini 3.1 Flash Lite | SFT and RL fine-tuning | $0.003 | $3 |
  | Gemini 2.5 Pro | SFT | $0.025 | $25 |
  | Gemini 2.5 Flash | SFT and preference tuning | $0.005 | $5 |
  | Gemini 2.5 Flash Lite | SFT and preference tuning | $0.0015 | $1.50 |

- Tuned-endpoint inference for Gemini 3.1 Flash Lite / 3.5 Flash / 3.5 Flash Lite is 1.5× the base price in non-global regions and equal to base in the global region. Other Gemini models' tuned endpoints cost the same as base — [Vertex Gemini pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- The per-1M conversion agrees with a secondary source ($5/M for 2.5 Flash, $25/M for 2.5 Pro, $10/M for 3.5 Flash) — [upbusinessco](https://upbusinessco.com/blogs/llm-fine-tuning-cost/). It conflicts with a calculator site that reads the rate as "$0.005 per million" — [multicalculators](https://multicalculators.com/google-vertex-ai-pricing-calculator/)

**Thinking Machines Tinker (hosted LoRA SFT/RL API on open-weight models)**
- Tinker uses LoRA, which Thinking Machines says "matches the learning performance of full fine-tuning" while using less compute (vendor claim). Recipes cover math RL, terminal agents (Harbor RL), async RL, RLHF, on-policy distillation, Search-R1 and DeepCoder. Checkpoint storage is $0.10/GB-month. Several models retired on 2026-12-14 (Inkling, Qwen3-8B, GPT-OSS-20B, Nemotron-3-Ultra and others) — [Tinker](https://thinkingmachines.ai/tinker/)
- Prices per 1M tokens as of 2026-10-19 (prefill / sample / train) — [Tinker pricing](https://thinkingmachines.ai/tinker/pricing/):

  | Model (context) | Prefill | Sample | Train |
  |---|---|---|---|
  | Inkling 2 Mini, free tier (64K, rate-limited) | $0 | $0 | $0 |
  | Inkling 2 Mini (64K) | $0.15 | $0.50 | $0.75 |
  | Inkling 2 Small (64K) | $0.30 | $1.00 | $1.50 |
  | Qwen3.5-4B (64K) | $0.10 | $0.50 | $0.737 |
  | Qwen4-35B-A3B (64K) | $0.12 | $0.96 | $0.65 |
  | GPT-OSS-120B (32K) | $0.33 | $0.84 | $0.737 |
  | Qwen3.5-397B-A17B (64K) | $1.65 | $7.50 | $6.60 |
  | Kimi-K3.1-Pro (256K) | $4.00 | $15.00 | $15.00 |

- Older/secondary: Qwen3-8B training was about $0.40/M in late 2025 versus $0.44/M on the current list, and new users reportedly got $150 in credits off the waitlist — [DataCamp Tinker tutorial](https://www.datacamp.com/tutorial/tinker-tutorial) (older); the credits claim is unverified on the official page.

**OpenPipe ART (Agent Reinforcement Trainer) / CoreWeave Serverless RL**
- ART is an open-source GRPO trainer for multi-step agents under Apache-2.0. It is still supported after CoreWeave acquired OpenPipe (deal announced Sept 2025). Legacy OpenPipe hosted training/inference ended 2026-07-30 and moved to CoreWeave / Weights & Biases. These are secondary sources — [usagepricing: acquisition](https://www.usagepricing.com/blueprint/activity/openpipe-2025-09-03-coreweave-acquisition); [usagepricing: platform sunset](https://www.usagepricing.com/blueprint/activity/openpipe-2026-09-10-platform-sunset)
- CoreWeave Serverless RL and Serverless SFT are in public preview. Training is billed per GPU-hour of active training, with inference and storage billed separately. The actual rate is on a Post-Training pricing page that was not retrieved — [CoreWeave serverless training docs](https://docs.coreweave.com/products/post-training/serverless-training); [usage limits](https://docs.coreweave.com/products/post-training/serverless-training/usage-limits)
- Legacy OpenPipe SFT rates (older, secondary): $0.48/M tokens for 8B, $1.50/M for 14B, $2.90/M for 70B+ — [hokai](https://hokai.io/hub/tools/openpipe)
- A practitioner post notes that ART passed 10K GitHub stars and that OpenPipe itself wrote "Reward Hacking 101", a reminder that RULER-style or LLM-judge rewards can be gamed (opinion) — [X post](https://x.com/JayTL00/status/2068440285642977476)

**Microsoft Agent Lightning (open source, MIT-licensed Microsoft Research project)**
- Agent Lightning separates agent execution from RL training so an existing agent can be trained "with almost ZERO code change". It records LLM calls as transitions (input, output, reward) so single-step algorithms such as GRPO/PPO apply, and it uses verl as the training backend — [arXiv 2508.03680](https://arxiv.org/abs/2508.03680); [MSR project page](https://www.microsoft.com/en-us/research/project/agent-lightning/)
- It works with agents built on the OpenAI Agents SDK, LangChain, AutoGen and others (Microsoft's claim; no independent benchmark found). Agent Lightning v1.0 is "a 3,500-line" control plane for agents that run inside real harnesses — [MSR blog v1.0](https://microsoft.com/en-us/research/blog/agent-lightning-v1-0-a-3500-line-lightweight-agentic-rl-framework-for-training-agents-with-real-harnesses)
- The software is free; the cost is your own GPUs (license not re-verified this session; check the GitHub repo).

**Prime Intellect (verifiers + Environments Hub + prime-rl)**
- Verifiers and prime-rl are free and open source. The Hub reportedly hosts 2,500+ community environments of varying quality — [makerstack review](https://makerstack.co/reviews/prime-intellect-review/) (secondary)
- Sandboxes cost $0.0335 per sandbox-hour (1 vCPU / 1 GiB), with launch pricing through Dec 22 — [Prime Intellect compute](https://www.primeintellect.ai/compute); [AlphaSignal](https://alphasignal.ai/news/prime-intellect-opens-prime-sandboxes-to-run-30m-ai-agent-environments)
- Hosted RL training pricing is inconsistent across sources: "$0.02/M input tokens", "$1.50/GPU-hour on 8×H100", or "custom/contact sales". On-demand GPUs reportedly start at $0.54/GPU-hour. Treat all of these as unverified — [makerstack](https://makerstack.co/reviews/prime-intellect-review/); [Spheron](https://www.spheron.network/blog/rl-environments-gpu-cloud-gymnasium-prime-intellect-verifiers/)
- A third-party estimate puts a small 7B RL rollout setup at about $3.97/hour, or about $95 for a 24-hour run, at June-2026 rates (blog estimate) — [Spheron](https://www.spheron.network/blog/rl-environments-gpu-cloud-gymnasium-prime-intellect-verifiers/)

**Unsloth / Hugging Face TRL GRPO (open source, self-hosted)**
- Unsloth reports that GRPO "aha moment" training of models ≤1.5B fits in about 5 GB of VRAM. Free Colab 16 GB GPUs can train models up to about 16B, FP8 GRPO notebooks use 24 GB L4s (Qwen3-14B), and long-context GRPO on Llama 3.1 8B at 20K context uses 54.3 GB versus 510.8 GB for "standard implementations" (vendor benchmark against TRL+FA2) — [Unsloth GRPO blog](https://unsloth.ai/blog/grpo); [Unsloth memory-efficient RL](https://unsloth.ai/docs/get-started/reinforcement-learning-rl-guide/memory-efficient-rl); [Unsloth FP8 RL](https://docs.unsloth.ai/new/fp8-reinforcement-learning); [HF LLM course ch.12](https://huggingface.co/learn/llm-course/en/chapter12/6)

**Weight-updating self-improvement research (brief; arXiv IDs from prior knowledge, not re-fetched this session)**
- **STaR** (Zelikman et al., 2022): the model generates rationales, keeps those that reach correct answers (rationalizing failures with the answer as a hint), fine-tunes on them, and repeats — [arXiv 2203.14465](https://arxiv.org/abs/2203.14465)
- **Self-Rewarding Language Models** (Yuan et al., Meta, 2024): the model judges its own outputs (LLM-as-judge) to build preference pairs for iterative DPO — [arXiv 2401.10020](https://arxiv.org/abs/2401.10020)
- **SEAL, Self-Adapting LLMs** (Zweiger et al., MIT, 2025): the model writes "self-edits" (synthetic data plus update directives), applies them as fine-tunes, and learns to write better ones via RL on downstream performance — [arXiv 2506.10943](https://arxiv.org/abs/2506.10943)
- **Absolute Zero** (Zhao et al., 2025): self-play RL with verifiable rewards in which the model proposes and solves its own coding tasks, using a code executor as verifier and no human data — [arXiv 2505.03335](https://arxiv.org/abs/2505.03335)
- **Agent/terminal RL**: hosted recipes now exist for terminal-agent RL (Tinker "Harbor RL"), and Agent Lightning / ART target multi-turn tool-using agents — [Tinker](https://thinkingmachines.ai/tinker/); [arXiv 2508.03680](https://arxiv.org/abs/2508.03680)

### Inferences
- For a team whose agent runs on Claude or current OpenAI frontier models, weight updates on that same model are effectively unavailable as of Dec 2026. The only levers are prompt/harness/skill optimization, or distilling into a different open-weight model trained via Tinker, Bedrock RFT, CoreWeave or self-hosting. This structurally favors prompt/harness optimization for closed-model agents.
- Pricing has split into two shapes:
  - Per-token: Vertex at $1.50–$25 per 1M training tokens, Tinker at $0.65–$15 per 1M training tokens plus sampling.
  - Per-hour: Bedrock RFT at $80/hour; OpenAI RFT was $100/hour (historical).
  - Hourly RL billing makes run cost depend on rollout length and grader latency, which is harder to bound up front.

### Gaps
- CoreWeave Serverless RL GPU-hour rate: the pricing page was not retrieved.
- Bedrock Nova RFT/SFT per-hour or per-token rate: not found on the pricing page extract.
- Prime Intellect hosted-training price: no official number found.
- Whether Azure OpenAI (Foundry) fine-tuning continues after OpenAI's self-serve wind-down was not verified.
- Agent Lightning and ART license texts were not re-fetched.
- Primary paper details for STaR, SEAL, Self-Rewarding and Absolute Zero were not re-fetched; cite them as descriptions only, not numbers.

## Q2. When does prompt/harness optimization beat or complement fine-tuning/RL (data size, closed models, latency, cost)?

### Takeaway
Head-to-head evidence, mostly author-reported, favors reflective prompt optimization when:
- rollouts are expensive,
- data is scarce (tens to hundreds of examples),
- the model is closed.

Weight updates win when you need a smaller or cheaper model at high volume, formats or knowledge that prompts cannot carry, or a higher ceiling. The best results usually come from combining the two (prompt-optimize, then fine-tune, then re-optimize).

### Cited Findings
- GEPA (ICLR 2026 Oral; v2 revised 2026-02-14): "Across six tasks, GEPA outperforms GRPO by 6% on average and by up to 20%, while using up to 35x fewer rollouts", and it beats MIPROv2 "by over 10% (e.g., +12% accuracy on AIME-2025)" — [arXiv 2507.19457](https://arxiv.org/abs/2507.19457); [ICLR 2026 oral](https://www.iclr.cc/virtual/2026/oral/10009494)
- GEPA details reported in summaries of the paper:
  - The GRPO baseline used a fixed 24,000-rollout LoRA budget on Qwen3-8B.
  - On IFBench, GEPA reached 38.61% after 678 rollouts versus GRPO's 35.88% with 24,000 rollouts.
  - GEPA hit its optimal test score with 4–35× fewer rollouts.
  - Some versions say "up to 19pp" and others "up to 20%".
  — [arXiv PDF 2507.19457](https://arxiv.org/pdf/2507.19457); [HF papers](https://huggingface.co/papers/2507.19457)
- Caveat: these are author claims against a LoRA GRPO baseline with a fixed budget. Independent replication of the GEPA-over-GRPO margin was not found.
- BetterTogether (Soylu, Potts, Khattab; EMNLP 2024; older): alternating prompt optimization with weight fine-tuning beats weights-only by up to 60% and prompts-only by up to 6% on average. Tested on multi-hop QA, math and classification with Mistral-7B, Llama-2-7B and Llama-3-8B. The v1 preprint reported up to 5% for prompts-only — [arXiv 2407.10930](https://arxiv.org/abs/2407.10930); [ACL Anthology](https://aclanthology.org/2024.emnlp-main.597); [DSPy BetterTogether](https://dspy.ai/api/optimizers/BetterTogether/)
- The GEPA README positions GEPA for expensive rollouts, scarce data (it "works with ~3 examples") and API-only models, citing roughly 100–500 evals versus 10K+ for RL (project self-claim). It recommends BetterTogether-style hybrids — [gepa-ai/gepa](https://github.com/gepa-ai/gepa)
- Practitioner view (2026):
  - Fine-tuning still wins for high-volume token-cost reduction, hard-to-prompt output formats, and moving to a much smaller model.
  - Re-running GEPA on the fine-tuned model "often adds a few points".
  — [llm-stats](https://llm-stats.com/blog/research/fine-tuning-vs-prompt-engineering-2026)
- Weight updates have a higher ceiling and can inject domain knowledge that prompts cannot express (opinion) — [sderosiaux Substack](https://sderosiaux.substack.com/p/prompt-optimization-can-outperform); [morphllm GEPA explainer](https://www.morphllm.com/gepa-prompt-optimization)
- Closed-model constraint: OpenAI self-serve FT closed 2026-12-15, and Claude fine-tuning is unavailable — [OpenAI Deprecations](https://developers.openai.com/api/docs/deprecations); [AWS Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)
- Latency/cost: tuned Gemini 3.x endpoints cost 1.5× base in non-global regions, so fine-tuning can raise per-call cost unless it lets you drop to a smaller model — [Vertex pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- A separate secondary article argues that "the training bill isn't the bill", because serving contracts and hosting dominate fine-tuning total cost — [beri.net](https://www.beri.net/article/fine-tuning-vs-rag-cost-serving-contract-break-even-2026)

### Inferences
Decision heuristic synthesized from the above:

| Situation | Preferred approach |
|---|---|
| Closed model, fewer than ~500 labeled examples or graded tasks, or fewer than ~1–2K affordable rollouts | Prompt/harness/skill optimization (GEPA/DSPy) |
| Open-weight model, a verifiable reward, at least thousands of rollouts affordable, and a need to cut inference cost by shrinking the model or bake in behavior | RL/SFT |
| Both are possible | Hybrid (BetterTogether) as the default |

Longer prompts produced by optimization also add per-call input tokens. This is a recurring cost to weigh against a one-time training bill. It is not quantified in the sources above.

### Gaps
- No independent, multi-seed head-to-head of GEPA vs GRPO on agentic tasks with matched dollar budgets was found.
- No 2026 replication of BetterTogether on frontier-size models was found.

## Q3. Typical cost per experiment for each family (concrete numbers)

### Takeaway
A prompt-optimization run on a few hundred examples costs on the order of hundreds to low thousands of rollouts of LLM calls. A small hosted RL run on a 4–35B open model at a GRPO-scale budget (about 24K rollouts) is plausibly tens to low hundreds of dollars in token fees on Tinker. Hourly managed RFT is $80/hour on Bedrock and was $100/hour on OpenAI. Managed SFT on closed models runs $3–$25 per 1M training tokens. Rollout count, not price per token, is the dominant variable.

### Cited Findings
- Rollout budgets: GEPA used 678 rollouts on IFBench to beat GRPO's 24,000 rollouts — [arXiv 2507.19457](https://arxiv.org/pdf/2507.19457). GEPA's project materials cite about 100–500 evals for prompt optimization versus 10K+ for RL — [gepa-ai/gepa](https://github.com/gepa-ai/gepa)
- Unit prices — [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/); [Spheron](https://www.spheron.network/blog/llm-fine-tuning-cost-2026-api-vs-renting-gpus/); [Vertex pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing); [OpenAI pricing](https://developers.openai.com/api/docs/pricing); [Tinker pricing](https://thinkingmachines.ai/tinker/pricing/)

  | Option | Unit price |
  |---|---|
  | Bedrock RFT (gpt-oss-20b, Qwen3 32B) | $80/training hour |
  | OpenAI o4-mini RFT (historical) | $100/hour plus grader tokens |
  | Vertex SFT | $1.50–$25 per 1M training tokens (× epochs) |
  | OpenAI SFT (historical) | $3–$25 per 1M training tokens |
  | Tinker train (e.g., Qwen3.5-4B) | $0.737 per 1M tokens |
  | Tinker sample (e.g., Qwen3.5-4B) | $0.50 per 1M tokens |

- Self-hosted: Unsloth GRPO fits a ≤1.5B model in about 5 GB of VRAM (free Colab) — [Unsloth](https://unsloth.ai/blog/grpo). A third-party estimate puts a 7B RL run at about $95 per 24 hours — [Spheron](https://www.spheron.network/blog/rl-environments-gpu-cloud-gymnasium-prime-intellect-verifiers/)
- Prime sandboxes for agent rollouts cost $0.0335 per sandbox-hour — [Prime compute](https://www.primeintellect.ai/compute)

### Inferences
These are illustrative arithmetic using the prices above, not reported figures.

**GRPO-scale RL on Tinker Qwen3.5-4B**
- Assumptions: 24,000 rollouts × ~2K tokens = 48M sampled tokens.
- Sampling: 48M × $0.50/M ≈ $24.
- Training: about 48M tokens × $0.737/M ≈ $35.
- Total: roughly $60–$100 including prefill.
- The same run on Qwen3.5-397B would cost about $680+.

**Vertex SFT of Gemini 3.5 Flash**
- Assumptions: 10M-token dataset × 3 epochs = 30M training tokens.
- Cost: 30M × $10/M ≈ $300 training.
- Tuned inference may also cost 1.5× base in non-global regions.

**Bedrock RFT**
- Cost scales with wall-clock time: a 5-hour run is $400 before inference and storage.
- Wall-clock time cannot be predicted from dataset size alone.

**GEPA on a frontier API model**
- Assumptions: ~700 rollouts × (task call + reflection call).
- Cost: likely tens of dollars at typical API prices, but this depends on agent trajectory length. No source gives a dollar figure.

**"Cost per point of improvement"**
- I found no source that reports a measured cost per point of improvement.
- Only rough ratios can be derived, e.g., GEPA at about 35× fewer rollouts than GRPO for a +6pp average on author-chosen tasks.

### Gaps
- No published dollar-cost-per-point comparisons between prompt optimization and RL were found.
- Bedrock/OpenAI RFT typical run durations were not found.
- CoreWeave Serverless RL rates were not found.

## Q4. Best practices for trustworthy evaluation of self-improvement loops (noise, small validation sets, held-out tests, contamination, reward hacking)

### Takeaway
2026 studies repeatedly show that optimizer gains measured on the selection/validation set overstate held-out gains:
- Roughly two-thirds of the validation gain transfers on average.
- Gains can turn negative on small sets.
- Reflective optimizers can badly overfit very small training sets.

Trustworthy loops use disjoint (ideally topic-disjoint) held-out tests used once, multiple seeds with bootstrap CIs, adequately sized splits, and locked graders protected against reward hacking.

### Cited Findings
- **Multi-seed, topic-disjoint protocol** (deep-research agent, reflective prompt optimization, 3 seeds, 500-task held-out set):
  - Every seed gave a positive held-out gain with a bootstrap CI excluding zero, averaging +0.107.
  - The validation-minus-held-out gap ranged from 0.034 to 0.160 across seeds; the authors attribute this to selection and judge variance.
  — [arXiv 2610.12601](https://arxiv.org/abs/2610.12601)
- **Small-sample overfitting** (about 10 validation and 8 test examples):
  - Optimization raised validation on every seed (about +0.067) but held-out fell (about −0.03).
  - A larger search budget can hurt held-out accuracy by over-searching a small validation set.
  — [RLMOpt arXiv 2608.10471](https://arxiv.org/abs/2608.10471)
- **Validation-to-test transfer**: across 17 edited-prompt returns, validation rose 7.9 points on average and test rose 5.2 points (about 66% transfer), and some runs lost test accuracy. Validation examples also supply optimizer feedback, so validation is not independent — [arXiv 2610.19084](https://arxiv.org/abs/2610.19084)
- **Tiny training sets**: with 30 training examples, GEPA-optimized prompts scored 34.0% versus 62.4% for the unoptimized seed prompt, i.e., severe overfitting. The seed-variance estimates use only 3 seeds and are labeled preliminary — [MAGE arXiv 2607.11944](https://arxiv.org/abs/2607.11944)
- **Practitioner case study**: an APE/OPRO-optimized triage prompt reached 100% validation accuracy but scored 96.7% on a 30-item held-out test, below the original prompt's 100% — [GitHub triage-prompt-optimizer](https://github.com/julianodutraa/triage-prompt-optimizer)
- **Dev-to-test swings**: on small splits these can reach 0.1 or more — [SPEAR arXiv 2605.26275](https://arxiv.org/abs/2605.26275). STEVE keeps a disjoint validation set for checkpoint selection and uses the test set once — [STEVE arXiv 2609.23716](https://arxiv.org/abs/2609.23716)
- **Reward hacking in agent RL**: LLM-judge and auto-generated rewards (e.g., ART/RULER) are gameable, and OpenPipe itself published "Reward Hacking 101" (practitioner opinion) — [X post](https://x.com/JayTL00/status/2068440285642977476)
- **Community environments vary in quality**, which matters when the environment doubles as the evaluator — [makerstack](https://makerstack.co/reviews/prime-intellect-review/)
- **Self-judging loops** (Self-Rewarding LMs) use the model as its own judge, which creates obvious self-preference/circularity risk for evaluation — [arXiv 2401.10020](https://arxiv.org/abs/2401.10020)

### Inferences
Best-practice checklist distilled from the findings above:
1. Keep three disjoint splits:
   - train/feedback set (the optimizer sees it),
   - selection/validation set (candidate choice),
   - held-out test set, ideally topic- or distribution-disjoint, touched once at the end.
2. Run at least 3 seeds. Report the mean held-out delta with bootstrap or paired CIs, plus the validation-minus-test gap.
3. Size the validation set so the expected gain exceeds its noise. With 10–30 items, swings of 0.1 are routine.
4. Cap the search budget relative to validation-set size, or use early stopping on a separate set.
5. Lock the grader or judge: version it, hide it from the optimizer, and audit outputs for reward hacking, such as format gaming or judge-pleasing.
6. Check contamination. Do not let optimizer reflections or fine-tuning data include test items, and use post-cutoff or private tasks where possible.
7. Report per-item transitions (fixed vs broken), not just aggregate accuracy — [arXiv 2610.19084](https://arxiv.org/abs/2610.19084)
8. For RL, compare against a prompt-optimized baseline at equal dollar or rollout budget, not against the unoptimized prompt.

### Gaps
- The 2026 arXiv papers above (2605–2610 IDs) were seen via search summaries; only abstracts and summary numbers were used, and the full texts were not fetched.
- I found no large-scale meta-analysis of how often optimizer gains survive reruns across many tasks.
- No contamination-specific study for prompt optimizers was found.
