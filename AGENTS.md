# Notes for coding agents working on LabBox by Telusko

Read this first, then `REWRITE_LIST.md` (which labs are rewritten, which are next), then `HANDOFF.md` (where the last session stopped, file by file), then `ROADMAP.md` (status: what is done and what is left), `CHANGELOG.md` (what is done, newest first) and
`labbox-v2-upgrade-spec.md` (the full spec), and `DECISIONS.md` (important technical decisions and why; add an entry for each new one). **Every course follows `CONTENT_STANDARD.md`** (the full-standard
list is at its top) **and is built the way `COURSE_PRODUCTION.md` describes** (helpers in `tools/authoring/`). `README.md` explains how to run, test and author labs.

Naming: **LabBox** is the product, **Telusko** the parent company. Write "LabBox by Telusko" in
titles, "LabBox" in product text, "Telusko" for the company (legal pages, copyright). All names and
the contact address (connect@telusko.com) live in `frontend/src/site.ts`. Technical names stay
lowercase `labbox` (CLI, Docker labels and images, browser storage keys, systemd unit).

## The owner's rules (always apply)

1. **Plan first.** For every phase or batch: say which files you will add or change, then wait for an
   explicit OK before building.
2. Build it, run **all old tests plus the new acceptance checks**, then **one commit per step** with a
   clear message, then show what changed and how to try it in the browser, and stop.
3. **Ask before** deleting data, touching AWS, or adding anything that needs a paid API key.
4. Secrets live in `backend/.env` (written by the owner). Never print it, never ask for keys in chat.
   `OPENAI_API_KEY` there is approved for cover art (`labbox cover --generate`, medium quality, 3 candidates per
   lab), notes pages, and (owner, 25 November) lesson work in general: re-running model outputs to check lessons,
   through the lab gateway with a test account. Ask before any other paid API.
5. Golden Rules from spec section 1: extend, do not rewrite; stay backward compatible; keep the
   `@@RESULT` protocol; only add routes; Alembic migrations are additive only (downgrade disabled);
   every phase shippable; security never regresses.
6. **No em dashes anywhere** (code, docs, lab content, commit messages).
7. After each step, update `ROADMAP.md` and add a `CHANGELOG.md` entry.

## Machine

Ubuntu, Docker Engine, Python 3.12, Node 22. `VOLUMES_DIR=/srv/labbox/volumes`, owner uid 1000.
Backend venv: `backend/.venv`. Frontend: `frontend/`. Playwright uses the system Chrome.

## Running and testing

- Backend: `cd backend && .venv/bin/uvicorn app.main:app --port 8000 --workers 4` (4 workers only with `REDIS_URL`; otherwise 1) (restart it after changing any
  `lab.yaml`, lab content, tracks, drills or onboarding; content is loaded at startup).
- Worker (Phase H3): `cd backend && .venv/bin/arq app.worker.WorkerSettings` (images, networks, nightly
  backup to /srv/labbox/backups); `scripts/labbox jobs` shows the last runs.
- Frontend: `cd frontend && npm run dev` (http://localhost:5173).
- Images: `scripts/build_lab_images.sh` (bases first, then every lab; `--missing` only what is not here yet, `--list` says
  what that is). Base tags: `images/tags`.
- VS Code in labs: `scripts/openvscode.sh` once (downloads to /srv/labbox/openvscode). Browser tests
  that drive the classic editor set `localStorage["labbox.editor"] = "classic"` first.
- AI: every alias maps to OpenAI (owner, 23 November: "use open ai" for the tutor; Ollama is stopped to save
  memory). `lab-chat`, `lab-chat-smart` (tutor, design grader) and `ai-chat` are openai/gpt-6-luna (since 24 December;
  OpenAI switches gpt-4o-mini off on 14 January 2027, `DECISIONS.md`); custom labs use openai/gpt-6.1-terra; `lab-embed`
  and `ai-embed` are openai/text-embedding-3-small. Editor ghost-text completion (`lab-code`) is off until the
  owner picks a fill-in-the-middle model. The backend serves the LLM gateway on 9000 at the Docker bridge
  address; the daily budgets stay on. Tests use the `fake` provider (set in conftest). Any other paid model
  needs the owner's approval. `scripts/ollama.sh` still works if local models are wanted again.
- Tests: **full runs use Postgres and Redis, as in production** (owner, 22 November): `cd backend &&
  LABBOX_TEST_DATABASE_URL=... LABBOX_TEST_REDIS_URL=... .venv/bin/pytest` (see README; about 275 tests,
  Docker ones included, about 11 minutes). Plain `.venv/bin/pytest` runs on SQLite and in-memory locks (the
  quick-start mode); run it only when a change touches the database, migrations or the no-Redis fallbacks;
  `.venv/bin/pytest -m "not docker"` for the fast set; `cd frontend && npm run test:e2e` (29 tests,
  needs backend, Vite and Docker running); `scripts/labbox validate --strict` (all labs must pass).
  `npm run test:labs` (24 December) opens every chapter of every lab in a real browser, saves the solution and presses
  Check (`LABBOX_LABS=<lab>`, `LABBOX_LABS_WORKERS=4`): run it for a lab you changed, and for all of them before a release.
  Use `127.0.0.1`, not `localhost`, in `LABBOX_URL` when the pages are served by `vite preview`: every request Playwright
  itself sends to `localhost` waited ten seconds there.
- Last known state: green (10 December, after listing the Kubernetes course: lab valid strict, test-lab green for all 25 chapters in about 20 minutes, 45 lab and content tests; 10 December, early morning, after listing the Docker course: 31 labs valid strict, see CHANGELOG for the test run; 9 December, night, before the Docker course: 618 backend tests on Postgres and Redis with Docker in 49 minutes (one sign-up-limit failure from parallel runs, green rerun), then 529 fast and 9 Sysbox tests after check.mode machine; 7 December, after leaderboard release 3, quiz battles and challenges: 563 backend tests on
  Postgres and Redis with Docker in 48 minutes (test-lab for every course and the challenges lab; three failures fixed or
  rerun: the challenges lab's .dockerignore and its 6-step chapters, a Docker hiccup in mcp-production's test-lab),
  browser suites green on both designs (63 and 67 tests; a few load failures rerun singly); 5 December, night, after the
  security review and the FastAPI 0.164 / Starlette 1.10 / PyJWT
  upgrade: 528 backend tests on Postgres and Redis with Docker in 46 minutes (the one failure, an unseeded draw in the
  evals chapter 13 check, fixed and test-lab green twice), browser suites green on both designs with the IDE address
  on (network-change failures rerun singly); 5 December, after step 1 of the pre-launch security list (cookie login, terminal ticket, IDE
  address): 520 backend tests on Postgres and Redis with Docker in 48 minutes (two test-side fixes rerun green), browser
  suites green on both designs with VS Code and Preview on a second address (failures from load or ERR_NETWORK_CHANGED
  rerun singly); 4 December, late night, the whole website: 29 labs valid strict, 491 backend tests on Postgres and Redis with Docker in 45 minutes, browser suites green on both designs (53 and 57 tests, network-change failures rerun singly); 4 December, night, after Build your own AI agent from scratch (8 chapters, Gearlog): lab valid strict, test-lab green; 4 December, evening, after Evals and observability (26 chapters, Ledgerline): lab valid strict, test-lab green for all 26 chapters; 4 December, after the MCP split (mcp-servers 14 chapters, mcp-production 11): both labs valid strict, test-lab green; 4 December, after Build your own MCP servers (28 chapters, Opsdesk): lab valid, test-lab green chapter by chapter; 3 December, night, after the Agent security course (24 chapters, Berthdesk): lab valid, test-lab green chapter by chapter; 3 December, after folding the three short labs: Python, Java and JavaScript from zero valid, test-lab green, fast backend tests on Postgres and Redis; 3 December, after the rate limiter course (10 chapters, Pinpoint): lab valid, test-lab green chapter by chapter; 2 December, 486 backend tests on Postgres and Redis; 29 November, night, after Postgres on call (20 chapters, Gridpay): lab valid, test-lab green chapter by chapter; 29 November, evening, after the new Express course (21 chapters, Hivelog): lab valid, test-lab green; 29 November, after the SQL and Git rewrites: both labs valid, test-lab green; after the Linux and Rust rewrites: both labs valid, test-lab green; 29 November, about 07:00, after the Go and Redis rewrites: both labs valid, test-lab green, 383 fast
  backend tests on Postgres and Redis; 29 November morning, after the Jarvis night: 383 backend tests on Postgres and Redis
  without Docker, 102 Jarvis tests, the browser suite with crash-failed tests rerun singly; 28 November night, after the Python and Java rewrites: both labs valid, test-lab green; 296 fast backend tests after Jarvis step 4; 27 November, after the Forward Deployed Engineer course: lab valid, test-lab green, 337 backend tests on Postgres and Redis in 30 minutes; 26 November, after the LangGraph lab rewrite: lab valid, test-lab green; after the LangChain4j lab rewrite: lab valid, test-lab green; after the Spring AI lab rewrite: lab valid, test-lab green; after LangChain: lab valid, test-lab green; after the RAG rewrite: 232 fast backend tests, 31 browser tests; the last full Postgres run was 24 November) (284 backend tests on Postgres and
  Redis, about 30 minutes with every lab's test-lab, 27 browser tests on 4 workers, 23 labs valid). Metrics: `curl -s localhost:8000/metrics`.

## How a lab is made

The full recipe, with commands, is `COURSE_PRODUCTION.md`. In short:
`specs/<lab>.yaml` -> `scripts/labbox new-lab --from-spec specs/<lab>.yaml` -> write chapters
(every step about project code names it: `file="..." line="..."`, see CONTENT_STANDARD section 3),
starter, solution and tests -> `scripts/labbox validate <lab> --strict` -> `scripts/labbox test-lab
<lab>` (starter must fail, solution must pass) -> `scripts/labbox cover <lab> --logo <tech>[,<tech>]`
(real logo on brand colours; add a missing logo to `tools/logos/` and `BRANDS` in `tools/logo_cover.py`) -> write `before_you_start` in `lab.yaml` (CONTENT_STANDARD section 7) -> name each course part on its first chapter (`part: ...`, the lines of the lab's skill map) -> add the lab's
chapters to a track in `tracks/` (data only since 22 November; the app no longer shows track maps) -> add the lab to the `test_test_lab`
parametrize list in `backend/tests/test_cli.py`. Templates: python, java, node, go, rust (labs/rust-basics: one Cargo workspace, a crate per chapter),
service-incident, preview-app, ai, system-design. Labs are written one at a time in chat. There are 29 (twenty-five at the full
standard; the slow checkout and the three short labs folded into bigger courses and unlisted; see the table in `ROADMAP.md`).

## Where we are (keep this current)

- Done: phases A to E and G, 24 labs (Redis is a 13-chapter course; Python from zero is a 19-chapter course rewritten curiosity-first with photos and handwritten notes (22 November); Java from zero is an 18-chapter course rewritten the same way (22 November: Shelf the library app, Maven and JUnit offline in the image); JavaScript from zero was rewritten the same way (22 November: 18 chapters, Mixtape the playlist app, node:test for testing); Go from zero was rewritten the same way (22 November: 18 chapters, Parcel the parcel tracker, go test for testing); Spring Boot is a 31-chapter course, 0 to 30; Redis, SQL from zero and Git without fear were rebuilt to the full standard the same night; Linux on call followed on 23 November, 15 chapters about Tara, a radio telescope observatory; then a new Spring AI course, Atlas the museum guide (Spring Boot 4.2, Spring AI 2.1): complete, 20 chapters, 40 tasks; then LangChain4j, Setu the hill railway's help desk (LangChain4j 1.24): complete, 30 chapters, 60 tasks; then LangChain (Python), Navin a farmers' co-op help desk (LangChain 1.5): complete, 27 chapters, 54 tasks; then LangGraph, Harsh a water board's complaint-to-repair desk (LangGraph 1.2): complete, 24 chapters, 48 tasks; then Rust from zero, Windwatch a wind farm's turbine monitor (Rust 1.100): complete, 28 chapters, 56 tasks; then RAG and vector databases, Fieldbook a wildlife sanctuary's rangers' assistant (fastembed, FAISS, Qdrant local mode): complete, 13 chapters, 26 tasks; then a new course, Forward Deployed Engineer (27 November, built unattended at the owner's request): Claimdesk at Deccan Shield Insurance, 22 chapters, 44 tasks, every model output captured through the gateway; then Express, a real API (29 November): Hivelog, a beekeepers' cooperative's API, grown from 1 chapter to 21, 42 tasks, Postgres 19 service, no notes pages; then Postgres on call (29 November): Gridpay, grown from 2 chapters to 20, 40 tasks, the slow-checkout lab folded in and unlisted, no notes pages; then the rate limiter (3 December): Pinpoint, a PIN code lookup API, grown from 2 chapters to 10, 20 tasks, live k6 checks, Redis and nginx from chapter 5, no notes pages; then the three short labs folded into the from-zero courses (3 December): Python chapter 12 Counting and grouping, Java chapter 15 Sorted maps and rankings, JavaScript chapter 12 Comparing arrays, and closures; new folders named 11b-/14b- so no learner folder moves); then a new course, Agent security (3 December, researched first: `reports/AI agent security courses.md`): Berthdesk, a container terminal's AI operations agent, 24 chapters, 48 tasks, checked offline against an always-obeying fake model, real gpt-4o-mini results in the lessons, no notes pages; then a new course, Build your own MCP servers (4 December, researched first: `reports/MCP server courses in Spring AI.md`): Opsdesk, a cloud company's incident desk, Spring Boot 4.2, Spring AI 2.1 and the MCP Java SDK 2.2, checked offline with the Java MCP client, real gpt-4o-mini results, no notes pages; built as 28 chapters, then split the same day at the owner's request into two courses that each end with a conclusion: `mcp-servers` "Build MCP servers with Spring AI" (14 chapters, capstone: the assistant on the shared, locked server) and `mcp-production` "MCP in production" (11 chapters, orientation first, release checklist last)); then a new course, Evals and observability (4 December evening, researched first: `reports/LLM evals and observability courses.md`): Ledgerline, a Surat cloth market's GST assistant, 26 chapters, 52 tasks, OpenTelemetry and Phoenix, every model answer replayed offline from a recorded gpt-4o-mini corpus, a release review as its conclusion, no notes pages; then a micro course, Build your own AI agent from scratch (4 December night): Gearlog, a mountain-rescue team's equipment desk, 8 chapters, 16 tasks, plain Python and httpx with no framework, checked against a scripted fake model, real gpt-4o-mini results in the lessons, real VS Code in labs (IDE | Lite, no marketplace), GitHub-grey theme, AI-first home page; then Docker from zero to ship (9 and 10 December): Busboard, a city bus service's live arrivals board, 24 chapters, 48 tasks, the first Sysbox course (each machine runs its own Docker; checks with `check.mode: machine`), 26 photos, 5 diagrams, no notes pages. Then Kubernetes from zero (10 December): Busboard continued on a one-node k3s cluster in a Sysbox machine (`labbox/kube:v1`), 25 chapters (0 to 24), 50 tasks, 24 photos, no notes pages.
- App shape (owner, 22 November): `/labs` is the dashboard (a Continue card in the colour of the lab last opened: a retro
  computer showing the step for coding labs, a tape deck for the rest; the chapter rail, the daily drill, lab cards); a lab card opens `/courses/<lab>` (cover, Continue, the
  lab's skill map as a metro map, every subtopic a link to its lesson step); that opens `/labs/<lab>` (lesson,
  editor, terminal). Level, streak and XP sit in the profile panel (top right) with Exit. The separate Skill maps
  section is gone (`/skills...` and `/tracks/...` redirect). Lab colours: `frontend/src/brand.ts` (`LAB_TONES`).
- Two designs side by side (owner, 24 and 25 November): the current one on `master` (:5173) and "Ukiyo" on branch
  `design/ukiyo` in the worktree `../labs_poc_ukiyo` (:5174, `DESIGN_UKIYO.md`). The owner picked Ukiyo for now
  (25 November) and makes the final call about a week after the deploy; keep both. Until then, a
  frontend change on master needs the same change on the branch. Pictures must be public domain (or licensed).
- Pre-launch security list (owner, 5 December: "do this one by one"; `ROADMAP.md` section 1, memory
  `pre-launch-security-plan`): LIVE on 5 December: the login in an HttpOnly cookie with CSRF checks, the terminal
  ticket, `IDE_ORIGIN` built (switched on once the DNS record `ide.labs` exists), a security review with framework
  upgrades and Caddy security headers, and no open internet from lab machines (`workspace.packages`). Left: disk quotas
  (needs an AWS disk: ask), nginx for VS Code and terminal websockets, the small items, the legal review.
- Coming-soon features (owner, 6 December): being built, cheap ones first; leaderboard releases 1 to 3, quiz battles and challenges done (ROADMAP 2g). 31 labs now (the hidden
  `challenges` lab included).
- Phase F (Docker/Kubernetes in labs via Sysbox): Sysbox 0.7.2 runs on this laptop since 9 December (AppArmor rule,
  deploy/SYSBOX.md). `runtime: sysbox` + `labbox/docker:v2` give a machine its own Docker; the AWS server has it
  too (9 December). Checks for such labs: `check.mode: machine` (inside the
  learner's machine). Tests: tests/test_sysbox.py (skipped where Sysbox is missing).
- Examples (owner, 22 November): never chai, tea or any drink, never Dabba Express, and nothing that resembles the Chai aur Code
  platform (its themes or its usual tutorial projects). Pick distinctive running projects.
- Positioning: LabBox is marketed as **AI labs** (20 to 25 AI labs); other tracks are additional.
- **`spring-boot-first-api` is the template for every course** (owner, 21 November: "save it as template for rest"): see CONTENT_STANDARD section 0. Rewrite or build every other course to that standard.
- Phase J (admin and funnel) done. Phase H: H1, H2, H3, H5, H6 done; H4's Google and GitHub sign-in done (27 November; the
  session cookie and websocket ticket still to do). The owner's order since 27 November (memory `next-steps-order`): AWS
  deploy (waiting for the owner's budget answer), then the Forward Deployed Engineer course (done 27 November), then every
  course to the full standard, then a pricing page (UI only; done 27 November, `/pricing`, plans without prices). The
  AI courses' intro pages are public (`GET /api/courses/{lab_id}`, AI track only, titles only).
- AI track (later) (`ROADMAP.md` section B.2): two owner decisions first (which model, build
  order), then stage 1. Phase H's plan is in section B.4, also waiting for an OK.
- Pre-launch items (separate origin for /ide and /preview, self-hosted VS Code webview files, a real
  websocket proxy) are listed in `ROADMAP.md` section B.1.

## Gotchas learned the hard way

- The learner's terminal is an interactive login shell (`/bin/bash -l`), `docker exec <machine> bash -c` is neither: the
  first gets its PATH from /etc/profile (on a Debian image another one than the image's own), reads aliases, and keeps
  running after an error. Try a lab's commands with `bash -lc`, or best in the browser (`npm run test:labs`).
- Vite sometimes serves a stale module after edits ("export not found" in the page). Kill the
  process on port 5173 (`ss -ltnp | grep :5173`) and restart `npm run dev`.
- Never `pkill -f` with a pattern that also matches your own shell command; it kills your shell.
  Same for `pgrep -f` inside `sh -c`: write the pattern as `[s]erver-main.js` so it cannot match itself.
- Dev Postgres and Redis (`scripts/devdb.sh`) use ports 55432 and 56379: this laptop already runs its
  own Postgres on 5432 and Redis on 6379; leave those alone.
- A browser test that shows a blank lab page with `net::ERR_NETWORK_CHANGED` in its trace is this
  laptop, not the app: Chrome drops downloads when Docker adds a lab network, and the Vite dev server
  serves the editor as about 230 files. Rerun it. The app retries a failed page load, then reloads once.
- Load checks over fixed one-second windows: a run of N seconds touches N + 1 windows, so a correct
  limiter may pass up to limit * (N + 1) / N a second. Base cut-offs on that (see rate-limiter's check.py).
- Jarvis asks every new account once how to address him (2 December), in a card over the page's lower corner. A browser
  test that clicks near there and makes its own account calls `skipAddressQuestion(request, token)` from `e2e/signin.ts`.
- Admin rights: never leave a test account as admin (`scripts/labbox admin list` must show only `gaurav` after
  tests); the admin browser test revokes in a finally block. The owner's account (id 1) was renamed from asha to
  `gaurav` and made admin at the owner's request (26 November); grant admin to no one else unless the owner asks.
- A file named `.env` is ignored by Git, so one in a lab's `starter/` or `solution/` works here and is missing on the server
  and in every fresh copy (two labs, 24 December). Let the chapter's setup write it.
- The backend tests empty their database when they start: never run two at a time with the same `LABBOX_TEST_DATABASE_URL`.
- The GitHub repository is public: reports, prices and learners' notes that go into a commit can be read by anybody.
- Check scripts get `LABBOX_CHAPTER` and `LABBOX_TASKS`: big courses test only that chapter (see
  `labs/go-basics/tests/run_checks.sh`). Task ids must be unique across the whole lab.
- Growing a lab: keep every existing chapter id and task id (learner progress hangs on them); new
  starter files reach existing learners through `containers.top_up` (never overwrites).
- A chapter's folder has its chapter's number. When a new chapter moves the numbers behind it, rename the folders too and note the
  old name in lab.yaml (`folder: 13-errors`, `folder_was: [12-errors]`): a learner's own folder gets the new name with everything
  in it (`containers.follow_renames`, 25 December). Never leave a "the folder says 12, but this is chapter 13" in a lesson.
- Changing a lab that learners have started (24 December): a starter file they never touched is replaced by the new version
  (`containers.refresh_untouched`, from `labs/.starter-history.json`, which `scripts/labbox starter-history` writes during
  every release from the Git history), and in a build file they did change (`pom.xml`) the new versions are merged in; a new
  image tag rebuilds their machine once, a new service image replaces the
  service, and a newer Postgres starts with an empty folder (old files stay beside it for 14 days, job `old_data`). Setups
  run again only when a service or a Sysbox machine lost its state. So: never rename a starter file without need (the old
  one stays in their folder), and never move a service's image to an older version.
- Chapter folders appear one chapter at a time (plan A, 27 November): a workspace gets a chapter's top-level starter
  folder (`folder:` or the chapter id) only once the learner reaches it; files outside chapter folders come at once.
  `reveal: all` in lab.yaml shows everything. The editor (Lite's Files panel and VS Code's Explorer, via
  `files.exclude` in the lab's .code-workspace) also hides the folders of chapters after the one open, whatever the
  learner opened before. Workspaces from before plan A are tidied once (untouched later folders removed, a
  `<folder>.tidied` mark next to the workspace); never make that pass run again on every request. Plan B (one growing codebase per course) is in ROADMAP B 2b. Mark every
  starter TODO with its task (`# TODO (task <id>): ...`) so each chapter opens its own file.
- Test accounts must never get small ids: a test machine `lab-u1-...` is the owner's machine (`gaurav`,
  id 1, formerly asha). `tests/conftest.py` starts test ids at a random 8-digit number; keep it that way.
- Restarting a multi-worker backend: stop the uvicorn main process (not a worker, it is replaced) and wait
  until port 8000 is free; open terminals make shutdown take a few seconds, sometimes minutes. Use `scripts/restart_backend.sh`: it
  sends a second stop signal (which forces shutdown), starts a fresh backend and prints its start time. It only touches
  the dev backend on port 8000; never stop a `uvicorn app.main:app` by pattern, the live site's backend (:8100) runs the same command.
- Per-user Docker networks: Docker's default pool runs out after about 30 (/16 each); lab networks use
  /28s from `LAB_SUBNET_POOL`.
- `validate` refuses hints that contain a solution line (10+ characters, not in the starter). Reword
  the hint; do not weaken the rule.
- Specs are written back with `yaml.safe_dump`, so hint text is unquoted; match that when editing.
- Tests must not assume a fixed number of labs (use subset checks).
- `copy_workspace` ignores `.git`; live checks cannot see processes inside the workspace.
- Chapter setup runs as root with every capability dropped, so root cannot write the learner's
  files. Setups that build files in `/workspace` (like a git repo) use `setup_user: learner`.
- A machine stops ten minutes after the lab page closes, and everything it ran ends. A setup that keeps programs running
  (sessions that hold a lock, a broken container) needs `setup_every_start: true` and must be safe to run twice; it runs
  again when the learner comes back. `/run` survives a stop: never leave a pid file there that a start would trust.
- Git labs: use live checks with `mount_workspace: ro` (fresh checks copy without `.git`).
- Postgres services need small memory tuning (see `postgres-indexing-incident/lab.yaml`, 768m).
- Go images pre-warm `GOCACHE=/opt/gocache`; Spring labs build offline from the Maven repo in `/opt/m2`.
- Spring Boot chapters where the task is to write tests (17, 18) are checked by running the learner's own tests
  twice: on the correct code, then with the planted bug from `tests/<chapter>/bug/` (settings in `own.env`).
  A new Maven dependency must be added to `warm/pom.xml` and the image rebuilt, or the offline build fails.

- Sign-in is Google and GitHub only (owner, 27 November). Browser tests make accounts through the API with
  `e2e/signin.ts` (`PASSWORD_LOGIN=true` in `backend/.env`, development only); never put a username form back.
- Every browser test signs up a fresh account, and the app allows 60 sign-ups per address per hour
  (`SIGNUPS_PER_IP_HOUR`). A busy evening of test runs hits it ("Too many new accounts", tests stuck
  at login or onboarding). For the local dev server only, start uvicorn with `SIGNUPS_PER_IP_HOUR=1000`
  in its environment; never raise the default in code or touch `backend/.env` for this.
- Labs open in Read mode on a first visit (no editor, no machine). Playwright's default `storageState` sets
  `labbox.mode` to "action" so tests that drive the editor work; a test about Read mode clears it (`read-mode.spec.ts`).
- Ukiyo's browser tests (in `../labs_poc_ukiyo/frontend`) need `LABBOX_URL=http://localhost:5174`; without it they run
  against the current design on 5173 and about 19 fail for no real reason (5 December).
- The login is an HttpOnly cookie since 5 December: a browser test that needs the token for an API call takes it with
  `loginToken(page)` from `e2e/signin.ts` (browser storage no longer holds it). Backend tests that sign up through the
  test client then check "not signed in" must clear its cookies first (`client.cookies.clear()`).
- No lab has the open internet since 5 December (item 5): `workspace.network: lab`, and `packages: [pypi|npm|go]` when
  learners need their package registry (a per-machine tinyproxy, `labbox/egress:v1`, built by build_lab_images.sh and,
  on the server, by release.sh on its own: never let `images/egress` trigger a rebuild of every lab image). Templates
  in `tools/templates` follow this; `tests/test_labs.py` fails if any lab uses `network: bridge` again.
  Every lab now creates a Docker network per learner, so the laptop's `ERR_NETWORK_CHANGED` browser-test failures
  (blank lab page, no status label) come a little more often; rerun those singly as before.
- Leaderboards leave out accounts named like browser-test accounts (letters then 6+ digits) unless they signed in with
  Google or GitHub; a browser test that must appear on a board uses a name like `lb_123` (and starts no machine).
- Lab images on the AWS server (24 December): release.sh builds every image the server does not have, bases included,
  before it switches (`scripts/build_lab_images.sh --missing`; the label `labbox.source` tells whether an image comes
  from these sources). A changed base is every lab: an hour or more on a small server, so build or copy the images
  beforehand (`deploy/aws/README.md`, "New lab images"). Change an image: raise its tag (`images/tags` for a base,
  `lab.yaml` for a lab), so the live release keeps the old one; `tests/test_image_tags.py` checks that they fit.
- Payments (9 December, app/billing.py): without Pro a learner gets the first 5 steps of chapter 1 of every lab; the rest
  answers 402. Backend tests run with PAYWALL=false (conftest; test_billing.py switches it on); browser runs switch the
  site setting off (`scripts/labbox paywall`) and put it back. Never complete a Razorpay payment from a test.
- Production deploys the Ukiyo branch: copy backend, labs, tools, scripts and deploy changes from master into
  ../labs_poc_ukiyo before every deploy (they are the same there apart from the frontend and the design docs).
- Browser tests clean up after themselves (Playwright global teardown runs `scripts/labbox test-accounts cleanup
  --since-id N`); set `LABBOX_E2E_KEEP=1` to keep a run's machines when looking into a failure.
- Lab limit (owner, 26 November): with a limit on, a fresh account's labs are locked (403 on lessons, machine,
  checks). Browser runs switch it off in global setup and restore it in teardown (`scripts/labbox lab-limit`);
  backend tests set a per-learner `lab_limit` instead and must leave the site's setting as they found it.
- Jarvis live (owner, 28 and 29 November; `app/jarvis_live/`, `JARVIS.md` from the top, `specs/jarvis-status.md`):
  OpenAI Realtime listens and thinks (text out), Fish Audio speaks; the voice id lives in `backend/.env` (never test
  with it: real checks use the licensed test voice passed in the backend's environment for that run only). Tests use
  fakes (FakeBrain, FakeVoice, FakeLlm in `tests/test_jarvis_live_session.py`) and never call OpenAI or Fish. Never put
  sample phrases in his prompts: the model copies them. The older WebRTC engine (`app/jarvis.py`, paused): realtime
  voice over WebRTC with OpenAI, paid, on a
  $50 credit. Tests use `JARVIS_PROVIDER=fake` (conftest) and must never call OpenAI; budgets and trial counts are
  site-wide, so tests lift them in a fixture and put the site's settings back. A real check costs about a cent per
  half minute; keep them short and few. Browser tests can talk to him with Chrome's fake microphone and a text item
  sent on the data channel.
- Phones (under 760 px and with touch) get a reading mode that starts no machine (`usePhone`); browser tests of it need
  `hasTouch: true`. A narrow window without touch (a laptop at 200% zoom) keeps the editor, in one column.
- **The live site runs on this laptop** (owner, 27 November; `deploy/laptop/README.md`): `/srv/labbox/prod`, backend
  :8100, Caddy :8180, Cloudflare Tunnel to `labbox.gauravships.systems`, database `labbox_prod`, Redis db 2,
  `INSTANCE=prod` (machines `lab-prod-u...`). Never point tests, browser tests or `test-accounts cleanup` at it, never
  edit `/srv/labbox/prod` by hand, and never touch `labbox_prod`; use `deploy/laptop/prod ...` (status, logs,
  deploy, rollback, labbox, adduser). Lab images are shared with it: after building an image from unfinished work,
  rebuild it from the live release (`deploy/laptop/prod images <lab>`). Deploys go through GitHub (Actions, Deploy).

- The image of `docker-start-to-ship` holds Trivy's vulnerability database of the day it was built. A newer one changes the numbers of
  chapter 19 and can make Check refuse the given solution: after every build of that image, test the chapters `supply-chain` and `ship`,
  and copy the image to the server instead of building it there (24 December).
- Never hold a thread or a database connection for as long as a browser stays connected (24 December: every open terminal
  held one of its worker's threads, and on a 4-processor server the ninth froze the site for good). Long connections read
  through the event loop (`loop.sock_recv`), threads are for short work, and checks go through `checker.in_line`. Our
  laptops have too many processors to show such a fault: `tools/loadtest/` starts a backend that believes it has 4.
- Caddy (the live front server) reorders directives inside a block by its own fixed order: `rewrite` runs before
  `forward_auth`, `request_header` after it. Rules whose order matters go in a `route { }` block (see
  `deploy/aws/machine_ws.caddy`). `forward_auth` keeps the original query string on its auth URI, and `import` takes one
  `*` as its only wildcard (`[y]` is refused). Test Caddy rules with the real binary (`tests/test_caddy_machine_ws.py`).

## POC deviations still in place (intentional)

`tests/check.py` instead of `test_chapter1.py`; Node 22; `.env` comments on their own lines;
containers run with `init=True`; shells are killed with `pkill -s`; the Java image renames the uid
1000 user to `learner`.
