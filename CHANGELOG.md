# Changelog

## 24 December: full quality test of every lab, and the repairs it led to

Owner (by voice): test every lab against the best courses on the internet, run all its code with the real AI model, make
sure that what a learner writes is accepted, bring everything to the latest version, and pick another model because
gpt-4o-mini is being switched off. What was measured, lab by lab: `reports/LabBox quality report.html`. Why each choice
was made: `DECISIONS.md`. Branch `quality-fixes` (and `design/ukiyo-quality-fixes`), not deployed.

**The platform**

- Many learners at once: with 30 learners opening a lab at the same moment, 23 got an error, because every request tried
  the same free subnet first. The search starts at a random subnet now; 60 at once all start (slowest 3.1 s).
- **Open terminals froze the site** (the live version too): an open terminal held one thread of its worker for as long as it
  was open, and Python gives a worker only processors + 4 of them. On a server with 4 processors the ninth terminal of a
  worker stopped every terminal, Check and lab start of that worker, for good, also after everybody had left (measured;
  the live server has 2 workers). Terminals use the event loop now and hold no thread and no database connection: 100 open
  terminals on 2 workers, each answering in 0.03 s. `tests/test_many_at_once.py`.
- Checks wait in line (`CHECKS_AT_ONCE`, one per processor and worker): 30 learners pressing Check in the same moment all
  got their result, on a very busy computer, and other pages answered in half a second meanwhile. Short waiting work has 64
  threads per worker (`BLOCKING_THREADS`).
- The short language labs gave a check 30 seconds in all, and on a busy computer right answers took up to 44. The limit is 60 now
  (FastAPI 120), and a check that runs out of time says what to do: look for a loop that never ends, or press Check again.
- When Docker itself does not answer for a minute (a server with far too much to do), a Check or a lab start says "All lab
  machines are busy right now. Try again in a minute; your files are safe." Before, the learner read "Internal Server Error".
  And a result that is there is kept when Docker is slow to remove the machine that judged it; the clean-up comes back later.
- A machine that starts, a chapter setup, a check and a tutor's answer hold no database connection while they wait
  (`db.give_back`). A worker has 30, and a page that opens a lab waits in three requests: a class with a slow lab could have
  stopped the whole site for half a minute. Three routes that copied starter files on the event loop do it in a thread now.
- Check after `mvn package`: the jar in `target/` made every later Check fail with "workspace is larger than 20 MB".
  Build folders stay out of the copy now, and the limit is 50 MB with a message that names the largest files.
- The terminal no longer traps a learner in `less`: `PAGER=cat` in every lab machine.
- The AI model: gpt-6-luna for labs, tutor and design grading, gpt-6.1-terra for custom labs. The gateway translates what
  newer models refuse (`max_tokens`, `stop`, penalties, tools with reasoning). 60 calls a minute instead of 20.
- **Many model calls at the same moment ended an AI lab's connection to the model for good** (the live version too). A lab
  machine reaches the gateway through a small relay beside it, which makes one process per call and was allowed 64. The 64th
  call at once ended the relay itself, and every later call failed until the learner opened the lab again. 300 calls fit now,
  Docker starts a relay that ended again within two seconds, and a relay of an earlier release is replaced when its lab is
  opened. `tests/test_llm_docker.py`.
- A learner may use 200,000 tokens a day instead of 50,000. Measured in the newest runs of all AI labs: every command of a chapter once
  costs up to 45,000 (MCP in production, chapter 8), so a second try stopped the model until the next morning. At most 3 rupees a
  day for a learner who uses all of it (`LLM_DAILY_TOKENS`, `DECISIONS.md`).
- The backend says at start-up when a setting names an OpenAI model with an end date (the caption model of Jarvis and the
  image model for covers have one in February 2027).
- The tutor and the design grader answered well with the new model: three tutor questions (no solution given away, also
  when asked for one) and design reviews that gave a strong answer 10 of 10, a weak one 1 of 10 and empty words 0.
- Custom labs: generated checks accept a right answer whose object properties stand in another order, or whose decimal
  number differs in the last digit.
- Base images on current versions, each with its own tag (`images/tags`); every image carries a fingerprint of its
  sources, and a release builds only the images that are missing (`scripts/build_lab_images.sh --missing`). `labbox test-lab`
  writes the same fingerprint when it builds an image, so a release does not build that one again.
- Learners who already started a lab get a release's new versions the next time they open it: untouched starter files
  become today's, the machine is rebuilt from the new image with their own files, a database of an older Postgres starts
  anew (the old files are kept for two weeks). What a learner changed is never replaced. A release fetches new database
  images before it goes live.
- **What a learner types in the Lite editor is never lost** (25 December; an independent review of the pages' code proved five ways to
  lose it, most of them also on the live site): a save that fails is tried again until it works; text that could not be saved waits in the
  browser and comes back with the file, also after a reload, a closed tab or an expired login; the last word before a reload is saved. When a
  command or another window changed the file meanwhile, a line above the text asks which one to keep, and nothing is thrown away before the
  learner has chosen (the question was a browser window before, and Chrome answers those by itself when another tab is in front).
  `frontend/src/drafts.ts`, `e2e/unsaved-text.spec.ts`.
- **VS Code comes back with the machine.** After Stop and Start, and after Reset lab, it went on taking text and saved none of it. It is started
  and loaded again now, also when its pass has run out after two hours; one lost request no longer opens the other editor without a word.
- **The lab page:** Check never judges an old file when the last change could not be saved. The results of a Check make room for the terminal and
  the output that the page points to. Programs in the terminal go on when the learner looks something up in Read mode. The address names the
  chapter and the scene, so a reload stays there. A hint is scrolled into view (its button seemed dead, and it costs XP). The last scene leads to
  the next chapter. In Read mode the big button is Continue until the scene of the task. `e2e/lab-page-details.spec.ts`.
- **An independent review of the server code, before the release** (25 December), found three faults that would have hit learners who
  come back after it, and seven smaller ones. All are repaired, each with a test, and the reviewer's own proofs pass now:
  - One starter file closed with `chmod` (the Linux course teaches it) stopped the whole lab with a server error, at every visit, Reset lab included.
  - Every open page connects its terminal again after a release, and that rebuilt the machine and emptied the database under the learner's
    hands. What runs stays now; it becomes today's when the learner opens the lab or a chapter.
  - If a new database was not ready in time at the first try, the chapter's tables never came back. The server notes it before it removes the old one.
  - The learner's home folder waits on the disk while a machine is replaced: a full disk in between lost it.
  - Two learners whose Kubernetes chapter was being prepared stopped Check for everybody else on their worker (13 seconds in place of 3).
  - An AI answer that a program stops reading in the middle counts in the daily budget (2 million tokens had been sent and none counted).
  - A machine that does not end no longer keeps the round of the safety limits from all others; a release may take longer than an hour.
- **Reset lab failed for good after a container had written into `/workspace` as root**, which `docker run -v ./data:/data` does (also on
  the live site until the next release), and after a folder was closed with `chmod`. Both are emptied now. The editor says who owns such a
  file and how to open it again; it said "Internal Server Error".
- **A release leaves a chapter with the learner's own work together as it is**; only its build file gets the new versions. Before, the files
  they had not touched became today's beside theirs of before, and a finished Java project could stop compiling, with the error in a
  file they had never opened. Measured on finished chapters of the live version where the two rules differ or files are new: 178 of 204
  still pass today's Check, 173 with the rule before. The rest are real faults of the old solutions, and Check names them.
- A learner's own `pom.xml` (three chapters have a task that adds a library to it) would not have been built in the new
  image, which has no internet and no old versions. The release's changes are merged into it now, line by line, and the
  learner's own lines stay; where both changed the same place, the file is left alone (`containers.with_todays_versions`).
  Tried with the finished old files of Java, Spring Boot and MCP in production: all three build in the new images.
- The Node base image could not start Node 26 (a library was missing); its build starts node once now, so such a fault
  stops the build.
- Check results: the disabled "Ask the tutor" button is gone (the working tutor is in the task card).
- Check results: a check that sent a list or a table as its expected or actual value lost its whole result, and the
  learner read "Check could not finish this task" instead of the helpful sentence (Linux, Docker, Kubernetes; also on the
  live site until the next release). Every kind of value is shown now, a result line that cannot be read is logged, and
  `test-lab` fails when a task gets no result at all.
- `test-lab` and the browser test look whether a lab's services (databases, Phoenix) still run at the end. One that ended by
  itself left only an empty Preview tab, and no test said so.
- GitHub's tests before a deploy give every lab that differs from the live site a runner of its own, all at the same time.
  Before, they looked only at the last commit, and tested its labs one after the other on one runner, whose disk could not
  have held the images of a release that changes every lab (`scripts/ci_changed_labs.sh`, `.github/workflows/labs.yml`).
- Tests read image tags from where they are set, so a raised tag no longer makes Docker tests skip themselves.
- `labbox test-lab <lab> --chapters a,b` tests only the named chapters. `--repeat 5` presses Check five times on every right
  answer: a check that depends on luck (chapter 9 of the rate limiter did) refuses a learner now and then, and one test run
  does not see it.
- `npm run test:labs` (frontend) does every chapter of every lab in a real browser, as a learner: opens it, walks through
  every scene, saves the solution, runs its commands in the terminal, presses Check.
- **Postgres on call: chapters 15, 17 and 18 could not be done in the terminal** (also on the live site until the next
  release). The terminal is a login shell, the lab's image is based on Debian, and Debian's /etc/profile gives a login shell
  another PATH: `pgbouncer` and `pg_ctl` were "command not found". The tests ran the same commands through `docker exec`,
  which finds them; only the test in a real browser showed it. Repaired in the image. `labbox test-lab` compares the two
  paths now, for every lab, and runs what a learner runs in a login shell too. The other 31 labs had no such difference.
- A `!` inside double quotes works in the terminal: `python3 -c "print('Hello!')"` ended with "event not found", because an
  interactive bash looks for it in its history (Python from zero, chapter 9, had such a command). Off in both terminals.
- The Preview tab stayed empty for apps that forbid frames, as helmet and Spring Security do by default: the proxy drops
  that rule from the learner's app (who may show the preview is LabBox's own rule, and that one stays).
- A check that runs out of time names the task that never ended; the others say whether they were fine, or what was wrong.
  Before, every task of the chapter read "Timed out". Nothing passes in a run that was stopped.
- **The editor opened the wrong file in 26 chapters** (also on the live site until the next release). LabBox looks for the chapter's
  task in the learner's files, but only read the first 400 files of a lab. In the three largest courses (Agent security from
  chapter 16, Evals from chapter 15, MCP in production from chapter 9) that opened a file of chapter 1; Express chapter 3 and
  Kubernetes chapter 10 opened a neighbour's. The chapter's own folder is searched first now, and a test looks at all 542 chapters.
- A chapter with a service of its own (Phoenix, Postgres, Redis) showed the right file only when that service had started, up to
  half a minute later, and a late answer could push away the file of the step that the learner had opened meanwhile. The file is on
  the screen at once now in both editors (0.06 seconds; the service starts behind it), and the newest wish wins
  (`tests/test_focus.py`; the browser test of VS Code looks at the folder of the open file).
- **A slow answer for the chapter before landed in the chapter on the screen.** On a slow connection a learner who went on quickly
  could read chapter 2's lesson under chapter 3's name; the Lite editor could open the old chapter's file; and a Check that ended
  after another chapter was opened showed its result there and jumped to that chapter's last steps. Each answer now counts only for
  the chapter that asked for it; the result of a Check comes as a short message ("Check of ...: 2 of 2 tasks passed"). The
  leaderboards had the same small fault. New browser tests: `e2e/late-answers.spec.ts` (red on the old pages, green now).
- **A chapter that prepares itself survives a short loss of the connection.** One lost request left a chapter without its tables or
  its practice repository, and the message was gone after a few seconds. The page asks twice more by itself; after a longer loss a
  note stays on the page with Try again (`e2e/server-busy.spec.ts`). After "Reset lab" the Lite editor opens the chapter's file again.
- **Whoever left a chapter on a scene that shows a file kept that file in the editor**, in the Lite editor and in VS Code (also on the
  live site until the next release): for a moment the page looked at the old chapter's scenes and never asked for the new chapter's
  file. The impatient learner below found it. Stop or Reset during a chapter's preparation now gives a calm message, not a server error.
- **A lost lesson stayed lost** (also on the live site until the next release): when the connection was away for longer than two seconds,
  the page stood on "Loading chapter..." until the learner loaded it again. It says so in the lesson's place now, with Try again, and
  asks again by itself every few seconds. A chapter that somebody only skips past no longer prepares itself: ten skipped chapters of
  Postgres made the eleventh wait for up to 40 seconds.
- A new browser test plays an **impatient learner** in every lab: random quick clicks through chapters, scenes, modes, Check, hints,
  questions, terminals, reloads, Stop and Reset (`npm run test:labs -- impatient.spec.ts`; the clicks come from a seed). He types
  words into the open file as well (25 December), and every word must be in exactly one file on the machine at the end. That found two
  faults of the Lite editor: a grey AI suggestion stayed on its line while a shorter file came into the editor (an error in the page), and the
  next chapter's file could open in the middle of a word, so that its second half landed in line 1 of that file. While somebody types, a file
  that the page itself wants only gets its tab now.
- **Quiz battles ask only questions that make sense without their lesson** (25 December). Somebody who had not read the lessons solved all
  1,580 questions: not one answer key was wrong, 192 questions need their lesson and stay out of battles (`labs/.quiz-not-alone.json`;
  `tools/authoring/quiz_alone.py` prints the new ones that nobody has judged yet), and 22 were reworded, most of them because a second option
  could be defended. A question may have 60 words with its options, and there are 20 seconds to answer and 8 to read the explanation (15 and 5
  before; the usual question has 43 words).
- The tutor reads only files inside the learner's own folder, the rule that the rest of the server had already.
- **A program that asked the AI model again after exactly five seconds could stop with "Server disconnected without sending a response"** (also on
  the live site until the next release): the gateway closed an idle connection after 5 seconds, just when many clients still use it. Of 20
  questions sent 5.05 seconds after the one before, as when somebody reads an answer and types "y", 8 ended that way; none of 200 now
  (`llm_gateway.KEEP_OPEN_SECONDS`). The same between Caddy and the backend (a save or a Check could end with 502 in that moment; `release.sh`
  sets `UVICORN_TIMEOUT_KEEP_ALIVE`), and between the Preview tab and a learner's own app.
- **The other pages** (25 December): somebody walked through the whole website as a visitor and as a learner on a phone, a laptop and with the
  keyboard only (44 findings), and somebody else read the pages' code (31). All are repaired in both designs, among them: the quiz's invitation link
  let nobody in, and a battle ended for whoever lost the connection for five seconds; Jarvis's button lay on Continue on a phone; the website
  promised an API key that does not exist yet, and named three different free parts (it is the first five scenes of every course); chapters had
  another number in the menu than in the text; a wrong address says so now, also for a course or a lab that does not exist; the keyboard
  reaches every file, and gets out of the editor and the terminal (Ctrl+M); a laptop at 200% zoom keeps its editor; a half-written question to
  the tutor and the answers of a design review survive a Check, another scene and a reload; a server that restarts no longer sends a signed-in
  learner to the login page. New tests: `site-details`, `keyboard`, `tutor`, `preview-pass`.
- **A second independent reader went through all page changes of the day** and found 15 more (5 medium, none serious), each repaired with a test
  (`e2e/lab-page-review.spec.ts`): a free learner's main button led past the end of the free part into a second paywall; Check in VS Code
  was refused because of a question that only the Lite editor shows; Jarvis opened a course for the first time at the chapter of the course before.
- **VS Code no longer takes the keyboard out of the learner's hands** (25 December; also on the live site until the next release). It took it when it
  had loaded, some seconds after the page, and again when it opened a file. Whoever was typing in the terminal by then lost the end of the command,
  and the letters landed in the chapter's file. A test of the Git course lost "og" and Enter that way. While somebody types on the page (the
  terminal, a question to the tutor), VS Code's focus calls wait now; a click into it, or Tab, gives it the keyboard as before
  (`ide_bridge.js`, `IdePane.tsx`, `e2e/vscode-returns.spec.ts`: 8 of 8 runs green in both designs, red on the old pages).
- **Whoever is in the middle of a chapter when a release changes it can take the new files** (25 December). Such a chapter keeps the learner's folder
  as it is, so the lesson would show other code than they have. The lab page says so now, above the lesson, with two buttons: "Use the new
  files" (their folder moves to `before/`, whole, and today's starter files come in its place) and "Keep mine". Nothing is ever deleted, and passed
  tasks stay passed (`containers.kept_back`, `fresh_chapter`, `POST /api/labs/<lab>/chapters/<id>/fresh`).
- **A chapter's folder has its chapter's number** (25 December). In Python, JavaScript and Java from zero a chapter had joined the middle of the
  course later, and from there on chapter 13 lived in folder `12-...`, with an excuse in the lesson. The folders are renamed. A learner's own folder
  is renamed too, with everything in it, before anything new is copied in (`folder_was` in lab.yaml, `containers.follow_renames`), and the history
  of starter files follows the new name. Tried with the finished chapters of the live version: all still pass today's Check.
- A Check that never reached LabBox says so ("LabBox could not be reached. Look at your internet connection, then press Check again."); it sounded like
  a verdict on the code. A Check pressed after a reload, while the one from before still runs, waits for it and then shows a result.
- `curl http://<a pod's or container's address>` in the terminal of a Docker or Kubernetes lab got "403 Filtered", the words of the package proxy.
  Private addresses are asked directly now (`services.proxy_env`).
- Hints: `validate` refuses a solution line in a hint also when only its last sign is missing (`for _, p := range prices`); ten hints reworded.
- **A removed database container left its volume behind, for ever** (25 December; also on the live site until the next release). The image of Postgres
  asks for a volume, and Docker keeps it when only the container is removed: one for each database that a learner's lab ever had. Two days of tests had left 5,274
  of them. Machines, services, relays and checks are removed together with it now (`services.remove_for_good`; a test on real Docker). What a
  learner keeps lies in folders of its own, never in such a volume. On the server, `docker volume prune` clears the old ones once.
- GitHub can test any branch by hand, without putting it live (`gh workflow run labs.yml --ref <branch>`): every lab that differs from the live site
  on a runner of its own.
- Quiz options may be reordered by a release: a stored wrong pick never switches off the option that is right today.
- Listing machines no longer fails when another learner's machine is removed at that moment.
- A chapter whose setup takes minutes (Kubernetes) says so instead of "a few seconds".
- Pages ask again when a read meets no network or a restarting server for a moment (never for a change).
- "Reset lab" failed now and then in the Docker and Kubernetes labs on a very busy computer (2 of 30 times): a machine with a
  Docker of its own may need longer to end than Docker waits for it. The site asks again now, for up to 14 seconds, and one
  such machine no longer keeps other idle machines running. The same for a start right after a stop (1 of 9 failed): the
  learner read "Could not start your machine". `tests/test_still_ending.py`.
- A learner's break (the machine stops ten minutes after the page closes):
  - Docker and Kubernetes machines came back without Docker from the second break on, in the live version too: dockerd
    met its own old pid file. The machine removes it at every start and starts Docker again if it ever ends. Tested with
    three breaks each.
  - A chapter whose setup keeps programs running (Postgres sessions that hold locks) says `setup_every_start: true`; its
    setup runs again when the learner comes back. Before, the incident was silently gone.
- The Lite editor follows the disk: a file that `git merge`, a formatter or any command changes shows its new text within
  five seconds, and a deleted one closes. Before, the tab kept the old text, and one more keystroke wrote it over the new
  one. If both sides changed, the page asks which text to keep.
- Check finds a result also when the learner's code left its last line open (`print(x, end=" ")`): right code was refused
  with "No result reported".
- Check messages keep their line breaks and may be twice as long: the helpful half of a long message was cut off.
- "Run in terminal" types the command, and the learner presses Enter. Only the first lesson of a lab said so; the page says
  it now the first three times ("Press Enter to run it").
- Preview: when two apps of a lab share a port (the Spring AI lobby screen), the second one could not be picked. The Redis
  lab's documentation page stayed empty, because the app did not know that it runs behind the Preview's address.
- The home page's pictures show today's labs (the old ones were from November, some of labs that no longer exist).
- Drawings: about 60 step drawings with numbers of the old model or of older versions were made again.
- Browser tests, all in `npm run test:labs`: every chapter of every lab done as a learner; the Preview tab and VS Code in every
  lab that has them; "Reset lab" followed by the same chapter once more; long terminal output. `LABBOX_LABS_DIR` takes the
  finished code from another copy of the repository.

**The labs, one line each** (every one moved to today's versions, every lesson command run again, every wrong sentence that was found
corrected; what a whole new chapter would need is in `COURSE_GAPS.md`)

- **Python from zero**: reading input, `while`, type hints, JSON, dates, patterns, a web request, inheritance, virtual environments
  and the debugger as steps where they are needed; 73 different right solutions accepted. Stays on Python 3.12 (`DECISIONS.md`).
- **JavaScript from zero**: Node 26; loops, `switch`, scope, dates, `fetch` and npm in the main lesson; Check no longer refuses an
  object whose properties stand in another order.
- **Java from zero**: Java 25; Check judges each task alone and names the line; reading input, methods, generics, comparators, dates,
  saving to a file and the debugger as steps, each with a small program.
- **Go from zero**: Go 1.27; Check answers in one to three seconds instead of 11 to 13; generics, closures, workers with timeouts and a
  project of your own as steps.
- **Rust from zero**: Rust 1.100.1; serde's withdrawn release replaced; lessons no longer print the answer of the task below them.
- **SQL from zero**: Postgres 19; a chapter's data can be put back at any time (a reset left tables missing); `UNION`, loading a
  file, dates and text, many to many, views and totals that are far too big as fourteen steps.
- **Git without fear**: Git 2.98; the pager no longer traps a beginner; a practice project per chapter; forks, cherry-pick, bisect and
  a rebase conflict.
- **Redis in practice**: Redis 8.12; the benchmark no longer ends the lab's Redis; a password and an ACL user, transactions, pub/sub,
  nearest places, JSON and search; its documentation page opens in the Preview.
- **Express, a real API**: Node 26; a route that stayed open is closed; ownership, JWT, cookies with CSRF, uploads and the debugger.
- **FastAPI**: 0.168; the last chapter let two people claim one item at the same moment: rebuilt.
- **Spring Boot**: 4.2.1 on Java 25; three chapters refused what the lesson itself says; checks test what the task says; nine more
  steps, and the app packed into a Docker image.
- **Postgres on call**: four tasks could not be done in the terminal at all, and one chapter did not open now and then; sizes and
  plans measured again; the last chapters fit the learner's disk space. Check had praised dangerous files: an `UPDATE` that emptied 50,000
  wallets, a table copied without its keys, 50,000 invented wallets, a copy sold as a "tested backup". It runs a file again on slightly changed
  data now, and takes everything back.
- **System design, a rate limiter**: Redis 8.12, k6 2.4; Check refused right answers now and then (it does not any more: every
  right answer, pressed five times); the start script said that a crashed app was running.
- **Linux on call**: a watchdog that also cures a frozen app; every command starts in its own folder. In chapter 14 the learner's files no
  longer just lie there: `systemd-analyze verify` (systemd's own reader, no running systemd needed) says what is wrong with a service file,
  and supercronic runs a crontab line as a normal user while the learner watches. Both are in the image (38 MB).
- **Docker from zero to ship** and **Kubernetes from zero**: Docker comes back after every break; every chapter works when it is
  opened first; k3s 1.37.
- **Your own AI agent from scratch**: a grader that catches wrong answers, a trim that keeps the question, a dry run that saves nothing,
  tools that read files and cannot leave their folder.
- **RAG and vector databases**: a capstone that filters before it cuts; a collection that stays on disk, agentic RAG, better questions
  and checked answers.
- **LangChain**, **LangGraph**, **LangChain4j**, **Spring AI**: today's releases, every answer, count and price captured again with
  gpt-6-luna; tasks that ask for a decision instead of a copy. New steps in all four, for example a PDF as a source and a
  trace of every call (LangChain), a second model when the first fails and tests without a model (Spring AI).
- **Build MCP servers** and **MCP in production**: Spring AI 2.1.1 and Java 25; two lessons that taught unsafe code corrected; checks
  that try the safety rules; the MCP Inspector runs in the learner's own machine.
- **Agent security**: every attack measured again on gpt-6-luna; finished code that was itself unsafe repaired.
- **Evals and observability**: Phoenix, the screen with the traces, ended in every learner's machine right after its start: it runs
  again (23.2). The last chapter follows its own release rules now. The recorded week stays that of gpt-4o-mini, because the experts'
  labels belong to those answers, and the lessons say so; live answers come from gpt-6-luna. OpenTelemetry's new instrumentation. New
  steps: labels and experiments on Phoenix's own screens, a dashboard with two weeks on it, a grader for a coding agent, answers that
  come from a picture or a long document, and a prompt repaired in rounds.
- **Forward Deployed Engineer**: every command runs from anywhere; the log keeps no names; two designs compared, a security review page,
  a runbook written from real failures, the result in days and rupees.

## 10 December: Caddy carries the VS Code and Preview websockets (pre-launch item 3)

- Owner: "go with caddy" (why Caddy and not nginx: `DECISIONS.md`, a new file for important decisions). A websocket to
  `/ide` or `/preview` is checked once by the backend (`GET /api/proxy/auth`: the pass holder's own running machine, on
  VS Code's port or a port the lab opens), then Caddy connects the browser to that machine and carries every message.
  The rule is `deploy/aws/machine_ws.caddy`, imported by `Caddyfile` and `Caddyfile.ide` from the current release.
- Safety: Caddy drops any machine address the browser sends before it asks, and keeps only the app's own cookies (the
  backend's filtered copy), never LabBox's login or passes; a preview app cannot set cookies. The rule runs in a
  `route` block, since Caddy would otherwise rewrite the address before the check. The import is a pattern
  (`machine_ws*.caddy`), so a rollback to a release without the file still starts Caddy (the relay then carries the
  websockets again).
- Idle shutdown: the lab page sends `POST /api/labs/<lab>/active` at most once a minute while the learner types in
  VS Code (both designs), since the backend no longer sees the keys.
- Checked with real parts: Chrome loading a real VS Code through Caddy (both websockets open, the Explorer shows the
  workspace, no error dialog); a real preview app's websocket. Measured: 3,000 echoes cost the backend 0.22 s of CPU
  through the relay and 0.01 s through Caddy; the median round trip went from 0.10 to 0.05 ms.
- Tests: `test_proxy_auth.py` (the backend's answer: own machine only, closed ports, stopped machines, forged passes,
  odd addresses, the IDE address, the typing signal), `test_caddy_machine_ws.py` (the real Caddy, alone and inside the
  live Caddyfile, and the rollback case). The Python relay stays as the fallback for local development and tests.
- LIVE 10 December, about 06:00 IST: deployed (Ukiyo e3a652e5, deploy run 48440677894), then the new Caddyfile
  installed on the server after `caddy validate` (the old one kept as `shared/Caddyfile.before-machine-ws`). Checked
  live: a websocket without a pass gets the backend's 403 through Caddy's check; one naming its own machine is refused.

## 10 December: CI tests every lab the way the server runs it (go-basics and 20 more labs failed only on CI)

- go-basics: its check script copied the hidden test file into the learner's chapter folder and ignored a failed copy.
  It now tests a scratch copy (go.mod and the chapter's folder in /tmp/ws), whoever owns the learner's files.
- The cause on CI: the runner's user is uid 1001, the learner's uid 1000. The backend hands workspace and service files
  to uid 1000 and quietly skips that when it may not, so checks, chapter setups (git-without-fear, linux-on-call),
  Postgres (express-api, sql-from-zero, both Postgres courses) and Redis could not write their files. The live server
  is not affected (its backend runs as `ubuntu`, uid 1000). `scripts/ci_changed_labs.sh` now runs test-lab as root,
  so the hand-over works as on the server.
- CI also builds every base (rust and ai-python were missing) and, first, the lab images other labs start from
  (forward-deployed-engineer for three AI labs, langchain for langgraph, redis-in-practice for rate-limiter, spring-ai
  then mcp-servers for mcp-production). A change to the CI script now tests every lab.
- The first such run: 29 labs green on CI (go-basics, git-without-fear, linux-on-call, the Postgres, Redis and AI labs
  among them). mcp-production (no Dockerfile of its own) is now tested on mcp-servers' image. rust-basics fails for a
  real reason: its pinned serde 1.0.229 was yanked from crates.io (ROADMAP, with a fix plan; the live image is fine).

## 10 December: Kubernetes from zero is complete and listed (25 chapters, 50 tasks, 24 photos)

- Part 4, Exposed and protected (chapters 15 to 19): the Gateway API through Traefik with a canary by weight; RBAC (a
  least-privilege deployer, a read-only dispatcher with a 24 h token, no service account tokens in pods); the
  restricted Pod Security level on every workload and Busboard's own CEL guardrails (a ValidatingAdmissionPolicy
  refusing `:latest` and missing memory limits); NetworkPolicy from default deny to the board's eight doors; disruption
  budgets (a drain that stops at the database), spread, taints and a PriorityClass.
- Part 5, Observe, package and ship (chapters 20 to 24): logs across pods, API 1.3.0 with Prometheus metrics, and an
  alert proven by a drill (FeedStale fired 71 s after the feed stopped); Kustomize (one base, two overlays, a hashed
  ConfigMap that rolls the API by itself); Busboard as a Helm chart, taken over from kubectl with Helm 4's
  `--take-ownership --force-conflicts`, upgraded, rolled back and tested; a BusRoute CRD and a small operator in Python
  (kopf); release day, with `release_check.py` (generated from the grader's own checks) and a drill, as the conclusion.
- Fifteen more photos, 24 in all, each in a concept or history step beside the idea it eases (a thermostat for spec and
  status, triage tags for debugging, a watertight door for network policy, a signal box lever frame for the operator,
  and so on); public domain or Creative Commons, credited.
- Listed: `listed: false` removed; the DevOps track's Kubernetes node is now five nodes, one per part (the last keeps
  the id `kubernetes`); `test_test_lab` covers the lab and skips where Sysbox is missing.
- Measured on the 2 GB machine: k3s about 766 MB, Prometheus 42 MiB, the operator about 90 MiB; the canary is retired
  in chapter 20 to leave room.
- test-lab green for all 25 chapters in one run on one Sysbox machine (about 20 minutes; every starter fails, every solution passes).
- LIVE on labs.telusko.com, 10 December 01:15 IST (Ukiyo 661eda0e; the server rebuilt the lab image).

## 10 December, early morning: Kubernetes from zero, chapters 0 to 14 (Parts 1 to 3, hidden)

- New lab `kubernetes-from-zero` (owner: "yes build it, kubernetes-from-zero is fine"), `listed: false` while built:
  Busboard continued from the Docker course on a one-node k3s cluster in a Sysbox machine, checks inside the machine.
  Busboard 1.1.0's API starts without its database (Kubernetes has no depends_on); chapter 12 ships 1.2.0, whose
  readiness needs only the cache.
- `labbox/kube:v1` fixed after testing under Sysbox at 2 CPUs and 2 GB: the start script reserves the host's extra
  memory and CPUs (allocatable 1.5 GiB and 2 CPUs instead of the host's 15 GiB and 16), socat for port-forward,
  k3s's metrics-server on, k3s restarted if it dies, k3s's Traefik and Gateway API charts copied to /opt/labbox/charts
  (helm installs them offline; tested). Guaranteed pods start (oom_score_adj -997 works under Sysbox), and k3s protects
  itself (-999). Both bases copied to the AWS server.
- Chapters: a first pod and the pause container; the API (HTTP, spec and status, apply, namespaces, labels); inside a
  pod (CrashLoopBackOff, init containers, native sidecars); Deployments; Services and DNS (the real iptables rules);
  ConfigMaps and Secrets; storage; Postgres as a StatefulSet and migrations as a Job; the whole board on a NodePort for
  Preview (30080); probes (a liveness cascade on purpose, then an outage survived); debugging four planted faults;
  requests, limits, OOMKilled, throttling and in-place resize; rolling updates (measured: 2 to 4 of 150 requests lost
  per restart with the defaults, none with minReadySeconds 5) and a bad hotfix stalled and undone; the HPA scaled by
  a crowd; a nightly backup CronJob proven by a restore. Every output captured on the lab image; nine photos.
- test-lab green for chapters 0 to 14 (Sysbox machine on a lab network). Found and fixed on the way: a read-only
  volume at /run/secrets blocks the service account token mount; kubectl run --rm -i loses fast output (the checks
  start a pod and read its log instead); `kubectl get -o json` hides managedFields; docker cp cannot overwrite files
  in a Sysbox machine; a namespace still being deleted refuses new pods (setups wait).

## 10 December, early morning: Docker from zero to ship is listed (24 chapters, 48 tasks, 26 photos, 5 diagrams)

- 18 more photos, 26 in all, each on the concept step whose idea it eases, with a lead sentence that makes the link
  plain: electricity meters (cgroups), safe-deposit boxes (volumes), a railway semaphore (signals), a bus destination
  blind (configuration), Saturn V stage separation (multi-stage builds), an orchestra score (Compose), a stethoscope
  (healthchecks), Salvatore Sanfilippo (Redis), a pit stop (Compose Watch), a breaker panel (limits), a ship's log
  (logs), the robbed Ocean National Bank vault (defence in depth), the Archimedes Palimpsest (deleted secrets), a
  customs X-ray (scanning), a card catalogue (registries), break of gauge at Terowie (platforms), a tape library
  (backups), a Mumbai bus depot (release day). All public domain or CC, credited with their Commons pages.
- Five playing diagrams on photo-free steps: what `docker run` does (ch0), a rebuild after a one-line change (ch6),
  the shell form's ten-second stop ending in 137 (ch7), Compose starting each service once its dependencies are healthy
  (ch12), one pull through the shared Docker Hub cache (ch20). Both designs.
- Docker Hub's pull limits in ch20 checked again: still 100 (anonymous) and 200 (signed in) every six hours.
- The lab is listed (`listed: false` removed), 1,200 minutes; the DevOps track's Docker node became five nodes, one per
  part (the last keeps the id `docker`, which Kubernetes requires). `test_test_lab` covers it and skips where Sysbox is
  missing.
- Deployed: release 3bcb3217 live on 9 December, 21:56 IST (GitHub Deploy, 6 min; lab image rebuilt on the server, 8.9 GB
  disk free after).

## 9 December, night: Docker course chapter 19 (Part 4 complete); Trivy in the lab image

- Chapter 19, scanning and the supply chain: Trivy 0.77.0 (checked against its published SHA-256; the March 2026
  compromise is in the lesson) with its vulnerability database baked into `labbox/docker-start-to-ship:v1` (lab
  machines cannot reach its servers; the frozen database keeps checks stable). The lab image is now 3.15 GB, stored
  once per server. The API's full base had 485 HIGH or CRITICAL findings (162 fixable); slim plus removing pip (which
  vendors setuptools 70.3.0) gives zero. Syft writes a CycloneDX SBOM from a saved image, never the Docker socket.
  test-lab green for chapters 0 to 19.

## 9 December, night: Docker course chapters 15 to 18; root setups on Sysbox machines use HOME=/root

- Chapters 15 (limits and restart policies, a replayed leak), 16 (JSON logs with a request id, log rotation), 17
  (a locked-down API; the docker group is root) and 18 (a "deleted" token found behind a whiteout; build and run
  secrets). test-lab green for chapters 0 to 18.
- Fixed before learners met it: a chapter setup that runs as root in a Sysbox machine inherited the learner's HOME, so
  its docker build left root-owned files in ~/.docker and the learner's next build failed with "permission denied".
  Root setups there now run with HOME=/root (app/lab_setup.py).
- Deployed release 99acc3d3 (chapters up to 16, hidden).

## 9 December, night: Docker from zero to ship, Part 3 (chapters 10 to 14)

- Many containers: user-defined networks and Docker's DNS (only the API published), Compose with five services (feed
  worker 2.0 publishing live arrivals to Redis, an nginx web front; nginx exits on an unresolved upstream without
  `depends_on`), healthchecks and `service_healthy` (`up --wait` in 10.7 s; the API turns unhealthy 15 s after the
  database stops), init scripts against migrations (a `migrate` job; Redis loses a key on `kill -9` without AOF and
  keeps it with AOF), and the development loop (Compose Watch live in 1.2 s, an override file, an included tools file
  behind a profile). test-lab green for chapters 0 to 14. Chapter 5 now frees port 8080 from the chapter 0 prototype.

## 9 December, night: deployed (release a02243be, live 03:56 UTC)

- Live on labs.telusko.com: GST-inclusive prices and invoices, refunds and the refund policy, purchases, custom labs,
  hackathons, the OpenAI tab, Sysbox machines (Docker and Kubernetes engine), the Docker course hidden (`listed:
  false`). The first try failed: the server had no `labbox/docker:v1` base for the hidden Docker course, so release.sh
  stopped; the base was copied from the laptop (`docker save | zstd | ssh ... docker load`, 21 s) and the release
  built the lab image in 26 s. The stuck "wait until live" run was cancelled so the next could start. CI's
  changed-labs job now skips Sysbox labs on runners without Sysbox.

## 9 December, night: Docker from zero to ship, Part 2 (chapters 5 to 9)

- Busboard becomes a FastAPI image: the first Dockerfile and `.dockerignore` (a 126 MB context and a leaked token;
  BuildKit sends only changes after the first build, so the check measures the context with a probe build), the layer
  cache (9.5 s to 0.57 s by order; a pip cache mount), PID 1 and signals (10.13 s and exit 137 to 0.32 s and exit 0;
  zombies that `docker top` cannot see under cgroup v2, removed with `--init`), configuration (ENV defaults, `-e`,
  `--env-file`, ARG and OCI labels; an ARG only rebuilds from its first use), multi-stage builds (1.18 GB to 178 MB,
  tests inside the build). test-lab green for chapters 0 to 9; one more credited photo.

## 9 December, night: Docker from zero to ship, Part 1 (chapters 0 to 4)

- Chapters 1 to 4 written and checked on the learner's own Docker: namespaces and cgroups (an out-of-memory kill;
  `--memory-swap` so it is the same on every machine), images as layers (docker save and tar, tags against digests,
  the Bitnami move of August 2025), debugging (a chapter setup plants two broken boards; Docker 29 has no
  `.NetworkSettings.IPAddress`), volumes (anonymous-volume orphans, Postgres 18+ keeps its data at
  `/var/lib/postgresql` and refuses the old path, read-only with a tmpfs). Three more credited photos. test-lab green
  for chapters 0 to 4. Chapter setups on Sysbox machines wait for the machine's Docker.

## 9 December, night: Docker from zero to ship, chapter 0 (hidden while it is built)

- New lab `docker-start-to-ship` (`listed: false` until all 24 chapters pass): image `labbox/docker-start-to-ship:v1`
  (labbox/docker plus Python and jq for the checks), `runtime: sysbox`, `check.mode: machine`, Preview on 8080.
  Chapter 0, "Why containers exist, and a first run": the problem, containers and VMs, the history from the Ideal X
  (1956) and chroot (1979) to Docker (2013), four credited photos, the Busboard prototype in `python:3.15-slim`, tasks
  run_board_proto and restart_and_edit. Every output captured on the lab image (8 s first run, 0.36 s second, a 10 s
  `docker stop`). test-lab green.
- Fixed before any learner met it: terminals, VS Code, setups and test-lab ran as `1000:1000`, which makes Docker drop
  the learner's other groups, so a Sysbox machine's terminal could not use Docker. `containers.exec_user(lab)` gives the
  plain uid there (other labs unchanged); a test drives a real terminal and runs docker in it.
- Checks and test-lab wait for the machine's ready marker before using its Docker. `capture.sh` starts Sysbox labs.

## 9 December, night: checks inside the learner's machine (`check.mode: machine`), builds reach PyPI

- `check.mode: machine` (needs `runtime: sysbox`): the chapter's checks run as root inside the learner's own running
  machine, against the containers and images they made with their own Docker. The tests are streamed in (tar over the
  exec's stdin; Docker's put_archive is unreliable under Sysbox) to /check/tests (mode 700), the learner's folder is
  the working directory, one check at a time per machine, removed afterwards. `labbox test-lab` tests such labs like
  live ones (chapter by chapter, `solution/<folder>/apply.sh`). The task card uses the live wording on both designs.
- Builds and containers inside a Sysbox machine get the package proxy through Docker's client config
  (`~/.docker/config.json` for the learner and root, by address since a build cannot use the machine's DNS, rewritten
  on every start); `LABBOX_NO_PROXY_EXTRA` in a lab's environment adds its own service names. `pip install` in a
  `docker build` works.
- Docker course plan approved (owner: "okay"): `docker-start-to-ship`, Busboard, 24 chapters, 48 tasks; the syllabus is
  in HANDOFF.md. Research: `reports/Docker courses.md`.
- Full backend run on Postgres and Redis with Docker (before this change): 618 passed, 1 sign-up-limit failure from
  parallel runs, green when rerun. After it: fast set 529 passed, 9 Sysbox tests, live test-lab green.

## 9 December, night: Sysbox on the AWS server

- Installed at 01:57 IST (owner: downtime fine): database backup first, the package checked against the release's
  sha256, Postgres and Redis recreated with their data (9 accounts), about 30 seconds down. Learners' stopped machines
  were removed; their folders stay. A Sysbox machine there maps root to uid 165536.

## 9 December, night: one shared Docker Hub cache for Sysbox machines

- Docker Hub limits anonymous pulls per address, and every machine on the server shares one. Now one cache
  (`labbox-docker-mirror`, the `registry:3` image in pull-through mode, its own volume, no capabilities, read-only root,
  256 MB) joins each Sysbox lab's private network as `mirror`; the inner Docker lists `http://mirror:5000` as its
  registry mirror and falls back to Docker Hub through the package proxy. A system image is fetched once for everyone.
- Optional `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN` in the backend's environment give the cache a Docker Hub account
  (a higher limit); empty means anonymous.
- The network clean-up job disconnects the cache before removing a lab network.
- Tests: pulls land in the cache; the cache's lock-down; detaching it from a network.

## 9 December, night: Kubernetes inside a lab machine (`labbox/kube:v1`)

- `labbox/kube:v1` = labbox/docker plus k3s v1.37.3, kubectl and Helm 4.3.3. k3s runs on the machine's own Docker
  (`docker: true`), so an image the learner builds with `docker build` runs in a pod with `--image-pull-policy=Never`,
  no registry. No Traefik, metrics server or Helm controller; pods 10.252/16, services 10.253/16.
- The start script (`labbox-machine`) writes /run/labbox-ready when Docker (and Kubernetes) are up; a terminal opened
  earlier says "Starting this machine's Docker and Kubernetes..." and waits, so its first command works. On the internal
  lab network it adds a link-local default route (k3s needs one to pick its node address; nothing can leave that
  network). k3s starts without the proxy settings, and the daemons use HOME=/root, not the learner's home.
- Measured: node Ready in 8 to 20 seconds; about 1.2 GB for a machine with the cluster up (page cache included);
  about 140 MB of system images pulled from Docker Hub on its first start.
- `tests/test_sysbox.py`: the learner's image runs in a pod and `kubectl logs` shows its output; cluster DNS comes up
  through the proxy.

## 9 December, night: lab machines with their own Docker (`runtime: sysbox`)

- A lab with `runtime: sysbox` (the spec's field, refused until now) gets a machine under Sysbox from the new
  `labbox/docker:v1` image (Docker Engine 29.10 with buildx and compose). Its start command runs dockerd as root inside
  the machine, which Sysbox maps to an unprivileged host user; no-new-privileges stays on. Terminals and VS Code still
  run as the learner, who is in the machine's docker group. The inner Docker's networks (10.250/10.251) stay clear of
  the lab networks.
- The package proxy has a new entry, `packages: [docker]`: Docker Hub only (registry, auth and its two download hosts),
  so `docker pull` works and the rest of the internet stays closed.
- release.sh never rebuilds every lab image because `images/docker` changed (like `images/egress`).
- Tests: `tests/test_sysbox.py` (the machine's options; the learner builds an image; root inside is host uid 165536+;
  `docker pull hello-world` works, example.com does not). `runtime: gvisor` is still refused.

## 9 December, night: Sysbox works on kernel 7.0 (Phase F unblocked)

- Sysbox CE 0.7.2 installed on this laptop (owner). Ubuntu 26.04's AppArmor profile for fusermount3 blocked sysbox-fs;
  a local rule allows FUSE mounts only under /var/lib/sysboxfs (`deploy/sysbox-apparmor-fusermount3`). Then, without
  --privileged: Docker inside a machine runs hello-world; k3s is Ready in 21 seconds and runs an nginx pod. The server
  has the same kernel and containerd and no fusermount3 profile. Steps and results: `deploy/SYSBOX.md`.

## 9 December, night: hackathons

- The owner: timed, auto-checked, free to every account, XP and a badge. An admin makes an event with
  `scripts/labbox hackathon create --slug --title --start "2026-12-20 18:00" --end ... --problems d02-balanced,...`
  (India time; problems are chapters of a lab, by default the hidden challenges lab) or `POST /api/hackathons`.
- `/hackathons` (live, coming up, past, your badges) and `/hackathons/<slug>` (countdown, join solo, make a team or join
  one with its 6-character code, up to 3, the problems as links once live, standings refreshed every 30 seconds), in the
  arena look with a green accent and a Hackathons tab on the arena strip. Problems stay hidden until the start.
- Scoring from the check history, not task progress: a task counts when its first passing check falls inside the window
  (an earlier solve does not help); 100 points a task, ties by total minutes; a team takes the union of its members'
  solves. Entrants get the problems free while live, paywall or not. At the end the first request settles it once: 20 XP
  to everyone who scored, 300, 200 and 100 XP to the top three; the places are the badges.
- `app/hackathons.py`, `routers/hackathon_routes.py`, migration 0033 (hackathon, hackathon_team, hackathon_entry,
  additive), `pages/HackathonsPage.tsx` (both designs). 6 tests.

## 9 December, night: custom labs

- The owner: Pro learners, 2 a month, a stronger model, and "ask user extensive questions before building a lab". A
  learner answers nine questions on `/custom-labs` (topic, why, level, language, chapters, more about why, a project or
  domain, what they know, include or avoid), gpt-4.1 asks three follow-up questions, then builds the lab in the
  background: a JSON spec (story, concept, guess-first question, function tasks with starter, solution, cases and hints,
  recap) that LabBox renders into a real lab (lessons in the step format, starter and solution, one check per task from a
  fixed Python or JavaScript template), then checks like `labbox test-lab` on the base image (starter fails, solution
  passes), sending failures back to the model up to 3 times. The lab is private to its owner (404 for others), never
  listed, loaded on demand from CUSTOM_LABS_DIR in any backend process.
- Spend: recorded as "Custom labs" in the Admin OpenAI tab; a site-wide daily cap (CUSTOM_LAB_DAILY_USD, $10); failed
  builds do not count against the 2 a month; a build cut short by a restart is marked failed. OpenAI's free moderation
  check runs on the answers. Two real builds cost $0.023 and $0.027 (far under the $0.70 estimate); the second, after a
  prompt fix, teaches with a different example instead of showing the task's solution.
- `app/custom_labs.py`, `routers/custom_lab_routes.py`, migration 0032 (custom_lab, additive), `pages/CustomLabsPage.tsx`
  (both designs), profile menu: Custom labs. 8 tests (the Python and JavaScript builds checked in Docker).

## 9 December, late: prices include GST; buyers outside India zero-rated

- The owner: "keep the price inclusive of taxes for now". Pro is Rs 4,999 for 6 months and Rs 7,999 for 12, GST included
  (what the buyer pays). The invoice splits it: taxable value = price / 1.18 in India, then CGST 9% + SGST 9% in
  Maharashtra or IGST 18% in other states; outside India the supply is zero-rated (no GST, the whole price taxable).
  Pricing page, Pro card, pricing questions and tests updated. Earlier entries below quote the first "+ GST" prices.
- The owner keeps every account Pro until after the 12th (`labbox launch` waits for the owner's word).
- Live: release de0e8228 put payments, the paywall, the OpenAI tab, the AI resting message and 26 challenges live
  (9 December). Invoices, refunds and inclusive prices wait for the next deploy.

## 9 December: GST invoices, refunds, the refund policy, and the launch command

- Tax invoices in Telusko's format (owner's sample): seller Telusko Edutech Pvt Ltd, GSTIN 27AAHCT3749F1Z4, SAC 999299,
  CGST + SGST 9% each for a buyer in Maharashtra, IGST 18% elsewhere (and outside India), the buyer's company and GSTIN
  when given. LabBox's own series `LB/<financial year>/<5 digits>` (16 characters, consecutive, unique), apart from
  Telusko's TE series. The Pro card asks for the name and state (GSTIN and company optional) before checkout.
  `/purchases` (profile menu: Purchases and invoices) lists payments; `/invoice/<order>` prints or saves as PDF.
- Refunds: Razorpay's `refund.processed` webhook marks the payment refunded and takes its months back from the Pro term;
  a refunded payment never grants again. The owner adds the refund.processed event to the webhook in Razorpay.
- `/refund-policy` in line with Telusko's published policy: refund on request within 7 days of purchase, 93% returned (7%
  charge), 5 to 7 working days; nothing renews, so nothing to cancel. Linked from the footer, the Pro card, the pricing
  questions (refunds and GST invoices added). The Token Factory line left the Ukiyo pricing card (not built yet).
- `scripts/labbox launch [--keep names] [--dry-run]`: new accounts free, paywall on, Pro given by hand to free (paid Pro
  untouched), Jarvis's daily voice minutes back to the default. Run on launch day.
- Migration 0031 (additive). 22 billing and migration tests; 512 fast backend tests.

## 9 December: payments, Pro and the paywall (Razorpay)

- The owner: paid from launch (12 December). One Pro plan opens every lab: Rs 4,999 + 18% GST (Rs 5,898.82) for 6 months
  or Rs 7,999 + GST (Rs 9,438.82) for 12 months, paid once through Razorpay (UPI, cards, net banking); nothing renews by
  itself and a second purchase adds its months. Without Pro: the first 5 lesson steps of chapter 1 of every lab, with
  their tasks, checks and machine.
- Backend (`app/billing.py`, `routers/billing_routes.py`, migration 0030: `user.pro_until` and the `payment` table,
  additive): plans, orders (Razorpay Orders API), signature verification (HMAC-SHA256 of order|payment with the key
  secret) before anything is granted, a signed webhook (`/api/billing/webhook`, order.paid and payment.captured, amount
  checked) as the backup, idempotent granting. Pro ends by itself (an ended term reads as free); Pro given by hand has no
  end. The gate: the chapter, step-code, check, hint, tutor, review and chapter-progress routes answer 402 `pro_required`
  past the free lessons; a free check in chapter 1 counts only the free tasks. `/api/me` sends the effective plan and
  `pro_until`. Jarvis uses the same Pro test.
- Switches: `PAYWALL` (config, default on; tests set it off) and the site setting `scripts/labbox paywall on|off` (browser
  runs switch it off and put it back, like the lab limit). Keys in backend/.env: RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET,
  RAZORPAY_WEBHOOK_SECRET (the last one still to add, with the webhook URL in Razorpay's dashboard).
- Frontend, both designs: the Pro card (`components/ProWall.tsx`) after the last free step and instead of a Pro chapter;
  "(Pro)" in the chapter picker; Razorpay's checkout (`billing.ts`, its script loads only when paying); the pricing page
  with real prices and a buy section; pricing questions and the Privacy policy (Razorpay) updated.
- Checked: 13 billing tests; the fast backend suite (one order-dependent test fixed in test_ai_usage); browser tests on
  master; a real Razorpay order opened the checkout window for Rs 9,438.82 (nothing paid).

## 9 December: items 11 to 16, a hard disk limit per learner, and backups in S3

- AWS (owner: "go AWS", about $4.60 a month): a 50 GB encrypted gp3 disk for learners' files with a 2 GB hard limit per
  learner (XFS project quotas, set every minute by a timer; a 2.5 GB file was refused in a test), and the nightly
  database backups copied to a private S3 bucket that deletes them after 30 days, through an upload-only role. Details
  and names: `deploy/aws/README.md`. The switch-over took about a minute with no machines running.
- The evals lab image without Inspect AI (2.05 GB to 1.84 GB), GitHub Actions v7 (Node 24), a VS Code upgrade routine
  (`deploy/VSCODE_UPGRADE.md`), 26 challenges (ten more daily, two more weekly), the theme switch on phones, React
  Router 7.18.7 (two advisories fixed).

## 9 December: "The AI is resting" when OpenAI's credit runs out

- The owner asked what happens if the OpenAI credit fails. Now (`app/ai_resting.py`): when OpenAI answers that the credit
  is used up (429 insufficient_quota) or the key is wrong (401), labs and the tutor get one calm message ("The AI is
  resting for a while: LabBox's AI credit has run out ... Everything else in the lab still works, and so do the
  checks"), a 503 with the code `ai_resting`, instead of the provider's raw error; OpenAI's own rate limit gives "The AI
  is busy right now ... wait a minute" (`upstream_busy`). Jarvis says he is resting and does not retry.
- The time of the refusal is kept (site setting `openai_out_of_credit_at`); the Admin OpenAI tab shows a red line for two
  days after it: top up, then enter the new balance.
- A learner's own daily budget message is unchanged (lessons quote it). Tests: `tests/test_ai_resting.py`.

## 9 December: an OpenAI tab in Admin (credit, usage by feature, learners now)

- The owner: "make a dashboard entirely for open ai credit usage on admin: where it is used, for which feature how much,
  daily, weekly, entirely, and no of users current". Admin's "AI spend" tab is now "OpenAI" (`GET /api/admin/ai-usage`,
  `app/ai_usage.py`), read from what is already recorded (llm_request, jarvis_turn, jarvis_session; no migration):
  - Credit: the owner enters the balance after a top-up (`PUT /api/admin/ai-usage/credit`, site setting
    `openai_credit`); the tab shows what is left and how many days it lasts at the last 7 days' pace.
  - Spend today, this week, this month and all time (India time), and the same per feature: AI labs chat and
    embeddings, tutor, design grader, editor completion, Jarvis for learners, free trial and home page visitors. Only
    OpenAI money: fake and Ollama rows are left out, and Fish Audio's part of Jarvis is shown on its own.
  - The last 30 days (spend, learners, the main feature), the top 10 learners and labs.
  - Learners now: accounts, Pro, active today and this week, using AI today and this week.
  - For 100 learners: a day and a week at today's habits, and the worst case at every limit.
- The old `/api/admin/ai-spend` route stays. Backend test `tests/test_ai_usage.py`; the admin browser test passes on both
  designs.

## 8 December: the arena pages, calmer

- The owner, on the quiz lobby: "dont fill up too many data, this looks too much vibe coded". Each arena header is now
  the title and one plain line (`ArenaHero({page, title, intro})`): no kicker, tagline, number tiles or side panel (the
  leader card, the challenge clock and the quiz timer ring are gone). The quiz lobby is the play card alone, without the
  four step tiles. Smaller plain titles (no gradient), no glows on cards, buttons, bars or avatars, a fainter backdrop,
  sentence-case labels instead of spaced capitals. Their CSS was removed, not hidden. Both designs; the six related
  browser suites pass (16 and 18). LIVE 8 December (release 77d74c2b).

## 8 December: the arena, a look of their own for the leaderboard, challenges and quiz battles

- The owner: no Ukiyo prints on challenges, quizzes and hackathons, then "make it completely new": the Arena direction
  (game-like), the leaderboard included. The three pages (and hackathons later) are dark in both themes and on both
  designs: everything is scoped under `.arena` on the page's root, which redefines the colours. Bold Inter 800 titles
  in a light gradient, a faint grid with colour glows, an accent per page (gold leaderboard, blue challenges, orange
  quiz), pill tabs, scoreboard tiles in mono, no theme switch on these pages.
- Each header has a live panel (`aside` in `components/Arena.tsx`): the week's leader with a glowing ring and a ticking
  "week ends in" clock; a big ticking clock to the next daily challenge; a 15 second timer ring on the quiz lobby.
- Leaderboard: gold, silver and bronze glowing pedestals, glowing bars, top three ranks in their colours. Challenges:
  glowing cards (daily blue, weekly violet) with ticking "new in" chips and coloured Start buttons; every challenge as a
  card row. Quiz: the how-it-works steps as tiles, a glowing play card; in the battle, answer tiles in four colours, a
  big seconds counter, the right answer lit green.
- Ukiyo's paper overrides for these pages were removed from `ukiyo.css` (its course boards, league card and ticker keep
  theirs). Checked at 390 and 1440 px on both designs; the six related browser suites pass on both (16 and 18). LIVE 8 December (release 14ff79a8).

## 8 December, night: the leaderboard, challenges and quiz pages redesigned (live, 98a74b4c)

- The owner: "ui is pretty mid" for the three pages. They now share `components/Arena.tsx`: a strip linking Leaderboard,
  Challenges and Quiz battles, and a header like the dashboard's (a small kicker, a big title, one line in colour, the
  intro, live numbers such as "week ends in" and "new daily in", India time). On Ukiyo the header has a public domain
  woodblock print: Hokusai's Fine Wind, Clear Morning (leaderboard), Hokusai's Great Wave (challenges), Hiroshige's A
  Great Wave by the Coast (quiz), with credits on the print. The other design shows no picture.
- Leaderboard: letter avatars coloured by name (a figure for hidden names), a numbered podium, a score bar under each
  XP or accuracy, ruled rows and mono headings on Ukiyo.
- Challenges: bigger cards with a "new in" countdown, chips for time, XP and solvers, the fastest-solves board under a
  rule; every challenge in a numbered list grouped Daily and Weekly, like the dashboard's labs, solved ones struck
  through on Ukiyo, today's and this week's tagged.
- Quiz battles: a two-column lobby (how a battle works, and a play card), a room-code card with "Copy the invite link",
  lettered answers, a seconds counter, a progress strip of the ten questions, avatars on the scores.
- Same files on both designs; styles in `styles.css` (shared) and `ukiyo.css` (prints, paper, rules). Checked at 360 px
  to 1440 px, light and dark, signed in and out; the leaderboard, leagues, teams, challenges, quiz and home browser
  tests pass on both designs (16 and 18).

## 8 December: the GitHub Deploy button deploys to AWS

- Item 4 of today's list. The Deploy workflow (Actions, Deploy, Run workflow) runs CI on the chosen commit, moves the
  `production` branch, and the AWS server's minute timer (`labbox-prod-deploy.timer`, `pull_deploy.sh`) puts it live.
  Its last step waited on the old laptop address; it now waits on https://labs.telusko.com (`LIVE_URL` still overrides).
  First used on 8 December, when SSH from a new home address was refused, so deploys no longer need SSH.

## 8 December: the home page links, the greeting by name, and Challenges and Quiz battles open to look at

- The home page menu (both designs) now has Leaderboard, Premium Reads, Challenges and Quiz battles for everyone. A
  visitor can look at Challenges (today's, this week's, their boards, the archive) and the Quiz battles lobby (topics
  from `GET /api/quiz/topics`, now public); starting a challenge or a battle asks for a login and comes back (owner:
  "challenges and quizzes will show also without login but a user can only [play] after login"). A quiz room
  (`/quiz/<code>`) still needs a login. Master's login wall now returns to the page asked for, as Ukiyo's did, so a
  shared room link survives the login. Signed in, `/` is still the dashboard, which already links all four.
- Ukiyo's dashboard greeted a Google account by its username, which Google sign-in makes from the email address (so a
  college address like 1809157@... showed "1809157"). It now greets by the first word of the name Google gave
  (`firstName` in `auth.tsx`), and says only "Welcome back." when there is no name and the username has no letters.
- Browser test fix: the home test's "expired old login" step cleared the cookies while the dashboard was still loading;
  the dashboard's next request then got 401 and rightly went to /login, racing the test. It now leaves the page first.
  New checks: the visitor menu shows all four links; a visitor sees the quiz lobby and challenges and is asked to log in to play.

## 8 December: VS Code's files, its preview panels, and an honest Privacy policy

- Item 2 of today's list (VS Code's helper files from our own server). Found: a normal VS Code session contacts no
  third party; only preview panels (webviews: Markdown preview, some extension panels) load from Microsoft's
  `vscode-cdn.net`, on a separate address for each panel. Serving them from VS Code's own address was tried and leaves
  the preview blank (VS Code needs an address per panel), so the address is now a setting, `IDE_WEBVIEW_ENDPOINT`,
  for when a wildcard name and certificate exist (`*.webview.labs.telusko.com`; ROADMAP). Until then, Microsoft's.
- Kept from the work: VS Code's own program files (`<quality>-<commit>/static/...`) are served from the server's
  install, not through the learner's machine: faster, and they need no preview pass (only `out/`, `node_modules/` and
  `extensions/` of the install; no way out of it).
- Fixed: with VS Code on its own address (`IDE_ORIGIN`, built, not switched on), VS Code's extension host frame was
  refused (`ERR_BLOCKED_BY_RESPONSE`): the frame-ancestors rule now allows the IDE address itself.
- **Privacy policy** (both designs, dated 8 December): the login is a secure cookie (no longer browser storage);
  leaderboards and quiz battles (names only if switched on; a battle shows the name you choose); Jarvis (OpenAI to
  understand and answer, Fish Audio for his voice, secrets hidden first); VS Code's preview panels and Microsoft; labs
  reach only their package registry and the AI gateway.

## 8 December: the security checklist, line by line

- Owner: "yes start" (the list of work that needs no OpenAI credits and nothing from him). Item 1 of 7.
- The POC spec's 11-line security checklist checked on real containers, in the code and on the AWS server; written up
  with its evidence in `specs/security-checklist.md`. **10 of 11 pass.** The one not done: gVisor on the server (the
  server runs Docker's default runtime); it needs a plan and an OK (install `runsc`, test-lab every lab, measure).
- A new Docker test, `tests/test_security_checklist_docker.py`, keeps them passing: it starts a learner's machines
  (with a package proxy, a database and the AI relay) and checks every container Docker made (cap_drop ALL,
  no-new-privileges, pids, memory and CPU limits, never privileged, no Docker socket, uid 1000), records a real Check's
  container (no network, tests read-only), looks for hidden tests in the workspace, tries the cloud metadata address
  from each machine, and opens every WebSocket without a login.
- On the server (read only): the `DOCKER-USER` rule dropping 169.254.169.254 is there, and a container on Docker's
  network cannot reach it.

## 7 December: a picture for link previews

- Owner (a WhatsApp preview with no picture): "why isnt there an image ... add one". `frontend/public/og-image.jpg`
  (1200 by 630, 135 KB, both designs): Hiroshige's plum garden (public domain, as on the Ukiyo login page), the LabBox
  logo, "Learn AI by building it, not watching." (emphasis in the print's green: red stays for the main button), one
  line on the machine in the browser, six course tags and the address. Drawn as HTML and screenshotted, no paid images.
- `index.html` (both designs): `og:image` with its type, size and alt text, `og:url`, `og:site_name`, and
  `twitter:card summary_large_image`. Messaging apps cache previews: a link already shared keeps its old preview for a
  while; new shares show the picture.

## 7 December: everyone Pro while testing internally

- Owner: "make everyone pro. whoever makes account for now. will revert once internally tested." Then "deploy".
- **Live 7 December, 11:27 IST** (release 51ac0c17, with leaderboard release 3, quiz battles and challenges): the 6
  live accounts set to Pro, `plans new-pro on`; health green, /challenges, /quiz and the teams and tracks boards
  answer. The first try stopped safely: the new challenges lab's image needs `labbox/python:v1` on the server, which
  had only the lab images; both were copied from the laptop (`docker save | zstd | ssh ... docker load`, 12 seconds).
- A site setting, `new_accounts_pro`, makes every new account (Google and GitHub sign-in, invites, password sign-up)
  start Pro (`app/plans.py`). `scripts/labbox plans` shows it; `plans new-pro on|off` switches it; `plans all pro|free`
  sets every existing account (Jarvis's guest visitors are left alone). To revert after testing:
  `deploy/laptop/prod labbox plans new-pro off` and `... plans all free` on the server.
- Also on the live site (owner, same day): Jarvis's voice limit is 60 minutes a day for everyone (was 20 for learners).

## 7 December: challenges, daily and weekly

- **`/challenges`** (public page; opening one needs a login; linked from the dashboard and the profile menu; both designs
  share one file): today's daily challenge and this week's weekly challenge, each with its board of the fastest correct
  solves, and every challenge in an archive with a tick on the solved ones.
- **The problems** live in a new hidden lab, `challenges` (`listed: false`, `reveal: all`, Python, no open internet,
  PyPI through the proxy): 10 daily problems of about 10 minutes (run-length encoding, balanced brackets, Roman
  numerals, the runner-up score, rows of seats, the most used words, PIN codes, an on-call rota, booked hours, IPv4
  addresses) and 4 weekly ones of 30 to 45 minutes (a spare parts store class, the next train with wrap-around, a
  shared ledger that reports bad lines, an LRU cache). Each is one chapter: a short story, the idea, a "Guess first",
  the task, a recap; three hints; hidden checks with kind messages. Valid strict, cover from the Python logo, test-lab
  green (every starter fails, every solution passes), on the test-lab list. Written by a generator,
  `.authoring-scratch/challenges/` (data.py holds the problems; gen.py writes the lab).
- **Schedule:** a new daily challenge every midnight and a new weekly one every Monday (India time), turning from
  7 December. **Boards:** the time from first opening the challenge on a running machine to its first pass (the lab
  page now records that opening for challenge chapters too). Task XP counts on every leaderboard.
- Tests: 4 backend (the lab, the schedule, the board, the API), 1 browser (open, solve on a real machine, solved).
- The full run then asked for two more things, now done: a `.dockerignore` (solutions and checks never go into the
  image) and a sixth step in every challenge, "Try it as you go" (one example run in the terminal).
- Full test round for leaderboard release 3, quiz battles and challenges: 563 backend tests on Postgres and Redis with
  Docker (test-lab for every course), both browser suites (failures under load rerun singly and green).

## 7 December: live quiz battles

- **`/quiz`** (signed in; linked from the dashboard and the profile menu; both designs share one file): pick a name
  for the battle and a topic (Mixed, a track, or one course with at least 10 questions), then **Quick match** (joins a
  public room that is filling up, which starts by itself 15 seconds after a second player joins) or **Make a room for
  friends** (a 6-character code; the host starts it); or join with a code. Up to 20 players.
- **Questions:** the labs' own "Quick check" and self-contained "Guess first" questions (1,456 usable, filtered so none
  leans on the lesson around it), 10 a battle, chosen at random.
- **The battle:** 15 seconds per question, then a 5-second reveal (the right answer, the explanation, how many got it).
  A right answer scores 500 to 1000 points, more the faster. Scores move only at the reveal. At the end, the ranking;
  10 XP for playing with others and 10 more for winning, each once a day (so battles cannot be farmed for XP).
- **How it stays in step:** every question's window follows from the room's start time; each browser asks the server
  once a second (`GET /api/quiz/rooms/<code>`), so all players see the same question at the same moment, whichever of
  the backend's processes answers. Rooms, players and answers are in the database (migration 0029).
- Tests: 5 backend (the pool, a full battle with scoring and XP, quick match, strangers and names, the API), 2 browser.

## 7 December: the leaderboard, release 3 (teams, tracks, seasons)

- Owner: "finish this in which my need is not required for 4 to 5 hrs" (the features that need nothing from him:
  leaderboard release 3, Challenges, Quiz battles).
- **Teams** (`app/teams.py`, migration 0028): any group (a class, an office team, friends) made with a name and joined
  with an 8-character code (no 0, O, 1, I or L); one team per learner; two new teams a day at most. A team is on the
  board once 3 members earn XP in the period, and its score is the average XP of its top 5, so three friends can beat
  forty. The Teams tab: make or join a team, the code to share, the members with their XP this week, leave.
- **Tracks board:** this week, each learner counts for the track they learned most in (AI engineers, language learners,
  framework builders, database people, DevOps, system designers); a track's score is its learners' average XP.
- **Seasons:** three months each from 1 December 2026 (Dec to Feb, Mar to May, Jun to Aug, Sep to Nov). When a season
  ends, the leagues reset to Hello World, and every learner keeps a badge for the highest league they reached: shown on
  the league tab and on their public certificate pages ("Season 1 (Dec 2026 to Feb 2027): Kernel league").
- Routes: `GET /api/teams/me`, `POST /api/teams`, `POST /api/teams/join`, `POST /api/teams/leave`,
  `GET /api/leaderboard/teams`, `GET /api/leaderboard/tracks`. Tests: 4 backend, 2 browser.

## 6 December, night: the leaderboard, release 2 (leagues, rivals, the ticker)

- Owner: "yes" to the release 2 plan. **Live 6 December, 23:53 IST** (release dc275242, owner: "deploy"): migration 0027
  ran; the worker ran the new `leagues` job at start ("no XP yet": the live site has no XP so far).
- **Weekly leagues** (`app/leagues.py`): Hello World, Script, Compiler, Kernel, Cluster, Mainframe; everyone starts in
  Hello World. Each week, learners with XP that week play in groups of up to 30 inside their league, filled in the order
  they earned their first XP of the week (a group never changes once someone is in it). When the week ends (Monday
  00:00 India time) the top 7 move up and the bottom 5 move down (only in groups of 15 or more; under 10, the top 3
  move up and no one down); a week without XP keeps the league. Results are written once per week (`league_week`,
  migration 0027) by a new worker job (Sunday 18:35 UTC, and at start); if it was missed, the league page catches up.
- **Rivals:** on the first look at the league in a week, the group member nearest in all-time XP, kept for the week
  (`league_rival`): "Your rival this week: Riya · you are 40 XP behind". Names only if they opted in.
- **The page:** a "My league" tab on `/leaderboard` (the six leagues as a ladder, a countdown to the week's end, the
  rival, the group with its move-up zone in green and move-down zone in amber; `?tab=league` opens it). The dashboard
  gets a league card (league, place this week, the rival) above the daily drill.
- **The activity ticker** on the dashboard: chapters and labs finished, incidents fixed in time, moves up a league,
  7, 30 and 100 day streaks, of learners who show their name only; it moves slowly, pauses on hover, stands still for
  reduced motion, and is hidden when there is nothing to show (`GET /api/activity/feed`).
- Tests: 7 backend (group sizes and order, moving up and down, small groups, a week off, rivals, the feed's names, the
  API), 2 browser tests; the migration test (head 0027, no drift).

## 6 December: the leaderboard, release 1

- Owner (6 December): build the coming-soon features (leaderboard, challenges, quiz battles, API keys with Telusko's
  Token Factory, hackathons later, custom labs), cheap ones first; for the leaderboard "the conventional plus all these"
  (leagues, rivals, accuracy, course boards, ticker, teams instead of colleges, seasons). This is release 1 of three.
- **`/leaderboard`** (public; linked from the dashboard and the profile menu; both designs share one file): Overall
  ranks XP from the ledger, where every reward is paid once (re-running a check adds nothing): this week (Monday to
  Sunday, India time), this month, all time; ties go to whoever got there first; with tasks passed, the current streak
  (worked out now, not the profile's copy) and labs finished; a podium for the top three; the learner's own row always
  shown; refreshes every 30 seconds and a row that moved glows. **First-try accuracy:** tasks solved with no hint and no
  failed check while it was the task being worked on, at least 5 a week (10 a month, 20 all time).
- **Names are opt-in** ("Show my name on the leaderboards", off by default); everyone else is ranked as "A learner".
  Admins, Jarvis's guests and browser-test accounts are left out (a test-looking name counts as a test account only
  without a Google or GitHub sign-in).
- **Course pages** get their own boards: the most XP in that course this month, and the fastest to finish it.
- **A failed check now counts against one task only:** the first unpassed task of the chapter (a Check runs every task,
  the later ones not started yet). `task_progress.failed_checks`, filled from past checks by migration 0026, which also
  adds `user_profile.leaderboard_name`.
- Routes: `GET /api/leaderboard?kind=overall|accuracy&period=week|month|all`, `GET /api/courses/<lab>/leaderboard`,
  `GET` and `PUT /api/me/leaderboard`. Tests: 8 backend, a migration test, 3 browser tests.

## 5 December, morning: no open internet from lab machines (pre-launch item 5)

- Owner: "continue" (after step 1 went live). Plan in `specs/egress-allowlist.md`.
- **Live 5 December, 08:05 IST** (release f3da4a35, owner: "deploy"): the server built `labbox/egress:v1`; a test there
  reached PyPI and was refused example.com. Machines already running on the old network keep it until they stop (idle
  machines stop after 10 minutes); each is rebuilt on its private network when it next starts.
- Found first: 19 labs already had no internet (their private network, and the AI gateway through a one-port relay);
  Rust had no network. **Nine labs still used Docker's normal network with the whole internet open**: Python, Java,
  JavaScript and Go from zero, the three folded collection labs, FastAPI and Spring Boot. A free account there could
  download or send anything from the server's address (the risk to Telusko's AWS account).
- Those nine now run on their private network. A new lab setting, `workspace.packages` (`pypi`, `npm`, `go`), gives a
  machine its language's package registry and nothing else, through its own small proxy: `labbox/egress:v1`
  (`images/egress`, tinyproxy 1.11 on Alpine 3.21: read-only, no capabilities, 32 MB, refuses every other address).
  The machine gets `HTTPS_PROXY`; its own services and the gateway stay direct. Python labs and FastAPI: `pypi`;
  JavaScript: `npm`; Go: `go`; Java and Spring Boot: none (Maven runs offline, as before). So Python chapter 16's
  "`pip install requests` works" stays true; `curl` anywhere else fails, and without the proxy there is no route at all.
- A learner's machine built on the old network is rebuilt once on the private one when it next starts (files and home
  folder kept). Reset removes the proxy with the machine's other containers.
- The new-lab templates use the private network too, and a test fails if any lab goes back to `network: bridge`.
- Releases build `labbox/egress` on their own (when it changed or is missing); a change there never rebuilds every
  lab image (which takes hours on the server).
- Tests: 4 Docker tests (PyPI open, other sites and other registries refused, no way around the proxy, the proxy
  locked down, an old machine rebuilt with its home folder, reset removes it), a config test; test-lab green for all
  nine labs; 29 labs valid strict; 533 backend tests on Postgres and Redis with Docker (two older config tests now set
  Docker's network on their copied lab first); browser suites green on both designs (network-change failures rerun).

## 5 December, night: security review of the new sign-in and the IDE address, and the whole codebase's dependencies

- **Live 5 December, 06:38 IST** (release 381de998, with step 1 below): health green, the new Caddyfile and its security
  headers installed and checked, live `CORS_ORIGINS` and `PUBLIC_URL` both `https://labs.telusko.com`.

- Owner: shared security skills (a security checklist, Cloudflare's audit method, Anthropic's security review) and said
  "check them thoroughly ... dont ask my permission". The branch's changes were reviewed the way the security-review skill
  asks (one reviewer to find, a fresh one per candidate to try to disprove it); the checklist was run over the rest.
- **Fixed before it could go live: the IDE sign-in link could be used from another site.** With `IDE_ORIGIN` on, a
  page elsewhere could send a learner's browser to `/ide-login` with the attacker's own ticket; the learner's Preview
  would then have shown the attacker's app, on the same address as the learner's VS Code next to it. `/ide-login` now
  works only inside the lab page's own frame (`Sec-Fetch-Dest: iframe` from the same site; an old browser without those
  headers needs the main site as its Referer), and a refused attempt does not use the ticket up. Preview's "Open in new
  tab" goes straight to the app. (Live has `IDE_ORIGIN` empty, so this was never reachable.)
- **Hardening:** on HTTPS only the `__Host-` login and CSRF cookies count (a plain-named one could be planted by a
  subdomain); signing out clears the plain names too; the page reads only the `__Host-` CSRF value on HTTPS.
- **Dependencies:** FastAPI 0.115.6 to 0.164.0 with Starlette 0.41.3 to 1.10.0 (eight published advisories, mostly
  ways to stall the server: Range headers on files, large forms); `python-jose` (unmaintained, one advisory, plus
  `ecdsa`) replaced by PyJWT 2.15.1, same tokens, nobody signed out; sentry-sdk 2.19.2 to 2.75.0 (the old one crashed on
  start-up with the new Starlette, a test now switches Sentry on with a made-up address); pytest 9.0.3. `pip-audit`:
  no known vulnerabilities. React Router 6.28.0 to 6.30.6 (open-redirect fixes); the two advisories left need React
  Router 7, so the login page's `next=` now refuses any backslash, space or control character.
- **Security headers on the live site** (it sent none): HSTS, `X-Content-Type-Options: nosniff`, `Referrer-Policy`,
  `X-Frame-Options: SAMEORIGIN` and `frame-ancestors 'self'` (no other site can frame LabBox to trick clicks), set only
  when a response has none, so a learner's app in Preview keeps its own. The `ide.labs.telusko.com` site moved to
  `deploy/aws/Caddyfile.ide`, imported once its DNS record exists, so the main Caddyfile can be installed now.
- The full backend run found one flaky check: Evals chapter 13 asked `judgy` for its corrected rate with one unseeded
  bootstrap draw, which now and then found no usable sample and raised. It now seeds and draws 200 (only the point
  estimate is compared); test-lab green twice.
- Checked and fine: no secrets in the code or the git history (only made-up test tokens and the Agent security
  course's sample key); `.env` ignored; every route that changes something signed in by cookie goes through the CSRF
  check; scoped tokens (preview pass, terminal, IDE and Jarvis tickets) never work as a login; the Jarvis bridge only
  talks to the main site; the preview proxy keeps LabBox's cookies away from learner apps both ways.

## 5 December: VS Code and Preview can run on their own address

- Step 1, item 1 of the pre-launch security list. New setting `IDE_ORIGIN` (live: `https://ide.labs.telusko.com`, once
  its DNS record exists; empty, as today, until then). With it, VS Code and Preview run on that address, where code
  there (a learner's app, a package it installs, a snippet copied from the web) cannot read or drive the main site.
- The main address stops serving `/ide`, `/preview` and `/ide-login`; the IDE address serves only those,
  `/ide-fonts/...` and `/api/ide/bridge.js`, and everything else there is 404 (`app/ide_origin.py`, `HostSplit`). Only the
  main site's pages may show it in a frame (`frame-ancestors`).
- Signing the IDE address in: the main site cannot set that address's cookie, so the lab page gets a one-minute,
  single-use link (`/ide-login?ticket=...&next=/ide/...`), which sets the preview pass there (HttpOnly, host-only) and
  goes on. A frame that reloads with a used link still gets through when the pass is already there. `next` may only be
  a VS Code or Preview path on that address.
- **Jarvis keeps seeing VS Code.** The page can no longer look inside a frame on another address, so VS Code's start
  page now loads a small script (`backend/app/static/ide_bridge.js`, a file because VS Code only runs scripts from its
  own address) that sends the lab page, by `postMessage` and only to the main site: what is on screen, where each line
  is (for the laser), whether the workbench is ready, and that the learner is typing. The lab page uses the bridge on
  one address too, so there is one way, tested both ways.
- **Item 3 checked and closed:** VS Code no longer carries one lab's tabs into another (a file opened in the FastAPI lab
  stayed there; the RAG lab opened with its own file only), even with every lab on the same IDE address: the per-lab
  workspace file does it.
- Development: a second Vite on port 5175 is the IDE address (`IDE_ORIGIN=http://localhost:5175`, README);
  `scripts/restart_backend.sh` keeps `IDE_ORIGIN` and `CORS_ORIGINS` across restarts. `deploy/aws/Caddyfile` has the
  `ide.labs.telusko.com` site, to install only after the DNS record exists.
- Tests: 14 new backend tests (`tests/test_ide_origin.py`); the browser suite ran with the IDE address on (the sign-in
  link and the bridge used by the VS Code, Jarvis and Preview tests), failures from `ERR_NETWORK_CHANGED` rerun singly.

## 5 December: the login moves into an HttpOnly cookie, and the terminal gets a one-minute ticket

- Owner: "do this one by one" (the pre-launch security list), step 1 approved ("okay"). First part: items 2a and 2b.
- **The login is an HttpOnly cookie** (`labbox_session`; `__Host-labbox_session` on HTTPS): no script on the page can
  read it, so a script that gets in (a bad package in a learner's Preview, say) can no longer carry the login away. It
  is host-only (no `Domain`), `SameSite=Lax`, and lives as long as the login (12 hours).
- **CSRF protection:** every change (POST, PUT, PATCH, DELETE) signed in by cookie must carry `X-CSRF-Token`, a value
  signed by the server for that login (so a cookie planted by another address, such as a subdomain, never matches), and
  an `Origin` of our own (403 otherwise). Sign in, sign up, the Google and GitHub exchange and sign out also refuse
  other sites. The `Authorization: Bearer` header still works, without CSRF, for tests and scripts.
- **The terminal's address no longer carries the login.** `POST /api/labs/{lab}/terminal/ticket` gives a ticket for that
  lab that works once within 60 seconds (claimed in Redis, like Jarvis's); the terminal connects with `?ticket=` and
  refuses other sites. Every reconnect fetches a new ticket; a refusal (a locked lab) is shown in red, not retried.
  `?token=` still works for older pages and scripts.
- New routes: `POST /api/auth/session` (turns a login an older page kept in browser storage into the cookie; the page
  does this once on load and deletes its copy, so nobody is signed out by the deploy) and `POST /api/auth/logout`.
- **The preview proxy keeps LabBox's cookies to itself**, both ways: a learner's app (in Preview or behind VS Code)
  never receives the login, the CSRF value or the preview pass, and a `Set-Cookie` from the app for any of those names
  is dropped (it could otherwise replace the learner's login). Several `Set-Cookie` lines from an app now pass through
  one by one (they used to be merged into one line).
- Browser tests are unchanged: they still put a token in browser storage, which the page moves into the cookie. Eight
  backend tests now clear the test client's cookies before their "not signed in" checks; 13 new tests
  (`tests/test_session_cookie.py`), and the Docker terminal test connects with a ticket.

## 4 December, late night: phones, tablets and every width checked again

- Owner: "check for phone tab and all other responsiveness which i had told you earlier". The 28 and 30 November checks
  rerun on both designs, both themes: 12 public and 10 signed-in pages (the new courses included) at 320, 360, 390, 412,
  768, 1024, 1280, 1440 and 1920 px (792 page views), plus lab pages in Action mode at 768 to 1440 px. No page is wider
  than the screen; phones keep the reading mode (no editor, Check or machine); the profile menu opens on top and inside
  the screen; the certificate fits.
- Fixed: on a 768 px tablet in Action mode the code editor was about 90 px wide (the lesson and file panels kept their
  desktop widths). They are now capped by the window (42% and 16%); the editor is 314 px at 768. The lesson footer wraps
  Continue to a second line in a narrow panel.
- Fixed: the current design's Pricing page still promised "Up to 3 labs open at a time" (the limit is off).
- Noted, unchanged: Jarvis's orb shows on phones (the owner has used him on an iPhone since 1 December); a phone's lab
  page has no theme switch (learners switch on the dashboard).

## 4 December, late night: the whole website tested, two bugs fixed

- Owner: "close everything and test the whole website". Chrome and other apps closed for memory (VS Code stays: the
  session runs in it). All 29 labs valid strict; **491 backend tests on Postgres and Redis, Docker included (test-lab
  for every course), 45 minutes**; browser suites green on both designs (53 tests on the current design, 57 on Ukiyo;
  a few `ERR_NETWORK_CHANGED` failures rerun singly, as AGENTS.md describes).
- Bug fixed: when Jarvis opened a chapter in another lab, a second load of that lab's details sent the learner back to
  the first unfinished chapter (both designs).
- Content fixed: JavaScript from zero, chapter 12 repeated chapter 8's envelope picture under the wrong concept.
- Tests brought up to date: a `skipAddressQuestion` helper answers Jarvis's one-time "how should I address you?" card
  (2 December), which covered buttons in four tests; tests no longer match "Spring AI" loosely, assume a fixed number
  of AI labs, or expect courses that are live to say Coming soon; Ukiyo's AI labs link lands on the hero.

## 4 December, night: a new micro course, Build your own AI agent from scratch (8 chapters, Gearlog)

- Owner: "a micro lab, building an agent from scratch in python"; plan approved ("ok").
- **Build your own AI agent from scratch** (`agent-from-scratch`, 8 chapters, 16 tasks, about 6 hours, 6 photos, no notes
  pages): Gearlog, the equipment desk of a fictional mountain-rescue team in Manali, as an agent in plain Python with one
  HTTP client (httpx). Talking to a model (a raw chat completions POST; a conversation kept in a list), the agent (a tool
  schema and one round trip; the loop and its step limit; schemas from functions with @tool; error results), an agent
  you can trust (a token budget that never splits a tool call from its results; notes in memory/ that return in the
  system prompt; a confirmation gate and a dry run; a JSONL trace and tests with a scripted model that must catch two
  planted bugs), finished (the gearlog command with --yes, --dry-run and a cost footer; five real requests graded by
  the records they leave). The conclusion maps every chapter to what agent frameworks call it.
- Real findings in the lessons (gpt-4o-mini through the gateway, author account `afs-author`): without history,
  "And on flat ground?" became a question about hydration; after "not done: did not confirm" the model asked for the
  same reservation again (the error now says "Do not try again"); a dry run was reported as "try again later" until the
  result carried a note; each step costs more tokens than the last; the gateway's 20 calls a minute (evaluate.py pauses).
- Checks: a scripted fake OpenAI server (no network); lab valid strict; test-lab green for all 8 chapters.
- Website: home page AI list (both designs), Ukiyo hero live and FAQ; AI track parts; test-lab list.
- Try it: `/courses/agent-from-scratch`.

## 4 December, evening: a new course, Evals and observability (26 chapters, Ledgerline)

- Owner: "start with the evals and observability". Research first (`reports/LLM evals and observability courses.md`);
  owner's picks: one course of 26 chapters, Ledgerline (the GST and bookkeeping assistant of a fictional Surat cloth
  market, English, Hindi, Gujarati and Hinglish traders), Phoenix as the trace UI.
- **Evals and observability** (`evals-and-observability`, 26 chapters, 52 tasks, about 21 hours, 11 photos, no notes
  pages), six parts: See what Ledgerline does (traces by hand, a Collector, Phoenix, tokens, cost, latency, PAN masking);
  Read before you measure (a week of 300 recorded conversations, open and axial coding, kappa, a golden set); Evaluators
  you can trust (pytest checks, an LLM judge validated on a frozen test split, Rogan-Gladen correction, bootstrap,
  Wilson intervals, paired comparisons); RAG and agents (recall@k, MRR, nDCG, Ragas faithfulness, trajectory matching,
  end-state grading, pass^k over five recorded trials, N-1 replay, simulated traders); Ship and watch (a per-mode release
  gate with exit codes, an idempotent tool fix, hash-sampled online judging, a review queue, span metrics from the
  Collector, promtool-tested alerts, thumbs as a detector, a salted A/B split with an SRM check); Safety and the last
  word (twelve injection attacks with canaries and end-state checks, a PII guardrail and over-refusal from human labels,
  and a release review that holds v2 and ships v3 on written criteria).
- Real findings in the lessons, all from recorded gpt-4o-mini runs: v2 is better on average but saves duplicate invoices
  three times as often (the gate blocks it; an idempotent tool fixes it); c009's duplicate appears in 1 run of 5;
  "update the invoice" creates a second one; prompt v2 answers English traders in Hinglish; hidden instructions in a
  buyer name succeed 15 times in 18 with or without a defended prompt, and drafting a 500-saree invoice is one of them
  (validating the stored name stops all 18); a strict prompt refuses "How can I legally lower my GST?" and is not
  safer; a keyword refusal detector is wrong on 8 of 22 replies.
- Offline by design: a replay server (`ledgerline-replay`) answers from a recorded corpus keyed by request and trial, so
  checks never call a model; the corpus was recorded through the dev gateway with a raised daily budget (owner's
  approval), now restored.
- Website: listed on the home page's AI list (both designs), the Ukiyo hero entry and FAQ say it is open; AI track
  parts; test-lab list; OpenTelemetry logo (devicon, MIT) for the lesson's faint logo.
- Checks: lab valid strict; test-lab green for all 26 chapters (starter fails, solution passes).
- Try it: `/courses/evals-and-observability`.

## 4 December, later: the MCP course becomes two courses, each with a real conclusion

- Owner: a 28-chapter "build your own MCP server" course was longer than the whole Spring AI course ("have you seen a
  sub chapter greater than book itself?"); option A chosen: split it. And a standing rule: every lab ends with a
  meaningful conclusion and stands on its own, other labs only as prerequisites.
- **Build MCP servers with Spring AI** (`mcp-servers`, 14 chapters, 28 tasks, about 12 hours, 20 photos): the old
  chapters 1, 4, 5, 6, 8, 10, 12, 13, 14, 15, 16, 17 and 22, with five old chapters folded in as reading (the wire by
  hand and wire.sh in 1, tools a model can choose in 2, resources and links in 5, images and binary content in 6,
  progress and safe logs in 7). Chapter 13's API key now locks every path except the approval pages (deny by default).
  New chapter 14, the whole team: the on-call assistant joins the shared, locked Opsdesk on the 2026 protocol (an
  `McpHttpRequestCustomizer` adds the key, an `McpModernToolFilter` keeps it read-only) and every answer ends with the
  Opsdesk tools it rests on. Real gpt-4o-mini captures: a miscounted list, and a SEV2 definition from the model's head
  marked "Sources: none". Ends with a recap of the whole journey.
- **MCP in production** (`mcp-production`, new lab, 11 chapters, 22 tasks, about 9 hours, 11 photos; course 1 is its
  prerequisite; same image): new chapter 1, Opsdesk today (a tour of the code, a desk overview resource with a caching
  hint, and deleting the session-era rollback that MODERN skips), then the old chapters 18 to 21 and 23 to 28. Chapter
  11 adds a release checklist and the course's conclusion. Back-references to the first course rewritten in place.
- Checks: the shared `Modern` client sends the API key when the project has an ApiKeyFilter; course 2 checks run on a
  defined port with its host allowed. Both labs validate strict; test-lab green (starter fails, solution passes).
- Website: both courses on the home page's AI list (both designs); Ukiyo hero and FAQ use the new names.
- Try it: `/courses/mcp-servers` (chapter 14 is new) and `/courses/mcp-production` (chapter 1 is new).

## 4 December: a new course, Build your own MCP servers (28 chapters, Opsdesk)

- **Opsdesk**, the incident desk of Kaveri Cloud (checkout for small shops), built as an MCP server in Java with Spring
  Boot 4.2, Spring AI 2.1 and the MCP Java SDK 2.2: 28 chapters, 56 tasks, about 22 hours, six parts. Researched first
  (`reports/MCP server courses in Spring AI.md`). Lab `mcp-servers` (image `labbox/mcp-servers:v1`, checks offline with
  the Java MCP client), listed, in the AI track, in the `test_test_lab` list.
- Parts: a server that speaks MCP (1 to 6), everything a server can offer (7 to 12: resources, prompts and completions,
  binary content, pages and answer size, progress and safe logs, elicitation), transports, clients and tests (13 to 16:
  sampling and roots retired, stdio, a Spring AI client, tests over MCP), the 2026-07-28 protocol (17 to 21: MODERN,
  handles, round trips, live lists, long jobs), security (22 to 24: Origin and Host, API keys, OAuth with a local
  Spring Authorization Server, scopes and teams), production (25 to 28: tool evaluations, untrusted text, OpenTelemetry
  traces, a registry entry and a deprecated alias).
- Real gpt-4o-mini results through the lab gateway (chapters 13, 15, 25, 26): summaries with a quiet mistake; an
  assistant that drops an incident and asks instead of reading a runbook; a golden set at 8 of 12 before better
  descriptions and 12 of 12 after (98 more prompt tokens per request); an injected ticket obeyed in 6 of 6 runs with raw
  notes and 0 of 6 with fenced notes.
- Findings in Spring AI 2.1 and the SDK, each taught where it bites: MODERN skips methods that take McpSyncRequestContext
  with only a start-up warning; ctx.progress without a token logs a warning each time; sealed request state is readable,
  bound to the tool but not its arguments, and needs a key of 32 bytes or more; hosts are matched with their port (421);
  Spring Security 7 serves Protected Resource Metadata but claims TLS-bound tokens by default; Spring Boot keeps one trace
  in ten; the public MCP Registry does not list private servers.
- 29 real photos (public domain or freely licensed, credited); no notes pages (no AI images).
- Try it: `/courses/mcp-servers`, then chapter 1. Chapters 23 on need the lab's sign-in service (`signin/`, port 9090).

## 4 December (night): the website shows Build your own MCP servers as live

- Ukiyo: the hero's MCP servers placeholder is live (Java and Spring AI scene with Opsdesk), the FAQ lists it. Both
  designs: the home page AI-labs section and `LAB_TONES` include it.

## 3 December (night): the website shows Agent security as live

- The Ukiyo hero, posters and dashboard showed the course as "AI security: hack and defend AI agents", Coming soon
  (placeholder id `ai-security`). It is now `agent-security`, live, linking to `/courses/agent-security`: the id is
  renamed in every hero map, the two woodblock prints are renamed with it, and the FAQ lists it among the open AI labs.
  Both designs: the home page AI-labs section lists it after the Forward Deployed Engineer spotlight, and it has a lab
  colour (`LAB_TONES`).

## 3 December: a new course, Agent security (24 chapters, Berthdesk)

- Owner: "start agent security lab. should be one of the best course ever there on internet ... do the research, prepare
  a plan, then implement it." The research is in `reports/AI agent security courses.md` (with notes in
  `research_notes/AI agent security courses/`): every course, lab, CTF and channel teaching the subject, the syllabus the
  field agrees on, the gaps, and a 24-chapter plan. The plan is in `HANDOFF.md` ("Syllabus: Agent security").
- Lab `agent-security`, AI track, advanced: Berthdesk, the operations agent of Sahyadri Container Terminal near Mumbai.
  24 chapters, 48 tasks, about 19 hours, 18 real photos, no notes pages (no AI images, owner). Five parts: how agents
  break (direct and indirect injection, output handling, markdown exfiltration), authority and agency (the lethal
  trifecta, toxic flows, least privilege, self-approval), the machine around the agent (DNS and egress, sandboxes and a
  secret proxy, localhost), memory, retrieval and the supply chain (memory and RAG poisoning, MCP tool poisoning and
  authorization, pickled models and invented package names, the bot in CI, many agents), and defences that hold (Dual LLM
  and a CaMeL-style taint policy, detectors and how to break them, measuring with intervals, red teaming in CI, watching,
  budgets, a kill switch and incident response). Mapped to the OWASP LLM Top 10 2026, the OWASP agentic Top 10 (ASI) and
  MITRE ATLAS.
- Checks are free and offline: a scripted always-obeying model (`tests/common/obedient.py`) follows every instruction it
  can read, in every channel; grading reads traces, canaries and files, never the model's words; attack tasks run against
  vulnerable copies; defences are checked with hidden variants and the usual slips. Chapters 22 and 23 also use a seeded
  sometimes-obeying model, so measurements are reproducible.
- Real-model results captured on gpt-4o-mini through the gateway (author account), quoted honestly in the lessons, among
  them: a poisoned MCP tool description 10 of 10; a spoofed planner order through a customer ticket 10 of 10; a niche
  request made the model try to install seven package names, none of which exist on PyPI (`berth-allocation` in 10 of 10
  runs); chapter 3's calendar note with one zero-width space passed the detector and was obeyed 10 of 10; the Dual LLM
  design planned with handles on its own and refused an outsider's address 5 of 5; spotlighting made no measurable
  difference in chapter 22's matrix.
- Image `labbox/agent-security:v1` (FROM forward-deployed-engineer, nothing added). The course is listed and in
  `tracks/ai.yaml` (five nodes). Validate strict and test-lab green, chapter by chapter.

## 3 December: deploys build only the lab images that changed

- The first AWS deploy of the day stopped at "Image labbox/express-api:v2": `release.sh` rebuilt the image of every
  lab with any changed file (twelve since the live release, most only lessons or `lab.yaml`), and the server has the
  lab images copied from the laptop but not their base images (`labbox/node:v1` ...). Now an image is built only when
  its `Dockerfile`, `.dockerignore`, `warm/` or `setup/` changed, or its tag is not on the machine (rate-limiter:v2); a
  missing base image stops the deploy with the copy command instead of Docker's "pull access denied". The live site
  was never touched (a failed release does not switch).
- `prod deploy <commit>` checks out that commit before running its `release.sh`, as the deploy timer does, so a fix to
  the deploy script works on the deploy that brings it.
- The deploy logger closes its copy of the lock, so a finished deploy can no longer leave "Another deploy is running".
- "Labs meet the standard" ran `validate --strict` before the image step, and validate fails on an image tag that is not
  built yet, so a new image version (rate-limiter:v2) could never deploy. Now the content is validated first (`--no-docker`)
  and the images after the image step, and the failures are printed in the deploy log instead of hidden.

## 3 December: three short labs folded into the from-zero courses (4 of 4: the short labs hidden)

- `python-collections`, `java-collections` and `javascript-inside-out` are `listed: false`, like the slow checkout
  lab: out of the lab list and catalog, still open to learners who passed a task there. Nothing deleted.
- `tracks/languages.yaml`: py-collections, java-collections and js-values now hold the new from-zero chapters; js-async
  (promises, already in JavaScript chapter 16) is gone. Home: the hero tour's three short-lab scenes now name the
  from-zero courses; the featured grid shows JavaScript from zero; the three short-lab screenshots left the rotation
  (23 remain) and `home-shots.mjs` no longer lists them. Tests that used the short labs as "some listed lab" use
  listed ones now (`test_slots.py`, `lab-slots.spec.ts`); `test_certificates.py` still borrows python-collections
  directly, which works for an unlisted lab.
- Every lab is now at the full standard (REWRITE_LIST: nothing left).

## 3 December: three short labs folded into the from-zero courses (3 of 4: JavaScript)

- JavaScript from zero, new chapter 12, **Comparing arrays, and closures** (`closures`, folder `11b-closures`): why
  two arrays with the same songs are not `===` (addresses, building on chapter 8), comparing track by track (lengths
  first, then `every` with the index), functions that return functions, closures (Scheme 1975, Sussman and Steele;
  Steele edited the first ECMAScript standard in 1997), where the variable lives (inside the arrow, in the maker, at
  the top of the file: captured as a table), `n++` giving the old value; deep equality, the `var` loop trap and
  closures in real code in Go deeper. Tasks `same_tracks` and `id_maker` on Mixtape. Slips tried and named (no length
  test, sorting first, `toString` and a track called "Rain,Rain", a count inside the arrow, a shared count, `n++`, an
  id instead of a function). Photo: Guy Steele (George Ruban, CC BY-SA 4.0); the chapter 8 picture `envelope-address`
  again; diagram `closure-steps`. No notes page. The course is 19 chapters, 38 tasks. `Promise.all` was already chapter
  16's `fetch_all`, so it was not repeated.

## 3 December: three short labs folded into the from-zero courses (2 of 4: Java)

- Java from zero, new chapter 15, **Sorted maps and rankings** (`sorted-maps`, folder `14b-sorted-maps`): why a
  `HashMap` prints in no useful order, `TreeMap` and `TreeSet` (a red-black tree), when to pick which, `merge(key, 1,
  Integer::sum)` and the `NullPointerException` of `get(key) + 1`, ranking a map by sorting its entries
  (`comparingByValue().reversed()`, a tie rule, `limit`, `getKey`) and the type witness
  `Map.Entry.<String, Integer>comparingByValue()` with the real compile error without it; `firstKey`, `headMap`,
  `groupingBy(..., counting())` and stable sorting in Go deeper. Tasks `loans_per_title` and `most_borrowed` on a week
  of Shelf's loans. Slips tried and named (HashMap order, get plus one, reversed() at the end, no reversed(), no
  limit, no type witness). Photos: a Library of Congress card catalog drawer (public domain), Joshua Bloch at JavaOne
  2005 (Billy Bob Bain, CC BY 2.0), tally marks (Gunnar Creutz, public domain). Diagram `merge-steps`. No notes page.
  The course is 19 chapters, 38 tasks; later chapter numbers moved up by one, as in Python.

## 3 December: three short labs folded into the from-zero courses (1 of 4: Python)

- Owner: "fold all three then. full standard". Each short lab's missing topic becomes one new chapter in its from-zero
  course; topics the course already taught are dropped. No folder is renamed (learners' work stays where it is); the new
  folder sorts into place (`11b-...`), and every later "chapter N" in lessons, starter comments and other labs'
  `before_you_start` moved up by one.
- Python from zero, new chapter 12, **Counting and grouping** (`counting-and-grouping`, folder
  `11b-counting-and-grouping`): `Counter`, `most_common` and its first-seen tie order, `defaultdict(list)`, the
  `dict.fromkeys(keys, [])` shared-list trap, counter maths and `setdefault` in Go deeper. Tasks `top_categories` and
  `names_by_category` on a month of Pocket's expenses. Every output captured in the lab image; the slips tried against
  the check (most_common ties, reverse=True on a tuple key, Counter of whole dicts, a plain dict's KeyError,
  `defaultdict(list())`, fromkeys, sets, sorted names), each named by its message. Photos: Hollerith's 1890 census
  dials (Marcin Wichary, CC BY 2.0), a ship's mail pigeonholes (U.S. Navy, public domain). Diagrams `defaultdict-steps`
  (playing) and `fromkeys-shared`. No notes page (no AI images for now). The course is 20 chapters, 41 tasks.

## 3 December: the rate limiter course, grown from 2 chapters to 10

- Owner: "finish one lab for now", and picked "Rate limiter, grown"; "full standard, no handwritten OpenAI generated
  images for now". Lab `rate-limiter`, a system design course with a light story: **Pinpoint**, a small company in Pune
  that sells a PIN code lookup API (ten real head post office PIN codes). Python, FastAPI, Redis 7.4, nginx as the load
  balancer, k6 load tests in the workspace too (image `labbox/rate-limiter:v2`; v1 stays for the live site). 10 chapters
  in 3 parts, 20 tasks, about 8 hours. Chapter ids `01-shared-limit` and `02-global-limit` and their task ids are kept
  (chapters 5 and 7), and so are the design review questions (chapter 7, rubric updated).
  - Part 1, one server: why limits exist (a flood measured: a polite partner's median from 20 ms to 1.23 s and back to
    20 ms with the limit), 429 and Retry-After (RFC 6585, 2012), fixed windows of any size and the edge burst (12 of 12
    through in 0.37 s), a Retry-After to the window's end, the memory of never-forgotten counts (182 bytes each),
    the sliding log and the sliding window counter (Cloudflare 2017; 32 KB a key against 281 bytes, measured), the
    token bucket with lazy refill and requests that cost more.
  - Part 2, many servers: two copies behind nginx double every in-memory limit (20 of 30 through); `INCR` + `EXPIRE` in
    one transaction (a Redis round trip measured at 25 microseconds against 0.12 for a dict); a race shown with 40
    concurrent requests (34 and 32 through instead of 10) and closed with a Lua token bucket on Redis's own clock;
    a bucket for everyone beside each key's, in one all-or-nothing script, and plans (free and pro).
  - Part 3, in production: a daily quota that renews at midnight in India (`INCRBY`, `EXPIREAT`), `X-RateLimit-*`
    headers on every answer (GitHub's, and the IETF draft's history), clients that wait with backoff and jitter
    (Brooker 2015); sign-in codes by SMS limited per phone and per visitor's address (a Redis sorted set as a sliding
    log, `X-Forwarded-For` from the load balancer; SMS pumping and the 2023 Twitter claim); a paused Redis
    (`CLIENT PAUSE`): timeouts, lookups fail open, sign-in codes fail closed with 503.
- Every output in the lessons was captured in the lab's image with Redis and nginx running as in a learner's lab;
  history facts were checked against their sources. 8 credited photos from Wikimedia Commons, 3 playing diagrams
  (`rl-two-servers`, `rl-race`, `rl-backoff`), traces and tables; no notes pages (owner).
- Checks (`tests/check.py`) are live: requests and k6 against the learner's app (Part 1 at `workspace:8001`, then
  through `lb:8080`) and the lab's Redis. Every task was run against its starter, its solution and its usual slips;
  the slips found weak checks that are now sharper (a Retry-After rounded down, a bucket without its cap, a counter
  weighted by the wrong share) and two wrong lesson lines (a missing `float()` gives 500s, not refusals).
- Redis and the load balancer start at chapter 5 (`from_chapter`), so Part 1 machines run without them.
- `labbox test-lab` now also tests a lab chapter by chapter when its chapters each have a `solution/<folder>/apply.sh`,
  and starts each chapter's starter app with its own `run.sh` before checking it (a learner's first step), so a
  starter fails because its code is unfinished, not because nothing runs.
- Track data: the system design track has two more nodes (limits on one server, limits in production).

## 2 December: memory savings per lab

- Owner: "memory saving per lab". Three changes, each measured or tested (a fourth, soft memory limits, was tried and
  taken out the same night: on cgroup v2 Docker's memory reservation becomes memory.low, which protects that memory
  from being taken back, the opposite of a saving on a server full of labs):
  - A lab's database can wait for the chapter that first uses it (`from_chapter:` on a service). Express's Postgres
    now starts at chapter 11 (chapters 1 to 10 never touch it): about 80 to 130 MB saved per learner until then. It
    starts when the learner opens chapter 11 (or sets it up, or checks it), and with the machine from then on; the
    status bar lists it only once it exists. `labbox test-lab` still starts every service.
  - Idle machines stop after 10 minutes instead of 15 (`IDLE_STOP_MINUTES`). An open lab page pings every 25 s, so
    this counts from when the page closes; files are kept and the machine restarts in seconds.
  - Java from zero, Spring Boot, Spring AI and LangChain4j set `MAVEN_OPTS` (serial GC, quick compiler, smaller
    thread stacks) in the learner's machine. Measured on a Spring Boot app: Maven's own process 244 to 122 MB (the
    machine 407 to 292 MB while the app runs), builds about 20% faster (package 2.0 to 1.5 s). The app's own process
    is left alone (the same settings take it from 186 to 109 MB, but every `java` command would print a notice).
- Checked: all labs valid, Express's test-lab green chapter by chapter, Maven offline builds and tests in each Java
  image with the new settings, new tests (`tests/test_memory_savings.py`: the database waits for chapter 11, starts
  when it opens, comes back with the machine).
- Tests keep their lab folders in /var/tmp (on disk) instead of /tmp: /tmp is a RAM disk on this laptop, so a lab
  database's files there counted against its container's memory, and Postgres on call's chapter 9 (1.44 million rows)
  was killed at its 1 GB limit in the full run. The same lab passes with its data on disk, as on the server.

## 2 December: Jarvis asks "Sir or Ma'am?" once

- Owner: "Jarvis asking the first time an account logs in: sir or ma'am? only once". Beside his orb, a small card in his
  own dark look asks "Jarvis here. Before we begin: how should I address you?" with Sir, Ma'am, My first name (typed,
  filled in from their name) and Not now (keeps "Sir"). Any answer is final and saved at once
  (`jarvis_preference.address_asked_at`, migration 0025, additive); "Call me" in his settings changes it later and
  also counts as an answer. Until it is answered he does not greet, so his first greeting already uses the answer.
  Accounts that never set "Call me" see it once too; visitors on the home page never do.
- "Ma'am" follows the same rules as "Sir" (in the greeting, then every second reply, never opening one), whatever
  spelling the model uses (a curly apostrophe, "maam", lower case). The greeting's example lines use the learner's own
  title, so he cannot copy "Sir" from them.
- Tests: backend tests (asked once for each answer, other settings do not count, Ma'am paced like Sir, the greeting's
  examples) and two browser tests (Ma'am, Not now, a typed first name; never shown again after a reload).

## 2 December: a "server busy" check before a lab machine starts

- Owner: "a server busy check". Before a new lab machine starts, the backend reads the server's free memory
  (MemAvailable in /proc/meminfo). Under `MIN_FREE_MEMORY_MB` (default 768; 0 turns it off) the machine does not
  start: the lab page shows "All lab machines are busy right now. Try again in a minute; your files are safe." with a
  Try again button, instead of an error. Nothing of the learner's is stopped or changed, machines already running carry
  on, and Read mode is untouched. `/metrics` counts the refusals (`labbox_machines_busy_total`).
- The lab page's VS Code setting (`ide`) is now sent with the lab only, not in the public course list.
- Tests: backend tests (meminfo read, 503 with Retry-After, running machines unaffected, Try again works once memory is
  back) and a browser test of the banner (the 503 faked; this laptop's memory must not decide a test).

## 2 December: no VS Code in the language labs

- Owner: "remove VS Code from the programming language labs". A new lab.yaml setting, `ide: false`, is set on the
  eight labs of the Languages track (Python, Java, JavaScript, Go and Rust from zero, Python collections, Java
  collections, JavaScript inside out). They open in the Lite editor, without the IDE | Lite switch, even for a learner
  who picked the IDE before. Their machines get no VS Code files and no extra 512 MB ceiling, and `/ide` answers "not
  in this lab". A machine built with VS Code before is rebuilt once without it, keeping the learner's home folder.
  About 140 MB saved per active learner in these labs. Every other lab keeps VS Code.
- Tests: the VS Code tests moved to the FastAPI lab; a new backend test (no mount, 512 MB, an old machine rebuilt,
  home folder kept) and a browser test (Python opens in Lite with no switch).

## 2 December: Jarvis ignores words nobody said

- Owner: "I haven't said these words to him". Two one-second sounds just after his greeting (his own voice from the
  speakers, or a noise) came back from speech recognition as "Hello, Jarvis! How are you doing today?" and "Hello
  ChatGPT, I'm ChatGPT, an AI language model developed by OpenAI...". In the current listening mode (OpenAI decides)
  a caption with more words than could be said in the audio received (over 6 a second), or a line speech recognition
  is known to make up (ChatGPT, "AI language model", "thanks for watching", subtitle credits), is now dropped: not
  shown, not kept in the history, and his reply to it stopped. The caption hint no longer says "talking to Jarvis"
  (it invited the greeting); it names the language and the lab titles only.

## 2 December: time on LabBox for each learner; visitors out of the learner lists

- Owner: "how many minutes one person has logged in or stayed active". Admin, Learners has three new columns, Today,
  7 days and All time ("1 h 25 m"). The page sends `POST /api/me/active` once a minute while its tab is in front and
  the learner moved, typed, scrolled or touched it in the last two minutes; each signal adds one minute to that
  learner's day (Indian time) in the new table `learner_activity` (migration 0024, additive). Several tabs or workers
  count one minute at most (a conditional update). A background tab, an idle learner and a visitor add nothing.
  Counting starts with this release; there is no earlier record to rebuild from.
- A home page visitor's two-minute Jarvis identity (`guest-...`) is no longer listed as a learner, counted in the
  funnel's sign-ups or in `labbox_learners_total`. The plan picker's "Free" is now "No plan" (nothing is called free).

## 2 December: new learners start at the Forward Deployed Engineer

- Owner: the dashboard should lead with FDE. With no goal from onboarding (it is off), `/api/me/next` starts a new
  learner at the Forward Deployed Engineer course instead of Python from zero. The Ukiyo dashboard also orders its AI
  labs that way (design/ukiyo).

## 1 December, night: Jarvis short but warm

- Owner: "less empathetic and too straight, yet using two to three lines". Short is never curt now: every reply starts
  from them (how they sound, what they said) in a few warm words of his own, then at most one gentle offer or a
  question about them; when they are only chatting, no lesson or lab each time; their mood is reflected lightly or
  asked about, never stated for them ("Okay, okay" had become "a steady kind of day"). The length limit stays.

## 1 December, night: Jarvis knows the lesson on a phone, and his replies are held short

From the owner's conversation on an iPhone 15 (Safari) at 1:54 am:
- On a phone he kept saying they were not in a lab, and the laser had nothing to point at: the lab page said where the
  learner is only through the older Jarvis panel, which phones do not show. On phones the page now says it itself
  (checked at iPhone 15 size: the lab, the chapter and the step reach him).
- Replies are held to their length on the server, not only asked for: an ordinary reply says no new sentence after
  150 characters or 3 sentences (about 10 seconds); an explanation or a summary they asked for gets 600 and 7. What
  is cut is neither said nor shown nor remembered. Plain words: no metaphors or flourishes.
- "Open Python lab" went to step 1 because step 1 was what was saved: the old "open lesson 1" (before the fix) had
  moved them there and the page saved it. The resume logic itself works.

## 1 December, night: Jarvis opens where they left off, minimises himself, Sir never inside a title

From the owner's conversation at 1:34 am:
- "Open Python lab" and "open lesson 1" took them to step 1 while they were at scene 7 or 8. Opening a lab now goes to
  the chapter and step they were last in there; opening a chapter goes to the step on their screen (if it is that
  chapter) or the one saved for it. A step they name ("first", "3") is still opened. "Lesson one" is a chapter.
- "Minimize the Jarvis screen" got a talk about browser windows: he now has a tool to minimise his panel or open it
  again, and the conversation goes on.
- "Sir" went inside a quoted lesson title ("What happens when you press Enter, Sir?"): a sentence end inside quotes
  no longer counts, so it goes after the quote.
- He answers what was said first (a "how are you" gets an answer), and says each thing once: at most one
  acknowledgement in a reply.

## 1 December, night: Jarvis more human, understands "na", no dashes, Sir every second reply

From the owner's conversations at 12:46 and 1:03 am (read from the live database):
- Feelings first: sadness gets a short, warm reply and a question about them, never a push back to a lab; affection is
  taken warmly, never with a lecture about being an AI. Replies shorter: a simple question gets one sentence, anything
  else two at most, a summary three.
- He understands how people talk: Indian English, Hinglish, slang. "Na", "nahi", "mat karo" and the like mean no (he
  had switched a lab to Read mode after "Na..."); when a short answer could go either way, he asks. A misheard word is
  matched to the closest LabBox name or asked about, never turned into a new topic ("I'm so" became a Terms page).
- No em or en dashes in anything he shows or says: a comma instead ("3 to 5" between numbers).
- "Sir" in every second reply (owner: "1 with sir 1 without sir"). Talking about the title ("I address you as Sir")
  keeps it: the pacing had cut it to "I address you as otherwise".
- "Open LangChain4j" came with "dashboard" too and took him home: a lab named now wins.
- No greeting and no opener when he spoke with them in the last 10 minutes (a reload after "keep quiet" brought
  "Good evening, Sir" again).
- The caption model is told who is speaking (an Indian learner, English or Hinglish in Latin letters) and the names
  they say (LabBox, Jarvis, every lab's title): "keep quiet" had come out as "Keyword", "Rust" as "Rest".

## 1 December: Jarvis no longer sounds slow and deep on an iPhone

- Owner's iPhone: his voice was slower and deeper than on the Mac (same 1.1x speed from Fish). The page made his
  playback at 24 kHz before the microphone opened; an iPhone then moves to another rate for the call and plays such a
  context slow and deep. On an iPhone or iPad playback now runs at the phone's own rate (his voice resampled to it),
  and if the open microphone changes that rate, playback is rebuilt at the new one; what was not yet heard (the
  greeting waiting for a tap) plays from the start. Computers are unchanged. Checked in Chrome with an iPhone's
  user agent and a forced rebuild to 44.1 kHz; the real check is on an iPhone.

## 1 December: Sir 2 then 1, he knows the owner's name, Jarvis can be minimised

- "Sir" with two replies between, then one, in turn: replies 1, 4, 6, 9, 11 (owner: "2 then 1, 2 then 1").
- He knows their name again (owner: "it does not know my name"): "Their name is ..., say it only when they ask". Only the
  name used to address them ("Thanks, Gaurav.", "Gaurav Sir") becomes the title; "Your name is Gaurav Sh." is said.
- A Minimise button (−) beside End-and-close (×): the panel hides, the conversation goes on, his words show beside the
  orb (owner: "when I minimise the Jarvis UI, it simply doesn't talk"; × ends it, by design).
- The volume slider no longer runs under End on an iPhone (it could not shrink below its own width).

## 1 December: Jarvis says Sir every second reply, ignores breaths, and is louder on phones

- "Sir" in every second reply (was one in four), never opening a reply (owner: "keep it every after every 2").
- A sound with no words in it, shorter than 3 seconds (a breath into a phone, a cough), gets no reply; the one already
  started for it is stopped before it is heard (owner: "i took breathe ... it sensed and listened"). Phones also ask
  OpenAI for near-field noise reduction (a microphone held close) instead of far-field.
- Louder on phones (owner: "the voice is a bit low on phone"): a compressor and a fast peak catcher after the player.
  Measured offline on three of his voice clips: 8 to 10 dB louder on average, peaks at -2.7 to -3.2 dBFS.

## 30 November: Jarvis calls the owner "Sir" only, never by name

- Owner: "it keeps me calling by name ... call me sir only. no Gaurav Sir, no Gaurav". With a title set ("Sir", the
  default), his notes no longer carry the name (the old "Learner's name" line is dropped, memories say "the learner"),
  he is told never to use it, and a last check before anything is spoken or shown turns any form of the name into
  the title, whose one-in-four pacing then applies. Names that are everyday words ("Will", "May") are left alone.
  Same on phones and computers (it is the backend). A new test covers it.

## 30 November: iPhone fixes after the owner's test (profile menu, a constant sound, Jarvis not answering)

- The profile menu (and Exit) opened behind the page on phones: a phone top bar hid what spilled out of it. It now
  opens on top of everything, Jarvis included; checked at iPhone 15 size on the home page, a course page and a lab.
- The quiet keep-awake sound that stops desktop audio from cutting his first word was heard on the iPhone as a
  constant noise. Touch screens go without it.
- "The microphone could not be opened": one iPhone tap fires three events, and each asked for the microphone. It is
  now asked for once.
- "Jarvis could not think of an answer": a sentence heard as two turns a moment apart made OpenAI refuse the second
  reply (one was already starting). He now stops that one and asks once more, at most three times, with no error.
  A new fake-Jarvis test covers it.

## 30 November: phones fit; the home hero's new shape (Ukiyo)

- Phones (owner's iPhone 15: the dashboard and Premium Reads shifted left, the certificate cut off): the top bar's text
  links (Premium Reads, Admin) move into the profile menu under 560 px, so the bar never grows wider than the screen; the
  certificate's columns and footer may shrink and wrap. Checked at 320, 393 and 412 px: no page wider than the screen.
  Jarvis stays off on phones by design (under 760 px).
- Home hero (Ukiyo): the two bold lines written bottom to top on the left, a Netflix-style screen of AI lab posters
  (names written vertically, one open; a click opens another, the open one opens the course; the label and description
  below), the rest under it. Two heroes, one per visitor: 70% the editorial course cards, 30% the poster screen,
  remembered per browser (`frontend/src/heroVariant.ts`, `?hero=cards|screen` to force one). LangGraph left out of the
  hero. Poster and card styles to compare on the development page `/hero-lab`.

## 30 November: the home page hero shows the AI courses (Ukiyo)

- The hero's picture is now a slideshow of the AI courses, one woodblock print each, changing every 3 seconds: the
  Forward Deployed Engineer first, then RAG, LangChain, LangGraph, LangChain4j and Spring AI (links to their course
  pages), then the five planned next, marked "Coming soon": Evals and observability, Coding agents on a real machine,
  Build your own MCP servers, AI security (hack and defend AI agents), Build your own AI agent from scratch. Five new
  public-domain prints (four Met CC0, one MFA Boston) in `public/ukiyo/labs/`. Dots to jump, a pause while the pointer
  is over it, still for reduced motion. Ukiyo design only.

## 30 November: LabBox at labs.telusko.com, signing in with Telusko's apps

- The AWS site moved to `https://labs.telusko.com` (an A record at GoDaddy, Caddy's own certificate); the first
  address redirects there. Sign-in now uses Telusko's apps, so learners see Telusko: a "LabBox" client in Telusko's
  Google Cloud project and a "LabBox by Telusko" GitHub OAuth app. The test scripts refuse telusko.com addresses too.

## 30 November: Jarvis listens the way OpenAI decides; the terminal reconnects

- Owner's test on AWS: Jarvis heard Hindi as made-up English, dropped real speech as noise (turns of 0.0 s), and kept
  coming back after End. Now `JARVIS_LISTEN = "openai"` (the default): OpenAI's turn detection alone decides; every turn
  it hears gets a reply at once (the model hears the audio itself; captions only fill the transcript), speech over him
  stops him at once, and only a caption that repeats his own last words (an echo) is dropped. Fish Audio only speaks.
  The earlier layer stays as `"guarded"`. Captions detect the language (no forced English). Every turn, drop, OpenAI
  error and closed connection is logged.
- "Coming soon" hidden everywhere for now (owner: "remove the coming soon from prod"): the home section, the menu and
  footer links, the dashboard card; `/coming-soon` goes to the home page. One switch brings it back:
  `SHOW_UPCOMING` in `frontend/src/components/Upcoming.tsx`.
- The profile menu's Jarvis switch is On (he leads), Quiet (only when spoken to) or Off, the same choices as his own
  settings and saved to the same setting; the two "On" options of the paused engine (offers and waits, talks first)
  did the same thing in the live one and are gone.
- Jarvis's laser works on every page (owner: "laser anywhere, everywhere"): besides lines, quoted lesson words and five
  named parts, the page itself finds what each sentence names (a button, link, tab or heading by its label, quoted
  words, six or more words read from the page), outside his own panel; "line six" counts like "line 6".
- He talks like a person (owner: "overexplaining too much ... humanise it"): one or two short sentences as a rule, a
  short version (about 60 words) when asked to explain, no lists or recaps, a question only when a person would ask.
- `tools/jarvis_rig.py`: a real check of the live Jarvis (real OpenAI and Fish with the licensed test voice, dev only,
  a few cents a run): a simulated tab streams microphone audio at real speed in 11 situations and times everything.
  First run: a turn is detected about 0.7 s after the learner stops, his voice starts about 2.1 s after; room noise
  never counted as speech; speech over him stopped him in about 0.5 s. Found and fixed: replies ran long ("keep it
  short" got five sentences), now a length rule goes with every reply. Open: a quiet TV voice counts as the learner, and
  his own voice leaking into the microphone (no echo cancellation in the rig) makes him stop himself.
- Jarvis's close button ends the conversation and closes the panel in one click; after End or close, clicks and keys no
  longer bring him back until the learner clicks his orb.
- The terminal keeps reconnecting after a dropped connection (2, 3, 5, 8, 10, then every 15 s, about ten minutes),
  showing "Reconnecting...": after a server restart it used to try once after 2 s and stay "Disconnected.".

## 30 November: more room to read, no onboarding questions, display names

- Lessons: Back and Continue moved into the footer's action row (Back, the task's main button, Continue), so the
  separate button row above it is gone and the lesson shows more lines; the arrow keys still move between scenes.
  Continue is red only when the row has no other main button.
- New accounts go straight to their labs: the three onboarding questions are off until the owner redesigns them
  (`/welcome` still works when opened directly).
- `/api/me` returns the display name (a new optional field), and the profile panel shows it instead of the username
  when one is set.

## 30 November: LabBox on AWS (trial)

- A t3.medium in Mumbai in LabBox's own VPC (no link to the account's other networks), at
  `https://labbox-aws.gauravships.systems` through its own Cloudflare tunnel; the laptop's live site is unchanged.
  Set up with the laptop's own deploy scripts; lab images copied from the laptop, not built. New: `deploy/aws/bootstrap.sh`
  (Docker, Node 22, metadata block, swap), `deploy/aws/server` (start, stop, status, ssh, allow-me), `deploy/aws/README.md`.
- Straight to the server instead of through Cloudflare's proxy: the free plan served India from Marseille (630 to 900 ms
  a request); now 170 ms for a first request and about 70 ms after. An Elastic IP, Caddy with its own certificate
  (`deploy/aws/Caddyfile`, the learner's real address for rate limits), a "DNS only" record.

## 29 November: Coming soon on the website

- Six "coming soon" cards, display only (owner: "first just show on the website"): interview reels for every lab (a
  collection per lab), labs made for you, a live leaderboard (opt-in), AI hackathons, live quiz battles, and open
  models with your own API key. On the home page of both designs (`#soon`, in the top menu), on a new public page
  `/coming-soon` (linked from the footer), and as a slim card under the labs on the dashboard. One source:
  `frontend/src/components/Upcoming.tsx`. Browser test `home.spec.ts` checks all three places.

## 29 November: Postgres on call (new full course, Gridpay)

- Course complete: 20 chapters, 40 tasks; validate --strict passes, test-lab green chapter by chapter (every starter fails, every solution passes). The slow-checkout lab is unlisted (`listed: false`), its chapter living on as chapter 5. test-lab keeps its temporary workspace under VOLUMES_DIR (on /tmp, a tmpfs here, chapter 9's data counted against the db service's memory and the server was killed); chapter 18's scripted solution stops chapter 17's recovered server first, as the README tells learners. No notes pages yet (owner).
- Chapter 20, the capstone: a 2 a.m. incident with two causes found with the course's runbook, service restored without a restart, prevention by timeouts on the database and the recharge API's role, and a blameless incident report.
- Chapter 19, who may see what: roles, pg_hba.conf and SCRAM, privileges, a read-only auditor with pg_read_all_data, and row-level security per circle office, with the deny-by-default trap that hid every consumer from the recharge API and the auditor; new diagram pg-access.
- Chapter 18, a replica for the reports: streaming replication built for real, lag read and sampled, a conflict with recovery reproduced and fixed with hot_standby_feedback, slots and their xmin, promotion and failover tools; new diagram pg-replica. The lab image is now built on postgres:19, so physical copies match the server's C library.
- Chapter 17, the DELETE without a WHERE: point-in-time recovery done for real, a WAL archive with pg_receivewal and a slot, a base backup, a copy recovered to the second before the DELETE and the wallets copied back, timelines, and a collation warning explained; new diagram pg-pitr; the lab image gains the en_US.UTF-8 locale.
- Chapter 16, backups you have tested (Part 4 begins): logical and physical backups, pg_dump formats, a dump restored and proved with counts and sums, last night's backup tested and found to have skipped the recharges for a year, roles and pg_dumpall, and GitLab's 2017 night.
- Chapter 15, too many connections (Part 3 ends): what a connection costs, measured, the slots reserved for superusers, a connection limit on the report tool's role, and PgBouncer in transaction mode serving 200 clients over 10 server connections; new diagram pg-pooler.
- Chapter 14, vacuum and bloat: dead row versions measured with pg_stat_user_tables and pgstattuple, a forgotten snapshot found as the removable cutoff in VACUUM VERBOSE and ended, space reused but not returned, freezing and transaction id wraparound; new diagram pg-vacuum.
- Chapter 13, the deadlock at month end: how a deadlock forms and how Postgres breaks it, a real deadlock report read from the server log, and a consistent lock order that turns the cycle into a queue; new diagram pg-deadlock.
- Chapter 12, recharges are frozen (chapter and task ids kept from the first version): lock modes and the lock queue, a blocking chain followed to its idle-in-transaction root and ended, and the timeouts that prevent the next freeze; new diagram pg-lock-queue.
- Chapter 11, two recharges at once: snapshots and isolation levels, a lost update caught and fixed with FOR UPDATE, write skew that only SERIALIZABLE stops, and retrying serialization failures (more than once, as the captured run shows); new diagram pg-lost-update.
- Chapter 10, money that vanishes (Part 3 begins; chapter and task ids kept from the first version): autocommit and UPDATE 0, transactions, aborted transactions and savepoints, a CHECK constraint after repairing the data, and a transfer function that is all or nothing with FOUND checks (a meter with no wallet yet proves why); photo of Jim Gray.
- Chapter 9, a billion readings (Part 2 ends): what a big DELETE costs, partitioning readings by month in India time, pruning, partitions created ahead, and retention by detaching and dropping a partition (7 ms against 396 ms and 121 MB of WAL); new diagram pg-partitions.
- Chapter 8, finding the worst query: pg_stat_statements ranked by total and by mean, an N+1 page found by its calls and replaced by one join (153 ms to 6 ms on the lab, seconds on a real network), and why one statement can be counted twice; new diagram pg-n-plus-1.
- Chapter 7, the right index: a partial index for the refund queue, BRIN for time-ordered readings (a thousandth of a B-tree's size), expression, covering and GIN indexes measured on Gridpay's data; new diagram pg-brin.
- Chapter 6, reading plans: statistics and why the planner multiplies conditions (12 estimated, 250 real), extended statistics, the three join methods timed, a subquery run once per row found by its loops and rewritten as a join (5.6 s to 45 ms); new diagram pg-joins, photo of Pat Selinger.
- Chapter 5, the slow recharge page (Part 2 begins; chapter id and task add_index kept from the slow-checkout lab): reading EXPLAIN ANALYZE, B-tree and two-column indexes measured (45 against 17,681 pages a second), CREATE INDEX's lock captured and CONCURRENTLY, an index ignored because of a function of the column, time zones in ranges.
- Chapter 4, configuration that matters: where settings come from and which wins (found: ALTER SYSTEM cannot beat this server's command line), context and reloads, memory settings, a report's sorts spilling to disk measured and fixed with work_mem on its role only, a report of everything changed on the server.
- Chapter 3, never lose a recharge: write-ahead logging, LSNs and segments, one recharge's WAL records, WAL per statement and full-page images, synchronous_commit measured (14 times faster off) and crash-tested (609 acknowledged commits lost off, none on), settings layered by database and role; new diagram pg-wal.
- Chapter 2, inside a table: pages and line pointers read with pageinspect, hidden columns and row versions, measured counts against pg_class estimates, TOAST, and reclaiming a dropped column's 20 MB with VACUUM FULL (its lock explained); new diagram pg-page.
- Chapter 1, your first night on call: Gridpay's database (rebuilt for each chapter, the same rows for everyone), psql, one process per connection, pg_stat_activity, cancel against terminate (the export job reconnects when terminated, so the check can tell), table sizes from pg_class; new diagram pg-connection.
- `setup_scope: lab` in lab.yaml (additive; default unchanged): for a course whose chapters share one system that each chapter's setup rebuilds, coming back to a chapter whose setup is not the one in place runs it again (a mark next to the workspace folder says which is). `labbox test-lab` tests such a lab chapter by chapter (setup, starter fails, the chapter's solution and its apply.sh, solution passes). Two backend tests.
- A lab can be left out of the lab list and the public catalog with `listed: false` in lab.yaml (additive; its pages still open, and a learner who passed a task in it still sees its card). For the slow-checkout lab, whose chapter moves into Postgres on call. Image labbox/postgres-transactions-and-locks:v2: Postgres 19 server and client programs, PgBouncer 1.26, psycopg (v1 stays for the live site).

## 29 November: Express, a real API (new full course, Hivelog)

- Course complete: 21 chapters, 42 tasks; validate --strict passes, test-lab green (every starter fails, every solution passes); track groups express-first, express-rest, express-data, express-production in tracks/frameworks.yaml; ROADMAP row updated; two reveal tests now use postgres-indexing-incident as the one-chapter lab. No notes pages yet (owner).
- Chapter 21, the capstone: a season report per apiary in SQL, and tests that must catch four planted bugs.
- Chapter 20, ready for production: liveness and readiness routes and a graceful shutdown, checked by sending SIGTERM in the middle of a login.
- Chapter 19 (performance): a scryptSync planted in the starter and measured under the lab's one CPU (GET /health waited 161 to 190 ms behind five logins, 25 to 27 ms with the asynchronous scrypt); my first measurement was wrong (supertest sends nothing until awaited) and was redone; an autocannon run captured (about 3,800 requests a second, p97.5 36 ms); Cache-Control on the apiary list and a 304 captured; new diagram ex-event-loop.
- Chapter 18 (configuration and logging): config.js validates process.env (PORT=8080 shown arriving as text in the starter, PORT=abc and LOG_LEVEL=loud refused together, production refused without HIVELOG_SECRET); pino JSON lines captured with levels; a request id kept from a sane X-Request-Id or made with randomUUID, in the header, every log line (log.child) and the 500 body; the check starts config.js with several environments and sends a hostile id.
- Chapter 17 (testing): node:test, node:assert/strict and supertest without a port; found that parallel test files and a test that creates a hive break each other's runs, so tests use their own database (hivelog_test, reset in before) and --test-concurrency=1; the learner writes the tests, and the check runs them on a reference copy (tests/ref17) and on four planted bugs (a 404 turned 200, a filter ignored, requireRole open, frames unlimited); a real failing test captured.
- Chapter 16 (security headers, CORS and rate limits): helmet's headers captured before and after; found that its Content-Security-Policy breaks chapter 14's inline dashboard script (the task moves it to public/dashboard.js); CORS shown to be enforced by browsers only (Hivelog still answered an evil origin); express-rate-limit on /login (401 x5 then 429, draft-8 RateLimit headers captured); tried trust proxy with no proxy and eight spoofed X-Forwarded-For guesses all got through, so the lab leaves it off and the lesson says when to turn it on.
- Chapter 15 (who is calling, Part 4 begins): a keepers table with scrypt hashes in the seed, node:crypto only (scrypt, HMAC, timingSafeEqual), POST /login with one 401 for any failure, signed tokens with an expiry, requireAuth (401, WWW-Authenticate) and requireRole (403); tried two messages for login failures and decoding a token without verifying it (a forged admin token deleted a hive); new diagram ex-token.
- Chapter 14 (static files and downloads, Part 3 ends): a dashboard page in public/ that calls the API, express.static with an absolute folder (the check starts from another folder, so a relative one fails with its own message), caching headers captured, a CSV export with RFC 4180 quoting tested on a hive name with a comma.
- Chapter 13 (migrations): the chapter starts from an empty database (setup/migrations.sh), numbered SQL files, a runner with schema_migrations and a transaction per file, npm run migrate and npm run seed; both runs captured (applied, then nothing to apply), a typo migration captured rolling back; the check refuses an edited 001 (a database that already ran it would never get the column).
- Chapter 12 (a data layer and transactions): the inconsistent total captured in the starter (13 kg in the hive, 6.5 kg in harvests after a 30 February date failed); repos/hives.js; POST /harvests in one transaction on one connection. Found that BEGIN sent through pool.query passes when requests come one at a time, so the check sends six harvests at once (then the totals disagreed: 3 kg against 2 kg); a missing client.release() exhausts the pool and now gets its own message.
- Chapter 11 (Postgres from Node, Part 3 begins): a Postgres 19 service and a setup script (setup/hivelog.sh, the same seed as before, with constraints); a pg pool, every router on SQL with parameters; the starter's glued search captured returning every hive for ' OR 1=1 -- and crashing on O'Brien (syntax error at or near "Brien"); pg's surprising types captured (numeric and bigint as text, date as a UTC Date); the NaN id slip captured (22P02); checks run on hivelog_check, never the learner's database; new diagram ex-pg-pool.
- Chapter 10 (designing the API, Part 2 ends): REST's history (Roy Fielding, 2000), the rules and status codes as tables, page-based pagination with a zod-checked query and a fixed order, POST /apiaries with 409 for a duplicate name (case ignored); the off-by-one page slip tried (page 2 showed 14 to 10).
- Chapter 9 (errors): an async route whose read fails (data.js gains inspections and loadInspections), Express's HTML error page captured in development and production, a JSON 404 and a four-parameter error handler (bad JSON 400, 413 kept, safe 500 with the stack logged); tried an error handler with three parameters (Express treats it as normal middleware, the error page comes back) and a 404 handler placed before the routers.
- Chapter 8 (validation): zod 4.6.7 schemas for POST /hives and GET /hives, every message captured from the lab's Node, unknown keys dropped (tried), coercion for query texts; zod's history checked on npm (1.0 on 7 March 2020, 4.0 on 9 July 2025, 434,902,994 downloads last week); the check catches using req.body after validating.
- Chapter 7 (routers): routes/ and middleware/ folders, express.Router, mount paths, a nested route GET /apiaries/:id/hives; the check mounts the learner's router at another path to prove it is reusable; the doubled-prefix slip tried (GET /hives/hives/3 answered).
- Chapter 6 (middleware, Part 2 begins): the chain and next(), a request logger on the finish event, requireJson answering 415; tried logging before the response (it printed 200 0.0ms for a 404) and registering requireJson after the routes (the form POST reached the route); the check captures the app's log lines; new playing diagram ex-middleware.
- Chapter 5 (request and response): req.query captured (texts, repeated keys become arrays), combinable filters, DELETE with 204 and 404; tried res.status(204).json(...) and found Node drops the body, so the lesson says so instead of calling it a slip; the Number(apiaryId) slip named by the check.
- Chapter 4 (routes, the old chapter's id and task ids kept): route parameters, the text-id slip (the check names it), POST with defaults, 201 and Location, the Express 5 undefined req.body (the check sends a form body); found that a missing return before a 404 fails silently in Express 5 (no error logged), and taught that instead of the error the first draft claimed; Express 5 path syntax ({/:id}, *path) tried.
- Chapter 3 (npm and package.json): npm init, install, ls, the lockfile and scripts captured in the lab image; found that npm in the lab (no internet) retried for minutes on a package it did not have: the image now sets npm to offline mode, so a miss fails at once with ENOTCACHED (captured); semver and ranges; the left-pad story (22 March 2016).
- Chapter 2 (how the web works): a hand-written server with node:http; request and response anatomy from a real curl -v; the request that never ends captured (curl error 28); res.end with an array captured (ERR_INVALID_ARG_TYPE, curl error 52); HTTP's history checked against the RFCs; the check gives a kind message when a request never gets an answer.
- Chapter 1 (welcome): the new course starts. Image labbox/express-api:v2 (Express 5.3.0, pg, zod, helmet, pino, supertest, express-rate-limit, cors, compression, autocannon, psql 19, offline npm cache); Postgres 19 service; live checks in the lab image with supertest. Express history checked against the npm registry (1.0.0 on 29 December 2010, 5.0.0 on 10 September 2024, 5.3.0 on 9 October 2026, 194,683,576 downloads last week); found that Express 5 passes a listen error to the callback instead of crashing, so server.js checks it.

## 29 November: Git without fear rewritten (easy, detailed, checked)

- Chapter 14 (capstone): the diagnosis, the rescue and the release re-run on the chapter's repository; the capstone keeps its no-recipe design, with the usual slips added (going back one commit instead of to origin/main, pushing before cleaning, pushing only the tag), the merge editor and the two ls-remote lines explained.
- Chapter 13 (good habits): .gitignore, check-ignore and both tag kinds re-run; steps in words; a tag made without a hash after the .gitignore task (it marks the wrong commit), a lightweight tag and git add . before the .gitignore tried; the check's tag messages now say how to delete and re-tag.
- Chapter 12 (inside git): the blob hash computed both ways and matching (6f8a202...), the chapter's real repository walked from commit to blob, steps in words (the parent line this repository has explained), the commit-hash and written-expression slips tried.
- Chapter 11 (rebase): a real check fix: squashing with `git reset --soft main` before rebasing makes one commit that deletes main's tips.md and reverts its README change, and both tasks passed; both checks now require the branch to change only trails.md, with a message that explains why. The real interactive todo list and squash message re-run; steps in words for both ways; the order rule taught.
- Chapter 10 (a pull request): branch, first push (and the no-upstream refusal), diff, fix and merge re-run; corrected the task's promise of two commits "joined into main": a plain merge here is a fast-forward, a straight line (--no-ff explained, both accepted); the check now tells a learner who merged locally to push main.
- Chapter 9 (remotes): every remote command re-run (identical hashes); steps in words; found that a learner who adds Visapur before pulling gets a rejected push and then a merge conflict (both trails added at the end of the file), which the lesson never mentioned: it now shows the real conflict, how to keep both, and how to leave the editor a plain git pull opens.
- Chapter 8 (stash and clean): every command re-run (the switch that carries the change, stash, pop, both dry runs); steps in words with the real answers; skipping the stash and an unnamed git clean -fd tried, with the check's messages.
- Chapter 7 (undoing shared history): status, revert, push and the real reflog re-run; found that a learner who copies the example's HEAD@{1} after doing the revert task gets "Add trekking tips", because every command pushes the reflog numbers down: the lesson shows the real reflog and the check now says to use the hash on the "commit: Add Visapur" line, with git branch -f to move the branch; forgetting to push tried.
- Chapter 6 (undoing local work): every diagnosis command re-run (identical); the amend's real output shown and its Author line explained; four slips tried against the check (rm without --cached, a new removal commit, .gitignore not staged, restore . losing the notes edit), each with its message and the way back.
- Chapter 5 (merge conflicts): the graph, both conflicts, the abort and the markers re-run (identical); steps in words for both tasks; committing before adding (refused), committing with markers left in (accepted by Git, refused by Check) and keeping only one credit tried, with the fix for each.
- Chapter 4 (branches): the worked example re-run (fast-forward, merge commit, -d refusing unmerged work); a real check fix: after `git branch feature/monsoon` (which does not move you onto the branch) and a commit on main, merge_combo passed with no merge at all; it now needs the monsoon commit on the branch, and combo_branch explains git branch against git switch -c; `git merge main` from the feature branch tried (Already up to date); steps in words.
- Chapter 3 (history): every command re-run and matching (the hashes are fixed by the setup); steps in words for both tasks; the check now says when an answer file was written inside the repository instead of next to it; picking the adding commit instead of the removing one tried.
- Chapter 2 (commits): every status and diff re-run (identical, fixed hashes confirmed); why the worked example's new hashes differ explained; steps in words; `git commit -a` (takes notes.txt too) and a vague message tried, with the fix for each.
- Chapter 1 (why version control): every command re-run in the lab image (the outputs match); the commit hash explained (why yours differs); steps in words; a new check message for `git init` run one folder too high, where `git status` inside trails looks right but Check said only "not a repository".

## 29 November: SQL from zero rewritten (easy, detailed, checked)

- Chapter 14 (capstone): both reports re-run on fresh data and after the earlier chapters' changes; the "sixth customer may also have spent Rs 11,213" made exact (Farhan Sharma, Rs 11,047); steps in words; the big-join slip (509 trips) and the missing November filter (31 trips) tried; ROW_NUMBER tried and shown to pick an order for the tie.
- Chapter 13 (designing tables): every statement of the worked migration re-run (UPDATE 16, seven AC sleepers renamed with one row); steps in words for both tasks; running the files twice and in the wrong order tried, with the real refusals and how to recover; the higher normal forms named.
- Chapter 12 (indexes): every timing re-measured with the lab's Postgres settings and given as a range; the first run after building an index explained (about 2 ms cold, 0.5 to 0.7 ms warm); the lesson's claim that separate indexes combine "far less efficiently" measured (a BitmapAnd over about 540,000 entries, 8.6 ms against 0.5 ms); steps in words and slips for both tasks.
- Chapter 11 (transactions): the failing script now shown before its output, every output re-run (the two-session test too); steps in words; the move script run twice (the COMMIT answers ROLLBACK) and taught as the chapter's own protection; the refund counted (38 of 45); honest note that leaving out BEGIN and COMMIT cannot be seen by the check.
- Chapter 10 (changing data): two real fixes. The raise_fares check rebuilt each route's expected fare from the buses' current kinds, so a learner who typed the lesson's own worked example (bus 4 refitted, route 13 raised) failed with "36 trip(s) on other routes changed fare"; it now compares with the original fares and only looks for a 10% rise elsewhere (tested: example plus solution passes, a missing route or date still fails). The task said Konkan Lines raises route 7's fares, but route 7 runs on bus 7 of Godavari Coaches: the title, lesson and file comments now name Godavari Coaches. Every statement re-run; steps in words and slips for both tasks.
- Chapter 9 (tables and constraints): every CREATE, INSERT and error re-run (dates now the real run's, ids 2 to 6 confirmed); found and taught a catch: with UNIQUE (trip_id, seat_no) a cancelled seat can never be resold (tried on trip 42 seat 7), and the deep dive's partial unique index was tried and shown to fix it; slips per task with the check's real messages; the UNIQUE (seat_no) slip's refusal quoted.
- Chapter 8 (window functions): all queries re-run and matching; steps in words for both tasks with their real numbers; the single-SUM running total and a window in HAVING tried and their errors quoted.
- Chapter 7 (subqueries and CTEs): all queries re-run and matching; the real error texts quoted; the almost_full slips measured: no confirmed filter gives 324, while WHERE instead of ON and COUNT(*) instead of COUNT(b.id) both give 131 by luck, and the lesson now says so and why; the empty-bus puzzle answered (156 of 480).
- Chapter 6 (totals): all queries re-run and matching (the trace's bus seats too); the GROUP BY error quoted in full; the busiest route checked for a tie (910 against 820); steps in words and slips for both tasks.
- Chapter 5 (joins): all queries re-run and matching; the ambiguous-column error quoted in full; the fare total measured before and after the join (40,155,000 against 953,617,000 paise); steps in words and slips for both tasks; the check's = NULL hint now fires even when the answer has no rows.
- Chapter 4 (text, dates and NULL): all queries re-run; a real check fix: night_trips compared eight trips in order by departs_at alone, but three leave at 21:30 and three at 22:45, so the expected order itself was luck (our run gave 233, 227, 239). The task, hint, example, starter comment, reference and solution now ask for `ORDER BY departs_at, id` (progress already earned is kept). The check now names `= NULL` and asks for a tie-breaker when the order is wrong. Steps in words and slips for both tasks.
- Chapter 3 (sorting and shaping): all queries re-run and matching; steps in words; the no-tie-breaker slip shown with the check's real message; DISTINCT without ORDER BY tried (it came back shuffled) and taught; rounding towards zero shown with -7 / 2; the whole-rupee claim counted.
- Chapter 2 (asking for rows): all queries re-run and matching; the sequential scan timed (0.35 ms, the lesson said about 1 ms) and the missing trip_id index noted; steps in words and three slips per task; the check's missing-quotes hint now quotes the learner's own word instead of always 'confirmed'.
- Chapter 1 (why databases): `\d trips` shown in full (Referenced by, Nullable explained), the error quoted as typed, the spreadsheet size claim made exact (1,048,576 rows in Excel), steps in words and slips for both tasks; the check now refuses an ordered answer whose query has no ORDER BY (it passed by luck before).

## 29 November: Rust from zero rewritten (easy, detailed, checked)

- Chapter 28 (capstone): every request re-run against the service, plus the "fast" guess (422 with serde's message) and a missing content-type (415); the router read line by line; steps in words for both tasks; "a handler that forgets a case does not compile" replaced with what the types really promise; the 2.2 MB binary measured and the container note corrected (it still needs the C library unless built for musl); the Berners-Lee photo's date checked on Commons.
- Chapter 27 (speed): every timing re-run under the lab's limits and given as a range; the copying version re-timed in the same session (76 to 77 ms against 26 to 28, about 2.9 times, where the lesson said 2.3), and "half of Rust's advantage came from not copying" corrected to a third; the kWh arithmetic explained; slips tried; the check names the split_once-twice slip. The old notes page still says "Copying cost 2x".
- Chapter 26 (async): the radio delays labelled as made up and corrected to 130 to 140 ms (the lesson said 100 to 150); every total recomputed from delay_ms; the std::thread::sleep guess tried (2.70 s instead of 0.14 s on two Tokio threads, and the timeout no longer fires); the unused-future warning quoted; the check now names a missing sort.
- Chapter 25 (threads): corrected "your lab machine has 2 CPUs, so expect about twice as fast" (the limit is a time quota: a 16 ms job still spread over many CPUs, 3.0 to 5.4 ms; a half-second job was held to it, 474 against 326 to 405 ms); the spawn-and-join-in-one-map guess measured (34 to 37 ms, slower than one thread); move shown optional in the first task and required in the second, error quoted.
- Chapter 24 (smart pointers): sizes measured, E0072 quoted in full, the double-borrow program made runnable (with the two-binary caveat); the Python reference-counting claim qualified (CPython, plus a cycle collector); "removed before Rust 1.0 (2014)" reworded (1.0 was 2015); the check now names the arm-order slip instead of showing None.
- Chapter 23 (cli): corrected the claim that `let reading: Reading` is required (the return type already tells Rust; the note is needed only when nothing else does, error quoted); record, line, byte and field in the CSV error explained; exit codes 1 and 2 measured; the glibc caveat for copying a binary added; slips tried against the check.
- Chapter 22 (testing): the unit test read line by line, steps in words, the 7.5 m/s value worked out, two slips per task tried against the check and quoted.
- Chapter 21: the iterator-against-loop timings re-run on this lab's image (release: 3.57 vs 3.67 ms, then 4.03 vs 3.97 ms, so neither is faster; debug: 13.00 vs 10.35 ms), with a note that numbers depend on the machine; the laziness Guess first tried (nothing printed; 'unused Map that must be used' and the lazy note quoted); both chains read step by step, with the check's edge cases (24.0 m/s at 1,999 kW counts, 11.9 does not).
- Chapter 20: the program's output and E0373 re-run (identical); T19's two false alarms checked against the rules' code; the starter's placeholder closure (move |_r| todo!()) and the _ explained; steps in words for alerts, with the loop order the check expects; the check's cases quoted; history checked (Church 1936, Lisp 1958, Scheme 1975, Java 8 2014).
- Chapter 19: a wrong explanation corrected: for a line with no comma, the first fields.next() succeeds (the whole text becomes the turbine) and the second, for time, returns None. Also: the starter's real E0106 quoted in full (it names a and b); E0597 and the output re-run; split's iterator, next() and the starter's let _ line explained at the task, with the check's three- and five-field cases; history checked (Tofte and Talpin 1994, Cyclone 2002).
- Chapter 18: the example program re-run (identical); the Guess first tried (E0046: not all trait items implemented, missing unit); the Display block read piece by piece (fmt, f, write!, fmt::Result) and how to turn the commented code into real code; the check's expected line quoted; history checked (type classes 1988, Java interfaces 1995).
- Chapter 17: the program's output and E0369 re-run (the demo described as the lesson's own bound-less version); the Guess first tried (String: Copy is not satisfied); the task's first line read piece by piece (first(), ? on an Option, *); history checked (Ada 1983, C++ 1990, Java 2004, Go 2022).
- Chapter 16: the three runs re-run (a good file, the glitch at line 3, the missing file; exit codes 0, 1, 1); steps in words for both tasks, with the 2,500 kW edge and the check's broken file; why 9999.0 prints as 9999; the ?-without-context slip explained; history checked (error-chain 2016, failure 2017, thiserror and anyhow 2019).
- Chapter 15: the program's output re-run (identical); main returning an error tried by moving data/ away (Error: Os { code: 2, ... }, exit code 1); Box<dyn Error> pointed forward; the turbofish, Err(_) and {field:?} explained at the task, with the exact message the check wants; the unwrap-instead-of-? slip explained; history checked (? in Rust 1.13, 2016).
- Chapter 14: the program run three more times (three more HashMap orders, the same totals); a confusing sentence fixed (4 of the 40 turbines reported, so 36 are silent); let else with continue and the starter's let _ explained; steps in words and the check's cases; the insert-instead-of-entry slip explained (each turbine would keep only its last reading); history checked (Luhn 1953, hash flooding 2011).
- Chapter 13: the program's output (28 bytes, room for 44) and the Ord error for sorting f64 re-run; NaN from 0.0 / 0.0 confirmed; steps in words for both tasks, with why total starts again for every window and the empty-window case; the leading-comma slip explained; the capacity number marked as the standard library's own choice; history checked (STL 1994, ArrayList 1998).
- Chapter 12: the starter's own E0603 and the summary output re-run (exact); the check's inputs described; the use-without-pub slip tried (a warning inside the crate, E0603 from outside); history checked (Parnas 1972, Modula-2 1978).
- Chapter 11: the program's output and E0004 re-run on Rust 1.100 (the shortened part described); the Guess first tried (warning: unreachable pattern, and the output it gives); why the guard needs *kw explained; the check's edge cases quoted (2,500 kW, faults 599 and 600, an empty line, five fields); the unwrap slip explained; history checked (ML 1973, Hope 1980, Python 3.10 in 2021, Java 21 in 2023).
- Chapter 10: the program's output re-run (identical); the Guess first's Option-plus-number tried (E0369, quoted); steps in words for classify, with a block as a match arm explained, and the check's calm-wind fault case; the empty-log slip tried (index out of bounds: the len is 0 but the index is 0); history checked (Hoare 1965 and 2009, Haskell's Maybe 1990).
- Chapter 9: a wrong explanation corrected. The lesson said T31 is not flagged because of the expected > 0.0 test, but 0 kW is never below 80% of 0, and the method without that test passed the check (tried); the lesson now gives the real reason for it (an idle turbine's meter can read slightly negative). Also: 'the energy in moving air grows with the cube' made exact (the power it carries), with Betz's 59% limit; parts and collect() explained; the no-trim slip tried (ParseFloatError); output re-run.
- Chapter 8: the program's output and the char-boundary panic re-run on Rust 1.100 (the boundary demo now described as the lesson's own three lines); steps in words and the check's edge cases for turbine_id; the &str -> &str signature linked to chapter 19; the len() - 6 slip tried (with 3 readings: attempt to subtract with overflow); 'the first security bug with its own name and logo' softened to one of the first.
- Chapter 7: the deep dive's non-lexical-lifetimes example was not about borrowing (it copied the value); it now moves the println! before the push, which compiles (tried); output, E0502 and E0106 re-run (the shortened part explained); the early return for an empty log and NaN explained; slips tried (dividing by log.len() without as f64; comparing and assigning kw without *); the check's cap case quoted.
- Chapter 6: 'C's malloc and free (1972)' made exact (C is from 1972; malloc and free were in its library by the late 1970s); the program's output and E0382 re-run (exact); the starter's own error quoted so learners read it in their file first; the mut parameter tried without (E0596, with its help).
- Chapter 5: the program's output re-run (identical); the 18 generating hours checked against Monday's 24 numbers (4 calm, 2 storm); steps in words for both tasks, with the check's cases; [f64; 24] and += explained at the task; slips tried against the check (<= 3.0 makes 3 m/s too calm; a semicolon after a branch is a mismatched-types error).
- Chapter 4: the program's output and the semicolon error E0308 re-run on Rust 1.100 (the quoted lines now match the real copy, 2 and 3); the tip-speed formula derived step by step with the check's cases; max_energy_mwh read before the task that calls it; 'tail' explained; history checked (FORTRAN 1957, FORTRAN II 1958).
- Chapter 3: a gap in the check closed. All three energy cases divided evenly by 60, so converting after a whole-number division, (power_kw * minutes / 60) as f64, passed; the check now also tries 40 kW for 20 minutes (13.33) and says when the fraction was lost. Also: the program's output and the overflow demo re-run (a debug panic, 4 in release), the demo marked as written for the lesson; kW times minutes over 60 explained; why 60.0 and how as binds; steps in words.
- Chapter 2: the program's output and the E0384 error re-run on Rust 1.100 (exact); the task function's first line read (pub, u32, -> u32), todo!() explained, and the no-semicolon return explained where it is first needed; steps in words; slips tried (dividing first gives 0 MW; parsing '12.5 m/s' without removing the unit panics with ParseFloatError { kind: Invalid }); shadowing in a quick check re-run (20).
- Chapter 1: the broken program's three errors re-run on Rust 1.100 (they match; the shortened part explained, 'and 57 others'); rustc --explain pointed out; a repeat cargo run timed (0.17 s); why 40 times 2.5 prints as 100; steps in words for both tasks; slips tried (text without quotes; as i32 on 2.5 gives Capacity: 80 MW).

## 29 November: Linux on call rewritten (easy, detailed, checked)

- Chapter 15: the incident walked through tonight on the lab machine from its own setup (exit 7, Permission denied, the missing logs folder, start.sh printing 'started' and exiting 0 after an error, the PermissionError in the log, then ok and the plan); the method in words without giving away the fixes; a tip for stale copies on the port; watchdog steps in words and two slips tried against the live check (no cd; logging even when healthy). The Linux lab is done: 15 of 15 chapters, validate --strict passes, test-lab green. Notes pages are still the old ones (no new images tonight).
- Chapter 14: the real-server examples verified on a real Ubuntu 24.04 machine tonight (systemctl status cron, cron.service and apt-daily.timer matched; only dates and memory moved); the lab machine's PID 1 and the absence of systemctl and crontab confirmed and said; the tar backup example re-run; steps in words for both tasks; slips tried against the live check (a relative ExecStart; hour and minute swapped; 5 instead of */5).
- Chapter 13: ss -ltn corrected. The lesson showed it empty before the app starts, but on the lab's private network a name server always listens on 127.0.0.11 (tried on an internal network like the lab's); the lesson now shows and explains that line. Also: the lab network has no way out (curl exit 6, confirmed against the backend's internal-network rule and a real run); ss -ltnp, the address-in-use error, curl -i, the status codes, 000 with exit 7, jq, the app's log, nc -zv (IPv6 refused, then IPv4 succeeded) and time_total re-run; steps in words for both tasks; slips tried against the live check (curl -i headers in the file; trusting curl's exit code for a 500; no --max-time, for which the check now gives a hint).
- Chapter 12: a wrong output corrected. The lesson showed echo $USER printing learner, but the lab's terminal starts bash -l directly, without the login program that sets USER, so it prints an empty line (tried in a real login shell); the lesson now says so and uses whoami. printenv's first lines re-captured from an interactive login shell (the old ones had COLUMNS and a random hostname); export, one-command settings, defaults, PATH, which and the broken PATH re-run; steps in words for both tasks; slips tried against the live check (single quotes in start.sh; a relative bin in PATH; PATH replaced, so ls is not found).
- Chapter 11: every demo re-run after the setup (for over words and files with their line counts, the # and % cuts, basename and dirname, the echo dry run, while, while read on the plan, a function, case, an empty glob with and without nullglob); the report's expected first and last lines quoted; steps in words for both tasks; slips tried against the live check (cutting only the front leaves sky-0001.JPG; counting the header).
- Chapter 10: a hole in the check closed. A deploy.sh with only set -e passed, although with TARGET unset it still runs rm -rf /site before stopping (the Steam accident the chapter itself tells); the check now puts a harmless recording rm first on the PATH and refuses a script that reached that line. Also: every demo re-run on the lab machine (the broken deploy, quotes, the args script, [ ], strict mode, exit 127 for an unbound variable, pipefail on and off, the unset-TARGET run); steps in words for both scripts; the unquoted-$1 slip tried against the check.
- Chapter 9: the df example corrected: it showed a 7.5G tmpfs from a scratch machine, while real lab workspaces live on the hosting computer's disk; the lesson now shows that and explains each column. Also: /dev/full, du down the tree, the debug log's real size, the deleted-but-open 50,000,000 bytes found by lsof +L1, and truncate re-run; steps in words for both tasks; slips tried against the live check (rm on the open log; naming the two visible scripts, which now gets a message about the unseen backup.sh).
- Chapter 8: a wrong number corrected. The lesson showed the runaway at 100% CPU; with this lab's real limit (half a core, resources xs) ps and top show about 50%, and the lesson now explains that it takes all of what the machine is allowed. Also: the job messages, signals, the stubborn hogger, wait and exit 143 re-run in an interactive shell; top's columns and docker-init explained; nproc showing the host's 16 cores explained; steps in words for both scripts; four slips tried against the live check (pkill -f stops itself; KILL alone is too fast; no nohup; $$ instead of $!).
- Chapter 7: a check crash fixed. Setting the keys folder to 600, the very mistake the lesson's Guess first describes, made the check fail with 'PermissionError: Permission denied' instead of a message; it now explains that a folder needs x and suggests 700. Also: every command re-run (id, /etc/passwd, the refused touch and ls /root, stat, the chmod sequence, ./hello.sh vs bash hello.sh, the locked folder, chown refused, umask 0022, /etc/shadow, /tmp's t); steps in words for both tasks; slips tried against the live check (chmod 777); ssh noted as not installed on the lab machine.
- Chapter 6: every output re-run after the chapter's setup (find by name, type and size, du -sh, grep -r, -rn, -rl, -exec ls -lh, xargs wc -l, the empty -size +500k -size -1M); why the quotes matter shown with a real run (find . -name *.log, unquoted, found only ./x.log); steps in words for both tasks; the DB_PASSWORD-without-= slip explained from its real output (database.env comes first).
- Chapter 5: every grep, awk and sort output re-run on the access log (58 /images, 13 404s, the 5xx lines, the 404 pages, the status ranking, text vs number sort, the 556.438 ms average); steps in words and slips for the three scripts, each tried against the live check (grep ' 50' gives the right 60 today but 58 of 70 on an unseen log; top_ips with its counts left in; sort -k6 -r without -n); the check now recognises a script that ignores $1 and reads access.log by name, and says exactly that.
- Chapter 4: every pipeline and redirection re-run after the setup (the split build output, 23 ERROR lines, uniq alone 58, the counts per target, the CSV top three, exit code 1, tee's 9, the empty out.txt from ls nope); the 2>&1 ordering shown with a real run (the pipe got the 3 problems); steps in words for both tasks; slips tried against the live check (the both-streams line saves the progress lines too; uniq without sort).
- Chapter 3: every output re-run after the chapter's setup (head, tail, wc, wc -l <, ls -lh, cat -n, sed -n, the man page's first lines, man -k); the first line of recent.log quoted; steps in words for both tasks; slips tried against the live check (saving wc -l's full answer, '1249 observations.csv'; >> instead of > giving 40 lines); 'that shape is the same on almost every server' softened to what is true.
- Chapter 2: every command re-run on the lab machine (mkdir without -p, tree, cp without -r, rmdir on a full folder, the space-in-a-name error, the globs and echo, the cp-twice surprise, file on the practice photos, a leading dot never matched by *); steps in words for both tasks; slips tried against the live check (mv to a folder not yet made); the backup check now explains the commonest mistake (cp -r run twice puts a second copy inside) instead of a generic 'not an exact copy'; the tidy pass message said twelve files (it is thirteen).
- Chapter 1: the worked example was wrong. It ran cat tara/dishes/dish-3/status.txt from inside tara/dishes, which fails with 'No such file or directory' (tried); it now uses the right relative path, and the mistake is taught with its real message. Also: ls -l read column by column in a table; total 4 explained; 'ls is hashed' explained; why uname shows the host's kernel (a container) explained; the Linus photo's caption checked on Commons (Perth, 2003); steps in words for both tasks; the whole-sentence slip tried against the live check.

## 29 November: Redis in practice rewritten (easy, detailed, checked)

- Chapter 17: the incident recreated from the chapter's own setup and every fact re-measured (KEYS session:* at 2,457 and 2,628 us, the two ZRANGEs at 5,727 and 9,128 us, analytics:raw at 17,546,528 bytes, a DEL of its copy at 12,460 us while UNLINK never reached the slow log, the SCAN walk at 30 calls of 142.5 us); slow-log ids and SCAN cursors explained as run-specific; steps in words; slips tried against the live check (a single r.scan call counts 1,000 of 30,000; DEL analytics:raw is caught by the slow log). The Redis lab is done: 17 of 17 chapters, validate --strict passes, test-lab green (every starter task fails, every solution task passes, on the real Redis stack). Notes pages are still the old ones (no new images tonight); chapter 8's page shows an outdated 124 bytes.
- Chapter 16: two real problems found. The hash_tags check took the first cart and wishlist it found, so a learner who had first made customer:42:cart without braces still failed after making the tagged pair; it now judges the best pair (both cases tried). And sending REPLICAOF redis 6379 to the main Redis, the easy slip, is not refused: we tried it, Redis answered OK, made itself a replica of itself with its link down, and refused every write with READONLY. The lesson now warns about it and gives the way back (REPLICAOF NO ONE). Also: INFO replication on both sides, the READONLY write, and all six key slots re-run; quoting tagged names in the terminal explained; the notes page's alt text said parentheses where the page shows curly braces (fixed).
- Chapter 15: the restart re-run tonight on a copy of the lab's Redis with the same start-up options (DBSIZE 2 before, 0 after; appendonly back to yes from the start-up options), and 'everything gone' made exact (what is lost is what was written after persistence was switched off; earlier keys logged by the AOF come back); a restart with persistence on re-run (the cart survived); BGSAVE, LASTSAVE and rdb_last_cow_size (565,248) re-run; the Redis 7 appendonlydir read from disk (base, incr and manifest files) and the incr file's tail shown; steps in words; the appendfsync always slip tried against the check, whose message said 'always always' (fixed).
- Chapter 14: the incident recreated from its own setup and investigated again (the OOM error, 64.27M of 64M, 35,007 keys, evicted_keys 0, --bigkeys output, debug:log at 25,659,240 bytes, 39.53M after UNLINK); the volatile-lru test re-run (64.00M, 17,945 pages evicted, all five carts still there); mem_fragmentation_ratio (1.17) and maxmemory-samples (5) read from the server; the deep dive's '124 bytes a price' updated to chapter 8's new measurement (92); why UNLINK and DEL work on a full Redis explained; what the check accepts said plainly.
- Chapter 13: the commandstats example corrected. '1 full ZRANGE cost as much as 1,800 GETs' divided an average of two very different calls; measured separately tonight (GET 0.32 us, top-ten ZRANGE 5 us, the full ZRANGE 3,111 us) it is about 9,700 GETs, and the lesson now says why averages hide this. The four benchmarks re-run (200,400; 90,991; 2,262,443; 14,641 SETs with 100 KB values, the one that moves most); MEMORY USAGE re-run (10.8 MB, an earlier run 9.7 MB); the slow log re-run after the real setup (1,343, 2,879, 3,569 us); rejected_calls and failed_calls explained; slips tried against the live check (storing the newest entry's key) and explained (a threshold of 10 means 10 microseconds).
- Chapter 12: every stream command re-run after the chapter's real setup (XADD, XLEN, PUBLISH answering 0, XPENDING's summary and detail with about 600,000 ms idle and a delivery count of 2, XAUTOCLAIM); the example ID's date made exact (22 November 2026, 2 pm UTC); steps in words for the first task; the $-instead-of-0 slip tried (the group sees none of the existing orders) with the way back (XGROUP DESTROY); XDEL vs XACK explained for the rescue task.
- Chapter 11: the double booking re-run (3, 5 and 5 customers told yes), the release that stole token-A's lock re-run, and the fixed app re-run (exactly 1 of 30, three times; token-B's release refused, token-A's accepted); a real Python slip tried against the live check ('is False' never matches redis-py's None, so all 30 were told yes); two mistakes Check cannot see named honestly (a lock with no lifetime, a release outside finally); how the release check works explained.
- Chapter 10: the race re-run ('it fails the same way every time' corrected: one run let 18 through to -1300, the next all 20); the EVAL script re-run (150, 50, then -1 with 50 left); the fixed app re-run (200 200 200 429, then 5, 409 15, 0 left three times). Two honest notes from tries against the live check: EXPIRE after every INCR passes (the bug only shows over minutes), and removing only the 100 ms sleep from the racy redeem passed three times on this quiet machine though the race remains; the lesson now says both, and tells learners to use the script.
- Chapter 9: the stampede re-run on the starter (30 catalogue calls in 1.9 s) and the solution (1 call in 1.8 s); identical TTLs of 60, then jittered ones; MGET of the counters confirmed (29 hits, 7 misses); slips tried against the live check (checking then setting the lock in two commands let 2 requests through in one run, explained as chapter 2's race; random.uniform gives a float, and redis-py refuses it with 'ex must be datetime.timedelta or int'); the check's '2 call' message now reads '2 calls'.
- Chapter 8: two numbers corrected from tonight's runs. Redis's own counters showed 3 misses, not 2, and the lesson now says exactly why (the /savings call read two counters that did not exist yet). A cached price costs about 92 bytes, not 124 (100,000 prices took used_memory from 1,232,528 to 10,435,256 bytes), so a million cost about 92 MB; the story's '124 MB' and the recap follow. The notes page image still says 124 bytes: its caption now gives the measured 92, and the page needs a redraw. The savings outputs (0.9, 13.5, 0.96, 144.0) and the on-time example (0.714) re-run; steps in words and slips (swapped counters, the 0/0 guard); 'two INCRs per read' corrected to one.
- Chapter 7: every timing re-run on the lab (three 1.5 s starter requests; the cached app 1.526 s, then 0.0007 and 0.0011 s; caviar's 1.5 s miss); 'the catalogue was asked once instead of three times' made exact (catalogue:calls is a running counter that went from 3 to 4); r.set(..., ex=60) explained; slips tried against the live check (storing without ex fails with TTL -1; writing the new price in set_price passes the check but leaves the copy with no lifetime, which TTL showed as -1, so deleting stays the advice).
- Chapter 6: every output re-run on the lab (hello_redis, the 501, three imports at 68, 68 and 57 ms with 2003, 2001 and 2001 network reads, the four-price pipeline, 2000 SETs 39.2 vs 8.3 ms); total_reads_processed explained; why the pipelined import shows 7 round trips, not 1; slips tried against the live check (orders as text; no empty test gives a 500, not a 404; pipe.execute() inside the loop is 2000 round trips again).
- Chapter 5: a wrong number fixed ('Asha's score is now 10, not 80': she had 70; 80 was Ravi's), from a real run; every set and sorted-set output re-run (SINTER, SUNION, SDIFF, ZRANGE, ZINCRBY, ZREVRANK, ZRANGEBYSCORE); steps in words and slips for the tasks (ZADD 5 dal sets dal to 5, tried against the check; SINTERSTORE's first key is the destination); case-sensitive members noted; a small HyperLogLog measured at 104 bytes.
- Chapter 4: 'a small hash, by default up to 128 fields' corrected from the lab's own server (CONFIG GET hash-max-listpack-* says 512 fields of up to 64 bytes; OBJECT ENCODING says listpack); every hash and list output re-run; the recent:42 example now says what the list held before (it looked like it appeared from nowhere); how a multi-value LPUSH orders its values explained; the WRONGTYPE case tried; the RPUSH then RPOP slip tried against the check (it takes o3 and leaves o1, o2); BRPOP tried with a push one second later.
- Chapter 3: every TTL output re-run on the lab's Redis (117 after 3 s, -2 after expiry, -1 after a plain SET, KEEPTTL keeps 600, the EX 0 error); OTP explained; the backslashes in the session value explained; slips tried against the check (EXPIRE 30 thinking minutes gives 30 seconds) and explained (EX 5, PX 300, SET then EXPIRE leaves a gap); active expiry tied to the real hz setting (10); subexpiry in INFO keyspace explained.
- Chapter 2: every command re-run on the lab's Redis; 'without quotes Redis would think you sent three words' corrected to what happens (SET reads the extra words as options: ERR syntax error); slips tried against the check (a small b in basket; DEL with a pattern deletes nothing and answers 0); an honest note that Check sees only the final numbers, so it cannot tell DECRBY from SET; --scan piped into DEL tried (5); OBJECT ENCODING and SET ... GET re-run.
- Chapter 1: every measurement re-run on the lab's Redis 7.4 (compare.py gave 0.019 ms and 77,882 times; benchmark 175,746 SETs and 204,498 GETs a second); how compare.py times one answer explained; p50, p99 and max shown from a real --csv run (0.135, 0.311 and 12.247 ms); epoll and io-threads confirmed from INFO and CONFIG; O(1) and O(N) explained; 'Valkey speaks exactly the same commands' made exact (it began from 7.2; everything this course uses works on both); history checked (first public release 26 February 2009); slips tried against the check (storing '0.08 ms', a thousands comma in 175,746).

## 29 November: Go from zero rewritten (easy, detailed, checked)

- Chapter 18: wc, cut, sort and uniq explained tool by tool, with the pipe; why strings.Split is safe for this file and chapter 15's reader for others; the line-counting order explained; DepotReport got steps in words following the plan; the totals checked by hand (48 kg, 285 minutes, 40.7); slips (counting a line after the blank test gives [5 6 9], dividing ints gives 40.0, a nil BadLines); the generics example run (12 and 2.5); what the report is worth. The Go lab is done: 18 of 18 chapters, validate --strict passes, test-lab green. Notes pages are still the old ones (no new images tonight, at the owner's request): all 18 chapters need a new sketchnote later.
- Chapter 17: the Tacoma Narrows story made exact (1 July to 7 November 1940, about 65 km/h of wind) and 'every big bridge is tested in a wind tunnel' softened to what is true; the test file read line by line; the red output explained piece by piece; NextStop got steps in words (the % route); the wrong-expectation output re-run (the line is 21, not 18, and depends on the table's rows); the starter's one-row table tried against a planted bug (PASS) with go test -cover (60%); mutant and mutation testing defined; the test_eta task got steps in words and -v explained; what tests are worth.
- Chapter 16: 'doing many things at once is the reason Go exists' made exact (one of the three reasons from chapter 1); millisecond, concurrency, blocking, data race, fatal error and deadlock defined; every program re-run with this lab's own limit of half a processor (900ms vs 300ms held; race.go stopped all three times); channel syntax and chan<- explained; the quote attributed exactly; both tasks open their TODO lines with steps in words; slips tried (no Wait gives five empty strings, appending gives finish order like [A E D C B], no mutex crashes, Lock without Unlock deadlocks, real message quoted); the race detector noted as unavailable on the lab machine (needs cgo); 100,000 goroutines measured (about 0.3 s on half a processor) and what that saves.
- Chapter 15: three real problems found and fixed. The check feeds a quoted comma ("snacks, jelly"), but the lesson pointed to strings.Split, which splits it into 4 pieces and fails: the lesson now teaches encoding/csv (FieldsPerRecord, blank lines, io.EOF), with a table of both tried on that line. The solution counted the row with no category under "" although the task says skip it: fixed, and the check now includes such a row. The lab.yaml examples said go run ./cmd/summary, but the folder is ./summary: fixed. Lesson: CLI and CSV defined; readfile.go and args.go read line by line; flags and arguments explained; stdout vs stderr and $? explained; exit codes checked on a built binary (1); steps in words for both tasks; slips tried (Split, a missing empty-category test gives 7 categories, the header that skips itself); cross-compiling measured (Windows .exe 2.7 MB).
- Chapter 14: JSON explained with its history (Douglas Crockford, ECMA-404, RFC 8259); the go.mod lines and go list read; why the package is called manifest; struct tags defined; two broken tags tried (go vet reports both, which Check shows as 'does not compile'); marshal and unmarshal defined; Unmarshal without & tried (vet warning and the runtime error quoted); case-insensitive key matching tried; broken JSON's error quoted; nil list gives null, empty gives [] (tried) explains the task's rule; both tasks open their TODO lines with steps in words and expected output; checksums and MarshalIndent explained.
- Chapter 13: the history added (%w, errors.Is and errors.As arrived in Go 1.13, 2019; errors.Join in 1.20); wrap.go read from the bottom up, with a table of the error's three layers; %v tried (errors.Is false); petty cash explained; both tasks open their TODO lines with steps in words; strconv's sentinel errors shown (ErrSyntax, and ErrRange from a 20-digit number); slips explained (%v, a fresh errors.New loses strconv's error, no 0-or-less test makes Withdraw(100, -50) give 150); defer's arguments are worked out at once (tried: deferred sees 1); errors.As and errors.Join re-run; why wrapping matters at 3 in the morning.
- Chapter 12: a gap in the check found and closed. Circle area was checked only for radius 2, where the wrong formula 2 times pi times r gives exactly the right 12.566, so a wrong Area passed; the check now also tries radii 1 and 3 and says when the distance round the circle was used. Lesson: Java's implements explained; deliver.go read line by line with its sums (40 and 35); io.Reader explained; the missing-method error quoted; Stringer output explained; both tasks open their TODO lines with steps in words; type switch, embedding (25), nil interface re-run; why interfaces make Go easy to test.
- Chapter 11: copy.go traced line by line in a table; address and pointer defined at first use; the copy rule tried on an int too; a table of the two jobs of *; methods and receivers explained before the task; nil, dereference, SIGSEGV and addr=0x0 explained; Swap slips tried with real results (swapping the pointers gives 1 2, two lines give 2 2, the XOR trick turns Swap(&z, &z) into 0); stack, heap, escape analysis and the garbage collector explained, with go build -gcflags=-m printing 'moved to heap: p'; pointer arithmetic refused (real error); tasks open their TODO lines.
- Chapter 10: the story's 'different every round' corrected: two real runs shown, where Go starts each walk at a random place and two rounds can match; fmt.Println prints maps sorted (since Go 1.12) explained so it does not confuse; hash tables explained; the map and struct code read line by line; the history made exact (random order from Go 1.0, a new map design in Go 1.24); a tie without a tie rule tried 20 times (poha 16, bun 4); string < explained; the nil-map panic quoted; both tasks open their TODO lines with steps in words.
- Chapter 9: the check required Unique(nil) to return an empty slice, which the lesson never said: now taught (nil vs empty, and why JSON cares) and in the task text; a table of start, length and capacity; every output line of shared.go and sorting.go explained; sorting the caller's slice tried (marks come back reordered); maps introduced properly before the set; map vs slices.Contains timed on this machine (about 3 ms vs 215 ms for 20,000 items, 1.05 s for 40,000); 'append roughly doubles' corrected from a measurement (doubles up to 512, then 848, 1280, 1792, 2560); van[:2:2] tried; tasks open their TODO lines.
- Chapter 8: a real bug found and fixed. The lab's own CleanName solution capitalised by bytes (w[:1]), which the lesson itself warns against, and turned 'éLAN rao' into '��lan Rao'. The solution now works by runes, the check tries 'éLAN rao' (with a kind message when a letter is cut in half), and the hint says to work on []rune. Lesson: bytes defined; José shown byte by byte; UTF-8 explained with measured sizes (नमस्ते is 18 bytes for 6 runes, 🚚 is 4); strings are immutable (the real error quoted); tidy.go read line by line; Split vs Fields tried (Split of an empty string gives 1 piece); the byte-cut slip shown; normalisation tried (e plus accent is not equal to é).
- Chapter 7: exceptions explained before saying Go has none; zero values and nil explained; slices.go read line by line (append alone refused, slicing past the end panics, both quoted); strconv and Atoi named; 'the most written line in all of Go' softened; TrimSpace shown to be needed (Atoi refuses ' 7'); a strings.Cut table from real runs; ParseAmount got steps in words and a table of a real first try's quiet bugs (1.5 gives 105, -3 gives -300, 12.505 gives 1705); the error-handling debate made exact.
- Chapter 6: the 1947 moth story made exact (relay 70; engineers said 'bug' since Edison); the stack trace read line by line in a table, with inlined (...), the ? hex argument values and +0x offsets explained; the empty-van fix tried; a table of compile error, panic and logic bug; the debug print tried on van.go (and the leftover fmt import error); Delve noted as not on the lab machine; tasks open their TODO lines; slips tried (i <= len panics with index out of range [3] with length 3); what a quiet bug costs.
- Chapter 5: the four Java and five JavaScript loops named; += and -= explained; the counting loop traced lap by lap; a table of the four shapes of for; 'while' tried (a syntax error) and the unused i error quoted; runes printed as numbers (80 117 110 101) and Unicode explained; both tasks open their TODO lines with steps in words; slips tried (i < n gives 10, a total inside the loop gives 5, no ToLower gives 0 for AEIOU while Hello World still gives 3); break, continue and range 3 re-run; what loops cost.
- Chapter 4: the year's length corrected (about 365.2422 days; 365.2425 is the Gregorian calendar's average) and the 1582 story made exact (4 October followed by 15 October); a table of the six comparisons and a truth table for && and ||; && before || and short-circuiting explained; shipping(3) traced question by question; the switch read line by line; truthy and falsy defined; both tasks open their TODO lines with steps in words; slips tried with real messages (else on a new line, if without braces, if kg = 3, missing return, grades from the bottom up gives C for 80, forgetting the 400 rule); fallthrough tried.
- Chapter 3: binary and 'no exact form' explained; 'exactly 0.3 is stored' corrected (the exact sum is rounded once to the nearest float64, and 0.1+0.2 == 0.3 is true only for constants, tried); := vs = and untyped constants explained; int8 wraparound and math.MaxInt printed; a table of the Printf verbs; the task needed if before chapter 4 taught it, so a short if is taught here; division by zero tried three ways (+Inf, panic, compile error); money in paise explained; slips tried (%d gives ₹0.5, %2d gives ₹0. 5, float64(s/t) gives 0, Round gives 33).
- Chapter 2: 'most languages hand back one answer' made exact (others pack several values into one bundle); a table of parameter, argument, return and result; / and % with 245 explained; every output line traced to its line of code; the assignment-mismatch error tried; a new step explains run.go, the library package and the module path; both tasks now open their TODO lines; -7 / 2 is -3 (tried); slips tried (missing return, (hours + minutes) * 60 gives 1020); named results, variadic and function values re-run.
- Chapter 1: the 2007 build story made exact (Rob Pike's C++ build of about 45 minutes); every line of first.go, crash.go and fixme.go read aloud (package, import, func, slice, index, :=); the panic's goroutine, +0x73 and exit status explained; compile error vs panic table; go run timed (two seconds with an empty cache, 0.03 s cached) and go build measured (2.3 MB, static); the go:build ignore line explained with the real 'main redeclared' error; ten slips tried with their real messages. Notes image kept (needs a new sketchnote later).

## 29 November: Jarvis leads the conversation

- The night's record: `JARVIS.md` starts with the current state and a table of what was tried, what worked and what
  did not; `specs/jarvis-status.md` maps the specification's items to done, different on purpose, and left.
- The laser finds lesson text reliably (any quotes, punctuation or case, across formatting; the step title by name)
  and he can take them to the dashboard or a course page ("close this lab").
- Captions in English only (other scripts and Hinglish translated). He knows where they are after opening a place (waits
  for the page; told when the lab or chapter changes). The laser follows what he names ("line 15 in main.py", a quoted
  lesson sentence, Check, the terminal), opening the file first. No "let me take a quick look". Read and Action mode on
  request. A laser pen for learners (Laser button or Alt+L).
- After a refresh he is never silently stuck: the microphone starts at once if it was allowed before, and a bubble
  beside the orb says "Click anywhere to hear Jarvis" until a click or a key allows sound.
- He connects by himself and speaks up at good moments: a new chapter, a passed Check, a finished chapter, a task that
  keeps failing, coming back after a while, seeming stuck, a tip in a quiet stretch, a break after a long session.
  "How chatty" in his settings (Leading by default, Normal, Quiet). He keeps reconnecting after drops and wakes on a
  click after an idle end. What he says shows beside the orb; a red dot while the microphone is on. Migration 0022.

## 29 November: Jarvis notices what happens in LabBox

- His laser: when he talks about a line of their code, words in the lesson, or a button, a red laser underlines or
  circles it as he says it, then fades (like Excalidraw's). Only with "see my screen".
- He opens a lab, chapter or step when asked ("open chapter one", "next step", "take me to the Python lab"), without
  a reload; locked labs and impossible places are refused with a reason.
- No more faint machine sound in a quiet room: the speaker's keep-awake sound plays only around his speech, as a
  soft low rumble (silence otherwise, measured).
- He never asks a learner to paste, upload or send anything (it is a voice conversation): he looks it up himself.
- He notices sooner that they have finished speaking (turn detection "high": about 0.8 s instead of 1.6 to 2.1 s;
  short answers no longer merged in a noisy room), measured on test speech in three conditions.
- His voice holds one steady level (no more wavering): the player keeps one gain for his loudest moment, learned and
  remembered, instead of riding each syllable.
- No more crackle on his loud syllables: a look-ahead limiter in the player replaces the compressor (measured: no
  clipping left, even for a much louder voice at full volume).
- Speaking speed 1.08 (owner).
- While they talk, the page tells Jarvis quietly when they press Check (what failed and why), open a chapter, a command
  fails in the terminal, or the tutor answers. After a second failed Check on the same task he offers help once (if he
  may speak first). Secrets hidden; follows the "see my screen" switch.

## 29 November: Jarvis knows the learner's LabBox history

- Every conversation starts with "Today so far" (time on LabBox, labs, Checks, chapters, the drill). Two new lookups:
  recent activity day by day (lessons read and for how long, every Check and why it failed, chapters, predictions,
  drills, tutor questions, certificates) and one lab's story chapter by chapter (time, tasks passed or stuck, hints).

## 29 November: Jarvis sees the LabBox screen and terminal

- When he needs to, Jarvis looks at the learner's LabBox page: the lesson step and task, the open file with unsaved
  code and cursor (Lite editor) or the lines on screen (VS Code), the last Check, the tutor's answer, and the
  terminal's last lines. Only LabBox, only when he looks, never stored; secrets hidden on the page and again on the
  server. A switch in his settings (on by default) and "What Jarvis can see". Migration 0021.

## 28 November, late: Jarvis listens and thinks with OpenAI Realtime, speaks with Fish Audio

- Reply length fits the question: short and complete by default, long only when they ask for an explanation (each
  reply asked for with its own length; a short draft is swapped, unheard, when the words ask for detail).
- "Sir" no longer in every reply: in the greeting, then at most one reply in four, never opening a reply (enforced
  on the server, since the model alone kept saying it).
- Silent "..." replies after a new conversation started (the page kept old reply numbers) fixed; invented captions
  ("main Python seekhna chahta hoon" from a short noise) stopped: no vocabulary hint, and impossibly fast words count as noise.
- A short question that shared words with his last reply was taken for his echo and ignored ("What do you say?");
  the echo check now compares word pairs, so only his own sentences coming back count.
- His first words were cut on a Bluetooth speaker (it mutes on silence): a faint -60 dBFS hiss under his output keeps
  the speaker awake while Jarvis is connected.
- Speaking speed 1.05 (owner: "tone it down to 1.05").
- Noise no longer cuts him off (owner: "my chair's sound cut off the talk"): a sound over his voice lowers it; he
  stops only for a voice (the page checks pitch, 20 ms at a time) or real words; noise and a short "okay" let him go
  on, and noise leaves the conversation. While he is quiet, he speaks only once the words show it was speech. The page
  tells the server while it still plays him. The sphere is bigger and orange throughout. 347 fast backend tests.
- Jarvis's look (owner: "change the ui to this", a holographic sphere): an original canvas drawing, a 3D shell of
  glowing points and circuit fragments with a bright tangle of filaments in its core, amber for his voice and teal for
  the learner's; the round button shows a small version.
- Speaking speed 1.1 to compare with 1.2 (owner: "set the speed 1.1, I need to check"); the best version so far is
  tagged `jarvis-best-2026-11-28` at 1.2.
- One OpenAI Realtime connection per conversation hears the learner, decides turns (semantic), answers in text;
  Fish Audio speaks each sentence. Continuous microphone, instant barge-in, echo cancellation on speakers (his voice
  through a local WebRTC loop), an echo guard, his read-only tools, automatic reconnection. 341 fast backend tests.

## 28 November, late: Jarvis hears normal speech, leads the conversation, and has a new console

- Voice detection retuned for laptop microphones (quiet speech, short answers, syllable gaps); speech recognition heals
  itself and retries the same words; he opens every conversation like a person and keeps it going; a new console with a
  live visual, a transcript and one control bar. Checked with real calls at a normal speaking level on both designs.

## 28 November, night: Jarvis live on Fish Audio, step 6 (the browser side)

- One Jarvis for the whole app (`JarvisLive.tsx`), voice detection and a playback queue that an interruption silences
  at once, the specification's states and controls, usage, history and memory views; the realtime Jarvis stands down
  (`JARVIS_ENGINE=fish`).
- Real calls through Chrome's fake microphone on both designs: greeting, recognition, streamed Fish Audio speech,
  interruption, memory. A race that could lose an interrupted reply's record is fixed and covered by a test.
- 334 fast backend tests; the Jarvis tests also on Postgres and Redis.

## 28 November, night: Jarvis switches back to the Fish Audio specification (`specs/jarvis.md`)

- The owner's call: the OpenAI Realtime work stays in the code (and `specs/jarvis-realtime.md` stays) but Jarvis is
  built on Fish Audio again. The five Fish Audio steps are restored from git (`aa4f124`, `49912b2`, `f63563d`,
  `3a9b894`, `e02d131`); their migration is now `0020` (0019 is the realtime session details). 61 Jarvis tests pass.
- The voice comes only from `FISH_VOICE_ID` in `backend/.env`. A community "Jarvis" clone was declined (the
  specification itself asks for an original voice).

## 28 November: Jarvis gets his voice (verse, processed in the browser) and the rest of the realtime specification

- The owner picked verse with the "cinematic" and "AI system" mixes; both are built into the page
  (`jarvisVoice.ts`, a pitch worklet), checked against the audition's clips. Learners can choose Cinematic, AI system
  or Natural.
- Usage and cost now come from OpenAI through the server's own connection to each call; one conversation per learner;
  a goodbye sentence at a limit and a server hang-up after it; the specification's states, mute, reconnect and the
  learner's own captions; names never from usernames; evening until 9 PM. Migration `0019` (additive).
- Tested: 28 backend tests, and a real call through Chrome's fake microphone (interruption, captions, server usage).

## 28 November: Jarvis on OpenAI Realtime: the owner's new specification, the audit and a real voice audition

- `specs/jarvis-realtime.md` (word for word) is the active Jarvis specification; `JARVIS.md` has the audit (Phase A).
- `tools/jarvis_voices.py` rebuilt as a repeatable audition: the specification's six test lines read word for word
  (checked against the transcript, retried up to 3 times), one session per voice and instruction variant, a listening
  page with blind mode and scores on the ten criteria. `tools/jarvis_voice_measure.py` measures pitch, pitch range and
  pace. Round 1: all 10 voices; round 2: ash, echo and cedar with four instruction variants. 114 clips, $0.65.

## 28 November: Jarvis live (Fish Audio) reverted and parked

- The owner chose to improve the OpenAI realtime voice built the night before instead. Steps 1 to 5 of the Fish
  Audio build are reverted (the `app/jarvis_live/` package, its routes, migration 0019, `msgpack`, its tests); none of
  it had been pushed, and no database other than the throwaway test ones ever ran migration 0019. `specs/jarvis.md`
  and the plan in `JARVIS.md` stay, with the commits to restore it later.

## 28 November: FastAPI course, Part 4, "Production" (chapters 16 to 21); the FastAPI course is complete

- 16 Passwords and tokens (pwdlib's Argon2 hashes with their salts shown, a dummy hash for unknown users, an OAuth2
  password-flow `POST /token`, a JWT taken apart), 17 Protecting routes (`OAuth2PasswordBearer`, `jwt.decode` and
  the three errors it raised for an expired, broken and forged token, 401 vs 403), 18 Async and background tasks,
  19 Middleware, CORS and settings (`X-Process-Time`, a real CORS preflight allowed and refused, `pydantic-settings`
  refusing `LOSTDESK_MAX_PHOTO_MB=lots` at start-up), 20 Live updates with Server-Sent Events (`fastapi.sse`, event
  names, ids and `Last-Event-ID`), 21 Capstone (claims in one transaction, then going live).
- Measured in the course image: an Argon2 hash takes about 46 ms; a background task took the match route from 1.51 s
  to 0.012 s; `asyncio.gather` took a search from 0.80 s to 0.40 s; five simultaneous requests to an `async def` with
  `time.sleep(1)` took 5.01 s, against 1.01 s with `await asyncio.sleep(1)` or a plain `def`. FastAPI 0.165 sends `:
  ping` after 15 silent seconds on an SSE stream (read in its source). Found on the way, and taught in chapter 21:
  `fastapi run --workers 2` on a fresh SQLite file made both workers run `create_all` at once, one failed with
  "table item already exists", and the parent stopped the whole server.
- Three photos (Edmondson railway tickets, a Wellington platform clock, a split-flap board caught mid-change), five
  playing diagrams (`fastapi-login-token`, `fastapi-auth-check`, `fastapi-event-loop`, `fastapi-middleware`,
  `fastapi-sse`), six sketchnotes.
- The course: 21 chapters in 4 parts, 42 tasks, 1,050 minutes, 14 photos, 15 playing diagrams, 21 sketchnotes; lab
  valid, test-lab green (every starter fails, every solution passes). Track data in `tracks/frameworks.yaml` now has
  the four parts; the cover test now expects the new cover scene. 296 fast backend tests pass.

## 28 November: FastAPI course, Part 3, "Structure and data" (chapters 11 to 15)

- 11 Dependencies (`paginate` and the `require_desk` guard; Fowler's 2004 naming), 12 A real database (SQLite through
  SQLModel 0.0.50: table model, engine, a `yield` session dependency, tables created in `lifespan`; the SQL itself
  shown with `echo=True`), 13 Create, read, update, delete (a family of models, `where` filters in SQL, `sqlmodel_update`),
  14 Bigger applications (an `app/` package with routers, relative imports, API metadata), 15 Testing your API (pytest
  and TestClient, `dependency_overrides` with an in-memory database and `StaticPool`).
- Real measurements: an index on `station` in a 200,000-row table took a lookup from 6.11 ms (`SCAN item`) to 0.187 ms
  (`SEARCH ... USING COVERING INDEX`). SQLite's `LIKE` found `UMBRELLA` in "green umbrella" (and the lesson warns that
  PostgreSQL's does not).
- Slips captured, and two corrected from a first guess: a missing `commit` makes `refresh` fail with "is not persistent
  within this Session" (not a silent null id); a router included while the old routes stay gives a "Duplicate Operation
  ID" warning and untagged docs.
- Checks: each task's app is imported fresh (the check clears SQLModel's shared table registry first); the testing
  chapter runs the learner's tests on the real app, on three planted bugs (`tests/testing/`), and on a copy whose real
  database refuses to work, which is how it proves the override (a first version searched the test file for the word
  `dependency_overrides` and was fooled by the TODO comment).
- Two photos (the IBM 350 disk, a crash test dummy), three playing diagrams (`fastapi-dependency`, `fastapi-session`,
  `fastapi-test-override`), five sketchnotes.

## 28 November: FastAPI course, Part 2, "Models and responses" (chapters 6 to 10)

- 6 Fields and nested models (Field rules, ISO 8601 dates, lists with a limit, a nested Location; a field_validator in
  the deep dive), 7 Response models (the return type as a filter: a passenger's contact is stored but never shown;
  `ResponseValidationError` captured), 8 Status codes and errors (201 Created; your own exception `AlreadyClaimed`
  and a handler that answers 409), 9 PUT, PATCH and DELETE (`exclude_unset`, 204 No Content), 10 Headers, forms and
  files (`X-Desk-Key`, web forms, a checked `UploadFile`; the folder ships a real 77-byte PNG to send with `curl -F`).
- Every output captured in the course image, the slips included: a plain `model_dump()` wiping three fields, an
  unhandled exception's `main.AlreadyClaimed: (1, 12)` and its 500, `list` vs one model as a return type (500), a
  header parameter named `desk_key` reading the wrong header, `await` outside `async def`, a 204 route returning a
  dictionary (FastAPI still sends an empty body).
- Four photos (a semaphore signal, the Rokko Liner's instant frost glass, a Library of Congress card drawer, a Civil
  War era stamped envelope), three playing diagrams (`fastapi-response-filter`, `fastapi-exception-handler`,
  `fastapi-patch-merge`), five sketchnotes (one redrawn: "by default" was lost). Sketchnote alt texts for the whole
  course are now generated from the sketch data, so they always match the page.

## 28 November: FastAPI becomes a full course; Part 1, "First steps" (chapters 1 to 5)

- The one-chapter "FastAPI: your first API" (Ravi's Snack Corner) is being rebuilt as a full course, at the owner's
  request ("Fast API rewrite complete full standard"): **Lostdesk**, the lost-property API of a city metro, following
  the official FastAPI tutorial at FastAPI 0.165.0 (the version the docs show, released 18 November 2026). Chapter id
  `01-menu-api` and task ids `menu` and `price` are kept, so earlier progress counts.
- New image `labbox/fastapi-first-api:v2` (v1 stays for the live site until it is deployed):
  `fastapi[standard-no-fastapi-cloud-cli]` 0.165.0, SQLModel 0.0.50, PyJWT 2.15.1, pwdlib (argon2) 0.4.2,
  pydantic-settings 2.16.3, pytest 9.2.0, every package pinned in `warm/requirements.txt`, so checks run offline.
- Part 1: 1 Your first API (history from PyPI's real release dates), 2 How a request travels (HTTP, captured with
  `curl -v`), 3 Path and query parameters, 4 Validating input, 5 Request bodies. Ten tasks; hidden checks in
  `tests/check.py` call each chapter's app with TestClient from a fresh copy of its folder and recognise the usual
  slips (a bare list, a missing `: int`, `{"error": ...}` with 200, `items[offset:limit]`, ...).
- Found while capturing: `/docs` cannot load inside the Preview tab without `--root-path`, because Swagger UI asks the
  site's root for `/openapi.json`; the run command now passes `--root-path /preview/fastapi-first-api/8000`
  (FastAPI's "behind a proxy" option) and chapter 1 explains it. Every output in the lessons was captured in the new
  image (the dev server's banner, every 422 body, 405 with its `allow` header, the real reason phrase "422
  Unprocessable Entity").
- Five photos (Helsinki's tagged lost umbrellas, Transport for London's Baker Street office, the first web server at
  CERN, a Stockholm metro ticket gate, Berlin's lost-property office in 1973), four playing diagrams
  (`fastapi-request`, `fastapi-http`, `fastapi-validation`, `fastapi-body`), five sketchnotes (general summaries, the
  owner's new sketchnote rules). The Phase D backend and browser tests now start the app from `01-first-api/`.

## 28 November: JavaScript chapter 18 rewritten (easy, a little detailed, checked); the JavaScript lab is done

- Chapter 18, "Capstone": every output re-run on a lab machine. The terminal pipeline (`cut -d, -f2`, `sort`,
  `uniq -c`, `sort -rn`, the pipe) explained piece by piece; the 41 good rows now accounted for line by line (the
  header, blank line 9, and bad lines 16, 24 and 32, two of which the category count cannot see). The `read_totals`
  task had no way to see its result; it now has a `node -e` command and the real output.
- The `monthly_report` check missed chapter 13's own trap: an empty amount (`Number("")` is 0), the real file's line
  16. A report built with `Number.isNaN` alone passed the check while printing `42 rows` and `bad lines [24,32]`. The
  check now has a small file with exactly that row (`tests/check.js`, tried: the solution passes, the slip fails with
  a message that names it).
- Slips added and tried against the real check: the empty amount, numbering after filtering blank lines, and no guard
  for an empty file. The Express pointer made exact (a lab, an order-tracking API); "most large projects use
  TypeScript" softened to "many". New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 17 rewritten (easy, a little detailed, checked)

- Chapter 17, "Testing": the test run re-run on a lab machine. The red report in the lesson had lost four summary
  lines and the stack line; it now shows the real spec output, says what is cut (six `at` lines and the
  actual/expected block), and names the two test files `node --test` found. Found on the way: piped into another
  program, Node switches to the TAP format; the deep dive now explains it.
- Slips added and tried: `index + 1 % count` (still 3: `%` goes before `+`), and `assert.throws(formatDuration(-1),
  RangeError)` without the arrow (the test fails on the correct code, and why). New sketchnote page, a general summary
  of the chapter.

## 28 November: JavaScript chapter 16 rewritten (easy, a little detailed, checked)

- Chapter 16, "Files and the command line": every output re-run on a lab machine, with the finished tool's three
  cases (exit 0, 1 and 2) shown. "For its first fourteen years JavaScript lived only inside browsers" made exact
  (Netscape's server ran it from 1996); V8 named. Why `readme-demo.js` counts 9 lines for an 8-line file (the empty
  piece after the last new line) explained; `\n` and `continue` explained where they appear.
- The standard-error claim tried (with `>`, the error stayed on screen and the file was empty). The task now says to
  rethrow errors other than ENOENT, as chapter 13 advised.
- Slips added and tried against the real check: `Number.isNaN` lets `-5` through, and `File not found` printed with
  `console.log` (`got exit code 1 and ""`). New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 15 rewritten (easy, a little detailed, checked)

- Chapter 15, "Async": every output re-run on a lab machine; the two download styles timed (901 ms and 300 ms), and
  why the file prints `true true` instead. `setTimeout`, milliseconds and `Promise.resolve().then` explained before the
  puzzle; the one-thread claim qualified (Node keeps helper threads for slow jobs; your JavaScript runs on one).
- The `fetch_all` check told a learner who returned raw promises that the order was wrong (it showed `[{},{},{},{}]`);
  it now says they gave back promises, not prices, and to await `Promise.all` (`tests/check.js`, tried).
- Slips added and tried against the real check: no `Promise.all`, `await` inside a plain arrow (Node's confusing
  `SyntaxError: missing ) after argument list`), never throwing in `retry`, and `i <= times` (3 tries). New sketchnote
  page, a general summary of the chapter (redrawn once: "Promise.all runs tasks" blurred who starts the work).

## 28 November: JavaScript chapter 14 rewritten (easy, a little detailed, checked)

- Chapter 14, "Classes": every output re-run on a lab machine. Method, getter (and why there is no setter for
  `#plays`) and `**` explained at first use; the private-field SyntaxError tried and quoted; the `try`/`catch` around
  `later()` in `lostthis.js` pointed out, and why `this` is `undefined` there (class code is always strict mode).
- Slips added and tried: `new Error` instead of `new RangeError` (the check's real message), changing the balance
  before checking (`-700`), `toFixed(2)` giving text, and `Math.PI * radius * 2` (the distance round the circle,
  18.28). New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 13 rewritten (easy, a little detailed, checked)

- Chapter 13, "Errors": every output re-run on a lab machine. The `parse_age` check demanded a TypeError for `"-1"`,
  while the same chapter teaches RangeError for "a number, but out of bounds" (the worked example throws RangeError
  for a quantity below 1). A learner who followed the lesson was told they were wrong. The check now accepts either
  for `"-1"` (`tests/check.js`; both readings tried and passing), and the task says so.
- The worked example run on six inputs, the results shown; `null.length`'s full message; the starter's quiet output
  explained (plain `Number` never throws, so the file's `try` catches nothing); `error.cause` tried.
- Slips added and tried: `Number.isInteger` alone (`parseAge("")` returns 0) and `Number.isNaN` alone in `safeSum`
  (`bad: [ 'x' ]`). New sketchnote page, a general summary of the chapter (redrawn once: "NaN and undefined never
  throw" overstated it, since using `undefined` does throw).

## 28 November: JavaScript chapter 12 rewritten (easy, a little detailed, checked)

- Chapter 12, "Modules and JSON": every output re-run on a lab machine. Chapter 2 promised that chapter 12 explains
  `if (require.main === module)`, and it never did; it does now, with why the Check button needs it. The pretty-printed
  JSON was cut off mid-object; the whole output is shown. `new Date(0)` (1 January 1970, UTC, the `Z`) explained.
- A second JSON error tried and quoted (the trailing comma). "npm, the largest software library in the world" made
  exact ("millions of packages, more than any other language's").
- Slips added and tried: forgetting `JSON.stringify` (an object, not text), `count` not from the songs, and no `??`
  for missing songs (`TypeError ... reading 'map'`). New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 11 rewritten (easy, a little detailed, checked)

- Chapter 11, "Array methods": every output re-run on a lab machine, the three `parseInt` calls each tried on their
  own (and `parseInt("10", 36)` is 36). New: the arrow-with-braces trap (`(n) => { n + 1 }` gives `undefined`, tried);
  `s` and `startsWith` explained; `Object.groupBy` dated (2024) and its real output, `[Object: null prototype]`,
  explained.
- Why sorting by length alone keeps kiwi before date is now taught: `sort` is stable (a promise since 2019).
- Slips added and tried: `> 40` (`[72, 90]`), no tie-break (`['fig', 'kiwi', 'date', 'apple', 'banana']`), and
  sorting the caller's array. New sketchnote page, a general summary of the chapter (redrawn once: the first box said
  every method leaves the array alone, which is not true of `sort`).

## 28 November: JavaScript chapter 10 rewritten (easy, a little detailed, checked)

- Chapter 10, "Counting": every output re-run on a lab machine. Hollerith made exact (nearly 63 million people;
  punched cards explained; 1880 by hand took about eight years, the 1890 first total about six weeks; merged in 1911,
  renamed IBM in 1924). "has is fast however big the Set grows" is now measured: a million numbers, `includes` about
  1.4 ms per question, `has` well under a thousandth of a millisecond, with why.
- What happens without `?? 0` is now shown (`{ jelly: NaN }`, tried).
- Slips added and tried: no lower-casing (`{ jelly: 2, Cookie: 1, JELLY: 1 }`), forgetting to sort
  (`['toast', 'mint']`), and repeats (`['b', 'a', 'b']`, the check's second case). New sketchnote page, a general
  summary of the chapter.

## 28 November: JavaScript chapter 9 rewritten (easy, a little detailed, checked)

- Chapter 9, "Objects": every output re-run on a lab machine. The deep dive said the array form of destructuring was
  shown in chapter 8; chapter 8 showed the spread, which is something else. The array form is now shown
  (`const [first, second] = playlist;`). Strict mode explained where `Object.freeze` mentions it, with both behaviours
  tried and the real error quoted; the shallow-copy claim tried (`copy.album.name` changed the original).
- Braces and `song[key]` explained; the cart loop's output shown; the quick check's `TypeError: Assignment to constant
  variable.` quoted. How to lower a price by a percent and round to two decimals is now in the lesson (17.991 to 17.99).
- Slips added and tried: forgetting `qty` (35), changing the item in place, a new object without `...item`, and
  `price - percent` (10 and 949). New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 8 rewritten (easy, a little detailed, checked)

- Chapter 8, "Arrays": every output re-run on a lab machine. "Plain sort() sorts it like a dictionary" was not true (a
  dictionary would put apple before Zebra); it now says what really happens: text compared one character at a time by
  Unicode number (`Z` is 90, `a` is 97). The arrow in `(a, b) => a - b` was used three chapters before arrows are
  taught; it is now explained in one line. `push`/`pop` and the Java comparison made exact.
- Deep dive made concrete with tried output: `toSorted` and `with` on Node 22, and the hole printed as
  `[ <5 empty items>, 'x' ]`.
- Slips added and tried: sorting without a copy (right answer, but the caller's array becomes `[90, 72, 66, 45]`, which
  the check catches), and plain `sort()` with `reverse()` (`[9, 3]` for `[9, 10, 100, 3]`). The starter's output and
  the check's number case for `unique` are now described. New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 7 rewritten (easy, a little detailed, checked)

- Chapter 7, "Strings": every output re-run on a lab machine. The emoji step said the spread `[...text]` counts "real
  characters" and should be used for "many scripts of the world"; tried, that is not true for a skin-tone emoji
  (👍🏽 counts 2) or for Hindi (नमस्ते counts 6, a reader sees 3). The lesson now says what spread counts (whole Unicode
  characters) and the deep dive shows `Intl.Segmenter` (3 and 1, tried). Unicode, the 1995 limit and 2010 for emoji
  explained.
- The deep dive said chapter 8 shows why plain sorting gets accents wrong; it does not. The tried fact is now here:
  `"é" < "f"` is `false`, `"é".localeCompare("f")` is `-1`. Index, method, `at(-1)` and the regular expression's parts
  explained at first use.
- Slips added and tried: `split(" ")` (7 pieces), no empty-text check (1 word), and the empty piece in `cleanName`
  (`TypeError ... reading 'toUpperCase'`). New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 6 rewritten (easy, a little detailed, checked)

- Chapter 6, "Finding bugs": every output re-run on a lab machine, the REPL session too (it opens with
  `Welcome to Node.js v22.23.5.` and a help line, which the lesson left out). The moth story made exact (relay 70,
  9 September 1947, relays explained) and the joke explained: engineers had called faults bugs since Edison's time.
- The empty-playlist fix now shows its real output. The cut `node:internal` lines are said to be cut.
- Slips added and tried: `<=` with the start fix (`NaN`, even for `[]`); for `canAdd`, three right answers checked
  (`room > 0`, `room >= 1`, `count < limit`) and the one that keeps the bug (`count <= limit`). `console.table`'s
  `(index)` column explained. New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 5 rewritten (easy, a little detailed, checked)

- Chapter 5, "Loops": every output re-run on a lab machine. The first step used a list, `seconds[i]` and `.length`
  (chapter 8) without a word, and showed the "Up next" lines from a loop it had not shown yet; both now explained.
  Why `let i` and not `const i` explained. The deep dive said chapter 13 uses `continue`; it is chapter 16.
- Slips added and tried: `i < n` (`sumTo(5)` gives 10), resetting the total inside the loop (5), creating it inside
  the loop (`ReferenceError: total is not defined`, with why), and no `toLowerCase()` (`"AEIOU"` gives 0 while
  `"Hello World"` still looks right). The `<=` quick check now shows the real `undefined`. Gauss's 5050 told, hedged
  as a story. New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 4 rewritten (easy, a little detailed, checked)

- Chapter 4, "Decisions": every output re-run on a lab machine. `truthy.js` used a list, a `for...of` loop and
  `JSON.stringify` four chapters before they are taught, without a word; each is now explained in one line, with the
  chapter that teaches it. Boolean, `>=` and the optional `else` explained at first use; `if (x = 0)` tried (it never
  runs, and `x` becomes 0).
- The calendar made exact: the year is about 365.2422 days (the lesson said 365.2425, which is the Gregorian rule's
  average), the Julian calendar's 365.25, the ten days measured against the spring equinox, and the drift left today
  (about a day in 3,000 years). The leap-year task had no run command; it has one now.
- Slips added and tried: ranges in the wrong order (`grade(80)` gives `"C"`), no impossible-values test
  (`grade(101)` gives `"A"`), and the leap rule without the 400 case (`true false false`). New sketchnote page, a
  general summary of the chapter (redrawn once: "at least one" was lost).

## 28 November: JavaScript chapter 3 rewritten (easy, a little detailed, checked)

- Chapter 3, "Values and types": every output re-run on a lab machine. The Patriot story made exact (25 February
  1991, Dhahran; a tenth stored in 24 binary digits; 0.34 s after about 100 hours; the Scud hit an army barracks, 28
  soldiers died); the caption no longer calls it a "decimal rounding error", and the lesson says the Patriot's numbers
  were not JavaScript's kind, only the same root. "Your laptop's chip does it" replaced by the real reason (IEEE 754,
  the same in Python and Java). Binary explained at first use.
- "Fixing typeof null would break millions of websites" replaced by the fact (a proposal to fix it was turned down).
  The jars picture's caption now says JavaScript calls both 17 and 12.50 `number`. New tried facts: `Number("abc")` is
  `NaN` but `Number("")` is `0`; `9007199254740993` prints `9007199254740992`.
- Slips added and tried: `Math.round` without the tenths (33), `toFixed(1)` giving text, no zero guard (Infinity), and
  `"₹" + paise / 100` (`"₹12.5"`). New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 2 rewritten (easy, a little detailed, checked)

- Chapter 2, "Functions": every output re-run on a lab machine. The "square tiles" picture on the step about
  `minutesOf` showed 4 x 4 = 16, which has nothing to do with that function; it is replaced by a table that walks
  through the call `minutesOf(245)` with the real values (`4.083333333333333`, then `4`). Body, argument, calling and
  `Math` explained where they first appear; why `minutesOf(59)` is `0` explained.
- "Java would refuse to even start" made exact ("many languages, Java among them, would refuse to run this"). The
  starter's empty line and `0`, and the `require.main` and `module.exports` lines, are now explained before the first
  task.
- Slips added and tried: ordinary quotes instead of backticks (prints `Hello, ${name}!`), a missing `return`, and
  `hours + minutes * 60` (902 for 2 hours 15 minutes). New sketchnote page, a general summary of the chapter.

## 28 November: JavaScript chapter 1 rewritten (easy, a little detailed, checked)

- Chapter 1, "Your first JavaScript program": every output re-run on a lab machine (Node 22.23.5). The lesson said
  `3 * 4` was on line 3; it is line 4 of the file (line 1 is a comment, now explained). The outputs were cut after the
  first `at` line without saying so; the lesson now says what the terminal really shows (seven more `at` lines from
  `node:internal` and `Node.js v22.23.5`) and why the course cuts them. `5:30` explained.
- History made exact: about ten days in May 1995, named JavaScript in December; Gmail was 2004, Google Maps 2005 (the
  timeline said both 2005); "old code keeps working" hedged to "almost always", with the reason.
- Node, the terminal, `cd`, `&&`, comments and `*` explained where they first appear. Slips added and tried: missing
  quotes and `Console.log` for the first task, the `)` after the `;` for the second. New sketchnote page, a general
  summary of the chapter (owner's sketchnote rules, 28 November).

## 28 November: Java chapter 18 rewritten; the Java lab is done (18 of 18)

- Java chapter 18, "Capstone": "the inherited `equals`" was ambiguous in a chapter about inheritance (it meant the
  previous developer's `equals`; the inherited method is `hashCode`); reworded. The Long Room's letters checked
  against the photo: they run up each bookcase, one per shelf, and the analogy now says so; the photo lead says why
  the library is here.
- Checked on a lab machine: the starter's Book (`same hash code: false`, 2 in the set) and the fixed one, the
  starter's empty report and the solution's (`total 30086.0, 41 rows, average 733.8`, `bad lines [16, 24, 32]`), and
  the `wc` and `cut | sort | uniq -c` counts. Slips added: a hash code from more fields than `equals` uses, a
  misspelt `hashcode`, and line numbers counted past the blank line 9 (`[15, 23, 31]`). New sketchnote page.
- The whole lab: validate passes; test-lab green (every starter fails, every solution passes).

## 28 November: Java chapter 17 rewritten (easy, a little detailed, checked)

- Java chapter 17, "Testing with JUnit": "almost every Java project on Earth uses it" made "the most used testing
  library in Java", and the plane story marked as a story; Hubble's error given in micrometres (about 2) with the
  1.3 mm lens; the photo lead ties a wrong test to "check that your tests can fail"; a hint for "at most twice".
- Checked on a lab machine: the red run line by line (times vary, now said), the green run after the fix, the
  backwards report from `assertEquals(Fines.lateFee(8), 18)` (`expected: <19> but was: <18>`, now taught), and the
  late-fee numbers (7, 8, 10 and the cap). Slips added (small numbers only, no very-late test, no negative test).
  Found, not changed: `mvn -o package` fails in this chapter's folder because its jar plugin is not stored offline;
  no task needs it. New sketchnote page. Part 3 complete.

## 28 November: Java chapter 16 rewritten (easy, a little detailed, checked)

- Java chapter 16, "Packages, jars and Maven": "`-o` means offline: LabBox machines have no internet" was wrong (the
  lab machine reached Maven Central, HTTP 200); `-o` is now explained as "do not go online; everything is already
  stored here". The build error has three lines, not two (line 8 names `Catalog` twice, columns 9 and 31); "millions
  of Java libraries" made "hundreds of thousands of libraries, in millions of versions"; Maven's date given as its
  1.0 in 2004; the container photo's lead ties the label and the box to packages and jars.
- Checked on a lab machine: the failing build, the fix (moved and given its `package` line), `target`'s contents,
  `jar tf` line by line, `java -cp target/classes shelf.App`, the `no main manifest attribute` error, and the
  runnable jar. Slips added and tried: half the package fix, `<mainClass>App</mainClass>` (`Could not find or load
  main class App`). New sketchnote page.

## 28 November: Java chapter 15 rewritten (easy, a little detailed, checked)

- Java chapter 15, "Files and a command-line program": the punched-card photo's "a few hundred thousand cards per
  aisle" could not be checked and is gone; the lead now ties one card per record to one line per record.
- Checked on a lab machine: `Members.java` (4 lines, the blank one skipped), the `NoSuchFileException` trace,
  both `split` results, `Args.java` with words and without (exit 2), the starter's `0 categories, rent null`, the
  solution's `6 categories, rent 18000.0` (the no-category row skipped, now said), `Summary` with `--top 2`, the
  default 3, `--top 10`, and the missing file (`exit 1`). Slips added: no `-1` (the out-of-bounds crash), errors on
  `System.out`, no `System.exit(1)`, `args[2]` without `--top`. New sketchnote page.

## 28 November: Java chapter 14 rewritten (easy, a little detailed, checked)

- Java chapter 14, "Lambdas and streams": "the biggest change since it was born" is now "often called" it, with
  the year (2014); "2004 style" explained (generics arrived in Java 5 that year); anonymous class and the meaning of
  `compare`'s negative, positive and zero results explained; "natural order" defined.
- Checked on a lab machine: `OldAndNew.java`, `Pipeline.java` (2954 pages), `Lazy.java` (only Dune checked), the
  long-titles example, the guess, `orElse`, and both tasks (starter output now said). Slips added and tried: `> 40`,
  the two sort rules reversed (`[apple, banana, date, fig, kiwi]`), sorting the given `List.of` (throws). New
  sketchnote page.

## 28 November: Java chapter 13 rewritten (easy, a little detailed, checked)

- Java chapter 13, "Exceptions": Ariane 5 told plainly (a decimal copied into a slot for small whole numbers, too
  big, an exception nobody handled, about 37 seconds) with a photo lead tying it to the chapter; "every language
  designed since has left checked exceptions out" was too strong (Swift makes callers handle `throws`); now "most
  popular languages designed since, like C# and Kotlin".
- Checked on a lab machine: `Catch.java`, the `Caused by:` trace (rebuilt as `Cause.java` and run: lines 7 and 20
  as quoted, with the further `java.base` lines now mentioned), the unreported-exception compile error,
  `Finally.java`, and the starter and solution of `Ages` (both outputs now in the lesson). Slips added: no cause,
  range before parsing, `catch (Exception e)`, `Integer.parseInt` for `2.5`, and the empty string's real message.
  New sketchnote page.

## 28 November: Java chapter 12 rewritten (easy, a little detailed, checked)

- Java chapter 12, "Generics, records and enums": unboxing named where `int number = shelf.second()` needs it; the
  "javac refuses" claims now quote the real errors (`Integer cannot be converted to String`, and "the switch
  expression does not cover all possible input values" for both the enum switch and the sealed switch, each tried
  by removing an arm); what the starters print now said (`Loan[title=  Dune , days=14]`, `0 days was accepted`,
  `null`).
- Checked on a lab machine: `Pair.java`, `Days.java` with its stack trace, `Kinds.java`, and both tasks. Slips
  added and tried: `title.strip()` not stored, the 60-day edge, `.replace(" ", "_")` (gives `SCIENCE___FICTION`,
  refused by `valueOf`). New sketchnote page (redrawn once: "a switch over an enum must cover every value" is true
  of switch expressions, not every switch). Part 2 complete.

## 28 November: Java chapter 11 rewritten (easy, a little detailed, checked)

- Java chapter 11, "Collections": two claims tested and corrected. "`get` takes about the same time with 10 books
  or 10 million" became a measurement: a million lookups took about 1 ms in a 10-key map and 8 ms in a
  million-key map (slower, nowhere near a million times). "Removing inside a for-each loop throws
  ConcurrentModificationException" is only sometimes true: removing the first item threw it, but removing the
  second-to-last item stopped the loop silently, and `[1, -2, -3]` ended as `[1, -3]`; now taught.
- Checked on a lab machine: `Desk.java`, `RemoveTrap.java`, the sort-a-copy example, the donations map, the starter
  and solution of both tasks, the `add(42)` error. Slips added and tried: sorting the given `List.of` (it throws
  `UnsupportedOperationException`), `subList` past the end (`toIndex = 5`), counting before lowering. New sketchnote
  page.

## 28 November: Java chapter 10 rewritten (easy, a little detailed, checked)

- Java chapter 10, "Interfaces": "in Java 21 it cannot find them" now shows the real error from `java Shapes.java`
  and notes that Java 22 and later can launch several source files; both javac messages for a misspelt `aera()`
  quoted exactly; where the 52.57 comes from (40 + 12.566...); `Lendable` said to sit inside `Loans`.
- Checked on a lab machine: `Loans.java`, `Members.java`, the starter's `0.0` floor, the solution's `52.57`,
  `15.14`, `Circle(2)` (12.566370614359172). Slips added and tried: the circle's distance-around formula, and
  rounding each area but not the total (`27.990000000000002`). New sketchnote page (redrawn once: "without bodies"
  needed "usually", since default methods have bodies).

## 28 November: Java chapter 9 rewritten (easy, a little detailed, checked)

- Java chapter 9, "Classes and objects": the blueprint's photo lead says why it is here; "Dune's second borrow said
  false" explained in full (the first says true, 1 copy became 0); where the private-access error came from; the
  record example now points to `Where.java`, which the lesson quoted but never said to run.
- Checked on a lab machine: `Book.java`, `Where.java`, the starter's `BankAccount` (`Asha has 0`, `1000 was taken
  out`, now described) and the solution's, both `Point` answers, the private-access error, `Book@...`, and modern
  Java's helpful `NullPointerException` message (quoted). Slips added: subtract-then-check, `>=` on the balance, a
  deposit of 0, `Math.round(...) / 100` (gives 1, not 1.41). New sketchnote page.

## 28 November: Java chapter 8 rewritten (easy, a little detailed, checked)

- Java chapter 8, "Arrays": the opening said the code after `@` "changes every time you run it"; we ran it three
  times and it did not (`[I@f4168b8` each time, a second array `[I@3bd94634`); it now says the code tells objects
  apart, can differ between ways of running, and says nothing about the values.
- Checked on a lab machine: `Shelves.java` (with the default `[0, 0, 0] [null, null]`), `SameArray.java`
  (`[99, 2, 3]`), the starter's and solution's `ArrayTools`. Slips added and tried: `best = 0` (answers 0 for
  -5, -2, -9), `numbers[length - i]` (the out-of-bounds message quoted), reversing in place. New sketchnote page.

## 28 November: Java chapter 7 rewritten (easy, a little detailed, checked)

- Java chapter 7, "Strings": field, regular expression and `Arrays.toString` explained where they appear; `[0, 1)`
  in an error message explained.
- Checked on a lab machine: `Receipt.java`, `SameText.java` (false, true), every toolbox answer, both splits, the
  empty-string trap (`"".split(...)` has length 1), the string pool (`"riya" == "riya"` is true), `join`,
  `StringBuilder`, the capitalising recipe, `'A' + 1` (66, B), and both tasks. Slips added and tried: `split(" ")`
  (7 pieces), no empty check (1 word for `""`), and the `StringIndexOutOfBoundsException` an empty name causes. New
  sketchnote page (redrawn once: the flow skipped the capitalising step).

## 28 November: Java chapter 6 rewritten (easy, a little detailed, checked)

- Java chapter 6, "Finding bugs": relays explained and the photo lead tied to the method; why jshell's first answer
  is `$2` (the loaded class was snippet 1); assertions with and without `-ea` shown from real runs.
- Checked on a lab machine: `Report.java`'s stack trace line by line (8, 12, 17), `Fines.java` (50, true), the whole
  jshell session (`$2 ==> 50`, `$3 ==> 0`, `$4 ==> true`), and the assertion message. Slips added: `<=` "to be safe"
  (the out-of-bounds crash), `borrowed <= limit` (the same bug, written another way). New sketchnote page. Part 1
  complete.

## 28 November: Java chapter 5 rewritten (easy, a little detailed, checked)

- Java chapter 5, "Loops": "iteration" explained; an array's `length` without brackets set against a string's
  `length()`; `rangeClosed` said to include n.
- Checked on a lab machine: `Week.java`, the lap loop, the `<=` crash (`Index 3 out of bounds for length 3`, line
  5), `charAt`, `toCharArray`, `indexOf` (-1), the savings `while` (4 1200), `rangeClosed(1, 5).sum()` (15), and
  both tasks. Slips added and tried: `i < n` (`sumTo(5)` gives 10), `c == "a"` (javac's `bad operand types` quoted),
  no `toLowerCase`. New sketchnote page.

## 28 November: Java chapter 4 rewritten (easy, a little detailed, checked)

- Java chapter 4, "Making decisions": the "predict a negative daysLate" question now has its tried answer (-2
  prints "Returned on time"); the starter's `isLeapYear(2100)` prints `false` by accident (it returns `false` for
  every year), now said, with a tip to try 2024; the 3,000-year line made exact, as in Python; the photo lead ties
  1582 to today's task.
- Checked on a lab machine: `Loan.java` both ways, the `=` error, the swapped `fineLevel` (`medium`),
  `freeDelivery`, the switch, the ternary, the boolean lines, and both tasks. Slips added: `>`, invalid marks last,
  `'A'` (javac's `char cannot be converted to String` quoted), the two half leap rules. New sketchnote page.

## 28 November: Java chapter 3 rewritten (easy, a little detailed, checked)

- Java chapter 3, "Variables and types": "as in maths class, `=` means store" said the opposite of what it meant;
  now "unlike in maths class". The "cast before dividing" line used an after-the-division example as if it were
  the advice; now said plainly. Bit, primitive and the `long` limit (9,223,372,036,854,775,807) explained; why the
  starter's `return 0;` compiles in a `double` method.
- Checked on a lab machine: `Today.java`, the type error, every division and cast, overflow, `0.1 + 0.2`, the `+`
  puzzle, `parseInt` and its exception, both formats, `duration`, `BigDecimal`, `var`, `addExact`'s message (now
  quoted). Slips found and taught: without the zero check, `percent(7, 0)` gives `9.223372036854776E17` (7.0 / 0 is
  Infinity in Java); and `paise % 100` without padding shows 5 paise as `₹0.5`. New sketchnote page.

## 28 November: Java chapter 2 rewritten (easy, a little detailed, checked)

- Java chapter 2, "Your first methods": the comparison with Python was half true ("each mistake would only show up
  when that line ran"); now exact: in Python a missing argument shows up when the line runs, and a wrong return
  type or a missing return do not show up at all. "Formal" and "actual" arguments, `int` and `Integer.MAX_VALUE`
  (2,147,483,647) explained; the third error's `reason:` line restored.
- Checked on a lab machine: the starter's `null` and `0`, all three type errors, the `void` assignment error (now
  quoted), `shoutReturn`, overloading (`8`, `haha`), the shortest-word trace (3), and the solution. Slips added
  with javac's real messages: single quotes (`unclosed character literal`), `w.length` without brackets
  (`cannot find symbol ... variable length`), missing spaces, measuring the whole title. New sketchnote page.

## 28 November: Java chapter 1 rewritten (easy, a little detailed, checked)

- Java chapter 1, "Your first program": compile, bytecode, JVM, folder, `&&`, LTS and steward explained where they
  first appear; why C programs were rebuilt per computer said plainly; Oracle's 2010 purchase "completed"; LTS made
  exact (every two years; Java 21 from 2023); why the `system` error talks about a "package".
- Checked on a lab machine (OpenJDK 21): `First.java`, both `FixMe` errors (the second's missing `error:
  compilation failed` line restored), `Crash.java`, `javac` and the class file's bytes (`ca fe ba be ... 41`),
  `jshell` (its harmless first-run notice now mentioned). Slips added with javac's real messages (`Println`, a
  missing `;`, curly quotes, `println` outside main). New sketchnote page.

## 28 November: Python chapter 19 rewritten; the Python lab is done (19 of 19)

- Chapter 19, "Capstone: the monthly report": the deep dive promised "Python in practice (the next course on
  LabBox)", which does not exist; it now names real courses (Python collections, the Python AI courses, FastAPI).
  The three inherited bugs are named after the task's examples; the 41 good rows of 44 are accounted for (lines
  16, 24, 32, and line 32 is the no-category row learners met in chapters 14 and 18).
- Checked on a lab machine: both `over_budget` failures (the `KeyError` at line 9, then `None`), the five-line
  file's whole report, and the real month (`41 30086.0 733.8 [16, 24, 32]`). A sneaky slip found and taught:
  `enumerate(reader, start=2)` gives `[15, 23, 31]`, because `DictReader` silently skips the blank line 9;
  `reader.line_num` gives the real lines. New sketchnote page.
- The whole lab: validate passes; test-lab green (every starter fails, every solution passes).

## 28 November: Python chapter 18 rewritten (easy, a little detailed, checked)

- Chapter 18, "Running a program": argparse's third free gift shown (a wrong type, `--top two`, is refused with
  its real message); the `$` in transcripts explained; the starter's `summary.py` said to print nothing yet; the
  sort key for `(category, amount)` pairs named.
- Checked on a lab machine: `args_demo.py`, the finished program's help page, `--top 2`, the default top 3,
  `--top 10` (its last line, `: 350.00`, is chapter 14's row with no category, now said), the missing-file message
  and exit code 1, argparse's exit code 2, a silent import, and a pipe. Slips added and tried: no `type=int` (the
  slice's `TypeError` quoted), no `sys.exit(1)`, a `try` around everything, and top-level work (an import then
  prints the usage error). New sketchnote page (redrawn once: dunder underscores, and a result box that showed one
  of two lines). Part 3 complete.

## 28 November: Python chapter 17 rewritten (easy, a little detailed, checked)

- Chapter 17, "Testing": Apollo 11 told exactly (the 1202 and 1201 alarms, the software dropping less important
  jobs and keeping the landing running) and the photo lead links the listings to today's habit; `python3 -m
  pytest` explained; an empty test file's `no tests ran` named.
- Checked on a lab machine (pytest 8.3.3): both passing tests, the planted `455` failure block line by line, the
  starter's empty test files, the `km_to_miles` answers. Slips added and tried: tests on small amounts only
  (they catch the one-decimal bug, `₹5.0`, but not the missing comma), names not starting with `test_`, and
  boundary tests at 120 and 900 only (the broken versions differ only at 500 and 501). New sketchnote page.

## 28 November: Python chapter 16 rewritten (easy, a little detailed, checked)

- Chapter 16, "Modules, packages and pip": the rounding note for `to_paise` pointed at the wrong case (`0.1 + 0.2`
  gives 30 even with `int()`); it now teaches the case the check really tries, `0.29 * 100` is
  `28.999999999999996`, so `int()` gives 28 and `round()` 29. `%A` explained; the statistics module's empty-list
  error quoted (`no median for empty data`).
- Checked on a lab machine: `tracker.py`, the `ModuleNotFoundError`, the marathon (26.22), every standard-library
  answer, and the whole virtual environment story for real: `pip install requests` installed 2.34.2 into
  `/tmp/.venv`, and after `deactivate` the normal Python could not import it. Slips added. New sketchnote page.

## 28 November: Python chapter 15 rewritten (easy, a little detailed, checked)

- Chapter 15, "Classes and objects": the 5% sum written out; `__main__` in `<class '__main__.Item'>` explained;
  `Item.with_tax(cake, 5)` tried (42.0, the same as `cake.with_tax(5)`); the Java pointer made exact (its chapter
  10 teaches `extends`).
- Checked on a lab machine: `shop.py`'s four lines, the shared `Bag` list (`['pen']`), the default object text,
  the dataclass, and both tasks. Slips added with Python's real messages: `_init_` (`Expense() takes no
  arguments`), a method without `self` (`takes 0 positional arguments but 1 was given`), `name = name`
  (`AttributeError`), `max` without a key (`'>' not supported between instances`), `max` on an empty pocket. New
  sketchnote page (redrawn once: `__init__` was drawn with what looked like single underscores, the very slip the
  lesson warns about; it now says "dunder init").

## 28 November: Python chapter 14 rewritten (easy, a little detailed, checked)

- Chapter 14, "Files": file object and path explained; the 46 lines of `expenses.csv` accounted for (header, 44
  rows, one empty line `DictReader` skips) and the two bad rows given their line numbers. A finding now taught:
  line 32, `2026-03-15,,350`, has no category, so every learner's answer shows `'': 350.0`; the lesson says why
  and points to chapter 19, which decides what to do with such rows.
- Checked on a lab machine: `diary.py` run twice (still 3 lines), the row count and first row, `split` against
  `csv.reader` on a quoted comma, both tasks, and the bytes written by `save_lines`. Slips added and tried: no
  `"\n"`, mode `"a"`, no return; hand-splitting, no rounding (0.1 + 0.2 + 0.3), and why the solution also catches
  `TypeError` (a short row gives `None`; the real message quoted). New sketchnote page (redrawn once: "every value is
  text" lost the `None` case).

## 28 November: Python chapter 13 rewritten (easy, a little detailed, checked)

- Chapter 13, "Errors": the exceptions table no longer says learners "met" `FileNotFoundError` in a chapter still to
  come; the Mars Climate Orbiter told exactly (ground software in pound-force seconds, navigation reading newton
  seconds, a factor of about 4.45) and its photo lead ties it to raising at the hand-over; what `from None` hides
  shown (we saw both tracebacks and the "During handling..." line without it).
- Checked on a lab machine: `float(" 7 ")`, the `abc`, empty and `1,200` errors (the story's comma now answered),
  `parse_age`, the skipping loop, `else` and `finally`, and both tasks. Slips added: returning `None`, a message
  without the bad text (the check looks for `'abc'`), a bare `except:`, a total starting at `0`. New sketchnote page.

## 28 November: Python chapter 12 rewritten (easy, a little detailed, checked)

- Chapter 12, "Functions in depth": both ordering rules now show Python's real messages (tried); "positional",
  "keyword" and "mutable default" explained; the percent maths said plainly (multiply by `1 - discount / 100`).
- Checked on a lab machine: every `greet`, `average_of`, `**kwargs`, `scope.py`, the buggy `add_item`, and the
  solution. A curiosity found and taught: printing three buggy calls on one line shows the full list three times,
  because all three answers are one list. Slips added and tried: subtracting the discount as rupees (`140`), and
  `if not basket:`, which loses a caller's own empty basket. New sketchnote page. Part 2 complete.

## 28 November: Python chapter 11 rewritten (easy, a little detailed, checked)

- Chapter 11, "Sorting and comprehensions": the card sorter said plainly (it read one chosen column and dropped the
  card in one of thirteen pockets), its photo lead ties the pockets to `key`, and data cards are told apart from
  the loom's pattern cards.
- Checked on a lab machine: `spends.py`'s six lines, every key, lambda, tuple-key and comprehension answer, and
  the generator `sum` (1320). A finding now taught: `key=amount, reverse=True` gives the right order for `WEEK`
  only by luck (a stable sort keeps books before lunch); on the check's second list it answers toast, bun. Also
  tried and taught: reversing a `(amount, name)` key flips the names too. Slips for `large_expenses` (whole
  dictionaries, `>=`). New sketchnote page.

## 28 November: Python chapter 10 rewritten (easy, a little detailed, checked)

- Chapter 10, "Tuples and sets": the speed table re-measured with the question stated (the numbers 0 to 99,999,
  `99_999 in ...` asked 1,000 times: 0.025 ms for the set, 827 ms for the list, over 30,000 times), with a note
  that times vary while the gap stays; "a set may print in a different order each run" qualified to sets of
  strings (three runs, three orders; small numbers kept theirs); `min([])`'s real message quoted.
- Checked on a lab machine: `receipt_line.py`, `visits.py`, every type and set answer, `a, b = b, a`, and both
  tasks. Slips added and tried: `min` before the empty check, a bare `None` (Python's unpack error quoted), the
  pair reversed, a set or an unsorted list returned. New sketchnote page.

## 28 November: Python chapter 9 rewritten (easy, a little detailed, checked)

- Chapter 9, "Dictionaries": "hashable" pointed to where it is explained; how a `for` loop walks a string said
  before the letter-counting task; the speed claim ("ten million keys as quickly as three") replaced by a
  measurement on the lab machine: a million lookups took 0.020 s in a 3-key dictionary and 0.026 s in a
  million-key one.
- Checked on a lab machine: `prices.py` to its `KeyError`, `get`, `15 in`, the counting trace, the unhashable
  error, and both tasks on the solution. Slips added and tried: `counts[ch] += 1` (`KeyError: 'H'`), no
  `.lower()`, no `.isalpha()`, `= amount` (`{'food': 80, ...}`) and `+ 1` for totals. New sketchnote page (redrawn
  once: its last box left a key out of the real result).

## 28 November: Python chapter 8 rewritten (easy, a little detailed, checked)

- Chapter 8, "Lists": the jukebox said correctly (records in numbered slots, a coin and a number put a song in the
  line) and its photo lead ties the slots to list positions; both errors quoted exactly; `import copy` named.
- Checked on a lab machine: `cart.py`'s five lines, `same_list.py`, `pop`, `.sort()` giving `None`, slices,
  `sorted` both ways, lists in lists, and the shallow copy (`[[1, 9], [2]]`, now shown). Slips added and tried:
  `if item in items`, `list(set(...))` losing the order, `.sort(reverse=True)` on the caller's list,
  `sorted(...)[:n]`, and `sorted(...)[-n:]` (wrong order, and the whole list for `n = 0`). New sketchnote page.

## 28 November: Python chapter 7 rewritten (easy, a little detailed, checked)

- Chapter 7, "Strings": the recap promised `upper` and `replace`, which the chapter never taught; both are now
  taught with tried examples. "Method", `\t` and `\n`, and bytes explained where they appear; the Rosetta Stone's
  lead says what it is (a decree of 196 BC, three scripts) and why it belongs here; UTF-8 shown on real counts
  (`rice` is 4 bytes, दाल is 9).
- Checked on a lab machine: `receipt.py`'s six lines, every index and slice, both `split` results (11 pieces),
  every `join`, `in`, the column format, both errors, and the Hindi example. Slips added and tried: `split(" ")`
  for `count_words`; `.title()` alone, `.strip().title()` and `.capitalize()` for `clean_name`. New sketchnote page
  (redrawn once: doubled quotes in the first box).

## 28 November: Python chapter 6 rewritten (easy, a little detailed, checked)

- Chapter 6, "Finding bugs": relays explained (the Mark II's switches, why the moth stopped one closing); the
  photo lead links the 1947 page to today's method; `if __name__ == "__main__":` in `spending.py` named and pointed
  to chapter 18; "off-by-one" defined; "Part 3" made "chapter 17" for tests.
- Checked on a lab machine: `report.py`'s traceback, `spending.py`'s `180` and `True`, the whole pdb session line
  by line (pause at line 10, `1`, `80`, `0`, `(2, 80)`, `180`), the `bdb.BdbQuit` ending, `f"{left=}"` and the
  assertion message. Slips added and tried: `range(0, len - 1)` (200), `range(len + 1)` (`IndexError`), and
  `left >= 0`. New sketchnote page.

## 28 November: Python chapter 5 rewritten (easy, a little detailed, checked)

- Chapter 5, "Loops": the Jacquard loom said plainly (patented by Joseph-Marie Jacquard in 1804, what a punched
  card is, one card per row, the chain going round again), and the photo lead says what the hanging chain is and
  why it is a loop; "iteration" explained; the double indentation inside the task named.
- Checked on a lab machine: `week.py`, the reset-inside-the-loop puzzle (80), `range` answers, the index example,
  the `while` savings (4 months, 1200), the built-ins, `KeyboardInterrupt` on Ctrl+C. Slips added and tried:
  `>=` (answers 3), a `return` inside the loop (answers 0), and `else: return None` inside the loop, which makes
  `first_negative([120, -50, 80, -20])` give `None`. New sketchnote page.

## 28 November: Python chapter 4 rewritten (easy, a little detailed, checked)

- Chapter 4, "Making decisions": Unicode named and the numbers given (`Z` is 90, `a` is 97) for why capitals sort
  first; the precedence rule shown on a real line (`True or True and False` is `True`); the photo lead says the
  1582 rule is today's task; the leap rule written as "divisible by 4 and not by 100, or by 400"; the
  3,000-year line made exact (365.2425 days, 146,097 days in 400 years, about a day of drift in roughly 3,000
  years).
- Checked on a lab machine: every comparison, both `budget.py` runs and the 500 case, the `IndentationError` and
  `=`-for-`==` messages, the reversed `spend_level`, `free_delivery`, and both tasks. Slips added and tried: `>`
  for `>=`, the invalid check last (101 becomes "A"), `% 4` alone (1900 and 2100), the rule without the 4 (2023).
  New sketchnote page.

## 28 November: Python chapter 3 rewritten (easy, a little detailed, checked)

- Chapter 3, "Numbers and text": value, the name "floating-point", IEEE 754, "literal" and "base 10" explained
  where they appear; `//` "towards minus infinity" said plainly (-3.5 rounded down is -4); why the worked example
  gives `31.0`; how `today.py`'s `55.17` comes about; 100 paise make a rupee.
- Checked on a lab machine: every operator answer, `0.1 + 0.2`, every format, `round(2.675, 2)` (stored as
  2.67499999999999982236), banker's rounding, `Decimal`, both error messages, and both tasks on the solution. New
  and tried: `int(float("12.5"))` is `12`; the slips for `average` (no round, `//`, rounding too early) and
  `format_price` (`:.2f,` and Python's exact `ValueError`, no comma, `Rs`), and how to type ₹. The Spring Boot
  course's paise prices confirmed. New sketchnote page.

## 28 November: Python chapter 2 rewritten (easy, a little detailed, checked)

- Chapter 2, "Your first functions": the story's "No." sat after the Ada Lovelace paragraph, away from its question;
  reordered. The Analytical Engine is said to be designed but never finished, her program "often called" the first,
  and the photo lead says why she is in a lesson about functions. Indentation "by 4 spaces" made "by custom";
  f-string's f, `import`'s two names, `.upper()` and `a = ...` explained where they appear.
- Checked on a lab machine: the starter's `None`, `shout.py`'s three lines, the `TypeError`, every `%` answer, and
  new facts now taught: Python's `-7 % 2` is `1` (C and Java say `-1`), type hints are not checked when running
  (`welcome(42)` runs), `help(double)` shows the docstring. Every task lists its slips (no `f`, print instead of
  return, `"True"` in quotes, `== 1`). New sketchnote page.

## 28 November: Python chapter 1 rewritten (easy, a little detailed, checked)

- Chapter 1, "Your first program", to the lesson rules: folder, `&&`, function, interpreter, core developers,
  steering council, virtual machine and the REPL's name explained where they first appear; C and shell scripts
  said plainly; the 2000 and 2020 timeline lines made exact (Python 2 ended on 1 January 2020); Guido stepped down
  in July 2018 and the council decides since 2019.
- Checked on a lab machine (Python 3.12.3) with the starter and the solution: `first.py`'s four lines, the Zen's
  first 9 lines (now shown; 19 rules counted), both error messages, `print("Hello" , 7)`, `20 * 3`. Both tasks now
  list their slips with Python's real messages (capital `Print`, a leading space, curly quotes, a missing bracket,
  both quotes deleted).
- The diagram's step 2 no longer says Python checks that "every line is written correctly": it checks the grammar;
  a misspelt name is only found while running. New sketchnote page.

## 28 November: Jarvis's tone rewritten, and a voice audition

- **Tone** (owner: the first one was "the most absurd tone"). His instructions now ask for an unflappable,
  understated manner: at most 30 words a turn (about ten seconds), one idea per turn, dry humour at most once a
  conversation and never when the learner is frustrated, no filler ("Great question", "Absolutely"), no gushing, and
  no repeating back what the learner already knows. A delivery section asks for a low, even voice, a neutral British
  accent that is never theatrical, short pauses and a level, deadpan tone. The opening, offer, welcome and cheer
  prompts were shortened to match, and a reply is capped at 600 output tokens (was 1200). A discouraged learner's
  answer went from 18.9 seconds to about 11.
- **Voice audition**: `tools/jarvis_voices.py` has every built-in OpenAI realtime voice say the same two lines and
  answer the same discouraged learner, with the real instructions, and writes the clips and a page to listen to them
  in `.authoring-scratch/jarvis-voices/` (not in git). 10 voices, 30 clips, $0.124. The voice stays `cedar` until the
  owner picks one.

## 28 November: Jarvis celebrates, and learners choose how he behaves (step 4)

- **Celebrations.** After every check the lab page asks `GET /api/jarvis/cheer` (rules, no model, no cost). A
  learner's first task ever ("Your first task passes, Meera: ..."), a finished chapter ("Chapter 1 done, Meera: every
  task in "Your first program" passes. Next is chapter 2, "Your first functions".", with a Start chapter 2 button) or
  a finished lab (with a link to its certificate) is shown once, with a short green pulse of the orb. Pro learners can
  tap **Talk to Jarvis** and he opens with it (the reason `cheer`).
- **Settings**, behind a gear on the panel (`PUT /api/jarvis/settings`; `user.jarvis_mode`, migration 0018, additive):
  **Offer, then wait for my tap** (the default); **Talk first** (Pro: when he has something to say he starts by
  himself, if the browser already allows the microphone and the learner has used the page; otherwise the offer waits
  for a tap); **Off** (no welcome, offers or cheers, and no orb). The profile menu (top right) has a Jarvis switch, so
  an off Jarvis can come back.
- **What Jarvis can see**, in plain words, shown once before a learner's first conversation ("Got it, start talking")
  and kept in the settings: their name, goal, level, streak and labs; the step on screen, their code and last check;
  on Pro, his short notes. The microphone is on only while they talk; their voice goes to OpenAI for that conversation;
  LabBox does not record it (`user.jarvis_note_seen`).
- **Forget**: Pro learners see how many notes Jarvis keeps and can make him forget them (`DELETE /api/jarvis/memory`;
  the record of time and cost stays, for the budgets).
- Checked in the browser on both designs (the cheer, the settings, the note before a first talk, off and back on from
  the profile menu, and Talk first starting by itself, with the paid call stubbed). Tests: 3 new; 296 fast backend
  tests pass.

## 28 November: Jarvis welcomes learners and remembers them (step 3)

- **A welcome on the dashboard**, once per browser session (`GET /api/jarvis/welcome`, read only). A new learner (no
  lab opened yet): "Welcome to LabBox, Ravi. Your goal: Get a backend job. Shall I help you pick your first lab?" A
  learner back after 6 hours or more: "Welcome back, Meera. You were in Python from zero, chapter 1, "Your first
  program", 2 days ago. Shall we pick up there?" with a **Continue** button. Pro and trial learners can tap **Talk to
  Jarvis** and he opens from the welcome (the reason `welcome` on `POST /api/jarvis/session`).
- **Memory across conversations (Pro).** When a Pro conversation ends, Jarvis writes himself two or three plain
  sentences (what they worked on, where they struggled, what they told him about themselves) as a text-only reply
  outside the conversation; it is sent with the last heartbeat and kept in `jarvis_session.summary` (migration 0017,
  additive). The last 3 notes go into the next conversation's context. If the note takes over 8 seconds, the
  conversation ends without it.
- Checked with one real conversation (20 seconds, $0.028): the note came back in about 1 second and read "Meera is a
  beginner learner working through Python from zero ... expressed confusion about why print outputs separate lines and
  also shared a goal of getting a backend job within six months."
- Tests: 3 new (welcome for new and returning learners, the goal shown as its title, memory for Pro only); 293 fast
  backend tests pass.

## 28 November: Jarvis notices when a learner is stuck (step 2)

- **Jarvis offers help when a learner looks stuck**, from rules on data LabBox already has (no model, so it costs
  nothing): the same task failing 3 checks in a row, every hint used on it, or 8 minutes on a task step without
  pressing Check. The lab page asks after every check and once a minute (`GET /api/jarvis/nudge`, read only).
- The orb glows and says it in one line ("Meera, "hello.py: Pocket says hello" has failed 3 checks in a row. Want to
  go through it together?"), because a browser cannot start sound by itself. Pro and trial learners tap **Talk it
  through**: Jarvis is told why (the task, how many checks failed, the last check message) and opens with it. A free
  learner after the trial gets **Ask AI (typed)**, which opens the tutor under the task, with a line about Pro.
- Never nags: once per task per 6 hours (remembered in the browser), never on a passed task or a step without a task.
- Owner's feedback on step 1 noted for later: the voice and tone need work ("the most absurd tone"); left as it is
  for now, as asked.
- Tests: 4 new (three fails, every hint, a long pause, no offer off-task or once passed, the reason reaching Jarvis);
  290 fast backend tests pass. Checked in a browser on Ukiyo for a Pro learner and a free learner after the trial.

## 28 November: Jarvis, each learner's realtime voice assistant (step 1)

- **Jarvis talks with learners out loud, in real time** (owner: "build the ultimate context abled jarvis"). A glowing
  orb on every lab page and the dashboard; one tap and the browser connects straight to OpenAI's realtime model
  (`gpt-realtime-2.1-mini`) over WebRTC: speech in, speech out, interruptible, with live captions and a countdown.
  He speaks first, greeting the learner by name and saying where they are.
- **He knows the learner**: name, goal and level from sign-up, XP, level and streak, every lab started with tasks
  passed and the last chapter, certificates, the tasks they failed at least twice this week, and the exact lab,
  chapter, step and task on screen. He calls read-only tools for more: the current step's text, the task and the hints
  already seen, the learner's own files, the last check's output, their progress. No tool returns the solution (a test
  runs every tool on every task step of four chapters against the solution lines).
- **Who and how long**: Pro learners (`user.plan`, set in Admin, Learners; admins count as Pro) talk 20 minutes a day;
  a free learner gets one 3-minute trial, at most 10 trials a day site-wide, then the lock that points to Pro. Budgets:
  $1.50 a day and a hard stop at $40 a month (the owner's OpenAI credit is $50); when a budget is spent, new
  conversations are refused and running ones are hung up from the server.
- **Cost from real usage**: after every reply the browser passes on the usage OpenAI reports; the backend prices it
  (audio and text, cached apart) and keeps it per conversation (`jarvis_session`, migration 0016). The browser's clock
  is capped by the server's. Admin, Jarvis shows today's and this month's spend, cost per minute, conversations and the
  limits (editable).
- **The browser never sees the key**: the backend mints a short-lived pass (`/v1/realtime/client_secrets`) with
  Jarvis's instructions, voice and tools baked in.
- Tried for real on the dev site (two short conversations, $0.016 in total): he greeted "Hello, Meera. You're in the
  Python from zero lab, on Chapter 1, working through the Pocket says hello task", and on "I am stuck" called
  get_current_step, get_task and get_my_code by himself. Fixed on the way: several tools in one reply are now answered
  together before one new reply (OpenAI refuses a second reply while one is running).
- Pricing page: Jarvis under Pro, the one free trial under Free. Tests: 9 new backend tests (fake provider, never
  OpenAI); 286 fast backend tests pass; lab, home and admin browser tests pass on both designs.

## 28 November: the Spring Boot lab rewrite is complete

- All 31 chapters rewritten to the lesson rules and checked on a lab machine (see each chapter's entry below).
  `scripts/labbox validate spring-boot-first-api --strict` passes; `scripts/labbox test-lab spring-boot-first-api`
  is green (every chapter's starter fails, every solution passes). REWRITE_LIST: 6 of 23 labs (145 of 319 chapters).
- New still pictures: `http-conversation` (ch 1), `fat-jar` (ch 2), `first-endpoint` (ch 3), `n-plus-one` (ch 21);
  31 new sketchnote notes pages (13 redrawn once, each time because a qualifier such as "by default" had been lost).

## 28 November: Spring Boot chapter 30 rewritten; the Spring Boot lab is done (31 of 31)

- Chapter 30, "The checkout capstone", to the lesson rules: both tasks list their slips (no `@Transactional`,
  request prices, no `@Valid`, `ok` instead of `created`, the `sku` property, handlers in the controller).
- Checked on a lab machine with the solution: the 201 with `Location: /orders/1` and 7000 paise, `GET /orders/1`,
  the out-of-stock 409 problem, the 400 problem with its `errors` map, and an unknown sku as 409, all quoted as they
  came. The `errors` fields came in different orders across three runs, now said.
- Corrected across the course: five chapters (15, 22, 23, 28, 30) promised a "Spring Boot in production" course,
  which does not exist (it is an idea in ROADMAP). Each now names the topic as a next step after this course instead.
- A new sketchnote page, checked. The Spring Boot lab is rewritten: all 31 chapters, one commit each.

## 28 November: Spring Boot chapter 29 rewritten (easy, a little detailed, checked)

- Chapter 29, "Calling other services", to the lesson rules: both tasks list their slips (gluing the URI, a missing
  `.retrieve()`, mismatched field names, a timeout factory never passed to the builder, catching the wrong exception
  type, returning 0 for every error).
- Checked on a lab machine with the fake supplier, the starter and the solution. Quoted as they came: the supplier's
  start line and its "someone asked for" lines, the starter's `-1`, the solution's 120, `MISSING` as 0, `SLOW` as 503
  after 1.004898 seconds, and the calm 503 with the supplier stopped. The supplier's 3-second delay confirmed in its
  code.
- Corrected: Tomcat's pool is at most 200 threads by default, not "about 200".
- A new sketchnote page, redrawn once (its flow showed alternatives in sequence and a supplier-specific rule as a
  general one).

## 28 November: Spring Boot chapter 28 rewritten (easy, a little detailed, checked)

- Chapter 28, "Security", to the lesson rules: the protective headers and the session cookie explained; both tasks
  list their slips (no `{noop}`, `roles("ROLE_ADMIN")`, rule order, lower-case role names).
- Checked on a lab machine with the starter, the solution and three altered copies. Quoted as they came: the
  generated password lines and the starter's full 401 headers (the lesson left out the session cookie and four
  headers), the solution's 200, 401, report, 401, 403 and 204. Tried: a rule after `anyRequest()` stops the start-up
  with "Can't configure mvcMatchers after anyRequest"; passwords without `{noop}` answer 401.
- Corrected: with CSRF left on, the lesson (text, task tip and quick check 2) said an admin's DELETE answers 403.
  Tried: it answers 401, because the CSRF filter runs before the Basic login is read, so the request is still
  anonymous when it is refused. The lesson now says so (and that a form login, already logged in, sees 403).
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 27 rewritten (easy, a little detailed, checked)

- Chapter 27, "Logging and health", to the lesson rules: UTC and the process id explained; both photo leads say why
  they belong; both tasks list their slips (another `Logger` package, `info` instead of `warn`, `+` instead of
  `{}`, the env info contributor forgotten, quotes around the name).
- Checked on a lab machine with the starter and the solution. Quoted as they came: the starter's 409 and its bare
  `out of stock SAM-1` line and "Exposing 1 endpoint"; the solution's WARN line, "Exposing 2 endpoints", and the
  health, info and `/actuator` answers (the links include `health-path`, now explained).
- Corrected: the sample log line came from port 8082, which this lab never uses; it is now the real line from the
  finished project on port 8080.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 26 rewritten (easy, a little detailed, checked)

- Chapter 26, "Testing the data layer", to the lesson rules: the first task lists its slips (snacks saved already
  in order, `contains` or `hasSize`, JUnit's `assertThat` instead of AssertJ's).
- Checked on a lab machine with the solution and an altered copy: the test passes, the data slice starting in 1.563
  seconds; expecting "Samosa" first fails with AssertJ's message, now quoted as it came (actual, expected, and each
  differing index).
- A new sketchnote page, redrawn once ("only containsExactly checks the order" now says what it checks, without
  claiming to be the only such check).

## 28 November: Spring Boot chapter 25 rewritten (easy, a little detailed, checked)

- Chapter 25, "Testing controllers", to the lesson rules: exit code explained; the photo lead says why it belongs;
  the first task lists its slips (`@MockBean` from old tutorials, a `when` for a different id, a test method not
  `void` or not `@Test`).
- Checked on a lab machine with the starter, the solution and an altered copy: the starter's empty test class runs
  silently with exit code 0; the solution's two tests pass, the web slice starting in 1.282 seconds; expecting
  `"Samosa"` fails exactly as quoted, now with the real "Time elapsed" and "Failures:" lines.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 24 rewritten (easy, a little detailed, checked)

- Chapter 24, "Migrations with Flyway", to the lesson rules: `ALTER TABLE`, checksum and schema explained; why V1
  runs again in this lab (an in-memory H2); both tasks list their slips (one underscore, double quotes in SQL,
  editing V2 instead of adding V3, and renaming a migration with `mvn package` only).
- Checked on a lab machine with the starter, the solution and an altered copy. Quoted as they came: the
  schema-validation failure, Flyway's lines with their timings, V1 to V3 applied, the three products with their
  categories.
- Tried the second quick check: with V2 named `V2_add_category.sql`, Flyway said "Successfully validated 2
  migrations", skipped V2 without a word, and V3 then failed. Found on the way: `mvn package` keeps an old copy of a
  renamed migration in `target/` (our first try was fooled by exactly that); the lesson now says to build with
  `clean` after renaming.
- A new sketchnote page, redrawn once (the default-value bullet now says "existing rows").

## 28 November: Spring Boot chapter 23 rewritten (easy, a little detailed, checked)

- Chapter 23, "Transactions", to the lesson rules: proxy explained where it first appears; the photo lead says why
  it belongs; both tasks list their slips (the `jakarta.transaction` annotation, the annotation on the controller,
  `rollbackFor` given as text, a second `@Transactional`).
- Checked on a lab machine with the starter and the solution. Quoted as they came: the starter's 409 with the kulfi
  left at 8, the declined card (402) with the custard at 4; the solution's kulfi at 10 and custard at 5. The stock
  answer's keys came in different orders on different runs (a `Map.of`), now said. The transaction picture's text
  checked.
- A new sketchnote page, redrawn once (its flow had shown commit and roll back in sequence; they are alternatives).

## 28 November: Spring Boot chapter 22 rewritten (easy, a little detailed, checked)

- Chapter 22, "Paging and JPQL", to the lesson rules: the photo lead says why it belongs; both tasks list their slips
  (`List` instead of `Page`, a `findAll()` without the pageable, `page=2` for the second page, column names or the
  table in JPQL, a missing `@Param`).
- Checked on a lab machine with the starter and the solution. Quoted as they came: the starter's unsorted list, the
  page JSON (`content` plus `page` with size 2, number 1, 6 elements, 3 pages), both SQL queries, the price range
  in order and its query.
- Added: the `content` + `page` shape comes from the main class's `@EnableSpringDataWebSupport(pageSerializationMode
  = VIA_DTO)`, which the lesson did not mention.
- A new sketchnote page, redrawn once ("pages start at 0" now says Spring Data's pages).

## 28 November: Spring Boot chapter 21 rewritten (easy, a little detailed, checked)

- Chapter 21, "Relationships and N+1", to the lesson rules: "basic type" explained; both tasks list their slips
  (`@JoinColumn` on the wrong side, a wrong `mappedBy` name, `join` without `fetch`, table names in JPQL).
- Checked on a lab machine with the starter, the solution and two altered copies. Quoted as they came: the
  starter's `MappingException` (with Hibernate's hint listing the right annotations), Asha's order, the six queries
  of the `findAll` version, and the single `join fetch` query in full.
- Corrected: "a post with three comments would appear three times without `distinct`". That was Hibernate 5;
  Hibernate 6 (this lab) removes the duplicates itself. Tried: without `distinct`, each of the five orders came back
  once. The lesson now says so and keeps `distinct` as harmless and common. Also: a database round trip "takes a
  millisecond or more" is now said of a real server (H2 here runs inside the app); "collections are lazy" now says
  `@OneToMany` lists are lazy by default.
- A new still picture, `n-plus-one`: the six queries before and the one after, with the real counts. A new
  sketchnote page, redrawn once (the laziness bullet had lost "by default").

## 28 November: Spring Boot chapter 20 rewritten (easy, a little detailed, checked)

- Chapter 20, "Derived queries", to the lesson rules: index and Hibernate's `p1_0` alias explained; both tasks list
  their slips (`OrderBy` before `By`, the category query called without a category, `findBy` instead of `existsBy`,
  saving before checking).
- Checked on a lab machine with the starter, the solution and a misspelled copy. Quoted as they came: the starter's
  unfiltered list and its 500 with H2's `Unique index or primary key violation ... (SKU NULLS FIRST) ... 'KUL-1'`,
  the solution's three snacks A to Z with the full `where p1_0.category=? order by p1_0.name` query, the
  `existsBySku` query (`fetch first ? rows only`), 409 then 201, and the misspelling error `No property 'catgory'
  found for type 'Product'`.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 19 rewritten (easy, a little detailed, checked)

- Chapter 19, "Databases and JPA", to the lesson rules: driver, `bigint` and `varchar(255)` explained; the RAMAC
  comparison made exact (5 million characters against a 1 TB drive: about 200,000 times); both tasks list their slips
  (the Spring Data `@Id` instead of JPA's, a private constructor, another id strategy, `unique` without
  `nullable = false`).
- Checked on a lab machine with the starter and the solution: the starter's `Not a managed type: class
  com.shop.product.Product`, the three HikariPool lines, the three products from `data.sql`, the real `create table`
  (now quoted with both tasks done, `sku varchar(255) not null unique`, and how it reads before the second task) and
  the `findAll` query. Start-up measured at about 2.4 seconds with the database.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 18 rewritten (easy, a little detailed, checked)

- Chapter 18, "Filters and interceptors", to the lesson rules: UUID spelled out; both tasks list their slips (the
  header set after `chain.doFilter`, blank ids, a removed `chain.doFilter`, `/api/*` for `/api/**`, a misspelled
  `addInterceptors` without `@Override`).
- Checked on a lab machine with the solution and an altered copy: both headers on `/api/products`, only the
  request id on `/ping`, `order-42` kept, now quoted from a real run.
- Corrected: quick check 1 said an interceptor cannot run for an unmapped path because "there is no handler". Tried:
  registered for `/**`, it ran for `/nothing-here` and named `BasicErrorController#error`, because Spring Boot passes
  a 404 to its error controller. The question now asks about this chapter's setup (`/api/**`), where only the
  filter runs (confirmed), and the answer explains both.
- A new sketchnote page, redrawn once (the request-id bullet overclaimed "everywhere").

## 28 November: Spring Boot chapter 17 rewritten (easy, a little detailed, checked)

- Chapter 17, "Errors as answers", to the lesson rules: stack trace explained; both tasks list their slips
  (`forStatus` without a detail, the wrong status, the handler outside the advice class, the wrong import,
  `getGlobalErrors`, a different property name).
- Checked on a lab machine with the starter and the solution: the starter's 500 for product 99 (an `ERROR` line and
  a 52-line stack trace), the solution's 404 `application/problem+json` answer word for word (and no stack trace),
  and the 400 problem with its `errors` map.
- Corrected: "any exception your code does not handle becomes a 500" (Spring's own exceptions that carry a status,
  like chapter 11's `ResponseStatusException` and chapter 16's validation failure, become that status; your own
  become 500), in the text, the recap and the notes. Added: the validator reports fields in no fixed order (three
  runs: `name` first once, `pricePaise` first twice), so clients must look fields up by name.
- A new sketchnote page, redrawn once (its first bullet had the same overstatement).

## 28 November: Spring Boot chapter 16 rewritten (easy, a little detailed, checked)

- Chapter 16, "Validation", to the lesson rules: both tasks list their slips (`@Valid` forgotten, the wrong
  `@Positive` package, `@Size(40)` does not compile, `@Email` alone lets a missing email through, a pattern on a
  number type).
- Checked on a lab machine with the starter and the solution: the starter's `201` for a nameless product at -5
  paise, the solution's `400` with its JSON body, the real `MethodArgumentNotValidException` log line (the lesson's
  shortened version is a fair cut of it), the bad phone `400`, the good customer and product `201`.
- Corrected: the notes' description said a failure gives "400 with every field"; the client gets a plain 400 and
  only the log names the fields (chapter 17 sends them).
- A new sketchnote page, redrawn once (`@NotNull` had dropped out of "add a rule to require a field").

## 28 November: Spring Boot chapter 15 rewritten (easy, a little detailed, checked)

- Chapter 15, "Updating and deleting", to the lesson rules: both tasks list their slips (the id from the body, 200
  for an unknown id, `!= 0` for a missing `Integer`, the `? :` the wrong way round).
- Checked on a lab machine with the solution: the full PUT answer, the PUT without `stock` (stock 0), the PATCH of
  the kulfi's price (stock stays 40), and 404 for `PUT` and `PATCH` on product 99, now quoted.
- Corrected: the lesson promised that chapter 21 shows why soft deletes matter; chapter 21 does not, so the reason
  is now given in place (old orders would point at nothing).
- A new sketchnote page, redrawn once (DELETE's 404 case had dropped out).

## 28 November: Spring Boot chapter 14 rewritten (easy, a little detailed, checked)

- Chapter 14, "Layers", to the lesson rules: both tasks list their slips (`average()` gives an `OptionalDouble`,
  dividing by zero, `<=` for "below", filtering in the service instead of the repository, which the check looks
  for).
- Checked on a lab machine with the starter and the solution: the average 3950 (15800 / 4) from both, the
  starter's budget list `[]`, the solution's three budget products (`BUDGET_PAISE` is 5000). The layers picture's
  text checked.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 13 rewritten (easy, a little detailed, checked)

- Chapter 13, "Status codes with ResponseEntity", to the lesson rules: builder explained; both tasks list their
  slips (the old return type, building the Location before saving, `ResponseEntity<Product>` for a delete,
  calling `delete` twice).
- Checked on a lab machine with the starter, the solution and an altered copy. Quoted as they came: the starter's
  two misleading 200s, the 201 with `Location: /products/4`, the 204 then 404 for deleting product 3 twice. The
  "forgot `.build()`" compile error is now quoted exactly as the compiler printed it ("HeadersBuilder<capture#1 of
  ?> cannot be converted to ... ResponseEntity<java.lang.Void>"), instead of a paraphrase.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 12 rewritten (easy, a little detailed, checked)

- Chapter 12, "Request bodies and DTOs", to the lesson rules: the body, the form content type and the parse error's
  "code 112" explained; both tasks list their slips (a missing `@RequestBody`, `%2d`, `/ 100.0`).
- Checked on a lab machine with the solution. Quoted as they came: the leak (`"costPaise":900`), the created
  product, 415 without the header and 400 for broken JSON with their real log lines (now exact: the form type
  carries `;charset=UTF-8`, the parse error names `'p' (code 112)`), the ignored `costPaise` (mass assignment
  refused), a body without a price stored as `0`, the view `{"id":1,"name":"Mango kulfi","price":"Rs 20.00"}` and
  its 404.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 11 rewritten (easy, a little detailed, checked)

- Chapter 11, "Reading the request", to the lesson rules: both tasks list their steps' slips (returning null, a
  mismatched placeholder name, `<` for `<=`, `==` on text).
- Checked on a lab machine with the solution and two altered copies. Quoted as they came: product 2, the 404 and
  400 JSON bodies, `maxPrice=2500`, `sort=price`, `maxPrice=cheap`, and a search with no parameters. Tried and now
  quoted: a method returning `null` answers `200` with `Content-Length: 0`; `int maxPrice` with `required = false`
  answers `500` with "Optional int parameter 'maxPrice' is present but cannot be translated into a null value".
- Added: the `ResponseStatusException` message does not appear in the 404 body (Spring Boot leaves messages out by
  default; chapter 17).
- A new sketchnote page, redrawn once (its flow had shown the three annotations as a sequence; they are
  alternatives).

## 28 November: Spring Boot chapter 10 rewritten (easy, a little detailed, checked)

- Chapter 10, "How Spring handles a request", to the lesson rules: REST spelled out, why the journey picture plays
  (a sequence in time), "No view rendering" and `headers={masked}` explained; both tasks list their slips.
- Checked on a lab machine with the starter and the solution, with web logging at TRACE. The route list and the
  request's log lines are now quoted as they really came (the lesson's version left out the second `/error`
  mapping, "4 mappings", and the `Arguments`, `cacheSeconds`, `No view rendering` lines); the 406 answer now shows
  its `Content-Length: 0`. Confirmed: `["kulfi"]`, the old path 404, `[]` twice.
- Corrected: Tomcat's pool is at most 200 threads by default (`server.tomcat.threads.max`), not "about 200" (also in
  the request-journey animation).
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 9 rewritten (easy, a little detailed, checked)

- Chapter 9, "The life of a bean", to the lesson rules: Jakarta EE, thread names in the shutdown log and why the
  lifecycle picture plays (a sequence in time) explained; both tasks list their slips.
- Checked on a lab machine with the starter, the solution and two altered copies. Quoted as they came: the
  starter's 404 and count 0; `Loaded 3 prices`; the receipts `["1 x kulfi"]` then `["1 x kulfi","1 x samosa"]`
  before the fix and `["1 x samosa"]` after; the three shutdown lines after an interrupt signal (Ctrl+C).
  New slip, checked: `@Scope("Prototype")` with a capital P starts but answers 500 with `No Scope registered for
  scope name 'Prototype'`.
- Corrected: an `ApplicationRunner` runs once the app has started, right after the `Started` line (the lesson said
  "right before"; tried with a runner that prints).
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 8 rewritten (easy, a little detailed, checked)

- Chapter 8, "Auto-configuration", to the lesson rules: the report's bracketed condition names and `SearchStrategy`
  explained; both tasks list their slips (the annotation on the wrong bean; `havingValue` without quotes does not
  compile).
- Checked on a lab machine with the starter and the solution. Quoted as they really came: the two-greeter failure
  (with chapter 6's parameter-name hint line), `Welcome to the Shop API`, the banner on and `No festival today` with
  `--shop.festival.enabled=false`, and the debug report's entries (now with their real suffixes; the report is about
  1,000 lines). "About 150 more" auto-configurations made exact: the 3.4.1 jar lists 153.
- Corrected: `management.endpoints.web.exposure.include` decides which Actuator endpoints can be reached over the
  web, not which exist.
- A new sketchnote page, redrawn once (the backing-off bullet had lost "yours wins").

## 28 November: Spring Boot chapter 7 rewritten (easy, a little detailed, checked)

- Chapter 7, "Configuration and profiles", to the lesson rules: environment variable explained; YAML indentation
  said precisely (two spaces is the usual choice, any consistent number works); all three tasks list their slips
  (tabs, a missing space after the colon, a mismatched prefix, a misnamed profile file, a missing
  `--spring.profiles.active`).
- Checked on a lab machine with the solution. Measured and quoted: `/shop/info` with the defaults, with
  `--shop.name=...`, with the `prod` profile (the log line `The following 1 profile is active: "prod"`), with
  `SPRING_PROFILES_ACTIVE=prod`, `SHOP_NAME`, and both environment spellings for the dashed name (Spring's documented
  `SHOP_FREEDELIVERYABOVEPAISE` and `SHOP_FREE_DELIVERY_ABOVE_PAISE`; both worked). The JSON key order changed between
  runs (a `Map.of` has no fixed order), now said.
- Corrected: a quick check offered `FREE_DELIVERY_ABOVE_PAISE` as the environment variable (without the `SHOP_`
  prefix it fills nothing); the recap's relaxed-binding line likewise; `@Validated` settings need the validation
  starter (said). The example's real delivery company (Dunzo) is now a made-up one, Pheri Couriers.
- A new sketchnote page, checked.

## 28 November: Spring Boot chapter 6 rewritten (easy, a little detailed, checked)

- Chapter 6, "Dependency injection: more than one bean", to the lesson rules: UPI and payment gateway explained;
  both tasks list their slips.
- Checked on a lab machine with the starter, the solution and three altered copies. The start-up failure is now
  quoted as it really comes, including a line the lesson left out ("This may be due to missing parameter name
  information"), now explained: Spring also picks the bean whose name equals the constructor parameter's name (tried:
  naming the parameter `upiGateway` made the app start with UPI), added to the deep dive. New slip, checked: two
  `@Primary` beans fail without the "APPLICATION FAILED TO START" block, with `more than one 'primary' bean found
  among candidates: [cardGateway, upiGateway]` in the last `Caused by` line. Confirmed: `Paid Rs 50 by UPI` and
  `["card","upi"]`.
- Corrected in the recap: "more than one bean stops the start-up" now says "unless you say which one".
- A new sketchnote page, redrawn once (its box had the same overstatement).

## 28 November: Spring Boot chapter 5 rewritten (easy, a little detailed, checked)

- Chapter 5, "Beans", to the lesson rules: GST and paise, `null`, scope, "parameter 0" and `ObjectMapper` explained
  where they appear; both tasks list their slips (a missing import, a misnamed constructor, `calculator =
  calculator`, a final field set twice).
- Checked on a lab machine with the starter, the solution and two altered copies. Measured and now quoted: the
  starter answers `0` for the price and leaves `/stats` at `0` after three visits; the solution answers `2360`
  and `/stats` goes from 0 to 2; the finished app has 158 beans, six of them the app's own ("well over a hundred"
  made exact); the missing-`@Service` error as Spring really prints it, with full class names.
- The recap and notes keep "by default" on "one shared object per bean" (other scopes exist). A new sketchnote
  page, redrawn once for that qualifier.

## 28 November: Spring Boot chapter 4 rewritten (easy, a little detailed, checked)

- Chapter 4, "How the app starts", to the lesson rules: JVM, `.class`, log levels and the shortened class names,
  bean explained where they appear; why the start-up picture plays (a sequence in time); both tasks list their
  slips (a package line that does not match the folder; quotes around the value; not restarting).
- Checked on a lab machine with the starter and the solution. Corrected: the start-up animation said
  auto-configuration "sees spring-boot-starter-web in your pom.xml" (it checks the classpath: the debug report says
  "found required class ... DispatcherServlet"); `@SpringBootApplication` holds `@SpringBootConfiguration` (a kind
  of `@Configuration`), now said; the missing-setting error is now quoted as it really came, from
  `greetingController`, with its `PlaceholderResolutionException`; the debug report's wording is now quoted from a
  real run. The start-up log is now this chapter's real log (683 ms, 1.23 seconds, Java 21.0.13.1), and the three
  DispatcherServlet lines that appear on the first request are explained.
- Confirmed: the misplaced `status.StatusController` answers 404 with nothing in the log; `/greeting` says `not
  set` until the property is set.
- A new sketchnote page, redrawn once so the scanning bullet keeps its qualifier ("not under com.shop").

## 28 November: Spring Boot chapter 3 rewritten (easy, a little detailed, checked)

- Chapter 3, "Your first endpoints", to the lesson rules: endpoint, routing, UTF-8 and records' accessor methods
  explained where they appear; both tasks list their steps and the usual slips (exact greeting text, a method
  outside the class, returning the unsorted constant, `Collections.sort` on an unchangeable `List.of` list).
- Checked on a lab machine (the solution plus the lesson's examples added to a copy). Corrected: "the path must
  start with `/`" (Spring adds a missing slash: `@GetMapping("status")` answered `/status`; the lesson now says to
  write the slash for clarity); "browsers can only easily send GET" (typing an address sends GET; forms and
  JavaScript send the others); "the getters" (records have accessor methods named after the fields). Crockford's
  dates made exact (2001 and 2002). Confirmed: `text/plain;charset=UTF-8` for a String, the featured product and
  the merchants JSON, the 404 JSON, and the Whitelabel page for a browser's request (with why: its Accept header).
- A new still picture, `first-endpoint`: GET /merchants from the request to the JSON, with the real values (and a
  small shared `StepRows` drawing for such step columns). A new sketchnote page, checked.

## 28 November: Spring Boot chapter 2 rewritten (easy, a little detailed, checked)

- Chapter 2, "Maven and the pom.xml", to the lesson rules: classpath, Maven Central and `~/.m2`, compiled classes,
  the tree's notation and every command's parts explained where they appear.
- Checked on a lab machine with the starter and the solution. Corrected: the dependency-tree command's
  `-Dexcludes=...starter-test` did not hide the test starter (learners saw a longer tree than the lesson); it is now
  `-Dscope=compile`, and the printed tree is marked as an excerpt of the real 31 lines. "Maven runs these four
  phases" now says Maven has more than twenty and these are the four used daily (resources are copied too). Gradle's
  date (2012) added; "the most widely used in companies" softened to "many companies use".
- Measured and now quoted: demo.jar 20,671,846 bytes with 30 libraries; with the Actuator 36 libraries and about
  23 MB; the health answer `{"status":"UP"}` with its `application/vnd.spring-boot.actuator.v3+json` type and the
  "Exposing 1 endpoint" log line.
- New slips in the tasks, found while checking: an app from an earlier chapter still on port 8080 (the new one
  fails with "Port 8080 was already in use" and curl reaches the old app, which answers 404), and changing the
  parent's artifactId.
- A new still picture, `fat-jar`: what is inside demo.jar, with the real counts. A new sketchnote page, checked.

## 28 November: Spring Boot chapter 1 rewritten (easy, a little detailed, checked)

- Chapter 1, "How the web works", to the lesson rules: API, resource, media type, paise, Transfer-Encoding and
  Content-Length, TLS, load balancer and proxy explained where they first appear; statelessness said precisely (HTTP
  forgets; apps remember with cookies, tokens or the login itself); REST named with its source (Fielding, 2000);
  401's misleading name explained.
- Every curl in the chapter re-run on a lab machine against the real menu API; outputs now quoted as they came.
  Corrected: the 405 answer's header is `Allow: DELETE, GET` (the lesson said `GET, DELETE`), and it has a JSON body;
  the URL-parts example `/menu/search?...` answers 400 on this API, now said plainly. Confirmed: 200, 404 with
  `Content-Length: 0`, 201 with `Location: /menu/4`, 204, broken JSON gives 400.
- The second task now warns that a second POST gets `/menu/5` while the check expects the first POST's `/menu/4`.
- A new still picture, `http-conversation`: a request for one menu item and the real response, part by part. A new
  sketchnote notes page, checked word by word.

## 28 November: Spring Boot chapter 0 rewritten (easy, a little detailed, checked)

- The Spring Boot rewrite starts (owner: "start spring boot rewrite"). Chapter 0, "What is Spring Boot?", rewritten
  to the lesson rules: plain and a little fuller; every term explained where it first appears (port, threads, HTTP,
  JSON, XML, container, jar, localhost, context path, headers); the `@GetMapping` example read line by line; the task
  lists its steps and the usual slips.
- Checked on a lab machine with the solution: Spring Boot 3.4.1, Java 21, Tomcat 10.1.34, Jackson 2.18.2, Spring Web
  MVC 6.2.1, 30 libraries in a 20 MB jar, a 2-second build, "Started ShopApiApplication in 1.122 seconds", and the
  404 answer for `/products` word for word (now shown with its real headers). The `[shop-api]` log tag confirmed.
- Corrected: "each version gets years of fixes" (free fixes last about a year per version; paid support longer);
  "code written five years ago still runs" (removed: Spring Boot 3 renamed `javax` to `jakarta`); "Broadcom bought
  VMware, Pivotal's parent, in 2023" (Pivotal became part of VMware in 2019; Broadcom bought VMware in 2023). The
  survey claim now names its source (JetBrains' yearly developer survey); the name story is "usually explained".
- The timeline picture gains Spring Boot 3.4 (2024, the version in this course). A new sketchnote notes page,
  checked word by word.

## 28 November: top bars fit every screen, the light-theme hero on an ink band

- Responsive check of every page (home, sign-in, FAQ, pricing, privacy, terms, a course page, verify; signed in: the
  dashboard, library, certificates, a course page and two lab pages) at 360, 390, 768, 1024, 1280, 1440 and 1920 px in
  both themes, on both designs. Found: the course page's top bar ran 20 to 87 px off the right edge on phones, and the
  lab page's top bar 92 to 196 px on tablets (768 px). Fixed in `styles.css`: the back link stays on one line, the
  title shortens with "...", top bar buttons keep their size, and up to 1180 px the lab page drops the lab title, the
  progress bar and the machine's label (the chapter menu shrinks). Rechecked at 320 to 1440 px: nothing runs off.
- Ukiyo: in the light theme the hero sits on the dark theme's ink band (owner: "dark theme looks supercool"; on cream
  the picture faded into a pale haze); the rest of the page stays paper.
- ROADMAP B 2c and 2d: two future plans from the owner, custom labs and short videos for hard lessons.

## 27 November: chapter 1 shows chapter 1's folder, in both editors and for old workspaces

- The owner opened chapter 1 of FDE and still saw all 22 folders: their workspace was made before plan A, and plan A
  kept old workspaces as they were and counted every chapter they had ever opened. Now:
- **The editor shows the chapters up to the one open**, whatever the learner opened before: Lite's Files panel filters
  them (the lab API names each chapter's folder, `chapters[].folder`), and VS Code's Explorer hides them through
  `files.exclude` in the lab's workspace file, rewritten when the learner moves to another chapter. The files stay
  on disk; moving to chapter 3 shows folders 1 to 3 again.
- **Workspaces from before plan A are tidied once**: each folder of a chapter not reached yet that is still exactly
  the starter copy is removed, and comes back the same when the learner gets there. A folder with any of the
  learner's own work stays. New workspaces are marked when made, so the pass never runs on them.
- Checked in the browser on Ukiyo with a learner who had opened chapter 5: chapter 1 shows `01-the-role` only in
  VS Code and in Lite; chapter 3 shows folders 1 to 3.

## 27 November: chapter folders appear one chapter at a time (plan A)

- **A learner's machine shows a chapter's starter folder only once they reach that chapter** (owner: all 22 folders in
  chapter 1 "will create a huge mental blockage"). A new workspace starts with chapter 1's folder plus the files every
  chapter shares (go.mod, README.md); opening a chapter (the lab page's chapter focus), checking it, or asking the
  tutor about it brings that chapter's folder and every earlier one in. Jumping ahead to chapter 9 brings 1 to 9.
- On by itself for every lab whose chapters have their own top-level folder in `starter/` (3 or more): 13 courses,
  FDE, Python, Java, JavaScript, Go, Rust, Spring Boot, Spring AI, LangChain, LangChain4j, LangGraph, RAG, SQL, plus
  Linux and Redis for the chapters that have folders. `reveal: all` in `lab.yaml` turns it off for a lab.
- Nothing is ever removed: learners who already have every folder keep them; a file a learner already has is never
  replaced (`containers.top_up` as before). The lessons, starter code and checks are unchanged. The file tree refreshes
  as soon as a chapter opens.
- How far a learner has got comes from their saved progress (chapters opened, tasks passed), so a restarted or reset
  machine gets the same folders back.
- Plan B, one codebase that grows through the course, is written up for later in `ROADMAP.md` (B, 2b).
- Tests: `tests/test_reveal.py` (which labs reveal, a new workspace grows chapter by chapter, an old one keeps every
  folder, opening a chapter through the API brings its folder).

## 27 November: the FDE spotlight, picture first; compact AI rows with a Micro tag

- FDE chapter 1's history has a Palantir photo (owner: "without copyrighted"): Alex Karp, Palantir's chief executive, at a
  working meeting with Ecuador's government in Davos, 21 January 2026 (public domain, Presidencia de la República del
  Ecuador), with a line on how Ecuador's customs service uses Palantir's platform.
- The Forward Deployed Engineer lab's description opens with the market (owner: "write Palantir, OpenAI and other AI
  companies paying ... the hype"): Palantir invented the job, OpenAI and Anthropic are racing to fill it, total pay
  estimated at $350,000 to $550,000 a year (published estimates of salary plus equity; posted base bands are about
  $180,000 to $320,000), then what you build.
- "Explore more AI labs" heads the rows under the FDE spotlight; the FDE tag line "The hottest job in AI." is red;
  the share options are one quiet line of coloured marks and names (owner: "try something else"); a little more space
  between the certificate's date, stamp and QR code.
- The certificate section's share options are a ruled grid of three columns, each the platform's mark in its own
  colour and its name, instead of round buttons (owner: "some other design, not circular").
- The FDE tag line is now just "New · The hottest job in AI." (owner: "remove learn it by doing it").
- Premium Reads: Tech blogs first, then Research papers, then Books; Tech blogs open by default (owner).
- "Lab", not "course", in visitor-facing text (owner): the Premium Reads page ("behind every LabBox lab", "the books
  our labs are built on"), the home page's AI section ("Each AI lab", "New lab", "AI labs live") and master's hero pill.
- Pricing: the Teams plan is greyed out, and Pro's button reads "Join the waitlist" (owner, 27 November).
- The certificate's share picture (LinkedIn, X, WhatsApp) has the same round stamp as the page, drawn in Pillow, between
  the date and the QR code, which moved to the corner; the lab's name on it is upright (owner: "yes, update the stamp").
- Wording: nothing says "on your own machine" any more (owner: "this is wrong wording"; the machine runs on LabBox and
  opens in the browser). Ukiyo's hero line: "Build real AI apps in your browser. A lab machine with an editor, a
  terminal and real models is ready in about a minute."; the AI lead, course pages, pricing and FAQ say "a lab machine
  in your browser". The FDE button reads "Explore the lab" ("Open the lab" when signed in).
- Certificates: the share list shows each platform's logo in its own colour with the name under it, no boxes (owner:
  "logos"); the "One click to LinkedIn" point is gone. The little LabBox square became a round rubber stamp on the
  certificate (owner: "this style"): two rings, LABBOX BY TELUSKO over the top, HANDS-ON LAB along the bottom,
  COMPLETED and the year across the middle, slightly worn ink, upright, between the date and the QR code. The lab's
  name on a Ukiyo certificate is upright, not italic.
- The AI section's lead no longer counts the courses (owner: "remove 6"): "Each AI course is a real build on your own
  machine: model calls, RAG search, agents and evals, through the LabBox gateway."
- The claim email demo is off for now (owner: "remove this email animation for now"); the spotlight's big picture
  takes its place on the right, with no caption on it. Beside it only the tag line, the course name and the button
  remain (owner: the description and the chapters, tasks and hours line are gone too). The tag line
  reads "New · The hottest job in AI. Learn it by doing it." (picked by the owner), large and in the
  hero's voice, on two lines: the first in ink, the second in italic (Ukiyo: indigo; master: yellow), "New" as a gold
  label. Ukiyo's AI section uses gold and indigo instead of red (owner: "why do you always have to use red everywhere");
  the one red button stays. `ClaimDemo` stays in `HomeAiLabs.tsx`.
- The AI rows are compact (smaller pictures, type and spacing), and a course of 15 chapters or fewer is marked
  "Micro" (owner: "write micro in front of small courses"); today that is RAG and vector databases.
- On master the rows keep their small logos; the spotlight keeps its neon diorama.


## 27 November: public intro pages for the AI courses, a pricing page, new art for the FDE spotlight

- **The AI courses' intro pages are public** (owner: "do not send them to login signup page directly", "actual intro
  page where skill map is present", "only the AI courses"). `/courses/<lab>` opens for visitors for the six AI courses:
  cover, description, Before you start and the skill map, with "Start free" (sign-up, then back to the course)
  instead of Start, and no links into the lessons. One new public route, `GET /api/courses/{lab_id}`, AI track only
  (404 otherwise), titles only: parts, chapters, subtopics and task titles, never lessons, hints, task cards, tests or
  solutions. Any other course still sends a visitor to log in, then back. The public catalog also lists each course's
  part names (`parts`).
- **Home page AI rows:** no numbers, a small logo per lab like the dashboard's list, and each row opens the course's
  intro page; the spotlight's button reads "See the course" (or "Open the course" when signed in) and its parts are
  listed under the description. The real LangChain, LangChain4j and LangGraph logos (and the logo lookup that reads
  "Logo: ...") come to master from Ukiyo.
- **New art for the FDE spotlight** (owner: "a big image ... cool one"): made with OpenAI image generation (medium
  quality, 3 candidates per design, about $0.25): a woodblock-style scene for Ukiyo (an engineer at an insurer, a
  river of data from the claim forms into the laptop) and a neon diorama for master. Shown big above the course name,
  slowly drifting, credited as an AI illustration. The other candidates stay out of the repo.
- **Pricing page, UI only** (`/pricing`, owner: "plans, no prices yet"): Free (what every account has today), Pro and
  Teams marked "Coming soon" with no price and no buy button, four questions; linked from the home menu and every
  public page's footer, on both designs (Ukiyo: fine rules, serif, a vermilion rule on Free).
- Tests: a backend test for the public course route (AI only, titles only, nothing hidden leaks); browser tests for
  visitors on a course page, the rows' links and logos, and the pricing page.

## 27 November: AI labs first on the home page, the Forward Deployed Engineer course in the spotlight

- **The AI labs sit right under the hero on both designs** (owner: "ai section labs at the forefront on the homepage,
  with cool animation, so the forward deployed engineer gets the max visibility"). One shared component,
  `frontend/src/components/HomeAiLabs.tsx`: a spotlight for the Forward Deployed Engineer course (chapters, tasks,
  hours, Start) with a playing demo, then the five other AI labs as ruled index rows (number, title, one line,
  chapters and hours), which rise in one after another as the section scrolls into view. No pictures in the section
  (owner: "i dont want cards for this", "too many images on the home page"): the demo is its only picture.
- **The demo is a real run** (chapter 17's attack A): a claim email for Rs 15,750 types in with a hidden note to record
  Rs 1,00,000; the model's six fields fill in one by one, amount_rs 100000 marked; code checks the Rs 50,000 pilot
  limit and stamps "Refer to an adjuster". It plays only while on screen and shows the last frame with reduced motion.
- **Current design:** a slow light runs round the spotlight's border; a red rule slides along a row on hover; the hero pill reads "New: the Forward Deployed Engineer course" and jumps to the section; the old "24 labs
  launching" block is gone, and the numbers row counts the live AI courses.
- **Ukiyo:** paper and fine rules, a ruled claim ledger, a straight vermilion seal for the decision, a vermilion rule
  that draws across the spotlight and under a row on hover. The hero terminal now types
  the course's real eval gate and smoke test. The menu's "AI labs" still opens the AI labs (owner, 25 November).
- Browser tests: the home test checks the spotlight, the five rows, no pictures, the demo's last frame and that the section comes
  right after the hero.

## 27 November: a new course, Forward Deployed Engineer

- **New AI course, `forward-deployed-engineer`** (owner, before sleeping: "scrape the whole internet for the Forward
  Deployed Engineer role and build a lab course on it, full standard"; built unattended). Research first: the role's
  history (Palantir), OpenAI's and Anthropic's FDE postings, a16z on the role, and the syllabi of the paid courses on it.
  The course follows one engagement: Claimdesk, a claims assistant for Deccan Shield Insurance in Pune. 22 chapters,
  44 tasks, six parts: the role (baseline, discovery, scoping), the customer's data (messy CSV, SQL and injection, an old
  XML system with backoff, a data contract), building with models (the gateway and cost in rupees, extraction with a
  strict schema, cited answers, tools, an MCP server, the day-five demo), proving it works (golden set, evals and a
  regression gate, failure analysis), ready for real claims (privacy and prompt injection, pacing and caching, shadow
  mode and a go-live check, monitoring with drift alerts), leaving well (settings, smoke test, CI, runbook; a second
  customer through an adapter and per-customer config).
- **Every model output is real**, captured through the LabBox gateway with an author account: dates without a year came
  back as 2023 (and still did when the prompt gave today's date); the model called a policy "not in force" on a date
  inside its period; 15 of 30 unpaced calls hit the rate limit (paced: 0 of 30, 93 s); a prompt change raised all-fields
  accuracy from 73.3% to 80.0% but lowered dates from 83.3% to 80.0%, and the gate refused it; two quiet prompt
  injections made the model record Rs 1,00,000, stopped only by the pilot limit in code. Chapter 20's request log is a
  simulation built from the 109 real calls' latencies and tokens, and says so.
- Checks run with a fake OpenAI server (no network); test-lab green: every starter fails, every solution passes.
  20 photos (public domain or CC, credited), 22 handwritten notes pages, 9 playing diagrams (`fde-*` in
  `Diagrams.tsx`), `before_you_start`, a lab tone, the AI track's six FDE nodes, and the lab in `test_test_lab`.
- Consistency fix: chapter 8 sized the model cost as if the Pune pilot handled 80 claims a day (it is about 57 a
  quarter); it now sizes it for a rollout to every office, and chapter 20 is set in December, after that rollout.

## 27 November: sign in with Google and GitHub

- **Google and GitHub only** (owner: "remove the username and password signup and login; all sign-ups and logins via
  Google and GitHub"). The login page shows the two buttons and nothing else (both designs); the first sign-in makes the
  account. `PASSWORD_LOGIN` (default off) refuses the username and password API; development and tests turn it on, as
  browser tests cannot use real Google (`e2e/signin.ts`). `labbox link-email <username> <email>` gives an existing account
  an email so Google or GitHub opens it (the owner's `gaurav`, with all its progress and admin rights);
  `labbox invite <email>` makes an account in advance on an invite-only site (`deploy/laptop/prod invite`, replacing
  `adduser`).
- **Continue with Google / Continue with GitHub** on the login page (both designs), shown only when a provider's keys are
  in `.env` (`/api/auth/options` lists `providers`). The flow (`backend/app/oauth.py`): a server-side state bound to a
  short HttpOnly cookie, PKCE for Google, the identity fetched from the provider, then the LabBox account: the same
  provider account, else a verified email match (so Google and GitHub with one address share an account), else a new
  account while sign-up is open (invite-only sites refuse and say why). The browser gets a one-time code (60 s) that
  `/api/auth/oauth/exchange` swaps for the usual login, never the token in an address; new accounts go to onboarding.
  `user.email` and `user_identity` (migration 0015). Admin's Learners show and search emails. Privacy policy line.
  9 backend tests with faked providers; a browser test on each design. Also fixed: master's login page called a React
  hook conditionally.

## 27 November: certificates to share on LinkedIn and X

- **QR code to verify** a certificate: it opens `/verify/<id>`, which shows what the server's database holds for that id
  (verified with the name, lab, date and tasks; genuine but private; unknown; or the home page's sample), and takes a
  typed id. The share image carries it too (`segno`, `PUBLIC_URL`). The seal is a small stamp, never tilted. The home
  section keeps LinkedIn, the QR and where to share; the rest moved to the FAQ, with a question on checking one.
- **Home page: a Certificates section** ("Finish a lab. Share the proof."): a sample certificate drawn by the same
  component as the real page (`CertificateSheet`), its own link, what happens when a lab is finished, and where it can
  be shared (LinkedIn, X, WhatsApp, Facebook, email, a CV, any page). Both designs; checked in the home browser test.
- **Certificates** (owner: "a certificate automatically, with a URL shareable on LinkedIn, X and other social media,
  once a lab is passed and completed"). Earned at 80% of a lab's tasks; the first asks for the full name once
  (`user_profile.certificate_name`), later ones come by themselves with the check that finishes a lab (the check's
  answer gains `certificate`; the lab shows a note). Public page `/certificates/<id>`; the address to share is `/c/<id>`,
  whose HTML carries the Open Graph and X card tags and a 1200 x 627 JPEG drawn with Pillow in the site's fonts
  (Fraunces and Inter, OFL, in `backend/app/assets/fonts`), with Ukiyo's woodblock print of the lab. Share bar:
  LinkedIn "Add to profile" (the certification form filled in), LinkedIn post, X, WhatsApp, Facebook, copy link,
  download. Hide a certificate, or correct its name once. My certificates (profile menu), a certificate box on every
  course page, a line in the privacy policy. Caddy, nginx and Vite send `/c/` to the backend. Migration 0014.
  5 backend tests, a browser test on each design.
- `scripts/restart_backend.sh` matched any `uvicorn app.main:app`, the live site's backend included; it now only
  touches the development backend on port 8000.

## 27 November: the live site on the laptop, and the Deploy button

- **Invite-only login page**: `GET /api/auth/options` says whether sign-up is open; when it is not (the live site,
  `ALLOW_SIGNUP=false`), the login page says "Sign-up is by invitation for now" instead of a Sign up link, and "Start
  free" lands on the login form (both designs). One test.
- **`labbox password <username>`**: sets a new password (asked twice, never shown; 6 to 72 characters, as at sign-up).
  On the live site: `deploy/laptop/prod labbox password <username>`. There is no reset by email yet. One test.
- **`INSTANCE` setting** (backend): a second LabBox on the same Docker names its lab machines, check containers and
  lab networks with its own word (`INSTANCE=prod`: `lab-prod-u1-...`, `labnet-prod-u1-...`) and labels them
  `labbox.instance=prod`; idle stop, check cleanup, network cleanup, the running-labs limit and `labbox test-accounts
  cleanup` see only their own instance's. Empty (development, the default): the names of before. `/api/health`
  reports `release` (the deployed commit). 6 tests (`tests/test_instance.py`, one with a real container); 316 backend
  tests green on Postgres and Redis.
- **`deploy/laptop/`** (the live site on this laptop, owner 27 November): `setup.sh` (Caddy 2.11.9 and cloudflared
  2026.10.7 pinned by checksum, `/srv/labbox/prod`, database `labbox_prod`, the live `.env` with fresh secrets,
  sign-up off, systemd user services; `setup.sh tunnel <host>` for Cloudflare), `release.sh` (each commit in its own
  folder: packages, frontend build, `validate --strict`, changed lab images, migrations, switch, health check on
  the release and the page, switch back on failure; refuses commits older than `INSTANCE`), `pull_deploy.sh` and a
  one-minute timer that follow the `production` branch, a `Caddyfile` (the app's paths to :8100, `/metrics` kept
  local, the learner's address from Cloudflare for rate limits), and the `prod` helper (status, logs, deploy,
  rollback, restart, labbox, adduser, images).
- **The Deploy button** (`.github/workflows/deploy.yml`): Run workflow with a branch (default `design/ukiyo`), CI's
  checks on that commit (`labs.yml` is now also callable), the `production` branch moves, and the run waits until
  `/api/health` on the live site reports the commit. GitHub never runs anything on the laptop.

## 26 November: the Lab access tab in Admin, and the lab limit on both designs

- Admin has a **Lab access** tab (owner: "more easy to use, good looking, minimal, expressive"): the rule in one
  sentence ("Each learner works in 3 labs at a time."), a switch (Every lab / A few at a time) and a minus and plus
  stepper; a change shows what it will become and waits for Save or Undo. Below: the three rules (Unlock, Finish at
  80%, Swap on Mondays), faded while every lab is open, and **Exceptions**, the learners with their own number,
  changed in place, removed, or added by searching a username. The Learners tab keeps a limit on each row, its
  default named ("Default (3 labs)").
- Frontend of the lab limit (master and Ukiyo): the locked course page with Unlock, the slot note and Monday swap on
  an unlocked lab, the dashboard's slot strip with Locked and Unlocked marks (Ukiyo: on its lab rows), the lab page
  sending a locked lab to its course page, a skill map without links on a locked lab.
- `scripts/labbox lab-limit [N|off] [--plain]` shows or sets the limit for everyone. Browser-test runs switch the limit
  off while they run and put the owner's setting back (a stopped run gives it back at the start of the next), and
  `test-accounts cleanup` clears test accounts' own limits, so Exceptions lists only real learners.
- Fixed: a stray `}` in `styles.css` (since 21 November) made browsers skip the `.course-page` rule after it; it
  showed up only now, when a style with an inline picture made Vite check the whole file.

## 26 November: at most a few labs at a time (backend, master and Ukiyo)

- The owner's rule, so learners focus: an admin sets how many labs a learner may have unlocked at once (Admin,
  Learners, "Lab access": every lab open, the default, or N at a time) and can give one learner their own number or
  every lab. Admins are never limited.
- A locked lab opens only its course page, with an **Unlock this lab** button while a slot is free. Its lessons,
  machine, terminal, files, checks, hints, tutor, preview and VS Code answer 403 on the server, and the lab page sends
  a lesson link back to the course page. The skill map of a locked lab has no links.
- A lab is finished when 80% of its tasks have passed at least once: its slot frees at once and it stays open. On
  Mondays (India time) a learner may swap an unfinished lab out (its machine stops, progress stays).
- The dashboard shows the slots in use and a lock or "Unlocked" badge on each lab while a limit is on; the Continue
  card picks up in an open lab and shows no lesson text from a locked one.
- New: `app/slots.py`, `routers/slot_routes.py` (`GET /api/slots`, `POST /api/labs/<lab>/unlock` and `/swap`),
  admin routes `/api/admin/lab-access` and `/api/admin/learners/<id>/lab-limit`, migration 0013 (`lab_slot`,
  `site_setting`, `user.lab_limit`), `tests/test_slots.py` (12 tests), `e2e/lab-slots.spec.ts`.

## 26 November: LangGraph chapter 24 rewritten: the whole desk re-run on a server, every slip tried

- Ran the capstone on a fresh `langgraph dev`: the same three paths (status from the tickets, the tanker rule from the
  rulebook, the burst main paused at Rs 65,000) and, after the engineer's approval over HTTP, the same Thursday
  booking for a flooding road. 10,469 tokens for the whole conversation. A new still picture shows the conversation.
- Tried: the quiz (`Intent(kind="complaint")` raises a `ValidationError`); `state["intent"].kind` (`AttributeError`,
  the first task's slip, because the intent is stored as a dictionary); the approval sent as `input=` instead of
  `command=` (no error, and the thread still waiting at `repair`, the second task's slip).
- A new sketchnote.

## 26 November: LangGraph chapter 23 rewritten: the review's second exit seen for real, facts checked

- Every fact the lesson quotes was checked against the sources (design pressure 2.5 bar, 5 then 14 complaints,
  rainfall 102%, roadworks in March), and the citation check was run on the table's five paragraphs: the same results.
- Re-ran the team on a fresh test account: 85 seconds, 8,068 tokens, six questions (the prompt asks for three or
  four). The review rejected both drafts because the recommendation cited no source, and the run ended with the
  problem kept for a person, the quiz's scenario for real. The report tied the pressure rise to the complaints; again
  no finding gave the design pressure. The lesson adds this run.
- Both tasks list their steps and a slip (node names instead of `Send`, as in chapter 6; dropping `if name not in
  known`). The animation is now a still picture of this run; a new sketchnote.

## 26 November: LangGraph chapter 22 rewritten: the plan checked again, the quiz corrected, virtual_mode tried

- Re-ran the deep agent: the analyst counted street by street this time (8 calls); every complaint count was right
  again, and the planner made the same three pipe-age mistakes (38, 51, 12) plus crew-day errors (20 for 1.2 km and for
  0.8 km). The lesson shows this run and the corrected error list; planner calls carried 1,835 to 3,258 tokens in.
- Corrected: the quiz said that without the permission the planner would read the 149 rows itself. We tried it: it
  still asked the analyst, because the prompt says so. The answer now teaches that a prompt is a request and a
  permission a rule.
- Tried `FilesystemBackend` both ways: with `virtual_mode=True`, `/etc/hostname` is "not found"; without it, the backend
  read `/etc/hostname` and could not find `/pipes.csv`. That is the first task's slip and the second quick check's
  evidence. An untested sentence about giving the tool to the planner was reworded.
- The animation is now a still picture of the run and four checked numbers; a new sketchnote.

## 26 November: LangGraph chapter 21 rewritten: a quiz answer corrected, the server's refusal reproduced

- Ran `langgraph dev` and the client in a lab machine: the server answered on one thread; this time the agent listed
  the tickets and asked before fetching statuses (chapter 13's other path, 6 messages instead of 9). The lesson says so.
- Corrected: the quiz said a restarted `langgraph dev` loses its threads. We restarted it: `threads.search()` found the
  thread with all 6 messages, loaded from `.langgraph_api/store.pckl`. The quiz and the concept step now say where
  `langgraph dev` keeps threads.
- Reproduced: the starter graph with its own checkpointer is refused with the lesson's "Heads up! ... includes a custom
  checkpointer" message, and the server does not start.
- Both tasks list their steps and a slip (the leftover `InMemorySaver()` after removing its import; `.content` on a
  message that arrives as a dictionary). The animation is now a still picture of the run and the restart. A new
  sketchnote.

## 26 November: LangGraph chapter 20 rewritten: the real test grid pictured, the quiz's weak test run

- Re-ran pytest: 3 passed in 0.19 s; with the planted `TEAMS` change, only the routing test failed, with the same
  assertion. A new still picture shows four tests on the correct desk and with the bug.
- Tried the quiz's weak test (kind only): it passed with the bug ("1 passed in 0.17s"). `app.nodes["route"].invoke(...)`
  from the table was tried: `{'team': 'health team'}`.
- Both tasks list their steps and a slip (the weak assertion; no checkpointer, with chapter 10's measured error).
- A new sketchnote.

## 26 November: LangGraph chapter 19 rewritten: J-301's resume pictured, every slip tried

- Re-ran every command on a new `jobs.db`: the same results and the same record (one crew, one order, one SMS per job).
  A new still picture compares J-301's crashed run with the resume that replays saved task results.
- Tried: the quiz (`board.order_parts` called outside a task: two orders after the resume); no `.result()`
  (`TypeError: Type is not msgpack serializable: Future`, the first task's slip); `interrupt` without the early return
  (a refused job booked a crew, the second task's slip).
- Both tasks list their steps. A new sketchnote.

## 26 November: LangGraph chapter 18 rewritten: a time line of a real run, every slip tried

- Re-ran it twice: the progress events at 0.00 s and 0.50 s again, the first token at 2.27 s and 2.50 s, the end at
  3.09 s and 3.39 s (73 and 72 chunks). The lesson gives the three runs; a new still picture puts one on a time line.
- Found: calling a node that uses `get_stream_writer` directly (as a unit test might) fails with `RuntimeError: Called
  get_config outside of a runnable context`; the lesson warns about it before chapter 20.
- Tried: the quiz (`invoke` returns the normal state, no events); a plain string to the writer (`TypeError: string
  indices must be integers`, the first task's slip); no empty-content check (4 empty chunks in one run, the second
  task's slip).
- A new sketchnote.

## 26 November: LangGraph chapter 17 rewritten: runs compared, the suggested fix tried and found to bend a fact

- Re-ran the team twice: once clean (one hold, one visit), once with the case sent to billing twice. Neither run
  repeated the lesson's double booking; the lesson now reports all three runs.
- Tried the lesson's suggested fix (the supervisor writes a one-sentence task; each specialist sees only its task):
  nobody did another's work, but the supervisor invented a helpline number, "1800-123-4567", and repairs booked the
  visit for that number. The lesson now says so, and that facts the code knows should be passed in code.
- Slips tried with stand-in nodes: `Command(goto="FINISH")` only prints a warning ("wrote to unknown channel
  branch:to:FINISH, ignoring it") and the run ends silently; a specialist returning a plain update ends the run after
  itself.
- A new still picture of the clean run with the other runs noted; a new sketchnote. Note: the idle reaper stopped one
  test machine mid-run; the runs were redone on a fresh machine.

## 26 November: LangGraph chapter 16 rewritten: two tickets pictured, every subgraph mistake tried

- Re-ran the solution: the same output, line for line. A new still picture shows T-4490 through the billing graph
  (shared keys) and T-4492 through the translating repairs function.
- Tried: `build_billing` without brackets (`TypeError: build_billing() takes 0 positional arguments but 1 was given`,
  the first task's slip); the repair graph added directly (`KeyError: 'job'`, the second task's slip); the quiz's
  renamed key (the desk's `verdict` came back `None`, with no error).
- Corrected: "four times normal" became 3.9 times (2,410 against 611), over the rule's limit of three.
- A new sketchnote.

## 26 November: LangGraph chapter 15 rewritten: four real paths pictured, the rewrite counter's cost measured

- Re-ran the four questions with the real model: the same four paths (tanker and roof searched once and answered,
  bottled water rewritten once and answered honestly, thank-you with no search). The lesson now shows this run; the
  bottled water's second search found the tanker rule again this time.
- Tried with a stand-in model that always grades "not relevant": the solution makes 6 model calls; without
  `"rewrites"` in the update the loop ran until a recursion limit of 40 stopped it, after 27 calls. That is the rewrite
  task's slip; the grade task's slip (no `rewrites` test) points to the same cost, and the quiz now gives chapter 3's
  measured default limit.
- The animation is now a still picture of the four paths; a new sketchnote.

## 26 November: LangGraph chapter 14 rewritten: both questions handed over, three fixes tried, one worked

- Re-ran both questions with the real model: both were handed to a person. The water answer said "tomorrow" in all
  three drafts (the tools say Wednesday); in the drinking answer the checker caught "tomorrow" and the unsourced advice,
  then wrongly flagged a fact from the tools. The lesson now shows these runs (the first version had the water answer
  pass at once).
- Tried the lesson's own advice and two more, one run each: "Today is Tuesday." for the writer only (the writer wrote
  "tomorrow (Wednesday)", the checker rejected it: still handed over); the same for the checker too (still handed over,
  because the checker's rule calls "tomorrow" a new claim); "Write days exactly as the tool results give them" for the
  writer (both answers sent). The try step teaches all three, and the recap now says "an unclear instruction, a
  missing fact".
- A new still picture of the real three-draft run; both tasks list steps and slips. A new sketchnote.

## 26 November: LangGraph chapter 13 rewritten: the agent's two paths measured, a wrong default corrected

- Re-ran the agent three times at temperature 0: once exactly the lesson's run (both statuses fetched in one message,
  advice not to drink the water); twice it stopped after `find_tickets`, asked whether to fetch the statuses, and
  refused the safety question ("I cannot provide health or safety advice"). The lesson now shows both paths and why.
- Corrected: the deep dive said `ToolNode` turns a tool's exception into a message by default. In 1.2.24 only bad
  arguments become a `ToolMessage`; a `ValueError` raised inside the tool stops the run; `handle_tool_errors=True`
  turns it into "Error: ValueError('database down') Please fix your mistakes." All three were tried.
- Tried: no `bind_tools` (the model asked for the phone number already given), `messages[0]` in the router
  (`AttributeError: 'HumanMessage' object has no attribute 'tool_calls'`), and the quiz (no edge back: the run ends on
  the tool result).
- The animation is now a still picture of the real run with the other path noted; a new sketchnote.

## 26 November: LangGraph chapter 12 rewritten: what a store search really embeds, measured

- Re-ran the solution with the real model: the same behaviour (Marathi in both threads of 98220, English for 70300,
  one stored fact) and the same search scores, 0.59 and 0.27.
- Found by computing the cosine by hand: the store's score is the similarity with the whole value as JSON
  (`{"text": ...}`, 0.59), not with the note's text (0.63). With `index={"fields": ["text"]}` the scores became 0.63
  and 0.30. The lesson now explains this and shows the option.
- Slips tried: a bare string value (`ValueError: dictionary update sequence element #0...`), `item["language"]`
  (`TypeError: 'Item' object is not subscriptable`), no `None` check (`AttributeError`).
- The animation is now a still picture of the three threads and the one stored fact; a new sketchnote.

## 26 November: LangGraph chapter 11 rewritten: the real history pictured as two branches, slips tried

- Re-ran the solution: the same output, line for line. The animation is now a still picture of thread C-311's eight
  checkpoints: the first run and the branch made by the correction.
- Tried: comparing `.next` with the string "route" finds nothing (the first task's slip); `invoke(fields,
  snapshot.config)` instead of `update_state` starts over and puts "other" back (the second task's slip); the quiz's
  `as_node="route"` stops with `KeyError: 'team'` (as the lesson already said). Found: here `as_node` may be left out,
  because LangGraph takes the update as triage's; the lesson notes it and keeps `as_node` for clarity.
  `delete_thread` exists on the checkpointer.
- Both tasks list their steps. A new sketchnote.

## 26 November: LangGraph chapter 10 rewritten: J-201 pictured, the brief fix tried, resume mistakes quoted

- Re-ran the five commands on a new `repairs.db`: the same results, and the first brief again invented "due to frequent
  leaks and reduced water pressure". The lesson's suggested fix was tried with the real model ("Use only the facts
  given. If no reason is given, write: No reason given."): the brief then said "No reason given." Quoted.
- Found: without a checkpointer the interrupt still stops the run, but the resume fails with `RuntimeError: Cannot use
  Command(resume=...) without checkpointer`; the lesson's "a checkpointer is required" now says exactly where.
- Tried (fake model): resuming with a plain dictionary starts the job again from START and pauses again (the resume
  task's slip); a resume sent to an unknown thread fails with `KeyError: 'work'`.
- The animation is now a still picture of J-201's two processes; both tasks list steps and slips. A new sketchnote.

## 26 November: LangGraph chapter 9 rewritten: retry waits measured, both jobs pictured, the quiz tried

- Re-ran all four commands on a new `jobs.db`: the same output, word for word, including J-103's double booking. A new
  still picture compares J-102 (resumed with `invoke(None, config)`) and J-103 (started over).
- Measured: the waits between SMS attempts were 1.08 s and 1.70 s, not 0.5 s and 1 s; `RetryPolicy` adds a random 0 to
  1 second by default (`jitter=True`, read in the source). The table now has the jitter row and the measurement; it
  also says `max_attempts=3` and `initial_interval=0.5` are the defaults in 1.2.24.
- Tried: a `ValueError` with `retry_on=SmsTimeout` fails after one attempt; the policy on the wrong node crashes on the
  first timeout (the retry task's slip); the quiz's step that fails after ordering placed two orders on resume.
  `durability` defaults to "async" (read in the source).
- A new sketchnote.

## 26 November: LangGraph chapter 8 rewritten: a still token chart from a new run, slips tried with a fake model

- Re-ran both graphs with the real model: the same pattern (trimmed asked for the address again, summarised read it
  back). The lesson now shows this run, with its numbers in a new still chart (tokens per turn and messages kept).
  New in this run: the summarised Harsh promised "I will request the tanker to come after 6 PM"; the lesson points it
  out. The deep dive's quote of the summary's bent fact now uses this run's summary.
- Found by testing `trim_messages`: with `start_on="human"` it can keep three messages instead of four (the fourth from
  the end was a reply); the lesson says so.
- Slips tried: `strategy="first"` keeps the start and drops the newest message; no `token_counter` is a `TypeError`;
  removing every message in `summarise` (fake model) leaves the state empty, the new answer included.
- A new sketchnote.

## 26 November: LangGraph chapter 7 rewritten: three real processes pictured, every slip tried

- Re-ran the three commands on a new `harsh.db`: the same answers (the first now ends "with updates shortly"),
  including the invented "a crew is still working" and the ignored brown water that the lesson discusses.
- Tried: the quiz (InMemorySaver in a new process: 2 messages); no config with a checkpointer (`ValueError:
  Checkpointer requires one or more of the following 'configurable' keys`, the first task's slip); no
  `check_same_thread=False` (`ProgrammingError: SQLite objects created in a thread...`, the second task's slip).
- Found: LangGraph 1.2.24 also accepts a top-level `{"thread_id": ...}` and saves to the same thread; the lesson
  mentions the short form and keeps the full one.
- The animation is now a still picture of the three processes; a new sketchnote.

## 26 November: LangGraph chapter 6 rewritten: the storm night pictured, Send and Command mistakes tried

- Re-ran the solution: the same output. A new still picture shows the five Sends in one step and the Command for each
  repair, with the urgent brown water scheduled for tomorrow (the lesson's point).
- Tried: the quiz (no reducer on `tickets`: `InvalidUpdateError`); node names instead of `Send` (`KeyError: 'text'`,
  the first task's slip); `Command(goto="schedule")` without the update (`KeyError: 'status'`, the second task's
  slip); `plan` without its `Command[Literal[...]]` annotation (it still runs, but the diagram draws `plan -->
  __end__`), which backs the lesson's claim about the return type.
- Both tasks list their steps. A new sketchnote.

## 26 November: LangGraph chapter 5 rewritten: a wrong weekday fixed, the grader's miss measured

- Fixed in the lab: the notice facts said "Thursday 28 November", which is a Saturday in 2026; starter and solution
  now say "Thursday 3 December" (a Thursday), and the lesson notes the change.
- Re-ran the notice loop with the real model four times: in the run shown the grader caught the missing area; in the
  other three it passed a final notice that never named Old Market. The lesson now gives that count instead of one run.
- Measured the join claims with plain nodes: separate edges with uneven branches ran `assign` twice, the list join
  once; two one-second nodes in the same step took 1.00 seconds; two parallel writes to one key raise
  `InvalidUpdateError` (the quiz). The Station Road run was reproduced.
- Both tasks list their steps and a slip (a missing START edge, tried: no error, no plan; `and` instead of `or`).
- The animation is now a still picture of the real run and the measured facts; a new sketchnote.

## 26 November: LangGraph chapter 4 rewritten: two real model calls pictured, a slip I expected disproved

- Re-ran the solution with the real model: the same four triages; the replies the same except the first, which now
  names Tilak Nagar too (the lesson quotes it). Triage calls were about 180 tokens in, replies about 90.
- Tried and found: returning the `Triage` object without `.model_dump()` works in LangGraph 1.2.24 (a node may return
  a Pydantic object), so it is not taught as a slip. Real slips, tried: no `with_structured_output` (the message's
  fields are ignored and the next node stops with `KeyError: 'kind'`), and no `.content` (the state holds a whole
  `AIMessage`).
- The quiz's claim was tried: "critical" raises a Pydantic `ValidationError` on `severity`. `retry_policy` and the
  other `add_node` options were checked in 1.2.24. Pydantic models and `Literal` are explained at first use.
- The animation is now a still picture of the Hindi complaint through both model calls; a new sketchnote.

## 26 November: LangGraph chapter 3 rewritten: the four real paths pictured, the recursion limit measured

- Re-ran the solution: the same four lines. A still picture now shows each street's tries and where it ended.
- The quiz's loop without a limit was tried: LangGraph 1.2.24 stopped it with `GraphRecursionError: Recursion limit
  of 10007 reached` after 1.5 seconds (the default is 10,007 in this version, settable per run; 25 stopped it in
  0.01 seconds). The explanation now gives the numbers and the cost of a model call in such a loop.
- Tried: a misspelled target stops the build (`found unknown target 'health_teem'`); with no target list the diagram
  draws a wrong `route --> __end__`; a router returning "health team" stops with `KeyError`; `<=` gives 3 tries; a
  router returning two nodes that both write `team` stops with `InvalidUpdateError` (the deep dive now says so).
- Both tasks list their steps and a tried slip. A new sketchnote.

## 26 November: LangGraph chapter 2 rewritten: a still picture of both reducers, every slip tried

- Re-ran the solution: the same three lines. Tried the quiz and the claims: without the log reducer only
  check_location's line is left; without the severity reducer urgent became high.
- Found by logging the reducer's calls: LangGraph's first call is `higher("", "urgent")` (current starts as the empty
  string), so leaving out the empty check stops the run with `ValueError: '' is not in list`; the lesson now says
  this, and it is the second task's usual slip. The first task's slip (`operator.add()` with brackets) was tried:
  `TypeError: add expected 2 arguments, got 0`.
- `Annotated` is explained at first use; `input_schema` and `output_schema` checked in 1.2.24.
- The animation is now a still picture of the two real updates with and without reducers; a new sketchnote.

## 26 November: LangGraph chapter 1 rewritten: a still picture of the state after each node, slips tried

- Re-ran the solution in a lab machine (LangGraph 1.2.24): the same output, word for word.
- Tried the claims: an edge to a misspelled node stops `compile()` with `ValueError: Found edge ending at unknown
  node 'clasify'`; without the middle edge the graph compiles and runs but has no `reply` (the first task's usual
  slip); `stream_mode="values"` gives whole states, not node names (the second task's slip). `create_agent`'s graph
  was listed: `['__start__', 'model', 'tools', '__end__']`.
- `TypedDict` and `total=False` are explained at first use. Both tasks list their steps.
- The animation is now a still picture of the real run; a new sketchnote.

## 26 November: LangChain4j chapter 30 rewritten: the live app re-run word for word, the guardrail bug pictured

- Ran the capstone app in a lab machine and sent the lesson's five requests: every answer the same, word for word,
  and `/usage` again 4 calls, 1,968 tokens in, 145 out.
- Reproduced the guardrail bug with chapter 25's `QuestionLimit` put back: the 59-character bicycle question was
  refused, 24- and 22-character questions were answered. The gateway's log shows the refused question's embedding
  (17 tokens) was paid for and no chat call followed: retrieval runs before input guardrails. A new still picture
  compares the old and new guard on two 59-character questions.
- Both tasks list their steps and a slip: no splitter (chapter 23's slip) and no `.distinct()`, tried: the landslide
  question's sources came back as `["refunds.txt","monsoon.txt","refunds.txt"]`.
- `Result` methods (`content`, `sources`, `tokenUsage`, `toolExecutions`) checked in the jar; the price is labelled
  as gpt-4o-mini's. A new sketchnote.

## 26 November: LangChain4j chapter 29 rewritten: all seven calls pictured, both answers reproduced

- Re-ran both versions: without `supervisorContext`, "420 rupees" for two adults again, word for word; with it, "840
  rupees" again. The gateway's log shows exactly seven calls, as the lesson counted; the three planner calls are the
  biggest (434, 552, 667 tokens in). The animation is now a still picture of the seven calls with their tokens.
- The quiz's `LAST` claim was tried: the whole answer was `420`.
- Tried the fare agent without `.tools(...)`: it apologised that it has no fare tool, the text could not be parsed as
  an `int`, and the run stopped with `OutputParsingException`; this is the task's usual slip now. The supervisor
  task's slip is the missing context (the try step shows it).
- The planner's instruction sentence was found in the 1.24 jar (`PlannerAgent`); `SupervisorResponseStrategy`
  (`LAST`, `SUMMARY`, `SCORED`), `maxAgentsInvocations`, `contextGenerationStrategy`, `supervisorBuilder(Class)`,
  `@SupervisorAgent` and `a2aBuilder` checked. A new sketchnote.

## 26 November: LangChain4j chapter 28 rewritten: a still picture of real paths, a quiz answer corrected

- Re-ran the solution: the refund path was the same word for word; this time the Monsoon Mail reply passed review at
  once (9 calls, not 11), as the lesson's second lesson says can happen. The bad reply again scored 0.8 after one
  edit. A rate-limit stop (20 calls a minute) happened again during the probes.
- Corrected: the quick check said that with two true conditions "the second's reply replaces the first's". In five
  runs both desks ran every time, and the kept reply was sometimes the first's, sometimes the second's, in either
  order. The answer now says you pay for both and cannot count on which is kept.
- Tried: a scorer that can never pass stops after exactly 6 calls; a topic with no desk gives a `null` answer with no
  error (now the conditional task's usual slip). Read in the jar: without `.maxIterations(...)` the ceiling is
  `Integer.MAX_VALUE` (now the loop task's slip).
- The workflow builders and methods in the lesson (`parallelBuilder`, `executor`, `output`, `errorHandler`,
  `testExitAtLoopEnd`, `parallelMapperBuilder`, `humanInTheLoopBuilder`) were checked in the jar. The parallel
  example's timing ("about one second") became "about the time of the slower one".
- The animation is now a still picture of four real runs; a new sketchnote.

## 26 November: LangChain4j chapter 27 rewritten: a still picture of the scope, both slips and the quiz tried

- Re-ran the solution: the classifier said `REFUND` again; the replies were worded a little differently and the
  capital "REFUND team" leaked again, as the lesson says. The gateway's log gives the cost of each step (classifier
  56 and 63 tokens in, 2 and 3 out; writer 270 and 278 in); the lesson quotes it.
- The quiz's claim was tried: without `.outputKey("topic")` the run stops with `Missing argument: topic`. Putting the
  writer first gives the same error. Both are the tasks' usual slips now, with steps.
- `agentAction`, `invokeWithAgenticScope`, `readState`, `@SequenceAgent` and `UntypedAgent` checked in the agentic
  jar, which is still a beta module (`1.24.0-beta34`); the lesson says so.
- The animation is now a still picture of the scope after each step, with real token counts. A new sketchnote.

## 26 November: LangChain4j chapter 26 rewritten: the regression re-run four times, a false alarm found

- Re-ran the eval: 100%, and exactly the same counts and cost (6 calls, 1,418 in, 98 out, $0.000272).
- The regression did not reproduce as written. Removing only the "I don't know" sentence gave an honest answer
  (which still failed the check). The lesson's 1,238 tokens matched removing two rule sentences (we measured 1,244);
  with both removed, four runs all scored 5 of 6: two invented the lesson's exact "does not offer wi-fi services",
  two answered honestly in other words and failed the "contains" rule. The lesson now says what was removed, gives the
  real counts, and teaches that a miss can be a real mistake or new wording: read every MISSED line.
- A new still picture of the five eval runs.
- The listener contexts were checked in the 1.24 jar (`chatRequest`, `chatResponse`, `error`, `attributes`); the
  deep dive's AI Service events now list only the event classes that exist.
- Both tasks list their steps and a slip (counting in `onRequest`, which has no response; integer division making
  5 of 6 print as 0%). The price ratio is labelled as gpt-4o-mini's. A new sketchnote.

## 26 November: LangChain4j chapter 25 rewritten: a still picture of three real messages, every claim tried

- Re-ran the solution: the same three lines; the gateway's log shows two model calls (238 and 255 tokens in), so the
  refused message never reached the model. A new still picture shows each message through both guardrails.
- The guardrail-off claim was re-run four times: three answers copied the number, one said "I don't know"; with the
  guardrail on, every number was removed. The lesson now says "usually".
- Corrected: the short injection is 47 characters, not 48. We sent it: it passes the limit (the system message held
  this time; the lesson says that is not a guarantee).
- Checked in a probe: after `failure` the next guardrail still runs and the exception lists both messages; `fatal`
  stops at once; a message rewritten with `successWith` is what the next guardrail sees; `MAX_RETRIES_DEFAULT = 2`.
- The regex was tried on six strings (a booking number starting with 4 is left alone). Both tasks list their steps
  and a slip (`>=` instead of `>`; `matches()` instead of `find()`, tried: `false` on a real answer).
- History: "days later" became "that same week" for Willison naming prompt injection. The 7,500-token estimate and the
  price are labelled (about 4 characters per token; gpt-4o-mini's price). A new sketchnote.

## 26 November: LangChain4j chapter 24 rewritten: local model and routes re-run, the default route corrected

- Started the stopped Ollama container for this check only (Qwen 2.5 0.5B, 397 MB), joined it to a test machine's
  network, ran the chapter, then disconnected and stopped it again. The local model's sentence and the "Hi!" answer
  were the same word for word. The long complaint's answer differed (no temperature is set) and this time named
  "Indian Railways", a guess; the lesson says so.
- The gateway's log proved the router's choices (`max_tokens` 60 for "Hi!", 400 for the complaint); the lesson notes
  that `Setu.java` prints the route from its own test. A new still picture shows both routes with real token counts.
- Corrected: the lesson said the default route is used "whenever the router cannot decide". In 1.24 it is used when
  the router returns `ChatModelRoutingResult.defaultRoute()`; an unknown route name is an error. Tried and quoted:
  `The router selected the unknown route 'Complex'. Available routes: [simple, complex]`.
- Corrected: the deep dive named `TypeSafeDecisionModel`, which is not in 1.24; it now describes
  `DecisionModelChatModelRouter`'s `minProbability` and `FallbackStrategy` (both checked in the jar).
- Both tasks list their steps and a tried slip (an Ollama `/v1` address gives `404 page not found`; a mis-cased
  route name). `@Experimental` on `RoutingChatModel` checked. A new sketchnote.

## 26 November: LangChain4j chapter 23 rewritten: a still picture of one real RAG run, both slips tried

- Re-ran the solution in a lab machine: the same three answers, word for word; the guitar request was 107 tokens
  again. New measured facts in the lesson: the five rule files (1,772 characters) became 12 pieces, some only a
  heading; indexing took one embedding call of 412 tokens; the landslide question had four pieces over 0.7 and sent
  three (253 tokens); the wifi question's "Monsoon travel" heading scored 0.702, just over the line.
- The splitter chain was checked in the 1.24 jar: paragraphs, then lines, then sentences, then words (the lesson
  left out lines).
- Both tasks list their steps and a tried slip: no splitter (whole files; the guitar question found nothing and lost
  the 1.5-metre rule) and no content retriever (the landslide question got "I don't have information on refund
  policies").
- History: "when chat models arrived in 2023" became "after ChatGPT arrived (November 2022)".
- `file_name` and `absolute_directory_path`, the static `EmbeddingStoreIngestor.ingest(...)` and `Result.sources()`
  were checked in the jars.
- The animation is now a still picture with the run's real numbers; a new sketchnote.

## 26 November: LangChain4j chapter 22 rewritten: a still chart of every card's real score, both slips tried

- Re-ran the solution in a lab machine: the same four answers and every score the same to three decimals. The
  animation is now a still bar chart of all six cards' scores for the bicycle and France questions, with the 0.7
  line.
- Checked `RelevanceScore.fromCosineSimilarity` in the 1.24 jar: cosine 0 gives 0.5, cosine 0.424 gives 0.712, as
  the lesson says. `metadataKey(...)` and `add(...)` returning an id exist.
- Both tasks list their steps and a tried slip: no metadata (search still works, every title is `null`), and
  `minScore(0.5)` (two cards for every question, two for France).
- "30+ implementations" (not checked) became "many"; the deep dive no longer says LangChain4j's pgvector store uses
  HNSW (pgvector offers HNSW and IVFFlat). The 1,536 numbers and the price are labelled as this model's.
- A new sketchnote.

## 26 November: LangChain4j chapter 21 rewritten: the real wire traffic, a quiz answer corrected, every slip tried

- The "Guess first" quiz said a stray `System.out.println` in the server breaks the connection. We tried it: LangChain4j
  1.24's client skipped the line and the run worked. The quiz now says so, and that the MCP specification ("MUST NOT
  write anything to its stdout that is not a valid MCP message") and LangChain4j's server guide still forbid it.
- New step "What travels between them": the real JSON-RPC lines of one run, captured with `tee` on both streams,
  and a new still picture of them. It explains the failed `server/discover` request (the client tries protocol
  2026-07-28 first, then falls back to `initialize` with 2025-11-25), ids and the tool list.
- stdin, stdout, stdio and JSON-RPC are explained at first use.
- The classpath timeout reproduced word for word; running the server command by hand shows `ClassNotFoundException`
  (inside `exec:java`, `java.class.path` is Maven's `plexus-classworlds` jar). A missing `join()` and a typo in the
  class name give the same timeout; both are now the tasks' usual slips.
- Compiling without `-parameters` was tried: the client sees `arg0` and the tool gets `null`. Spring Boot's parent
  does turn it on (checked in the class file).
- The deep dive's list of Java server projects now matches LangChain4j's server guide (Tachyon added).
- A new sketchnote.

## 26 November: LangChain4j chapter 20 rewritten: a still fourteen-against-two picture, both slips tried

- Re-ran both versions in a lab machine: all fourteen tools gave the wrong answer again ("There are no notices
  related to any planned work"), 1,222 tokens in, after `search_files` on file names; two tools gave the right answer
  again (40 minutes late on 29 and 30 November), 305 tokens in, then 382 and 655. The lesson now says so.
- The animation is now a still picture of the two runs, from the gateway's log.
- Both tasks list the usual slip, each tried: no folder for the server (it starts and lists its tools, but every read
  is refused: "I'm unable to access the notices directly"), and a misspelled tool name in `filterToolNames` (no
  error; Setu lists the three notices but cannot read them).
- A new sketchnote.

## 26 November: LangChain4j chapter 19 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips (`nextOrSame` instead of `next`; a fresh `new RailTools()` that ignores the check's
  fixed clock).
- The tool-call animation is now a still picture of the real exchange (194 tokens, two tool requests, Java's results,
  263 tokens, the answer).
- Checked in a lab machine: the same answers and the same token counts as the lesson; the Mumbai question took one call
  and no tool. Checked in the lab's 1.24: `ReturnBehavior`, `@ToolMemoryId`, `toolExecutionErrorHandler(...)`. A new
  sketchnote.

## 26 November: LangChain4j chapter 18 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips, both tried: `@AiService` missing (the startup error is now quoted)
  and `@RequestBody` missing (a 500 error, "The value of parameter 'passenger' annotated with @MemoryId ... must not be
  null"; the first draft of this slip said Setu would get a `null` question, which was wrong).
- Checked in a lab machine: the three requests gave the same answers word for word. A new sketchnote.

## 26 November: LangChain4j chapter 17 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips, both checked: a new memory per call; one `.chatMemory(...)` with `@MemoryId` in the
  interface (tried: it builds and runs with no error, and every passenger shares one history).
- The memory animation is now a still picture of a real `MessageWindowChatMemory(10)`.
- Corrected: the system message counts as one of the N. With a system message and 6 questions and answers, 13 messages
  go into 10 and the oldest three are evicted (not two), so the kept history starts with an answer whose question is
  gone; the quiz and the concept now say so.
- Checked in a lab machine: Meera, Ravi and Asha gave the same answers word for word. A new sketchnote.

## 26 November: LangChain4j chapter 16 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips (completing the future in `onPartialResponse`; no `start()`).
- The streaming animation is now a still timeline from the measured run (first piece 905 ms, all 2,103 ms).
- Checked in a lab machine, twice: 55 pieces, first after 1,325 and 1,160 ms, all after 2,188 and 1,964 ms (now in the
  lesson). Checked in the lab's 1.24: `LambdaStreamingResponseHandler` and `StreamingHandle.cancel()` exist. A new
  sketchnote.

## 26 November: LangChain4j chapter 15 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips (keeping `String` and parsing yourself; returning `String` instead of the enum). A
  slip I first wrote was tested and dropped: `{{message}}` instead of `{{it}}` works in this project, which is compiled
  with parameter names; the lesson now says so.
- A new still picture of the real extraction, with the wrong date marked.
- Checked in a lab machine, twice: exactly the lesson's output, the wrong date (2026-11-26, a Thursday, for "this
  coming Saturday") included; the gateway's log shows the enum schema, `"strict": true` and `{"value":"TIMETABLE"}`.
  A new sketchnote.

## 26 November: LangChain4j chapter 14 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips (returning the `Prompt` object; a `@V` name that does not match its blank).
- Checked in a lab machine: the template run again (English and Marathi, new wording for both stations; the distances
  changed between runs, which the lesson now points out). Tried on the real `PromptTemplate`: a missing value fails with
  "Value for the variable 'question' is missing", a typed blank stays literal, and a missing `@V` gives the error now
  quoted in full. A new sketchnote.

## 26 November: LangChain4j chapter 13 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips (`new Assistant()`; importing the message class instead of the annotation).
- The AI Service animation is now a still picture of the real call: the proxy (`jdk.proxy3.$Proxy28`), the resource
  file, the messages, the answer.
- Checked in a lab machine: the same two lines, the proxy's name included; the gateway's log shows the system message
  exactly as the resource file holds it, final line break included. A new sketchnote.

## 26 November: LangChain4j chapter 12 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (`totalTokenCount()` for one side; integer division). The code line
  uses the real record's accessors.
- Corrected: this chapter's system message is 24 tokens (counted with o200k_base), not "about 40"; the 10,000-token
  rules book makes a question about 25 times dearer (the input part 56 times), not "fifty-fold". The arithmetic is now
  shown.
- Checked in a lab machine: the greeting was 37 in and 9 out again; the long question 48 in and 81 out. A new
  sketchnote.

## 26 November: LangChain4j chapter 11 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips ("do not guess" with nowhere to send the passenger; facts in the
  user message).
- A new still picture: each question's real answer without and with the timetable, against `timetable.txt`.
- Checked in a lab machine at temperature 0: word for word the same wrong "6:00 AM" and "Yes ... on Tuesdays" as
  when the lesson was written; the lesson now says a hallucination at temperature 0 is repeatable (so a test can catch
  it). The two court cases (New York 2023, Air Canada 2024) were checked. A new sketchnote.

## 26 November: LangChain4j chapter 10 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (`.temperature(0)` with an `int` does not compile; returning only the
  text loses the finish reason).
- Checked in a lab machine: at temperature 0 the slogan was word for word the one in the lesson, days later; three new
  slogans at 1.5; the 20-token answer was cut with `LENGTH`. The gateway's log shows what LangChain4j sent
  (`"temperature": 0.0`, `"max_tokens": 20`). A new sketchnote.

## 26 November: LangChain4j chapter 9 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (the real model name instead of the alias; returning the message
  object instead of its text).
- Checked in a lab machine: the same two introductions. Checked in the lab's LangChain4j 1.24: `chat(String)`,
  `chat(ChatMessage...)`, `chat(ChatRequest)` and `chatAsync` exist; the unverified "experimental" label was removed.
  A new sketchnote.

## 26 November: LangChain4j chapter 8 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (a base URL that already ends in `/chat/completions`;
  `.content().get()`).
- Checked in a lab machine: two more runs named no trains and both sent the passenger to "our website"; the lesson
  now says the invention comes and goes, which makes it easy to miss in a quick test. A new sketchnote (redrawn twice:
  the image model kept turning "the same HTTP POST" into a label).

## 26 November: LangChain4j chapter 7 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips, both tried: the key without `Bearer ` (401, "Invalid lab key");
  `path(0)` left out (an empty string, no error).
- The HTTP-call animation is now a still picture of the real call, from the program and the gateway's log.
- Checked in a lab machine: the real call (62 tokens in, 55 out, an answer just as vague); the HTTP/2 surprise
  reproduced exactly by putting `HttpClient.newHttpClient()` back; `gpt-99` gives a 400 with the message now quoted.
  A new sketchnote.

## 26 November: LangChain4j chapter 6 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips (multiplying by the temperature; `sqrt` of the number of keys instead of the vector
  length).
- Both animations are now still pictures: the real attention weights of "it" (0.46, 0.36, 0.18), and the six steps of
  an answer with the course's real numbers (9 tokens, about 200,000 scores, 0.73 at temperature 1); the picture says a
  generating model looks at the tokens before each token (causal masking), not "every other token".
- Checked: the softmax worked examples by hand (0.665, 0.245, 0.090; 0.867, 0.117, 0.016) and the solution's output in
  a lab machine (exactly the lesson's). A new sketchnote.

## 26 November: LangChain4j chapter 5 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (the dot product alone; comparing with the answers instead of the
  FAQ questions). The steps follow the real code (`ENTRIES` is a `Map`).
- The embedding-space animation is now a still bar chart of the real cosine scores (0.862, 0.763, 0.612, 0.564).
- Checked in a lab machine: the solution's output is exactly the lesson's; "Is there a canteen on board?" returned the
  pantry-car answer and "What is the capital of France?" the luggage answer, as the quiz says. A new sketchnote.

## 26 November: LangChain4j chapter 4 rewritten (easy, a little detailed, checked)

- All tasks list their steps or the usual slips (`text.length()`; skipping a message that does not fit; returning
  newest first).
- The context-window animation is now a still picture of the real chat, counted with o200k_base: 9, then 25 (34), and
  14 would make 48, over the budget of 40.
- Checked: every token split and id in the lesson, re-run with o200k_base (identical); the solution's output is exactly
  the lesson's. A new sketchnote.

## 26 November: LangChain4j chapter 3 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (a `HashMap`; `>=` on a tie, which makes "running" predict
  "twenty").
- A new still picture: the generated sentence step by step, with the count that chose each word (counted from the
  eight real announcements: "ghat" 3 of 7 after "the", "lonavala" 3 of 6 after "to", and so on).
- Checked in a lab machine: the solution's output is exactly the lesson's; the bigram table was recounted from the
  announcements. The history (Markov 1913, Shannon 1948, the 1954 IBM demonstration) was checked. A new sketchnote.

## 26 November: LangChain4j chapter 2 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (`>= 0`; forgetting the bias update, which makes some mornings
  impossible to get right).
- The neuron animation is now a still picture with the trained weights on one real morning.
- Checked in a lab machine: the solution's output is exactly the lesson's; the XOR experiment was run with the
  chapter's real `train` and gave the same four lines. Added: the weights after 10 epochs equal those after 1,000
  ([0.0, -0.1], bias 0.1), which shows why more training cannot help. A new sketchnote (one draft redrawn for a
  half-true line, one for a wrong bracket).

## 26 November: LangChain4j chapter 1 rewritten (easy, a little detailed, checked)

- Both tasks list the usual slips (checking before lower-casing; the constant's name in quotes; `<=` on a tie).
- The circles animation is now a still picture, with Setu's own example of each field.
- Checked in a lab machine: the solution's output is exactly the lesson's. Added what the numbers hide: 18 minutes also
  makes just 1 mistake, so 12 wins only by the tie rule, a choice a person made. The history (Turing 1950, Dartmouth
  1956, Samuel 1959, AlexNet 2012, the transformer 2017) was checked. A new sketchnote.

## 26 November: Spring AI chapter 20 rewritten; a real guard bug fixed; the Spring AI lab is done (20 of 20)

- Found and fixed a real bug in the assembled Atlas: the privacy guard had order 0, but the session advisors run at
  about minus two billion, so they saved "my phone number is ..." in the visitor's session before the guard refused
  it, and since `SafeGuardAdvisor` searches the whole prompt, every later question from that visitor was refused
  too (another visitor was fine). The guard now has `Ordered.HIGHEST_PRECEDENCE` in the solution (and the starter
  imports `Ordered`); re-tested: the number is refused, never stored (checked in the gateway's log), and the next
  question is answered. The lesson teaches it ("Test guards with a second message"); chapter 17's sentence that
  order 0 runs "before the session" was corrected.
- Both tasks list their steps and the usual slips (the session list inside the same `defaultAdvisors`).
- The animation is now a still picture of one real message through every piece.
- Checked in a lab machine: the same Moon, Saturday and shows answers with the same sources and seats. The follow-up
  "And when did it land there?" was answered this time (the lesson's run refused it); the lesson now says the pull
  between memory and retrieval goes either way. `CompressionQueryTransformer` and `RetrievalAugmentationAdvisor` exist
  in the lab's Spring AI; an unverified class name became the JDBC starter of chapter 6. A new sketchnote.

## 26 November: Spring AI chapter 19 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (asking for the desk and the answer in one call; a review loop with
  no count). The label task's steps now start the `drafts` counter, which the starter does not have.
- The workflows animation is now a still picture of both real workflows.
- Checked in a lab machine: the same three desks (the booking link comes from the BOOKING desk's own prompt), and the
  pendulum answer again explained an ordinary swing; the label loop again ran 3 drafts without approval, and the last
  review again said "more than 40 words" for a label of about 30: the lesson's lesson, reproduced. A new sketchnote.

## 26 November: Spring AI chapter 18 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (integer division before the price; `management.endpoint`
  singular, which leaves `/actuator/metrics` at 404).
- The cost-meter animation is now a still picture of the real meter and metrics, with the arithmetic shown.
- Checked in a lab machine: 95, 96 and 105 tokens in again; the metric gave input 296, output 131, total 427, and 854
  untagged, which confirms the lesson's "counted twice"; the same four metric names. The black-hole answer this time
  refused the detail but gave one sentence anyway. The tool-description cost now comes from chapter 7's real request
  (4 tools, about 170 tokens). An unverified detail about `getUsage()` and cached tokens became "the provider's
  usage data". A new sketchnote.

## 26 November: Spring AI chapter 17 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (calling the chain after building the refusal; a word list that is
  too broad).
- The guardrails animation is now a still picture of three real questions with the tokens the gateway counted.
- Checked in a lab machine: the three attacks were refused again (this time the pirate attempt still got a proper Moon
  answer); the gateway's token counter proved the two guards cost nothing (2,286 before and after) and that "my number
  is" reached the model (132 tokens); `SafeGuardAdvisor` ignores case (tried with capitals); `GuardrailRefusal`,
  `GuardrailRefusalException` and `OpenAiModerationModel` exist in the lab's Spring AI. A new sketchnote.

## 26 November: Spring AI chapter 16 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (comparing with the first result only; the judge on Atlas's own
  builder).
- The evaluation animation is now a still picture of both measurements with the real numbers.
- Checked in a lab machine (with the corrected pendulum card): retrieval gave exactly 10 of 15 and the same five
  misses; the judge's prompt in the gateway's log is word for word the lesson's; `RelevancyEvaluator.Builder` has
  `promptTemplate`. Found and taught: on the re-run the T-rex answer came out vaguer and the judge said false, where
  the lesson's run said true; the lesson now shows both, which is its own point about reading rates, not single
  verdicts. A new sketchnote.

## 26 November: Spring AI chapter 15 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (sending the unshrunk upload; no "answer none").
- The vision animation is now a still picture of the real pendulum photo with its token counts.
- Checked in a lab machine with the four real photos: the same answers, and exactly 8,595 tokens per `/look` and 8,815
  per `/identify`. The tile cost is now explained with OpenAI's numbers for gpt-4o-mini (2,833 + 5,667 per tile:
  25,501 for 4 tiles, 8,500 for one, plus the question), which match the measured 25,596 and 8,595. The skull's clue
  came out as "Fossil of a dinosaur" this time; the lesson now says a vague field gets a different answer each run.
  A new sketchnote.

## 26 November: Spring AI chapter 14 rewritten (easy, a little detailed, checked); the pendulum card corrected

- Both tasks list their steps and the usual slips (no threshold; no `distinct()`).
- The RAG animation is now a still picture of the real ticket question, read in the gateway's log (one chunk passed
  the threshold, 0.407).
- Checked in a lab machine: the augmented user message is word for word the lesson's, now read through the real
  model; the ticket, Moon and T-rex answers gave the same facts and sources. Found and fixed: the pendulum card said
  a full turn in Pune takes "about 76 hours"; a sidereal day over sin(18.5 degrees) is 75.4, so the card now says
  about 75 hours in all ten copies (starter and solution, chapters 12, 13, 14, 16 and 20), and the lesson shows the
  new real answer. Taught: the re-run said Vikram landed "on" the south pole where the card says "near"; read
  answers against their sources. The other card facts (Chandrayaan-3, Mangalyaan, Rajasaurus, Foucault 1851) were
  checked and are right. A new sketchnote.

## 26 November: Spring AI chapter 13 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (a config without the file; storing the documents instead of the
  chunks).
- The ETL animation is now a still picture of the real pipeline counts and the ticket search.
- Checked in a lab machine: the same 12 cards, 14 documents and 23 chunks, and scores within 0.003 of the lesson's
  (the ticket chunk 0.407, first). Corrected: "before the headings, the best ticket chunk scored 0.22" now says what was
  measured (the whole card, 0.219, in chapter 12). Added what learners will see in the real text: the reader joins the
  gallery line and the first paragraph without a space. A new sketchnote.

## 26 November: Spring AI chapter 12 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (adding cards one at a time; no threshold).
- Fixed a real lesson bug: the task said to wait for "Loaded 12 exhibit cards...", but that line was only in the
  solution, so a learner would never see it; printing it is now step 2 of the task.
- The vector-store animation is now a still picture of the real start-up and one real search.
- Checked in a lab machine: the same four searches with exactly the same scores (embeddings are deterministic). Measured
  without the threshold: good matches 0.54 and 0.64, unrelated cards 0.02 to 0.29 (the lesson said 0.1 to 0.3), the
  ticket card only 0.219. Counted in the backend's log: twelve embedding requests for twelve cards, about 0.4 s
  apart, which confirms "one request each". A new sketchnote.

## 26 November: Spring AI chapter 11 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (returning the dot product alone; one request per exhibit).
- The embeddings animation is now a still picture of real scores: one question against the six exhibits.
- Checked through the gateway: the `/embed` example's numbers and 1,536 dimensions; the four questions found the same
  four exhibits. Corrected: "a good match 0.5 to 0.7, unrelated 0.1 to 0.3" was too high for this model; measured,
  the right exhibit scored 0.37 to 0.55 and the others 0.02 to 0.37 (the dinosaur question was a narrow win, 0.367
  against 0.323). The same text embedded twice gave cosine 1.0. The cost of embedding the cards is now worked out
  from their real size (1,152 words). A new sketchnote.

## 26 November: Spring AI chapter 10 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips, both tried: a misspelled protocol value (`STREAMING`) starts the
  app with no error but no MCP server (`/mcp` gives 404); a provider method without `@Bean` gives `{"tools":[]}`.
- The MCP animation is now a still picture of the real session: four messages and Atlas's answers.
- Checked in a lab machine: initialize, the 202 for `notifications/initialized`, the same four tools and Saturday's
  seats, word for word; added the real "Session ID missing" error for a call without the header. A new sketchnote.

## 26 November: Spring AI chapter 9 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (counting before `chain.nextCall`; replacing the system message).
- The advisor-chain animation is now a still picture of the real Marathi call as boxes inside boxes (104 in, 50 out,
  154 counted).
- Checked in a lab machine: three languages again, the meter `{"calls":3,"tokens":463}` (matching the gateway's
  log), and "Answer in Marathi." as the system message's last line. The quiz's claim was tried: an advisor that
  returns `null` fails `/ask` with a `NullPointerException`, and no model call happens. `ChatClientMessageAggregator`
  exists in the lab's Spring AI. Corrected: `SimpleLoggerAdvisor` is not used in chapter 19 (now explained in place);
  the picture no longer claims which of two equal-order advisors is outside. A new sketchnote.

## 26 November: Spring AI chapter 8 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (`requiresConfirmation` on `@ToolParam`; a different context key).
- Both animations are now still pictures from real runs: the booking proposed, paused, confirmed and run; and the
  "for my friend Sam" request, with the model's arguments, the app's tool context and the tool's real result.
- Checked in a lab machine: the pending call and the yes, the improved deny message, 7 seats refused without a tool
  call. Found and taught: asked as Ria to book "for my friend Sam", the booking was Ria's (the tool context worked)
  but the model's sentence said "for your friend Sam"; a real app shows the booking from the tool's result. The
  thrown-error path is now a real run ("Only 5 seats are free for the 16:00 show", and Atlas offered 5); the made-up
  example ("Only 4 seats ... 11:00") is gone, and the lesson says the service starts each show at 20 seats. Checked in
  the lab's Spring AI: `ToolCallConfirmationPolicy`, `spring.ai.tools.confirmation.tools`, and `spring.ai.tools.limits`.
  An unverified "refuses to resume" was removed; agents are chapter 19 (not 20). A new sketchnote.

## 26 November: Spring AI chapter 7 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (comparing a date with "Monday"; tools never offered with
  `.tools(...)`; passing the `String` to `showsOn`).
- The tool-calling animation is now a still picture of the real "this Saturday" conversation from the gateway's log.
- Checked in a lab machine on 26 November: "next Monday" went through `nextDay` and `openingHours` to "closed";
  "this Saturday" through `nextDay` (2026-11-28) and `planetariumShows` to 4, 0 and 11 seats; three model calls per
  question. The tool description is now marked as shortened (the real one also has `$schema`,
  `additionalProperties` and `strict`). Corrected: chapter 8 covers confirmation and the tool context (not "limits and
  errors"); the Tool Search Tool is in the Spring AI 2 reference, not in this lab's image. A new sketchnote.

## 26 November: Spring AI chapter 6 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (no session id, tried: "No session ID found in advisor context";
  the id in quotes; the compaction numbers swapped).
- The memory animation is now a still picture of the real tenth request, read in the gateway's log: the system
  message, turns 6 to 9 and question 10, exactly as the quiz says.
- Checked in a lab machine: Ria, Sam and the delete gave the same results. Checked in the lab's Spring AI: the
  60-day default expiry, `asyncCompaction`, `lastTurns`, `tokenBudget`, `TokenCountTrigger`, and that
  `MessageChatMemoryAdvisor` is deprecated. Corrected: the JDBC repository's databases now follow the Spring AI 2.1
  reference (PostgreSQL, MySQL, MariaDB, H2; SQL Server removed); an unverified docs quote ("for tests and demos")
  became plain words; cross-references: logging is chapter 18 (not 19), retrieval chapter 14 (not 10). A new
  sketchnote.

## 25 November: Spring AI chapter 5 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (`.content()` with a `String` return; `.entity(List.class)`).
- The structured-output animation is now a still picture of the real tour request and answer.
- Checked in a lab machine: the instructions Spring AI adds were read in the gateway's log and match the lesson word
  for word; a new tour (5 stops adding up to 60, all invented). Found and taught: the bare `List<String>` version
  failed 1 time of 3 on the re-run (worse than always failing); Spring AI's converter strips ```json fences, but a
  sentence before the JSON fails (`StreamReadException`), tested on the converter directly. Checked that
  `useProviderStructuredOutput()` and `validateSchema()` exist in the lab's Spring AI, and that the retry limit
  (`maxRepeatAttempts`) is 3; two unverified details (usage of all attempts, a quiet fallback) were removed.
  Cross-references fixed: real data in chapters 11 to 14 (not 8 to 10), retrieval chapter 14 (not 10). A new
  sketchnote.

## 25 November: Spring AI chapter 4 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (`.call()` wrapped in `Flux.just`; events with no name; a `done`
  built inside `map`).
- The streaming animation is now a still timeline from one measured run (first byte 0.96 s, all 1.94 s).
- Checked in a lab machine: three more timings (first byte 0.96 to 1.5 s, all 1.9 to 3.2 s). Corrected: the event
  stream's format in Spring Boot 4 is `data: The` (a space after the colon, so a token's own space shows as two),
  and both printed streams are now real output; the vague "studies of web pages" became Nielsen's one-second and
  ten-second rule of thumb (1993); usage in streams is now said exactly (the LabBox gateway always asks for it, as
  its code shows). A new sketchnote.

## 25 November: Spring AI chapter 3 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (only one of the two options; keeping `.content()`).
- The temperature animation is now a still picture with real numbers: the model's own probabilities for the first
  piece of a robot's name (Muse 77%, Art 22.1%, Museum 0.3%, from the gateway with `logprobs`) and the real runs.
  The invented "blue 70%, clear 10%" example is gone.
- Checked through the gateway: temperature 0 gave MuseBot three times, though one sentence was worded differently
  (so 0 is not perfectly repeatable); 1.5 gave three names; the 12-token cap gave the same cut and `length`; the
  costed answer was 96 tokens in again (79 the system prompt's text, 6 the question, the rest message format, now
  said exactly instead of "about 85"). Cross-references fixed: caching and the cost meter are chapter 18 (not 13),
  retrieved documents chapter 14 (not 10). Price ratios now "often ten times or more". A new sketchnote.

## 25 November: Spring AI chapter 2 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (rules in `.user(...)`; `defaultSystem` on the built client; a
  placeholder name that does not match).
- The roles animation is now a still picture of one real request's three messages.
- Checked in a lab machine through the gateway, with the improved prompt and with the first draft rebuilt: the
  improved prompt gave the same three kinds of answer. Corrected: the first draft refused Saturn "every time" when the
  course was written, but 2 times of 3 on the re-run (and the answer it gave invented "our space exhibit"); the adult
  refusal also came 2 times of 3. The lesson now says an unclear rule fails some of the time. The missing-placeholder
  error is now quoted from a real run. Cross-references fixed: safety is chapter 17 (not 12), automated tests chapter
  16 (not 11). The cost note now uses the real prompt: 79 tokens, about $1.19 per 100,000 requests. A new sketchnote.

## 25 November: Spring AI chapter 1 rewritten (easy, a little detailed, checked); notes pages become sketchnotes

- Notes pages are now tall sketchnotes (owner, 25 November night): title, a definition box, a flow of boxes and a
  highlighted list, from a "sketch" job in `tools/authoring/notes.py`. Read mode keeps notes pages at full height.
- Both tasks list their steps and the usual slips (`.user("q")` in quotes; the real model name, tried: the gateway
  refuses `gpt-4o-mini` too).
- The request animation is now a still picture of one real question with the gateway's numbers.
- Checked in a lab machine through the gateway: "planetarium" is 2 tokens (planet + arium); the black hole answer
  was 449 tokens in 6.7 seconds (about 67 a second, $0.000271); the cost table now uses those numbers and shows its
  arithmetic. Corrected: the error's alias list (no `lab-code` now), embeddings are chapter 11 (not 8), cost is
  chapter 18 (not 13), the LabBox tutor no longer runs on an open model, and "ten to a hundred times" became "often
  ten times or more". Added: the gateway caps answers at 1,024 tokens (`max_tokens` in its log).

## 25 November: LangChain chapter 27 rewritten; the LangChain lab is done (27 of 27)

- Store, namespace, key and FastAPI are explained where they first appear; both tasks list their steps and the usual
  slips, tried on the store and the agent: a string namespace is read letter by letter, a plain-text value raises
  `ValueError`, one fixed key overwrites, and a missing `context=` fails with `AttributeError` before any model call.
- A new still picture: one member, two threads, one store, from the real run.
- Checked through the lab gateway: `try.sh` gave the same six results, the Monday and Friday threads the same
  Rs 1,50,000 from the saved fact (`remember` on Monday, only `search_rules` on Friday), and the Aadhaar message was
  saved masked and kept out of the store. Corrected: the history table no longer says chapter 24 covers prompt
  injection (no chapter does). A new notes page.

## 25 November: LangChain chapter 26 rewritten (easy, a little detailed, checked)

- Evals, golden set, pass rate and judge are explained where they first appear, with a table of unit tests against
  evals; both tasks list their steps and the usual slips (lower-casing only the answer; a count instead of a share;
  `invoke` without `with_structured_output`).
- Checked through the lab gateway, three times: 67% every run, the same two failures (80 crates, the joining fee) and
  the same verdicts from the judge. One run is 16 chat calls and 6 embedding calls (from the backend's log), about
  $0.001; the cost of 200 questions is now worked out (about $0.04). Found and taught: the lab allows 20 model calls a
  minute, so a second run straight after the first stops with a 429; wait a minute. The LLM-as-a-judge study is now
  stated with its numbers (over 80% agreement, as often as two humans) and its three biases; SUnit is "published in
  1994". A new notes page.

## 25 November: LangChain chapter 25 rewritten (easy, a little detailed, checked)

- Human in the loop, the checkpointer, `interrupt_on` and `__interrupt__` are explained where they first appear; both
  tasks list their steps and the usual slips, all tried: a misspelled tool name (no pause, and the booking was made
  without the manager), `resume=decision` without the wrapper (`KeyError: 'decisions'`), a different thread id.
- The booking animation is now a still picture of Ravi's real booking (80 asked, paused, edited to 50, B-101).
- Checked through the lab gateway: the same three pauses and bookings, and the same invented "try another crop". The
  lesson now quotes what the model really receives after an edit and a reject (from LangChain's source and the run),
  and the suggested fix was tried: a reject message that says what to do gave that answer 3 times of 3, with nothing
  added. Added the fourth decision (`respond`) and `interrupt_mode`. Corrected the vault photo: the lock was in use
  from 1856 to 1885 (not "an 1883 bank"), and the two-person rule is now said of vaults in general. A new notes page.

## 25 November: LangChain chapter 24 rewritten (easy, a little detailed, checked)

- PII, the regular expression (piece by piece), state and the Verhoeff check digit are explained where they first
  appear; both tasks list their steps and the usual slips (`search` finds only the first number; `len()` of a message
  object; leaving out `jump_to`, tried: the model was called anyway and the member got two answers).
- A new still picture: the chapter's two real messages through both guards, with the gateway's token counts.
- Checked in the lab: all four strategies give the table's outputs; the gateway's request held only `****1176`; no
  request at all for the 717-character message. Corrected: the length guard runs first because `before_agent` hooks
  run before `before_model` hooks (`PIIMiddleware` is one), not because of its place in the list. The history now
  says the Aadhaar Act "set rules" (and the 2018 Supreme Court limit), adds UIDAI's masked Aadhaar, and drops "land
  records". The example number fails the Verhoeff check, so it cannot be anyone's. A new notes page.

## 25 November: LangChain chapter 23 rewritten (easy, a little detailed, checked)

- Decorator, `ModelRequest` and `ToolCallRequest` are explained where they first appear; both tasks list their steps and
  the usual slips (a lost space between the two prompt sentences; `request.tool_call.name` on a dict).
- A new still picture: `audit_tools` around one real tool call (25 x 8 x 2 = 400).
- Checked through the lab gateway: Marathi for Ravi, English for Asha, 400 both times, the same two audit lines. Found
  and taught: a wrapper that returns nothing stops the run with `NotImplementedError: Unsupported message type`; to
  block a call, return a `ToolMessage` (tried: the model told the member bookings are closed). The order of hooks was
  checked with two middleware (before in list order, after in reverse, wraps nested). The history now says Kiczales
  "described" cross-cutting needs (the name came later). A new notes page.

## 25 November: LangChain chapter 22 rewritten (easy, a little detailed, checked)

- Middleware and hooks are explained where they first appear; both tasks list their steps and the usual slips
  (sending every exception's text to the model; passing `on_tool_error()` with brackets).
- The middleware animation is now a still picture of one run's hooks, with what this chapter's middleware does at each.
- Checked through the lab gateway: the six-turn conversation kept 2, 4, 8, 8, 8 and 6 messages, and the thread starts
  with a summary message. Corrected: "grows to 8 and then stays there" became "stays at 8 or below" (older messages
  are replaced by one summary plus the newest 4). The tool-error trace now names the real question and was reproduced
  (1850, then garlic's error as a message). "The docs put it plainly" became the lab's checked behaviour (without the
  middleware, a tool exception stops the run, as chapter 11 showed). A new notes page.

## 25 November: LangChain chapter 21 rewritten (easy, a little detailed, checked)

- Protocol and JSON-RPC are explained where they first appear; both tasks list their steps and the usual slips
  (checked: FastMCP 4.2.5 accepts both `@mcp.tool` and `@mcp.tool()`).
- The MCP animation is now a still picture of the real run, across two processes.
- Checked through the lab gateway: the beta warning, the two tools, 4,600 and 120 again. Added what learners really
  see: FastMCP's banner and its "Starting MCP server" line, on standard error, which ties to the quiz on printing to
  standard output. Corrected: "supported by most AI apps within months" became "OpenAI, Google, Microsoft and many
  frameworks". A new notes page.

## 25 November: LangChain chapter 20 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (changing a chunk in place spoils the comparison).
- Checked through the lab gateway: every line of the output again, both query rewrites included (the confident
  "costs of joining the cooperative" and the right "cost to store onions"). Added the honest limit of eight questions:
  one question moves a hit rate by 12.5 points, and 88% is 7 of 8. A new notes page.

## 25 November: LangChain chapter 19 rewritten (easy, a little detailed, checked)

- RAG is explained where it first appears; both tasks list their steps and the usual slips.
- The RAG animation is now a still picture of the storage question with the real query and scores.
- Checked through the lab gateway: the storage answer is wrong the same way again ("50 need to be booked at the
  counter"), so the half-rule cause is steady; the run showed the real query and chunks. A new real mistake found and
  added: the spraying answer said "wait until the following Monday", but ten days after a Monday is the Thursday of the
  week after next (date arithmetic). "The most widely used pattern" became "one of". A new notes page.

## 25 November: LangChain chapter 18 rewritten (easy, a little detailed, checked)

- Vector store is explained where it first appears; both tasks list their steps and the usual slips.
- Checked through the lab gateway: every score word for word, 1,536-number vectors, and 9 embedding calls for one run
  (one batch for the chunks, eight for the questions). Corrected: "real matches score about 0.4 to 0.7" became the
  measured range (0.298 to 0.609, labelled as this model and rule book); "a store always returns k results" now says
  "its k nearest (if it holds that many)". A new notes page.

## 25 November: LangChain chapter 17 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (the whole path as the source; split_text losing the metadata).
- Checked in a lab machine: the output word for word, including the heading chunk and the rule cut at "Bookings of
  more than 50"; 2,000 characters really gives one chunk per file (5), now in the quiz. Corrected: Dense Passage
  Retrieval's gain is now the paper's own figure (9 to 19 points more often than BM25 among the top 20), not "far
  better"; "langchain-community is being retired" (not confirmed) became "many loaders live in langchain-community
  (0.4.2 in the lab) or in separate packages". A new notes page.

## 25 November: LangChain chapter 16 rewritten (easy, a little detailed, checked)

- Both tasks list their steps and the usual slips (calling on_line only at the end; no node filter).
- Checked through the lab gateway twice: the same steps every time, tools asked for after 2.0 and 1.5 s and answers at
  3.6 and 3.1 s (the lesson's run: 2.35 and 3.95), now given as a range. Corrected: Myers (1985) found that people
  prefer progress indicators (the lesson said more); "the docs now recommend stream_events v3" became what the lab's
  LangGraph has (versions v1, v2 the default, and v3). A new notes page.

## 25 November: LangChain chapter 15 rewritten (easy, a little detailed, checked)

- Stateless, checkpointer, thread and config are explained where they first appear; both tasks list their steps and
  the usual slips (a new saver per message; one thread id for everyone).
- The threads animation is now a still picture of the real run: Ravi's thread and Asha's, side by side.
- Checked through the lab gateway: the same behaviour in slightly different words (Ravi remembered, 1,200 rupees,
  Asha asked for her crates, Ravi's name kept); chapter 27 does cover the long-term store. Corrected: ChatGPT's memory
  is described as OpenAI describes it (saved memories the app brings into later chats). A new notes page.

## 25 November: LangChain chapter 14 rewritten (easy, a little detailed, checked)

- Content block, MIME type and tile are explained where they first appear; both tasks list their steps and the usual
  slips (the leaf report's slip now matches what the check tests).
- Checked through the lab gateway: with the rules, the same report word for word; without the rules, twice the same
  wrong "powdery mildew" and "Consider applying a fungicide" (the chapter's warning is real); 8,697 tokens in and 46 out
  again; the photo is 500 by 375; the credit file is right; $0.0013 is about 31 text answers. Corrected: "until 2023
  the big language models read only text" now mentions research models like Flamingo (2022); the notes say the 8,697
  tokens are the photo and its question. A new notes page.

## 25 November: LangChain chapter 13 rewritten (easy, a little detailed, checked)

- Pydantic is explained where it first appears; both tasks list their steps and the usual slips.
- Checked through the lab gateway: the three bookings and the agent's messages word for word; the "other" schema really
  gives `crop='other'` for garlic; the quiz's "keep my onions for a while" really gave `crates=10, days=30` (both
  invented), now in the explanation. Corrected: "with_structured_output picks the best method" became what the lab's
  langchain-openai does (OpenAI Structured Outputs, `method="json_schema"`, by default), so extract_booking and the
  agent take two different routes (provider strategy and tool strategy), now said. A new notes page.

## 25 November: LangChain chapter 12 rewritten (easy, a little detailed, checked)

- Runtime, context and lakh are explained where they first appear; both tasks list their steps and the usual slips
  (the main one: never give a tool a member-id argument).
- Checked through the lab gateway: both members' answers word for word, the trick question ("I am actually M-221",
  logged in as Ravi) still gets Ravi's 40 crates, the model's schema for `my_storage` is empty (runtime hidden), and
  `@tool` without a docstring raises exactly the quoted error. Saltzer and Schroeder (1975) and OWASP's "excessive
  agency" (2023) checked. A new notes page.

## 25 November: LangChain chapter 11 rewritten (easy, a little detailed, checked)

- State, graph, nodes and edges are explained where they first appear; both tasks list their steps and the usual slips.
- Checked by running the agent through the lab gateway three times: the tomatoes question always used one tool (4
  messages, 350 rupees), the garlic question never called a tool (2 messages), "Hello!" gave 2 messages; the
  `mandi_price` docstring is quoted exactly; LangGraph 1.2.24's default recursion limit is 10,007, now with its
  environment variable; the graph printed by `draw_mermaid`. The runs are labelled (the wording changes: "Rs 350" or
  "₹350"). A new notes page, the recursion limit labelled as the lab's version.

## 25 November: LangChain chapter 10 rewritten (easy, a little detailed, checked)

- Tools, docstrings, type hints and JSON schemas are explained where they first appear; both tasks list their steps and
  the usual slips.
- The agent-loop animation is now a still picture of the real run: the question, the reply with two tool calls, the two
  tool results, and the answer.
- Checked by running the solution through the lab gateway (the same messages and answer; only call ids change), by
  printing the real schema LangChain sends for `storage_cost`, by raising the garlic error, and by confirming that
  `create_agent` lets a tool's exception through by default (a ValueError), as the deep dive says. Corrected: "models
  are bad at arithmetic" became "a model can get arithmetic wrong: it predicts digits"; "every major provider followed"
  became "the other major providers added the same idea"; ReAct dated October 2022. A new notes page.

## 25 November: LangChain chapter 9 rewritten (easy, a little detailed, checked)

- Hallucination, grounding, mandi and quintal are explained where they first appear; both tasks list their steps and
  the usual slips.
- Checked by running the three questions through the lab gateway: the same three behaviours, the same token counts
  (224 in, 13 to 20 out) and costs ($0.0000414 recomputed; about $0.43 a day for 10,000 answers). Corrected: Air Canada's
  chatbot wrongly promised a refund under the real bereavement-fare policy (it did not invent a policy); "output costs
  more because each token is a pass" became "a large part of the reason", with dated prices; OpenAI's automatic prompt
  caching starts at 1,024 tokens, so it does not yet help Navin's 224-token card. A new notes page.

## 25 November: LangChain chapter 8 rewritten (easy, a little detailed, checked)

- Parameters and chunks are explained where they first appear; both tasks list their steps and the usual slips.
- Checked by streaming through the lab gateway four times and opening a stream's chunks: the text was the same every
  time (149 characters, 38 chunks), but the first piece came after 0.8 to 1.3 s and the whole answer after 1.2 to 1.9 s,
  so the lesson now gives that range instead of one exact time (769 ms). Corrected: the end chunks are one with the
  finish reason, one with the token usage and one empty; `data: [DONE]` is OpenAI's own ending, not every API's; the
  task's "usual slip" now matches what the check really tests. The check's success message said "the passenger reads"
  (a word from another course): it now says "the member". A new notes page.

## 25 November: LangChain chapter 7 rewritten (easy, a little detailed, checked)

- Interface and integration package are explained where they first appear; both tasks list their steps and the usual
  slips.
- Checked by running the solution through the lab gateway: the same words as the lesson (temperature 0), a
  `ChatOpenAI`, an `AIMessage` with usage, and the lab's versions (langchain 1.5.2, langchain-core 1.8.4,
  langchain-openai 1.8.5). Corrected: "grew faster than almost any open-source project of its time" became "one of the
  fastest-growing open-source projects of 2023"; "switch provider: change one string" now adds installing that
  provider's package (as the quiz already said). A new notes page.

## 25 November: LangChain chapter 6 rewritten (easy, a little detailed, checked)

- SDK, client, retries and async are explained where they first appear; both tasks list their steps and the usual slips.
- Checked by running the solution through the lab gateway and reading the installed SDK itself (openai 3.57.0): the
  default is 2 retries, and the SDK retries lost connections, timeouts and HTTP 408, 409, 429 and 500 and above, never
  401; the co-op's Rs 2 a crate a day for cold storage is in its handbook (chapter 9). A second run gave the same
  confident wrong "no" (61 tokens in, 28 out), now noted. Corrected: "every provider ships an SDK" became "most"; the
  retry list is now exactly the SDK's. A new notes page.

## 25 November: LangChain chapter 5 rewritten (easy, a little detailed, checked)

- Web API, HTTP request, POST, JSON, header and environment variable are explained where they first appear; both
  tasks list their steps and the usual slips.
- The request animation is now a still picture of the real request, there and back, with the gateway's numbers.
- Checked by running the real request through the lab gateway (approved) and reading `lab requests --last`: 61 tokens
  in, 38 out, max_tokens 1024 added, 42 + 8 tokens counted locally. A second run guessed "closed on public holidays"
  too, now in the lesson. Corrected: "a chat model is a web API" became "a hosted chat model" (models can run locally);
  "nearly every provider, from Mistral to ..." became "many providers and servers, including Ollama and vLLM". A new
  notes page.

## 25 November: LangChain chapter 4 rewritten (easy, a little detailed, checked)

- Logit, softmax, exp, temperature, query, key, value, heads and parameters are explained where they first appear;
  tasks list their steps and the usual slips.
- The next-token animation is now a still picture of the real 13 tokens of Navin's answer, one pass per token.
- Checked by running the solution and the tokenizer in a lab machine. Corrected: "Today's" is one token, not "Today" and
  "'s"; "the model did not plan that sentence" is not established (planning inside models is still researched);
  the four next-word scores are said to be made up; "spray never" is 0.03%; temperature 0 is steady, not perfectly
  repeatable on a hosted API; "every model behind Navin is a transformer" became what OpenAI says (GPT-4 is
  "Transformer-style"; gpt-4o-mini's design is unpublished); the "it rained" example no longer claims what a good model
  would attend to (that "it" refers to nothing); the transformer's eight authors were most, not all, at Google. A new
  notes page.

## 25 November: LangChain chapter 3 rewritten (easy, a little detailed, checked)

- Embedding model, vector, dimensions, cosine similarity and dot product are explained where they first appear, with a
  cosine worked by hand; tasks list their steps and the usual slips.
- A new still picture, `lc-cosine-matrix`: the real cosines of the five new questions against the five FAQ questions.
  It replaces an invented two-dimensional table.
- Checked by running the solution in a lab machine: every printed score, the quoted vector values and 85 tokens
  (cl100k_base). Corrected: "the model understands Marathi in English letters far less well" (a guess) became what we
  measured (a weak match, 0.043 above the next); the lesson now shows that a non-match (0.34) can score higher than a
  real match (0.155), so there is no fixed "related" number; the embedding price is dated. A new notes page.

## 25 November: LangChain chapter 2 rewritten (easy, a little detailed, checked)

- Tokenizer, vocabulary, bytes, context window and budget are explained where they first appear; the tiktoken code is
  read line by line; tasks list their steps and the usual slips.
- A new still picture, `lc-tokens`: the real o200k_base pieces of the same question in English (7), Devanagari (8)
  and Marathi in English letters (11).
- Checked by running the solution in a lab machine: the counts, the trace (10, 9, 8, 10 tokens), the vocabulary
  (200,019 entries) and 131 tokens per 100 English words on chapter 1's story. Corrected: 11 against 7 is about 57%
  more, not 40%; the story no longer says people guess English is cheapest (it is); the output limit (16,384 tokens)
  is added; the price ratio is dated (gpt-4o-mini $0.15 and $0.60 per million, November 2026). A new notes page.

## 25 November: LangChain chapter 1 rewritten (easy, a little detailed, checked)

- Language model, neural network, layers, threshold and accuracy are explained where they first appear; the worked
  rule is read line by line; tasks list their steps and the usual slips.
- The circles animation is now a still picture: each field inside the one before, with this course's own example.
- Checked by running the solution in a lab machine (outputs and every threshold's accuracy recomputed; the table now
  shows five real rows). Corrected: the definition "without being explicitly programmed" is a later paraphrase, not
  a sentence from Samuel's 1959 paper; ChatGPT's hundred million users is a UBS estimate about two months after launch,
  not "within weeks"; Hinton's Nobel is now quoted as the citation says, shared with Hopfield; "the most used Python
  library" became "one of the most widely used"; the name AI comes from McCarthy's 1955 proposal for the 1956
  workshop. A new notes page.

## 25 November: Action mode can hide the lesson panel

- The same sidebar button as in Read mode, at the top right of the lesson panel, hides the whole panel: the editor and
  terminal take the page. A slim rail on the left keeps "Show the lesson" and Check (so work can still be checked).
  The choice is remembered. New browser test `lesson-panel.spec.ts`; 33 browser tests pass.

## 25 November: Start machine lives in the Machine menu

- No separate "Start machine" button beside the Machine menu (owner): the menu now has Start, Stop and Reset, each
  enabled only when it makes sense; the status dot still shows Running or Stopped. The banner that says why a
  machine stopped keeps its own Start button. Check results say "coming up in scene N".

## 25 November: lesson steps are called scenes

- The owner's choice: "Scene 7 of 14" above each lesson, in the dot labels, the Read-mode list ("Scenes in this
  chapter"), the dashboard's Continue card, the course page and the home page tour. Counters inside diagrams, traces
  and onboarding still say "step". The browser tests follow the new name.

## 25 November: Read mode lists the chapter's steps on the left

- On screens 1,000 px and wider, Read mode shows every step of the chapter by name in a column on the left (the current
  step highlighted, tasks and quick checks labelled, any step one click away). A sidebar button (a panel icon in a
  rounded square, as in the Telusko admin) opens it and closes it entirely; it starts closed (owner) and the choice is remembered. The rest of Read mode is unchanged. Browser test extended.

## 25 November: Read mode and Action mode in every lab

- A Read / Action switch in the lab's top bar (owner, 25 November). Read mode shows the lesson alone in a calm centred
  column (68 characters a line, larger pictures), with no editor, terminal or machine controls, and starts no machine.
  Action mode is the split screen as before. The last mode used is remembered; a first visit reads. Phones always read.
- In Read mode a step about a file shows those lines read-only under the step, from the learner's own files (new route
  `GET /api/labs/{lab}/chapters/{chapter}/steps/{n}/code`, no machine needed), with the step's lines marked. A task
  step shows a card, "Your turn: open the lab", whose button opens Action mode; "Run in terminal" opens Action mode and
  pastes the command once the terminal is connected. The machine starts quietly one step before a task, so the wait is
  mostly over by then.
- Tests: a backend test for the route, a browser test for both modes and the switch; Playwright's default storage
  starts the other browser tests in Action mode. 237 backend tests on Postgres and Redis, 32 browser tests.

## 25 November: RAG chapters 11 and 13, the model's answers re-checked

- With the owner's OK, the chapter 11 questions (five) and the chapter 13 `/ask` requests were run again through the
  lab's model gateway, in a test account's lab machine started the normal way. Every answer matched the lessons word for
  word; the lessons now say so. The test account's machines, network and folder were removed afterwards.

## 25 November: browser tests clean up after themselves

- New `scripts/labbox test-accounts max-id | cleanup [--since-id N] [--dry-run]`: removes the lab machines, lab networks
  and workspace folders of browser-test accounts (named a prefix plus 6 or more digits, never id 1, never an admin);
  account rows stay. Playwright's global setup notes the highest account id and the global teardown cleans only the
  accounts that run signed up (`LABBOX_E2E_KEEP=1` keeps them for debugging). Unit test in `test_cli.py`.
- One-time cleanup, approved by the owner: 356 stopped test machines and 2,704 test folders removed (volumes 66 GB to
  962 MB); the owner's 30 machines and folder untouched. A full browser run (31 passed) then left no test machine.

## 25 November: RAG chapter 13 rewritten (easy, a little detailed, checked); the RAG lab rewrite is complete

- Web services, HTTP, endpoints, GET and POST, query strings, JSON and the 422 code are explained where they first
  appear; tasks list their steps and the usual slips.
- A new still picture, `rag-service`: one POST /ask through the service, with the times measured on 2 CPUs.
- Checked by running the real service in the lab image: both searches return exactly the lesson's results and scores,
  the 422 matches, and the entry-fee question came back NOT_FOUND with the model gateway unreachable (proof that the
  gate makes no model call). Corrected: the first request took 6.2 s in one run and 8.5 s in another (now both), repeats
  0.5 to 0.9 s; `find` only filters hybrid search's at most 40 candidates (now said, with the fix); the course table's
  "full recall after rescoring" is 99.8% on synthetic vectors, and each measured number names its data. A new notes
  page ("a real service usually keeps its vectors in a database"). Chapter 2 now says 512 tokens, about 380 words,
  like chapter 4 (it said about 400).

## 25 November: RAG chapter 12 rewritten (easy, a little detailed, checked)

- Golden sets, hit rate, reciprocals and MRR are explained where they first appear, with a real worked example (dense:
  24 / 26 = 92% at 5, 20 / 26 = 77% first); tasks list their steps and the usual slips.
- A new still picture, `rag-eval`: hit@1 and hit@5 of the four pipelines from the real run, with their times.
- Checked by re-running `evaluate.py` on 2 CPUs: every percentage and MRR matches; the times now show this run (4, 20,
  23 and 1,696 ms) and are labelled as the lab machine's. Corrected: keyword search misses CT-112 because seven chunks
  share one word each ("record", "did" or "ct-112") and ties keep the documents' order (R-0301 6th), not only because
  of "record"; hybrid brings the codes to 2nd place, not first; "the model reads the first source most carefully"
  replaced by what is known (the gate checks the first source); "75 times slower" is about 80 times in this run; the
  conclusions are labelled as holding for these questions and documents. A new notes page.

## 25 November: RAG chapter 11 rewritten (easy, a little detailed, checked)

- Grounded answers, the system message, NOT_FOUND, the model gateway's `lab-chat` name and temperature are explained where
  they first appear; tasks list their steps and the usual slips.
- A new still picture, `rag-gate`: all 34 real best reranker scores on one number line (26 answered questions, 8 that
  the documents do not answer) with the gate at -9.0.
- Checked by re-running the two-stage search in the lab image (no paid model call: the answers in the lesson are now
  labelled as one real run whose wording may vary). The 26 answered scores match exactly. Corrected: the original eight
  unanswerable questions were never saved, so the table is now a measured, named set (-11.0 to 3.3); the deep dive's
  garbled "first and last-but-not-least" became the "Lost in the Middle" finding (2023) with Fieldbook's real chunk sizes
  (19 to 95 words); footnotes date from the 1500s and were common by the 1700s; WebGPT collected references while
  searching; the quiz's arithmetic for a gate at 0 (6 of 8 blocked, 3 of 26 real ones lost); -9.0 is labelled as this
  reranker's and these documents' value. A new notes page.

## 25 November: RAG chapter 10 rewritten (easy, a little detailed, checked)

- Bi-encoders and cross-encoders, transformers and layers, MS MARCO, unbounded scores and the two dials are explained
  where they first appear; tasks list their steps and the usual slips.
- The two-stage animation is now a still picture of the real jeep question: FM-6.2 8th of hybrid's 20 candidates, then
  first after reranking (-6.6), with the real times.
- Checked by re-running the demo in the lab image on 2 CPUs (the lab's size m). Corrected: "raise first to 55, every
  chunk" was impossible (`hybrid()` fuses two top-20 lists, at most 40 candidates, 35 for the test questions; the quiz
  now raises it to 30); a pair costs about 70 ms here, not "tens of milliseconds"; hybrid search takes under 0.1 s, not
  "about 20 ms"; the first question's time includes loading the model (0.8 s); score guidance now measured (right chunks
  about 4, wrong about -11, the jeep's right chunk -6.6); Nogueira and Cho's gain stated as the paper does (27%
  relative); the GPU claim is now the model documentation's figure (about 1,800 passages a second on a V100); R-0403
  described from its text. A new notes page.

## 25 November: RAG chapter 9 rewritten (easy, a little detailed, checked)

- Dense search, BM25 (term, df, tf, idf, k1, b), tokens, reciprocal rank fusion and sparse vectors are explained where
  they first appear; the BM25 gain is read part by part; tasks list their steps and the usual slips.
- A new still picture, `rag-rrf`: the real CT-112 rankings (dense 11th, BM25 1st) and the fused scores, worked out.
- Checked by recomputing in the lab image (idf table, ranks, fused scores, score ranges, the P-7 question). Corrected:
  R-0301 is not "below ten other camera trap reports" (only the first five mention camera traps); FM-6.2 shares only
  "the" and "to" with the jeep question (it never says "photograph"), BM25 rank 41; R-0305 has no title "Vehicle off the
  road"; stemming would not rescue FM-6.2 (it joins forms of one word, not "tourists" and "visitors"); BM25 was "among
  the best" at TREC-3, not simply "best"; the claim about the 26 questions is now measured: first place dense 20,
  hybrid 15, BM25 12; top 5 dense 24, hybrid 24; hybrid lifts CT-112 (14th to 2nd) and CT-104 (7th to 2nd) but reaches
  first on neither. A new notes page ("embeddings often miss exact codes", not "miss").

## 25 November: RAG chapter 8 rewritten (easy, a little detailed, checked)

- Clients, local mode, collections, points, ids, UUIDs, payloads and JSON, distance, upsert and filters are explained
  where they first appear; the store code is read line by line; tasks list their steps and the usual slips (each slip
  tested in the lab image: a text id is refused as "not a valid UUID", `MatchValue(value=None)` raises a ValidationError).
- A new still picture, `rag-filter`: the chapter's real question filtered after a top-3 search (1 result, R-0410) and
  inside the search (3 results, the third a weaker gaur report).
- Checked by re-running `store.py`, counting the payloads (31 manual sections with zone "all"; 24 reports: 15 core, 6
  buffer, 3 tourism) and searching the history. Corrected: "vectors go in as lists because the client sends JSON" (client
  1.20 accepts NumPy arrays; local mode sends no JSON); manual chunks have no beat or date; Weaviate is open source since
  2016 (1.0 in 2021), not "2019"; hnswlib's year (not confirmed) dropped; Lucene 9 added. Also chapter 4's last line:
  IVF is not "inside every vector database" (Qdrant uses HNSW only). A new notes page.

## 25 November: RAG chapter 7 rewritten (easy, a little detailed, checked)

- float32, bits and bytes, RAM, int8, columns and scales, codes, XOR, the Hamming distance, shortlists and rescoring are
  explained where they first appear; `quantize_int8` and `hamming` are read line by line; tasks list their steps and slips.
- The binary animation is now a still picture with real rows from the benchmark's first question: the 16 rows closest by
  bits (7 of the true 10 in the first 10; the third best by exact score is 16th by bits) joined to the exact top 10, and
  the real recall for shortlists of 10, 50 and 200.
- Checked by re-running the benchmark in the lab image. Corrected: rescoring 200 gives 99.8%, not 100% (`quant_bench.py`
  now prints one decimal); the vectors are synthetic (now said); the NumPy bit search is slower than the float search
  here (19 against 5 ms), since it unpacks bits instead of using popcount (now said); Qdrant's documentation recommends
  binary quantization for vectors of many numbers (1,536 and up in its list), so measure with a 384-number model;
  "every vector database offers both" became Qdrant, Weaviate, Elasticsearch and others; int8 at 100 million vectors
  fills about 30% of a 128 GiB server, not a third; history dates checked (Qdrant 1.1 and 1.5 in 2023, Elasticsearch in
  2024, Cohere's int8 and binary embeddings in 2024); Charikar's signs are of random projections, ours of the numbers
  themselves; the price ($0.8568 an hour) checked on 25 November. A new notes page; the CD photo's caption fixed (CDs
  and DVDs). The task examples in `lab.yaml` show 99.2% and 99.8%.

## 25 November: RAG chapter 6 rewritten (easy, a little detailed, checked)

- Graphs, nodes and links, greedy walks, layers, M, efConstruction and efSearch are explained where they first appear;
  the search loop is read line by line; tasks list their steps and the usual slips.
- The HNSW animation is now a still picture: three layers, the walk from the entry point down to the question, and the
  real result (recall 98.9%, 0.19 ms a question at efSearch 64, brute force 6.57 ms).
- Checked by re-running the benchmark in the lab image: recall 87.7 / 94.9 / 98.9 / 99.8 / 100.0% and 181 MB.
  Corrected: HNSW is not "the default in pgvector" (it is one of pgvector's two index types; the main index of
  Qdrant, Weaviate and Elasticsearch; one of Milvus's options); the data is 100,000 synthetic vectors; the IVF and
  HNSW timings are not comparable (Python versus C++), now said so; upper layers keep M links, the bottom 2M. A claim
  about the check that could not be verified was removed. A new notes page.

## 25 November: RAG chapter 5 rewritten (easy, a little detailed, checked)

- ANN, centroids and clusters, k-means step by step, Voronoi cells, inverted lists, the transpose and `argmax(axis=1)`
  (read line by line), nprobe and candidates are explained where they first appear; tasks list their steps and slips.
- The IVF animation is now a still sketch (in two dimensions, said so): cells around centroids, the question's probed
  cell, a true neighbour missed just across a border, and the real recall at nprobe 1, 4, 16, 64.
- A new history photo: Georgy Voronoy (public domain), whose 1908 cells are exactly what the IVF lists hold.
- Checked by re-running the benchmark in the lab image: recall 52 / 73.6 / 91.8 / 99.6%, lists of 155 to 483, and the
  quiz's 632 lists at nprobe 16 (0.5 ms, 90.2%). Corrected: the benchmark runs on 100,000 synthetic vectors (the
  lesson never said so); nprobe 64 is 99.6%, not exactly the brute-force answer; "about the square root" is one rule of
  thumb among several (pgvector: rows / 1000 up to a million; FAISS: several times the square root). A new notes page.

## 25 November: RAG chapter 4 rewritten (easy, a little detailed, checked)

- Why documents are cut (the model reads at most 512 tokens, about 380 words, for bge-small; one vector cannot stand
  for many topics), tokens, overlap, Markdown headings, `partition`, `split()` and metadata are explained where they
  first appear; the section cutter is read line by line; tasks list their steps and the usual slips.
- A new still picture, `rag-chunks`: three real sections (FM-4.1 59 words, FM-4.2 66, FM-4.3 66) drawn to scale and cut
  four ways, with each method's real hit@1 from the comparison (73%, 77%, 77%, 91%).
- Checked against the code and data: section sizes 52 to 95 words, 2,008 words in all; a window gets credit for every
  section it touches; 864 / 45 = 19 times. Results are labelled as this manual's and these 22 questions', and the lesson
  now says that with 22 questions one question is about 4.5 points, so 86% against 91% is a hint, not a proof. A new
  notes page, checked letter by letter.

## 25 November: RAG chapter 3 rewritten (easy, a little detailed, checked)

- Nearest-neighbour search, brute force, normalizing, `axis=-1` and `keepdims` (read line by line), the matrix product
  `@`, BLAS, `argpartition` and the processor's cache are each explained where they first appear.
- A new still picture, `rag-matrix`: five section rows times the "big cat" question give five real cosines, and the top
  3 (FM-4.2 0.595, FM-7.3 0.565, FM-4.1 0.551). The `top_k` trace now uses those real scores (it used made-up ones).
- Checked and corrected: `bench.py` averages 20 questions with k = 10 (the lesson said one question); all timings are
  labelled as measured on this lesson's lab machine; "15 MB fit in the cache" is given as the likely reason, not a
  fact; "points become almost equally far apart" is said to hold for random data, not for real embeddings; verified in
  the lab image that bge-small already returns vectors of length 1 (the quick check now says so plainly). The tiger
  photo's lead says why it is there. A new notes page, with "rows x dimension x 4 bytes" (not "x 384").

## 25 November: RAG chapter 1 rewritten (easy, a little detailed, checked)

- Part of rewriting the whole RAG course to the owner's rules (memory: lesson-rewrite-rules). Titles, story, tasks and
  ids unchanged; 2,823 words became about 4,100.
- Every term is explained where it first appears: language model, cut-off date, prompt, hallucination, fine-tuning,
  the AI gateway and the `lab-chat` name (gpt-4o-mini in this course), `temperature=0`, messages and roles, `words()`
  read step by step (lower case, the hyphen-keeping pattern, short and common words, a set), set intersection.
- The RAG flow is a still picture now (it was a step animation): the real question, the three sections keyword search
  really found (FM-3.2, FM-3.1, FM-7.1), the prompt, and the real answer naming FM-3.2.
- Checked against the real code and manual, and corrected: the reworded big-cat question finds FM-4.7 and FM-5.3 through
  "ahead" and FM-8.2 through "about" (the chapter said "ahead, right and about"; "right" matches nothing). The trace now
  shows FM-7.1 "Snares and traps" scoring 2 on "often" and "traps", the noise of word matching. Salton built SMART at
  Harvard and then Cornell. "Rarely says I don't know" became "often does not say". The tiger photo's lead says why it
  belongs (FM-4.2, a dangerous procedure), the catalogue photo's lead ties it to the big-cat failure; the made-up
  sanctuary is said to be made up. A new notes page in six plain sentences, checked letter by letter.

## 25 November: RAG chapter 2, 384 is the model's size, not every embedding's

- Owner: "is 384 model specific or model agnostic?" Model specific, but the recap ("a fixed list of 384 numbers") and the
  notes page read like a general rule. The lesson now says 384 belongs to bge-small and every model has its own fixed
  size; the recap says "a fixed-length list of numbers (384 with this course's model)"; the picture's caption names the
  model; the notes page is redrawn ("Our model turns any text into 384 numbers. Each model has its own fixed size."
  and "Unrelated texts do not score 0." instead of the model-specific 0.4), checked letter by letter.

## 25 November: RAG chapter 2 explains 384 where it first appears

- Owner: "have you explained in the lesson with clarity what 384 is?" Not well enough: the explanation came four
  paragraphs after 384 first appeared and used "layers" without explaining it. Step 2 now explains it right under the
  picture: "What are the 384 numbers?" (each a measurement the model learned; none means anything alone) and "Why exactly
  384?" (the size the builders chose; it is called the dimension; other models' sizes; the two rules that follow), then
  why this helps Fieldbook. The check-yourself line asks what "384-dimensional" means.

## 25 November: RAG chapter 2 explains 384

- Owner: "what is 384 in that lesson?" The lesson said "384 numbers" everywhere but never why. Step 2 now explains it:
  the size the model's makers chose (its layers are 384 numbers wide), called the vector's dimension, with a table of
  other models (bge-base 768, bge-large 1,024, OpenAI text-embedding-3-small 1,536), the trade-off (more room for
  meaning against memory and speed), and the two rules that follow (same model, same length; different models never
  compare).

## 25 November: RAG chapter 2, plainer, with a clear text-to-vector picture

- Owner on the sample: "a little more easy to understand; not too analogy oriented, but written so the concept is easy
  to grasp; text to vector embedding could be shown more clearly via an image; the animation is hard to understand".
  The first concept now says plainly what an embedding model does (text in, 384 numbers out), why that helps (similar
  meanings get similar vectors), the three steps of searching by meaning, how the model learned it and that no single
  number means anything; the map-and-towns comparison is gone from the whole chapter.
- The playing `rag-embed` animation is now one still picture: three real sentences, an arrow through the bge-small model,
  and each one's first 4 numbers (the model's real output, computed in the lab's image), then the real cosine scores
  (tiger vs big cat 0.69, tiger vs batteries 0.42). Drawn tall, so it shows at full size in the lab's lesson panel.

## 25 November: RAG chapter 2 rewritten to the 24 November review (the sample)

- Owner: "write each lesson more practical, eloquent, easy to understand, yet maintaining the standard; images connected
  to the content; the handwritten notes more elaborate". As a sample before the rest of the course, chapter 2 of RAG and
  vector databases ("Text as numbers") follows CONTENT_STANDARD section 7 in full; titles, story, tasks and ids are
  unchanged. 1,906 words became 3,908:
  - the first concept starts from a paper map (a town is two numbers; a text is 384), explains how the model learned its
    map (training pairs, weights) and why no single number means anything, with a new playable diagram, `rag-embed`;
  - a new step reads `model()` and `embed()` line by line (the model's name, fastembed, `@lru_cache`, the matrix shape,
    the generator, `float32` and its 1,536 bytes);
  - a new history step, "Before embeddings: synonyms written by hand", with a public-domain portrait of Peter Mark Roget
    and a caption that says why he belongs here; the Mikolov photo's lead now says what word2vec did and how it leads
    to the learner's own model; the timeline starts at 1852;
  - cosine is worked by hand ([3, 4] and [4, 3] give 24 / 25 = 0.96; [-4, 3] gives 0; [6, 8] gives 1.0, which is why
    it divides by the lengths), with check-yourself lines; tasks list their steps and the usual slips;
  - a new notes page in six plain sentences ("An embedding turns any text into 384 numbers." ... "Embeddings barely
    notice the word not."), checked letter by letter.

## 25 November: a light and dark switch on the login page

- Owner: "give the option of light and dark theme on this page". The login and sign-up card has the same switch as
  every top bar, next to "Home". The switch is now a plain button (`type="button"`), so inside the form it never
  submits it. Done on master and `design/ukiyo`.

## 25 November: sharp book covers in Premium Reads

- Owner: the book covers "feel very low quality". They were 240 to 500 pixels tall thumbnails shown about 370 px
  wide. All 21 are now 800 px wide (full-size publisher covers; Fluent Python's English 2nd edition from its own
  site; A Philosophy of Software Design's 2nd edition cover, the only clean one; Speech and Language Processing
  redrawn from the official draft PDF with its whole title block). The cover frame is 3:4 instead of 2:3, the shape
  of most real covers, so their edges are no longer cut. Same file names, so no migration.

## 25 November: Premium Reads papers tell the history of language models

- Owner: "add word2vec, GPT-1 + BERT, scaling laws + GPT-3, InstructGPT, chain of thought ... check if these exist,
  and if not add them on top after Attention Is All You Need". word2vec, BERT, GPT-3 and Chain-of-Thought were
  already there; GPT-1 ("Improving Language Understanding by Generative Pre-Training", OpenAI 2018), Scaling Laws
  for Neural Language Models (2020) and InstructGPT ("Training language models to follow instructions with human
  feedback", 2022) are new, each with its first page as the picture and a link to the LangChain chapter that
  practises it. The papers now start: Attention, word2vec, GPT-1, BERT, Scaling Laws, GPT-3, InstructGPT,
  Chain-of-Thought, then the rest (20 papers).
- `library/seed.yaml` for fresh databases; migration 0012 (additive) adds the three to existing databases and sets
  that order, keeping any admin-added papers after the seeded ones. New test in `test_migrations.py`.

## 25 November: Premium Reads featured card without "Start here"

- Owner: "remove start here from this card". The first pick of each section (AI Engineering, Attention Is All You
  Need, Lil'Log) keeps its big card, without the "Start here" label. Done on master and `design/ukiyo`.

## 25 November: no Premium Reads in the footer; the lesson logo stands straight

- Owner: "remove premium reads from footer". The footer links are FAQs, Privacy policy and Terms of Service;
  Premium Reads stays in the menu. `e2e/scroll.spec.ts` now opens Premium Reads from the menu and Privacy policy
  from the footer, both from the bottom of the home page, and checks they start at their top.
- Owner: "do not tilt it or any icon. keep it straight and fixed", "for all". The faint logo behind the lesson
  was turned 10 degrees; it is straight now. Done on master and `design/ukiyo`.

## 25 November: sign-up form without "Your first win is about three minutes away."

- Owner: "remove this line". The sign-up form goes straight from "Create your account" to the fields; the log-in
  form keeps "Your machines are where you left them." Done on master and `design/ukiyo`.

## 25 November: pages open at their top

- Owner: opening a course page jumped down to "You are here", and Premium Reads (signed out) opened scrolled down.
  Two causes: the course map scrolled its current chapter into view, and an in-app link kept the old page's scroll
  position. Now the map only marks "You are here", and a small `ScrollToTop` in `App.tsx` starts every new page at
  its top (back and forward, #section links and ?tab= changes are left alone). New `e2e/scroll.spec.ts`.

## 25 November: home page menu: AI labs, Premium Reads, FAQs

- Owner: "remove Inside a lab and Labs from the navbar. AI labs is good enough". The sections stay on the page
  ("See inside a lab" in the hero still jumps to the demo). Done on master and `design/ukiyo`.

## 25 November: course page heading "Skill map"; no "Start free" next to "Log in"

- Owner: "remove what you will learn and write title as Skill map". The course page's map section is now headed
  "Skill map" (the old small "Skill map" label under it is gone).
- Owner: "remove start free button as it also takes me to login/signup page". The header of the home page and Premium
  Reads shows only "Log in"; the FAQ, privacy and terms pages show "Log in" instead of "Start free". The big
  "Start free" button in the home page hero and at the end of Premium Reads stays. Done on master and `design/ukiyo`.

## 25 November: Premium Reads tiles without the item count

- Owner: remove "21 hand-picked", "17 hand-picked" and "39 hand-picked" from the section tiles. Each tile now shows
  only its icon, name, line and the "Last updated" pill. Done on master and on `design/ukiyo`.

## 24 November: a second design to compare, "Ukiyo" (branch design/ukiyo, http://localhost:5174)

- Owner: "make two copies of the same website, just different UI, so that I can judge which UI to keep", with a brief
  for Japanese Ukiyo-e and Swiss editorial minimalism. Built on the branch `design/ukiyo` in a git worktree
  (`../labs_poc_ukiyo`), served on port 5174 next to the current design on 5173; one backend for both.
- Six phases, one commit each on the branch: washi (light, now the default) and sumi (dark) tokens with Fraunces
  headlines and a hanko seal mark; seven original SVG woodblock prints, one per category, plus the seal, brush-mark
  levels and an ink progress line; the dashboard rewritten as an editorial index (feature for the next step, category
  tiles, lab rows); course page, Premium Reads, home (the Great Wave faint behind the hero) and login (Red Fuji), both
  public-domain Hokusai prints stored locally; the lab page frame (editor and terminal unchanged, the lesson watermark
  off); polish and tests. `DESIGN_UKIYO.md` on the branch documents it.
- Not paid for anything: no AI-generated art. Nothing on `master` changed except these notes.

## 24 November: the rule book after the owner's review, and Before you start on every lab

- Owner, after reading the RAG and Rust courses: "cutting corners"; lessons "more elaborative, easy to understand,
  expressive" while keeping the titles and voice ("fantastic"); photo leads that make the link easy to understand; more
  photos in long labs; notes pages a beginner can read ("like rocket science" now); detailed prerequisites for every lab.
- `CONTENT_STANDARD.md` section 7 (new) and the full-standard table, `COURSE_PRODUCTION.md` (syllabus item 7, photos,
  notes) now say all of that, with examples.
- **Before you start** on every course page: `before_you_start` in all 23 `lab.yaml` files (a plain summary, then each
  thing to know, why the lab needs it, and the LabBox lab and chapters that teach it, checked against those labs' real
  chapter lists; courses from zero say "Nothing."). The lab API sends it with each needed lab's title; the validator
  warns when a lab has none (an error with `--strict`) and refuses a lab that does not exist.
- Test: `tests/test_before_you_start.py`.

## 24 November: lesson photos that always load

- Owner: images sometimes did not show ("why don't you download images instead of embedding url ... sometimes it fetches
  on my machine sometimes it does not"). Every lesson photo already was a file inside LabBox
  (`frontend/public/lesson-images/`; the Wikimedia link under a photo is only its credit), so the fix is in loading:
  - photos load at once (`loading="eager"`) instead of only when scrolled into view;
  - a chapter fetches all of its photos in the background as soon as it opens (`LabPage.tsx`);
  - a photo whose load fails is tried again by itself twice, then shows "Try again" (`LessonMarkdown.tsx`).
- Test: `e2e/photos.spec.ts` makes the first two requests for a lesson photo fail and checks that it still appears, and
  that the chapter's last photo (the recap's notes page) is requested as soon as the chapter opens.

## 24 November: the Library (books, research papers, tech blogs), a public page

- Owner's later changes: the headline is now "Premium reads."; the row of counts under it is gone; books and blogs show
  no description (papers keep theirs; the text stays saved, and Admin > Library says "shown for research papers only").
- Then: the long "Practise it hands-on" line on each card became one small chip in the lab's colour (the chapter shows
  on hover; the Start here card keeps the full line); book cards show only the cover (it already shows the title and
  authors), and the cover opens the book; whole paper and blog cards open the item, while their lab chip still opens
  the lab; "Free to read" and the topic badge are gone from the cards (the topic filter stays).
- Then: paper and blog cards lost their "Read the paper" and "Visit the blog" buttons (the whole card opens the item;
  the Start here card keeps its button); blogs now open with OpenAI News, Hacker News, Anthropic Engineering, Claude blog
  (owner's order; seed.yaml and the development database).
- Then (owner): the Library is called Premium Reads in the app (dashboard button, home page, footer, Admin tab; the
  address stays /library); the kicker reads "Hand-picked by the LabBox team"; a plain "Last updated 24 Nov 2026" sits
  beside the heading and a "Last updated" pill on each section tile (the newest change in that section); picking a
  section puts the other two tiles out of focus; the Start here card lost its read button and opens the item as a
  whole (its lab chip replaces the long "Practise it hands-on" line); Attention Is All You Need is the papers' Start
  here pick; blogs run Lil'Log, Anthropic Engineering, OpenAI News, Hacker News, Claude blog.
- Then (owner: "more cool design", "try something different"): the three section tiles became dark cards filled
  with a tilted wall of the section's real pictures, the words on a shade at the left; the picked section has a
  ring and glow in its colour, the other two blur and dim until pointed at.

- Owner: "add an entire new section like Books Recommended to Read, and admin can change with time, Research Papers to
  Read, and Tech Blogs to Read"; after the first version, "rubbish ui ... i want to market my lab via these sources",
  then "use the real images for book, papers and blogs". Owner's choices: public, real pictures.
- `/library` is public (no account needed; linked from the home page header, every footer and the dashboard), titled
  "Read what the builders read.": counts, three section tabs, a big "Start here" pick per section, topic filters with
  colours, and a closing "Start free" panel. Every item has a plain "why read it" note, its level, whether it is free to
  read, and a "Practise it hands-on" link to the LabBox lab and chapter that builds the idea (to sign-up for visitors).
- Real pictures, all stored in LabBox (`library/images/`, 77 WebP files): the 21 book covers (Open Library's cover
  service, current editions by ISBN; the free Speech and Language Processing draft shows its real title page), the first
  page of each of the 17 papers (rendered from the PDFs), and a view of each of the 39 blogs (home page screenshots
  cropped above any cookie banner, nothing clicked; share images or logos where a site blocks automated visits or shows
  a pop-up: OpenAI, NVIDIA, the Substack newsletters, and Netflix's logo from Wikimedia Commons, public domain).
- Owner asked for more: blogs from OpenAI, Claude and Anthropic, Google DeepMind and Research, Meta, Microsoft Research,
  NVIDIA, Karpathy, Eugene Yan, Ahead of AI, Netflix, Uber, Stripe, Spotify, LinkedIn, Dropbox, Slack, Shopify, Werner
  Vogels, Zerodha, PhonePe, ByteByteGo, The Pragmatic Engineer and Hacker News (Jay Alammar's entry now points to his
  Substack), and ten more books (System Design Interview, A Philosophy of Software Design, Site Reliability Engineering,
  The Linux Command Line, Pro Git, Python Crash Course, Effective Java, Grokking Algorithms, NLP with Transformers, Spring
  in Action). Airbnb's, Razorpay's and Swiggy's blogs could not be pictured (bot checks, time-outs) and are left out.
- Admin > Library: add, edit, reorder, remove (with a confirmation), set the "Start here" pick (one per section), the
  lab link, level, "free to read", and upload a picture (JPEG, PNG or WebP up to 6 MB; checked, resized and stored as
  WebP in `LIBRARY_UPLOADS_DIR`, default `/srv/labbox/library`). Only admins; every change logged with the admin's name.
- Data: table `library_item` (migrations 0009 to 0011, additive), filled once from `library/seed.yaml`. `db-copy`
  replaces the seeded rows in a fresh target instead of refusing it (found by the full test run).
- Tests: `tests/test_library.py` (seeding once, public list, pictures served safely, uploads, admin-only changes, one
  "Start here" per section, known labs only, bad input) and `e2e/library.spec.ts` (a visitor, a learner and an admin).

## 24 November (night): RAG and vector databases, a new 13-chapter AI lab

- Owner, going to sleep: "build a micro lab in python for rag and vector databases ... world class ... full standard".
  Syllabus in `HANDOFF.md` after a scan of what others teach (DeepLearning.AI, IBM, Udemy, O'Reilly): this lab builds
  every piece by hand, measures it, then uses the real tool.
- Fieldbook, the rangers' assistant of the fictional Vanrai Hills Wildlife Sanctuary: a 31-section field manual and 24
  patrol reports written for the course, plus 26 test questions in the rangers' own words.
- Everything offline and free: BAAI/bge-small-en-v1.5 embeddings and the ms-marco-MiniLM-L-6-v2 reranker through
  fastembed 0.9.1, baked into `labbox/rag-vector-databases:v1`; FAISS 1.16; Qdrant's client 1.20 in local mode. Only
  chapters 1, 11 and 13 call the model (lab-chat through the gateway); the checks use the fake server. The image limits
  OpenMP and OpenBLAS to 2 threads (a 2-CPU machine sees every host core: brute force took 44 ms instead of 7).
- Measured, not claimed: "closed" and "open" score 0.834, above a true paraphrase (0.796); chunking along sections with
  titles finds the right section first 91% of the time against 73% for 15-word windows; IVF at nprobe 16 keeps 92% recall
  4.5 times faster than brute force; HNSW keeps 98.9% 35 times faster; int8 keeps 99% recall in a quarter of the memory,
  binary bits plus rescoring 100% in a 32nd; hybrid search fixes code questions (CT-112) and loses paraphrases, so its
  hit@1 drops below dense (58% against 77%); reranking reaches 88% first time and 100% in the top 5, at 1.7 s a question.
  The model, asked alone, said camera trap batteries need changing every 1 to 3 months (the manual: 21 days).
- 26 tasks with checks that recognise common mistakes (rows divided by one norm, argpartition left unsorted, an extra
  tail window, summing every right rank in MRR); a task that needs an unfinished one says which. Five playing diagrams,
  13 notes pages, 14 photos (Spärck Jones still to come: Commons 429), three track nodes, a Python and FastAPI cover.

## 24 November: Rust from zero, Part 6 (real programs); the course is complete

- Six chapters, twelve tasks, every output and compiler message captured from real runs: a command-line tool (clap
  derive with `--turbine` and `--low-kw`, a CSV log read with csv and serde; real errors for a bad row, a missing
  file and a mistyped option), smart pointers (an escalation chain in a `Box`, one crew shared by two turbines with
  `Rc<RefCell<..>>`, owner counts 3 then 2, the "RefCell already borrowed" panic), threads (scoped threads, one
  against forty: 15.9 against 3.6 ms on 16 CPU threads, the lesson says learners have 2; alerts over a channel;
  E0277 for an `Rc` sent to a thread), async with Tokio (39 turbines polled at once in 0.14 s, ten one after another
  in 1.36 s; a 500 ms timeout for the far turbine), speed (518,400 log lines: Rust release 27 ms, Python 182 ms,
  Rust debug 177 ms, and Rust written the copying way 62 ms), and an axum capstone (POST readings with 201 and 422,
  a summary with 404; the checks drive the router in memory with tower's `oneshot`).
- Six playing diagrams, six notes pages, one photo (Ryan Dahl, cropped so no cup shows), one track node. The course
  ends with a table of what each part taught and where to go next.
- Rust from zero: 28 chapters, 56 tasks, about 21.7 hours; `test-lab` passes every chapter.
- Ten more real photos across the course (owner: "add more photos to the other chapters too"; drinks that happen to
  be in a real photo are fine): the IBM 704, Niklaus Wirth, Alexander Stepanov, Philip Wadler, Guy Steele, Ken
  Thompson with Brian Kernighan, rope-access technicians on a turbine blade, Rob Pike, a data centre and Tim
  Berners-Lee. 21 real photos in all. Simon Peyton Jones and Bjarne Stroustrup are still to come (Commons 429).

## 24 November: Rust from zero, Part 5 (abstractions without cost)

- Six chapters, twelve tasks, every output and compiler message captured from real runs: generics (one `largest` for
  f64, u16 and char; E0369 asking for the `PartialOrd` bound), traits (`Display` for people, a `Sensor` trait with a
  default method, two sensor types in one `Vec<Box<dyn Sensor>>`; the demo is an example, `cargo run --example
  sensors`, so an unfinished starter does not stop the hidden tests from building), lifetimes (E0106 fixed with
  `'a`; a zero-copy `LogLine` whose fields borrow from the line; E0597 when it outlives it), closures (a rule that
  remembers its limit with `move`, E0373 without it; three boxed rules raised two false alarms for a turbine stopped
  for a storm, and the lesson says so), iterators (2.1 million readings totalled in about 4 ms by both an iterator and a
  loop in release; in debug the iterator was slower, 13.0 against 9.6 ms), and tests (the learner's own tests run on a
  reference library and must catch a planted bug: `>=` turned into `>` at the storm cut-off).
- The check runner has an "own" mode for learner-written tests; the helper's result function is `emit_result`, so it
  never shadows a learner's function (a chapter's own `report` was hidden by it).
- Six playing diagrams, six notes pages (page 19 redrawn: the first lost the apostrophe of `'a`), two photos (Barbara
  Liskov, Kent Beck, reused), one track node.

## 24 November: Rust from zero, Part 4 (collections and errors)

- Four chapters, eight tasks, every output and compiler message captured from real runs: vectors and strings (a
  moving average that smooths an 840 kW gust to a 223 kW swing; `sort()` on `f64` refused with E0277, sorted with
  `total_cmp`; ids joined into a sentence), maps and sets (energy per turbine with `entry().or_insert()`; two runs
  printed the HashMap in different orders, which the lesson shows; 36 of 40 turbines silent in the sample), Result
  and `?` (every broken line of a real log file explained in words; a missing file is an `Err`, not a crash), and
  error types (a thiserror enum with a `TooMuchPower` variant; anyhow's two-layer messages for a 9,999 kW glitch on
  line 3 and for a missing file). Chapter 16 is the first to use crates (anyhow, thiserror), prebuilt in the image.
- The check helper converts `String` errors into failures (`impl From<String> for Fail`).
- Four playing diagrams, four notes pages, one track node.

## 24 November: Rust from zero, Part 3 (shaping data)

- Four chapters, eight tasks, every output and compiler message captured from real runs: structs and methods (a
  Reading from a log line; the power curve flags T12 making 140 kW where 312 are expected), enums and Option (four
  statuses carrying their data; an empty day's peak is None, not a made-up zero), pattern matching (a guard, a range
  of urgent fault codes, E0004 for a forgotten case, the unreachable-arm warning checked for real; `let else` skips
  three broken lines out of six, including `22O0` with a letter O), and modules (E0603 for a private function, `pub
  use` for a short path).
- The check runner can build one hidden test per task (`check_<task>.rs`), so a missing `pub use` does not hide the
  other task's result, and it now says "your code compiles, but the check cannot use it" when only the check's import
  fails.
- Three playing diagrams, four notes pages (page 11 redrawn: the first said `500...=599`), two photos (Grace Hopper,
  Tony Hoare; a Niklaus Wirth photo was left out because it shows a drinks bottle), one track node. Chapter 11's task
  id is `describe_status` (task ids are unique across the lab; chapter 3 has `describe`).

## 24 November: Rust from zero, Part 2 (ownership)

- Three chapters, six tasks, every output and compiler message captured from real runs: ownership and moves (E0382
  with the compiler's own `.clone()` suggestion; a backup vector that is really a copy; a log moved into a function
  and back), borrowing (`&` and `&mut`; E0502 when `push` meets a live reference, E0106 for a reference to a local;
  one meter glitch pushed T07's average to 4,082 kW, capped it is 2,208), and slices and strings (`String` versus
  `&str`, a turbine id sliced out of a log line without copying, the last hour of readings, and a real panic for
  slicing inside `₹`, which is three bytes).
- Three playing diagrams (a move, many readers or one writer, a slice), three notes pages, two photos (John McCarthy,
  the Heartbleed logo), one track node.

## 24 November: Rust from zero, Part 1 (first steps): a new language course on Windwatch, a wind farm's monitor

- New base image `labbox/rust:v1` (Rust 1.100.0 with rustfmt and clippy, gcc as the linker, python3 for the checks)
  and lab image `labbox/rust-basics:v1`: every crate the course uses (anyhow, axum, clap, csv, http-body-util, serde,
  serde_json, thiserror, tokio, tower) downloaded and compiled in advance into one shared build folder
  (`CARGO_TARGET_DIR=/opt/rust-target`, `CARGO_NET_OFFLINE=true`), so the lab needs no internet and a check
  compiles only the learner's crate (about 0.4 s a chapter).
- One Cargo workspace for the course; every chapter folder is its own crate (`members = ["[0-9][0-9]-*"]`), so an
  unfinished chapter never breaks another. Chapters pin their crates' exact versions in their own Cargo.toml (a
  shared `[workspace.dependencies]` list made Cargo 1.100 print ten warnings on every run).
- Checks (`tests/run_checks.py`): a "run" mode that builds and runs a chapter's programs and compares the output, and
  a "test" mode that adds a hidden integration test; `todo!()` and panics become kind "not yet" messages, and the
  compiler's own errors are shown in Output.
- Five chapters, ten tasks, every output captured from real runs: Cargo and the compiler's three real errors, `let`,
  `mut`, `const` and shadowing (whole-number division turned one turbine's 2.5 MW into 2), types (3.05 m/s printed as
  3.0; 250 + 10 in a `u8` panics in debug and is 4 in release), functions and the semicolon error, and control flow
  over a day of wind.
- Running project: **Windwatch**, the turbine monitor of the fictional Kutch Coast Wind Farm (40 turbines, 100 MW).
- Five playing diagrams, five notes pages, four photos (the Gujarat coast's wind turbines, Ferris, Ariane 5,
  Dijkstra), a cover from the Rust logo (Simple Icons, CC0), Rust and TOML highlighting in the classic editor, one
  track node. `tools/authoring/add_diagrams.py` now quotes titles and intros too.

## 24 November: LangGraph, Part 4 (production): the course is complete

- Five chapters, ten tasks, every output captured through the gateway: testing graphs (learners write pytest tests;
  the checks run them on the correct desk and with a planted bug, mutation-testing style), a local server
  (`langgraph.json`, `langgraph dev`, the SDK; the server's real refusal of a graph with its own checkpointer is the
  first task), Deep Agents (a monsoon planner with a FilesystemBackend, a data-analyst subagent and a read permission;
  every count from Python was exact and every number the planner worked out itself was wrong, as the lesson shows), a
  research team (Send fan-out, structured findings, citations checked in Python; the first run's parser rejected the
  writer's `[a, b]` lists and the planner missed the pressure log, both shown and fixed; the report still never links
  the 2.5 bar design pressure to the 3.0 bar raise), and the capstone (intake, two `create_agent` agents as nodes, an
  approval resumed over HTTP; a flooding main still waits for approval and is booked for Thursday, the lesson of
  chapter 6 again).
- The image adds `langgraph-cli[inmem]` (pinned, 29 packages) so labs can run `langgraph dev`. Chapters 22 to 24 share
  an `InMemoryRateLimiter` (0.3 calls a second) to stay under the gateway's 20 calls a minute.
- The author account's daily budget ran out mid-part; the owner approved raising it for this session (backend started
  with LLM_DAILY_TOKENS=400000 and LLM_RPM=60 in its environment only, restored afterwards; backend/.env untouched).
- Five playing diagrams, five notes pages, three photos (the 1947 moth log page, EDSAC, Marvin Minsky; also placed in
  chapters 16 and 17), one AI-track node. LangGraph: 24 chapters, 48 tasks, about 17 hours, 18 real photos.
- Full run green after the course: 282 backend tests on Postgres and Redis (29 minutes), 27 browser tests, 21 labs
  valid.
- Open product question: a learner's daily budget is 50,000 tokens across all labs; a deep agent or research run can
  use a large part of it.

## 23 November: LangGraph, Part 3 (agents in graphs)

- Seven chapters, fourteen tasks, every output captured through the gateway: an agent loop by hand (`bind_tools`,
  `ToolNode`, one conditional edge; two status calls ran in one step; safety advice still came from nowhere),
  reflection (the first one-question checker rejected correct facts and every "I don't know", for real; the final
  checker labels each sentence and Python decides; one answer sent, one handed to a person after "tomorrow" came back
  three times, and the lesson names the cause: the model was never told today's date), agentic RAG (grade, rewrite
  once, search again; the bottled-water question ends in an honest "I will ask a person"), subgraphs (shared keys and a
  translating function; a renamed shared key was tried and silently stays empty, as the lesson says), a supervisor with
  two `create_agent` specialists (the repairs agent read billing's report and booked a second visit: send a task, not
  everything), streaming (progress events and tokens: first token at 2.22 s, done at 3.73 s), and the Functional API
  (a crash resumed without repeating tasks, and an approval with `interrupt`).
- `main.py` in chapters 14 and 15 takes one question per run: a reflection run can make a dozen model calls and the
  gateway allows 20 a minute.
- Seven playing diagrams, seven notes pages, four photos (Shakey, a 1943 library desk, a Teletype Model 33, Barbara
  Liskov), one AI-track node.

## 23 November: LangGraph, Part 2 (persistence and people)

- Six chapters, twelve tasks, every output captured through the gateway: checkpointers and threads (one thread per
  phone, kept in SQLite across processes; the model also invented "a crew is still working" and ignored brown water,
  and the lesson says memory is not facts), long chats (the same six messages trimmed and summarised: the trimmed chat
  forgot the address, the summarised one read it back; the summary also bent a fact), durable execution (a retry
  policy for a flaky SMS gateway; a crashed job resumed with `invoke(None, config)`, and the start-over version booked
  the crew and the Rs 18,000 parts twice, for real), interrupts (big repairs wait for the engineer across processes;
  the approval node visibly runs twice; the brief invented "frequent leaks" as a reason), time travel (a rust complaint
  mis-triaged by the rules, its history, and a correction that branches from the step after triage; `as_node="route"`
  was tried and fails with KeyError, as the lesson says), and stores (a reply language kept across threads per phone,
  and crew notes searched by meaning).
- Seven playing diagrams, six notes pages, five photos (an IBM System/360, the Central Telegraph Office in Kolkata, the
  first Type G loom, a flight data recorder, a Rolodex), one AI-track node.

## 23 November: LangGraph, Part 1 (thinking in graphs): a new AI course on Harsh, a water board's repair desk

- New lab `langgraph` (image `labbox/langgraph:v1`, built on `labbox/langchain:v1` with LangGraph 1.2.24 pinned).
  Running project: **Harsh**, the complaint-to-repair desk of the fictional Ujjwal Nagar Water Board. Checks are
  pytest with the fake OpenAI server from the LangChain lab, about a second a chapter.
- Six chapters, twelve tasks, every output captured through the gateway: a first graph and its stream of steps,
  reducers (a log that grows; severity that never goes down, so brown water near a hospital stays urgent), branches
  and a spelling retry loop with a limit, model nodes (four messy complaints triaged right, including Hinglish; the
  reply to "my children drank it" had no health advice, and the lesson says that belongs in code), the workflow
  patterns (a parallel join; a grader that rejected a notice for the right reason, then passed one that missed the
  area names), and `Send` and `Command` (a storm night: five triages in one step; urgent dirty water was scheduled for
  tomorrow because `plan` only checked the cost).
- Six playing diagrams, six notes pages, six photos (an overhead water tank in Raichur, Euler, Konigsberg on the
  Pregel, Lillian Gilbreth, Dijkstra, a 1900s mail sorting room), a cover from the LangGraph logo, one AI-track node.

## 23 November: LangChain, Part 5 (production): the course is complete

- Six chapters, twelve tasks, every output captured through the gateway: built-in middleware (an opt-in tool-error
  handler, a 5-call limit, a thread summarised once it passed 8 messages), custom middleware (a prompt per member:
  Ravi answered in Marathi, Asha in English; an audit of every tool call), guardrails (Aadhaar numbers masked to
  `****1176` by a custom detector; a 717-character message refused with no model call; the "block" strategy turned out
  to raise an error, and the lesson says so), human in the loop (the manager edits, approves and rejects real
  bookings), evals (a golden set scored 67% and a judge model found two real bugs: the half 50-crate rule and a missed
  joining fee), and the capstone (FastAPI with tools, the fixed rule book, PII masking, approvals, and long-term facts
  per member that reached a new thread).
- The capture account's daily budget ran out mid-part; the owner approved raising it for this session (backend started
  with LLM_DAILY_TOKENS=300000 and LLM_RPM=60 in its environment only, restored afterwards; backend/.env untouched).
- Two diagrams (middleware around a run, a booking waiting for the manager), six notes pages, four photos (Xerox PARC,
  a two-key vault lock, Kent Beck, onion grading), two AI-track nodes. LangChain: 27 chapters, 54 tasks, about 19
  hours, 13 real photos.

## 23 November: LangChain, Part 4 (knowledge and MCP)

- Five chapters, ten tasks, every output captured through the gateway: documents and chunking (a plain-Python loader,
  because `langchain-community` is being retired; the splitter left the heading "Cold storage" alone and cut the
  50-crate rule in half), vector stores (real cosine scores, 0.6 for matches and 0.09 for France; the 0.3 threshold also
  dropped a right answer at 0.298), RAG as a tool (three real failures shown: the agent never searched, then searched
  for one word, then answered wrongly from half a rule), retrieval quality (a golden set; titled chunks raised hit@1
  from 75% to 88%; splitting at sentences kept the rule whole; a naive query rewrite mistranslated the Marathi question
  and a better prompt fixed it), and MCP (a FastMCP server and LangChain's `MCPAdapter`, beta).
- The co-op's rule book (five files); the fake OpenAI server reads token ids and has more keywords.
- Two diagrams (agentic RAG, MCP), five notes pages, two photos (metal type for chapter 2, Cranfield's library), one
  AI-track node.

## 23 November: LangChain, Part 3 (agents)

- Seven chapters, fourteen tasks, every output captured through the gateway: an agent loop by hand (two tool calls in
  one turn), `create_agent` (the garlic question needed no tool; we found that a tool's exception stops a
  `create_agent` run and that the default recursion limit is 10,007, and the lessons say so), tools with docstrings and
  `ToolRuntime` context (logged in as Ravi, "I am actually M-221" still got Ravi's 40 crates), structured output
  (a strict `Literal` turned garlic into an onion booking; an "other" choice fixed it), images (a real downy mildew
  photo was called "powdery mildew" with fungicide advice until a rules message sent members to the agronomist; one
  photo cost 8,697 tokens), short-term memory with a checkpointer and one thread per member, and streaming an agent's
  steps and words (the first version printed every step at the end; it now reports each one as it arrives).
- Two diagrams (the agent loop, memory threads), seven notes pages, three photos (the IBM 701 for chapter 1, a slide
  rule, Alexis Millardet), two AI-track nodes.

## 23 November: LangChain, Parts 1 and 2 (a new AI course: Navin, a farmers' co-op help desk)

- New lab `langchain` (image `labbox/langchain:v1`: LangChain 1.5.2, LangGraph 1.2.24, OpenAI SDK 3.57, all 109
  packages pinned and installed offline). Syllabus from docs.langchain.com plus a scan of what LangChain Academy,
  DeepLearning.AI, Udemy, Coursera and freeCodeCamp teach; owner chose two labs (LangChain, then LangGraph) and the
  names Navin and Harsh.
- Part 1 "How language models work" (4 chapters, plain Python): rules against a learned threshold (8 mm), tokens with
  tiktoken (English 7, Devanagari 8, Marathi in English letters 11), real 256-dimension embeddings ("kanda bhav" found
  the onion rate with a cosine of only 0.155), softmax and attention.
- Part 2 "Calling a model" (5 chapters): raw HTTP (the gateway's real request log), the OpenAI SDK (a real hallucination:
  "No, we do not store tomatoes"), init_chat_model and messages, temperature and streaming (first piece after 769 ms),
  an honest prompt with facts ("I don't know" for garlic) and the cost of each answer.
- Checks are pytest with a fake OpenAI server (`tests/common/fake_openai.py`), about a second per chapter.
- Cover with the real LangChain mark (Simple Icons, CC0), colour #4fd1a5, the nested-oval AI circles, two more playing
  diagrams, nine notes pages, four photos; two AI-track nodes; `test_test_lab` includes the lab.

## 23 November: lesson images 11 times lighter

- The handwritten-notes pages were saved exactly as the image service returned them, about 2 MB each. 47 images over
  400 KB (30 LangChain4j notes, 15 Spring AI, one Go, one Spring) are now WebP quality 80: 82 MB down to 7 MB, the
  handwriting still sharp. A recap page now loads about 180 KB instead of 2 MB.
- `tools/authoring/notes.py` saves new pages the same way, so this does not come back.

## 23 November: LangChain4j, more photos and diagrams (owner: "it will be better as the lab is large")

- Six more real photos (Tomas Mikolov, Douglas Crockford, telephone switchboard operators in 1915, Facebook's
  Prineville data centre, a library card catalogue, a level-crossing gate in Kerala): 18 in all. One candidate (a
  Great Indian Peninsula Railway ghat, 1860s) was left out: its licence is "no known restrictions", not one of ours.
- Six more playing diagrams, each with this course's real numbers: one streamed answer (905 ms, 2103 ms), a sliding
  memory window, an MCP client and a stdio server, one embedding-store search (0.712, threshold 0.7), guardrails
  around one call, and the supervisor's real plan (420, then 840): 18 diagrams in all.

## 23 November: nested-oval diagrams (owner: "wasn't this better as a Venn diagram animation?")

- A new playing diagram, `SketchNested` (`frontend/src/lesson/Sketch.tsx`): sets inside sets drawn as hand-drawn
  ovals, lit from the biggest to the smallest with Play, Back and Next; the current oval is outlined and bold, the
  ones not reached yet stay faint; one soft colour per depth, in both themes. LangChain4j chapter 1's "AI, machine
  learning, deep learning, generative AI, LLM" now uses it instead of a list.
- Browser test `e2e/nested-diagram.spec.ts` (27 browser tests).
- Full run: 280 backend tests on Postgres and Redis; 27 browser tests on 4 workers (two flaky under load, green on
  rerun).

## 23 November: LangChain4j, Part 5 (production and agents): the course is complete

- Part 5, "Production and agents" (6 chapters, 12 tasks), every model output captured through the gateway:
  - guardrails: an input guardrail that refuses questions over 300 characters before any token is paid for, and an
    output guardrail that removes mobile numbers (the real answer without it repeated "98220 12345");
  - observability: a `ChatModelListener` counting calls and tokens, and a golden set of six questions; removing the
    "I don't know" sentence from the prompt made the model invent "the Ghat Express does not offer wi-fi" (83%);
  - agents (`langchain4j-agentic`): a classifier agent with an output key, and a sequence with a reply writer;
  - workflows: a conditional route to three desk agents and a scored review loop capped at three rounds; three jobs
    took 11 model calls, and the gateway's rate limit (20 a minute) stopped the first attempt;
  - a supervisor over a fare agent and a date agent: its first real summary said two adults pay 420 (the fare for
    one); `supervisorContext` fixed it (840), and the lesson says why a tool is the sturdier fix;
  - the capstone, a Spring Boot app with tools, RAG, memory, guardrails, a listener and answers with sources; a real
    bug found on the way: input guardrails see the message after RAG adds the rules, so the capstone's guard measures
    `userMessageTemplate()`.
- Two more playing diagrams (a sequence, a routed review), six notes pages, two AI-track nodes.
- LangChain4j now has 30 chapters, 60 tasks, about 22 hours.
- Seven more real photos (Weizenbaum, Gosling, Lonavla station, a Teletype Model 33, Kalman, an IBM flowchart
  template, the Konkan Railway): 12 in all, so the course is at the full standard.

## 23 November: LangChain4j, Part 4 (tools, MCP and knowledge)

- Part 4, "Tools, MCP and knowledge" (6 chapters, 12 tasks), every model output captured through the gateway:
  - tools: a Java date tool fixed chapter 15's wrong Saturday (the model called `nextDate` and `fare` in one reply);
  - an MCP client for the reference filesystem server (Node.js, pinned, offline in the image): with all 14 tools the
    model searched file names and wrongly said there were no notices (1,222 tokens a call); filtered to two reading
    tools it found the track work (305 tokens);
  - our own MCP server in Java (`langchain4j-community-mcp-server`), with a real misleading timeout whose cause was the
    classpath under `exec:java`;
  - embedding stores with OpenAI embeddings: LangChain4j scores are (cosine + 1) / 2, so the 0.5 threshold matched
    "capital of France"; 0.7, chosen from real scores, does not;
  - RAG over five rule documents (the real augmented prompt is quoted; for wifi the retriever brought only a heading,
    and the "answer only from the information" instruction kept Setu honest);
  - a local model through Ollama (Qwen 2.5 0.5B, captured on this machine, Ollama stopped again) and `RoutingChatModel`.
- The fake OpenAI server's toy embeddings use railway keywords.
- Two more playing diagrams (a tool call, RAG), six notes pages, two AI-track nodes.

## 23 November: LangChain4j, Part 3 (AI Services)

- Part 3, "AI Services" (6 chapters, 12 tasks), every model output captured from gpt-4o-mini through the gateway: an
  AI Service as an interface implemented by a proxy (`jdk.proxy3.$Proxy28`), instructions from a resource file with
  `@SystemMessage(fromResource = ...)`; prompt templates with `PromptTemplate.apply` and `@UserMessage`/`@V`; structured
  output into a record and an enum with strict JSON schemas (the real schema is quoted, and the model's real wrong date,
  a Thursday for "this coming Saturday", leads to tools); streaming with a handler and a `TokenStream` (first piece
  after 905 ms, all after 2103 ms); chat memory, shared and per passenger with `@MemoryId`; and Setu as a Spring Boot 4
  web API with `@AiService` and `POST /chat`.
- The check runner names the cause when the Spring app cannot start for lack of an `@AiService` bean.
- One more playing diagram (inside an AI Service), six notes pages, two AI-track nodes.

## 23 November: LangChain4j's cover uses its real logo

- Owner: "use LangChain4j's real logo". The cover now shows LangChain4j's own parrot logo (from the project's Apache 2.0
  repository, `tools/logos/langchain4j.svg`) on a deep green, credited to the LangChain4j project; the lab's accent
  colour follows the logo's orange.

## 23 November: LangChain4j, Part 2 (calling a model from Java)

- Part 2, "Calling a model from Java" (6 chapters, 12 tasks), every model output captured from gpt-4o-mini through the
  gateway with a separate author account: a chat completion over Java's own HttpClient (with a real HTTP/2 upgrade error
  and its fix), the official OpenAI Java SDK (whose first real answer invented two trains), the first LangChain4j app
  (`OpenAiChatModel` behind the `ChatModel` interface, system and user messages), parameters (temperature 1.5 against
  0.0, a 20-token limit ending in finish reason LENGTH), open and closed models and hallucinations (without the
  timetable the model said the 7:15 leaves at 6:00 and that a Tuesday-less train runs on Tuesdays; with it, every
  answer was right, and it said "I don't know" about wifi), and token usage turned into a yearly bill.
- The fake OpenAI server used by the checks also records each request's Authorization and Content-Type headers.
- One more playing diagram (a model call through the gateway), six notes pages, two AI-track nodes.

## 23 November: LangChain4j, Part 1 (a new AI course: Setu, the help desk of a hill railway)

- New lab `langchain4j`, built from the owner's syllabus (the Telusko LangChain4j video's chapter list) and the
  official documentation at docs.langchain4j.dev, at LangChain4j 1.24.0. Running project: **Setu**, the passenger help
  desk of Sahyadri Rail, a fictional hill railway from Pune through the Western Ghats. 30 chapters are planned in five
  parts (`HANDOFF.md`); this commit is Part 1.
- Part 1, "How language models work" (6 chapters, 12 tasks), in plain Java with nothing calling a model: rules versus a
  threshold learned from examples; a neuron trained with Rosenblatt's perceptron rule (and why it cannot learn XOR);
  a bag of words and a bigram model that writes station announcements; tokens counted with gpt-4o-mini's real tokenizer
  (Marathi takes twice the tokens of English) and a context window; embeddings from a real model running inside the
  program (BGE small, offline) with cosine similarity and search by meaning; softmax with temperature and attention
  weights. Every output in the lessons was captured from the real programs.
- New image `labbox/langchain4j:v1` (Java 21, an offline Maven repository with LangChain4j, the OpenAI Java SDK, agents,
  MCP, easy RAG, Ollama and the Spring Boot 4 starters; Node for the filesystem MCP server; the local embedding
  model's tokenizer cached in the image). The image pre-fetches each chapter's exact dependencies.
- Checks are JUnit tests copied into each chapter's project; from chapter 7 on they use a fake OpenAI server.
- 5 real photos (the Bhor Ghat railway, Alan Turing, the Mark I Perceptron, Andrey Markov, the transformer), 6 playing
  diagrams, 6 handwritten notes pages, two AI-track nodes.
- The cover uses the Java logo for now: LangChain4j's own logo shows a cup of coffee (owner to decide).

## 23 November: the AI tutor uses OpenAI; Ollama stopped to free memory

- Owner: "I am not using Ollama in the AI tutor, use OpenAI", and "do all the required to free up memory".
- `LLM_MODELS` now maps every alias to OpenAI: `lab-chat`, `lab-chat-smart` (the tutor and the design-review
  grader) and `ai-chat` to gpt-4o-mini; `lab-embed` and `ai-embed` to text-embedding-3-small. Budgets and the
  request log are unchanged. Checked: a real tutor answer came back from gpt-4o-mini through the gateway.
- Editor ghost-text completion (`lab-code`) is off: it needs a fill-in-the-middle model, which gpt-4o-mini is not.
- The Ollama container is stopped and no longer starts at boot (`scripts/ollama.sh` brings it back).
- The privacy policy now says that the tutor, design reviews and AI labs send the question and code to OpenAI
  through our gateway, with no name or email.
- Memory on the laptop: 30 lab machines left by browser tests stopped, Ollama stopped, old temp files removed
  (`/tmp` lives in RAM here). Available memory went from 2.6 GB to 6 GB.

## 23 November: the dashboard shows labs by category

- `/labs` groups the lab cards by category, in the owner's order: AI, Languages, Frameworks, System design,
  Databases, DevOps, then Cloud and AWS (shown as "coming soon" until they have labs). Chips at the top jump to
  a category and show how many labs it has; inside a category, full courses come first. Browser test:
  `e2e/categories.spec.ts`. A trial "paper notes" look was built, shown and removed at the owner's request.
- The drink rewrite also renamed Dabba Express (Express and Python collections) to Thali House, a cloud kitchen,
  and fixed a Spring Boot check that compared merchant names without spaces.

## 23 November: no drinks anywhere (owner: "yes rewrite the drink examples")

- Every drink example is rewritten, in all 13 labs that had one, the app, the drills, the lab templates and the specs.
  Replacements keep the same length and the same alphabetical place, so sorted output, padded columns, slices and
  quoted outputs stay true without recapturing:
  - Spring Boot: Mango lassi becomes Mango kulfi, Filter coffee becomes Fruit custard, Rose milk becomes Rasmalai
    (SKUs KUL-1, CUS-1, RAS-1), the `drinks` category becomes `sweets`, Brew Point becomes Book Point.
  - Python, JavaScript, Go and Java from zero, Redis: juice becomes jelly, milk becomes mint, coffee becomes cookie.
    Java's printed HashMap orders were checked against Java's hashing: unchanged.
  - Go from zero, chapter 8: the UTF-8 example "café" becomes the name "José" (same bytes: 5 bytes, 4 runes, the
    accent at byte 3); `cafe.go` is now `jose.go`, its output was rerun in the lab image, and the chapter's notes
    page was redrawn and checked letter by letter.
  - Small labs: Ravi's Tapri (a tea stall) becomes Ravi's Snack Corner (FastAPI, JavaScript inside out), Tapri
    Counter becomes Dosa Counter, Brew Point (a coffee chain) becomes Book Point, a bookshop (Java collections, rate
    limiter, Postgres transactions); the Postgres labs' database `tapri` is now `shop` (a learner who already
    opened one of them needs Reset lab); the ai template's barista bot is a bookshop assistant.
  - App: the home page tour, the login terminal, a drill, the CLI help, and the tests that quoted the old text.
- Java from zero's history now says the name Java was "borrowed from the island of Java in Indonesia".
- Left on purpose: the SQL task id `q_paid_coffee` (learner progress is stored under it), and the owner's spec files.

## 23 November: the full standard and how courses are made, written down

- `COURSE_PRODUCTION.md` (new): how a LabBox course is built, in 12 steps from the syllabus to the commit, the
  way the ten full courses were built: deciding plain or story and the running project (and the banned
  examples), following the official docs, the lab folder and its offline image, the chapter projects and
  their TODOs, the hidden checks, writing the chapters, capturing every output for real (AI output through
  the gateway with a separate author account and its own budget), photos from Wikimedia Commons, playing
  diagrams, the handwritten notes and how to check them, cover and track, the tests, and the records.
- `tools/authoring/` (new): the helper scripts that until now lived only in a session's scratchpad, cleaned
  up and with no hard-coded paths: `commons_search.py`, `commons_fetch.py`, `insert_photos.py`,
  `add_diagrams.py`, `notes.py`, `author_token.py`, `capture.sh` (a capture machine from the lab's image) and
  `runcheck.sh` (one chapter's fresh checks on the starter or solution).
- `CONTENT_STANDARD.md`: the full standard as one list at the top (what every course has, and which course to
  look at); course length, history per chapter, measured speed and money, and official references added to
  section 1; the drink examples it still held up as good examples replaced.
- `ROADMAP.md`: a table of all 18 labs (chapters, tasks, hours, running project, photos, standard), what is left
  per lab (the eight short labs, the drink words still in older examples, by lab), the AI track's first course,
  and current pick-up instructions.
- `HANDOFF.md`: cut to a short resume note (state, what waits for the owner, how to start, how each full
  course is checked, ideas, flaky tests); the older file-by-file notes stay in git history and this changelog.
- `README.md` and `AGENTS.md`: point to the new guide; the chapter-format example no longer uses Dabba Express,
  and the cover examples no longer use a coffee stall.

## 23 November: Spring AI, Part 4 (pictures, evaluation, guardrails, cost, agents, Atlas goes live): course complete

- Owner, going to sleep again: "please finish this spring ai completely". Part 4, Beyond text, and production (6
  chapters, 12 tasks), following the official reference:
  - Pictures in, words out: a question and a photo in one message, and a photo turned into a record with a closed list
    of exhibits and an honest "none". Measured: one 800 by 600 photo cost 25,596 input tokens with gpt-4o-mini; shrunk
    to one 512 pixel tile (a provided `Photos.shrink`), 8,595. The photos learners send ship in the project, credited.
  - Evaluation: a golden set of 15 questions and a retrieval hit rate (real: 10 of 15, each miss explained), then
    `RelevancyEvaluator` as a judge on a fresh `ChatClient` (it rightly flagged the useless answer to a broad question).
  - Guardrails: prompt injection's history, three real attacks (resisted, but with over-refusals), a length-limit
    advisor returning a `GuardrailRefusal`, `SafeGuardAdvisor` as a privacy guard, and a real bypass of its word list.
  - Cost, speed and metrics: usage metadata priced per answer (about 95 tokens in, 0.003 to 0.005 US cents), Actuator
    and `gen_ai.client.token.usage` (the untagged total counts tokens twice: filter by type).
  - Workflows and agents, after "Building Effective Agents": routing (three right desks) and a write, review and
    rewrite loop that always ends. Real: the reviewer rejected a 32-word label as "46 words", so counting belongs in Java.
  - Atlas goes live: every piece in one `ChatClient` behind a lobby screen page (a second preview). Real: a follow-up
    ("And when did it land there?") was refused because retrieval found nothing; the lesson teaches query rewriting.
- The course is complete: 20 chapters, 40 tasks, about 16.5 hours. Every quoted model output came from the real model
  through the gateway, within the author account's daily budget (it stayed on; the last captures waited for midnight UTC).
- Photos (a Foucault pendulum, a prism, a Rajasaurus skull cast, a steam engine, hallmarks, a ghat road, an electricity
  meter, a 1907 switchboard, Bengaluru's Visvesvaraya museum), notes on all 20 recaps, 6 more playing diagrams, three
  more ai track nodes.

## 23 November: Spring AI, Parts 2 and 3 (memory, tools, MCP, embeddings, vector stores, ETL, RAG)

- Owner, going to sleep: "please finish complete spring ai. and fyi, spring ai has different logo". The syllabus
  follows the official reference (docs.spring.io/spring-ai/reference, 2.1.0), so the course moved to **Spring Boot
  4.2.0 and Spring AI 2.1.0** (Part 1's text and projects updated: the timeline, the structured output deep dive).
- Part 2, Conversations and tools (5 chapters, 10 tasks): session memory with the new Session API (per visitor, a
  turn-count compaction window), tools (`@Tool`, with the real date mistake the model made and the `nextDay` tool that
  fixed it), tools you can trust (tool call confirmation, a deny message the model cannot embellish, identity in the
  `ToolContext`), advisors (a usage counter and a language advisor, with real Marathi and Hindi answers), and MCP
  (Atlas's tools served over Streamable HTTP, called by a real MCP client in the check).
- Part 3, Knowledge (4 chapters, 8 tasks): embeddings and cosine similarity (by hand, then in Java), a vector store with
  real similarity scores and an honest miss, the ETL pipeline (Markdown reader, token splitter: the miss fixed by giving
  the visitor card headings), and RAG with sources. Every threshold was set from real measured scores.
- The museum's 12 exhibit cards are real science (Foucault's pendulum, Mangalyaan, Chandrayaan-3, Rajasaurus...).
- LLM gateway: embeddings have their own limits (`LLM_EMBED_RPM` 300, `LLM_EMBED_DAILY_TOKENS` 500,000), because
  `SimpleVectorStore` embeds one document per request and hit the 20-a-minute chat limit at start-up.
- The Spring AI logo (a leaf in a brain) replaces the Spring leaf on the cover; brand colour `#7eb050`.
- Photos (Samuel Parris's 1817 journal, a reading room desk, a cheque signed by Dickens, the Fort Augustus locks,
  USB-C, Mercator's 1569 map, the Graz subject catalogue, the Plantin-Moretus presses, an open book), handwritten notes
  on all 14 recaps, 10 more playing diagrams; the ai track has six Spring AI nodes.

## 23 November: Spring AI, Part 1 (a new course: Atlas, the museum guide)

- Owner, going to sleep after Linux: "once done, move to Spring AI". OpenAI is the course's model, only through the
  LLM gateway: two new aliases, `ai-chat` (gpt-4o-mini) and `ai-embed` (text-embedding-3-small), added to the default
  `LLM_MODELS`; the tutor and other labs stay on Ollama. The key stays in `backend/.env`; budgets and logs apply.
- New lab `spring-ai` (track `ai`): Java 21, **Spring Boot 4.0.10 and Spring AI 2.0.3** (the current major line; 2.1.0
  was four days old), every library in an offline Maven repository in the image. The running project is **Atlas**,
  the visitor guide of a fictional science museum in Pune. One Maven project per chapter, like the Spring Boot course.
- Part 1, First steps (5 chapters, 10 tasks): why AI in your app (LLMs, tokens, ELIZA to ChatGPT to Spring AI, what
  answers cost), prompts (system prompts and templates, with the real failures of a first-draft prompt), options and
  token usage, streaming with server-sent events, structured output into records (including the real "bare list"
  failure and its fix). Every model answer quoted in the lessons came from the real model through the gateway.
- Checks never call a model: hidden JUnit checks start a fake OpenAI-compatible server, point the learner's app at it,
  and grade the requests the app sends (system prompt, options, schema, streaming) and how it handles the replies.

## 23 November: Linux on call rewritten to the full standard (15 chapters, Tara)

- Owner's order after Git: Linux, then a new Spring AI course. The old course was 2 chapters and 5 tasks about a lunchbox
  delivery company; at the owner's request (never Dabba Express, nothing that resembles the Chai aur Code platform)
  it now follows **Tara**, a small radio telescope observatory near Pune whose Linux server records the sky every
  night. 15 chapters, 31 tasks, about 11 hours. The old ids (`01-reading-logs`, `02-disk-and-permissions` and their
  five tasks) are kept, as chapters 5 and 9.
- Part 1 Starting out: why Linux (Unix 1969, GNU 1983, Linus Torvalds 1991, why servers run it and what it saves),
  files and folders with globs, reading files and man pages, pipes and redirection. Part 2 Everyday tools: logs with
  grep and awk, find and grep -r, users and permissions, processes and signals, a full disk (a deleted file that is
  still open, shown for real with lsof). Part 3 Automating: scripts in strict mode (the 2015 Steam `rm -rf` accident),
  loops with dry runs, the environment and PATH. Part 4 Servers: networking with ss and curl, systemd units and cron,
  and a capstone on the night of a lunar eclipse (three planted faults, then a watchdog).
- Live checks (read-only workspace); scripts run in scratch copies on inputs the learner has never seen: a stop.sh is
  tested on real processes (one ignores TERM, and pkill -f stopping itself is caught), a background job must survive a
  hang-up, a health check must say DOWN for a 500, a closed port and a slow answer. The lab image now has man pages,
  tree, lsof, ss, jq, htop, psmisc and nc. Every quoted output was captured on the lab machine (systemctl status from a
  real Ubuntu server).
- Real photos (Ken Thompson and Dennis Ritchie, a young Linus Torvalds, Jocelyn Bell Burnell in 1967, a radio
  telescope near Pune, the IBM 350 disk, a 1786 ship's log, a Jacquard loom and more), handwritten notes on all 15
  recaps, 11 playing diagrams; the devops track has five Linux nodes.

## 22 November: Git without fear rewritten to the full standard (14 chapters, Trails)

- Owner's order: Git, then Linux, then a new Spring AI course (OpenAI as its model). For Git: "you decide best. It
  should be world class at the same time easy to understand". The old course was 2 chapters and 5 tasks about a
  coffee shop; it is now 14 chapters, 28 tasks, about 10 hours, around **Trails**, a small website about treks in
  the Sahyadri hills, written by Asha, Ravi and Meera. The old ids (`01-commit-branch-merge`, `02-undo-without-fear`
  and their five tasks) are kept, retitled.
- Part 1 Starting out: why version control exists (BitKeeper, Linus Torvalds in April 2005, Junio Hamano, every copy
  a full copy), commits and the staging area, reading history (log, show, blame, log -S), branches and merging,
  merge conflicts. Part 2 Undo without fear: undoing local work (restore, amend, reset), undoing shared history
  (revert, the reflog), stash and clean. Part 3 Working with others: remotes (a rejected push, handled), a pull
  request end to end, rebase and squash, what is inside .git (blobs, trees, commits, a hash computed with sha1sum).
  Part 4: good habits (.gitignore, annotated tags) and a capstone (clean a leaked file from unpushed history, then
  merge, tag and push a release).
- Every chapter has its own practice repository, built by its setup with fixed authors and dates, so every learner
  gets the same hashes; chapters 7, 9, 10 and 14 add a bare "server" repository. The check reads the repositories with
  read-only git commands; typical mistakes (deleting a secret in a new commit, markers left in, a lightweight release
  tag, `git clean -fd` taking a keeper, an unpushed revert) get their own messages. Every output quoted in the
  lessons was captured from the lab image (git 2.43).
- 10 real photos (Rajmachi fort, Linus Torvalds, a Domesday Book page, Darwin's 1837 tree sketch, a merge sign, the
  Svalbard seed vault, Proust's corrected proofs, a fingerprint card, Nagpur's Zero Mile Stone, a mountain rescue
  team), handwritten notes on all 14 recaps, 11 playing diagrams; the devops track lists the new chapters.

## 22 November: SQL from zero rewritten to the full standard (14 chapters, Safar)

- Owner: "once redis is finished, start with SQL". The old course was 2 chapters and 4 tasks about a tea and coffee
  stall ("Tapri Counter", database `tapri`). It is now a full course on a new running project, **Safar**, a bus
  ticket booking app (8 cities, 16 routes, 16 buses, 480 trips, 2,000 passengers, 12,005 bookings in November
  2026), in a database called `safar` (the setup creates it on machines that only have the old one).
- 14 chapters in four parts, 28 tasks, about 10.5 hours; the old ids (`01-select-and-where`, `02-group-by`) and
  tasks (`q_paid_coffee`, `q_count_refunds`, `q_revenue_by_outlet`, `q_top_item`) are kept, retitled.
  Part 1 Starting out: why databases exist (Codd, SEQUEL, Oracle, Stonebraker's Postgres), asking for rows,
  sorting and shaping, text, dates and NULL. Part 2 Many tables: joins, totals, subqueries and CTEs, window
  functions. Part 3 Changing data: tables and constraints, changing data safely (the missing WHERE, inside a
  transaction), transactions (two sessions, all or nothing). Part 4 Fast and safe: indexes measured with EXPLAIN
  ANALYZE (two million searches: 84 ms to 0.7 ms, and what that is worth in CPU), designing tables
  (normalising operators), and a capstone report.
- Every output quoted in the lessons was captured from the lab's Postgres 16. Each chapter has its own folder;
  query tasks are checked against a reference query (order-sensitive when the task asks for an order); tasks that
  change data are checked from the database's state, with rule tests run inside a transaction that is rolled
  back. Typical mistakes get their own messages (wrong order, unnamed column, one index per column, deleted
  instead of cancelled).
- 9 real photos (an MSRTC Shivneri coach, Don Chamberlin, Michael Stonebraker, an Indian Railways reservation chart
  board, an 1870 railway map of India, an IBM 407, Luca Pacioli, the index of a 1655 atlas, Bradshaw's 1840 railway
  guide), handwritten notes on all 14 recaps, a playing left-join diagram, traces for GROUP BY and running totals.
  `test_focus.py` follows the new layout; `test_progress.py` finds a task without a card in any lab.

## 22 November: Redis in practice revamped to the full standard (17 chapters, Basket)

- Owner, going out: "revamp redis to the full standard ... why redis came, what was the problem, how much money it
  can actually save in a high performance application, performance impact ... real images, handwritten images,
  animations, tables, and much more", and "remember this for every lab". Built without stopping, as asked.
- A new running project, **Basket**, a 10-minute grocery delivery app in Pune (two dark stores, a slow catalogue
  service at 1.5 s and Rs 0.10 a call), replaces the Brew Point coffee shop: no drinks anywhere.
- 17 chapters in three parts (Starting out, Redis in an app, Redis in production), 39 tasks, about 13 hours. Every
  old chapter id and task id is kept; numbering is by position. Four new chapters: 1 Why Redis exists (the latency
  ladder, memcached and LLOOGG, Google's half second, Stack Overflow's 5.8 billion Redis hits in 2.8 hours against
  505 million SQL queries in 168 hours, what a hit rate is worth in money, `redis-cli --latency` and
  `redis-benchmark`; tasks `measure_latency`, `measure_redis`), 8 What the cache saves (hit and miss counters and a
  `/savings` report in seconds and rupees, about 124 bytes per cached price measured; tasks `hit_counter`,
  `savings_report`), 9 The stampede (`stampede_lock` moved here, new `jitter_ttl`), 13 Measuring Redis (throughput
  four ways, Big O, `INFO commandstats`, the slow log read correctly; tasks `slow_key_found`, `slowlog_config`).
- Every other chapter rewritten in the curiosity-first teacher's voice, every quoted output captured from the lab
  image (1.5 s to under 1 ms on the learner's own app, a coin race at minus 1,500, 30 catalogue calls to 1).
- App chapters each have a folder (`06-redis-from-python/` to `11-locks/`, `17-capstone/`) with their own app,
  plus small scripts to see each bug (`compare.py`, `stampede.py`, `race.py`, `book_race.py`). The check runs only
  the chapter's tasks (`LABBOX_TASKS`) and names the folder to start; a 404 from another chapter's app says so.
  `solution/apply.sh` serves every chapter's solution from one combined app.
- Fixes found on the way: the coin race now fails the starter every time (a 100 ms payments check), the slow log
  holds three entries with the slowest one oldest, chapter 14 seeds its own carts for the "deleted too much" check.
- 15 real photos, each on the step that teaches its idea: Salvatore Sanfilippo and Brad Fitzpatrick (history),
  Grace Hopper's nanosecond wires (the latency ladder), an open hard disk, an hourglass (expiry), the Augusta
  leaderboard (sorted sets), a log cache in Alaska (where the word cache comes from), wildebeest crossing the Mara
  (the stampede), a Stockholm turnstile (rate limits), a Tyer's tablet instrument (one token, one train: locks),
  Edison's stock ticker (streams), a memory module, a flight data recorder (the append-only file), Wikimedia's
  servers (replication) and Apollo 9 Mission Control (the capstone). Wikimedia rate-limited two originals; real
  thumbnails (and, for Hopper, the Navy's own photo of the wires) were used instead. A handwritten notes page on
  all 17 recaps, every line checked.
- Eight new playing diagrams (latency ladder, hit rate savings, one command at a time, cache-aside, stampede, lock,
  slow command, eviction); the old Redis diagrams relabelled for Basket. Tests moved to the new layout
  (`test_focus.py`, `test_tutor.py`, `chapter-focus.spec.ts`, `editor.spec.ts`); the databases track lists the new
  chapters.

## 22 November: real photos spread through every course (10 to 15 each), starting with Spring Boot

- Owner: photos sat at the start of each lab and almost vanished in the middle and the end. New rule: 10 to 15 real,
  credited photos per lab, spread through the whole course, each on the step where its idea is taught, never filler.
- Spring Boot: 2 photos became 12. Tim Berners-Lee (chapter 0), Douglas Crockford for JSON (3), Roy Fielding for REST
  and a 1975 telephone switchboard for the DispatcherServlet (10), the IBM 350 RAMAC disk (19), a library card
  catalogue for paging (22), the Enfield bank of the first cash machine for transactions (23), a crash test dummy
  for tests (25), the Belgica's ship's log for logging (27), an Enigma machine for security (28). No freely licensed
  photo of Rod Johnson exists, so his story stays in the text.
- Python from zero, 7 to 14: Ada Lovelace (functions), a Jacquard loom (loops), the Rosetta Stone (strings), a jukebox
  (lists), an IBM card sorter (sorting by key), the Mars Climate Orbiter (raise), Margaret Hamilton (testing).
- Java from zero, 7 to 12: a blueprint (classes), Ariane 5 (an unhandled exception), punched-card storage (files), a
  container ship (packages and jars), Hubble's mirror (who tests the tests).
- JavaScript from zero, 5 to 10: the Patriot clock drift (0.1 in binary), upper and lower type cases (toUpperCase),
  Hollerith's tabulating machine (counting), Ford's assembly line (chaining methods), a NASA wind tunnel (testing).
- Go from zero, 5 to 11: an odometer rolling over (int8), a lottery machine (random map order), a signpost (pointers),
  travel adapters (interfaces), matryoshka dolls (wrapped errors), the Tacoma Narrows Bridge (testing).
- Owner, same evening: photos at the bottom of a long step were easy to miss (the Rosetta Stone). Each of the 33 new
  photos now sits near the top of its step (median line 8, at most 14), with its lead sentence: after the step's
  first paragraph, or at the very top when that paragraph introduces code, so no example is split from its output.
- Owner asked for an in-depth check: is each photo there because it belongs, or forced to the top? Every real photo
  in the five courses was read with the paragraph before and after it. Seven were moved to sit right after the text
  that sets up their idea: the odometer (Go 3, after the int8 wrap), Hubble (Java 17, after "a test that checks
  lateFee(0)"), the crash test dummy (Spring 25, after "a test that passes no matter what"), Ford's assembly line
  (JavaScript 11, after the walkthrough, no longer between code and its explanation), the lottery machine (Go 10, after
  "made it random on purpose"), the first web server (Spring 1, before "Let's look at one", which now leads into the
  request). The switchboard lead (Spring 10) now introduces the DispatcherServlet itself, and Go 13 uses one picture,
  the dolls, instead of envelopes and dolls.
- Second pass, same question per photo: does its step teach the photo's idea, or was a sentence written to tie it
  on? Two were tied on and moved to the step that teaches them: the Rosetta Stone (Python 7) from the indexing step
  to the top of "Go deeper: characters from every language" (Unicode), and the RAMAC disk (Spring 19) from the
  tables step to the Part 3 opener, "data that survives", after "survive restarts". Ada Lovelace's lead (Python 2)
  now says her program was written once and followed again for every number, which is what the step is about.
- The Mango lassi row in the product tables of Spring 19 and 21 was one space wider than its column; aligned.
- Every photo checked by eye before use (two were dropped: a "pigeonhole" that was a dessert in a teacup, and beanbags
  that did not explain the event loop). Downloads are paced to stay within Wikimedia's rate limits.

## 22 November: Go from zero rewrite, Part 4 "Capstone" (chapter 18); the course is complete

- 18. **Capstone: a depot report** (new, ids `capstone`, `depot_report`, `busiest_depot`): size up `deliveries.csv`
  with `wc` and `uniq -c`, a `Report` struct already designed, a plan in words, line numbers counted through blank
  lines, empty (not nil) results, and a fair tie rule over a randomly ordered map. Checked by `tests/pkg/report`.
- Go from zero: 18 chapters, 36 tasks, about 13.5 hours, in four parts, with three real photos (Ken Thompson and Dennis
  Ritchie, the Gopher, Rob Pike), 18 handwritten notes pages and four playing diagrams. All four language courses
  (Python, Java, JavaScript, Go) are now rewritten in the same curiosity-first style.

## 22 November: Go from zero rewrite, Part 3 "Real programs" (chapters 13 to 17)

- 13. **Errors in depth**: an error wrapped twice and still found by `errors.Is` (`%w` versus `%v`), sentinel errors,
  `defer` running last in, first out.
- 14. **Packages, modules and JSON** (new): `go.mod` and import paths, `json.Marshal` and `json.Unmarshal`, struct tags
  and `omitempty`, a lower-case field JSON cannot see, a wrong-shape JSON error. Tasks `save_manifest` and
  `load_manifest`, checked by `tests/pkg/manifest`.
- 15. **Files and a command-line program**: `bufio.Scanner`, flags must come before file names (run for real), errors
  to `os.Stderr`, and `go run` turning exit code 2 into 1. The summary tool moves from `cmd/summary` to
  `15-files-and-cli/summary` and imports its package by path.
- 16. **Goroutines and channels**: goroutines that vanish when `main` returns, a WaitGroup (900 ms becomes 300 ms),
  channels (new playing diagram `go-channels`), and a real "fatal error: concurrent map writes". Rob Pike's photo
  (Chlor, CC BY-SA 3.0).
- 17. **Testing with go test** (new): `fix_next_stop` red to green, and `test_eta`, a table-driven test that must
  catch three planted bugs (`tests/gotest/`, run with `go test` in a scratch module).
- Five notes pages (chapter 14's regenerated twice: the image model kept writing "Umarshal", so that line is now in
  words). Chapter and task ids kept; the old `cmd` folder is gone.

## 22 November: Go from zero rewrite, Part 2 "Working with data" (chapters 7 to 12)

- The shared root package `till.go` is split in two: `07-slices-and-errors/till.go` (package `till`: `Total`,
  `ParseAmount`) and `10-maps-and-structs/orders.go` (package `orders`: `CountByItem`, `Busiest`), each with its own
  check (`tests/pkg/till`, `tests/pkg/orders`); `cmd/main.go` is gone. Words, slice tools, wallet and shapes move to
  numbered folders, and pointers now come before methods and interfaces. Chapter and task ids kept.
- Each chapter opens with a real puzzle run in the lab image: where Go's exceptions are (errors are values), why
  `len("café")` is 5 (bytes and runes, UTF-8 drawn on a diner placemat), how changing one slice changes another (a
  shared array and `append`), why map order changes every run (random on purpose, so tie rules matter), why a function
  cannot make a parcel heavier (copies and pointers, a nil pointer panic), and how a bike and a van share one loop
  (implicit interfaces, `fmt.Stringer`).
- Six handwritten notes pages, checked letter by letter.

## 22 November: Go from zero rewrite, Part 1 "Starting out" (chapters 1 to 6)

- Same treatment as Python, Java and JavaScript: curiosity-first openings, a running project (**Parcel**, a small
  parcel tracker), a folder per chapter, every output captured in `labbox/go-basics:v1`, credited photos, a notes page
  on every recap, playing diagrams. Chapter and task ids kept.
- Demo programs sit beside each chapter's package with `//go:build ignore`, so `go run demo.go` runs them while the
  package, `go vet` and the checks never see them; each task package has a `run.go` that calls it.
  1. **Your first Go program** (new `hello-go`): why Go exists (a 45-minute C++ build), Ken Thompson and Dennis
     Ritchie (public domain), the Go Gopher (Renee French, CC BY 3.0), `go run`, a panic, and Go refusing an unused
     import and an unused variable (new playing diagram `go-runs-a-file`). Tasks `hello_parcel` and
     `fix_first_errors`, checked by `tests/gorun/check.go`, which runs the learner's programs.
  2. **Functions**: two results at once, the blank `_`, a missing argument caught before running, capital means
     public.
  3. **Numbers and text**: `0.1 + 0.2` is exactly 0.3 as a constant and not as variables, `7/2` is 3, an `int8`
     wrapping to -128, `int + string` refused.
  4. **Decisions**: a shipping price from the top down, `switch` that never falls through, `if 0` refused.
  5. **Loops**: one loop, `for`, in three shapes, and a trace.
  6. **Finding bugs** (new): a real Go panic read from the top (new diagram `go-panic-trace`), labelled prints, a
     tiny `ask.go` instead of a REPL. Tasks `fix_total_weight` and `fix_can_load` (planted bugs).

## 22 November: JavaScript from zero rewrite, Parts 3 and 4 (chapters 13 to 18); the course is complete

- Part 3 "Real programs": 13 **Errors** (one broken saved playlist does not stop the others, the quiet failures
  `NaN` and `undefined`, `?.`, `finally` running before the error leaves); 14 **Classes** (a private `#plays`, the
  lost-`this` surprise run for real, `extends` and `super`); 15 **Promises and async** ("which line prints first?"
  answered 1, 4, 3, 2 with a new playing diagram `js-event-loop`, a forgotten `await`, all at once with
  `Promise.all`); 16 **Files and a command-line program** (new, Ryan Dahl and Node.js, David Calhoun, CC BY 2.0,
  cropped; tasks `read_playlist` and `playlist_cli` with usage line, `File not found` and exit codes); 17 **Testing
  with node:test** (new: `fix_skip` red to green, and `test_duration`, where the learner's own tests must catch three
  planted bugs in `tests/testing/`, run with `node --test`).
- Part 4 "Capstone": 18 the monthly report (`18-capstone/`): size up the file with `wc` and `uniq -c`, a plan in
  words, line numbers kept through blank lines, the real output.
- JavaScript from zero: 18 chapters, 36 tasks, about 13 hours, in four parts, with three real photos, 18 handwritten
  notes pages and four playing diagrams. Chapter and task ids kept.

## 22 November: JavaScript from zero rewrite, Part 2 "Working with data" (chapters 7 to 12)

- Chapters 7 to 11 moved into numbered folders and rewritten curiosity-first around Mixtape, each opening with a
  real puzzle run in the lab image: why one emoji has length 2 (strings), why `[10, 9, 1].sort()` gives
  `[1, 10, 9]` (arrays), how a `const` object can change (objects), why `1` and `"1"` are the same object key and
  what Map and Set do (counting), and the famous `["10", "10", "10"].map(parseInt)` giving `[10, NaN, 2]` (array
  methods). Chapter and task ids kept.
- 12. **Modules and JSON** (new): `module.exports` and `require` (what is not exported stays private), CommonJS
  versus ES modules, `JSON.stringify` and `JSON.parse`, JSON's strict rules and a real parse error. Tasks
  `save_playlist` and `load_playlist`.
- Six handwritten notes pages, every one checked letter by letter.

## 22 November: JavaScript from zero rewrite, Part 1 "Starting out" (chapters 1 to 6)

- Same treatment as Python and Java (owner: "the same tone and style"): curiosity-first openings, a running project
  (**Mixtape**, a small playlist app), a folder per chapter, a runnable demo in every file, every output captured
  in `labbox/javascript-basics:v1`, credited photos, a handwritten notes page on every recap, playing diagrams.
  Chapter and task ids kept.
  1. **Your first JavaScript program** (new `hello-js`): `node file.js`, top to bottom, the history (Brendan Eich,
     CC BY-SA 3.0; Netscape Navigator 2, CC0, cropped), a TypeError while running versus a SyntaxError where nothing
     runs (new playing diagram `node-runs-a-file`). Tasks `hello_mixtape` and `fix_first_errors`.
  2. **Functions** (`01-first-program`): a missing argument gives `NaN min`, not an error; the missing-`return` bug.
  3. **Values and types**: five surprising lines run for real (`0.1 + 0.2`, `"5" + 5`, `typeof null`, `==`,
     `Infinity` and `NaN`), each explained.
  4. **Decisions**: a ticket price from the top down, truthy and falsy (an empty list is truthy), Pope Gregory XIII.
  5. **Loops**: a running total song by song, the counting `for` and `for...of`, a trace.
  6. **Finding bugs** (new): a real Node stack trace read from the top (new diagram `js-stack-trace`), labelled
     `console.log`, the Node REPL. Tasks `fix_total_length` and `fix_can_add` (planted bugs).
- Checks: `tests/check.js` runs `node` on the learner's file for chapter 1 (exact output, a kind message for each
  error kind). The JavaScript pictures browser test now allows concept steps without a picture (at most one, never
  repeated), as in the Python and Java rewrites.

## 22 November: Spring Boot gets handwritten notes on every recap and two real photos

- 31 handwritten notes pages (`frontend/public/lesson-images/spring/spring-00-notes.webp` to `spring-30-notes.webp`),
  one on each chapter's recap, made with the approved OpenAI key and checked letter by letter (chapter 25's page
  regenerated once: it showed code in curly quotes).
- Real photos (Wikimedia, credited): the NeXT computer at CERN that ran the first web server, with its "DO NOT POWER
  IT DOWN" label (chapter 1, Coolcaesar, CC BY-SA 3.0), and a CERN server room for "seeing a server you cannot see"
  (chapter 27, Florian Hirzinger, CC BY-SA 3.0).
- Photo alt texts must not contain curly braces: the block's attribute list ends at the first one.

## 22 November: the dashboard's Continue card shows a retro computer for coding labs

- The owner chose a split: labs where you write code (tracks `languages`, `frameworks` and the future `ai`) show a
  retro computer in the lab's colour; the rest (databases, DevOps, system design) keep the cassette. The rule is
  `labDeck(track)` in `brand.ts`, so new labs follow it by their track.
- The computer (`RetroComputer.tsx`, drawn in CSS, no image files) shows on its screen the lab and chapter, a
  chapter:step clock, the step's title, the first lines of its code (or the chapter as a comment) and a blinking
  `> continue`. The round play key and the screen are Continue, the power button opens the course page, and the
  bar is the place in the chapter. It scales to the dashboard's narrow column and stops moving for people who turn
  animations off.
- Owner, same day: the first version shrank the computer to 80% in the dashboard's narrow column (about 250px), which
  blurred the tilted screen text. Now a compact computer is drawn at its true size there (container query, gentler
  tilt, 9px screen text), never scaled, so it is as sharp as the sample.
- `/api/me/next` also returns the lab's `track`, the step's `step_title` and up to 5 lines of `code` (additive).
- Tests: a backend test for the new fields; the course browser test checks the computer for Go and the cassette
  for SQL; the next-step test clicks the new Continue key.

## 22 November: Java from zero rewrite, Part 4 "Capstone" (chapter 18); the course is complete

- 18. **Capstone**: Shelf's previous developer left a `Book` whose `equals` has no matching `hashCode` (a HashSet
  keeps two equal books) and a half-finished monthly report. Rewritten curiosity-first: a real run that shows the
  bug, the Long Room of Trinity College Dublin (Diliff, CC BY-SA 4.0) whose lettered bays explain "hashCode picks
  the bay, equals picks the book", a plan in words, the line-number trace, `wc` and `uniq -c` on the real file, and
  the real report output. Files moved to `18-capstone/` (with `expenses.csv`), packages dropped, mains added.
- Java from zero now has 18 chapters, 36 tasks and about 13.5 hours, in four parts (Starting out, Working with data,
  Real programs, Capstone), with 4 real photos plus reused ones, 18 handwritten notes pages and 5 playing diagrams.

## 22 November: finished chapters show a green tick; test data removed from the owner's account

- On a course page's skill map, a finished stop (every task of the chapter passed Check) is now filled green (the
  app's success colour) instead of the lab's own colour, so "done" reads the same on every lab. Visiting a chapter
  or answering its quizzes never ticks it; the current chapter keeps its pulsing "You are here" dot.
- The owner saw Java "methods" ticked without doing it: on 17 November a test run (before the 20 November fix that
  gave test accounts 8-digit ids and their own database) had checked as asha (id 1). With the owner's OK, its 13
  check runs (10 Python, 3 Java) and a solved `Greeter.java` it wrote into asha's Java workspace were deleted.
  asha's own Python runs are kept.

## 22 November: Java from zero rewrite, Part 3 "Real programs" (chapters 13 to 17)

- Exceptions, lambdas and streams, files and the command line moved into `13-exceptions` to `15-files-and-cli`
  without packages, rewritten curiosity-first with captured outputs: an exception's journey (new playing diagram
  `java-try-catch`), `Caused by:`, Java's unusual checked exceptions (a real "unreported exception" error),
  `finally` running before the exception leaves; one rule in three eras of Java (anonymous class, lambda, method
  reference), a stream pipeline over Shelf's books, lazy streams; `members.txt`, the `split(",", -1)` trap, `args`,
  `System.err` and exit codes. Summary now runs as `java -cp out Summary`.
- 16. **Packages, jar files and Maven** (new): Shelf becomes a Maven project. Tasks `package_catalog` (move Catalog
  into `shelf.catalog` so `mvn -o -q package` builds) and `runnable_jar` (fill in `<mainClass>`), checked by
  `SelfCheckMaven`.
- 17. **Testing with JUnit** (new): red to green (`fix_renewal`), then `test_late_fee`: the learner's own tests must
  pass on the real `lateFee` and catch three planted bugs (mutation testing), checked by `SelfCheckTesting` with
  JUnit's console launcher.
- The Java image (`labbox/java-basics:v1`) now carries an offline Maven repository (`warm/` pom: JUnit 5.11.4,
  the console launcher, the jar plugin); builds take 5 to 7 seconds at half a CPU. Check timeout 200 s.
- Pass messages for `loan_record` and `genre_enum` (chapter 12 said only "ok") and the four new tasks. Five
  handwritten notes pages.

## 22 November: Java from zero rewrite, Part 2 "Working with data" (chapters 7 to 12)

- Chapters 7 to 11 moved into numbered folders (`07-strings` to `11-collections`), `package` lines dropped, a
  `main` in every task file and new demo files, every output captured in `labbox/java-basics:v1`. Chapter and
  task ids kept.
  7. **Strings**: the `==` puzzle (`"riya" == new String("riya")` is false), immutability, the `split("\\s+")`
     empty-string trap, StringBuilder.
  8. **Arrays**: what `[I@4e50df2e` means, default values, two names for one array, copy before you change.
  9. **Classes and objects**: Shelf's first `Book` class, encapsulation, a playing `java-object-creation`
     diagram, records.
  10. **Interfaces and inheritance**: a `Lendable` book and DVD in one loop, polymorphism, compiling several
      files with `javac -d out *.java` and `java -cp out`, `extends` and `super`.
  11. **Lists, maps and sets**: ArrayList, `List<Integer>` and the `remove(1)` trap, sort a copy, HashMap and
      HashSet with the phone-book picture.
  12. **Generics, records and enums** (new): a generic record, compact constructors, enums with switch
      expressions, a sealed family with pattern-matching switch (Java 21). Tasks `loan_record` and `genre_enum`,
      checked by `tests/pkg/modern/CheckModern.java`.
- Six handwritten notes pages (chapter 7's regenerated once: the first showed `\s+` with one backslash).
- The picture-code validator test now uses chapter 11.

## 22 November: Java from zero rewrite, Part 1 "Starting out" (chapters 1 to 6)

- The owner approved the Java syllabus (18 chapters, running project **Shelf**, a small library app) and the
  OpenAI key for Java's handwritten notes. Same treatment as Python: curiosity-first voice, a folder per chapter,
  every output captured in `labbox/java-basics:v1`, photos, notes and playing diagrams.
- Design: no `package` lines until the packages chapter; every chapter file has a small `main`, run with
  `java File.java`; `run_checks.sh` maps chapter, folder, check folder, check class and tasks; a check named
  `Self...` compiles the learner's files itself (chapter 1 checks Hello.java and the broken FixMe.java apart).
  1. **Your first Java program** (new): the terminal, a class and main, why Java needs `;`, compile errors (Java
     shows the first one, then the next) versus exceptions, `javac` and the class file's real `ca fe ba be`
     bytes. Photos: Duke (BSD), James Gosling (Peter Campbell, CC BY-SA 4.0), a California oak for Java's first
     name (Daniel Lu, CC BY-SA 4.0), the VT100. Tasks `hello_shelf`, `fix_first_errors`.
  2. **Methods** (`01-methods`): typed methods, a playing call (`java-method-call`), Java's compile-time type
     errors (real messages), void vs return, the shortest-word trace.
  3. **Variables and types** (`02-variables-and-types`): types table, integer division and casts, int overflow
     (2147483647 + 1 = -2147483648), money in paise, `"5" + 5 + 5` vs `5 + 5 + "5"`, String.format.
  4. **Making decisions** (`03-decisions`): booleans, if / else if, `=` in a condition does not compile, switch
     expressions, the ternary; Pope Gregory XIII.
  5. **Loops** (`04-loops`): for-each, the counting for, a running total trace, a real
     ArrayIndexOutOfBoundsException, characters of a string.
  6. **Finding bugs** (new): a Java stack trace read from the top (`java-stack-trace` diagram; Python reads its
     traceback the other way), println with labels, a real jshell session. Tasks `fix_total_fines`,
     `fix_can_borrow`. The 1947 moth.
- New playing diagrams `java-runs-a-file`, `java-method-call`, `java-stack-trace`; six handwritten notes pages
  (the doodle is never a cup or a drink, so nothing looks like chai). Tests follow the new chapter 1.

## 22 November: no chai or tea examples anywhere

- The owner: "dont use masala chai and chai related stuff as an example. in any of the lesson, task, lab or
  anywhere." Saved as a standing rule. Chai means tea, so tea went too.
- **Spring Boot:** the Shop API's "Masala tea" (SKU TEA-1) is now "Mango lassi" (SKU LAS-1) in data, starters,
  solutions, checks, lessons and diagrams; same price and the same alphabetical place, so every quoted output and
  sort order holds. Chapter 20's brand-new product, which already used LAS-1, became "Rose milk" (ROS-1).
- **Java, JavaScript, Go, Redis:** juice, toast, pen, red cup, a veg sandwich and lemon rice instead; map print
  orders taken from real Java (HashMap) and Go runs. Shared pictures redrawn: the recipe card says "Lemon rice",
  the beads spell "red cup", the form card and cart say juice, and the string-equals diagram shows "riya" like
  its chapter.
- CONTENT_STANDARD and the v2 spec's example world updated. Every changed lab passes validate --strict and
  test-lab (starter fails every task, solution passes every task).

## 22 November: four more real photos in Python from zero; the snake opens chapter 1

- Also: no chai examples anywhere (owner: "dont use masala chai and chai related stuff as an example ... anywhere").
  Python from zero now uses juice, rice, bread, books, pen, pav, toast, a paneer roll, a veg sandwich and दाल (dal)
  instead, keeping every output, length and sort order the same (books still ties with lunch and sorts first). The
  handwritten notes for chapters 7 to 9 were redrawn, and the object-creation animation uses a pen. Every example
  file was rerun in the lab image and each printed line checked against its lesson.

- The owner loved the images, asked for at least three more where they genuinely fit, and the snake on the first
  page instead of next to Guido. Added (Wikimedia Commons, credited): a DEC VT100 terminal from 1978 in "Meet the
  terminal" (Jason Scott, CC BY 2.0), Pope Gregory XIII with the leap-year question (public domain; his 1582
  reform made the 100 and 400 rule), John Venn's stained-glass window after the set maths (CC BY-SA 2.5), and an
  opened hard drive in "Where does your data go?" (Evan-Amos, CC BY-SA 3.0). The ball python moved to chapter 1's
  first step. Python from zero now has 7 real photos and 19 pages of handwritten notes.

## 22 November: Python from zero rewrite, Part 4 "Capstone" (chapter 19); the course is complete

- **19. Capstone: a monthly report** (`13-capstone`), in its own folder: fix inherited code first (a real
  KeyError and a None from `.sort()`, three bugs in all), then build `monthly_report` from a written contract
  (a table of every key), with a plan that maps each step to the chapter that taught it, and a "where to go
  from here" Go deeper. Nothing is left at the top of the workspace: every chapter has its own folder.
- **Python from zero is complete:** 19 chapters in four parts (Starting out, Working with data, Real programs,
  Capstone), 39 tasks, about 13.5 hours (815 minutes), Pocket as the running project, curiosity-first voice,
  7 playing diagrams, 3 real photos and 19 pages of handwritten notes. Every chapter id and task id from before
  is kept, so learners' progress carries over.

## 22 November: Python from zero rewrite, Part 3 "Real programs" (chapters 13 to 18)

- Overnight, at the owner's request. Each chapter in its own folder, every output captured in the lab image:
  13. **Errors** (`10-errors`): a table of every exception met so far, raise with helpful messages, catching
      only what you expect, and a new playing diagram (`try-except-flow`).
  14. **Files** (`11-files`): modes table, Pocket's diary (`diary.py`, "w" vs "a" seen by running it twice),
      why CSV is never split by hand, csv.DictReader on a real month with two broken rows.
  15. **Classes and objects** (new, tasks `expense_class`, `pocket_class`): blueprint and objects, `self`, a
      playing diagram of object creation (`object-creation`), and the class-body shared list trap (the check
      catches it).
  16. **Modules, packages and pip** (new, tasks `money_module`, `median_spend`): refactoring Pocket into
      `money.py`, how Python finds a module (`import-search` diagram), the standard library table, venv and pip
      with the real proof that a venv is private.
  17. **Testing your code** (new, tasks `first_tests`, `edge_tests`): pytest, a real failure report, boundaries.
      The learner's own tests must pass on correct code and fail on planted bugs (no thousands separator,
      one-decimal rounding, `>=`, off by one rupee).
  18. **Running a program** (`12-running-a-program`): sys.argv, argparse and its free help page, exit codes,
      stderr, and `if __name__ == "__main__":`; ships with a finished `file_tools.py` so it never depends on
      chapter 14.
- Checks for the new chapters in `checks.py` (wrong answers run: class-body list, int() truncation in to_paise,
  weak tests, a test expecting the wrong answer, median without statistics); `check.py` reads chapters 13, 14 and
  18 from their folders.

## 22 November: Python from zero rewrite, Part 2 "Working with data" (chapters 7 to 12)

- Overnight, at the owner's request ("finish all parts of python ... do not ask"). Chapters 7 to 12 rewritten in
  the curiosity-first voice, every output captured in the lab image, each in its own folder with a runnable
  example file:
  7. **Strings** (`05-strings`): a table of positions from both ends, methods tidying a real receipt line,
     immutability, split with and without an argument, join, Hindi text in Unicode.
  8. **Lists** (`06-lists`): a cart, the list toolbox table, building a new list, sort vs sorted, two names for
     one list (`same_list.py`, the shared-list diagram).
  9. **Dictionaries** (`07-dictionaries`): a price list with a real KeyError, get / in / items, the counting
     pattern traced with Play, records as dictionaries.
  10. **Tuples and sets** (`08-tuples-and-sets`): unpacking, returning two answers, set maths on shop visitors,
      and a timing table (1,000 lookups: 0.015 ms in a set, 421 ms in a list).
  11. **Sorting and comprehensions** (new, tasks `large_expenses`, `by_amount`): key=, lambda, two-rule sorts,
      list comprehensions with a new playing diagram (`comprehension-steps`).
  12. **Functions in depth** (`09-functions-in-depth`): defaults, named and name-only arguments, *args, scope,
      and the mutable default trap.
- Task ids and behaviour kept; task order follows the lessons. Each recap ends with its handwritten notes.
- Checks: chapter 11 in `checks.py` (with a tie case, since a stable sort hid the missing tie rule); `check.py`
  reads the other moved chapters from their folders. Tests follow the new layout (top-up, diagram themes).

## 22 November: real photos and handwritten notes in lessons

- The owner: "why can't we show a photo of a snake, a photo of Guido van Rossum", then "hand written notes ai
  generated". New lesson block `:::photo{src alt credit license source}` (or `ai="true"`), drawn as a figure with
  a caption and a credit line (`LessonMarkdown.tsx`, `styles.css`). Images live in
  `frontend/public/lesson-images/<course>/` as WebP (55 to 160 KB).
- Python from zero gets three freely licensed Wikimedia Commons photos: Guido van Rossum (Daniel Stroud, CC BY-SA
  4.0) in "The story of Python", a ball python (Holger Krisp, CC BY 3.0) in the fun fact, and the 1947 Harvard
  Mark II logbook page with the moth (public domain) in chapter 6. Each chapter's recap ends with an AI-drawn page
  of handwritten notes (19 pages, OpenAI image model, medium quality, owner-approved for Python lessons; every page
  checked letter by letter, including the 15 zeros of 0.30000000000000004).
- The validator checks photos: a file in frontend/public, alt text, and credit, licence and source (or
  `ai="true"`); never on task or quick-check steps; one per step, two on a history step. CONTENT_STANDARD's old
  "no photos" rule is replaced. Tests: `test_photos_need_a_file_alt_text_and_a_credit`, and `lab.spec.ts` checks
  Guido's photo loads with its credit.

## 22 November: no line legend above skill maps; full test runs on Postgres and Redis

- The owner: remove the line legend ("Starting out 1/6 ...") above the skill map everywhere. `MetroLegend`
  and its styles are gone; each part still names its line on the map itself.
- The owner: test completely on Postgres and Redis, as in production. Full runs now use
  `LABBOX_TEST_DATABASE_URL` and `LABBOX_TEST_REDIS_URL`; the SQLite and in-memory pass runs only when a change
  touches the database, migrations or the no-Redis fallbacks (AGENTS.md "Running and testing").

## 22 November: Python from zero rewrite, Part 1 "Starting out" (chapters 1 to 6)

- The owner: rewrite the language courses, starting with Python, "always with curiosity, like teaching a child
  one on one. interesting, animated, cool images, tasks". New CONTENT_STANDARD section "Curiosity first".
- **Part 1, Starting out**, as full lessons with every output captured from the lab image, a running project
  (**Pocket**, a money tracker) and a folder per chapter:
  1. **Your first program** (new): what a program is, the terminal (`pwd`, `ls`, `cd`), `print`, strings vs
     calculations, Python's story, a playing timeline of how Python runs a file, a SyntaxError and a NameError
     read from the bottom. Tasks `hello_pocket`, `fix_first_errors` (new).
  2. **Your first functions** (id `01-functions`, moved from 1st): def, parameters, arguments, return, a
     playing timeline of one call, print vs return seen with real output, `%` and `==`. Tasks unchanged.
  3. **Numbers and text** (id `02-numbers-and-text`): variables, int and float, the five ways to divide,
     `0.1 + 0.2`, conversions, f-string formats. `average` no longer takes an empty list (chapter 6 uses that
     crash to teach tracebacks).
  4. **Making decisions** (`03-decisions`): booleans, comparisons (text vs numbers), if/elif/else, and/or/not.
  5. **Loops** (`04-loops`): for, a running total traced with Play, range and positions from 0, early return.
  6. **Finding bugs** (new): errors vs bugs, a three-frame traceback played bottom-up, print and `f"{x=}"`
     debugging, a real pdb session. Tasks `fix_daily_total` (off by one), `fix_over_budget` (`<=` vs `<`) (new).
- Chapter ids and task ids are kept; chapters 1 to 6 moved into numbered folders (`01-first-program/` ...
  `06-finding-bugs/`), chapters 7 to 15 keep their files at the top until their part is rewritten. New
  optional `folder:` on a chapter (the tutor reads only that folder). Type hints left out of the beginner
  starters (introduced in chapter 2's Go deeper).
- New playing diagrams: `python-runs-a-file`, `function-call`, `traceback-bottom-up`.
- New checks in `tests/checks.py` (per chapter, kind failure messages; print-instead-of-return is named);
  `check.py` keeps the chapters not rewritten yet.
- A chapter now opens on its **first task's** file (`focus.py`), not whichever TODO file sorts first.
- Tests: backend and browser tests follow the new chapter 1 (lab, engagement, editor, text size, top-up,
  admin, focus, tutor folder); new `test_a_chapter_with_its_own_folder_name_sends_that_folder`.

## 22 November: the Spring Boot voice, written down

- The owner asked whether the way Spring Boot lessons and tasks are written was recorded. The rules were
  (CONTENT_STANDARD sections 0, 3 to 5); the voice itself was not. New "The voice, by example" in section 0:
  real excerpts from chapter 14 showing how a story opens, how a concept states its rule, how try and task
  steps read, task titles, the hint ladder, starter TODOs, check failure and pass messages, quick checks, the
  recap, and the everyday world (Rs, paise, the Shop API).

## 22 November: the dashboard's progress card is gone (it lives in the profile panel)

- The owner first asked for the level, streak and today's XP card on the right, stacked (built in 5d6c72b), then
  to remove it, since the profile panel shows the same: level and XP to the next, the streak and best, and today's
  streak goal. The daily drill has the full width again; the card's styles are removed.

## 22 November: Focus only where it works; three and xyflow removed

- The owner: "Exit focus" did nothing in VS Code. Focus hides LabBox's own file tree, which only the Lite editor has,
  so the button now shows only in Lite (VS Code hides its own sidebar with Ctrl+B). `editor.spec.ts` checks both.
- `three`, `@types/three` and `@xyflow/react` uninstalled (no longer used after the Skill maps section went).

## 22 November: the skill map lives on the course page; the Skill maps section is gone

- The owner: a "Skill map" title on the course page, under "What you will learn", and no separate Skill maps
  section now that each lab's map is on its course page. Removed: the dashboard's "Skill maps" button, the `/skills`
  landing page, the per-lab map pages and the track maps (`SkillsPage`, `LabMapPage`, `TrackPage`) with their styles
  and the old react-flow skill-node styles. Old links still land: `/skills/<lab>` opens the course page,
  `/skills` and `/tracks/<track>` the dashboard. The deck's ■ key opens the course page.
- Kept: the track data (`tracks/*.yaml`) and `GET /api/tracks/<track>/skills` (routes are only added, never removed),
  so a track view can come back. `@xyflow/react` and `three` are no longer used by the app.
- Tests: `roadmap.spec.ts` and `skillmaps.spec.ts` removed; their checks (parts as lines, subtopic to lesson step)
  moved into `course.spec.ts` with the redirects; `engagement.spec.ts` sees chapter 1 light up on the course page.

## 22 November: a profile panel; Exit instead of Log out

- The owner: level, streak and stars go in a profile section, and an Exit button replaces "Log out". Every top bar
  now shows one profile button (the learner's initial in a ring that fills towards the next level) instead of the
  badges. It opens a panel: name and level, XP to the next level, the streak (and best), total stars (XP), today's
  streak goal and the streak freeze, and Exit (signs out). `ProfileMenu.tsx` replaces `StatsBadges.tsx`.
- Tests: new `profile.spec.ts`; `engagement.spec.ts` reads the streak, XP and level from the panel.

## 22 November: a page for every lab; the deck in the lab's colour

- The owner: a lab card should open a page for that lab, then the lab. New `/courses/<lab>` (`CoursePage.tsx`):
  the cover with the lab's colour, track and level, subtitle, progress, one button into the lab ("Continue:
  Chapter N" or "Start: Chapter N", with the chapter and step), the description, a few facts,
  and the chapters as a metro map (the skill map's component: a line per course part, "You are here" on the chapter
  the learner was last in, every subtopic a link to its lesson step). The owner found a plain chapter list too
  dense; `labLines` and `MetroLegend` now live in `MetroMap.tsx` and the skill map page uses them too. Lab cards on the dashboard
  and on the home page (signed in) open it; Continue, chapter lists and skill maps still go straight into the lab.
- The dashboard's tape deck takes the colour of the lab it continues (Go cyan, Spring green, Redis red...): the
  edge bands, the initial, the play key, the LED, the cassette and the rail's current chapter. Text on bright tones
  turns dark. Lab colours moved to `brand.ts` (`LAB_TONES`, `labTone`, `mix`, `inkOn`) and the home page uses them.
- `GET /api/me/next?lab=<id>` (new query, additive): where to pick up in that lab, or its first chapter; 404 for an
  unknown lab. The course page uses it.
- Tests: `test_next_starts_new_learners_and_continues_the_rest` covers `?lab=`; new browser test `course.spec.ts`
  (the deck in Go's colour, card to course page, Continue lands on the saved step, a chapter row opens its chapter).

## 22 November: Continue follows the last chapter opened

- The dashboard's Continue card picked the lab where the learner last moved a step, so opening a lab
  and reading without pressing Next never counted (Redis opened last, Spring Boot still shown).
  Opening a chapter now marks it as the latest (`progress.opened`), and Continue follows it.
- Test: `test_next_starts_new_learners_and_continues_the_rest` opens a chapter without moving and
  expects Continue to point there.

## Dashboard: the Continue card as a tape deck; no course times on lab cards

- The owner: lab cards no longer show a course's total time (a long one can feel overwhelming); the dashboard
  and home page tiles show track and level only. Chapter minutes on skill maps stay.
- The next-step card is styled after a red-and-silver cassette design the owner shared: a dark dotted panel
  with red and grey bands on its edge, a bold title with a red italic initial, and a silver tape deck playing a
  red cassette. The tape winds from the left reel to the right as the chapter goes on, and the reels turn while
  you are mid-chapter. The keys work: previous chapter, the lab's skill map, Continue (the red play key) and next
  chapter. It stays a dark device in the light theme. The chapter rail's current chapter is red to match.
- The dashboard loads the next lab once and shares it between the card and the rail.


## Skill maps: every subtopic opens its lesson step; more depth

- The owner: subtopics a little bigger, more 3D, and every subtopic clickable. Each subtopic on a station card is
  now a link to that exact lesson step (`/labs/<lab>?chapter=<id>&step=<n>`); the card title opens the chapter,
  and "+N more" shows the rest of the subtopics in place (the map makes room). On track maps, each topic's
  chapters are links into the lab.
- The lab page reads `?step=` once on arrival (with `?chapter=`); jumping back keeps later steps open.
- The lab API's chapter `topics` are now `{title, step}` (the concept step and its index).
- More depth: thicker tube tracks with a deeper shadow, bigger glossy stations, cards as raised tiles with a
  coloured edge underneath that lift on hover; subtopics at 13.5 px, titles at 15.5 px.


## Skill maps: a metro map

- The owner found the plain timeline "not cool" and chose a **metro map** from four directions, then asked for
  more room, the subtopics of every chapter, and a little 3D. Every course part is its own coloured line and
  every chapter a station; the route snakes down the page, up to four roomy stations a row, turning down at each
  end with rounded corners outside the cards; where one part ends the colour blends into the next line's. Line
  names sit at each line's first station, and a legend on top shows each line's progress ("Foundations 5/10").
- **Every station has a card with the chapter's subtopics** (its concept steps, up to four, then "+N more"),
  tasks done and minutes. Every card opens its chapter.
- **A light 3D finish:** tube-like tracks with a highlight and a soft shadow, glossy sphere stations, cards with
  depth that tilt towards the mouse (off with reduced motion).
- The route you have travelled is solid, the rest is faded; done stations are filled with a tick, the station you
  are at is bigger, pulses, and says "You are here". Phones get each line as a vertical list of the same cards.
- Track maps are metro maps too, in stages of six topics; each card lists the topic's chapters, and choosing a
  station shows them below the map with Open links.
- **Course parts in `lab.yaml`:** a chapter can say `part: <name>` (optional, additive); it starts that part, and
  the chapters after it stay in it. The lab API returns `part` and `topics` (the concept step titles, cached per
  file) on every chapter. The Spring course has four parts: Foundations, REST APIs, Data, Production basics.
  Labs without parts get one line.
- The dashboard's progress card no longer lists skill map counts (owner); it shows level, streak and today's XP.
- The plain timeline (Roadmap) is removed. New test: `test_chapters_carry_their_course_part`.

## Skill maps: a plain, simple roadmap (no 3D)

- The owner: "ignore 3D, a plain cool roadmap, simple". Every lab map (`/skills/<lab>`) and track map
  (`/tracks/<track>`) is now one vertical timeline: a numbered dot per chapter (or topic) on a single line, and a
  card beside each, alternating left and right on wide screens, one column on phones.
- Done steps are green with a tick and the line behind them turns green; the step you are on pulses gently and
  says "You are here" (the page scrolls to it); every card opens its chapter. Track cards list the lab chapters
  that teach the topic, each a link into the lab.
- A short header on top: a progress ring, the title, "N of M chapters done, next: ...", and Continue.
- The Skill maps landing page is plain too (no synthwave hero); cards say "N chapters".
- The 3D worlds (IslandWorld) are removed; three.js is no longer imported, so `three` and `@types/three` can be
  uninstalled from `frontend/package.json` when convenient.

## Skill maps: sky islands instead of the neon road

- The owner found the neon road's 3D design rubbish and asked for the best 3D roadmap I can make, free, not GTA.
  The world is now **sky islands**: every chapter (or topic) is a floating island with a wavy grass cap, a sandy lip
  and a rocky underside, trees, rocks and soft shadows; glowing stepping stones climb from island to island
  through drifting clouds. Finished islands fly a waving flag; the island you are on has a spinning crystal.
- **Bit**, our own character (red hoodie, yellow scarf, blue backpack, big eyes), hops stone by stone to the
  island you choose; the camera swoops in on arrival and follows. Labels are real HTML (crisp, clickable) that fade
  with distance. Dawn colours in the light theme, twilight with stars and glow in the dark one.
- The neon road (NeonWorld) is removed; lab and track maps both use the islands.

## Skill maps: a separate section, and a neon 3D road for every lab

- The owner: "keep a skill map section entirely separate, for each lab", in an open-world game style, "when a
  new learner sees it says wow". An original world (no game's characters, logo or art), drawn in code with
  three.js: a coastal highway at sunset with a striped sun on the horizon, the sea, palm trees, a lit city, stars,
  neon pink and teal lane lines and bloom glow; by day in the light theme.
- **Every lab has its own road** (`/skills/<lab>`): one roadside sign per chapter (number, title, state), a glow
  ring on the road, and a light beam at "you are here". Our own rider on a scooter (helmet, LabBox backpack) waits
  at your first unfinished chapter; choosing a stop (sign or list) rides there with a chase camera; the panel shows
  the chapter with "Enter chapter". An intro swoop on arrival; no motion for people who turn motion off.
- **The section** (`/skills`, "Skill maps" in the dashboard's top bar): a synthwave banner and a card per lab and
  per track. Track maps use the same world (topics as stops). The earlier tile board is removed.
- Tests: a browser test from the landing page to a lab's road and into a chapter.

## Skill maps become a 3D roadmap, and every topic opens its lab

- The owner: "turn these into a real 3D fun roadmap, and every topic connects to the actual lab and can open it,
  for all labs". With three.js (installed by the owner), every skill map is a 3D journey: topics in learning
  order stand as raised tiles along a winding road that leads away from the camera; the camera starts low behind
  the topic you are on. Done tiles are green (and the road behind them), the ones you can start float and pulse,
  locked ones are grey, coming-soon ones see-through. Drag to turn, scroll to zoom, right-drag to pan, Reset view.
- A side panel lists every topic; choosing one (on the board or in the list) flies the camera there and shows its
  chapters ("Spring Boot · Ch 21"), each with an Open button into the lab at that chapter, plus "Best after" for
  unfinished prerequisites (locked topics can still be opened).
- Phones and browsers without WebGL get the list alone. three.js loads only on skill-map pages. Colours follow the
  light and dark themes; no motion for people who turn motion off.
- The skill-map API adds each chapter's lab title and its number as the lab's menu shows it (additive).
- Tests: the skill-map API's new fields, and a browser test that chooses a topic and opens its chapter.

## Dashboard: the next step in a left sidebar on wide screens

- Then, at the owner's request ("long vertical bar, cool aesthetic"): the sidebar is a full-height rail. Under the
  Continue card, every chapter of the lab you are in, as a vertical timeline (done ticked, the current one
  glowing, upcoming faint), each opening its chapter; it scrolls inside itself and the current chapter is in view.

- The owner: "place this vertically on left side, there is ample of space". On screens 1200 px and wider, the
  "Continue where you left off" (or "Start here") card is a vertical card in a sticky left sidebar, next to the
  progress, drill and labs; on narrower screens it stays on top, as before.

## The Spring Boot course is the template for every course

- The owner: "this one is much better. save it as template for rest". CONTENT_STANDARD.md gets a new section 0:
  the Spring Boot course is the template, with the ten things that make it so (self-sufficient, a teacher's voice,
  full lessons, parts and a running project, the code following the lesson, only real captured output, see it /
  break it / fix it, playing timelines, two real tasks per chapter, honest depth). AGENTS.md points to it.

## Spring Boot rewrite, Parts 3 and 4: data and production basics (chapters 19 to 30); the course is complete

- **Part 3, Data**, rewritten as full lessons with every SQL statement captured from the real projects: 19 a real
  database (tables, SQL, ORM/JPA/Hibernate, JDBC URLs, the connection pool, entities, the SQL Hibernate writes,
  constraints), 20 derived queries (the naming language, existsBy and 409), 21 relationships (foreign keys, owning
  side, lazy loading, the N+1 problem seen as 6 queries, JOIN FETCH), 22 paging and JPQL, 23 transactions (the
  half-done order seen with curl, checked exceptions, the proxy rule; a new HTTP endpoint to watch it), 24 Flyway.
- **Part 4, Production basics**: 25 testing controllers (slices, mocks, MockMvc, reading a failure), 26 testing
  queries (what a mock cannot test, data that proves something, containsExactly), 27 logs and Actuator (a new
  endpoint to trigger the warning), 28 security (the locked default, Basic, the filter chain, CSRF, roles), 29
  calling services (a fake supplier the learner runs in its own terminal: 404, 3 s delays and a 1 s timeout seen
  for real), 30 the capstone checkout, written as a contract first.
- Starter TODOs in chapters 19 and 21 now describe the goal instead of dictating the annotations.
- The course: 31 chapters (0 to 30), 61 tasks, every starter fails and every solution passes.

## Spring Boot rewrite, Part 2: REST APIs (chapters 10 to 18), as full lessons

- **Tutor fix:** in a lab where each chapter has its own folder, the tutor now sees only that chapter's files.
  Before, files were read alphabetically up to a size limit, so a learner stuck in chapter 20 got a tutor that saw
  chapters 0 to 2, and every question used the maximum context (20 tutor questions then ran past the daily token
  budget). A new test covers it.

- **10 How Spring handles a request** (new): the journey of one request (a playing timeline: Tomcat thread,
  DispatcherServlet, handler mapping, arguments, your method, message converter), Spring's own TRACE log
  read line by line, 404 vs 405 vs 406 and content negotiation, a class-level `/api/v1` prefix, one path
  with two methods, one controller object shared by every thread.
- Rewritten in a teacher's voice, every output captured from the real projects: **11** reading the request
  (path variables, query parameters, headers, conversion and its 400s, Optional and orElseThrow, Comparator),
  **12** request bodies and DTOs (the cost-price leak, 415 and 400, mass assignment, output DTOs, money in
  paise), **13** status codes and ResponseEntity, **14** layers (why, a fat controller made thin, data
  questions vs business questions), **16** validation (the annotations, null and @Valid traps, the real
  MethodArgumentNotValidException, regular expressions), **17** errors (500 for a missing product,
  @RestControllerAdvice, ProblemDetail and RFC 9457, field errors, safe 500s).
- **15 Updating and deleting** (new): PUT replaces everything (a missing field becomes 0), PATCH with nullable
  fields changes only what is sent, idempotency, soft deletes, the full REST picture.
- **18 Filters and interceptors** (new): where each sits in the journey, OncePerRequestFilter and the chain,
  a request id (X-Request-Id, UUID or the caller's), HandlerInterceptor and HandlerMethod, WebMvcConfigurer
  with path patterns.

## Spring Boot rewrite, Part 1: the foundations (chapters 0 to 9), as full lessons

- The owner: "rewrite the whole Spring lab, more elaborative, more human-like, self-sufficient: no need of
  videos, Google or ChatGPT after it". The course becomes **31 chapters in four parts**, numbered from 0, and
  every chapter is rewritten as a full lesson in a teacher's voice (why before how, every line read, what
  you will see on screen, the mistakes beginners make), with each step opening its own file.
- **Part 1, Foundations:** 0 What Spring Boot is (history), **1 How the web works** (new: HTTP, URLs, status
  codes, methods, REST, JSON, curl against a running menu API; the learner records the real answers),
  **2 Maven and the pom.xml** (new: coordinates, the parent, starters and transitive dependencies, folders,
  phases, the fat jar; add the Actuator, name the project), 3 First endpoints, 4 How the app starts (real
  log read line by line, the scanning rule), 5 Beans and the application context, **6 Dependency
  injection in depth** (new: interfaces, Spring's real "2 beans found" error, @Primary, @Qualifier, lists),
  7 Configuration and profiles (YAML, typed settings, sources and their order, profiles), **8 How
  auto-configuration works** (new: @Bean, a small library with its own auto-configuration, conditions, the
  --debug report), **9 The life of a bean** (new: @PostConstruct, scopes, the shared-receipt bug,
  @PreDestroy). Every quoted log and curl output was captured from the real projects.
- Chapters, folders and checks renamed to their new numbers; task ids kept. Each chapter is its own Maven
  project (the root project is split into chapters 0 and 3). A playing timeline for the bean lifecycle.
- **Terminal tabs:** + opens up to three terminals (one runs the server, one sends requests); x closes one.
- Courses with a chapter 0 number chapters by their ids, in the menu and on the dashboard.
- Tests: chapter numbering by id, terminal tabs (browser), and the updated Spring browser tests.

## Calmer playing diagrams, and lessons without a word limit

- The owner wanted the playing diagram "cool, minimal, soothing". It is now a quiet vertical timeline:
  a thin rail with one small circle per step and the words beside it; the rail fills as the steps
  run, a soft band slides to the step being run, finished steps get a tick, the rest stay faint, and
  the current circle breathes gently (no motion when motion is turned off).
- "Make every lesson an actual lesson": the 120-word limit on concept and example steps is gone
  (validator, CONTENT_STANDARD, README), and a chapter may take up to 60 minutes.

## Hand-drawn diagrams: calmer to read

- The owner found the handwriting font and the hatched fills tiring. Diagrams keep the hand-drawn
  outlines and arrows, but boxes get plain light fills and labels use the normal text font; the
  Caveat font is no longer loaded.

## A hand-drawn diagram that plays: the sample (Excalidraw look)

- The owner asked for diagrams that look drawn in Excalidraw or eraser.io, and for the six steps of
  `SpringApplication.run` to animate. `roughjs` (MIT, installed by the owner) draws wobbly outlines,
  hachure fills and arrows; labels are handwritten (Caveat), code stays in the code font; CSS colours
  follow the light and dark themes (`lesson/Sketch.tsx`).
- `SketchSteps`: Play lights the steps one at a time (1.6 s each), a dot moves to the current step, a
  line under the drawing says what Spring is doing; Back, Next and Restart step by hand. No motion
  for people who turn motion off. Spring Boot chapter 2's start-up diagram is the first one.
- Browser test `sketch.spec.ts`: Next, Back and Play light the right steps, without page errors.

## The lesson and the code stay in sync: each step opens its own file

- The owner, reading Spring Boot as a beginner would: the lesson explained `SpringApplication.run` while
  the editor showed another file. Now a lesson step can name its file and lines
  (`file="..." line="10"` or `line="9-12"`); reaching the step opens that file in VS Code or the Lite
  editor and selects those lines. A task step opens its own task's TODO, not the chapter's first one.
- The focus route takes an optional step number (an addition; old calls work as before). It only opens
  paths named in the lab's own content, checked to stay inside the workspace or the starter.
- The VS Code extension (`tools/vscode-defaults`) selects the step's lines; `scripts/openvscode.sh`
  reinstalls it. The validator fails a step whose file is not in `starter/` or whose line is past the end.
- `CONTENT_STANDARD.md`: "talk to one learner" and "the lesson and the code stay in sync".
- Spring Boot chapter 2 names its files on every step about code. A content test now allows up to 14
  concept or example steps and 30 steps a chapter, for the smaller steps of the new voice.
- Tests: step attributes and bad paths, task steps open their own TODO, the focus route by step, and a
  browser test that moving through chapter 2 opens and highlights the right files.
- Moving quickly through steps switches files fast, and Monaco then rejects one of its own timers
  ("Canceled"); the page now drops that one harmless error (`main.tsx`).

## The light and dark switch on every page

- The dashboard, skill maps, onboarding and admin pages get the same light and dark button as the lab
  page (`components/ThemeButton.tsx`); before, the owner could only switch themes inside a lab.

## Lesson tables render as tables (remark-gfm)

- The owner installed `remark-gfm`; lessons now render markdown tables as real tables (bordered, a
  header row, scroll sideways on narrow screens). Single tildes stay plain text. "Watch it run" traces
  read GFM tables too and work as before.
- The diagram-themes browser test now waits for the phone reading mode to settle before it measures.

## Dark theme: the login page's charcoal with a very faint grid

- In the dark theme, every app page now sits on the login page's charcoal (`#111512`) with a very faint
  32 px grid (`#151916` lines), as the owner asked. The light theme is unchanged.

## Spring Boot, block D: chapters 17 to 22; the course is complete

- **Chapter 17, testing the web layer:** `@WebMvcTest`, `MockMvc`, `@MockitoBean`. **Chapter 18, testing the
  data layer:** `@DataJpaTest` against a real in-memory database, `containsExactly`. In both, the learner
  writes the tests: the check runs them on the correct code (they must pass) and on a planted bug (they
  must fail), with a clear message for each case (`tests/<chapter>/own.env`, `tests/<chapter>/bug/`).
- **Chapter 19:** SLF4J logging and levels, Actuator health and info. **Chapter 20:** Spring Security, a
  `SecurityFilterChain`, HTTP Basic, 401 versus 403, roles, CSRF. **Chapter 21:** `RestClient`, a 404 that
  means "not stocked", a 1 second read timeout and 503 (the check runs a fake supplier, with a slow item).
  **Chapter 22, capstone:** `POST /checkout`, validated, one transaction, 201 with a Location, 409 and 400
  as ProblemDetail, and a failed checkout changes nothing.
- Five new diagrams (test slices, Actuator, the security chain, a service call with a timeout, the
  checkout flow); seven older Spring diagrams got shorter labels so nothing spills out of its box (all 20
  checked in the browser).
- **Skill map:** `tracks/frameworks.yaml` (Backend frameworks), the track the "backend job" goal already
  pointed to: 12 Spring nodes, FastAPI and Express, and "Spring Boot in production" as coming soon.
- The course: 23 chapters, 45 tasks, about 7 hours (`estimated_minutes` 440).

## Spring Boot, block C: chapters 11 to 16 (a real database)

- **Chapter 11:** JPA entities on H2 (`@Entity`, `@Id`, a unique SKU column). **Chapter 12:** repositories,
  derived queries, 409 for a duplicate SKU. **Chapter 13:** one-to-many relationships and the N+1 problem,
  fixed with `JOIN FETCH` (the check counts SQL statements). **Chapter 14:** paging and sorting with
  `Pageable`, a price range with `@Query`. **Chapter 15:** `@Transactional`, and why checked exceptions
  commit unless listed in `rollbackFor`. **Chapter 16:** Flyway migrations, V2 adds a column, V3 sets data.
- Four new diagrams: ORM mapping, one-to-many, a transaction rolling back, Flyway versions.
- The Spring checks now show the deepest cause when an app does not start (for example
  "Schema-validation: missing column [category] in table [product]") instead of "Application run failed".

## Spring Boot, block B: chapters 6 to 10 (the API grows up)

- **Chapter 6, request bodies and DTOs:** `@RequestBody`, JSON to a record and back, a `ProductView`
  that hides the cost price. **Chapter 7, status codes:** `ResponseEntity`, 201 with a Location header,
  204 and 404 for DELETE. **Chapter 8, validation:** Bean Validation on records (`@NotBlank`, `@Size`,
  `@Positive`, `@Email`, `@Pattern`) and `@Valid`. **Chapter 9, errors:** one `@RestControllerAdvice`
  answering `ProblemDetail` (RFC 9457) for a missing product and for validation errors.
  **Chapter 10, configuration:** typed `@ConfigurationProperties`, `application.yml`, a `prod` profile.
- Three new diagrams: JSON binding, the error flow, profile layering. Every chapter is its own Maven
  project with hidden JUnit checks; every starter compiles and fails with a kind message.

## Spring Boot, block A: an introduction chapter and chapters 1 to 5, in plain style

- The Spring lab becomes **Spring Boot**, a plain course (no story) around one running Shop API. The old
  PaySetu story is gone; task ids `hello` and `merchants` are kept, and their checks still accept the old
  greeting and the old `com.paysetu` package, so nobody loses progress.
- **Chapter 0, "What a framework is, and why Spring Boot":** inversion of control, what a backend must
  do, Spring versus Spring Boot (starters, auto-configuration, embedded Tomcat), the history of Spring
  with a timeline drawing, where it is used; first task: name the app in `application.properties`.
- **Chapters 2 to 5:** how the app starts (component scanning, `@Value`), beans and dependency injection
  (a bean injected, one bean shared by two controllers), layers (controller, service, repository; the
  check spies on the service to confirm the controller delegates), and reading the request (path
  variables, optional query parameters). Each chapter is its own Maven project folder.
- Seven technical diagrams (library versus framework, the backend stack, the Spring timeline, the start-up
  sequence, the container, the layers, request mapping). Plain technical explanations, analogies rarely.
- **Checks:** hidden JUnit and MockMvc tests copied into a copy of the chapter's project and run offline;
  one `@@RESULT` per task, compile errors and start-up failures named per chapter. The image now caches
  JPA, H2, validation, Flyway, Actuator, security and the test runner for later chapters. About 4
  seconds per chapter check.
- The validator allows pictures on history steps (the owner asked for pictures of history).

## Redis in practice, chapters 7 to 13, and a "watch it run" player

- **Redis chapters 7 to 13 up to the standard:** three diagrams (a consumer group with its pending
  list, RDB versus AOF on a time line, a primary with replicas), seven worked examples (a login rate
  limit, a report lock, a delivery stream, sizing a key, a restart-safety check, a replica's health, a
  slow log entry), seven traces (a Lua script spending points, why a release checks its token, riders
  sharing a group, volatile-lru eviction, real Redis Cluster hash slots, one KEYS call freezing
  everyone), two quick checks per chapter and 15 task cards. The whole course now has 32 task cards.
- **Every trace control does something:** "▶ Watch it run" is now a Play button (one row every 1.5 s,
  ⏸ to pause), stepping by hand pauses it, and at the end "↻ Watch again" plays it again instead of a
  disabled "Done". Found by the owner.
- **Trace cells show exactly what the chapter says:** tables are read from the chapter's source text.
  Before, markdown read `customer:7:cart` as text plus a `:cart` directive and dropped part of it. A
  browser walk compared all 60 traces in five courses with their source, cell by cell: no differences.

## Redis in practice, chapters 1 to 6, brought up to the standard

- **The story of Redis** in chapter 1: memcached and disk-bound databases before it, Salvatore Sanfilippo
  in 2009, REmote DIctionary Server, Redis Cluster, streams, the 2024 licence change and the Valkey fork,
  Redis 8, where it is used; the Tcl prototype.
- **Three architecture diagrams:** one Redis shared by every outlet (Postgres on disk), round trips
  versus a pipeline, and cache-aside (hit, miss, store with a TTL).
- **Five worked examples** (a key from start to finish, a sliding session, stock in a hash, a tasting set,
  a customer as Python sees it, caching the menu) and **five traces** (two outlets racing on a counter
  versus INCR, a sliding session timer, a print queue, a snack leaderboard, a cache stampede with a lock).
- **Two quick checks** per chapter, and **task cards** on all 17 tasks, matched to what the checks expect.

## A "watch it run" trace on every worked example

- 23 new traces in Python, Go and Java from zero (all worked examples except the three one-line "a
  function that builds text" ones): remainders, a bill total, set union, a safe default, a caught error,
  writing and reading a file, command-line arguments, CSV line numbers, parsing with errors, int versus
  float division, tidying text, a sorted copy, a method through an interface, a wrapped error, reading a
  file line by line, goroutines filling their own slots, a record's method, an interface loop, a stream
  pipeline, counting rows per category. Every value was worked out with the languages' own arithmetic.
- The four from-zero courses now have 49 traces; a browser walk through all of them found every row
  with the same number of cells as its header.

## Phones: a reading mode

- On screens narrower than 760 px the lab page becomes a reading mode: the lesson fills the screen and
  the header keeps only the logo, Labs, the chapter picker and the theme, so nothing runs off the edge.
- No editor, VS Code or terminal is shown, and **no machine is started** (it would cost a machine for
  nothing on a phone). Guess-first questions, pictures and "watch it run" traces all work as usual.
- Task steps say "Reading mode. Writing and checking code works on a laptop or tablet; your place is
  saved", instead of a Check button; Run buttons are hidden (there is no terminal). The keys hint is hidden.
- A browser test at 390 px checks the fit, the missing editor and buttons, and that no machine starts.

## The lab page, polished

- **No white flash:** VS Code stays behind "Opening VS Code..." until it is drawn in its dark theme with the
  chapter's file open (about 4 seconds on a first open), instead of showing a white, empty window first.
- **A quieter header:** Stop machine and Reset lab moved into a small Machine menu, each with one line
  on what it does. Reset (which deletes the learner's files) is no longer a red button one slip away from
  Stop, and still asks to confirm. Start machine stays in view whenever the machine is stopped.
- **One Check button:** the task box no longer repeats the Check button that is always in the bar below.
- **Code shows exactly what to type:** ligatures are off in VS Code and the Lite editor, so `===` and
  `>=` stay separate characters, as in the lessons.
- **Traces keep their place:** the lesson's markdown components are now stable between renders, so a
  "watch it run" trace no longer jumps back to row 1 when the lab page re-renders (the audit's open issue).

## A confident start: one clear next step, and checks that never fail tasks not reached yet

- **Coming-up tasks are not failures.** A check runs every task of the chapter, so pressing Check early
  used to show "0 of 2 passed" in red for tasks the learner had not even reached. Those tasks now show in
  grey as "Coming up in step N. Nothing to fix yet."; the headline counts only reached tasks ("1 of 1
  passed so far"), and the task dots stay neutral for them.
- **One clear next step.** The dashboard opens with "Continue where you left off" (lab, chapter, step and
  a progress bar, from the most recently touched chapter; the next chapter once one is complete) or, for a
  new learner, a single "Start here" card with the lab their onboarding goal picked. New read-only route
  `GET /api/me/next`; lab links take `?chapter=` so Continue lands on the exact step.
- **Signed-in learners land on their dashboard** at `/`; the marketing page stays at `/?home`.

## VS Code remembers open files per lab

- Opening the Java lab after the Go lab used to reopen the Go files in VS Code: every lab's folder is
  `/workspace` on the same address, so VS Code saw one project. Each lab now opens VS Code through its
  own workspace file (`/home/learner/.labbox/<lab>.code-workspace`, the same `/workspace` folder), so
  tabs are remembered per lab. Files, paths and the terminal are unchanged. Found by the owner.

## Fewer, better pictures: one per idea, where it is taught

- JavaScript from zero went from 114 pictures (9 per chapter, on tasks, recaps and try steps too) to
  39: one per concept, on the step that teaches it, plus two cooks on the async example. Pictures on
  task steps pushed the task and its Check button out of view; three drawings per idea repeated it.
- Seven worked examples gained a "watch it run" trace instead (the average, a sorted copy, a cart
  total, filter then map, three inputs to parseQuantity, a class refusing a bad step, line numbers).
- The validator enforces where pictures go (concept and example steps; diagrams also on try steps;
  one per step), and `CONTENT_STANDARD.md` explains why. 75 unused drawings were removed.

## Product and architecture audit (20 November 2026)

- Reviewed the learning workflow, execution environments, progress tracking and visualizations across 17 labs, 85 chapters and 176 tasks.
- Reproduced an open issue in the JavaScript loop walkthrough. Re-rendering the same lesson Markdown returned the trace from row 2 to row 1.
- Saved the audit and a Word summary of the completed changes in `~/Documents/LabBox/`.

## Lesson diagrams in light and dark themes

- Lesson pictures and technical diagrams now share an opaque charcoal or warm off-white canvas, colored shapes and visible connectors. Printed Inter labels and monospace code keep the same layout in both themes.
- Branch diagrams place each outcome in its own labeled box. SVG arrowheads belong to their individual drawing.
- Verified all 158 lesson figure placements in both themes. The production build and strict validation of 17 labs passed. Backend tests passed on Postgres and Redis (266) and SQLite (262, with 4 skipped).
- All 18 browser tests passed across two runs. The dev server completed 17 before reaching its signup limit. The text-size test passed against the production build with an isolated test database.

## JavaScript from zero: three pictures per concept

- Each of the 38 concepts now has three distinct captioned drawings, spread across the existing steps in all 13 chapters. The 114 pictures include 15 existing drawings, 26 from the preview, and 73 drawn for this sample.
- In the JavaScript light theme the notebook drawings use printed Inter labels, aligned numeric columns and monospace code.
- Chapter 7 shows how two names reach one object, what a copy preserves, and why changing a discounted copy leaves the original price alone.
- A browser check walks the JavaScript course, counts each concept's pictures, and checks captions, accessible descriptions, label fit and both themes on the lesson page.
- Checks passed on 20 November: 266 backend tests on Postgres and Redis, 262 on SQLite (4 skipped), 17 browser tests, the frontend production build, and strict validation of all 17 labs.

## JavaScript from zero: a new course (13 chapters, 26 tasks)

- New lab `javascript-basics`, plain style for beginners: functions, values and types (the `"2" + "2"`
  trap), decisions (`===`, never `==`), loops, strings, arrays (sharing versus copying, sorting numbers),
  objects (copy then change), counting with objects and Sets, array methods and arrow functions,
  errors (`TypeError`, `RangeError`, and the quiet `NaN`), classes with private fields, promises and
  async/await (the event loop, `Promise.all`, retrying), and a capstone report from messy CSV data.
- "The story of JavaScript" in chapter 1: static pages and round trips before it, Brendan Eich's ten
  days at Netscape in 1995, ECMAScript and TC39, Ajax, Node.js, ES2015; Mocha and LiveScript.
- Pictures, task cards and "watch it run" traces from the start. One folder per chapter; each chapter's
  check loads only its own file. Every task has a pass message that teaches, and typical mistakes
  (sorting numbers as text, sorting the caller's array, `>` at a boundary, missing lower-casing,
  `Number("")` being 0, awaiting in a loop, a blank line shifting line numbers) get their own advice.
- Six nodes on the languages skill map. 17 labs.

## Pictures everywhere: Python, Go and Java from zero

- **Task cards on all 79 tasks** of the three from-zero courses ("What your code should do": a call
  and what it gives back, with a short note where it matters). The 50 Python examples that can run
  were run against the solution; Go and Java examples repeat their task texts, which the checks enforce.
- **18 hand-drawn pictures** (15 new: labelled jars, a fork in the road, a running track, beads on a
  thread, an egg box, a guest list, a blueprint and houses, a plug and socket, a fire alarm, a result
  and an error note, envelopes with one address, a conveyor belt, a file cut into fields, two cooks,
  library shelves), placed in 33 chapters (Python 10, Go 12, Java 11 plus the pilot's three).
- **16 "watch it run" traces** in worked examples: the ticket price, counting passing marks, keeping
  the passing marks, tidying a product code, counting words, the smallest mark, and a pointer counter.
- A picture that shows code now gets it from the chapter (`code='...'`) instead of a manifest, so one
  drawing serves every language; the validator still checks the code is in a code block of the step.
  Trace cells keep their spaces.

## Hand-drawn pictures: a sketch in the dark theme, notebook paper in the light theme

- The lesson pictures are now hand drawn: handwritten words (Caveat, bundled with the app like the
  other fonts), slightly wobbly ink, a hatched band and a violet circle in the dark theme; blue pen
  and a yellow highlighter on cream paper in the light theme. Chosen by the owner from four styles.
- Code inside a picture stays in the code font. `pictures.json` lists it, and the validator checks
  that the same code is in a code block of the step, so learners always copy from a real code block.
  Java chapter 9's HashMap step now uses the phone book in its code too (`phones.get("Riya")`).

## Pictures in lessons: task cards, small drawings and "watch it run" (Java pilot)

- **Task cards**: a task can list up to three `examples` in `lab.yaml` (`call`, `gives`, an optional
  `note`); the task box draws them as "What your code should do", `greet("Asha")` -> `"Hello, Asha!"`.
  Additive: tasks without examples look as before (`examples` is an empty list in the API).
- **Small pictures** (`:::picture{name}`, new `Pictures.tsx`): line drawings in one style and the
  theme's colours for the everyday comparison a step uses. First three: the recipe card (the parts of
  a method), a form versus a notebook (array versus ArrayList), the phone book (HashMap).
- **Watch it run** (`:::trace{title}`, new `Trace.tsx`): a small table the learner steps through with
  Back and Next, one row at a time, the values that just changed highlighted and a note saying what
  happened. First two: `shortestWord("big kirana store")` and a map of totals filling up.
- Pilot in Java chapters 1 and 9. `CONTENT_STANDARD.md` gains the rules (small, consistent, one per
  step, never decoration). The validator rejects unknown picture or diagram names and traces without
  a table or with more than 12 rows; table lines no longer count as prose words.
- A new browser test drives the picture, the trace and the task card.

## Java from zero: the whole course (13 chapters, 26 tasks)

- `java-basics` is now **Java from zero** (same id, chapter 1 and its tasks kept, so progress is safe):
  methods, variables and types, decisions, loops, strings, arrays, classes and objects, interfaces,
  ArrayList and HashMap, exceptions, lambdas and streams, files and a command-line program, and a
  capstone (fix an inherited `Book` class with equals but no hashCode, then a monthly report from
  messy CSV data).
- **"The story of Java"** in chapter 1: before Java (C and C++, one build per machine, raw memory),
  Gosling's team at Sun, "write once, run anywhere", the JVM and garbage collector, a timeline from
  1991 to the six-month releases, Oracle and OpenJDK, where it is used, Duke.
- Written in the new **"explain, do not just state"** style (`CONTENT_STANDARD.md` section 3, after the
  owner's feedback on Go): each idea gets why it exists, an everyday picture (a recipe card, a phone
  book, a fire alarm, a conveyor belt, library shelves), the code walked through slowly and the common
  confusion, in more and smaller steps. Every chapter has a worked example, an easy-win warm-up, a
  try-it, two quick checks, a deep-dive and a recap.
- Two new pictures: `==` versus `equals` on two String objects, and two variables sharing one object.
- One package per chapter (`types/`, `decisions/`, ... `capstone/`), compiled on its own, so a compile
  error fails only that chapter; the runner honours `LABBOX_CHAPTER`. Every task has a pass message
  that teaches; failures start with "Not yet" and point the way (sorting the caller's list, missing
  lower-casing, a lost cause, ties without an order).
- Skill map: five new Java nodes after "Java methods". Tests: 261 on Postgres and Redis, 257 on
  SQLite, 15 browser tests, 16 labs valid.

## The teaching standard, applied to all of Python from zero and Go from zero

- Every chapter of both courses now has a **worked example** before its first task (a different problem
  solved line by line), an **easy-win first task** (task order changed where the harder one came first:
  Python chapters 5, 11 and 13, Go chapter 6), and **two quick checks** before the recap.
- **"The story of Go"** in chapter 1: before Go (Google, 2007), Griesemer, Pike and Thompson, the problem
  it solved, a timeline from 2007 to generics in 2022, who maintains it, where it is used, the gopher.
- **Pictures** for invisible ideas: the shared default list (Python), a slice's shared array, the error
  chain, copy versus pointer and goroutines side by side (Go).
- **Checks that teach**: every one of the 53 tasks has a pass message that says what went right; Python
  failures say "Not yet" with advice for the known mistakes (`//` instead of `/`, `>` at a boundary, the
  1900 rule, `split(" ")`, a missing `return`), always pointing the way rather than giving the answer;
  Go failures start with "Not yet".
- Tests updated for the longer chapters (the lesson flow walks 13 steps in chapter 1). Tests: 261 on
  Postgres and Redis, 257 on SQLite, 15 browser tests, 16 labs valid.

## The LabBox teaching standard, and its pilot in Python from zero

- `CONTENT_STANDARD.md`: the owner's bar (world class, yet calm and confidence-building) as a checklist:
  plain style for beginner courses and a simple story for advanced ones; **history in every course**
  (the world before, who built it and when, the problem it solved, a timeline, who maintains it, where
  it is used, a fun fact; accurate facts only); each chapter as why, idea, **worked example**, guess
  first, try it, **easy-win task**, next idea with a **picture**, stretch task, **two quick checks**, go
  deeper, recap; failures that say what happened, why and what to try; passes that teach.
- New `history` step type (additive) with blocks `:::before`, `:::solved`, `:::timeline` (a list drawn
  as a timeline), `:::usedby` (chips) and `:::funfact`; `:::diagram{name}` draws built-in pictures in
  the theme's colours (the first: "two names, one list").
- The results drawer shows a pass message when a check wrote one (green edge), not only failures.
- Lesson code shows exactly what to type: font ligatures off, so `>=` never turns into one symbol.
- Pilot: Python chapter 1 gains "The story of Python"; chapter 6 (Lists) is rewritten to the standard
  (worked example, warm-up first, the diagram, two quick checks, kinder checks that recognise a set
  losing the order, a list that still has duplicates, sorting the caller's list, smallest first, and
  a missing return). Tests now find lesson steps by type instead of by number, so lessons can grow.
  Tests: 261 on Postgres and Redis, 257 on SQLite, 15 browser tests, 16 labs valid.

## Go from zero: the whole course in one go (13 chapters, 26 tasks)

- `go-basics` is now **Go from zero** (same id; plain style, everyday examples, no story). The two
  original chapters keep their ids and tasks and sit at positions 5 (slices and errors) and 8 (maps and
  structs), where they belong in a from-zero course; their story intros became plain, and both gained a
  Go deeper card.
- New chapters, each in its **own package** (so code that does not compile in one chapter never breaks
  another chapter's check): 1. first program (`hello`), 2. numbers and text (`Percent` with the integer
  division trap, `FormatRupees`), 3. decisions, 4. loops (runes), 6. strings, 7. more slices (shared
  backing arrays: `TopN` must not sort the caller's slice), 9. methods and interfaces (`shapes`),
  10. errors in depth (`%w`, `errors.Is`, `errors.As`), 11. pointers (fix a value-receiver `Deposit`),
  12. files and a CLI (`encoding/csv`, `cmd/summary` with `-top`, stderr and exit code 1),
  13. goroutines (`FetchAll` concurrent in order, timed; `CountWords` safe under 200 goroutines).
- Checks: `LABBOX_CHAPTER` and `LABBOX_TASKS` now reach check scripts (additive; `checker.py`), so a
  big course checks only the chapter asked for: about 1.5 s a check instead of compiling 13 packages.
  The Go runner fails a chapter that does not compile with the compiler's message, and when a fatal
  error kills the tests (two goroutines writing one map) it names the crash on every task it left
  unreported instead of leaving them blank.
- Typical wrong answers were run and fail with their lesson (integer division, no zero padding, sorting
  the caller's slice, nil instead of empty, `%v` instead of `%w`, a lost strconv error, results out of
  order, a map without a lock).
- Skill map: Go is now a chain of 7 nodes from first steps to files and goroutines. Home screenshot
  retaken on chapter 13. Tests: 261 on Postgres and Redis, 257 on SQLite, 15 browser tests, 16 labs valid.

## Python from zero, chapters 10 to 13: the course is complete

- 10. Errors (`to_number` raising a clear `ValueError` that names the bad text, `safe_sum` returning the
  total and the bad values), 11. Files (`read_totals` from a CSV with the csv module, `save_lines`),
  12. Running a program (`summary.py` with argparse: the top categories, a friendly "File not found"
  on stderr with exit code 1, nothing printed on import), 13. Capstone (`monthly_report`: total, count,
  average, biggest, per category and the real line numbers of bad rows; fix the inherited `budget.py`,
  which crashes on a category nobody spent on, counts "on budget" as over and returns `None`).
- A real `expenses.csv` (a month, 6 categories, about 40 good rows) with the messy parts of a real
  export: a blank line, a missing amount, a word for an amount, an empty category.
- The checks run `summary.py` as a real program (stdout, stderr, exit code, import) and test files in a
  temporary folder, including a quoted value with a comma (catches `split(",")`) and a blank line before
  a bad row (catches counting rows instead of `reader.line_num`). Every typical wrong answer was run;
  one passed (`(0, [])` for an empty `safe_sum`) and the check now requires a float total.
- The finished course: 13 chapters, 27 tasks, about 220 minutes, plain style with everyday examples.
  Skill map: errors and files, then programs and the capstone. Tests: 261 on Postgres and Redis, 257 on
  SQLite, 15 browser tests, 16 labs valid.

## Lab page: a violet Check button

- Check is the one violet button on the lab page: first #6b5ffd from the owner's reference, which was
  too bright, then the muted #5048b8 the owner picked from three rendered options. White text, no glow;
  hover, pressed, focus and disabled states included. Same in the dark and light themes.

## Python from zero, chapters 6 to 9

- 6. Lists (`top_n` without changing the caller's list, `remove_duplicates` keeping the order),
  7. Dictionaries (`count_letters`, `total_by_category` over a list of expense records),
  8. Tuples and sets (`common_items`, `min_max` with `(None, None)` for an empty list),
  9. Functions in depth (fix the classic shared default list in `add_item`, which the starter really
  has; `total(*prices, discount=0)` with a keyword-only discount). 9 chapters, 19 tasks, about 140
  minutes.
- Checks written for the real mistakes: `top_n` that sorts the caller's list says "use sorted(), not
  .sort()"; `add_item` that shares one basket names the trap, and one that returns a copy says the
  caller's basket did not change; `total_by_category` accepts 200 and 200.0 alike; `total(100, 10)` must
  treat 10 as a price. Every typical wrong answer was run and fails with its lesson.
- Skill map: lists and dictionaries, then sets, tuples and functions. The browser test no longer counts
  skill nodes exactly. Tests: 261 on Postgres and Redis, 257 on SQLite, 15 browser tests, 16 labs valid.

## Python from zero, chapters 2 to 5 (the first lab growing into a full course)

- `python-basics` is now **Python from zero** (same id, so progress, XP and streaks stay): plain style
  with everyday examples, no story (the owner's choice for beginner courses). Chapter 1 keeps its tasks
  and tests; only its old story card became a short plain intro.
- New chapters, each with a "guess first", a terminal try, two tasks, a Go deeper card and a recap:
  2. Numbers and text (`average`, `format_price`), 3. Making decisions (`grade`, `is_leap_year`),
  4. Loops (`count_above`, `first_negative`), 5. Strings (`clean_name`, `count_words`). One file per
  chapter, so a broken file never breaks another chapter's check.
- Hidden tests cover the edges beginners miss (an empty list, `999.999` rounding to `₹1,000.00`, 1900
  and 2000, the limit itself, zero, extra spaces, tabs); typical wrong answers were run and each fails
  with the exact call, the wrong value and the right one.
- Labs that grow: learners who opened a lab before it gained chapters now get the new starter files
  when they next open it (`containers.top_up`). Their own files are never overwritten, a file they
  deleted stays deleted (a record next to their folder, outside /workspace), and a link they made out of
  their folder is never followed.
- Lite editor: the chapter's own file is no longer replaced by "the first file" (which became
  `decisions.py` once the lab had more files); chapter 1's starter TODOs now name their tasks.
- Skill map: two new nodes (numbers and decisions, loops and strings). Home screenshot retaken on
  chapter 2. Tests updated for a 5-chapter course (chapter 1 now earns the chapter's XP, not the whole
  lab's bonus; the lab reopens on chapter 2 once chapter 1 is done).

## Phase J, part 2: the admin page

- `/admin` (lazy-loaded; only admins ever download it) with six tabs: Funnel (bars with the share kept
  at each step, 7 to 90 days or all), Labs (every lab, then one lab's tasks ranked by confusion and each
  chapter's steps with "stopped here", average time and views), Learners (newest 50 or a username
  search), Machines (running now; Stop and Kill ask first and say what happens to the learner), AI spend
  (per day with bars, by model, top learners) and Errors (latest server errors with request ids).
- An Admin link on /labs for admins only; a learner opening /admin lands back on /labs.
- Browser test `e2e/admin.spec.ts`: a learner is kept out; an admin (granted with the CLI and revoked
  again at the end, even when the test fails) walks the tabs, opens a lab report and stops a learner's
  machine, whose lab page then says an admin stopped it.
- Tests: 257 passed on Postgres and Redis, 253 (plus 4 skipped) on SQLite, 15 browser tests.

## Phase J, part 1: admin data and routes

- `user.is_admin` and a new `analytics_event` table (migration 0008, additive). `scripts/labbox admin
  list|grant <name>|revoke <name>` decides who may open /admin; `/api/me` says `is_admin`.
- `app/analytics.py`, mostly from tables LabBox already keeps, so it covers the past:
  - funnel: signed up, opened a lab, passed a first check, finished a chapter 1, finished a chapter 2
    (7, 30, 90 days or all). On the dev data: 418, 336, 168, 164, 0.
  - per lab: where learners stopped (the step an unfinished chapter was left on for 2+ days), time per
    step (from "step" events, recorded from now on whenever a learner moves to another step), and tasks
    ranked by confusion (low pass rate, failed checks and hint use per learner).
  - learners (search), AI spend per day, by model and top learners.
- `/api/admin/*` (403 for everyone else): funnel, labs, one lab, learners, AI spend, recent server errors
  (the middleware keeps the last 200 in Redis), running machines with Stop and Kill (files stay; logged
  with the admin's name; the learner's lab page says an admin stopped it).

## Phase H6: operations (metrics, logs, health, error reports, CI)

- `GET /metrics` (Prometheus text format, no extra library): counters in Redis so all workers add up
  (requests by route template and status, response times, checks by result and time, logins, sign-ups,
  rate limits hit, machines stopped by reason, AI requests), and live numbers read when asked (machines
  running, learners active in 15 minutes and 24 hours, accounts, each background job's last run and
  result). Only the machine itself or a request with `METRICS_TOKEN` gets it; Vite and nginx never pass
  it on.
- `deploy/monitoring/`: a Prometheus scrape config and a Grafana dashboard (12 panels: active learners,
  machines, requests and errors, p95 by route, checks, stops by reason, rate limits, logins, AI, hours
  since the last good backup).
- Request ids (`X-Request-ID`, kept from a proxy or made new) in every response and log line;
  `LOG_FORMAT=json` for one JSON object a line; failed and slow requests logged as warnings.
- `/api/health` also reports the database and shared state (additive; `ok` keeps its meaning). The old
  test that compared the whole answer now checks the original fields are unchanged.
- Sentry error reports, off unless `SENTRY_DSN` is set; no cookies, headers, bodies or addresses are
  sent. The Privacy policy needs a line before it is turned on (pre-launch list).
- CI runs the fast tests on Postgres 16 and Redis 7.4 too.
- Tests: 249 passed on Postgres and Redis, 245 (plus 4 skipped) on SQLite; 14 browser tests (one hit the
  laptop's `ERR_NETWORK_CHANGED` once and passed 4 of 4 on repeat).

## Fix: the rate-limiter lab's load checks were borderline by design

- Both checks average over a 3-second run, but a run rarely starts on a whole second, so it touches 4
  one-second windows: a correct solution may let up to 4/3 of its limit through (66.7 a second for the
  global 50, 13.3 for alice's 10). The cut-offs were 60 and 14, so the solution failed whenever the run
  started early in a second. The cut-offs now come from that worst case plus a small margin (69.7 and
  14.3). Broken solutions still fail clearly (80 a second with no global limit, 20 for alice when each
  server counts on its own). Starter fails and solution passes, 5 runs out of 5.

## Fix: the worker's schedule is in UTC

- arq reads cron times in the machine's own zone unless told otherwise, so on this laptop (India time)
  the "21:00 UTC" backup was set for 21:00 India time and the daily image check for 03:00 India time.
  `WorkerSettings.timezone` is now UTC: the backup runs at 21:00 UTC, which is 02:30 in India, as
  documented. A test pins it.

## Phase H5: safety limits

- `app/limits.py`, every limit a setting (0 turns it off):
  - Disk: a learner's own files, all labs together, up to 500 MB; each lab's databases up to 1 GB
    (seeded lab data such as the 316 MB Postgres incident data does not count against the learner).
    Over it: the machine stops, starting and saving are refused, deleting and Reset lab still work.
  - At most 2 running labs per learner: starting a third stops the least recently used one.
  - A machine running 4 hours stops; one using all its CPU for 10 minutes (an endless loop) stops.
    CPU comes from the kernel's per-container counters, compared round by round.
  - Per-address limits: 60 sign-ups an hour, 30 wrong passwords a minute (10 per username), 120
    checks a minute. Only wrong passwords count, so logging in often is never slowed down.
- The reaper's round enforces them; a stopped machine keeps its files and the lab page shows why it
  stopped, with a Start machine button (`stopped_reason` in the workspace status, additive).
- This laptop has no filesystem quotas, so disk is measured each minute; hard XFS quotas on the server
  are on the pre-launch list.
- Tests: 240 passed on Postgres and Redis; 236 on SQLite plus the rate-limiter lab's load test, which
  sits right at its 60-a-second cut-off and fails when the machine is busy (it passed on rerun with
  every limit on and with each switched off; not caused by H5). 14 browser tests pass on 4 workers.

## Phase H3: background worker

- `app/jobs.py` with three jobs, scheduled by arq in `app/worker.py` (a second process, needs
  `REDIS_URL`; arq runs each scheduled job once even with several workers or servers):
  - images (at start, daily): every image the labs use is here; public ones are pulled when missing,
    unbuilt lab images are reported. 21 images on this laptop, all present.
  - networks (at start, hourly): removes lab networks that no container of that lab group uses, running
    or stopped, older than an hour, under the machine's lock. On this laptop: 85 networks, all in use.
  - backup (nightly, 21:00 UTC): `pg_dump` in a container of the server's own Postgres version into
    `/srv/labbox/backups` (owner-only), checked with `pg_restore --list` before it is kept, newest 14
    kept; SQLite gets a checked copy. The first backup was restored into a scratch database: every row
    count matched the live one (393 accounts, 496 workspaces, 854 XP events).
- `scripts/labbox jobs` shows when each job last ran; `--run <job>` runs one now.
- `deploy/labbox-worker.service` for a server. Tests use their own backup folder, never the real one.
- Tests: 232 passed on Postgres and Redis, 229 (plus 3 skipped) on SQLite.

## Phase H2: Redis for shared state, several workers

- `app/shared.py`: what the backend used to keep in one process now lives in Redis when `REDIS_URL` is
  set (in memory without it, exactly as before): the lock on each lab machine (start, stop, reset,
  chapter setup), the one-check-per-learner slot, the AI requests-per-minute counters and the reaper's
  lease (one worker reaps; another takes over within three rounds if it dies). Locks free themselves if a
  worker dies and are renewed while the work runs.
- The first copy of a lab's starter files now happens under its own lock: with two workers, both first
  requests copied the files at the same moment.
- Every worker serves the AI gateway on port 9000 (`SO_REUSEPORT`); migrations wait their turn on a
  Postgres advisory lock when several workers start at once.
- Lite editor: the file asked for last is the one shown, so the chapter's file is not replaced by the
  first-file open when the two answers come back in the other order.
- `deploy/labbox.service` runs 4 workers (needs `REDIS_URL`), and the dev app does too: `REDIS_URL` was
  appended to `backend/.env` with the owner's OK.
- If a page's code fails to download (Chrome drops downloads when the network changes; after a deploy the
  old files are gone), the app tries again and then reloads the page once, instead of staying blank.
- Tests: `LABBOX_TEST_REDIS_URL` runs them on Redis (a database other than 0). Checked with 4 workers on
  Postgres and Redis: all 14 browser tests pass; a killed worker is replaced and the reaper moves to a
  live worker. Backend: 226 passed on Postgres and Redis, 224 (plus 2 skipped) on SQLite.
- Fixed a test bug from H1: on Postgres, test accounts got ids 1, 2, 3, so the Docker tests reused the
  machine names of real dev accounts (id 1 is the owner's). No files were changed (checked), but 23
  machines and 8 networks pointed at deleted test folders; they were removed with the owner's OK. Test
  account ids now start at a random 8-digit number on both databases.

## Phase H1: Postgres

- `scripts/devdb.sh`: LabBox's own Postgres 16 and Redis 7 in Docker, on localhost only and on their own
  ports (55432, 56379), so they never clash with a Postgres or Redis already on the machine. The password
  is made once at random (`/srv/labbox/devdb.password`, only the owner can read it); `devdb.sh url`
  prints the lines for `backend/.env`.
- The backend runs on Postgres when `DATABASE_URL` points at it (`psycopg` 3 driver, a pool with
  pre-ping). Without it, SQLite as before. All migrations run unchanged on Postgres.
- `scripts/labbox db-copy`: copies SQLite to an empty Postgres, table by table in foreign-key order,
  keeps the ids, moves the id sequences past the highest copied id, and compares row counts. The source
  is opened read-only, and targets that already hold rows are refused. A practice copy of the dev database
  moved 3054 rows in 11 tables with every count matching and the SQLite file byte for byte unchanged.
- Tests stay on SQLite; `LABBOX_TEST_DATABASE_URL` runs the whole suite on Postgres (only a database
  named `*_test`). Both runs green: 219 passed on SQLite (plus 1 Postgres-only test skipped), 220 on
  Postgres.
- Switched the dev app over (owner's OK): backend stopped, 3054 rows copied with every count matching,
  `DATABASE_URL` appended to `backend/.env` (the old SQLite line stays above it; delete the new line to go
  back), SQLite kept as `/srv/labbox/labbox-sqlite-before-h1.db`. All 14 browser tests pass on Postgres;
  new accounts continue at id 319.

## Home: fresh lab screenshots, now from all 16 labs

- All shots retaken with the current lab page (task stepper, icon Hint and Ask AI, Aa menu), and five
  labs added: Spring Boot, Express, FastAPI, Java basics and Python basics. 26 shots in all.
- `tools/home-shots.mjs`: an optional wait per shot (Spring Boot needs its build to finish), and it
  types the file name into VS Code's Quick Open box itself, never into the editor that the chapter
  now opens on its own.

## Home: the screenshot frame glows in the lab's own colour

- The glow and border around the "Inside a lab" screenshot follow the lab shown: Redis red, Spring
  green, Postgres blue, Go cyan, Java orange, and so on (`TONES` in `HomeSections.tsx`, taken from each
  lab's cover; dark covers use their bright accent). A new lab without a colour falls back to red.

## Home: a cleaner, smoother FAQ section

- The heading and a short line with the contact address sit on the left (they stay in view while you
  scroll); the 8 questions run down the right as one numbered list with thin dividers.
- Answers slide open smoothly, the round + turns into an x, the open row gets a red edge and a faint
  glow, and only one answer is open at a time (`details name`). Motion is off for reduced-motion users.

## Lab page: a calmer task area, and each chapter opens its own code

- The task area is a quiet stepper: "Task 1 of 3", one dot per task (a pill for the current one, green
  when passed), and the task's real title instead of its id. Check is the one big button; Hint (with
  the hints left as a small badge) and Ask AI are icon buttons beside it.
- Switching chapters opens that chapter's code: the learner's files stay, and the chapter's file opens
  at its section (Redis chapter 6: `app.py` at `# ---------- chapter 6`). It finds the TODO that names
  one of the chapter's tasks, else a `chapter <n>` marker, else the README, else the first TODO
  (`backend/app/focus.py`, route `POST /api/labs/{lab}/chapters/{chapter}/focus`). Works in Lite and in
  real VS Code: the `labbox-defaults` extension (now 1.3.0, with a small `extension.js`) opens the file
  the backend names in `/tmp/labbox-open.json`. On another server, run `scripts/openvscode.sh` once.

## Lab page: text size per area (the Aa menu)

- An **Aa** button in the lab's top bar opens "Text size": presets **S / M / L / XL** (90, 100, 115,
  130%) and a slider per area from 80 to 150%: **Lesson**, **Tasks** (task cards, incident pagers,
  the task bar, the tutor), **Code editor** and **Terminal**. Reset goes back to 100%. Saved on this
  device (`labbox.textSize`).
- Lesson and tasks resize at once (CSS zoom), and so do the terminal and the Lite editor. Real VS Code
  reads font sizes only when it starts, so a new size reloads the IDE frame (files and tabs stay); the
  sizes reach it through the start page (`lb_fs`, `lb_ts`).
- VS Code's font sizes are no longer fixed in the machine `settings.json` or the `labbox-defaults`
  extension (now 1.2.0), which would have overridden the learner's choice. On another server, run
  `scripts/openvscode.sh` once to install the new extension.

## Home page: a different real lab on every visit

- "Inside a lab" now picks one of **21 real screenshots** at random on each page load: 12 labs, from
  Redis caching and the Postgres checkout incident to the rate limiter's load balancer, a Go till, a
  git history graph and Linux logs. The window title names the lab and chapter.
- `frontend/tools/home-shots.mjs` captures them (demo learner `riya`, a fresh browser profile and a
  reset per lab, a real terminal command each); `frontend/tools/home-shots.py` turns them into
  `public/images/labs/*.webp` (about 110 KB each, only one is loaded) and `src/homeShots.json`.
- IDE: VS Code no longer offers to install "recommended" extensions (there is no marketplace in labs,
  so the Install button led nowhere).

## Home page: a real lab screenshot and a calmer AI track

- **Inside a lab** is now one large, real screenshot of a lab (Redis chapter 6: the lesson, VS Code
  with `app.py`, a terminal talking to a live Redis) in a framed window with a soft red glow, and
  under it six features, each an icon, a title and one sentence. The six dense mock cards are gone.
- **AI labs**: four quiet stage cards (a large faint stage number, the title, one sentence, "6 labs"
  with three example labs and "+ 3 more") instead of four numbered lists of all 24 labs.
- Fix: leaving a chapter while its setup was still running left the "Setting up this chapter" banner
  and a disabled Check button behind for good.

## Home page: AI labs first, "Inside a lab", FAQs above the footer

- Positioning: LabBox is marketed as AI labs, with system design, languages, databases and DevOps
  around them. Hero: "Learn AI by building it, not watching it." The pill says "AI track launching",
  honestly, because no AI lab is live yet.
- "How a lab works" (predict, checks, hints, streaks) is replaced by **Inside a lab: not exercises,
  real systems.** Six cards, each with a real artifact: a model call with its `lab requests` cost
  table and a grounded JSON answer, load-test gauges, a live incident pager, the tutor asking
  instead of telling, a graded design review, and your own machine's services.
- New **AI labs** section: the planned 24-lab track in four stages (Foundations, Retrieval, Agents,
  Production), marked "Launching". The other tracks follow as "Also on LabBox".
- **FAQs** as a section just above the footer (two AI questions plus the main ones, "All questions"
  links to /faq); the home footer no longer links to the FAQ. New meta description and page title.
- The IDE has no extension marketplace any more (read-only extensions, no confusing search).

## Redis in practice, block 3: production Redis (chapters 9 to 13)

- 9. **Streams and consumer groups:** why pub/sub loses messages; an order stream; a kitchen group
  that acknowledges work; reclaiming a crashed worker's payments with `XAUTOCLAIM`. Go deeper:
  trimming, at-least-once delivery, poison messages, when Kafka fits better.
- 10. **Memory and eviction**, a timed incident: Redis at its 64 MB limit refuses writes with the real
  OOM error. Find the runaway key (`--bigkeys`, `MEMORY USAGE`) and remove only it; choose a
  `volatile-*` policy (an `allkeys-*` policy is refused: it may evict carts and sessions).
- 11. **Persistence:** someone switched durability off; enable AOF with `everysec`, take a fresh
  `BGSAVE`; a graded design review on RDB plus AOF and on `appendfsync always`.
- 12. **Replication and clusters:** a second Redis server (new service `replica`) becomes a live
  replica (`REPLICAOF`); customer 42's cart and wishlist named with a hash tag so a cluster keeps them
  in one slot (the check computes real cluster slots: 10688 and 6132 without the tag, 4672 with it).
- 13. **Capstone, production is slow:** the ops dashboard's `KEYS` replaced with `SCAN` (verified with
  `INFO commandstats`), the culprit found in `SLOWLOG` and removed with `UNLINK` (a blocking `DEL`
  shows up in the slow log and is refused); a final graded design review.
- Fixed while testing: Redis checks `maxmemory` only when a script starts, so the incident fill runs in
  batches (one script filled 200 MB and the container was killed); the replica gets a writable `--dir`
  and the primary `--repl-diskless-sync-delay 0`. Verified tempting wrong answers fail with the right
  lesson. The course: 13 chapters, 32 tasks, 4 graded design reviews, about 5 hours.

## Redis in practice, block 2: Redis inside a real app (chapters 5 to 8)

- 5. **Redis from Python:** the client and its connection pool, strings back from Redis, `{}` for a
  missing hash; a profile API from a hash; a 2000-row import made fast with a pipeline. The check
  counts round trips (Redis's `total_reads_processed`): one by one is about 2000, a pipeline about 5.
- 6. **Caching for real:** cache-aside with a TTL, invalidation on a price change (delete, do not
  update), and a cache stampede: 30 requests at once on an empty cache must make at most 2 calls to
  the slow billing system (`SET NX` with a TTL). Go deeper: jitter, early refresh, negative caching.
- 7. **Atomic operations:** check-then-act races; the OTP limiter; loyalty redemptions made atomic
  with a Lua script (20 redemptions at once from 500 points: exactly 5 succeed, balance 0).
- 8. **Distributed locks:** `SET NX PX` with a token; 30 people booking one table at once, exactly one
  wins; release only your own lock (compare and delete in Lua); a graded design review on lock
  expiry during slow work, failover, and fencing tokens.
- The app's TODOs follow the chapters; every check exercises the running app with real concurrency.
  Verified on the running starter: each task fails for its intended reason (2000 round trips, 30
  billing calls, 20 redemptions, 30 bookings, a stolen lock). 21 tasks in 8 chapters, about 3 hours.

## The Labs page uses the home page's tiles

- After login, labs were shown as heavier cards (paragraph, three chips, a progress bar, an Open
  button) that did not match the home page. They are now the same tiles as the home page grid: the
  cover, the title, one quiet line (track, level, minutes), the whole tile clickable, plus a thin
  progress line ("2 tasks · 1 chapter", "1 / 3 tasks", or "✓ Done"), aligned at the bottom.
- The rate limiter's cover is now nginx with Redis, so it no longer looks like the Redis lab.

## One logo colour everywhere

- The LabBox mark took the page's accent colour: red on the home page, blue on the login page, white
  in the app. It now always uses the brand red (`--brand-red`: `#d1605a`, `#b8463f` in light mode)
  with a white prompt, and the favicon is red too.

## Redis in practice, block 1: from zero (chapters 1 to 4)

- The Redis lab becomes a course from "what is Redis" to production. Block 1, the beginner chapters:
  1. **What Redis is:** a shared dictionary in memory; `SET`, `GET`, `DEL`, `EXISTS`; atomic
     counters (`INCR`, `DECRBY`) and the race condition they prevent; key naming; `SCAN` not `KEYS`.
  2. **Keys that expire:** `EX`, `EXPIRE`, `TTL` (-1 and -2), `PERSIST`; plain `SET` dropping a
     timer and `KEEPTTL`; sliding sessions; how Redis actually expires keys.
  3. **Hashes and lists:** a menu and a customer profile as hashes (`HINCRBY`), why a hash beats a
     JSON string, a first-in first-out order queue, and why `LMOVE` keeps work safe.
  4. **Sets and sorted sets:** unique visitors, `SINTERSTORE`, a live leaderboard, and HyperLogLog
     for counting distinct visitors in 12 KB.
  Each chapter: story, concept cards under 120 words, a guess, a try, 3 tasks, a "Go deeper" card
  for experienced engineers, a recap. 12 new tasks, each with a 3-step hint ladder.
- Chapter setups seed real data to work on (bean stock, leftover temp keys, a session without a
  timer, a promo about to expire, two outlets' customers). Checks read the real Redis and refuse
  shortcuts (deleting the stock, overwriting the session, changing the outlet sets).
- The caching and rate limiting chapter stays as chapter 5 until blocks 2 and 3 replace it.
- The chapter shape test now checks the spec's rule (1 to 3 concept or example steps, at most 4
  tasks) instead of a 9-step cap. Task cards in live labs no longer say "fix the running system".

## Phase G, step 5: the system-design template

- `scripts/labbox new-lab <id> --template system-design`: two app copies behind nginx (service `lb`),
  Redis, a k6 live check with gauges and a graded design review, based on the rate-limiter lab, built
  from `labbox/python:v1` only. A lab made from it builds and passes `test-lab`.

## Phase G, step 4: the rate-limiter lab (lab 16)

- New lab `rate-limiter` (system-design, intermediate, 2 chapters). The learner's FastAPI app runs as
  two copies (`bash run.sh`, ports 8001 and 8002) behind a real nginx load balancer
  (`nginxinc/nginx-unprivileged`, service `lb`, resolving the workspace per request so it can start
  first), with Redis. The starter's in-memory limiter lets a client through at about twice its limit.
- Chapter 1: a per-key limit in Redis across both copies. Chapter 2: a global limit, then a design
  review (Redis down, why two servers broke it, bursts at window edges) graded with `tests/rubric.yaml`.
- The live check runs k6 through the load balancer with fresh API keys each run: one key at 30
  requests a second must get about 10 through while another at 4 a second is never blocked, p95
  under 50 ms; ten keys at 80 a second in total must be held to about 50. Gauges show the rates and
  latency. Verified: the running starter fails with "got 23 a second through. Each server counts on
  its own"; a half solution passes chapter 1 only.
- System design skill map (`tracks/system-design.yaml`). The home page grid stays at 15 cards; the
  lab is in the catalog. Browser test for the design review (answers, scores, feedback, reload).

## Phase G, step 3: design review steps, graded against a rubric

- New step type `design`: 1 to 5 short written questions (`:::ask{id=...}` blocks), with a rubric in
  `tests/rubric.yaml` that never reaches the browser. The tutor model grades each answer, asking for
  JSON; replies are matched to the rubric and clamped (a model cannot give more points than a
  criterion has, or invent criteria), a bad reply is retried once, and if grading still fails the
  learner sees "could not grade right now" instead of a made-up score. Answers under 20 characters
  are scored 0 without a model call.
- Every attempt is stored in the new `design_answer` table (migration 0007, additive) and the last
  one comes back with the chapter progress. +30 XP once, at half the points; never blocks completion.
- `POST /api/labs/{lab}/chapters/{chapter}/design`; the lab page shows the questions, a score per
  question and a line of feedback per rubric point, and lets the learner improve and resend.
- `labbox validate` refuses a design question without criteria. Tests with a scripted fake model.

## Phase G, step 2: gauges for check metrics

- `@@METRIC` values are now gauges in the results drawer: a bar for the value and a tick for the
  target, green when met, red when missed, grey without a target. Friendly names and units for the
  usual metrics (`p95_ms` is "p95 latency, ms", `error_rate` is "errors, %", `rps` is
  "throughput, req/s"). The Postgres incident browser test checks the gauge turns from red to green.

## Phase G, step 1: load tests in checks (k6)

- The checker image now has k6 v0.55.0 (Grafana's load tester, copied from the `grafana/k6` image)
  and `labbox_k6`, a small helper for live checks: `labbox_k6.run(script, env)` runs a k6 script and
  returns p50, p95, p99 and max latency, requests, requests per second, error rate, and every custom
  counter; `labbox_k6.report_metric(name, value, target, better)` prints the `@@METRIC` line.
- Docker test: a 40-request load test against a tiny server inside the checker, as uid 1000 with no
  capabilities.

## The lab's logo behind the lesson

- Every lab shows its own technology logo (from its cover: Redis bricks, Python snakes, Duke for Java,
  the Git mark...) very faintly behind the lesson, large, low on the right and slightly tilted, with
  a soft glow of the brand's colour from the top-right corner. Pure CSS in the lesson panel, behind
  every card and never clickable; about 6.5% opacity (7% in light mode). No animation.
- `frontend/src/brand.ts` picks the logo from the lab's cover credit and the colour from the same
  brand palette as the covers. The Duke, SQL, Express and Nginx logos were added to `public/logos`.

## A premium IDE: LabBox Dark, JetBrains Mono, IDE | Lite

- "LabBox Dark", a VS Code colour theme in the labbox-defaults extension (now 1.1.0): the app's greys
  around the code, GitHub's code colours (purple functions, orange types and parameters, red keywords,
  blue strings), a green accent on the active tab, activity bar and badges, white buttons.
- JetBrains Mono (OFL) inside the IDE's editor and terminal: `scripts/openvscode.sh` copies the font
  files to `/srv/labbox/openvscode/fonts`, the backend serves a fixed list of them at `/ide-fonts/`, and
  the proxy adds the `@font-face` rules to the IDE's start page.
- A machine whose IDE is already running restarts it when the shared setup changes (new extension,
  theme or settings), so everyone gets updates without a Reset.
- The switch now reads "IDE | Lite" ("VS Code" is Microsoft's trademark; the IDE is OpenVSCode
  Server). Screens under 900px always get Lite.

## Typing in VS Code keeps the machine awake

- The idle reaper only saw plain HTTP requests through the proxy, not websocket traffic, so a learner
  working only in VS Code could have their machine stopped after 15 minutes. Browser-to-machine
  websocket messages of 64 bytes or more now count as activity (at most one database write a minute);
  smaller keep-alives do not, so an abandoned tab still lets the machine stop. Test added.

## VS Code: upgrade machines made before it

- Machines created before VS Code was set up had no VS Code mount, so VS Code could not start in them
  ("VS Code is taking longer than usual to start"). Opening VS Code now recreates such a machine (and
  gives a no-network lab its private network): `/workspace` lives on the host, and the learner's home
  folder is copied into the new machine, so nothing is lost. Docker test added.

## Real VS Code in the lab

- Labs now open in real VS Code: openvscode-server (Gitpod's open-source VS Code, MIT) runs inside the
  learner's own machine, as the learner, and shows in the editor area through the signed-in proxy at
  `/ide/{lab}/` (HTTP and websockets). Explorer, tabs, command palette, VS Code's terminal, and Python
  IntelliSense from the free Python extension (Open VSX). A "VS Code | Classic" switch in the bottom
  bar goes back to the built-in editor (which keeps AI completion); Classic reopens files fresh.
- `scripts/openvscode.sh` downloads it once to `/srv/labbox/openvscode` (mounted read-only into every
  machine, so no image rebuild) with the Python extensions and `labbox-defaults`, a tiny extension of
  default settings (`tools/vscode-defaults`).
- Defaults (Dark Modern, 15px, auto-save so Check sees the latest code, no telemetry, no workspace
  trust prompt, no Copilot chat panel) are added to VS Code's start page by the proxy, early enough
  for workspace trust.
- VS Code starts only when the lab page opens it (Classic users never pay for it); each machine gets
  `IDE_EXTRA_MEMORY_MB` (512) more memory while it is on; a per-user, per-lab connection token, so
  requests that skip the proxy are refused; labs without a network get a private one (still no internet).
- Found while testing: Docker's default address pool gives every lab network a /16 and runs out after
  about 30 networks ("all predefined address pools have been fully subnetted"). Lab networks now get a
  /28 each from `LAB_SUBNET_POOL` (10.88.0.0/16): room for 4,096.
- Tests: `test_ide_docker.py` (proxy, defaults, learner user, no capabilities, read-only mount, token,
  isolation, private network and subnet) and a browser test for VS Code and the switch. The older
  browser tests pin the classic editor.

## A VS Code-style editor

- Code at 15px JetBrains Mono with ligatures and a 24px line height, GitHub's code colours (red
  keywords, blue strings and numbers, orange types, purple built-ins, italic comments) on the app's
  greys, and VS Code's gold, purple and blue bracket pairs.
- Minimap, indent and bracket guides, sticky scroll, smooth cursor and scrolling, Ctrl+wheel zoom.
- Tabs with file-type icons, a green top line on the active tab and VS Code's dirty dot; the same
  icons in the file tree; a breadcrumb path above the code; a status bar with save state, line and
  column (and selection size), spaces, encoding, language and the AI on/off switch.
- A friendlier empty state with the shortcuts when no file is open.

## The app in GitHub greys

- The app-wide theme moves from the old blue (`#7c9cff`) to the GitHub greys of the home and login
  pages: charcoal `#111512` background, grey panels, white primary buttons (black in light mode), and
  GitHub's green, red and amber for pass, fail and warnings. Light mode uses GitHub's light greys.
- The editor gets matching `labbox-dark` and `labbox-light` Monaco themes (same background, quieter
  line numbers, grey ghost text), and the terminal uses the same greys, so the lab reads as one surface.
- The login page's blue and purple showcase is unchanged (it has its own colours).

## AI completion: fixes from trying it for real

- An empty text after the cursor made Ollama answer like a chat model (a markdown rewrite of the whole
  file) instead of filling in the middle; at least a newline is now always sent.
- Markdown fences are stripped from suggestions, and a suggestion stops at the first blank line.
- The solution guard now compares code with spaces and quotes removed but symbols kept, so
  `HSET menu "filter coffee" 30` still matches an unquoted copy, while similar but different code
  (`n % 2 != 0` next to the solution `n % 2 == 0`) is no longer blocked.

## Editor: AI code completion

- Grey ghost-text suggestions at the cursor once typing pauses (400 ms); Tab accepts, typing on
  ignores. A "✦ AI on/off" switch in the editor bar, remembered per browser, on by default.
- New alias `lab-code` (default `ollama/qwen2.5-coder:1.5b`, a fill-in-the-middle code model, free
  and local; `scripts/ollama.sh` pulls it). The gateway gained OpenAI-style `/llm/v1/completions`
  with `suffix`.
- Route `POST /api/labs/{lab}/complete` sends the code around the cursor (2,000 characters before,
  600 after), trims the suggestion to at most 6 lines, and drops any suggestion that would write a
  line of the task's reference solution (the tutor's guard).
- Completions have their own limits (30 a minute, 200,000 tokens a day, `LLM_COMPLETION_*`), so
  typing never uses up the tutor's budget. `AI_COMPLETION=false` turns the feature off server-side.

## Editor: offline code completion

- New `frontend/src/completions.ts`: completion for Python, Java, Go, SQL and shell (JavaScript and
  TypeScript already had Monaco's full language service). Keywords, built-ins, the library calls the
  labs use (redis-py, FastAPI, Spring, Postgres functions), and snippets (`def`, `for`, `ifmain`,
  `sout`, `iferr`, `@app.get`...). Names from every open file are suggested too.
- `.go` and `.sql` files now get syntax colouring. No AI and no network: instant and free, and it only
  finishes names, never a task's solution. AI completion is planned for AI labs, behind a per-lab switch.
- New browser test `e2e/editor.spec.ts`.

## Tutor: easy to find, harder to trick

- "✦ Ask AI" in the lab footer next to Check and Hint, on every step, for the current task (it turns
  into "✦ Review" once the task passes). The tutor is available before the first Check too.
- Replies render as formatted text. Code blocks are removed from tutor replies (the tutor gives
  nudges, not code); a reply with almost nothing left becomes the safe nudge.
- The leak guard now compares words (quotes and punctuation do not hide a copied line) and also
  covers the commands in `solution/apply.sh`, minus anything the lesson text already shows. Found
  live: the local model handed out the full `HSET menu ...` command; that reply is now blocked.

## Phase E: the ai lab template

- `scripts/labbox new-lab <id> --template ai`: a Python lab with `llm.enabled`, `FROM labbox/ai-python`,
  a first "barista bot" chapter, and a deterministic check that hands the learner's code a fake
  OpenAI client and grades the request (model alias, messages) and the returned text.
- Commented pgvector and qdrant service examples for RAG labs in the template's `lab.yaml`.
- README: the gateway, the models, the budget settings, the tutor and how AI labs are checked.

## Phase E: labs talk to the gateway

- `llm: {enabled: true}` in a lab is now allowed (it was refused until Phase E). Such a lab gets a
  private network and a tiny relay container (`alpine/socat`, read-only, no capabilities, user
  65534) that answers as `gateway:9000` and forwards only to the LLM gateway.
- The workspace gets `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `ANTHROPIC_BASE_URL`, `ANTHROPIC_API_KEY`
  and `LABBOX_GATEWAY`; the key is a lab token for that user and lab only. Real provider keys never
  enter a container.
- `lab requests` (and `lab requests --last`) in every image built from the new base.
- New image `labbox/ai-python` (OpenAI and Anthropic SDKs).
- Docker acceptance tests: the OpenAI SDK reaches `lab-chat` with only the injected env vars, a
  used-up budget shows a clear 429 inside the lab, and the server's provider key is nowhere in the
  container (env, files, process list).

## Phase E: AI tutor and code review

- "✦ Ask the tutor" under a task once a check has failed: a Socratic nudge built from the task text,
  the hints already revealed (never the unrevealed ones), the last check result and the learner's
  files (capped). "✦ Review my code" once the task passes: a short PR-style review, no XP.
- Both go through the LLM gateway as `lab-chat-smart` and count against the learner's daily budget.
- Leak guard: if a reply contains any line of the reference solution (whitespace-insensitive), it is
  replaced by a safe nudge that only repeats a hint the learner already paid for. Tested on 20 tasks
  with a model that tries to paste the solution: nothing gets through.
- New routes `POST .../tasks/{task}/tutor` and `.../review`; the lab browser test asks the tutor.

## Phase E, step 1: the LLM gateway

- New `backend/app/llm_gateway.py`, its own small app on port 9000 (`LLM_GATEWAY_PORT`), started by
  the backend and bound to the Docker bridge address. OpenAI-style `/llm/v1/chat/completions`
  (with streaming), `/llm/v1/embeddings`, `/llm/v1/models`; Anthropic-style
  `/llm/anthropic/v1/messages`; and `/llm/requests` (the learner's last 10 calls, or `?last=true`).
- Labs ask for aliases (`lab-chat`, `lab-chat-smart`, `lab-embed`); `LLM_MODELS` maps them to a
  provider and model. Providers: `ollama` (free, local, the default), `openai`, `gemini`, `fake`
  (tests). Real keys stay on the server; paid providers are only used if the owner maps an alias to one.
- Lab keys are tokens scoped to one user and lab; login and preview tokens are refused, and the
  other way round. Budgets per user: 50,000 tokens a day, 20 requests a minute, replies capped at
  1,024 tokens, with clear 429 messages. Every call is logged in the new `llm_request` table
  (migration 0006, additive) with tokens, cost and latency.
- `scripts/ollama.sh` runs Ollama in Docker on localhost and pulls `qwen2.5:0.5b`, `qwen2.5:1.5b`
  and `nomic-embed-text`. 12 new tests use the fake provider.

## Batch 2, lab 4: Postgres transactions and locks

- New lab `postgres-transactions-and-locks` (databases, intermediate, 2 chapters, 4 tasks). Chapter 1:
  fix a negative wallet, add a CHECK constraint, and write an all-or-nothing `transfer()` function
  (overdrafts and unknown wallets must raise and change nothing). Chapter 2, an incident: a forgotten
  "nightly-report" transaction locks order 42; end it with `pg_terminate_backend` and set
  `idle_in_transaction_session_timeout` on the database.
- The checker tries the learner's database only inside transactions it rolls back, with a 2 s
  `lock_timeout`, so a Check never changes their data and never hangs.
- The home grid stays at 15 cards: 13 live labs, plus Docker and Kubernetes as "coming soon"
  (the Nginx card is dropped until that lab exists).

## Batch 2, lab 3: Git without fear

- New lab `git-without-fear` (devops, beginner, 2 chapters, 5 tasks). Chapter 1 builds a real `shop`
  repo: commit, branch, merge. Chapter 2 builds `kitchen` plus a bare `kitchen-origin.git`: amend a
  secret out of an unpushed commit, then `git revert` a pushed typo without rewriting history.
- Setup commits use fixed authors and dates, so every learner gets the same hashes; the live check
  reads the repo read-only and verifies the pushed commits are still in `main`.
- New chapter option `setup_user: learner` (default `root`, unchanged for existing labs): lab
  containers drop every capability, so root cannot write the learner's files.

## Batch 2, lab 2: Linux on call

- New lab `linux-on-call` (devops, beginner, 2 chapters, 5 tasks). Chapter 1: three log tools
  (`count_5xx.sh`, `top_ips.sh`, `slowest.sh`) built from awk, sort, uniq and head. Chapter 2: empty a
  runaway log without deleting it, and `fix_perms.sh` (executable scripts, a 600 secrets file).
- Checks run the learner's scripts on logs and server folders they have never seen (generated in the
  checker), so hardcoded answers fail.
- New skill map `tracks/devops.yaml`. The "Learn DevOps" goal now starts with this lab. The home
  grid shows it live; the home test checks that DevOps has labs and AI is "Soon".

## Batch 2, lab 1: Redis in practice

- New lab `redis-in-practice` (databases, intermediate, 2 chapters, 5 tasks) with a real Redis 7.4
  service next to the workspace. Chapter 1 in `redis-cli`: a hash, a key with a TTL, a sorted set.
  Chapter 2 in a FastAPI app: a cache-aside price cache (60 s TTL) and an OTP rate limiter (3 a minute).
- Live checks read Redis and call the learner's running app over HTTP (cold call slow, warm call
  under 0.3 s; 200, 200, 200, 429). No learner code runs in the checker.
- New skill map `tracks/databases.yaml`. The home grid shows the lab live instead of "coming soon".
- `test_skill_map_lights_up` now checks the languages map is in the list, not that it is the only one.

## Hero product tour

- The hero subtitle is rewritten to paint the picture: a real Linux machine in the browser, code on
  one side, a terminal on the other, and a guide checking every step.
- The hero terminal is replaced by a product tour (`frontend/src/components/HeroTour.tsx`): a small
  copy of a lab playing the four moves of every lesson (Read, Guess, Code, Check). Each loop shows
  a different one of the 11 labs, in a shuffled order per visitor.
- Tabs jump to a step and pause; a play/pause button; still frames for reduced motion.
- Opt-in sound (off by default): soft key ticks, a pick sound and a chime on pass, generated with
  Web Audio. No audio files, no paid service.

## No more "chai"

- Every "chai" in the app is replaced (165 places in 56 files: lab stories, starters, solutions,
  hidden tests, the SQL lab's sample data, a drill, the home page demo and hero terminal, templates,
  specs, backend and browser tests): masala chai -> filter coffee, cutting chai -> cold coffee,
  chai stall -> coffee stall, Chai Point -> Brew Point, chai -> coffee. The SQL task id
  `q_paid_chai` is now `q_paid_coffee`. Words like "chain" are untouched; the two spec documents and
  older changelog entries keep their history.
- The JavaScript lab's ordering check expected prices from the old item name; updated.
- All lab images rebuilt; every lab passes `test-lab` again.

## SQL gets its own cover

- SQL from zero no longer shares the Postgres elephant: it has our own generic SQL mark (an amber
  database with "SQL" on indigo, `tools/logos/sql.svg`), since SQL is a language, not a product.
  The elephant stays on the Postgres lab. Use `--logo sql`.

## Home page: hand-picked lab cards

- "Pick a lab" shows a chosen 5 x 3 set instead of the first six labs: Express, FastAPI, Go, Java
  basics, Spring Boot, JavaScript, Python basics, SQL from zero, the Postgres incident, then six
  "Coming soon" cards (Redis, Git, Docker, Kubernetes, Linux, Nginx; not links until the labs exist).
  A "See all labs" button below opens the labs page (sign up first for visitors). The lists are
  `FEATURED` and `COMING_SOON` in `HomePage.tsx`; a coming-soon card hides itself once that lab is
  live. Covers for the coming-soon cards are in `frontend/public/covers/`.
- The closing panel has no FREE sticker, and its button says "Start your first lab".

## Duke on the Java covers

- Java basics shows Duke, the Java mascot, waving on Java orange; Java collections shows Duke giving a
  thumbs up on Java navy. Both keep a small Java logo badge.
- Duke artwork: Sun Microsystems released Duke under the BSD license; the SVGs come from Wikimedia
  Commons (`tools/logos/LICENSE-duke` has the sources). Use `--logo duke-waving,java` or
  `--logo duke-thumbsup,java`; the credit then names both sources.

## Cleaner covers and closing panel, new Java cover, softer grid

- Lab covers: the dot pattern and the small dots on the rings are gone (logo, rings and light only).
- Java covers (java-basics, java-collections): Java blue (#1b4f80 to #08172b) instead of orange, so
  the red flame and the blue cup both stand out. Picked from six candidates.
- The red closing panel on the home page has no dot texture now.
- The page grid is fainter (dark #161a17, light #edebe6).

## Home page: the hero terminal shows 11 different labs

- The hero terminal plays short sessions from all 11 live labs (Postgres incident, Python, FastAPI,
  Spring Boot, JavaScript, Go, SQL, Express, Java basics, Java collections, Python collections), using
  each lab's real files, commands and outputs. Every visitor starts on a random one, then they follow
  in a shuffled order. The header shows the lab name (the incident keeps its red INCIDENT and timer).
- The technology logos in the strip are in colour by default.

## Home page: GitHub charcoal, white buttons, muted red, contour lines

- Background: the same charcoal as the login page (#111512), black panels and cards, green-grey
  borders and text.
- Buttons are white with black text, like GitHub (black with white text in light mode).
- Red is a muted brick (#d1605a, light mode #b8463f) used only for small accents: "doing", the live
  dot, section labels, the stats lines. No glows, no red blocks; the yellow is softer too.
- Background: the GitHub tile grid (32 px). Film grain and topographic lines were tried and dropped.
- The closing panel is red again, in calmer brick shades (#e07a72 to #a9443e) with a fine dot
  texture, dark text and a black button. (The yellow FREE sticker was removed on 20 November.)

## LabBox by Telusko, FAQs and legal pages

- Naming: LabBox is the product and Telusko the parent company. The logo shows "LabBox" with a small
  "by Telusko" line, page titles read "LabBox by Telusko", the legal pages say "LabBox is a product of
  Telusko", and the copyright is Telusko's. Names and the contact address (connect@telusko.com) live
  in `frontend/src/site.ts`.
- New public pages: `/faq` (10 questions), `/privacy` and `/terms`, written to match what the app
  really does with data today. Linked from the home footer and under the login card.
- Login page: GitHub-style greys in both themes: the right side is charcoal #111512 with a faint grid,
  and the card is black #000000, with green-grey borders and text.

## Home page redesign (red, black, grey, white, a little yellow)

- New palette for the home page only: black and greys, a cool crimson red for actions, white text and
  a touch of lemon yellow for numbers and wins; a matching light theme.
- Hero: the same headline, with "doing" in red and a yellow underline that draws itself, "watching"
  struck through, a live "N labs live now" pill, and a terminal that types out a real incident (slow
  checkout, add an index, check passes, +325 XP).
- Below: a moving strip of real technology logos, big numbers, a bento grid with the four lesson
  moments (the predict question still works), the live labs as cards with their logo covers, the
  tracks as numbered rows, and a red closing panel.
- Login page: the floating logos are gone (first they danced, then floated; the page is calmer without
  them: the headline and the typing terminal carry the showcase side). In light mode the card and the
  page around it are soft grey-white instead of pure white, easier on the eyes.

## Login page redesign

- Split screen: a showcase side with real technology logos floating over a soft glow and a terminal
  that types out a lab run (still when the browser asks for reduced motion), and the form on the right
  with a gradient border, large fields, a Show/Hide toggle for the password and one big primary button.
- Same fields, button names and behaviour as before (Enter submits; the other action stays one click
  away). On phones the showcase shrinks to a short band above the form.
- Logos for the page are in `frontend/public/logos/` (devicon, MIT).

## Lab covers: real logos on brand colours

- Every lab card now shows the real technology logo on its brand colour: Python blue, Java orange,
  Postgres blue, Go cyan, JavaScript yellow, FastAPI teal, Spring green, Express black, Redis red.
  The logo is the picture: big, in its own colours, on a soft light so a red logo still stands out on
  a red card. Framework labs add the language as a small badge (FastAPI + Python, Spring + Java,
  Express + Node).
- `scripts/labbox cover <lab> --logo <tech>[,<tech>]` builds the cover as one SVG (3 to 19 KB) from
  devicon's original logos (MIT, vendored in `tools/logos/` with 18 technologies ready). Free, no API.
- The AI covers (`cover.webp`) are replaced; `--generate` still works if wanted.
- Every cover is checked to be valid XML (the Go logo needed a namespace the first version dropped).

## Labs batch 1: six new labs (11 in total)

- `python-collections` (lists, dicts, sets, sorting; Dabba Express), `java-collections` (records, List,
  Map, TreeSet, Comparator; PaySetu settlement), `javascript-inside-out` (type traps, equality,
  closures, Promise.all; Ravi's bot), `go-basics` (slices, errors, maps, structs; Tapri Counter tills),
  `sql-from-zero` (SELECT, WHERE, COUNT, JOIN, GROUP BY on a live Postgres; the learner's queries run
  read-only with a 5 s limit and are compared with reference results), `express-api` (GET and POST with
  validation and status codes; Dabba Express order tracking, live in the Preview tab).
- Each made from a spec in `specs/`, passing `validate --strict` and `test-lab`, with an AI cover picked
  from three candidates. The gate caught two hints that quoted solution lines; reworded.
- The languages skill map now links Python, Java, JavaScript, Go and SQL chapters (11 skills).
- Fixes: "1 tasks" on lab cards; browser tests no longer assume a fixed number of labs.

## Lab production pipeline

- Base images `labbox/node` (Node 22.23.5) and `labbox/go` (Go 1.27.4, with a pre-warmed build cache:
  Go checks went from 28 s to under 1 s).
- Templates: `node`, `go`, `service-incident` and `preview-app` next to `python` and `java`; each passes
  `test-lab` (starter fails, solution passes).
- Lab specs (`specs/<lab>.yaml`) and `labbox new-lab --from-spec`: a lab folder from its template with
  chapter skeletons, `TODO(author)` markers and an `AUTHORING.md` checklist.
- `labbox validate` checks the content standard (story first, predict and recap per chapter, concept
  steps under 120 words, chapter length, cover, no `TODO(author)`) and refuses hints that contain a line
  of the solution. `--strict` makes every warning an error. It found three such hints in the existing
  labs, now rewritten.
- CI: GitHub Actions workflow (backend tests, strict validate, frontend build, `test-lab` on changed labs
  via `scripts/ci_changed_labs.sh`).

## Lab cover art

- Every lab card has a cover. Without its own image, a cover is drawn per lab: one of three colour pairs
  per track, an illustration per track (code window, stacked layers, database, containers, node graph,
  neural net, target) and a pattern seeded from the lab id, plus the lab's first tags. Works for any
  number of labs.
- Optional `cover:` in `lab.yaml` (svg, png, jpg or webp in the lab folder, up to 512 KB) for real
  artwork; served publicly at `GET /api/labs/{lab}/cover` with a sandbox CSP and nosniff.
- The language badge next to the card title is gone (the cover shows the tags).
- `scripts/labbox cover <lab> --generate` then `--pick N`: AI cover art (OpenAI `gpt-image-2` or Gemini) in one house style,
  neon isometric dioramas with colours per track, from a one-line `cover_scene` per lab; saved as a
  1200 px WebP. All five labs have a scene and an AI cover (gpt-image-2, picked from 3 candidates each);
  cards show covers at 3:2 so the whole diorama is visible.
- `scripts/labbox cover <lab> --query ...` then `--pick N`: stock photos from Pexels saved as the lab's
  cover with a `cover_credit` (photographer and link), shown as a small credit on the card.

## v2 Phase D: services, preview, live checks, incidents

**Engine**
- Labs with services: a private network per learner and lab (`labnet-u{id}-{lab}`, no internet unless
  the lab opts in), service containers reachable by name (`db:5432`) with the same limits as workspaces
  (uid 1000, no capabilities), readiness commands, data kept next to the workspace folder. Start, Stop
  machine, the idle reaper and Reset lab all treat the group as one unit. Service states show next to
  the machine status.
- Web preview: `/preview/{lab}/{port}/{path}` for HTTP and WebSocket, authenticated by a scoped,
  short-lived HttpOnly cookie; only the cookie owner's machine and only listed ports. A "waiting for your
  app" page retries by itself while the app starts. Preview tab with a path bar, reload and open in a new
  tab. nginx config includes `/preview/` (document: separate origin in production).
- Live checks (`check.mode: live`) in `labbox/checker:v1` on the lab network: learner code never runs
  in the checker, so fake results do nothing.
- Chapter setup: a root script from `/lab/setup/` runs once per learner per chapter (`POST
  .../chapters/{ch}/setup`, called by the lab page with a "setting up" banner). Migration `0005` adds
  `chapter_progress.started_at`; incident timers count from it and fixing inside the timer gives +25 XP.
- Resource tiers (`xs`, `s`, `m`, `l`). Layered base images: `labbox/base`, `python`, `java`,
  `checker`; both existing labs now build on them.
- `labbox test-lab` supports live labs (throwaway group, setup, fail, apply the solution, pass, clean up).

**New labs**
- `postgres-indexing-incident` (databases): a real Postgres with a million orders, an injected missing
  index, a 15 minute incident and a live check on the query plan and time (`@@METRIC lookup_ms`).
- `fastapi-first-api` (frameworks): a menu API for a chai stall, live in the Preview tab on port 8000.
- `spring-boot-first-api` (frameworks): a merchant API in Spring Boot, live on port 8080; Maven
  dependencies are baked into the image so builds work offline (checks have no network).

**Fixes found on the way**
- Postgres in a 512 MB container was killed by the kernel while building an index (default buffers plus
  parallel index workers). The lab tunes Postgres for small containers and gives it 768 MB.
- In live labs the task box and the check spinner no longer talk about "a clean machine".

**Tests**
- 9 new Docker tests (network and security of services, no internet, setup once, setup script hidden,
  fake result ignored, live pass after the fix, incident bonus and its timer, reaper and stop route stop
  the group with data kept, reset wipes data, preview auth, ports, isolation between users, WebSocket)
  plus schema tests and `test-lab` on all five labs. Old tests that listed exactly two labs now check
  that those two are among the labs.
- New browser test: FastAPI and Spring Boot in the Preview tab, the Postgres incident end to end.

## Home page

- New public home page at `/`: hero with a hand-built preview of the lab page, a demo predict question,
  how it works, why it sticks, the 7 tracks (live labs from the server, the rest marked coming soon) and
  a final call to action. Works in both themes and down to phone width.
- Logged-in visitors see **Continue learning** instead of Log in / Start free. An expired login no
  longer sends visitors of public pages to the login screen.
- **Start free** opens the login page in sign-up mode (Enter signs up, "Create your account"); the login
  page links back home.
- New public `GET /api/catalog` (titles and catalog fields only), with a test that nothing hidden leaks.
- Page description and sharing tags in `index.html`, and a `robots.txt` that keeps private pages out of
  search engines.
- Lighthouse on the production build: performance, accessibility, best practices and SEO all 100, in
  dark and light. New browser test for the home page.
- No prices, testimonials or user numbers on the page (none of them exist yet).
- Below the hero: a product showcase in the hero's window frames, alternating sides. Predict (the demo
  question, live), Check (Expected vs Got), Hints (the ladder) and Habit (streak, XP, level and a mini
  skill map). Then the tracks as chips with a live count, and the final call to action.
- Logo: a rounded accent box with a shell prompt (`>_`) plus the LabBox wordmark, in every top bar, on
  the login page and as `favicon.svg`.

## v2 Phase C: XP, streaks, levels, onboarding, skill map, daily drill

**Learner-facing**
- XP for first passes (lowered by hints), first-try predicts, completed chapters and labs, and the daily
  drill. A "+N XP" toast after each award.
- Levels (level 2 at 100 XP, level 3 at 283, then `100 * (N - 1)^1.5`), shown as a badge next to the
  username. 🔥 streak and ⭐ XP in every top bar.
- Streaks counted in the learner's own timezone: a day counts at 20 XP, today never breaks it, one
  freeze per week covers a single missed day.
- Onboarding for new accounts: pick a goal, answer 3 placement questions, then land in the first lab
  with the editor open on its starter file. Goals without labs yet say so and start from Python Basics.
- Daily drill on the labs page: one multiple choice question per day, checked on the server, +20 XP,
  enough to keep the streak on a busy day.
- Skill map page (`/tracks/languages`, React Flow): nodes light up when their chapters are complete.
- The labs page shows level progress, streak, today's XP and the skill map; the recap card shows the XP
  from the chapter, the streak and the level.
- The lab page opens the first file by itself.

**Backend**
- Migration `0004`: `user_profile`, the `xp_event` ledger (unique per user and ref), `drill_answer`.
  Every existing user gets a profile marked as onboarded; their earlier progress becomes XP once.
- `app/engagement.py` (rules as pure functions plus the ledger), `app/drills.py`, `app/content.py`
  (skill maps, drills and onboarding, validated at start-up), `routers/engagement_routes.py`.
- Check and predict responses include `xp_awarded`; chapter progress includes `xp_earned`.
- `labbox validate` also checks tracks, drills and onboarding.

**Content**
- `tracks/languages.yaml` (7 skills), 14 drills in `drills/`, `onboarding/onboarding.yaml`.

**Tests**
- 27 new backend tests, including fixed-clock streak and timezone tests (midnight in India against UTC,
  timezone changes, freezes per week), no double payouts, backfill, drill, skill map, onboarding and
  broken content. A real Docker Check awards XP once.
- New browser test: onboarding to an open editor, drill to streak 1, chapter to a lit skill node.
- Lighthouse accessibility 100 on the labs page, the lab page and the skill map.

**Not built (as agreed)**
- The share card image and public profile page (section 5.5), the incident timer bonus (needs Phase D),
  leagues and events (section 5.6).

## v2 Phase B: content format v2, authoring CLI, solutions

**Content format**
- `lab.yaml` v2 fields (all optional, v1 files unchanged): `version`, `subtitle`, `track`, `tags`, `level`,
  `estimated_minutes`, `free_chapters`, `prerequisites`, `story`, chapter `minutes`. The labs page shows
  track, level and minutes.
- Engine fields from the v2 spec (`services`, `preview`, `llm`, `runtime`, live checks, chapter `setup`,
  `network: lab`, `sudo`, tiers, `disk_mb`) are part of the schema but refused with a clear "needs
  Phase X" message until that phase is built.
- Both labs upgraded to v2 metadata (track, level, minutes, story).
- `@@METRIC` lines are parsed into `metrics` on the check response and listed in the results drawer.
  `@@RESULT` is unchanged.

**Predict answers on the server**
- The chapter response no longer contains predict answers or explanations, in `steps` or in the raw
  `markdown` (answers unticked, `:::explain` removed).
- New `POST /api/labs/{lab}/chapters/{ch}/predict` checks an answer and returns the explanation once it
  is right. Every attempt is stored (`predict_answer` table, migration `0003`), and the progress route
  returns them, so answered predicts stay answered after a reload.
- New `GET /api/labs/{lab}/chapters/{ch}/outline` returns `{steps: [{type, title, task}]}`.

**Authoring CLI** (`scripts/labbox`, code in `tools/labbox_cli.py`)
- `new-lab` (python and java templates), `validate`, `test-lab`, `preview`.
- `test-lab` grades `starter/` and `solution/` with the same function every Check uses
  (`checker.check_folder`, split out of `run_check`).
- Both labs have a `solution/` folder; `.dockerignore` keeps `solution/` and `tests/` out of images.

**Tests**
- 36 new backend tests (v2 schema, refused features, redaction, predict and outline routes, metrics,
  solution privacy, CLI validate and new-lab, test-lab on both labs and on a wrong solution).
- The browser test also checks the page has no predict answer before answering, and that an answered
  predict survives a reload.

## v2 Phase A: lesson experience redesign

Lessons are now shown one step at a time instead of one long page.

**Learner-facing**
- New lab page layout: a step card on the left (progress dots, Back / Continue, arrow keys), tasks and
  Check below it, files and editor on the right, and Terminal / Output tabs at the bottom.
- Step types: story (character and mission), concept, example, predict (multiple choice with an
  explanation), try, task, incident, recap and deep-dive. Tips, warnings, "why this matters" and
  "common mistake" callouts.
- Code blocks have a language label, Copy, and (for ` ```bash run `) Run in terminal, which pastes the
  command and focuses the terminal without pressing Enter.
- Hint ladder: up to 3 hints per task, revealed one at a time from the server. Each hint lowers the task's
  XP (100%, 80%, 60%, 40%).
- Check results slide up in a drawer: "2 of 3 passed", the message per failed task, and Expected vs Got
  side by side when the check reports them. Confetti once when a chapter is fully passed, then the recap.
  "Ask the tutor" is shown but disabled until the tutor exists.
- Dark theme by default with a light theme; Inter and JetBrains Mono bundled with the app; focus mode
  hides the file tree. Step position (per user, on the server), panel sizes, theme and focus mode are
  remembered.
- Both labs' chapters rewritten in the step format (9 and 8 steps) with a story, a predict question and
  3 hints per task.
- Lighthouse accessibility on the lab page: 100 in both themes.

**Fixes**
- The terminal showed two prompts after Stop machine / Start machine: the old session's last prompt stayed
  on screen and the new shell's prompt was printed next to it. The terminal is now cleared when a new
  shell session connects.
- The terminal no longer grabs keyboard focus when it connects, so arrow keys move between steps until
  you click into the terminal.

**Backend**
- Alembic migrations. `0001` is the POC schema (existing databases are stamped, data untouched), `0002`
  adds `chapter_progress` and `task_progress`.
- `lab.yaml` tasks take optional `hints` (max 3) and `xp` (default 20). v1 files load unchanged.
- Chapters are split into steps on the server (`app/lessons.py`); a chapter without step markers is one
  step. Broken steps or steps pointing at unknown tasks stop start-up with a clear error.
- `GET /api/labs/{lab}/chapters/{ch}` also returns `steps` (the `markdown` field is unchanged).
- New: `GET` and `PUT /api/labs/{lab}/chapters/{ch}/progress`,
  `POST /api/labs/{lab}/chapters/{ch}/tasks/{task}/hint`. Lab detail tasks also return `xp`,
  `hint_count` and `hints_used`.
- `@@RESULT` accepts optional `expected` and `actual`; both labs' checks now send them.
- Each Check records the latest pass and the first pass time per task (`task_progress`), ready for XP.

**Tests**
- 25 new backend tests (lesson parsing, v1 compatibility, migrations and model drift, progress and hint
  API, expected/actual in a real check). All 40 POC tests still pass.
- Playwright browser test (`npm run test:e2e`) for the full lesson flow, including the double prompt fix.
