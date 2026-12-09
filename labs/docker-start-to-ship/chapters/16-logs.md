:::step{type=story title="A complaint at 08:12"}
A passenger complains: at the railway station, at about 08:12, the board showed route 4 arriving in 3 minutes, and
the bus came 20 minutes later. Was the board wrong, or the bus late?

To answer, someone must find, among thousands of lines from five services, the request the station's screen made at
08:12, what the API answered, and how long it took. With the API's current logs, that means reading text by eye.
With logs that a program can search ("every request to `/api/arrivals` between 08:10 and 08:15 slower than 100 ms"),
it is one query.

And a second problem waits on every server: logs are written to disk, and by default Docker keeps a container's logs
**for ever**. Servers fill their disks with logs, and when a disk is full, databases stop.

:::mission
Read Busboard's logs the way Docker keeps them, switch the API to structured JSON logs with a request id, and put a
size limit on every service's logs.
:::
:::

:::step{type=concept title="How Docker keeps logs"}
A container's program writes to its **standard output and standard error**, and nothing more. Docker collects both,
through a **logging driver**, and `docker logs` (or `docker compose logs`) reads them back. The program never opens a
log file. This is the Twelve-Factor rule again (chapter 8): "treat logs as event streams".

Which driver, and with what limits? Start this chapter's Busboard and ask:

```bash run
cd /workspace/16-logs
docker compose up -d --build --wait >/dev/null 2>&1
docker info --format "{{.LoggingDriver}}"; cat /etc/docker/daemon.json | grep -A1 log-
docker inspect -f "{{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}} {{.LogPath}}" busboard-api-1
```

```text
json-file
  "log-driver": "json-file",
  "log-opts": {"max-size": "5m", "max-file": "2"},
  "features": {"containerd-snapshotter": false}
json-file {"max-file":"2","max-size":"5m"} /var/lib/docker/containers/293687c96f103287b216defecd12058637cc45783f6a6033a5ce21a4b59483ac/293687c96f103287b216defecd12058637cc45783f6a6033a5ce21a4b59483ac-json.log
```

The driver is **json-file**: one file per container, under `/var/lib/docker/containers/`, every line wrapped in a small
JSON record with the time and the stream. This machine's Docker was set up with `max-size` and `max-file` in its
`/etc/docker/daemon.json`, so it keeps at most two files of 5 MB per container.

**That is not Docker's default.** On a freshly installed Docker Engine, json-file has no limits: a container's log
grows until it is removed, or the disk is full. A debug message in a loop can write gigabytes a day. Many first
production incidents with Docker are exactly that. Never rely on the server being set up for you: put the limits in
your Compose file, where they travel with the project.

| Driver | Keeps | Rotation by default | `docker logs` works |
|---|---|---|---|
| `json-file` | JSON lines in a file | **no** (unless the daemon sets it) | yes |
| `local` | a compact, compressed format | yes (5 files of 20 MB) | yes |
| `journald`, `syslog` | the machine's own log system | that system's | `journald` only |
| `awslogs`, `gcplogs`, `fluentd`, ... | sent straight to a log service | the service's | mostly not |
:::

:::step{type=try title="Reading logs"}
Ask the board for arrivals, tagging the request with an id of your own, and read the API's last lines:

```bash run
curl -s -H "X-Request-ID: stn-0001" localhost:8080/api/arrivals >/dev/null
docker compose logs api --no-log-prefix | tail -3
```

```text
INFO: stops table ready
INFO: Application startup complete.
INFO: GET /api/arrivals 200 1.7 ms id=stn-0001
```

Version 0.9 of the API writes one line per request: method, path, status, time taken, and a **request id** (from the
`X-Request-ID` header if the caller sent one, otherwise a new one; it is also sent back in the response). Useful to a
person, awkward for a program: to find slow requests you would have to cut the text apart.

The commands you will use every day:

| Command | Shows |
|---|---|
| `docker compose logs api` | one service's whole log, each line prefixed with its container |
| `--no-log-prefix` | without the prefix |
| `-f` | keeps following new lines |
| `--tail 50` | only the last 50 lines |
| `--since 10m` / `--until 2026-12-09T08:15:00` | a window of time |
| `-t` | Docker's own timestamp on every line |
:::

:::step{type=concept title="Structured logs"}
A **structured log** line is data, not prose: one JSON object per line, with fixed field names.

```json
{"time": "2026-12-09T04:51:26", "level": "info", "msg": "request", "method": "GET", "path": "/api/arrivals", "status": 200, "ms": 1.7, "request_id": "stn-0002"}
```

Every log tool (Loki, Elasticsearch, CloudWatch, and `jq` or Python on your own machine) can filter, count and
graph that without guessing. The rules that make it work:

- **one event, one line**: no multi-line messages split across lines;
- **the same names everywhere**: `level`, `msg`, `request_id`, in every service;
- **ids that cross services**: the same request id in nginx's log and the API's log ties them together;
- **no secrets, no personal data**: logs are copied, kept and read widely.

Busboard's API can already write that; `app/main.py` switches with one environment variable, `LOG_FORMAT=json`
(lines 42 to 65 of `api/app/main.py` hold the switch and the formatter).
:::

:::step{type=task task=json_logs title="Your turn: JSON logs" file="16-logs/compose.yaml" line="55"}
In `16-logs/compose.yaml`, replace the `json_logs` TODO under `api` with an `environment:` that sets `LOG_FORMAT` to
`json`. Apply it, send two requests, and read the lines:

```bash run
cd /workspace/16-logs
docker compose up -d --wait >/dev/null 2>&1
curl -s -H "X-Request-ID: stn-0002" localhost:8080/api/arrivals >/dev/null; curl -s -o /dev/null localhost:8080/api/stops
docker compose logs api --no-log-prefix | tail -3
```

```text
{"time": "2026-12-09T04:51:22", "level": "info", "msg": "Application startup complete."}
{"time": "2026-12-09T04:51:26", "level": "info", "msg": "request", "method": "GET", "path": "/api/arrivals", "status": 200, "ms": 1.7, "request_id": "stn-0002"}
{"time": "2026-12-09T04:51:26", "level": "info", "msg": "request", "method": "GET", "path": "/api/stops", "status": 200, "ms": 8.8, "request_id": "f73503bcf3794d6d"}
```

Now a program can answer questions. The station's request, by its id:

```bash run
docker compose logs api --no-log-prefix | grep stn-0002 | python3 -c "import sys,json; l=json.loads(sys.stdin.readline()); print(l['status'], l['ms'], 'ms', l['path'])"
docker compose logs web --no-log-prefix | grep arrivals | tail -1
```

```text
200 1.7 ms /api/arrivals
10.251.0.1 - - [09/Dec/2026:04:51:26 +0000] "GET /api/arrivals HTTP/1.1" 200 563 "-" "curl/8.5.0" "-"
```

The API took 1.7 ms; nginx's own log shows the same request arriving at 04:51:26. (nginx passes the caller's
`X-Request-ID` header on to the API untouched.)

One honest detail: in development, the first lines of the API's log are still plain text,

```text
INFO:     Will watch for changes in these directories: ['/app']
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
INFO:     Started reloader process [1] using StatReload
```

because `--reload` (from `compose.override.yaml`) starts a supervisor process that speaks before the app, and its
JSON formatter, are loaded. Production runs without it, and every line is JSON.

Press **Check**.
:::

:::step{type=task task=log_rotation title="Your turn: logs with a size limit" file="16-logs/compose.yaml" line="8-9"}
Give every service the same logging setting, written once. YAML has **anchors**: `&name` labels a block, `*name`
refers to it, and `<<: *name` merges it into a mapping. Compose ignores any top-level key that starts with `x-`, so
that is where shared blocks live:

```yaml
x-logging: &logging
  logging:
    driver: local
    options:
      max-size: 10m
      max-file: "3"
```

Then, in each of the five services (`db`, `cache`, `api`, `feed`, `web`), add the line `<<: *logging`. Replace the
`log_rotation` TODO with the block above. (`max-file` is in quotes because Docker wants the option as text.) Apply it:

```bash run
cd /workspace/16-logs
docker compose up -d --wait >/dev/null 2>&1
docker inspect -f "{{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}}" busboard-api-1 busboard-db-1
```

```text
local {"max-file":"3","max-size":"10m"}
local {"max-file":"3","max-size":"10m"}
```

At most 30 MB of logs per service, compressed, whatever happens. `docker compose logs` works exactly as before. One
block, five services: change the size once, and every service follows.

The usual slip: **the anchor defined after it is used.** YAML reads top to bottom, so `x-logging: &logging` must come
before the first `<<: *logging`; otherwise `docker compose config` stops with an error about an unknown anchor.

Press **Check**.
:::

:::step{type=history title="From syslog to log streams"}
The word itself comes from ships. Every watch, an officer wrote the time, the wind, the course and what happened into the ship's log, a record of events in order that nobody could argue with later. Here, a gale hour by hour.

:::photo{src="/lesson-images/docker/ship-log-hms-nimrod.webp" alt="A page of a ship's log printed in small type: entries by the hour about strong gales, sails reefed and a heavy sea" credit="Samuel Sparshott (died 1851)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ALog_of_HMS_Nimrod_13-15_January_1827_%281%29.JPG"}
From the log of HMS Nimrod, a Royal Navy ship of the early 1800s: events in order, with their times.
:::

In the early 1980s, Eric Allman at the University of California, Berkeley, wrote **syslog** as part of the Sendmail
mail server: programs sent short messages with a severity level ("err", "warning", "info") to one daemon that decided
where to keep them. The levels you see today, `info` and `error` among them, come from there.

As systems spread over many machines, logs moved off them: collectors gathered every machine's lines into one
searchable store. Docker started with one driver, json-file, and added others; the compact `local` driver, with
rotation built in, arrived in 2018. Structured JSON lines became the norm because machines, not people, now read most
logs first.

:::solved
**Write events, not essays; and never let them fill the disk.** One JSON object per line, sent to standard output,
kept with a size limit, shipped to a store that can search it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A teammate's service writes its logs to `/var/log/app.log` inside its container. What goes wrong?
:::
- [ ] Nothing: the file works the same
- [x] `docker logs` shows nothing, the file grows in the container's writable layer with no rotation, and it disappears when the container is replaced
- [ ] Docker refuses to start the container
:::explain
Docker only sees standard output and standard error. Point the program's logging there (most frameworks can), or link
the log file to `/dev/stdout`, as the official nginx image does.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does every log line carry a request id?
:::
- [ ] To make lines longer
- [x] To follow one request through every service it touched (nginx, the API, later a worker), by searching for one value
- [ ] Docker needs it to rotate logs
:::explain
With five services and thousands of requests a minute, time alone does not tie lines together. An id passed from
service to service does. Tracing systems (OpenTelemetry) take the same idea further, with timings for every step.
:::
:::

:::step{type=deep-dive title="Go deeper: daemon defaults, shipping logs and log levels"}
**Set the default on every server.** `/etc/docker/daemon.json` with `"log-driver": "local"` (or json-file with
`log-opts` limits) makes every new container safe, whatever its Compose file says. Changing it affects only containers
created afterwards.

**Shipping logs off the machine.** A collector container (Fluent Bit, Vector, Promtail, the OpenTelemetry Collector)
reads the log files, or receives logs from a driver, and sends them to a central store, keeping them after the
containers and even the machine are gone. Keep a local driver that `docker logs` can read, so the newest lines are
always at hand.

**Levels are a dial.** `debug` in development, `info` in production, `warning` for a noisy library: read the level from
the environment (`LOG_LEVEL`), like everything else, so you can turn it up during an incident without a new build.

**What not to log.** Passwords, tokens, full card or phone numbers: once written, logs are copied to many places and
kept for months. Busboard logs a request's path and timing, never its contents.
:::

:::step{type=recap}
You can now:

- explain how Docker collects logs from standard output and standard error through a logging driver;
- read logs with `docker compose logs`, `--no-log-prefix`, `-f`, `--tail` and `--since`;
- explain why Docker's default json-file driver can fill a disk, and check what a machine is configured to do;
- switch a service to structured JSON logs with a request id, and query them;
- set the `local` driver with rotation for every service, once, with a YAML anchor and `x-logging`.

Next, chapter 17: locking the container down. A non-root user, a read-only file system, no capabilities, and a
surprising lesson about the `docker` group.
:::
