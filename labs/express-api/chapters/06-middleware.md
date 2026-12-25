:::step{type=story title="Something for every request"}
Welcome to Part 2. Hivelog has seven routes now, and two new wishes have arrived that are not about any one of them.

The cooperative's treasurer wants a log: one line for every request, saying what was asked, how it was answered, and
how long it took, so that when a keeper says "the app was slow this morning" someone can look. And a keeper's
phone app has been sending forms instead of JSON to `POST /hives`, and gets the confusing answer "name and the id of a
real apiary are required" for a hive that clearly had both.

Neither belongs inside a route. Copying a log line into seven routes would be seven chances to forget one, and the
eighth route would have no log at all. Express has a better place for code that applies to every request:
**middleware**.

:::mission
Add a middleware that logs every request with its status and its time, and a middleware that refuses non-JSON
bodies with 415, in the right place in the chain.
:::
:::

:::step{type=concept title="Middleware: functions in a chain"}
Start this chapter's Hivelog in the first terminal. If chapter 5's is still running there, stop it with **Ctrl + C**
first:

```bash run
cd /workspace/06-middleware && npm run dev
```

Ask for something in the second terminal, and then look at the first one:

```bash run
curl localhost:3000/apiaries
```

The apiaries arrive, and the first terminal says nothing about it. This chapter fills that silence.

A **middleware** is a function that Express calls for a request **before** (or instead of) the route, with three
arguments:

```js
app.use((req, res, next) => {
  // look at req, change it, set headers on res...
  next(); // ...then pass the request on to the next function in the chain
});
```

`app.use(fn)` adds `fn` to the chain for **every** request (any method, any path). Express then calls the functions
**in the order you added them**: every `app.use`, then the routes (`app.get`, `app.post` and the rest are middleware
too, just with a method and a path attached). Each function must do one of two things:

| It can | By | Then |
|---|---|---|
| **pass the request on** | calling `next()` | Express calls the next matching function in the chain |
| **answer the request** | `res.json(...)`, `res.status(...).end()`... | the chain stops here; later functions never run |

If a middleware does neither, the request hangs, exactly like the forgotten `res.end` of chapter 2.

You already have one: `app.use(express.json())`. `express.json()` **makes** a middleware function; the function reads
the body and calls `next()`.

Every car on a national highway passes the same toll booths before it can go on, whatever its destination. A booth
looks at each vehicle, lets most of them through, and stops the few that do not qualify.

:::photo{src="/lesson-images/express/toll-plaza.webp" alt="A wide toll plaza across a national highway under a grey monsoon sky, with tanker lorries and a white car lined up at the booths" credit="Biswarup Ganguly" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3APalsit_Toll_Plaza_-_National_Highway_2_-_Burdwan_-_2017-10-21_5065.JPG"}
Palsit Toll Plaza on National Highway 2, West Bengal.
:::

:::diagram{name="ex-middleware"}
POST /hives passes the logger, requireJson and express.json before the route answers; the logger writes its line when the response has finished.
:::

**Check yourself:** a middleware calls `res.status(401).json(...)` and then `next()`. What goes wrong? (Two answers to
one request: the route runs too and tries to answer again. Answer **or** call `next()`, never both.)
:::

:::step{type=example title="Worked example: a header on every response"}
Here is a tiny middleware that labels every response with Hivelog's version, and logs when it is called (only to
read; it is not in your files):

```js
app.use((req, res, next) => {
  res.set("X-Hivelog-Version", "1.0.0"); // a header, set before any route answers
  console.log("middleware saw", req.method, req.path);
  next();
});
```

1. It runs for every request, so every response gets the header, even Express's own 404 pages.
2. `res.set` only **prepares** a header; it is sent when someone answers.
3. `next()` hands the request on. The route then answers as usual, with the header already in place.

Headers can only be set **before** the response starts. Once a route has called `res.json`, the status line and the
headers are gone, so code that runs later can read `res.statusCode` but cannot change it.

That raises a question for logging: a middleware runs **before** the route, but a log line needs the status code,
which only exists **after** the route has answered. The answer is an **event**. `res` announces `"finish"` when the
response has been completely sent, and `res.on("finish", fn)` asks to be called then. `fn` is called a **listener**.
Register it on the way in; it runs on the way out. This middleware counts the answers:

```js
let answered = 0;

app.use((req, res, next) => {
  res.on("finish", () => {
    answered = answered + 1; // runs later, when the response has been sent
    console.log("answers so far:", answered, "the last status:", res.statusCode);
  });
  next(); // runs now
});
```

We asked for `/health` and then for `/nothing`, and the terminal showed the real status each time:

```text
answers so far: 1 the last status: 200
answers so far: 2 the last status: 404
```

One more tool for the task. To measure how long something takes, read a clock twice and subtract. Node has a good one
built in, `performance.now()`, which counts milliseconds with fractions:

```js
const before = performance.now();
// ... the work ...
const ms = performance.now() - before;
console.log(ms);            // 92.91432499999999
console.log(ms.toFixed(1)); // 92.9, as text with one decimal
```
:::

:::step{type=predict title="Guess first"}
:::question
A logging middleware prints `res.statusCode` straight away, before calling `next()`. What does it print for
`GET /hives/99`, which ends in a 404?
:::
- [x] 200, the value that `res.statusCode` has until a route sets another one
- [ ] 404, because Express finds the route before it starts the chain
- [ ] `undefined`, because no route has set a status yet
:::explain
`res.statusCode` starts at 200 and changes only when a route sets it. At that moment the route has not even run. We
tried it: the log said `GET /hives/99 200 0.0ms`, wrong twice, because the time was measured before any work too.
:::
:::

:::step{type=task task=log_middleware title="Your turn: a request log" file="06-middleware/app.js" line="7-9"}
Add a middleware, first in the chain (where the three TODO lines are), that prints one line per request once its
response has been sent:

```text
GET /apiaries 200 13.0ms
```

That is the method, the path with its query, the status code, and the time in milliseconds with one decimal and `ms`
right behind it, with one space between the parts. The table in chapter 5 has the property that holds the path **with**
its query.

Two things happen on the way in and two on the way out. Decide for each of the four where it belongs: note the time,
call `next()`, work out how long it took, print the line.

Save, make a few requests in the second terminal, and watch the first one:

```bash run
curl localhost:3000/apiaries
curl localhost:3000/hives/99
curl "localhost:3000/hives?status=weak"
curl -X DELETE localhost:3000/hives/5
```

The first terminal, with the log of our run:

```text
Hivelog listening on http://localhost:3000
GET /apiaries 200 13.0ms
GET /hives/99 404 2.9ms
GET /hives?status=weak 200 3.5ms
DELETE /hives/5 204 0.8ms
```

Your times will differ. The first request is often the slowest: Node is still preparing code it has not run before.

The usual slips:

- **Logging before `next()`**, without the `"finish"` listener: every line says `200 0.0ms`, even for a 404. Check
  says `The 404 should be logged too, with its real status`.
- **Logging right after `next()`**, again without the listener. This one looks right today, because every route of this
  chapter has answered by the time `next()` comes back. A route that waits for a database has not. Check asks a route that
  answers 202 after 60 milliseconds, and such a logger prints `GET /check-slow 200 0.2ms` for it.
- **Forgetting `next()`**: every request hangs, and Check reports that the request never got an answer.

Press **Check**.
:::

:::step{type=concept title="Order is everything"}
Because Express calls the chain in the order it was built, **where** you put `app.use` decides what it can do:

| Placed | Runs for | Use it for |
|---|---|---|
| before the routes | every request, before any route answers | logging, checking, reading bodies, sign-in (chapter 15) |
| after the routes | only requests that no route answered | the "not found" handler (chapter 9) |

A middleware that should **stop** bad requests must come before the routes it protects. Placed after them, it never
sees a request that a route has already answered.

Here is one that stops a kind of request. The cooperative decides that only the office removes hives:

```js
function noDeletes(req, res, next) {
  if (req.method === "DELETE") {
    return res.status(403).json({ error: "hives are removed at the office only" });
  }
  next();
}

app.use(noDeletes); // before the routes
```

It has a name this time, so other files can use it too, and `app.use(noDeletes)` puts it in the chain. (No brackets after
the name: you hand Express the function, and Express calls it.) We ran it: a DELETE got `HTTP/1.1 403 Forbidden` and the
error, hive 5 stayed, and every other request went on to its route.

For the task you also need to know what kind of body a request brings. `req.is(type)` checks the request's
`Content-Type` header: `req.is("application/json")` gives the matching type when the body is JSON (also with
`; charset=utf-8` after it), `false` when it is something else, and `null` when there is no body at all.

The status for "I cannot read this kind of body" is **415 Unsupported Media Type**.
:::

:::step{type=task task=middleware_order title="Your turn: refuse non-JSON bodies" file="06-middleware/app.js" line="11-13"}
Write a middleware `requireJson`: a **POST, PUT or PATCH** whose body is not JSON gets **415** with
`{"error":"..."}` and goes no further; every other request continues. Register it so it protects every route. The three
TODO lines, right after your logger, are a good place.

It has the shape of `noDeletes`, with two questions instead of one: is the method one of the three, **and** is the body
something other than JSON? For the first question an array helps: `["Manghar", "Tapola"].includes(village)` is true when
`village` is one of the values in the list. PUT and PATCH are the methods that change a record which is already there.
Hivelog has no such route yet; the day somebody adds one, it is protected already.

Save, and try both kinds of POST:

```bash run
curl -i -X POST localhost:3000/hives -d "name=MR-05"
```

```text
HTTP/1.1 415 Unsupported Media Type
...
{"error":"send the body as JSON, with Content-Type: application/json"}
```

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1}'
```

```text
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new"}
```

curl's `-d` without a `Content-Type` header sends a form (`application/x-www-form-urlencoded`), which is exactly what
the phone app was doing. The log line for it reads `POST /hives 415 0.4ms`: the logger stands before `requireJson` in the
chain, so refused requests are in the log too.

The usual slips:

- **`app.use(requireJson)` at the end of the file.** The POST route answers first (with its 400), and requireJson never
  runs for it. Check says `It reached the POST route (which answered 400)`.
- **No `return` before the 415.** The client gets its 415, the function goes on to `next()`, and the route runs after all.
  We tried it: the log said `POST /hives 400`, and the terminal showed
  `Error [ERR_HTTP_HEADERS_SENT]: Cannot set headers after they are sent to the client`, chapter 4's sign of two answers
  to one request.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A middleware should apply only to paths under `/admin`. How do you register it?
:::
- [ ] With `app.use(fn)`, and a check of `req.path` in every route
- [x] With `app.use("/admin", fn)`
- [ ] With `app.get("/admin", fn)`, which also covers what is below it
:::explain
`app.use` takes an optional path prefix. `app.use("/admin", fn)` runs for `/admin`, `/admin/users` and so on, with any
method; `app.get("/admin", fn)` runs for a GET of exactly that path. Chapter 7 uses the prefix to mount whole routers.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the logger write its line inside `res.on("finish", ...)` instead of at the end of the middleware?
:::
- [x] Because the status and the time are known only after the route has answered
- [ ] Because a `console.log` before the answer would hold up the response
- [ ] Because a middleware may not print anything before it calls `next()`
:::explain
The middleware runs on the way in; the listener runs on the way out. One function, two moments in the life of a
request.
:::
:::

:::step{type=deep-dive title="Go deeper: ready-made middleware, and where the time goes"}
**Ready-made middleware.** Most middleware you will use comes from packages: `express.json()` and `express.static()`
from Express itself (chapter 14), `helmet` and `cors` for security (chapter 16), `express-rate-limit` against floods
(chapter 16), `compression` for smaller responses (chapter 19). They are all functions `(req, res, next)`.

**Middleware for one route.** A route can take extra functions before its handler:
`app.post("/hives", requireJson, createHive)`. Express runs them left to right, with the same `next()` rule.

**Logging in production.** Real services log JSON lines, not text, so tools can search them, and they give each request
an id so all its lines can be found together. Chapter 18 does both with the `pino` logger.

**What the time measures.** The logged time runs from when Express started the request to when the last byte was handed
to the operating system. It does not include the network on the way back to the phone, which on a hillside connection
can be far longer.
:::

:::step{type=recap}
You can now:

- explain middleware: a function `(req, res, next)` that either answers or calls `next()`;
- add middleware for every request with `app.use`, and know why the order decides what it can do;
- log each request with its real status and time, using the `"finish"` event;
- stop bad requests early with a middleware that answers 415, before any route runs.

Next, chapter 7: routers, to split Hivelog into one file per resource.
:::
