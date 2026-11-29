:::step{type=story title="An error page full of secrets"}
The cooperative's notebooks are being typed into Hivelog one apiary at a time, and Bhilar Orchard's is not done yet.
So when a keeper's app asks for apiary 2's inspections, the read fails. Here is what the app received:

```text
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Error</title>
</head>
<body>
<pre>Error: the inspection notebook for apiary 2 could not be read<br> &nbsp; &nbsp;at loadInspections (/workspace/09-errors/data.js:31:11)<br> &nbsp; &nbsp;at async /workspace/09-errors/routes/apiaries.js:33:17</pre>
</body>
</html>
```

Two problems. The app expects JSON and got an HTML page it cannot read, so it showed the keeper a blank screen. And
the page tells anyone who asks the names of Hivelog's files, folders and line numbers: a map for an attacker.

Hivelog has answered errors in four shapes so far: its own JSON from routes, Express's HTML 404, the HTML stack trace
of chapter 4's broken JSON, and this one. A good API answers **every** failure the same way: a status code that tells
the client what kind of problem it was, and a small JSON body it can always read.

:::mission
Answer every path no route knows with a JSON 404, and catch every error, thrown or rejected, in one error handler that
gives clients a safe JSON answer and the log the whole story.
:::
:::

:::step{type=concept title="Errors travel down the chain" file="09-errors/routes/apiaries.js" line="28-35"}
Open `routes/apiaries.js`. A new route, `GET /apiaries/:id/inspections`, reads an apiary's inspections with
`loadInspections` from `data.js`. That function is `async`, as reading a file or a database is (chapter 11 makes it
real), and for apiary 2 it **throws** (lines 30 to 32 of `data.js`): a stand-in for a broken disk or a lost
connection.

```js
router.get("/:id/inspections", async (req, res) => {
  // ...
  const found = await loadInspections(id); // throws for apiary 2
  res.json(found);
});
```

An `async` function that throws does not crash on the spot: it gives back a **rejected promise**. Express 5 watches
the promise your route returns, and when it rejects, it passes the error down the chain, skipping every normal
middleware and route, to the first **error-handling middleware**. If there is none, Express answers with its built-in
error page: the HTML you saw.

That watching is new in Express 5. In Express 4 a rejected promise in a route was nobody's business: the request hung
forever, and because Node (since version 15) stops the whole process on a promise rejection that nothing handles, one
bad request could take Hivelog down for everyone. Express 4 code was full of `try { ... } catch (e) { next(e); }` in
every async route. In Express 5 that boilerplate is gone.

How Express tells the two kinds of middleware apart is unusual: **by the number of parameters**.

| Function | Parameters | Called for |
|---|---|---|
| normal middleware and routes | `(req, res, next)` (or fewer) | requests |
| error handler | `(err, req, res, next)`, exactly four | errors |

A middleware can also send an error down the chain on purpose with `next(err)`.

**Check yourself:** a normal middleware calls `next(new Error("no"))`. Which function runs next? (The first error
handler after it; the routes in between are skipped.)
:::

:::step{type=concept title="Two kinds of failure, two audiences"}
Not every error is the same. Sort them by **whose fault** it is, the 4 and the 5 of chapter 2:

| Kind | Example in Hivelog | Status | The client should see |
|---|---|---|---|
| the client's mistake | broken JSON, a body over 100 KB, a path that does not exist | 4xx | exactly what was wrong, so it can fix the request |
| the server's failure | the notebook cannot be read, a bug, a lost database | 500 | only that it failed, and that it is not their fault |

For a 500, the details are **for you**, not the client: they go to the log, where the team can read them. To the client
they are useless (it cannot fix your disk) and dangerous (they reveal how the server is built).

Express's own errors help you sort. Errors made by `express.json()` carry an `err.status` (400 for broken JSON, 413
for a body that is too large) and an `err.type` (`"entity.parse.failed"` for broken JSON). An error you throw yourself
with `throw new Error(...)` has no status, so it is treated as a 500.

The production setting helps a little too: with the environment variable `NODE_ENV=production` (chapter 20),
Express's built-in page stops showing the stack. We tried it:

```text
<pre>Internal Server Error</pre>
```

Safer, but still HTML, still not what a JSON client can read. You still want your own handler.
:::

:::step{type=task task=not_found title="Your turn: a JSON 404 for unknown paths" file="09-errors/app.js" line="27-28"}
After the routers, add a middleware that answers every request no route answered: **404** with
`{"error":"no route for GET /queens"}` (the request's own method and path).

Step by step:

1. Delete the TODO lines (27 and 28).
2. `app.use((req, res) => { res.status(404).json({ error: `no route for ${req.method} ${req.path}` }); });`
   It takes no `next`: it is the end of the road.
3. Try it:

```text
$ curl -i localhost:3000/queens
HTTP/1.1 404 Not Found
...
Content-Type: application/json; charset=utf-8
...
{"error":"no route for GET /queens"}
```

Why it works only **after** the routers: Express reaches it only when nothing before it answered.

The usual slip: **putting it above `app.use("/apiaries", ...)`.** It catches every request first, and even
`GET /hives/3` gets 404. Check says `GET /hives/3 (the 404 handler must come after the routers) should answer 200`.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
You write the error handler as `app.use((err, req, res) => { ... })`, with three parameters. What happens when apiary
2's read fails?
:::
- [ ] It works the same
- [x] Express sees three parameters, treats it as normal middleware, and the error skips it: the client gets Express's HTML page again
- [ ] Node refuses to start
:::explain
The fourth parameter, `next`, is how Express recognises an error handler, even if you never call it. We tried it: the
500 came back as the old HTML page, and normal requests still worked, so the mistake hides until something fails.
:::
:::

:::step{type=task task=error_handler title="Your turn: one error handler for everything" file="09-errors/app.js" line="30-33"}
Add the last middleware of the file, an error handler, with these rules:

- broken JSON (`err.type === "entity.parse.failed"`): **400** `{"error":"the body is not valid JSON"}`;
- any other error with a 4xx `err.status`: that status and `{"error": err.message}` (a body over 100 KB arrives as a
  413 with the message `request entity too large`);
- anything else: log it with `console.error(err)`, and answer **500**
  `{"error":"something went wrong on our side"}`. Never the error's own message.

Step by step:

1. Delete the TODO lines (30 to 33) and write `app.use((err, req, res, next) => {`, all four parameters.
2. The broken-JSON case first, with `return`.
3. `const status = err.status >= 400 && err.status < 500 ? err.status : 500;`
4. `if (status === 500) { console.error(err); return res.status(500).json({ error: "something went wrong on our side" }); }`
5. `res.status(status).json({ error: err.message });` and `});`.
6. Try all three:

```text
$ curl -i localhost:3000/apiaries/2/inspections
HTTP/1.1 500 Internal Server Error
...
Content-Type: application/json; charset=utf-8
...
{"error":"something went wrong on our side"}
$ curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{name:MR}'
{"error":"the body is not valid JSON"}
```

and in the server's terminal, the whole story, for you only:

```text
Error: the inspection notebook for apiary 2 could not be read
    at loadInspections (/workspace/09-errors/data.js:31:11)
    at async /workspace/09-errors/routes/apiaries.js:33:17
GET /apiaries/2/inspections 500 11.1ms
```

The stack's `at` lines say where the error started: line 31 of `data.js`, called from line 33 of
`routes/apiaries.js`. That is where you would go to fix it.

The usual slips:

- **`res.status(500).json({ error: err.message })`**: the client is told about the notebook (and next time, perhaps,
  about a database password in a connection error). Check says `never the error's own message or stack`.
- **Three parameters**, as in the guess above: Check sees the old HTML page and says `The 500 should answer with JSON`.
- **Forgetting `console.error`**: the client is safe, but nobody will ever know what broke. Check says so.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In Express 5, an `async` route awaits a function that throws. What reaches the error handler?
:::
- [x] The thrown error: Express catches the rejected promise and passes it on
- [ ] Nothing: async errors must be caught with try/catch and `next(err)`
- [ ] A timeout
:::explain
That is one of Express 5's main changes. In Express 4 you needed `try/catch` and `next(err)` in every async route, or a
helper package to do it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the client get "something went wrong on our side" while the log gets the full stack?
:::
- [ ] The stack is too long for HTTP
- [x] The client cannot fix a server failure and must not learn how the server is built; the team needs every detail to fix it
- [ ] JSON cannot hold a stack
:::explain
Two audiences, two messages. Chapter 18 adds a request id to both, so a keeper can quote the id and the team can find
the exact log line.
:::
:::

:::step{type=deep-dive title="Go deeper: error classes, and errors you did not expect"}
**Your own error class.** Routes often want to say "404, hive not found" from deep inside a helper. A tiny class makes
that one line: `class HttpError extends Error { constructor(status, message) { super(message); this.status = status; } }`,
then `throw new HttpError(404, "hive not found")` anywhere, and the handler's 4xx rule answers it.

**Errors outside any request.** A timer or an event listener that throws is not inside a request, so no error handler
sees it, and Node stops the process. `process.on("uncaughtException", ...)` can log it, but the safe response is to log
and exit, and let a supervisor restart the server (chapter 20): after an unknown failure, nothing in memory can be
trusted.

**A common shape.** Many APIs use a standard JSON error shape called "Problem Details" (RFC 9457), with fields such as
`type`, `title`, `status` and `detail`. Hivelog keeps one field, `error`, but the idea is the same: one shape, always.
:::

:::step{type=recap}
You can now:

- explain how errors travel: thrown or rejected, they skip to the first four-parameter error handler;
- add a JSON 404 for unknown paths, after every router;
- write one error handler that keeps 4xx statuses, hides 500 details from clients and logs them;
- explain what Express 5 changed for async routes, and why three parameters is a silent bug.

Next, chapter 10: designing the API as a whole: names, status codes, pages and conflicts.
:::
