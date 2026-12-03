# AI, LLM and agent courses on interactive and hands-on coding platforms (as of late November 2026)

Research date: 30 November 2026. Numbers are recorded exactly as found, with the source and the source's own date where it had one. Most third-party pages are affiliate reviews (Medium "javarevisited", scrimbaguide.tech, aicoursefinder) or platform self-marketing (DataCamp blog, Scrimba articles, KodeKloud blog); this is flagged where it matters.

## 1. Which AI/LLM/agent topics does each platform teach (titles, learner counts, ratings, launch dates)?

### Takeaway
Every major platform now covers the same core stack: the OpenAI (and increasingly Claude) API, prompt engineering, embeddings and a vector database, RAG (usually with LangChain), agents (tool calling, the agent loop, LangGraph or Google ADK), MCP, and "AI coding tools" (Claude Code, Cursor, Copilot). DataCamp has the deepest and best-measured catalogue (individual courses with 5K to 205K learners). MCP courses are new and small almost everywhere (DataCamp's MCP course: 5K learners; Codecademy's: 1,554). Evals, observability and production work are thin: usually one chapter or one course, not a track.

### Cited Findings

**DataCamp** (stats from DataCamp's own blog, published and verified 25 September 2026)
- Associate AI Engineer for Developers (track): 29 hours, 10 courses, 4.8 (29,664 reviews), most-taken course 174K learners. Topics: OpenAI API, Responses API, prompt engineering, embeddings, Pinecone, Hugging Face, LangChain, LLMOps, MCP. Leads to the "AI Engineer for Developers Associate" certification. — [DataCamp blog, Best AI Engineering Courses, 25 Sep 2026](https://www.datacamp.com/blog/best-ai-engineering-courses)
- Associate AI Engineer for Data Scientists (track): 40 hours, 13 courses, 4.8 (41,448), 303K learners on the most-taken course; scikit-learn, PyTorch, LLM basics, running Llama 3 locally, pytest, Git, MLOps, SHAP, LIME; no RAG or agents. — [DataCamp blog](https://www.datacamp.com/blog/best-ai-engineering-courses)
- AI Agent Fundamentals (track): 6 hours, 3 courses, 4.8 (46,794), 138K learners; no coding; ReAct, Thought-Action-Observation loop, multi-agent patterns, A2A protocol. Courses include Introduction to AI Agents and Building Scalable Agentic Systems. — [DataCamp blog](https://www.datacamp.com/blog/best-ai-engineering-courses); [track page](https://www.datacamp.com/tracks/ai-agent-fundamentals)
- AI for Software Engineering (track): 8 hours, 4 courses, 4.8 (4,223), 13K; GitHub Copilot, Windsurf, Replit vibe coding. GitHub Copilot Fundamentals (GH-300): 7 hours, 4 courses, 4.8 (30,570), 151K. MLOps Fundamentals: 14 hours, 4 courses, 45K. — [DataCamp blog](https://www.datacamp.com/blog/best-ai-engineering-courses)
- AI Engineering with LangChain (skill track; also called "Developing Applications with LangChain"): LLM app fundamentals, evaluation with LangSmith, RAG, tool use, agentic systems with LangGraph. — [track page](https://www.datacamp.com/tracks/ai-engineering-with-langchain); [DataCamp blog](https://www.datacamp.com/blog/best-ai-engineering-courses)
- Forward Deployed Engineer (track, new): 47 hours across 17 courses; LLM APIs, agents, FastAPI services, evaluation; page updated around late November 2026. — [DataCamp track page](https://www.datacamp.com/tracks/forward-deployed-engineer) (figures as summarised by search, not read in full)
- Individual courses (hours / rating (reviews) / learners / last updated):
  - Working with the OpenAI API: 3 h / 4.8 (9,508) / 174K (a footer widget on the same page says 205.7K) / Feb 2026
  - Prompt Engineering with the OpenAI API: 4 h / 4.8 (4,432) / 53K / Jul 2026
  - Developing AI Systems with the OpenAI API (function calling, production): 3 h / 4.8 (3,073) / 22K / Jul 2026
  - Introduction to Claude Models (Anthropic API): 3 h / 4.8 (981) / 14K / Jun 2026
  - Introduction to LLMs in Python (transformers, fine-tuning, LLM evaluation): 3 h / 4.8 (1,936) / 36K / Jun 2026
  - Introduction to Embeddings with the OpenAI API: 3 h / 4.8 (3,296) / 23K / Mar 2026
  - Building AI Applications with Pinecone: 3 h / 4.8 (2,266) / 11K / Jul 2026
  - Developing LLM Applications with LangChain: 3 h / 4.8 (4,907) / 50K / Jan 2026
  - Retrieval Augmented Generation (RAG) with LangChain (incl. Graph RAG): 3 h / 4.8 (2,083) / 20K / Sep 2026
  - Designing Agentic Systems with LangChain (LangGraph): 3 h / 4.8 (2,338) / 14K / Jul 2026
  - Introduction to Model Context Protocol (MCP): 3 h / 4.8 (607) / 5K / Jun 2026
  - Building AI Agents with Google ADK: 1 h / 4.8 (591) / 7K / Mar 2026
  - Working with Hugging Face: 2 h / not rated / 38K / Jul 2025
  - Fine-Tuning with Llama 3 (SFTTrainer): 2 h / 4.8 (414) / 4K / Mar 2026
  - Transformer Models with PyTorch: 2 h / 4.8 (961) / 9K / Jul 2026
  - LLMOps Concepts: 1 h / 4.8 (3,333) / 19K / May 2026
  - Deploying AI into Production with FastAPI: 4 h / 4.8 (457) / 5K / Nov 2025
  - Claude Code 101: 3 h / 4.8 (2,060) / 26K / Jul 2026 (free)
  - Claude Code in Action (rules, hooks, GitHub automation): 3 h / 4.9 (249) / 3K / Aug 2026 (free)
  — all from [DataCamp blog, 25 Sep 2026](https://www.datacamp.com/blog/best-ai-engineering-courses)
- There is also a separate "Working with the OpenAI Responses API" course on DataCamp. — [DataCamp campus page](https://campus.datacamp.com/ja/courses/working-with-the-openai-responses-api/getting-started-with-the-responses-api?ex=2)

**Codecademy** (AI subject catalogue, 164 results, fetched 30 Nov 2026; no ratings or learner counts on the catalogue page)
- Career paths: AI Engineer (30 hours, 16 units, 20 lessons, 9 projects, 19 quizzes, 8,028 learners enrolled, intermediate; PyTorch, transformers with Hugging Face, LoRA fine-tuning, OpenAI API, RAG, agents with tool calling, model evaluation; no LangChain, no MCP); Machine Learning/AI Engineer (50 hours, 7 courses); Data Scientist: NLP Specialist (100 hours). — [Codecademy AI Engineer path](https://www.codecademy.com/learn/paths/ai-engineer); [Codecademy AI catalogue](https://www.codecademy.com/catalog/subject/artificial-intelligence)
- Skill paths: Agentic AI Mastery (6 h, 28 courses, intermediate; architectures, tool use, multi-agent, governance); Learn LangChain (4 h, 3 courses); Build AI Agents with OpenAI and LangChain (6 h, 6 courses); Build AI-Powered Applications with Streamlit and RAG (7 h, 5 courses); Integrate and Evaluate LLMs with OpenAI and Hugging Face (4 h, 5 courses); LLM Metrics and Trade-Offs (10 h, 24 courses); LLMs in the Cloud (20 h, 37 courses); AI-Assisted Front-End Development (8 h); Build Chatbots with Python (29 h); Learn Python with AI (9 h); certification prep for AWS AIF-C01, AWS AIP-C01 Generative AI Developer Professional, Google Cloud Generative AI Leader, Oracle OCI AI Foundations, CompTIA DataAI. — [Codecademy AI catalogue](https://www.codecademy.com/catalog/subject/artificial-intelligence)
- Short courses: Intro to AI Agents (free, under 1 h); Learn How to Build AI Agents (4 h); Intro to AI Agents with Flowise (free); Intro to AI Agents with Letta (free); Intro to MCP Servers (free, under 1 h, installs MCP servers in Claude Desktop; 1,554 learners); Creating AI Applications using RAG (3 h); Intro to OpenAI API (free); OpenAI API Coding with Python (1 h) and with JavaScript (1 h); a free "Using OpenAI APIs" series (Python access, fine-tuning/Assistants/embeddings, image and audio, Playground). — [Codecademy AI catalogue](https://www.codecademy.com/catalog/subject/artificial-intelligence); [Intro to MCP Servers](https://www.codecademy.com/learn/intro-to-mcp-servers)
- AI coding tools (mostly free, about 1 h each): Intro to Vibe Coding; Intro to AI Coding with Cursor; Build and Deploy an App with Cursor (2 h); Windsurf, Bolt, Lovable, v0, GitHub Copilot intros; AI-Assisted Development with Claude Code (2 h); AI-Assisted Development with Codex CLI (3 h); Claude Analysis/Artifacts/Projects intros. — [Codecademy AI catalogue](https://www.codecademy.com/catalog/subject/artificial-intelligence)
- Live bootcamps: Build AI Solutions with Customers (8 weeks, LLMs, RAG, LangGraph, MCP, AI security, evaluation, deployment) and Building Agentic AI Applications for Beginners (12 weeks, a cohort started 21 March 2026). — [Codecademy bootcamp page](https://www.codecademy.com/bootcamps/build-ai-solutions-with-customers-satyajit-pattnaik/overview); [bootcamp landing](https://try.codecademy.com/agai-3/us)

**Scrimba** (JavaScript-first)
- AI Engineer Path: 9 modules, 163 scrims, headline 13.4 hours (Scrimba's own listing is commonly quoted at 11.4 hours, intermediate, Pro), "10,000+ students". Modules: Intro to AI Engineering 2.5 h (updated); Deployment 71 min (Node app on Render); Open-source Models 40 min (Hugging Face Inference, Transformers.js, Ollama); Embeddings and Vector Databases 95 min (Supabase vector, chunking; "PopChoice" project); Agents 2.8 h (re-recorded; hand-built tool-calling agent, news tool, search agent, GitHub health check); Context Engineering 58 min (recently added); Vercel AI SDK 113 min (customer-support agent); Model Context Protocol 43 min (recently added); Multimodality 62 min. No LangChain. — [scrimbaguide.tech path review, updated 20 Nov 2026](https://scrimbaguide.tech/docs/paths/ai-engineer-path/); hour discrepancy noted by [Scrimba guide](https://scrimbaguide.tech/blog/scrimba-ai-engineer-path-guide/) and [Scrimba course page](https://scrimba.com/ai-engineer-path-c02v)
- Standalone: Learn AI Agents (117 min); Intro to MCP (37 min, a weather MCP server in Node.js/TypeScript). — [Scrimba MCP article](https://scrimba.com/articles/best-mcp-tutorials-and-courses/); [Scrimba agents article](https://scrimba.com/articles/best-courses-to-learn-ai-agents-and-agentic-ai-in-2026/)

**Educative** (text-based courses; no learner counts or ratings found)
- Titles named in an April 2026 review of "50+" Educative AI courses: Agentic System Design; Master Agentic Design Patterns (ReAct, plan-and-execute, reflection); Mastering MCP: Building Advanced Agentic Applications; Build AI Agents Using Google ADK; Essentials of Large Language Models; Generative AI Essentials; Generative AI Handbook; Grokking the Generative AI System Design; Fundamentals of RAG with LangChain; Advanced RAG Techniques (query rewriting, hybrid search, re-ranking, RAG evaluation); Master Knowledge Graph RAG with Neo4j; Claude Code: Workflows and Tools; Build AI Chatbots with Open-Source LLMs, LangChain, Streamlit (Agentic RAG); Vector Databases: From Embeddings to Applications (Pinecone, Weaviate, pgvector); Fine-Tuning LLMs Using LoRA and QLoRA; All You Need to Know About Prompt Engineering. — [javarevisited review, 18 Apr 2026](https://javarevisited.wordpress.com/2026/04/18/i-tried-50-ai-llm-and-agentic-ai-courses-on-educative-here-are-my-top-15-recommendations-for/)
- MCP Fundamentals for Building AI Agents (servers and clients, hands-on in the browser). — [Educative course page](https://www.educative.io/courses/model-context-protocol)

**Boot.dev** (gamified, backend-focused)
- Build an AI Agent in Python: 4 chapters (LLMs, Functions, Function Calling, Agents), 20 lessons, about 12 hours, 20,572 students, rating 4.4 (2,134). Learners build "a tiny coding agent that can read files, edit code, run Python, and loop on feedback" (a toy Claude Code), with no framework. — [Boot.dev course page](https://www.boot.dev/courses/build-ai-agent-python); [Class Central](https://www.classcentral.com/course/boot-dev-build-an-ai-agent-in-python-519651)
- Learn AI Coding: about 20 hours, uses the OpenCode agent; for people who can already write simple code. — [Boot.dev Learn AI Coding](https://www.boot.dev/courses/learn-ai-coding)

**Frontend Masters** (appears to be rebranding as Master.dev; frontendmasters.com 301-redirects to master.dev; video workshops)
- AI Agents Fundamentals, v2 (Scott Moss): published 20 January 2026, 7 h 10 min, Node.js and OpenAI SDK / AI SDK; a CLI agent from scratch with tool calling, agent loop, evals, human-in-the-loop approvals. Part of an "AI Engineering" learning path. — [Master.dev course page](https://master.dev/courses/ai-agents-v2/); [search summary of frontendmasters.com/courses/ai-agents-v2](https://frontendmasters.com/courses/ai-agents-v2/)
- AI Agents: From Prototype to Production (Scott Moss; monitoring, debugging, scaling). Complete Intro to MCP (Brian Holt; Claude Desktop, a weather MCP server). Model Context Protocol (MCP) course (MCP server from scratch, MCP tools in Claude Code with GitHub, Neon, Linear, Playwright, Context7; catalogue page about 450 days old). — [Frontend Masters AI Agents](https://frontendmasters.com/courses/ai-agents/); [Complete Intro to MCP](https://mcp.holt.courses/); [Frontend Masters MCP](https://frontendmasters.com/courses/mcp/)
- A reviewer counted "20+ AI engineering courses" on the platform (April 2026). — [javarevisited, 5 Apr 2026](https://javarevisited.wordpress.com/2026/04/05/i-tried-20-ai-engineering-courses-on-frontend-masters-here-are-my-top-6-recommendations-for-2026/)

**Kaggle Learn (with Google)**
- 5-Day AI Agents Intensive (live 10 to 14 November 2025, now self-paced): "over 1.5 million learners". — [Google blog recap](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap/); [KDnuggets](https://www.kdnuggets.com/what-i-learned-from-kaggle-googles-free-agentic-ai-course)
- 5-Day AI Agents: Intensive Vibe Coding Course (June 2026): over 353,000 registered, over 392,000 active on Kaggle's Discord, over 6,000 capstone submissions from more than 12,000 active capstone participants; topics: vibe coding, designing, securing and deploying production-grade agents. "More than 2 million learners" across all 5-Day Intensives since 2024. Earlier GenAI Intensive: "over 140,000 developers". — [Google blog, 3 Aug 2026](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap-2026/); [Google blog, GenAI intensive](https://blog.google/innovation-and-ai/technology/developers-tools/google-kaggle-genai-intensive/)

**Google Cloud Skills Boost (now "Google Skills", skills.google)**
- Develop Agents with Agent Development Kit (ADK) path: 6 activities (environment, agent logic, tools and memory, MCP), skill badge; page shows published date 17 November 2026. Labs: Build Multi-Agent Systems with ADK; Engineer AI Agents with ADK: Challenge Lab; Develop with Gemini 3: Multimodal, Thinking, and Tools. Part of the Gemini Enterprise Agent Ready (GEAR) programme (launched around February 2026, pathways "Introduction to Agents" and "Develop Agents with ADK"). — [ADK path](https://www.skills.google/paths/3545); [Challenge lab](https://www.skills.google/focuses/145032?parent=catalog); [Multi-agent lab](https://www.skills.google/focuses/125061?parent=catalog); [Gemini 3 lab](https://www.skills.google/focuses/104012?parent=catalog); [GEAR coverage](https://completeaitraining.com/news/googles-gear-program-helps-developers-take-ai-agents-from/)

**KodeKloud** (DevOps-first, real lab environments)
- AI Roadmap 2026 (9 steps): AI fundamentals, MCP, agents, LangChain/LangGraph, RAG, memory and vector databases, n8n, AI playgrounds, MLOps (page updated 21 September 2026). Courses named: Prompt Engineering 101, AI-Assisted Development, Cursor AI, Claude Code For Beginners, AI Agents, Introduction to AI K8sGPT, Introduction to OpenAI (beginner, 6 h), AWS SageMaker, AWS/Azure AI certifications; an AI Learning Path of 19 courses. — [KodeKloud AI roadmap](https://kodekloud.com/blog/ai-powered-roadmap-for-devops-and-cloud-engineers/)
- AI Agents Fundamentals course (labs on LangChain, LangGraph stateful workflows, "Advanced MCP Concepts - Extend LangGraph with External Tools"); LangChain course (prompts, chains, agents, memory, RAG, a "Building Agents" lab). — [KodeKloud AI Agents](https://kodekloud.com/courses/ai-agents-fundamentals); [KodeKloud LangChain](https://kodekloud.com/courses/langchain)
- Platform scale: "1 million hands-on lab learners" (blog title); Free Learning Week page reports 174 courses and 1,280 hands-on labs. — [KodeKloud 1M learners](https://kodekloud.com/blog/1-million-hands-on-lab-learners/); [KodeKloud free week](https://kodekloud.com/free-week)

**Pluralsight (owns A Cloud Guru)**
- Pluralsight AI Academy launched 3 March 2026: three levels; the top level, Agentic AI, has hands-on labs on multi-step workflows and a code-along workshop. — [Pluralsight press release](https://www.pluralsight.com/newsroom/press-releases/pluralsight-launches-ai-academy-to-help-enterprises-measure-and-0)
- Agentic LLMs for Developers path: courses from April to May 2026 (Developing Multi-agent Systems; Memory-augmented and Persistent Agents; Event-driven Agentic AI), 7 hours total, one lab. Older "Introduction to Large Language Models" is retired, removed by end of 2026. — [Pluralsight path](https://www.pluralsight.com/paths/agentic-llms-for-developers); [Pluralsight LLM course](https://www.pluralsight.com/courses/introduction-large-language-models)

**Zero To Mastery**
- AI Engineer career path: LLM APIs, LangChain, LangSmith, LangGraph, RAG, a prompt engineering bootcamp; one directory lists 12 courses and 196.5 hours, ZTM states about 6 months on average. Separate "AI Upskilling" and "AI For Developers / Code with AI" career paths. — [Class Central ZTM](https://www.classcentral.com/course/zero-to-mastery-become-an-ai-engineer-537554); [techinterview directory](https://www.techinterview.org/bootcamp_directory/p/zero-to-mastery-ai-ml/); [ZTM AI Upskilling](https://zerotomastery.io/career-paths/ai-upskilling/); [ZTM AI For Developers](https://zerotomastery.io/ai/career-paths/code-with-ai/)

**CodeSignal Learn**
- Free paths with certificates: Generative AI for Engineers; Generative AI for Everyone in 2026; course topics include the OpenAI Agents SDK, "Building Effective Agents with Claude", RAG chatbots with LangChain; Class Central counts "2000+ free certificates". — [CodeSignal Generative AI for Engineers](https://codesignal.com/learn/paths/generative-ai-for-engineers); [CodeSignal GenAI for Everyone 2026](https://codesignal.com/learn/paths/generative-ai-for-everyone-in-2026); [Class Central report](https://www.classcentral.com/report/free-codesignal-certificates/)

**freeCodeCamp**
- No LLM or agent certification found. Closest: Machine Learning with Python certification (TensorFlow, about 300 hours, five projects; classic ML). Free 3-hour "AI agents for beginners" video course on YouTube (workflows vs autonomous agent loops). — [Scrimba free AI courses roundup](https://scrimba.com/articles/free-ai-courses-for-developers-2026/); [freeCodeCamp news](https://www.freecodecamp.org/news/ai-agents-for-beginners/)

### Inferences
- The "canonical" hands-on AI syllabus in late 2026 is: API call, prompting, structured output, function calling, embeddings, vector DB, RAG, agent loop, LangGraph or ADK, MCP, deploy, a little evaluation. LabBox's RAG, LangChain, LangGraph, Spring AI, LangChain4j and Forward Deployed Engineer courses map directly onto it; Java AI (Spring AI, LangChain4j) appears on none of these platforms' AI pages found here, which looks like an open niche.
- DataCamp's Forward Deployed Engineer track (47 h, 17 courses) is a direct namesake competitor to LabBox's FDE course.
- MCP courses are very small (5K and 1,554 learners) compared with OpenAI API courses (174K to 205.7K), so MCP demand is visible in course launches more than in enrolments so far.
- "Build a coding agent from scratch" is a new popular project pattern (Boot.dev 20,572 students; Frontend Masters v2; Kaggle vibe coding).
- AI coding tools (Claude Code, Cursor, Copilot, Codex CLI) form a whole new category with many short free courses; Codecademy and DataCamp give them away free, which suggests sponsorship or top-of-funnel use.

### Gaps
- Exercism, Brilliant and Replit: no AI/LLM course launches found in the searches run (Exercism teaches languages, not AI; Brilliant and Replit were not covered by any result). Not verified either way.
- Killercoda and Instruqt: no AI-specific public catalogues found. Not verified.
- Educative and Frontend Masters: no learner counts or ratings found.
- DataCamp Forward Deployed Engineer track figures came from a search summary, not a full page read.
- Codecademy AI Engineer career path launch date not stated.

## 2. Which formats do they use, and how do they handle API keys and model access?

### Takeaway
Most platforms use small in-browser exercises (DataCamp, Codecademy, Educative, Scrimba scrims) where the platform proxies the model so the learner needs no API key. A smaller group gives real environments: KodeKloud (labs and "playgrounds" including Claude Code and MCP), Google Skills (temporary Google Cloud projects, credit-based), Educative Cloud Labs (AWS, Premium Plus only), Pluralsight AI sandboxes. Boot.dev makes learners bring a free OpenRouter key. Video platforms (Frontend Masters, ZTM, freeCodeCamp) leave setup and keys to the learner.

### Cited Findings
- DataCamp: "entering your own API key is not necessary" in Working with the OpenAI API; learners keep a token placeholder; slides say there are no additional costs for its exercises; embeddings course warns learners may hit RateLimitError and should retry. Course: 3 hours, 9 videos, 29 exercises, first chapter free. — [DataCamp exercise page](https://campus.datacamp.com/courses/working-with-the-openai-api/introduction-to-the-openai-api?ex=5); [DataCamp embeddings exercise](https://campus.datacamp.com/ru/courses/introduction-to-embeddings-with-the-openai-api/what-are-embeddings?ex=4); [course page](https://www.datacamp.com/data-courses/working-with-the-openai-api)
- Boot.dev: free models on OpenRouter through the official OpenAI Python SDK; free tier about 50 requests a day; a one-time $10 credit raises it to roughly 1,000 a day. (One promo page mentions the Gemini API instead.) — [Boot.dev course page](https://www.boot.dev/courses/build-ai-agent-python); [Boot.dev OpenRouter lesson](https://www.boot.dev/lessons/3d695968-98c9-4a91-b1e2-0ca53e8826b7)
- Educative: "fully interactive and text-based, with live coding environments embedded directly in the browser"; Cloud Labs are pre-provisioned AWS environments at no cost to the learner; AI mentor "Fenzo" renamed "AI Tutor" in July 2026; Unlimited lists AI Mock Interviews, Code Feedback, AI Coaching, Personalized Roadmaps, Cloud Labs Assistant. — [javarevisited, 18 Apr 2026](https://javarevisited.wordpress.com/2026/04/18/i-tried-50-ai-llm-and-agentic-ai-courses-on-educative-here-are-my-top-15-recommendations-for/); [Educative pricing summary](https://pricingsaas.com/companies/educative); [devopscube review](https://devopscube.com/educative-io-review/)
- Codecademy: the AI Engineer path page mentions an "AI Learning Assistant" and AI-generated hints; no key handling described. — [Codecademy AI Engineer](https://www.codecademy.com/learn/paths/ai-engineer)
- Scrimba: interactive "scrims" (screencasts you can pause and edit); key handling not described on the review page. — [scrimbaguide.tech](https://scrimbaguide.tech/docs/paths/ai-engineer-path/)
- KodeKloud: "KodeKey", an all-in-one AI playground for comparing LLMs without separate APIs or accounts; Claude Code playground ("Build with Instant Claude Access"); MCP, n8n, AWS AI, Azure AI and Nvidia AI playgrounds on Pro; playgrounds described as "no-cost, hands-on environments". — [KodeKloud AWS AI path](https://kodekloud.com/learning-path/aws-ai); [KodeKloud AI roadmap](https://kodekloud.com/blog/ai-powered-roadmap-for-devops-and-cloud-engineers/)
- Google Skills: labs with challenge labs and skill badges; GEAR bundles labs, monthly credits and badges; a review says Skills Boost burns credits fast. — [GEAR coverage](https://completeaitraining.com/news/googles-gear-program-helps-developers-take-ai-agents-from/); [Tested Intelligence review](https://testedintelligence.com/google-cloud-skills-boost-review-2026-29-month-for-hands-on-ai-labs/)
- Kaggle: whitepapers, codelabs, notebooks, live sessions, capstones, Discord. — [Google blog, 3 Aug 2026](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap-2026/)
- Pluralsight: AI sandboxes launched 15 April 2026 with "an expanded library of large language models for hands-on experimentation". — [briefglance summary](https://briefglance.com/companies/pluralsight-llc/pulses/20997)
- Frontend Masters: video workshop; environment variables set up by the learner (no key provisioning described). — [Master.dev course page](https://master.dev/courses/ai-agents-v2/)

### Inferences
- Key-free model access is table stakes for interactive platforms (DataCamp, KodeKloud KodeKey); LabBox's lab gateway (budgeted, no learner key) matches the best practice.
- Very few competitors give a full Linux machine with a real editor and terminal for AI work; KodeKloud and Google Skills are closest, and both are cloud/DevOps oriented rather than application-code oriented.
- DataCamp-style exercises are short fill-in-the-blank cells; none of the platforms found offer a multi-chapter project that grows on a real machine with test-based checks, except Boot.dev's single agent project.

### Gaps
- How Codecademy, Scrimba and Educative proxy model calls (own key, rate limits) was not found.
- Whether KodeKloud labs run in the browser with a terminal and IDE for AI labs specifically was not stated on the pages read.

## 3. Which AI tracks or career paths are the most popular?

### Takeaway
By measured numbers, DataCamp dominates: Associate AI Engineer for Data Scientists (41,448 reviews, 303K on its top course), AI Agent Fundamentals (46,794 reviews, 138K), Associate AI Engineer for Developers (29,664 reviews, 174K), GitHub Copilot Fundamentals (30,570, 151K). The single biggest hands-on AI event is Kaggle/Google's free 5-Day AI Agents Intensive (1.5 million learners in November 2025). Other platforms' paths are much smaller (Scrimba 10,000+, Codecademy AI Engineer 8,028, Boot.dev agent course 20,572).

### Cited Findings
- DataCamp track figures as in section 1. — [DataCamp blog, 25 Sep 2026](https://www.datacamp.com/blog/best-ai-engineering-courses)
- An independent review calls the Associate AI Engineer for Developers track the standout DataCamp track for AI work. — [aicoursefinder review](https://aicoursefinder.co/reviews/datacamp-career-tracks-review.html)
- Kaggle 5-Day AI Agents Intensive 2025: over 1.5 million learners; 2026 vibe coding edition: over 353,000 registered. — [Google blog 2025 recap](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap/); [Google blog 2026 recap](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap-2026/)
- Scrimba AI Engineer Path: "10,000+ students". — [scrimbaguide.tech](https://scrimbaguide.tech/docs/paths/ai-engineer-path/)
- Codecademy AI Engineer: 8,028 enrolled. — [Codecademy](https://www.codecademy.com/learn/paths/ai-engineer)
- Boot.dev Build an AI Agent in Python: 20,572 students, 4.4 (2,134). — [Boot.dev](https://www.boot.dev/courses/build-ai-agent-python)

### Inferences
- The no-code "concepts" track (AI Agent Fundamentals, 6 hours) has more reviews than the coding tracks, which suggests a large audience wants agent understanding before code; LabBox's Read mode and calm explanations can serve that audience.
- Free, time-boxed cohort events (Kaggle) dwarf paid paths in reach; a free LabBox event or free first chapter could be a strong funnel.

### Gaps
- No learner counts for Educative paths, Frontend Masters' AI Engineering path, ZTM's AI Engineer path, KodeKloud's AI path or Google Skills' ADK path.

## 4. Which topics did they add in 2025 and 2026?

### Takeaway
2026 additions cluster around MCP, agent frameworks (LangGraph, Google ADK, OpenAI Agents SDK), Claude (API and Claude Code), context engineering, vibe coding, production deployment, and Forward Deployed Engineer roles.

### Cited Findings
- DataCamp 2026 updates: Google ADK (Mar 2026), Introduction to Claude Models (Jun 2026), MCP (Jun 2026), Claude Code 101 (Jul 2026), Claude Code in Action (Aug 2026), RAG with LangChain incl. Graph RAG (Sep 2026), Designing Agentic Systems with LangChain (Jul 2026), FastAPI deployment (Nov 2025), Forward Deployed Engineer track (late 2026). — [DataCamp blog](https://www.datacamp.com/blog/best-ai-engineering-courses); [DataCamp FDE track](https://www.datacamp.com/tracks/forward-deployed-engineer)
- Scrimba: Context Engineering and Model Context Protocol modules "recently added", Agents module re-recorded; AI courses last updated around September 2026. — [scrimbaguide.tech](https://scrimbaguide.tech/docs/paths/ai-engineer-path/); [Scrimba agents article](https://scrimba.com/articles/best-courses-to-learn-ai-agents-and-agentic-ai-in-2026/)
- Frontend Masters: AI Agents Fundamentals v2 (20 Jan 2026) with evals and human-in-the-loop. — [Master.dev](https://master.dev/courses/ai-agents-v2/)
- Kaggle: AI Agents Intensive (Nov 2025), Vibe Coding edition (Jun 2026). — [Google blog](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap-2026/)
- Google Skills: GEAR programme (around Feb 2026), ADK path (17 Nov 2026), Gemini 3 lab. — [GEAR coverage](https://completeaitraining.com/news/googles-gear-program-helps-developers-take-ai-agents-from/); [ADK path](https://www.skills.google/paths/3545)
- Pluralsight: AI Academy (3 Mar 2026), AI sandboxes (15 Apr 2026), agentic courses (Apr to May 2026). — [Pluralsight press release](https://www.pluralsight.com/newsroom/press-releases/pluralsight-launches-ai-academy-to-help-enterprises-measure-and-0); [Pluralsight path](https://www.pluralsight.com/paths/agentic-llms-for-developers)
- Codecademy: AI coding tool intros (Cursor, Windsurf, Bolt, Lovable, v0, Claude Code, Codex CLI), Letta and Flowise agents, MCP servers, AWS AIP-C01 Generative AI Developer prep (dates not shown). — [Codecademy AI catalogue](https://www.codecademy.com/catalog/subject/artificial-intelligence)
- KodeKloud: Claude Code playground, MCP playground, KodeKey, n8n (roadmap updated 21 Sep 2026). — [KodeKloud roadmap](https://kodekloud.com/blog/ai-powered-roadmap-for-devops-and-cloud-engineers/)

### Inferences
- Topics still rare in hands-on form: evals as a full course, observability and tracing, guardrails and AI security, cost and latency engineering, local models beyond a single module, Java AI stacks, fine-tuning with real GPUs.

### Gaps
- Exact launch dates (as opposed to "last updated") are rarely published; the DataCamp dates are update dates.

## 5. Prices and plans for AI content

### Takeaway
Paid AI content sits at roughly $12 to $29 a month on annual plans. Free AI tiers are common for short tool courses (Claude Code, Cursor, MCP intros) and big cohort events (Kaggle).

### Cited Findings
- DataCamp: "from $14/month billed annually" (DataCamp blog, Sep 2026); another DataCamp comparison page gives Premium at $28/month billed annually and Basic free. Conflict between DataCamp's own pages; likely promotional vs list price. — [DataCamp blog, best AI engineering courses](https://www.datacamp.com/blog/best-ai-engineering-courses); [DataCamp blog, best platforms](https://www.datacamp.com/blog/best-platforms-to-learn-ai-engineering)
- Scrimba Pro: $24.50/month on an annual plan; Intro to AI Engineering free. — [Scrimba guide](https://scrimbaguide.tech/blog/learn-ai-engineering-scrimba/); [scrimbaguide.tech](https://scrimbaguide.tech/docs/paths/ai-engineer-path/)
- Educative: Standard $12, Premium $16, Premium Plus $21 a month (annual) per PricingSaaS; other reviews: Unlimited $16.66/month annual ($199.99/year), $59 or $49 monthly; Premium Plus about $249/year; Cloud Labs (270+ AWS) only in Premium Plus. Reports conflict. — [PricingSaaS](https://pricingsaas.com/companies/educative); [devopscube review](https://devopscube.com/educative-io-review/); [reactjava substack](https://reactjava.substack.com/p/does-educative-text-based-courses)
- Codecademy: many AI tool courses free; the AI Engineer certificate is "available with Pro"; prices not shown on the pages read. — [Codecademy AI Engineer](https://www.codecademy.com/learn/paths/ai-engineer)
- Boot.dev: free account includes a few chapters, then read-only mode for unpaid accounts. — [Boot.dev](https://www.boot.dev/courses/build-ai-agent-python)
- Google Skills: a review cites $29/month (not confirmed from Google); "Beyond the Chat Bot" no-cost course. — [Tested Intelligence review](https://testedintelligence.com/google-cloud-skills-boost-review-2026-29-month-for-hands-on-ai-labs/); [Google Cloud blog](https://cloud.google.com/blog/topics/training-certifications/upskill-for-the-holidays-no-cost-ai-training-from-google-skills)
- KodeKloud: playgrounds "no-cost"; Pro plan unlocks n8n, MCP, AWS AI, Azure AI playgrounds; Black Friday "up to 55% off". — [KodeKloud roadmap](https://kodekloud.com/blog/ai-powered-roadmap-for-devops-and-cloud-engineers/); [KodeKloud AWS AI path](https://kodekloud.com/learning-path/aws-ai)
- Kaggle 5-Day Intensives and CodeSignal Learn paths: free. — [Google blog](https://blog.google/innovation-and-ai/technology/developers-tools/ai-agents-intensive-recap-2026/); [CodeSignal](https://codesignal.com/learn/paths/generative-ai-for-engineers)
- freeCodeCamp: one third-party review surfaced in search claims hands-on labs and certificates need a $25/month Pro subscription as of 2026. This contradicts freeCodeCamp's long-standing free model and was not verified on freecodecamp.org; treat as unreliable. — [aimiracle roundup](https://www.aimiracle.ai/ai-courses/best-ai-courses-for-beginners); [serverspace roundup](https://serverspace.us/about/blog/best-free-ai-courses-and-labs-for-developers-2026/)

### Inferences
- A LabBox price near $20 to $30 a month would sit inside the market band; real machines plus included model access is a differentiator that DataCamp-style platforms charge the same for without giving a full machine.

### Gaps
- Codecademy Plus/Pro, Frontend Masters (Master.dev), ZTM and Pluralsight current prices not found in this pass.
- Whether DataCamp's $14 is a sale price was not confirmed.
