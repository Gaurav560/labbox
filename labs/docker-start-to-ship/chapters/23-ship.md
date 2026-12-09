:::step{type=story title="Release day"}
Twenty-three chapters ago, Busboard was one Python file in someone else's image, started with a long `docker run`,
taking ten seconds to stop, running as root, with its data in a container's own layer.

Release day is like the first run of the morning at a bus depot: everything has been checked, and the buses leave on time because the checks were done the night before.

:::photo{src="/lesson-images/docker/bus-depot-mumbai.webp" alt="A bus depot in Mumbai on a grey morning, red city buses parked in a row under trees, apartment buildings behind" credit="AroundTheGlobe" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ATardeo_Bus_Depot%2C_Mumbai.jpg"}
Tardeo bus depot, Mumbai.
:::

Today it ships as release 1.0 to the depot's server. Before a release, a platform team goes down a checklist. Not
because they distrust the developers, but because a checklist catches the one thing everyone forgot. Busboard's is in
`23-ship/release_check.py`: the same items this course's own checks use, every one of them something you learned to do.

A few things are still missing in this chapter's folder (a teammate prepared it in a hurry). Your job is the job of
every release: run the checklist, read what fails, fix it, run it again, until it is green.

:::mission
Run Busboard's release checklist, fix the image (labels, pinned bases) and the stack (restart policies, production by
digest) until all 31 items pass, and ship Busboard 1.0.
:::
:::

:::step{type=try title="Run the checklist" file="23-ship/release_check.py" line="1-4"}
Start this chapter's Busboard with the registry from chapter 20, make tonight's backup, and run the checklist (it takes
about a minute: it stops and starts the API once, and crashes the database once, to prove they recover):

```bash run
cd /workspace/23-ship
docker start registry 2>/dev/null || docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3
docker compose up -d --build --wait >/dev/null 2>&1
docker compose --profile ops run --rm backup >/dev/null 2>&1
python3 release_check.py
```

When this lesson was written, it ended like this:

```text
  [PASS] feed: limits and log rotation: set
  [PASS] feed: restart policy: unless-stopped
  [PASS] web: limits and log rotation: set
  [FAIL] web: restart policy: no
  [PASS] api stops in under 3 s: 0.4 s
  [FAIL] db comes back by itself after kill -9: still down after 45 s
  [FAIL] its data intact: no stops
  [PASS] restore.sh restores the newest backup: restored: 6 stops
20 of 31 pass
```

Twenty of thirty-one. Read the whole list: every `FAIL` names its item and what it found. They fall into two groups,
which are this chapter's two tasks: the image, and the stack.
:::

:::step{type=concept title="What each item proves"}
The checklist is the course, in one page:

| Item | Proves | Chapter |
|---|---|---|
| under 250 MB | multi-stage build, slim base, a `.dockerignore` | 5, 9 |
| non-root user, HEALTHCHECK | locked down; Docker can tell whether it works | 17, 12 |
| version, source and revision labels | anyone can tell what this image is and where it came from | 8 |
| no secret in any layer | the token never touched an image | 18 |
| no fixable HIGH or CRITICAL finding | known vulnerabilities removed | 19 |
| base images pinned by digest | the build uses exactly the bases that were reviewed | 2 |
| `docker build --check` clean | the Dockerfile has none of BuildKit's warnings (exec form, ...) | 7 |
| production runs api by digest | the server runs exactly what was tested and pushed | 20 |
| running and healthy; only web published | the system works, through one door | 10, 12 |
| limits, log rotation, restart policies | a failure stays small and heals itself | 15, 16 |
| stops in under 3 s | signals reach the program | 7 |
| db comes back after kill -9, data intact | crashes and data survive | 4, 15 |
| restore.sh works | the backup is real | 22 |

One detail in "db comes back": the checklist crashes Postgres from **outside** Docker, with
`docker run --rm --pid=host busybox:1.37 kill -9 PID`, a container that shares the machine's process list (chapter 1's
namespaces) and kills the database's process directly. Why not `docker kill`? Because Docker treats `docker kill` as a
stop you asked for, and `unless-stopped` respects your wish: the database would stay down, which is right for a
person, and useless for testing a crash.
:::

:::step{type=task task=release_image title="Your turn: a releasable image" file="23-ship/api/Dockerfile" line="1-36"}
Fix the image items. Three TODOs:

1. **Pin the bases.** In `23-ship/api/Dockerfile`, write each `FROM` with its digest. Pull both bases, read their
   digests, and add `@sha256:...` after the tag (as in chapter 2's `pins.txt`):

```bash run
docker pull -q python:3.15; docker pull -q python:3.15-slim
docker image inspect -f '{{index .RepoDigests 0}}' python:3.15 python:3.15-slim
```

   The result looks like this (your digests will differ):

```text
FROM python:3.15@sha256:53c23e1694e2079144ccbbf3906a1a0738c9ee86afbd16cf82196aa4275f2a5e AS builder
FROM python:3.15-slim@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381 AS runtime
```

2. **Labels.** In the runtime stage, under the version label, declare `ARG SOURCE=unknown` and `ARG REVISION=unknown`
   and record them as `org.opencontainers.image.source` and `org.opencontainers.image.revision`.
3. **Their values.** In `compose.yaml`, give `api`'s build two more arguments: `SOURCE` (the code's address, here
   `https://git.varunpur-citybus.example/busboard`) and `REVISION` (in a real pipeline, the Git commit; here
   `1.0.0-release`). `args:` becomes a mapping on several lines.

Rebuild and run the checklist again: all ten image items should pass.

```bash run
cd /workspace/23-ship
docker compose build -q api && python3 release_check.py | head -12
```

Press **Check**.
:::

:::step{type=task task=release_stack title="Your turn: a releasable stack" file="23-ship/compose.yaml" line="1-5"}
Fix the stack items:

1. **Restart policies.** In `compose.yaml`, give `db`, `cache`, `api` and `web` `restart: unless-stopped`, as `feed`
   already has.
2. **Push 1.0.0.** Tag `busboard-api:1.0.0` as `localhost:5000/busboard-api:1.0.0` and push it; note its digest.
3. **Production by digest.** In `compose.prod.yaml`, replace the TODO with `image:` set to
   `localhost:5000/busboard-api@` and that digest, and `build: !reset null` (chapter 20).
4. **Start it the production way**, with both files, and run the whole checklist:

```bash run
cd /workspace/23-ship
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait >/dev/null 2>&1
time python3 release_check.py
```

```text
== The image
  [PASS] under 250 MB: 203 MB
  [PASS] runs as a non-root user: 10001
  [PASS] has a HEALTHCHECK: HEALTHCHECK in the Dockerfile
  [PASS] label org.opencontainers.image.version: 1.0.0
  [PASS] label org.opencontainers.image.source: https://git.varunpur-citybus.example/busboard
  [PASS] label org.opencontainers.image.revision: 1.0.0-release
  [PASS] no secret in any layer: the feed token is absent
  [PASS] no fixable HIGH or CRITICAL finding: 0 found
  [PASS] base images pinned by digest: all pinned
  [PASS] docker build --check clean: clean
== The stack
  [PASS] production runs api 1.0.0 by digest: localhost:5000/busboard-api@sha256:1ea04bde6e180a5a7bedf227036871ab184e03cd81a78e24791347e842b0f016
  [PASS] db running and healthy: 1 container(s)
  [PASS] cache running and healthy: 1 container(s)
  [PASS] api running and healthy: 2 container(s)
  [PASS] feed running and healthy: 1 container(s)
  [PASS] web running and healthy: 1 container(s)
  [PASS] only web is published: web
  [PASS] db: limits and log rotation: set
  [PASS] db: restart policy: unless-stopped
  [PASS] cache: limits and log rotation: set
  [PASS] cache: restart policy: unless-stopped
  [PASS] api: limits and log rotation: set
  [PASS] api: restart policy: unless-stopped
  [PASS] feed: limits and log rotation: set
  [PASS] feed: restart policy: unless-stopped
  [PASS] web: limits and log rotation: set
  [PASS] web: restart policy: unless-stopped
  [PASS] api stops in under 3 s: 0.4 s
  [PASS] db comes back by itself after kill -9: back
  [PASS] its data intact: 6 stops
  [PASS] restore.sh restores the newest backup: restored: 6 stops
31 of 31 pass: ship it.
```

**31 of 31. Ship it.** Check runs its own copy of the same list (it does not trust `release_check.py`, which you could
edit).

Press **Check**.
:::

:::step{type=concept title="What you can now do"}
Look at what you built, and what you can now do at work:

| You can | Because you have |
|---|---|
| explain what a container really is, and debug one that will not work | namespaces, cgroups, layers, the four-command routine (Part 1) |
| build small, fast, cached, tested images that stop cleanly | Dockerfiles, the cache, PID 1, configuration, multi-stage builds (Part 2) |
| run a whole system on one machine, healthy, in order, with real data stores and a fast dev loop | networks, Compose, healthchecks, migrations, Watch (Part 3) |
| run it like production | limits, restarts, logs, lock-down, secrets, scanning (Part 4) |
| ship it | registries, digests, Bake and platforms, replicas, backups, a release checklist (Part 5) |

And the habits underneath, which outlast any tool: measure before you believe (the 10-second stop, the 1.18 GB image,
the 14-times-slower emulation); read the real output, not what a guide says it should be (Postgres 18's new path,
Docker 29's missing `IPAddress`, the init script that was skipped); and prove things by breaking them (the leak, the
crash, the restore).
:::

:::step{type=concept title="What Docker alone does not do"}
Everything Busboard does now happens on **one machine**. What happens when the depot's server dies? When Busboard
needs ten copies across three servers, placed where there is room, replaced one at a time with automatic rollback,
scaled up at rush hour? When a container is healthy-looking but stuck, and someone must restart it at night?

That is **orchestration**, and the standard tool for it is **Kubernetes**. It runs the same images, with the same
health checks (as readiness and liveness probes), the same limits (as requests and limits), the same secrets (as
Secrets), the same logs, across a cluster of machines. Nothing you learned here is thrown away: every item on the
release checklist is still required there.

That is the natural next step after this course. LabBox's Kubernetes course, in preparation, runs a real one-node
cluster in your machine and starts from the very `busboard-api:1.0.0` image you just shipped.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the grader run its own copy of the release checklist instead of running your `release_check.py`?
:::
- [ ] Its copy is faster
- [x] A check you can edit cannot prove anything to someone else; independent verification is the point of a release gate
- [ ] Python files cannot be run twice
:::explain
The same holds at work: CI runs the gate, not the developer's laptop, and the gate's definition is reviewed like code.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A teammate asks why the release uses a digest when `busboard-api:1.0.0` "is already a fixed version". What do you say?
:::
- [ ] There is no difference
- [x] A tag is a promise anyone with push rights can break, by pushing something else under it; a digest names exact bytes and cannot be broken
- [ ] Digests are shorter
:::explain
Chapter 2's lesson, at release time: tags are for people, digests are for machines that must run exactly what was
tested.
:::
:::

:::step{type=recap}
You can now ship a containerised service the way a platform team expects, and explain every step:

- containers as processes with namespaces and cgroups; images as layers; debugging; volumes;
- Dockerfiles, the build cache, PID 1 and signals, configuration, multi-stage builds;
- networks, Compose, healthchecks and start order, migrations, Redis persistence, the development loop;
- limits and restarts, structured and rotated logs, lock-down, secrets, scanning and SBOMs;
- registries and digests, Bake and multi-platform images, replicas, backups proven by restores;
- and a release checklist, green: Busboard 1.0, shipped.

Thank you for building it.
:::
