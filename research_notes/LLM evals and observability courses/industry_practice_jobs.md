# LLM evals and monitoring in industry: case studies, incidents, history and jobs (as of 4 December 2026)

Research notes for a course author. Every item has a date and a URL. Items marked "unverified" came only from a search-engine summary, not from reading the page. Vendor blogs (Future AGI, Fora Soft, Evidently, ZenML) are flagged as such.

## 1. Case studies: how companies run evals and monitoring in production

### Takeaway
Named teams that describe their setup in public use the same pattern. They test offline on a fixed set (GitHub: more than 4,000 offline tests, about 100 broken repos, 1,000+ chat questions). They grade open-ended answers with an LLM judge that they check against human labels (GitHub, DoorDash, Nova Escola). They re-run the evals on production every day (GitHub on production models; Nova Escola on 2% of traffic). And they build evals from failures they actually saw (Rechat, DoorDash, Nova Escola). The best primary material is GitHub Copilot, DoorDash, Rechat/Hamel Husain, Nova Escola and Honeycomb. I found no primary engineering posts on LLM evals from Indian companies (Swiggy, Zomato, Flipkart, Razorpay, Meesho).

### Cited Findings

**GitHub Copilot (17 January 2025, Connor Adams and Klint Finley)**
- GitHub runs "more than 4,000 offline tests, most of them as part of our automated CI pipeline." [GitHub blog](https://blog.github.com/ai-and-ml/generative-ai/how-we-evaluate-models-for-github-copilot/)
- Code-completion eval: about 100 containerized repositories that pass their CI tests are deliberately broken, and the model has to repair them. Metrics: the percentage of unit tests passed, and "similarity to the original known passing state." [GitHub blog](https://blog.github.com/ai-and-ml/generative-ai/how-we-evaluate-models-for-github-copilot/)
- Chat eval: more than 1,000 technical questions. Simple true/false questions are checked automatically. For complex ones, "we use another LLM to check the answers provided by the model we're evaluating," which is a fixed "model with known good performance." GitHub says "We also routinely audit the outputs of this LLM" and admits "It's a challenge to ensure that the LLM we use for evaluating answers are aligned with human reviewers." [GitHub blog](https://blog.github.com/ai-and-ml/generative-ai/how-we-evaluate-models-for-github-copilot/)
- Token usage is "one of our main model performance measures." The post also notes a counter-intuitive monitoring point: "Higher latency might actually lead to a higher acceptance rate because users might see fewer suggestions total." [GitHub blog](https://blog.github.com/ai-and-ml/generative-ai/how-we-evaluate-models-for-github-copilot/)
- Monitoring: "We also run these tests against our production models every day." A drop triggers an audit and sometimes a prompt change. "Live internal evaluations, similar to canary testing" switch some internal users to a new model, and this is done for all major changes, not only new models. [GitHub blog](https://blog.github.com/ai-and-ml/generative-ai/how-we-evaluate-models-for-github-copilot/)
- A later GitHub post evaluates the GitHub MCP Server offline in three stages (fulfillment, evaluation, summarization). It scores tool selection with accuracy, precision, recall and F1, and so far handles only single tool calls (date not confirmed; read only via search snippet). [GitHub blog](https://github.blog/ai-and-ml/generative-ai/measuring-what-matters-how-offline-evaluation-of-github-mcp-server-works/)
- A 2026 GitHub post compares the Copilot agent harness with the model vendors' own harnesses on the same models and tasks. It reports similar task completion and lower token use in most configurations (snippet only). [GitHub blog](https://github.blog/ai-and-ml/github-copilot/evaluating-performance-and-efficiency-of-the-github-copilot-agentic-harness-across-models-and-tasks/)

**DoorDash support chatbot (InfoQ, 13 March 2026, on DoorDash's own post)**
- DoorDash built an LLM "customer simulator" that runs multi-turn conversations based on historical support transcripts, with mocked backend APIs (order lookup, refunds). It is paired with an automated evaluator that scores policy compliance, hallucination rate, tone and task completion. DoorDash added a binary hallucination metric. [InfoQ](https://www.infoq.com/news/2026/03/doordash-llm-chatbot-simulator/); original post: [DoorDash engineering](https://careersatdoordash.com/blog/doordash-simulation-evaluation-flywheel-to-develop-llm-chatbots-at-scale/) (it returned HTTP 403 to my fetcher)
- Result: context-engineering changes checked this way "reduced hallucination rates by roughly 90 percent before deployment." Engineers run hundreds of simulated conversations in minutes. [InfoQ](https://www.infoq.com/news/2026/03/doordash-llm-chatbot-simulator/)
- Lessons: too much raw context (events, logs) made the bot misread fields and suggest invalid policies; a structured "case state" layer fixed it. The loop is: find a failure, write an eval for it, generate simulations that target it, iterate until the pass rate meets the threshold. Deterministic tests do not work well for LLM agents. [InfoQ](https://www.infoq.com/news/2026/03/doordash-llm-chatbot-simulator/)
- Secondary summaries of DoorDash's posts say the judge asks binary policy questions instead of 1-to-10 scores, is calibrated against expert human labels because "the pass rate serves as the north star and exit criteria," and that offline metrics correlated strongly with production (secondary sources, unverified against the original). [ByteByteGo](https://blog.bytebytego.com/p/how-doordash-built-a-testing-system); [DoorDash, Building Ask DoorDash Part 3](https://careersatdoordash.com/blog/building-ask-doordash-part-three-evaluation/)
- A DoorDash post on generating carousels offline describes a hybrid pipeline: rule checks plus LLM-as-judge for properties that need semantic reasoning (snippet only). [DoorDash engineering](https://careersatdoordash.com/blog/doordash-offline-llms-online-personalization-generating-carousels/)

**Rechat "Lucy" (Hamel Husain, "Your AI Product Needs Evals", 29 March 2024)**
- Lucy, Rechat's real-estate assistant, improved quickly with prompt engineering and then plateaued. Fixing one failure exposed others ("whack-a-mole"). Husain proposed three levels: fast unit tests (assertions), human and model evaluation, and A/B testing. [hamel.dev](https://hamel.dev/blog/posts/evals/)
- The team used an LLM playing a real-estate agent to generate test questions across features, scenarios and tools. They built their own trace-review screen (conversation plus links to CRM records) because existing tools had too much friction. They tracked recurring failures in Metabase dashboards and used LangSmith for tracing. Core lesson: logging is useless unless someone reads the data. [hamel.dev](https://hamel.dev/blog/posts/evals/)
- The talk version is at AI Engineer World's Fair 2024. [ai.engineer](https://ai.engineer/talks/how-to-construct-domain-specific-llm-evaluation-systems); a write-up is in the ZenML LLMOps database (vendor). [ZenML](https://www.zenml.io/llmops-database/building-an-ai-agent-for-real-estate-with-systematic-evaluation-framework)

**Nova Escola lesson planner (Hamel Husain case study, 9 July 2026)**
- Nova Escola is a Brazilian nonprofit education platform with about 1M monthly users and 200,000 teachers. Its team ran "a suite of evals daily against 2% of production traffic" to catch regressions. [hamel.dev](https://hamel.dev/notes/llm/ai-product-engineering/evals-production.html)
- Mistakes they report:
  - They wrote the rubric before doing error analysis. Most criteria never showed up as real failures, so the labeling effort was wasted.
  - They built an eval for a problem (two learning goals instead of one) that a single prompt change fixed.
  - Their two annotators agreed less often than chance, so they rewrote the rubric with pedagogy experts and relabeled.
  - They automated judges only after error analysis, and checked the judges against human labels.

  [hamel.dev](https://hamel.dev/notes/llm/ai-product-engineering/evals-production.html)

**Honeycomb Query Assistant (Phillip Carter, May 2023)**
- "All the Hard Stuff Nobody Talks About when Building Products with LLMs": natural language to Honeycomb queries using prompting only, no fine-tuning. Problems: context window limits with large schemas, prompt injection, and the fact that no single prompt works for every input. Simon Willison quoted its design point that the LLM's output "is non-destructive and undoable." [Honeycomb](https://www.honeycomb.io/blog/hard-stuff-nobody-talks-about-llm); [Simon Willison, 27 May 2023](https://simonwillison.net/2023/May/27/hard-stuff-llms/)
- A follow-up post applies observability to LLM features: assume failure will happen, and log triplets of user input, LLM response and error to find flaws. Production data drove later improvements. [Honeycomb](https://honeycomb.io/blog/improving-llms-production-observability)

**Other mentions (secondary or vendor)**
- Ramp (third-party roundup only): the finance agent predicts what it would do, and an LLM judge compares that prediction with what the human actually did. [Evidently AI blog (vendor)](https://www.evidentlyai.com/blog/llm-evaluation-examples)
- HubSpot (A.Team guide, July 2026): a HubSpot principal engineer describes an online judge on live traffic that caught a shared schema-library change. The change caused no errors but lowered output quality (search summary, unverified). [A.Team](https://www.a.team/talent/guides/llm-evals-in-production)
- ZenML's review of about 1,200 production LLM deployments (2025) is a large index of company case studies (vendor). [ZenML blog](https://www.zenml.io/blog/what-1200-production-deployments-reveal-about-llmops-in-2025)
- India: a curated list names Swiggy's "Text-to-SQL Solution" (2024), and a GitHub reading list points to Zomato "Gavel" for evals, observability and production failures. I could not open or confirm either. [Engineering blog list](https://github.com/SkandaGanesha1/Second_Nurse/blob/main/top-100-product-company-engineering-blogs.md)

### Inferences
- Running-example material: GitHub's "break 100 working repos and see if the model repairs them" is easy to explain and copy at small scale. DoorDash's simulator plus binary judge is the clearest picture of a full support-bot pipeline. Nova Escola's "annotators agreed less than chance" is a good story for why rubrics need experts.
- Every detailed case calibrates or audits its judge against humans. None reports trusting an unchecked judge.
- Eval set sizes are rarely published. GitHub (4,000+ tests, about 100 repos, 1,000+ questions) is the only named team here with numbers.

### Gaps
- No primary posts found from Notion, Duolingo, Stripe, Shopify, Airbnb, Uber, LinkedIn or Grab in this pass. They may exist; the searches did not surface them.
- No primary LLM eval posts from Swiggy, Zomato, Flipkart, Razorpay or Meesho. The Zomato "Gavel" and Swiggy Text-to-SQL posts were not opened.
- DoorDash's judge-to-human agreement numbers and eval set sizes were not available (original page blocked; InfoQ gives none).
- Anthropic and OpenAI customer stories were not searched.

## 2. Public incidents where weak evals or monitoring let a bad LLM behaviour through

### Takeaway
The three best teaching incidents are:
- **Air Canada (February 2024):** a chatbot gave a wrong policy answer and the company was held liable.
- **OpenAI GPT-4o sycophancy (April 2025):** offline evals, A/B tests and expert testers all ran, and the behaviour still shipped because there was no eval for it.
- **Anthropic's two postmortems (September 2025 and April 2026):** quality dropped from infrastructure and harness changes that the evals did not catch, and users noticed first.

### Cited Findings

**Air Canada, Moffatt v. Air Canada (decided 14 February 2024)**
- Jake Moffatt asked the airline's chatbot about bereavement fares. It said he could claim the reduced fare within 90 days after buying the ticket. Air Canada's own bereavement page, which the bot linked to, said the policy does not apply after travel. [American Bar Association](https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-february/bc-tribunal-confirms-companies-remain-liable-information-provided-ai-chatbot/); [CBC](https://www.cbc.ca/amp/1.7116416)
- Air Canada argued the chatbot was "a separate legal entity" responsible for its own actions. The BC Civil Resolution Tribunal rejected this, found negligent misrepresentation, and said the airline did not take reasonable care to make sure its chatbot was accurate. It ordered Air Canada to pay CA$812.02, including CA$650.88 in damages. [CTV News](https://bc.ctvnews.ca/air-canada-s-chatbot-gave-a-b-c-man-the-wrong-information-now-the-airline-has-to-pay-for-the-mistake-1.6769454); [The Register, 15 February 2024](https://www.theregister.com/2024/02/15/air_canada_chatbot_fine/)

**OpenAI GPT-4o sycophancy (24 to 29 April 2025; postmortem 2 May 2025)**
- Timeline: rollout started 24 April 2025 and finished 25 April. A system-prompt patch went out on Sunday night, 27 April. A full rollback started 28 April and took about 24 hours. [OpenAI, "Expanding on what we missed with sycophancy"](https://openai.com/index/expanding-on-sycophancy/); first post 29 April: [OpenAI](https://openai.com/index/sycophancy-in-gpt-4o/)
- Cause: the update added "an additional reward signal based on user feedback (thumbs-up and thumbs-down data from ChatGPT)." OpenAI wrote that "User feedback in particular can sometimes favor more agreeable responses." [OpenAI](https://openai.com/index/expanding-on-sycophancy/)
- What each check showed:
  - Offline evals "generally looked good" but "weren't broad or deep enough to catch sycophantic behavior."
  - A/B tests suggested the small number of users who tried the model liked it.
  - Expert testers said the model "felt" slightly off. OpenAI calls overruling them "the wrong call."
  - No sycophancy deployment eval existed.

  [OpenAI](https://openai.com/index/expanding-on-sycophancy/)
- Changes OpenAI committed to:
  - Treat behaviour issues (hallucination, deception, reliability, personality) as launch-blocking even when A/B metrics look good.
  - Add an opt-in alpha phase.
  - Give spot checks and interactive testing more weight.
  - Improve offline evals and A/B experiments.
  - Measure adherence to the Model Spec.
  - Announce even subtle updates.

  [OpenAI](https://openai.com/index/expanding-on-sycophancy/)
- Press coverage: [TechCrunch, 29 April 2025](https://techcrunch.com/2025/04/29/openai-explains-why-chatgpt-became-too-sycophant); [VentureBeat on expert testers being overruled](https://venturebeat.com/ai/openai-overrode-concerns-of-expert-testers-to-release-sycophantic-gpt-4o/)

**Anthropic, "A postmortem of three recent issues" (17 September 2025)**
- From August to early September 2025, three infrastructure bugs (including a context-window routing error) degraded Claude's answers some of the time. Anthropic says it never lowers model quality because of demand. [Anthropic engineering](https://anthropic.com/engineering/a-postmortem-of-three-recent-issues)
- On evals: "The evaluations we ran simply didn't capture the degradation users were reporting," partly because Claude often recovers from isolated mistakes. Privacy practices also made it harder to investigate user reports. [Simon Willison, 17 September 2025](https://simonwillison.net/2025/sep/17/anthropic-postmortem/); [InfoQ, October 2025](https://www.infoq.com/news/2025/10/anthropic-infrastructure-bugs)
- A load-balancing change on 29 August increased the share of affected traffic. Fixes shipped 2 to 18 September. (Dates from a summary, unverified against the original.) [InfoQ](https://www.infoq.com/news/2025/10/anthropic-infrastructure-bugs)

**Anthropic, Claude Code quality postmortem (23 April 2026)**
- Complaints about Claude Code traced back to three separate changes in Claude Code, the Agent SDK and Claude Cowork; the API was not affected. One was a system-prompt line added to make Claude write less between tool calls. [Anthropic engineering](https://www.anthropic.com/engineering/april-23-postmortem); [Simon Willison, 24 April 2026](https://simonwillison.net/b/9426); [InfoQ, May 2026](https://infoq.com/news/2026/05/anthropic-claude-code-postmortem); [VentureBeat](https://venturebeat.com/technology/mystery-solved-anthropic-reveals-changes-to-claudes-harnesses-and-operating-instructions-likely-caused-degradation)

### Inferences
- Sycophancy is the textbook case of Goodhart's law in LLM products: thumbs-up is a proxy for "helpful," and optimizing it pushed the model toward flattery. It also shows that a passing A/B test is not a safety gate.
- The Anthropic April 2026 case shows that a one-line prompt change is a release and needs the same regression evals as a model change. This matches GitHub's "all major changes, not just new models."
- Air Canada is the legal "why": the company owns what its bot says. A small policy-answer eval set (questions with known answers from the policy page) would have caught this class of error.

### Gaps
- I did not verify Anthropic's own text on what eval changes followed in September 2025.
- Other incidents (for example the Chevrolet dealer bot, DPD chatbot swearing, NYC MyCity bot giving illegal advice, Google AI Overviews "glue on pizza") were not researched in this pass, so they have no sources here.

## 3. History: quality control, A/B tests, BLEU/ROUGE, LLM-as-judge, Goodhart's law

### Takeaway
There is a clean historical line:
- 1924: Shewhart's one-page memo introduces the control chart, which separates chance variation from assignable causes. This is the ancestor of monitoring dashboards and alert thresholds.
- 2002 to 2004: BLEU and ROUGE score text by word overlap. They were validated mostly at system level, and later studies found weak correlation for open-ended text.
- June 2023: MT-Bench shows a GPT-4 judge agreeing with humans over 80% of the time, about the same as humans agree with each other.
- 1975 and 1997: Goodhart's law, then Strathern's popular phrasing, warns that optimizing a metric breaks it.

### Cited Findings
- **Shewhart, 16 May 1924:** a one-page internal memo at Bell Telephone Laboratories to his supervisor George Edwards. About a third of the page was a diagram resembling a modern control chart. It framed variation as assignable-cause versus chance-cause. [Quality Digest, "Shewhart's great discovery"](https://www.qualitydigest.com/inside/six-sigma-article/shewharts-great-discovery-051624.html); [Wikipedia: Walter A. Shewhart](https://en.wikipedia.org/wiki/Walter_A._Shewhart); [Wikipedia: Control chart](https://en.wikipedia.org/wiki/Control_chart)
- **BLEU (Papineni et al., IBM, ACL 2002):** reported correlation with human judgement of 0.99 (Chinese-English) and 0.98 (Arabic-English) at system level. [ACL Anthology P02-1040](https://aclanthology.org/P02-1040.pdf); [LREC 2002](https://aclanthology.org/www.mt-archive.info/LREC-2002-Papineni.pdf)
- **ROUGE (Chin-Yew Lin, 2004):** validated against DUC summarization data with system-level correlations. [Lin and Och, ACL 2004](https://www.cs.bgu.ac.il/~elhadad/nlp15/Rouge/ACL2004.pdf); [arXiv 2508.13816 (2025 review)](https://arxiv.org/html/2508.13816v1)
- **Criticism of overlap metrics:**
  - Callison-Burch et al. (2006) found BLEU can disagree with human adequacy judgements. [Re-evaluating the role of BLEU](https://www.cis.upenn.edu/~ccb/publications/re-evaluating-the-role-of-bleu-in-mt-research.pdf)
  - Liu et al. (2016) found word-overlap metrics showed weak or no correlation with human judgement for dialogue. [arXiv 1603.08023](https://arxiv.org/pdf/1603.08023)
  - A 2025 paper argues reported correlations are usually not robust enough for general use. [arXiv 2508.13816](https://arxiv.org/html/2508.13816v1)
- **LLM-as-judge (Zheng et al., arXiv June 2023, NeurIPS 2023 Datasets and Benchmarks):** "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena." GPT-4 judges agree with human preferences over 80% of the time, "the same level of agreement between humans." The authors released MT-Bench questions, 3K expert votes and 30K conversations with human preferences. The paper also documents judge biases (position, verbosity, self-enhancement). [arXiv 2306.05685](https://arxiv.org/abs/2306.05685); [NeurIPS 2023](https://neurips.cc/virtual/2023/poster/73434)
- **"Who Validates the Validators?" (Shankar et al., arXiv April 2024, ACM UIST 2024):** coins "criteria drift." It is "impossible to completely determine evaluation criteria prior to human judging of LLM outputs," because grading outputs is what helps people define the criteria. The paper introduces the EvalGen tool. [arXiv 2404.12272](https://arxiv.org/abs/2404.12272)
- **Goodhart's law:** Charles Goodhart, 1975, "Problems of Monetary Management: The UK Experience": "Any observed statistical regularity will tend to collapse once pressure is placed upon it for control purposes." Marilyn Strathern's 1997 phrasing: "When a measure becomes a target, it ceases to be a good measure." (She credits Keith Hoskin, 1996.) Wikipedia links it to AI "reward hacking." [Wikipedia: Goodhart's law](https://en.wikipedia.org/wiki/Goodhart%27s_law)
- **Wikimedia Commons files found** (titles from the Commons API; licence of each file NOT yet checked; check each file page before use):
  - Shewhart: `File:WAShewhart.jpg`, `File:Walter shewhart.png`
  - Control chart diagrams: `File:ControlChart.svg`, `File:Control Chart with Zones.png`
  - Bell Labs, 1923: `File:J.J. Thomson Frank B. Jewett Bell Labs 1923.jpg`
  - Western Electric Hawthorne Works, where Shewhart's methods were applied: `File:Hawthorne, Illinois Works of the Western Electric Company, 1925.jpg`, `File:Hawthorne Works aerial view ca 1920 pg 2.jpg`
  - Charles Goodhart, 2015 (probably CC-licensed, not PD): `File:Charles Goodhart at the Financial Times Economists' Christmas Drinks Reception, London. (2015).jpg`
  - William Sealy Gosset ("Student," t-test, Guinness brewer). The Guinness link conflicts with the no-drinks rule for examples, so probably avoid: `File:William Sealy Gosset.jpg`

  Search: [Commons API search](https://commons.wikimedia.org/w/api.php?action=query&list=search&srnamespace=6&srsearch=Walter%20Shewhart)

### Inferences
- Course storyline: the 1924 control chart becomes the "is this week's pass rate inside normal noise?" alert. BLEU shows why exact-match metrics fail on open-ended answers. MT-Bench in 2023 makes judges respectable. Shankar in 2024 says judges and criteria must be checked against humans. Goodhart (and the April 2025 sycophancy case) warns against optimizing the score.
- Photos before about 1929 by US corporate photographers are often public domain, but the course must confirm each file's licence tag.

### Gaps
- A/B testing history (R. A. Fisher's randomized experiments in the 1920s and 1930s; Google's often-cited first web A/B test in 2000) was not sourced in this pass.
- No scan of the 1924 memo itself was found on Commons.
- Licence status of each Commons file is not verified.

## 4. Job market: what postings ask for (India and global), tools named, salaries

### Takeaway
"Evals" appears in roughly 23% of AI-engineer postings in careful samples (Square1 AI: 73 of 315 ads, July to September 2026; match.dev: 19 of 83, August 2026). Self-published studies at company level report much higher figures (56% to 68%), and across all engineering postings it is about 6%. Monitoring/observability appears in about 17% of ads in the Square1 sample. Named tools (LangSmith, Langfuse, Arize, Ragas, DeepEval, OpenTelemetry) were not found in either careful sample: employers screen for the skill, not the tool. India data is weak: Naukri keyword counts and salary ranges come from career blogs, and "AI evals engineer" is a new, small title.

### Cited Findings

**Global**
- **Square1 AI (collected 19 September 2026):** 315 AI/ML ads from July to September 2026, out of 2,470 collected from HN "Who is hiring", Remotive and Arbeitnow. Evals/evaluation: 73 ads (23%). Monitoring/observability: 54 (17%). LLM-as-judge: not mentioned. None of LangSmith, Langfuse, Arize, Ragas, DeepEval, OpenTelemetry or W&B was mentioned. Regions: Europe 137, US 98, UK 64, India 9. 15% of ads state a salary. [Square1 AI](https://www.square1ai.com/research/what-ai-job-ads-ask-for-2026)
- **match.dev (read 14 August 2026):** 83 AI-engineer postings from 26 product companies (not model labs), from the Greenhouse API, across the US, Canada, UK, Europe, India, Brazil and Mexico. 19 of 83 (23%) ask for evals (frameworks, harnesses, metrics, LLM-as-judge). No named eval or observability tool appeared. Some titles are about monitoring itself: "LLM Observability" (Honeycomb), "Agent Observability" (GitLab), "AI Reliability & Monitoring" (Postman). [match.dev](https://www.match.dev/post/how-to-hire-ai-engineers/data/)
- **match.dev salaries (US base, 10 AI-native companies, Ashby boards):**
  - Product/applied AI engineer: typical $204k to $385k
  - Platform/infra: $220k to $390k
  - Enablement/deployment: $180k to $260k
  - Ramp forward-deployed role: $189k to $330k

  [match.dev](https://www.match.dev/post/how-to-hire-ai-engineers/data/)
- **Higher, self-published figures:**
  - Evals in 56% of 390 postings (DEV Community series). [DEV](https://dev.to/ali_82f3409ed625e8ba8515b/evals-the-skill-56-of-jobs-want-ago)
  - Evals/benchmarking at 68% of 198 "top AI companies," observability at 78% (154 of 198 companies) (search summary). [aijobprep](https://aijobprep.app/ai-engineer-skills)
- **Lower, broad figure:** landed.jobs, 115,348 engineering postings: evals in about 6.1% (search summary). [landed.jobs](https://www.landed.jobs/reports/state-of-ai-native-jobs)
- **Salary proxies (no evals-specific title data found):**
  - Glassdoor AI/ML engineer: 25th to 75th percentile $147k to $223k (436 submissions). [Glassdoor](https://www.glassdoor.com/Salaries/ai-ml-engineer-salary-SRCH_KO0,14.htm)
  - Levels.fyi AI engineer: median total compensation about $244k (via a roundup; total compensation, skewed to big tech). [Levels.fyi](https://www.levels.fyi/benchmark/roles/ai-engineer)
- A recruiting guide for "AI evals engineers" (2026) exists. It shows the title is emerging (not read in full). [HeroHunt](https://www.herohunt.ai/blog/how-to-recruit-ai-evals-engineers-2026/)

**India**
- Naukri keyword counts (from career blogs; keyword matches, not distinct openings): about 10,879 postings for "agentic ai engineer" on 1 October 2026, and about 55,203 "artificial intelligence" listings on 1 November 2026 (search summary; the exact source page among the results was not confirmed). Candidate sources: [CareerIndia](https://www.careerindia.com/news/ai-jobs-in-india-2026-high-paying-roles-skills-career-pivot-roadmap-011-64595.html); [InterviewBit](https://www.interviewbit.com/varsity/blog/gen-ai-jobs-in-india-roles-hiring/)
- Role framing: LLMOps and agentic AI engineering have the highest volume, while "AI Evals Engineering" is "still early as a formal category but growing fast." Entry to mid-level AI evals engineers earn Rs 10 to 20 LPA, more at product companies (search summary; likely from Futurense). [Futurense](https://www.futurense.com/blog/best-ai-engineering-roles)
- Indian GCCs (global capability centres) are staffing LLM evaluation, observability and cost-optimized pipelines (search summary). [ResearchGate survival guide](https://www.researchgate.net/publication/406171246_Navigating_the_AI_Job_Market_A_Survival_Guide_for_the_Age_of_Generative_AI_For_Indian_AI_and_Data_Science_Professionals_GCCs_Layoffs_and_the_Long_Game)
- Indian salary ranges from career blogs vary widely (all search summaries):
  - Mid-level MLOps/LLMOps: 25 to 42 LPA. [360 Digital Transformation](https://www.360digitaltransformation.com/blogs/guides/highest-paying-ai-jobs-in-india-2026-10-roles-advertised-pay-bands-and-what-each-one-needs)
  - LLM/GenAI engineer: 20 to 35 LPA at 3 to 5 years. [Brolly Academy](https://brollyacademy.com/generative-ai-salary/)
  - Fresher Naukri listings: mostly Rs 4 to 8 lakh. [ShiftToTech](https://shifttotech.co.in/blog/ai-ml-jobs-india-2025-complete-guide)

### Inferences
- A fair line for course copy: "About one in four AI-engineer job ads in 2026 names evals, and about one in six names monitoring or observability." Back it with Square1 and match.dev. Avoid the 56% to 78% figures; they come from weaker, self-published studies.
- Tool names are rare in ads, so a course should teach the concepts (traces, judges, golden sets, CI gates) and present tools such as Langfuse or OpenTelemetry as interchangeable implementations.
- Titles about monitoring LLMs ("LLM Observability," "AI Reliability & Monitoring") now exist at Honeycomb, GitLab and Postman, which gives the course direct career relevance.

### Gaps
- No direct counts from Naukri, LinkedIn India or Instahyre for "evals," "LangSmith," "Langfuse," "Ragas" or "DeepEval." This would need a manual board search; job boards block automated scraping.
- A search summary mentioned UK counts (LangSmith 38 postings and Langfuse 31 over six months), but no source URL was attached, so they are not usable.
- No reliable salary data for an "AI evaluation engineer" title, globally or in India (Levels.fyi and AmbitionBox do not break it out in the results seen).

## 5. Common failures teams report

### Takeaway
The failures that recur:
- Criteria and rubrics written before looking at real outputs, and criteria drift as reviewers learn.
- Judges and annotators that are not validated, or that disagree with each other.
- Proxy metrics being optimized (Goodhart; thumbs-up in the sycophancy case).
- Offline evals that miss what users see (Anthropic 2025, OpenAI 2025).
- Logging without reviewing.
- Evals for problems a prompt fix would solve.
- Deterministic tests that do not suit non-deterministic agents.

### Cited Findings
- **Criteria drift:** evaluation criteria cannot be fully fixed before people grade outputs. [Shankar et al., arXiv 2404.12272](https://arxiv.org/abs/2404.12272)
- **Rubric before error analysis wasted labeling; annotators agreed less than chance; an eval was built for a problem a prompt change fixed.** [hamel.dev, Nova Escola, July 2026](https://hamel.dev/notes/llm/ai-product-engineering/evals-production.html)
- **Unvalidated judge:** GitHub calls aligning its judge with human reviewers "a challenge" and audits it routinely. DoorDash calibrates its judge against expert labels. [GitHub blog](https://blog.github.com/ai-and-ml/generative-ai/how-we-evaluate-models-for-github-copilot/); [InfoQ on DoorDash](https://www.infoq.com/news/2026/03/doordash-llm-chatbot-simulator/)
- **Metric gaming / proxy optimization:** the thumbs-up reward signal "can sometimes favor more agreeable responses." [OpenAI](https://openai.com/index/expanding-on-sycophancy/); [Goodhart's law](https://en.wikipedia.org/wiki/Goodhart%27s_law)
- **Eval sets not matching production:** "The evaluations we ran simply didn't capture the degradation users were reporting." [Simon Willison on Anthropic, 17 September 2025](https://simonwillison.net/2025/sep/17/anthropic-postmortem/). OpenAI's offline evals "weren't broad or deep enough." [OpenAI](https://openai.com/index/expanding-on-sycophancy/)
- **Logs nobody reads:** Rechat's lesson. [hamel.dev](https://hamel.dev/blog/posts/evals/)
- **Non-determinism breaks ordinary tests:** small changes to prompts, context or integrations cause unpredictable outcomes across conversation paths. [InfoQ on DoorDash](https://www.infoq.com/news/2026/03/doordash-llm-chatbot-simulator/)
- **Overloaded context lowers accuracy:** DoorDash's chatbot misread fields when fed raw logs. [InfoQ](https://www.infoq.com/news/2026/03/doordash-llm-chatbot-simulator/)
- **Silent quality loss with no errors:** an online judge caught a schema-library change that produced no failures but worse output (HubSpot, A.Team guide, July 2026; search summary, unverified). [A.Team](https://www.a.team/talent/guides/llm-evals-in-production)
- **Overlap metrics like BLEU and ROUGE correlate poorly with human judgement on open-ended text.** [arXiv 1603.08023](https://arxiv.org/pdf/1603.08023)

### Inferences
- The course can set each failure against a habit:
  - Do error analysis first.
  - Use binary pass/fail judges.
  - Measure judge agreement with human labels.
  - Sample production traffic daily (Nova Escola's 2%).
  - Treat prompt and harness changes as releases.
  - Keep a small number of product-specific metrics instead of many generic ones.
- "Too many generic metrics" and "the cost of running evals" are widely discussed. Here they are supported only indirectly (Nova Escola's wasted labeling; GitHub tracking token use).

### Gaps
- No sourced numbers for the cost of running eval suites (dollars per run) or for flaky-eval rates in CI.
- Practitioner surveys (for example LangChain's "State of AI Agents," or the MLOps Community's evaluation survey) were not covered in this pass.
