:::step{type=story title="Running, but not working"}
At 05:40 the bus depot's server restarts after a power cut, and a start-up script runs `docker compose up -d`. Postgres
needs a few seconds to check its files before it accepts connections. The API, started at the same moment, tries to connect
at once, fails, and stops. Nobody is awake. At 06:00 the first buses leave, and every board in Varunpur shows "board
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
and the cache answer, and 503 when they do not. (It is an address for the inside. The web front on port 8080 passes only
`/api/` on to the API, and answers everything else with the board's page.)

Start this chapter's Busboard (it replaces chapter 11's containers: same project name, same services). For now you do by hand
what this chapter will automate: start the database and the cache, wait until Postgres answers, and only then start the
rest. The first build takes a minute or two:

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/12-healthchecks
docker compose up -d db cache 2>&1 | grep -E "Image|Started|rror|failed|yaml|invalid"
for i in $(seq 60); do docker compose exec db pg_isready -h 127.0.0.1 && break; sleep 1; done
docker compose up -d --build 2>&1 | grep -E "Image|Started|rror|failed|yaml|invalid"
curl -sf --retry 5 --retry-all-errors localhost:8080/api/deps; echo
```

```text
 Image redis:8.12-alpine Pulling
 Image postgres:19-alpine Pulling
 Image redis:8.12-alpine Pulled
 Image postgres:19-alpine Pulled
 Container busboard-db-1 Started
 Container busboard-cache-1 Started
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
 Image nginxinc/nginx-unprivileged:1.30-alpine Pulling
 Image nginxinc/nginx-unprivileged:1.30-alpine Pulled
 Image busboard-feed:2.0 Building
 Image busboard-api:0.8 Building
 Image busboard-feed:2.0 Built
 Image busboard-api:0.8 Built
 Container busboard-api-1 Started
 Container busboard-web-1 Started
 Container busboard-feed-1 Started
{"db":"ok","cache":"ok"}
```

Now do what the power cut did, the hard way: stop the database, and start a fresh API while it is down.

```bash run
cd /workspace/12-healthchecks
docker compose stop db 2>&1 | grep Stopped
docker compose up -d --force-recreate --no-deps api 2>&1 | grep Started
docker wait busboard-api-1
docker compose ps -a --format "table {{.Service}}\t{{.State}}\t{{.Status}}"
docker compose logs api 2>&1 | grep -E "psycopg|startup failed" | tail -2
```

```text
 Container busboard-db-1 Stopped
 Container busboard-api-1 Started
3
SERVICE   STATE     STATUS
api       exited    Exited (3) Less than a second ago
cache     running   Up About a minute
db        exited    Exited (0) 4 seconds ago
feed      running   Up 15 seconds
web       running   Up 16 seconds
api-1  | psycopg.OperationalError: failed to resolve host 'db': [Errno -5] No address associated with hostname
api-1  | ERROR:    Application startup failed. Exiting.
```

(`--no-deps` starts only `api`, not what it depends on; `--force-recreate` makes a new container. `docker wait` waits
until a container has ended, and prints its exit code: 3.) The API could not reach `db` and exited. And `web` is still
`running`, cheerfully passing requests to nothing. Start the database again, and look:

```bash run
cd /workspace/12-healthchecks
docker compose start db 2>&1 | grep Started; sleep 5
docker compose ps -a --format "{{.Service}} {{.State}}" | grep api
```

```text
 Container busboard-db-1 Started
api exited
```

The database is back; the API stays dead. Nothing will start it again. When its data is already there, Postgres usually wins
the race at a normal start-up, and that is the trap: it works every day, until the morning the server is a little slower.

:::diagram{name="docker-start-order"}
What this chapter builds: each service starts only when the ones it needs are healthy.
:::
:::

:::step{type=concept title="Healthchecks"}
A doctor does not stop at "is the patient alive?": at every check-up they listen to whether the heart and lungs are working.
A healthcheck asks a container the same question, every few seconds.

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

(There is a fifth one, `start_interval`: how often to check during the grace time, every 5 s by default.)

The container's health moves between three states, visible in `docker ps` and `docker inspect`:

| State | When |
|---|---|
| `starting` | nothing is known yet: no check has passed, and not enough have failed |
| `healthy` | a check has passed, and fewer than `retries` in a row have failed since then |
| `unhealthy` | `retries` checks in a row failed |

Watch all three on a small container. It is healthy as long as it has a file `/tmp/ok`:

```bash run
mkdir -p /tmp/lamp && cd /tmp/lamp
cat > Dockerfile <<'END'
FROM busybox:1.38
CMD ["sh", "-c", "touch /tmp/ok; sleep 1000"]
HEALTHCHECK --interval=2s --timeout=1s --retries=2 \
  CMD ["test", "-f", "/tmp/ok"]
END
docker build -q -t lamp:1 .
docker rm -f lamp
docker run -d --init --name lamp lamp:1
state() { sleep $1; docker inspect -f "$2: {{.State.Health.Status}}" lamp; }
state 0 "at once"; state 4 "after a few seconds"
docker exec lamp rm /tmp/ok;    state 6 "without the file"
docker exec lamp touch /tmp/ok; state 4 "with the file again"
docker rm -f lamp
```

```text
sha256:7c1327a24deb20814b6953d1cda1f5b2f1da991b317aa59c9da725f8fb36accb
192fca62c84e54690837497dd065b2699c6293d1f17a0a599a0805da57d0450e
at once: starting
after a few seconds: healthy
without the file: unhealthy
with the file again: healthy
lamp
```

The options with two dashes are the timings, and `CMD` behind them is the check, in the exec form as you know it from
chapter 7. In a Compose file the same check is a key of the service:

```yaml
    healthcheck:
      test: ["CMD", "test", "-f", "/tmp/ok"]
      interval: 2s
      timeout: 1s
      retries: 2
```

What the check runs decides what "healthy" means. Good checks are cheap and ask the real question:

| Service | Check | Asks |
|---|---|---|
| Postgres | `pg_isready -U postgres -h 127.0.0.1` | does the server accept connections? |
| Redis | `redis-cli ping` | does it answer PONG? |
| Busboard API | a request to `/health/ready` | can it reach its database and cache? |

Why the `-h 127.0.0.1` for Postgres? On an empty volume the image first starts a private server to set things up. That one
listens only on a socket file. Asked through the socket, `pg_isready` says yes too early; asked over the network address, it
says yes when the real server is up.

A check needs its tool inside the image. `python:3.15-slim` has no `curl`, but it has Python, and one line of `urllib`
makes a request. It ends with an error, and exit code 1, when the answer is not a success. Try both cases on the running API,
the second time without its database. (The loop waits until the API has started.)

```bash run
cd /workspace/12-healthchecks
docker compose up -d --no-deps api 2>&1 | grep Started
for i in $(seq 30); do docker compose logs api | grep "Uvicorn running" && break; sleep 1; done
ask() { docker compose exec api python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=2)" 2>&1 | tail -1; echo "exit code: ${PIPESTATUS[0]}"; }
ask
docker compose stop db 2>&1 | grep Stopped; ask
docker compose start db 2>&1 | grep Started
```

```text
 Container busboard-api-1 Started
api-1  | INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
exit code: 0
 Container busboard-db-1 Stopped
urllib.error.HTTPError: HTTP Error 503: Service Unavailable
exit code: 1
 Container busboard-db-1 Started
```

**Liveness and readiness.** `/health` says "the process is alive"; `/health/ready` says "I can serve traffic now".
Kubernetes asks both separately (it calls them liveness and readiness probes). Here, the healthcheck asks readiness, so a
Busboard API that cannot reach its database is reported unhealthy.
:::

:::step{type=task task=healthchecks title="Your turn: three healthchecks" file="12-healthchecks/api/Dockerfile" line="29-32"}
Add three healthchecks:

1. **The API**, in `12-healthchecks/api/Dockerfile`, where the TODO stands: every 5 seconds it asks itself
   `/health/ready`, with the line of Python you just tried. A check may take 3 seconds, three failures make it unhealthy, and
   it has 10 seconds of grace at the start.
2. **`db`**, in `12-healthchecks/compose.yaml`: does Postgres accept connections? Every 2 seconds, 15 retries.
3. **`cache`**, in the same file: does Redis answer? The same timings.

In the exec form the Python line is one word of the list. It holds single quotes, so it fits between double quotes as it is.

Rebuild and start, and this time use `--wait`: `up` then waits until every service with a healthcheck is healthy (and fails
if one becomes unhealthy):

```bash run
cd /workspace/12-healthchecks
docker compose up -d --build --wait 2>&1 | grep -E "Image|Healthy|rror|failed|yaml|invalid"
docker compose ps --format "table {{.Service}}\t{{.Status}}"
```

```text
 Image busboard-api:0.8 Building
 Image busboard-feed:2.0 Building
 Image busboard-feed:2.0 Built
 Image busboard-api:0.8 Built
 Container busboard-web-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
SERVICE   STATUS
api       Up 7 seconds (healthy)
cache     Up 8 seconds (healthy)
db        Up 8 seconds (healthy)
feed      Up About a minute
web       Up About a minute
```

`(healthy)` stands after the status of `api`, `cache` and `db`. (The last words of the `grep` let complaints through: about a
slip in one of your files, or a build that failed. Such a line means that the new version does not run. `false schema` in it means
that Compose knows no such key at this place: look at the spelling, and at the indentation. If you want to see everything, leave the
`| grep` part away.)

Docker keeps the last five results of every check:

```bash run
docker inspect -f '{{range .State.Health.Log}}{{.Start.Format "15:04:05"}} exit code {{.ExitCode}}{{println}}{{end}}' busboard-api-1
```

```text
23:42:00 exit code 0
23:42:06 exit code 0
23:42:11 exit code 0
23:42:16 exit code 0
23:42:21 exit code 0
```

Every check exited with 0, five seconds after the one before. When a check fails, you want to know what it said: put
`{{.Output}}` behind `{{.ExitCode}}` in the same line.

The usual slip: **`curl` in the API's healthcheck.** The slim image has no `curl`, so every check fails with
`exec: "curl": executable file not found in $PATH`, and the API is reported unhealthy forever while working perfectly. Check
that the tool exists in the image.

Press **Check**.
:::

:::step{type=task task=startup_order title="Your turn: wait for healthy" file="12-healthchecks/compose.yaml" line="17-38"}
`depends_on: [db, cache]` means "start those first". The long form can say **how ready** they must be. Here a small shop
opens only when its lamp is healthy; the lamp needs five seconds to warm up:

```bash run
mkdir -p /tmp/shop && cd /tmp/shop
cat > compose.yaml <<'END'
name: shop
services:
  lamp:
    image: busybox:1.38
    init: true
    command: sh -c "sleep 5; touch /tmp/ok; sleep 1000"
    healthcheck:
      test: ["CMD", "test", "-f", "/tmp/ok"]
      interval: 1s
      retries: 20
  door:
    image: busybox:1.38
    command: echo "the shop is open"
    depends_on:
      lamp: { condition: service_healthy }
END
time docker compose up -d 2>&1 | grep Container
docker compose logs door
docker compose down 2>&1 | grep Removed
```

```text
 Container shop-lamp-1 Creating
 Container shop-lamp-1 Created
 Container shop-door-1 Creating
 Container shop-door-1 Created
 Container shop-lamp-1 Starting
 Container shop-lamp-1 Started
 Container shop-lamp-1 Waiting
 Container shop-lamp-1 Healthy
 Container shop-door-1 Starting
 Container shop-door-1 Started

real    0m11.112s
user    0m0.071s
sys     0m0.030s
door-1  | the shop is open
 Container shop-door-1 Removed
 Container shop-lamp-1 Removed
 Network shop_default Removed
```

The list became a small map: under the name of each dependency stands its condition. `door` was created at once, and
started only when `lamp` was healthy.

| Condition | Waits until the dependency is |
|---|---|
| `service_started` | started (what the short list means) |
| `service_healthy` | healthy, by its healthcheck |
| `service_completed_successfully` | finished with exit code 0 (for one-off jobs, chapter 13) |

In `12-healthchecks/compose.yaml`, replace the three `startup_order` TODOs and the short lists under them: `api` waits until
`db` and `cache` are healthy, `feed` until `cache` is, and `web` until `api` is. Start it from nothing, with an empty volume,
and watch the order:

```bash run
cd /workspace/12-healthchecks
docker compose down -v 2>&1 | grep Removed
time docker compose up -d --build --wait 2>&1 | grep -E "Healthy|Started|Waiting|rror|failed|yaml|invalid"
```

```text
 Container busboard-web-1 Removed
 Container busboard-feed-1 Removed
 Container busboard-api-1 Removed
 Container busboard-cache-1 Removed
 Container busboard-db-1 Removed
 Volume busboard_db-data Removed
 Network busboard_default Removed
 Container busboard-db-1 Started
 Container busboard-db-1 Waiting
 Container busboard-cache-1 Started
 Container busboard-cache-1 Waiting
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-feed-1 Started
 Container busboard-api-1 Started
 Container busboard-api-1 Waiting
 Container busboard-api-1 Healthy
 Container busboard-web-1 Started
 Container busboard-cache-1 Waiting
 Container busboard-api-1 Waiting
 Container busboard-feed-1 Waiting
 Container busboard-web-1 Waiting
 Container busboard-db-1 Waiting
 Container busboard-web-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy

real    0m23.437s
user    0m0.240s
sys     0m0.085s
```

The database and the cache start, Compose **waits** until both are healthy, then starts the API and the feed, waits
for the API, and only then starts the web front. From an empty volume to everything working in 23 seconds here, in
the right order every time, on a slow machine too: the database has 15 tries, two seconds apart, to get ready.

Now prove the healthcheck is real: stop the database and count the seconds until the API is reported unhealthy, then
start it again:

```bash run
cd /workspace/12-healthchecks
until_api_is() { for i in $(seq 60); do s=$(docker inspect -f "{{.State.Health.Status}}" busboard-api-1); [ "$s" = "$1" ] && break; sleep 1; done; echo "api is $s after about $i s"; }
docker compose stop db 2>&1 | grep Stopped;   until_api_is unhealthy
docker compose start db 2>&1 | grep Started;  until_api_is healthy
```

```text
 Container busboard-db-1 Stopped
api is unhealthy after about 13 s
 Container busboard-db-1 Started
api is healthy after about 5 s
```

Three failed checks, 5 seconds apart, make about 15 seconds. Check does the same, so leave the project running.

The usual slip: **the dashes of a list in the long form**, as in `- db: { condition: service_healthy }`. Compose then refuses the
whole file and starts nothing: `services.api.depends_on.0 must be a string`. The long form is a map, like the shop's: names
with a colon, without dashes.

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
- [ ] Docker expects a path that has the word `ready` in it
- [ ] `/health` also asks the database, and that is too slow for a check
- [x] `/health` says yes even when the database is gone
:::explain
`/health` only proves that the process answers. `/health/ready` proves that it can reach the database and the cache, and
that is what "working" means for Busboard. A check that always passes is worse than none: it says "healthy" while the board
is offline. Ask the question whose answer matters.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The API becomes unhealthy. What does Docker do about it, by itself?
:::
- [x] It only records it
- [ ] It restarts the container at once
- [ ] It stops sending requests to the container
:::explain
Plain Docker only reports health: in `docker ps`, in `docker inspect` and as an event. Compose's `--wait` and
`service_healthy` read it. Restarting is a separate decision: restart policies react to a process that **exits**
(chapter 15), and orchestrators like Kubernetes do restart on a failed liveness check. Reporting honestly is the first step.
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
