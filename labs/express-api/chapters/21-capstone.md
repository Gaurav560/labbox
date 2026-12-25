:::step{type=story title="The season report"}
The honey season is over. In two weeks the cooperative holds its yearly meeting in Manghar, and Asha, who chairs it,
wants one page on the screen: for each apiary, how many hives it has, how many harvests it gave this year, and how many
kilograms of honey. Bhilar Orchard did well. Manghar Ridge did fine. Tapola Lakeside, by the lake, gave nothing at all
this year, and that line matters most: a report that quietly leaves Tapola out tells the meeting there is no problem.

Asha also wants it in the app, not in a spreadsheet: `GET /reports/season?year=2026`, for signed-in keepers only, so
that next year's report is one request away.

This is the last chapter, and the feature uses almost everything the course built: a URL design, validation, a router,
SQL, numbers that stay numbers, authentication, logs, and tests that would catch a mistake.

:::mission
Build `GET /reports/season?year=...`: every apiary with its hives, harvests and kilograms for that year, the best
first, for signed-in keepers; then write the tests that guard it.
:::
:::

:::step{type=concept title="Plan it like a professional"}
Before any code, decide each part of the feature, and notice that every decision was a chapter:

| Decision | Hivelog's answer | From chapter |
|---|---|---|
| The URL | `GET /reports/season?year=2026`: a read, so GET; the year filters, so it is a query parameter | 10 (REST design) |
| Checking input | zod: `year` is a whole number from 2000 to 2100, coerced from text; 400 otherwise | 8 (validation) |
| Where the code lives | a new router, `routes/reports.js`, mounted at `/reports` (already done in `app.js`) | 7 (routers) |
| Who may see it | signed-in keepers: `requireAuth`, 401 without a token | 15 (auth) |
| The numbers | one SQL query with joins and totals, values sent as parameters | 11 and 12 (Postgres) |
| Numbers as numbers | cast in SQL, because pg sends `numeric` and `bigint` as text | 11 (Postgres) |
| Proving it works | supertest tests on a database of their own | 17 (testing) |

For 2026, a signed-in keeper will get this answer (captured from the finished version):

```text
{"year":2026,"apiaries":[{"apiary":"Bhilar Orchard","village":"Bhilar","hives":2,"harvests":3,"kg":29.75},{"apiary":"Manghar Ridge","village":"Manghar","hives":3,"harvests":4,"kg":23.75},{"apiary":"Tapola Lakeside","village":"Tapola","hives":2,"harvests":0,"kg":0}],"totalKg":53.5}
```

Every keeper's honey ends up in a report like this, but it starts at the frame. Before honey can be spun out of a comb,
the keeper slices off the wax caps the bees sealed it with; each harvest in Hivelog's `harvests` table began here.

:::photo{src="/lesson-images/express/uncapping-honeycomb.webp" alt="A hand drawing a heated knife down a wooden frame of honeycomb, slicing off the wax caps above a white tub" credit="Ben pcc" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AUncapping_2.jpg"}
Uncapping a frame of honeycomb with a heated knife, before the honey is extracted.
:::
:::

:::step{type=concept title="The data: two seasons of harvests"}
This chapter's database has 13 harvests over two seasons (`test/data.sql` holds the same records for the tests). The
2026 ones, joined to their hives and apiaries:

| apiary | hive | harvested on | kg |
|---|---|---|---|
| Manghar Ridge | MR-01 | 2026-04-12 | 6.50 |
| Manghar Ridge | MR-01 | 2026-05-20 | 8.25 |
| Manghar Ridge | MR-01 | 2026-10-30 | 4.00 |
| Manghar Ridge | MR-02 | 2026-04-12 | 5.00 |
| Manghar Ridge | MR-03 | (none) | (none) |
| Bhilar Orchard | BO-01 | 2026-04-18 | 12.50 |
| Bhilar Orchard | BO-01 | 2026-05-24 | 14.00 |
| Bhilar Orchard | BO-02 | 2026-04-18 | 3.25 |
| Tapola Lakeside | TL-01 | (none) | (none) |
| Tapola Lakeside | TL-02 | (none) | (none) |

Ten rows. Look at two things before writing any SQL:

1. **The empty rows.** MR-03, TL-01 and TL-02 gave nothing in 2026, yet they are in the table. That is a **LEFT JOIN**:
   `apiaries LEFT JOIN hives LEFT JOIN harvests` keeps every row on the left even when nothing matches on the right,
   and fills the missing columns with NULL. A plain `JOIN` (an inner join) would drop them, and Tapola with them.
2. **MR-01 appears three times**, once per harvest. Counting rows per apiary would count MR-01 three times.

Here is the SQL that turns these ten rows into three lines. Try it before you write any JavaScript. The last line is for
`psql`: `\bind 2026` gives `$1` its value, and `\g` sends the query:

```bash run
psql <<'SQL'
SELECT a.name AS apiary, a.village,
       count(DISTINCT h.id)::int        AS hives,
       count(hv.id)::int                AS harvests,
       coalesce(sum(hv.kg), 0)::float8  AS kg
FROM apiaries a
LEFT JOIN hives h ON h.apiary_id = a.id
LEFT JOIN harvests hv ON hv.hive_id = h.id
                     AND hv.harvested_on >= make_date($1, 1, 1)
                     AND hv.harvested_on <  make_date($1 + 1, 1, 1)
GROUP BY a.id
ORDER BY kg DESC, a.name
\bind 2026 \g
SQL
```

```text
     apiary      | village | hives | harvests |  kg   
-----------------+---------+-------+----------+-------
 Bhilar Orchard  | Bhilar  |     2 |        3 | 29.75
 Manghar Ridge   | Manghar |     3 |        4 | 23.75
 Tapola Lakeside | Tapola  |     2 |        0 |     0
(3 rows)
```

Line by line, every new word:

- **`GROUP BY a.id`** puts the joined rows into one group per apiary; each group becomes one line of the answer. The name and
  the village may stand in the SELECT too, although they are not grouped, because `a.id` is the primary key: one id has
  only one name and one village. (Grouped by the village instead, Postgres refuses: `column "a.name" must appear in the
  GROUP BY clause or be used in an aggregate function`.)
- **Aggregate functions** turn a group into one value. `count(hv.id)` counts the rows where `hv.id` is not NULL, so the
  empty rows count 0. **`count(DISTINCT h.id)`** counts each different hive once: MR-01, MR-02, MR-03 give 3, not 5.
  `sum(hv.kg)` adds the kilograms.
- **`coalesce(x, 0)`** gives the first value that is not NULL. The sum of no rows is NULL (not 0), so Tapola's total
  needs it.
- **`make_date($1, 1, 1)`** builds the date 1 January of the given year. The range "from 1 January, up to but not
  including 1 January of the next year" holds every day of the year, 31 December included, with no time-of-day trap.
- **`::int` and `::float8`** cast the results. `count` gives a `bigint` and `sum` of a `numeric` gives a `numeric`; pg
  sends both as text (chapter 11). Without the casts, `SELECT coalesce(sum(kg), 0) AS kg, count(*) AS n FROM harvests`
  gives `{ kg: '99.00', n: '13' }`: two texts.
- **`ORDER BY kg DESC, a.name`**: the most honey first; the name settles ties.
:::

:::step{type=predict title="Guess first"}
:::question
Someone moves the year condition out of the `ON` and into a `WHERE hv.harvested_on >= ... AND hv.harvested_on < ...`.
What happens to the 2026 report?
:::
- [ ] Nothing changes: `ON` and `WHERE` both keep only the rows of that year
- [x] Tapola disappears and Manghar shows 2 hives, not 3: a hive without a harvest is dropped
- [ ] Postgres refuses the query, because a `LEFT JOIN` allows no `WHERE`
:::explain
`ON` decides which harvests join; rows without one stay, with NULLs. `WHERE` runs after the join and removes every row
whose date is NULL, because NULL compared with anything is not true. We ran it:

```text
     apiary     | village | hives | harvests |  kg   
----------------+---------+-------+----------+-------
 Bhilar Orchard | Bhilar  |     2 |        3 | 29.75
 Manghar Ridge  | Manghar |     2 |        4 | 23.75
(2 rows)
```

MR-03's empty row went, and with it a hive; Tapola's two empty rows went, and with them the whole apiary.
:::
:::

:::step{type=concept title="The other slip: counting rows instead of hives"}
Replace `count(DISTINCT h.id)` with `count(h.id)` and the query still runs, with numbers that look believable:

```text
     apiary      | village | hives | harvests |  kg   
-----------------+---------+-------+----------+-------
 Bhilar Orchard  | Bhilar  |     3 |        3 | 29.75
 Manghar Ridge   | Manghar |     5 |        4 | 23.75
 Tapola Lakeside | Tapola  |     2 |        0 |     0
(3 rows)
```

Manghar Ridge has 3 hives, not 5: the join repeated MR-01 for each of its three harvests. Tapola looks right only
because it had no harvests to repeat anything. Wrong numbers that look plausible are the most dangerous kind of bug,
and the reason the second task of this chapter is tests.

Two small tools are left before you write the route. Here they are on something else, the scales under a hive:

```js
const Weights = z.object({
  days: z.coerce.number({ error: "a number of days, such as 7" }).int().min(1).max(365),
});

const readings = [{ kg: 0.1 }, { kg: 0.2 }];
const sum = readings.reduce((total, reading) => total + reading.kg, 0);
const rounded = Math.round(sum * 100) / 100;
```

- **`{ error: "..." }`** gives every problem with `days` the same friendly message, whether the text is no number, a number
  that is too large, or missing.
- **`reduce`** walks through a list and carries a running total along. It starts with the `0` at the end, and for each
  reading the function gives back the new total.
- **`Math.round(... * 100) / 100`** rounds to two decimals. It is needed, because a computer adds decimal numbers in binary,
  and tiny remainders are left:

```bash run
node -e 'const readings = [{ kg: 0.1 }, { kg: 0.2 }]; const sum = readings.reduce((total, reading) => total + reading.kg, 0); console.log(sum, Math.round(sum * 100) / 100)'
```

```text
0.30000000000000004 0.3
```
:::

:::step{type=task task=season_report title="Your turn: the season report" file="21-capstone/routes/reports.js" line="10-11"}
Write the report in `routes/reports.js`. `app.js` mounts this router at `/reports`, so in this file its path is `/season`.

- **Who may ask:** signed-in keepers. A stranger gets 401, before anything else happens.
- **What they ask:** `year` is a whole number from 2000 to 2100. When it is anything else, or missing, the answer is 400:
  `{"error":"invalid query","details":[{"path":"year","message":"a year such as 2026"}]}`. (`details` from `schemas.js`
  makes that list, as in chapter 8.)
- **The query:** the SQL that you tried with `psql`, with the year as its parameter. Between backticks it can span several lines.
- **The answer:** `{"year":2026,"apiaries":[...],"totalKg":53.5}`. `apiaries` are the rows as they come from Postgres, and
  `totalKg` is the sum of their kilograms, rounded to two decimals. Every number is a number, never text.

Start this chapter's Hivelog in the first terminal (stop chapter 20's with **Ctrl + C** first):

```bash run
cd /workspace/21-capstone && npm run dev
```

and ask in the second, first as a stranger and then as Ravi, for two seasons and for a year that is no number:

```bash run
curl -s "localhost:3000/reports/season?year=2026"; echo
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}' | cut -d'"' -f4)
for year in 2026 2025 abc; do
  curl -s -H "Authorization: Bearer $TOKEN" "localhost:3000/reports/season?year=$year"; echo
done
```

```text
{"error":"sign in first"}
{"year":2026,"apiaries":[{"apiary":"Bhilar Orchard","village":"Bhilar","hives":2,"harvests":3,"kg":29.75},{"apiary":"Manghar Ridge","village":"Manghar","hives":3,"harvests":4,"kg":23.75},{"apiary":"Tapola Lakeside","village":"Tapola","hives":2,"harvests":0,"kg":0}],"totalKg":53.5}
{"year":2025,"apiaries":[{"apiary":"Manghar Ridge","village":"Manghar","hives":3,"harvests":3,"kg":18.5},{"apiary":"Tapola Lakeside","village":"Tapola","hives":2,"harvests":2,"kg":17},{"apiary":"Bhilar Orchard","village":"Bhilar","hives":2,"harvests":1,"kg":10}],"totalKg":45.5}
{"error":"invalid query","details":[{"path":"year","message":"a year such as 2026"}]}
```

In 2025, Tapola was second, and Manghar's three harvests include MR-02's 2 kg from 31 December: the range kept the last
day of the year. A year with no harvests at all, such as 2030, still lists all three apiaries, each with 0.

The usual slips, each with its own message from Check:

- **The year in a `WHERE`**: an apiary or a hive goes missing.
- **`count(h.id)` without `DISTINCT`**: too many hives.
- **No casts**: `"29.75"` arrives as text.
- **`z.number()` instead of `z.coerce.number()`**: every year is refused, because everything in `req.query` is text.

Press **Check**. It asks for 2026, 2025 and 2030, for a year with three small harvests of its own, for wrong years, and
without a token.
:::

:::step{type=concept title="Tests that guard the report"}
The report works today. The tests make sure it still works after next year's "small simplification". Chapter 17's
rule applies: a test that never fails catches nothing. So Check runs your tests twice over:

1. on a correct Hivelog, where they must all **pass**;
2. on four copies of Hivelog, each with one planted bug, where they must **fail**:
   - the report is open to anyone, without a token;
   - the year moved into a `WHERE`, so Tapola vanishes;
   - `count(h.id)` without `DISTINCT`, so Manghar shows 5 hives;
   - no cast, so `kg` is the text `"29.75"`.

One test that compares the whole answer catches the last three at once. `assert.deepEqual` looks at every apiary and every
number, types included: `29.75` and `"29.75"` are not equal. The first test in `hives.test.js` does this with a small
answer, `{ status: "ok", hives: 7 }`; here the answer is a bigger object with a list inside. When it is not equal, the
message shows both. This is the report's test on the counting bug (shortened):

```text
✖ GET /reports/season gives every apiary of 2026, the best first (19.404348ms)
  AssertionError [ERR_ASSERTION]: Expected values to be strictly deep-equal:
  + actual - expected
  
    {
      apiaries: [
        {
          apiary: 'Bhilar Orchard',
          harvests: 3,
  +       hives: 3,
  -       hives: 2,
          kg: 29.75,
          village: 'Bhilar'
        },
...
```

`+` is what the app gave, `-` what the test expected: the failure points straight at the wrong number.
:::

:::step{type=task task=report_tests title="Your turn: test the report" file="21-capstone/test/reports.test.js" line="14-15"}
Add two tests to `test/reports.test.js`, below the one that is there:

1. **A stranger gets nothing.** Without a token, the report of 2026 answers 401.
2. **The whole report is right.** For a keeper, the report of 2026 answers 200, and its body is exactly what it should be: the
   year, the three apiaries in the right order, each with its village, hives, harvests and kilograms, and the total.
   Compare it in one go.

Work the numbers out from the table in "The data: two seasons of harvests", not from what your app prints. A test copied
from the code's output copies its bugs too.

The three test files run together, and Hivelog does not have to be running. `LOG_LEVEL=warn` keeps its request lines out
of the way:

```bash run
cd /workspace/21-capstone && LOG_LEVEL=warn npm test
```

```text
...
✔ POST /hives without a token is 401 (758.275935ms)
✔ POST /apiaries without a token is 401 (3.783078ms)
✔ POST /hives as a keeper is 201 (47.949449ms)
✔ POST /hives with 12 frames is 400 (5.480831ms)
✔ DELETE /hives/:id as a keeper is 403 (4.450702ms)
✔ test/helpers.js (287.667006ms)
✔ GET /health counts the hives (161.354127ms)
✔ GET /hives/:id gives one hive (5.661959ms)
✔ GET /hives/:id answers 404 for a hive that does not exist (4.049091ms)
✔ GET /hives?status=weak keeps only the weak hives (4.046278ms)
✔ GET /reports/season refuses a year that is not a number (103.350525ms)
✔ GET /reports/season needs a signed-in keeper (4.997064ms)
✔ GET /reports/season gives every apiary of 2026, the best first (15.877482ms)
ℹ tests 13
ℹ suites 0
ℹ pass 13
ℹ fail 0
...
```

(`test/helpers.js` is in the list too, because `node --test` runs every file in `test/`. It holds no tests, so it passes.)

Then see your test at work: take the word `DISTINCT` out of your SQL, save, and run the tests again. The test must turn red.
Put `DISTINCT` back.

The usual slip: **testing only the status and the length**, such as `assert.equal(res.body.apiaries.length, 3)`. Three
lines come back even when Manghar has 5 hives and every kg is text; only the full comparison catches those.

Press **Check**. It runs your file on a correct Hivelog and on the four broken ones.
:::

:::step{type=concept title="What you built"}
In chapter 1, Hivelog was one small file that said it was alive and listed three apiaries from a JavaScript file. Now it is a
real service:

| Part | What Hivelog does now |
|---|---|
| Foundations (1 to 5) | an Express 5 app on Node 26, packages from npm, routes, status codes and JSON |
| A REST API (6 to 10) | middleware in a deliberate order, a router per resource, zod checks on every input, one error handler, pages, 404 and 409 |
| Data (11 to 14) | Postgres 19 through a pool, parameters against injection, a data layer, transactions, migrations, static files and a CSV export |
| Production (15 to 21) | scrypt passwords and signed tokens, roles, helmet, CORS, a login rate limit, tests with planted bugs, checked settings, JSON logs with request ids, a free event loop, caching, health checks, a graceful shutdown, and a report built and guarded end to end |

That is the shape of most real APIs, in any language: the same questions (who is calling, is the input valid, what if
the database is slow or down, how do we know it still works) come back in every project.
:::

:::step{type=try title="On your own: one bar of signal" file="21-capstone/routes/harvests.js" line="18-49"}
Chapter 10 left something open: two POSTs make two hives. On Manghar Ridge, with one bar of signal, they make two harvests.
It is April 2027, and Ravi saves 5 kg from MR-01. The answer gets lost on the way back, so his phone sends the request again. Be
that phone (this chapter's Hivelog runs in the first terminal):

```bash run
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}' | cut -d'"' -f4)
HARVEST='{"hiveId":1,"date":"2027-04-10","kg":5}'
save() { curl -s -w "\n" -X POST localhost:3000/harvests -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d "$HARVEST"; }
save; save
curl -s -H "Authorization: Bearer $TOKEN" "localhost:3000/reports/season?year=2027"; echo
```

```text
{"id":14,"hiveId":1,"date":"2027-04-10","kg":5}
{"id":15,"hiveId":1,"date":"2027-04-10","kg":5}
{"year":2027,"apiaries":[{"apiary":"Manghar Ridge","village":"Manghar","hives":3,"harvests":2,"kg":10},{"apiary":"Bhilar Orchard","village":"Bhilar","hives":2,"harvests":0,"kg":0},{"apiary":"Tapola Lakeside","village":"Tapola","hives":2,"harvests":0,"kg":0}],"totalKg":10}
```

The report says 10 kg. The keepers wish that one press on Save counts once, however often the phone has to send it.

Hivelog cannot do that alone: a repeat and a second box of honey look the same, letter by letter. But whatever you want the phone
to send with a harvest, the people who write the app will add it.

| On the ridge | Afterwards |
|---|---|
| Ravi saves 5 kg, and the phone sends it twice | one harvest of 5 kg, and both answers have the same `id` |
| the phone sends it five times in the same moment, or once more after Hivelog was restarted | the same |
| he saves 5 kg from a second box of MR-01, on the same day | two harvests, 10 kg |
| the phone sends the first one again, but by now Ravi has made a 6 of the 5 | the answer is 409, and nothing has changed |
| an old phone, which sends nothing new, saves a harvest | it counts, as it does today |

Put the records back before you begin:

```bash run
bash /lab/setup/season.sh
```

This time there is no Check and no TODO. To see whether it works, write what the phone sends now into `HARVEST` (or into `save`, if
it is a header), and be an impatient phone. (In a new terminal, run the lines with `TOKEN` and `save()` from above first.)

```bash
HARVEST='...'
(save & save & save & save & save & wait)
curl -s -H "Authorization: Bearer $TOKEN" "localhost:3000/reports/season?year=2027"; echo
```

The goal: five answers with one `id`, and `"harvests":1,"kg":5` for Manghar Ridge. Then write a test that keeps it so.

One warning, in case your way changes a table. `season.sh` builds all tables anew, so make your change again after it. The tests
build theirs from `test/data.sql`, so write it in there, too.

Chapters 8, 11, 12 and 13 hold pieces that fit. Take an hour, or come back tomorrow. One way to do it is further down, in "Go
deeper: where to go from here".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the report's test compare the whole answer with `assert.deepEqual` instead of checking a few fields?
:::
- [ ] One comparison is faster than ten, and Hivelog has many tests
- [ ] `node:test` allows a single assertion in each test, so it must cover all
- [x] It fails when any value or type in the answer is wrong, also one that nobody thought of
:::explain
Field-by-field checks catch only what the author thought of. A full comparison against numbers worked out by hand
catches everything that differs, including mistakes nobody predicted.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which query keeps an apiary with no harvests that year in the report?
:::
- [ ] `apiaries JOIN hives JOIN harvests ON ... AND` the date is in that year
- [x] `apiaries LEFT JOIN hives LEFT JOIN harvests ON ... AND` the date is in that year
- [ ] `apiaries LEFT JOIN hives LEFT JOIN harvests ON ... WHERE` the date is in that year
:::explain
Only a LEFT JOIN keeps rows without a match, and only a condition in its ON keeps them after the join: a WHERE on the
right-hand table's columns turns the LEFT JOIN back into an inner join.
:::
:::

:::step{type=deep-dive title="Go deeper: where to go from here"}
**One way to count a harvest once.** Look here after your own try. Yours may look different and be just as good. When Ravi
presses Save, the phone makes up a random id, such as `"saveId":"6f1d1c0e-93b1-4a37-8f5e-2b7c1f0a9d11"`, and sends the same one
with every repeat. A new file, `migrations/003_harvest_save_id.sql`, gives the table a column for it. The same line goes to the
end of `test/data.sql`:

```sql
ALTER TABLE harvests ADD COLUMN save_id uuid UNIQUE;
```

In `routes/harvests.js`, `HarvestInput` gets one more field, `saveId: z.uuid().optional()`. The INSERT writes it, and the `catch`
knows what a double means:

```js
  const { hiveId, date, kg, saveId } = parsed.data;
  // ... the connection, BEGIN and the UPDATE of the hive stay as they are ...
    const { rows } = await client.query(
      `INSERT INTO harvests (hive_id, harvested_on, kg, save_id) VALUES ($1, $2, $3, $4)
       RETURNING id, hive_id AS "hiveId", harvested_on::text AS date, kg::float`,
      [hiveId, date, kg, saveId],
    );
```

```js
    await client.query("ROLLBACK"); // this takes the kilograms off the hive again
    if (err.code === "23505") return await answerAgain(client, res, parsed.data);
```

```js
// This press on Save is in the table already: answer with the harvest it made, or 409 when it says something else now.
async function answerAgain(client, res, { saveId, hiveId, date, kg }) {
  const { rows } = await client.query(
    `SELECT id, hive_id AS "hiveId", harvested_on::text AS date, kg::float,
            hive_id = $2 AND harvested_on = $3 AND kg = round($4, 2) AS same
     FROM harvests WHERE save_id = $1`,
    [saveId, hiveId, date, kg],
  );
  const { same, ...saved } = rows[0]; // saved: every column except same
  if (!same) return res.status(409).json({ error: "this harvest is saved already, with other numbers", saved });
  res.json(saved);
}
```

And the test, in `test/harvests.test.js` (it begins with the same `require` lines as `reports.test.js`):

```js
test("one press on Save is one harvest, also when it arrives five times at once", async () => {
  const harvest = { hiveId: 1, date: "2027-04-10", kg: 5, saveId: "6f1d1c0e-93b1-4a37-8f5e-2b7c1f0a9d11" };
  const send = () => request(app).post("/harvests").set(authAs("keeper")).send(harvest);
  const answers = await Promise.all([send(), send(), send(), send(), send()]);
  assert.deepEqual(answers.map((a) => a.status).sort(), [200, 200, 200, 200, 201]);
  const report = await request(app).get("/reports/season?year=2027").set(authAs("keeper"));
  assert.equal(report.body.totalKg, 5);
});
```

Postgres decides whether it is a repeat, and not our code. Our first try asked with a SELECT before it wrote, and by hand that
worked. With five requests at once, most of them had looked before the first one wrote. We tried 40 rounds: 35 made more than one
harvest, and 16 of these made all five. With the `UNIQUE` column it was one harvest in every round. (A `Map` in the program has the
same hole as the SELECT, and forgets everything at a restart.)

The id stands in the harvest's own row, so the transaction of chapter 12 covers it, too. It is optional, and a `UNIQUE` column
takes any number of rows without a value, so old phones go on as before. `answerAgain` keeps to the connection that the request
holds already. A version that asked the pool for a second one stood still when ten repeats came together (chapter 12 warned of it).

A header would be just as right. Payment services such as Stripe call such an id an **idempotency key**, and take it in a header of
that name, `Idempotency-Key`. So would a table of its own for the ids, once hives and apiaries need them as well.

**TypeScript.** The same Express code with types: an editor that knows `req.body` after zod has a `name` and a
`frames`, and mistakes caught before running. zod's `z.infer<typeof HiveInput>` turns a schema into a type, so the
checks and the types never drift apart.

**Other frameworks.** Fastify (by Matteo Collina and Tomas Della Vedova) is built for speed and validates with JSON
schemas; NestJS adds structure for large teams on top of Express or Fastify. Everything in this course (middleware,
validation, the event loop, tests) carries over.

**Describing the API.** OpenAPI (once called Swagger) describes every route, input and answer in one file, from which
tools draw documentation pages and generate client code.

**Query builders and ORMs.** Kysely, Drizzle and Prisma write the SQL for you from JavaScript. They save typing; the
LEFT JOIN, the DISTINCT and the NULLs of this chapter still decide whether the answer is right, so knowing SQL stays
the foundation.

**Postgres itself.** When Hivelog grows, the database becomes where most trouble starts: slow queries, locks, a full
disk at night. LabBox's course "Postgres on call" goes there next, with indexes, transactions, locks, backups and
replicas.
:::

:::step{type=recap}
You can now:

- plan a feature by its decisions: URL, input checks, who may call it, the query, the shape of the answer, the tests;
- write a report in SQL with LEFT JOIN, GROUP BY, count, count(DISTINCT), sum and coalesce, and a half-open date range;
- explain why a WHERE on a LEFT JOIN's right side drops rows, and why joins repeat rows;
- keep numbers as numbers by casting in SQL;
- write tests that compare the whole answer against numbers worked out by hand, and check that they fail on real bugs.

That is the end of "Express, a real API". Hivelog is ready for the cooperative's meeting, and you are ready to build
the next API yourself.
:::
