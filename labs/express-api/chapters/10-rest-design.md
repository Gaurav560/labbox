:::step{type=story title="Twenty-four inspections on one small screen"}
The keepers have typed in November's inspections: 24 of them so far, and by the end of the season there will be
hundreds. The phone app shows them as a list, newest first. Sending all of them every time the screen opens wastes the
data of a keeper standing on a hillside with one bar of signal, and soon it will be slow for everyone.

And a second problem: two keepers registered the same new apiary on the same afternoon, one as "Wai Riverbank", the
other as "wai riverbank". Now reports split its hives in two.

Both are design questions, not code questions. How should a list come back, piece by piece? What should Hivelog say
when a request is well-formed but clashes with what already exists? This chapter steps back from single routes and
looks at Hivelog's API as a whole, with the rules the best APIs follow.

:::mission
Serve inspections one page at a time with the counts a client needs, and refuse a duplicate apiary with 409
Conflict.
:::
:::

:::step{type=history title="Where REST came from"}
:::before{title="Every API its own language"}
In the 1990s, programs that called each other over a network usually invented their own rules: one address for
everything, the action written inside the message (`getHive`, `deleteHive`), and errors in a format of their own. Every
new service had to be learnt from scratch.
:::

**Roy Fielding** had helped write the HTTP/1.1 rules and co-founded the Apache web server project. In his doctoral
thesis at the University of California, Irvine, in 2000, he described the style that had made the web itself so
successful and called it **REST** (Representational State Transfer).

:::photo{src="/lesson-images/express/roy-fielding.webp" alt="Roy Fielding, a man with short curly hair in a light shirt, speaking at a lectern in a dark hall" credit="Phil Whitehouse" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3ARoy_Fielding_%28cropped%29.jpg"}
Roy Fielding speaking at the OSCON conference in 2008.
:::

:::solved
**Use the web's own rules.** Name things with paths, act on them with HTTP's methods, report results with HTTP's
status codes. A developer who knows one REST API can guess most of the next one.
:::

Most "REST APIs" today, Hivelog included, follow the practical part of his ideas: resources at paths, methods for
actions, status codes for results, and JSON. (Fielding's full definition asks for more, such as links in every
response that show the client where it can go next; few APIs do that.)
:::

:::step{type=concept title="The rules a good API follows"}
Here is Hivelog's API so far, measured against the rules most teams use:

| Rule | Good | Avoid |
|---|---|---|
| **Paths name things, plural nouns** | `/hives`, `/hives/3`, `/apiaries/1/hives` | `/getHive?id=3`, `/hive/3`, `/deleteHive` |
| **Methods say the action** | `DELETE /hives/3` | `POST /hives/3/delete` |
| **Status codes say the result** | 201 created, 204 deleted, 404 missing, 409 clash | 200 with `{"ok":false}` inside |
| **Errors have one shape** | `{"error":"..."}` everywhere (chapter 9) | HTML here, text there |
| **Lists can be filtered and paged** | `/hives?status=weak`, `/inspections?page=2` | one route per filter |
| **Lowercase, words joined by hyphens or camelCase, consistently** | `/apiaries/1/hives`, `perPage` | `/Apiaries`, `per_page` here and `perPage` there |

And the status codes a client most needs to tell apart:

| Code | Means | When Hivelog uses it |
|---|---|---|
| **200** OK | here is what you asked for | reads |
| **201** Created | made it; `Location` says where | `POST /hives`, `POST /apiaries` |
| **204** No Content | done, nothing to send | `DELETE` |
| **400** Bad Request | your request is malformed or breaks a rule | validation (chapter 8) |
| **404** Not Found | no such thing | unknown id or path |
| **409** Conflict | well-formed, but it clashes with what exists | a duplicate apiary name |
| **415** Unsupported Media Type | I cannot read that kind of body | not JSON (chapter 6) |
| **500** Internal Server Error | our fault | chapter 9 |

**Check yourself:** a keeper's app wants to mark hive 3 as weak. Which is the REST way: `POST /hives/3/markWeak`, or
`PATCH /hives/3` with `{"status":"weak"}`? (The second: the path names the hive, the method says "change part of it".)
:::

:::step{type=concept title="Pagination: a list in pages"}
**Pagination** means answering a long list one page at a time. The client says which page and how big; the server
sends that slice and enough numbers to draw the page buttons:

```text
GET /inspections?page=2&perPage=5
{"items":[ ...5 inspections... ],"page":2,"perPage":5,"total":24,"pages":5}
```

The arithmetic, for page `p` of `n` items a page (pages counted from 1):

| What | Formula | For page 2, 5 a page |
|---|---|---|
| index of the first item | `(p - 1) * n` | 5 |
| the slice | `list.slice(start, start + n)` | items at positions 5 to 9 |
| number of pages | `Math.ceil(total / n)` | `Math.ceil(24 / 5)` is 5 |

`slice(start, end)` takes the elements from position `start` up to, but not including, `end`, and never complains when
`end` is past the end of the list: the last page simply has fewer items, and a page after the last is an empty list.

Two more rules make pages trustworthy:

- **A fixed order.** Pages only make sense if the list is always in the same order (SQL from zero, chapter 3 taught the
  same about `LIMIT`). Inspections go newest first, by date, and by id when two share a date.
- **Limits on the size.** A client must not ask for a million items in one page: `perPage` is at most 50, checked by a
  zod schema like chapter 8's.
:::

:::step{type=predict title="Guess first"}
:::question
A route computes the start of page `p` as `p * perPage`. With 5 a page, what does `?page=2` show?
:::
- [ ] The right page
- [x] Items 10 to 14: page 3's items, because pages count from 1 but positions count from 0
- [ ] An error
:::explain
Off by one page. We tried it: `?page=2` gave inspections 14, 13, 12, 11 and 10 instead of 19 to 15. And page 1 would
skip the five newest inspections entirely.
:::
:::

:::step{type=task task=paginate title="Your turn: one page of inspections" file="10-rest-design/routes/inspections.js" line="9-14"}
`routes/inspections.js` is new (mounted at `/inspections` in `app.js`), and it sends all 24 inspections at once.
Make `GET /inspections` answer one page, newest first.

Step by step:

1. Delete the TODO lines and, above the route, write a schema:
   `const Page = z.object({ page: z.coerce.number().int().min(1).default(1), perPage: z.coerce.number().int().min(1).max(50).default(10) });`
2. In the route, `safeParse(req.query)` and answer 400 with `details(...)` when it fails, as in chapter 8.
3. Sort a **copy**, newest first: `const newestFirst = [...inspections].sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id);`.
   `localeCompare` orders the texts; ISO dates like `2026-11-26` sort correctly as text. When two dates are equal it
   gives 0, and `||` falls through to the ids. `[...inspections]` makes a copy, because `sort` changes the array it is
   called on.
4. `const start = (page - 1) * perPage;` and answer
   `{ items: newestFirst.slice(start, start + perPage), page, perPage, total: inspections.length, pages: Math.ceil(inspections.length / perPage) }`.
5. Try it:

```text
$ curl "localhost:3000/inspections?page=2&perPage=5"
{"items":[{"id":19,"hiveId":3,"date":"2026-11-23","broodFrames":1,"queenSeen":true},{"id":18,"hiveId":6,"date":"2026-11-19","broodFrames":6,"queenSeen":true},{"id":17,"hiveId":5,"date":"2026-11-19","broodFrames":4,"queenSeen":true},{"id":16,"hiveId":1,"date":"2026-11-19","broodFrames":2,"queenSeen":true},{"id":15,"hiveId":7,"date":"2026-11-16","broodFrames":1,"queenSeen":true}],"page":2,"perPage":5,"total":24,"pages":5}
$ curl "localhost:3000/inspections?page=9&perPage=5"
{"items":[],"page":9,"perPage":5,"total":24,"pages":5}
$ curl "localhost:3000/inspections?perPage=500"
{"error":"invalid query","details":[{"path":"perPage","message":"Too big: expected number to be <=50"}]}
```

`broodFrames` is how many frames hold young bees (brood), and `queenSeen` whether the keeper spotted the queen: the
two facts a keeper notes first at every inspection.

The usual slips:

- **`page * perPage`** for the start: page 2 shows 14 to 10, and Check shows those ids next to the right ones.
- **Forgetting to sort**: the oldest inspections come first, and Check says to sort newest first before slicing.

Press **Check**.
:::

:::step{type=concept title="409 Conflict: well-formed, but it clashes"}
Some requests are perfectly shaped and still cannot be done, because of what already exists. A new apiary named
"manghar ridge" passes every check of chapter 8 (a text, three to forty characters), yet "Manghar Ridge" is already
there. That is not a malformed request (400) and not a server failure (500). HTTP has a code for it:
**409 Conflict**, "this clashes with the current state of the resource".

The client can act on it: show "that name is taken, choose another", instead of "something is wrong with your request".

Compare names in a way that ignores capital letters, so "Wai Riverbank" and "wai riverbank" clash:
`a.name.toLowerCase() === name.toLowerCase()`. (Chapter 12 lets the database enforce this with a unique index, which
also holds when two requests arrive at the same moment.)
:::

:::step{type=task task=conflict_409 title="Your turn: POST /apiaries, with a 409" file="10-rest-design/routes/apiaries.js" line="19-21"}
Add `POST /apiaries` to the apiaries router. `ApiaryInput` is already written at the top of the file (name 3 to 40
characters, village 2 to 40, both trimmed).

- A body that does not fit: **400** with `details`.
- A name that already exists, in any mix of capital letters: **409** with
  `{"error":"an apiary called <name> already exists"}`.
- Otherwise: **201**, `Location: /apiaries/<id>`, and the new apiary (the id is one more than the highest).

Step by step:

1. Delete the TODO lines (19 to 21) and start `router.post("/", (req, res) => {`.
2. `safeParse(req.body)` with `ApiaryInput`, and the 400.
3. `if (apiaries.some((a) => a.name.toLowerCase() === name.toLowerCase())) { return res.status(409).json(...); }`
4. Build `{ id, name, village }`, push it, and answer `res.status(201).location(...).json(apiary)`.
5. Try a new one, then a clash:

```text
$ curl -i -X POST localhost:3000/apiaries -H "Content-Type: application/json" -d '{"name":"Wai Riverbank","village":"Wai"}'
HTTP/1.1 201 Created
...
Location: /apiaries/4
...
{"id":4,"name":"Wai Riverbank","village":"Wai"}
$ curl -i -X POST localhost:3000/apiaries -H "Content-Type: application/json" -d '{"name":"manghar ridge","village":"Manghar"}'
HTTP/1.1 409 Conflict
...
{"error":"an apiary called manghar ridge already exists"}
```

The usual slip: **comparing names exactly** (`a.name === name`). "manghar ridge" then slips through as a second apiary,
and Check expects a 409 for it.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A page answer includes `total` and `pages`. Why not send just the items?
:::
- [ ] JSON needs them
- [x] The client needs them to show "page 2 of 5" and to know when to stop asking for more
- [ ] For speed
:::explain
Without the counts, a client must keep asking until a page comes back empty. With them, it can draw the buttons at
once.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which status fits "you tried to create a hive in apiary 9, which does not exist"?
:::
- [x] 400 (or 422): the request refers to something that is not there, so it cannot be processed
- [ ] 404: the path `/hives` was not found
- [ ] 409: a clash with an existing hive
:::explain
`/hives` exists, so 404 would mislead (a 404 is about the URL). Hivelog uses 400 with details for it, from chapter 8.
409 is for clashes with something that does exist, like a duplicate name.
:::
:::

:::step{type=deep-dive title="Go deeper: cursors, PUT and PATCH, and versions"}
**Cursor pagination.** Pages counted by number shift when new items arrive: a new inspection pushes everything down one
place, and the next page repeats an item. Big APIs often use a **cursor** instead: "give me 10 after inspection 19"
(`?after=19`). It never repeats or skips, and with an index it stays fast on huge tables (SQL from zero, chapter 3,
called it keyset paging).

**PUT and PATCH.** `PUT /hives/3` with a whole hive replaces it (and is idempotent: sending it twice changes nothing
more). `PATCH /hives/3` with `{"status":"weak"}` changes only the fields sent. Both answer 200 with the updated record,
or 404.

**Versions.** When an API must change in a way that breaks old phone apps, teams publish the new one beside the old,
for example under `/v2/...` (one line in `app.js` with routers), and switch the old one off once nobody uses it.

**Documentation.** Many APIs describe themselves in an **OpenAPI** file (JSON or YAML listing every path, parameter
and response), from which tools draw documentation pages and generate client code.
:::

:::step{type=recap}
You can now:

- explain REST as practised: plural nouns in paths, methods for actions, status codes for results, one error shape;
- page through a list with `page` and `perPage`: a fixed order, `slice`, and `total` and `pages` for the client;
- tell 400, 404 and 409 apart, and answer a clash with 409 Conflict;
- choose between offset and cursor pagination, and between PUT and PATCH.

That completes Part 2. Next, Part 3 starts with chapter 11: Hivelog moves its records into Postgres.
:::
