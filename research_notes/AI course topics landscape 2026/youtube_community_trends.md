# What AI topics learners watch and search for (YouTube, GitHub, Reddit, HN, surveys, Google Trends), late 2026

Research date: 30 November 2026. Most figures come from third-party aggregators and snapshots, not from YouTube, GitHub or Google Trends directly (those could not be queried live). Every number keeps its snapshot date. Where sources disagree, both figures are given.

## Q1. Which YouTube channels lead AI education, which videos have the most views, which topics recur?

### Takeaway
The YouTube videos with the most views are still the deep "how LLMs work" explainers: 3Blue1Brown's transformer video (about 9 to 10M views) and Karpathy's "Deep Dive into LLMs" (about 6.9M). In 2026 the busiest new genre is Claude Code and coding-agent tutorials (top one about 2.4M views). freeCodeCamp is putting out long AI agent courses (3 to 6 hours). I could not get reliable per-video view counts for most of the channels named in the brief.

### Cited Findings
- 3Blue1Brown, "Transformers, the tech behind LLMs" (Deep Learning Chapter 5, 27 min, published 1 April 2024): 9.3M views in one listing and 10.1M in another, snapshot dates not given. [rosetta.to topic page](https://rosetta.to/u/3blue1brown/topic/large-language-models/2024); [rosetta.to video page](https://rosetta.to/u/3blue1brown/transformers-the-tech-behind-llms-deep-learning-chapter-5)
- Andrej Karpathy, "Deep Dive into LLMs like ChatGPT" (published 5 Feb 2025): 6,902,379 views per a Substack post (snapshot date not stated). Another listing shows 5.7M (undated, probably older). [pau1 Substack](https://pau1.substack.com/p/llm-deep-dive); [rosetta.to](https://rosetta.to/u/andrejkarpathy/deep-dive-into-llms-like-chatgpt)
- The most-viewed Claude Code tutorial (Nick Saraev) has 2,368,520 views, per an aggregator that indexes about 200 Claude Code videos (2026). The top beginner pick, Edmund Yong's "800+ hours of Learning Claude Code in 8 minutes", has 952,825. Other top videos it lists: Chris Raroque's "I was wrong about Claude Code" and Mikey No Code's "Claude Code Tutorial for Beginners: Build App with AI (2026)" (no counts given). [developereducators.com](https://developereducators.com/best/claude-code/)
- Course-length Claude titles in 2026 roundups include "CLAUDE CODE FULL COURSE 4 HOURS: Build & Sell (2026)". Another roundup lists 40 videos covering "Claude / Claude Code / MCP / Cowork / Skills" (April 2026). [youngurbanproject](https://www.youngurbanproject.com/learn-claude-ai-free-youtube-videos/); [clauder-navi](https://www.clauder-navi.com/en/claude-youtube-videos-2026-04)
- MCP how-to videos are a recurring 2026 genre, often with the year in the title ("Add Your First MCP Server to Claude Code in 2 Minutes (2026)", "Build an MCP Server from Scratch in 2026"). These come in several languages (German, Spanish). No view counts were found. [YouTube](https://www.youtube.com/watch?v=BPPQ2_rCfR4); [YouTube](https://www.youtube.com/watch?v=YKIUt9ytxIE)
- freeCodeCamp's 2026 AI uploads are agent-centred:
  - "AI Agents for Beginners" (July 2026, about 3 h; tokens, temperature, the agent loop, session state)
  - "Agentic AI workflows" (about 2 h; agents vs workflows, evaluation)
  - "Python to autonomous agents" (about 6 h; Python, APIs, FastAPI, LLM integration, tools)
  [freeCodeCamp news](https://www.freecodecamp.org/news/ai-agents-for-beginners/); [freeCodeCamp](https://www.freecodecamp.org/news/how-to-build-agentic-ai-workflows/); [freeCodeCamp](https://www.freecodecamp.org/news/learn-python-and-build-autonomous-agents/)
- Subscriber counts from a 2026 listicle: 3Blue1Brown 8.3M, Two Minute Papers 1.52M, IBM Technology 1.43M, Matt Wolfe 525K, Yannic Kilcher 319K, Wes Roth 318K, All About AI 222K. Company channels: OpenAI 1.98M, Google DeepMind 900K, Anthropic 709K. [usefulai.com](https://usefulai.com/feeds/youtube-channels); [chillframe](https://chillframe.com/blog/best-ai-youtube-channels)

### Inferences
- Two kinds of video get the views:
  - Evergreen fundamentals ("how an LLM or transformer works"), with up to about 10M views each.
  - Tool-specific, year-stamped tutorials (Claude Code, MCP, skills), with up to about 2.4M views each.
- The tool-specific videos go stale within months. Hands-on course topics that combine the two (build an agent while learning how it works) match both kinds.
- The recurring 2026 topics are: coding agents (Claude Code above all), MCP servers, skills, agents for beginners, and the agent loop.

### Gaps
- No verified current view counts were found for the most-viewed AI videos of Fireship, Tech With Tim, Krish Naik, CampusX, Sentdex, AI Jason, Matthew Berman, Dave Ebbelaar, Sam Witteveen or StatQuest. Searches did not return them, and YouTube was not queried directly.
- No view count was found for Karpathy's "Let's build GPT" or freeCodeCamp's 2026 agent courses.

## Q2. Which GitHub repos for learning AI are most starred?

### Takeaway
microsoft/generative-ai-for-beginners is the most-starred course-style repo (about 123 to 124K stars, November 2026), followed by rasbt/LLMs-from-scratch (about 108K). The most-starred AI repos overall are agent products and "skills" packs, not courses: OpenClaw (about 395K), superpowers (about 329K), Hermes Agent (about 262 to 267K), andrej-karpathy-skills (about 207K, May 2026). MCP lists are around 83 to 91K.

### Cited Findings
- From the GitHub-Ranking-AI snapshot of 8 November 2026 [yuxiaopeng/Github-Ranking-AI](https://github.com/yuxiaopeng/Github-Ranking-AI):

  | Group | Repo | Stars |
  |---|---|---|
  | Learning | generative-ai-for-beginners | 123,120 (66,080 forks) |
  | Learning | LLMs-from-scratch | 107,994 |
  | Learning | hello-agents (Chinese agents tutorial) | 86,386 |
  | Learning | Prompt-Engineering-Guide (now also covers context engineering, RAG, agents) | 79,898 |
  | Learning | annotated_deep_learning_paper_implementations | 67,723 |
  | Learning | awesome-generative-ai-guide | 30,179 |
  | Learning | GenAI_Agents | 24,867 |
  | Awesome list | awesome-llm-apps (agent and RAG app examples) | 144,146 |
  | Agents and platforms | openclaw | 394,171 |
  | Agents and platforms | hermes-agent | 261,593 |
  | Agents and platforms | n8n | 209,803 |
  | Agents and platforms | AutoGPT | 187,937 |
  | Agents and platforms | ollama | 186,320 |
  | Agents and platforms | transformers | 168,647 |
  | Agents and platforms | dify | 160,649 |
  | Agents and platforms | langflow | 156,437 |
  | Agents and platforms | langchain | 149,190 |

- generative-ai-for-beginners had 124,497 stars on 29 Nov 2026 and 112,628 about 67 days earlier, so it gained about 12K in two months. ai-agents-for-beginners had 81,184 stars and mlabonne/llm-course 80,661 (November 2026 table). The same 29 Nov list has OpenClaw at 395,409, superpowers at 329,165 and Hermes Agent at 266,785. These figures are from search-result summaries of [bitdoze](https://www.bitdoze.com/top-ai-github-repos/), [whatstrending.ai](https://whatstrending.ai/repos) and [juanbretti blog](https://blog.juanbretti.com/en/posts/2026-07-06_popular_github_repos_learning_ai/). I did not fetch those pages to confirm which page gave which number.
- Firecrawl's list, dated 26 May 2026 [Firecrawl](https://www.firecrawl.dev/blog/best-github-repos):
  - Skills packs: andrej-karpathy-skills (a Claude Code CLAUDE.md skill that followed Karpathy's January 2026 post) at 207K, agent-skills (Addy Osmani) at 90.1K, awesome-claude-skills at 73.4K.
  - Karpathy's nanochat (LLM training repo) at 57.5K.
  - developer-roadmap at 365K.
- MCP repos [Star History](https://www.star-history.com/punkpeye/awesome-mcp-servers); [dev.to](https://dev.to/nishilbhave/awesome-mcp-servers-65-ranked-by-whats-maintained-2026-17l0); [mcp-servers-hub](https://cdn.jsdelivr.net/gh/apappascs/mcp-servers-hub@main/README.md):
  - punkpeye/awesome-mcp-servers: 91.4K stars, global rank #141 (25 July 2026), up from 84,123 on 3 April 2026.
  - modelcontextprotocol/servers: 82,844 (April 2026).
  - Anthropic archived 13 of its 20 original reference servers in 2025.

### Inferences
- Course-style repos are still growing fast (generative-ai-for-beginners added about 6K stars a month in autumn 2026). The "from scratch" style (LLMs-from-scratch, nanochat, hello-agents) is strong.
- Developers' attention in 2026 moved to agent harnesses and skill packs (OpenClaw, superpowers, Hermes, Karpathy skills). Skills and agent configuration (CLAUDE.md, skill files) is a new, starred topic that few courses teach yet.
- LangChain (about 149K) still has a large star base. AutoGPT (about 188K) is a legacy star count, not current interest (see Q5).

### Gaps
- No current star counts were found for karpathy/nanoGPT, Hugging Face course repos (beyond transformers), microsoft/ML-For-Beginners, crewAI, AutoGen or LangGraph.
- I did not open the bitdoze, whatstrending.ai and juanbretti pages to check their 29 November numbers.

## Q3. Which topics dominated developer discussion in 2025 and 2026?

### Takeaway
- 2025 was "the year of agents" and MCP.
- In 2026 the conversation moved to:
  - coding agents (Claude Code above all, then Codex, Cursor and Gemini CLI)
  - the "harness" around agents (context engineering, loop engineering, permissions, evals)
  - skills as the unit of agent capability
  - forward deployed engineering in the enterprise
  - local open-weight models (Qwen, Kimi, GLM, Gemma) on r/LocalLLaMA
- Developers use agents more each year but trust them less. Accuracy, security and lost context are the top complaints.

### Cited Findings
- The AI Engineer World's Fair 2026 recap (Latent Space, 14 July 2026) names five trends [Latent Space](https://latent.space/p/aiewf26trends); [dev.to repost](https://dev.to/latentspace/5-trends-that-defined-ai-engineering-at-worlds-fair-2026-5dj6):
  1. Attention shifts from agents to the harness around them: workflows, context, permissions, evaluation, state (citing Lilian Weng's 2026 essay).
  2. "Loop engineering", with humans in an outer loop. Dex Horthy: "the hype is outrunning the discipline."
  3. AI engineering in the enterprise, with forward deployed engineers. FDE got its own track.
  4. Coding agents replace IDEs as the developer interface (Claude Code, Codex, Gemini CLI, Cursor, Warp).
  5. Agent platforms built around skills, Markdown instruction files loaded on demand, with warnings about "skills hell".
- Secondary recaps describe the week's message as "evals, evals, evals", with skills as "the must-have unit of capability". [Latent Space search result / LinkedIn recaps](https://latent.space/p/aiewf26trends)
- Stack Overflow Developer Survey 2025 (July 2025) [Stack Overflow blog](https://stackoverflow.blog/2025/07/29/developers-remain-willing-but-reluctant-to-use-ai-the-2025-developer-survey-results-are-here/); [survey site](https://survey.stackoverflow.co/2025/); [The New Stack](https://thenewstack.io/23-of-devs-regularly-use-ai-agents-per-stack-overflow-survey/); [InfoWorld](https://www.infoworld.com/article/4031673/):
  - Use of AI agents: 31% use them (14.1% daily, 9% weekly, 7.8% monthly or less), 17% plan to, 38% do not plan to.
  - Among agent users: 69% report higher productivity, but only 36 to 38% say code quality improved (the two outlets disagree).
  - Concerns: 87% worry about accuracy, 81% about security and privacy.
  - Tools agent users rely on: ChatGPT 82%, GitHub Copilot 68%, Gemini 47%.
- A Stack Overflow pulse survey in April 2026 put agent use at 59% and Claude Code usage up from 41% to 55%. This is a different measure from the 2025 annual survey. [Stack Overflow blog, Sept 2026](https://stackoverflow.blog/2026/09/30/getting-ready-for-2026-results-a-look-back-on-developer-survey-findings/)
- JetBrains [JetBrains Research](https://blog.jetbrains.com/research/2026/04/which-ai-coding-tools-do-developers-actually-use-at-work/); [JetBrains 2025 report](https://blog.jetbrains.com/research/2025/10/state-of-developer-ecosystem-2025/); [Le Monde Informatique](https://www.lemondeinformatique.fr/actualites/lireamp-85-des-developpeurs-utilisent-regulierement-l-ia-98280.html):
  - 2025 survey: more than 24,500 responses; about 85% use AI tools regularly (secondary source).
  - January 2026: 74% had adopted specialised AI developer tools.
  - May to July 2026 wave: 90% of professional developers use AI coding agents at least weekly, 68% daily.
  - Claude Code is "the de facto standard" with 39% adoption at work.
  - These figures come from search-result summaries; the August 2026 JetBrains page returned HTTP 403.
- Other 2026 industry surveys [Temporal](https://temporal.io/reports/state-of-developement-2026); [DigitalOcean Currents Feb 2026](https://www.digitalocean.com/currents/february-2026); [AI Engineer / Amplify](https://www.ai.engineer/talks/RGe6EjucbzI-2026-state-ai-engineering); [Anthropic 2026 State of AI Agents](https://resources.anthropic.com/2026-state-of-ai-agents):
  - Temporal: 49.1% of engineers say agents are "in production" or "core to how they ship".
  - DigitalOcean: 49% name inference cost as a top challenge.
  - AI Engineer / Amplify: about two-thirds name hallucination or losing context mid-task as their biggest frustration with agents.
  - Anthropic (vendor report): 80% of organisations report measurable ROI from agents.
- The State of AI Report 2026 (Air Street, autumn 2026), as cited second-hand: developers who learned a new library with AI scored 50% on a no-AI quiz, versus 67% for those who learned without AI. Not verified at stateof.ai. [LinkedIn citation](https://cn.linkedin.com/in/jichun46)
- Hacker News [Show HN analysis, May 2026](https://dev.to/sab0tajue/i-scraped-every-show-hn-post-from-may-2025-to-may-2026-that-crossed-200-points-and-ran-a-5303); [mjtsai](https://mjtsai.com/blog/2026/01/01/the-year-in-llms-2025/); [gonzoml](https://gonzoml.substack.com/i/183699203/x-what-else); [HN clustering 2025](https://lincolnmaxwell-com.pages.dev/p/clustering-hackernews-2025):
  - Show HN posts over 200 points, May 2025 to May 2026: of 334 posts, about 50 (about 15%) had AI, LLM, Claude or agent terms in the title (AI 20, LLM 11, Claude 10, agent 8, MCP 3).
  - The top Show HN of that year was "Gemini Pro 3 imagines the HN front page 10 years from now" (3,346 points).
  - Other popular AI posts: "Kitten TTS, 25MB CPU-only open-source TTS" (1,003 points) and "I built a tiny LLM to demystify how language models work" (915).
  - Simon Willison's "2025: The Year in LLMs" reached 869 points on 1 January 2026.
  - A 2025 newsletter review called 2025 "the year of agents (and somewhat multi-agents)" and noted that MCP moved to the Linux Foundation's Agentic AI Foundation in December 2025.
  - DeepSeek dominated HN in 2025, with several clusters of its own.
- Reddit [viralhunt](https://viralhunt.io/reddit/communities/localllama); [reddtrends](https://www.reddtrends.com/r/localllama); [Latent Space April 2026](https://latent.space/p/ainews-top-local-models-list-april/):
  - r/LocalLLaMA has about 850.3K members (mid-2026 snapshot).
  - Top posts in a week of August 2026: "Kimi K3 weights now released" (about 3.2K points) and the Qwen3.8-27B announcement.
  - Latent Space's April 2026 local-models list highlights Qwen3.5, Gemma4 and GLM-5.1.
- Agent frameworks: commentary in 2026 describes developers leaving LangChain for LangGraph, Pydantic AI, CrewAI, provider agent SDKs or plain code. Reasons given: complexity, breaking API changes, over-abstraction. LangChain had about 2,500 open issues in May 2026. Harrison Chase (February 2026) argues frameworks still matter and positions LangSmith as framework-independent. These sources are mostly blogs and vendors. [futureagi](https://futureagi.com/blog/best-langchain-production-llm-alternatives-2026/); [Towards Data Science](https://towardsdatascience.com/why-ai-engineers-are-moving-beyond-langchain-to-native-agent-architectures/); [Sacra](https://sacra.com/chat/h/4f769ea7-7e0b-45e2-b74c-89ab451cc1af/); [LangChain blog](https://langchain.com/blog/on-agent-frameworks-and-agent-observability)
- Counterpoint on context engineering: an arXiv paper reportedly found that loading lots of context can degrade performance and raise cost by over 20%. Unverified. [Latent Space search summary](https://latent.space/p/aiewf26trends)

### Inferences
- Topics hot enough for hands-on courses in late 2026, with the strongest evidence first:
  1. Coding agents and agentic engineering (Claude Code, Codex): surveys, search volume and YouTube all agree.
  2. Building agents, including the harness: tools, loop, state, permissions.
  3. MCP (building and using servers).
  4. Skills and context engineering.
  5. Evals.
  6. Running local and open-weight models.
  7. Forward deployed engineering. LabBox already has an FDE course, which matches a named 2026 trend.
- Security and trust (accuracy 87%, security 81%) are a large unmet concern. A course on agent safety and prompt injection is a defensible gap, but I found no view or search data on it directly.

### Gaps
- No data was found for A2A, voice agents, computer-use and browser agents, agent memory, GraphRAG, agentic RAG, reasoning models or fine-tuning as discussion volumes.
- No X/Twitter discourse data and no newsletter subscriber counts were retrieved.
- No year-end 2026 top-post lists exist yet for r/LocalLLaMA, r/MachineLearning, r/LangChain or r/AI_Agents, and none were found for HN 2026.

## Q4. Google Trends and search volume, 2024 to 2026

### Takeaway
- Google Trends (worldwide, five-year window to 21 November 2026): "AI agent" is by far the biggest of five buzzwords. It peaked in June 2026 and is now at about 26 to 30% of that peak. Prompt engineering collapsed, vibe coding is holding on, and context engineering is tiny.
- US monthly search volume, October 2026: claude code 368K (peak about 1M in March 2026) has overtaken cursor 246K. codex is 550K, mcp 165K, vibe coding 165K.

### Cited Findings
- Google Trends pull of 23 November 2026, worldwide, weekly, 21 Nov 2021 to 21 Nov 2026. Values were read off the chart, so they are approximate. [DEV Community](https://dev.to/mertmnsh/prompt-engineering-is-fading-vibe-coding-is-holding-on-heres-what-google-trends-shows-32ko)
  - Peak values on a shared scale:

    | Term | Peak |
    |---|---|
    | AI agent | 100 (first half of June 2026) |
    | agentic AI | about 29 |
    | prompt engineering | about 18 |
    | vibe coding | about 9 |
    | context engineering | about 5 |

  - "AI agent" averaged about 30% of its June peak over 27 Sep to 21 Nov 2026 (end point about 26).
  - Current level as a share of each term's March to June 2026 average:

    | Term | Current vs March to June average |
    |---|---|
    | vibe coding | 63% |
    | agentic AI | 38% |
    | AI agent | 35% |
    | context engineering | 26% |
    | prompt engineering | 18% |
    | Python (baseline) | 45% |
    | Excel (baseline) | 79% |

  - Share of the five-term total:
    - Prompt engineering: 55% in Q3 2024, 5% in Q4 2026 (partial quarter).
    - Vibe coding: 0% before March 2025, 11% now.
    - AI agent: about 60% in H2 2026.
    - Context engineering: about 2%.
- Sources disagree on when vibe coding peaked (early March 2026 or first half of June 2026). Both say it has since fallen by about half. One says "vibe coding" still leads "agentic engineering" about 7 to 1 (July 2026). [okaneland](https://okaneland.com/study/is-vibe-coding-dead/); [vibecoder blog](https://blog.vibecoder.me/google-search-trends-vibe-coding)
- MCP: Firecrawl reports a clear resurgence in MCP search interest through H1 2026. A HasData chart for "mcp server" peaked in the week of 14 June 2026 and has declined since. [Firecrawl](https://www.firecrawl.dev/blog/agentic-ai-trends); [HasData](https://hasdata.com/mcp/google-trends)
- US Google Ads monthly search volume, from a Keywords Everywhere dataset published 25 November 2026 [HackerNoon](https://hackernoon.com/people-now-google-their-ai-tools-what-24-months-of-us-search-data-shows):

  | Keyword | Nov 2024 | Oct 2025 | Oct 2026 |
  |---|---|---|---|
  | chatgpt | 45.5M | 124M | 124M |
  | gemini | 2.24M | 13.6M | 30.4M |
  | claude | 550K | 1.22M | 9.14M |
  | claude ai | 673K | 1.22M | 4.09M |
  | codex | 40.5K | 135K | 550K (peak 823K Jun/Jul 2026) |
  | claude code | 720 | 201K | 368K (peak about 1M Mar 2026) |
  | cursor | 110K | 301K | 246K |
  | mcp | 18.1K | 90.5K | 165K |
  | vibe coding | 30 | 110K | 165K |
  | n8n | 18.1K | 246K | 90.5K |
  | github copilot | 60.5K | 74K | 49.5K |
  | deepseek | 22.2K | 1.5M | 1.0M |
  | perplexity | 1.0M | 2.24M | 823K |
  | notebooklm | 823K | 1.5M | 1.83M |
  | leetcode | 246K | 201K | 135K |
  | stack overflow | 40.5K | 33.1K | 33.1K |

- Google Trends, US, 21 October to 21 November 2026 (shared scale) [Cleanrows](https://henryklimes.github.io/cleanrows-site/reports/2026-11-21-ai-tools-search-interest/):

  | Term | Average | Direction |
  |---|---|---|
  | ChatGPT | 83.39 | stable |
  | Google Gemini | 7.61 | +15.69%, the only term clearly rising |
  | Claude AI | 5.03 | stable |
  | Grok | 5.03 | falling |
  | Cursor AI | 0.13 | -29.41% |

  "Claude Code" is the top related query for Claude AI. Rising queries related to Cursor AI include "google antigravity" and "loveable ai".
- Claude Code versus Cursor on Google Trends [zentor](https://zentor.ai/blog/cursor-vs-copilot-vs-claude-code-trends); [DEV Community topics method](https://dev.to/granola2/only-8-of-cursor-searches-are-about-cursor-measuring-ai-tools-with-google-trends-topics-33k8):
  - 90-day average of 59.8 for Claude Code versus 6.5 for Cursor (citing moclaw.ai).
  - Claude Code's peak was 11 times the peak of disambiguated "Cursor AI".
  - Only about 8% of "cursor" searches are about the editor, so raw "cursor" volume overstates it.
  - Year-over-year growth of the query "claude code vs cursor" is given as +380% (Q2 2026) or +128% (about 8,100 a month); the two sources conflict.

### Inferences
- The search interest learners show is rising for:
  - coding agents: Codex up about 4x and Claude Code about 1.8x year over year, though Claude Code is down from its March peak
  - MCP: up 1.8x
  - vibe coding: up 1.5x
- It is falling for:
  - Cursor (down 18%)
  - GitHub Copilot (down 33%)
  - n8n (down 63% from its 2025 high)
  - prompt engineering (in steep decline)
- "AI agent" as a generic term peaked mid-2026 and has cooled about 65 to 70%. The interest has not gone away; it is moving to specific tools and practices.
- Context engineering is big inside the developer community (talks, repos) but tiny in general search. Use it as a chapter or module theme, not as a course title for search traffic.

### Gaps
- No Google Trends or volume data was found for RAG, LangChain, "fine-tuning LLM", A2A or "AI agents course" for 2024 to 2026. Google Trends was not queried directly.
- India-specific trends were not found. They may matter for LabBox's audience.

## Q5. Which topics are fading?

### Takeaway
- Fading:
  - prompt engineering as a standalone skill (search share 55% to 5%)
  - Copilot-style autocomplete (GitHub Copilot searches down; "superseded by coding agents")
  - fully autonomous AutoGPT-style agents (not mentioned at AI Engineer World's Fair 2026)
  - heavy orchestration frameworks such as early LangChain
  - no-code workflow automation hype (n8n searches down 63% from October 2025)
  - Cursor, relative to terminal coding agents
- Vibe coding and generic "AI agent" interest are past their peaks but still large.

### Cited Findings
- Prompt engineering:
  - Its share of five AI buzzwords fell from 55% (Q3 2024) to 5% (Q4 2026).
  - It is at 18% of its March to June 2026 average, the steepest drop of the group. [DEV Community](https://dev.to/mertmnsh/prompt-engineering-is-fading-vibe-coding-is-holding-on-heres-what-google-trends-shows-32ko)
  - The Prompt-Engineering-Guide repo (79,898 stars) now describes itself as covering context engineering, RAG and agents too. [Github-Ranking-AI](https://github.com/yuxiaopeng/Github-Ranking-AI)
- AI Engineer World's Fair 2026 [Latent Space](https://latent.space/p/aiewf26trends):
  - AutoGPT was not mentioned, and removing humans from the loop is now seen as undesirable.
  - Copilot-style autocomplete is described as the 2023 norm, now superseded by coding agents.
  - LangChain-era orchestration (dominant in 2023) was not discussed.
- US search volume, October 2025 to October 2026 [HackerNoon](https://hackernoon.com/people-now-google-their-ai-tools-what-24-months-of-us-search-data-shows):
  - github copilot: 74K to 49.5K
  - cursor: 301K to 246K
  - n8n: 246K to 90.5K
  - deepseek: 1.5M to 1.0M
  - perplexity: 2.24M to 823K
- Cursor AI interest fell 29.41% in the month to 21 November 2026 (US Google Trends). [Cleanrows](https://henryklimes.github.io/cleanrows-site/reports/2026-11-21-ai-tools-search-interest/)
- Vibe coding is down about half from its 2026 peak but still at 63% of its March to June average, the most resilient of the buzzwords. "AI agent" is at about 35% of its spring average. [DEV Community](https://dev.to/mertmnsh/prompt-engineering-is-fading-vibe-coding-is-holding-on-heres-what-google-trends-shows-32ko); [okaneland](https://okaneland.com/study/is-vibe-coding-dead/)
- LangChain sentiment: blogs report developers leaving because of complexity and breaking changes, but this is commentary, not measured. A widely repeated "74% of senior engineers" figure has no cited survey and should not be used. [futureagi](https://futureagi.com/blog/best-langchain-production-llm-alternatives-2026/); [DEV Community](https://dev.to/johalputt/why-you-should-never-use-langchain-03-for-production-ai-apps-in-2026-raw-api-calls-are-30-more-3ki8)

### Inferences
- Courses titled "Prompt engineering" or "LangChain basics" face falling demand. Prompting is better taught as one part of context engineering or agent building.
- Courses tied to one tool rise and fall with the tool (n8n, Cursor). A course on the lasting practice (coding with agents, building MCP servers, evals) with a current tool as the vehicle is safer.
- LangChain still has about 149K stars and a large installed base, so it is "mature and contested", not dead. LabBox's existing LangChain and LangGraph courses still have an audience, but LangChain is no longer a growth topic.

### Gaps
- No direct data was found on fading interest in fine-tuning, RAG or traditional ML/deep learning courses.
- Whether RAG is fading or turning into "agentic RAG" or "context engineering" is not shown by any number found here.
