:::step{type=story title="A deploy that dropped Ravi's login"}
The cooperative now runs Hivelog on a real server, inside a container, and a platform (Docker, then Kubernetes) starts
it, watches it and replaces it with each new version. On Tuesday the team shipped a small fix at 08:01, right in the
middle of the morning sign-ins. For a few seconds, keepers saw "connection reset" on their phones. Ravi had to sign in
twice. Nothing was wrong with the fix: the old copy of Hivelog was simply switched off with requests still inside it.

The same week, the database was restarted for maintenance. The platform kept sending keepers to Hivelog, which
answered every request with a 500 for two minutes, because nothing told the platform "I am running, but I cannot do
any real work right now".

Both are conversations between a program and the machine that runs it. This chapter teaches Hivelog to have them.

:::mission
Give Hivelog a liveness check and a readiness check, and make it shut down gracefully: when asked to stop, it finishes
the requests already in progress, closes its database pool and exits cleanly.
:::
:::

:::step{type=concept title="Who runs Hivelog in production"}
On your laptop, you start Hivelog with `node server.js` and stop it with Ctrl + C. On a server, a **process manager**
does both: it starts the program, restarts it when it crashes, and stops it when a new version arrives. Common ones:

| Runs Hivelog | How it asks Hivelog to stop | How long it waits before forcing it |
|---|---|---|
| **systemd** (Linux's own service manager) | `systemctl stop` sends SIGTERM | 90 seconds by default, then SIGKILL |
| **Docker** | `docker stop` sends SIGTERM | 10 seconds by default, then SIGKILL |
| **Kubernetes** (runs containers across many machines) | sends SIGTERM to the container | 30 seconds by default, then SIGKILL |

A **signal** is a short message the operating system delivers to a process. Three matter here:

- **SIGINT** ("interrupt"): what Ctrl + C sends.
- **SIGTERM** ("terminate"): the polite "please stop". A program may catch it, tidy up, and exit.
- **SIGKILL**: cannot be caught. The process is removed at once, mid-sentence.

A Node program that does not catch SIGTERM is ended by it immediately, exactly like SIGKILL as far as its open requests
are concerned. That was Tuesday.

During a **rolling deploy**, the platform starts the new copy, waits until it is ready, sends new requests to it, and
only then sends SIGTERM to the old copy. Two questions decide whether keepers notice anything: "is the new copy ready?"
and "does the old copy finish what it started?"
:::

:::step{type=concept title="Alive is not the same as ready"}
A platform asks a running service two different questions, over HTTP, every few seconds:

1. **Liveness: "are you still alive?"** If the answer stops coming, the process is stuck (an endless loop, a deadlock),
   and the platform **restarts** it. So a liveness route must be cheap and must not depend on anything outside the
   process. Hivelog's is `GET /healthz`.
2. **Readiness: "can you do real work right now?"** If not, the platform keeps the process running but **sends it no
   traffic** until it is ready again. Hivelog's real work needs Postgres, so `GET /readyz` runs `SELECT 1` and answers
   **503 Service Unavailable** when the database cannot be reached.

Why not one route? Picture the database restart again. If liveness checked the database, the platform would decide
every copy of Hivelog was dead and restart them all, over and over, which cannot fix a database that is down for
maintenance and only adds load when it comes back. With the two separated, the copies stay up, step out of traffic
while the database is away, and step back in by themselves.

`SELECT 1` asks Postgres to compute the number 1. It reads no table, so it costs almost nothing, yet it proves a
connection can be made and a query answered.

The `z` at the end of `/healthz` and `/readyz` is a naming habit from inside Google, carried into Kubernetes: no real
route of an application ends that way, so the check can never clash with one. Hivelog keeps its older `/health`
(chapter 11, which counts the hives) for people; the two new routes are for machines.

A railway station shows the same split. The station is open (alive) whatever happens, but the signal arm tells each
train whether the line ahead is clear (ready).

:::photo{src="/lesson-images/express/semaphore-signal.webp" alt="A red and white semaphore signal arm on a tall post beside the tracks at a small railway station, with the station building behind it" credit="David Brossard" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3ASemaphore_Signal_in_the_Mettupalayam_Railway_Station_%2815382871336%29.jpg"}
A semaphore signal at Mettupalayam railway station, Tamil Nadu, where the Nilgiri Mountain Railway begins.
:::
:::

:::step{type=predict title="Guess first"}
:::question
The database goes down. Which answers should Hivelog give?
:::
- [ ] `/healthz` 503 and `/readyz` 503: everything is broken
- [x] `/healthz` 200 and `/readyz` 503: the process is fine, it just cannot serve keepers until Postgres is back
- [ ] `/healthz` 200 and `/readyz` 200: the database is not Hivelog's problem
:::explain
Liveness failing means "restart me", and restarting cannot bring the database back. Readiness failing means "send me
nothing for now", which is exactly right.
:::
:::

:::step{type=task task=health_check title="Your turn: /healthz and /readyz" file="20-deploy/app.js" line="35-38"}
Add the two routes to `app.js`, after `/health`.

Step by step:

1. Delete the TODO.
2. `app.get("/healthz", ...)` answers `res.json({ status: "alive" })`. No database, no `await`: it must answer even when
   everything else is broken.
3. `app.get("/readyz", async (req, res) => { ... })` with a `try` and a `catch`:
   - in `try`: `await pool.query("SELECT 1");` then `res.json({ ready: true });`
   - in `catch (err)`: write a warning, `req.log.warn({ err: err.message }, "not ready");`, then
     `res.status(503).json({ ready: false });`
4. Try both, then start a second Hivelog pointed at a database that does not exist:

```text
$ curl -s localhost:3000/healthz
{"status":"alive"}
$ curl -s localhost:3000/readyz
{"ready":true}
$ PORT=3001 PGDATABASE=no_such_database npm start
$ curl -si localhost:3001/readyz | sed -n '1p;$p'
HTTP/1.1 503 Service Unavailable
{"ready":false}
$ curl -s localhost:3001/healthz
{"status":"alive"}
```

and in the second server's log, the reason, with the request id from chapter 18:

```text
{"level":40,...,"reqId":"1b7e655f-ee4e-43af-9a00-9038a1cd215a","err":"database \"no_such_database\" does not exist","msg":"not ready"}
{"level":30,...,"reqId":"1b7e655f-ee4e-43af-9a00-9038a1cd215a","method":"GET","url":"/readyz","status":503,"ms":14.9,"msg":"request"}
```

The usual slip: **no `try` and `catch`.** Then the failed query goes to the error handler, which answers 500 "something
went wrong on our side". A platform sees a 500 as "broken", the same as a 503, but the log fills with stack traces for
something that is not a bug, and the answer says nothing about readiness. Check points a copy of your app at a missing
database and expects a 503 with `{"ready":false}`, and a 200 from `/healthz`.

Press **Check**.
:::

:::step{type=concept title="A graceful shutdown, step by step" file="20-deploy/server.js" line="7-14"}
`app.listen(...)` gives back the **server** object: Node's HTTP server, which owns every open connection. Until now
Hivelog ignored it. To stop politely it needs it, because `server.close(callback)` does two things:

1. it stops accepting **new** connections at once;
2. it calls `callback` once every **existing** connection has finished its work and closed.

The order of a graceful shutdown is then:

:::diagram{name="ex-shutdown"}
SIGTERM arrives; server.close stops new connections; the login in progress finishes with 200; close's callback ends the pool and exits with 0; a 10 second timer exits with 1 if a request never ends.
:::

- `process.on("SIGTERM", shutdown)` catches the signal instead of dying from it (and the same for SIGINT, so Ctrl + C
  behaves the same way).
- `pool.end()` closes Hivelog's connections to Postgres properly, each with a goodbye message Postgres understands,
  instead of leaving them to be cut when the process ends.
- `process.exit(0)`: exit code 0 means "all went well". Platforms read it; a non-zero code is counted as a failure.
- The **safety timer**: a request that never ends (a stuck query, a client that stopped reading) would keep Hivelog
  half alive until the platform loses patience and sends SIGKILL. So Hivelog sets its own limit, 10 seconds, shorter
  than Docker's and Kubernetes' patience, and exits with 1 if it is reached. `.unref()` tells Node "do not stay alive
  just for this timer": on a clean exit it never fires.
- A `stopping` flag ignores a second signal while the first shutdown is running (an impatient Ctrl + C, pressed twice).

We tested both versions the same way: start Hivelog, begin a login, send SIGTERM half way through it, then finish
sending the login. First the starter, with no handler:

```text
reply: (nothing, the connection was cut)
exit code null, signal SIGTERM
```

`exit code null, signal SIGTERM`: Node did not exit at all; the signal ended it. Ravi gets nothing. Then the finished
version:

```text
reply: HTTP/1.1 200 OK
exit code 0, signal null
Hivelog listening
shutting down: finishing the requests in progress SIGTERM
request
stopped cleanly
```

Ravi's login got its 200 (the `request` line is its log line), and only then did Hivelog stop.
:::

:::step{type=task task=graceful_shutdown title="Your turn: stop gracefully" file="20-deploy/server.js" line="7-14"}
Make `server.js` shut down gracefully on SIGTERM and SIGINT.

Step by step:

1. Delete the TODO, and keep what `app.listen` gives back: `const server = app.listen(config.port, (error) => { ... });`
   (the callback stays as it is).
2. Below it: `let stopping = false;` and a function `shutdown(signal)` that
   - returns at once if `stopping` is already true, and otherwise sets it to true;
   - logs `log.info({ signal }, "shutting down: finishing the requests in progress");`
   - calls `server.close(async () => { ... })`, and inside that callback: `await pool.end();`,
     `log.info("stopped cleanly");`, `process.exit(0);`
   - starts the safety timer: `setTimeout(() => { log.error("requests still running after 10 s: stopping anyway"); process.exit(1); }, 10_000).unref();`
3. At the end: `process.on("SIGTERM", shutdown);` and `process.on("SIGINT", shutdown);`
4. Try it: start Hivelog with `npm start` and press Ctrl + C. Two new lines, then your prompt:

```text
{"level":30,...,"signal":"SIGINT","msg":"shutting down: finishing the requests in progress"}
{"level":30,...,"msg":"stopped cleanly"}
```

The usual slip: **calling `process.exit(0)` straight away**, next to `server.close()` instead of inside its callback.
`server.close()` only starts the closing; `process.exit` ends everything at once, the request in progress included. We
tried it: the check's login gets no answer at all, exactly like having no handler.

Press **Check**. It starts your `server.js`, begins a login, sends SIGTERM in the middle of it, and expects the login's
200 and an exit code of 0.
:::

:::step{type=concept title="NODE_ENV=production, and what it changes"}
Platforms start Hivelog with `NODE_ENV=production`. Three things follow:

1. **Hivelog's own rules** (chapter 18): `config.js` refuses to start without a real `HIVELOG_SECRET`.
2. **Express**: `app.get("env")` reads `NODE_ENV`. In production, Express's built-in error handler stops putting stack
   traces into responses (Hivelog's own handler never sent them anyway), and view templates are cached.
3. **npm**: `npm ci --omit=dev` installs only `dependencies`, not `devDependencies` (chapter 3): no test tools on the
   server.

Production also means the logs (chapter 18) go to the platform, which collects every line printed to the terminal, and
the platform's checks call `/healthz` and `/readyz`.
:::

:::step{type=history title="Where signals and health checks come from"}
Signals are as old as Unix. The `kill` command, despite its name, sends SIGTERM (number 15) unless told otherwise:
"please stop" was the default from the start, and SIGKILL (number 9) is the last resort.

:::timeline
- **1970s** Early Unix has signals; `kill` sends SIGTERM by default.
- **2010** systemd is first released, and becomes the service manager of most Linux systems.
- **2013** Docker is released: `docker stop` sends SIGTERM, waits 10 seconds, then sends SIGKILL.
- **2015** Kubernetes 1.0, from Google: liveness and readiness probes become a standard part of running a service.
:::

Kubernetes's own API server once had a single `/healthz` and later split it into `/livez` and `/readyz`: the same
lesson as this chapter, learned at scale.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Kubernetes sends SIGTERM and waits 30 seconds. Hivelog has a request that is stuck for ever. What happens with this
chapter's `server.js`?
:::
- [ ] Hivelog waits for ever and the deploy never ends
- [x] After 10 seconds the safety timer logs an error and exits with 1, before Kubernetes has to send SIGKILL
- [ ] Kubernetes sends SIGKILL after 10 seconds
:::explain
The timer keeps the shutdown in Hivelog's hands: it says, in its own log, why it stopped, and exits with a code that
marks the shutdown as unclean.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `/healthz` not touch the database?
:::
- [ ] Database queries are slow
- [x] Liveness failing means "restart me", and restarting Hivelog cannot fix a database that is down
- [ ] Postgres forbids frequent queries
:::explain
A liveness check should fail only for problems a restart can cure: a stuck event loop, a process in a bad state.
Dependencies belong to readiness.
:::
:::

:::step{type=deep-dive title="Go deeper: containers, PID 1, keep-alive and CI"}
**Node as PID 1.** Inside a container, the first process gets process id 1, and Linux treats it specially: signals with
no handler are ignored instead of ending it. A Node server without a SIGTERM handler in a container therefore ignores
`docker stop` and is killed 10 seconds later, every time. Run `node server.js` directly (not through `npm start`, which
adds a process in between), handle SIGTERM as you just did, or start the container with `--init`, which puts a tiny
init process at PID 1 that passes signals on.

**A container image for Hivelog.** A sketch of the usual recipe (not run in this lab):

```dockerfile
FROM node:22-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
ENV NODE_ENV=production
USER node
CMD ["node", "server.js"]
```

`USER node` runs Hivelog without root rights; copying `package*.json` first lets Docker reuse the installed packages
when only the code changes.

**Keep-alive connections.** A browser keeps its connection open between requests. `server.close()` waits for those too,
but Node 19 and newer also close idle keep-alive connections when the server closes, so they do not hold up the
shutdown. `server.closeIdleConnections()` and `server.closeAllConnections()` exist for finer control.

**Readiness during shutdown.** Some teams make `/readyz` answer 503 as soon as SIGTERM arrives, so that load balancers
which have not yet heard about the deploy stop sending traffic a little earlier.

**CI.** A **continuous integration** service (GitHub Actions, GitLab CI) runs `npm ci` and `npm test` (chapter 17) on
every push, with a Postgres service beside the tests, and builds the image only when they pass. A deploy that fails its
readiness check is stopped before it takes any traffic, and the old copies keep serving.
:::

:::step{type=recap}
You can now:

- explain how process managers (systemd, Docker, Kubernetes) start and stop a service, and what SIGINT, SIGTERM and
  SIGKILL mean;
- tell liveness (`/healthz`, "restart me if this fails") from readiness (`/readyz`, "send me no traffic"), and keep
  dependencies out of liveness;
- answer 503 when a dependency is down, with the reason in the log;
- shut down gracefully: catch the signal, `server.close`, finish the requests in progress, `pool.end`, exit 0, with a
  safety timer;
- say what `NODE_ENV=production` changes, and how a container image and CI fit around Hivelog.

Next, chapter 21: the capstone, a season report for the cooperative, built and tested end to end.
:::
