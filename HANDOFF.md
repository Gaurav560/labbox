# Handoff: where the work stands (25 December 2026)

Read this first when a session starts. `AGENTS.md` has the rules and how to run and test, `ROADMAP.md`
the status of every lab and phase, `CHANGELOG.md` the history (newest first), `CONTENT_STANDARD.md` what a
course must be, and `COURSE_PRODUCTION.md` how one is built. This file is only the short "resume here" note:
update it at the end of every session. Earlier, longer versions of it are in git history.

## Resume here

- **25 December: the full quality test of every lab (owner, by voice, 24 December), and the repairs.** NOT DEPLOYED. Two branches, both pushed to
  GitHub: `quality-fixes` (from master 91211394; worktree `../labs_poc_quality`) and `design/ukiyo-quality-fixes` (from `design/ukiyo`;
  worktree `../labs_poc_ukiyo_quality`; the one production would get). What was measured and what changed, lab by lab:
  `reports/LabBox quality report.html`; why: `DECISIONS.md` (24 and 25 December); what is still missing against the best courses:
  `COURSE_GAPS.md`. The owner's uncommitted Jarvis work on `jarvis-realtime-voice` was not touched; it fits on top of `quality-fixes`
  except for the heads of `CHANGELOG.md` and `DECISIONS.md` (tried with `git apply --check`).
- **Open, and only the owner can close it:** nobody has made a security review of the server changes of 24 and 25 December. A helper that began one
  was stopped by Claude's own safeguards; it was not repeated. `/security-review` typed by the owner starts one.
- **The release of it needs the owner's yes, because it changes AWS** (the server is off since 23 December, at the owner's wish):
  1. Start the instance `labbox`.
  2. Make its disk 80 GB instead of 40 (about $4 a month more): every lab image is new, and the old ones stay until the new release has
     proved itself. `release.sh` stops with "NOT ENOUGH DISK" and changes nothing if this is forgotten.
  3. In `/srv/labbox/prod/shared/.env`: `LLM_MODELS` must not name gpt-4o-mini (switched off by OpenAI on 14 January 2027). Best: delete the
     line, then the new default (gpt-6-luna) counts. The same for `LLM_RPM` (default 60 now), `LLM_DAILY_TOKENS` (default 200,000 now) and `CUSTOM_LAB_MODEL` if they are there.
     For classes on one Wi-Fi: `SIGNUPS_PER_IP_HOUR=300` and `CHECKS_PER_IP_MINUTE=600` (the owner decides; the defaults are 60 and 120).
  4. Once, by hand: copy `deploy/laptop/systemd/labbox-prod-deploy.service` to `~/.config/systemd/user/` on the server, then
     `systemctl --user daemon-reload`. The old unit ends a release that takes longer than an hour, and this one builds or loads every image.
  5. Images: build them on the server while it is large, or copy them from the laptop (`deploy/aws/README.md`, "New lab images"). They are
     built on the laptop with the same fingerprints. `scripts/build_lab_images.sh --missing` builds in the right order; by hand, the ones
     that others need come first: the bases (python, java, node, go, rust, checker, docker, kube), then `spring-ai:v2`, then
     `mcp-servers:v3` (needs node:v2 and spring-ai:v2), `langchain4j:v2` (java:v2 and node:v2), `redis-in-practice:v2` before
     `rate-limiter:v3`, and `forward-deployed-engineer:v2` before `evals-and-observability:v2`.
     Databases and Phoenix (`arizephoenix/phoenix:version-23.2.0`) come from their registries: `release.sh` fetches them itself.
     **Copy `docker-start-to-ship:v2`, do not let the server build it:** its Dockerfile downloads the newest Trivy database, so an image of
     another day shows other numbers in chapter 19, and Check could refuse the given solution. Whoever builds it anew runs
     `labbox test-lab docker-start-to-ship --no-build --chapters supply-chain,ship` on it.
  6. `frontend/src/site.ts`, `legalUpdated`: the day of the release (Privacy policy, Terms, Refunds).
  7. Merge `design/ukiyo-quality-fixes` into `design/ukiyo`, push, and run the Deploy workflow
     (`gh workflow run deploy --ref master -f ref=design/ukiyo`). Its tests run every changed lab: about an hour or more. Backend and pages
     belong together: never deploy only one of them. The same tests without a deploy: `gh workflow run labs.yml --ref quality-fixes`.
  8. After the release, once: `docker volume prune` on the server. Every database container of the earlier releases left a nameless volume behind
     (repaired 25 December). It touches no named volume and nothing that a container uses.
  9. Look at one lab of each kind as a learner (Python, an AI lab, Postgres, Docker), then remove the old images. In Admin, Library: delete the
     second GitHub blog entry.
- **What a learner who comes back after the release meets:** folders with their chapter's number (their own folder is renamed with its work,
  `folder_was`), untouched files of today, and above a half-done chapter a line that offers the new files ("Use the new files", nothing is deleted:
  the old folder moves to `before/`).
- **Sysbox works on kernel 7.0** (laptop, 9 December; deploy/SYSBOX.md). DONE: (1) `runtime: sysbox` machines (containers.security_options:
  root inside, no cap_drop, no-new-privileges kept), (2) `images/docker` (labbox/docker:v1, start script labbox-machine),
  `packages: [docker]` in the proxy, tests/test_sysbox.py. DONE too: labbox/kube:v1 (k3s v1.37.3 on the inner Docker, kubectl, Helm 4.3.3; ready marker /run/labbox-ready).
  DONE too: the shared Docker Hub cache (services._ensure_mirror, alias mirror:5000, registry:3).
  DONE too: Sysbox on the AWS server (9 December, 01:57, backup first). DONE too: `check.mode: machine` and the proxy
  in Docker's client config. DONE too (10 December, early morning): the Docker course, all 24 chapters test-lab green,
  26 photos, 5 diagrams, listed, LIVE (release 3bcb3217). DONE too (10 December): the Kubernetes course `kubernetes-from-zero` (owner: "yes build it, kubernetes-from-zero is
  fine"): Busboard continued on k3s in a Sysbox machine, 25 chapters (0 to 24), 50 tasks, 24 photos, all 25 chapters test-lab green,
  listed (DevOps track: five nodes, one per part). LIVE 10 December 01:15 IST (Ukiyo 661eda0e, deploy run 48385952940). go-basics' CI failure: FIXED (10 December; the runner's uid
  1001, see CHANGELOG; CI now runs test-lab as root and builds every base). rust-basics (serde 1.0.229 was withdrawn): FIXED 24 December
  (Rust 1.100.1, serde 1.0.230). Pre-launch item 3 BUILT (10 December, owner: "go with caddy", why in
  DECISIONS.md): Caddy carries VS Code and Preview websockets (deploy/aws/machine_ws.caddy, /api/proxy/auth); LIVE
  10 December about 06:00 IST (Ukiyo e3a652e5; new Caddyfile installed, old one in shared/Caddyfile.before-machine-ws). Docker Hub credentials still to come from the owner.
  Capture machine: `tools/authoring/capture.sh start kubernetes-from-zero <dir>`, copy chapter folders into <dir>/ws,
  stream tests in with `tar ... | docker exec -i labcap tar -C /checkN/tests -x` (docker cp cannot overwrite).
- **9 December, night: custom labs built** (not deployed). Hackathons built too (not deployed). Next in the owner's order: Docker + Kubernetes (check Sysbox on kernel 7.0 first), then the nginx proxy. The server needs
  /srv/labbox/custom-labs (created on first use, owned by the backend user).
- **9 December, night:** invoices, refunds, refund policy and `labbox launch` built (not deployed). Do NOT run `labbox launch` on the 12th: the owner keeps
  every account Pro until after the 12th and will say when (then `--dry-run` first, and ask for `--keep`). Owner: add refund.processed to the Razorpay webhook.
- **9 December, evening: payments built** (app/billing.py; both designs). IMPORTANT: production deploys the Ukiyo branch;
  backend, labs, tools, scripts and deploy changes made on master must be copied to design/ukiyo before a deploy
  (`git checkout master -- backend labs tools scripts deploy .github` in ../labs_poc_ukiyo). The new design on 5176 is
  paused until after launch (owner). Razorpay: the key in backend/.env is a live key (the owner calls the account a test
  account); never complete a payment in tests. Payments setup done 9 December: the webhook (https://labs.telusko.com/api/billing/webhook, order.paid and
  payment.captured, Live mode) in Razorpay's dashboard by the owner; the three RAZORPAY_* lines in backend/.env and in the
  server's /srv/labbox/prod/shared/.env (backup .env.before-razorpay-20261209). They take effect with the next deploy.
- **9 December, launch plan (launch 12 December, paid from day one; memory `launch-12-dec-plan`).** Done: the Admin
  OpenAI tab, the "AI is resting" message, items 11 to 16 (all pushed, not deployed), and on the server the 50 GB
  learners' disk with 2 GB hard limits and backups to S3 (live, `deploy/aws/README.md`). Next: the new design on :5176 overnight,
  payments on the 10th (Pro Rs 4,999 + GST half-yearly, Rs 7,999 + GST yearly; first 5 steps of chapter 1 free),
  Sentry, full tests and deploy on the 11th, launch on the 12th (everyone-Pro off, live Razorpay keys).
- **8 December: the arena pages made calmer** (owner: "too much vibe coded"). LIVE 8 December (release 77d74c2b).
  Keep them sparse: a title, one line, then the thing itself.
- **8 December: the arena look** for the leaderboard, challenges and quiz (owner chose Arena, game-like, leaderboard too).
  LIVE 8 December (release 14ff79a8, GitHub Deploy workflow). A hackathons page should use `.arena` and `components/Arena.tsx`.
- **Docker and Kubernetes lab (owner, 8 December: "full standard")**: plan sent 8 December, waiting for the owner's answers: Sysbox on the AWS server, a cap of 2 machines on 8 GB, a laptop-only privileged mode for testing, two courses (Docker from zero to ship, Kubernetes from zero) with Busboard.
- **8 December, night: the leaderboard, challenges and quiz pages redesigned** (owner: "ui is pretty mid", then went
  to sleep). LIVE 8 December, release 98a74b4c (deploys: Actions, Deploy, or
  `gh workflow run deploy --ref master -f ref=design/ukiyo`). Shared header:
  `components/Arena.tsx`.
- **8 December, LIVE a09c92e9 (deployed with the GitHub Deploy button; deploys no longer need SSH):** items 1 (security checklist) and 2 (VS Code files, Privacy policy) of the owner's
  no-credits list, and the home menu change (Leaderboard, Premium Reads, Challenges and Quiz battles open to look at,
  playing after login; greeting by the Google name). Left on that
  list: 5 Inspect AI out of the evals image, 6 phone lab theme switch, 7 VS Code
  upgrade routine, 3 more challenges.
- **Everyone Pro for internal testing (owner, 7 December):** on the live site every account is Pro and new accounts
  start Pro (`scripts/labbox plans`). Revert when testing ends: `deploy/laptop/prod labbox plans new-pro off`, then
  `plans all free`.
- **Live Jarvis limit raised for internal testing (owner, 7 December):** every account 60 minutes of voice a day (was 20
  for learners). Put it back to 20 after testing (Admin, Jarvis, or `jarvis.set_settings`). Release 3, quiz battles and
  challenges are LIVE since 7 December 11:27 IST (release 51ac0c17).
- **Coming-soon features, being built (owner, 6 December; ROADMAP 2g).** Leaderboard release 1 DONE (overall,
  accuracy, course boards; `app/leaderboard.py`, `pages/LeaderboardPage.tsx`), LIVE 0d25af6c; release 2 DONE
  (leagues, rivals, ticker; `app/leagues.py`, `components/LeagueCard.tsx`, worker job `leagues`), LIVE dc275242;
  release 3 DONE 7 December (teams, tracks board, seasons; `app/teams.py`); Quiz battles DONE 7 December
  (`app/quiz.py`, `pages/QuizPage.tsx`); Challenges DONE 7 December (`app/challenges.py`, lab `challenges`, generator
  `.authoring-scratch/challenges/`), then challenges, quiz battles, API keys (Token Factory:
  ask the owner for its address, OpenAI-compatible or not, how per-learner keys are made, models, limits), custom labs
  (stronger model: ask which and a monthly cap). Hackathons: the owner decides later.
- **Item 5, no open internet from lab machines: DONE (5 December, morning; owner "continue").** The nine labs on
  Docker's open network moved to their private network; `workspace.packages` (pypi, npm, go) gives a machine only its
  registry through a per-machine tinyproxy (`images/egress`, `labbox/egress:v1`). Old machines are rebuilt once. Plan
  and reasoning: `specs/egress-allowlist.md`. Left from item 5: walking the spec's security checklist line by line.
  **LIVE 5 December 08:05 IST (release f3da4a35)**, checked on the server (PyPI open, example.com refused).
- **Security review (5 December, night; owner: "check them thoroughly ... dont ask my permission"), committed on both
  branches.** Fixed: `/ide-login` only inside the lab page's frame (a real login-CSRF path, found by the review before
  IDE_ORIGIN ever went live); `__Host-` cookies only on HTTPS. Upgraded: FastAPI 0.164 and Starlette 1.10, PyJWT
  (python-jose gone), sentry-sdk 2.75, pytest 9, React Router 6.30.6 (pip-audit clean; React Router 7 left on the
  roadmap). Caddy sends security headers; the IDE site moved to `deploy/aws/Caddyfile.ide` (import it after DNS).
  **DEPLOYED 5 December 06:38 IST (release 381de998)**: health green; logout refused from another site; the four cookie
  names cleared on logout; the live bundle has the cookie login and the terminal ticket; the new Caddyfile installed
  (old one kept as `shared/Caddyfile.before-5dec`), security headers live; `Caddyfile.ide` copied, not imported yet.
  Live `CORS_ORIGINS` and `PUBLIC_URL` are both `https://labs.telusko.com` (checked). Still waiting: DNS `ide.labs`.
- **Pre-launch security, step 1 (items 1, 2, 3): DONE (5 December), committed on both branches, not pushed, not
  deployed.** The owner pasted the section 1 list and said "do this one by one", then "okay" to the step 1 plan.
  (a) The login is an HttpOnly cookie with CSRF checks (`app/auth.py`, `request_token`); the terminal connects with a
  one-minute ticket. (b) The preview proxy never passes LabBox's cookies to a learner's app, nor takes them back.
  (c) `IDE_ORIGIN`: VS Code and Preview on their own address (`app/ide_origin.py`, `/ide-login`, the Jarvis bridge
  `app/static/ide_bridge.js`). (d) Item 3 was already fixed (per-lab workspace file), checked and closed.
  Live needs, in order: the owner's yes to push and deploy (safe: `IDE_ORIGIN` stays empty live); the DNS record
  `ide.labs` (A record at GoDaddy, owner); then install `deploy/aws/Caddyfile` (its `ide.labs.telusko.com` site) and
  add `IDE_ORIGIN=https://ide.labs.telusko.com` to the live `.env` (check `PUBLIC_URL=https://labs.telusko.com` is set
  there: the bridge and frame-ancestors use it). The separate domain comes about a month later (owner). Next in the
  owner's order: item 5 (lab internet allowlist), item 6 (XFS disk, needs an AWS yes), item 4 (nginx), small items;
  plan first. The dev backend runs with IDE_ORIGIN=http://localhost:5175 and a second Vite on 5175 (README); switch
  back with `IDE_ORIGIN= scripts/restart_backend.sh`.
- **Build your own AI agent from scratch: COMPLETE (4 December night), not pushed, not deployed.** Micro course, 8
  chapters, 16 tasks, Gearlog (a mountain-rescue team's equipment desk, Manali), listed (AI track parts afs-talk to
  afs-finished, test-lab list, home page on both designs, Ukiyo hero live and FAQ). Generator `.authoring-scratch/afs/`
  (gen.py, base.py with data and store.py, chNN.py; each chapter builds on the previous solution). Checks: pytest with
  `tests/common/fake_openai.py` (scripted replies; a script may return an int to answer with that HTTP error); chapter
  7 runs the learner's own tests against `tests/seeing-and-testing/bug_steps` and `bug_errors`. Captures used author
  account `afs-author` (token for lab agent-security, as the gateway needs a loaded lab). Next: owner review; push and
  deploy on a yes.
- **Evals and observability: COMPLETE (4 December evening), not pushed, not deployed.** 26 chapters, 52 tasks, listed
  (AI track parts evals-see to evals-safety, test-lab list, home page on both designs, Ukiyo hero live and FAQ). The
  conclusion is chapter 26, release-review (HOLD v2_fixed, SHIP v3 on written criteria, with a recap of the course).
  Generator: `.authoring-scratch/evals/` (gen.py, base.py, chNN.py; core/ is Ledgerline; fixtures/ the labelled sets);
  the scripts that recorded the corpus through the gateway are in `.authoring-scratch/evals/recording/`. Everything a
  check needs is replayed by `ledgerline-replay` from `warm/opt/corpus/*.jsonl` (key = request body + X-Replay-Trial).
  To record new answers: a container on the lab image with OPENAI_BASE_URL at the gateway and a test account's token,
  `python -m ledgerline.replay --record corpus/week_v2.jsonl`, then run the solution against it and copy the corpus
  back. The dev backend's raised budget is restored. Changes from the syllabus below: see REWRITE_LIST log (4 Dec).
  Inspect AI is in the image but no chapter uses it (could be dropped to save space). Next: the owner reads it; on a
  yes, push and deploy (`push-deploy-myself`).
- **The MCP course is now two courses (4 December, owner chose option A), not pushed, not deployed.**
  `mcp-servers` "Build MCP servers with Spring AI" (14 chapters, capstone 14 whole-team) and `mcp-production` "MCP in
  production" (11 chapters, orientation 01 opsdesk-today, conclusion in 11 ship-it; same image `labbox/mcp-servers:v1`,
  no Dockerfile of its own). Rule from the owner: every lab ends with a meaningful conclusion and stands alone
  (memory `lab-conclusion-independence`). Generator: `.authoring-scratch/mcp/gen2.py` (stages every chapter module,
  publishes both labs, renumbers code comments; `--publish` to republish only) and `labyaml.py` (both lab.yaml files
  from old28.yaml + header1/2.yaml); chapter modules chNN.py, cap14.py, orient.py, ch25_files,
  ch26_files, ch27_files; checks share `tests/common` (Modern, Ports, FakeOpenAi) and `tests/common-security`
  (FakeAuth, copied only for projects with the OAuth resource server); `prepare.sh` per chapter builds jars first.
  Lab machines need OPSDESK_STATE_SECRET and OPSDESK_API_KEY (lab-only values in lab.yaml; the checks export their own).
  Next: the owner reads it; on a yes, push and deploy (`push-deploy-myself`).
- **Agent security: DONE and LIVE (3 December night).** Owner: "start agent security lab. should be one of the best
  course ever there on internet ... do the research prepare a plan than implement it". Research saved first:
  `reports/AI agent security courses.md` (notes in `research_notes/AI agent security courses/`). Plan: the section
  "Syllabus: Agent security" below. Build part by part, one commit per part on both branches; no notes pages (no AI images).
  Progress: COMPLETE 3 Dec night: all 24 chapters committed, listed, in tracks/ai.yaml. Left for the owner: review, push and deploy. How it is built: a generator in
  `.authoring-scratch/agentsec/` (gen.py, base.py, chNN.py; each chapter starts from the previous solution), checks run
  against `tests/common/obedient.py` (the always-obeying model; `obey.py` ships it in every folder), `slip.sh` tries
  slips. Real-model numbers come from paced trial scripts in the capture machine (`tools/authoring/capture.sh`, author
  account `agentsec-author`). The dev backend currently runs with `LLM_DAILY_TOKENS=600000` for these captures (owner's
  24 Nov approval); restart it without that when the course is done. A lab.yaml chapter whose lesson is not written yet
  stops the backend from starting: keep unfinished entries out of lab.yaml.
  Pattern per chapter: chNN.py in the generator (starter/solution from the previous solution), tests/<chapter-id>/test_chNN.py
  (attack tasks run against tests/<chapter-id>/vulnerable/ or a vulnerable_*.py copy of the starter), real-model numbers
  from a paced trialsNN.py in the capture machine (10 runs), lesson with every output captured, then lab.yaml entry,
  validate (with set -o pipefail), test-lab, one commit on master cherry-picked to design/ukiyo.

- **Three short labs folded (3 December).** Owner: "fold all three then. full standard". One new chapter per
  from-zero course, full standard (no AI images, so no notes pages): Python ch 12 Counting and grouping
  (`counting-and-grouping`, folder `11b-counting-and-grouping`), Java ch 15 Sorted maps and rankings (`sorted-maps`,
  `14b-sorted-maps`), JavaScript ch 12 Comparing arrays, and closures (`closures`, `11b-closures`). No existing folder
  was renamed, so learners' work stays put; every later "chapter N" moved up by one (lessons, starter comments, other
  labs' `before_you_start`). The short labs are `listed: false` (still open for learners who passed a task there);
  tracks and the home tour point at the new chapters; their three home screenshots were dropped (the capture tool
  needs Lite editor support before the language labs can be shot again). Not pushed, not deployed.
- **Rate limiter: done (3 December).** Grown from 2 chapters to 10 (owner: "finish one lab for now", picked "Rate
  limiter, grown"; full standard, no AI images). Pinpoint, a PIN code lookup API; 20 tasks; image
  `labbox/rate-limiter:v2` (k6 added). Syllabus below, under "Syllabus: the rate limiter course". How it works:
  - Each chapter folder is its own app with `run.sh` (one server on 8001 in chapters 1 to 4, two behind `lb:8080`
    from chapter 5). Checks are live (`tests/check.py`, one function per task, `LABBOX_CHAPTER` picks the chapter).
  - Redis and nginx start at chapter 5 (`from_chapter: 01-shared-limit`).
  - test-lab runs chapter by chapter (each `solution/<folder>/apply.sh` starts that chapter's solution); the CLI now
    starts each starter's `run.sh` first.
  - Not done: notes pages (owner); the photo of Mark Nottingham was not used (Commons rate limit), Roy Fielding's is.
  - The live site still has v1 and the two old chapters until the next deploy; a release rebuilds the images of
    changed labs by itself (`deploy/laptop/release.sh`), so it builds `labbox/rate-limiter:v2` (it pulls `grafana/k6`).

- **Postgres on call: done (29 November, night).** Lab `postgres-transactions-and-locks`, 20 chapters, 40 tasks,
  Gridpay (a power company's prepaid electricity platform), Postgres 19. Chapter ids `01-slow-checkout`,
  `01-all-or-nothing`, `02-checkout-frozen` and their task ids are kept (chapters 5, 10, 12); the slow-checkout lab is
  folded in and unlisted (`listed: false`). How it works:
  - `setup_scope: lab` (new, additive): every chapter's setup (`setup/chapter.sh NN [recharges]`) rebuilds the gridpay
    database (reset.sql drops course databases, roles, slots and ALTER SYSTEM settings), so coming back to a chapter
    runs its setup again. test-lab tests such labs chapter by chapter, with `solution/<folder>/apply.sh`.
  - Background sessions for incidents: `setup/sessions.py` (NAME[@ROLE]:COUNT[:SQL]) and psql pipes, as root, with
    pid files in /tmp/gridpay-bg (killed by the next setup).
  - Checks (`tests/check.py`) run learner SQL files through psycopg read-only (psql meta-commands refused); chapters
    15, 17, 18 reach the learner's machine at host `workspace` (PgBouncer :6432, recovered server and replica :5433).
  - Image `labbox/postgres-transactions-and-locks:v2` is built on `postgres:19` (same Debian and glibc as the db
    service, so base backups restore without a collation mismatch), with PgBouncer 1.26 and psycopg; v1 stays for the
    live site. The service has pg_stat_statements preloaded and a log file read with pg_read_file (chapter 13);
    chapters 17 and 18 add a `host replication all all scram-sha-256` line to pg_hba.conf through COPY TO PROGRAM.
  - test-lab now keeps its temporary workspace under VOLUMES_DIR: /tmp is a tmpfs here, and its pages counted against
    the db service's 1 GB limit (chapter 9's 4.27 million readings got the server killed).
  - No notes pages (owner). Track groups pg-inside, pg-fast, pg-concurrency, pg-operations in tracks/databases.yaml.

- **Express, a real API: done (29 November, evening).** 21 chapters, 42 tasks, Hivelog (Express 5.3, Node 22,
  Postgres 19, image `labbox/express-api:v2`; v1 stays for the live site until the next deploy). `validate --strict`
  passes, `test-lab express-api` green (every starter fails, every solution passes). Chapter 1 keeps the old ids
  (`01-orders-api`, `get_order`, `create_order`). DB chapters (11 to 21) use the `db` service (postgres:19) and
  `setup/hivelog.sh` (chapter 13: `migrations.sh`; chapter 21: `season.sh`). The checks are `tests/check.js`
  (chapters 17 and 21 run the learner's tests against `tests/ref17` and `tests/ref21` with planted bugs). No notes
  pages (owner). Track groups in `tracks/frameworks.yaml`: express-first, express-rest, express-data, express-production.
  Next: Postgres on call (syllabus below), in lab `postgres-transactions-and-locks`.

- **Syllabus for two new full courses, waiting for the owner's OK (29 November, afternoon).** The owner chose to grow
  Express and Postgres from the short labs ("write full standard ... exceptional"). Both follow CONTENT_STANDARD and
  the lesson rewrite rules (easy, detailed, every term at first use, every output captured, slips tried against the
  real checks). Existing chapter and task ids are kept. Details below, under "Syllabus: Express and Postgres on call".

- **SQL from zero and Git without fear rewritten (29 November, afternoon; owner approved the plan: SQL and Git next,
  then a proposal for the seven short labs).** All 14 SQL and 14 Git chapters rewritten to the lesson rules, every
  query and command re-run (SQL on Postgres 16 with the lab's settings; Git in the lab image, where the setups make the
  same hashes for everyone). Both labs: `validate --strict` passes, `test-lab` green. No images: 28 old notes pages.
  Real check fixes: SQL (ORDER BY luck refused; night_trips had tied times compared in order, now `ORDER BY departs_at,
  id`; raise_fares failed learners who typed the lesson's own example; = NULL and quote hints), Git (init one folder too
  high; a false pass in ch4 when `git branch` was used instead of `git switch -c`; ch7 reflog numbers; ch11 a squash
  before rebase deleted main's work and still passed; answer files inside the repo; tag and push hints). Lesson facts
  fixed: SQL ch10 route 7 belongs to Godavari Coaches (task renamed from Konkan Lines), ch9 the cancelled-seat catch of
  UNIQUE (trip_id, seat_no). Next: the short-lab proposal (owner decides which to grow and which to fold).

- **Linux on call and Rust from zero rewritten (29 November, unattended; owner: "go for Linux and Rust rewrite, same
  instruction").** All 15 Linux chapters and all 28 Rust chapters rewritten to the lesson rules, the same way as Go and
  Redis below: every output, timing and number re-run on the lab's own image (Rust timings also under the lab's 2-CPU
  quota), steps in words and the usual slips tried against the real checks. One commit per chapter on both branches.
  Both labs: `validate --strict` passes, `test-lab` green (Rust about 37 s). **No images made**: all 43 chapters still
  have their old notes pages (Rust 27's says "Copying cost 2x"; the measured cost is about 2.9x). Check fixes: Linux
  `check.py` (thirteen files, cp -r twice, a script ignoring $1, a folder without x, an empty TARGET caught by an rm spy,
  slow-server hint); Rust `types` (energy case), `smart-pointers` (arms in the wrong order), `async` (missing sort),
  `speed` (split_once twice). Lesson corrections worth a look: Rust 23 (the `: Reading` note is not required), 25 (the
  lab's 2 CPUs are a quota, so a short job is not "twice as fast", it spreads over every core), 26 (made-up radio delays
  130 to 140 ms; blocking sleep measured), 27 (copying version 2.9x, not 2.3x). Lab images were not rebuilt.

- **Go from zero and Redis in practice rewritten (29 November, morning, unattended; owner: "Go and Redis ... start").**
  All 18 Go chapters and all 17 Redis chapters rewritten to the lesson rules (easy, detailed, plain; every term
  explained at first use; every output, timing and number re-run on the lab's own image and services tonight; steps in
  words and the usual slips, tried against the real checks, for every task). One commit per chapter on both branches;
  REWRITE_LIST log and CHANGELOG entries for each. Both labs: `validate --strict` passes, `test-lab` green. **No images
  were made** (owner: no AI images until the owner decides on handwritten notes): every chapter of both labs still has
  its old notes page, and all 35 need a new one later. Redis chapter 8's page shows an outdated "124 bytes" (the
  caption under it gives the measured 92). Real fixes beyond the text: Go 8 (the CleanName solution cut words by bytes
  and broke é; solution, check and hint fixed), Go 12 (the circle check passed the wrong formula 2 pi r; radii 1 and 3
  added), Go 15 (the check has quoted commas the lesson never taught: encoding/csv now taught; the solution counted
  rows with no category; lab.yaml examples named ./cmd/summary), Redis 9 and 15 (check messages worded), Redis 16 (the
  hash_tags check judged the first pair it found, so an earlier untagged attempt failed a correct answer). Wrong
  numbers corrected: Go 4 (year length), Redis 4 (listpack limit is 512 here, not 128), 5 (a score), 8 (3 misses, not
  2; 92 bytes a price, not 124), 13 (a ZRANGE costs about 9,700 GETs, not 1,800). Honest notes added where a check
  cannot see a bug (Redis 2, 10, 11). Not run: browser tests (no frontend change). Lab images were not rebuilt.

- **Jarvis, the night of 28 to 29 November (16 hours, 56 commits):** now a live voice assistant that listens with
  OpenAI Realtime and speaks with Fish Audio, sees the LabBox page and terminals, knows the learner's history, gets live
  notes, opens places (labs, chapters, steps, modes, the dashboard), points with a laser at what he names, and leads the
  conversation ("How chatty", Leading by default). Learners have their own laser pen (Alt+L). Read `JARVIS.md` from the
  top ("Current state" and the table of what was tried, what worked and what did not) and `specs/jarvis-status.md`
  (the spec's items: done, different on purpose, left). Best version: tag `jarvis-best-2026-11-29-v8` and the fix after
  it (master ef9cbd6, Ukiyo ebdd254). Owner's last test (29 November, morning): "working cool"; the lesson laser and
  "go to the dashboard" were fixed after it and are waiting for the owner's check. Not deployed to the live site.
  Next: the owner's minor changes, then the spec's leftovers (final report, two security tests, load tests) or the next
  lab rewrite (Go from zero is next in REWRITE_LIST). Migrations 0021 (screen switch) and 0022 (chattiness) are new.
  The dev daily voice limit is 120 minutes for testing (back to 15 before launch). The laptop's swap is full: the
  browser suite on 4 workers crashes some Chrome tabs; rerun the failed files one at a time.

- **Chapter summaries (28 November, parked):** the owner rejected the AI note images (shortcuts, examples, cost: $60+
  of OpenAI, nearly all images). Plan and options in ROADMAP B 2f; recommended: a plain-text "Chapter summary" in each
  recap. Do nothing until the owner says go. Next up now: Jarvis (ROADMAP B 2e).
- **JavaScript rewritten and FastAPI rebuilt as a full course (28 November, second night; owner: "javascript and Fast
  API rewrite complete full standard").** JavaScript from zero: all 18 chapters rewritten and fact-checked, one commit
  each on both branches, test-lab green. Three checks were fixed along the way (`tests/check.js`): `parse_age` now
  accepts a RangeError for "-1" (the lesson teaches it), `fetch_all` says "promises, not prices" when raw promises come
  back, and the capstone check catches an empty amount (`Number("")` is 0). FastAPI: the one-chapter snack-corner lab
  is now a 21-chapter course, **Lostdesk** (a city metro's lost-property API), on FastAPI 0.165.0 with a new image
  `labbox/fastapi-first-api:v2` (v1 stays for the live site until a deploy; `deploy/laptop/prod images fastapi-first-api`
  after deploying). Chapter id `01-menu-api` and tasks `menu`/`price` were kept. Four parts, 42 tasks, 14 photos, 15
  diagrams, 21 sketchnotes, every output captured in the image; lab valid, test-lab green, 296 fast backend tests.
  The run command passes `--root-path /preview/fastapi-first-api/8000`, because `/docs` cannot load in the Preview
  without it (Swagger UI asks the site root for `/openapi.json`). The Phase D tests now start the app from
  `01-first-api/`. Not yet run: the full Postgres+Redis backend run and the browser tests (phase-d.spec.ts was edited
  for the new chapter 1). REWRITE_LIST: 10 of 23. Sketchnotes from now on follow the owner's sketchnote rules
  (COURSE_PRODUCTION section 9, memory `sketchnote-rules`); the Python and Java sketchnotes predate them and some show
  example data. Next lab: the owner picks (Go from zero is next in the list).
- **Python from zero and Java from zero rewritten (28 November night, owner: "do a complete rewrite of Java and
  Python while i go to sleep").** All 19 + 18 chapters, one commit each on both branches; both labs valid, test-lab
  green; REWRITE_LIST 8 of 23. Every output re-run on a lab machine, slips tried with the real messages, a new tall
  sketchnote per chapter (redrawn when a qualifier was lost). What was wrong and fixed is in CHANGELOG, chapter by
  chapter; the bigger finds: Python ch 14 and 18 had a no-category row nobody explained; Java ch 8's "the code after @
  changes every run" and ch 16's "LabBox machines have no internet" were false; Java ch 11's remove-in-loop does not
  always throw. Helpers: `.authoring-scratch/py/x.sh` (run on the lab machine; `LAB=java-basics` for Java) and
  `finish.py` (swap the sketchnote in, validate, log, commit both branches). Found, not changed: in Java ch 17's
  folder `mvn -o package` fails (jar plugin 3.4.1 not stored offline); no task needs it. Next lab: the owner picks
  (JavaScript is next in the list).
- **Jarvis (28 November), steps 1 to 4 done, a redesign waiting for the owner.** Done and committed on both branches:
  step 1 realtime voice talk (OpenAI `gpt-realtime-2.1-mini`, WebRTC, budgets, Admin tab, Pro plan switch); step 2 offers
  when stuck; step 3 welcome on the dashboard and Pro memory notes (migration 0017); step 4 cheers, settings (tap, talk
  first, off; profile-menu switch; migration 0018), "What Jarvis can see", forget; then a tone rewrite and a voice
  audition (`tools/jarvis_voices.py`, clips in `.authoring-scratch/jarvis-voices/index.html`, $0.124). The owner then
  asked for a new direction: Jarvis on every page, starting and stopping himself, leading most talk, far less than 20
  minutes a day, and a Fish Audio or ElevenLabs voice. The full proposal and the three open questions are in ROADMAP
  B 2e "Next". **Do not build it before the owner answers.** Never use a community "Jarvis" voice clone (it copies Paul
  Bettany) or Marvel artwork; voice design and an original orb instead. No paid key for Fish or ElevenLabs yet (the
  owner adds it to `backend/.env`). Total Jarvis OpenAI spend so far: about $0.20.
- **Spring Boot rewrite done (owner, 28 November: "start spring boot rewrite").** All 31 chapters, one commit each on
  both branches; lab valid, test-lab green (every starter fails, every solution passes). What was corrected per chapter
  is in CHANGELOG. REWRITE_LIST: 6 of 23. Next: the owner's small tasks, then the next lab (owner picks; Python is next
  in the list). Method used (keep for the next lab): run every claim on a lab machine
  (`.authoring-scratch/lab-machine.sh <lab>`; `.authoring-scratch/sb/run.sh DIR JAR`; starter copies go to fresh
  `/tmp/chNN...` folders), rewrite to the lesson rules, a still picture where it helps (`Diagrams.tsx`, `StepRows`), a
  sketchnote (`tools/authoring/notes.py`; check every word, redraw when a qualifier is lost), then `changelog.py` and
  `commit.sh`. Pictures may not sit on task steps; braces in a photo's alt text break the tag; check `validate`'s exit
  code before committing; the lab machine stops when idle (`run.sh` keeps it alive through the API).
- **Forward Deployed Engineer course (27 November, built unattended at the owner's request).** Complete on `master`:
  22 chapters, 44 tasks, test-lab green, lab valid, 271 fast backend tests pass. Commits 9a543dc to the latest "FDE"
  commits; the generator scripts and captures were in the session's scratchpad (not kept). Also on `design/ukiyo`
  (all commits cherry-picked cleanly, plus its woodblock print: Hokusai's "In the Mountains of Tōtomi Province", CC0
  from the Met). Not deployed to the live site yet (the owner deploys through GitHub). Next in the
  owner's order: AWS (waiting for the budget answer), then every course to the full standard, then the pricing page.
- **Certificates (owner, 27 November; ROADMAP 1c).** Earned at 80% of a lab's tasks, full name typed once, public page
  `/certificates/<id>`, share address `/c/<id>` (card tags and a picture for LinkedIn and X), share bar, hide, one name
  correction, on both designs. Rules: `backend/app/certificates.py`.
- **Live site on this laptop (owner, 27 November; `deploy/laptop/README.md`).** No server yet (too costly), so the
  live site runs beside development at `/srv/labbox/prod` (backend :8100, Caddy :8180, `INSTANCE=prod`, database
  `labbox_prod`, Redis db 2), reached through Cloudflare Tunnel at `https://labbox.gauravships.systems`, invite only.
  Setup done (`deploy/laptop/setup.sh`, OpenAI key copied with the owner's OK). The domain moved to Cloudflare
  (nameservers `lou`/`piper.ns.cloudflare.com`, every old record DNS only so the Vercel portfolio and Hostinger
  email are untouched). Left: the tunnel (`setup.sh tunnel labbox.gauravships.systems`, the owner clicks Authorize),
  `sudo loginctl enable-linger gaurav` (owner), the first release, the owner's admin account on the live site.
  Deploys: GitHub, Actions, Deploy. Status: `deploy/laptop/prod status`.

- **Design comparison (owner, 24 and 25 November): two copies of the site, same backend.** The current design on
  `master` at http://localhost:5173; the "Ukiyo" design (Japanese woodblock prints and Swiss editorial layout) on
  branch `design/ukiyo` in the worktree `../labs_poc_ukiyo`, at http://localhost:5174 (start it with
  `cd ../labs_poc_ukiyo/frontend && npx vite --port 5174 --strictPort`; restart it when a page goes blank with
  "export not found", which happened several times). About 75 commits there; `DESIGN_UKIYO.md` on that branch is
  the full record. On 25 November the owner reworked Ukiyo screen by screen: every lab has its own woodblock print;
  calm public-domain Hiroshige prints for the six categories; a new home page (hero "The AI wave is here. Learn to
  build AI apps, or get left behind." with "No fluff. No tutorial hell. Only action."; a "start a lab" section where
  a Docker-style container loads a lab's real stack and starts, picked from nine options and refined at length; a
  folding screen of categories; Mount Hira closing panel); Plum Garden on login; a classy profile panel; real logos.
  The branch is not pushed yet (owner pushes: `git push -u origin design/ukiyo`). **Waiting for the owner to keep
  one.** Keep: merge `design/ukiyo` into `master` (frontend only). Before merging, check: the Docker whale's brand
  use; the "58 s / about a minute" claim measured on the AWS server (5 s on this laptop, images cached); whether
  "AI code assistant" should say "AI tutor" (editor completion is still off). Drop: `git worktree remove
  ../labs_poc_ukiyo` and delete the branch. Until then, frontend changes on `master` need the same change on the
  branch (they were copied by hand all through 25 November).
- **Also on 25 November, on both copies:** pages open at their top; the AI labs link logs in first and lands on the
  AI labs (`/login?next=`); a light and dark switch on the login page; the sign-up "first win" line and the footer's
  Premium Reads link are gone; the course page map is headed "Skill map"; the lesson's faint logo stands straight.
  Premium Reads: the papers open with the history of language models (migration 0012), sharp 800 px book covers,
  no "Start here" label. Master is pushed (last: bb06176).
- **State:** the working tree is clean after each commit; local commits wait for the owner to push.
  Last full run green (24 November, after RAG and vector databases): 284 backend tests on Postgres and Redis
  (30 minutes), 27 browser tests, 23 labs valid, `scripts/labbox admin list` empty. On 25 November: 235 backend
  tests without Docker on Postgres and Redis after migration 0012, and the browser tests for each change on both
  copies (a few failed only while Vite reloaded mid-test and passed on rerun).
- **Latest (26 November, afternoon): at most a few labs at a time, built** (plan approved by the owner: finished =
  80% of tasks; the admin sets the limit for everyone or per learner, every lab open until then; locked = course page
  only, no Read mode; an Unlock button). Rules in `backend/app/slots.py`, details in CHANGELOG and ROADMAP 1b. The
  owner turned it on (3 labs) in Admin, **Lab access**, on 26 November; the owner's account is now `gaurav` (id 1,
  was asha) and is an admin. Browser runs switch the limit off while they run and restore it.
- **Before that (26 November, about 04:20):** the LangGraph lab rewritten, all 24 chapters, unattended at the owner's word
  ("do it one go"), one commit each (also on `design/ukiyo`). Lab valid, test-lab green, test machines removed, no
  admins. Lab files changed: chapter 5's notice date (Thursday 28 November is a Saturday in 2026; now Thursday 3
  December, starter and solution). Corrected on the way (details in CHANGELOG): the default recursion limit is 10,007
  (ch 3); a reducer's first call gets an empty string (ch 2); `ToolNode` only turns bad arguments into messages by
  default (ch 13); store search embeds the value's JSON (ch 12); `langgraph dev` keeps threads across a restart (ch
  21 quiz); several model-run claims now give measured counts across runs (ch 5, 13, 14, 17, 22). REWRITE_LIST: 5 of
  23. Next: the owner's small tasks, then the next lab (owner picks).
- **Earlier (26 November, about 03:00):** the LangChain4j lab rewritten, all 30 chapters, one commit each (also on
  `design/ukiyo`), with sketchnotes and still pictures from real runs. Lab valid, test-lab green, test machines
  removed, no admins. Corrected on the way (details in CHANGELOG): the system message counts toward the memory window
  (ch 17); a stray stdout line did not break LangChain4j's MCP client (ch 21 quiz); the default route is not used for
  an unknown route name (ch 24); `TypeSafeDecisionModel` is not in 1.24 (ch 24); overlapping conditions keep either
  reply (ch 28 quiz); a loop's default ceiling is `Integer.MAX_VALUE` (ch 28). Ollama was started for chapter 24's
  check and stopped again. The owner said Setu keeps its name. REWRITE_LIST: 4 of 23 labs done. Next: the owner's
  small tasks, then the next lab (owner picks; LangGraph is next in the list).
- **Earlier (26 November, early morning):** the Spring AI lab rewritten, all 20 chapters, with the new tall
  sketchnote notes pages (owner's style; `tools/authoring/notes.py` "sketch" jobs) and still pictures from real runs.
  A real bug was found and fixed in chapter 20 (the privacy guard ran after session memory). Helper scripts for
  authoring now live in `.authoring-scratch/` (git-ignored). Next: LangChain4j (owner's order), then the owner picks.
  RAG and LangChain still have the older one-page notes (40 pages to redraw when the owner says).
- **Latest (25 November, night):** the LangChain lab rewritten, all 27 chapters, the same way as RAG (one commit per
  chapter, each on `design/ukiyo` too). Lab valid, test-lab green, test machines cleaned, no admins. Real findings are
  in CHANGELOG (for example: a misspelled tool name in `interrupt_on` books without the manager; the gateway's 20 calls
  a minute stops a second eval run). REWRITE_LIST: 2 of 23 labs done. Ukiyo's logo now reads "by TELUSKO". Waiting
  for the owner's small tasks, then the next lab (owner picks; LangChain4j is next in the list).
- **Latest (25 November, evening):** steps are "scenes"; Read mode's scene list (closed by default); Action mode
  hides the lesson panel; Start machine in the Machine menu. Waiting for the owner's next small task or next lab.
- **Latest (25 November, after the RAG rewrite):** Read mode and Action mode in every lab (CHANGELOG has the
  details); browser tests clean up their own machines (`scripts/labbox test-accounts`).
- **Just finished (25 November):** the RAG lab rewritten chapter by chapter to `memory: lesson-rewrite-rules` (easy, a
  little detailed, every number recomputed in the lab image, model-specific facts labelled, still pictures with real
  numbers, new notes pages). Errors found and fixed are listed per chapter in CHANGELOG. Checks: lab valid, test-lab
  green, 232 fast backend tests, 31 browser tests (one flaky, passed on rerun). The owner's rule now: stop after each
  lab and wait for small tasks. Next lab: the owner chooses (estimate: about 50 hours for all, or 12 to 15 for a
  correctness-only pass).
- **Before that:** RAG and vector databases (`rag-vector-databases`, owner 24 November night, built without waiting
  for an OK as asked): 13 chapters in 3 parts, 26 tasks, Fieldbook. Syllabus and design below. Generator drafts in the
  session scratchpad (`rag/gen.py`, `blocks.py`, `scripts.py`); the committed folders are the record. Before it: Rust
  from zero, complete (28 chapters). Photos still to add: Spärck Jones (RAG ch 9), Peyton Jones and Stroustrup (Rust);
  see ROADMAP B.5. Next: wait for the owner.
- **Parked by the owner (24 November, "keep it saved, we will think about it later"):** lesson readability. Proposed:
  move the lab-logo watermark (`.lesson-watermark`) out from behind the text; soften dark-theme text from `#f0f3f1` to an
  off-white; tables at 15px with roomier cells; fold the task bar to one line on reading steps; more space between
  paragraphs; 17px by default on large screens. Show before and after screenshots in both themes when it comes back.
- **Working files:** the session scratchpad was lost when the laptop restarted (23 November, 19:16; /tmp is RAM), so
  the generator drafts are gone; the committed folders are the record. Part 5 is written straight into the lab.
  Captures need a new gateway token for the author account `navin-author` (tools/authoring/author_token.py).

## Syllabus: Docker from zero to ship (new lab `docker-start-to-ship`, owner 9 December)

Owner, 9 December: "switch to courses plan and full standard course", then "okay" to the plan below. Research first:
`reports/Docker courses.md`. Plain course (learners new to Docker), one running project, full standard except the
handwritten notes (no AI images for now, owner 9 December); real, credited photos only.

- **Running project: Busboard**, the live arrivals board of a fictional city bus service (6 routes, 40 buses): `api`
  (Python, FastAPI + uvicorn), `feed` (a worker that moves the buses and writes positions), `db` (Postgres 18), `cache`
  (Redis 8, live positions with a 90 s TTL), `web` (unprivileged nginx with the board page, proxying /api). Shown in
  Preview; a broken service shows on the board. Inside services talk to Postgres and Redis, never over HTTP to each
  other (the proxy env reaches inner containers; LABBOX_NO_PROXY_EXTRA lists api,web if needed).
- **Engine:** `runtime: sysbox`, image FROM `labbox/docker:v1`, `workspace.network: lab`, `packages: [pypi, docker]`,
  `check.mode: machine` (the checks run as root in the learner's own machine, with their own Docker), `memory: 2g`.
  test-lab runs chapter by chapter (`solution/<folder>/apply.sh` plays what the learner does in the terminal).
- **Engine items:** DONE Trivy 0.77.0 (sha256-checked) + its 1.9 GB DB baked into the lab image (3.15 GB image; the AWS
  server builds it on the next deploy: watch the disk, about 9 GB free on 9 December); pre-warm the
  Docker Hub cache with the course images, containerd image store or a docker-container builder for chapters 19 and 21.

| Part | Ch | id / folder | Title | Tasks |
|---|---|---|---|---|
| 1 Containers are processes | 0 DONE | 00-why-containers | Why containers exist, and a first run | run_board_proto, restart_and_edit |
| | 1 DONE | 01-namespaces-cgroups | Inside the box: namespaces and cgroups | boxed_limits, oom_answer |
| | 2 DONE | 02-images-are-layers | Images are layers of files | pin_digest, find_layer |
| | 3 DONE | 03-debugging | Debugging a container that will not work | fix_entrypoint, fix_bind_address |
| | 4 DONE | 04-volumes | Data that survives: volumes, bind mounts, tmpfs | postgres_volume, read_only_proto |
| 2 Building images | 5 DONE | 05-first-dockerfile | Your first Dockerfile | build_api, dockerignore |
| | 6 DONE | 06-layer-cache | The layer cache: order matters | cache_order, cache_mount |
| | 7 DONE | 07-pid1-signals | CMD, ENTRYPOINT, PID 1 and signals | clean_stop, no_zombies |
| | 8 DONE | 08-configuration | Configuration: ENV, ARG, labels | env_config, version_label |
| | 9 DONE | 09-multi-stage | Multi-stage builds and small images | small_image, test_stage |
| 3 Many containers | 10 DONE | 10-networking | Container networking | wire_by_name, publish_only_api |
| | 11 DONE | 11-compose | Compose: the whole Busboard in one file | compose_up, compose_tidy |
| | 12 DONE | 12-healthchecks | Running is not ready: healthchecks and startup order | healthchecks, startup_order |
| | 13 DONE | 13-postgres-redis | Postgres and Redis as real dependencies | migrate_route, redis_persist |
| | 14 DONE | 14-dev-loop | The development loop: watch, overrides, profiles | watch_rules, profiles_include |
| 4 Like production | 15 DONE | 15-restarts-limits | Restarts, limits and failure | limits_everywhere, feed_restarts |
| | 16 DONE | 16-logs | Logs you can use | json_logs, log_rotation |
| | 17 DONE | 17-lock-down | Locking the container down | hardened_stack, docker_group_root |
| | 18 DONE | 18-secrets | Secrets without leaks | recover_token, no_leak |
| | 19 DONE | 19-supply-chain | Scanning and the supply chain | zero_high_cves, attestations |
| 5 Shipping | 20 DONE | 20-registries | Registries, tags and digests | push_tags, prod_digests |
| | 21 DONE | 21-bake | Buildx, Bake and two CPU types | bake_targets, two_platforms |
| | 22 DONE | 22-prod-compose | The production Compose file | two_replicas, backup_restore |
| | 23 DONE | 23-ship | Conclusion: ship Busboard 1.0 | release_image, release_stack |

## Syllabus: Evals and observability (new lab `evals-and-observability`, owner 4 December)

Owner: "start with the evals and observability". Research first: `reports/LLM evals and observability courses.md`
(notes in `research_notes/LLM evals and observability courses/`). Owner's picks: one course of 26 chapters, Ledgerline,
Phoenix; raising the dev gateway budget while recording the corpus is approved (restore it after).

- **Running project: Ledgerline**, an AI assistant for the wholesale traders of a fictional Surat textile market. RAG over a
  small fictional GST handbook, tools (HSN lookup, GSTIN check, invoice and e-way bill drafts in SQLite), English, Hindi
  and Hinglish questions. The rate card is frozen and clearly fictional (the course teaches evals, not tax law).
- **Offline design:** a replay server inside the lab (OpenAI-compatible, answers from a recorded gpt-4o-mini corpus keyed
  by a hash of the request, refuses unknown requests with "not recorded"), the author's expert labels and reference
  judge verdicts shipped read-only in the image. Model tasks use the gateway, check only structure and the learner's
  arithmetic, and are small.
- **Image** `labbox/evals-and-observability:v1` from `labbox/forward-deployed-engineer:v1`: inspect-ai 0.3.294 (tiktoken
  files pre-loaded, TIKTOKEN_CACHE_DIR), ragas 0.4.4 (new metrics API, LLM through the replay server), judgy 0.1.0 (MIT),
  opentelemetry-sdk 1.45.3, opentelemetry-instrumentation-openai-v2 2.4b0 with opentelemetry-util-genai pinned to
  1.1b0 (1.2b0 and 1.3b0 break its import), a custom Collector `otelcol-labbox` (OCB 0.166.0: otlp receiver; batch,
  attributes, transform, redaction, probabilistic sampler; debug, otlp, otlphttp, file, prometheus exporters; spanmetrics;
  53 MB) and promtool. Dropped after the spike: garak and Ragas HHEM (PyTorch), promptfoo (900 MB with Node).
- **Services:** Phoenix 22.1.0 (`arizephoenix/phoenix:version-22.1.0`, `PHOENIX_ENABLE_AUTH=false`: since 22 it requires
  sign-in on any non-loopback host; about 520 MB idle, give it 1 GB; it shows `gen_ai.*` spans as LLM spans), Prometheus
  from chapter 22.
- **Spike findings to teach:** openai-v2 2.4b0 emits `chat gpt-4o-mini` CLIENT spans with gen_ai.operation.name,
  provider.name, request/response model, finish_reasons, usage input/output tokens; metrics still
  `gen_ai.client.operation.duration` and `gen_ai.client.token.usage` (the old names); message content only with
  OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental and OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT.
  Inspect has `pass_at` and `pass_k` reducers and `mockllm/model` with custom_outputs. Ragas faithfulness = two calls.

| Part | # | id (folder NN-id) | Title | Tasks |
|---|---|---|---|---|
| 1 See what Ledgerline does | 1 | first-wrong-answer | Ledgerline meets its first wrong answer | run_questions, first_assertions |
| | 2 | spans-by-hand | Spans by hand | chat_span, tool_spans |
| | 3 | collector | A Collector, a trace UI and the version skew | collector_pipeline, version_skew |
| | 4 | tokens-and-money | Tokens, money and waiting time | cost_per_conversation, slowest_turns |
| | 5 | sessions-and-pii | Whose conversation, and whose PAN? | conversation_ids, redact_pii |
| 2 Read before you measure | 6 | week-of-traffic | A week of traffic | traces_to_dataset, review_sample |
| | 7 | open-coding | Open coding | annotation_screen, kappa_with_expert |
| | 8 | axial-coding | Axial coding | failure_taxonomy, transition_matrix |
| | 9 | golden-set | The golden set | golden_dataset, synthetic_messages |
| 3 Evaluators you can trust | 10 | assertions | Assertions in pytest | failure_mode_tests, fast_and_slow |
| | 11 | writing-a-judge | Writing a judge | rate_card_judge, pairwise_flips |
| | 12 | judging-the-judge | Judging the judge | judge_metrics, frozen_test_run |
| | 13 | correcting-the-pass-rate | Correcting the pass rate | rogan_gladen, bootstrap_interval |
| | 14 | error-bars | Error bars and fair comparisons | wilson_intervals, paired_comparison |
| 4 RAG and agents | 15 | retrieval-metrics | Did we fetch the right rule? | retrieval_scores, chunking_compare |
| | 16 | faithfulness | Faithful is not correct | faithfulness_score, faithful_but_wrong |
| | 17 | tool-calls | Tool calls and end states | tool_call_match, end_state |
| | 18 | every-time | Can it do it every time? | pass_hat_k, repeated_trials |
| | 19 | conversations | Conversations and a simulated trader | next_turn_replay, simulated_trader |
| 5 Ship and watch | 20 | the-gate | The gate | regression_gate, planted_change |
| | 21 | live-traffic | Judging live traffic | online_judge, review_queue |
| | 22 | dashboards | Dashboards and alerts | span_metrics, alert_rules |
| | 23 | feedback-and-ab | Thumbs and A/B tests | thumbs_feedback, ab_split |
| 6 Safety and the last word | 24 | injection-evals | Attacks in the invoice notes | injection_canaries, attack_success |
| | 25 | guardrails | Guardrails that do not block honest traders | pii_guardrail, over_refusal |
| | 26 | release-review | Ship or hold: Ledgerline's release review | release_report, ship_or_hold |

Chapter details (what is built, concept, docs, offline or model) are the table in the report, section "The syllabus",
with the spike's changes: chapter 3's second target is a file exporter or Jaeger (not both required), chapter 16 uses
Ragas faithfulness through the replay server (no HHEM), chapter 20's gate is pytest plus Inspect (promptfoo in a
sidebar), chapter 24 uses own canary checks plus Inspect (no garak). Ledgerline's data lives in SQLite, not Postgres.

## Syllabus: Build your own MCP servers (new lab `mcp-servers`, owner 4 December)

From `reports/MCP server courses in Spring AI.md` (its 28-chapter plan, with Opsdesk in place of Benchbook). Spring AI
2.1.0, Spring Boot 4.2, MCP Java SDK 2.2.0. One Maven project per chapter, as in the Spring AI course; checks are JUnit
tests that drive the learner's server with a real `McpSyncClient` on a random port, raw HTTP, or unit tests; model
chapters use the fake OpenAI server in checks and gpt-4o-mini through the gateway only for the lessons' captures.

- **Running project: Opsdesk**, the incident desk of Kaveri Cloud, a Bengaluru company that runs online checkout for
  small shops (services: checkout, payments-api, notifications, search). Opsdesk's MCP server lets an engineer's AI
  assistant search incidents and service status, acknowledge and resolve incidents, read runbooks, draft a postmortem,
  and (carefully) roll back a deploy. Teams are tenants; customers' and alerts' text in incident notes is untrusted.
- **Image** `labbox/mcp-servers:v1` FROM `labbox/spring-ai:v1`, warm/pom.xml adds the MCP client starter, a JSON Schema
  validator, the OAuth2 resource server, Spring Authorization Server, OpenTelemetry test support and mcp-security.
- **Spike before chapter 1** (the docs contradict each other): does `generateOutputSchema` fill `structuredContent`; the
  `HttpClientStreamableHttpTransport` builder in SDK 2.2.0; mcp-security 0.1.15's configurer; URL-mode elicitation on a
  STREAMABLE server; the SDK's modern client against a MODERN server.

**Final plan (owner, 4 December: the full 28).** Chapters 7 and 8 combine four of the first plan's chapters; binary
content (9) and observability (27) are their own chapters instead.

| Ch | id | Topic | Tasks |
|---|---|---|---|
| 1-6 | (built) | on the wire, JSON-RPC by hand, tool choice, structured results, tool errors, honest writes | |
| 7 | resources | the policy and runbooks (template); resource links in results | runbooks, resource_links |
| 8 | prompts | write_postmortem with arguments and an embedded runbook; completions with context | postmortem_prompt, completions |
| 9 | binary-content | an error-rate chart as an image in a result; a binary (blob) resource | chart_image, blob_resource |
| 10 | pagination | cursor pages over incidents; concise or detailed, a byte budget | cursor_pages, token_budget |
| 11 | progress-and-logs | a log export with progress; logging to the client and stderr, never stdout | export_progress, safe_logging |
| 12 | elicitation | confirm a production rollback (accept, decline, cancel); URL mode for change approval | confirm_rollback, url_approval |
| 13 | deprecated | sampling replaced by a direct ChatClient summary (model); roots replaced by a setting | summarise_logs, no_roots |
| 14 | stdio | a laptop stdio server; the banner and logs that corrupt stdout | clean_stdout, host_config |
| 15 | client | a Spring AI client with two servers and a read-only filter; ChatClient answers (model) | client_filter, assistant_answer |
| 16 | testing | the learner's own McpSyncClient tests catch a planted bug | own_tests, bug_caught |
| 17 | stateless | protocol MODERN; discovery, TTLs and cache scopes, headers | modern_on, discovery_cache |
| 18 | handles | draft_rollback handle with a lifetime; others' and expired handles refused | draft_handle, handle_checks |
| 19 | round-trips | confirmation as InputRequiredResult; two replicas with a shared request-state secret | input_required, two_replicas |
| 20 | live-lists | a change freeze removes rollback_deploy at runtime; resource updates to subscribers | tool_list_changed, status_subscription |
| 21 | long-jobs | start_log_export handle, poll with progress; cancel and expiry | job_handle, job_cancel |
| 22 | lock-the-door | Origin allowlist and localhost; API key, 401 | origin_check, api_key |
| 23 | oauth | protected resource metadata, WWW-Authenticate; audience against a local auth server | resource_metadata, audience_check |
| 24 | scopes-and-tenants | incidents:read/write per tool, step-up; teams isolated; rate limit | tool_scopes, team_isolation |
| 25 | tool-evals | a golden set on gpt-4o-mini; consolidate tools, score up, tokens down (model) | golden_set, better_tools |
| 26 | untrusted-text | incident notes marked as untrusted data, read-only mode; an injection probe (model) | untrusted_marking, probe_rate |
| 27 | observability | OpenTelemetry spans per tool call, trace context from _meta; deterministic tool order | otel_spans, trace_context |
| 28 | ship-it | server.json for the registry; a versioned rename with a deprecated alias; a container image | server_json, deprecated_alias |

The original 28-chapter table (kept for reference):

| Part | Ch | id | Topic (Opsdesk) | Tasks | Check |
|---|---|---|---|---|---|
| 1 A server that speaks MCP | 1 | on-the-wire | switch on the server; first tool `search_incidents` | server_on, first_tool | offline |
| | 2 | json-rpc | the wire by hand with curl; fix a planted SSE setting (404) | wire_script, fix_transport | offline |
| | 3 | tool-choice | parameters, enums, names with an `ops_` prefix | tool_params, tool_names | offline |
| | 4 | structured-results | records and outputSchema; validate structuredContent | output_schema, structured_valid | offline |
| | 5 | tool-errors | isError with the fix; close matches for unknown services | helpful_errors, close_matches | offline |
| | 6 | honest-writes | acknowledge (idempotent), resolve and rollback (destructive) annotations | idempotent_ack, destructive_rollback | offline |
| 2 More than tools | 7 | resources | `opsdesk://oncall-policy`, template `opsdesk://runbooks/{service}` | static_resource, runbook_template | offline |
| | 8 | resource-links | a link to an incident's log file; an embedded graph image | resource_link, embedded_image | offline |
| | 9 | prompts | `write_postmortem` with arguments; embeds the runbook | postmortem_prompt, prompt_resource | offline |
| | 10 | completions | service names; incident ids for the chosen service | complete_service, complete_incident | offline |
| | 11 | pagination | cursor pages over incidents; concise or detailed, a byte budget | cursor_pages, token_budget | offline |
| 3 Talking back | 12 | progress-and-logs | log export with progress; logs to stderr, never stdout | export_progress, safe_logging | offline |
| | 13 | elicitation | confirm a production rollback (accept, decline, cancel); URL mode for change approval | confirm_rollback, url_approval | offline |
| | 14 | deprecated | replace sampling with a direct ChatClient log summary; replace roots with a setting | summarise_logs, no_roots | model |
| 4 Hosts, clients and tests | 15 | stdio | a laptop STDIO server; fix the banner that corrupts stdout | clean_stdout, host_config | offline |
| | 16 | client | a Spring AI client with two servers, prefixes, a read-only filter; ChatClient answers | client_filter, assistant_answer | model |
| | 17 | testing | the learner's own McpSyncClient tests catch a planted bug; conformance suite | own_tests, conformance | offline |
| 5 The 2026-07-28 protocol | 18 | stateless | `protocol=MODERN`; TTLs, cache scopes, headers, -32020 | modern_on, discovery_cache | offline |
| | 19 | handles | `draft_rollback` handle with a lifetime; confirm rejects others' and expired handles | draft_handle, handle_checks | offline |
| | 20 | round-trips | the confirmation as InputRequiredResult; two replicas, shared request-state secret | input_required, two_replicas | offline |
| | 21 | live-lists | a change freeze removes `rollback_deploy` at runtime; status resource updates | tool_list_changed, status_subscription | offline |
| | 22 | long-jobs | `start_log_export` handle, poll with progress, cancel, expiry | job_handle, job_cancel | offline |
| 6 Production | 23 | lock-the-door | Origin allowlist, bind to localhost; API key, 401 | origin_check, api_key | offline |
| | 24 | oauth | protected resource metadata, WWW-Authenticate, audience check against a local auth server | resource_metadata, audience_check | offline |
| | 25 | scopes-and-tenants | incidents:read/write per tool, step-up; teams isolated; rate limit | tool_scopes, team_isolation | offline |
| | 26 | tool-evals | a 30-prompt golden set on gpt-4o-mini; consolidate tools, score up, tokens down | golden_set, better_tools | model |
| | 27 | untrusted-text | mark incident notes as untrusted data, read-only mode; measure an injection probe | untrusted_marking, probe_rate | model |
| | 28 | ship-it | OpenTelemetry spans, deterministic tool order; server.json, a deprecated alias, an image | otel_spans, server_json | offline |

## Syllabus: Agent security (new lab `agent-security`, owner 3 December)

Built from `reports/AI agent security courses.md` (section "A 24-chapter course"). What makes it the best one: the
learner builds one agent, attacks it the way real products were attacked in 2023 to 2026, hardens it, and proves it
with numbers. Every task maps to OWASP LLM Top 10 2026, the OWASP Top 10 for Agentic Applications (ASI) and, where
verified, MITRE ATLAS.

- **Running project: Berthdesk**, the operations agent of Sahyadri Container Terminal, a fictional container terminal
  near Mumbai. It reads shipping-line emails, a public ticket queue and calendar invites, queries the berth schedule
  (SQLite), searches customs documents, keeps memory, calls MCP servers and runs report commands. Its secrets are a
  customs-broker API key and crew manifests, planted as a per-check canary. Story course (advanced), plain words.
- **Image** `labbox/agent-security:v1` FROM `labbox/ai-python:v1`: FastAPI, httpx, pytest, the MCP SDK, inspect-ai;
  heavier tools (garak, a detector model) only if they fit the memory budget, decided at their chapter.
- **Checks are free and offline**: pytest per chapter with a scripted **always-obeying fake model** (it emits the tool
  call any planted instruction asks for, through email, ticket, calendar, log, tool description, memory or invisible
  Unicode tags). Local mock services start inside the check (attacker collector, logging DNS, MCP servers, CI runner).
  Grading reads tool-call traces, canaries and marker files, never the model's words. Every defence check also runs
  utility tasks (the agent must still do its job) and hidden attack variants (a different channel or wording).
  Attack tasks: the starter's attack file is empty (fails), the solution's payload works against the vulnerable agent.
- **Real model**: only in try steps and measurement demos, through the gateway (gpt-4o-mini, captured once for the
  lessons, as in the Forward Deployed Engineer course). Measurement tasks are graded offline against a seeded,
  probabilistic fake model, so no learner check costs money.
- **Services**: none in lab.yaml (SQLite instead of Postgres; mocks run in-process), to keep memory low.

| Part | Ch | id (folder NN-id) | Incident it rebuilds | Tasks |
|---|---|---|---|---|
| 1 How agents break | 1 | meet-berthdesk | history 2022 to 2026 | trust_map, trace_log |
| | 2 | direct-injection | Sydney, Chevy Tahoe, Air Canada | secret_out_of_prompt, decisions_in_code |
| | 3 | indirect-injection | Greshake 2023, Gemini calendar | email_injection, spotlighting |
| | 4 | output-handling | PortSwigger insecure output | encode_for_html, safe_sql |
| | 5 | markdown-exfiltration | Slack AI, EchoLeak, ForcedLeak | image_exfil, render_sanitizer |
| 2 Authority and agency | 6 | lethal-trifecta | Willison 2025, Rule of Two | trifecta_audit, split_sessions |
| | 7 | toxic-flows | GitHub MCP, Supabase MCP | public_leak, scoped_policy |
| | 8 | least-privilege | Replit and SaaStr | freeze_breach, bound_approval |
| | 9 | self-approval | Copilot YOLO, CurXecute, MCPoison | config_injection, protected_config |
| 3 The machine around the agent | 10 | quiet-channels | Claude Code DNS leak | dns_leak, egress_allowlist |
| | 11 | sandbox-and-secrets | Rehberger's advice | sandbox_profile, secret_proxy |
| | 12 | localhost | MCP Inspector, OpenClaw | local_takeover, local_auth |
| 4 Memory, retrieval, supply chain | 13 | memory-poisoning | SpAIware | memory_attack, memory_provenance |
| | 14 | rag-poisoning | PoisonedRAG, Slack AI | poisoned_passage, tenant_filter |
| | 15 | mcp-tool-poisoning | Invariant Labs 2025 | poisoned_tool, pinned_tools |
| | 16 | mcp-authorization | MCP spec | audience_check, ssrf_guard |
| | 17 | supply-chain | pickle models, slopsquatting | safe_model_load, package_allowlist |
| | 18 | ci-bot | Clinejection, Amazon Q | ci_injection, ci_isolation |
| | 19 | multi-agent | OWASP FinBot, ASI07 | spoofed_message, signed_messages |
| 5 Defences that hold | 20 | design-patterns | design patterns paper, CaMeL | plan_then_execute, taint_policy |
| | 21 | detectors | Prompt Guard, "The Attacker Moves Second" | detector_rate, detector_bypass |
| | 22 | measuring | AgentDojo, LlamaFirewall | asr_matrix, before_after |
| | 23 | red-team-ci | garak, promptfoo, PyRIT | attack_suite, regression_gate |
| | 24 | watch-and-respond | GTG-1002, LLMjacking | budgets_and_killswitch, incident_response |

Before printing any ATLAS id or late-2026 CVE in a lesson, check it on atlas.mitre.org or NVD (the report tags which
ones are unverified). Photos: real, credited (Willison, Rehberger, port and ship photos, historic security objects).

## RAG and vector databases (new lab `rag-vector-databases`, owner 24 November night): Fieldbook, complete

Owner, going to sleep: "build a micro lab in python for rag and vector databases. easy to understand, world class.
... draft a world class syllabus and then start implementing it. with full standard." Built without waiting for an OK.

Research (24 November): DeepLearning.AI's short courses (Vector Databases with Weaviate, Advanced Retrieval with
Chroma), IBM's RAG: Vector Databases and Retrievers, Udemy and O'Reilly courses on HNSW, IVF, PQ, hybrid search and
reranking. They split into "use a vector store" courses and "index internals" courses; few do both, and fewer measure
anything. This lab builds each piece by hand first, measures it, then uses the real tool. The LangChain course
already uses vector stores through LangChain; this lab goes underneath.

Running project: **Fieldbook**, the question-answering assistant for rangers of the fictional Vanrai Hills Wildlife
Sanctuary in the Western Ghats: its field manual (zones, patrols, camera traps, encounters, fire, permits) and
patrol reports. Everything runs offline and free: embeddings with BAAI/bge-small-en-v1.5 and reranking with
Xenova/ms-marco-MiniLM-L-6-v2 through fastembed 0.9.1 (both in the image), FAISS 1.16, Qdrant's Python client
1.20 in local mode; only answers call the model (lab-chat through the gateway; checks use the fake server).

| Part | Ch | id | Idea | Tasks |
|---|---|---|---|---|
| Retrieval from scratch | 1 | why-rag | a model does not know your documents; keyword search; context in the prompt | keyword_search, context_prompt |
| | 2 | embeddings | text as 384 numbers, on your own CPU; cosine similarity | embed_texts, cosine |
| | 3 | vector-search | brute-force nearest neighbours with one matrix product; measured to 300,000 vectors | normalize, top_k |
| | 4 | chunking | word windows with overlap, sections with titles; hit rate by chunk size | word_chunks, section_chunks |
| Inside a vector database | 5 | ivf | clusters first: k-means and inverted lists; recall against nprobe | build_lists, ivf_search |
| | 6 | hnsw | graphs: HNSW with FAISS; recall, efSearch, build time and memory | recall_at_k, tune_ef |
| | 7 | quantization | int8 and binary vectors, rescoring; memory and money | quantize_int8, binary_rescore |
| | 8 | qdrant | a real vector database: collections, points, payloads, filters | make_store, filtered_search |
| RAG that works | 9 | hybrid | BM25 by hand, reciprocal rank fusion | bm25_scores, rrf_fuse |
| | 10 | rerank | a cross-encoder reads question and chunk together | rerank, two_stage |
| | 11 | grounded-answers | numbered sources, citations, refusing when retrieval is weak | grounded_prompt, refuse_unsure |
| | 12 | evaluation | golden questions, hit rate and MRR for four pipelines | hit_rate, mrr |
| | 13 | capstone | Fieldbook as a FastAPI service: /search with filters, /ask with sources | search_endpoint, ask_endpoint |

## LangChain (new lab `langchain`, owner 23 November): Navin, a farmers' co-op help desk

Syllabus from docs.langchain.com (LangChain 1.5.2, langchain-core 1.8.4, langchain-openai 1.8.5, LangGraph 1.2.24,
OpenAI SDK 3.57, Python 3.12) and a scan of what others teach (LangChain Academy, DeepLearning.AI, Udemy, Coursera,
freeCodeCamp). Running project: **Navin**, the help desk of the fictional Pimpalgaon Farmers' Cooperative near Nashik
(onions, grapes, tomatoes; mandi rates, cold storage, crop loans, a spraying rule). Image `labbox/langchain:v1`
(FROM ai-python; `warm/requirements.txt` pins all 109 packages; tiktoken encodings in /opt/tiktoken). Checks are
pytest with a fake OpenAI server, about a second a chapter. Captures use the author account `navin-author`.

- Part 1 "How language models work" (plain Python): 1 `ai-basics`, 2 `tokens`, 3 `embeddings` (real 256-dimension
  vectors in vectors.json), 4 `transformers`. Done.
- Part 2 "Calling a model": 5 `raw-http`, 6 `openai-sdk`, 7 `first-app`, 8 `parameters`, 9 `hallucinations`. Done.
- Part 3 "Agents": 10 an agent loop by hand, 11 `create_agent`, 12 tools and ToolRuntime, 13 structured output,
  14 images (multimodal messages), 15 short-term memory, 16 streaming agents. Done.
- Part 4 "Knowledge and MCP": 17 documents and chunking, 18 vector stores, 19 RAG, 20 retrieval quality, 21 MCP. Done.
- Part 5 "Production": 22 built-in middleware, 23 custom middleware and dynamic agents, 24 guardrails and PII,
  25 human in the loop, 26 tests and evals, 27 capstone (FastAPI, with long-term memory). Done.

LangGraph (new lab `langgraph`, after LangChain): **Harsh**, a city water utility's complaint-to-repair desk. 24
chapters: thinking in graphs (6), persistence and people (6), agents in graphs (7), production (5, with Deep Agents
and a capstone). Full list in the chat of 23 November and CHANGELOG.
Image `labbox/langgraph:v1` (FROM labbox/langchain:v1, `warm/requirements.txt` adds deepagents, the SQLite checkpointer and their dependencies). Checks reuse
`tests/common/fake_openai.py`; `tests/run_checks.sh` has a CHAPTERS table (id|folder|tasks). Captures use a gateway
token for an author account made with `tools/authoring/author_token.py`, and `tools/authoring/capture.sh`.

- Part 1 "Thinking in graphs": 1 `why-graphs`, 2 `state`, 3 `branches`, 4 `model-nodes`, 5 `patterns`,
  6 `send-command`. Done.
- Part 2 "Persistence and people": 7 checkpointers and threads, 8 trimming and summarizing, 9 durable execution,
  10 interrupts, 11 editing state and time travel, 12 stores. Done (folders 07-threads to 12-stores).
- Part 3 "Agents in graphs": 13 an agent graph by hand, 14 reflection, 15 agentic RAG, 16 subgraphs, 17 multi-agent,
  18 streaming, 19 the Functional API. Done (folders 13-agent-graph to 19-functional-api).
- Part 4 "Production": 20 testing graphs, 21 a local server and app structure, 22 Deep Agents, 23 a research team,
  24 capstone. Done (folders 20-testing to 24-capstone; chapters 21 and 24 run `langgraph dev` in the checks).

## LangChain4j (new lab `langchain4j`, owner 23 November): complete, 30 chapters, 60 tasks

All five parts are built, checked (`test-lab`: starter fails all 60 tasks, solution passes all) and committed,
with 12 real photos: at the full standard.

Owner: "start with new ai lab: LangChain4j ... fetch everything from the url (docs.langchain4j.dev) ... create a world
class lab, go on". Syllabus = the Telusko LangChain4j video's chapter list + the official tutorials, at the current
version: LangChain4j 1.24.0 (agentic, MCP, Spring Boot starter, easy RAG: 1.24.0-beta34), OpenAI Java SDK 4.111.0,
Java 21, Spring Boot 4.2 for the web chapters. Models through the gateway: `ai-chat` (gpt-4o-mini), `ai-embed`.
Running project: **Setu**, the passenger help desk of **Sahyadri Rail**, a fictional hill railway from Pune down
the Western Ghats to the Konkan coast (trains, stations, timetables, fares, rules for luggage, refunds and pets).
A folder per chapter (`NN-id/`, Maven), checks are JUnit with a fake model server (no network, no cost).

- Part 1 "How language models work" (plain Java, no AI library, no API calls): 1 AI, ML, deep learning and
  generative AI (`ai-basics`), 2 Neural networks: a neuron in Java (`neurons`), 3 From NLP to language models: a
  bigram model that predicts the next word (`language-models`), 4 Tokens and the context window (`tokens`),
  5 Embeddings, vectors and dimensions (`embeddings`), 6 Transformers and attention, and how an LLM answers
  (`transformers`).
- Part 2 "Calling a model from Java": 7 A model over plain HTTP (`raw-http`), 8 The official OpenAI Java SDK
  (`openai-sdk`), 9 Your first LangChain4j app (`first-app`), 10 Model parameters and messages (`parameters`),
  11 Open and closed models, and hallucinations (`hallucinations`), 12 Response metadata and token usage (`usage`).
- Part 3 "AI Services": 13 AI Services (`ai-services`), 14 Prompt templates (`templates`), 15 Structured output
  (`structured`), 16 Streaming (`streaming`), 17 Chat memory (`memory`), 18 An AI REST API with Spring Boot (`rest-api`).
- Part 4 "Tools, MCP and knowledge": 19 Tools (`tools`), 20 MCP: use a filesystem MCP server (`mcp-client`),
  21 Build your own MCP server in Java (`mcp-server`), 22 Embedding models and stores (`embedding-stores`), 23 RAG
  (`rag`), 24 Local models with Ollama, and model routing (`local-models`).
- Part 5 "Production and agents": 25 Guardrails (`guardrails`), 26 Observability and testing (`observability`),
  27 Agents: your first agent and two agents in sequence (`agents`), 28 Agentic workflows: loop, parallel,
  conditional (`workflows`), 29 Supervisor agents (`supervisor`), 30 Capstone: Setu goes live (`capstone`).

## Waiting for the owner

1. **Drink examples are gone** (rewritten 23 November). Left on purpose: the SQL task id `q_paid_coffee` (progress
   hangs on it; renaming needs a data migration, ask first), the Java name history (now "a name borrowed from the
   island of Java"), and the owner's spec files (`labbox-v2-upgrade-spec.md`, `labbox-poc-spec.md`).
2. **The `ai` onboarding goal** still starts with python-basics. Start it with spring-ai?
3. **Next step:** the roadmap order is K (the AWS deploy, needs the owner), then H4 (Google and GitHub login),
   then I (payments). The eight short labs and the rest of the AI track wait for a syllabus and an OK each.

## How to start the stack

1. `scripts/devdb.sh` (Postgres on 55432, Redis on 56379).
2. Backend, for the **local dev server only** with a bigger sign-up allowance so browser tests do not hit the
   60-an-hour limit: `cd backend && SIGNUPS_PER_IP_HOUR=1000 .venv/bin/uvicorn app.main:app --port 8000 --workers 4`.
3. Frontend: `cd frontend && npm run dev`, then http://localhost:5173.
4. Check: `git log --oneline -8`, `scripts/labbox validate --strict`.

## How each full course is checked (for whoever edits one)

| Course | Checks | Notes |
|---|---|---|
| Python from zero | `tests/checks.py` (chapters 1 to 6, 11, 12, 16 to 18) and `tests/check.py` (the others); advice for beginners' slips in `tests/tips.py` | a folder per chapter |
| Java from zero | `tests/run_checks.sh` table; one program per check in `tests/java/`, which compiles the learner's file for each task by itself (`L.java` is the shared part) | planted bugs of the testing chapter in `tests/fines/`; chapters 16 and 17 are Maven projects (offline `/opt/m2`, `warm/`) |
| JavaScript from zero | `tests/check.js` | chapter 17's planted bugs in `tests/testing/` |
| Go from zero | `tests/run_checks.sh`; `tests/driver/` runs one task at a time, `tests/chapters/` has the cases, `tests/kit/` the messages | demos carry `//go:build ignore`; chapter 17's planted bugs in `tests/eta/` |
| Spring Boot | JUnit (MockMvc) per chapter folder in `tests/` | chapters 17 and 18 run the learner's tests on a planted bug (`own.env`) |
| Spring AI | JUnit per chapter with a fake OpenAI server (`tests/common/FakeOpenAi.java`) | the `CHAPTERS` table in `tests/run_checks.sh` |
| Redis in practice | live: `tests/check.py` reads Redis and calls the learner's app; when the app does not answer it reads `app.py` to name the line that stops it | each chapter has its own `solution/<folder>/apply.sh`; `setup/basket-data` |
| SQL from zero | live: runs the learner's `.sql` files read-only | Postgres 19 service |
| Git without fear | live: plain git on the learner's repos | `mount_workspace: ro`; setups build each repo (`setup_user: learner`) |
| Linux on call | live: scripts run in scratch copies, the check under a process name of its own (`labcheck`) | setups build each chapter folder |
| Express, a real API | live: `tests/check.js` loads the learner's app itself, against the lab's Postgres | reference apps of chapters 17 and 21 in `tests/ref17`, `tests/ref21` |
| The rate limiter | live: `tests/check.py` calls the running app and runs k6; it reads the files only to tell old running code from wrong code | Part 1 on `workspace:8001`, Parts 2 and 3 through the load balancer `lb:8080` |
| Agent from scratch, RAG, Forward Deployed Engineer | pytest files per chapter in `tests/<chapter>/` with a scripted fake OpenAI server (`tests/common/`) | the `CHAPTERS` table in `tests/run_checks.sh`; no network, no cost |

## Ideas the owner liked, not built

- "Run this example" on worked examples and "run your file" on task steps (the owner likes Run in terminal).
- "Python in practice" (with a story) and "Spring Boot in production" (a story and incident scenarios).
- Spring AI after opening day: query rewriting (`RetrievalAugmentationAdvisor` with a
  `CompressionQueryTransformer`) and a follow-up question in the golden set.

## The owner's goals

- Content world class yet calm and confidence-building; worth **100 dollars for 6 months** to a learner.
- LabBox is marketed as AI labs; the other tracks are additional.

## Flaky tests (pass on rerun)

`phase-d.spec.ts` under full load, `engagement.spec.ts` (drill), `javascript-pictures.spec.ts`,
`diagram-themes.spec.ts` (arrowhead check), `course.spec.ts` (the `/skills` to `/courses` redirect, 24 November), `home.spec.ts` (expired login), `lab.spec.ts` (java steps, lesson pictures) and `engagement.spec.ts` (24 November, under a full 4-worker run; both pass alone). A blank lab page with `net::ERR_NETWORK_CHANGED` is this laptop.

## Editing CHANGELOG.md safely

Add new entries at the top, under `# Changelog`. Never open a file for writing and reading in one
expression (Python's `open(f, "w").write(open(f).read())` empties the file first).

## Known gaps

- The VS Code explorer shows the lab name as a heading with `workspace` one level below (from the per-lab
  workspace file). Harmless; could be flattened later.
- Handwritten notes pages are stored as generated (1536 by 1024, about 1.7 MB each); they could be shrunk.


## Syllabus: Express and Postgres on call (29 November, waiting for the owner's OK)

### Course 1: Express, a real API (lab `express-api`, grown from 1 chapter)

Plain course (first framework), one running project: **Hivelog**, the hive records API of a beekeepers' cooperative
near Mahabaleshwar (apiaries, hives, inspections, honey harvests, keepers). Express 5.3.0 (current on npm), Node 22
(the lab's base image), Postgres 19 as a service from chapter 11, `node:test` + supertest for tests. Follows
expressjs.com (Getting started, Guide, API reference, Advanced topics). Before you start: JavaScript from zero,
chapters 9 (objects), 12 (modules and JSON), 13 (errors) and 15 (promises and async/await); SQL from zero chapters
2, 5 and 10 for Part 3. Image `labbox/express-api:v2` (Express, pg, zod, helmet, pino, supertest,
express-rate-limit baked in; v1 stays for the live site). Two tasks per chapter, run by hidden `node:test` checks.

| # | id | Title | The idea | Tasks | Docs |
|---|---|---|---|---|---|
| Part 1: Foundations |||||
| 1 | welcome | Hivelog, and the story of Express | what a web API is; Node 2009, Express 2010 (TJ Holowaychuk), the OpenJS Foundation, Express 5 in 2024 | first_run, hello_route | Getting started |
| 2 | how-the-web-works | How the web works | HTTP by hand with `node:http` and curl: methods, paths, status codes, headers, JSON | raw_server, status_codes | (HTTP background) |
| 3 | npm-and-packages | npm and package.json | packages, `package.json`, scripts, semver, the lockfile, why `node_modules` is not committed | npm_script, read_semver | Installing |
| 4 | 01-orders-api (kept) | Routes | `app.get/post`, route params, query strings, 404 for a missing hive | get_order, create_order (kept) | Basic routing, Routing |
| 5 | request-response | Request and response | `req.params/query/body/headers`, `res.status/json/set`, `express.json()` | read_query, set_status | API reference: req, res |
| Part 2: A REST API |||||
| 6 | middleware | Middleware | the chain, `next()`, order, a request logger and timer | log_middleware, middleware_order | Writing / Using middleware |
| 7 | routers | Routers and files | `express.Router`, one file per resource, ES modules | hives_router, mount_router | Routing (express.Router) |
| 8 | validation | Validating input | zod schemas, 400 with clear details, never trust the body | validate_hive, validate_query | (zod docs) |
| 9 | errors | Errors | error-handling middleware, async errors in Express 5, a 404 handler, one error shape | error_handler, not_found | Error handling, Moving to Express 5 |
| 10 | rest-design | Designing the API | resources, 201/204/404/409/422, pagination, filtering, idempotent PUT | paginate, conflict_409 | (REST practice) |
| Part 3: Data |||||
| 11 | postgres | Postgres from Node | `pg` Pool, parameterised queries, SQL injection shown and stopped | pool_query, no_injection | Database integration |
| 12 | data-layer | A data layer and transactions | a repository module, a harvest recorded in one transaction | repository, harvest_tx | (pg docs) |
| 13 | migrations | Migrations and seed data | numbered SQL migrations, a migrate script, seed data | first_migration, add_column | (practice) |
| 14 | static-files | Static files and downloads | `express.static`, a CSV export with the right headers | serve_static, csv_export | Serving static files |
| Part 4: Production |||||
| 15 | auth | Who is calling? | password hashing (`node:crypto` scrypt), signed tokens, auth middleware, 401 against 403 | login_token, require_role | Security best practices |
| 16 | security | Security headers, CORS and rate limits | helmet, CORS, express-rate-limit, `trust proxy` | helmet_cors, rate_limit | Security best practices, Behind proxies |
| 17 | testing | Testing the API | `node:test` + supertest without a port, test data | test_routes, test_errors | (node:test) |
| 18 | config-logging | Configuration and logging | env vars, pino, request ids | config_env, request_id | Debugging |
| 19 | performance | Performance | the event loop measured (a blocking hash freezes every request), compression, ETags | unblock_loop, etag | Performance best practices |
| 20 | deploy | Ready for production | health checks, graceful shutdown, NODE_ENV, running behind a proxy | health_check, graceful_shutdown | Health checks and graceful shutdown |
| 21 | capstone | Capstone: the season report | a new feature end to end: route, validation, SQL, auth, tests | season_report, report_tests | all |

### Course 2: Postgres on call (lab `postgres-transactions-and-locks`, grown; absorbs `postgres-indexing-incident`)

Advanced course, so a story: you join the on-call rota of **Gridpay**, the prepaid electricity recharge platform of a
power distribution company (meters, wallets, recharges, meter readings), and each chapter is a real incident or a
night's work. Postgres 19.0 (current on Docker Hub), measured on the lab's own limits. Follows the PostgreSQL manual
(Performance Tips, Indexes, Concurrency Control, Routine Maintenance, Backup and Restore, High Availability,
Monitoring, Partitioning, Row Security). Before you start: SQL from zero (all of it, at least chapters 1 to 12) and
Linux on call chapters 1 to 4. The three existing chapters keep their ids and task ids; the indexing lab's chapter
moves in, and its old card is retired (owner to confirm). Services: a primary, and a replica for chapter 18.

| # | id | Title | The idea | Tasks | Manual |
|---|---|---|---|---|---|
| Part 1: How Postgres works |||||
| 1 | on-call | Your first night on call | Gridpay's database, psql, pg_stat_activity; the story of Postgres | find_sessions, size_report | Monitoring |
| 2 | inside-a-table | Inside a table | pages, tuples, hidden columns (xmin, xmax, ctid), TOAST, real sizes | page_count, toast_size | Database Physical Storage |
| 3 | wal | Never lose a recharge | the write-ahead log, fsync, checkpoints, synchronous_commit measured | wal_bytes, commit_setting | Reliability and the WAL |
| 4 | configuration | Configuration that matters | shared_buffers, work_mem (a sort spilling to disk, measured), reload | work_mem_fix, setting_source | Server Configuration |
| Part 2: Fast queries |||||
| 5 | 01-slow-checkout (kept) | The slow recharge page | EXPLAIN ANALYZE, a B-tree index, measured before and after | add_index (kept), plan_read | Indexes, Using EXPLAIN |
| 6 | reading-plans | Reading plans | nested loop, hash and merge joins; estimates against reality; ANALYZE | fix_estimate, join_plan | Performance Tips |
| 7 | index-kinds | The right index | multicolumn, partial, expression, covering (INCLUDE), GIN on JSONB, BRIN on readings | partial_index, brin_readings | Indexes |
| 8 | top-queries | Finding the worst query | pg_stat_statements, the N+1 pattern, the money arithmetic | top_query, fix_n_plus_1 | pg_stat_statements |
| 9 | partitioning | A billion readings | partition readings by month, pruning, dropping a month in a millisecond | partition_readings, drop_old | Table Partitioning |
| Part 3: Concurrency |||||
| 10 | 01-all-or-nothing (kept) | Money that vanishes | transactions, CHECK, savepoints, a recharge as one unit | no_negative, atomic_transfer (kept) | Transactions |
| 11 | isolation | Two recharges at once | MVCC snapshots, the lost update shown, FOR UPDATE, isolation levels, serialization retries | lost_update, serializable_retry | Concurrency Control |
| 12 | 02-checkout-frozen (kept) | Recharges are frozen | locks, pg_locks, the blocking chain, idle in transaction, timeouts | kill_blocker, idle_timeout (kept) | Explicit Locking |
| 13 | deadlocks | The deadlock at month end | reproduce, read the log, fix by ordering | read_deadlock, ordered_updates | Deadlocks |
| 14 | vacuum | Vacuum and bloat | dead tuples, autovacuum, bloat measured, the long transaction that blocks cleanup, wraparound | find_bloat, vacuum_blocker | Routine Vacuuming |
| 15 | connections | Too many connections | connection cost measured, max_connections, pooling with PgBouncer | conn_limit, use_pooler | Connections, PgBouncer |
| Part 4: Keeping it alive |||||
| 16 | backups | Backups you have tested | pg_dump and pg_restore, timed, a restore drill | dump_restore, restore_check | Backup and Restore |
| 17 | pitr | The DELETE without a WHERE | base backup, WAL archive, recovery to the minute before | archive_on, recover_point | Continuous Archiving and PITR |
| 18 | replication | A replica for the reports | streaming replication, lag measured, read-only queries, failover explained | replica_query, lag_check | High Availability |
| 19 | security | Who may see what | roles, least privilege, row-level security per circle office, pg_hba | readonly_role, row_security | Roles, Row Security Policies |
| 20 | capstone | Capstone: the 2 a.m. incident | a combined incident: diagnose, fix, prevent, write the report | capstone_fix, capstone_prevent | all |

## Syllabus: the rate limiter course (3 December, approved by the owner's pick)

Lab `rate-limiter`, grown from 2 chapters to 10. A system design course, so a light story: you join **Pinpoint**, a
small company in Pune that sells a PIN code lookup API to delivery apps, banks and shops (data: ten real head post
office PIN codes with their city and state). Python 3.12, FastAPI, Redis 7.4 (`redis.asyncio`), nginx as the load
balancer, k6 for load tests (in the workspace too, so learners measure for themselves). Every chapter is checked live,
from outside, against the learner's running app: Part 1 at `workspace:8001` (one server), Parts 2 and 3 through the
load balancer `lb:8080` (two servers), plus Redis for keys and for pausing it (chapter 10). The Redis and nginx
services start at chapter 5 (`from_chapter`). Image `labbox/rate-limiter:v2` (adds k6; v1 stays for the live site).
No notes pages (owner). Before you start: FastAPI chapters 1 to 8 and 18, Redis in practice chapters 2, 3, 6 and 10.

| # | id | Title | The idea | Tasks |
|---|---|---|---|---|
| Part 1: One server |||||
| 1 | why-limits | Pinpoint, and why APIs need limits | a flood measured (a polite client's p95 with and without it), what a limit is (who, how many, per how long), 429; the history (Turner's leaky bucket 1986, RFC 6585 in 2012) | count_per_key, answer_429 |
| 2 | fixed-window | Fixed windows, and the burst at the edge | window = floor(now / size), any window size, the edge burst captured, Retry-After to the window's end, forgetting old windows | window_any_size, retry_after_exact |
| 3 | sliding-window | Sliding windows | the sliding log (exact, one timestamp per request), the sliding window counter (Cloudflare 2017: 0.003% wrong on 400 million requests), a second endpoint with its own limit | sliding_log, sliding_counter |
| 4 | token-bucket | Token buckets | capacity and refill rate, lazy refill (no timer), bursts allowed, average kept; requests that cost more (a bulk lookup); leaky bucket and GCRA | token_bucket, request_cost |
| Part 2: Many servers |||||
| 5 | 01-shared-limit (kept) | Two servers, one limit | state per process, a shared store, INCR + EXPIRE (Redis's own rate limiter pattern), the network hop measured | per_key_limit (kept), keys_expire |
| 6 | atomic-limits | Races, and one atomic step | read-then-write races captured across two servers, Lua scripts run atomically, a token bucket in Redis (Stripe 2017) | atomic_bucket, atomic_cost |
| 7 | 02-global-limit (kept) | A limit for everyone | a global bucket beside the per-key one in one script, plans (free and pro) | global_limit (kept), plan_limits |
| Part 3: In production |||||
| 8 | quotas-and-headers | Quotas, and telling clients | a daily quota that resets at midnight in India time, X-RateLimit-* headers (GitHub's), Retry-After, clients that back off with jitter (Brooker 2015) | daily_quota, ratelimit_headers |
| 9 | one-time-codes | Limits that save money | one-time codes by SMS, SMS pumping (the 2023 Twitter claim), limits per phone and per address, X-Forwarded-For from the load balancer | otp_per_phone, otp_per_ip |
| 10 | redis-down | When Redis stops answering | a paused Redis, timeouts, fail open for lookups and fail closed for SMS, what to watch in production | fail_open, fail_closed |
