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
Opening this chapter made a database called `hivelog`, with five tables and the same records as before. Look at it with
`psql`, which already knows where to connect:

```bash run
psql -c '\dt'
```

```text
             List of tables
 Schema |    Name     | Type  |  Owner
--------+-------------+-------+----------
 public | apiaries    | table | postgres
 public | harvests    | table | postgres
 public | hives       | table | postgres
 public | inspections | table | postgres
 public | keepers     | table | postgres
(5 rows)
```

```bash run
psql -c 'SELECT * FROM hives LIMIT 2'
```

```text
 id | apiary_id | name  |   species   | frames | status | honey_kg
----+-----------+-------+-------------+--------+--------+----------
  1 |         1 | MR-01 | Apis cerana |      8 | strong |     0.00
  2 |         1 | MR-02 | Apis cerana |      6 | strong |     0.00
(2 rows)
```

The tables keep chapter 8's rules as **constraints**, so even a program that skips Hivelog cannot break them: `frames`
has `CHECK (frames BETWEEN 0 AND 10)`, `species` and `status` a `CHECK` with the allowed values, `apiary_id` a foreign
key to `apiaries`, and `name` is `UNIQUE`. (`psql -c '\d hives'` shows them all.) Four things are new and still wait
for their chapter: the column `honey_kg`, the honey a hive has given this season, and the table `harvests` (both
chapter 12); the table `keepers`, the people who may sign in, and the column `keeper_id` of `apiaries`, which says who
looks after an apiary (both chapter 15).

The records now stay, whatever you do to them. When you want the starting ones back, run the script that made them. Your
code stays as it is:

```bash run
bash /lab/setup/hivelog.sh
```

It prints nothing when all went well. (The **Reset lab** button does the same and also puts the chapter's code files back
to their start, so use it only when you want both.)

Database names use **snake_case** (`apiary_id`), the SQL habit; Hivelog's JSON uses **camelCase** (`apiaryId`), the
JavaScript habit. The SQL renames them on the way out: `apiary_id AS "apiaryId"` (the double quotes keep the capital I).
:::

:::step{type=concept title="pg, and a pool of connections" file="11-postgres/db.js" line="1-8"}
Start this chapter's Hivelog in the first terminal (stop chapter 10's with **Ctrl + C** first):

```bash run
cd /workspace/11-postgres && npm run dev
```

and ask for the apiaries in the second terminal. This answer comes from Postgres:

```bash run
curl localhost:3000/apiaries
```

```text
[{"id":1,"name":"Manghar Ridge","village":"Manghar"},{"id":2,"name":"Bhilar Orchard","village":"Bhilar"},{"id":3,"name":"Tapola Lakeside","village":"Tapola"}]
```

Node talks to Postgres through a package called **pg** (node-postgres), written by Brian Carlson and first published
in December 2010. In the week of 22 to 28 November 2026 it was downloaded 97,221,776 times from npm. It is installed in
this lab, and `package.json` lists it. Open `db.js`:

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
GET /hives/3 borrows a connection, sends the SQL and the value 3 separately, and returns the connection when the row
is back.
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
await pool.query("SELECT id, name FROM apiaries WHERE village = $1 AND id > $2", [village, 1]);
```

`$1` stands for the first value in the array, `$2` for the second.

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

`routes/hives.js` shows the safe way to build a query with optional filters (lines 19 to 32). For each filter that was
sent, it pushes the value into `values` and adds a condition that uses the placeholder for that position,
`` `status = $${values.length}` `` (the first `$` is a character, `${...}` is the template's slot). With
`?status=weak&apiaryId=1`, `values` becomes `["weak", 1]` and the conditions `status = $1` and `apiary_id = $2`.

PATCH has optional values too: chapter 10's rule was that a field which was not sent stays as it was. Try it on Postgres,
with a zero, because every frame of BO-02 has gone into another box:

```bash run
curl -X PATCH localhost:3000/hives/5 -H "Content-Type: application/json" -d '{"frames":0}'
```

```text
{"id":5,"apiaryId":2,"name":"BO-02","species":"Apis cerana","frames":0,"status":"queenless"}
```

One statement does it, for PUT and PATCH alike (lines 71 to 98 of `routes/hives.js`):

```js
UPDATE hives SET name = coalesce($2, name), species = coalesce($3, species),
  frames = coalesce($4, frames), status = coalesce($5, status)
WHERE id = $1
RETURNING id, apiary_id AS "apiaryId", name, species, frames, status
```

The three fields that did not come are `undefined` in JavaScript, and pg sends `undefined` as `NULL`. `coalesce(a, b)`
gives the first of its values that is not `NULL`: the new one when there is one, otherwise what the column already
has. The `0` is a value, not `NULL`, so it is written. When no row comes back, there is no hive with this id, and the
route answers 404.
:::

:::step{type=predict title="Guess first"}
:::question
The starter's search glues the name into the SQL. What does `GET /hives?name=O'Brien` (an Irish name with an apostrophe)
answer?
:::
- [ ] An empty list, because no hive has such a name
- [ ] Every hive, because the apostrophe switches the filter off
- [x] A 500, because the apostrophe ends the text early and breaks the SQL
:::explain
The apostrophe ends the SQL text early, and Postgres cannot read the rest. We tried it:
`{"error":"something went wrong on our side"}`, and the server's log said `error: syntax error at or near "Brien"`. The
same hole that breaks on an honest name lets an attacker rewrite the query.
:::
:::

:::step{type=task task=pool_query title="Your turn: GET /hives/:id from Postgres" file="11-postgres/routes/hives.js" line="43-45"}
Write `GET /hives/:id` on Postgres, in place of the three TODO lines: one hive as JSON, or **404**
`{"error":"hive not found"}`, also for an id that is not a number.

- Line 9 has the start of the query ready, in the constant `HIVE`: the columns a client may see, already renamed to
  camelCase. Add the part that picks one hive.
- The id comes from the client, so it travels as a parameter.
- `idFrom(text)`, in `schemas.js`, turns the text of the path into a whole number above 0, or into `null` when it is
  something else: a word, `-1`, or a number that is too big for Postgres's type `integer` (its largest is 2147483647, and
  a bigger one would be an error). There is no hive with the id `null`.
- `routes/apiaries.js` has the same kind of route for one apiary. Read it, then write yours.

Save, and try it:

```bash run
curl localhost:3000/hives/3
```

```text
{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}
```

```bash run
curl localhost:3000/hives/abc
```

```text
{"error":"hive not found"}
```

Now the test that Tuesday failed. Add a hive:

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1,"frames":3}'
```

```text
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":3,"status":"new"}
```

Stop Hivelog with **Ctrl + C**, start it again with `npm run dev`, and ask for hive 8. It is still there:

```bash run
curl localhost:3000/hives/8
```

```text
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":3,"status":"new"}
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
| `date` | a JavaScript `Date` at midnight, **in the server's own time zone** | JavaScript has no date-only type |

The last one is a trap. JSON always writes the time in UTC, so the day can move. This lab's machine runs on UTC, and the
date above is right. With the clock of India (`TZ=Asia/Kolkata`), the same query gave the client
`"2026-11-01T18:30:00.000Z"`: the inspection of 2 November had become one of 1 November.

Hivelog avoids all three in the SQL itself: `count(*)::int` for counts, `inspected_on::text AS date` for dates (it gives
`"2026-11-02"`, exactly as stored), and chapter 12 sends kilograms with `::float`. `::` is Postgres's cast, from SQL
from zero chapter 4.
:::

:::step{type=task task=no_injection title="Your turn: close the injection hole" file="11-postgres/routes/hives.js" line="33-37"}
`GET /hives?name=MR` finds hives whose name starts with the text. Right now it glues `name` into the SQL. First see the
hole. This request sends `' OR 1=1 --` as the name, written for a URL:

```bash run
curl "localhost:3000/hives?name=%27%20OR%201%3D1%20--"
```

You get every hive in the table, for a name that no hive has. (While the task is open, that is. Once your repair is in
place, the same request gives `[]`.)

Make the name a parameter, like the three filters above it. The search itself must not change: `?name=MR` still finds
the hives whose name **starts** with MR, in capital or small letters. In SQL that is the job of the `%` behind the name
("and then anything", from `LIKE`) and of `ILIKE`, which ignores capitals. The `%` belongs to the pattern, so it travels
together with the name, inside the value. The SQL text keeps nothing but the placeholder.

Save, and try an honest name, a name with an apostrophe, and then the attack above once more:

```bash run
curl "localhost:3000/hives?name=MR"
```

```bash run
curl "localhost:3000/hives?name=O'Brien"
```

```text
[]
```

The first gives the hives of Manghar Ridge, MR-01 to MR-04. The other two give `[]`: `' OR 1=1 --` is just a strange name
now, and it matches nothing. (One sign keeps its meaning, because the name is a part of a pattern: `?name=%25`, a percent
sign written for a URL, lists every hive. That is a very wide search, and no injection. The SQL text stays as you wrote it.)

The validation from chapter 8 helped a little here by accident: `name` may be at most 20 characters, so a longer
attack, such as one ending in `DELETE FROM inspections`, was refused with a 400 before it reached the SQL. But a length
limit is not a defence; `' OR 1=1 --` is only 11 characters. Parameters are.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Hivelog keep five connections in a pool instead of opening one for each request?
:::
- [x] Because opening one is slow, and too many of them harm the database
- [ ] Because Postgres accepts at most five connections from one program
- [ ] Because a query that goes through a pool is safe from SQL injection
:::explain
A pool is about speed and protection: open connections are used again, and the limit keeps one program from taking them
all. Safety from injection comes from parameters. The Postgres on call course measures what a connection costs.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A POST tries to insert a hive whose name already exists. Which Postgres error code does pg report, and which HTTP
status does Hivelog send?
:::
- [ ] `23503`, a foreign key violation, answered with 404
- [x] `23505`, a unique violation, answered with 409
- [ ] `22P02`, an invalid text for a type, answered with 400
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

**Why not MongoDB?** Many Node courses use it, so you will meet it. MongoDB keeps **documents**, objects much like
JSON, in collections instead of rows in tables, and a package called Mongoose gives them a fixed shape. That suits
records that stand alone. Hivelog's records hang together: a hive stands in an apiary, a harvest belongs to a hive,
and the treasurer wants sums across all of them. Foreign keys and joins are made for this. The rest of this course,
from routes to tests, would look the same with MongoDB behind it.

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
- change only the columns whose fields were sent, with one `UPDATE` and `coalesce`;
- handle what comes back: camelCase names, casts for numeric, bigint and date, and error codes like 23505.

Next, chapter 12: a data layer, and changes that must happen together, in one transaction.
:::
