# Existing courses, tutorials and labs that teach building MCP servers (as of 3 December 2026)

Context for the whole file: the MCP specification changed a lot on 2026-07-28. That revision made the protocol stateless. It removed sessions, the `Mcp-Session-Id` header, the `initialize` handshake, `ping` and SSE resumability. It added `server/discover`, `subscriptions/listen`, Multi Round-Trip Requests (MRTR, which replace server-initiated sampling, elicitation and roots requests), a required `resultType` and cacheable list results. It deprecated Roots, Sampling, Logging, the old HTTP+SSE transport and Dynamic Client Registration (in favour of Client ID Metadata Documents) — [MCP spec changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog.md). Almost every course below was made before this revision, so "is it current with 2026-07-28?" is the main way to tell them apart.

## 1. Which courses exist, and what each one is (platform, author, date, level, length, price, format, SDK, topics, demand)

### Takeaway
There are about 25 notable offerings. The free vendor courses are the canonical starting points: Anthropic Academy (intro and advanced), DeepLearning.AI with Anthropic, Hugging Face, Microsoft's GitHub curriculum and the official modelcontextprotocol.io tutorial. Udemy has the biggest audiences (51k and 67k students on the top two courses). Coursera has the university and IBM programmes. Frontend Masters, Pluralsight, KodeKloud, Scrimba, DataCamp and EpicAI.pro (Kent C. Dodds) have paid developer courses. Only Microsoft's curriculum, a small free GitHub course (TechAura) and some WorkOS and Cloudflare guides clearly cover the 2026-07-28 spec.

### Cited findings

**Official and vendor (free)**

- **modelcontextprotocol.io "Build an MCP server"** (official tutorial, versioned with each spec revision, including a 2026-07-28 edition)
  - What it builds: a weather server with two tools, `get_alerts` and `get_forecast`, connected to Claude for Desktop. It "primarily focuses on tools".
  - Language tabs (8): Python, TypeScript, Java (Spring AI, `spring-ai-starter-mcp-server`), Kotlin, C#, Ruby, Rust (`rmcp`) and Go.
  - The Python tab uses the SDK's `MCPServer` class (the v2 name; older editions used `FastMCP`).
  - Uses the free US National Weather Service API, so it works only for US locations.
  - Sources: [MCP docs, build-server 2026-07-28](https://modelcontextprotocol.io/docs/2026-07-28/develop/build-server.md) (I read the tab list from the page); [search summary of the earlier editions](https://modelcontextprotocol.io/docs/2025-06-18/develop/build-server).
- **Anthropic Academy, "Introduction to Model Context Protocol"** (Skilljar, free; also on Coursera)
  - Creator: Anthropic Academy. Level: beginner. Length: about 4 hours. SDK: Python.
  - Four modules: MCP basics and client-server communication; building and testing a first server with the Inspector; resources, prompts and a complete client; a final assessment.
  - Demand on Coursera: 15,063 enrolled, rated 4.8 from 39 reviews.
  - Not mentioned: auth and deployment.
  - Sources: [Coursera listing](https://www.coursera.org/learn/introduction-to-model-context-protocol). The Skilljar page refused automated access (403), so I could not check that version.
- **Anthropic Academy, "Model Context Protocol: Advanced Topics"** (Skilljar, free; also on Coursera)
  - Length: about 3 hours.
  - Module 1, Core features: sampling, log and progress notifications, roots.
  - Module 2, Transports: JSON message types, STDIO, StreamableHTTP "in depth" and how state works.
  - Module 3: assessment.
  - Prerequisites: Python, async, and basic Server-Sent Events.
  - Demand on Coursera: 5,083 enrolled, rated 4.7 from 13 reviews.
  - No auth module is listed.
  - The things it centres on (sampling, roots, log notifications, session state) are exactly what 2026-07-28 deprecated or removed.
  - Sources: [Coursera listing](https://www.coursera.org/learn/model-context-protocol-advanced-topics); [Anthropic Skilljar page](https://anthropic.skilljar.com/model-context-protocol-advanced-topics) (via search snippet); [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog.md).
  - Conflict: one Coursera listing credits Stephen Grider as instructor, others credit Anthropic Academy ([search results](https://www-cloudfront-alias.coursera.org/learn/model-context-protocol-advanced-topics)).
- **DeepLearning.AI, "MCP: Build Rich-Context AI Apps with Anthropic"** (short course)
  - Teacher: Elie Schoppik, Anthropic's Head of Technical Education. Level: intermediate.
  - Length: 1h38m to 1h58m depending on the page; 11 lessons, 6 code examples.
  - Covers: MCP architecture; a local server with tools, resources and prompt templates built with FastMCP and tested with the Inspector; an MCP client and chatbot; connecting to reference servers; Claude Desktop; remote deployment at the end.
  - Price: free during the platform's beta.
  - Scrimba's comparison calls it "light on production patterns", with no certificate and Python only.
  - Sources: [DeepLearning.AI course page](https://www.deeplearning.ai/alpha/short-courses/mcp-build-rich-context-ai-apps-with-anthropic); [Scrimba comparison, 12 May 2026](https://scrimba.com/articles/best-mcp-tutorials-and-courses).
  - I found no newer DeepLearning.AI course dedicated to MCP. Related: "A2A: The Agent2Agent Protocol" (1h27m, updated 22 April 2026) and an ACP course ([DeepLearning.AI A2A](https://www.deeplearning.ai/alpha/short-courses/a2a-the-agent2agent-protocol)).
- **Hugging Face "MCP Course"** (free, with free certificates)
  - Authors: Ben Burtenshaw (Hugging Face) and Alex Notov (Anthropic).
  - Units: 0 onboarding; 1 fundamentals and architecture; 2 an end-to-end use case; 3 a deployed use case on the Hugging Face ecosystem; 4 bonus partner units (Gradio, Continue, llama.cpp).
  - Pace: about 3 to 4 hours a week, one unit a week. Python and TypeScript.
  - Certificates: one for fundamentals (Unit 1) and one for completion (Units 2 and 3).
  - The introduction page mentions no auth, transport, testing, security or sampling topics.
  - Sources: [HF course intro](https://huggingface.co/learn/mcp-course/unit0/introduction); [Scrimba](https://scrimba.com/articles/best-mcp-tutorials-and-courses) (calls it "text-heavy; no in-browser code editor").
- **Microsoft "MCP for Beginners"** (GitHub, MIT licence, free)
  - Demand: 17.8k stars and 5.7k forks when fetched on 3 December 2026; 15.9k stars on 16 April 2026; 3,899 commits.
  - Code samples: C#/.NET, Java (including a Spring container app), JavaScript, Python, TypeScript and Rust (the Rust sample is a calculator only). Translated into about 50 languages.
  - Chapters 00 to 12:
    - 1.1 "What's Changed in MCP (2026-07-28)"
    - 02 Security, with 2.1 CIMD and DCR authorization
    - 3.1 to 3.15: first server and first client, stdio, HTTP streaming, 3.8 Testing, 3.9 Deployment, 3.11 Simple Auth, 3.13 Inspector, 3.14 client-owned model requests (the page notes that legacy Sampling is deprecated in 2026-07-28), 3.15 MCP Apps
    - 4.1 Pagination
    - 05 Advanced: 5.3 OAuth2 demo, 5.7 Scaling, 5.8 Security, 5.12 Entra ID, 5.15 Custom transport
    - 08 Best practices, including reliability sidecars
    - 09 Case studies
    - 10 Foundry Toolkit workshop
    - 11 a 13-lab PostgreSQL series (multi-tenancy security, semantic search, testing and debugging, deployment, monitoring)
  - No dedicated elicitation module.
  - Source: [GitHub repo](https://github.com/microsoft/mcp-for-beginners); [Star History](https://star-history.com/microsoft/mcp-for-beginners).
  - Weak points noted by Scrimba: no instructor video, no certificate, learners must set their own pace ([Scrimba](https://scrimba.com/articles/best-mcp-tutorials-and-courses)).
- **Linux Foundation / Agentic AI Foundation MCPA certification** (exam only, launched September 2026)
  - US$250 exam only ($495 bundled); online, proctored, multiple choice.
  - Length: 90 minutes in the LF post, 120 minutes in a CSA research note (the sources conflict).
  - Preparation is recommended against the 2026-07-28 spec. I found no official LF training course for it, only third-party study guides.
  - Sources: [LF training blog](https://training.linuxfoundation.org/blog/just-launched-model-context-protocol-associate-mcpa-certification/); [CSA research note](https://labs.cloudsecurityalliance.org/research/csa-research-note-mcpa-certification-governance-20260925-csa/); [Class Central / search snippet on price](https://www.classcentral.com/report/best-mcp-courses/).

**Coursera (paid subscription or audit)**

- **Vanderbilt, "AI Agents with Model Context Protocol" Specialization**
  - Teacher: Dr. Jules White. Three courses, 7 + 19 + 5 = 31 hours, in TypeScript (one course has a Python version).
  - Demand: 8,073 enrolled in the specialization; 4.8 from 8,464 reviews (a programme-wide figure that seems to include his other courses).
  - Covers: designing MCP tool servers for filesystems, databases and APIs, and the agent loop. "AI Security" and "Software Testing" are listed as skills. Auth and deployment are not listed.
  - Source: [Coursera specialization](https://www.coursera.org/specializations/ai-agents-model-context-protocol).
- **IBM, "Build AI Agents using MCP"** (part of the IBM RAG and Agentic AI Professional Certificate)
  - Six instructors. Intermediate, about 9 hours. FastMCP plus LangGraph.
  - Demand: 14,843 enrolled, 4.6 from 72 reviews.
  - Transports: STDIO, Streamable HTTP and the deprecated SSE.
  - Security: permissions, user approval, JSON-schema elicitation, roots.
  - No explicit auth or deployment module.
  - Source: [Coursera course](https://www.coursera.org/learn/build-ai-agents-using-mcp).
- **Other Coursera items** (I did not check the detail of any):
  - "Intro to Model Context Protocol (MCP)" by Maham Codes
  - Packt's "Model Context Protocol Unlocked"
  - "Agentic AI Protocols: MCP, A2A, ACP"
  - Packt's "Design multi-agent AI systems using MCP and A2A"
  - Source: [Coursera search results](https://www.coursera.org/learn/intro-to-model-context-protocol-mcp).

**Udemy** (cheap, the biggest audiences). Figures come from search snippets of the course pages, because Udemy returned 403 to direct fetches:

- "Complete MCP Developer Guide: Agents, Servers & Tools": 67,025 students, 4.5 from 23,493 ratings, Bestseller. Builds a news-summary server. [Udemy](https://www.udemy.com/course/complete-mcp-developer-guide-ai-agents-servers-tools/). (The 23k ratings figure is unusually high for its student count; check the live page.)
- "MCP Crash Course: Complete Model Context Protocol in a Day": 51,172 students, 4.5 from 4,889 ratings, Bestseller. Has a remote server (HTTP/SSE) module. [Udemy](https://www.udemy.com/course/model-context-protocol/).
- "MCP: Build Agents with Claude, Cursor, Flowise, Python & n8n": 6,124 students, 4.6 from 309 ratings. [Udemy](https://www.udemy.com/course/mcp-build-agents-with-claude-cursor-flowise-python-n8n/).
- "Build AI Agents with MCP - TS/PY" (formerly "MCP for devs"): more than 5,800 students, 4.6 from 95 ratings, Highest Rated. [Udemy](https://www.udemy.com/course/mcp-for-devs-master-model-context-protocol/).
- "Model Context Protocol: Build MCP Servers and Clients Python": 806 students, 4.8 from 19 ratings. [Udemy](https://www.udemy.com/course/model-context-protocol-build-mcp-servers-and-clients-python/).
- Others seen but not checked: "Hands-On MCP: Build an MCP Server in Python from Scratch" (SQLite, VS Code with Copilot), "Build MCP Server with TypeScript Beginners Guide", "MCP Masterclass", "Mastering MCP: A Practical Guide". One hands-on course that "covers building, securing and deploying servers" shows "Last updated 11/2026". Sources: [Udemy topic page via search](https://www.udemy.com/topic/model-context-protocol-mcp/); [Class Central snippet](https://www.classcentral.com/report/best-mcp-courses/).
- Eden Marco's "LangChain - Agentic AI Engineering" (19 hours, nearly 50,000 reviews) includes MCP as one part ([Scrimba](https://scrimba.com/articles/best-mcp-tutorials-and-courses)).

**Developer-focused paid platforms**

- **Frontend Masters, "Complete Intro to MCP"**
  - Teacher: Brian Holt (Neon). 27 lessons, 3h51m, rated 4.7. Node/JavaScript.
  - Sections: Introduction (29 min); Creating an MCP Server (1h42m); Issue Tracker server (50 min); SSE and streaming HTTP (12 min); Vibe Coding and MCP Security (32 min).
  - Covers sampling and elicitation, and tests the server over raw JSON-RPC. No auth.
  - Publication date not shown. The site now redirects to master.dev.
  - Source: [master.dev course page](https://master.dev/courses/mcp/).
- **Pluralsight, "Model Context Protocol in Practice"**
  - Teacher: Kamran Ayub (Microsoft solution architect). Intermediate, 1h40m, last updated 4 December 2025.
  - Covers: local and remote servers; tools, resources and prompts; an "MCP Authorization" module with an OAuth flow; hosting and deploying remote servers; distributing local servers; the Inspector.
  - No course-specific rating is shown.
  - Source: [Pluralsight](https://www.pluralsight.com/courses/model-context-protocol-practice).
- **KodeKloud**
  - Free "Crash Course: MCP For Beginners", about 1 hour, taught by Mumshad Mannambeth.
  - "MCP For Beginners" (Python FastMCP and Node.js), with demo labs: a weather server, a server generated from a Postman collection, an Ollama prompts server, Google Calendar (OAuth), a GitHub Actions trigger, Terraform.
  - Transports: STDIO, HTTP and SSE. No dedicated auth module; security only touched.
  - Testing: the Inspector, Postman and Node test patterns.
  - Sources: [KodeKloud course notes](https://notes.kodekloud.com/_llms/courses/mcp-for-beginners.txt); [KodeKloud crash course](https://kodekloud.com/courses/crash-course-mcp-for-beginners).
- **Scrimba, "Intro to Model Context Protocol (MCP)"**
  - Teacher: Maham Codes. 37 minutes, TypeScript/Node, interactive in-browser code.
  - Builds a weather server: tools, resources and prompts, STDIO and Streamable HTTP, Claude Desktop, the Inspector. Has a certificate.
  - Price: Scrimba Pro, $24.50 a month (annual) or $49 a month.
  - No auth or scaling.
  - Also part of the 11.4-hour "AI Engineer Path".
  - Source: [Scrimba](https://scrimba.com/articles/best-mcp-tutorials-and-courses).
- **DataCamp, "Introduction to Model Context Protocol (MCP)"**: builds a currency converter server with FastMCP and a Python client ([DataCamp](https://www.datacamp.com/sv/courses/introduction-to-model-context-protocol-mcp)).
- **EpicAI.pro (Kent C. Dodds), "Epic MCP: From Scratch to Production"** (TypeScript)
  - Self-paced: 142 videos and 47 exercises, $500 as of August 2026, with a private Discord.
  - Live workshop flyer: $300 early bird.
  - Learner notes mention: Inspector, tools, resources and templates, prompts, capability negotiation, tool annotations, structured output, progress and cancellation, OAuth 2.1 (Protected Resource Metadata, WWW-Authenticate), sampling and elicitation, MCP-UI.
  - Sources: [AI Engineer org listing](https://ai.engineer/orgs/epicai-pro); [workshop flyer PDF](https://res.cloudinary.com/epic-web/image/upload/v1765394033/master-mcp.pdf); [learner notes on LinkedIn](https://cn.linkedin.com/in/dedyfo).
- **DAIR.AI Academy, "MCP for Everyone"**: 35 minutes, 8 lessons, Pro tier. A no-code n8n server, connected to ChatGPT and Claude. No auth, testing or deployment ([DAIR.AI](https://academy.dair.ai/courses/building-mcp-servers)).
- **Maven, "Build an MCP Product with AI"**
  - Teacher: Emmanuel Paraskakis. A live 4-hour workshop; next date 21 December 2026.
  - Builds two servers and tests them with MCPJam. Auth not mentioned.
  - Source: [Maven](https://maven.com/emmanuel/build-mcp-product).
- **LinkedIn instructor course, "Unboxing AI: Build a Remote MCP Server from Zero to Deployed with OAuth"**: by Morten Rand-Hendriksen. Seen only on university catalogue mirrors, so I could not confirm it on LinkedIn Learning itself ([UOregon listing](https://mohr.uoregon.edu/classes/unboxing-ai-build-a-remote-mcp-server-from-zero-to-deployed-with-oauth/)).
- **NovelVista corporate "MCP Deep Dive"**: 34 hours, covers OAuth, security and observability; for corporate cohorts ([NovelVista](https://www.novelvista.com/corporate/model-context-protocol-mcp-deep-dive)).

**Free tutorials and video**

- **freeCodeCamp**: a course of about 1 hour on FastMCP by Carlos Leon, "secure agent interfaces", with a bonus on deploying to FastMCP Cloud ([freeCodeCamp](https://www.freecodecamp.org/news/learn-mcp-essentials-and-how-to-create-secure-agent-interfaces-with-fastmcp/)).
- **TechAura "Build MCP Servers"** (GitHub, MIT licence; 0 stars, so no demand yet)
  - 32 lessons in Python on SDK v1 (`FastMCP`). Lesson 25 covers SDK v2 (`MCPServer`) and the 2026-07-28 revision.
  - OAuth 2.1 (lesson 19), Streamable HTTP (lesson 18), tool poisoning and prompt injection (lesson 20), idempotency and dry-run writes (lesson 21), registry publishing with `server.json` (lessons 22 and 23), Inspector and smoke tests (lesson 9), and a capstone.
  - Source: [GitHub](https://github.com/techaurah/build-mcp-servers).
- **Vendor guides with real auth and deployment**
  - Cloudflare: build, test and secure a remote server, and handle OAuth ([Cloudflare docs](https://developers.cloudflare.com/agents/model-context-protocol/guides/)).
  - Render: replace the bearer token with OAuth, about 18 minutes ([Render](https://render.com/tutorials/secure-mcp-server-on-render/oauth)).
  - WorkOS: a stateless 2026-07-28 server with AuthKit as the OAuth 2.1 server, 30 July 2026 ([WorkOS](https://workos.com/blog/build-stateless-mcp-server-2026-07-28-authkit)).
- **YouTube** (view counts could not be read; YouTube pages came back truncated):
  - "MCP Full Course Masterclass 2026: Build and Deploy MCP Server From Scratch": 30 lessons, 2.5 hours, public deployment ([YouTube](https://www.youtube.com/watch?v=UYasOw2JBT4))
  - "MCP - Model Context Protocol End-To-End Course 2026" playlist ([YouTube](https://www.youtube.com/playlist?list=PL6tW9BrhiPTCDteflzehKS6Cn3a79-iCs))
  - "Build an MCP Server in Python (SDK v2)" ([YouTube](https://www.youtube.com/watch?v=zX3pMXmRaPE))
  - NeuralNine's "Coding Your Own Custom MCP Server in Python" ([YouTube](https://m.youtube.com/watch?v=IuZk3j-D_C0))
  - "MCP Course #8 - Build MCP SSE Client & Server, Deploy on Google Cloud" (about 6.2k views, teaches the deprecated SSE) ([YouTube](https://www.youtube.com/watch?v=s0YJNcT1XMA))
  - "MCP Masterclass: Build, Test, Debug & Deploy" ([YouTube](https://www.youtube.com/watch?v=DYUfpc8d7Ak))
  - A ScaleKit video, "Auth for Remote MCP Servers (Step by Step) | OAuth 2.1", reportedly 17,286 views (from a scraped aggregator, unreliable) ([search snippet](https://nps-tissueconverting.valmet.com/tutorial-auth-for-remote-mcp-servers-step-by-step-oauth-2-1-with-scalekit.html)).

**Java items met along the way** (Java has its own researcher):

- The official tutorial has a Spring AI Java tab (`spring-ai-starter-mcp-server`, from spring-ai-examples `spring-ai-mcp-weather`) and a Kotlin SDK tab ([MCP docs](https://modelcontextprotocol.io/docs/2026-07-28/develop/build-server.md)).
- Microsoft's curriculum includes a Java Spring container sample ([GitHub](https://github.com/microsoft/mcp-for-beginners)).

### Inferences
- Demand concentrates in four places: Udemy (more than 100k students across the top two courses), Coursera (Anthropic's two courses about 20k, IBM about 15k, Vanderbilt about 8k), Microsoft's GitHub curriculum (about 18k stars) and the free official tutorial.
- No single paid course clearly dominates on depth. Udemy wins on volume, not on known depth.
- The SDK spread is Python (FastMCP, now `MCPServer` in SDK v2) and TypeScript. Java, C# and Kotlin appear only in Microsoft's curriculum and the official tutorial tabs.
- A course that teaches building servers in a JVM stack, to the 2026-07-28 spec, has almost no direct competition among the courses found.

### Gaps
- I found no MCP-server courses on LinkedIn Learning, O'Reilly, edX, egghead or Codecademy. That may be search coverage rather than absence: O'Reilly video URLs such as [this one](https://www.oreilly.com/videos/model-context-protocol/9781807302979/) appeared without details I could check.
- YouTube view counts for the major channels (for example IBM Technology, NetworkChuck, Tech With Tim) could not be checked.
- The DeepLearning.AI enrolment number is not public.
- I could not read the Skilljar, Udemy and Class Central pages directly (HTTP 403). Udemy figures come from search snippets and may come from different dates.
- For most items, publication dates are not shown on the page.

## 2. What learners praise and complain about

### Takeaway
The complaints I could document are: stale content after spec changes (SSE still taught, pre-2026-07-28 behaviour taught as current); broken setup steps and code (Claude Desktop as an unmentioned prerequisite, imports, CAPTCHA, certificates that fail to load); Udemy "cash-grab" quality; text-heavy formats; and Python only. The praise goes to free, vendor-authored material and to interactive or hands-on formats.

### Cited findings
- **Hugging Face course, open GitHub issues** (39 open):
  - #225 (10 September 2026): Unit 1 to 3 pages "describe pre-2026-07-28 MCP protocol behavior as current (stateless transport, HTTP+SSE deprecation, Sampling/MRTR)"
  - #224 (21 August 2026): outdated endpoint in the Gradio lesson
  - #134 (June 2025): "Course still teaching deprecated SSE transport in Gradio"
  - #135: asks for a Streamable HTTP and CORS lesson
  - #93: "Claude Desktop is an unmentioned prerequisite of unit 3"
  - #114: server malfunction in Unit 2
  - #218: "Wrong test example"
  - #199: "Update Code Imports"
  - #185, #220, #223: certificates down or returning 404
  - #166, #188: CAPTCHA blocks the Unit 1 client in headless or WSL setups
  - Source: [HF mcp-course issues](https://github.com/huggingface/mcp-course/issues).
- **Udemy quality**: a reviewer who tried more than 20 Udemy MCP courses called most of them "rushed cash grabs riding the AI agent hype", with a few excellent ones ([Medium/Javarevisited, via search snippet; page 403](https://medium.com/javarevisited/i-tried-20-mcp-model-context-protocol-courses-on-udemy-here-are-my-top-5-recommendations-for-921440120326)).
- **Udemy as a platform**: Scrimba calls it "the most affiliate-saturated platform" and advises checking update dates and whether MCP is covered in substance ([Scrimba](https://scrimba.com/articles/best-mcp-tutorials-and-courses)).
- **Criticisms collected by Scrimba**:
  - Anthropic intro: Python only, no certificate, no project preview
  - DeepLearning.AI: no certificate, Python only, light on production patterns
  - Hugging Face: text-heavy, no in-browser editor
  - Microsoft: no instructor video, no certificate, self-driven
  - Scrimba's own course: paid, no auth or scaling (Scrimba publishes the comparison, so it is not neutral)
  - Source: [Scrimba](https://scrimba.com/articles/best-mcp-tutorials-and-courses).
- **SSE tutorials**: typical SSE labs are minimal FastMCP servers with `transport="sse"`. One post notes that an SSE server "is just an open HTTP endpoint unless you add auth yourself" ([SSE lab post, 12 August 2026](https://atalupadhyay.wordpress.com/2026/08/12/server-sent-events-in-mcp-building-your-own-remote-server/)).
- **Courses still teaching SSE**: IBM's Coursera course still lists the deprecated SSE ([Coursera](https://www.coursera.org/learn/build-ai-agents-using-mcp)). KodeKloud covers SSE as a transport choice ([KodeKloud](https://notes.kodekloud.com/_llms/courses/mcp-for-beginners.txt)).
- **The spec moved**: a September 2026 commentary says the 2026-07-28 spec fixed "auth friction" and made a server "a normal HTTP workload", so courses that teach sessions or the old auth flow are outdated ([MCP Playground blog](https://mcpplaygroundonline.com/blog/is-mcp-dead-cli-debate)). DCR is now deprecated in favour of CIMD ([MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog.md)).
- **Praise (soft signals)**:
  - High ratings on vendor courses: Anthropic intro 4.8, Advanced 4.7 on Coursera
  - Frontend Masters 4.7
  - Vanderbilt 4.8
  - Learners posting Hugging Face certificates on the quiz Spaces
  - Sources: [Coursera intro](https://www.coursera.org/learn/introduction-to-model-context-protocol); [master.dev](https://master.dev/courses/mcp/); [HF Unit 1 quiz discussions](https://huggingface.co/spaces/mcp-course/unit_1_quiz/discussions/107).

### Inferences
- The weather-server toy is everywhere: the official tutorial, Scrimba, KodeKloud and Microsoft's workshop 10.3. It is US-only and tools-only.
- A course built around one realistic, growing server (like TechAura's "LeadDesk" capstone or Frontend Masters' issue tracker) stands out from this pattern.
- Staleness is the strongest attack surface. Every major free course except Microsoft's predates the stateless revision, and Anthropic's Advanced course centres on features now deprecated.

### Gaps
- I found no Reddit or Hacker News threads specifically reviewing MCP courses; the searches returned unrelated hits. The complaint evidence is mainly GitHub issues, Udemy-review commentary and comparison articles.
- I could not read written Udemy or Coursera review text (pages blocked), so the praise themes are inferred from ratings.

## 3. Which teach security, OAuth, testing, deployment and production concerns, and which stay at "hello world"

### Takeaway
Real coverage of OAuth, testing, deployment and production work exists in very few places: Microsoft's curriculum (the broadest, and current with 2026-07-28), EpicAI.pro (OAuth 2.1 in depth, paid), Pluralsight (an authorization module and deployment), TechAura's free GitHub course (OAuth, security, registry, smoke tests), and the vendor guides (Cloudflare, Render, WorkOS). Everything else is tools, resources and prompts, plus the Inspector and Claude Desktop, with at most a remote-deploy lesson.

### Cited findings
| Course | OAuth / auth | Security (injection, tool poisoning) | Testing | Deployment | Current with 2026-07-28? |
|---|---|---|---|---|---|
| Microsoft MCP for Beginners | Yes: simple auth, OAuth2, Entra ID, CIMD/DCR | Yes (02, 5.8) | Yes (3.8, lab 08) | Yes (3.9, lab 10, scaling 5.7) | Yes (chapter 1.1) — [GitHub](https://github.com/microsoft/mcp-for-beginners) |
| EpicAI.pro (Kent C. Dodds) | Yes, OAuth 2.1 resource server and PRM | Partly (I could not check) | Inspector | "Scratch to production" | I could not check — [ai.engineer](https://ai.engineer/orgs/epicai-pro) |
| Pluralsight (Ayub) | Yes, MCP Authorization module | Not stated | Inspector only | Yes, remote hosting and distribution | No (December 2025) — [Pluralsight](https://www.pluralsight.com/courses/model-context-protocol-practice) |
| TechAura build-mcp-servers | Yes, OAuth 2.1 | Yes, tool poisoning, injection, sandboxing | Yes, smoke tests, gate suite | Packaging, registry | Partly, one lesson on 2026-07-28 — [GitHub](https://github.com/techaurah/build-mcp-servers) |
| Anthropic Intro | No | No | Inspector | No | No — [Coursera](https://www.coursera.org/learn/introduction-to-model-context-protocol) |
| Anthropic Advanced | No | No | No | Transport-level only | No; centres on now-deprecated features — [Coursera](https://www.coursera.org/learn/model-context-protocol-advanced-topics) |
| DeepLearning.AI / Anthropic | No | No | Inspector | Remote deploy at the end | No — [DeepLearning.AI](https://www.deeplearning.ai/alpha/short-courses/mcp-build-rich-context-ai-apps-with-anthropic) |
| Hugging Face | Not mentioned | Not mentioned | Not mentioned | Yes, on HF Spaces | No (issue #225) — [HF](https://huggingface.co/learn/mcp-course/unit0/introduction) |
| IBM (Coursera) | No (permissions only) | Approval, roots, elicitation | Workflow testing | No | No (teaches SSE) — [Coursera](https://www.coursera.org/learn/build-ai-agents-using-mcp) |
| Frontend Masters (Holt) | No | One 32-minute section | Raw JSON-RPC | Local vs remote | I could not check — [master.dev](https://master.dev/courses/mcp/) |
| KodeKloud | Third-party OAuth only | Brief | Inspector, Postman | Brief | No (SSE) — [KodeKloud](https://notes.kodekloud.com/_llms/courses/mcp-for-beginners.txt) |
| Scrimba | No | No | Inspector | No | Unknown — [Scrimba](https://scrimba.com/articles/best-mcp-tutorials-and-courses) |
| freeCodeCamp (Leon) | "Secure agent interfaces" | Some | Not stated | FastMCP Cloud bonus | Unknown — [freeCodeCamp](https://www.freecodecamp.org/news/learn-mcp-essentials-and-how-to-create-secure-agent-interfaces-with-fastmcp/) |
| DAIR.AI, Maven | No | No | MCPJam (Maven) | Publish (Maven) | Unknown — [DAIR.AI](https://academy.dair.ai/courses/building-mcp-servers), [Maven](https://maven.com/emmanuel/build-mcp-product) |
| Official tutorial | No | No | No | No (local Claude Desktop) | Yes — [MCP docs](https://modelcontextprotocol.io/docs/2026-07-28/develop/build-server.md) |
| Cloudflare, Render, WorkOS guides | Yes | Securing guides | Cloudflare "Test a remote server" | Yes | WorkOS yes (30 July 2026) — [Cloudflare](https://developers.cloudflare.com/agents/model-context-protocol/guides/), [Render](https://render.com/tutorials/secure-mcp-server-on-render/oauth), [WorkOS](https://workos.com/blog/build-stateless-mcp-server-2026-07-28-authkit) |

### Inferences
Six production topics are covered thinly or not at all by the free mainstream courses. Together they make a gap a new course can own:
- A stateless 2026-07-28 server, with MRTR in place of sampling and elicitation, and `server/discover`
- OAuth 2.1 with Protected Resource Metadata and CIMD rather than DCR
- Automated testing (unit and contract tests against a server, not just the Inspector)
- Prompt-injection and tool-poisoning defences
- Deployment and observability (OpenTelemetry `_meta` trace propagation is now in the spec)
- Registry publishing

No course found grades learners automatically on a live server (Scrimba runs code in the browser; Microsoft has labs, but they are self-checked).

### Gaps
- I did not check the module-level detail of EpicAI.pro's auth and security content, or of freeCodeCamp's "secure" claims.
- I could not confirm whether Frontend Masters, Scrimba or the Udemy best-sellers have been updated for 2026-07-28.
- No source gives completion rates for any of these courses.
