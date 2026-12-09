:::step{type=story title="The leak comes back"}
Part 4 is about the difference between "it runs on my machine" and "it runs at the depot, unattended, for months".

Remember chapter 1's story: a feed worker that kept every GPS position it ever saw, and took the whole server down at
three in the morning. That bug has come back. Not on purpose: an old branch was merged, and the worker leaks again.
This time, though, Busboard runs in containers, and you can decide in advance what happens when (not if) something
goes wrong:

- a leaking or runaway container must not be able to take memory, CPU or processes from the others: **limits**;
- a container that dies must come back without anyone being woken up: **restart policies**.

Today the leak will happen, live, and the board will barely notice.

:::mission
Put limits on every service, give the feed worker a restart policy, then switch the leak on and watch the kernel stop
it and Docker bring the worker back while the board keeps running.
:::
:::

:::step{type=concept title="Limits in Compose"}
Every home's circuit breaker panel does for wires what limits do for containers: a fault on one circuit trips only that circuit's breaker, and the rest of the house keeps its power.

:::photo{src="/lesson-images/docker/circuit-breaker-panel.webp" alt="An open grey electrical panel with two columns of black circuit breakers, each labelled" credit="BrokenSphere" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AEaton_circuit_breaker_panel_open.JPG"}
A circuit breaker panel: a fault trips one breaker, not the whole house.
:::

Chapter 1 set limits with `docker run`. In Compose they are keys on each service:

| Compose key | `docker run` option | Kernel file |
|---|---|---|
| `mem_limit: 64m` | `--memory 64m` | `memory.max` |
| `cpus: 0.5` | `--cpus 0.5` | `cpu.max` |
| `pids_limit: 200` | `--pids-limit 200` | `pids.max` |

How big? Measure, then add room. `docker stats` shows what each service really uses; a limit about twice the normal
use, rounded, is a sane start. Too tight, and a busy hour kills a healthy service; too loose, and the limit protects
nothing.

Some programs also need telling about their limit: Postgres sizes its caches from its configuration, Java from the
container's limit (modern versions read it), and Node.js has its own heap limit. A limit the program does not know
about is a limit it will hit by surprise.

Compose also accepts limits under `deploy: resources: limits:` (the form Docker Swarm used); both work in today's
Compose. The short keys are used here.
:::

:::step{type=task task=limits_everywhere title="Your turn: a ceiling for everyone" file="15-restarts-limits/compose.yaml" line="9-10"}
In `15-restarts-limits/compose.yaml`, give every one of the five services (`db`, `cache`, `api`, `feed`, `web`) three
keys: `mem_limit`, `cpus: 0.5` and `pids_limit: 200`. Memory: `db` 256m, `cache` 64m, `api` 256m, `feed` 64m, `web`
32m. Delete the TODO. (The `migrate` job and `adminer` may stay without limits: one runs for a second, the other only
on request.)

Start this chapter's Busboard and look at what each service uses against its limit:

```bash run
cd /workspace/15-restarts-limits
docker compose up -d --build --wait >/dev/null 2>&1
docker stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}\t{{.PIDs}}"
```

```text
NAME               MEM USAGE / LIMIT   CPU %     PIDS
busboard-web-1     20.16MiB / 32MiB    0.00%     17
busboard-api-1     89.24MiB / 256MiB   0.13%     4
busboard-feed-1    26.66MiB / 64MiB    0.07%     2
busboard-db-1      40.23MiB / 256MiB   0.01%     8
busboard-cache-1   7.066MiB / 64MiB    2.28%     6
```

Every service has a real limit after the slash, instead of the whole machine. The whole of Busboard now fits in 672
MB, whatever goes wrong inside it. Notice `web`: nginx uses 20 MB of its 32. Tight, and worth watching on a busy day.

The usual slip: **`mem_limit: 64`** without a unit. A bare number means bytes, far below anything a program can run
in, and Docker refuses it. Always write the unit: `64m`, `1g`.

Press **Check**.
:::

:::step{type=concept title="Restart policies"}
A container's **restart policy** tells Docker what to do when its main process ends:

| Policy | Restarts when the process exits... | After the machine restarts |
|---|---|---|
| `no` (the default) | never | stays stopped |
| `on-failure` (or `on-failure:5`, at most 5 times) | with a non-zero exit code | starts it again if it was running |
| `unless-stopped` | for any reason, unless you stopped it yourself | starts it again, unless you had stopped it |
| `always` | for any reason | starts it again, even if you had stopped it |

Docker waits a little longer between each restart (starting at 100 ms and doubling, up to a minute), so a container
that dies at once does not spin the machine.

`unless-stopped` is the usual choice for services: they come back after a crash and after a reboot, but a
`docker compose stop` you did on purpose is respected.

A restart policy acts on **exits**. It does not act on `unhealthy` (chapter 12): a container whose process runs but
does not work is left alone by plain Docker. Program bugs that hang need a healthcheck and something that acts on it
(Kubernetes does).
:::

:::step{type=task task=feed_restarts title="Your turn: the worker that comes back" file="15-restarts-limits/compose.yaml" line="54"}
In `compose.yaml`, replace the TODO under `feed` with `restart: unless-stopped`, and apply it:

```bash run
cd /workspace/15-restarts-limits && docker compose up -d --wait >/dev/null 2>&1
docker inspect -f "{{.HostConfig.RestartPolicy.Name}}" busboard-feed-1
```

Now bring the leak back. `leak.yaml` is a tiny extra Compose file that sets `LEAK_MB_PER_ROUND=8` for the feed: every
round (two seconds) it keeps 8 MB more and never lets go. Merge it in for the feed only, and wait:

```bash run
docker compose -f compose.yaml -f compose.override.yaml -f leak.yaml up -d feed 2>&1 | tail -1; sleep 25
docker compose logs feed 2>&1 | grep -E "holding|started" | tail -4
docker inspect -f "restarts={{.RestartCount}} oomkilled={{.State.OOMKilled}} status={{.State.Status}}" busboard-feed-1
docker events --since 40s --until 0s --filter container=busboard-feed-1 --format "{{.Action}}" | grep -vE "exec_" | sort | uniq -c
```

```text
 Container busboard-feed-1 Started 
feed-1  | round 1: holding 8 MB it never needed
feed-1  | round 2: holding 16 MB it never needed
feed-1  | round 3: holding 24 MB it never needed
feed-1  | round 4: holding 32 MB it never needed
restarts=2 oomkilled=false status=running
      1 create
      1 destroy
      3 die
      1 kill
      2 oom
      1 rename
      4 start
      1 stop
```

Read the events: `oom` twice. The worker grew past its 64 MB limit (26 MB of its own plus 32 leaked, then the next 8),
the kernel's out-of-memory killer stopped it, and Docker started it again: `restarts=2`. (The `create`, `kill`, `stop`
and `rename` lines are Compose replacing the container to add the leak setting.) `oomkilled` reads `false` because it
describes the **current** run, which has not died yet. And the board?

```bash run
sleep 3; curl -s localhost:8080/api/arrivals | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['source'], d['age_s'], 's old')"
```

```text
live 0.1 s old
```

Live. Every 30 seconds or so the worker dies and returns, a gap of a second or two on the board, and every other
service carries on untouched. The leak is still a bug to fix, but it is now a bug, not an outage. Switch it off:

```bash run
docker compose up -d feed 2>&1 | tail -1
```

Check kills the worker's process itself and expects Docker to restart it, and the board to be fresh again.

Press **Check**.
:::

:::step{type=history title="Let it crash"}
In 1986, at Ericsson's lab in Stockholm, Joe Armstrong and his colleagues began building **Erlang**, a language for
telephone exchanges that must never go down. Their surprising answer to failure was not to prevent every crash, but to
expect them: small processes that crash cleanly, watched by **supervisors** that restart them in a known good state.
"Let it crash" became one of the most influential ideas in building reliable systems.

Docker's restart policies (since Docker 1.2, in 2014), Compose's `restart:`, and Kubernetes' controllers that keep
replacing failed containers all follow the same idea: a part that fails is restarted, fast, by something outside it,
and the system keeps working while people fix the cause in daylight.

:::solved
**Fail small, recover fast.** Limits make a failure small (one container, not the machine); restart policies make the
recovery automatic.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You run `docker compose stop feed` to investigate something. The feed has `restart: unless-stopped`. Then the machine
reboots. Does the feed start after the reboot?
:::
- [ ] Yes: unless-stopped always restarts
- [x] No: you stopped it yourself, and unless-stopped respects that, even across a reboot
- [ ] Only if it was healthy
:::explain
That is the difference from `always`, which would start it again. `unless-stopped` remembers a manual stop.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The API is `unhealthy` (its database is unreachable) but its process keeps running. It has `restart: unless-stopped`.
What does Docker do?
:::
- [x] Nothing: restart policies act when the process exits, not on health
- [ ] Restarts it every 30 seconds
- [ ] Stops it
:::explain
Health is reported, not acted on, by plain Docker. Here that is even right: restarting the API would not bring the
database back. In Kubernetes, a failed liveness check does restart a container, which is why liveness checks must not
depend on other services.
:::
:::

:::step{type=deep-dive title="Go deeper: right-sizing, CPU throttling and memory reservations"}
**CPU limits slow, they do not kill.** A container over its CPU limit is paused for the rest of each 100 ms window
(`cpu.max`, chapter 1). It shows as slow responses, not errors. `cat /sys/fs/cgroup/cpu.stat` inside a container counts
`nr_throttled`: how often it hit the limit.

**Waste is real money.** Surveys of production clusters regularly find most of the CPU that containers ask for is never
used (Sysdig's 2023 report put it at 69% of requested CPU). Measuring with `docker stats` over a busy day and sizing
limits from it is one of the cheapest savings in running software.

**Reservations.** `mem_reservation` is a soft floor that the kernel tries to keep for a container when memory is
short, below its hard `mem_limit`. Kubernetes calls the pair "requests" and "limits", and uses requests to decide
which machine a container fits on.

**A restart is not a fix.** Count restarts in monitoring (`docker inspect -f "{{.RestartCount}}"`, or the `die` and
`oom` events): a service that restarts every hour is telling you about a bug.
:::

:::step{type=recap}
You can now:

- set memory, CPU and process limits for every service in Compose, sized from `docker stats`;
- choose a restart policy (`no`, `on-failure`, `unless-stopped`, `always`) and explain what each does after a crash
  and after a reboot;
- read a crash from `docker events` (`oom`, `die`, `start`) and `RestartCount`;
- explain why restart policies act on exits, not on health;
- tell the story of "let it crash" (Erlang, 1986).

Next, chapter 16: logs you can use. Busboard's logs become structured JSON with a request id, and stop growing for ever.
:::
