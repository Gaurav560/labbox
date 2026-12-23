:::step{type=story title="A deploy that dropped Ravi's login"}
The cooperative now runs Hivelog on a real server, inside a **container** (the program packed together with everything it
needs to run). A platform, first Docker and later Kubernetes, starts it, watches it, and replaces it with each new
version. Putting a new version on the server is called a **deploy**. On Tuesday the team deployed a small fix at 08:01,
right in the middle of the morning sign-ins. For a few seconds, keepers saw "connection reset" on their phones. Ravi had
to sign in twice. Nothing was wrong with the fix: the old copy of Hivelog was simply switched off with requests still
inside it.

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

A Node program that does not catch SIGTERM is ended by it immediately. For its open requests that is just as bad as
SIGKILL. That was Tuesday.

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

The `z` at the end of `/healthz` and `/readyz` is a naming habit from inside Google, carried into Kubernetes. Hardly any
real route of an application ends that way, so the two do not get in its way. Hivelog keeps `/health`, which has counted
the hives since chapter 1, for people; the two new routes are for machines.

A railway station shows the same split. The station is open (alive) whatever happens, but the signal arm tells each
train whether the line ahead is clear (ready).

:::photo{src="/lesson-images/express/semaphore-signal.webp" alt="A red and white semaphore signal arm on a tall post beside the tracks at a small railway station, with the station building behind it" credit="David Brossard" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3ASemaphore_Signal_in_the_Mettupalayam_Railway_Station_%2815382871336%29.jpg"}
A semaphore signal at Mettupalayam railway station, Tamil Nadu, where the Nilgiri Mountain Railway begins.
:::

How does a route say "not now"? Here is one that depends on something else, a weather service:

```js
app.get("/weather", async (req, res) => {
  try {
    const answer = await fetch("http://weather.example/mahabaleshwar");
    res.json(await answer.json());
  } catch (err) {
    req.log.warn({ err: err.message }, "no weather");
    res.status(503).json({ error: "the weather service does not answer" });
  }
});
```

When the service cannot be reached, the promise of `fetch` is rejected, and `await` turns that into an error that `catch`
gets. The client is told the truth, 503, and the reason goes into our own log, at the level `warn`: this is no bug in our
code, but somebody should know. Without the `try`, the error handler at the end of `app.js` would answer 500, "something
went wrong on our side".

One more thing is needed before Hivelog can stay up while the database is away. Between two queries the pool keeps its
connections open (chapter 11). When Postgres restarts, it cuts them, and the pool reports each one with an event called
`error`. Node is strict about that name: an `error` event that nobody listens to ends the program. So from this chapter on
`db.js` listens. (If yours does not have this line yet, add it, and `const log = require("./log");` above it.)

```js
pool.on("error", (err) => log.warn({ err: err.message }, "lost an idle connection to Postgres"));
```

We tried it without the line: we cut the idle connection, and Hivelog was gone, with `Unhandled 'error' event`. With the
line, there is one warning in the log, and the pool opens a new connection for the next query.

Now start this chapter's Hivelog in the first terminal (stop chapter 19's with **Ctrl + C** first):

```bash run
cd /workspace/20-deploy && npm run dev
```

and ask it, in the second terminal, the question a platform would ask:

```bash run
curl -s localhost:3000/healthz
```

```text
{"error":"no route for GET /healthz"}
```

Nobody can find out how Hivelog is. That is your first task.
:::

:::step{type=predict title="Guess first"}
:::question
The database goes down. Which answers should Hivelog give?
:::
- [ ] `/healthz` 503 and `/readyz` 503: without its database, Hivelog is broken
- [ ] `/healthz` 200 and `/readyz` 200: the database is a program of its own
- [x] `/healthz` 200 and `/readyz` 503: Hivelog runs, and cannot do its work without the records
:::explain
A failing liveness check means "restart me", and a restart of Hivelog cannot bring the database back. A failing readiness
check means "send me nothing for now", which is exactly right.
:::
:::

:::step{type=task task=health_check title="Your turn: /healthz and /readyz" file="20-deploy/app.js" line="35-36"}
Add the two routes to `app.js`, below `/health`:

| Route | When all is well | When the database cannot be reached |
|---|---|---|
| `GET /healthz` | 200, `{"status":"alive"}` | the same |
| `GET /readyz` | 200, `{"ready":true}` | 503, `{"ready":false}` |

- **`/healthz` asks nobody.** It has to answer even when everything around Hivelog is broken.
- **`/readyz` finds out**, each time it is asked, by sending `SELECT 1` through the pool. When the query fails, the reason
  goes into the log at the level `warn`.

Save, and ask both:

```bash run
curl -s localhost:3000/healthz; echo
curl -s localhost:3000/readyz; echo
```

```text
{"status":"alive"}
{"ready":true}
```

Now play the maintenance. These commands close the database for new connections, cut the open ones, ask Hivelog three
questions, and open the database again (`-w ' %{http_code}\n'` prints the status behind the body):

```bash run
psql -d postgres -qc "ALTER DATABASE hivelog ALLOW_CONNECTIONS false"
psql -d postgres -qAtc "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'hivelog'" > /dev/null
curl -s -w ' %{http_code}\n' localhost:3000/healthz
curl -s -w ' %{http_code}\n' localhost:3000/readyz
curl -s -w ' %{http_code}\n' localhost:3000/hives/3
psql -d postgres -qc "ALTER DATABASE hivelog ALLOW_CONNECTIONS true"
curl -s -w ' %{http_code}\n' localhost:3000/readyz
```

```text
{"status":"alive"} 200
{"ready":false} 503
{"error":"something went wrong on our side","requestId":"6a146801-2488-45bc-97cd-f1c40f7309bc"} 500
{"ready":true} 200
```

(If you stop these commands halfway with **Ctrl + C**, the database may stay closed, and every program says
`database "hivelog" is not currently accepting connections`. The sixth line opens it again.)

While the database is closed, Hivelog is alive and not ready, and a keeper who asks for a hive gets the 500 of the story.
A platform that reads `/readyz` would have sent that keeper to another copy. And the last line: the database is back, and
nobody had to restart Hivelog. The first terminal has the reason, with the request id from chapter 18:

```text
{"level":40,...,"err":"terminating connection due to administrator command","msg":"lost an idle connection to Postgres"}
{"level":40,...,"reqId":"2fce8dab-c8ae-4294-89a8-4d1a263a5b87","err":"database \"hivelog\" is not currently accepting connections","msg":"not ready"}
```

The usual slips:

- **No `await` in front of the query.** Then `/readyz` answers 200 before the query has failed, and says "ready" for ever.
- **No `catch`.** The failed query ends in the error handler, which answers 500 and writes a whole stack trace, for
  something that is not a bug.
- **The query in `/healthz` too.** During the maintenance, the platform would restart every copy, again and again.

Press **Check**. It asks your app, and then a copy of it whose database does not exist.
:::

:::step{type=concept title="A graceful shutdown, step by step" file="20-deploy/server.js" line="7-12"}
Now Tuesday. `tuesday.js` plays it again: it starts this folder's `server.js` on a port of its own, sends the first half of
Ravi's login, then SIGTERM, as a platform does, and then the second half. Run it in the second terminal:

```bash run
cd /workspace/20-deploy && node tuesday.js
```

```text
  Hivelog: Hivelog listening
Ravi sends the first half of his login
The platform sends SIGTERM
Ravi gets: nothing, the connection was cut
Hivelog was ended by SIGTERM
```

`Hivelog was ended by SIGTERM`: it did not stop, it was stopped, in the middle of Ravi's login.

A program can do better when it **listens** for the signal: `process.on("SIGTERM", stop)` calls your function `stop` instead
of ending the program, and gives it the name of the signal. From then on, ending is your job. Here is a small program that
does it, `scales.js`. It weighs the hives every 2 seconds, and one reading takes a second:

```js
const timer = setInterval(() => { reading = weigh(); }, 2000);

let stopping = false;
function stop(signal) {
  if (stopping) return; // a second signal changes nothing
  stopping = true;
  console.log(`${signal}: no new readings`);
  clearInterval(timer);
  reading.then(() => process.exit(0)); // the reading in progress is finished first, then the program ends: all went well
  setTimeout(() => process.exit(1), 5000).unref(); // scales that never answer must not hold us up
}

process.on("SIGTERM", stop);
```

The command `timeout 2.5` sends SIGTERM after two and a half seconds, in the middle of a reading, and `$?` is the exit code
of the program:

```bash run
cd /workspace/20-deploy && timeout --preserve-status 2.5 node scales.js; echo "exit code $?"
```

```text
weighing the hives ...
SIGTERM: no new readings
the weights are saved
exit code 0
```

Put `//` in front of its last line, `process.on(...)`, and run it again. Now the weights of this reading are lost, and the
exit code is 143. That is 128 + 15: ended by signal number 15, SIGTERM.

Every polite ending has these four parts: **no new work**, **finish the work in progress**, **exit**, and **a limit**, in case
the work in progress never ends. For a web server they look like this:

- **No new work.** `app.listen(...)` gives back the **server**, the object that owns every open connection. Until now
  Hivelog ignored it. `server.close(callback)` stops accepting new connections at once.
- **Finish the work in progress.** The connections that are open stay open until their requests are answered. Then, when the
  last one is closed, `server.close` calls its `callback`.
- **Exit.** `await pool.end()` closes the pool's connections to Postgres properly, each with a goodbye message, and then
  `process.exit(0)` ends the program. **Exit code** 0 means "all went well"; any other number is counted as a failure.
- **A limit.** A request that never ends (a stuck query, a client that stopped sending) would keep Hivelog half alive until
  the platform loses patience and sends SIGKILL. So Hivelog sets a limit of its own, 10 seconds, and exits with 1 when it is
  reached. `.unref()` tells Node "do not stay alive only for this timer".

:::diagram{name="ex-shutdown"}
SIGTERM arrives; server.close stops new connections; the login in progress finishes with 200; close's callback ends the pool and exits with 0; a 10 second timer exits with 1 if a request never ends.
:::
:::

:::step{type=task task=graceful_shutdown title="Your turn: stop gracefully" file="20-deploy/server.js" line="7-12"}
Let `server.js` stop politely, when a platform sends SIGTERM and when you press Ctrl + C (SIGINT):

- **No new work.** From that moment, Hivelog accepts no new connections, and it writes
  `shutting down: finishing the requests in progress` into the log, with the name of the signal.
- **The requests in progress get their answers.**
- **Then it ends:** the pool is closed, the log says `stopped cleanly`, and the process exits with code 0.
- **A limit.** If a request has still not ended after 10 seconds, Hivelog says so in the log, at the level `error`, and exits
  with code 1.
- **A second signal** during all this changes nothing.

The four parts are the same as in `scales.js`; only the work is different. Save, and play Tuesday again:

```bash run
cd /workspace/20-deploy && node tuesday.js
```

```text
  Hivelog: Hivelog listening
Ravi sends the first half of his login
The platform sends SIGTERM
  Hivelog: shutting down: finishing the requests in progress
Ravi sends the second half
  Hivelog: request
Ravi gets: HTTP/1.1 200 OK
  Hivelog: stopped cleanly
Hivelog ended by itself, exit code 0
```

Ravi gets his 200, and only then does Hivelog stop. (Two programs write here at the same moment, so `Hivelog: request` and
`Ravi gets` may change places on your screen.) Now press **Ctrl + C** in the first terminal. Two new lines, and then your
prompt:

```text
{"level":30,...,"signal":"SIGINT","msg":"shutting down: finishing the requests in progress"}
{"level":30,...,"msg":"stopped cleanly"}
```

(When you save a file while `npm run dev` is running, the same two lines appear: `node --watch` sends SIGTERM too, and then
starts the new version. Every save is a little deploy.)

The usual slips:

- **`process.exit(0)` next to `server.close()`**, not inside its callback. `server.close()` only starts the closing, and
  `process.exit` ends everything at once, the request in progress included. We tried it: Ravi gets nothing, just as
  without any handler.
- **Only SIGTERM.** Ctrl + C sends SIGINT, and that one needs the same function.

Press **Check**. It starts your `server.js` three times: SIGTERM in the middle of a login, Ctrl + C with nothing to do, and
SIGTERM with a login whose second half never comes.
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
You send a signal by hand with the command `kill` and the number of a process: `kill 4711`. Today that is a polite "please
stop", SIGTERM, number 15. It was not always so. In the first years of Unix the command did what its name says: it sent
number 9, which no program can catch. The polite signal became the default in 1979. Number 9, `kill -9`, is still
there as the last resort.

:::timeline
- **1973** The manual of Unix's Fourth Edition describes `signal`, "catch or ignore signals". Number 9, kill, "cannot be caught or ignored".
- **1975** In the Sixth Edition the command `kill` still sends number 9, unless told otherwise.
- **1979** The Seventh Edition: `kill` now sends number 15, "terminate". Its manual adds that `kill -9` "is a sure kill".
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
- [ ] Hivelog waits for the request for ever, and the deploy never ends
- [x] After 10 seconds Hivelog logs an error and exits with 1
- [ ] After 30 seconds Kubernetes sends SIGKILL, and Hivelog is cut off
:::explain
The timer keeps the shutdown in Hivelog's hands, long before Kubernetes loses patience. Hivelog says in its own log why it
stopped, and exits with a code that marks the shutdown as unclean.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `/healthz` not touch the database?
:::
- [x] A restart of Hivelog cannot bring the database back
- [ ] A query every few seconds would be too much work for Postgres
- [ ] The platform has no password for the database, so it could not ask
:::explain
A failing liveness check means "restart me", so it should fail only for problems that a restart can cure: a stuck event
loop, a process in a bad state. Everything Hivelog depends on belongs to readiness.
:::
:::

:::step{type=deep-dive title="Go deeper: containers, PID 1, keep-alive and CI"}
**Node as PID 1.** Inside a container, the first process gets process id 1, and Linux treats it specially: a signal
without a handler is ignored instead of ending it. So a Node program without a SIGTERM handler does not react to
`docker stop`, and is killed 10 seconds later, every time. We measured it: 10.4 seconds without a handler, half a second
with one. Start the program with `node server.js`, not with `npm start`: then npm is process 1 and gets the signal, and in
our test the program's own handler never ran. (`docker run --init` puts a tiny process at number 1 that passes signals on.)

**A container image for Hivelog.** The usual recipe, a file called `Dockerfile`. This lab has no Docker inside, so we built
it on another machine: `docker stop` took half a second, and the log ended with `stopped cleanly`.

```dockerfile
FROM node:26-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
ENV NODE_ENV=production
USER node
CMD ["node", "server.js"]
```

`npm ci` needs the lock file of chapter 3 next to `package.json`; `npm install --package-lock-only` writes one. Copying
these two first lets Docker reuse the installed packages when only the code changes. `USER node` runs Hivelog without root
rights.

**Keep-alive connections.** A browser keeps its connection open between requests. Since Node 19, `server.close()` closes
the idle ones by itself, so they do not hold up the shutdown. `server.closeIdleConnections()` and
`server.closeAllConnections()` exist for finer control.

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
  everything that Hivelog depends on out of liveness;
- answer 503 when the database is away, with the reason in the log, and stay up until it is back;
- shut down gracefully: catch the signal, `server.close`, finish the requests in progress, `pool.end`, exit 0, with a
  safety timer;
- say what `NODE_ENV=production` changes, and how a container image and CI fit around Hivelog.

Next, chapter 21: the capstone, a season report for the cooperative, built and tested end to end.
:::
