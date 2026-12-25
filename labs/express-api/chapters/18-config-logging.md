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
2. **Nothing checks them.** A missing secret or `LOG_LEVEL=loud` goes unnoticed until something breaks, maybe hours
   later.

So Hivelog reads them once, in `config.js`, with a zod schema of `process.env` (chapter 8 again: the environment is
input too), and stops at start-up with a clear message when one is wrong. The rest of the code imports `config`, never
`process.env`.

Here is such a schema for another program, one that reads the scales under the hives. It wants to know how often to read
them, whether to raise an alarm when a hive suddenly gets lighter, and which phone to call:

```js
const { z } = require("zod");

const Settings = z
  .object({
    SCALE_SECONDS: z.coerce.number().int().min(10).max(3600).default(60), // text becomes a number
    SCALE_ALARM: z.enum(["on", "off"]).default("off"),
    SCALE_PHONE: z.string().min(10).optional(),
  })
  .refine((s) => s.SCALE_ALARM === "off" || s.SCALE_PHONE, {
    message: "needed when the alarm is on",
    path: ["SCALE_PHONE"],
  });

const result = Settings.safeParse(process.env);
if (!result.success) console.log(result.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`));
```

- `z.coerce.number()` turns the text into a number and then checks it.
- `.default(60)` is the value for a variable that is not set.
- `.refine(fn, { message, path })` adds a rule about several fields at once: when the alarm is on, there must be a phone
  number. `path` says which setting the problem belongs to.

With nothing set, the program gets `{ SCALE_SECONDS: 60, SCALE_ALARM: 'off' }`. With
`SCALE_SECONDS=5 SCALE_ALARM=loud` it printed two problems:

```text
[
  'SCALE_SECONDS: Too small: expected number to be >=10',
  'SCALE_ALARM: Invalid option: expected one of "on"|"off"'
]
```

and with `SCALE_ALARM=on` alone, the one that the `refine` looks for:

```text
[ 'SCALE_PHONE: needed when the alarm is on' ]
```

zod asks the question of a `refine` only when it could read every single field. With
`SCALE_SECONDS=often SCALE_ALARM=on` it complained about the seconds alone. The missing phone came up at the next
start, once the seconds were right.

One mistake no schema can see: a misspelt name. `PROT=8080` sets a variable that nobody reads, and Hivelog simply
starts on its default port. That is why its first log line says which port and which environment it uses.
:::

:::step{type=predict title="Guess first"}
:::question
In the starter, `config.js` has `port: process.env.PORT || 3000`. With `PORT=8080`, what is `config.port`?
:::
- [ ] The number 8080, because it looks like one
- [x] The text `"8080"`, because every environment variable is text
- [ ] The number 3000, because the default wins
:::explain
Environment variables are text, and nothing converts them here. Code that later does `config.port + 1` would get
`"80801"`. `z.coerce.number()` converts and checks in one step.
:::
:::

:::step{type=task task=config_env title="Your turn: checked settings" file="18-config-logging/config.js" line="1-12"}
Rewrite `config.js` so that it checks `process.env` with zod, once, when the file is loaded:

| Variable | Rule | Default |
|---|---|---|
| `NODE_ENV` | development, production or test | development |
| `PORT` | a whole number from 1 to 65535 (coerced) | 3000 |
| `LOG_LEVEL` | debug, info, warn or error | info |
| `HIVELOG_SECRET` | at least 32 characters; optional, but **required** when `NODE_ENV` is production | (a development secret) |

- **When a setting is wrong, Hivelog must not start.** Throw an error. Its message begins with
  `Hivelog's settings are wrong:` and lists every problem as `NAME: what is wrong`, as the scales did above.
- **When all is well, export an object** with `env`, `port`, `logLevel` and `secret`, as the file does now.
  `auth/tokens.js` and `server.js` already read them from there. When no secret is set, and this is not production,
  `secret` is the development secret that stands in the file.

Save, and look at what your file gives, in the second terminal. First with nothing set, so every default is used.
`node -p` runs one line of JavaScript and prints its value; this line loads `config.js`, as `server.js` does:

```bash run
cd /workspace/18-config-logging && node -p 'require("./config")'
```

```text
{
  env: 'development',
  port: 3000,
  logLevel: 'info',
  secret: 'dev-only-secret-change-me-dev-only'
}
```

Then with a port from outside, plus 1. With the file as it was, the answer is `80801`: the port is a text, and `+` glues
a text and a number together. A number gives the sum:

```bash run
cd /workspace/18-config-logging && PORT=8080 node -p 'require("./config").port + 1'
```

```text
8081
```

Now two wrong settings at once:

```bash run
cd /workspace/18-config-logging && PORT=abc LOG_LEVEL=loud node server.js
```

```text
...
Error: Hivelog's settings are wrong: PORT: Invalid input: expected number, received NaN; LOG_LEVEL: Invalid option: expected one of "debug"|"info"|"warn"|"error"
...
```

Both problems at once, before a single request. And a real server whose owner forgot the secret:

```bash run
cd /workspace/18-config-logging && NODE_ENV=production node server.js
```

```text
...
Error: Hivelog's settings are wrong: HIVELOG_SECRET: required in production (at least 32 characters)
...
```

The usual slip: **`z.number()` instead of `z.coerce.number()`** for `PORT`. Every value is refused, because every
environment variable is text: even `PORT=3000` fails with `expected number, received string`.

Press **Check**. It starts your `config.js` with several sets of variables.
:::

:::step{type=concept title="Logs a machine can read" file="18-config-logging/log.js" line="1-5"}
Lines like `GET /hives 200 3.1ms` are easy to read and hard to search: which requests took over a second? How many 500s
since Monday? Production logs are **structured**: one JSON object per line, with named fields. Hivelog now logs with
**pino** (by Matteo Collina, first published in February 2016, built to be one of the fastest Node loggers). `log.js`
makes one logger for the whole app, and the middleware already uses it. (`pino` is new in this chapter's `package.json`,
and it is installed in the lab.)

Start this chapter's Hivelog in the first terminal (stop chapter 16's with **Ctrl + C** first):

```bash run
cd /workspace/18-config-logging && npm run dev
```

and ask for a hive in the second:

```bash run
curl localhost:3000/hives/3
```

The first terminal now holds two lines, one for the start and one for the request:

```text
{"level":30,"time":1798062380163,"pid":54,"hostname":"express-api","port":3000,"env":"development","msg":"Hivelog listening"}
{"level":30,"time":1798062381667,"pid":54,"hostname":"express-api","method":"GET","url":"/hives/3","status":200,"ms":22.4,"msg":"request"}
```

`level` 30 means info (pino's numbers: 20 debug, 30 info, 40 warn, 50 error); `time` is milliseconds since 1970;
`pid` and `hostname` say which process and machine wrote it. Log tools can now filter by any field: every line with
`"status":500`, or `"ms"` above 1000.

Hivelog only **prints** its lines. It does not know any file or log service, and that is on purpose: on a server,
Docker or the cloud platform collects what a program prints, keeps it and makes it searchable.

`LOG_LEVEL` decides what is written: started with `LOG_LEVEL=warn npm run dev`, Hivelog writes no line at all for
these two, only warnings and errors.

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

A good id for this is a **UUID**, such as `1a6598e2-e404-4122-863e-4a37e4b54586`: 122 of its 128 bits are random, so two are
practically never the same. (You know the function that makes one from chapter 4.) When a request arrives with its own
`X-Request-Id`, because a proxy or another service made one, Hivelog keeps it, so the id follows the request across systems.
But only if it looks sane: a header is input, and a value like `drop table; <script>` must not travel into logs and
responses.

**Is a text sane?** For a single text you need no zod, a pattern is enough. All hives of the cooperative have names like MR-01:
two capital letters, a dash, two digits.

```js
const isHiveName = (text) => /^[A-Z]{2}-[0-9]{2}$/.test(text);
```

`[A-Z]` is one capital letter, `[0-9]` is one digit, and `{2}` means twice (`{2,5}` would be two to five times). `^` is the start of
the text and `$` its end, and they matter. We tried `MR-01; <b>`: with the two signs it was refused, and without them it passed,
because then it is enough that such a piece stands somewhere in the text.

**A logger that signs its lines.** At night a small job counts the weak hives, and its lines stand between those of the requests. Who
wrote which? `log.child({ ... })` makes a second logger, and this one adds the given fields to every line that it writes:

```js
const nightly = log.child({ job: "weak-hives" });
nightly.info({ apiary: 1, weak: 1 }, "counted");
nightly.warn({ apiary: 3 }, "no inspection for 14 days");
```

```text
{"level":30,...,"job":"weak-hives","apiary":1,"weak":1,"msg":"counted"}
{"level":40,...,"job":"weak-hives","apiary":3,"msg":"no inspection for 14 days"}
```

Neither of the two calls names the job, and both lines have it. In Hivelog, the routes and the error handler write through `req.log`.
:::

:::step{type=task task=request_id title="Your turn: an id for every request" file="18-config-logging/middleware/logger.js" line="1-20"}
Give every request an id in `middleware/logger.js`, and name it in the 500 body, which is made at the end of `app.js`.

- **The id.** A request that brings its own `X-Request-Id` keeps it when it is sane: 8 to 64 letters, digits and
  dashes, and nothing else. Every other request gets a new UUID. The rest of the code finds it in `req.id`.
- **The answer** carries it in the header `X-Request-Id`, also when the answer is an error.
- **Every log line** about the request carries it, in a field called `reqId`, also the line of an error, with its stack.
- **The 500 body** says it too: `{"error":"something went wrong on our side","requestId":"..."}`.

Save, and look at the header of an answer:

```bash run
curl -si localhost:3000/hives/3 | grep -i x-request-id
```

```text
X-Request-Id: 1a6598e2-e404-4122-863e-4a37e4b54586
```

A caller with an id of its own gets it back:

```bash run
curl -si -H "X-Request-Id: phone-7f3a-2026" localhost:3000/hives/99 | grep -i x-request-id
```

```text
X-Request-Id: phone-7f3a-2026
```

Now Monday's error, the way the team meets it: in a log file. Stop Hivelog with **Ctrl + C** and start it like this. The
`>` sends everything that it prints into the file, so the terminal stays empty:

```bash run
cd /workspace/18-config-logging && node server.js > /tmp/hivelog.log
```

In the second terminal, take the inspections table away for a moment, send seven requests, one of them for the
inspections, and put the table back:

```bash run
psql -qc "ALTER TABLE inspections RENAME TO inspections_old"
for path in hives hives/3 apiaries; do curl -s -o /dev/null localhost:3000/$path; done
curl -w "\n" -H "X-Request-Id: phone-monday-10-02" localhost:3000/inspections
for path in hives/7 apiaries hives; do curl -s -o /dev/null localhost:3000/$path; done
psql -qc "ALTER TABLE inspections_old RENAME TO inspections"
```

```text
{"error":"something went wrong on our side","requestId":"phone-monday-10-02"}
```

The keeper reads the id to you from the error screen. One search finds everything that belongs to it, among nine lines as
well as among nine million:

```bash run
grep phone-monday-10-02 /tmp/hivelog.log
```

```text
{"level":50,...,"reqId":"phone-monday-10-02","err":{"type":"DatabaseError","message":"relation \"inspections\" does not exist",...},"msg":"request failed"}
{"level":30,...,"reqId":"phone-monday-10-02","method":"GET","url":"/inspections","status":500,"ms":27.1,"msg":"request"}
```

The error, with its stack, and the request (shortened here with "..."). That was Monday's mystery. (Afterwards, stop
Hivelog and start it with `npm run dev` again. Then its log is back in the terminal.)

The usual slips:

- **Copying any incoming id.** Check sends `drop table; <script>` as the id, and then a good id with something behind
  it, and expects a fresh UUID back both times.
- **The line of the request has its `reqId`, and the line of the error has none.** Then the search finds that something went wrong, and
  not what.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `config.js` throw at start-up instead of letting Hivelog run with a bad setting?
:::
- [ ] A wrong setting could damage the records in Postgres
- [ ] Node would stop by itself anyway, only without a clear message
- [x] The person who starts it sees the mistake at once
:::explain
A server that starts with a wrong setting fails later, for a user, far from the cause. "Fail fast": the earlier a problem
shows, the closer it is to its cause and the cheaper it is to fix.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which line is easier to find among a million: `GET /inspections 500 3ms` or
`{"reqId":"f683...","status":500,"url":"/inspections"}`?
:::
- [x] The second, because a tool can search it by each field
- [ ] The first, because a shorter line is quicker to read
- [ ] Neither, because both of them hold the status and the path
:::explain
The id also ties it to every other line that request wrote. Text logs are for people reading a few lines; structured logs
are for searching many. Pretty-printers such as
`pino-pretty` turn JSON lines back into readable text on your own screen.
:::
:::

:::step{type=deep-dive title="Go deeper: secrets, log levels and what never to log"}
**Where secrets live.** Not in Git, not in a file next to the code. Servers get them from the platform: environment
settings in a cloud console, a secrets manager, or a `.env` file read only on the developer's own machine (Node reads
one with `node --env-file=.env server.js`).

**What never to log.** Passwords, tokens, full card numbers, personal data beyond what is needed. pino's `redact`
option blanks chosen fields (`redact: ["req.headers.authorization"]`) so they never reach the log.

**Levels in practice.** `info` in production, `debug` while hunting a bug, and a way to change it without a redeploy.
Too much logging costs money: log services often bill by the gigabyte.

**The ready-made form.** The package `pino-http` does what your `middleware/logger.js` does: a line for every request,
and a logger with the request's id in `req.log`. Its own ids are only a counter (1, 2, 3), so you give it a function,
`genReqId`, and you know now what belongs in there.

**Tracing.** Across many services, request ids grow into **distributed tracing** (OpenTelemetry): every service adds
its own span to one trace, and a tool draws the whole journey of one request with timings.
:::

:::step{type=recap}
You can now:

- keep configuration in environment variables, read once in `config.js`, checked with zod and coerced to the right types;
- stop at start-up with a clear message for a wrong setting or a missing production secret;
- write structured JSON logs with pino, and choose what is written with a log level;
- give every request an id, carried in a header, in every log line (`log.child`) and in the 500 body, and find its lines
  in a log file with one search.

Next, chapter 19: performance, and the event loop that one slow line can freeze.
:::
