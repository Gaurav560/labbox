:::step{type=story title="A hive with 12 frames"}
Last week someone's phone app created a hive called `" M "` with 12 frames, of the species `"Apis cerna"`. Hivelog
accepted all of it. A box has at most ten frames; a name of one letter and two spaces is a typing accident; and
`"Apis cerna"` is a spelling mistake, so this hive never shows up when somebody asks for the *Apis cerana* hives. Nobody
noticed for days, and by then a report counted frames that cannot exist.

Chapter 4's `POST /hives` only checked that a name was present and the apiary was real. Everything else went
straight into the records. The rule every server lives by is simple: **never trust what a client sends**. Clients
have bugs, people type mistakes, and some requests are crafted to break you. Every value must be checked before it is
used, and a bad request must be told exactly what was wrong.

:::mission
Describe a valid hive and a valid query once, as **zod** schemas, and answer 400 with every problem listed when a
request does not fit.
:::
:::

:::step{type=concept title="Validation: checking the shape of data"}
Send that hive yourself. Start this chapter's Hivelog in the first terminal (stop chapter 7's with **Ctrl + C** first):

```bash run
cd /workspace/08-validation && npm run dev
```

and in the second terminal:

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":" M ","apiaryId":1,"species":"Apis cerna","frames":12}'
```

```text
{"id":8,"apiaryId":1,"name":" M ","species":"Apis cerna","frames":12,"status":"new"}
```

Stored, as if nothing were wrong.

**Validation** means checking that data has the shape you expect before you use it: the right fields, of the right
types, within the right limits. Writing these checks by hand for every field (`typeof frames === "number" &&
Number.isInteger(frames) && frames >= 0 && frames <= 10 ...`) is long, easy to get wrong, and the error messages end up
different everywhere.

A **schema** describes the shape once, and a library checks any value against it. A widely used one for JavaScript is
**zod**. It is a package like Express, and it is already installed in this lab. In a project of your own you would run
`npm install zod`, which adds the line you find in this chapter's `package.json`.

Imagine that keepers could write notes about their hives. A note, as a zod schema:

```js
const { z } = require("zod");

const NoteInput = z.object({
  text: z.string().trim().min(3).max(200),
  hiveId: z.number().int().positive(),
  kind: z.enum(["inspection", "feeding", "repair"]).default("inspection"),
  minutes: z.number().int().min(0).max(240).default(10),
});
```

Read it like a sentence, left to right:

| Field | Reads as |
|---|---|
| `text` | a string; remove spaces at both ends; then at least 3 and at most 200 characters |
| `hiveId` | a number; a whole one (`int`); above 0 |
| `kind` | one of these three texts; `"inspection"` when it is missing |
| `minutes` | a whole number from 0 to 240; 10 when it is missing |

`schema.safeParse(value)` checks a value and never throws. It gives back an object with `success`:

- when `success` is `true`, `data` holds the **cleaned** value: trimmed, with defaults filled in, and with any field
  the schema does not know **removed**;
- when it is `false`, `error.issues` is a list of every problem, each with a `path` (which field) and a `message`.

A country grades its produce the same way: one written standard, applied to every sack. India's AGMARK mark, created
by an act of 1937, certifies that farm produce, honey among it, meets the grade written in its standard.

:::photo{src="/lesson-images/express/agmark-1941.webp" alt="A black and white emblem: the word AGMARK written across and down a map of India, with Produce of India in a rising sun, and the same words in Urdu, Hindi, Tamil and Telugu" credit="Government of India (British India)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AAgmark_logo_1941.jpg"}
The AGMARK quality mark for Indian produce, as printed in 1941.
:::

**Check yourself:** a client sends `{"text":"Queen seen","hiveId":3,"colour":"red"}`. What does `safeParse` give back as
`data`? (`{ text: "Queen seen", hiveId: 3, kind: "inspection", minutes: 10 }`: defaults added, the unknown `colour`
dropped.)
:::

:::step{type=try title="What zod says, field by field" file="08-validation/try-zod.js" line="4-16"}
The file `try-zod.js` is for practice, and not a part of Hivelog. It checks four notes with the schema above and prints
what zod says. Run it in the second terminal:

```bash run
cd /workspace/08-validation && node try-zod.js
```

```text
{"text":"  Queen seen  ","hiveId":3,"colour":"red"}
  data: {"text":"Queen seen","hiveId":3,"kind":"inspection","minutes":10}
{"text":" ok ","hiveId":"3","minutes":300}
  text: Too small: expected string to have >=3 characters
  hiveId: Invalid input: expected number, received string
  minutes: Too big: expected number to be <=240
{}
  text: Invalid input: expected string, received undefined
  hiveId: Invalid input: expected number, received undefined
{"text":"New lid","hiveId":1.5,"kind":"painting"}
  hiveId: Invalid input: expected int, received number
  kind: Invalid option: expected one of "inspection"|"feeding"|"repair"
```

Three things to notice:

1. **Every problem at once.** The second body has three mistakes, and zod reports all three. A client fixes them in
   one go instead of one request per mistake.
2. **Trimming happens before the length check**: `" ok "` becomes `"ok"`, two characters, too short.
3. **`"3"` is not `3`.** In a JSON body, a number written with quotes is text, and zod refuses it. (Query strings are
   different: they are always text, so a query schema converts them on purpose, later in this chapter.)

Change a body in the file and run it again, until you can guess the answer before you see it.

In a route, the check comes first, and everything after it uses the checked value:

```js
router.post("/", (req, res) => {
  const parsed = NoteInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid note", details: details(parsed.error) });
  }
  const { text, hiveId, kind, minutes } = parsed.data; // clean: trimmed, defaults filled in, nothing unknown
  // ... store the note, answer 201
});
```

`details` is a small helper that Hivelog's `schemas.js` already has (lines 17 to 19). It turns zod's error into the short
list a client can read: `[{ path: "minutes", message: "Too big: ..." }]`.
:::

:::step{type=task task=validate_hive title="Your turn: a schema for a new hive" file="08-validation/schemas.js" line="6-9"}
Write the `HiveInput` schema in `schemas.js`, and use it in `POST /hives` (in `routes/hives.js`). These are the
cooperative's rules for a new hive:

| Field | Rule |
|---|---|
| `name` | text, without spaces at the ends, 2 to 20 characters |
| `apiaryId` | a whole number above 0 |
| `species` | `"Apis cerana"` or `"Apis mellifera"`; `"Apis cerana"` when it is missing |
| `frames` | a whole number from 0 to 10; 0 when it is missing |

*Apis dorsata*, the giant rock bee, is a real Indian honey bee too, but it builds single huge combs on cliffs and branches
and cannot be kept in a box. That is why the list has two names.

Then change the route (the TODO is above it):

- a body that breaks a rule gets **400** with `{"error":"invalid hive","details":[...]}`;
- the new hive is built from the **checked** value only. The old line with the defaults has no work left;
- an apiary that does not exist still gets a 400. The schema cannot know which apiaries there are, so that check stays in
  the route.

Try a body with three mistakes, then a good one with extra spaces and an unknown field:

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":" M ","apiaryId":"1","frames":12}'
```

```text
{"error":"invalid hive","details":[{"path":"name","message":"Too small: expected string to have >=2 characters"},{"path":"apiaryId","message":"Invalid input: expected number, received string"},{"path":"frames","message":"Too big: expected number to be <=10"}]}
```

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"  MR-04  ","apiaryId":1,"queen":"yes"}'
```

```text
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new"}
```

The name arrived trimmed, the defaults were filled in, and `queen` never reached the records.

The usual slip: **checking with the schema, then using `req.body` anyway.** The check passes, but the hive is stored
with the untrimmed name and no defaults, and Check says `use the parsed data, not req.body`. After validation, forget
`req.body`: `parsed.data` is the only safe version.

Press **Check**.
:::

:::step{type=concept title="Checking a query string"}
A query deserves the same care. Since chapter 5, `?status=Weak` gives an empty list, silently, and the keeper thinks there
are no weak hives. A 400 that says which values are allowed is far more helpful.

Query values are always text (chapter 5), so a query schema must **convert** them. `z.coerce.number()` first applies
`Number(...)` to the value, then checks the result. For the notes, the query of a list could be:

```js
const NoteQuery = z.object({
  kind: z.enum(["inspection", "feeding", "repair"]).optional(),
  hiveId: z.coerce.number().int().positive().optional(),
});
```

`.optional()` lets the field be missing: asking for the whole list is still fine. We tried five queries:

```text
{} => {}
{"kind":"repair","hiveId":"3"} => {"kind":"repair","hiveId":3}
{"kind":"Repair"} => kind: Invalid option: expected one of "inspection"|"feeding"|"repair"
{"hiveId":"abc"} => hiveId: Invalid input: expected number, received NaN
{"hiveId":["2","3"]} => hiveId: Invalid input: expected number, received NaN
```

In the second line the text `"3"` came out as the number 3. And the last one is the repeated key of chapter 5's quick
check: it became an array, and now it is refused instead of matching nothing.
:::

:::step{type=predict title="Guess first"}
:::question
`GET /hives?colour=red` reaches the query schema, which has no `colour` field. What happens?
:::
- [ ] A 400, because the schema does not know the field
- [ ] A 500, because the route finds no `colour` in the data
- [x] A 200 with every hive, because zod drops a key that it does not know
:::explain
By default zod removes keys it does not know rather than refusing them, so the query is as good as empty. We tried it: all
seven hives came back. When you want unknown keys refused, `z.strictObject({...})` does that.
:::
:::

:::step{type=task task=validate_query title="Your turn: a schema for the hive list" file="08-validation/routes/hives.js" line="8-12"}
Write `HiveQuery` in `schemas.js` (lines 11 to 14) and use it in `GET /hives` (the TODO is above the route).

The rules: `status` is one of `STATUSES`, the list at the top of `schemas.js`; `species` is one of the two species; and
`apiaryId` is a whole number above 0, converted from text. All three may be missing.

- A query that breaks a rule gets **400** with `{"error":"invalid query","details":[...]}`.
- Otherwise the route filters as before, with the checked values. One comparison gets simpler on the way, because
  `apiaryId` is a real number now.

Try two wrong queries and a good one:

```bash run
curl "localhost:3000/hives?status=Weak"
```

```text
{"error":"invalid query","details":[{"path":"status","message":"Invalid option: expected one of \"strong\"|\"weak\"|\"queenless\"|\"new\""}]}
```

```bash run
curl "localhost:3000/hives?apiaryId=abc"
```

```text
{"error":"invalid query","details":[{"path":"apiaryId","message":"Invalid input: expected number, received NaN"}]}
```

```bash run
curl "localhost:3000/hives?apiaryId=3&status=strong"
```

```text
[{"id":6,"apiaryId":3,"name":"TL-01","species":"Apis cerana","frames":7,"status":"strong"}]
```

The usual slip: **`z.number()` instead of `z.coerce.number()`** for `apiaryId`. Every apiary filter is then refused
with `expected number, received string`, because query values are always text.

Press **Check**.
:::

:::step{type=history title="Types that stop at the edge"}
:::before{title="Checks by hand, everywhere"}
JavaScript itself checks no types: a function written for numbers accepts text happily. **TypeScript** (Microsoft,
2012) added types that are checked while you write code, but they vanish when it runs, so they cannot check data
arriving from the network. Server code kept writing `if (typeof x !== "number")` by hand.
:::

Libraries such as Joi (2012, from the Hapi framework) and Ajv (for **JSON Schema**, a standard way to describe JSON
shapes) brought schemas to Node. **Colin McDonnell** released **zod** in March 2020 with one idea at its centre: write
the schema once, and get both the check at run time and the TypeScript type from it, so the two can never disagree.

:::solved
**One description, everywhere.** The same schema checks the request, fills defaults, produces clear messages and (with
TypeScript) types the rest of the code.
:::

:::timeline
- **2020** zod 1.0 (7 March), by Colin McDonnell.
- **2021** zod 3 (May), which made it widely used.
- **2025** zod 4 (9 July): faster, smaller, and new message wording.
- **2026** zod 4.6.7 (12 October), the version in this lab.
:::

In the week of 22 to 28 November 2026, zod was downloaded 434,902,994 times from npm, more than twice as often as
Express itself.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why should a create route use `parsed.data` rather than `req.body` after a successful `safeParse`?
:::
- [ ] Because zod empties `req.body` once it has checked it
- [ ] Because reading `req.body` a second time slows the route down
- [x] Because only `parsed.data` is trimmed and has the defaults
:::explain
`req.body` is still what the client sent, with its spaces, its gaps and its unknown fields. Validation is only half the
job; the other half is using what was validated. Otherwise an unknown `isAdmin: true` field, say, could slip into your
records.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which status fits a body that is well-formed JSON but breaks the rules (12 frames)?
:::
- [x] 400 Bad Request
- [ ] 500 Internal Server Error
- [ ] 404 Not Found
:::explain
The client sent something wrong, so it is a 4xx, and the details say what. 400 is the common choice. Some APIs answer 422
Unprocessable Content here, the more precise "I understood it, but it is not acceptable".
:::
:::

:::step{type=deep-dive title="Go deeper: validation middleware, and where else to check"}
**A validation middleware.** Every route that takes a body repeats the same lines. A small function can make middleware
from a schema:

```js
const validateBody = (schema) => (req, res, next) => {
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: "invalid input", details: details(parsed.error) });
  req.body = parsed.data;
  next();
};
router.post("/", validateBody(HiveInput), createHive);
```

(For a query this needs another home, such as `res.locals.query = parsed.data`: Express 5 does not let you replace
`req.query`.)

**Validate at every edge.** Anything coming from outside your code is input: request bodies, queries, headers, route
parameters, environment variables (chapter 18), and answers from other services. Inside, trust the cleaned values.

**The database is the last line.** Even with zod, the database keeps its own rules (`NOT NULL`, `CHECK`, foreign
keys, SQL from zero chapter 9), because other programs write to it too. Chapter 11 moves Hivelog there.

**Errors for people.** zod's messages are written for developers. A phone app usually maps each `path` to its own
form field and shows a friendlier sentence next to it.
:::

:::step{type=recap}
You can now:

- explain why a server never trusts input, and what a schema is;
- describe a body with zod (`z.object`, `string`, `number().int()`, `enum`, `min`, `max`, `trim`, `default`);
- check a value with `safeParse`, answer 400 with every issue, and use only `parsed.data` afterwards;
- check query strings with `z.coerce` and `optional`, and know that unknown keys are dropped.

Next, chapter 9: errors, so that whatever goes wrong, Hivelog answers with one clear JSON shape.
:::
