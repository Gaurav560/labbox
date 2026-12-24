# What the best courses teach and ours do not yet

From the quality test of 24 December 2026: every lab was compared with the five best courses found for its subject
(135 courses; names and links are in `tools/quality_report/data/syllabus/<lab>.json`, the summary in
`reports/LabBox quality report.html`). **Nothing here was built**: new chapters need the owner's decision.

"Core" is the share of the topics that at least half of the compared courses teach and that our lab teaches too (a topic
taught only partly counts half). "First" is the coding agent's suggestion of what to add before the rest.

In total: 68 steps in existing chapters, 88 chapters, and 6 subjects that need several chapters.

| Lab | Core | First |
|---|---|---|
| Build your own AI agent from scratch | 88% | File tools with limits, the thing most people picture when they hear "agent". |
| LangChain | 85% | A tool that calls a real web service, and prompt templates with the chain style (LCEL). |
| LangGraph | 87% | Async graphs. |
| RAG and vector databases | 86% | Reading real files (PDF, tables), and rewriting the question before the search. |
| Agent security | 80% | Attacking the agent with the real tools (PyRIT, garak or promptfoo). |
| Evals and observability | 94% | Improving the prompt from the failures, and changing the model with evidence. |
| Forward Deployed Engineer | 77% | Putting Claimdesk on the customer's machines, and measuring the result in rupees. |
| Spring AI | 80% | When the provider fails (timeouts, retries, a second model), pgvector, and tests with a fake model. |
| LangChain4j | 92% | The same three as Spring AI: failures, pgvector, tests with a fake model. |
| Build MCP servers with Spring AI | 84% | Connecting the finished server to a real host, and MCP in front of an API that already exists. |
| MCP in production | 69% | Really run what chapter 11 ships (image, HTTPS, two copies), and a client that signs in. |
| Python from zero | 71% | while, break and continue in the main lesson, and one HTTP request with its JSON. |
| Java from zero | 73% | while, do-while, break, continue and loops inside loops in the main lesson; inheritance practised. |
| JavaScript from zero | 67% | The loops, switch and ternary move into the main lesson, and real data comes from a server with fetch. |
| Go from zero | 83% | Generics, channel patterns, and a small web service with net/http. |
| Rust from zero | 79% | Traits in depth, and the shared-state step before the capstone. |
| Spring Boot | 81% | A real login with users in a database and tokens; PostgreSQL with Testcontainers; OpenAPI pages. |
| FastAPI | 79% | PostgreSQL with Alembic, related tables, and sign-up with users in the database. |
| Express, a real API | 81% | Express with TypeScript, and putting the API online. |
| SQL from zero | 76% | Four steps: UNION, CSV files with \copy, many-to-many tables, views. |
| Redis in practice | 79% | Failover with Sentinel, and security (ACL users, TLS). |
| Postgres on call | 80% | Failover and pg_rewind, and moving to a new major version. |
| System design: a rate limiter | 86% | Rules as configuration, and scaling the limiter itself. |
| Git without fear | 81% | A real GitHub repository, and steps for cherry-pick and bisect. |
| Linux on call | 74% | SSH, users and sudo, services with systemd, installing software. |
| Docker from zero to ship | 83% | A CI pipeline that builds, scans and pushes the image. |
| Kubernetes from zero | 87% | From a git push to the cluster, with GitOps. |

## AI labs

### Build your own AI agent from scratch (`agent-from-scratch`): 88% of the core topics

- [ ] **File tools with limits: list, read and write files inside one folder, refusing paths outside it** (a chapter). Three of the five benchmark courses build exactly this, and it is what most learners picture when they hear 'agent'. Today every Gearlog tool only reads or writes the team's JSON records.
- [x] **Summarise (compact) old turns in code, not only drop them** (a step). Two courses teach it with code; here the learner writes only the version that forgets. The lab itself calls the summary 'a common next step'. **Added 24 December**: as a step in chapter 5, with a small program (summary.py).
- [x] **When not to build an agent: a plain script or a fixed workflow instead** (a step). The official guide opens with it and the book's first chapter covers it. This lab tells the learner what frameworks add, but never when an agent is the wrong tool. **Added 24 December**: as a step in chapter 3.
- [x] **The same request in OpenAI's newer Responses API** (a step). OpenAI recommends it for new projects, and some of its newest models accept tool calls only there. A learner who opens today's OpenAI docs after chapter 1 meets a different request shape with no warning. **Added 24 December**: as a step in chapter 2, as text: our gateway does not speak that API.
- [x] **Run the evaluation several times and report how often each request passes** (a step). The lab says one run is one sample, but its grader runs each request once. Course B spends over a third of its time on evals. **Added 24 December**: as a step in chapter 8 (repeat.py).
- [x] **How to write the agent's own instructions** (a step). Three courses teach it; here every system prompt is supplied ready-made. **Added 24 December**: as a step in chapter 3 (instructions.py).

### LangChain (`langchain`): 85% of the core topics

- [ ] **Reasoning models: what reasoning effort and reasoning tokens are, what they cost, and which settings stop working** (a step). The lab never mentions them, and from January its own model has to be one. A learner who follows chapter 8 with a current model and its default effort gets an error for temperature.
- [ ] **A tool that calls a real web service, with a timeout and a clear error for the model** (a chapter). All tools here read a Python dictionary. The academy and the best paid course build a web search agent as their first project. A small HTTP service inside the lab would teach the same without open internet.
- [ ] **Prompt templates, few-shot examples and the older chain style, prompt | model | parser (LCEL)** (a chapter). Most LangChain code a learner meets at work, in tutorials and in interviews is written this way, and no lab of the platform explains it.
- [ ] **Loading a real PDF and a web page** (a step). A learner's own documents are rarely .txt files. Course B gives it a whole module, and neither this lab nor rag-vector-databases shows it in Python.
- [ ] **Seeing a run as a trace, with LangSmith or an open tool** (a step). Four of the five courses do this early and use it in every later lesson. Here the learner reads printed messages only, with no pointer to the lab that teaches tracing.
- [ ] **Your own fields in the agent's state, and choosing tools or model at run time** (a chapter). The academy gives these two lessons (Context and State, Dynamic Agents). Here they are single sentences in Go deeper.

### LangGraph (`langgraph`): 87% of the core topics

- [ ] **Async graphs: async nodes, ainvoke and astream, and several slow calls at the same time** (a chapter). A web service that serves many users at once is written this way, and node time limits work only on async nodes. The lab has one sentence; the best rated paid course has a module.
- [ ] **Time limits, error handlers and a clean shutdown for nodes** (a step). A model or service that hangs is the most common failure in production, and chapter 9 only retries errors that are raised. LangGraph 1.2, the version the lab uses, added all three.
- [ ] **Seeing a run: one trace, or LangSmith Studio** (a step). The academy and the best paid course use it from the first lessons, because a graph is hard to debug from printed text. Studio needs a free LangSmith account, so an open tool (Phoenix, already used in evals-and-observability) may suit the lab better.
- [ ] **Helper agents called as tools, and hand-offs between agents, with code** (a step). LangChain stopped maintaining its supervisor package and tells its users to call helper agents as tools instead. The lab builds only the supervisor, and hand-offs are two lines without runnable code.
- [ ] **A tool that calls a live service or a web search, with a time limit and a clear error for the model** (a step). Three of the five courses build one. Here every tool reads local data, so the learner never meets slow, failing or untrusted answers from outside.
- [ ] **Deep Agents beyond files and helpers: skills, long-term memory and a sandbox** (a chapter). The academy has a separate 45-lesson course on Deep Agents, and skills are its way to give an agent know-how only when it is needed. The lab stops at files, one helper and permissions.

### RAG and vector databases (`rag-vector-databases`): 86% of the core topics

- [x] **Fix the question before the search: rewrite it, expand it, and measure whether that helped** (a chapter). A and B both teach it, and it is the direct cure for the lab's own failures (tourists against visitors, jeep against vehicle, cook dinner at the gate). A learner finishes this course without ever hearing of it. **Added 24 December**: as a step in chapter 12, measured before and after.
- [ ] **Read real files: a PDF with headings, a table and a scanned page** (a chapter). Everything here starts from clean Markdown and JSON. Real document assistants start from PDFs, and that is where most of them first go wrong; no lab of the platform teaches it with a task.
- [ ] **Use Qdrant as a real database: a server, data that stays on disk, a payload index, HNSW and quantization settings, and dense plus sparse search in one query; then let the capstone read from it** (a chapter). The course is called RAG and vector databases, yet its only database is an in-memory mode that searches by brute force, and the final service rebuilds its index in memory at every start. **Partly added 24 December**: a collection that stays on disk and an index that follows changed documents are steps in chapter 8; a server, payload indexes and bulk loading stay open.
- [x] **Measure the answers, not only the search: check citations in code and grade a few answers for being supported by their sources** (a step). A, D and E all measure the answer. Here chapter 12 stops at retrieval, so the learner cannot say whether Fieldbook's answers are right. The evals lab goes deep; this course needs one worked step and a pointer. **Added 24 December**: as a step in chapter 12 (sources checked in code, and a judge).
- [x] **Agentic RAG: say what it is and show one example, then point to the LangGraph lab** (a step). Four of the five courses teach it and it is what learners now expect under the word RAG; this lab never names it. **Added 24 December**: as a step in chapter 11, with its price.
- [ ] **Search over images and tables (multimodal RAG)** (a chapter). A, B and E each have a full unit on it and no lab of the platform does; camera trap photos make it a natural fit for this project.

### Agent security (`agent-security`): 80% of the core topics

- [ ] **Attack Berthdesk with the real tools (PyRIT, garak or promptfoo), including jailbreaks and attacks spread over many messages, and put a real guardrail product in front of it** (a chapter). These tools are what a security team uses at work, and Microsoft gives them three of ten episodes. Ours names them and then writes a small suite by hand; every attack is one message long.
- [ ] **Agents that browse or use the computer, with orders hidden in web pages, pictures and screenshots** (a chapter). The fastest growing kind of agent. The best paid course gives it a full topic and a lab; ours has one bullet point, and nothing about images.
- [ ] **Threat modelling, and testing an agent whose code you cannot see** (a chapter). A learner finishes able to fix 24 known holes but has no method for finding the 25th in their own product. Real tests start without the source code.
- [x] **Agent skills as code you install** (a step). Skills are now a common way to extend an agent, and malicious ones have been published in large numbers. Chapter 17 covers packages and models only. **Added 24 December**: chapter 15, the step 'Skills: the same trust, for a whole folder'.
- [x] **Start the sandbox for real** (a step). Chapter 11 checks the container options as text and never runs a container, so the learner does not see an attack fail inside one. The Docker course's machine type can already do this. **Added 24 December**: chapter 11, the step 'A sandbox that runs in this machine' (Landlock; a real container is shown, captured).
- [ ] **Agents acting for a person: narrow, exchanged tokens, and the attacks on the MCP sign-in page** (a chapter). Both the paid course and PortSwigger teach this with labs. Ours stops at the audience check, and mcp-production does not show the attacks either. **Partly added 24 December**: chapter 16 now has the sign-in message by message, exchanged tokens and two attacks to run; the attacks on the sign-in page itself are explained, not run.

### Evals and observability (`evals-and-observability`): 94% of the core topics

- [ ] **Change the model with evidence: run the golden set, the code checks and the judge on a new model against gpt-4o-mini, read what it fixes and breaks, and decide** (a chapter). It is the commonest reason to have evals at all, no chapter does it, and it is about to be real for every learner because gpt-4o-mini is shut down on 14 January 2027. The course already has every tool it needs.
- [ ] **Improve the assistant yourself: write a new prompt from the failures, measure it, read what broke, refine it, measure again** (a chapter). A and B spend their final units on this. Here the improved prompt v2 and the final candidate v3 arrive ready made, so the learner measures improvements but never makes one with the prompt.
- [ ] **Lower the bill at the same quality: a cheaper model first and a stronger one for hard questions, shorter prompts, cached input, each checked by the evals** (a chapter). A has a lesson on it and E a chapter. Chapter 4 finds out what Ledgerline costs and then nobody lowers it.
- [ ] **Use the platform's own evals: put the golden set into Phoenix, run v1 and v2 as experiments, compare them on its screen, label an answer there** (a step). B, C and D all teach this, and it is how most teams work every day. Our learner builds each part by hand but would open Phoenix, LangSmith or Langfuse at a new job and find most of the menu unknown.
- [ ] **One real dashboard: Prometheus reading the Collector's metrics, Grafana showing answer time, cost and pass rate** (a step). The chapter is called dashboards and alerts, but the learner never sees one. No other lab of the platform has a task with Grafana either.
- [ ] **Evals for a coding agent and for answers that come from an image or a long document** (a step). E gives both a place, and learners meet both at work now. A short lesson on what changes (tests as graders, a sandbox, page references) would be enough.

### Forward Deployed Engineer (`forward-deployed-engineer`): 77% of the core topics

- [x] **Measure the result: take the claims of the live weeks, count days to decide and adjuster hours again, compare with 12.2 days and the goal of 5, put it in rupees, and write the one page brief for Meera and her board** (a chapter). Chapter 3 sets a goal for 31 December 2026 and calls it one 'you can win or lose'; the course ends in February and never says whether it was won. A, B and C all end with a result for the customer, and D has a template for it. **Added 24 December**: in chapter 22 (days, hours and rupees against the goal, and a page for the board).
- [ ] **Put Claimdesk on the customer's machines: a container, the customer's server or cloud account and network rules, separate test and production, setup written as code, a way back to the last version** (a chapter). The title says deployed, and A, C, D and the employers all ask for it, but the course has no word about it: Claimdesk is only ever started by hand in the learner's folder. Our Docker and Kubernetes labs cover the tools, not a customer's rules, and Terraform is in no lab. **Partly added 24 December**: a Dockerfile read line by line for the customer's own server is a step in chapter 21; networks, two environments and setup as code stay open.
- [ ] **Read the PDF estimates and the photos** (a chapter). The course's own numbers point here: photos cost 44.6 percent of the adjusters' time (chapter 2), PDF attachments halve the benefit (chapter 20), and the field report lists it as missing (chapter 22). A and D teach it. No lab in Python does.
- [ ] **Company sign-in, roles and the review paper: who may open a claim, a service account per system, what is logged, where the data goes, an off switch** (a chapter). B and C each give this a full module, and it is what stops real pilots at a large company. Here the service answers anybody who can reach it, and the review is two questions in a story. **Partly added 24 December**: the page for the customer's security review is a step in chapter 17; company sign-in and roles stay open.
- [ ] **Get people to use it: map who decides and who can block, train the adjusters, roll out office by office, and measure how often a draft is changed** (a chapter). B has a module on it, C maps the people in its first course, and the employers judge the job by real use. Our lab gives it a few lines in Go deeper steps.
- [x] **Compare two designs for one need (for example rules, a single model call, or an agent) and write a one page decision record** (a step). A, C and D all make the learner defend a design. Here every design arrives already chosen. **Added 24 December**: as a step in chapter 13, with a one page decision record.

### Spring AI (`spring-ai`): 80% of the core topics

- [ ] **Move the course to a current model, and teach reasoning models and reasoning effort** (a chapter). The course's model stops on 14 January 2027. Chapter 3 and its check demand temperature 0.2, but the Spring AI 2.1 docs say GPT-5.2 and GPT-5.4 take temperature only with reasoning effort none and GPT-6.2 not at all. A learner who uses a new model at work meets reasoning effort, which this lab never mentions.
- [ ] **When the provider fails: timeouts, retries, rate limit errors, a clear error to the visitor, a second model** (a chapter). It is the first thing that breaks in a live app. Course A and the reference documentation teach retries, B and C an error handler. The lab has no lesson or task on any of it.
- [ ] **Better RAG: rewrite follow-up questions, filter by metadata, re-rank** (a chapter). The capstone itself shows Atlas failing on a follow-up question and calls the fix the first thing to add after opening day. Learners never build it.
- [ ] **A real database behind the app: pgvector or Qdrant for vectors, JDBC for conversations** (a chapter). All data in the tasks is lost at restart. Courses A, B and C all build search on a real vector database, and A and C also store the conversations in one.
- [ ] **Tests in the build with a fake model, and traces on a dashboard** (a chapter). Java teams expect JUnit tests for this code and a trace of a slow answer; the lab gives each about one sentence.
- [ ] **Speech in and out, and making a picture** (a chapter). Four of the five courses have it, and a museum guide that listens and speaks is a natural fit. The lab names the classes only.

### LangChain4j (`langchain4j`): 92% of the core topics

- [ ] **Move the course to a current model, and teach reasoning effort next to temperature** (a chapter). The course's model stops on 14 January 2027. With its replacement, chapter 10's temperature lesson works only when reasoning is switched off, and the lab gives reasoning models two sentences. Courses A, C and E all teach them.
- [ ] **A person approves before a tool or an agent acts** (a chapter). The lab says 'ask a human before anything that spends money' and never shows how. The workshop has a full step on it, and LangChain4j 1.25 made tool approval a main feature.
- [ ] **When the provider fails: timeouts, retries, and what the passenger sees** (a chapter). It is the first thing that breaks in a live app. The lab has it only in optional steps: the streaming tasks pass an error on, but no task sets a timeout, a retry or a fallback.
- [ ] **Data that survives a restart: pgvector for the index and stored conversations** (a chapter). Three of the five courses build on PostgreSQL with pgvector. In our capstone everything is lost when the app restarts.
- [ ] **JUnit tests with a fake model, then metrics and traces** (a chapter). Four of the five courses teach how to test this code. Here the checks are written for the learner, who never writes a test, and tracing is only named.
- [ ] **Better RAG: rewrite follow-up questions, read PDF files, re-rank** (a chapter). Real documents are PDFs and real users ask follow-up questions. The lab names the classes in one paragraph.

### Build MCP servers with Spring AI (`mcp-servers`): 84% of the core topics

- [ ] **Put MCP in front of a Spring Boot API or database that already exists, with tools for whole jobs instead of one tool per endpoint** (a chapter). This is what a Java team really has to do, and the lab never does it: Opsdesk's data are Java lists inside the server. Tool design gets three sentences in Go deeper. E spends its main project on exactly this, B 13 lessons on a database behind the server
- [ ] **Connect the finished server to a real host (Claude Desktop, VS Code or Claude Code) and watch it call a tool** (a step). The promise of the course is 'any AI assistant can use it', and the learner never sees one do so: a script plays the host. B and E do it early, A has guides for local and remote servers. It needs the learner's own computer, so it can be an optional step
- [ ] **The MCP Inspector on Opsdesk: list the tools, call one, read the messages** (a step). All five courses use it, and it is the first tool every MCP team opens. Here it is named twice, while learners get used to wire.sh and modern.sh, which exist only in this lab. It also has a command-line mode for CI, and shows both revisions
- [ ] **Moving to 2026-07-28 without breaking old clients: what each client sends, how to serve both, how to bring the rollback question back** (a chapter). Chapter 12 turns the new revision on and the learner's own rollback tool vanishes; old clients get an error 400. One paragraph says a team may run both. B has a full lesson on it, A a page on old and new peers
- [ ] **A client that does more than call tools: answers the server's question to the person, reads a resource, uses two servers at once** (a chapter). Chapter 7 makes the server ask, but no learner ever writes the side that answers, so their own assistant of chapters 10 and 14 cannot confirm a rollback. C teaches resources and prompts in the client, B has a Java client that answers
- [ ] **MCP Apps: a tool that shows a small screen in the chat, for example the error-rate chart with a button** (a chapter). It is an official extension, and A, B and D (a whole workshop) teach it; our labs do not mention it. A note that it exists is the least; the pages themselves are HTML and JavaScript, so a full chapter comes after the points above

### MCP in production (`mcp-production`): 69% of the core topics

- [ ] **Really run what chapter 11 ships: build the image of the HTTP server, start it behind HTTPS under its public name, with health checks and two copies; and repair the stdio image** (a chapter). The course is called MCP in production, and nothing is ever deployed: the lesson says the lab machine cannot build images (11:70), and the image it describes would not start. B, C and E all deploy a server. The machines of our Docker course can build and run images
- [ ] **A client that signs in: follow the link from the 401, a person signs in through the browser (PKCE), an unknown client registers, and asks for one more right when it gets a 403** (a chapter). The lab builds only the server's side. After chapter 6 nothing but a shell script gets in, not even the learner's own assistant from the first half, and the wrong link in the 401 went unnoticed because nobody follows it. A and B teach the whole path, and C goes through it on video
- [ ] **When a system behind Opsdesk is slow or down: a time limit, a repeat that does not do the work twice, a circuit breaker, and what the model is told** (a chapter). This is the most common trouble in production, and the lab has nothing on it. B has a whole lesson on safe repeats, E a chapter with a circuit breaker
- [ ] **A shared store (Postgres or Redis) instead of Java maps and a folder, for drafts, jobs and the change stop, with each team seeing only its own rows** (a chapter). The lab teaches that any copy can answer any request, then keeps jobs and the emergency stop in the memory of one copy, so with two copies the stop works on only one of them. B has 13 lessons on a database behind the server
- [ ] **A limit per caller, an audit record of who did what, and jobs that belong to the engineer who started them** (a step). Chapters 5 and 7 promise these for later chapters and they never come. They need only what chapter 7 already built (who is calling). E teaches limits per caller and per team and shows an audit line; the MCP specification asks every server to limit tool calls
- [ ] **Metrics, a dashboard and one alert for tool calls: how many, how many fail, how slow** (a step). Chapter 10 calls this the first dashboard an MCP server needs and leaves it there. B and E teach it

## Languages

### Python from zero (`python-basics`): 71% of the core topics

- [x] **Ask the user a question with input() and use the answer** (a step). All five courses teach it in their first lessons. A learner who finishes this course has never written a program that talks to a person, which is what most beginners expect to do first. **Added 24 December**: as a step in chapter 3; chapter 5 asks again until the answer is a number.
- [x] **Teach while loops, break and continue in the main lesson, with a task, and show a nested loop and enumerate** (a chapter). All five teach while as a core loop. Here it is optional reading, no task uses it, and the capstone asks for continue. **Added 24 December**: as steps in chapter 5 (while, break, continue, a loop inside a loop) and chapter 11 (enumerate, zip); no task of its own.
- [x] **Get data from the web: one HTTP request, then read the JSON that comes back** (a chapter). All five teach it. The course installs requests and never uses it, and JSON gets two sentences. The lab machine has no open internet, so the lesson needs a small server on the machine. **Added 24 December**: JSON as a step in chapter 15, and a request to a small server on the machine as a step in chapter 19; no task of its own.
- [x] **Regular expressions: find and check patterns in text** (a chapter). Four of five teach them, CS50P for a whole week. The course cleans messy text all the way through but never shows this tool, and no other lab teaches it. **Added 24 December**: as a step in chapter 17; no task of its own.
- [ ] **Inheritance, __str__ and properties as a main lesson after the first classes chapter** (a chapter). All five teach inheritance. Here it is three lines that send the learner to the Java course. **Partly added 24 December**: inheritance and __str__ are a step in chapter 16; properties, class methods and a task are still missing.
- [x] **Type hints as a main step, and real use of dates and random numbers** (a step). fastapi-first-api counts on type hints from this course, but they are only in optional steps. Dates and random numbers get one table row each. **Added 24 December**: type hints as a step in chapter 13, dates and random numbers as a step in chapter 17; no task of its own.

### Java from zero (`java-basics`): 73% of the core topics

- [x] **Ask the user a question and use the answer (Scanner now, IO.readln after a move to Java 25)** (a step). All five courses teach it in their first lessons. A learner who finishes this course has never written a program that talks to a person. **Added 24 December**: as a step in chapter 3.
- [x] **Teach while, do-while, break, continue and a loop inside a loop in the main lesson, with a task** (a chapter). All five teach them as core. Here while is optional reading, no task needs it, and a loop inside a loop never appears. **Added 24 December**: in the main lesson of chapter 5.
- [x] **Practise inheritance and abstract classes, and build a class that holds other objects (a library with its books)** (a chapter). Four of the five teach inheritance and abstract classes, and two of them give these topics whole parts. Here inheritance has no task, abstract classes get two sentences, and Shelf never gets a library object that owns its books. **Added 24 December**: as steps in chapters 10 and 11.
- [x] **Dates and random numbers** (a chapter). All five teach at least one of them. A library app that lends for 21 days and fines late books never works out a due date. **Added 24 December**: as a step in chapter 9.
- [x] **Save Shelf's data to a file, and sort a list of your own objects** (a step). The files chapter opens by saying that Shelf forgets everything when it closes, and then never fixes it. Four of five teach writing files and sorting your own objects. **Added 24 December**: as steps in chapters 14 and 16.
- [x] **How to install Java and an editor at home, and run Shelf there** (a step). All five teach it at the start. Without it the learner has to work out alone how to carry on outside the lab machine. **Added 24 December**: as a step in chapter 17.

### JavaScript from zero (`javascript-basics`): 67% of the core topics

- [ ] **A web page: change it with the DOM, react to a click, read a form (as a second part of this course or a follow-up lab)** (several chapters). All five courses teach it. A learner who finishes here has never made anything happen in a browser, the place JavaScript was made for, and no other lab teaches it.
- [x] **Get real JSON from a server with fetch** (a chapter). All five teach it. The async chapter only imitates downloads with timers. The machine has no open internet, so the lesson needs a small server on the machine. **Added 24 December**: as steps in chapter 15 (15-async.md), with a small server on the machine; no task of its own.
- [x] **Teach import and export as the main way to share code, and install and use one npm package, with a task** (a chapter). Four of five teach it, and the lesson itself says that new projects use it. Its reason for using require, that it works without any setup, is no longer special to require. **Added 24 December**: as steps in chapter 12; the tasks still use require.
- [x] **Move while, break, continue, a loop inside a loop, switch and the ternary into the main lesson, with a task** (a chapter). All five teach them as core. Here they are optional reading and no task needs them. **Added 24 December**: as steps in chapters 4 and 5; no task of its own.
- [x] **Random numbers (the shuffle promised in the first lesson), dates and setInterval** (a chapter). All five teach random numbers and three teach dates. The first lesson promises shuffles and the course never writes one. **Added 24 December**: as steps in chapters 8, 11b and 18; no task of its own.
- [x] **How to install Node and an editor at home, with a formatter and a linter** (a step). Three of five teach it. Without it the learner has to work out alone how to carry on outside the lab machine. **Added 24 December**: as a step in chapter 18, for the learner's own computer.

### Go from zero (`go-basics`): 83% of the core topics

- [x] **Generics: type parameters, constraints, a generic function and a generic type, with a task** (a chapter). All five compared courses teach generics, and Go's own slices and maps packages, which this course uses, are built on them. Here they get one paragraph in the last Go deeper step, and chapter 1 promises them in chapter 9, where they do not appear. **Added 24 December**: as a step in chapter 9 (one function for every type), without a task of its own.
- [ ] **A small web service with net/http: a handler, routes, JSON in and out, a test with httptest** (several chapters). Servers are what most people learn Go for. Three of the five courses build one (B ends in a full REST API with SQL and login); this course gives it two lines at the very end.
- [x] **Channel patterns: buffered channels, closing, range over a channel, select with a timeout, context, a worker pool** (a chapter). A, C and D teach these as the core of Go's concurrency, and B teaches channels and select. The lesson stops at send and receive, and leaves the rest to short notes or does not mention it. **Added 24 December**: as two steps in chapter 16 (three workers and a channel that ends; do not wait for ever), without a task of their own.
- [x] **const, named types and iota** (a step). The const keyword is never shown, so a learner finishes the course unable to declare a constant or an enum-style list of values. **Added 24 December**: in chapters 3 and 12.
- [x] **Functions as values and closures, with a task** (a step). Four of the five courses teach closures. A learner needs them for slices.SortFunc, HTTP handlers and goroutines, and here the word closure never appears. **Added 24 December**: as a step in chapter 10 (a function is a value too).
- [x] **Starting your own project: install Go, go mod init, a second package, go get, and writing a file** (a chapter). The course runs inside a ready-made module, so a learner who finishes it has never created one, never split code into packages in a task, and never written a file. **Added 24 December**: as a step in chapter 14 (a project of your own), without a task of its own.

### Rust from zero (`rust-basics`): 79% of the core topics

- [x] **Conversions: From, Into, TryFrom and FromStr, with a task** (a step). Every Rust programmer uses them daily; B, C and D each teach them. The lab's own code calls .into() in four chapters and never says what it does. **Added 24 December**: chapter 18, the step 'One type out of another: From, TryFrom and parse' (no task of its own).
- [x] **Shared state between threads: Arc, Mutex and RwLock, taught before the capstone with a task of its own** (a step). A, B and C treat it as half of Rust concurrency. Here it is a three-line note, and then the capstone hands the learner the finished line. **Added 24 December**: chapter 25, the step 'One value for all threads: Arc, Mutex and RwLock' (no task of its own).
- [ ] **Unsafe Rust and writing macros: what each is for, one small example of each** (a chapter). The Book and Google's course teach both, Rustlings teaches macros, and learners meet both words in the first real project they read. The lab teaches neither.
- [x] **Traits in depth: operator overloading, ordering by your own rule, associated types, implementing Iterator** (a chapter). Four of the five courses teach these. Without them much library code is hard to read. **Added 24 December**: chapter 18, '==, < and + for your own type', with supertraits in Go deeper, and chapter 21, 'An iterator of your own'.
- [x] **Starting your own project: installing Rust, cargo new, cargo add, and reading a line the user types** (a step). The course runs in a ready-made workspace, so a learner who finishes 28 chapters has never created a project or added a crate. **Added 24 December**: chapter 1, 'A project of your own: cargo new', chapter 15, 'Ask the person at the keyboard', and packing a crate in chapter 28.
- [ ] **Async beyond the first step: select!, streams, not blocking the runtime** (a step). A, B and C cover these, and real async services need them; here they are short notes or absent. **Partly added 24 December**: chapter 26 has a step on select! and one on work that blocks; streams would need another crate.

## Web and data

### Spring Boot (`spring-boot-first-api`): 81% of the core topics

- [ ] **A real login: users in a database with hashed passwords, tokens (JWT), rules about whose data a user may see, and CORS for a browser front end** (several chapters). Four of the five courses teach database users and four teach tokens. Here the learner's users sit in memory with plain text passwords. The platform's own FastAPI course already teaches hashed passwords, tokens, rules per user and CORS.
- [ ] **A real database server: run the Shop on PostgreSQL, then test the whole app from HTTP to the table, with Testcontainers explained** (a chapter). A builds on MySQL, B has optional MySQL lessons, and C, D and E test the whole app. The lesson itself says that H2 is not production (26, line 214), yet the learner never leaves it.
- [ ] **API documentation with OpenAPI (Swagger UI), and a second version of one endpoint with the versioning built into Spring Boot 4** (a chapter). Both top paid courses teach both. The document is how front-end and partner teams learn an API, and the lab never mentions one.
- [ ] **One-to-one and many-to-many relations with a join table, for example products and tags** (a step). They are everyday table designs, and the top course gives them 12 projects. The lab stops at one-to-many.
- [ ] **Work outside the request: caching, a scheduled job, an async method, an event** (a chapter). D and the official docs teach all four, a shop needs them early, and the lab teaches none.
- [ ] **AOP: one aspect written by the learner, for example timing every service method** (a step). A, B and C give it a section or a lab, and it is part of the official exam. The lab already explains proxies in chapter 23, so one step would finish the story.

### FastAPI (`fastapi-first-api`): 79% of the core topics

- [ ] **PostgreSQL with Alembic migrations** (a chapter). Four of five courses run on a database server and three teach Alembic. Ours stays on one SQLite file, and its advice for switching does not work as written. **Partly added 24 December**: chapter 12 shows Alembic as a how-to for the learner's own computer, and chapter 21 runs the same app on PostgreSQL in words and commands.
- [ ] **Related tables: relationship attributes, joins and nested answers** (a chapter). Three of five teach it. Almost every real API returns things that belong to other things. **Partly added 24 December**: chapter 13 has a running example with a station for every item; no task yet.
- [ ] **Sign-up, users stored in the database, and the login used in the final app** (a chapter). Three of five teach users in the database. Ours keeps two staff members in a dictionary, and the capstone drops the login for the shared desk key, whose weakness chapter 16 itself explains. **Partly added 24 December**: chapter 17 has a running example in which passengers sign up, stored in the database, and the capstone signs in with tokens; its two staff members still stand in the code.
- [ ] **Putting it online: build the image, run the tests on every push, deploy** (a chapter). Four of five courses teach it, three of them by putting the app on a real server. Ours ends with a checklist and a recipe that is not built. **Partly added 24 December**: chapter 21 has the image, the tests on every push and a Caddyfile to read; nothing is put online.
- [ ] **Async database access** (a step). Two of five teach it. Ours explains async well, then never uses it with the database, where most of the waiting happens.
- [x] **Logging** (a step). Chapter 8 says crash details go to the server's log, and chapter 16 complains that the log cannot say who deleted an item, but the course never sets up a logger. **Added 24 December**: chapter 17, the step 'only your own desk, and a log that says who'.

### Express, a real API (`express-api`): 81% of the core topics

- [x] **Sign-in the way real projects do it: a standard JWT library or cookie sessions with CSRF protection, and a check that a person may change only their own records** (a chapter). All four courses with sign-in use one of these. Ours teaches a hand-made token, lets any signed-in keeper add a harvest to any hive, and leaves POST /apiaries open to strangers to the end of the course. A missing check on each record is the first item on OWASP's list of API risks (2023 edition). **Added 24 December**: as steps in chapters 15 (whose hive is it, the standard token JWT) and 16 (a session cookie, and CSRF).
- [ ] **Express with TypeScript** (a chapter). Three of five courses teach it, and the API course from 2025 is in TypeScript throughout. Ours has one paragraph in the last Go deeper step, and no other lab teaches TypeScript.
- [ ] **One ORM or query builder in code (Drizzle or Prisma), next to the SQL** (a chapter). Four of five courses teach or show one. Ours only lists names.
- [ ] **Putting the API online: build the image, run the tests on push, deploy** (a chapter). Four of five courses put the app on a real host. Ours shows an image recipe that is not run.
- [x] **File uploads: multipart bodies, size and type limits, where files live** (a step). A common need in real APIs, taught in both of the broadest courses, and never mentioned in ours. **Added 24 December**: as a step in chapter 14.
- [x] **Debugging with breakpoints (node --inspect, the editor's debugger)** (a step). Four of five courses teach it. Ours never shows how to stop inside a route and look. **Added 24 December**: as a step in chapter 9.

### SQL from zero (`sql-from-zero`): 76% of the core topics

- [x] **Combining results: UNION, UNION ALL, INTERSECT and EXCEPT** (a step). Four of the five courses teach it (so do SQLBolt and Dataquest), it is a standard interview question, and the lab never mentions it. **Added 24 December**: as a step in chapter 7.
- [x] **Loading a CSV file into a table and exporting a result, with \copy and COPY** (a step). It is the first thing a learner needs to use SQL on their own data. Three of the five teach it; here all data is already in place. **Added 24 December**: as two steps in chapter 10 (loading a list from a spreadsheet; cleaning it and writing one out).
- [x] **Many-to-many relationships with a link table, and an ER diagram of the tables** (a step). Three of the five teach it. Chapter 13 teaches one-to-many design only, so a learner cannot yet model students and courses, or orders and products. **Added 24 December**: as a step in chapter 13, with a drawing of the tables.
- [x] **Views as a real step with a task, and a word on materialised views** (a step). Four of the five give views a section or a chapter, and the official Postgres tutorial does too. Here it is one paragraph in Go deeper. **Added 24 December**: as a step in chapter 13.
- [x] **Cleaning messy text and dates: trim, replace, substring, split_part, date_trunc, to_char** (a chapter). Real data is dirty. Three of the five practise these functions; Safar's data is clean, so the learner never repairs a value or groups by month. **Added 24 December**: as two steps in chapter 4 (text; dates) and one in chapter 10, without a task of its own.
- [ ] **Functions, procedures and triggers** (a chapter). Three of the five have a chapter on them, and no lab of the platform teaches triggers.

### Redis in practice (`redis-in-practice`): 79% of the core topics

- [ ] **Automatic failover and a real cluster: three Sentinels that promote the replica when the primary is stopped, then a small cluster with a redirect and a moved slot** (several chapters). The two operations courses do exactly this by hand. The lab stops at copying data, so the learner never sees an outage end by itself. **Partly added 24 December**: the replica is promoted by hand in chapter 16; Sentinel and a real cluster stay open.
- [x] **Security: a password, an ACL user for the app with only the commands it needs, protected mode, TLS** (a chapter). Three of the five courses teach it, and an open Redis is a classic way to be broken into. The lab has one line on it. **Added 24 December**: as a step in chapter 17.
- [ ] **JSON documents and search with indexes, then a semantic cache, on Redis 8** (several chapters). They have been part of Redis itself since May 2025 and are what the top paid course ends with. The lab names them in one sentence and its Redis 7.4 cannot run them. **Partly added 24 December**: JSON documents and search are a step in chapter 5; a semantic cache stays open.
- [ ] **Modelling an app's data: from a table design to keys, and look-ups built by hand with sets and sorted sets** (a chapter). Three of the five courses give it a section. Here every key name is handed to the learner, so nobody practises the part that is hard at work. **Partly added 24 December**: key design is part of a step in chapter 5.
- [x] **MULTI, EXEC and WATCH, run by the learner with a clash to retry** (a step). Three of the five courses teach it, and it is a standard interview question. The lab keeps it in two Go deeper steps. **Added 24 December**: as a step in chapter 10.
- [x] **Pub/sub and geospatial search, each run once** (a step). Pub/sub is one of the best known features and is only described. Finding the nearest rider would suit Basket and is missing. **Added 24 December**: in chapters 12 (pub/sub) and 5 (nearest places).

### Postgres on call (`postgres-transactions-and-locks`): 80% of the core topics

- [x] **Replace VACUUM FULL with REPACK in chapter 2 (text, task, hint, solution, check message), and use REPACK (CONCURRENTLY) in chapter 14 to give wallets its 20 MB back while recharges continue** (a step). A learner on Postgres 19 is taught a deprecated command, and never learns the biggest new tool for exactly the problem of chapter 14. **Added 24 December**: chapter 2 uses REPACK everywhere, and chapter 14 runs REPACK (CONCURRENTLY) while recharges go on.
- [x] **Failover: promote the replica, point the application at it, bring the old primary back with pg_rewind, and what Patroni automates** (a chapter). The replica is built but never used for the night the primary dies, which is the first thing on-call people are asked. Three of the five courses teach it. **Added 24 December**: chapter 18, the step 'The primary dies: a failover by hand' (Patroni is explained, not run).
- [x] **Moving to a new major version with pg_upgrade, rehearsed on a restored backup, with logical replication as the way with almost no downtime** (a chapter). Three of the five courses have a lesson on it; here it is two sentences in the last Go deeper. Logical replication itself is not taught anywhere on the platform. **Added 24 December**: chapter 20, the step 'The next major version, rehearsed', and chapter 18 publishes and subscribes one table.
- [x] **Alerts and the slow-query log: log_min_duration_statement, auto_explain, a small set of numbers worth an alert, and one dashboard** (a chapter). Every story starts with a pager, but the learner never sees what makes it ring or sets one up. **Added 24 December**: chapter 8, the slow-query log with the plan, and chapter 20, 'What should have rung at 01:45'.
- [x] **A backup tool used for real: pgBackRest (or pg_basebackup --incremental with pg_combinebackup), with retention and a check** (a step). Chapter 17 says these tools do it at scale and stops there; nearly every production team uses one. **Added 24 December**: chapter 17, incremental backups with pg_combinebackup, checked, with retention (pgBackRest is not in the machine).
- [x] **A job queue with FOR UPDATE SKIP LOCKED, and one advisory lock** (a step). Very common in applications, and the lab's locking chapters are the natural place; today it is one paragraph in Go deeper. **Added 24 December**: chapter 11, 'Go deeper: locks you can ask for' (a queue with three workers, and an advisory lock).

### System design: a rate limiter (`rate-limiter`): 86% of the core topics

- [ ] **Scaling the limiter itself: spreading keys over several Redis servers, one key that is too busy, connection pools, a second region** (a chapter). It is the main deep dive of the best free course and what a senior system design interview asks next. Here it is three bullets, and hot keys, pools and regions are absent. **Partly added 24 December**: chapter 5 explains a hot key, connection pools and one Redis per region; several Redis servers need a chapter.
- [x] **Rules as configuration, and changing them while the servers run (polling or pushing)** (a chapter). Three of the five courses teach it, and real limiters are run this way. Pinpoint's limits are constants in Python, so changing one means a restart. **Added 24 December**: chapter 7, the step 'Rules in a file, changed while it runs'.
- [x] **Where the limiter should live: in the app, middleware, a gateway, a sidecar or the edge** (a step). Three of the five courses open with this decision. The lab already runs nginx, so its built-in limit_req could be tried next to the learner's own limiter. **Added 24 December**: chapter 5, the step 'Where should a limiter live?', with nginx's own limiter next to the learner's.
- [x] **Requirements and an estimate before the first line of code: keys, requests a second, latency target, Redis memory** (a step). The lab is sold as system design, and three of the five courses start here. The learner never practises it. **Added 24 December**: chapter 5, the step 'Will one Redis be enough? Do the sum first'.
- [x] **Counting what the limiter refuses, an alert, and a watch-only mode for a new limit** (a step). Two courses teach monitoring and Stripe advises a dark launch for each limiter. Without them nobody can choose a safe number. **Added 24 December**: chapter 10, the step 'The other failure: a limit that is too low' (counting refusals, an alert, watch-only).
- [x] **The leaky bucket as a queue, built once** (a step). It is one of the five standard algorithms in three of the courses. The lab describes it in one paragraph. **Added 24 December**: chapter 4, the step 'The other leaky bucket: requests wait in line'.

## Tools and servers

### Git without fear (`git-without-fear`): 81% of the core topics

- [x] **Say which settings the lab has made, and teach the first-time setup: install, name, email, init.defaultBranch main, and pull.rebase** (a step). Tried on a clean Git 2.53: the lesson's own advice after a rejected push (git pull) ends in 'fatal: Need to specify how to reconcile divergent branches', and git init makes master with a 12-line hint. A learner meets both on day one at home and has never seen them here. **Added 24 December**: as a step in chapter 1 (Git on your own computer), and the pull settings in chapter 9.
- [ ] **A real GitHub or GitLab repository: sign in with a key or token, git remote add origin, push an existing project, open one pull request on the website** (a chapter). Four of the five courses use the real site. Here the server is always a folder, so the learner has never published anything. **Partly added 24 December**: a step in chapter 9 shows, command by command, how to put your own project on a server; a real GitHub page cannot be opened from the lab machine.
- [x] **git cherry-pick, with one task** (a step). Three of the five courses teach it; moving one fix to another branch is everyday work, and the lab never mentions it. **Added 24 December**: as a step in chapter 11, without a task of its own.
- [x] **A conflict in the middle of a rebase, as a task, ending with push --force-with-lease on the learner's own branch** (a step). The rebase chapter stops where the trouble starts; only four lines in Go deeper describe it. **Added 24 December**: as a step in chapter 11, without a task of its own.
- [x] **git bisect as a task** (a step). It is the most impressive answer to 'when did this break?', and the history chapter already has the right story for it. **Added 24 December**: as a step in chapter 3, without a task of its own.
- [x] **Contributing from a fork: upstream remote, keeping the fork current, a pull request across repositories** (a step). Four of the five teach it; it is the only way into open source. **Added 24 December**: as a step in chapter 10, with a second server project to try it on.

### Linux on call (`linux-on-call`): 74% of the core topics

- [ ] **SSH: log in to a second machine with a key, copy files with scp or rsync** (a chapter). The lab promises "a real server you look after", and every real server is reached this way. At least four of the five teach it; ours has two Go deeper paragraphs and no ssh program on the machine. **Partly added 24 December**: signing in with a key, scp and rsync are taught in chapter 13 with recorded sessions; the lab machine has no ssh, so nobody practises it.
- [ ] **Services that really run: start, enable and restart one, then find out from journalctl why another will not start** (a chapter). Chapter 14 checks a unit file and a crontab as text. This is the centre of on-call work, and KodeKloud and SadServers have learners do it on a live machine. It needs a lab machine with systemd. **Partly added 24 December**: chapter 14 takes one start script to a unit, step by step, with a recorded machine that has systemd; the lab machine has none.
- [ ] **Users, groups and sudo: create a person, create a service account, give one admin command** (a chapter). All five touch it. Our learner never has root, so half of a server's daily work cannot be practised at all. **Partly added 24 December**: a new step in chapter 7 creates a person, a group and a sudo rule on a recorded machine; the learner has no root here.
- [ ] **Memory trouble: free, vmstat, iostat, dmesg and the OOM killer** (a chapter). The lab shows a busy processor and a full disk; the third classic night call, a server out of memory, is missing.
- [x] **Installing software with apt, and editing a file with nano or vim** (a chapter). All four teaching courses give each of them its own lesson; ours has one paragraph on apt and no terminal editor. **Added 24 December**: a step on nano in chapter 3 (run in the lab) and one on packages and apt in chapter 12 (for the learner's own computer).
- [ ] **Disks and networks beyond one folder and localhost: mount, fstab and LVM; dig, ping, routes and a firewall rule** (several chapters). All five teach disks and all five teach network faults. Ours never mounts a disk and never talks to another machine. **Partly added 24 December**: adding a disk (chapter 9), names, routes and network faults and a firewall rule (chapter 13), explained with recorded sessions.

### Docker from zero to ship (`docker-start-to-ship`): 83% of the core topics

- [ ] **A CI pipeline that builds, tests, scans and pushes the image on every change** (a chapter). Four of the five courses teach it with GitHub Actions. Ours only mentions CI in deep dives, so a learner finishes 'from zero to ship' having shipped by hand, and no other lab builds an image in CI.
- [ ] **Publish an image to a hosted registry: access token, docker login, private repository, pull it back** (a step). At least four of the five teach it, and it is a daily task at work. Ours pushes only to localhost:5000 and names docker login once (20-registries.md:252).
- [ ] **Put the release on another machine** (a step). A, C and E end with the app running somewhere else. Ours practises everything on one machine, so copying files and secrets over, pulling by digest there and updating it are described but never done.
- [ ] **Build an image for a program that is not Python: a Node or Java service, and a front end with a build step** (a chapter). Every Dockerfile task is Python. A Java or JavaScript learner gets one paragraph on their own case, while C and E have them build several languages.
- [ ] **ENTRYPOINT together with CMD, with its own task** (a step). All five teach it, A as a full section with two assignments. Learners meet it in almost every official image, and ours leaves it to four lines in a deep dive.
- [ ] **A shell inside a container: docker run -it and docker exec -it** (a step). All five teach it in the first lessons, and it is how most people look around in a container. Ours shows it once, in a deep dive.

### Kubernetes from zero (`kubernetes-from-zero`): 87% of the core topics

- [ ] **From a git push to the cluster: a pipeline that builds, tests, pushes and deploys, then GitOps with Argo CD or Flux** (a chapter). B and C teach it from end to end. Ours names it in a few sentences, so every deploy in 25 chapters is typed by hand, and no other lab on the platform fills the gap.
- [ ] **DaemonSets, and API versions with deprecated APIs** (a chapter). The official CKAD v1.37 list names both. Ours teaches neither, while its last chapter says the course covers every CKAD topic, and that exam costs 445 dollars.
- [ ] **Ingress, done by the learner** (a step). Four of the five teach it and CKAD v1.37 asks for it. Ours shows one file and its output, with nothing to run and no task.
- [ ] **A cluster of your own: kind, minikube or k3d on a laptop, and what changes on a managed cloud cluster** (a step). Four of the five teach it, near the start. Ours never names a tool, so a learner who finishes cannot carry on at home or at work without looking elsewhere.
- [ ] **A private registry with a pull secret** (a step). At work, images come from a registry that asks for a password, and a missing pull secret is an everyday reason for ImagePullBackOff. B pushes from its first chapter and C creates the secret; here images are built on the node and never pulled.
- [ ] **Install somebody else's Helm chart: find it, read its values, override them, pin the version, upgrade** (a step). B and C do it, A has practice tests on Helm, and it is the one Helm skill the CKAD list names. Ours is a reading step, because lab machines have no open internet; a small chart repository inside the lab would solve that.
