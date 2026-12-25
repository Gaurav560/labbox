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
(1 row)

 id | hive_id | harvested_on |  kg
----+---------+--------------+------
  1 |       4 | 2026-11-28   | 6.50
(1 row)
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

:::step{type=concept title="A data layer: SQL in one place" file="12-data-layer/repos/hives.js" line="1-31"}
First see Friday's accident with your own eyes. Start this chapter's Hivelog in the first terminal (stop chapter 11's
with **Ctrl + C** first):

```bash run
cd /workspace/12-data-layer && npm run dev
```

In the second terminal, send the harvest with the mistyped date:

```bash run
curl -X POST localhost:3000/harvests -H "Content-Type: application/json" -d '{"hiveId":4,"date":"2026-02-30","kg":6.5}'
```

```text
{"error":"something went wrong on our side"}
```

and look at the hive:

```bash run
psql -c "SELECT id, name, honey_kg FROM hives WHERE id = 4"
```

```text
 id | name  | honey_kg
----+-------+----------
  4 | BO-01 |     6.50
(1 row)
```

The harvest failed, and the hive has its honey all the same. The second half of this chapter repairs that; the first half
tidies the code. Put the records back before you go on:

```bash run
bash /lab/setup/hivelog.sh
```

After chapter 11, `routes/hives.js` does two jobs: it speaks HTTP (checking input, choosing status codes) and it
speaks SQL (building queries, renaming columns). Mixing them makes each harder to read, and the same SQL gets copied
when another route needs a hive.

A **data layer** (also called a **repository**) is a module whose functions are the only code that talks to the
database about one thing. Open `repos/hives.js`. Two functions are there already, as examples. The short one:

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

The other function, `update`, holds chapter 11's `UPDATE`, for PUT and PATCH. `routes/hives.js` calls it already (lines
79 to 101), so you can read there how a route works with the data layer: it checks the body, calls the function, and
turns a `null` into a 404 and an error code of Postgres into a 409.

**Check yourself:** where should the check "a hive's frames are between 0 and 10" live: the route, the data layer or
the database? (In the schema at the edge, zod in the route, and as a `CHECK` in the database; the data layer just runs
SQL.)
:::

:::step{type=task task=repository title="Your turn: repos/hives.js" file="12-data-layer/repos/hives.js" line="25-31"}
Move the rest of the hive SQL into `repos/hives.js` as three more functions, and make `routes/hives.js` call them.

| Function | Gives back |
|---|---|
| `list({ status, species, apiaryId, name })` | the hives matching the filters (each optional), ordered by id |
| `create({ apiaryId, name, species, frames })` | the new hive, with the columns of `COLUMNS` |
| `remove(id)` | `true` when a hive was deleted, `false` when there was none |

**In `repos/hives.js`:**

- Move the SQL, do not invent it again. The code that builds the `WHERE` belongs in `list`, the INSERT in `create`, the
  DELETE in `remove`. A function **returns** its result; it never sends an answer.
- `list()` without any argument must work too, and give every hive. JavaScript lets a parameter have a default, also one
  that is taken apart: `function label({ name, village } = {})` can be called as `label()`, and both names are
  `undefined` then.
- `pool.query` says in `rowCount` how many rows a statement changed. That tells `remove` which of the two to return.
- Export all five functions: your three, and the two that were there.

**In `routes/hives.js`:**

- Line 4 already requires the module, as `hives`. Let the other routes call it too: `GET /hives/:id` as shown above, then
  the list, POST and DELETE. Every function is `async`, so every call needs an `await`.
- Keep the `try/catch` with the error codes 23503 and 23505 here: choosing a status code is HTTP's job.
- In the end the file needs neither `HIVE` nor the pool.

Every route should answer as before, with one field more: `honeyKg`, which the column list in `repos/hives.js` already
has. Ask each route that changed. `findById` answers for one hive:

```bash run
curl localhost:3000/hives/3
```

```text
{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak","honeyKg":0}
```

`list` answers with a filter,

```bash run
curl "localhost:3000/hives?status=weak"
```

```text
[{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak","honeyKg":0},{"id":7,"apiaryId":3,"name":"TL-02","species":"Apis cerana","frames":5,"status":"weak","honeyKg":0}]
```

`create` makes a hive,

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"BO-03","apiaryId":2}'
```

```text
{"id":8,"apiaryId":2,"name":"BO-03","species":"Apis cerana","frames":0,"status":"new","honeyKg":0}
```

and `remove` takes it away again (when your new hive has another id, use that one). A second time it gives `false`, and
the route turns that into a 404:

```bash run
curl -i -X DELETE localhost:3000/hives/8
```

```text
HTTP/1.1 204 No Content
...
```

Check calls `list`, `findById`, `create` and `remove` directly, on its own database, then asks the routes, and makes sure
`routes/hives.js` has no `pool.query` left.

The usual slips:

- **Forgetting to export** a function. The route then calls `undefined`, and Node stops the request with
  `TypeError: hives.list is not a function` (a 500 through chapter 9's handler). Check lists what your module exports.
- **Forgetting an `await`.** `hives.remove(99)` without it is a promise, and a promise counts as true, so deleting a hive
  that does not exist answers 204.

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

So a transaction borrows one connection from the pool and keeps it until the end. Here the cooperative closes an apiary: its hives
move to another one, and then the apiary goes. Never the one without the other:

```js
async function closeApiary(id, moveTo) {
  const client = await pool.connect();   // borrow one connection
  try {
    await client.query("BEGIN");
    await client.query("UPDATE hives SET apiary_id = $1 WHERE apiary_id = $2", [moveTo, id]);
    await client.query("DELETE FROM apiaries WHERE id = $1", [id]);
    await client.query("COMMIT");
  } catch (err) {
    await client.query("ROLLBACK");      // undo everything since BEGIN
    throw err;
  } finally {
    client.release();                    // give it back, whatever happened
  }
}
```

We closed Tapola Lakeside, apiary 3, twice. The first time we moved its hives to apiary 99, which does not exist, and Postgres
refused:

```text
closeApiary(3, 99)   23503 insert or update on table "hives" violates foreign key constraint "hives_apiary_id_fkey"
                     TL-01 in 3, TL-02 in 3 | apiaries 1 2 3
closeApiary(3, 2)    TL-01 in 2, TL-02 in 2 | apiaries 1 2
```

`finally` runs after the `try` or the `catch`, whichever happened, even after a `return`. Without `release()`, every call that
fails would keep one of the pool's five connections for ever, and the sixth would wait for ever.
:::

:::step{type=predict title="Guess first"}
:::question
Someone writes the harvest with `pool.query("BEGIN")`, `pool.query("UPDATE ...")`, `pool.query("INSERT ...")` and
`pool.query("COMMIT")`. With one keeper sending one harvest at a time, does the transaction work?
:::
- [ ] Never, because `pool.query` cannot send a `BEGIN`
- [x] Usually, because an idle pool lends the same connection again
- [ ] Always, because the pool keeps the statements of one request together
:::explain
It works by luck. We tried it: one request at a time, total and harvests agreed. Then we sent six harvests at the same
moment, three of them with the 30 February date. The statements landed on different connections. In four such rounds the
total of hive 6 said 4, 5, 3 and 3 kg, and its harvests 3, 2, 2 and 2 kg. Bugs that need a crowd to appear are the
hardest to find, which is why Check sends requests in parallel.
:::
:::

:::step{type=task task=harvest_tx title="Your turn: a harvest in one transaction" file="12-data-layer/routes/harvests.js" line="22-35"}
`routes/harvests.js` (new, mounted at `/harvests`) records a harvest with two changes: the honey goes to the hive, and the harvest into
the list. Both statements are right, and they stay as they are. What is wrong is that one of them can happen without the other. Make
this true:

| The request | The answer | The database afterwards |
|---|---|---|
| a good harvest | **201** with the harvest, and not before both changes are saved | both changes |
| the date is 30 February | **400** `{"error":"invalid harvest","details":[...]}`, where the detail names the path `date` | as before |
| hive 99, which is not there | **404** `{"error":"hive not found"}` | as before |
| any other error | chapter 9's handler gives it, a **500** | as before |

And it stays true when six keepers send their harvests at the same moment, when a hundred of them have failed before, and even when
the power fails right between the two changes.

(For a day that does not exist, Postgres gives the error code `22008`, "date/time field value out of range".)

Save, then send Friday's two requests again, the good one first:

```bash run
curl -X POST localhost:3000/harvests -H "Content-Type: application/json" -d '{"hiveId":4,"date":"2026-11-28","kg":6.5}'
```

```text
{"id":1,"hiveId":4,"date":"2026-11-28","kg":6.5}
```

```bash run
curl -X POST localhost:3000/harvests -H "Content-Type: application/json" -d '{"hiveId":4,"date":"2026-02-30","kg":6.5}'
```

```text
{"error":"invalid harvest","details":[{"path":"date","message":"2026-02-30 is not a real date"}]}
```

```bash run
curl localhost:3000/hives/4
```

```text
{"id":4,"apiaryId":2,"name":"BO-01","species":"Apis mellifera","frames":10,"status":"strong","honeyKg":6.5}
```

Six and a half, and one harvest. (If you tried it before the repair was complete, your total is higher. Put the records
back with `bash /lab/setup/hivelog.sh`, and send both again.)

Why did zod let 30 February through? Its pattern only checks the **shape** (four digits, a dash, two, a dash, two);
Postgres checks that the day exists. Two layers, two different checks.

Then press **Check**. It sends six harvests at once, lets some of them fail, and compares every total with its list. Does Hivelog stand
still, or does Check say `the pool ran out of connections`? The pool has five of them. Ask yourself who still holds them.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In `try { ... return res.status(404)... } finally { client.release(); }`, does `release()` run when the route returns
early?
:::
- [x] Yes, because `finally` runs however the `try` block ends
- [ ] No, because `return` leaves the whole function at once
- [ ] Only when the `try` block ended with an error
:::explain
`finally` runs however the `try` block ends: by finishing, returning or throwing. That is exactly why `release()` goes
there: one place, every path.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the data layer not choose status codes?
:::
- [ ] Because a file outside the folder `routes/` is not able to use Express
- [ ] Because choosing a status code would slow every query down
- [x] Because scripts and tests call it too, and they know no HTTP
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
