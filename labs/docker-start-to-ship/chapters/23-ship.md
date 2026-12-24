:::step{type=story title="Release day"}
Twenty-three chapters ago, Busboard was one Python file in someone else's image, started with a long `docker run`,
taking ten seconds to stop, running as root, with its data in a container's own layer.

Release day is like the first run of the morning at a bus depot: everything has been checked, and the buses leave on time
because the checks were done the night before.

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
Start this chapter's Busboard and your registry, make tonight's backup, and run the checklist. It takes a minute or two: it
stops and starts the API once, and crashes the database once, to see whether they recover.

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker rm -f registry
docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3
cd /workspace/23-ship
docker compose up -d --build --wait 2>&1 | grep -E "Image|Healthy|rror"
docker compose --profile ops run --rm backup 2>&1 | tail -1
python3 release_check.py
```

```text
registry
5cd26e0210eedcbd313943225d6e5a305ae88ab1795723aa6cbca8fe3eb4290d
 Image busboard-api:1.0.0 Building
 Image busboard-feed:2.2 Building
 Image busboard-api:1.0.0 Built
 Image busboard-feed:2.2 Built
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-web-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
-rw-r--r--    1 1000     root          3271 Dec 24 01:58 busboard-20261224-015800.dump
== The image
  [PASS] under 250 MB: 179 MB
  [PASS] runs as a non-root user: 10001
  [PASS] has a HEALTHCHECK: HEALTHCHECK in the Dockerfile
  [PASS] label org.opencontainers.image.version: 1.0.0
  [FAIL] label org.opencontainers.image.source: missing
  [FAIL] label org.opencontainers.image.revision: missing
  [PASS] no secret in any layer: the feed token is absent
  ...    scanning the image
  [PASS] no fixable HIGH or CRITICAL finding: 0 found
  [FAIL] base images pinned by digest: python:3.15, python:3.15-slim
  [PASS] docker build --check clean: clean
== The stack
  [FAIL] production runs api 1.0.0 by digest: busboard-api:1.0.0, not a digest
  [PASS] db running and healthy: 1 container(s)
  [PASS] cache running and healthy: 1 container(s)
  [PASS] api running and healthy: 2 container(s)
  [PASS] feed running and healthy: 1 container(s)
  [PASS] web running and healthy: 1 container(s)
  [PASS] only web is published: web
  [PASS] db: limits and log rotation: set
  [FAIL] db: restart policy: no
  [PASS] cache: limits and log rotation: set
  [FAIL] cache: restart policy: no
  [PASS] api: limits and log rotation: set
  [FAIL] api: restart policy: no
  [PASS] feed: limits and log rotation: set
  [PASS] feed: restart policy: unless-stopped
  [PASS] web: limits and log rotation: set
  [FAIL] web: restart policy: no
  [PASS] api stops in under 3 s: 0.7 s
  ...    db is killed; does it come back?
  ...    db is still down after 15 s
  ...    db is still down after 30 s
  ...    db is still down after 45 s
  [FAIL] db comes back by itself after kill -9: still down after 45 s
  [FAIL] its data intact: no stops
  ...    restoring the newest backup
  [PASS] restore.sh restores the newest backup: restored: 6 stops
21 of 31 pass
```

21 of 31. Read the whole list: every `FAIL` names its item and what it found. They fall into two groups, which are this chapter's
two tasks: the image, and the stack.

One more thing has happened: the checklist crashed the database, and **it is still down**. In this folder `db` has no restart
policy, so nobody started it again. Until you have repaired that, start it yourself after each run of the whole list:

```bash run
cd /workspace/23-ship
docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
docker compose up -d --wait db 2>&1 | grep -E "db-1|rror"
sleep 8; docker compose ps --format "table {{.Name}}\t{{.Status}}"
```

```text
NAME                 STATUS
busboard-api-1       Up About a minute (unhealthy)
busboard-api-2       Up About a minute (unhealthy)
busboard-cache-1     Up About a minute (healthy)
busboard-db-1        Exited (137) 56 seconds ago
busboard-feed-1      Up About a minute
busboard-migrate-1   Exited (0) About a minute ago
busboard-web-1       Up About a minute
 Container busboard-db-1 Starting
 Container busboard-db-1 Started
 Container busboard-db-1 Waiting
 Container busboard-db-1 Healthy
NAME               STATUS
busboard-api-1     Up About a minute (healthy)
busboard-api-2     Up About a minute (healthy)
busboard-cache-1   Up About a minute (healthy)
busboard-db-1      Up 11 seconds (healthy)
busboard-feed-1    Up About a minute
busboard-web-1     Up About a minute
```

While the database was down, both copies of the API were `unhealthy`: their health check asks for it (chapter 12). They recovered
by themselves, some seconds after the database.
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
| production runs api 1.0.0 by digest | the file names, and the server runs, exactly what was tested and pushed | 20 |
| running and healthy; only web published | the system works, through one door | 10, 12 |
| limits, log rotation, restart policies | a failure stays small and heals itself | 15, 16 |
| stops in under 3 s | signals reach the program | 7 |
| db comes back after kill -9, data intact | crashes and data survive | 4, 15 |
| restore.sh works | the backup is real | 22 |

One detail in "db comes back": the checklist crashes Postgres from **outside** Docker, with
`docker run --rm --pid=host busybox:1.38 kill -9 PID`, a container that shares the machine's process list (chapter 1's
namespaces) and kills the database's process directly. Why not `docker kill`? Because Docker treats `docker kill` as a
stop you asked for, and `unless-stopped` respects your wish: the database would stay down, which is right for a
person, and useless for testing a crash.
:::

:::step{type=task task=release_image title="Your turn: a releasable image" file="23-ship/api/Dockerfile" line="1-36"}
Fix the image items:

1. **Pin the bases.** Both `FROM` lines in `23-ship/api/Dockerfile` that fetch an image get its digest, behind the tag (chapter 2).
   A pinned line looks like this: `FROM busybox:1.38@sha256:850f8d5d...`, with all 64 characters. Fetch both images and read
   their digests:

```bash run
docker pull -q python:3.15; docker pull -q python:3.15-slim
docker image inspect -f '{{index .RepoDigests 0}}' python:3.15 python:3.15-slim
```

```text
docker.io/library/python:3.15
docker.io/library/python:3.15-slim
python@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
```

2. **Labels.** The image should say where its code is, and from which commit it was built. The standard names are
   `org.opencontainers.image.source` and `org.opencontainers.image.revision`. Do it as the version label does it: each value comes
   in as a build argument, `SOURCE` and `REVISION`, and is `unknown` when nobody gives one.
3. **Their values.** In `compose.yaml`, `api`'s build gives both arguments: `SOURCE` is the code's address,
   `https://git.varunpur-citybus.example/busboard`. `REVISION` is the Git commit in a real pipeline; here it is `1.0.0-release`.

Rebuild, and run the image part of the checklist. It is quick, and leaves the database alone:

```bash run
cd /workspace/23-ship
docker compose build api 2>&1 | grep -E "Image|rror"
python3 release_check.py image
```

```text
 Image busboard-api:1.0.0 Building
 Image busboard-api:1.0.0 Built
== The image
  [PASS] under 250 MB: 179 MB
  [PASS] runs as a non-root user: 10001
  [PASS] has a HEALTHCHECK: HEALTHCHECK in the Dockerfile
  [PASS] label org.opencontainers.image.version: 1.0.0
  [PASS] label org.opencontainers.image.source: https://git.varunpur-citybus.example/busboard
  [PASS] label org.opencontainers.image.revision: 1.0.0-release
  [PASS] no secret in any layer: the feed token is absent
  ...    scanning the image
  [PASS] no fixable HIGH or CRITICAL finding: 0 found
  [PASS] base images pinned by digest: all pinned
  [PASS] docker build --check clean: clean
10 of 10 pass
```

The usual slip: **a label without its `ARG`.** An argument exists only in the stage that declares it (chapter 8). Without
`ARG SOURCE` in the runtime stage, `$SOURCE` is empty, and the label too. `docker build --check api` finds it: `Usage of undefined
variable '$SOURCE'`.

Press **Check**.
:::

:::step{type=task task=release_stack title="Your turn: a releasable stack" file="23-ship/compose.yaml" line="1-5"}
Fix the stack items:

1. **Restart policies.** `db`, `cache`, `api` and `web` come back after a crash and after a reboot, as `feed` does already.
2. **The registry.** The image you have just built, `busboard-api:1.0.0`, goes to your registry as
   `localhost:5000/busboard-api:1.0.0`. (There may be a 1.0.0 from chapter 20 already. Yours replaces it. In a real team a release tag
   is never pushed twice; this would be 1.0.1.)
3. **Production by digest.** `compose.prod.yaml` names that image by its digest, and builds nothing (chapter 20).

Start it the production way, with both files, and run the whole checklist:

```bash run
cd /workspace/23-ship
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait 2>&1 | grep -E "Healthy|rror"
time python3 release_check.py
```

```text
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-api-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-web-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
== The image
  [PASS] under 250 MB: 179 MB
  [PASS] runs as a non-root user: 10001
  [PASS] has a HEALTHCHECK: HEALTHCHECK in the Dockerfile
  [PASS] label org.opencontainers.image.version: 1.0.0
  [PASS] label org.opencontainers.image.source: https://git.varunpur-citybus.example/busboard
  [PASS] label org.opencontainers.image.revision: 1.0.0-release
  [PASS] no secret in any layer: the feed token is absent
  ...    scanning the image
  [PASS] no fixable HIGH or CRITICAL finding: 0 found
  [PASS] base images pinned by digest: all pinned
  [PASS] docker build --check clean: clean
== The stack
  [PASS] production runs api 1.0.0 by digest: localhost:5000/busboard-api@sha256:2b61d2ba556a2c6166c923c73ae0c6133a363ca76beec43fdf4b777f97642730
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
  ...    db is killed; does it come back?
  [PASS] db comes back by itself after kill -9: back
  [PASS] its data intact: 6 stops
  ...    restoring the newest backup
  [PASS] restore.sh restores the newest backup: restored: 6 stops
31 of 31 pass: ship it.

real    0m22.416s
user    0m1.054s
sys     0m0.823s
```

**31 of 31. Ship it.** Check runs its own copy of the same list (it does not trust `release_check.py`, which you could
edit).

The usual slip: **a new image, an old digest.** Every rebuild that changes something gives the image another digest. Push it again,
and copy the new digest into `compose.prod.yaml`; the list says when the two do not fit.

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

And the habits underneath, which outlast any tool: measure before you believe (the 10-second stop, the 1.17 GB image,
the 8-times-slower emulation); read the real output, not what a guide says it should be (Postgres 18's new path,
Docker 29's missing `IPAddress`, the init script that was skipped); and prove things by breaking them (the leak, the
crash, the restore).
:::

:::step{type=concept title="What Docker alone does not do"}
Everything Busboard does now happens on **one machine**. What happens when the depot's server dies? When Busboard
needs ten copies across three servers, placed where there is room, replaced a few at a time while the others keep serving,
and more of them at rush hour? When a container looks alive but is stuck, and someone must restart it at night?

That is **orchestration**, and the standard tool for it is **Kubernetes**. It runs the same images, with the same
health checks (as readiness and liveness probes), the same limits (as requests and limits), the same secrets (as
Secrets), the same logs, across a cluster of machines. Its updates go step by step: by default at most a quarter of the copies is
missing at any time, and when a new version never gets ready, the update stops there and the old copies keep serving. (Going back
is then a command, `kubectl rollout undo`; Kubernetes does not do it by itself.) Nothing you learned here is thrown away: every
item on the release checklist is still required there.

That is the natural next step after this course. LabBox has a course for it, **Kubernetes from zero**: a real one-node cluster in
your own machine, with the same Busboard.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the grader run its own copy of the release checklist instead of running your `release_check.py`?
:::
- [ ] Its copy is faster, because it leaves out the slow items
- [x] You could have changed yours
- [ ] A Python file cannot run twice at the same time
:::explain
A check that you can edit proves nothing to someone else. The same holds at work: CI runs the gate, not the developer's laptop, and the gate's definition is reviewed like code.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A teammate asks why the release uses a digest when `busboard-api:1.0.0` "is already a fixed version". What do you say?
:::
- [x] Someone can push another image under that tag
- [ ] Docker pulls an image by its digest much faster than by its tag
- [ ] A tag with three numbers stops working after some time
:::explain
A tag is a promise that anyone with push rights can break. A digest names exact bytes. Chapter 2's lesson, at release time: tags
are for people, digests are for machines that must run exactly what was tested.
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
