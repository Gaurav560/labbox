# Existing courses on evals and observability for LLM apps and AI agents (as of 4 December 2026)

Scope: the competition for a planned hands-on LabBox course "Evals and observability" (Python, real Linux lab machines in the browser). Figures come from course pages and search snippets fetched on 4 December 2026. Where sources disagree, both figures are given.

## 1. Maven "AI Evals For Engineers & PMs" (Hamel Husain and Shreya Shankar) and their free material

### Takeaway
This is the market leader and the price anchor. It is a live cohort course priced at $4,500, rated 4.7 from about 1,169 reviews, with 4,500 to 5,000+ students over roughly 15 months. It has grown from 4 weeks to 8 weeks with agents, CI/CD, safety and cost. Homework needs code, but the core lectures do not, and the course claims to be tool-agnostic. A large free ecosystem (FAQ, email course, O'Reilly book in early release) feeds the funnel.

### Cited Findings
**Current offering (Maven page, fetched 4 Dec 2026)**
- Price $4,500 USD. Next cohort runs 30 Jan to 27 Mar 2027: 8 weeks at 3 to 5 h/week, plus 1 to 2 h/week of optional homework. — [Maven](https://maven.com/parlance-labs/evals)
- Format: 15 live sessions (recorded), 10 lessons, 10+ hours of office hours, private Discord, and lifetime access to recordings and future cohorts. Also 6 homework assignments with solutions and walkthroughs, a 200+ page course reader, a certificate and the Maven Guarantee. — [Maven](https://maven.com/parlance-labs/evals)
- Syllabus, 2027 cohort:
  - L1: Building Agents You Can Evaluate
  - L2: Building Agents, Synthetic Data & Scenarios
  - L3: Error Analysis, Finding Failures
  - L4: Error Analysis, Measuring with Evaluators
  - L5: CI/CD for Agents
  - L6: Safety & Adversarial Evaluation
  - L7: Improving Agents: Accuracy & Joint Optimization
  - Bonus: Evaluating Agent Traces with Quail (optional)
  - L8: Improving Agents: Cost

  The page calls the course tool-agnostic and names Quail only in the bonus session. — [Maven](https://maven.com/parlance-labs/evals)
- Rated 4.7 from 1,169 reviews. The FAQ says the course was "field-tested with over 4,500 students over 15 months", and elsewhere the page says "over 5k". — [Maven](https://maven.com/parlance-labs/evals)
- Instructors: Hamel Husain has 25+ years in ML, and the page lists him both as "Applied Evals @ OpenAI" and as an independent consultant. Shreya Shankar has a UC Berkeley PhD and joins Carnegie Mellon as an Assistant Professor in 2027. — [Maven](https://maven.com/parlance-labs/evals)
- Endorsements on the page come from Simon Willison ("exactly the tutorial I was needing"), Harrison Chase (LangChain CEO), Eugene Yan, Charles Frye (Modal), Bryan Bischof (Hex) and George Siemens. — [Maven](https://maven.com/parlance-labs/evals)

**Price and size history (demand signals)**
- A review dated 5 Oct 2026 gives the price as $4,200 and the rating as 4.7 from 960 reviews, with "5,000+ engineers and PMs" from OpenAI, Google, Meta, Amazon and Microsoft. It mentions no criticism. — [AGI Hunt review](https://agihunt.info/en/p/1a10c67baa4eed2491ef6febeca)
- Peter Yang (an affiliate-style promotion) cites "a 4.7-star rating across 900 reviews ... almost unheard of on Maven". — [X, Peter Yang](https://x.com/petergyang/status/2091900134531731543)
- Shreya Shankar: "We have done 2 cohorts and ~800 people have meaningfully engaged with the AI evals course". — [X, Shreya Shankar](https://x.com/sh_reya/status/1957139727322411291)
- A student post from Aug 2025 adds detail on the earlier format:
  - His cohort had 500+ attendees, and the June 2025 cohort had about 700.
  - The course then ran 4 weeks, with 8 one-hour lessons, 7 office hours and 15 guest lectures.
  - Lectures were on Zoom, with Q&A on Discord.
  - Homework needs coding, but the core lectures do not.
  - It came with a 150-page draft reader.
  - The next cohort's full price was $3,000, and he paid $1,700 after a discount.

  — [Learning Journey AI (Nicholas Wagner)](https://alearningjourney.substack.com/p/what-i-learned-from-ai-evals-for)
- Implied trend: the price rose from $3,000 (late 2025) to $4,200 (Oct 2026) to $4,500 (2027 cohort), and the format grew from 4 weeks to 8. — combining [Learning Journey AI](https://alearningjourney.substack.com/p/what-i-learned-from-ai-evals-for), [AGI Hunt](https://agihunt.info/en/p/1a10c67baa4eed2491ef6febeca) and [Maven](https://maven.com/parlance-labs/evals)
- Discount promo codes circulate widely (for example `hugo-2026`, `FAST25`, `oai-evals`), which points to a heavy affiliate and partner funnel. — [Maven promo link](https://maven.com/parlance-labs/evals?promoCode=hugo-2026), [Maven promo link](https://maven.com/parlance-labs/evals?promoCode=oai-evals)

**What students praise and complain about**
- Praise:
  - The "three gulfs" framing (comprehension, specification, generalization).
  - Error analysis by open coding traces, then axial coding them into a failure taxonomy (about 100 samples reveal a lot).
  - Validating LLM judges on train/dev/test splits, and Cohen's kappa instead of raw agreement.
  - Custom annotation interfaces, including one built in under an hour with Claude Code.
  - The guest lectures.

  — [Learning Journey AI](https://alearningjourney.substack.com/p/what-i-learned-from-ai-evals-for)
- Complaints:
  - Constant context switching between Zoom and Discord.
  - Error analysis needs a lot of subject-matter expert or PM time ("students complained").
  - The price is high next to pre-recorded courses, though in line with other live courses.

  — [Learning Journey AI](https://alearningjourney.substack.com/p/what-i-learned-from-ai-evals-for)
- The testimonial wall calls it "100% worth the investment" (curated by the sellers). — [testimonial.to](https://testimonial.to/ai-evals-course/all)

**Free material**
- Free items listed on the Maven page:
  - A recording, "Stop Letting Your LLM 'Find the Issues' In Your Data".
  - AI Eval Flashcards.
  - "Evals Skills For Claude".
  - The FAQ.
  - Free preview lessons.

  — [Maven](https://maven.com/parlance-labs/evals)
- The FAQ, "AI Evals: Everything You Need to Know", is also available as a PDF co-written with Shankar. It starts from analysing traces to find real failure modes. — [hamel.dev FAQ](https://hamel.dev/blog/posts/evals-faq/), [PDF](https://hamel.dev/blog/posts/evals-faq/evals-faq.pdf), [Simon Willison, 3 Jul 2025](https://simonwillison.net/2025/Jul/3/faqs-about-ai-evals/)
- "Your AI Product Needs Evals" (29 Mar 2024) presents levels of evals starting from unit tests, and says the pass rate is a product decision. — [hamel.dev](https://hamel.dev/blog/posts/evals/), [Simon Willison](https://simonwillison.net/2024/Mar/31/your-ai-product-needs-evals/)
- A free 17-part email course. — [ai.hamel.dev](https://ai.hamel.dev/eval-course) (description via [search snippet](https://www.educative.io/courses/llm-evaluation))
- Book: *Evals for AI Engineers* by Shankar and Husain (O'Reilly, ISBN 9798341660717, about 240 pages, Oct 2026). The ToC is marked "Not Yet Final", with chapters 1 to 5 available, so it is in early release. Topics: error analysis, test sets, code checks, LLM judges and production regression monitoring. — [O'Reilly](https://www.oreilly.com/library/view/evals-for-ai/9798341660717/)
- A Claude Code workflow write-up (Peter Yang with Shreya and Hamel). — [Creator Economy](https://creatoreconomy.so/p/how-to-build-better-ai-evals-with-claude-code-shreya-hamel)

### Inferences
- At $4,500 with 1,000+ reviews and 5k students, the course proves there is willingness to pay. It is live and episodic (one cohort at a time, Zoom plus Discord), and its hands-on part is homework the learner runs on their own machine.
- The 2027 syllabus moves toward agents, CI/CD, safety and cost. Any new course will be compared against this sequence: build agent, then error analysis, then evaluators, then CI, then safety, then improvement.
- Their teaching framework (open and axial coding, judge validation with TPR/TNR/kappa) is becoming the shared vocabulary of the field, and DeepLearning.AI's Arize course teaches the same ideas (see section 2).

### Gaps
- I found no Reddit threads with independent criticism. Most praise comes from promotional or affiliate sources.
- I could not confirm the exact current cohort size or the completion rates.
- The current homework environment is unknown (it is presumably the learner's own laptop and notebooks).

## 2. DeepLearning.AI evaluation courses (partners and tools)

### Takeaway
DeepLearning.AI has the broadest free evals catalogue, mostly built with Arize. The "15-hour course" is **Evaluating and Improving Agentic Applications** (Arize, Laurie Voss, 15 h 7 m, updated 11 Nov 2026), the most complete free or low-cost competitor. All of them are video plus hosted notebooks. Certificates and graded work need Pro at $25 to $30 a month.

### Cited Findings
- **Evaluating and Improving Agentic Applications**
  - Partner Arize AI. Instructor Laurie Voss (Head of DevRel at Arize, co-founder of npm).
  - Intermediate, 15 h 7 m, with 28 video lessons, 6 code examples and 10 graded assignments (Pro).
  - Updated 11 Nov 2026.
  - Tools: Arize Phoenix and open-source tracing, Python and pandas.
  - Modules:
    1. Foundations of evals and tracing with Phoenix.
    2. Observing and benchmarking agents: requirements, labeling failures, a test set, the Northwind benchmark lab.
    3. Building evaluators you can trust: code evaluators, LLM judges, rubrics, validating judges with precision, recall and Cohen's kappa.
    4. Evaluating agent actions and outcomes: tool calls, trajectories, multi-turn conversations.
    5. Improving agentic applications: comparing versions, regressions, turning production failures into regression tests.
  - The page shows no enrolment or rating.

  — [DeepLearning.AI](https://www.deeplearning.ai/courses/evaluating-and-improving-agentic-applications)
- **Pro pricing:** $25/mo billed annually or $30/mo billed monthly. — [DeepLearning.AI](https://www.deeplearning.ai/courses/evaluating-and-improving-agentic-applications)
- **Evaluating AI Agents**
  - Partner Arize AI. Instructors John Gilhuly and Aman Khan.
  - Beginner, 2 h 41 m, with 15 videos, 6 code examples and 1 graded assignment (Pro).
  - Last updated 4 Nov 2026.
  - Topics: tracing, router and skill evals, code and LLM-as-judge evaluators, human annotation, convergence scoring, trajectory evals, structured experiments and production monitoring.
  - Access is "free for a limited time during the learning platform beta".

  — [DeepLearning.AI](https://www.deeplearning.ai/short-courses/evaluating-ai-agents/)
- An earlier listing gives this course as 2 h 16 m. — [DeepLearning.AI search listing](https://deeplearning.ai/short-courses/evaluating-ai-agents)
- **Agentic AI** (Andrew Ng)
  - Intermediate, 9 h 55 m, updated 30 Oct 2026.
  - Module 4 ("Practical tips") has 15 min on evals, about 14 min on error analysis, component-level evals and an ungraded lab on adding a component-level eval.

  — [DeepLearning.AI](https://www.deeplearning.ai/courses/agentic-ai)
- **Evaluating and Debugging Generative AI** (Weights & Biases, Carey Phelps)
  - About 1 h (one listing says 50 minutes).
  - W&B experiment tracking, artifacts and LLM tracing, plus diffusion-model content. The page was updated 14 May 2026 but the course is older (2023).

  — [CourseFacts](https://www.coursefacts.com/guides/best-ai-evaluation-courses-2026), [DeepLearning.AI](https://www.deeplearning.ai/courses/evaluating-debugging-generative-ai), [W&B announcement](https://wandb.ai/wandb/wb-announcements/reports/Announcing-our-Brand-New-Generative-AI-Course-with-Andrew-Ng-and-DeepLearning-AI--Vmlldzo1MDI3NTk5)
- **Building and Evaluating Advanced RAG**
  - Jerry Liu (LlamaIndex) and Anupam Datta (TruEra/TruLens), 2 h 5 m.
  - The guide's top pick for RAG evals. It is an older course.

  — [CourseFacts](https://www.coursefacts.com/guides/best-ai-evaluation-courses-2026)
- CourseFacts notes that none of these DeepLearning.AI courses promise instructor review of a project, and that certificates only show completion. — [CourseFacts](https://www.coursefacts.com/guides/best-ai-evaluation-courses-2026)

### Inferences
- The 15-hour Arize course matches most of the Maven syllabus (traces, labeling failures, judge validation, trajectories, regression tests) at a tiny fraction of the price. It is the main low-cost rival, and it teaches through one vendor's tool (Phoenix).
- The DeepLearning.AI format is short videos plus Jupyter notebooks in their hosted environment. There is no persistent Linux machine, no CI pipeline and no running service to observe.

### Gaps
- No enrolment counts or ratings are published on DeepLearning.AI course pages.
- I could not confirm the exact original launch date of Evaluating and Improving Agentic Applications (only "updated 11 Nov 2026").

## 3. Vendor academies and official guides (LangChain, Arize, Langfuse, W&B, Braintrust, OpenAI, Anthropic, Google, Databricks, Hugging Face, Evidently)

### Takeaway
Every observability vendor now runs a free academy. Each teaches its own platform (LangSmith, Phoenix/AX, Langfuse, Weave, Braintrust, MLflow/Databricks, Vertex). They are short, from 30 minutes to a few hours, and mostly product onboarding. Only Hugging Face (Langfuse or any OpenTelemetry backend) and Anthropic (promptfoo) lean on open source.

### Cited Findings
**LangChain Academy (all free)**
- Course content is "always free". No LangSmith account is needed, though some courses have optional LangSmith exercises. — [LangChain Academy](https://academy.langchain.com/)
- The catalogue includes:
  - Quickstart: LangSmith Essentials.
  - Autonomous Agent Improvement with LangSmith Engine (production traces, experiments, monitoring).
  - Building and Deploying Managed Agents ("evals that catch problems early").
  - Introduction to Deep Agents.
  - Introduction to LangChain (Python), with LangSmith observability.

  — [LangChain Academy courses](https://academy.langchain.com/courses)
- Foundation courses "Monitoring Production Agents" and "Building Reliable Agents" are also listed. — [LangChain Academy foundation](https://academy.langchain.com/collections/foundation)
- LangSmith Essentials:
  - About 30 min of video in 22 lessons plus 3 capstone exercises.
  - Sections: Intro, Getting Started, Tracing, Online Evaluation & Insights, Offline Evaluation, Prompt Engineering, Deployment.
  - It was reorganized after a Feb 2026 version.

  — [course page](https://academy.langchain.com/courses/quickstart-langsmith-essentials), [Beri.net](https://www.beri.net/learning/langchain-academy-langsmith-essentials)
- The older Introduction to LangSmith is free, with 43 lessons on datasets, evaluators, online evaluation, automations, monitoring and dashboards. — [LangChain Academy](https://academy.langchain.com/courses/intro-to-langsmith), [preview](https://academy.langchain.com/pages/intro-to-langsmith-preview)
- LangSmith Engine, the product the course teaches, turns traces into an improvement loop: it surfaces recurring issues, diagnoses root causes and guides fixes. It is in public beta. — [LangChain docs](https://docs.langchain.com/langsmith/engine-overview), [LangChain blog](https://www.langchain.com/blog/introducing-langsmith-engine)

**Arize**
- Arize University offers a free certificate course on agent evals, Arize Academy offers certifications in AI observability, LLM evaluation and agents, and there is a free one-hour LLM-evaluation course with a quiz taught by Laurie Voss using Phoenix. — [Arize courses page](https://arize.com/ai-courses-and-certifications/), [Arize community](https://community.arize.com/x/arize-news/psdmedbi929n/free-one-hour-course-on-llm-evaluation-fundamental), [AI agent certification announcement](https://community.arize.com/x/arize-news/msg_zNyjmIFltaf0/arize-launches-ai-agent-certification-course-for-e)
- Phoenix is open source, and Phoenix Cloud is free. — [DataCamp webinar](https://www.datacamp.com/webinars/evals-for-agents-with-arize)

**Langfuse**
- The Langfuse Academy launched 14 May 2026. It is a free, open explainer of the lifecycle (tracing, monitoring, datasets, experiments, evaluation) rather than a graded course. Hands-on work lives in the docs cookbooks. — [Langfuse changelog](https://langfuse.com/changelog/2026-05-14-langfuse-academy), [Langfuse Academy](https://langfuse.com/academy), [Langfuse guides](https://langfuse.com/guides)
- A DeepLearning.AI forum thread notes there is no Langfuse course. — [DeepLearning.AI community](https://community.deeplearning.ai/t/no-langfuse-course/877331)

**Weights & Biases**
- "Weights & Biases 101: Weave" is free, 1 h: log, debug and evaluate LLM workflows. — [W&B](https://wandb.ai/site/courses/weave/)
- "LLM apps: Evaluation" is free, 2 h: programmatic checks plus LLM judges, alignment, automatic evaluators, logging to Weave. Instructors come from W&B, Google and All Hands AI. — [W&B](https://wandb.ai/site/courses/evals/)

**Braintrust**
- "Foundations: Evals" is free and self-paced, about 1 h: 14 modules (Learn, Build, Refine) around a customer support chatbot. — [Braintrust](https://braintrust.dev/foundations)
- Live "Evals foundations" workshops (for example 13 Aug and 9 Sep 2026), with recordings on demand. — [Braintrust workshops](https://www.braintrust.dev/workshops), [9 Sep 2026](https://www.braintrust.dev/workshops/2026-09-09-evals-foundations)
- A free 30-minute Maven lightning lesson, "Production Grade AI Evals" (Mengying Li, Head of Data, 5 Nov 2025), had 579 students. — [Maven](https://maven.com/p/c3bf98/production-grade-ai-evals-by-braintrust-dev)

**OpenAI**
- The graders guide covers string check, text similarity, score model and Python graders. The docs carry a notice that OpenAI is deprecating graders in the evals and fine-tuning workflows. — [OpenAI graders](https://developers.openai.com/api/docs/guides/graders)
- Cookbook "Eval-Driven System Design: From Prototype to Production" (receipt inspection). — [OpenAI cookbook](https://developers.openai.com/cookbook/examples/partners/eval_driven_system_design/receipt_inspection)
- The older "Getting Started with OpenAI Evals" (Mar 2024) points to the hosted Evals API. — [OpenAI cookbook](https://cookbook.openai.com/examples/evaluation/getting_started_with_openai_evals)
- A resources hub. — [OpenAI evals resources](https://developers.openai.com/resources/evals)

**Anthropic**
- The GitHub "anthropics/courses" repo has 5 courses. Course 4, "Prompt evaluations", has 9 notebook lessons with the Anthropic API, and later lessons use promptfoo. — [GitHub](https://github.com/anthropics/courses), [DeepWiki](https://deepwiki.com/anthropics/courses/4-prompt-evaluations)
- The Skilljar "Claude with Amazon Bedrock" course has a prompt-evaluation module (model-based grading, code-based grading, an exercise). Registration is required. — [Anthropic Academy](https://anthropic.skilljar.com/claude-in-amazon-bedrock/276731)

**Google**
- Codelab "From vibe checks to data-driven Agent Evaluation": an ADK multi-agent system evaluated with the Vertex AI Gen AI Evaluation Service against a deployed revision, inside CI/CD. — [Google Codelabs](https://codelabs.developers.google.com/codelabs/production-ready-ai-roadshow/2-evaluating-multi-agent-systems/evaluating-multi-agent-systems?hl=en)
- Kaggle and Google "5-Day AI Agents Intensive" (live in Nov 2025, now self-paced): 1.5 million+ learners. Its Day 4 on agent quality covered logs, traces, metrics, LLM-as-judge, human-in-the-loop and a "quality flywheel". — [Google blog](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap/), [Towards AI write-up](https://pub.towardsai.net/what-i-learned-from-googles-5-day-ai-agents-intensive-course-day-4-quality-evaluation-a5f4a80a1abf)
- MLflow ships ADK evaluators (ToolTrajectory, ResponseMatch, Safety, Hallucination...) as scorers. — [MLflow blog](https://mlflow.org/blog/mlflow-google-adk-evaluators/)

**Databricks**
- "Agent Evaluation on Databricks" (instructor-led and self-paced): offline evals on curated datasets, online monitoring, and MLflow traces stored in Unity Catalog. Prerequisite: basic MLflow. — [Databricks training](https://www.databricks.com/training/catalog/agent-evaluation-on-databricks-2668), [variant 5059](https://www.databricks.com/training/catalog/agent-evaluation-on-databricks-5059)

**Hugging Face**
- Agents Course bonus unit "AI Agent Observability & Evaluation": a notebook using Langfuse (or any OpenTelemetry-compatible backend) with smolagents, online evaluation (user feedback, LLM-as-judge) and offline evaluation on GSM8K. — [HF Agents Course](https://huggingface.co/learn/agents-course/bonus-unit2/introduction), [notebook](https://huggingface.co/agents-course/notebooks/blob/f0c0b63f9a5bd746e60deda04156bffd481ecd19/bonus-unit2/monitoring-and-evaluating-agents.ipynb), [Langfuse blog](https://langfuse.com/blog/2025-03-13-use-hugging-face-together-with-langfuse)

**Evidently AI**
- A free 7-day email course, "LLM evaluations for AI product teams" (Elena Samuylova): 10+ videos, no code, 1,000+ sign-ups.
- A follow-up code-based course, "LLM evaluation for AI builders: applied course", started 12 May 2025.

— [Evidently](https://evidentlyai.com/llm-evaluations-course)

### Inferences
- Vendor academies are free, short and lock learners into one platform. They are onboarding funnels, and none of them teaches judging the judge or wiring evals into CI across tools in depth. Exceptions: Google's codelab covers CI/CD, and DeepLearning.AI with Arize covers judge validation.
- A vendor-neutral course built on open-source tools (OpenTelemetry, Phoenix or Langfuse self-hosted, promptfoo, pytest, DeepEval or Inspect) has no direct official equivalent.

### Gaps
- I could not open the LangSmith Engine course page itself for its length or lesson count.
- I found no Anthropic course specific to 2026, and no OpenAI course (only docs and cookbooks).
- I could not confirm whether the Arize certification is free.
- I did not locate the Hugging Face "Evaluation Guidebook" (Clémentine Fourrier).

## 4. General platforms (Coursera, Udemy, Pluralsight, O'Reilly, DataCamp, Educative, others)

### Takeaway
The general platforms carry many small, often generic, video-first evals and LLMOps courses with modest demand. The demand signals sit with Maven, DeepLearning.AI and Kaggle. Udemy has the most entries, but its ratings come from small samples and some counts conflict. Higher-priced live cohorts are copying the Maven model (ByteByteGo at $2,999).

### Cited Findings
**Udemy** (counts vary between snapshots)
- "Evaluation for LLM Applications": 4.4 from 1,492 ratings on one snapshot, 4.5 from 2,206 on a topic page, but only 435 students and 116 ratings (updated 9/2025) on a reseller mirror. Covers OpenTelemetry, Prometheus and Grafana observability. — [search summary of Udemy](https://www.udemy.com/course/evaluation-for-llm-applications/), [ctgoodjobs mirror](https://www2.ctgoodjobs.hk/Learning/1442278893/udemy/evaluation-for-llm-applications)
- "LLM AI Agent Evaluations and Observability with Galileo AI" (Henry Habib): 4.5 from 75 ratings, also on Coursera. — [Udemy](https://www.udemy.com/course/ai-agent-evals/), [Class Central](https://www.classcentral.com/course/udemy-ai-agent-evals-535510), [Coursera](https://www.coursera.org/learn/galileo-ai-llm-agent-evaluations-observability)
- "Mastering LLM Evaluation: Build Reliable Scalable AI Systems" (School of AI, Vivian Aranha): 4.1 from 61 ratings and 13,023 students (inflated by free coupons). The Coursera version covers tracing and CI/CD eval gates. — [Udemy](https://www.udemy.com/course/mastering-llm-evaluation-build-reliable-scalable-ai-systems/), [Coursera](https://www.coursera.org/learn/llm-evaluation-reliable-scalable-ai)
- "AI Security Bootcamp: Guardrails, LLM Gateways, Observability": 4.5 from 465 ratings. Tools: LangSmith, Pydantic Logfire, DeepEval. — [Udemy](https://www.udemy.com/course/ai-security-bootcamp-guardrailsllm-gatewaysobservability/)
- "LangFuse: LLM Observability, Tracing, Evaluation, Monitoring": 3.0 from 6 ratings, 9 h 48 m. — [Udemy](https://www.udemy.com/course/langfuse-for-llmops/)
- Many more titles exist. — [Udemy: Production LLM Evaluation and Observability](https://www.udemy.com/course/production-llm-evaluation-and-observability/), [AI Evals: Test LLM apps, RAG and agents like an engineer](https://www.udemy.com/course/ai-evals-test-llm-apps-rag-and-agents-like-an-engineer/), [Mastering LLM app evaluation: RAGAS, LangSmith and AWS](https://www.udemy.com/course/mastering-llm-app-evaluation-ragas-langsmith-and-aws/), [AI testing: DeepEval, RAGAS, Ollama](https://www.udemy.com/de/course/ai-testing-deepeval-ragas-ollama), [LangSmith for AI agents: evaluate, secure and ship](https://www.udemy.com/course/langsmith-for-ai-agents-evaluate-secure-and-ship/)

**Coursera**
- "LLM Optimization & Evaluation" specialization (John Whitworth, LearningMate), "hands-on MLOps projects". — [Coursera](https://www.coursera.org/specializations/llm-optimization-evaluation)
- Packt "Essential Guide to LLMOps". — [Coursera](https://www.coursera.org/learn/packt-essential-guide-to-llmops)
- Also "Evaluating and Scaling LLMs" and "Building Reliable LLM Systems". — [Coursera](https://www.coursera.org/learn/evaluating-scaling-llms), [Coursera](https://www.coursera.org/learn/building-reliable-llm-systems1)
- I found no Google- or Duke-branded evals course.

**Pluralsight**
- "LLMOps: Evaluation, Observability, and Quality" (Yasir Khan), advanced, 1 h 58 m, updated 3 Apr 2026, no ratings. Covers regression and continuous evaluation pipelines, dashboards, drift detection and canary rollouts. — [Pluralsight](https://www.pluralsight.com/courses/llmops-evaluation-observability-quality)

**DataCamp**
- "LLM Application Evaluation with LangSmith" (Yusuf Saber, Muhammad Atef), intermediate, 2 h, 20 exercises in 4 chapters, published 4 Mar 2026, 4.5 from 195 reviews, subscription. Covers datasets, algorithmic, LLM-as-judge and multi-metric evaluators, and online conversation evaluation. Parts of the page are placeholders ("Add chapter description"). — [DataCamp](https://www.datacamp.com/courses/llm-application-evaluation-with-langsmith)
- A DataCamp webinar, "Evals for agents with Arize". — [DataCamp](https://www.datacamp.com/webinars/evals-for-agents-with-arize)

**Educative**
- "LLM Evaluation: Building Reliable AI Systems at Scale" (Dr. Khayyam Hashmi): 16 lessons in 5 modules, text-based with in-browser code, covering trace analysis and systematic error analysis. — [Educative](https://www.educative.io/courses/llm-evaluation)

**Design Gurus**
- "Grokking LLM Evals": self-paced, 21 h, 94 lessons, one-time payment. — [Design Gurus](https://www.designgurus.io/course/grokking-llm-evals)

**ByteByteGo**
- "AI Evals in Practice: For Engineers & PMs" (Manjeet Singh, Salesforce): $2,999, 6 weeks of live sessions, next cohort 13 Jan to 17 Feb 2027.
- Tools: LangSmith, DeepEval, Promptfoo, RAGAS, GitHub Actions CI/CD eval gates, plus about $10 to $20 of the learner's own API costs.
- Weeks: error analysis, judges validated against human labels, safety and red teaming, RAG evals, multi-agent trajectories, production CI/CD and drift.

— [ByteByteGo](https://live.bytebytego.com/courses/ai-evals)

**O'Reilly**
- Chip Huyen, *AI Engineering* (2024/2025): Chapter 3 "Evaluation Methodology" and Chapter 4 "Evaluate AI Systems". The evaluation chapters are widely called the "must-read" part. — [O'Reilly](https://www.oreilly.com/library/view/ai-engineering/9781098166298/), [Open Library](https://openlibrary.org/isbn/1098166302), [Mark Ferree review](https://markferree.substack.com/p/ai-engineering-book-review)
- Shankar and Husain, *Evals for AI Engineers* (early release, Oct 2026). — [O'Reilly](https://www.oreilly.com/library/view/evals-for-ai/9798341660717/)

**Frontend Masters, freeCodeCamp**
- I found no Frontend Masters evals course in searching.
- I did not search freeCodeCamp specifically.

**Conferences and YouTube**
- The AI Engineer World's Fair 2026 (29 Jun to 2 Jul, San Francisco) had a dedicated Evals track on Day 3 ("evaluation frameworks, benchmarks, and observability for production AI"). Talks included:
  - Meta: "Production Evals For Agentic AI Systems".
  - Braintrust: "Your Agent Evolved. Your Evals Didn't."
  - OpenAI: "Your Agent Didn't Fail".
  - An IBM deep dive.
  - W&B: an end-to-end agent eval pipeline.

  Talks are published on the AI Engineer YouTube channel. — [AI Engineer](https://www.ai.engineer/worldsfair/2026/llms.md), [Atomic Object recap](https://spin.atomicobject.com/ai-engineers-world-fair-26/), [Arcade diary](https://www.arcade.dev/blog/ai-engineer-worlds-fair-2026-running-diary/)
- The 2025 World's Fair had an "Evals workshop: mastering AI evaluation from playground to production". — [AI Engineer](https://www.ai.engineer/talks/9iN-cPnp7xg-evals-workshop-mastering-ai-evaluation)

### Inferences
- Pricing bands:
  - Free: vendor academies, DeepLearning.AI audit, Kaggle.
  - About $25 to $40/month: DeepLearning.AI Pro, DataCamp, Pluralsight, Educative subscriptions.
  - About $15 to $100: Udemy.
  - $2,999 to $4,500: live cohorts (ByteByteGo, Maven).
- A hands-on, self-paced product priced between the subscriptions and the cohorts has room.
- Most general-platform courses are tool tours (RAGAS, DeepEval, LangSmith, Galileo) and lack the error-analysis-first method that the leaders teach.

### Gaps
- Live Udemy pages returned 403, so the student counts are from snippets and mirrors and may be stale or inconsistent.
- I found no O'Reilly live-training titles on evals.

## 5. Hands-on with a real environment, or notebooks and video? Vendor tools or open source?

### Takeaway
No competitor found offers a persistent real Linux machine in the browser where the learner instruments a running service, collects traces, runs evals in CI and watches dashboards. The closest are notebooks (DeepLearning.AI, Hugging Face, Anthropic), in-browser code (Educative, DataCamp) and homework on the learner's own laptop (Maven, ByteByteGo).

### Cited Findings
- **DeepLearning.AI:** video plus "code examples" and graded assignments in their hosted notebook platform. — [DeepLearning.AI (15 h course)](https://www.deeplearning.ai/courses/evaluating-and-improving-agentic-applications), [Agentic AI](https://www.deeplearning.ai/courses/agentic-ai)
- **Maven:** live lectures need no code, and the homework needs code on the learner's own setup. — [Learning Journey AI](https://alearningjourney.substack.com/p/what-i-learned-from-ai-evals-for), [Maven](https://maven.com/parlance-labs/evals)
- **ByteByteGo:** the learner brings Python 3.10+, GitHub and their own API key ($10 to $20). — [ByteByteGo](https://live.bytebytego.com/courses/ai-evals)
- **Hugging Face and Anthropic:** Jupyter notebooks on GitHub or the Hub. — [HF notebook](https://huggingface.co/agents-course/notebooks/blob/f0c0b63f9a5bd746e60deda04156bffd481ecd19/bonus-unit2/monitoring-and-evaluating-agents.ipynb), [Anthropic courses](https://github.com/anthropics/courses)
- **Google codelab:** a real cloud deployment (Cloud Run, Vertex), but it needs the learner's own GCP project. — [Google Codelabs](https://codelabs.developers.google.com/codelabs/production-ready-ai-roadshow/2-evaluating-multi-agent-systems/evaluating-multi-agent-systems?hl=en)
- **Evidently's free course:** no code at all. — [Evidently](https://evidentlyai.com/llm-evaluations-course)
- **Vendor-locked courses:**
  - LangSmith: [LangChain Academy](https://academy.langchain.com/courses), [DataCamp](https://www.datacamp.com/courses/llm-application-evaluation-with-langsmith)
  - Phoenix/Arize: [DeepLearning.AI](https://www.deeplearning.ai/courses/evaluating-and-improving-agentic-applications)
  - Weave: [W&B](https://wandb.ai/site/courses/evals/)
  - Braintrust: [Braintrust](https://braintrust.dev/foundations)
  - Galileo: [Udemy](https://www.udemy.com/course/ai-agent-evals/)
  - Databricks/MLflow: [Databricks](https://www.databricks.com/training/catalog/agent-evaluation-on-databricks-2668)
  - Vertex: [Google](https://codelabs.developers.google.com/codelabs/production-ready-ai-roadshow/2-evaluating-multi-agent-systems/evaluating-multi-agent-systems?hl=en)
- **Open-source-leaning courses:**
  - Phoenix is open source. — [DataCamp webinar](https://www.datacamp.com/webinars/evals-for-agents-with-arize)
  - The Hugging Face unit allows any OpenTelemetry backend. — [HF](https://huggingface.co/agents-course/notebooks/blob/f0c0b63f9a5bd746e60deda04156bffd481ecd19/bonus-unit2/monitoring-and-evaluating-agents.ipynb)
  - Anthropic uses promptfoo. — [DeepWiki](https://deepwiki.com/anthropics/courses/4-prompt-evaluations)
  - A Udemy course uses OpenTelemetry, Prometheus and Grafana. — [Udemy](https://www.udemy.com/course/evaluation-for-llm-applications/)
  - Maven claims to be tool-agnostic. — [Maven](https://maven.com/parlance-labs/evals)

### Inferences
- A "real machine" format would let the course do things notebooks cannot:
  - Run an agent as a long-lived service.
  - Self-host an OpenTelemetry collector and a trace UI (Phoenix or Langfuse).
  - Run pytest or promptfoo gates in a local CI (git hooks or a runner).
  - Inject regressions and catch them.

  Nothing in this catalogue does all of that in one place.

### Gaps
- I did not verify whether Educative's or DataCamp's in-browser environments can run services or only snippets. Educative's is likely a code widget.

## 6. Gaps learners name (what is missing)

### Takeaway
The recurring gaps are:
- Validating the judge (most material says "use LLM-as-judge" without measuring it).
- Getting realistic, uncontaminated data.
- The heavy human-labeling time error analysis needs.
- Wiring evals into CI and production monitoring end to end.

The leaders (Maven 2027, DeepLearning.AI with Arize, ByteByteGo) now add judge validation and CI, but they do it in video, live or notebook form, not in a running system.

### Cited Findings
- On Hacker News, commenters say a judge model makes the same mistakes as the graded model, that "the hard part is building a high-quality, non-contaminated dataset", and that it is better to keep fewer evals tied closely to specific features. — [HN thread](https://news.ycombinator.com/item?id=44715163)
- An HN thread on noisy judges: "Even (very) noisy LLM evaluators are useful for improving AI agents". — [HN](https://news.ycombinator.com/item?id=48291016)
- People rarely ask how good the judge itself is. A pass rate from an unchecked judge is not a measurement, so validate it with TPR, TNR and kappa against human experts. — [systemdesign.academy lesson](https://www.systemdesign.academy/courses/ml-advanced/lessons/evals/validating-your-judge)
- "Most agent builders use LLM-as-a-judge but have trouble deciding whether the judge is good enough". — [Hamza Tahir, X](https://x.com/htahir111/status/2128178137141833900)
- Research digests: renaming a judging criterion shifted rankings, and judges missed 40.3% of reasoning-trace edits that changed the answer. — [wpnews digest](https://wpnews.pro/news/the-judge-missed-it-llm-as-judge-blind-spots-and-harness-effects-dominate-this-s)
- Maven students complained about the time error analysis takes from subject-matter experts and PMs, and about context switching between Zoom and Discord. — [Learning Journey AI](https://alearningjourney.substack.com/p/what-i-learned-from-ai-evals-for)
- No DeepLearning.AI eval course offers instructor review of a project, and certificates only show completion. — [CourseFacts](https://www.coursefacts.com/guides/best-ai-evaluation-courses-2026)
- The structure of some offerings is thin or placeholder: the DataCamp course page has unfinished descriptions, and the Pluralsight course names no tools and has no ratings. — [DataCamp](https://www.datacamp.com/courses/llm-application-evaluation-with-langsmith), [Pluralsight](https://www.pluralsight.com/courses/llmops-evaluation-observability-quality)
- OpenAI's hosted graders are being deprecated, so material built on them may go stale. — [OpenAI graders](https://developers.openai.com/api/docs/guides/graders)

### Inferences
- These points line up with the planned course's chance to stand out:
  1. Measure the judge (a confusion matrix against hand labels, kappa) as a graded task.
  2. Give learners a realistic trace corpus from a running app on their own machine, to cut the "no production data" problem.
  3. Make the CI gate real (a failing build on regression).
  4. Link observability to evals: traces become a dataset, then evaluators, then a CI gate, then online monitoring, all self-hosted and open source.
- Automatic checks on each task would also answer the "no instructor review" gap that CourseFacts names.

### Gaps
- I found no Reddit threads in searches that criticise specific eval courses. Independent negative reviews of the Maven course are absent from what I could find.
- I have no quantified survey of learner demand for observability linked to evals. The gaps above are inferred from practitioner commentary, not course reviews.
