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
| **Methods say the action** | `PATCH /hives/3`, `DELETE /hives/3` | `POST /hives/3/update`, `POST /hives/3/delete` |
| **Status codes say the result** | 201 created, 204 deleted, 404 missing, 409 clash | 200 with `{"ok":false}` inside |
| **Errors have one shape** | `{"error":"..."}` everywhere (chapter 9) | HTML here, text there |
| **Lists can be filtered and paged** | `/hives?status=weak`, `/inspections?page=2` | one route per filter |
| **Paths in lowercase**, with hyphens between words | `/apiaries`, `/queen-changes` | `/Apiaries`, `/queenChanges` |
| **Names in the query and in JSON in one style**, here camelCase | `perPage`, `apiaryId` | `per_page` here and `apiaryId` there |

And the status codes a client most needs to tell apart:

| Code | Means | When Hivelog uses it |
|---|---|---|
| **200** OK | here is what you asked for | reads, `PUT` and `PATCH` |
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

:::step{type=try title="Changing a hive: PUT and PATCH" file="10-rest-design/routes/hives.js" line="43-58"}
Hivelog can list, show, add and delete hives, but so far no request could **change** one. HTTP has two methods for that,
and this chapter's `routes/hives.js` has a route for each (lines 43 to 58):

| | `PATCH /hives/2` | `PUT /hives/2` |
|---|---|---|
| **It says** | "change only this" | "here is the whole hive, as it should be now" |
| **The body** | one field or more | every field that a client may change |
| **A field that is missing** | stays as it was | 400 |
| **The answer** | 200 with the changed hive, 400 or 404 | the same |

Start this chapter's Hivelog in the first terminal (stop chapter 9's with **Ctrl + C** first):

```bash run
cd /workspace/10-rest-design && npm run dev
```

At MR-02, which is hive 2, a keeper finds no queen and no eggs. Her phone sends the one thing that has changed. In the
second terminal:

```bash run
curl -X PATCH localhost:3000/hives/2 -H "Content-Type: application/json" -d '{"status":"queenless"}'
```

```text
{"id":2,"apiaryId":1,"name":"MR-02","species":"Apis cerana","frames":6,"status":"queenless"}
```

The status is new. The name, the species and the six frames are as they were. A PUT with one field is refused:

```bash run
curl -X PUT localhost:3000/hives/2 -H "Content-Type: application/json" -d '{"frames":7}'
```

```text
{"error":"invalid hive","details":[{"path":"name","message":"Invalid input: expected string, received undefined"},{"path":"species","message":"Invalid option: expected one of \"Apis cerana\"|\"Apis mellifera\""},{"path":"status","message":"Invalid option: expected one of \"strong\"|\"weak\"|\"queenless\"|\"new\""}]}
```

PUT promises the whole hive, and three fields are missing. Hivelog must not guess them.

**Why the difference matters.** A second keeper opened the app this morning, when MR-02 was still strong. Now he counts a
seventh frame, and his phone sends back the whole hive, as it remembers it:

```bash run
curl -X PUT localhost:3000/hives/2 -H "Content-Type: application/json" -d '{"name":"MR-02","species":"Apis cerana","frames":7,"status":"strong"}'
```

```text
{"id":2,"apiaryId":1,"name":"MR-02","species":"Apis cerana","frames":7,"status":"strong"}
```

200 OK, and the missing queen is no longer in the record: an old copy has overwritten the news. A PATCH with
`{"frames":7}` would have kept both changes. So an app sends **PATCH** when one thing changes, and **PUT** when it truly
means everything, such as a form that shows all the fields.

**One function for both.** `change` checks the body with the schema it is given, finds the hive, and copies the checked
fields onto it with `Object.assign`. A field that did not come is not touched. Only the schemas differ, in `schemas.js`.
`HiveUpdate`, for PUT, asks for all four fields. The one for PATCH is made from it:

```js
const HivePatch = HiveUpdate.partial().refine((changes) => Object.keys(changes).length > 0, {
  message: "send at least one of name, species, frames and status",
});
```

- `.partial()` gives you the same schema with every field optional.
- `.refine(question, { message })` adds a question of your own, and the body is refused when the answer is `false`. Here:
  is at least one field there? zod leaves out fields it does not know, so a misspelt `{"staus":"weak"}` arrives as `{}`,
  and the client hears about it instead of getting a cheerful 200 for nothing.

**The trap: defaults.** `HiveInput.partial()` looks like a shortcut, with one schema less to write. Ask Node what it
makes of a PATCH that changes only a name:

```bash run
cd /workspace/10-rest-design && node -e 'const { HiveInput } = require("./schemas"); console.log(HiveInput.partial().parse({ name: "MR-03 east" }))'
```

```text
{ name: 'MR-03 east', species: 'Apis cerana', frames: 0 }
```

One field went in and three came out. `HiveInput` fills in a species and a number of frames, which is right for a **new**
hive (chapter 8). Here, a new name for MR-03 would also turn its nine frames of Apis mellifera into an empty box of Apis
cerana. A schema for changes has no defaults.

**Sent twice.** On a hillside with one bar of signal an answer can get lost, and the phone sends the same request
again. A PUT sent twice leaves the hive as one PUT does: it is **idempotent**, and so are GET and DELETE. POST is not:
two POSTs make two hives. For PATCH, HTTP promises nothing, because a change could say "one frame more". Ours says
"seven frames", so sending it again does no harm.

**Check yourself:** a client sends `PATCH /hives/2` with `{"id":50,"status":"weak"}`. What happens? (200, and it is still
hive 2, now weak: `id` is not in the schema, so zod leaves it out. `apiaryId` is not in it either: moving a hive to
another apiary deserves a route, and a check, of its own.)
:::

:::step{type=concept title="Pagination: a list in pages"}
This chapter's Hivelog is running in the first terminal. Ask it for the inspections in the second:

```bash run
curl localhost:3000/inspections
```

All 24 come at once, in one long line, the oldest first. That is what the phone app has to download every time.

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

Sorting in JavaScript needs a small function that compares two elements. Take three honey harvests:

```js
const harvests = [
  { id: 1, day: "2026-10-02", kg: 8 },
  { id: 2, day: "2026-10-09", kg: 5 },
  { id: 3, day: "2026-10-09", kg: 11 },
];

const heaviest = [...harvests].sort((a, b) => b.kg - a.kg); // ids 3, 1, 2
const latest = [...harvests].sort((a, b) => b.day.localeCompare(a.day) || b.kg - a.kg); // ids 3, 2, 1
```

- The function gives a number: below 0 when `a` comes first, above 0 when `b` does, 0 when they are equal. For numbers a
  subtraction does it. `b` minus `a` puts the largest first; `a` minus `b` would put the smallest first.
- Texts cannot be subtracted, so `localeCompare` compares them. Dates written as `2026-10-09` sort correctly as text,
  because the year comes first, then the month, then the day.
- When two days are equal, `localeCompare` gives 0, and `||` moves on to the second rule, here the weight.
- `sort` changes the array it is called on. `[...harvests]` makes a copy first, so the stored list keeps its order.
:::

:::step{type=predict title="Guess first"}
:::question
A route computes the start of page `p` as `p * perPage`. With 5 a page, what does `?page=2` show?
:::
- [ ] The items of page 2, because `slice` counts from 1, as pages do
- [x] The items of page 3, because positions count from 0
- [ ] An empty list, because page 2 now starts behind the last item
:::explain
It shows positions 10 to 14, one page too far. We tried it: `?page=2` gave inspections 14, 13, 12, 11 and 10 instead
of 19 to 15. And page 1 would skip the five newest inspections entirely.
:::
:::

:::step{type=task task=paginate title="Your turn: one page of inspections" file="10-rest-design/routes/inspections.js" line="9-14"}
`routes/inspections.js` is new (mounted at `/inspections` in `app.js`). Make its `GET /inspections` answer one page,
newest first.

- **The query.** `page` is a whole number from 1, and 1 when it is missing. `perPage` is a whole number from 1 to 50, and
  10 when it is missing. Write a zod schema for the two above the route. A query that breaks a rule gets 400 with
  `{"error":"invalid query","details":[...]}`, as in chapter 8; `z` and `details` are already there.
- **The order.** By date, the newest first; when two share a date, the higher id first. New inspections keep coming
  in, so sort inside the route, for every request, and leave the stored list as it is.
- **The answer.** An object with five fields: `items` (the inspections of this page), `page`, `perPage`, `total` (how
  many there are in all) and `pages` (how many pages that makes). The table above has the arithmetic.

Try the second page, a page behind the last one, and a page that is too big:

```bash run
curl "localhost:3000/inspections?page=2&perPage=5"
```

```text
{"items":[{"id":19,"hiveId":3,"date":"2026-11-23","broodFrames":1,"queenSeen":true},{"id":18,"hiveId":6,"date":"2026-11-19","broodFrames":6,"queenSeen":true},{"id":17,"hiveId":5,"date":"2026-11-19","broodFrames":4,"queenSeen":true},{"id":16,"hiveId":1,"date":"2026-11-19","broodFrames":2,"queenSeen":true},{"id":15,"hiveId":7,"date":"2026-11-16","broodFrames":1,"queenSeen":true}],"page":2,"perPage":5,"total":24,"pages":5}
```

```bash run
curl "localhost:3000/inspections?page=9&perPage=5"
```

```text
{"items":[],"page":9,"perPage":5,"total":24,"pages":5}
```

```bash run
curl "localhost:3000/inspections?perPage=500"
```

```text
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

Names should be compared in a way that ignores capital letters, so that "Wai Riverbank" and "wai riverbank" clash. The
usual way is to turn both sides into small letters first: `"TAPOLA".toLowerCase() === "Tapola".toLowerCase()` is `true`.

(Two requests that arrive at the same moment could both pass such a check. In chapter 11 the database takes over this
work for the names of hives, with a `UNIQUE` rule that no request can slip past.)
:::

:::step{type=task task=conflict_409 title="Your turn: POST /apiaries, with a 409" file="10-rest-design/routes/apiaries.js" line="19-21"}
Add `POST /apiaries` to the apiaries router, in place of the three TODO lines. `ApiaryInput` is already written at the
top of the file (name 3 to 40 characters, village 2 to 40, both trimmed).

- A body that does not fit: **400** with `{"error":"invalid apiary","details":[...]}`.
- A name that already exists, in any mix of capital letters: **409** with
  `{"error":"an apiary called <name> already exists"}`.
- Otherwise: **201**, `Location: /apiaries/<id>`, and the new apiary (the id is one more than the highest).

You have written a create route twice already, in chapter 4 and with a schema in chapter 8. The new part is the question
in the middle: is there **any** apiary with this name, capital letters aside?

Try a new one, then a clash:

```bash run
curl -i -X POST localhost:3000/apiaries -H "Content-Type: application/json" -d '{"name":"Wai Riverbank","village":"Wai"}'
```

```text
HTTP/1.1 201 Created
X-Powered-By: Express
Location: /apiaries/4
...
{"id":4,"name":"Wai Riverbank","village":"Wai"}
```

```bash run
curl -i -X POST localhost:3000/apiaries -H "Content-Type: application/json" -d '{"name":"manghar ridge","village":"Manghar"}'
```

```text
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
BO-01 has ten frames. A keeper has moved all of them to another box, and the phone sends `PATCH /hives/4` with
`{"frames":0}`. What should the answer show?
:::
- [x] 0 frames, and every other field as it was
- [ ] Still 10 frames, because 0 counts as a missing value
- [ ] 0 frames, with the status back at `new`, as for an empty box
:::explain
A PATCH asks whether a field **came**, not whether it looks empty, and `0` came. That is a well-known slip in code
written by hand: `if (frames) hive.frames = frames` throws every zero away, because `0` counts as false in an `if`.
zod and `Object.assign` look at which fields are there.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`POST /hives` arrives with `"apiaryId": 9` in its body, and there is no apiary 9. Which status fits?
:::
- [ ] 404, because apiary 9 cannot be found
- [ ] 409, because the hive clashes with the list of apiaries
- [x] 400, because the body names an apiary that is not there
:::explain
`/hives` exists, so 404 would mislead (a 404 is about the URL). Hivelog uses 400 with details for it, from chapter 8;
some APIs choose 422. 409 is for clashes with something that does exist, like a duplicate name.
:::
:::

:::step{type=deep-dive title="Go deeper: cursors, sorting, lost changes, and versions"}
**Cursor pagination.** Pages counted by number shift when new items arrive: a new inspection pushes everything down one
place, and the next page repeats an item. Big APIs often use a **cursor** instead: "give me 10 after inspection 19"
(`?after=19`). It never repeats or skips, and with an index it stays fast on huge tables (SQL from zero, chapter 3,
called it keyset paging).

**Sorting by choice.** Many lists take `?sort=name`. Accept only names from a list of your own, for example
`z.enum(["name", "frames"])`, and answer 400 to every other one. Once the records live in Postgres (chapter 11), this
list also keeps you safe: a parameter such as `$1` can stand for a value, and never for the name of a column.

**Lost changes.** PATCH keeps two changes to **different** fields. When two people change the **same** field, the
later one still wins, and nobody is told. HTTP has an answer for APIs where that hurts: the server sends a version
with every record (an `ETag`, chapter 19), the client sends it back in the header `If-Match` with its change, and the
server answers **412 Precondition Failed** when the record has changed in the meantime.

**Versions.** When an API must change in a way that breaks old phone apps, teams publish the new one beside the old,
for example under `/v2/...` (one line in `app.js` with routers), and switch the old one off once nobody uses it.

**Documentation.** Many APIs describe themselves in an **OpenAPI** file (JSON or YAML listing every path, parameter
and response), from which tools draw documentation pages and generate client code.
:::

:::step{type=recap}
You can now:

- explain REST as practised: plural nouns in paths, methods for actions, status codes for results, one error shape;
- change a record with PATCH (only what is sent) or PUT (the whole of it), each with a schema of its own, without
  defaults;
- page through a list with `page` and `perPage`: a fixed order, `slice`, and `total` and `pages` for the client;
- tell 400, 404 and 409 apart, and answer a clash with 409 Conflict;
- choose between offset and cursor pagination.

That completes Part 2. Next, Part 3 starts with chapter 11: Hivelog moves its records into Postgres.
:::
