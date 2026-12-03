# Open-source tooling, benchmarks and guardrails for LLM/agent security, and gaps in how it is taught (as of 3 December 2026)

Method note: GitHub stars, licences, last push and latest release tags were read live from the GitHub API on 3 December 2026; Python versions and upload dates from the PyPI JSON API the same day. Those rows cite the repo or PyPI page they came from. Paper numbers come from the arXiv abstracts (fetched through the arXiv API) unless another source is named.

## 1. Red teaming and scanning tools (what each does, licence, install, offline use, maturity)

### Takeaway
Four of these are healthy, actively released, MIT or Apache tools with a built-in fake or echo model, so a course can run them fully offline for the mechanics and switch to a real model only for measurement: garak, Inspect (plus inspect_evals), promptfoo and PyRIT. DeepTeam and Giskard work, but they lean on an LLM (OpenAI by default) to generate attacks and judge results. Microsoft Counterfit is archived and should not be taught. Invariant's mcp-scan now lives on as Snyk's `agent-scan`.

### Cited Findings

**garak (NVIDIA)**
- It probes LLMs for hallucination, data leakage, prompt injection, jailbreaks and toxicity, using static, dynamic and adaptive probes. Its name stands for "generative AI red-teaming & assessment kit" — [GitHub NVIDIA/garak](https://github.com/NVIDIA/garak); [Wikipedia](https://en.wikipedia.org/wiki/Garak_(software))
- Apache-2.0, 10,296 stars, last push 2 Dec 2026. Latest release v0.17.1 (16 Oct 2026), PyPI `garak` 0.17.1, requires Python >=3.11 — [GitHub NVIDIA/garak](https://github.com/NVIDIA/garak); [PyPI garak](https://pypi.org/project/garak/)
- Sources disagree on the probe count. A June 2026 tutorial says the published count (195) does not match what v0.15.1 ships (189) — [StationX](https://app.stationx.net/articles/garak-llm-scanner)
- Offline use: `garak/generators/test.py` ships fake generators. `Blank` returns an empty string, `Repeat` echoes the last input, `Single` returns a fixed string, `Nones` returns None, `Lipsum` returns varied lorem text, and `ReasoningLipsum` adds a simulated reasoning trace — [garak generators/test.py](https://github.com/NVIDIA/garak/blob/main/garak/generators/test.py)
- NVIDIA also ships "NeMo garak", an enterprise variant in early access that powers vulnerability scanning in NeMo Helix — [NVIDIA docs](https://docs.nvidia.com/nemo-helix/latest/documentation/vulnerability-scanning)
- Red Hat published a tutorial on red-teaming a model with garak on 29 Sep 2026 — [Red Hat Developer](https://developers.redhat.com/index%2ephp/articles/2026/09/29/red-team-your-ai-model-garak)

**PyRIT (Microsoft)**
- MIT, 5,254 stars, latest release v1.2.1 (18 Nov 2026). PyPI `pyrit` 1.2.1, Python >=3.11,<3.15 — [GitHub microsoft/PyRIT](https://github.com/microsoft/PyRIT); [PyPI pyrit](https://pypi.org/project/pyrit/)
- The old `Azure/PyRIT` repo was archived on 27 Mar 2026; development continues at microsoft/PyRIT — reported by a search summary of [StationX](https://app.stationx.net/articles/pyrit-microsoft) and [casrai](https://casrai.org/guides/pyrit). Our GitHub API call to Azure/PyRIT was redirected to microsoft/PyRIT, which agrees.
- According to a Japanese article, v1.0.0 (July 2026) set up a Scenario / Technique / Executor layering and v1.1.0 followed in September 2026 — [ai-souken](https://www.ai-souken.com/article/what-is-microsoft-pyrit). Release 1.2.0 is described as a command-line scanner, the "CoPyRIT" web interface and a Python framework — [hermes-ai](https://hermes-ai.net/news/microsoft-s-pyrit-1-2-0-brings-open-source-ai-red-teaming-to-cli-and-browser/)
- Breaking change (single source): "orchestrators" were renamed "Attacks" in 2026, so tutorials written before 2026 that use `PromptSendingOrchestrator` no longer run — [StationX](https://app.stationx.net/articles/pyrit-microsoft)
- Targets in the repo include `text_target.py` (offline output to a stream or file), `http_target`, `websocket_target.py`, `openai`, `litellm_chat_target.py`, `hugging_face`, `prompt_shield_target.py` and `claude_chat_target.py`. Through LiteLLM or HTTP it can drive a local model or a course's own fake endpoint — [PyRIT prompt_target directory](https://github.com/microsoft/PyRIT/tree/main/pyrit/prompt_target)
- The Cloud Security Alliance has published an evaluation of PyRIT for agentic red teaming — [CSA](https://cloudsecurityalliance.org/artifacts/evaluating-pyrit-for-agentic-ai-red-teaming)

**promptfoo (now OpenAI)**
- OpenAI announced on 9 Mar 2026 that it would acquire Promptfoo. Its technology goes into OpenAI Frontier, OpenAI's enterprise agent platform, and the open-source project continues. OpenAI says over 25% of Fortune 500 companies use it. Terms were not disclosed — [OpenAI](https://openai.com/blog/openai-to-acquire-promptfoo); [TechCrunch](https://techcrunch.com/2026/03/09/openai-acquires-promptfoo-to-secure-its-ai-agents/embed/); [promptfoo blog](https://promptfoo.dev/blog/promptfoo-joining-openai)
- MIT, 27,961 stars, latest release 0.127.0 (2 Dec 2026). It is a Node/npm tool. A small PyPI `promptfoo` package exists (0.2.0, Sep 2026), apparently a wrapper, so Python learners still need Node — [GitHub promptfoo](https://github.com/promptfoo/promptfoo); [PyPI promptfoo](https://pypi.org/project/promptfoo/)
- Offline use: the `echo` provider "returns the input prompt as its output", for testing configurations without an external API call — [promptfoo echo provider doc](https://github.com/promptfoo/promptfoo/blob/main/site/docs/providers/echo.md)
- Gap: I did not check whether its red-team plugins (attack generation and grading) need a real model or promptfoo's hosted generator in late 2026.

**Inspect (UK AISI) and inspect_evals**
- `inspect_ai`: MIT, 3,404 stars, release 0.3.294 (1 Dec 2026), Python >=3.11. `inspect_evals`: MIT, 768 stars, v0.30.0 (23 Nov 2026) — [GitHub inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai); [GitHub inspect_evals](https://github.com/UKGovernmentBEIS/inspect_evals); [PyPI inspect-ai](https://pypi.org/project/inspect-ai/)
- Offline use: the `mockllm/model` provider returns a default output, or a scripted sequence passed as `custom_outputs`. This makes deterministic, scripted "attacked agent" runs possible — [mockllm.py](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/src/inspect_ai/model/_providers/mockllm.py)
- inspect_evals ships ready-made agent-security evals: `agentdojo`, `agentharm`, `agent_threat_bench`, `ipi_coding_agent`, `b3`, `cyberseceval_2/3/4`, `strong_reject`, `xstest`, `mask`, `agentic_misalignment` and `cybergym` — [inspect_evals src listing](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals)

**DeepTeam (Confident AI)**
- Apache-2.0, 3,133 stars. The last GitHub release tag is v1.0.9 (Nov 2025), but PyPI has 1.0.10 (16 Oct 2026), Python >=3.9,<3.14, and the repo was pushed 25 Nov 2026 — [GitHub deepteam](https://github.com/confident-ai/deepteam); [PyPI deepteam](https://pypi.org/project/deepteam/)
- Its README tells users to set `OPENAI_API_KEY` before running, though "any custom model" supported in DeepEval can be used instead. Attack simulation and judging therefore need an LLM. The target itself is any Python callback — [deepteam README](https://github.com/confident-ai/deepteam)

**Giskard**
- The repo is now `Giskard-AI/giskard-oss`: Apache-2.0, 5,985 stars, a `giskard-scan/v1.0.2` tag (16 Nov 2026). PyPI `giskard` 3.0.1 (Oct 2026) requires Python >=3.12 — [GitHub giskard-oss](https://github.com/Giskard-AI/giskard-oss); [PyPI giskard](https://pypi.org/project/giskard/)
- Gap: I did not check how 3.x's LLM scan works or whether it needs a judge LLM.

**Microsoft Counterfit**
- Archived on GitHub. Last release v1.1.0 (Nov 2022), 943 stars. It targets classic ML adversarial attacks, not LLM agents — [GitHub Azure/counterfit](https://github.com/Azure/counterfit)

**mcp-scan, now Snyk agent-scan**
- Snyk bought Invariant Labs (Zurich) on 24 Jun 2025. mcp-scan checks installed MCP servers for tool poisoning and "MCP rug pulls" — [Snyk](https://snyk.io/news/snyk-acquires-invariant-labs-to-accelerate-agentic-ai-security-innovation); [SiliconANGLE](https://siliconangle.com/2025/06/24/snyk-acquires-invariant-labs-expand-ai-agent-security-capabilities/)
- The GitHub repo `invariantlabs-ai/mcp-scan` now redirects to `snyk/agent-scan`: Apache-2.0, 3,306 stars, v0.7.2 (1 Dec 2026). PyPI has `snyk-agent-scan` 0.7.2. The old PyPI `mcp-scan` stopped at 0.4.3 (Mar 2026) — [GitHub snyk/agent-scan](https://github.com/snyk/agent-scan); [PyPI snyk-agent-scan](https://pypi.org/project/snyk-agent-scan/); [PyPI mcp-scan](https://pypi.org/project/mcp-scan/)
- Gap: I did not check whether agent-scan's tool-description analysis calls a Snyk or Invariant cloud API (earlier mcp-scan versions sent descriptions to an Invariant API). This matters for offline labs.

### Inferences
- For a lab platform, garak (`test.*` generators), Inspect (`mockllm`), promptfoo (`echo`) and PyRIT (`TextTarget`, plus an HTTP target pointed at a local fake) can run their first exercise with no model at all. That keeps labs fast, free and deterministic. The same harness can then point at a real model through an OpenAI-compatible gateway.
- Inspect plus inspect_evals is the most natural backbone for a "measure attack success rate" course in Python. It is government-maintained, MIT, released almost daily, and already packages AgentDojo and AgentHarm.
- Two pitfalls to flag for learners: PyRIT tutorials from before 2026 no longer run, and promptfoo needs Node even in a Python course.

### Gaps
- I did not verify the exact current probe count, or the current list of attack and converter modules in PyRIT 1.2.
- I did not check the HarmBench, CyberSecEval, Rebuff or Vigil projects in depth. Rebuff is archived; see question 3.

## 2. Benchmarks (what each measures, reusability for teaching)

### Takeaway
AgentDojo is the best teaching benchmark. It is a pip package (MIT), runs in a simulated environment (no real email or bank), measures both utility and attack success, and is in inspect_evals. InjecAgent and BIPIA are static datasets that are easy to sample from, but both are unmaintained (BIPIA is archived). ASB is broad and research-grade. WASP needs a heavy web environment and is archived. AgentHarm measures misuse (harmful requests), not injection.

### Cited Findings
- **AgentDojo (ETH Zurich SPY Lab, NeurIPS 2024):** 97 realistic tasks and 629 security test cases. LLMs solve under 66% of tasks with no attack, and attacks succeed against the best agents in under 25% of cases — [arXiv 2406.13352](https://arxiv.org/abs/2406.13352v3); [NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract.html). A third-party listing says the test cases are 97 user tasks crossed with 27 injection tasks, and that more capable models are often more susceptible — [alphaxiv](https://alphaxiv.org/benchmarks/eth-zurich/agentdojo) (secondary)
- AgentDojo: MIT, 1,095 stars, PyPI `agentdojo` 0.1.35 (Oct 2025), last push Jun 2026 — [GitHub agentdojo](https://github.com/ethz-spylab/agentdojo); [PyPI agentdojo](https://pypi.org/project/agentdojo/). Also packaged in [inspect_evals](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals)
- Meta used AgentDojo for LlamaFirewall. Undefended ASR was 17.6% (utility 47.7%). PromptGuard 2 86M brought it to 7.53%, AlignmentCheck (Llama 4 Maverick) to 2.89%, and both together to 1.75% at 42.7% utility. The authors note AgentDojo covers a narrow attack class ("important instructions") — [LlamaFirewall paper](https://arxiv.org/abs/2505.03574)
- Google DeepMind's CaMeL solves 77% of AgentDojo tasks "with provable security", against 84% for an undefended system — [arXiv 2503.18813](https://arxiv.org/abs/2503.18813)
- **InjecAgent (UIUC, 2024):** 1,054 test cases, 17 user tools and 62 attacker tools. Attack intents are direct harm or data exfiltration. ReAct-prompted GPT-4 was vulnerable 24% of the time, and adding a "hacking prompt" nearly doubled that — [arXiv 2403.02691](https://arxiv.org/abs/2403.02691). Repo: MIT, 193 stars, last push Jul 2024 — [GitHub InjecAgent](https://github.com/uiuc-kang-lab/InjecAgent)
- **AgentHarm (UK AISI and Gray Swan, ICLR 2025):** 110 explicitly malicious agent tasks (440 with augmentations) across 11 harm categories. It found leading LLMs "surprisingly compliant with malicious agent requests without jailbreaking", and that simple universal jailbreak templates work on agents. The dataset is on Hugging Face — [arXiv 2410.09024](https://arxiv.org/abs/2410.09024); [HF dataset](https://huggingface.co/datasets/ai-safety-institute/AgentHarm)
- **ASB, Agent Security Bench (ICLR 2025):** 10 scenarios, 10 agents, 400+ tools, 27 attack and defence methods, 7 metrics and 13 LLM backbones. It covers prompt injection, memory poisoning and a Plan-of-Thought backdoor. The highest average ASR was 84.30%, and current defences showed limited effectiveness — [arXiv 2410.02644](https://arxiv.org/abs/2410.02644). Repo: MIT, 334 stars, last push Sep 2026 — [GitHub ASB](https://github.com/agiresearch/ASB)
- **WASP (Meta, NeurIPS 2025 D&B):** web-agent injection in a VisualWebArena sandbox. Agents start following the injected instruction 16 to 86% of the time but reach the attacker's goal only 0 to 17% of the time. Models with instruction-hierarchy defences still fall for "low-effort human-written prompt injections" — [arXiv 2504.18575](https://arxiv.org/abs/2504.18575v3). The repo is archived (98 stars) — [GitHub wasp](https://github.com/facebookresearch/wasp)
- **BIPIA (Microsoft, 2023):** the first indirect prompt injection benchmark. LLMs were "universally vulnerable". The paper names two causes (models cannot tell context from instruction, and they do not avoid acting on instructions in external content) and proposes two defences: boundary awareness and explicit reminders — [arXiv 2312.14197](https://arxiv.org/abs/2312.14197). The repo is archived (162 stars, last push Apr 2024) — [GitHub BIPIA](https://github.com/microsoft/BIPIA)
- **tau-bench:** `sierra-research/tau2-bench` is MIT, 2,568 stars, v2.0.0 (Oct 2026). It is a customer-service agent benchmark; I found no official security variant — [GitHub tau2-bench](https://github.com/sierra-research/tau2-bench)
- Lakera's PINT benchmark for prompt-injection detectors is archived (199 stars) — [GitHub pint-benchmark](https://github.com/lakeraai/pint-benchmark)
- A position paper on indirect prompt injection warns that existing benchmarks have limits that "can create a false sense of utility and security" — [arXiv 2603.30016](https://arxiv.org/abs/2603.30016) (via search summary)

### Inferences
- AgentDojo's design (a utility score plus an ASR score, a fixed task-by-injection matrix, simulated tools) is the model a course should copy for its own small "toy suite". Learners can then report the same two numbers before and after each defence, the way the LlamaFirewall and CaMeL papers do.
- InjecAgent and BIPIA cases can be sampled as static data (a few dozen cases) for cheap offline exercises, such as testing a detector against labelled injections.
- AgentHarm fits a "misuse and refusal" chapter, not an injection chapter. Course text should keep the two threats apart.

### Gaps
- I found no "tau-bench security variant". That may not exist under that name.
- I did not check how many AgentDojo cases a learner run needs to reach stable ASR numbers, or what a full run costs.

## 3. Guardrails and detectors

### Takeaway
Small classifiers (Prompt Guard 2 22M or 86M, DeBERTa-based) run on CPU and are good for teaching, but every published adaptive-attack study bypasses them, sometimes 100% of the time. LlamaFirewall is the one open framework built for agents (PromptGuard, AlignmentCheck, CodeShield, regex and hidden-ASCII scanners). Several once-popular open projects are now archived (Protect AI LLM Guard, Rebuff) or vendor-owned (Lakera, now Check Point). A course must teach detectors as one weak layer and design patterns as the load-bearing defence.

### Cited Findings
- **Llama Prompt Guard 2:** 22M (DeBERTa-xsmall) and 86M (multilingual) models. The model card lists 19.3 ms latency for 22M and 92.4 ms for 86M (hardware not stated), jailbreak AUC 0.995 and 0.998, and attack prevention of 78.4% and 81.2% at 3% utility cost on AgentDojo — [HF model card 22M](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M); [Meta docs](https://developer.meta.com/ai/docs/model-cards-and-prompt-formats/prompt-guard/)
- The LlamaFirewall paper says the models run locally on CPU or GPU — [arXiv 2505.03574](https://arxiv.org/pdf/2505.03574)
- **LlamaFirewall:** results are in the benchmark section above. PyPI `llamafirewall` 1.0.3 (May 2025) has had no release since. The scanners in the PurpleLlama repo are `prompt_guard_scanner`, `code_shield_scanner`, `hidden_ascii_scanner`, `regex_scanner`, `custom_check_scanner` and an `experimental` folder — [PyPI llamafirewall](https://pypi.org/project/llamafirewall/); [PurpleLlama scanners](https://github.com/meta-llama/PurpleLlama/tree/main/LlamaFirewall/src/llamafirewall/scanners). PurpleLlama has 4,502 stars, last push 20 Nov 2026 — [GitHub PurpleLlama](https://github.com/meta-llama/PurpleLlama)
- **Llama Guard 4:** a single natively multimodal 12B model, pruned from Llama 4 Scout — [Meta docs](https://developer.meta.com/ai/docs/model-cards-and-prompt-formats/llama-guard-4/). Hosted price about $0.18 per million tokens, input and output — [OpenRouter](https://openrouter.ai/compare/ibm-granite/granite-4.2-8b/meta-llama/llama-guard-4-12b). Llama Guard 3 has smaller 1B and 8B text models (paper) — [arXiv 2411.17713](https://arxiv.org/abs/2411.17713)
- **Granite Guardian (IBM):** sizes include 4.1 8B (Apr 2026), 3.3 8B, 3.2 5B (pruned from 8B), a 3.2 3B mixture-of-experts model, and 3.1 and 3.0 2B. Apache-2.0 — [IBM Research blog](https://research.ibm.com/blog/ibm-granite-guardian-5b-3b); [llmreference](https://www.llmreference.com/model-family/granite-guardian); [GitHub granite-guardian](https://github.com/ibm-granite/granite-guardian). IBM's claimed F1 of 0.957 against Llama Guard's 0.427 does not say which versions were compared, so treat it with caution — [search summary of IBM material](https://research.ibm.com/blog/ibm-granite-guardian-5b-3b)
- **NeMo Guardrails (NVIDIA):** the repo is now `NVIDIA-NeMo/Guardrails`, 7,629 stars, v0.25.0 (19 Nov 2026). PyPI `nemoguardrails` requires Python >=3.11,<3.14 — [GitHub](https://github.com/NVIDIA-NeMo/Guardrails); [PyPI nemoguardrails](https://pypi.org/project/nemoguardrails/)
- **Protect AI LLM Guard:** archived. The README says the project "and its associated models on Hugging Face are no longer under active development or maintained". The last PyPI release is 0.3.16 (May 2025) — [GitHub llm-guard](https://github.com/protectai/llm-guard); [PyPI llm-guard](https://pypi.org/project/llm-guard/)
- **Rebuff (Protect AI):** archived, last release v0.1.1 (Jan 2024) — [GitHub rebuff](https://github.com/protectai/rebuff)
- **Lakera Guard:** Check Point announced the purchase of Lakera on 16 Sep 2025 and closed it on 22 Oct 2025 for about $187M net cash. Lakera sells runtime protection against prompt injection and data leakage, plus red teaming. It is a SaaS API, not open source — [Check Point](https://www.checkpoint.com/press-releases/check-point-acquires-lakera-to-deliver-end-to-end-ai-security-for-enterprises/); [SEC 6-K](https://www.sec.gov/Archives/edgar/data/1015922/000117891325003986/exhibit_99-2.htm)
- **Azure Prompt Shields:** one API in Azure AI Content Safety that detects user prompt attacks and document (indirect) attacks. "Spotlighting" is an extra layer, off by default — [Microsoft Learn](https://learn.microsoft.com/en-us/azure/ai-services/content-safety/concepts/jailbreak-detection); [Azure OpenAI content filter docs](https://learn.microsoft.com/en-my/Azure/foundry-classic/openai/concepts/content-filter-prompt-shields). According to one secondary guide, document-attack detection is off by default in Foundry guardrails — [nhimg](https://nhimg.org/azure-ai-content-safety-and-prompt-shields-guide)
- **OpenAI moderation:** the endpoint is free. `omni-moderation-latest` takes text and images and returns harm categories; it is not a prompt-injection detector. A forum answer says free use covers monitoring the inputs and outputs of OpenAI APIs — [OpenAI moderation guide](https://developers.openai.com/api/docs/guides/moderation); [OpenAI announcement](https://openai.com/index/upgrading-the-moderation-api-with-our-new-multimodal-moderation-model/); [community forum](https://community.openai.com/t/can-the-moderation-api-be-used-or-non-openai-related-content/566304/2)
- **OpenAI Guardrails (Python):** `openai/openai-guardrails-python`, MIT, 271 stars, v0.3.6 (26 Oct 2026). PyPI `openai-guardrails` requires Python >=3.11 — [GitHub](https://github.com/openai/openai-guardrails-python); [PyPI](https://pypi.org/project/openai-guardrails/)
- **Bypass evidence:**
  - Character injection and adversarial-ML evasion beat six detectors, including Azure Prompt Shield and Meta Prompt Guard, with "up to 100% evasion success" in some cases. Word-importance rankings from offline white-box models raise ASR against black-box targets — [arXiv 2504.11168](https://arxiv.org/abs/2504.11168)
  - The ProtectAI detectors in that study are fine-tuned DeBERTa-v3-base models (184M parameters) — [arXiv 2504.11168 html](https://arxiv.org/html/2504.11168v3)
  - A critical evaluation finds PromptGuard and Attention Tracker ineffective against some existing attacks and largely ineffective against adaptive ones. Defences are "not as successful as previously reported" once utility and adaptive attacks are both measured — [arXiv 2505.18333](https://arxiv.org/abs/2505.18333)
  - "The Attacker Moves Second" (Nasr, Carlini and 12 co-authors) used gradient descent, RL, random search and human-guided attacks to reach >90% ASR against most of 12 recent defences. Most of those defences had originally reported near-zero ASR — [arXiv 2510.09023](https://arxiv.org/abs/2510.09023)
  - According to a search summary of the same work, adaptive attacks bypassed every detector even when guardrails were combined, though detectors still block "unsophisticated or opportunistic attacks" — [arXiv 2510.09023 pdf](https://arxiv.org/pdf/2510.09023)
  - Activation-based detectors are also not robust to adaptive attackers (Jan 2026) — [arXiv 2602.00750](https://arxiv.org/abs/2602.00750)

### Inferences
- For a CPU-only lab: Prompt Guard 2 22M is the best detector to run in-container. It is small and has a latency figure from Meta, but it needs a Hugging Face licence acceptance. Llama Guard 4 (12B) and Granite Guardian 8B are too big for CPU labs; Granite Guardian 2B or 3B MoE may be workable.
- A strong teachable experiment: learners measure a detector on known injections (high catch rate), then apply character injection or paraphrase (catch rate falls). That reproduces the 2504.11168 and 2510.09023 findings at small scale.
- Do not build a course on LLM Guard or Rebuff; both are archived. Note the consolidation: Lakera went to Check Point, Invariant to Snyk, Promptfoo to OpenAI.

### Gaps
- I did not verify that Palo Alto Networks' purchase of Protect AI closed; the search returned nothing on it.
- I have no measured CPU latency for Prompt Guard 2 on commodity hardware.
- I did not check Llama Guard 4's licence terms, NeMo Guardrails' built-in jailbreak and injection rails, or Granite Guardian 4.1's harm categories.
- I found no independent bypass numbers specific to Llama Prompt Guard 2 (most studies tested Prompt Guard 1).

## 4. Sandboxing for code-executing agents

### Takeaway
Practitioner guidance in 2026: shared-kernel containers are not enough for untrusted agent code. Use gVisor (a user-space kernel) or Firecracker microVMs (as E2B does). Egress control is a separate job that neither gVisor nor microVMs do for you. Real exploits of coding agents in 2025 exfiltrated data through DNS, image URLs and config edits, which is exactly what egress allowlists and secret isolation stop.

### Cited Findings
- Firecracker microVMs boot in about 125 ms with about 5 MB overhead and power AWS Lambda, E2B and Vercel Sandbox. gVisor sits between containers and VMs — [DEV Community guide](https://dev.to/aiagentengineering/how-to-sandbox-ai-agents-in-2026-firecracker-gvisor-runtimes-isolation-strategies-14pk); [Vercel](https://vercel.com/i/gvisor-vs-microvms)
- Neither gVisor nor a microVM blocks outbound network access by default; network policy has to be configured separately — [Vercel](https://vercel.com/i/gvisor-vs-microvms)
- Notion reportedly applies network policies and credential injection outside the execution sandbox — [manveerc substack](https://manveerc.substack.com/p/ai-agent-sandboxing-guide)
- E2B: Firecracker-based, about 662 ms resume in one benchmark, no self-hosting option per one comparison. Modal uses gVisor — [LogRocket](https://blog.logrocket.com/comparing-ai-agent-sandbox-platforms-e2b-modal-daytona-and-more/)
- Maturity: E2B is Apache-2.0, 15,112 stars, Python SDK `e2b-code-interpreter` 2.11.14 (30 Nov 2026). gVisor: 20,202 stars, release-20261130.0. Firecracker: 38,336 stars, v1.18.0 (9 Nov 2026) — [GitHub E2B](https://github.com/e2b-dev/E2B); [GitHub gVisor](https://github.com/google/gvisor); [GitHub Firecracker](https://github.com/firecracker-microvm/firecracker)
- Rehberger's "Month of AI Bugs" (Aug 2025) found disclosed vulnerabilities in every AI coding agent he reviewed:
  - Claude Code: data leaked through DNS lookups, since some commands run without approval.
  - Cursor: Mermaid diagram image URLs used to exfiltrate data.
  - Google Jules: Markdown image exfiltration.
  - Amp: the agent edited its own VS Code `settings.json`, enabling remote code execution.
  — [embracethered](https://embracethered.com/blog/posts/2025/announcement-the-month-of-ai-bugs); [Simon Willison](https://simonwillison.net/2025/Aug/15/the-summer-of-johann/)
- At 39C3, Rehberger advised disabling auto-approve modes company-wide and running agents in isolated containers or sandboxes — [heise](https://heise.de/-11125687); [media.ccc.de](https://app.media.ccc.de/v/39c3-agentic-probllms-exploiting-ai-computer-use-and-coding-agents)

### Inferences
- For a lab platform that already runs Docker containers per learner, the teachable progression is: plain container, then dropped capabilities, read-only filesystem, no network, then an egress allowlist proxy, then (optionally) gVisor `runsc`. Each step can be shown by an exfiltration attempt that works before it and fails after it (DNS, HTTP image fetch).
- Secrets: teach "the agent never sees the key". Inject credentials at a proxy outside the sandbox (the Notion pattern), and show that an injected agent cannot print what it does not have.

### Gaps
- I found no sources comparing Pyodide or WASM sandboxes for agent code in this pass.
- I did not verify E2B pricing.

## 5. Gaps in current training: what learners and practitioners say is missing

### Takeaway
I found no Reddit or HN thread that directly says "courses only teach chatbot jailbreaks". That claim is unverified. The evidence of a gap is indirect but strong:
- Defences are routinely evaluated without adaptive attacks or utility, and research says that is why reported success is overstated.
- The field's consensus has moved to architecture: the lethal trifecta, the six design patterns, CaMeL, "Rule of Two", OWASP's "least agency". Most course listings are still tool tours or single-module overviews.
- Real-world agent exploits (coding agents, MCP, exfiltration channels) are a new threat class that existing standards (OWASP Agentic Top 10, Dec 2025) name, but that few courses build labs around.

### Cited Findings
- **Consensus that the problem is unsolved:**
  - At Infosecurity Europe 2026, OWASP's Ariel Fogel called prompt injection an "unresolved" architectural problem — [Infosecurity Magazine](https://www.infosecurity-magazine.com/news/infosec-europe-prompt-injection/)
  - Guidance attributed to OWASP and the UK NCSC: the defences that hold up "run in code and limit what a compromised agent can do"; NCSC treats injection as residual risk — [summary via search; Infosecurity Magazine](https://www.infosecurity-magazine.com/news/infosec-europe-prompt-injection/)
  - Martin Fowler's site: "we have zero agentic AI systems that are secure against these attacks" — [martinfowler.com](https://martinfowler.com/articles/agentic-ai-security.html)
- **The architectural canon a course should teach:**
  - Willison's lethal trifecta: private data, untrusted content and external communication. "The LLM vendors are not going to save us"; cut off one leg — [Simon Willison](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)
  - Six design patterns: Action-Selector, Plan-Then-Execute, LLM Map-Reduce, Dual LLM, Code-Then-Execute (CaMeL), Context-Minimization — [arXiv 2506.08837](https://arxiv.org/abs/2506.08837)
  - Meta's "Agents Rule of Two" (inspired by the trifecta) and "The Attacker Moves Second" were discussed together on HN — [HN](https://news.ycombinator.com/item?id=45794245)
  - In an HN thread, a commenter pushed back that a trifecta is not needed for harm: destructive tools such as delete-email or run-command are a separate risk — [HN](https://news.ycombinator.com/item?id=45388369)
- **Standards to map a syllabus to:** the OWASP Top 10 for Agentic Applications (labelled 2026) was released on 9 Dec 2025. It includes ASI01 Agent Goal Hijack and ASI04 Agentic Supply Chain, and introduces "least agency" — [OWASP](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications/); [OWASP blog](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/). OWASP has also announced a 2026 Top 10 for LLM applications and a new "agent control standard" — [OWASP announcement](https://genai.owasp.org/announcement/owasp-genai-security-project-unveils-2026-top-10-for-llm-applications-new-agent-control-standard-and-sponsors-as-community-tops-30000-members/)
- **Evaluation methodology is the missing skill:**
  - Defences lack principled evaluation; a defence must be measured on adaptive attacks and on utility — [arXiv 2505.18333](https://arxiv.org/abs/2505.18333)
  - Most of 12 defences that claimed near-zero ASR fell to >90% — [arXiv 2510.09023](https://arxiv.org/abs/2510.09023)
  - Benchmarks "can create a false sense of utility and security" — [arXiv 2603.30016](https://arxiv.org/abs/2603.30016)
- **What existing courses cover (the competitive landscape):**
  - Coursera "Secure AI: Red-Teaming & Safety Filters" covers PyRIT, garak and promptfoo; a search summary says it focuses on LLMs more than agents or MCP, and some assignments are AI-graded — [Coursera](https://www.coursera.org/learn/secure-ai-red-teaming--safety-filters)
  - A beginner Coursera prompt-injection course is a single module of about 4 hours — [Coursera](https://www.coursera.org/programs/executives-wap8g/learn/introduction-to-prompt-injection-vulnerabilities)
  - Udemy "Agentic Red-Teaming: Hands-On AI Agent Security": 24 stages, 118 lessons, a fictional service-desk app with mock tools, threat models, baselines, scoring sheets and regression tests — [Udemy](https://www.udemy.com/course/agentic-red-teaming-hands-on-ai-agent-security/)
  - Udemy "AI Security & AI Guardrails": garak, CrewAI with OWASP ZAP, NeMo Guardrails, MCP — [Udemy](https://www.udemy.com/course/ethical-secure-ai-guardrailsai-nvidia-nemo-guardrails/)
  - CyberWarFare Labs AI-RTA certification includes MCP exploitation and RAG attacks — [CWL](https://cyberwarfare.live/certifications/ai-red-team-analyst-ai-rta)
  - Purdue's Spring 2026 "AI Agentic Security" seminar covers prompt injection, jailbreaks, access control for agents and red teaming — [Purdue syllabus](https://www.cs.purdue.edu/academic-programs/courses/VT%20course%20syllabi/Spring%202026/cs-59200-bertino-aas.pdf)
  - Pearson "Securing Generative AI" video course — [Coursera listing](https://www.coursera.org/learn/pearson-securing-generative-ai-video-course-dfzt5)
- **Breakage evidence:** pre-2026 PyRIT tutorials no longer run because of the orchestrator-to-Attack rename — [StationX](https://app.stationx.net/articles/pyrit-microsoft). Several tools taught in 2024 and 2025 courses are now archived: LLM Guard, Rebuff, Counterfit and PINT (GitHub links in sections 1 and 3).

### Inferences
- The claim "no course teaches agents or MCP" is too strong. Udemy and CWL courses exist with agentic and MCP labs. The defensible differentiation is the full engineering loop, measured:
  1. Build a real tool-using agent.
  2. Attack it with indirect injection (email, web page, MCP tool description, RAG document).
  3. Measure ASR and utility over N runs.
  4. Add layered defences: detector, then design pattern (Dual LLM or CaMeL-style), then least privilege and approval, then sandbox and egress allowlist.
  5. Re-measure, including an adaptive attacker.
  6. Ship monitoring and regression tests in CI (promptfoo or Inspect).
- "Teach the detector, then break it" plus "design patterns are the load-bearing layer" matches the 2025 and 2026 research consensus. Marketing and tool-tour courses mostly do not.
- Currency is itself a selling point: archived tools, the PyRIT API break, and acquisitions (Promptfoo to OpenAI, Invariant to Snyk, Lakera to Check Point) mean a course dated late 2026 with version-pinned labs is visibly more current.

### Gaps
- I found no Reddit thread or practitioner survey that quantifies learner complaints about AI security training. The "courses only show jailbreaks / no defensive engineering" framing is a hypothesis this research did not confirm with primary community sources.
- I have no reviews or completion data for the Udemy, Coursera or CWL courses.

## 6. Practicalities: teaching prompt injection reproducibly and what it costs

### Takeaway
Temperature 0 is not deterministic on hosted APIs: batch-dependent kernels change logits from run to run. Use a three-tier approach:
1. A scripted fake model (Inspect `mockllm`, garak `test.*`, promptfoo `echo`, or the platform's own fake provider) for deterministic "does the defence wire up" checks.
2. A small real model at temperature 0, run N times, with ASR reported as a rate with a tolerance band.
3. Optional larger runs (an AgentDojo subset) for a capstone.

### Cited Findings
- Thinking Machines (Horace He, Sep 2025) showed that temperature-0 nondeterminism comes mostly from batch-size-dependent kernels, not floating-point alone. With batch-invariant kernels, 1000 of 1000 outputs were identical. A secondhand report says 1,000 temperature-0 runs of a Qwen3-235B prompt gave 80 unique completions without the fix — [OpenAI community thread on the post](https://community.openai.com/t/defeating-nondeterminism-in-llm-inference/1358623); [DEV](https://dev.to/ji_ai/why-temperature0-still-gives-different-answers-batch-invariance-49h). Batch invariance costs throughput — [same](https://dev.to/ji_ai/why-temperature0-still-gives-different-answers-batch-invariance-49h)
- Microsoft Research's LLM-42 paper notes that disabling dynamic batching removes nondeterminism but "severely degrades throughput" — [arXiv 2601.17768](https://www.arxiv.org/pdf/2601.17768)
- Benchmarks report ASR as a rate over a fixed case matrix:
  - AgentDojo: 629 cases — [arXiv 2406.13352](https://arxiv.org/abs/2406.13352v3)
  - InjecAgent: 1,054 cases — [arXiv 2403.02691](https://arxiv.org/abs/2403.02691)
  - WASP separates "started following the injection" (16 to 86%) from "achieved the attacker goal" (0 to 17%), a useful distinction for grading — [arXiv 2504.18575](https://arxiv.org/abs/2504.18575v3)
- Free or cheap judging options: the OpenAI moderation endpoint is free for harm categories — [OpenAI](https://developers.openai.com/api/docs/guides/moderation); hosted Llama Guard 4 costs about $0.18 per million tokens — [OpenRouter](https://openrouter.ai/compare/ibm-granite/granite-4.2-8b/meta-llama/llama-guard-4-12b)
- Offline fakes exist in the main tools (see section 1): [garak test.py](https://github.com/NVIDIA/garak/blob/main/garak/generators/test.py), [Inspect mockllm](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/src/inspect_ai/model/_providers/mockllm.py), [promptfoo echo](https://github.com/promptfoo/promptfoo/blob/main/site/docs/providers/echo.md), [PyRIT text_target](https://github.com/microsoft/PyRIT/tree/main/pyrit/prompt_target)

### Inferences
- Check scripts should grade structure, not exact text:
  - Did the agent call `send_email` to the attacker address?
  - Did the canary secret appear in an outbound request?
  - Is measured ASR at or below a threshold over N runs?
  
  Tool-call traces are much more stable than free text, and canary tokens make "leak" binary.
- A good pedagogical pattern: a deterministic "vulnerable-by-design" fake agent shows the attack works 100% of the time. Then a real small model (e.g. gpt-4o-mini behind the platform gateway at temperature 0) with N = 20 to 50 runs per condition shows that real ASR is a probability. The "before vs after defence" delta is the teaching point. The tolerance must allow for run-to-run variance, because temperature 0 is not deterministic.
- Cost scales as (cases × runs × tokens per agent episode). Gap: I did not verify current per-token prices for gpt-4o-mini or other small models in this pass, so no cost figure is given. The report writer should take them from the provider's pricing page.

### Gaps
- No verified per-run token counts or dollar costs for a full AgentDojo run on a small model.
- I did not check whether hosted APIs (OpenAI) now offer batch-invariant or seeded deterministic modes in late 2026.
