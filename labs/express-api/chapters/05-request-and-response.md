:::step{type=story title="Only the weak hives, please"}
Every Saturday the cooperative's senior keeper drives round the three apiaries to help with the hives that are
struggling. Before she leaves, she wants one list: the **weak** hives, and only at the apiaries she is visiting that
day. Today she would have to download all of them and pick by eye.

She does not need a new address for every question. `GET /hives` is the right resource; what she needs is a way to
**ask a question about it**: "which of the hives have this status, in this apiary?". That is what the part of a URL
after the `?` is for.

And there is the other end of a hive's life: a colony that dies over the winter, or a box sold to another keeper,
must leave the records. This chapter reads everything a request can carry, and sends answers whose status codes say
precisely what happened.

:::mission
Filter `GET /hives` by status, species and apiary using the query string, and remove a hive with `DELETE /hives/:id`.
:::
:::

:::step{type=concept title="Everything a request carries"}
A request reaches your route as `req`. You have used two of its properties already; here is the whole picture, for
`curl "localhost:3000/hives?status=weak&apiaryId=1"`:

| Property | What it holds | For that request |
|---|---|---|
| `req.method` | the method | `"GET"` |
| `req.path` | the path, without the query | `"/hives"` |
| `req.originalUrl` | the path and the query, as sent | `"/hives?status=weak&apiaryId=1"` |
| `req.params` | route parameters (`:id`, chapter 4) | `{}` (this route has none) |
| `req.query` | the query string, as an object | `{ status: "weak", apiaryId: "1" }` |
| `req.get(name)` / `req.headers` | request headers (`req.get` ignores capital letters) | `req.get("user-agent")` is `"curl/8.5.0"` |
| `req.body` | the parsed body (needs `express.json()`) | `undefined`: a GET has no body |

The **query string** is everything after `?`: `key=value` pairs joined by `&`. We asked a test route to echo what
Express made of two queries:

```text
GET /echo?status=weak&frames=8
{"query":{"status":"weak","frames":"8"},"userAgent":"curl/8.5.0","accept":"*/*","method":"GET","path":"/echo","originalUrl":"/echo?status=weak&frames=8"}
GET /echo?status=weak&status=strong
{"query":{"status":["weak","strong"]},...}
```

Two things to learn from that:

1. **Every query value is text**, like route parameters: `frames` is `"8"`, not `8`. Compare with numbers only after
   `Number(...)`.
2. **The same key twice becomes an array.** A route that expects one text must be ready for an array (or refuse it,
   chapter 8).

Spaces and other special characters in a URL are written with `%` and two hexadecimal digits: `%20` is a space, so
`?species=Apis%20mellifera` arrives in `req.query.species` as `"Apis mellifera"`. Express decodes it for you.

**Check yourself:** for `GET /hives/3?details=full`, what are `req.params.id` and `req.query.details`? (`"3"` and
`"full"`: one is part of the path, the other comes after the `?`.)
:::

:::step{type=concept title="Path or query?"}
Both carry information, so which goes where? The rule most APIs follow:

| Use the path for | Use the query for |
|---|---|
| **which resource**: `/hives/3` is one thing with its own address | **questions about a list**: filters, sorting, pages |
| things that must be there | things that are optional |
| `/apiaries/1/hives`: the hives that belong to apiary 1 | `/hives?apiaryId=1`: the hive list, filtered |

A good test: without the part, does the address still mean something? `/hives` without `?status=weak` is still the
list, just unfiltered, so status is a query. `/hives/3` without the `3` is a different thing, so the id belongs in the
path.
:::

:::step{type=predict title="Guess first"}
:::question
A route filters with `hives.filter((h) => h.apiaryId === req.query.apiaryId)`. What does `GET /hives?apiaryId=1`
give?
:::
- [ ] The three hives of apiary 1
- [x] An empty list: `"1" === 1` is false for every hive
- [ ] An error
:::explain
The same trap as `req.params` in chapter 4: the query value is the text "1". `Number(req.query.apiaryId)` first.
:::
:::

:::step{type=task task=read_query title="Your turn: filter the hive list" file="05-request-and-response/app.js" line="20-25"}
Teach `GET /hives` three filters that combine:

- `?status=weak` keeps the hives whose status is `weak`;
- `?species=Apis%20mellifera` keeps that species;
- `?apiaryId=1` keeps the hives of apiary 1.

With no query at all, every hive comes back, as before.

Step by step:

1. Delete the TODO lines (20 to 22).
2. In the route, take the three values out of the query: `const { status, species, apiaryId } = req.query;`
   (each is `undefined` when that key was not sent).
3. Start from the whole list, `let result = hives;`, and narrow it once per filter that was sent:
   `if (status) result = result.filter((h) => h.status === status);`, the same for `species`, and for `apiaryId`
   compare `h.apiaryId === Number(apiaryId)`.
4. `res.json(result);`
5. Try it (the quotes around the URL stop the shell from reading `&` as "run in the background"):

```text
$ curl "localhost:3000/hives?status=weak"
[{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"},{"id":7,"apiaryId":3,"name":"TL-02","species":"Apis cerana","frames":5,"status":"weak"}]
$ curl "localhost:3000/hives?species=Apis%20mellifera&apiaryId=1"
[{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}]
$ curl "localhost:3000/hives?apiaryId=3&status=strong"
[{"id":6,"apiaryId":3,"name":"TL-01","species":"Apis cerana","frames":7,"status":"strong"}]
```

`filter` never changes the original array; it gives back a new, shorter one, so `hives` stays complete for the next
request.

The usual slips:

- **`h.apiaryId === apiaryId`** without `Number`: every apiary filter gives `[]`, and Check says
  `req.query values are text`.
- **`?status=Weak`** with a capital W gives `[]`: the comparison is exact, as with SQL text in SQL from zero.
- **Forgetting the quotes** around a URL with `&` in the terminal: the shell cuts the command at the `&`, and curl
  only sends the first filter.

Press **Check**.
:::

:::step{type=concept title="Everything a response can say"}
The response side has its own toolkit. Each method returns `res`, so they chain (`res.status(201).location(...).json(...)`):

| Method | Does | Example |
|---|---|---|
| `res.status(code)` | sets the status code (the default is 200) | `res.status(404)` |
| `res.set(name, value)` | sets a header | `res.set("Cache-Control", "no-store")` |
| `res.location(url)` | sets the `Location` header | after a create (chapter 4) |
| `res.json(value)` | sends JSON, sets `Content-Type: application/json` | most API answers |
| `res.send(text)` | sends text or HTML | the home page |
| `res.end()` | ends with no body at all | a 204 |
| `res.sendStatus(code)` | sets the code and sends its name as the body | `res.sendStatus(403)` sends `Forbidden` |

**204 No Content** is the status for "it worked, and there is nothing to say": the usual answer to a DELETE. HTTP
forbids a body on a 204, so the response must end without one: `res.status(204).end()`.
:::

:::step{type=task task=set_status title="Your turn: DELETE /hives/:id" file="05-request-and-response/app.js" line="46-47"}
Remove a hive from Hivelog: `DELETE /hives/:id` answers **204** with no body when the hive existed, and **404** with
`{"error":"hive not found"}` when it did not.

Step by step:

1. Delete the TODO lines (46 and 47) and start `app.delete("/hives/:id", (req, res) => {`.
2. Find the hive's **position** in the array: `const index = hives.findIndex((h) => h.id === Number(req.params.id));`.
   `findIndex` gives `-1` when no element matches.
3. `if (index === -1) { return res.status(404).json({ error: "hive not found" }); }`
4. `hives.splice(index, 1);` removes one element at that position, changing the array itself (unlike `filter`).
5. `res.status(204).end();` and `});`.
6. Try it twice: BO-02, the queenless hive, did not survive.

```text
$ curl -i -X DELETE localhost:3000/hives/5
HTTP/1.1 204 No Content
X-Powered-By: Express
Date: Sun, 29 Nov 2026 09:34:57 GMT
Connection: keep-alive
Keep-Alive: timeout=5

$ curl -i -X DELETE localhost:3000/hives/5
HTTP/1.1 404 Not Found
...
{"error":"hive not found"}
$ curl localhost:3000/health
{"status":"ok","hives":6}
```

No `Content-Type`, no `Content-Length`, no body: the status line says it all. The second DELETE finds nothing, and
`/health` now counts six.

One surprise we tried: `res.status(204).json({ deleted: true })` also sends **no** body. Node drops any body on a 204,
because HTTP forbids it, so the JSON is silently thrown away. Write `.end()`, which says what really happens.

The usual slip: **`hives = hives.filter(...)`** to remove it. `hives` was declared with `const` (by the
`const { apiaries, hives } = require("./data")` line), so Node refuses: `TypeError: Assignment to constant variable.`
Change the array in place with `splice`, so every module that shares it sees the change.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The keeper's app sends `GET /hives?apiaryId=2&apiaryId=3`. What is `req.query.apiaryId`?
:::
- [ ] `"3"`, the last one
- [x] `["2", "3"]`, an array of texts
- [ ] `2`
:::explain
Repeated keys become an array. `Number(["2","3"])` is `NaN`, so the filter would find nothing; chapter 8 shows how to
check query values and refuse ones that do not fit.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which answer fits `DELETE /hives/4` when hive 4 was removed?
:::
- [ ] `200` with the text "deleted"
- [x] `204` with no body
- [ ] `201` with a Location header
:::explain
204 means "done, nothing to send back". 200 with a body is also allowed (some APIs return the deleted record), but
never 201: nothing was created.
:::
:::

:::step{type=deep-dive title="Go deeper: bodies, sizes and content types"}
**Body size limits.** `express.json()` refuses bodies over 100 KB by default with **413 Payload Too Large**, so a
client cannot exhaust the server's memory with one giant request. `express.json({ limit: "1mb" })` raises it.

**Other body formats.** `express.urlencoded()` reads HTML form posts (`name=MR-05&frames=3`), `express.text()` plain
text, `express.raw()` raw bytes. Each reads only requests whose `Content-Type` matches it.

**Content negotiation.** `req.accepts("json")` checks what the client said it can read in its `Accept` header (curl
sends `*/*`, "anything"). `res.format({ json: ..., html: ... })` answers in the format the client prefers.

**Idempotent methods.** GET, PUT and DELETE are **idempotent**: doing them twice leaves the server in the same state as
doing them once (the second DELETE finds nothing to delete). POST is not: two POSTs make two hives. Phone apps on bad
networks retry requests, so this matters; chapter 10 comes back to it.
:::

:::step{type=recap}
You can now:

- read every part of a request: `req.method`, `req.path`, `req.params`, `req.query`, `req.get()` and `req.body`;
- choose between a path segment and a query parameter, and convert query texts before comparing;
- filter a list with optional, combinable query parameters;
- answer with the right status and body: `res.status`, `res.set`, `res.json`, `res.end`, and 204 for a DELETE.

That completes Part 1. Next, Part 2 starts with chapter 6: middleware, the code that runs before your routes.
:::
