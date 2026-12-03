# AI, LLM and agent course topics on the big marketplaces and MOOC sites (late 2026)

Research date: 30 November 2026. Udemy topic and course pages and Class Central report pages returned HTTP 403 to the fetch tool, so Udemy numbers below come from search-result snapshots of Udemy pages and third-party roundups. Each number is tagged with its source; snapshots taken on different dates often disagree, and the disagreements are recorded, not resolved.

Context that matters for every platform: Coursera and Udemy have combined. Coursera's Global Skills Report 2026 (28 September 2026) uses "a subset of learning data from more than 300 million learners" across both and says "The integration of our two companies positions us to create one of the most comprehensive skills platforms in the world" — [Coursera Blog, Global Skills Report 2026](https://blog.coursera.org/global-skills-report-2026/). Treat Coursera and Udemy as one company from late 2026 on.

## 1. Which AI/LLM/agent topics have courses on each platform

### Takeaway
Every platform now covers the AI-literacy and prompt-engineering basics. The split is in depth. Udemy is where the practitioner topics live: agent frameworks, MCP, RAG, LLM engineering with fine-tuning, n8n automation, Claude Code and other coding agents. Coursera and edX sell vendor and university certificates (IBM, Google, Vanderbilt, AWS, Microsoft) that move from GenAI basics to RAG and agents. Pluralsight and LinkedIn Learning serve enterprise workers with short courses and paths. O'Reilly is books and live "Superstreams" on the newest topics (MCP, agent memory, harnesses, securing agents). Skillshare is creative-tool AI (Midjourney, ChatGPT for creators, Firefly, Runway).

### Cited Findings

**Topic inventory, deduplicated (where each topic shows up)**

| Topic | Udemy | Coursera | edX | Pluralsight | LinkedIn Learning | O'Reilly | Skillshare |
|---|---|---|---|---|---|---|---|
| Intro to AI / GenAI for everyone | yes | yes (AI For Everyone, Intro to Generative AI, Intro to AI) | yes (IBM Generative AI for Everyone) | yes (AI and Generative AI Explained) | yes (#1 course) | yes | yes |
| Prompt engineering (basic, advanced, multimodal) | yes | yes (Vanderbilt, IBM, Google Prompting Essentials) | n/f | yes (Advanced Prompt Engineering) | yes (#2, #6) | n/f | yes (path "Become an AI prompting expert") |
| GenAI for leaders / business | yes | yes (Generative AI Strategic Leader, GenAI for Executives) | yes | yes (Agentic AI in Industry) | yes (#3) | n/f | n/f |
| AI ethics, responsible AI, governance | yes (+98% YoY on Udemy Business) | yes | n/f | yes (Explainable AI) | yes (#4, #9) | n/f | n/f |
| LLM engineering (APIs, open models, RAG, QLoRA fine-tuning) | yes (Ed Donner Core Track) | yes (IBM Generative AI Engineering PC) | yes (Google Cloud Advanced GenAI for Developers) | yes (Generative AI for Developers path) | n/f | yes | no |
| RAG, embeddings, vector stores, knowledge graphs | yes | yes (IBM RAG and Agentic AI PC) | n/f | yes (GenAI Data and Knowledge Layer) | n/f | yes | no |
| AI agents and agentic AI (concepts) | yes (top net-new skill on Udemy Business) | yes (Vanderbilt primer, AI Agent Developer) | yes (Microsoft AI Agents for Everyone) | yes (Using AI Agents for Productivity) | not in 2025 top 10 | yes (Superstreams) | n/f |
| Agent frameworks: LangChain, LangGraph, CrewAI, AutoGen, OpenAI Agents SDK | yes (many bestsellers) | yes (IBM, Vanderbilt in Python) | yes (IBM Agentic AI: Developing AI Agents, LangChain) | yes (Agentic LLMs for Developers) | n/f | yes | no |
| MCP (Model Context Protocol) | yes (in most 2026 agent course titles) | n/f | n/f | named a top 2026 skill | n/f | yes (book and live course) | no |
| Multi-agent systems | yes | yes | n/f | yes (Developing Multi-agent Systems) | n/f | yes (agent orchestration) | no |
| No-code agents and automation (n8n, Flowise, ElevenLabs voice agents) | yes | yes (AI for Creators content automation) | n/f | n/f | n/f | n/f | n/f |
| AI coding tools: Claude Code, Cursor, Copilot, Codex, "vibe coding" | yes (Ed Donner AI Coder, Claude Code Bootcamp) | n/f | n/f | yes (Introduction to Claude Code, AI-assisted Coding) | n/f | yes (AI harnesses) | no |
| Claude-specific (Claude, Agent Skills) | yes | n/f | n/f | yes (Introduction to Claude, Building Custom Claude Skills) | n/f | n/f | no |
| Local and open models (Ollama, OpenClaw) | yes (OpenClaw course with Ollama, Docker) | n/f | n/f | n/f | n/f | n/f | no |
| Voice agents | yes (n8n + ElevenLabs) | n/f | n/f | n/f | n/f | n/f | no |
| Image and creative AI (Midjourney, Firefly, Runway, Canva AI) | yes | yes (Midjourney for beginners) | n/f | n/f | n/f | n/f | yes (core of its AI catalogue) |
| AI security, agent security, red teaming | n/f | n/f | n/f | yes (Generative AI for Security Professionals, includes agentic AI security) | n/f | yes (Securing agentic systems, 7 October 2026) | no |
| Agent memory, self-improving agents | n/f | n/f | n/f | n/f | n/f | yes (Superstream 13 October 2026; Expert Showcase) | no |
| Classic ML and deep learning (still sold beside AI) | yes | yes (Stanford/DeepLearning.AI ML, #1 university course 2025) | yes | yes | yes (AI Foundations: Machine Learning, #5) | yes | no |
| AI product management | n/f | yes (Microsoft AI Product Manager PC) | n/f | yes (AI for Product Managers, services) | n/f | n/f | no |

n/f = not found in this session's searches (not proof of absence).

Sources for the table, platform by platform:

- **Udemy:** agent courses cover OpenAI Agents SDK, CrewAI, LangGraph, AutoGen and MCP (Ed Donner); Claude Code, GitHub Copilot, Codex, Cursor, OpenCode and MCP (Ed Donner, AI Coder); AutoGen, MCP and Playwright (Rahul Shetty); n8n v2.0, ElevenLabs, agentic RAG and MCP (Ed Donner, AI Builder); LangChain, LangGraph, Flowise and CrewAI (Arnold Oberleiter); Claude Code hooks, MCP and sub-agents (Madan Reddy); OpenClaw, Ollama, MCP and Docker (Arnold Oberleiter) — [courseswyn, 16 July 2026](https://courseswyn.com/blog/best-udemy-agentic-ai-courses-2026/). Ed Donner's Core Track covers LLM engineering, RAG, QLoRA and agents — [Udemy course page snapshot](https://www.udemy.com/course/llm-engineering-master-ai-and-large-language-models/). Eden Marco's "LangChain & LangGraph AI Engineer: Agents, Agentic RAG & MCP" — [Udemy](https://www.udemy.com/course/langchain/).
- **Coursera:** 2025's most popular industry-partner courses include AI For Everyone (DeepLearning.AI), Introduction to Generative AI (Google Cloud), Generative AI: Prompt Engineering Basics (IBM), Introduction to AI (Google), Python for Data Science, AI & Development (IBM), Introduction to Artificial Intelligence (AI) (IBM). New professional certificates: Microsoft AI Product Manager, IBM RAG and Agentic AI: Build Next-Gen AI Systems. New specializations: AI Agent Developer (Vanderbilt), AI Agents and Agentic AI in Python: Powered by Generative AI (Vanderbilt), Generative AI Strategic Leader (Vanderbilt), Generative AI Software Engineering (Vanderbilt) — [Coursera Blog, 16 December 2025](https://blog.coursera.org/2026s-fastest-growing-skills-and-top-learning-trends-from-2025). Midjourney for beginners and AI for Creators content automation also exist on Coursera — [Coursera](https://www.coursera.org/learn/midjourney-for-beginners-step-by-step-ai-art-guide), [Coursera](https://www.coursera.org/specializations/ai-for-creators-strategy-content-automation).
- **edX:** Microsoft "AI Agents for Everyone" (no coding); IBM "Agentic AI: Developing AI Agents" (intermediate, about 3 weeks, LangChain tool calling and agents) — [edX](https://www.edx.org/learn/artificial-intelligence/ibm-agentic-ai-developing-ai-agents). AWS "Generative AI Applications" professional certificate, 3 courses, on Coursera and edX — [AWS blog](https://aws.amazon.com/blogs/training-and-certification/new-aws-generative-ai-applications-professional-certificate-on-coursera-and-edx/). IBM Generative AI for Everyone and Google Cloud "Advanced: Generative AI for Developers" (9 courses) were named in a search summary of roundups, not verified on edX pages — [research.com roundup](https://research.com/online-courses/artificial-intelligence/best-edx-generative-ai-courses) (low-reliability site, odd dates).
- **Pluralsight:** paths Agentic LLMs for Developers (basic Python agent, then memory, multi-agent, quality testing), Integrating Agentic AI for Developers (deploy, secure, manage in production), Agentic AI in Industry, Generative AI for Developers (7 courses), Generative AI for Security Professionals — [Pluralsight paths](https://www.pluralsight.com/paths/agentic-llms-for-developers), [Pluralsight](https://www.pluralsight.com/paths/integrating-agentic-ai-for-developers), [Pluralsight](https://www.pluralsight.com/paths/generative-ai-and-cybersecurity). "Best AI courses in 2026" (26 May 2026) lists: AI and Generative AI Explained; Introduction to Artificial Intelligence; Using AI Agents for Productivity; Introduction to Claude; Building Custom Claude Skills; Introduction to Claude Code; Introduction to AI-assisted Coding; Advanced AI-assisted Development (context control, custom agents, multi-agent workflows); Advanced Prompt Engineering (prompt chaining, tools and APIs); Developing Multi-agent Systems; GenAI Data and Knowledge Layer (embeddings, vector stores, chunking, knowledge graphs) — [Pluralsight blog](https://www.pluralsight.com/resources/blog/ai-and-data/best-ai-courses). Pluralsight AI Academy has three levels: AI literacy, AI productivity, agentic AI — [Pluralsight AI Academy](https://pluralsight.com/solutions/ai-academy).
- **LinkedIn Learning:** see the top-10 list under question 2; AI courses are tagged as AI engineering (building) or AI literacy (using) — [LinkedIn Talent Blog, 7 May 2025](https://www.linkedin.com/business/talent/blog/learning-and-development/most-popular-ai-courses).
- **O'Reilly:** AI Superstream: AI Agents (June 2025) with Lucas Soares on agents with MCP; a live course "Building AI Agents with Model Context Protocol (MCP)" by Lucas Soares — [O'Reilly](https://www.oreilly.com/live-events/ai-superstream-ai-agents/0642572016299/). 2026 Superstream sessions: agent orchestration (9 June 2026), AI harnesses (23 July 2026), securing agentic systems (7 October 2026), agent memory (13 October 2026), Expert Showcase: Self-Improving Agents — [O'Reilly AI Superstreams listing](https://www.oreilly.com/live-events/superstreams/ai/0636920086183/). API Superstream on building and securing remote MCP servers — [O'Reilly](https://www.oreilly.com/live-events/api-superstream-apis-and-agents/0642572173432/). Book "AI Agents with MCP" by Kyle Stratis, written against the 2026-07-28 MCP specification (O'Reilly lists September 2026, Amazon 20 October 2026) — [O'Reilly](https://www.oreilly.com/library/view/ai-agents-with/9798341639546/), [Amazon](https://www.amazon.com/AI-Agents-MCP-End-End/dp/B0FYCBVGX7).
- **Skillshare:** names Adobe Firefly, ChatGPT, Midjourney, Runway, CapCut, Notion and Canva AI as in-demand areas it promotes — [Skillshare help, In-Demand Topics](https://help.skillshare.com/hc/articles/205222207). Paths: Become an AI prompting expert; Create with every major AI art platform; Transform your creative career with AI tools — [Skillshare paths](https://www.skillshare.com/en/paths/become-an-ai-prompting-expert), [Skillshare](https://www.skillshare.com/en/paths/create-with-every-major-ai-art-platform). Example class: "Beyond the Hype: Creativity with ChatGPT and Midjourney in under 10 Minutes" (Jesper Dramsch, PhD) — [Skillshare](https://www.skillshare.com/en/classes/beyond-the-hype-creativity-with-chatgpt-and-midjourney-in-under-10-minutes/2111027580).

### Inferences
- Coding-heavy topics (agent frameworks, MCP, RAG internals, fine-tuning, coding agents, local models) are concentrated on Udemy and O'Reilly. Coursera, LinkedIn Learning and Skillshare lean towards literacy and use-the-tool courses. A hands-on lab platform competes most directly with Udemy's practitioner courses, which are video plus GitHub repos, not live sandboxes.
- AI security and agent security show up only on Pluralsight and O'Reilly in what I found. That looks thin compared with demand (OWASP MCP Top 10 and prompt injection are named as risks; see question 3).
- Evals, LLMOps, observability and deployment did not show up as stand-alone course titles in any result. They appear only inside bigger courses (Pluralsight "ways to test quality", "deploy, secure and manage in production").

### Gaps
- No direct check of Udemy or Class Central topic pages (403). The Udemy topic page "Top Large Language Models (LLM) Courses Online - Updated [November 2026]" exists but could not be read — [Udemy](https://www.udemy.com/topic/large-language-models/).
- No search was run for: Google ADK, Microsoft Agent Framework, DeepSeek or Qwen courses, fine-tuning-only and LoRA-only courses, evals and LLMOps-specific courses, vision and multimodal courses, AI for specific jobs (lawyers, doctors, accountants), GenAI for data analytics, or vendor certifications (AWS AI Practitioner, Azure AI-102 and similar). Their absence above is a coverage gap, not a market finding.
- edX and Skillshare: no per-course enrolment numbers found.

## 2. Example course titles with platform, instructor, enrolment, ratings, badges, last updated

### Takeaway
The biggest practitioner courses are on Udemy, and one instructor, Ed Donner, leads. His Agentic Track has about 365K to 425K students, rated 4.7 from about 51K to 53K ratings. His LLM engineering Core Track has about 240K to 360K students. Eden Marco's LangChain/LangGraph course has about 56K ratings. On the MOOC side, Google's new AI course had 384K enrolments in Class Central's 2026 ranking, and Google Prompting Essentials had 367.9K.

### Cited Findings

**Udemy (numbers are snapshots; sources disagree)**

| Course | Instructor | Rating | Ratings | Students | Badge / updated | Source |
|---|---|---|---|---|---|---|
| AI Engineer Agentic Track: The Complete Agent & MCP Course (OpenAI Agents SDK, CrewAI, LangGraph, AutoGen, MCP) | Ed Donner (Ligency) | 4.7 | 52,585 (Udemy snapshot); 51,322 (third party) | 364,700 (Udemy snapshot); 421,939 (third party); 424,623 (courseswyn card, July 2026) | Bestseller, updated 2026 | [Udemy](https://www.udemy.com/course/the-complete-agentic-ai-engineering-course/), [courseswyn](https://courseswyn.com/blog/best-udemy-agentic-ai-courses-2026/) |
| AI Engineer Core Track: LLM Engineering, RAG, QLoRA, Agents (formerly "LLM Engineering: Master AI & Models"; also listed as "Become an LLM Engineer in 8 weeks") | Ed Donner | 4.7 (Udemy snapshot); 4.6 (review site) | 34,014; 46,070 (Udemy topic page); 43,884 (review site) | 239,997; 361,659 (review site); "300,000+" (2026 roundup); 161,949 (older listing) | Bestseller; one site says Highest Rated too | [Udemy](https://www.udemy.com/course/llm-engineering-master-ai-and-large-language-models/), [AcademyGems](https://academygems.com/reviews/ai-engineer-core-track-llm-engineering), [travis.media](https://travis.media/blog/top-selling-ai-courses-udemy/) |
| AI Coder: Complete Claude Code & Coding Agents Course (Claude Code, Copilot, Codex, Cursor, OpenCode, MCP, OpenClaw) | Ed Donner | 4.5 (card) / 4.7 (text) | n/f | 113,589 (card); 68K+ (text) | July 2026 | [courseswyn](https://courseswyn.com/blog/best-udemy-agentic-ai-courses-2026/) |
| Complete Agentic AI Bootcamp With LangGraph and LangChain | Krish Naik | 4.5 | n/f | 70,362 (card); 44K+ (text) | July 2026 | same |
| LangChain & LangGraph AI Engineer: Agents, Agentic RAG & MCP | Eden Marco | 4.7 | 55,803 | n/f | updated November 2026 | [Udemy](https://www.udemy.com/course/langchain/) |
| LangGraph- Develop LLM powered AI agents with LangGraph | Eden Marco | n/f | n/f | n/f | Bestseller, updated October 2026 | [Udemy](https://www.udemy.com/course/langgraph/) |
| AI Builder: Create Agents, Voice Agents & Automations in n8n | Ed Donner | 4.7 / 4.8 | n/f | 45,014 (card); 25K+ (text) | July 2026 | [courseswyn](https://courseswyn.com/blog/best-udemy-agentic-ai-courses-2026/) |
| AI-Agents: Automation & Business with LangChain & LLM Apps | Arnold Oberleiter | 4.5 / 4.6 | n/f | 31,674; 30K+ | | same |
| Learn Agentic AI – Build Multi-Agent Automation Workflows (AutoGen, MCP, Playwright) | Rahul Shetty | 4.6 | n/f | 30,841; 25K+ | | same |
| The Agentic AI Engineering Masterclass 2026 | Prof. Ryan Ahmed | 4.4 / 4.7 | n/f | 29,191; 4.1K+ | | same |
| Claude Code Bootcamp (Hooks, MCP, sub-agents) | Madan Reddy | 4.5 / 4.6 | n/f | 17,809; 6.8K+ | | same |
| OpenClaw: Run Powerful & Autonomous AI Agents Securely (Ollama, MCP, Docker) | Arnold Oberleiter | 4.5 / 4.6 | n/f | 9,848; 7.5K+ | | same |
| Vibe Coding: Build Apps with Claude Code, Cursor, and Codex | Arnold Oberleiter | 4.6 / 4.7 | n/f | 3,150; 1.3K+ | | same |
| LLM Engineering, RAG, & AI Agents Masterclass [2026] | n/f | 4.5 | 1,180 | n/f | Bestseller | [Udemy](https://www.udemy.com/course/become-an-llm-agentic-ai-engineer-14-day-bootcamp-2025/) |
| AI Agents Bootcamp: LangChain, LangGraph, RAG & MCP [2026] | n/f | n/f | 3,445 | n/f | updated October 2026 | [Udemy](https://www.udemy.com/course/ai-agents-bootcamp-build-with-langchain-rag-langflow-gpt/) |
| Agentic AI Masters 2026: LangChain, LangGraph & CrewAI (with n8n) | n/f | n/f | n/f | n/f | | [Udemy](https://www.udemy.com/course/agentic-ai-masters-langchain-langgraph-crewai-n8n/) |

Note: courseswyn's course cards and article text disagree for most rows (both values shown). Its "card" numbers look newer.

**Coursera and Class Central**
- Class Central 2026 edition of the 250 most popular courses: Google's AI course is #1 with 384K enrolments; it is the first course of a new specialization that grew out of the previous year's #1, AI Essentials. Over 2.7 million enrolments went to AI courses in the year; one in five new Coursera courses was about AI — [Class Central, search snapshot](https://www.classcentral.com/report/most-popular-courses-2026/) (page itself returned 403; figures from the search summary).
- Google Prompting Essentials (Coursera): 367.9K enrolments — [Class Central, Best ChatGPT and Prompt Engineering Courses 2026](https://www.classcentral.com/report/best-chatgpt-courses/) (search snapshot).
- Machine Learning Specialization (DeepLearning.AI and Stanford): 743.5K enrolments; Neural Networks and Deep Learning (DeepLearning.AI): 1.5M enrolments — [Class Central ML guide](https://www.classcentral.com/report/best-machine-learning-courses/), [Class Central deep learning guide](https://www.classcentral.com/report/best-deep-learning-courses/) (search snapshots).
- The top course in Class Central's Applied AI and ML guide has 570K+ enrolments — [Class Central](https://www.classcentral.com/report/best-applied-ai-and-ml-courses/) (course not named in the snippet).
- IBM Generative AI Engineering Professional Certificate (16 courses, about 6 months): cached Coursera pages show 189,534, 130,380 and 98,395 "already enrolled" (different capture dates) — [Coursera](https://www.coursera.org/professional-certificates/ibm-generative-ai-engineering).

**LinkedIn Learning top 10 AI courses (unique learners, April 2024 to March 2025)** — [LinkedIn Talent Blog, 7 May 2025](https://www.linkedin.com/business/talent/blog/learning-and-development/most-popular-ai-courses)
1. Introduction to Artificial Intelligence (Doug Rose)
2. Introduction to Prompt Engineering for Generative AI (Ronnie Sheer)
3. Generative AI for Business Leaders (Tomer Cohen)
4. Ethics in the Age of Generative AI (Vilas Dhar)
5. Artificial Intelligence Foundations: Machine Learning (Kesha Williams)
6. Prompt Engineering: How to Talk to the AIs (Xavier Amatriain)
7. Artificial Intelligence Foundations: Thinking Machines (Doug Rose)
8. Generative AI vs. Traditional AI (Doug Rose)
9. Responsible AI: Principles and Practical Applications (Tsu-Jae Liu, Brandie Nonnecke, Jill Finlayson)
10. AI Trends (several instructors)
No agent or Copilot course is in this list. LinkedIn and Microsoft launched AI Skill Pathways with 150+ AI certificates and learning paths — same source.

**Skillshare:** the AI classes landing page shows "698K learners" (unclear whether category-wide) — [Skillshare](https://www.skillshare.com/learn/ai-classes).

### Inferences
- On Udemy, one instructor can hold a large share of a topic. Ed Donner's four AI courses together are near or over 600K to 700K students by July 2026 snapshots. His course line maps one to one onto topic clusters: LLM engineering, agents plus MCP, coding agents, n8n automation. That line is a good proxy for what developers pay for.
- Coding agents (Claude Code and similar) passed 100K students on one course within about a year (Ed Donner's AI Coder, 113,589 by July 2026), the fastest-rising developer topic in this data.
- At MOOC scale, top-of-funnel AI literacy (Google AI course 384K, Prompting Essentials 367.9K) dwarfs any single builder course on Coursera. Classic ML and deep learning still hold the largest all-time totals (1.5M, 743.5K).

### Gaps
- No exact last-updated dates or badges for most Udemy courses; no rating counts for the courseswyn list.
- No Coursera "already enrolled" numbers found for Vanderbilt Prompt Engineering for ChatGPT, DeepLearning.AI Generative AI with LLMs, IBM RAG and Agentic AI, Vanderbilt AI Agent Developer or Google AI Essentials.
- No Pluralsight, edX or O'Reilly course-level popularity numbers (these platforms do not show public enrolment counts, as far as I found).
- No LinkedIn Learning 2026 edition of its most-popular list was found.

## 3. Biggest topics by enrolment, and newest or rising topics (2025 and 2026 launches)

### Takeaway
By volume, the biggest are AI literacy and GenAI basics, then prompt engineering, then classic ML and deep learning. These are mostly beginner courses from Google, IBM, DeepLearning.AI and Stanford. The rising developer topics are agentic AI and agent frameworks, MCP, RAG plus agents (IBM's new certificate), coding agents (Claude Code, Cursor, Copilot, Codex), no-code agent automation (n8n) and AI governance and ethics. The newest topics, seen mostly on O'Reilly, are agent security, agent memory, AI harnesses and orchestration.

### Cited Findings
- Coursera's 2025 most-popular industry courses marked NEW: Introduction to Generative AI (Google Cloud, #3), Generative AI: Prompt Engineering Basics (IBM, #7), Introduction to AI (Google, #8). Prompt Engineering for ChatGPT (Vanderbilt) is #5 among university-partner courses; Supervised Machine Learning: Regression and Classification (Stanford) is #1 — [Coursera Blog, 16 December 2025](https://blog.coursera.org/2026s-fastest-growing-skills-and-top-learning-trends-from-2025).
- Coursera fastest-growing skills for 2026 (no % given): Advanced prompting; AI agents; human-AI collaboration; AI app creation; AI-assisted design — same source.
- Coursera: 5.4 million GenAI enrolments in the year to 30 September 2025, "nearly double last year's total"; 14 GenAI enrolments a minute — same source.
- Udemy Business: "AI agents and agentic AI" is the top-consumed net-new AI skill; AI ethics and governance consumption up 98% YoY — [Udemy press release, 18 September 2025](https://about.udemy.com/press-releases/2026-global-learning-skills-trends-report/).
- Udemy India: GitHub Copilot learning up 13,534% YoY; prompt engineering up 1,526% — [Investing.com on the Udemy report](https://in.investing.com/news/company-news/udemy-report-reveals-surging-demand-for-ai-skills-in-workplace-93CH-5010125) (search summary).
- Pluralsight names agentic AI a top 2026 skill and MCP a key area to watch — [Pluralsight, top tech skills 2026](https://www.pluralsight.com/resources/blog/upskilling/top-tech-skills-2026-with-tests).
- Pluralsight AI Skills Report: "95% of organizations use AI skills as a hiring factor"; 65% of organisations that ignore skills have abandoned AI projects — as cited in [Pluralsight blog, 26 May 2026](https://www.pluralsight.com/resources/blog/ai-and-data/best-ai-courses).
- edX: one roundup cites 46% YoY growth in AI and ML course enrolments from 2U's 2025 Impact Report (secondhand) — [ODSC guide](https://opendatascience.com/the-complete-guide-to-agentic-ai-courses-and-certifications-in-2026/) via search summary.
- O'Reilly Radar: MCP standardised tool connectivity and created the tools layer of the agent stack; the OWASP MCP Top 10 (beta) is cited — [O'Reilly, The AI Agents Stack (2026 Edition)](https://www.oreilly.com/radar/the-ai-agents-stack-2026-edition/). MCP release candidate due 28 July 2026 (stateless protocol, extensions process, OAuth/OpenID-aligned authorisation) — [O'Reilly Radar, June 2026](https://www.oreilly.com/radar/radar-trends-to-watch-june-2026/). A June 2026 essay notes engineers "declared MCP dead in favor of Skills, then dead in favor of CLI"; a Queen's University study found 97.1% of MCP tool descriptions had at least one quality issue — [O'Reilly](https://www.oreilly.com/radar/stop-getting-good-at-protocols-get-good-at-agent-experience/). November 2026 Radar warns MCP between agents raises prompt-injection risks — [O'Reilly Radar, November 2026](https://www.oreilly.com/radar/radar-trends-to-watch-november-2026/).
- Skillshare: a 2026 review site claims new course creation grew 17% in 2026, strongest in digital art, copywriting and generative AI (affiliate site, unverified) — [SkillScouter](https://skillscouter.com/best-skillshare-courses/).

### Inferences
- Rising-topic ranking for a developer lab platform, from this evidence: (1) agents with frameworks plus MCP; (2) coding agents (Claude Code, Cursor, Codex, Copilot); (3) RAG grown into "agentic RAG"; (4) agent security and prompt injection (strong signal in O'Reilly and OWASP, few courses: a gap); (5) n8n-style automation and voice agents; (6) agent memory, harnesses, Skills.
- The MCP versus Skills versus CLI debate (O'Reilly, June 2026) means a course built only on one protocol may date quickly. "Agent experience" and tool-design quality are a more lasting angle.

### Gaps
- No platform-wide enrolment totals per topic (for example all MCP courses on Udemy). Only per-course snapshots.
- No 2026 launch dates for most courses; "rising" is inferred from 2026 titles, NEW badges and growth figures.

## 4. Most-enrolled Coursera specializations and professional certificates; Coursera trend reports

### Takeaway
Coursera's AI demand is led by Google (AI Essentials and its successor, Prompting Essentials, Introduction to Generative AI), DeepLearning.AI (AI For Everyone, the ML Specialization) and IBM (Prompt Engineering Basics, Generative AI Engineering PC). Vanderbilt is the main university brand for prompt engineering and agents. Coursera's reports say GenAI is the most in-demand skill in its history, with enterprise GenAI enrolments up 234%.

### Cited Findings
- Job Skills Report 2026 (21 January 2026): GenAI is "the most in-demand skill in Coursera's history", 14 enrolments a minute; enterprise GenAI enrolments +234% YoY; female share of GenAI enterprise enrolments 36% (2024) to 41% (2025); critical thinking +185% for GenAI learners; professional certificate enrolments +91% on average across career areas; based on nearly 6 million enterprise learners and 7,000+ institutions. Content creation is the fastest-growing skill among GenAI learners; image analysis #4; multimodal prompts #8 — [Coursera Blog](https://blog.coursera.org/introducing-courseras-job-skills-report-2026-the-most-critical-skills-the-worlds-learners-need-this-year/). Catalogue size is given as more than 1,100 GenAI courses in one write-up and "more than 1,000" in another — [Quartz](https://qz.com/coursera-job-skills-report-2026-key-findings).
- Global Skills Report 2026 (28 September 2026): GenAI enrolments across Coursera and Udemy above 45 a minute, up from 25 a minute in 2025; AI micro-credential enrolments +122% YoY (all micro-credentials +33%); 25+ new professional certificates, about half on AI; generative AI is the leading AI skill of interest; growing interest in AI agents, orchestration, security, infrastructure and personalisation; AI-Human Skills Synergy Index: Germany and France lead, US 8th, India 40th — [Coursera Blog](https://blog.coursera.org/global-skills-report-2026/).
- 2025 platform stats (to 30 September 2025): 191 million learners; 41.8 million enrolments (+14%); 22 million new learners; 12,000+ courses, specializations and certificates — [Coursera Blog, 16 December 2025](https://blog.coursera.org/2026s-fastest-growing-skills-and-top-learning-trends-from-2025).
- New 2025 credentials: IBM RAG and Agentic AI: Build Next-Gen AI Systems (PC); Microsoft AI Product Manager (PC); Vanderbilt AI Agent Developer; Vanderbilt AI Agents and Agentic AI in Python; Vanderbilt Generative AI Strategic Leader; Vanderbilt Generative AI Software Engineering. Growth-skill example courses: Start Writing Prompts like a Pro (Google); Agentic AI and AI Agents: A Primer for Leaders (Vanderbilt); Maximize Productivity With AI Tools (Google); Develop Generative AI Applications: Get Started (IBM); Design Fundamentals with AI (Adobe) — same source.
- IBM Generative AI Engineering PC: 189,534 / 130,380 / 98,395 already enrolled (cached snapshots, dates unknown) — [Coursera](https://www.coursera.org/professional-certificates/ibm-generative-ai-engineering).
- Google AI course (first of the successor to AI Essentials) 384K enrolments, #1 in Class Central's 2026 ranking; Google Prompting Essentials 367.9K — [Class Central](https://www.classcentral.com/report/most-popular-courses-2026/), [Class Central](https://www.classcentral.com/report/best-chatgpt-courses/) (search snapshots).

### Inferences
- Coursera's builder-level credentials (IBM GenAI Engineering, IBM RAG and Agentic AI, Vanderbilt AI Agent Developer) are vendor and university branded but mostly video plus graded labs. Their enrolment (about 100K to 190K for IBM GenAI Engineering) is much smaller than the literacy courses, so the developer segment is a niche inside Coursera's GenAI total.
- "About half of 25+ new professional certificates are AI" shows partners are crowding into AI credentials. Credential value (certificates) is part of the demand.

### Gaps
- No exact enrolment for Vanderbilt Prompt Engineering for ChatGPT, DeepLearning.AI Generative AI with LLMs or Google AI Essentials as of late 2026.
- The Job Skills Report PDF (a copy exists at [bsekonomi.com](https://bsekonomi.com/wp-content/uploads/2026/01/Job-Skills-Report-2026-1.pdf)) was not read; it may hold ranked AI skill lists by role.

## 5. Udemy's own trend reports on AI skills

### Takeaway
Udemy's "2026 Global Learning and Skills Trends Report" (released 18 September 2025) says AI fluency should be a baseline skill, "AI agents and agentic AI" is the top-consumed net-new AI skill on Udemy Business, AI ethics and governance consumption grew 98%, and Udemy has 11 million GenAI course enrolments to date.

### Cited Findings
- Release 18 September 2025, called the annual 2026 report; data from more than 17,000 Udemy enterprise customers — [Udemy press release](https://about.udemy.com/press-releases/2026-global-learning-skills-trends-report/), [Udemy Business report page](https://business.udemy.com/2026-global-learning-skills-trends-report/).
- 11 million GenAI course enrolments to date; AI agents and agentic AI the top-consumed net-new AI skill; AI ethics and governance +98% YoY; adaptive and soft skills +25% YoY, critical thinking +37%, decision-making +38%; foundational leadership 6th most consumed business skill — same sources (via search summary of the press release and coverage).
- India: GitHub Copilot learning +13,534% YoY; prompt engineering +1,526% — [Investing.com](https://in.investing.com/news/company-news/udemy-report-reveals-surging-demand-for-ai-skills-in-workplace-93CH-5010125), [Digital Terminal](https://digitalterminal.in/trending/udemy-report-reveals-ai-skills-as-fastest-growing-learning-category-globally).
- Since the Coursera and Udemy integration, the September 2026 Global Skills Report combines both platforms' data (45+ GenAI enrolments a minute) — [Coursera Blog](https://blog.coursera.org/global-skills-report-2026/).

### Inferences
- Udemy's enterprise data and its top courses agree: agents are the top net-new skill, and Ed Donner's Agentic Track is the largest single agent course. Coding-assistant learning (Copilot) is growing very fast from a small base.
- No separate Udemy trends report for 2027 was found as of 30 November 2026; it may follow the September cadence, or now be merged into Coursera's reports.

### Gaps
- The full Udemy report PDF was not read; per-skill growth percentages beyond those quoted (for example LangChain, RAG, MCP) are unknown.
- No Udemy "top AI topic by enrolment" table was found.
