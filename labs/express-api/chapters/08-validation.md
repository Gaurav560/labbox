:::step{type=story title="A hive with 12 frames"}
Last week someone's phone app created a hive called `" M "` with 12 frames, in apiary `"1"`. Hivelog accepted all of
it. A box has at most ten frames; a name of one letter and two spaces is a typing accident; and `"1"` with quotes is
text, not the number the rest of Hivelog expects, so this hive will never show up in any apiary's list. Nobody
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
**Validation** means checking that data has the shape you expect before you use it: the right fields, of the right
types, within the right limits. Writing these checks by hand for every field (`typeof frames === "number" &&
Number.isInteger(frames) && frames >= 0 && frames <= 10 ...`) is long, easy to get wrong, and the error messages end up
different everywhere.

A **schema** describes the shape once, and a library checks any value against it. The most used one in JavaScript is
**zod**. A hive, as a zod schema:

```js
const { z } = require("zod");

const HiveInput = z.object({
  name: z.string().trim().min(2).max(20),
  apiaryId: z.number().int().positive(),
  species: z.enum(["Apis cerana", "Apis mellifera"]).default("Apis cerana"),
  frames: z.number().int().min(0).max(10).default(0),
});
```

Read it like a sentence, left to right:

| Field | Reads as |
|---|---|
| `name` | a string; remove spaces at both ends; then at least 2 and at most 20 characters |
| `apiaryId` | a number; a whole one (`int`); above 0 |
| `species` | one of these two texts; `"Apis cerana"` when it is missing |
| `frames` | a whole number from 0 to 10; 0 when it is missing |

`schema.safeParse(value)` checks a value and never throws. It gives back an object with `success`:

- when `success` is `true`, `data` holds the **cleaned** value: trimmed, with defaults filled in, and with any field
  the schema does not know **removed**;
- when it is `false`, `error.issues` is a list of every problem, each with a `path` (which field) and a `message`.

A country grades its produce the same way: one written standard, applied to every sack. India's AGMARK mark, created
by an act of 1937, certifies that farm produce, honey among it, meets the grade written in its standard.

:::photo{src="/lesson-images/express/agmark-1941.webp" alt="A black and white emblem: the word AGMARK written across and down a map of India, with Produce of India in a rising sun, and the same words in Urdu, Hindi, Tamil and Telugu" credit="Government of India (British India)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AAgmark_logo_1941.jpg"}
The AGMARK quality mark for Indian produce, as printed in 1941.
:::

**Check yourself:** a client sends `{"name":"MR-04","apiaryId":1,"queen":"yes"}`. What does `safeParse` give back as
`data`? (`{ name: "MR-04", apiaryId: 1, species: "Apis cerana", frames: 0 }`: defaults added, the unknown `queen`
dropped.)
:::

:::step{type=try title="What zod says, field by field"}
Here is the schema above checking five bodies, printed with each problem's path and message (we ran it in the lab's
Node):

```text
{"name":"MR-04","apiaryId":1}
  => {"name":"MR-04","apiaryId":1,"species":"Apis cerana","frames":0}
{"name":" M ","apiaryId":"1","frames":12}
  => name: Too small: expected string to have >=2 characters
     apiaryId: Invalid input: expected number, received string
     frames: Too big: expected number to be <=10
{}
  => name: Invalid input: expected string, received undefined
     apiaryId: Invalid input: expected number, received undefined
{"name":"MR-04","apiaryId":1.5,"species":"Apis dorsata"}
  => apiaryId: Invalid input: expected int, received number
     species: Invalid option: expected one of "Apis cerana"|"Apis mellifera"
```

Three things to notice:

1. **Every problem at once.** The second body has three mistakes, and zod reports all three. A client fixes them in
   one go instead of one request per mistake.
2. **Trimming happens before the length check**: `" M "` becomes `"M"`, one character, too short.
3. **`"1"` is not `1`.** In a JSON body, a number written with quotes is text, and zod refuses it. (Query strings are
   different: they are always text, so the next schema converts them on purpose.)

*Apis dorsata*, the giant rock bee, is a real Indian honey bee, but it builds single huge combs on cliffs and branches
and cannot be kept in a box, so Hivelog refuses it.
:::

:::step{type=task task=validate_hive title="Your turn: a schema for a new hive" file="08-validation/schemas.js" line="6-9"}
Write the `HiveInput` schema in `schemas.js`, and use it in `POST /hives` (in `routes/hives.js`).

Step by step:

1. In `schemas.js`, delete the TODO (lines 7 and 8) and fill `z.object({ ... })` with the four fields from the table:
   `name`, `apiaryId`, `species` and `frames`.
2. In `routes/hives.js`, at the start of `router.post("/", ...)` (after its TODO, which you delete), write
   `const parsed = HiveInput.safeParse(req.body);`
3. `if (!parsed.success) { return res.status(400).json({ error: "invalid hive", details: details(parsed.error) }); }`.
   `details` (already in `schemas.js`) turns zod's issues into a short list: `[{ path: "frames", message: "..." }]`.
4. Replace the old line that took the fields from `req.body` with `const { name, apiaryId, species, frames } = parsed.data;`
   and keep the apiary check: answer 400 when no apiary has that id.
5. Try the bad body from the story:

```text
$ curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":" M ","apiaryId":"1","frames":12}'
{"error":"invalid hive","details":[{"path":"name","message":"Too small: expected string to have >=2 characters"},{"path":"apiaryId","message":"Invalid input: expected number, received string"},{"path":"frames","message":"Too big: expected number to be <=10"}]}
$ curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"  MR-04  ","apiaryId":1,"queen":"yes"}'
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new"}
```

The name arrived trimmed, the defaults were filled in, and `queen` never reached the records.

The usual slip: **checking with the schema, then using `req.body` anyway.** The check passes, but the hive is stored
with the untrimmed name and no defaults, and Check says `use the parsed data, not req.body`. After validation, forget
`req.body`: `parsed.data` is the only safe version.

Press **Check**.
:::

:::step{type=concept title="Checking a query string"}
Query values are always text (chapter 5), so a query schema must **convert** them. `z.coerce.number()` first applies
`Number(...)` to the value, then checks the result:

```js
const HiveQuery = z.object({
  status: z.enum(["strong", "weak", "queenless", "new"]).optional(),
  species: z.enum(["Apis cerana", "Apis mellifera"]).optional(),
  apiaryId: z.coerce.number().int().positive().optional(),
});
```

`.optional()` lets the field be missing: a plain `GET /hives` is still fine. We tried four queries:

```text
{"status":"weak","apiaryId":"1"} => {"status":"weak","apiaryId":1}
{"status":"Weak"}                => status: Invalid option: expected one of "strong"|"weak"|"queenless"|"new"
{"apiaryId":"abc"}               => apiaryId: Invalid input: expected number, received NaN
{"apiaryId":["2","3"]}           => apiaryId: Invalid input: expected number, received NaN
```

Compare with chapter 5: `?status=Weak` used to give an empty list, silently, and the keeper would think there were no
weak hives. Now it is a 400 that says which values are allowed. And the repeated `apiaryId` from chapter 5's quick
check, which became an array, is refused instead of matching nothing.
:::

:::step{type=predict title="Guess first"}
:::question
`GET /hives?colour=red` reaches the query schema, which has no `colour` field. What happens?
:::
- [ ] 400: unknown field
- [x] 200 with every hive: `z.object` drops fields it does not know, so the query is as good as empty
- [ ] 500
:::explain
By default zod removes unknown keys rather than refusing them. We tried it: all seven hives came back. When you want
unknown keys refused, `z.strictObject({...})` (or `.strict()`) does that.
:::
:::

:::step{type=task task=validate_query title="Your turn: a schema for the hive list" file="08-validation/routes/hives.js" line="8-12"}
Write `HiveQuery` in `schemas.js` (lines 12 to 14) and use it in `GET /hives`.

Step by step:

1. In `schemas.js`, delete the TODO and fill the object with `status`, `species` and `apiaryId` as above. `STATUSES`
   is already defined at the top of the file.
2. In `routes/hives.js`, delete the TODO (lines 8 and 9) and start the route with
   `const parsed = HiveQuery.safeParse(req.query);` and a 400 `{"error":"invalid query", details: ...}` when it fails.
3. Take the filters from `parsed.data` instead of `req.query`. `apiaryId` is a real number now, so compare
   `h.apiaryId === apiaryId` without `Number(...)`.
4. Try them:

```text
$ curl "localhost:3000/hives?status=Weak"
{"error":"invalid query","details":[{"path":"status","message":"Invalid option: expected one of \"strong\"|\"weak\"|\"queenless\"|\"new\""}]}
$ curl "localhost:3000/hives?apiaryId=abc"
{"error":"invalid query","details":[{"path":"apiaryId","message":"Invalid input: expected number, received NaN"}]}
$ curl "localhost:3000/hives?apiaryId=3&status=strong"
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
- [ ] `req.body` is deleted by zod
- [x] `parsed.data` is the cleaned value: trimmed, with defaults, and without unknown fields; `req.body` is still the raw input
- [ ] They are always identical
:::explain
Validation is only half the job; the other half is using what was validated. Otherwise an unknown `isAdmin: true`
field, say, could slip into your records.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which status fits a body that is well-formed JSON but breaks the rules (12 frames)?
:::
- [x] 400 Bad Request (some APIs use 422 Unprocessable Content), with details
- [ ] 500 Internal Server Error
- [ ] 404 Not Found
:::explain
The client sent something wrong, so it is a 4xx. 400 is the common choice; 422 is the more precise "I understood it,
but it is not acceptable", which chapter 10 uses for rules that involve other records.
:::
:::

:::step{type=deep-dive title="Go deeper: validation middleware, and where else to check"}
**A validation middleware.** The two routes repeat the same three lines. A small function can make middleware from a
schema:

```js
const validateBody = (schema) => (req, res, next) => {
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: "invalid input", details: details(parsed.error) });
  req.body = parsed.data;
  next();
};
router.post("/", validateBody(HiveInput), createHive);
```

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
