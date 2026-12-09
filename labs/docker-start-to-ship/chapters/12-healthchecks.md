:::step{type=story title="Running, but not working"}
At 05:40 the bus depot's server restarts after a power cut. Docker starts every container again. Postgres needs a few
seconds to check its files before it accepts connections; the API, starting at the same moment, tries to connect at
once, fails, and stops. Nobody is awake. At 06:00 the first buses leave, and every board in Varunpur shows "board
offline", while `docker ps` lists the web front as **Up**.

Two different gaps hide in that story:

1. **Started is not ready.** Compose's `depends_on` from chapter 11 starts the database first, but it does not wait
   until the database can answer.
2. **Running is not working.** Docker knows whether a container's process exists, not whether it does its job. A web
   front passing every request to a dead API is "Up".

**Healthchecks** close both gaps: Docker asks each container, every few seconds, "are you working?", records the
answer, and Compose can wait for "healthy" before starting what depends on it.

:::mission
Watch the API die when its database is not there, give the database, the cache and the API healthchecks, make every
service wait for what it needs to be healthy, and prove the healthcheck notices when the database goes away.
:::
:::

:::step{type=try title="An API that needs its database at start-up" file="12-healthchecks/api/app/main.py" line="37-50"}
Open `12-healthchecks/api/app/main.py`. Version 0.8 does what many real services do: when it starts, it prepares its
database (lines 40 to 47 make sure the `stops` table exists, with route 1's stops). No database, no start. And it has
a new address for whoever wants to know whether it is ready: `/health/ready` answers 200 only when both the database
and the cache answer, and 503 when they do not.

Start this chapter's Busboard (it replaces chapter 11's containers: same project name, same services), then do what
the power cut did, the hard way: stop the database and start a fresh API while it is down.

```bash run
cd /workspace/12-healthchecks
docker compose up -d --build >/dev/null 2>&1; sleep 8
docker compose stop db 2>&1 | tail -1
docker compose up -d --force-recreate --no-deps api 2>&1 | tail -1; sleep 5
docker compose ps -a --format "table {{.Service}}\t{{.State}}\t{{.Status}}"
docker compose logs api 2>&1 | grep -E "psycopg|Application startup failed" | tail -2
```

```text
 Container busboard-db-1 Stopped 
 Container busboard-api-1 Started 
SERVICE   STATE     STATUS
api       exited    Exited (3) 4 seconds ago
cache     running   Up 22 seconds
db        exited    Exited (0) 5 seconds ago
feed      running   Up 22 seconds
web       running   Up 21 seconds
psycopg.OperationalError: failed to resolve host 'db': [Errno -2] Name or service not known
ERROR:    Application startup failed. Exiting.
```

(`--no-deps` starts only `api`, not what it depends on; `--force-recreate` makes a new container.) The API could not
reach `db` and exited. And `web` is still `running`, cheerfully passing requests to nothing. Start the database
again, and look:

```bash run
docker compose start db 2>&1 | tail -1; sleep 3
docker compose ps -a --format "{{.Service}} {{.State}}" | grep api
```

```text
 Container busboard-db-1 Started 
api exited
```

The database is back; the API stays dead. Nothing will start it again. On a fast machine the race at a normal
start-up is usually won by Postgres, and that is the trap: it works every day, until the morning the server is a little
slower.

:::diagram{name="docker-start-order"}
What this chapter builds: each service starts only when the ones it needs are healthy.
:::
:::

:::step{type=concept title="Healthchecks"}
A doctor does not stop at "is the patient alive?": at every check-up they listen to whether the heart and lungs are working. A healthcheck asks a container the same question, every few seconds.

:::photo{src="/lesson-images/docker/doctor-stethoscope.webp" alt="A doctor in a white coat listening with a stethoscope to the chest of a smiling young girl sitting on an examination table" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ADoctor_uses_a_stethoscope_to_examine_a_young_patient.JPEG"}
A regular check-up: listening to how things work, not just whether they are there.
:::

A **healthcheck** is a command Docker runs inside the container, again and again. Exit code 0 means healthy, anything
else means unhealthy. It can be set in the image (`HEALTHCHECK` in a Dockerfile) or in the Compose file
(`healthcheck:`), with four timings:

| Setting | Default | Means |
|---|---|---|
| `interval` | 30 s | how often to run the check |
| `timeout` | 30 s | a check that takes longer counts as failed |
| `retries` | 3 | how many failures in a row turn a container unhealthy |
| `start_period` (`--start-period`) | 0 s | a grace time at start-up: failures in it do not count |

The container's health moves between three states, visible in `docker ps` and `docker inspect`:

| State | When |
|---|---|
| `starting` | before the first success (or while the start period lasts) |
| `healthy` | the last check passed |
| `unhealthy` | `retries` checks in a row failed |

What the check runs decides what "healthy" means. Good checks are cheap and ask the real question:

| Service | Check | Asks |
|---|---|---|
| Postgres | `pg_isready -U postgres` | does the server accept connections? |
| Redis | `redis-cli ping` | does it answer PONG? |
| Busboard API | a request to `/health/ready` | can it reach its database and cache? |

A check needs its tool inside the image. `python:3.15-slim` has no `curl`, but it has Python, and one line of
`urllib` makes a request (and exits with an error if the answer is not 2xx). Use the exec form, as for `CMD`:

```dockerfile
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=2)"]
```

**Liveness and readiness.** `/health` says "the process is alive"; `/health/ready` says "I can serve traffic now".
Kubernetes asks both separately (liveness and readiness probes, in the next course). Here, the healthcheck asks
readiness, so a Busboard API that cannot reach its database is reported unhealthy.
:::

:::step{type=task task=healthchecks title="Your turn: three healthchecks" file="12-healthchecks/api/Dockerfile" line="29-32"}
Add three healthchecks:

1. In `12-healthchecks/api/Dockerfile`, replace the TODO with the `HEALTHCHECK` above (every 5 s, timeout 3 s, 3
   retries, 10 s start period, asking `/health/ready`).
2. In `12-healthchecks/compose.yaml`, give `db` a `healthcheck:` whose `test:` is
   `["CMD", "pg_isready", "-U", "postgres"]`, with `interval: 2s` and `retries: 15`.
3. Give `cache` one with `["CMD", "redis-cli", "ping"]`, same timings.

In Compose, `test:` with `"CMD"` first is the exec form. Rebuild and start, and this time use `--wait`: `up` then
waits until every service with a healthcheck is healthy (and fails if one becomes unhealthy):

```bash run
cd /workspace/12-healthchecks
docker compose up -d --build --wait 2>&1 | tail -3
docker compose ps --format "table {{.Service}}\t{{.Status}}"
```

You will see `(healthy)` after the status of `api`, `cache` and `db`. Docker keeps the last few results:

```bash run
docker inspect -f "{{json .State.Health.Log}}" busboard-api-1 | python3 -c "import sys,json; l=json.load(sys.stdin)[-1]; print(l['ExitCode'], l['Start'][11:19])"
```

```text
0 04:20:13
```

The last check exited with 0, at 04:20:13. The usual slip: **`CMD curl ...` in the API's healthcheck.** The slim image
has no `curl`, so every check fails with "executable file not found", and the API is reported unhealthy forever while
working perfectly. Check that the tool exists in the image.

Press **Check**.
:::

:::step{type=task task=startup_order title="Your turn: wait for healthy" file="12-healthchecks/compose.yaml" line="17-38"}
`depends_on: [db, cache]` means "start those first". The long form can say **how ready** they must be:

```yaml
    depends_on:
      db: { condition: service_healthy }
      cache: { condition: service_healthy }
```

| Condition | Waits until the dependency is |
|---|---|
| `service_started` | started (what the short list means) |
| `service_healthy` | healthy, by its healthcheck |
| `service_completed_successfully` | finished with exit code 0 (for one-off jobs, chapter 13) |

In `compose.yaml`, replace the three `startup_order` TODOs and their short `depends_on` lists: `api` waits for `db` and
`cache` to be healthy, `feed` for `cache`, and `web` for `api`. Start it from nothing, and watch the order:

```bash run
cd /workspace/12-healthchecks
docker compose down -v >/dev/null 2>&1
time docker compose up -d --build --wait 2>&1 | grep -E "Healthy|Started|Waiting|Error"
```

```text
 Container busboard-cache-1 Started 
 Container busboard-cache-1 Waiting 
 Container busboard-db-1 Started 
 Container busboard-db-1 Waiting 
 Container busboard-cache-1 Healthy 
 Container busboard-db-1 Healthy 
 Container busboard-feed-1 Started 
 Container busboard-api-1 Started 
 Container busboard-api-1 Waiting 
 Container busboard-api-1 Healthy 
 Container busboard-web-1 Started 
...

real	0m10.722s
```

The database and the cache start, Compose **waits** until both are healthy, then starts the API and the feed, waits
for the API, and only then starts the web front. From an empty volume to everything working in under 11 seconds, in
the right order every time, however slow the machine.

Now prove the healthcheck is real: stop the database and time how long until the API is reported unhealthy, then
start it again:

```bash run
docker compose stop db 2>&1 | tail -1; for i in $(seq 30); do s=$(docker inspect -f "{{.State.Health.Status}}" busboard-api-1); [ "$s" = unhealthy ] && break; sleep 1; done; echo "api is $s after about $i s"
docker compose start db 2>&1 | tail -1; for i in $(seq 60); do s=$(docker inspect -f "{{.State.Health.Status}}" busboard-api-1); [ "$s" = healthy ] && break; sleep 1; done; echo "api is $s again after about $i s"
```

```text
 Container busboard-db-1 Stopped 
api is unhealthy after about 15 s
 Container busboard-db-1 Started 
api is healthy again after about 6 s
```

15 seconds: three failed checks, 5 seconds apart. Check does the same, so leave the project running.

Press **Check**.
:::

:::step{type=history title="HEALTHCHECK in Docker"}
Docker 1.12, released in July 2016, added the `HEALTHCHECK` instruction and the `healthy` and `unhealthy` states.
Compose gained `condition: service_healthy` soon after, in its 2.1 file format; the 3.x formats, written for Docker
Swarm, dropped it, and many teams went back to shell scripts that waited in a loop. The Compose Specification brought
the conditions back, and with `docker compose up --wait` (Compose v2) a script or CI job can wait for a whole system to be
healthy with one command.

:::solved
**Ask the program, not the process list.** A healthcheck turns "is it running?" into "does it work?", and start-up
order into "start when what you need actually works".
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the API's healthcheck ask `/health/ready` and not `/health`?
:::
- [ ] `/health` is slower
- [x] `/health` only proves the process answers; `/health/ready` proves it can reach the database and the cache, which is what "working" means for Busboard
- [ ] Docker requires a path with "ready" in it
:::explain
A check that always passes is worse than none: it says "healthy" while the board is offline. Ask the question whose
answer matters.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The API becomes unhealthy. What does Docker do about it, by itself?
:::
- [ ] Restarts it at once
- [x] Nothing but record it: the health shows in `docker ps`, `docker inspect` and events, and Compose's `--wait` and `service_healthy` use it
- [ ] Removes it
:::explain
Plain Docker only reports health. Restarting is a separate decision: restart policies react to a process that
**exits** (chapter 15), and orchestrators like Kubernetes do restart on a failed liveness check. Reporting honestly is
the first step.
:::
:::

:::step{type=deep-dive title="Go deeper: retries in the program, and checks that hurt"}
**Healthchecks do not replace retries.** Start-up order covers start-up. A database can also restart at 14:00, while
everything runs. Programs that talk to a network should retry with a pause, and the best ones degrade gently: the
Busboard API falls back to the timetable when Redis is away (chapter 11), instead of failing.

**Checks that cost too much.** A healthcheck runs forever, every few seconds, on every container. A check that runs a
heavy query, or calls other services, multiplies load (and can make a struggling database worse). Keep checks cheap,
and give them a timeout.

**Checks that make things worse.** If every API replica checks the database, and the database is briefly slow, every
replica turns unhealthy at once, and a load balancer that trusts health sends traffic nowhere. Production systems
often check only the program's own state for liveness, and use readiness, more carefully, for dependencies.

**Seeing health over time.** `docker events --filter event=health_status` streams every change of health, with the
container and the time: useful for an alert, or for working out when a problem began.
:::

:::step{type=recap}
You can now:

- explain why "started" is not "ready" and "running" is not "working";
- write a `HEALTHCHECK` in a Dockerfile and `healthcheck:` in Compose, with sensible timings and tools that exist in
  the image;
- read health states in `docker ps` and `docker inspect`;
- make services wait for their dependencies with `condition: service_healthy`, and wait for a whole system with
  `docker compose up --wait`;
- prove a healthcheck works by breaking its dependency.

Next, chapter 13: Postgres and Redis as real dependencies. An init script that "did nothing", a migration that runs
once, and Redis data that survives a restart.
:::
