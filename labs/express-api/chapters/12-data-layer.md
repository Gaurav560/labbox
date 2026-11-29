:::step{type=story title="Thirteen kilograms, or six and a half?"}
The harvest season has started. When a keeper takes honey from a hive, the phone app sends `POST /harvests`, and
Hivelog does two things: it records the harvest in the `harvests` table, and it adds the kilograms to the hive's season
total in `hives.honey_kg`, so the hive's page can show it without adding up every harvest each time.

On Friday a keeper mistyped a date as 30 February. Hivelog answered "something went wrong", and the keeper tried again
with the right date. Here is what the database said afterwards about hive BO-01:

```text
 id | name  | honey_kg
----+-------+----------
  4 | BO-01 |    13.00

 id | hive_id | harvested_on |  kg
----+---------+--------------+------
  1 |       4 | 2026-11-28   | 6.50
```

Thirteen kilograms in the total, six and a half in the harvests. The failed request had already added the honey to
the hive when the harvest insert failed. Now the cooperative's numbers disagree with themselves, and nobody can tell
which one is right.

This chapter fixes that with a **transaction**, and first tidies `routes/hives.js` so that SQL lives in one place.

:::mission
Move the hive SQL into a data layer, `repos/hives.js`, and record a harvest so that both of its changes happen
together or not at all.
:::
:::

:::step{type=concept title="A data layer: SQL in one place" file="12-data-layer/repos/hives.js" line="1-19"}
After chapter 11, `routes/hives.js` does two jobs: it speaks HTTP (checking input, choosing status codes) and it
speaks SQL (building queries, renaming columns). Mixing them makes each harder to read, and the same SQL gets copied
when another route needs a hive.

A **data layer** (also called a **repository**) is a module whose functions are the only code that talks to the
database about one thing. Open `repos/hives.js`; one function is already there as an example:

```js
const COLUMNS = `id, apiary_id AS "apiaryId", name, species, frames, status, honey_kg::float AS "honeyKg"`;

async function findById(id) {
  const { rows } = await pool.query(`SELECT ${COLUMNS} FROM hives WHERE id = $1`, [id]);
  return rows[0] ?? null;
}
```

It takes plain values and gives back plain objects, or `null`. It knows nothing about `req`, `res` or status codes, so
a route, a test or a nightly report can all call it. The route becomes short and only about HTTP:

```js
router.get("/:id", async (req, res) => {
  const id = idFrom(req.params.id);
  const hive = id ? await hives.findById(id) : null;
  if (!hive) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.json(hive);
});
```

`honey_kg::float` casts the numeric column so that `honeyKg` arrives as the number `6.5`, not the text `"6.50"`
(chapter 11's table).

**Check yourself:** where should the check "a hive's frames are between 0 and 10" live: the route, the data layer or
the database? (In the schema at the edge, zod in the route, and as a `CHECK` in the database; the data layer just runs
SQL.)
:::

:::step{type=task task=repository title="Your turn: repos/hives.js" file="12-data-layer/repos/hives.js" line="13-19"}
Move the rest of the hive SQL into `repos/hives.js` as three more functions, and make `routes/hives.js` call them.

| Function | Gives back |
|---|---|
| `list({ status, species, apiaryId, name })` | the hives matching the filters (each optional), ordered by id |
| `create({ apiaryId, name, species, frames })` | the new hive, from `RETURNING ${COLUMNS}` |
| `remove(id)` | `true` when a hive was deleted, `false` when there was none (`rowCount`) |

Step by step:

1. Cut the WHERE-building code of `GET /hives` from `routes/hives.js` into `async function list({ status, species, apiaryId, name } = {}) { ... }`.
   The `= {}` lets `list()` be called with no filters at all. Return `rows` instead of answering.
2. Cut the INSERT into `create`, and the DELETE into `remove` (`return result.rowCount > 0;`).
3. Export all four: `module.exports = { list, findById, create, remove };`.
4. In `routes/hives.js`, `const hives = require("../repos/hives");` and replace each `pool.query` with a call:
   `res.json(await hives.list(parsed.data));`, `const hive = await hives.create(parsed.data);`, and so on. Keep the
   `try/catch` for the error codes 23503 and 23505 in the route: choosing a status code is HTTP's job.
5. Remove `const pool = require("../db");` from the route file, which no longer needs it. Everything should answer
   exactly as before.

Check calls your four functions directly, on its own database, and then makes sure `routes/hives.js` has no
`pool.query` left.

The usual slip: **forgetting to export** a function. The route then calls `undefined`, and Node stops the request with
`TypeError: hives.list is not a function` (a 500 through chapter 9's handler). Check lists what your module exports.

Press **Check**.
:::

:::step{type=concept title="Transactions: all or nothing"}
A **transaction** groups statements so that they happen **together or not at all** (SQL from zero, chapter 11, met
them in psql). You start one with `BEGIN`, end it with `COMMIT` to keep every change, or with `ROLLBACK` to throw every
change away. If anything fails in between, `ROLLBACK` puts the database back exactly as it was before `BEGIN`.

Bookkeepers have kept two linked records balanced for five hundred years. Luca Pacioli, the friar in this painting,
described double-entry bookkeeping in print in 1494: every movement is written twice, and the two sides must always
agree. Hivelog's harvests and honey totals are two such sides.

:::photo{src="/lesson-images/express/luca-pacioli.webp" alt="A Renaissance painting of a friar in grey robes at a table with a book and geometry instruments, a young man standing beside him" credit="Jacopo de' Barbari" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Jacopo_de'_Barbari_(attributed_to)_Portrait_of_Luca_Pacioli_(1445_1517)_with_a_student_(Guidobaldo_da_Montefeltro)_(2).jpg"}
Luca Pacioli, painted around 1495.
:::

In Node there is a catch. A transaction belongs to **one connection**: Postgres remembers `BEGIN` for the connection
that sent it. `pool.query` borrows **any** free connection for each statement, so three `pool.query` calls may run on
three different connections, and the `BEGIN` on the first protects nothing on the other two.

So a transaction borrows one connection from the pool and keeps it until the end:

```js
const client = await pool.connect();   // borrow one connection
try {
  await client.query("BEGIN");
  // ... every statement on client ...
  await client.query("COMMIT");
} catch (err) {
  await client.query("ROLLBACK");      // undo everything since BEGIN
  throw err;                           // or answer a 4xx, after rolling back
} finally {
  client.release();                    // give it back, whatever happened
}
```

`finally` runs after the `try` or the `catch`, whichever happened, even after a `return`. Without `release()`, every
failed harvest would keep one of the pool's five connections for ever, and the sixth request would wait for ever.
:::

:::step{type=predict title="Guess first"}
:::question
Someone writes the harvest with `pool.query("BEGIN")`, `pool.query("UPDATE ...")`, `pool.query("INSERT ...")` and
`pool.query("COMMIT")`. With one keeper sending one harvest at a time, does the transaction work?
:::
- [ ] Never
- [x] Usually, by luck: with nothing else running, the pool happens to hand out the same idle connection each time; when several requests arrive together, the statements land on different connections and the totals drift
- [ ] Always: the pool tracks transactions
:::explain
We tried it. One request at a time, it passed. Six harvests sent at the same moment (three with the 30 February date)
left hive 6 with 3 kg in its total and 2 kg in its harvests. Bugs that need a crowd to appear are the hardest to find,
which is why Check sends requests in parallel.
:::
:::

:::step{type=task task=harvest_tx title="Your turn: a harvest in one transaction" file="12-data-layer/routes/harvests.js" line="22-35"}
`routes/harvests.js` (new, mounted at `/harvests`) records a harvest with two `pool.query` calls. Make them one
transaction.

- Both statements on **one** connection from `pool.connect()`, between `BEGIN` and `COMMIT`.
- Anything fails: `ROLLBACK`. An impossible date (Postgres error code `22008`, "date/time field value out of range")
  answers **400** `{"error":"invalid harvest", ...}`; other errors go on to chapter 9's handler with `throw err`.
- No such hive (the UPDATE changed no rows): `ROLLBACK` and **404**.
- `client.release()` in `finally`.

Step by step:

1. Delete the TODO lines and wrap the two statements: `const client = await pool.connect();`, then
   `try { await client.query("BEGIN"); ... await client.query("COMMIT"); res.status(201).json(rows[0]); }`.
2. Change both `pool.query` to `client.query`.
3. For the missing hive: `await client.query("ROLLBACK");` before the `return res.status(404)...`.
4. `catch (err) { await client.query("ROLLBACK"); if (err.code === "22008" || err.code === "22007") { return res.status(400).json(...); } throw err; }`
   (`22007` is the code for a date written in a wrong format).
5. `finally { client.release(); }`.
6. Try the story's two requests again (Reset lab first, to put BO-01 back to 0 kg):

```text
$ curl -X POST localhost:3000/harvests -H "Content-Type: application/json" -d '{"hiveId":4,"date":"2026-11-28","kg":6.5}'
{"id":1,"hiveId":4,"date":"2026-11-28","kg":6.5}
$ curl -X POST localhost:3000/harvests -H "Content-Type: application/json" -d '{"hiveId":4,"date":"2026-02-30","kg":6.5}'
{"error":"invalid harvest","details":[{"path":"date","message":"2026-02-30 is not a real date"}]}
$ curl localhost:3000/hives/4
{"id":4,"apiaryId":2,"name":"BO-01","species":"Apis mellifera","frames":10,"status":"strong","honeyKg":6.5}
```

Six and a half, and one harvest. Why did zod let 30 February through? Its pattern only checks the **shape**
(four digits, a dash, two, a dash, two); Postgres checks that the day exists. Two layers, two different checks.

The usual slips:

- **`BEGIN` through `pool.query`**, as in the guess above: Check sends six harvests at once and finds the total and
  the harvests disagreeing.
- **No `release()`**: after a few failed harvests the pool is empty and Hivelog stops answering. Check says
  `the pool ran out of connections`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In `try { ... return res.status(404)... } finally { client.release(); }`, does `release()` run when the route returns
early?
:::
- [x] Yes: `finally` runs however the `try` block ends, by finishing, returning or throwing
- [ ] No: `return` skips it
- [ ] Only when there was an error
:::explain
That is exactly why `release()` goes in `finally`: one place, every path.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the data layer not choose status codes?
:::
- [ ] It cannot import Express
- [x] Status codes are HTTP's business; a data function is also used by tests, scripts and other routes that have no HTTP at all
- [ ] Status codes slow queries down
:::explain
Each layer has one job: routes speak HTTP, the data layer speaks SQL, the database keeps the rules. Changing one
rarely means touching the others.
:::
:::

:::step{type=deep-dive title="Go deeper: when to keep a total, and transaction helpers"}
**Should Hivelog keep `honey_kg` at all?** It copies information that `SELECT sum(kg) FROM harvests WHERE hive_id = 4`
can always compute. Keeping it makes the hive page fast; it also creates the very risk this chapter fixed. Many teams
start with the `sum` and add a stored total only when measurements say it is needed (SQL from zero, chapter 13,
discussed the same trade-off).

**A helper for every transaction.** The `connect / BEGIN / COMMIT / ROLLBACK / release` pattern repeats. A small
function takes it over: `await inTransaction(async (client) => { ... })`, where `inTransaction` does the rest. Query
builders and ORMs offer the same, such as Knex's `knex.transaction(...)`.

**Isolation.** Two harvests for the same hive at the same moment both run `honey_kg = honey_kg + $1`. Postgres locks
the hive's row for the first until its transaction ends, so the second waits and then adds to the new total: no
honey is lost. The Postgres on call course looks at locks and isolation levels in depth.
:::

:::step{type=recap}
You can now:

- separate HTTP from SQL with a data layer: plain functions in `repos/`, routes that only check input and choose codes;
- explain why a transaction must run on one connection, and borrow one with `pool.connect()`;
- write the full pattern: `BEGIN`, statements, `COMMIT`, `ROLLBACK` in `catch`, `release()` in `finally`;
- map database error codes (22008, 23503, 23505) to the right HTTP answers.

Next, chapter 13: migrations, so the database's shape is code too.
:::
