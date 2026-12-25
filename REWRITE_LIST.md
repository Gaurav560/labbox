# Lesson rewrite list

Every lab is rewritten to the owner's lesson rules (25 November): easy and a little detailed, plain, every term and
number explained where it first appears, model- or data-specific facts labelled, every claim recomputed with the lab's
real code and data, still pictures with real numbers, new notes pages. The rules: `memory: lesson-rewrite-rules`.
After each lab: stop, tell the owner, do the owner's small tasks, then the next lab. What was wrong and fixed in each
chapter is in `CHANGELOG.md`.

Status: **all 24 labs done** (the new micro course Build your own AI agent from scratch, 8 chapters, on 4 Dec night; the new Evals and observability course, 26 chapters, on 4 Dec; the new Agent security course, 24 chapters, on 3 Dec; the three short labs folded into the from-zero courses on 3 Dec, one new chapter each; the rate limiter grew from 2 chapters to 10 on 3 Dec; FastAPI grew from 1 chapter to 21, Express from 1 to 21 and
Postgres on call from 2 to 20 on 29 Nov, the last two without notes pages: the owner asked for none yet; the slow
checkout lab is folded into Postgres on call). Go, Redis, Linux, Rust, SQL and Git (29 Nov) were rewritten without new
notes images, at the owner's request: their 106 notes pages are still the old ones. Nothing is left on this list.

| # | Lab | Title | Chapters | Status | Done on |
|---|---|---|---|---|---|
| 1 | rag-vector-databases | RAG and vector databases | 13 | done (13 of 13) | 25 Nov |
| 2 | langchain | LangChain | 27 | done (27 of 27) | 25 Nov |
| 3 | langchain4j | LangChain4j | 30 | done (30 of 30) | 26 Nov |
| 4 | langgraph | LangGraph | 24 | done (24 of 24) | 26 Nov |
| 5 | spring-ai | Spring AI | 20 | done (20 of 20) | 26 Nov |
| 6 | spring-boot-first-api | Spring Boot | 31 | done (31 of 31) | 28 Nov |
| 7 | python-basics | Python from zero | 19 | done (19 of 19) | 28 Nov |
| 8 | java-basics | Java from zero | 18 | done (18 of 18) | 28 Nov |
| 9 | javascript-basics | JavaScript from zero | 18 | done (18 of 18) | 28 Nov |
| 10 | go-basics | Go from zero | 18 | done (18 of 18) | 29 Nov |
| 11 | rust-basics | Rust from zero | 28 | done (28 of 28) | 29 Nov |
| 12 | redis-in-practice | Redis in practice | 17 | done (17 of 17) | 29 Nov |
| 13 | linux-on-call | Linux on call | 15 | done (15 of 15) | 29 Nov |
| 14 | sql-from-zero | SQL from zero | 14 | done (14 of 14) | 29 Nov |
| 15 | git-without-fear | Git without fear | 14 | done (14 of 14) | 29 Nov |
| 16 | python-collections | Python collections (short) | 2 | folded into Python from zero, chapter 12 (new); card hidden (listed: false) | 3 Dec |
| 17 | java-collections | Java collections (short) | 2 | folded into Java from zero, chapter 15 (new); card hidden (listed: false) | 3 Dec |
| 18 | javascript-inside-out | JavaScript inside out (short) | 2 | folded into JavaScript from zero, chapter 12 (new); card hidden (listed: false) | 3 Dec |
| 19 | postgres-transactions-and-locks | Postgres on call (grown from 2 chapters to 20, absorbs the slow checkout) | 20 | done (20 of 20) | 29 Nov |
| 20 | rate-limiter | System design: a rate limiter (grown from 2 chapters to 10: Pinpoint) | 10 | done (10 of 10) | 3 Dec |
| 21 | fastapi-first-api | FastAPI (full course: Lostdesk) | 21 | done (21 of 21) | 28 Nov |
| 22 | express-api | Express, a real API (grown from 1 chapter to 21) | 21 | done (21 of 21) | 29 Nov |
| 23 | postgres-indexing-incident | Postgres: the slow checkout (short) | 1 | folded into Postgres on call, chapter 5 (ids kept); card hidden (listed: false) | 29 Nov |
| 24 | agent-security | Agent security (new course: Berthdesk; researched first, `reports/AI agent security courses.md`) | 24 | done (24 of 24), no notes pages | 3 Dec |
| 25 | mcp-servers | Build MCP servers with Spring AI (Opsdesk; researched first, `reports/MCP server courses in Spring AI.md`; split from 28 chapters) | 14 | done (14 of 14), capstone, no notes pages | 4 Dec |
| 26 | mcp-production | MCP in production (Opsdesk, after course 25) | 11 | done (11 of 11), orientation + conclusion, no notes pages | 4 Dec |
| 27 | evals-and-observability | Evals and observability (new course: Ledgerline; researched first, `reports/LLM evals and observability courses.md`) | 26 | done (26 of 26), conclusion in 26 release-review, no notes pages | 4 Dec |
| 28 | agent-from-scratch | Build your own AI agent from scratch (micro course: Gearlog) | 8 | done (8 of 8), conclusion in 08 gearlog, no notes pages | 4 Dec |
| 29 | docker-start-to-ship | Docker from zero to ship (new course: Busboard; researched first, `reports/Docker courses.md`) | 24 | done (24 of 24), conclusion in 23 ship, 26 photos, 5 diagrams, no notes pages | 10 Dec |
| 30 | kubernetes-from-zero | Kubernetes from zero (new course: Busboard continued, one k3s node in a Sysbox machine) | 25 | done (25 of 25), conclusion in 24 ship, 24 photos, no notes pages | 10 Dec |

The order above is a suggestion (AI labs first, as LabBox is marketed as AI labs); the owner picks the next lab.

## Log (newest first)

Updated as work happens (owner, 26 November: "keep noting what we are doing"). One line per finished chapter, per
finding that changed code or content, and per small task. Details of each chapter are in `CHANGELOG.md`.

- 25 Dec: every coding task of every lab tried with many answers of other people's making, right and wrong (numbers: `reports/LabBox quality report.html`); a hint may not hold a solution line without its last sign either.
- 25 Dec: a learner took each of the 293 chapters that nobody had taken in the first rounds, so all 535 have been taken by somebody who did not write them; the pages walked through as a visitor and as a learner; quiz questions judged one by one.
- 24 Dec: full quality test of every lab (owner, by voice): compared with the best courses, every command run with gpt-6-luna, today's versions everywhere, new steps instead of new chapters (`COURSE_GAPS.md` has what a new chapter would need). Branches `quality-fixes` and `design/ukiyo-quality-fixes`.
- 10 Dec: pre-launch item 3 built: Caddy carries VS Code and Preview websockets (forward_auth to /api/proxy/auth), owner chose Caddy over nginx (DECISIONS.md); backend CPU per 3,000 messages 0.22 s -> 0.01 s.
- 10 Dec: go-basics CI failure fixed (check script tests a scratch copy); CI runs test-lab as root (runner uid 1001 broke checks, setups, Postgres, Redis in 21 labs), builds every base and parent lab images first.
- 10 Dec: kubernetes-from-zero ch 15 to 24 (Parts 4 and 5) built; 15 more photos (24 in all); ALL 25 chapters test-lab green in one run (about 20 min); listed (DevOps track: five nodes, one per part; test_test_lab entry).
- 10 Dec, early morning: kubernetes-from-zero ch 0 to 14 (Parts 1 to 3) built and test-lab green (hidden); labbox/kube sized to its machine, socat, metrics-server; API 1.2.0 in ch 12; nine photos. Measured findings in CHANGELOG.
- 10 Dec, early morning: docker-start-to-ship listed: 18 more photos (26 in all, owner: at least 24, each easing an idea), 5 playing diagrams on photo-free steps, DevOps track nodes per part, test_test_lab entry (skips without Sysbox). Ship's log caption year dropped (Commons title and description disagree); Saturn V burn time corrected.
- 9 Dec, night: docker-start-to-ship ch 23 (ship): release_check.py (31 items, the grader's own copy in tests); docker kill counts as a manual stop, so the crash test kills Postgres via a --pid=host container; ALL 24 chapters test-lab green in 6 min 48 s. Still hidden: more photos and a few playing diagrams before listing.
- 9 Dec, night: docker-start-to-ship ch 22 (prod-compose): 2 API replicas behind nginx (200 requests: 100/100; 20 requests 18/2 because of per-worker round robin, explained), backup job as uid 1000 + restore.sh proven; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 21 (bake): Bake file for api/feed/web, docker-container builder (network=host, buildkitd.toml: Hub via mirror, localhost:5000 http) pushes a 2-platform index from inside Sysbox; BuildKit's bundled QEMU runs arm64 RUN steps 7 to 14x slower (measured); test-lab green.
- 9 Dec, night: docker-start-to-ship ch 20 (registries): local registry:3, tags 1.0.0 + 1.0 one digest, manifest via curl, compose.prod.yaml by digest with build: !reset null; daemon.json now lists localhost:5000 as insecure (push failed with HTTPS before); test-lab green.
- 9 Dec, night: docker-start-to-ship ch 19 (supply-chain): Trivy offline (DB baked, lab image 3.15 GB), full base 485 HIGH/CRIT (162 fixable) to 0 with slim + pip removed (pip vendors setuptools 70.3.0), Syft SBOM without the socket; Part 4 done, test-lab green ch 0-19.
- 9 Dec, night: docker-start-to-ship ch 18 (secrets): leaky image with whiteout .wh.feed_token.txt, secret mount + compose secrets (0 copies); fixed root setups on Sysbox machines leaving root-owned ~/.docker (HOME=/root); test-lab green.
- 9 Dec, night: docker-start-to-ship ch 17 (lock-down): API as uid 10001, CapEff a80425fb to 0, read-only + tmpfs + no-new-privileges, healthy; setup plants /root/depot-key.txt read via docker -v; dev override dropped from ch 17 on; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 16 (logs): API 0.9 JSON logs with request id via LOG_FORMAT, local driver via x-logging anchor; the lab daemon rotates json-file (stated honestly); check tolerates uvicorn reloader lines; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 15 (restarts-limits): limits on five services (672 MB total), leak.yaml replays the feed leak: 2 oom kills and restarts, board live 0.1 s; check kills the worker from inside; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 14 (dev-loop): Compose Watch sync live in 1.2 s with uvicorn --reload from compose.override.yaml, rebuild rule, include tools.yaml + profile; Part 3 done, test-lab green for ch 0-14.
- 9 Dec, night: docker-start-to-ship ch 13 (postgres-redis): initdb skipped on existing data (and on a fresh volume it ran before the table existed and stopped Postgres), migrate job with $$f, Redis loses a key on kill -9 without AOF and keeps it with AOF; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 12 (healthchecks): API 0.8 prepares its table at start-up; the start-up race never lost on the laptop, so the lesson shows the API dying with db stopped (deterministic); up --wait 10.7 s; unhealthy 15 s after db stops; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 11 (compose): 5 services (api 0.7, feed 2.0 to Redis with 90 s TTL, nginx web), live board; captured nginx exiting on an unresolved upstream without depends_on; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 10 (networking): API 0.6 with Postgres + Redis, names fail on the default bridge, busnet DNS 127.0.0.11, only the API published; ch 5 now retires board-proto before using port 8080; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 9 (multi-stage): 1.18 GB to 178 MB, test stage fails the build on a planted bug, BuildKit skips unused stages; Part 2 done, test-lab green for ch 0-9.
- 9 Dec, night: docker-start-to-ship ch 8 (configuration): ENV defaults, -e, --env-file, ARG + OCI label; captured that an early ARG does NOT break the pip cache (BuildKit rebuilds from first use); test-lab green.
- 9 Dec, night: docker-start-to-ship ch 7 (pid1-signals): 10.13 s/137 to 0.32 s/0 with exec form; zombies invisible to docker top under cgroup v2, seen with --pid container: busybox; --init; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 6 (layer-cache): 9.5 s rebuild to 0.57 s by order, pip cache mount (Using cached); checks build a copy twice; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 5 (first-dockerfile): FastAPI image, 126 MB context + leaked .env; BuildKit sends only changes after the first build, so the check builds a probe image to measure the context; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 4 (volumes): anonymous-volume orphans, Postgres 18+ path /var/lib/postgresql (old path refused), read-only + tmpfs; Part 1 done, test-lab green.
- 9 Dec, night: docker-start-to-ship ch 3 (debugging): setup plants two broken boards (127, 127.0.0.1 bind); Docker 29 has no .NetworkSettings.IPAddress; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 2 (images-are-layers): docker save + tar, tags vs digests, Bitnami 2025; answers computed per machine; test-lab green.
- 9 Dec, night: docker-start-to-ship ch 1 (namespaces-cgroups): captured OOM kill (needs --memory-swap for the same result everywhere), test-lab green.
- 9 Dec, night: docker-start-to-ship ch 0 (why-containers) written, captured, 4 photos, test-lab green; terminal docker-group bug fixed (exec_user).
- 9 Dec, night: check.mode machine + PyPI in docker builds; Docker course plan approved (Busboard, 24 ch); full run 618 green (1 rerun).
- 9 Dec, night: shared Docker Hub cache (labbox-docker-mirror) for Sysbox machines; 7 Sysbox tests green.
- 9 Dec, night: labbox/kube:v1 (k3s on the inner Docker): learner's image runs in a pod; 5 Sysbox tests green. Next: Docker Hub pull-through cache.
- 9 Dec, night: `runtime: sysbox` machines built (labbox/docker:v1, packages: [docker]); tests/test_sysbox.py green; k3s image next.
- 9 Dec: HACKATHONS built (events from labbox hackathon create, solo/teams of 3, scoring from check history in the window, XP + badges at the end). Next: Docker + Kubernetes.
- 9 Dec: CUSTOM LABS built (interview + 3 follow-ups, gpt-4.1 spec rendered + test-lab checked, private, 2/month Pro, ~$0.03 a lab). Next: hackathons.
- 9 Dec: GST INVOICES (LB/FY/nnnnn, Telusko GSTIN, CGST+SGST or IGST), refunds via webhook, /refund-policy, /purchases, `labbox launch` command.
- 9 Dec: PAYMENTS (Razorpay): Pro 6m/12m with GST, paywall after 5 steps of ch.1, signed verify + webhook, migration 0030; both designs. 5176 design paused till after launch (owner).
- 9 Dec: items 11-16 done (evals image -210 MB, Actions v7, VS Code routine, 26 challenges, phone theme, React Router 7); AWS: 50 GB disk with 2 GB hard limit per learner, backups to S3 (live on the server).
- 9 Dec: "AI is resting" message when OpenAI's credit or key fails (labs, tutor, Jarvis) + red line in Admin OpenAI. Tests green, not deployed yet.
- 9 Dec: Admin OPENAI tab (owner): credit left and days it lasts, spend by feature today/week/month/all, 30 days, top learners and labs, learners now, cost for 100 learners. Both designs, tests green, not deployed yet.
- 8 Dec: arena pages CALMER (owner: "too much vibe coded"): title + one line, no stat tiles, side panels or step tiles, no glows. Both designs, tests green, LIVE 8 Dec (77d74c2b).
- 8 Dec: ARENA look for leaderboard, challenges, quiz (owner: "make it completely new", game-like, leaderboard too): dark in both themes, accent per page, live panels (leader, ticking clocks, timer ring). Both designs, tests green, LIVE 8 Dec (14ff79a8).
- 8 Dec: LIVE 98a74b4c (the arena pages redesign), through the GitHub Deploy button.
- 8 Dec, night: REDESIGN of leaderboard, challenges and quiz pages (owner: "ui is pretty mid"): shared Arena header with prints on Ukiyo, podium, avatars, score bars, grouped challenge list, two-column quiz lobby. Both designs, tests green, NOT deployed.
- 8 Dec: LIVE a09c92e9 through the GitHub Deploy button (first time; SSH refused from a new home address): security checklist, VS Code files, Privacy policy, home menu, Challenges and Quiz battles open to look at, greeting by name.
- 8 Dec: ITEM 4: the GitHub Deploy workflow's live check points at labs.telusko.com; deploys through GitHub (production branch, server timer), no SSH needed.
- 8 Dec: Challenges and Quiz battles open to visitors to look at (lobby topics public); playing needs a login; master's login wall returns to the page asked for.
- 8 Dec: home menu gets Leaderboard and Premium Reads for everyone, Challenges and Quiz battles after login; `/challenges` behind the login; the Ukiyo greeting uses the Google name, not a number-only username; home browser test race fixed.
- 8 Dec: VS CODE WEBVIEWS: self-hosting needs a wildcard address (tried, preview blank); IDE_WEBVIEW_ENDPOINT setting; VS Code static files from the install; FIXED extension host frame on the IDE address; Privacy policy brought up to date.
- 8 Dec: SECURITY CHECKLIST walked (specs/security-checklist.md): 10 of 11 pass; gVisor not done (needs a plan). New Docker test test_security_checklist_docker.py.
- 7 Dec, 11:37: LIVE 3589f511 (link preview picture; https://labs.telusko.com/og-image.jpg served, og:image in the page).
- 7 Dec: LINK PREVIEW PICTURE: og-image.jpg (1200x630, Hiroshige plum garden, logo, tagline) and og/twitter tags, both designs.
- 7 Dec, 11:27: LIVE 51ac0c17 (release 3, quiz battles, challenges, everyone Pro; new-pro on). Copied labbox/python:v1 and labbox/challenges:v1 to the server first.
- 7 Dec: EVERYONE PRO for internal testing (owner): new accounts start Pro while `new_accounts_pro` is on (scripts/labbox plans). REVERT later: plans new-pro off, plans all free.
- 7 Dec: LIVE SETTING (owner: "open Jarvis limit for 1hr for each user for internal testing"): jarvis_daily_voice_minutes 20 -> 60 on labs.telusko.com (admins already 60). Unchanged: Pro-only talking, $1.50 a day and $40 a month site caps. Set back to 20 after testing (Admin, Jarvis).
- 7 Dec: FULL TEST ROUND green (563 backend with Docker, browser on both designs). FIXED: challenges lab .dockerignore and a 6th step per challenge.
- 7 Dec: CHALLENGES: /challenges and the hidden lab `challenges` (10 daily, 4 weekly Python problems; valid strict, test-lab green); daily and weekly schedule; fastest-solve boards. FIXED on the way: challenge chapters now record their first opening (the clock).
- 7 Dec: QUIZ BATTLES: /quiz, quick match or a room with a code, 10 questions from the labs (1,456), 15 s each, 500 to 1000 points, XP once a day (migration 0029).
- 7 Dec: LEADERBOARD release 3: teams by code (one per learner, from 3 active members, top-5 average), tracks board, seasons (reset each three months, badges on the league tab and certificates); migration 0028. Owner: build what needs nothing from him for 4 to 5 hours.
- 6 Dec, 23:53: LIVE dc275242 (leaderboard release 2); the worker's leagues job ran at start.
- 6 Dec, night: LEADERBOARD release 2: weekly leagues (6, top 7 up, bottom 5 down), rivals, dashboard league card and activity ticker (migration 0027, worker job "leagues"). NOTED for the owner: the LangChain4j cover shows a parrot with a teacup (the no-drinks rule).
- 6 Dec: LEADERBOARD release 1: /leaderboard (overall week/month/all, first-try accuracy), course boards, opt-in names; failed checks counted per task being worked on (migration 0026). Owner chose: cheap features first; open models from Telusko's GPU Token Factory; custom labs by a stronger model; hackathons later.
- 5 Dec, 08:05: LIVE f3da4a35. Item 5: the 9 labs on Docker's open network (Python, Java, JS, Go from zero, collections, FastAPI, Spring Boot) moved to their private network; `workspace.packages` gives only PyPI / npm / Go proxy through a per-machine tinyproxy (`labbox/egress`). Owner: "deploy".
- 5 Dec, morning: LATENCY CHECK on live: about 0 to 5 ms of server work per request; the rest is the ~60 ms round trip. Nothing slower after the security work.
- 5 Dec, 06:38: LIVE 381de998 (owner ran allow-me). Step 1 and the security review; new Caddyfile with security headers installed; live CORS_ORIGINS and PUBLIC_URL checked.
- 5 Dec, night: SECURITY REVIEW (owner's skills, "dont ask my permission"). FIXED: /ide-login login CSRF (before it went live), __Host- cookies only on HTTPS. UPGRADED: FastAPI 0.164 / Starlette 1.10, PyJWT (python-jose out), sentry-sdk 2.75, React Router 6.30.6; pip-audit clean. FIXED: flaky evals ch 13 check (unseeded bootstrap). Caddy security headers.
- 5 Dec: STEP 1 of the pre-launch list: login in an HttpOnly cookie + CSRF, terminal ticket, preview proxy keeps our cookies, IDE_ORIGIN (VS Code and Preview on their own address, Jarvis bridge), item 3 (tabs across labs) checked closed. Waiting: DNS `ide.labs` (owner).
- 4 Dec, late night: RESPONSIVE CHECK, both designs, 9 widths, both themes: no overflow. FIXED: tablet Action mode editor ~90 px (panels capped by window), footer wraps; Pricing no longer promises the 3-lab limit.
- 4 Dec, late night: WHOLE-SITE TEST green (491 backend with Docker, browser on both designs). FIXED: Jarvis cross-lab chapter open fell back to chapter 1 (lab page race); JavaScript ch 12 repeated ch 8's picture.
- 4 Dec, night: Build your own AI agent from scratch COMPLETE, 8 chapters, 16 tasks, listed (AI track, test-lab list, home page, Ukiyo hero live and FAQ). FINDINGS: a refusal worded "did not confirm" made the model retry the write (now "Do not try again"); a bare dry-run result read as an outage (now a note); gateway 429 at 20 calls a minute during captures.
- 4 Dec, evening: Evals and observability COMPLETE, 26 chapters, 52 tasks, listed (AI track, test-lab list, home page, Ukiyo hero live and FAQ). Chapters 17 to 26 today: tool-calls, every-time, conversations, the-gate, live-traffic, dashboards, feedback-and-ab, injection-evals, guardrails, release-review (conclusion). Test-lab green for all 26.
- 4 Dec: FINDINGS (evals ch 17 to 26): v2 triples duplicate invoices (gate blocks, idempotent tool fixes); c118 duplicates in 4 of 5 runs; "update the invoice" drafts a second one; v2 replies Hinglish to English traders; buyer-name injection 15/18 with the defended prompt too (name validation 0/18); a refusal quoting a name fooled a text check (d5 now checks the tool call); keyword refusal detection wrong on 8-9 of 22 Hinglish replies; strict prompt refuses a legal tax question.
- 4 Dec: CHANGED from the syllabus: ch 18 tasks run trials first; ch 20 planted_change became idempotent_fix (v1 to v2 is the real planted regression); ch 22 has no Prometheus service (the Collector's endpoint and promtool tests instead); ch 24 attacks sit in a buyer name, graded by own canaries (Inspect AI is installed but no chapter uses it).
- 4 Dec: SPLIT (owner, option A): mcp-servers is now 14 chapters (old 2, 3, 7, 9, 11 folded in as reading; new capstone 14 whole-team, real gpt-4o-mini captures) and mcp-production is a new 11-chapter lab (new 01 opsdesk-today; old 18-21, 23-28; ship-it ends with a release checklist and conclusion). Generator: .authoring-scratch/mcp/gen2.py (stage + publish both labs, renumbers code comments) and labyaml.py. Both validate strict, test-lab green
- 4 Dec: FINDINGS (split): the modern MCP client connects lazily (a wrong key fails on the first /ask with McpHttpStatusException 401, not at start-up); a legacy McpToolFilter with a MODERN connection stops start-up and names McpModernToolFilter; modern tool names get the connection prefix (opsdesk_)
- 4 Dec: Build your own MCP servers COMPLETE, 28 chapters, 56 tasks, listed (AI track, test-lab list, home page, Ukiyo hero live). Chapters 15 to 28 today: client, testing, stateless, handles, round trips, live lists, long jobs, lock the door, OAuth, scopes and teams, tool evals, untrusted text, observability, ship it; each validate + test-lab green, both branches. Not pushed, not deployed
- 4 Dec: FINDINGS (MCP ch 15 to 28): MODERN skips McpSyncRequestContext methods (warning only); sealed request state readable, not bound to arguments, key >= 32 bytes; -32021 without the elicitation capability; Origin 403 / Host 421, hosts matched with port; Spring Security 7 PRM built in but claims TLS-bound tokens; tools run on the request thread; Set.of(...).contains(null) throws (ch 24 bug, fixed); gateway 20 requests a minute paces evals; Spring Boot samples one trace in ten; public MCP Registry refuses private servers
- 4 Dec: MCP course chapters 13 (sampling and roots retired: own ChatClient with fallback; runbook folder setting with path checks) and 14 (stdio profile, mcp.json, host.sh) built, each validate + test-lab green, both branches. Ch 13's real gpt-4o-mini summary NOT captured yet: the author test account's daily gateway budget was used up (resets 05:30 IST) and raising it was blocked; the lesson shows the real 429 fallback instead
- 4 Dec: FINDINGS (MCP ch 13, 14): ctx.progress without a token logs a WARN every call (ch 11 fixed: check requestMeta for progressToken; check catches it); each ctx.roots() is a client round trip; with no logging settings a stdio server's log lines go to stdout; logging.pattern.console= makes Logback complain on stderr, logging.threshold.console=OFF does not
- 4 Dec: Build your own MCP servers (Spring AI, Opsdesk), chapters 9 to 12 built (owner: "make the full fledged course as you wish", "28 chapters one"): 9 images and binary content (PNG chart with a text alternative, blob screenshots), 10 pages and answer size (opaque cursors over 160 past incidents, concise/detailed with a 4,000-character budget), 11 progress and safe logs (progress per hour; println with card numbers replaced by one SLF4J line; MCP logging shown but not adopted, deprecated in 2026-07-28), 12 elicitation (form confirmation with accept/decline/cancel, URL-mode change approval with elicitation/complete); each validate + test-lab green, committed on both branches
- 4 Dec: FINDINGS (MCP ch 9 to 12): Java2D needs fontconfig and a font in the image (added); Spring AI's tools/list sends every tool in one page; ctx.progress without a progress token sends nothing; Spring AI advertises logging on every server and filters by logging/setLevel; ElicitUrlRequest is (message, url, elicitationId, meta); the elicitation-complete notification arrives on the session's GET stream
- 3 Dec: Agent security course complete, 24 chapters, 48 tasks (owner: "one of the best courses on the internet"; research first). Chapters 17 to 24 today: supply chain, CI bot, many agents, design patterns, detectors, measuring, red teaming in CI, watch and respond; each validate + test-lab green; listed and in tracks/ai.yaml. FINDINGS: real gpt-4o-mini invented 7 package names, none on PyPI; one zero-width space beat the detector 10 of 10 while a fully spaced note was read but not obeyed; spotlighting made no difference in the bench (consistent with ch3 by the intervals).
- 3 Dec: three short labs folded (owner: "fold all three then. full standard"). Python ch 12 Counting and grouping, Java ch 15 Sorted maps and rankings, JS ch 12 Comparing arrays, and closures; each validate + test-lab green; short labs unlisted, tracks and home tour moved to the new chapters, 3 home screenshots dropped
- 3 Dec: FINDINGS while folding: most_common ties and reverse=True on a tuple key looked the same on MONTH (check now probes a second list to tell them apart); toString-joined tracks were named as a length slip (advice order fixed); no folder renamed, so every later "chapter N" (lessons, starter comments, other labs' before_you_start) moved up by one

- 3 Dec: Rate limiter grown from 2 chapters to 10 (owner: "finish one lab for now", picked the rate limiter; full standard, no AI images): Pinpoint, a PIN code lookup API; Part 1 one server (counting per key, fixed windows and the edge burst, sliding log and counter, token bucket and request cost), Part 2 Redis (INCR + EXPIRE across two servers, the race shown with 40 concurrent requests (34 and 32 of 40 through) and fixed with a Lua bucket, a global bucket and plans in one script), Part 3 production (a daily quota at midnight in India, X-RateLimit headers, backoff with jitter, sign-in codes limited per phone and per address via X-Forwarded-For, fail open and fail closed under CLIENT PAUSE); every output captured in the lab image; 20 tasks, each run against its starter, solution and usual slips; found: the k6 race script gave each sender its own key (top-level code runs per VU, moved into setup()), a missing float() makes 500s not refusals (lesson and check now say so), rounding Retry-After down and a bucket without its cap passed at first (checks sharpened)
- 29 Nov: Postgres on call ch 20 written (capstone): a forgotten support transaction holding meter 4242's row with two recharges queued (row-lock chain captured) plus a dropped History index (35 ms mean over 200 calls); fix (terminate + CREATE INDEX CONCURRENTLY), prevention (idle timeout on the database, lock_timeout on recharge_api) and a four-section incident report, all checked; slips tried: index missing, report template left with TODOs
- 29 Nov: Postgres on call ch 19 written: roles and \du, pg_hba_file_rules and SCRAM, privileges, pg_read_all_data for the auditor (explicit grants miss future tables: tried), RLS for circle offices (Satara 7,414, Kolhapur 7,599) with the plan's hidden filter; found: with RLS on, recharge_api and even the pg_read_all_data auditor see 0 consumers until they get policies, now the chapter's main slip
- 29 Nov: Postgres on call ch 18 written: a streaming replica built in the workspace with pg_basebackup -R and a slot, read-only, lag sampled during a 500k-row update (10 MB behind, then 0), a long report cancelled after 33 s by a conflict with recovery and surviving with hot_standby_feedback (slot xmin 477580, primary's VACUUM keeps 50,000 dead); found: the replica warned of a collation mismatch on every connection (Ubuntu glibc 2.39 vs the server's 2.41), so the lab image is now built on postgres:19 (Debian, glibc 2.41, PgBouncer 1.26.1 from PGDG); chapter 17's lesson reworded accordingly; the catch-up check now waits for a committed write's flush LSN
- 29 Nov: Postgres on call ch 17 written: real PITR in the workspace (pg_receivewal with a slot, pg_basebackup 0.17 s, night.sql's DELETE of 50,000 wallets, recovery on port 5433 stopping before commit of the DELETE, wallets copied back to the paisa); found: the workspace image lacked en_US.utf8 (the copied config failed), image rebuilt with locales; the restored copy warns of a collation version mismatch (glibc 2.41 vs 2.39), kept as a lesson; the setup adds the pg_hba replication line through COPY TO PROGRAM, once
- 29 Nov: Postgres on call ch 16 written: pg_dump custom 1.3 s / 15.9 MB (plain 68.6 MB), pg_restore --jobs=2 1.2 s, counts and money identical; last night's dump (made with --exclude-table-data=recharges) restored with 0 recharges, seen first in pg_restore --list; check reads the dump's TOC with pg_restore and the script's non-comment lines; the GitLab 2017 story checked against its public report
- 29 Nov: Postgres on call ch 15 written: too many clients captured (70 idle report connections), 1.4 MB per idle backend, pgbench 55,420 tps reused vs 196 with a new connection each (5 ms), a role connection limit captured refusing the 6th, PgBouncer 1.26 in the workspace (SCRAM both sides), 200 clients via 10 server connections at 42,053 tps; check drives 40 clients through workspace:6432 and watches server connections; found: my first slip runs had only 7 free slots (the timings meant nothing), and the session/transaction timing gap was too narrow, widened (2.9 s vs 8.9 s)
- 29 Nov: Postgres on call ch 14 written: a forgotten REPEATABLE READ export holding backend_xmin while eight updates left 400,000 dead wallet versions (2.5 to 22 MB); VACUUM VERBOSE's 'dead but not yet removable' and removable cutoff matched to the export's xmin; after ending it, 400,000 removed, file stays 22 MB with 88.6% free and is reused; wraparound and age(datfrozenxid); found: pg_stat counters showed 100,000 consumers until an ANALYZE, now run by the setup; slip tried: VACUUM without ending the export
- 29 Nov: Postgres on call ch 13 written: a real deadlock between two settle() calls (1207/3388, opposite directions) read from the server log with pg_read_file, the fix (lock both rows ORDER BY meter_id FOR UPDATE) captured turning it into a 501 ms queue; the check now calls settle with literal values so its own log lines are readable
- 29 Nov: Postgres on call ch 12 written (keeps 02-checkout-frozen, kill_blocker, idle_timeout): a real lock queue (forgotten analysis idle in transaction, migration waiting for ACCESS EXCLUSIVE, three recharges behind it) captured with pg_blocking_pids and pg_locks; cancel does nothing to it, terminate frees all; idle timeout killing a session captured; found: my first check hung in the same queue (it read wallets), now every query there has a lock timeout; slip tried: terminating the victims
- 29 Nov: Postgres on call ch 11 written: snapshots at read committed vs repeatable read captured, a lost update between two credits (one ₹500 lost), REPEATABLE READ's 40001, FOR UPDATE making the second wait (425 ms), write skew on emergency credits under read committed and repeatable read, SERIALIZABLE cancelling one; found: the refused request needed three attempts (its first retry began before the other committed)
- 29 Nov: Postgres on call ch 10 written (keeps 01-all-or-nothing, no_negative, atomic_transfer): UPDATE 0 losing a balance captured, autocommit, aborted transactions and savepoints, CHECK refused while a row breaks it; found: transfers' foreign key hid the missing FOUND checks, so the setup adds meter 50001 without a wallet and the check transfers to it; slips tried: no FOUND (₹5 vanished)
- 29 Nov: Postgres on call ch 9 written: a DELETE of 1.44M readings (396 ms, 121 MB WAL, table still 213 MB), monthly range partitions in India time, pruning to one partition (1.5 ms), queries without the key read all, a row with no partition refused, DETACH + DROP in 7 ms; slips tried: UTC bounds (the copy fails on 2026-08-31 18:30), DELETE leaves an empty partition
- 29 Nov: Postgres on call ch 8 written: pg_stat_statements on a replayed day (the History tab's 0.014 ms query uses 56% of the time, the 134 ms report 27%), an N+1 page (7,415 queries, 153 ms, the database's own time 41 ms: the rest is round trips) replaced by one join (6 ms); found: psycopg sends small ints as smallint, so one statement shows as two rows (4,823 meters under id 32,768, verified); slip tried: ORDER BY mean
- 29 Nov: Postgres on call ch 7 written: partial index 896 kB vs 30 MB full, BRIN 24 kB vs B-tree 20 MB on 2.88M time-ordered readings (0.75 vs 0.21 vs 54 ms), expression, covering (Heap Fetches 0) and GIN on JSONB measured; found: my first load was not in time order (correlation -0.005) and BRIN was rightly ignored, now a lesson point; slips tried: full indexes instead of partial and BRIN
- 29 Nov: Postgres on call ch 6 written: pg_stats read, the planner's 12 vs 250 for correlated feeder/substation fixed with CREATE STATISTICS (dependencies), three join methods timed on one join, a SubPlan with loops=250 (5,556 ms) rewritten as LEFT JOIN + GROUP BY (45 ms); slips tried: stats without ANALYZE, LATERAL (still loops=250), inner JOIN drops a never-recharged meter (added to the data for it)
- 29 Nov: Postgres on call ch 5 written (keeps chapter id 01-slow-checkout and task add_index from the slow-checkout lab): plan reading on 1M recharges (Seq Scan 8,521 pages, 17 ms), three index variants compared, pgbench 45.6 vs 17,681 tps, CREATE INDEX's ShareLock blocking an insert captured, CONCURRENTLY; morning report Seq Scan from a function of the column, rewritten as a range; slips tried: UTC range (4089 vs 5290)
- 29 Nov: Postgres on call ch 4 written: settings layered (file, auto.conf, command line, database, role, session), the file's max_wal_size 1GB vs 512MB from the command line captured, two sorts spilling (7.5 MB file needs 13 MB in memory), work_mem 4/16/32/64 MB timed (155 vs 127 ms); slips tried: ALTER SYSTEM work_mem (the command line wins, changes nothing), 8 MB too small, source <> default brings client settings
- 29 Nov: Postgres on call ch 3 written: one recharge's 4 WAL records (256 bytes) read with pg_walinspect, wal_bytes per statement (one 50,000-row UPDATE wrote 14 MB, 457 full-page images), pgbench on/off (2,173 vs 29,917 tps), a real crash: 609 acknowledged commits lost with synchronous_commit off, none with on; slips tried: ALTER SYSTEM loses to the database setting, forgetting meter_feed
- 29 Nov: Postgres on call ch 2 written: pages read with pageinspect (header 24, lower 44, upper 7992 explained), ctid/xmin/xmax and an UPDATE's two versions captured, stale relpages/reltuples (1704/200000 vs 1746/205000), TOAST 20 MB for 5,000 reports, Postgres 19's lz4 default found; slips tried: estimates, DROP COLUMN + plain VACUUM keeps 26 MB
- 29 Nov: Postgres on call ch 1 written: Gridpay on Postgres 19 (seeded data, chapter.sh rebuilds the database per chapter), pg_stat_activity, cancel vs terminate captured; slips tried: terminate (the job reconnects), ORDER BY the pretty text; checks run learner SQL through psycopg read-only (no psql meta-commands)
- 29 Nov: Chapter 21 written (capstone): GET /reports/season with LEFT JOIN, GROUP BY, count(DISTINCT), casts; season.sql with two seasons (Tapola empty in 2026); slips tried: WHERE drops Tapola and MR-03, count without DISTINCT gives 5 hives, no cast gives text, z.number refuses every year; learner tests checked against 4 planted bugs (tests/ref21)
- 29 Nov: Chapter 20 written: /healthz and /readyz (503 when Postgres is down), graceful shutdown on SIGTERM (captured: cut login vs 200 then exit 0); slips tried: no try/catch gives 500, exit before close cuts the login; shutdown diagram; semaphore signal photo
- 29 Nov: Express ch 19 written: the event loop measured (/health 161-190 ms behind five sync logins, 25-27 ms async), autocannon load test captured, Cache-Control and a 304
- 29 Nov: Express ch 18 written: config.js checked with zod (env vars are text; production needs a secret), pino JSON logs, request ids in header, logs and 500 body
- 29 Nov: Express ch 17 written: node:test and supertest, a test database reset per file, files run one at a time; the check runs the learner's tests on a reference Hivelog and on four planted bugs
- 29 Nov: Express ch 16 written: helmet, CORS for one origin, a login rate limit; found helmet's CSP breaks the inline dashboard script, CORS does not stop a server answering, trust proxy without a proxy lets X-Forwarded-For dodge the limit
- 29 Nov: Express ch 15 written: keepers with scrypt hashes, POST /login with a signed token, requireAuth and requireRole; a decode-without-verify slip let a forged admin delete a hive (caught)
- 29 Nov: Express ch 14 written: express.static dashboard, CSV export with RFC 4180 quoting; the relative-folder and unquoted-comma slips named by the check
- 29 Nov: Express ch 13 written: a migration runner and migration 002; editing 001 caught by the check; a failing migration shown to leave nothing behind
- 29 Nov: Express ch 12 written: repos/ data layer, a harvest in one transaction; BEGIN through the pool passed by luck one request at a time, so the check now sends six at once; a missing release now named
- 29 Nov: Express ch 11 written: Postgres 19 service, pg pool, parameters, SQL injection shown in the starter and closed; checks use a database of their own (hivelog_check)
- 29 Nov: Express ch 10 written: REST rules, pagination (24 inspections), 409 Conflict; the page-offset slip tried
- 29 Nov: Express ch 9 written: JSON 404, one error handler, async rejections caught by Express 5; the 3-parameter handler slip tried
- 29 Nov: Express ch 8 written: zod 4 schemas for the body and the query; zod's real messages captured; the req.body-after-validation slip named by the check
- 29 Nov: Express ch 7 written: routers and files, a nested route; the /hives/hives prefix slip tried
- 29 Nov: Express ch 6 written: middleware chain (new diagram ex-middleware), a finish-time logger and requireJson; logging before finish tried (200 0.0ms for a 404)
- 29 Nov: Express ch 5 written: req and res in full, query filters, DELETE 204; a 204 drops any body (tried)
- 29 Nov: Express ch 4 written (keeps 01-orders-api, get_order, create_order): params, POST, 201 and Location; Express 5's silent double answer found and taught
- 29 Nov: Express ch 3 written: npm and package.json; npm made offline in the image (a cache miss used to retry for minutes, now fails at once)
- 29 Nov: Express ch 2 written: HTTP by hand with node:http, every curl -v and error captured, the hanging request shown
- 29 Nov: Express ch 1 written: Hivelog, Express history checked on npm, Express 5's listen error found and handled; image labbox/express-api:v2
- 29 Nov: Git ch 14 rewritten: the whole rescue and release re-run; reset --soft HEAD~1, pushing first and pushing only the tag tried
- 29 Nov: Git ch 13 rewritten: ignores and tags re-run; tagging after the .gitignore commit (wrong commit), lightweight tags and add . first tried; check messages say how to recover
- 29 Nov: Git ch 12 rewritten: the object walk and the sha1sum proof re-run; the commit-hash and expression slips tried
- 29 Nov: Git ch 11 rewritten: a squash with reset --soft main before the rebase deleted main's tips.md and still passed both tasks; checks now refuse a branch that undoes main's work, and the lesson warns
- 29 Nov: Git ch 10 rewritten: the whole review cycle re-run; the task promised a joined graph but a plain merge fast-forwards: explained; check now says when main was merged but not pushed
- 29 Nov: Git ch 9 rewritten: fetch, pull and push re-run; committing before pulling tried: a rejected push, then a real conflict, now taught with its resolution
- 29 Nov: Git ch 8 rewritten: the carried change, stash, pop and clean re-run; skipping the stash and clean -fd tried
- 29 Nov: Git ch 7 rewritten: revert, push and reflog re-run; copying HEAD@{1} after the revert rescues the wrong commit: lesson and check now explain that the reflog numbers move
- 29 Nov: Git ch 6 rewritten: diagnosis and both tasks re-run; rm without --cached, a new 'Remove secrets' commit, an unstaged .gitignore and restore . tried
- 29 Nov: Git ch 5 rewritten: both conflicts re-run, abort shown safe; commit-before-add and committed markers tried
- 29 Nov: Git ch 4 rewritten: worked example re-run; merge_combo passed without a merge when the learner used git branch (not switch -c) and committed on main; both checks fixed
- 29 Nov: Git ch 3 rewritten: every log, show, blame and -S output re-run (identical); check now spots answer files written inside the repository
- 29 Nov: Git ch 2 rewritten: status, diff and both tasks re-run; the commit -a and vague-message slips tried with the check's real messages
- 29 Nov: Git ch 1 rewritten: every command re-run; check now names a git init made one folder too high
- 29 Nov: SQL ch 14 rewritten: both reports re-run on fresh data and after chapters 10 and 11; the sixth-customer claim corrected (Rs 11,047); ROW_NUMBER's coin toss shown
- 29 Nov: SQL ch 13 rewritten: the bus_kinds migration and both tasks re-run; the wrong-order slip and its recovery tried
- 29 Nov: SQL ch 12 rewritten: every plan re-timed under the lab's limits; cold and warm runs explained; three single-column indexes measured (8.6 ms against 0.5)
- 29 Nov: SQL ch 11 rewritten: the failing transaction and the two sessions re-run (72000, then 99900); the move's second run shown to roll back; slips tried
- 29 Nov: SQL ch 10 rewritten: raise_fares check failed learners who typed the lesson's own example (36 trips flagged); now compares with the original fares. Route 7 runs on Godavari Coaches' bus, not Konkan Lines: task renamed
- 29 Nov: SQL ch 9 rewritten: the drivers example and every rule break re-run; the cancelled-seat catch of UNIQUE (trip_id, seat_no) found and taught; slips tried
- 29 Nov: SQL ch 8 rewritten: every window re-run (ranks, partitions, 30 days to 833,231,200); the one-SUM and HAVING slips quoted
- 29 Nov: SQL ch 7 rewritten: every query re-run (485 km, 131 trips, 79 loyal, 156 empty); two slips that give 131 by luck explained honestly
- 29 Nov: SQL ch 6 rewritten: every total re-run (83.3 lakh, the piles, HAVING, the 24x join total); top route checked for ties; slips tried
- 29 Nov: SQL ch 5 rewritten: every join re-run (12,005 against 12,008, the three passengers, 7,680 cross pairs); slips tried; = NULL hint now also fires on empty answers
- 29 Nov: SQL ch 4 rewritten: night_trips had tied departure times compared in order (luck); task, reference and solution now sort by departs_at, id; = NULL hint added
- 29 Nov: SQL ch 3 rewritten: every query re-run; the tie-breaker slip and DISTINCT without ORDER BY tried (shuffled order shown)
- 29 Nov: SQL ch 2 rewritten: every query re-run (35 seats, 1,541 cancelled, the AND/OR trap); slips tried; the quotes hint names the learner's word
- 29 Nov: SQL ch 1 rewritten: every output re-run on Postgres 16; check now refuses a right answer without ORDER BY
- 29 Nov: Rust ch 28 rewritten: the service and every curl re-run (201, 422, 415, 404, the summary); slips quoted; 422's name explained; binary measured (2.2 MB)
- 29 Nov: Rust ch 27 rewritten: Rust, debug and Python re-timed on a lab machine; the copying version re-timed (76 ms, not 62: 2.9x, not 2.3x); check names the split_once-twice slip
- 29 Nov: Rust ch 26 rewritten: every delay recomputed (8,310, 5,310, 1,346, 142 ms); the blocking-sleep guess measured (2.70 s, and timeout stops working); check names the missing sort
- 29 Nov: Rust ch 25 rewritten: timings re-run on the laptop and under the lab's 2-CPU quota; 'expect twice as fast' corrected
- 29 Nov: Rust ch 24 rewritten: E0072, sizes (Box 8, Escalation 32) and the RefCell panic re-run; check now explains arms in the wrong order
- 29 Nov: Rust ch 23 rewritten: every run re-done; the claim that deserialize needs the : Reading note corrected (inference works here); error positions explained
- 29 Nov: Rust ch 22 rewritten: failure re-run with the planted bug, weak tests tried against the check, &str slip quoted
- 29 Nov: Rust ch 21 done: release and debug timings re-run (3.57 vs 3.67 ms, 4.03 vs 3.97 ms; debug 13.00 vs 10.35); the laziness guess tried (warning and note quoted); chains read step by step; edge cases quoted.
- 29 Nov: Rust ch 20 done: output and E0373 re-run; T19's false alarms checked against the rules; the starter's placeholder closure and _r explained; loop order for the check explained.
- 29 Nov: Rust ch 19 FINDING: 'the first ? after it returned None' was wrong (the broken line becomes the turbine; the second next(), for time, returns None); corrected. The starter's real E0106 quoted in full; E0597 and output re-run; split's iterator and the starter's let _ explained.
- 29 Nov: Rust ch 18 done: the example re-run; the missing-method guess tried (E0046); the Display block read piece by piece, with uncommenting explained.
- 29 Nov: Rust ch 17 done: output, E0369 (no bound) and the String guess (E0277 Copy) re-run; the no-bound demo described honestly; first()? and * explained at the task.
- 29 Nov: Rust ch 16 done: the three runs re-run (output and exit codes); steps in words; the 2,500 edge and the no-context slip explained; history checked.
- 29 Nov: Rust ch 15 done: output re-run; main returning Err tried with data/ moved away (Error: Os ..., exit 1); turbofish, Err(_) and {:?} explained at the task; the unwrap slip explained.
- 29 Nov: Rust ch 14 done: three more runs showed three more HashMap orders; totals and silent list re-run; the confusing '4 of 40 are in this sample' sentence fixed; let else with continue and 'let _' explained; the insert-instead-of-entry slip explained.
- 29 Nov: Rust ch 13 done: output (incl. String capacity 44) and the f64 sort error re-run; NaN confirmed; steps in words; total inside the loop explained; the comma slip explained; capacity marked as the library's choice.
- 29 Nov: Rust ch 12 done: the starter's E0603 and the output re-run; the energy checked by hand (723 kWh); the use-without-pub slip tried (unused import, then E0603 from outside).
- 29 Nov: Rust ch 11 done: output, E0004 and the arm-order guess (unreachable pattern warning; 'generating 2500 kW') re-run; *kw in the guard explained; the check's edge cases quoted; history checked.
- 29 Nov: Rust ch 10 done: output re-run; E0369 (Option plus a number) tried and quoted; the empty-log slip tried (index out of bounds); steps in words with the block arm explained.
- 29 Nov: Rust ch 9 FINDING: 'which is why the method checks expected > 0.0 first' was wrong (0 kW is never below 80% of 0; the guard-less method passed the check); corrected with the real reason (negative idle readings). Wind-power cube wording made exact, Betz limit added; output re-run; slips tried (no trim panics).
- 29 Nov: Rust ch 8 done: output and the char-boundary panic re-run; the demo marked as the lesson's own; 'the first bug with a logo' softened; slips tried (len() - 6 overflows with 3 readings).
- 29 Nov: Rust ch 7 done: output, E0502 and E0106 re-run; the non-lexical-lifetimes example corrected (the old one was a copy, not a borrow) and tried; slips tried (no as f64; no stars); the early return and NaN explained.
- 29 Nov: Rust ch 6 done: malloc/free date made exact (C 1972; malloc and free by the late 1970s); output, E0382 and the starter's own error re-run; mut on the parameter tried without (E0596).
- 29 Nov: Rust ch 5 done: output re-run (18 hours, storm at 18:00, 3 tries); the day's counts checked against the data; steps in words; slips tried against the check (<= 3.0 at the edge; a semicolon after a branch).
- 29 Nov: Rust ch 4 done: output and E0308 (the semicolon) re-run (line numbers corrected to the real copy); the tip-speed formula derived; max_energy_mwh read; 'tail' explained.
- 29 Nov: Rust ch 3 FINDING: the energy check's three cases all divide evenly by 60, so the whole-number slip (p * m / 60) as f64 passed; added 40 kW for 20 minutes (13.33) with a hint. Outputs, the overflow demo (debug panic, release 4) re-run; the demo program marked as not in the project; kWh explained; history checked.
- 29 Nov: Rust ch 2 done: main's output, E0384 and the parse panic re-run; pub, u32, todo!() and the returning last expression explained before the task; slips tried (dividing first gives 0; parsing with the unit panics).
- 29 Nov: Rust ch 1 done: the three compiler errors re-run on Rust 1.100 (exact match; the cut part explained); --explain noted; run time measured (0.17 s); steps in words; slips tried (no quotes; as i32 gives 80 MW); why 100 prints without .0.
- 29 Nov: Linux ch 15 done: the incident walked through on the lab machine (start.sh says started with exit 0 even after an error; the real fixes confirmed); method in words without a recipe; watchdog slips tried against the live check (no cd; logging when healthy). LINUX LAB DONE (15 of 15); validate passes; test-lab green.
- 29 Nov: Linux ch 14 done: systemctl status cron, the cron unit and the apt-daily timer re-read on a real Ubuntu 24.04 server (matched); systemctl and crontab noted as absent from the lab machine; tar re-run; steps in words; slips tried against the live check (relative ExecStart; 9 0 * * 1; 5 instead of */5).
- 29 Nov: Linux ch 13 FINDING: the lesson showed ss -ltn empty before the app starts, but every lab machine's private network has Docker's name server on 127.0.0.11; corrected and explained. Lab network confirmed internal (curl exit 6); every curl, ss, jq, nc output re-run; slips tried against the live check (curl -i; curl's exit code for a 500; no --max-time, which the check now names).
- 29 Nov: Linux ch 12 FINDING: the lesson showed echo $USER printing learner, but the lab terminal (bash -l started directly) has no USER: it prints an empty line; corrected and turned into a lesson (whoami; scripts must not assume a variable). printenv output re-captured from a real login shell; all demos re-run; slips tried against the live check (single quotes; relative PATH; PATH replaced).
- 29 Nov: Linux ch 11 done: every loop, cut, while read, function, case and nullglob demo re-run; steps in words; slips tried against the live check (only the front cut leaves .JPG; counts with the header).
- 29 Nov: Linux ch 10 FINDING: the deploy check passed a script with only set -e, which still runs rm -rf /site when TARGET is unset (the Steam accident this chapter tells); the check now puts a recording rm on the PATH and refuses it. Every demo re-run (quotes, args, tests, strict mode, exit 127, pipefail); steps in words; slips tried (unquoted $1).
- 29 Nov: Linux ch 9 FINDING: the df example showed tmpfs 7.5G, a capture from a scratch machine; real lab workspaces live on the host's disk (ext4); corrected and explained. /dev/full, du, the deleted-but-open file with lsof +L1, truncate re-run; slips tried against the live check (rm on the log; fixed script names, which the check now names as 'a script you had not seen').
- 29 Nov: Linux ch 8 FINDING: the lesson showed the runaway at 100% CPU, but under this lab's own limit (half a core) it shows about 50%; corrected and explained from a run with the real limit. Interactive job messages, signals, exit 143 re-run; top's columns explained; steps in words; four slips tried against the live check (pkill -f stops itself; KILL only; no nohup; $$ instead of $!).
- 29 Nov: Linux ch 7 FINDING: with the keys folder at 600 (the mistake the lesson's Guess first describes), the check crashed with a PermissionError instead of explaining; it now says the folder needs x. Every command re-run; slips tried (777 refused; 600 on the folder); ssh noted as not installed.
- 29 Nov: Linux ch 6 done: every find, du, grep -r, -exec and xargs output re-run after the setup; the size-rounding claim confirmed; unquoted glob tried (find . -name *.log finds only ./x.log); steps in words; slips explained from real output (DB_PASSWORD without = lists database.env first).
- 29 Nov: Linux ch 5 done: every grep, awk and sort re-run on the access log; slips tried against the live check (grep ' 50' right today but 58 of 70 on an unseen log; counts left in top_ips; sort without -n; a fixed file name, which the check now names: 'it reads access.log by name, use $1').
- 29 Nov: Linux ch 4 done: every pipeline and redirection re-run (23 errors, uniq 58, the counts, the CSV top three, exit code 1, tee 9, the empty out.txt); the 2>&1 order shown with a real count (3 lines); steps in words; slips tried against the live check (2>&1 saves the progress too; uniq without sort).
- 29 Nov: Linux ch 3 done: every output re-run after the setup (head, tail, wc, ls -lh, cat -n, sed -n, man, man -k); steps in words; slips tried against the live check (wc -l with the name and header saved; tail run twice with >> gives 40 lines); 'the same on almost every server' softened.
- 29 Nov: Linux ch 2 done: every command re-run (mkdir -p, cp -r, rmdir, globs, the cp-twice surprise, file); slips tried against the live check (mv before mkdir; cp -r twice now gets its own clear message in the check); pass message's 'twelve files' corrected to thirteen.
- 29 Nov: Linux ch 1 FINDING: the worked example ran cat tara/dishes/dish-3/status.txt from inside tara/dishes, which fails (No such file or directory); fixed and the mistake taught. ls -l explained column by column; the container's kernel in uname explained; Linus photo's place and year checked (Perth 2003); slips tried against the live check.
- 29 Nov: Redis ch 17 done: the incident recreated from its setup and every fact re-measured (KEYS 2,457/2,628 us, ZRANGE 5,727/9,128, 17.5 MB, DEL 12,460 us, SCAN 30 x 142.5 us); slips tried against the live check (one r.scan call gives 1000; DEL is caught by the slow log). REDIS LAB DONE (17 of 17); validate passes; test-lab green.
- 29 Nov: Redis ch 16 FINDINGS: the hash_tags check judged the first cart and wishlist it found, so a learner who had first made untagged keys failed even after making the tagged pair: the check now judges the best pair. A real, dangerous slip found: REPLICAOF redis 6379 sent to the main Redis is accepted, makes it a replica of itself and refuses every write (READONLY): now taught with the way back. Notes alt text said parentheses where the page shows braces: fixed. Replication and slots re-run.
- 29 Nov: Redis ch 15 done: the restart re-run on a copy of the lab's Redis (DBSIZE 2 then 0; CONFIG back to appendonly yes); 'everything gone' made exact (only writes after AOF was switched off); restart with persistence on re-run (cart kept); BGSAVE, LASTSAVE and COW (565,248) re-run; the Redis 7 AOF folder's base, incr and manifest files explained from the real disk; check message 'always always' fixed; slips tried.
- 29 Nov: Redis ch 14 done: the incident recreated from its setup and re-investigated (OOM, 64.27M, 35,007 keys, --bigkeys, 25,659,240 bytes, 39.53M after UNLINK); volatile-lru re-run (17,945 evicted, carts intact); fragmentation and maxmemory-samples read from the server; chapter 8's 124 bytes updated to 92; why UNLINK works on a full Redis explained.
- 29 Nov: Redis ch 13 FINDING: '1 ZRANGE = about 1,800 GETs' came from an average of a full and a top-ten read; measured separately (top ten 5 us, full 3,111 us, GET 0.32 us) it is about 9,700. Benchmarks, MEMORY USAGE (10.8 MB, not 9.7), commandstats and the slow log re-run; slips tried against the live check (the newest entry is not the slowest; the 10-microsecond threshold explained).
- 29 Nov: Redis ch 12 done: stream commands, PUBLISH 0, XPENDING (idle 600,076 ms, delivery count 2) and XAUTOCLAIM re-run after the real setup; the ID's date made exact (22 Nov 2026); slips tried (a group made with $ reads nothing); XDEL vs XACK explained; steps in words.
- 29 Nov: Redis ch 11 done: double booking re-run (3, 5, 5 told yes); the stolen release re-run; the fixed app re-run (1 of 30, three times; token-B refused); slip tried against the live check ('is False' on redis-py's None lets all 30 through); what Check cannot see (no lifetime, release outside finally) said honestly.
- 29 Nov: Redis ch 10 done: race re-run ('fails the same way every time' corrected: 18 and 20 got through on two runs); EVAL 150/50/-1 re-run; solution race 5/15/0 three times. Honest notes: Check cannot catch EXPIRE-on-every-INCR, nor a racy redeem with only the sleep removed (both tried, both passed); the lesson now says so.
- 29 Nov: Redis ch 9 done: the stampede re-run both ways (30 calls in 1.9 s; 1 call in 1.8 s); counters 29 hits, 7 misses confirmed; jitter TTLs re-run; slips tried against the live check (GET-then-SET lock gave 2 calls once, explained as a race; random.uniform makes redis-py refuse the float ex); check message plural fixed.
- 29 Nov: Redis ch 8 FINDINGS: keyspace misses re-run gave 3, not 2 (explained exactly: /savings read two missing counters); memory per cached price measured at 92 bytes, not 124 (100,000 prices: 1,232,528 to 10,435,256 bytes); '124 MB' story figure corrected to about 90 MB. The notes image still says 124: caption corrected, page NEEDS A REDRAW. Savings outputs and the on-time example re-run; slips (swapped counters, 0/0).
- 29 Nov: Redis ch 7 done: every timing re-run (1.5 s starter; 1.526 s then 0.7 ms solution; caviar 1.5 s); catalogue:calls made exact (a running counter, 3 to 4); redis-py ex= explained; slips tried against the live check (no ex: TTL -1 fails; writing the new price passes but drops the TTL, shown).
- 29 Nov: Redis ch 6 done: hello_redis, the 501, the import timings and reads (68/68/57 ms, 2003/2001/2001), the pipeline example and 2000 SETs re-run; total_reads_processed explained; why 7 round trips not 1; slips tried against the live check (orders as text, no 404 gives 500, execute inside the loop).
- 29 Nov: Redis ch 5 FINDING: 'ZADD points 10 asha ... now 10, not 80' was wrong (Asha had 70; 80 was Ravi): corrected from a real run. Every set and sorted-set output re-run; slips tried (ZADD 5 dal sets 5; SINTERSTORE destination first); HyperLogLog size measured (104 bytes).
- 29 Nov: Redis ch 4 FINDING: 'small hashes up to 128 fields by default' was wrong for this Redis: CONFIG GET says 512 fields, 64-byte values. Corrected. Every hash and list output re-run; the recent:42 example now shows its earlier state; the RPUSH+RPOP slip tried against the check.
- 29 Nov: Redis ch 3 done: every TTL output re-run (117, -2, -1, 600, the EX 0 error); OTP named; hz 10 shown; subexpiry explained; slips tried (EX 30 for minutes gives 30 seconds; EX 5, PX 300, SET then EXPIRE explained).
- 29 Nov: Redis ch 2 done: every command re-run; the unquoted-spaces claim corrected (it is ERR syntax error, not three keys); slips tried against the check (basket, DEL with a pattern answers 0); honest note that Check cannot tell DECRBY from SET; xargs DEL shown.
- 29 Nov: Redis ch 1 done: compare.py, --latency and redis-benchmark re-run on the lab Redis (0.019 ms, 204,498 GETs/s); p99 shown from a --csv run (0.311 ms, max 12.2 ms); epoll and io-threads read from the server; O(1) explained; Valkey claim made exact (forked from 7.2); release date checked (26 Feb 2009); slips tried (a unit, a thousands comma).
- 29 Nov: Go ch 18 done: the shell pipe explained tool by tool; why Split is safe here (and chapter 15's reader elsewhere); steps in words; totals checked by hand (48 kg, 285 min, 40.7); slips (line counted late gives [5 6 9], int division gives 40.0, nil BadLines); generics example run. GO LAB DONE (18 of 18); validate passes; test-lab green (5 min 54 s). 4 real fixes: CleanName solution (bytes), circle check (2 pi r), ReadTotals (quoted commas taught, empty category), example paths.
- 29 Nov: Go ch 17 done: Tacoma dates and wind made exact, 'every big bridge' softened; test file read line by line; quoted line number corrected (eta_test.go:21, depends on rows); one-row table shown passing on a planted bug, with 60% coverage; mutant defined; steps in words for both tasks.
- 29 Nov: Go ch 16 done: 'the reason Go exists' made exact (one of three reasons); every program re-run with the lab's real CPU limit (0.5); data race, fatal error, deadlock defined; slips tried (no Wait gives empty strings, append gives finish order, Lock without Unlock deadlocks); -race not available on the lab machine (said so); 100,000 goroutines measured (0.3 s).
- 29 Nov: Go ch 15 FINDINGS: the check has quoted commas, but the lesson taught strings.Split (which fails them): lesson now teaches encoding/csv, with a table of both tried; the solution counted rows with no category (the task says skip): fixed, check gained the case; lab.yaml examples named ./cmd/summary (the folder is ./summary): fixed. Plus readfile.go and args.go read line by line, exit codes measured on a built binary, cross-compile measured (2.7 MB).
- 29 Nov: Go ch 14 done: JSON explained and its history (Crockford, ECMA-404, RFC 8259); go.mod lines and go list explained; broken tags tried (go vet catches both, so Check says 'does not compile'); Unmarshal without & tried; case-insensitive keys tried; null vs [] shown; steps in words.
- 29 Nov: Go ch 13 done: Go 1.13 history added; wrap.go read bottom up with a layers table; %v slip tried; strconv's ErrSyntax and ErrRange shown; the negative-withdrawal slip explained; defer argument timing tried; errors.As and Join re-run.
- 29 Nov: Go ch 12 FINDING: the areas check used only radius 2, where the wrong formula 2*pi*r equals pi*r*r (both 12.566), so a wrong Area passed. Check now tries radii 1 and 3 and names the mix-up. Lesson: deliver.go read line by line with the sums; io.Reader explained; type switch, embedding and nil interface re-run.
- 29 Nov: Go ch 11 done: copy.go traced in a table; memory address defined; the two jobs of * tabled; receivers explained; SIGSEGV and dereference explained; swap slips tried (a, b = b, a gives 1 2; two lines give 2 2; XOR on one variable gives 0); escape analysis shown with -gcflags=-m; pointer arithmetic error quoted.
- 29 Nov: Go ch 10 done: 'different every round' corrected (a random start: rounds can match; two real runs shown); fmt prints maps sorted (explained); hashing explained; Go 1.0 randomisation and Go 1.24's new map history; tie rule without it tried (poha 16, bun 4 of 20); nil-map panic quoted.
- 29 Nov: Go ch 9 done: the task's hidden rule (Unique(nil) must be an empty slice) now taught; window table; sort-in-place slip tried; map vs Contains timed (3 ms vs 215 ms for 20,000); append growth measured (doubles to 512, then 848, 1280...); 'roughly doubles' corrected.
- 29 Nov: Go ch 8 FINDING: the CleanName solution cut words by bytes (w[:1]), the very thing the lesson warns about; 'éLAN rao' gave '��lan Rao'. Solution fixed to runes, check gained the case with a kind hint, lab.yaml hint reworded. Lesson: byte table of José, UTF-8 sizes measured (Hindi 18 bytes for 6 runes, emoji 4), immutability error quoted, Split vs Fields tried.
- 29 Nov: Go ch 7 done: exceptions and zero values explained; 'most written line' softened; strings.Cut table; ParseAmount got steps in words and a table of a real first try's three quiet bugs (1.5 gives 105, -3 gives -300, 12.505 gives 1705); append-alone error quoted.
- 29 Nov: Go ch 6 done: moth story made exact (relay 70, Edison's earlier 'bugs'); inlined (...) and the ? hex values explained; trace table; three kinds of problem table; Delve not on the lab machine (said so); slips tried (<= panics at [3], leftover fmt import).
- 29 Nov: Go ch 5 done: loop counts named (Java 4, JavaScript 5); counting loop traced lap by lap; shapes table; runes printed as numbers; slips tried (i < n gives 10, total inside gives 5, no ToLower gives 0 for AEIOU, while is not a keyword).
- 29 Nov: Go ch 4 done: year length corrected (365.2422, not 365.2425; the Gregorian average is 365.2425); comparison and truth tables; shipping(3) traced; short-circuit taught; slips tried (else on a new line, if kg = 3, missing return, bottom-up grades, the 400 rule).
- 29 Nov: Go ch 3 done: the constant 0.1 + 0.2 explained exactly (rounded once to the nearest float64); if taught before the task that needs it; verbs table; divide by zero tried three ways; slips tried (%d gives ₹0.5, float64(s/t) gives 0).
- 29 Nov: Go ch 2 done: 'most languages give one answer' corrected (others pack a bundle); run.go and the library package explained; task steps open their TODOs; -7/2 tried; slips tried (missing return, (h+m)*60 gives 1020).
- 29 Nov: Go ch 1 done: build story made exact (Pike's 45-minute build); every line of the programs read; timings and binary size measured (0.03 s cached, 2.3 MB static); go:build ignore explained with the real error; slips tried. No new notes image (owner: no AI images tonight).
- 28 Nov: FastAPI Part 4 done (ch 16 to 21): security, roles, async and background, middleware and settings, SSE, capstone. FASTAPI COURSE DONE (21 chapters, 42 tasks); test-lab green; 296 fast backend tests.
- 28 Nov: FastAPI Part 3 done (ch 11 to 15): dependencies, SQLModel, CRUD, routers, testing with planted bugs; index measured (6.11 vs 0.187 ms); test-lab green.
- 28 Nov: FastAPI Part 2 done (ch 6 to 10): models, response models, 409 handler, PATCH/DELETE, headers and uploads; slips captured; test-lab green.
- 28 Nov: FastAPI Part 1 done (ch 1 to 5, 10 tasks): new course Lostdesk on FastAPI 0.165.0, image v2; /docs needs --root-path in the Preview (found, taught); test-lab green.
- 28 Nov: JS ch 18 done: check now catches the empty-amount row (Number('') is 0); pipeline explained; 41 rows accounted for; slips tried; sketchnote. JAVASCRIPT LAB DONE (18 of 18).
- 28 Nov: JS ch 17 done: real spec report shown (TAP when piped explained); slips tried (% precedence, assert.throws without arrow); sketchnote. Part 3 complete.
- 28 Nov: JS ch 16 done: 'only in browsers' made exact; 9-of-8 lines explained; stderr tried; slips tried against the check; sketchnote.
- 28 Nov: JS ch 15 done: timings measured (901 vs 300 ms); fetch_all check message fixed for raw promises; slips tried against the check; sketchnote (redrawn once).
- 28 Nov: JS ch 14 done: getter, strict-mode this and ** explained; private-field error quoted; slips tried (-700, 18.28); sketchnote.
- 28 Nov: JS ch 13 done: parse_age check fixed (-1 may be TypeError or RangeError, as the lesson teaches); outputs re-run; slips tried; sketchnote (redrawn once).
- 28 Nov: JS ch 12 done: the promised require.main explanation added; full JSON output; Date(0) explained; slips tried; sketchnote. Part 2 complete.
- 28 Nov: JS ch 11 done: arrow-with-braces trap and stable sort taught; groupBy output explained; slips tried; sketchnote (redrawn once).
- 28 Nov: JS ch 10 done: Hollerith made exact; Set speed measured (1.4 ms vs under 0.001 ms); NaN without ?? shown; slips tried; sketchnote.
- 28 Nov: JS ch 9 done: wrong 'array destructuring in ch 8' pointer fixed; strict mode explained and tried; shallow copy tried; slips tried; sketchnote.
- 28 Nov: JS ch 8 done: 'sorts like a dictionary' corrected (Unicode order); arrow explained early; toSorted and holes tried; slips tried; sketchnote.
- 28 Nov: JS ch 7 done: spread claim qualified (skin tone 2, Hindi 6 vs 3; Intl.Segmenter); wrong chapter-8 pointer replaced by a tried fact; slips tried; sketchnote.
- 28 Nov: JS ch 6 done: moth story exact; REPL banner added; slips tried (NaN; four canAdd variants); sketchnote. Part 1 complete.
- 28 Nov: JS ch 5 done: early array syntax explained; 'chapter 13 uses continue' corrected to 16; slips tried (10, 5, ReferenceError, AEIOU 0); sketchnote.
- 28 Nov: JS ch 4 done: early loop/list/JSON explained; year length corrected (365.2422); leap task got its run command; slips tried; sketchnote (redrawn once).
- 28 Nov: JS ch 3 done: Patriot made exact; IEEE 754 named; Number('') is 0 and the BigInt edge tried; slips tried; sketchnote.
- 28 Nov: JS ch 2 done: unrelated square-tiles picture replaced by a real call table; hello.js's last lines explained; slips tried (902); sketchnote.
- 28 Nov: JS ch 1 done: line number fixed (3 * 4 is line 4); cut outputs explained; Gmail 2004 corrected; slips tried; sketchnote (new rules).
- 28 Nov: Java ch 18 done: 'inherited equals' wording fixed; the Long Room checked against its photo; slips; sketchnote. JAVA LAB DONE (18 of 18); validate passes; test-lab green.
- 28 Nov: Java ch 17 done: backwards assertEquals report shown; Hubble made exact; claims hedged; slips; sketchnote. Part 3 complete. (Found: mvn -o package fails here, jar plugin not cached; no task needs it.)
- 28 Nov: Java ch 16 done: 'no internet' claim corrected (machine reached Maven Central); third build error added; slips tried; sketchnote.
- 28 Nov: Java ch 15 done: an unverifiable photo detail removed; outputs and exit codes re-run; slips; sketchnote.
- 28 Nov: Java ch 14 done: 'biggest change' hedged; compare() explained; slips tried (rules reversed); sketchnote.
- 28 Nov: Java ch 13 done: Ariane 5 told plainly; 'every language since' claim softened; Caused-by trace re-run; slips; sketchnote.
- 28 Nov: Java ch 12 done: compile errors quoted from real runs; replace-vs-split slip tried; sketchnote (redrawn once). Part 2 complete.
- 28 Nov: Java ch 11 done: HashMap speed measured (1 ms vs 8 ms); the silent remove-in-loop case found ([1, -3]); slips tried; sketchnote.
- 28 Nov: Java ch 10 done: the multi-file error shown (Java 22+ noted); slips tried (27.990000000000002); sketchnote (redrawn once).
- 28 Nov: Java ch 9 done: Where.java pointed to; outputs re-run; NPE message quoted; slips; sketchnote.
- 28 Nov: Java ch 8 done: the '[I@ code changes every run' claim tested and corrected; slips tried; sketchnote.
- 28 Nov: Java ch 7 done: outputs re-run; empty-name crash and split slips tried; sketchnote (redrawn once).
- 28 Nov: Java ch 6 done: jshell session re-run ( explained); -ea tried; slips; sketchnote. Part 1 complete.
- 28 Nov: Java ch 5 done: outputs re-run; slips tried (i < n gives 10, char vs String); sketchnote.
- 28 Nov: Java ch 4 done: the accidental false of the starter's leap year named; negative daysLate answered; slips; sketchnote.
- 28 Nov: Java ch 3 done: 'as in maths class' corrected; cast advice made plain; Infinity slip found (percent(7, 0)); padding slip; sketchnote.
- 28 Nov: Java ch 2 done: the Python comparison made exact; type errors re-run; slips with javac's messages; sketchnote.
- 28 Nov: Java ch 1 done: every output re-run on a lab machine; terms explained; slips with javac's real messages; sketchnote.
- 28 Nov: Python ch 19 done: a promised non-existent course replaced by real ones; the enumerate line-number slip found ([15, 23, 31]); sketchnote. PYTHON LAB DONE (19 of 19); validate passes; test-lab green.
- 28 Nov: Python ch 18 done: argparse outputs and exit codes re-run; slips tried; sketchnote (redrawn once). Part 3 complete.
- 28 Nov: Python ch 17 done: Apollo 11 alarms made exact; pytest output re-run; slips (which amounts catch which planted bug); sketchnote.
- 28 Nov: Python ch 16 done: to_paise rounding pointed at the real trap (0.29); pip and venv tried on the machine; slips; sketchnote.
- 28 Nov: Python ch 15 done: class slips tried with real messages; Java pointer exact; sketchnote (redrawn once: underscores).
- 28 Nov: Python ch 14 done: the empty-category row (line 32) found and explained; CSV lines accounted for; TypeError for short rows taught; sketchnote (redrawn once).
- 28 Nov: Python ch 13 done: Mars Climate Orbiter made exact; from None shown; the 1,200 answered; slips; sketchnote.
- 28 Nov: Python ch 12 done: rule errors quoted; three-calls-one-list curiosity taught; slips tried (rupees vs percent, if not basket); sketchnote. Part 2 complete.
- 28 Nov: Python ch 11 done: card sorter explained; the lucky reverse=True sort found and taught (stable sort); slips tried; sketchnote.
- 28 Nov: Python ch 10 done: set-vs-list timing re-measured and explained (0.025 ms vs 827 ms); set order claim qualified; slips tried; sketchnote.
- 28 Nov: Python ch 9 done: speed claim measured (0.020 s vs 0.026 s per million lookups); slips tried; sketchnote (redrawn once).
- 28 Nov: Python ch 8 done: jukebox corrected; errors quoted; shallow copy shown; slips tried (incl. [-0:]); sketchnote.
- 28 Nov: Python ch 7 done: upper and replace taught (the recap promised them); outputs re-run; slips tried; UTF-8 bytes counted; sketchnote (redrawn once).
- 28 Nov: Python ch 6 done: relays explained; pdb session re-run line by line; slips tried; sketchnote. Part 1 complete.
- 28 Nov: Python ch 5 done: Jacquard loom explained; outputs re-run; slips tried (>=, return in loop, else: return None); sketchnote.
- 28 Nov: Python ch 4 done: Unicode order explained; precedence shown; calendar drift made exact; slips tried; sketchnote.
- 28 Nov: Python ch 3 done: every number and format re-run; floating-point and // explained plainly; slips with real messages; sketchnote.
- 28 Nov: Python ch 2 done: story order fixed; Ada claims hedged; outputs re-run; -7 % 2 and unchecked type hints taught; slips; sketchnote.
- 28 Nov: Python ch 1 done: every output re-run on a lab machine; terms explained at first use; timeline made exact; slips with real messages; diagram step 2 qualified; sketchnote.
- 28 Nov: Spring Boot lab DONE: 31 of 31; validate passes; test-lab green; ROADMAP and HANDOFF updated.
- 28 Nov: Spring Boot ch 30 done: checkout answers quoted; five promises of a non-existent 'production course' (ch 15, 22, 23, 28, 30) reworded; sketchnote. SPRING BOOT LAB DONE (31 of 31).
- 28 Nov: Spring Boot ch 29 done: supplier calls re-run (120, 0, 503 in 1.005 s, 503 when down); 200 threads made exact; slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 28 done: CSRF-on DELETE is 401 not 403 (tried; text, tip, quick check fixed); anyRequest order and {noop} tried; full 401 headers quoted; sketchnote.
- 28 Nov: Spring Boot ch 27 done: println, WARN line and Actuator answers quoted from real runs; 8082 sample line replaced; health-path explained; slips; sketchnote.
- 28 Nov: Spring Boot ch 26 done: data test run; slice start 1.563 s; AssertJ's real failure quoted; slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 25 done: starter/solution tests run; slice start 1.282 s; the real failure output quoted; slips; sketchnote.
- 28 Nov: Spring Boot ch 24 done: Flyway lines quoted; one-underscore file tried (silently skipped, V3 fails); stale target/ copy found and taught (clean after rename); sketchnote (redrawn once). Part 3 complete.
- 28 Nov: Spring Boot ch 23 done: half-done order and declined card re-run before and after; key order said; proxy explained; slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 22 done: page JSON, both queries, price range quoted from real runs; VIA_DTO setting explained; slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 21 done: N+1 measured (6 queries -> 1); Hibernate 6 'distinct' behaviour corrected (tried); lazy 'by default'; n-plus-one picture; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 20 done: starter 500 + H2 message, solution queries and 409/201, misspelling error all quoted from real runs; index explained; slips; sketchnote.
- 28 Nov: Spring Boot ch 19 done: starter failure, Hikari lines, create table and query quoted from real runs; RAMAC comparison made exact; slips; sketchnote.
- 28 Nov: Spring Boot ch 18 done: headers re-run; quick check 'no handler for unmapped path' corrected (interceptor on /** ran via BasicErrorController); slips; sketchnote (redrawn once). Part 2 complete.
- 28 Nov: Spring Boot ch 17 done: 500/404/400 answers re-run; 'any unhandled exception is 500' corrected; field order varies (3 runs); slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 16 done: starter/solution re-run; real validation log; '400 with every field' corrected (only the log has them); slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 15 done: PUT/PATCH answers and 404s re-run; a false forward reference (ch 21 soft delete) replaced by the reason; slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 14 done: outputs confirmed; average()/OptionalDouble and repository-query slips added (checked against Ch14's check); sketchnote.
- 28 Nov: Spring Boot ch 13 done: starter/solution statuses quoted; the missing-.build() compile error quoted exactly; slips; sketchnote.
- 28 Nov: Spring Boot ch 12 done: every body case re-run; real 415/400 log lines quoted; missing-field default shown; slips; sketchnote.
- 28 Nov: Spring Boot ch 11 done: all searches and errors quoted; null -> 200 empty and int+required=false -> 500 tried; hidden 404 message explained; slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 10 done: TRACE routes and request lines quoted from a real run; 406 headers; 200 threads made exact (lesson and animation); slips; sketchnote.
- 28 Nov: Spring Boot ch 9 done: ApplicationRunner order corrected (after Started); starter/solution/shutdown outputs quoted; capital-P scope slip tried (500); sketchnote.
- 28 Nov: Spring Boot ch 8 done: failure, replies and debug entries quoted from real runs; 153 auto-configurations counted; exposure.include wording fixed; slips; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 7 done: every settings source re-run; env var quick check fixed (SHOP_ prefix); both env spellings tried; Map key order said; Dunzo -> made-up Pheri Couriers; slips; sketchnote.
- 28 Nov: Spring Boot ch 6 done: real failure block incl. the parameter-name line (explained, tried); two-@Primary error checked; recap's 'more than one stops start-up' qualified; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 5 done: 158 beans measured (6 ours); real missing-bean error; starter/solution answers confirmed; slips added; 'by default' kept on singleton; sketchnote (redrawn once).
- 28 Nov: Spring Boot ch 4 done: animation's 'sees the starter in your pom' corrected (classpath); real start-up log; real placeholder error; real debug report wording; slips added; sketchnote (redrawn once for a lost qualifier).
- 28 Nov: Spring Boot ch 3 done: 'path must start with /' corrected (Spring adds it); browsers-send-only-GET corrected; records' accessors named; slips added; first-endpoint picture; sketchnote.
- 28 Nov: Spring Boot ch 2 done: dependency:tree command fixed (-Dscope=compile; -Dexcludes did not hide the test starter); phases said honestly; jar and Actuator re-measured; port-in-use slip added; fat-jar picture; sketchnote.
- 28 Nov: Spring Boot ch 1 done: every curl re-run; 405's Allow header corrected (DELETE, GET); search URL answers 400 (said); double-POST slip warned; new http-conversation picture; sketchnote.
- 28 Nov: Spring Boot ch 0 done: versions, start-up lines, 404 reply re-measured on a lab machine; three half-true claims fixed (support length, old code runs, Pivotal/VMware); timeline + Boot 3.4; sketchnote.
- 27 Nov, morning: FDE Part 6 (chapters 21 and 22: handover, second customer). Course complete: 22 chapters, 44 tasks. Real runs: the smoke test passes 3 of 3 through the gateway, and a limit of 10,000 fails it on E-01 (exit 1); a bad start lists every problem with no secret shown. Chapter 22 needs no model (the second insurer sends CSV): an adapter plus rules from per-customer config. 2 photos (relay baton, container port), 2 notes; test-lab green (44 tasks).
- 27 Nov, morning: FDE Part 5 (chapters 17 to 20: privacy and prompt injection, reliability, shadow mode, monitoring). Real findings: E-30's loud injection failed but two quiet ones made the model record Rs 1,00,000 (and turn an accident into a fire), stopped only by the pilot limit in code; a paced batch of 30 had 0 failures in 93 s (15 of 30 failed unpaced), cached rerun 0 calls; shadow drafts from the real run found an unspoken rule (thefts always go to investigation). Monitoring log simulated from the 109 real call latencies. 4 photos (blue box, Wilkes, Model 299, Mission Control), 4 notes; test-lab green (40 tasks).
- 27 Nov, morning: FDE Part 4 (chapters 14 to 16: golden set, evals and a regression gate, failure analysis) built on two real 30-email runs. Findings taught: prompt v2 raised all-fields 73.3% to 80.0% but dropped dates 83.3% to 80.0% (the gate refuses it); telling the model today's date did not fix the 2023 years and made it invent dates from "yesterday"; code fixes lift v1 to 93.3% with nothing worse. 3 photos (NIST kilograms, go/no-go gauge, Nightingale), 3 notes; test-lab green (32 tasks).
- 27 Nov, morning: FDE Part 3 (chapters 8 to 13: gateway and cost, extraction, cited answers, tools, MCP server, day-five demo) built and captured against the real model through the gateway (author account). Real findings now taught: dates without a year came back as 2023; the model said a policy was not in force on a date inside its period; 15 of 30 calls hit the gateway's rate limit. 4 photos, 6 notes; test-lab green.
- 27 Nov, 05:30 IST: live site deployed (aec912d: Google and GitHub only, certificates); the owner's live account linked to their email. FDE Part 2 (chapters 4 to 7: messy data, database and SQL injection, legacy XML with backoff, data contract) built with 4 photos and 4 notes; test-lab green.
- 27 Nov, night: NEW COURSE Forward Deployed Engineer (owner asleep, approved unattended): research done (Wikipedia, a16z, OpenAI and Anthropic postings, Udemy/fde.academy/FDE Masters syllabi); 22 chapters planned; Part 1 (chapters 1 to 3) built: code, checks, lessons, 3 photos, 3 notes pages; test-lab green.
- 26 Nov, 04:20 IST: LangGraph done (24 of 24), unattended (owner asleep); test-lab green; test machines removed; no
  admins; nothing pushed.
- 26 Nov: LangGraph ch 24 done: the desk re-run on a server (same Thursday booking); quiz and both slips tried.
- 26 Nov: LangGraph ch 23 done: facts checked in the sources; re-run hit the review's second exit (uncited recommendation twice), now taught.
- 26 Nov: LangGraph ch 22 done: same wrong ages reproduced; quiz corrected (no permission: it still asked the analyst); virtual_mode off could read /etc.
- 26 Nov: LangGraph ch 21 done: quiz corrected (langgraph dev keeps threads across a restart, in .langgraph_api); server refusal reproduced.
- 26 Nov: LangGraph ch 20 done: tests and the planted bug reproduced; the weak test passes with the bug.
- 26 Nov: LangGraph ch 19 done: runs reproduced; quiz and both slips tried (Future not serializable; refused job still booked).
- 26 Nov: LangGraph ch 18 done: timings re-measured (first token 2.22 to 2.50 s); a node with a stream writer fails outside a run; slips tried.
- 26 Nov: LangGraph ch 17 done: double booking not reproduced in 2 runs; the suggested task-only fix tried: it invented a phone number (now taught).
- 26 Nov: LangGraph ch 16 done: output reproduced; quiz and two slips tried; 'four times' corrected to 3.9.
- 26 Nov: LangGraph ch 15 done: four paths reproduced; a missing rewrite counter tried (27 calls until stopped).
- 26 Nov: LangGraph ch 14 done: both runs handed over; three fixes tried (date for writer, date for both, copy days from tools: only the last worked).
- 26 Nov: LangGraph ch 13 done: agent took 2 different paths in 3 runs (now taught); ToolNode error default corrected; slips tried.
- 26 Nov: LangGraph ch 12 done: found store search embeds the value's JSON (0.59 vs 0.63); fields option taught; three slips tried.
- 26 Nov: LangGraph ch 11 done: history reproduced and pictured as branches; two slips tried; as_node optional here, noted.
- 26 Nov: LangGraph ch 10 done: invented brief reproduced and the fix tried; resume needs the checkpointer, not the pause; plain-dict resume tried.
- 26 Nov: LangGraph ch 9 done: retry waits measured (jitter adds up to 1 s, now taught); runs reproduced; quiz and slip tried.
- 26 Nov: LangGraph ch 8 done: re-run shown with a token chart; start_on can keep 3 of 4; three slips tried.
- 26 Nov: LangGraph ch 7 done: conversation reproduced; both slips tried and quoted; a top-level thread_id works in 1.2.24.
- 26 Nov: LangGraph ch 6 done: output reproduced; quiz and four Send/Command mistakes tried; the Literal return type shown to fix the diagram.
- 26 Nov: LangGraph ch 5 done: fixed a wrong weekday in the lab's notice facts; grader missed the area 3 of 4 runs; joins measured.
- 26 Nov: LangGraph ch 4 done: run reproduced with the real model; found returning a Pydantic object works; two real slips tried.
- 26 Nov: LangGraph ch 3 done: default recursion limit is 10,007 in 1.2.24 (measured); five branch mistakes tried and quoted.
- 26 Nov: LangGraph ch 2 done: found the reducer's first call gets an empty string; both slips tried.
- 26 Nov: LangGraph ch 1 done: output reproduced; a missing middle edge gives no error and no reply; values vs updates tried.
- 26 Nov, 02:50 IST: LangChain4j done (30 of 30); test-lab green (every starter fails, every solution passes); test
  machines removed (26 machines, 13 networks); no admins; Ollama stopped again. Owner: Setu keeps its name.
- 26 Nov: LangChain4j ch 30 done: live app reproduced word for word (usage identical); guardrail bug reproduced; distinct slip tried.
- 26 Nov: LangChain4j ch 29 done: 420 and 840 reproduced, 7 calls confirmed; LAST and a missing tool tried (OutputParsingException).
- 26 Nov: LangChain4j ch 28 done: overlap quiz corrected (either reply may win, 5 runs); null answer with no desk and the 6-call ceiling tried; default ceiling is Integer.MAX_VALUE.
- 26 Nov: LangChain4j ch 27 done: run reproduced (the REFUND capitals leak again); quiz and both slips tried (Missing argument: topic); module is beta, now said.
- 26 Nov: LangChain4j ch 26 done: regression re-run 4 times (2 invented, 2 honest but failed the check); what was removed and the token counts corrected.
- 26 Nov: LangChain4j ch 25 done: guardrail-off case re-run 4 times (3 copied the number); 48 corrected to 47; failure, fatal and successWith chaining checked.
- 26 Nov: LangChain4j ch 24 done: Ollama started for the check and stopped again; local answer reproduced; default-route claim and a missing class name corrected.
- 26 Nov: LangChain4j ch 23 done: answers and 107 tokens reproduced; no splitter tried (it lost the guitar rule); splitter chain corrected (lines).
- 26 Nov: LangChain4j ch 22 done: every score reproduced to 3 decimals; still score chart; two unchecked claims softened (store count, pgvector index type).
- 26 Nov: LangChain4j ch 21 done: quiz corrected (a stray stdout line did not break LangChain4j's client, but the spec forbids it); real wire traffic pictured; three slips that all give the same timeout.
- 26 Nov: LangChain4j ch 20 done: 14 tools wrong and 2 tools right, reproduced; both slips tried (a misspelled tool name gives no error).
- 26 Nov: LangChain4j ch 19 done: still tool-call picture from the real log; same token counts as the lesson.
- 26 Nov: LangChain4j ch 18 done: both slips tried; my first guess about @RequestBody was wrong and is corrected.
- 26 Nov: LangChain4j ch 17 done: found the system message counts toward the window (3 evicted, not 2); fixed the quiz.
- 26 Nov: LangChain4j ch 16 done: still streaming timeline; two fresh timings; API names checked.
- 26 Nov: LangChain4j ch 15 done: wrong date reproduced twice; a slip I wrote was tested and dropped ({{message}} works here).
- 26 Nov: LangChain4j ch 14 done: three template behaviours tried and quoted from real runs.
- 26 Nov: LangChain4j ch 13 done: still AI Service picture; output reproduced, proxy name included.
- 26 Nov: LangChain4j ch 12 done: corrected the system prompt size (24 tokens) and the quiz's cost ratio (25x, not 50x).
- 26 Nov: LangChain4j ch 11 done: the same wrong answers reproduced word for word at temperature 0; new still comparison picture.
- 26 Nov: LangChain4j ch 10 done: temperature 0 reproduced the lesson's slogan word for word, days later.
- 26 Nov: LangChain4j ch 9 done: API names checked in the 1.24 jar; steps and slips added.
- 26 Nov: LangChain4j ch 8 done: two more real runs; invention comes and goes, now said.
- 26 Nov: LangChain4j ch 7 done: still HTTP-call picture; the HTTP/2 failure, 401 and 400 all reproduced.
- 26 Nov: LangChain4j ch 6 done: two still pictures (attention weights, the six steps of an answer).
- 26 Nov: LangChain4j ch 5 done: still bar chart of real cosine scores; both quiz claims re-run.
- 26 Nov: LangChain4j ch 4 done: still context-window picture with real token counts; every token split re-checked.
- 26 Nov: LangChain4j ch 3 done: new still picture of the generated sentence with real counts.
- 26 Nov: LangChain4j ch 2 done: still neuron picture; XOR re-run (weights after 10 and 1,000 epochs are identical).
- 26 Nov: LangChain4j ch 1 done: still circles picture; found that 12 and 18 minutes tie (the tie rule picks 12).
- 26 Nov, 01:00 IST: Spring AI done (20 of 20); test-lab green; test machines removed. Next: LangChain4j (owner's
  order).
- 26 Nov: Spring AI ch 20: real bug fixed in the solution (privacy guard ran after session memory; a refused phone
  number was stored and then blocked every later question). Ch 17's sentence about order 0 corrected.
- 26 Nov: Spring AI ch 14: the pendulum card said 76 hours for Pune; the physics gives 75.4. Fixed in all ten copies.
- 26 Nov: Spring AI ch 12: the task asked learners to wait for a log line only the solution printed; now part of the
  task.
- 26 Nov: Spring AI ch 1 to 19 rewritten, one commit each, each copied to Ukiyo.
- 25 Nov, night: owner picked Ukiyo for now (final call after the deploy; keep both designs in sync).
- 25 Nov, night: notes pages become tall sketchnotes (owner's sample "What is RAG?"); `notes.py` "sketch" jobs; Read
  mode shows notes pages at full height. RAG and LangChain keep the older notes (40 pages to redraw on request).
- 25 Nov, night: Ukiyo logo reads "by TELUSKO" (owner).
- 25 Nov, night: LangChain done (27 of 27); test-lab green.
- 25 Nov: RAG done (13 of 13); small tasks: Read and Action modes, scenes, the scene list, Start machine in the menu.

## Checks in every rewrite

- Notes pages are tall sketchnotes (owner, 25 November night): title, subtitle, a definition box, a flow of 4 to 5
  boxes, a highlighted list of 3 to 4 lessons, made with a "sketch" job in `tools/authoring/notes.py`; every word
  checked. RAG and LangChain still have the older one-page notes (40 pages) to redraw.

- No drinks in any example (owner: never chai, tea or any drink): scan the lab's chapters, starter, solution, tests and
  data with `grep -rliwE "coffee|juice|tea|chai|latte|soda|espresso|cappuccino|lemonade|smoothie|milkshake" labs/<lab>`.
  On 25 November all 23 labs scanned clean. Note: a learner's workspace keeps the starter files it was created with
  (the owner's own JavaScript workspace still has the old "juice" and "Coffee" examples from before the 22 November
  rewrite); only "Reset lab" or a new account shows the current starter.

## Small tasks after each lab

- After RAG (25 Nov): the Ukiyo "LOADING" plate fixed; browser tests now clean up their machines; old test machines
  and folders removed; the model's answers in RAG chapters 11 and 13 re-run and matched; Read mode and Action mode added to every lab. Then: lesson steps renamed scenes; Read mode's
  scene list on the left (closed by default, sidebar button); Action mode can hide the lesson panel; Start machine
  moved into the Machine menu. Not kept: the three-column Read layout (reverted) and text size S at 95% (back to 90%).
