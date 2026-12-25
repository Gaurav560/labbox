# Decisions

Important technical decisions, newest first: what was chosen, what else was considered, and why. Each entry says who
decided and when. Change a decision only with the owner, and add a new entry rather than editing an old one.

## 24 December 2026: models, versions and machine rules from the full quality test

The owner asked for a full quality test of every lab and gave the direction ("choose another model yourself, one that
does not cost much", "everything on the latest version", "no learner may ever say that a lab does not work"). The
coding agent chose the details below and measured them; the owner can overrule any of them.

**1. gpt-6-luna behind every chat alias, instead of gpt-4o-mini.** OpenAI switches gpt-4o-mini (and gpt-4o, gpt-4.1,
gpt-4.1-mini) off on 14 January 2027; every AI lab, the tutor and the design grader would have stopped that day.

- Why this one: it is the cheapest current OpenAI chat model ($0.10 in and $0.50 out per million tokens, against $0.15
  and $0.60), it reads text and images, knows the world until May 2026, and answered in every AI lab.
- Considered: gpt-6.1-terra (better answers, ten times the price: too much for every learner's every call); a dated
  snapshot (there is none for luna); models of other companies (a second paid key, which needs the owner).
- What it costs us: newer models refuse `max_tokens`, `stop` and the two penalties, and accept tools in Chat
  Completions only with `reasoning_effort: none`. The gateway translates such requests (`fit_model`) and cuts at the
  stop texts itself (`StopCutter`), so older SDKs and the lessons' code keep working.
- When to look again: when OpenAI announces an end date for luna, or when a model at this price answers better.

**2. gpt-6.1-terra writes custom labs, instead of gpt-4.1.** Three test labs passed their own checks at the first try,
at about 3 cents each (gpt-4.1: about 70 cents). luna was cheaper still (0.3 cents) but explained less well, and a
Pro learner gets only two custom labs a month, so the better text wins.

**3. 60 model calls a minute per learner (`LLM_RPM`), instead of 20, and 200,000 tokens a day (`LLM_DAILY_TOKENS`), instead of
50,000.** One command in the evals course sends 30 calls. Every command of one chapter, run once, uses up to 45,000 tokens (MCP
in production, chapter 8: the model gets the descriptions of all tools with every call), and several others 25,000. A learner
who tried something twice was refused until the next morning. That reads as "this lab does not work".

- The daily budget stays the real limit on cost: a learner who uses all 200,000 costs about 3 rupees. What an average learner
  costs does not change, because it follows from the lessons.
- Considered: no daily limit (one loop in a learner's program could then spend without an end), and a limit per lab (a learner
  who does two labs in a day would not know which one counts).

**4. The newest stable or long-term versions, with two exceptions.** Java 25 LTS, Node 26 LTS, Go 1.27.5, Rust 1.100.1,
Spring Boot 4.2.1, Spring AI 2.1.1, current Python packages, Docker 29.10.2, k3s 1.37.4, k6 2.4.0.

- Python stays at 3.12, the version of Ubuntu 24.04 LTS, which every lab machine runs: it gets security fixes until
  2028, and a second Python beside the system's would make `python3` and `pip` in lessons ambiguous.
- Kubernetes 1.38 came out on 16 December; k3s has no release of it yet.

**5. Every base image has its own tag, in one file (`images/tags`).** A raised tag builds a new image beside the old
one, so a server or a laptop that still runs the last release keeps working until the new release starts, and a
rollback finds its old images.

**6. Lab networks start at a random subnet.** All workers used to try the subnets in the same order; when 30 learners
opened a lab at the same moment, 23 failed. A lock over all workers was considered: it would make learners wait in a
line, while a random start needs no coordination and let 60 open at once (the slowest took 3.1 seconds).

**7. `PAGER=cat` in every lab machine.** The terminal panel shows about 12 rows, so psql and git opened `less`, which
waited at `:` and took what the learner typed next. A lab that teaches the pager sets `PAGER: less` in its
`workspace.env` (Linux on call does).

**8. Check leaves build folders out of its copy** (`target/` beside a `pom.xml` or `Cargo.toml`, `build/` beside a
`build.gradle`), and the limit is 50 MB instead of 20. After one `mvn package` every later Check was refused, because
the jar alone is up to 137 MB. Checks build for themselves, so nothing they need is lost.

**9. A release reaches learners who already started a lab.** Their machine kept the image it was made from, and starter
files were only ever added, never replaced. With new images that breaks: an old `pom.xml` asks for libraries the new
image does not have, and Postgres 19 refuses the files of Postgres 16. Now, the next time such a learner opens the lab:

- a starter file that is still exactly as some earlier release gave it becomes today's version; a file the learner
  changed in any way is never touched (`labs/.starter-history.json`, made by every release from the Git history);
- a chapter that has work of the learner in it keeps all its sources (added on 25 December): some of today beside theirs of before do not
  always fit together. Compared on 204 finished chapters of the live version: refreshing every untouched file, 173 still pass today's
  Check; keeping the chapter together, 178; leaving out the release's new files too changes nothing more. One chapter was worse, the one whose
  task is to write tests (MCP servers, chapter 11). So the learner's own test files do not count as such work: tests depend on the sources, and
  a Check may put a faulty source of today beside them;
- the lesson then shows newer code than such a learner has. The lab page offers them today's files for that chapter; their own folder moves to
  `before/`, and nothing is deleted (added on 25 December, after one of today's Checks could not even be compiled with an old project). Considered:
  doing it for them (their half-finished work would be gone from where they left it), and "Reset lab" (it deletes all chapters);
- the one exception is a build file (`pom.xml`) to which a task let the learner add a library: the release's own changes
  are merged into it (`git merge-file`), the learner's lines stay, and a file changed in the same place is left alone;
- the machine is rebuilt from the new image, with `/workspace` and the learner's own files in the home folder;
- a database of an older Postgres is set aside for two weeks and starts anew, and the chapter setups fill it again.
- Considered: `pg_upgrade` (both versions in one image, 1 GB more, for practice data that a setup makes in seconds);
  keeping old images for old learners (two sets of lessons to support, and the old images would never go away);
  overwriting every starter file (it would take a learner's work).
- Check never rebuilds a machine that runs: it judges what is there. The terminal does not either (added on 25 December): after a
  release every open page connects it again by itself, and a rebuild would take the running programs and the database away from a
  learner in the middle of their work. Opening the lab or another chapter is the moment for it.
- What a rebuild must bring back is written down before the old machine or database goes (which chapters must be prepared again, and the
  learner's home folder as a file beside their work). Considered: keeping the old container under another name until the new one runs (two
  machines' memory at the same time, and Sysbox machines cannot share a name's network).

**10. Check judges what the program does, one task at a time.** In several courses a learner's right program was refused:
Go's `vet` remarks counted as "does not compile", Java's file name had to match its class, and one crash or endless loop
in task 1 also failed task 2. Now a file is built the way the lesson runs it (`go run`, `java File.java`), each task runs
alone with its own time limit, remarks are shown as notes, and a line that stops the program is named with the program's
own error.

- Considered: stricter rules with better messages (a learner whose program works should not be told no at all), and
  comparing the text of the code (there are always more right ways than we can list).
- The other side was tightened: every repaired check was tried with wrong answers too (constants, off by one, no
  rounding), and those that slipped through are refused with the reason.

**11. A learner's break is part of every test.** A lab machine stops ten minutes after the page closes, so "come back
tomorrow" happens to everybody. A chapter whose setup keeps programs running says `setup_every_start: true` and gets them
again at every start; Docker and Kubernetes machines start their Docker again by themselves.

- Considered: keeping machines running overnight (memory for every learner, all night) and saving the machine's memory
  to disk (CRIU does not work with every container we use).

**12. The Lite editor looks at the disk every five seconds, and a save carries the version it was based on.** Commands
change files too (`git merge`, a formatter, `sed -i`). When the disk changed and the learner did not, the tab follows;
when both did, the learner chooses. Considered: a live file watcher over a websocket (one more connection per learner,
for the same result).

**13. An open terminal holds no thread; checks have a few threads of their own.** A terminal waited for its shell in a
thread of its worker, for as long as it was open. Python gives a worker processors + 4 threads for all waiting work, so on
a server with 4 processors the ninth terminal froze the worker for good: no typing, no Check, no lab start. It never
showed in tests, because our computers have many processors and tests open a few terminals. The terminal's socket is read
by the event loop now, which is made for thousands of quiet connections (100 terminals on 2 workers: 0.03 s an answer).

- Checks are different: they need the processor. They run in their own small pool, one per processor and worker, and the
  others wait in line. All at once would be worse for everybody: each check has a time limit, and 30 of them sharing 4
  processors would all run into it and call right code an endless loop.
- Considered: only a bigger pool (the fault comes back with the next full classroom), and a line in Redis over all workers
  (one more moving part; a line per worker is fair enough, since connections spread over the workers).
- The same rule for database connections, of which a worker has 30: `db.give_back(session)` stands before every long wait
  (a machine's start, a setup, a check, a model's answer) and returns the connection without forgetting what was loaded.
  Considered: a larger pool (Postgres allows 100 connections in all, and the next bigger class would meet the same wall).
- `backend/tests/test_many_at_once.py` keeps it so. `tools/loadtest/` opens many terminals and presses Check for many
  learners at once, against a server that believes it has 4 processors.

**14. Before a deploy, GitHub tests every lab that differs from the live site, each on a runner of its own.** A runner promises
14 GB of disk and ends a job after 6 hours (GitHub's documentation, 24 December). The images of all labs together need more
than that, and testing them one after the other could take longer. A job lists the changed labs, and one job per lab builds
only what its image starts from. Up to 20 run at the same time, free of charge for a public repository.

- Considered: trusting the tests on the laptop alone (nobody would see that a build works only because of something that
  lies on this laptop), and a larger paid runner (money, for the same result).
- Docker and Kubernetes need Sysbox, which these runners do not have. They stay tested on the laptop only.

**15. The relay between a lab machine and the model may make 300 processes, and Docker starts it again when it ends.** The relay
(socat) makes one process per call and ends for good when it may not make another one; its own limit (`max-children`) counts
wrongly after some calls and did not help. 300 fit into 96 MB (40 MB used by 280 calls at once).

- Considered: another proxy (nginx or HAProxy: one process for all calls, but a configuration file and an image for something
  that socat does in one line), and letting machines reach the gateway directly (they have no other way out on purpose).

**16. Every coding task is tried with many right and many wrong answers, not only with ours.** A test that knows one right and
one wrong answer says little about a learner's own code: a check that looks for our variable name passes it. So somebody wrote,
for every task, answers in other styles and with other libraries, and the slips that beginners make, and pressed Check on each.
A right answer that was refused and a wrong one that passed were both treated as faults of the lab. The numbers are in the
quality report.

- What follows for a new task: judge what the program does, with values that the lesson does not show and that change from one
  Check to the next, so typed-in results do not pass; ask for work of the learner's own where the lesson promises it.
- A hint may not hold a line of the solution, also not without its last sign (`labbox validate` refuses it).
- Considered: a model that judges each answer (it costs money at every Check, it can be talked round, and it is sometimes wrong).

**17. A server keeps an idle connection open for longer than any of its clients.** uvicorn closes one after 5 seconds, and that
is also how long httpx keeps it: a question sent in that very moment failed (8 of 20). The AI gateway waits 120 seconds now
(httpx waits 5, Java 30, Go 90), the backend 130 (Caddy waits 120). Where the server is not ours, in the Preview of a learner's
own app, the client gives up first, after 2 seconds.

- Considered: trying such a request again by itself (a second save or a second paid model call is worse than an error).

**18. Quiz battles ask only the questions that make sense without their lesson, and give 20 seconds.** Two readers solved all
1,580 questions without seeing the key. 192 lean on their lesson and stay there; `labs/.quiz-not-alone.json` names them, and
`tools/authoring/quiz_alone.py` prints new questions that nobody has judged yet.

- Considered: rewriting the 192 (they are good where they stand), and letting a model sort them at run time (a list that a person
  read is cheaper and does not change its mind).

**19. In the second half of a course, tasks say what must come out, and no longer how (25 December).** Testers who knew nothing of the
repairs gave most labs "almost world class", nearly all for the same reason: the tasks follow the worked example too closely. So
each of these courses got at least one new task that states only results, in a table, with every condition that Check judges, and
two later tasks lost their steps. The way stands in the hints, from a question to nearly the whole plan.

- What it costs: more learners will open a hint, and a good learner needs 10 to 15 minutes for such a task. The first half stays as
  guided as it was, because beginners need that.
- A new task has a new starter file of its own. A TODO in a file that learners have changed would never reach them.
- Its check must be certain, not lucky. The Go task on goroutines holds the other end of the phones itself and waits for events, not
  for seconds, so answers that work only by chance were refused in 75 of 75 runs, and right ones pass on a machine five times slower.
- Considered: one big project at the end of each course (the last chapters have one, and it comes too late to practise finding a way),
  and optional challenges without a check (nobody would learn whether the answer is right).

**20. LabBox removes a container together with its nameless volumes (25 December).** The image of Postgres declares a volume, so Docker
makes a nameless one for every database container, and `docker rm` alone leaves it behind. One laptop had 5,274 of them, and the live
server collects them, too. `services.remove_for_good` removes both; named volumes and the learner's own folders are not touched.

- Considered: a nightly `docker volume prune` (it would also take what other programs on the same computer left there).

## 10 December 2026: Caddy, not nginx, carries the VS Code and Preview websockets

Decided by the owner ("go with caddy"), on this recommendation. Pre-launch item 3 (`ROADMAP.md`).

**The problem.** The Python backend relays every websocket message between the browser and the learner's machine:
each keystroke in VS Code, each message of a learner's app in Preview. With 100 learners typing, the backend spends
its time copying bytes instead of answering the API, and a slow relay is felt as typing lag.

**The choice.** The web server connects the browser straight to the learner's machine. The backend only decides, once
per connection, whether it may open and to which machine (Caddy's `forward_auth` calls `/api/proxy/auth`; the answer
carries the machine's address). Then Caddy carries the messages.

**Why Caddy rather than nginx:**

1. **Caddy is already there.** It is the site's front server on AWS: HTTPS certificates (it renews them itself), the
   security headers, the single page app, and the reverse proxy to the backend. nginx would be a second web server in
   the chain: another package to install, configure, upgrade, log and monitor, and another hop for every message.
2. **It can do the job as it is.** `forward_auth` (ask the backend, copy chosen headers from its answer), an upstream
   address taken from that header, websocket upgrades by default, and regular-expression edits of the Cookie header
   (LabBox's own cookies never reach a learner's app). nginx has the same pieces (`auth_request`,
   `auth_request_set`, `proxy_pass` with a variable), but needs a `resolver` line and its own websocket headers, and
   gives nothing Caddy lacks here.
3. **One configuration, one place.** The rules live in `deploy/aws/Caddyfile` and `Caddyfile.ide`, next to the rules
   they sit beside, and release.sh already installs and reloads them.
4. **Measured needs are small.** At most about 100 learners at once (`ROADMAP.md`, capacity target): a few hundred
   open websockets. Caddy (Go) carries that easily; nginx's lower per-connection memory does not matter at this size.

**When to look again:** if one server must carry thousands of open connections, or if a load test shows Caddy's
memory or latency as the limit, measure nginx then.

**What stays in Python, and why:**

- The Python relay itself, as the fallback: local development (Vite in front, no Caddy) and the tests use it, and the
  site keeps working if the Caddy rule is ever removed.
- VS Code's start page (the backend edits it: text sizes, the bridge script), the redirects a preview app sends, and
  the cookie filtering on ordinary page loads: these are plain requests, few and small.
- The terminal: it attaches inside the machine through the Docker API (`docker exec`), so there is no address inside
  the machine a web server could connect to.

**Safety rules that come with it:**

- Caddy deletes any machine-address header the browser sends before it asks the backend, so a learner cannot point
  the proxy at another machine; the address comes only from the backend's answer.
- The backend answers only with the address of the learner's own running machine, and only for ports the lab opens.
- Rollbacks stay safe: the Caddyfiles import the rule from the current release as `machine_ws*.caddy`, a pattern.
  A release from before the rule has no such file; Caddy then imports nothing and still starts (a missing plain import
  would stop it, and the whole site with it), and the backend's own relay carries the websockets again.
- Idle shutdown: the relay used to see typing; now the lab page tells the backend while the learner types in VS Code
  (it already hears "typing" from VS Code's bridge), so a busy machine is never stopped as idle.
