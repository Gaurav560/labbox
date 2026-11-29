:::step{type=story title="Hive 3 only, please"}
The keepers' phone app is growing. Its first screen lists all seven hives, from `GET /hives`. But when a keeper taps
"MR-03" to see that one hive, the app has no address to ask. It could download every hive and search the list
itself, but that wastes data on a hillside with one bar of signal, and it gets worse with every hive the cooperative
adds.

And there is a second gap: a keeper who sets up a new box at Manghar Ridge has no way to tell Hivelog. Every hive so
far was typed into `data.js` by hand.

This chapter gives Hivelog addresses with a **variable** part, like `/hives/3`, and its first route that **creates**
something.

:::mission
Answer `GET /hives/:id` with one hive, or an honest 404, and create new hives with `POST /hives`.
:::
:::

:::step{type=concept title="How Express chooses a route" file="04-routes/app.js" line="1-22"}
Open `04-routes/app.js`. It has four GET routes now: `/`, `/health`, `/apiaries` and `/hives`.

When a request arrives, Express walks through your routes **in the order you added them** and takes the first one
whose **method** and **path** both match. If none matches, it answers its own 404, as you saw in chapter 1.

Sorting mail worked the same way long before computers. On the travelling post office trains of the United States,
clerks read the address on each letter and dropped it into the right pigeonhole, one for each town on the line, while
the train moved.

:::photo{src="/lesson-images/express/mail-sorting.webp" alt="Black and white photo of postal clerks in caps standing in a narrow railway carriage, sorting letters into wooden pigeonholes that line the walls and into bags on racks" credit="Smithsonian Institution" license="No restrictions" source="https://commons.wikimedia.org/wiki/File%3ARailway_Post_Office_Clerks_at_Work_%282551070330%29.jpg"}
Railway Post Office clerks sorting mail into pigeonholes inside a moving mail car.
:::

A router does the clerk's job: read the method and the path, and send the request to the one function that handles
it. Two more lines in this file are new:

- `app.use(express.json());` (line 6) adds a step that runs **before** every route: when a request carries a JSON
  body, it reads the text and turns it into an object in `req.body`. Chapter 5 looks at it closely, and chapter 6
  explains `app.use`.
- `app.get("/hives", ...)` (lines 20 to 22) sends the whole hives array, like `/apiaries`.

Run it and ask for the list:

```bash run
cd /workspace/04-routes && npm run dev
```

`npm run dev` is the script from chapter 3: `node --watch server.js`, which restarts Hivelog every time you save a
file. From now on you can edit and simply ask again.
:::

:::step{type=concept title="Route parameters: a variable part in the path"}
A path can have a **parameter**: a part that starts with `:` matches any one segment, and Express puts what it
matched into `req.params`:

```js
app.get("/apiaries/:id", (req, res) => {
  console.log(req.params); // for GET /apiaries/2 it prints { id: '2' }
});
```

| Route path | Request path | `req.params` |
|---|---|---|
| `/hives/:id` | `/hives/3` | `{ id: "3" }` |
| `/hives/:id` | `/hives/MR-03` | `{ id: "MR-03" }` |
| `/hives/:id` | `/hives/3/inspections` | no match: `:id` takes one segment only |
| `/apiaries/:apiaryId/hives/:hiveId` | `/apiaries/1/hives/2` | `{ apiaryId: "1", hiveId: "2" }` |

Look at the quotes: **a parameter is always text**. The URL is text, and Express does not guess that `"3"` was meant
as a number. Hivelog's ids are numbers, and in JavaScript `"3" === 3` is `false`. So the first job of a route with an
id is to turn it into a number:

```js
const id = Number(req.params.id); // "3" becomes 3; "abc" becomes NaN, which matches no hive
```

`Number("abc")` is `NaN` ("not a number"), and `NaN` is not equal to anything, not even itself, so a path like
`/hives/abc` naturally finds no hive and gets a 404.

**Check yourself:** for the route `/apiaries/:id/hives` and the request `GET /apiaries/2/hives`, what is
`req.params.id`? (The text `"2"`.)
:::

:::step{type=predict title="Guess first"}
:::question
A route finds the hive with `hives.find((h) => h.id === req.params.id)`. What does `GET /hives/3` answer?
:::
- [ ] Hive 3
- [x] No hive is found: `"3" === 3` is false, so the route answers its 404
- [ ] Express converts the id, so it works
:::explain
`===` compares the value and the type. The text "3" and the number 3 are different values. This is the most common
bug in a first Express route, and it hides well, because the code looks right.
:::
:::

:::step{type=task task=get_order title="Your turn: GET /hives/:id" file="04-routes/app.js" line="24-25"}
Give every hive its own address: `GET /hives/3` answers hive 3 as JSON, and an id that no hive has answers **404**
with `{"error":"hive not found"}`.

Step by step:

1. Delete the TODO lines for this task (24 and 25).
2. `app.get("/hives/:id", (req, res) => {`
3. `const id = Number(req.params.id);`
4. `const hive = hives.find((h) => h.id === id);` (`find` gives back the first element for which the function is
   true, or `undefined` when none is).
5. `if (!hive) { return res.status(404).json({ error: "hive not found" }); }`. `res.status(404)` sets the status code
   and gives back `res`, so `.json(...)` can follow on the same line. `return` stops the function here, so it never
   sends a second response.
6. `res.json(hive);` and `});`.
7. Try it:

```text
$ curl localhost:3000/hives/3
{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}
$ curl -i localhost:3000/hives/99
HTTP/1.1 404 Not Found
...
{"error":"hive not found"}
```

The usual slips:

- **Comparing with `req.params.id` directly.** Every hive "is not found", and Check says `req.params.id is the text "3"`.
- **Forgetting `return`** before the 404. We tried it: the client still got its 404, and the terminal stayed silent.
  The function carried on to `res.json(hive)`, which failed because the response was already sent, and Express quietly
  dropped that failure. A bug that hides is the worst kind: in a bigger route, the code after the 404 (an update, a
  log line) would still run. One request, one response: `return` it.

Press **Check**.
:::

:::step{type=concept title="POST: creating something new"}
GET only reads. To **create** a hive, the client sends `POST /hives` with the new hive in the request's **body**, as
JSON, and says so with the header `Content-Type: application/json`. With curl:

```bash
curl -i -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1}'
```

`-X POST` sets the method, `-H` adds a header, and `-d` (data) is the body. On the server, `express.json()` has
already turned that text into an object, so the route reads `req.body.name` and `req.body.apiaryId`.

A good create route does four things, in this order:

1. **Check the body.** Is there a name? Is `apiaryId` a real apiary? If not, answer **400 Bad Request** and say why.
   Never trust what a client sends.
2. **Make the new record**, filling in what the client did not send (defaults) and what only the server decides (the
   id, the status).
3. **Store it.** Here, `hives.push(hive)`. The data lives in memory, so it disappears when Hivelog restarts; chapter
   11 moves it into Postgres.
4. **Answer 201 Created**, not 200, with a `Location` header holding the new hive's address, and the hive itself in
   the body, so the client learns its new id without a second request.

One Express 5 detail: when a request has **no JSON body** (no body at all, or a form instead of JSON),
`express.json()` leaves `req.body` as `undefined`, not `{}`. Destructuring `undefined` crashes, so write
`req.body ?? {}` (the `??` operator gives the right side when the left is `undefined` or `null`).
:::

:::step{type=task task=create_order title="Your turn: POST /hives" file="04-routes/app.js" line="27-30"}
Let keepers add a hive.

- Required in the body: `name`, and `apiaryId`, which must be the id of a real apiary. Otherwise answer **400** with
  `{"error":"..."}` saying what is wrong.
- Defaults: `species` is `"Apis cerana"` and `frames` is `0` when the client leaves them out; `status` is always
  `"new"`; the `id` is one more than the highest id so far.
- Answer **201**, with the header `Location: /hives/<new id>` and the new hive as JSON.

Step by step:

1. Delete the TODO lines (27 to 30) and start `app.post("/hives", (req, res) => {`.
2. Take the fields out of the body with defaults:
   `const { name, apiaryId, species = "Apis cerana", frames = 0 } = req.body ?? {};`
3. Check: `if (!name || !apiaries.some((a) => a.id === apiaryId)) { return res.status(400).json({ error: "..." }); }`.
   `some` is true when at least one apiary has that id.
4. The new id: `Math.max(...hives.map((h) => h.id)) + 1` (`map` gives `[1, 2, ..., 7]`, `...` spreads it into
   `Math.max`, which gives 7).
5. `const hive = { id, apiaryId, name, species, frames, status: "new" };` and `hives.push(hive);`.
6. `res.status(201).location(`/hives/${hive.id}`).json(hive);` and `});`.
7. Try it, then ask for the new hive:

```text
$ curl -i -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1}'
HTTP/1.1 201 Created
X-Powered-By: Express
Location: /hives/8
Content-Type: application/json; charset=utf-8
...
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new"}
$ curl localhost:3000/hives/8
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new"}
$ curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"X","apiaryId":9}'
{"error":"name and the id of a real apiary are required"}
```

(Your 400 message can be worded your own way.) Saving a file with `npm run dev` running restarts Hivelog, which
forgets hive 8: memory is wiped on every restart.

The usual slips:

- **`req.body` without `?? {}`.** A POST with a form body instead of JSON crashes the route, and the server's terminal
  shows `TypeError: Cannot destructure property 'name' of 'req.body' as it is undefined.` with a **500** to the
  client. Check sends exactly such a request.
- **Forgetting the `Content-Type` header in curl.** `express.json()` then ignores the body, so even a good hive gets
  400. The header is what tells the server how to read the body.
- **200 instead of 201.** It works, but it hides what happened; Check asks for 201.

Press **Check**.
:::

:::step{type=try title="When the JSON itself is broken"}
What if the body is not valid JSON at all? Send one with the quotes missing:

```text
$ curl -i -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{name:MR}'
HTTP/1.1 400 Bad Request
...
<pre>SyntaxError: Expected property name or &#39;}&#39; in JSON at position 1 (line 1 column 2)<br> &nbsp; &nbsp;at JSON.parse ...
```

`express.json()` could not read the text, so it answered **400** by itself, before your route ran, and the server's
terminal printed the error with its whole stack:

```text
SyntaxError: Expected property name or '}' in JSON at position 1 (line 1 column 2)
    at JSON.parse (<anonymous>)
    at parse (/opt/labdeps/node_modules/body-parser/lib/types/json.js:93:21)
...
  statusCode: 400,
  body: '{name:MR}',
  type: 'entity.parse.failed'
}
```

The status code is right, but look at the body the client got: an HTML page with the error and a stack trace,
showing the server's folders. That is useful while you work and bad on a live server. Chapter 9 replaces it with a
short JSON error, and chapter 20 shows how production mode hides stack traces.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does a create route answer 201 with a `Location` header instead of a plain 200?
:::
- [ ] 200 is not allowed for POST
- [x] 201 says "something new was created", and `Location` says where it lives, so the client knows its address and id
- [ ] Browsers need it
:::explain
Precise status codes let client code react correctly without reading the body. The `Location` header saves a second
request to find the new hive.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two routes are added in this order: `app.get("/hives/:id", A)` and then `app.get("/hives/new", B)`. Which function
answers `GET /hives/new`?
:::
- [x] A, with `req.params.id` equal to `"new"`
- [ ] B, because it is more exact
- [ ] Both
:::explain
Express takes the first route that matches, in the order they were added, and `:id` matches any one segment,
including `new`. Put fixed paths before parameter paths.
:::
:::

:::step{type=deep-dive title="Go deeper: more about paths"}
**Optional parts and wildcards (Express 5).** `/hives{/:id}` makes the `/:id` part optional, and `/files/*path`
matches the rest of a path, giving `req.params.path` as an array of segments. Express 5 changed this syntax from
Express 4 (where you wrote `:id?` and `*`), one of the breaking changes of the major version.

**Methods in one place.** `app.route("/hives").get(listHives).post(createHive)` groups the handlers of one path.
Chapter 7 splits routes into files with `express.Router`.

**Ids that do not leak counts.** Ids like 1, 2, 3 tell anyone how many hives exist and invite guessing
(`/hives/4`, `/hives/5`). Many APIs use random ids (`crypto.randomUUID()` gives one such as
`3b241101-e2bb-4255-8caf-4136c566a962`). Hivelog keeps numbers, because Postgres hands them out safely (chapter 11),
and access control (chapter 15) decides who may see what.
:::

:::step{type=recap}
You can now:

- explain how Express picks a route: the method and the path, in the order routes were added;
- read route parameters from `req.params`, and turn text ids into numbers before comparing;
- answer 404 for a missing record with `res.status(404).json(...)`, and `return` so only one response is sent;
- create a record with POST: check the body, fill defaults, store it, answer 201 with a `Location` header.

Next, chapter 5: the request and the response in depth: query strings, headers, the body, and DELETE.
:::
