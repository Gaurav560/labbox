:::step{type=story title="Everything vanished on Tuesday"}
Welcome to Part 3. On Tuesday the cooperative's laptop restarted for an update while Hivelog was running. Every hive a
keeper had added that week, every inspection typed in that morning, was gone: Hivelog kept its records in JavaScript
arrays, and arrays live in the program's memory. When the program stops, memory is wiped.

Real records must outlive the program. They must survive restarts, be shared by two copies of Hivelog running at
once, be queried in ways nobody planned, and refuse bad data even from other programs. That is a database's job, and
the one beside you in this lab is **Postgres 19**, the same database you met in SQL from zero.

Libraries have kept their records outside anyone's head for a long time: in drawers of cards, one per book, that
survive every librarian.

:::photo{src="/lesson-images/express/card-catalog.webp" alt="Rows of small wooden drawers of a library card catalogue, each with a brass label holder and a pull handle" credit="MarkBuckawicki" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AWooden_Card_Catalog_Furniture.jpg"}
A wooden card catalogue in a public library in Nashua, New Hampshire.
:::

:::mission
Read one hive from Postgres through a connection pool, and close a SQL injection hole in the hive search.
:::
:::

:::step{type=try title="Hivelog's database"}
Opening this chapter made a database called `hivelog`, with four tables and the same records as before (the setup
script is `/lab/setup/hivelog.sh`; **Reset lab** runs it again). Look at it with `psql`, which already knows where to
connect:

```text
$ psql -c '\dt'
             List of tables
 Schema |    Name     | Type  |  Owner
--------+-------------+-------+----------
 public | apiaries    | table | postgres
 public | harvests    | table | postgres
 public | hives       | table | postgres
 public | inspections | table | postgres
(4 rows)

$ psql -c 'SELECT * FROM hives LIMIT 2'
 id | apiary_id | name  |   species   | frames | status | honey_kg
----+-----------+-------+-------------+--------+--------+----------
  1 |         1 | MR-01 | Apis cerana |      8 | strong |     0.00
  2 |         1 | MR-02 | Apis cerana |      6 | strong |     0.00
(2 rows)
```

The tables keep chapter 8's rules as **constraints**, so even a program that skips Hivelog cannot break them: `frames`
has `CHECK (frames BETWEEN 0 AND 10)`, `species` and `status` a `CHECK` with the allowed values, `apiary_id` a foreign
key to `apiaries`, and `name` is `UNIQUE`. (`\d hives` shows them all.) Two columns are new: `honey_kg`, the honey a hive
has given this season (chapter 12), and the `harvests` table.

Database names use **snake_case** (`apiary_id`), the SQL habit; Hivelog's JSON uses **camelCase** (`apiaryId`), the
JavaScript habit. The SQL renames them on the way out: `apiary_id AS "apiaryId"` (the double quotes keep the capital I).
:::

:::step{type=concept title="pg, and a pool of connections" file="11-postgres/db.js" line="1-8"}
Node talks to Postgres through a package called **pg** (node-postgres), written by Brian Carlson and first published
in December 2010; last week it was downloaded 97,221,776 times. Open `db.js`:

```js
const { Pool } = require("pg");

const pool = new Pool({ max: 5 });

module.exports = pool;
```

A **connection** is a conversation between Node and Postgres over the network. Opening one takes time (Postgres starts
a new process for it and checks the password), so a server does not open one per request. A **pool** keeps a few
connections open and lends one to each query: `max: 5` means at most five at once. A sixth query simply waits a moment
for a free one.

Where to connect comes from the **environment variables** `PGHOST`, `PGUSER`, `PGPASSWORD` and `PGDATABASE`, which pg
reads by itself and this lab has set (`env | grep PG` shows them: `PGHOST=db`, the name of the database's container).

Every route now asks the pool:

```js
const { rows } = await pool.query("SELECT id, name, village FROM apiaries ORDER BY id");
res.json(rows);
```

`pool.query` gives back a promise of a **result**: `rows` is an array with one object per row, keys named after the
columns; `rowCount` says how many rows were returned or changed. The route is `async` and `await`s it, and if the query
fails, Express 5 sends the error to chapter 9's handler.

:::diagram{name="ex-pg-pool"}
GET /hives/3 borrows a connection, sends the SQL and the value 3 separately, and returns the connection when the row is back.
:::

Open `routes/apiaries.js` and `routes/inspections.js`: they already run on Postgres and are worth reading as examples.
Inspections page with SQL now (`LIMIT $1 OFFSET $2`), which is how chapter 10's arithmetic is done on a real table.

**Check yourself:** why not `new Pool()` inside each route? (Every request would open new connections and never close
them; the pool must be one shared object, made once, in its own module.)
:::

:::step{type=concept title="Values travel separately: parameters"}
A query almost always needs values from the request: an id, a name. Never glue them into the SQL text. Write a
**placeholder** for each one, `$1`, `$2`, and so on, and pass the values in an array:

```js
await pool.query(`${HIVE} WHERE id = $1`, [id]);
```

pg sends the SQL text to Postgres first, and the values **separately**. Postgres works out what the query means
before it has seen any value, so a value can only ever be a value: it cannot end a quote, add a condition or start a
second command.

Gluing builds a different query for every request, and the client controls part of it:

```js
`... WHERE name ILIKE '${name}%'`   // never do this
```

With `name` set to `' OR 1=1 --`, the text becomes `WHERE name ILIKE '' OR 1=1 --%'`: the quote ends the text early,
`OR 1=1` is true for every row, and `--` turns the rest into a comment. This is **SQL injection**, one of the most
common and damaging security holes in the world, and the cure is always the same: parameters.

`routes/hives.js` shows the safe way to build a query with optional filters (lines 19 to 32): for each filter that was
sent, push its value into `values` and add a condition that uses the placeholder for that position,
`` `status = $${values.length}` `` (the first `$` is a character, `${...}` is the template's slot).
:::

:::step{type=predict title="Guess first"}
:::question
The starter's search glues the name into the SQL. What does `GET /hives?name=O'Brien` (an Irish name with an apostrophe)
answer?
:::
- [ ] An empty list: no hive is called that
- [x] 500: the apostrophe ends the SQL text early, and Postgres reports a syntax error
- [ ] Every hive
:::explain
We tried it: `{"error":"something went wrong on our side"}`, and the server's log said
`error: syntax error at or near "Brien"`. The same hole that breaks on an honest name lets an attacker rewrite the query.
:::
:::

:::step{type=task task=pool_query title="Your turn: GET /hives/:id from Postgres" file="11-postgres/routes/hives.js" line="43-45"}
Write `GET /hives/:id` on Postgres: one hive as JSON, or **404** `{"error":"hive not found"}`.

Step by step:

1. Delete the TODO (lines 43 to 45) and start `router.get("/:id", async (req, res) => {`. `async`, because it waits for
   the database.
2. `const id = idFrom(req.params.id);` (`idFrom`, in `schemas.js`, gives a whole number above 0, or `null`), and
   `if (!id) { return res.status(404).json({ error: "hive not found" }); }`.
3. `const { rows } = await pool.query(`${HIVE} WHERE id = $1`, [id]);` (`HIVE`, line 9, is the column list with the
   camelCase names).
4. `if (rows.length === 0)`, the same 404; otherwise `res.json(rows[0]);`.
5. Start Hivelog (`npm run dev` in `11-postgres`) and try it. Add a hive, restart, and ask again: this time it is still
   there.

```text
$ curl localhost:3000/hives/3
{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}
$ curl localhost:3000/hives/abc
{"error":"hive not found"}
```

The usual slip: **`Number(req.params.id)` straight into the query.** For `/hives/abc` it is `NaN`, which pg sends as
the text `"NaN"`, and Postgres refuses it: `invalid input syntax for type integer: "NaN"` (code `22P02`), a 500. Check
says `GET /hives/abc crashed with 500`. Check the id before the database sees it.

Press **Check**. It runs your route against a database of its own, `hivelog_check`, so your records are never touched.
:::

:::step{type=concept title="What comes back from Postgres"}
pg turns each Postgres type into a JavaScript value, and three conversions surprise everyone once. We asked for a
numeric, a date and a count:

```text
{ honey_kg: '0.00', d: 2026-11-02T00:00:00.000Z, c: '1' }
```

| Postgres type | Arrives as | Why |
|---|---|---|
| `numeric` (`honey_kg`) | the text `'0.00'` | exact decimals can be longer than a JavaScript number can hold exactly |
| `bigint` (a `count(*)`) | the text `'1'` | a bigint can exceed JavaScript's largest exact whole number |
| `date` | a JavaScript `Date` at midnight **UTC** | JavaScript has no date-only type; in another time zone the day can shift |

Hivelog avoids them in the SQL itself: `count(*)::int` for counts, `inspected_on::text AS date` for dates (it gives
`"2026-11-02"`, exactly as stored), and chapter 12 sends kilograms with `::float`. `::` is Postgres's cast, from SQL
from zero chapter 4.
:::

:::step{type=task task=no_injection title="Your turn: close the injection hole" file="11-postgres/routes/hives.js" line="33-37"}
`GET /hives?name=MR` finds hives whose name starts with the text. Right now it glues `name` into the SQL. Make it a
parameter, like the three filters above it.

Step by step:

1. Delete the TODO lines.
2. Inside `if (name) {`: `values.push(`${name}%`);` (the `%` is SQL's "anything after", from `LIKE`), then
   `where.push(`name ILIKE $${values.length}`);`. `ILIKE` ignores capital letters, so `?name=mr` works too.
3. Try the honest names and the attack:

```text
$ curl "localhost:3000/hives?name=MR"
[{"id":1,...,"name":"MR-01",...},{"id":2,...,"name":"MR-02",...},{"id":3,...,"name":"MR-03",...}]
$ curl "localhost:3000/hives?name=O'Brien"
[]
$ curl "localhost:3000/hives?name=%27%20OR%201%3D1%20--"
[]
```

(`%27%20OR%201%3D1%20--` is `' OR 1=1 --` written for a URL.) Before your change, that last request returned all seven
hives. Now it is just a strange name that matches nothing.

The validation from chapter 8 helped a little here by accident: `name` may be at most 20 characters, so a longer
attack, such as one ending in `DELETE FROM inspections`, was refused with a 400 before it reached the SQL. But a length
limit is not a defence; `' OR 1=1 --` is only 11 characters. Parameters are.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Hivelog keep five connections in a pool instead of opening one for each request?
:::
- [ ] Postgres allows only five
- [x] Opening a connection is slow; reusing open ones makes each query faster, and the limit protects the database from too many at once
- [ ] Pools make queries safe from injection
:::explain
A pool is about speed and protection. Safety from injection comes from parameters. The Postgres on call course
measures what a connection costs.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A POST tries to insert a hive whose name already exists. Which Postgres error code does pg report, and which HTTP
status does Hivelog send?
:::
- [x] `23505` (unique violation), answered with 409 Conflict
- [ ] `23503` (foreign key violation), answered with 404
- [ ] Nothing: Postgres allows duplicates
:::explain
`routes/hives.js` catches `err.code === "23505"` and answers 409, and `23503` (a missing apiary) with 400. Let the
database's own rules catch clashes: they hold even when two requests arrive at the same moment.
:::
:::

:::step{type=deep-dive title="Go deeper: ORMs, query builders and pool sizes"}
**Beyond plain SQL.** Some teams write SQL by hand, as Hivelog does; others use a **query builder** (Knex, Kysely),
which builds parameterised SQL from method calls, or an **ORM** (Prisma, Sequelize, TypeORM, Drizzle), which maps
tables to objects. All of them use parameters underneath. Plain SQL keeps you close to what Postgres really does, which
pays off when a query is slow.

**How big a pool?** Each Postgres connection is a process with its own memory, and Postgres allows 100 by default.
Ten copies of Hivelog with pools of 20 would ask for 200. Teams keep pools small, and with many app copies they put a
pooler such as PgBouncer in front of Postgres.

**Errors with codes.** Every Postgres error has a five-character **SQLSTATE** code: `23505` unique violation, `23503`
foreign key violation, `23514` check violation, `22P02` invalid text for a type. Routes react to the codes, never to
the wording of messages, which can change between versions.
:::

:::step{type=recap}
You can now:

- explain why records belong in a database, and read Hivelog's tables and their constraints;
- query Postgres from Node with a shared `pg` pool, configured by environment variables;
- pass every value as a parameter (`$1`, `$2`), build optional filters safely, and explain SQL injection;
- handle what comes back: camelCase names, casts for numeric, bigint and date, and error codes like 23505.

Next, chapter 12: a data layer, and changes that must happen together, in one transaction.
:::
