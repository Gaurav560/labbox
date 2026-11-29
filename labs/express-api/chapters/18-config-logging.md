:::step{type=story title="It said error, and nothing else"}
On Monday a keeper reported: "The app showed 'something went wrong' when I opened inspections, around ten." The team
opened Hivelog's log. It held hundreds of lines like `GET /hives 200 3.1ms`, and somewhere among them a stack trace,
with nothing to say which request it belonged to, or whether it was the keeper's at all.

The same week, someone started a copy of Hivelog on the cooperative's new server and forgot to set its secret. It ran
happily with the development secret from the code, which anyone who has read this course knows, so anyone could have
signed their own admin tokens.

Both are the problems of a program leaving the laptop. This chapter gives Hivelog **configuration** that is checked at
start-up, and **logs** a person and a machine can search, where every line knows which request it belongs to.

:::mission
Read every setting from the environment, checked and with defaults, and give every request an id that appears in its
response, its log lines and its error body.
:::
:::

:::step{type=concept title="Configuration lives in the environment"}
**Configuration** is everything that differs between places Hivelog runs: the port, the database, the log level, the
secret. The rule most teams follow comes from "The Twelve-Factor App", a short guide published by engineers at Heroku in
2011: keep configuration in **environment variables**, not in the code. The same code then runs on a laptop, in the
tests and on the server, and a secret never lands in Git.

Environment variables have two traps:

1. **They are always text.** `PORT=8080` arrives as `"8080"`. In chapter 1, `process.env.PORT || 3000` worked only
   because `app.listen` happens to accept text too.
2. **Nothing checks them.** A typo (`PROT=8080`), a missing secret or `LOG_LEVEL=loud` goes unnoticed until something
   breaks, maybe hours later.

So Hivelog reads them once, in `config.js`, with a zod schema of `process.env` (chapter 8 again: the environment is
input too), and stops at start-up with a clear message when one is wrong. The rest of the code imports `config`, never
`process.env`.

`.refine(fn, { message, path })` adds a rule that involves several fields at once: "if `NODE_ENV` is `production`, then
`HIVELOG_SECRET` must be set".
:::

:::step{type=predict title="Guess first"}
:::question
In the starter, `config.js` has `port: process.env.PORT || 3000`. With `PORT=8080`, what is `config.port`?
:::
- [ ] The number 8080
- [x] The text `"8080"`: environment variables are text, and nothing converted it
- [ ] 3000
:::explain
Check prints it: `"8080"`, with quotes. Code that later does `config.port + 1` would get `"80801"`. `z.coerce.number()`
converts and checks in one step.
:::
:::

:::step{type=task task=config_env title="Your turn: checked settings" file="18-config-logging/config.js" line="1-12"}
Rewrite `config.js` so that it checks `process.env` with zod:

| Variable | Rule | Default |
|---|---|---|
| `NODE_ENV` | development, production or test | development |
| `PORT` | a whole number from 1 to 65535 (coerced) | 3000 |
| `LOG_LEVEL` | debug, info, warn or error | info |
| `HIVELOG_SECRET` | at least 32 characters; optional, but **required** when `NODE_ENV` is production | (a development secret) |

When anything is wrong, throw `new Error(`Hivelog's settings are wrong: ...`)` listing each problem as `PATH: message`,
and export `{ env, port, logLevel, secret }`.

Step by step:

1. `const { z } = require("zod");` and a schema `z.object({ NODE_ENV: ..., PORT: ..., LOG_LEVEL: ..., HIVELOG_SECRET: z.string().min(32).optional() })`.
2. Add `.refine((c) => c.NODE_ENV !== "production" || c.HIVELOG_SECRET, { message: "HIVELOG_SECRET is required in production (at least 32 characters)", path: ["HIVELOG_SECRET"] })`.
3. `const parsed = Config.safeParse(process.env);` and, when it fails, build the message from `parsed.error.issues`
   (`issue.path.join(".")` and `issue.message`) and `throw`.
4. Export the four values from `parsed.data`; the development secret is the fallback for `secret`.
5. Try it:

```text
$ PORT=abc LOG_LEVEL=loud node server.js
/workspace/18-config-logging/config.js:20
  throw new Error(`Hivelog's settings are wrong: ${problems}`);
  ^

Error: Hivelog's settings are wrong: PORT: Invalid input: expected number, received NaN; LOG_LEVEL: Invalid option: expected one of "debug"|"info"|"warn"|"error"
```

Both problems at once, before a single request. `NODE_ENV=production node server.js` stops too, naming
`HIVELOG_SECRET`. `auth/tokens.js` and `server.js` already read `config.secret` and `config.port`.

The usual slip: **`z.number()` instead of `z.coerce.number()`** for `PORT`. Every value is refused, because every
environment variable is text: even `PORT=3000` fails with `expected number, received string`.

Press **Check**. It starts your `config.js` with several sets of variables.
:::

:::step{type=concept title="Logs a machine can read" file="18-config-logging/log.js" line="1-5"}
Lines like `GET /hives 200 3.1ms` are easy to read and hard to search: which requests took over a second? How many 500s
since Monday? Production logs are **structured**: one JSON object per line, with named fields. Hivelog now logs with
**pino** (by Matteo Collina, first published in February 2016, built to be one of the fastest Node loggers). `log.js`
makes one logger for the whole app; the starter's middleware already uses it. A request line, captured:

```text
{"level":30,"time":1795950785660,"pid":347,"hostname":"462e4ff251e1","method":"GET","url":"/hives/3","status":200,"ms":17.3,"msg":"request"}
```

`level` 30 means info (pino's numbers: 20 debug, 30 info, 40 warn, 50 error); `time` is milliseconds since 1970;
`pid` and `hostname` say which process and machine wrote it. Log tools (and `grep`, and `jq`) can now filter by any
field: every line with `"status":500`, or `"ms"` above 1000.

`LOG_LEVEL` decides what is written: at `warn`, the info lines disappear and only warnings and errors remain.

The black box of an aircraft records the flight continuously so that, after an incident, investigators can replay
exactly what happened. Good logs are a server's black box.

:::photo{src="/lesson-images/express/black-box.webp" alt="A bright orange flight data recorder box labelled BLACK BOX on a museum stand" credit="Rameshng" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AFlight_data_recorder_displayed_at_HAL_Museum_7893.JPG"}
A flight data recorder at the HAL Heritage Centre and Aerospace Museum, Bengaluru.
:::
:::

:::step{type=concept title="A request id: one thread through the logs"}
One request can write several lines: the request itself, a warning, an error with its stack. A server handling many
requests at once interleaves them. A **request id** ties them together: a unique id per request, written into every
line about it, sent back to the client in the `X-Request-Id` header, and put into the error body. A keeper reads it from
the error screen; the team searches the log for it and finds exactly that request's lines.

`crypto.randomUUID()` makes a random id such as `3a0725a0-b86b-44b3-b3ff-32b1aeb1fc85` (a **UUID**, 128 random-ish bits,
so two are practically never the same). When a request arrives with its own `X-Request-Id` (a proxy or another service
made one), Hivelog keeps it, so the id follows the request across systems. But only if it looks sane: a header is input,
and a value like `drop table; <script>` must not travel into logs and responses.

`log.child({ reqId })` makes a logger that adds `reqId` to every line it writes. Stored as `req.log`, every route and
the error handler can use it.
:::

:::step{type=task task=request_id title="Your turn: an id for every request" file="18-config-logging/middleware/logger.js" line="1-20"}
In `middleware/logger.js`, give every request an id; in `app.js`, put it in the 500 body.

Step by step:

1. Delete the TODO. At the top: `const crypto = require("node:crypto");`.
2. In the middleware, before anything else:
   `const incoming = req.get("x-request-id");` and
   `req.id = incoming && /^[A-Za-z0-9-]{8,64}$/.test(incoming) ? incoming : crypto.randomUUID();`
3. `res.set("X-Request-Id", req.id);` and `req.log = log.child({ reqId: req.id });` (replace `req.log = log;`).
4. In `app.js`, the error handler's 500: `res.status(500).json({ error: "something went wrong on our side", requestId: req.id })`.
5. Try it, then break the inspections table for a moment to see an error:

```text
$ curl -si localhost:3000/hives/3 | grep -i x-request-id
X-Request-Id: 3a0725a0-b86b-44b3-b3ff-32b1aeb1fc85
$ curl -si -H "X-Request-Id: phone-7f3a-2026" localhost:3000/hives/99 | grep -i x-request-id
X-Request-Id: phone-7f3a-2026
$ psql -qc "ALTER TABLE inspections RENAME TO inspections_old"
$ curl -s localhost:3000/inspections
{"error":"something went wrong on our side","requestId":"f6836122-143d-41cb-909a-bdceb8012a56"}
$ psql -qc "ALTER TABLE inspections_old RENAME TO inspections"
```

and in the server's terminal, two lines with that id: the error, with its stack, and the request.

```text
{"level":50,...,"reqId":"f6836122-143d-41cb-909a-bdceb8012a56","err":{"type":"DatabaseError","message":"relation \"inspections\" does not exist",...},"msg":"request failed"}
{"level":30,...,"reqId":"f6836122-143d-41cb-909a-bdceb8012a56","method":"GET","url":"/inspections","status":500,"ms":3,"msg":"request"}
```

(Shortened with "...".) Monday's mystery is now one search for one id.

The usual slip: **copying any incoming id**. Check sends `drop table; <script>` as the id and expects a fresh UUID
back.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `config.js` throw at start-up instead of letting Hivelog run with a bad setting?
:::
- [ ] Node requires it
- [x] A server that refuses to start is noticed at once, by the person starting it; one that starts wrong fails later, for a user, far from the cause
- [ ] To save memory
:::explain
"Fail fast": the earlier a problem shows, the closer it is to its cause and the cheaper it is to fix.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which line is easier to find among a million: `GET /inspections 500 3ms` or `{"reqId":"f683...","status":500,"url":"/inspections"}`?
:::
- [ ] The first: it is shorter
- [x] The second: a tool can filter on any field, and the id ties it to everything else that request wrote
- [ ] They are the same
:::explain
Text logs are for people reading a few lines; structured logs are for searching many. Pretty-printers such as
`pino-pretty` turn JSON lines back into readable text on your own screen.
:::
:::

:::step{type=deep-dive title="Go deeper: secrets, log levels and what never to log"}
**Where secrets live.** Not in Git, not in a file next to the code. Servers get them from the platform: environment
settings in a cloud console, a secrets manager, or a `.env` file read only on the developer's own machine (Node 20.6
can read one with `node --env-file=.env server.js`).

**What never to log.** Passwords, tokens, full card numbers, personal data beyond what is needed. pino's `redact`
option blanks chosen fields (`redact: ["req.headers.authorization"]`) so they never reach the log.

**Levels in practice.** `info` in production, `debug` while hunting a bug, and a way to change it without a redeploy.
Too much logging costs money: log services often bill by the gigabyte.

**Tracing.** Across many services, request ids grow into **distributed tracing** (OpenTelemetry): every service adds
its own span to one trace, and a tool draws the whole journey of one request with timings.
:::

:::step{type=recap}
You can now:

- keep configuration in environment variables, read once in `config.js`, checked with zod and coerced to the right types;
- stop at start-up with a clear message for a wrong setting or a missing production secret;
- write structured JSON logs with pino, and choose what is written with a log level;
- give every request an id, carried in a header, in every log line (`log.child`) and in the 500 body.

Next, chapter 19: performance, and the event loop that one slow line can freeze.
:::
