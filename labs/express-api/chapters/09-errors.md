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

Be the keeper's app for a moment. Start this chapter's Hivelog in the first terminal (stop chapter 8's with **Ctrl + C**
first):

```bash run
cd /workspace/09-errors && npm run dev
```

and ask for apiary 2's inspections in the second terminal:

```bash run
curl -i localhost:3000/apiaries/2/inspections
```

You get the status 500 and the HTML page of the story. Apiary 1 still works, if you ask for it.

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

Here is a handler that speaks to both. Suppose each hive stood on a scale, and a route read it over the network:

```js
app.get("/scales/:hive", async (req, res) => {
  throw new Error("scale 7 does not answer at 10.4.0.17");
});

app.use((err, req, res, next) => {
  console.error(err); // for the team, in the server's log
  res.status(503).json({ error: "the hive scales are offline" }); // for the client
});
```

We ran it. The client got `503 Service Unavailable` with `{"error":"the hive scales are offline"}`. The server's terminal
showed the real message, with the address of the broken scale, and the lines of code it came from. This handler treats
every error alike. Hivelog's will look at the error first.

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
After the routers, in place of the two TODO lines, add a middleware that answers every request no route answered:
**404** with `{"error":"no route for GET /queens"}`, where the message holds the request's own method and path
(`req.path`, without the query).

It is an ordinary middleware, registered for every path. The only new thing is its place: Express reaches it only when
nothing before it answered. It is the end of the road, so it has no use for `next`.

```bash run
curl -i localhost:3000/queens
```

```text
HTTP/1.1 404 Not Found
X-Powered-By: Express
Content-Type: application/json; charset=utf-8
...
{"error":"no route for GET /queens"}
```

The usual slip: **putting it above `app.use("/apiaries", ...)`.** It catches every request first, and even
`GET /hives/3` gets 404. Check says `GET /hives/3 (the 404 handler must come after the routers) should answer 200`.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
You write the error handler as `app.use((err, req, res) => { ... })`, with three parameters. What happens when apiary
2's read fails?
:::
- [x] The error skips it, and the client gets Express's HTML page
- [ ] It works as before, because its first parameter is called `err`
- [ ] Node refuses to start, because an error handler needs `next`
:::explain
Express counts the parameters. With three, it is a normal middleware, and errors skip those. The fourth parameter,
`next`, is how Express recognises an error handler, even if you never call it. We tried it: the 500 came back as the
old HTML page, and normal requests still worked, so the mistake hides until something fails.
:::
:::

:::step{type=task task=error_handler title="Your turn: one error handler for everything" file="09-errors/app.js" line="30-33"}
Add the last middleware of the file, an error handler, in place of the four TODO lines. It sorts the errors by these
rules:

- broken JSON (`err.type === "entity.parse.failed"`): **400** `{"error":"the body is not valid JSON"}`;
- any other error with a 4xx `err.status`: that status and `{"error": err.message}` (a body over 100 KB arrives as a
  413 with the message `request entity too large`);
- anything else: log it with `console.error(err)`, and answer **500**
  `{"error":"something went wrong on our side"}`. Never the error's own message.

The three rules are three ways out of one function, and each sends exactly one answer. Check them in this order. An
error without a status, like the one from the notebook, must end in the last rule, and so must an error that brings a
5xx of its own.

Save, and try the failing read:

```bash run
curl -i localhost:3000/apiaries/2/inspections
```

```text
HTTP/1.1 500 Internal Server Error
X-Powered-By: Express
Content-Type: application/json; charset=utf-8
...
{"error":"something went wrong on our side"}
```

In the first terminal stands the whole story, for you only:

```text
Error: the inspection notebook for apiary 2 could not be read
    at loadInspections (/workspace/09-errors/data.js:31:11)
    at async /workspace/09-errors/routes/apiaries.js:33:17
GET /apiaries/2/inspections 500 12.0ms
```

Then the broken JSON of chapter 4:

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{name:MR}'
```

```text
{"error":"the body is not valid JSON"}
```

The stack's `at` lines say where the error started: line 31 of `data.js`, called from line 33 of
`routes/apiaries.js`. That is where you would go to fix it.

The usual slips:

- **`res.status(500).json({ error: err.message })`**: the client is told about the notebook (and next time, perhaps,
  about a database password in a connection error). Check says `never the error's own message or stack`.
- **Three parameters**, as in the guess above: Check sees the old HTML page and says `The 500 should answer with JSON`.
- **Forgetting `console.error`**: the client is safe, but nobody will ever know what broke. Check says so.
- **No `return` before the first two answers.** The function goes on to the next rule and tries to answer again, and the
  terminal shows chapter 4's `ERR_HTTP_HEADERS_SENT`.

Press **Check**.
:::

:::step{type=try title="Stop inside a route: the debugger" file="09-errors/routes/hives.js" line="8-19"}
An error is honest: its stack names the file and the line. The harder kind of mistake makes no noise. The answer is a
200, and it is not what you expected. Then you want to see what the code sees. Many people add a `console.log`, look,
and add the next one. A **debugger** does it better. It stops the program at a line that you choose, a **breakpoint**,
shows you every variable as it is at that moment, and goes on step by step.

Node has a debugger built in. Try it on the filters of chapter 8. In the first terminal, stop Hivelog with **Ctrl + C**
and start it with one word more:

```bash run
cd /workspace/09-errors && node inspect server.js
```

Node stops at the first line of `server.js` that does something, and `debug>` waits for your commands:

```text
Break on start in server.js:2
  1 // Starts Hivelog: run it with  node server.js  (stop it with Ctrl + C).
> 2 const app = require("./app");
  3
  4 const PORT = process.env.PORT || 3000;
debug>
```

Type two commands there. `sb` sets a breakpoint, here at line 15 of `routes/hives.js`, the first filter. `cont` lets the
program continue:

```text
debug> sb('routes/hives.js', 15)
Warning: script 'routes/hives.js' was not loaded yet.
debug> cont
< Hivelog listening on http://localhost:3000
```

(The warning is fine: at that moment Node had not read the file yet. A `<` stands before everything that Hivelog itself
prints.) Now ask for the weak hives of apiary 3, in the second terminal:

```bash run
curl "localhost:3000/hives?status=weak&apiaryId=3"
```

curl waits, because Hivelog has stopped in the middle of the route. Look at the first terminal:

```text
break in routes/hives.js:15
 13   const { status, species, apiaryId } = parsed.data;
 14   let result = hives;
>15   if (status) result = result.filter((h) => h.status === status);
 16   if (species) result = result.filter((h) => h.species === species);
 17   if (apiaryId) result = result.filter((h) => h.apiaryId === apiaryId);
```

You can now ask for anything that the route knows. `p` prints the value of an expression:

```text
debug> p req.query
{ status: 'weak', apiaryId: '3' }
debug> p parsed.data
{ status: 'weak', apiaryId: 3 }
debug> p result.length
7
```

There is the work of chapter 8, before your eyes: the text `'3'` came in, and the schema made the number `3` of it. All
seven hives are still in the list. `next` goes one step further. Line 15 has two steps, the question and the filter, so
type it twice, and look again:

```text
debug> next
debug> next
debug> p result.map((h) => h.name)
[ 'MR-03', 'TL-02' ]
```

Two weak hives are left, and the filter for the apiary is still to come. Let the request finish with `cont`. curl gets
its answer, TL-02, and Hivelog's log says how long it had to wait for you:

```text
debug> cont
< GET /hives?status=weak&apiaryId=3 200 11846.3ms
```

`.exit` ends the debugger and Hivelog with it. These commands are enough for most hunts:

| Type | What it does |
|---|---|
| `sb('routes/hives.js', 15)` | sets a breakpoint; `cb('routes/hives.js', 15)` takes it away |
| `cont` | goes on to the next breakpoint |
| `next` | goes one step on, in this function |
| `step`, `out` | goes into the function that is called here, and comes out again |
| `p something` | prints a value |
| `bt` | prints the calls that led here: you will find `logger` and `requireJson` of chapter 6 among them |

**On your own computer** you click instead of typing. In VS Code, press **Ctrl + Shift + P**, choose **Debug: Create
JavaScript Debug Terminal**, and start Hivelog in the terminal that opens. A click to the left of line 15 sets a
breakpoint, a red dot, and the variables stand in a panel at the side. Chrome can do it too: start `node --inspect
server.js`, and open `chrome://inspect`.

One warning: whoever reaches the debugger can run any code in your program. So Node opens it only for its own machine, at
`127.0.0.1:9229`. Leave it that way, and never use it on a server that others can reach.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In Express 5, an `async` route awaits a function that throws. What reaches the error handler?
:::
- [ ] Nothing, because only `next(err)` can send an error there
- [x] The error that was thrown, because Express 5 watches the promise of the route
- [ ] A timeout error, once the request has waited too long
:::explain
Express 5 watches the promise of every route, and passes the error of a rejected one down the chain. In Express 4 you
needed `try/catch` and `next(err)` in every async route, or a helper package to do it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the client get "something went wrong on our side" while the log gets the full stack?
:::
- [ ] Because a stack trace is too long for an HTTP response
- [x] Because the details help an attacker, and not the client
- [ ] Because JSON has no way to hold a text with several lines
:::explain
Two audiences, two messages. The client cannot fix a server failure and must not learn how the server is built; the team
needs every detail to repair it. Chapter 18 adds a request id to both, so a keeper can quote the id and the team can find
the exact log line.
:::
:::

:::step{type=deep-dive title="Go deeper: error classes, and errors you did not expect"}
**Your own error class.** Routes often want to say "404, hive not found" from deep inside a helper. A tiny class makes
that one line:
`class HttpError extends Error { constructor(status, message) { super(message); this.status = status; } }`, then
`throw new HttpError(404, "hive not found")` anywhere, and the handler's 4xx rule answers it.

**An error after the answer has begun.** When a route fails halfway through a long response, the status line has left
already, and a second answer is impossible. Careful handlers start with `if (res.headersSent) return next(err);`, and
Express then closes the connection, so the client can tell that something is missing.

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
- explain what Express 5 changed for async routes, and why three parameters is a silent bug;
- stop Hivelog in the middle of a route with `node inspect`, look at its variables, and go on step by step.

Next, chapter 10: designing the API as a whole: names, status codes, pages and conflicts.
:::
