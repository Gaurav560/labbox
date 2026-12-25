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

Sorting mail worked the same way long before computers. On the Railway Post Office trains of the United States, clerks
read the address on each letter and dropped it into the right pigeonhole, one for each town on the line, while the train
moved.

:::photo{src="/lesson-images/express/mail-sorting.webp" alt="Black and white photo of postal clerks in caps standing in a narrow railway carriage, sorting letters into wooden pigeonholes that line the walls and into bags on racks" credit="Smithsonian Institution" license="No restrictions" source="https://commons.wikimedia.org/wiki/File%3ARailway_Post_Office_Clerks_at_Work_%282551070330%29.jpg"}
Railway Post Office clerks sorting mail into pigeonholes inside a moving mail car.
:::

A router does the clerk's job: read the method and the path, and send the request to the one function that handles
it. Two more lines in this file are new:

- `app.use(express.json());` (line 6) adds a step that runs **before** every route: when a request carries a JSON
  body, it reads the text and turns it into an object in `req.body`. Your second task in this chapter uses it, and
  chapter 6 explains `app.use`.
- `app.get("/hives", ...)` (lines 20 to 22) sends the whole hives array, like `/apiaries`.

Start it in the first terminal. If chapter 3's Hivelog is still running there, stop it with **Ctrl + C** first:

```bash run
cd /workspace/04-routes && npm run dev
```

Then ask for the list in the second terminal:

```bash run
curl localhost:3000/hives
```

`npm run dev` is the script from chapter 3: `node --watch server.js`, which restarts Hivelog every time you save one of
its files. So you start it once per chapter; after that you edit, save, and simply ask again. When curl ever says
`Failed to connect to localhost port 3000`, look at the first terminal: a typing mistake has stopped Hivelog, and the
error is waiting for you there.
:::

:::step{type=concept title="Route parameters: a variable part in the path"}
A path can have a **parameter**: a part that starts with `:` matches any one **segment** (a piece of the path between two
slashes), and Express puts what it matched into `req.params`:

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

Here is a whole route with a parameter, for something Hivelog does not have: the apiary of a village. This parameter is
a name, so it stays text:

```js
app.get("/villages/:name", (req, res) => {
  const apiary = apiaries.find((a) => a.village === req.params.name);
  if (!apiary) {
    return res.status(404).json({ error: "no apiary in this village" });
  }
  res.json(apiary);
});
```

- `find` gives back the first element for which the function is true, or `undefined` when none is.
- `res.status(404)` sets the status code and gives back `res`, so `.json(...)` can follow on the same line.
- `return` stops the function there, so it never sends a second response.

We ran it. `/villages/Bhilar` answered `{"id":2,"name":"Bhilar Orchard","village":"Bhilar"}`, and `/villages/Wai`, where
the cooperative keeps no bees, answered 404 with `{"error":"no apiary in this village"}`.

**Check yourself:** for the route `/apiaries/:id/hives` and the request `GET /apiaries/2/hives`, what is
`req.params.id`? (The text `"2"`.)
:::

:::step{type=predict title="Guess first"}
:::question
A route finds the hive with `hives.find((h) => h.id === req.params.id)`, and answers 404 when it finds none. What does
`GET /hives/3` answer?
:::
- [ ] Hive 3, because Express turns the ids in a path into numbers
- [x] A 404, because `req.params.id` is the text `"3"`, which never equals the number 3
- [ ] A 500, because JavaScript cannot compare a text with a number
:::explain
`===` compares the value and the type. The text "3" and the number 3 are different values. This is the most common
bug in a first Express route, and it hides well, because the code looks right.
:::
:::

:::step{type=task task=get_order title="Your turn: GET /hives/:id" file="04-routes/app.js" line="24-25"}
Give every hive its own address. Add a route for `GET /hives/:id`, in place of the two TODO lines:

- `GET /hives/3` answers hive 3 as JSON, with the status 200;
- an id that no hive has, such as `/hives/99` or `/hives/abc`, answers **404** with `{"error":"hive not found"}`.

The `/villages/:name` example in the step before the quiz has the same shape. One thing is different, and it is the whole
point of this task: a hive's `id` is a number, and the parameter arrives as text.

Save the file, and try both answers in the second terminal:

```bash run
curl localhost:3000/hives/3
```

```text
{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}
```

```bash run
curl -i localhost:3000/hives/99
```

```text
HTTP/1.1 404 Not Found
...
{"error":"hive not found"}
```

The usual slips:

- **Comparing with `req.params.id` directly.** Every hive "is not found", and Check says `req.params.id is the text "3"`.
- **Forgetting `return`** before the 404. We tried it: the client still got its 404, and the terminal stayed silent. The
  function carried on to `res.json(hive)`, but `hive` is `undefined` there, so nothing was left to send. That was luck. As
  soon as the second answer holds something, for example `res.json({ ...hive })`, the terminal shows
  `Error [ERR_HTTP_HEADERS_SENT]: Cannot set headers after they are sent to the client`. Remember this one. Nearly
  always it means that one request got two answers. And in a bigger route, the code after the 404 (an update, a log line) would still
  run. One request, one response: `return` it.

Press **Check**.
:::

:::step{type=concept title="POST: creating something new"}
GET only reads. To **create** something, the client sends a `POST` with the new record in the request's **body**, as
JSON, and says so with the header `Content-Type: application/json`. With curl:

```bash
curl -i -X POST localhost:3000/notes -H "Content-Type: application/json" -d '{"text":"Hornet nest near BO-02"}'
```

`-X POST` sets the method, `-H` adds a header, and `-d` (data) is the body. On the server, `express.json()` has
already turned that text into an object, so the route reads `req.body.text`. (Hivelog has no `/notes`: this step shows a
create route for keepers' notes, and then you write the one for hives.)

A good create route does four things, in this order:

1. **Check the body.** Is everything there that you need, and does it make sense? If not, answer **400 Bad Request** and
   say why. Never trust what a client sends.
2. **Make the new record**, filling in what the client did not send (defaults) and what only the server decides (the
   id, the status).
3. **Store it.** Here that means adding it to an array. The data lives in memory, so it disappears when Hivelog restarts;
   chapter 11 moves it into Postgres.
4. **Answer 201 Created**, not 200, with a `Location` header holding the new record's address, and the record itself in
   the body, so the client learns its new id without a second request.

The create route for notes does all four:

```js
const notes = [{ id: 1, text: "Queen seen in MR-01" }];

app.post("/notes", (req, res) => {
  const { text, urgent = false } = req.body ?? {};
  if (!text) {
    return res.status(400).json({ error: "text is required" });
  }
  const note = { id: Math.max(...notes.map((n) => n.id)) + 1, text, urgent };
  notes.push(note);
  res.status(201).location(`/notes/${note.id}`).json(note);
});
```

- `{ text, urgent = false }` takes two fields out of the body, and `urgent` becomes `false` when the client left it out.
- **The new id** is one more than the highest: `notes.map((n) => n.id)` makes a list of the ids, the three dots hand them
  to `Math.max` one by one, and it gives back the largest.
- `res.location(address)` sets the `Location` header. It gives back `res`, like `status`, so the calls can follow each
  other.
- **`req.body ?? {}`** is for a request without a JSON body (no body at all, or a form instead of JSON). In Express 5
  `express.json()` then leaves `req.body` as `undefined`, and taking fields out of `undefined` crashes. The `??` operator
  gives its right side when the left is `undefined` or `null`.

The curl command above answered:

```text
HTTP/1.1 201 Created
X-Powered-By: Express
Location: /notes/2
...
{"id":2,"text":"Hornet nest near BO-02","urgent":false}
```
:::

:::step{type=task task=create_order title="Your turn: POST /hives" file="04-routes/app.js" line="27-30"}
Let keepers add a hive, with a route for `POST /hives` in place of the four TODO lines.

- Required in the body: `name`, and `apiaryId`, which must be the id of a real apiary. Otherwise answer **400** with
  `{"error":"..."}` saying what is wrong, in your own words.
- Defaults: `species` is `"Apis cerana"` and `frames` is `0` when the client leaves them out; `status` is always
  `"new"`; the `id` is one more than the highest id so far.
- Answer **201**, with the header `Location: /hives/<new id>` and the new hive as JSON.

The notes route in the step before shows the order of the work. Two things are new here. There are two rules to check, and
one of them asks whether **any** apiary has this id: `array.some(function)` is true when the function is true for at least
one element. And some fields come from the client, some from your defaults, and some (`id`, `status`) only from Hivelog.

Try a good hive, then ask for it, then try an apiary that does not exist:

```bash run
curl -i -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1}'
```

```text
HTTP/1.1 201 Created
X-Powered-By: Express
Location: /hives/8
Content-Type: application/json; charset=utf-8
...
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new"}
```

```bash run
curl localhost:3000/hives/8
```

```text
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new"}
```

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"X","apiaryId":9}'
```

```text
{"error":"name and the id of a real apiary are required"}
```

Every time you save `app.js`, Hivelog restarts and forgets hive 8: memory is wiped on every restart.

The usual slips:

- **`req.body` without `?? {}`.** A POST with a form body instead of JSON crashes the route, and the server's terminal
  shows `TypeError: Cannot destructure property 'name' of 'req.body' as it is undefined.` with a **500** to the
  client. Check sends exactly such a request.
- **The length of the list as the new id.** `hives.length + 1` is 8 today. Once a hive in the middle has been removed, it
  gives an id that another hive already has.
- **Spreading the body last**, as in `{ id, status: "new", ...req.body }`. A client may send a `status` or an `id` of its
  own, and in an object the last value wins. Take the four fields out of the body by name, as the notes route does. Check
  sends a body with an `id` and a `status` in it.
- **Forgetting the `Content-Type` header in curl.** `express.json()` then ignores the body, so even a good hive gets
  400. The header is what tells the server how to read the body.
- **200 instead of 201.** It works, but it hides what happened; Check asks for 201.

Press **Check**.
:::

:::step{type=try title="When the JSON itself is broken"}
What if the body is not valid JSON at all? Send one with the quotes missing:

```bash run
curl -i -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{name:MR}'
```

```text
HTTP/1.1 400 Bad Request
...
<pre>SyntaxError: Expected property name or &#39;}&#39; in JSON at position 1 (line 1 column 2)<br> &nbsp; &nbsp;at JSON.parse ...
```

`express.json()` could not read the text, so Express answered **400** by itself, before your route ran, and the server's
terminal printed the error with its whole stack (the list of functions that were running, with their files and lines):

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
- [ ] A 200 is only allowed as the answer to a GET, never to a POST
- [ ] The header makes the browser open the page of the new hive
- [x] It tells the client that a hive was made, and at which address
:::explain
A 200 would be allowed, and it would say less. Precise codes let the client's program react correctly without reading the
body, and `Location` saves it a second request to find the new hive. (A browser goes to that address by itself only when
the code starts with 3.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two routes are added in this order: `app.get("/hives/:id", A)` and then `app.get("/hives/new", B)`. Which function
answers `GET /hives/new`?
:::
- [x] A, with `req.params.id` equal to `"new"`, because A was added first
- [ ] B, because a fixed path wins against a parameter
- [ ] First A and then B, for one and the same request
:::explain
Express takes the first route that matches, in the order they were added, and `:id` matches any one segment,
including `new`. A has answered, so B never runs. Put fixed paths before parameter paths.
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
