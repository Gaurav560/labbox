:::step{type=story title="The season report"}
The honey season is over. In two weeks the cooperative holds its yearly meeting in Manghar, and Asha, who chairs it,
wants one page on the screen: for each apiary, how many hives it has, how many harvests it gave this year, and how many
kilograms of honey. Bhilar Orchard did well. Manghar Ridge did fine. Tapola Lakeside, by the lake, gave nothing at all
this year, and that line matters most: a report that quietly leaves Tapola out tells the meeting there is no problem.

Asha also wants it in the app, not in a spreadsheet: `GET /reports/season?year=2026`, for signed-in keepers only, so
that next year's report is one request away.

This is the last chapter, and the feature uses almost everything the course built: a URL design, validation, a router,
SQL with joins and totals, numbers that stay numbers, authentication, logs, and tests that would catch a mistake.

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
| Numbers as numbers | cast in SQL, because pg sends `numeric` and `bigint` as text | 12 (pg types) |
| Proving it works | supertest tests on a database of their own | 17 (testing) |

The answer, for 2026, will look like this (captured from the finished version):

```text
$ curl -s -H "Authorization: Bearer $TOKEN" "localhost:3000/reports/season?year=2026"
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

The SQL that turns these ten rows into three lines:

```sql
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
```

Line by line, every new word:

- **`GROUP BY a.id`** puts the joined rows into one group per apiary; each group becomes one line of the answer.
- **Aggregate functions** turn a group into one value. `count(hv.id)` counts the rows where `hv.id` is not NULL, so the
  empty rows count 0. **`count(DISTINCT h.id)`** counts each different hive once: MR-01, MR-02, MR-03 give 3, not 5.
  `sum(hv.kg)` adds the kilograms.
- **`coalesce(x, 0)`** gives the first value that is not NULL. The sum of no rows is NULL (not 0), so Tapola's total
  needs it.
- **`make_date($1, 1, 1)`** builds the date 1 January of the given year. The range "from 1 January, up to but not
  including 1 January of the next year" holds every day of the year, 31 December included, with no time-of-day trap.
- **`::int` and `::float8`** cast the results. `count` gives a `bigint` and `sum` of a `numeric` gives a `numeric`; pg
  sends both as text (chapter 12). We checked:

```text
> pool.query("SELECT coalesce(sum(kg), 0) AS kg, count(*) AS n FROM harvests")
[ { kg: '99.00', n: '13' } ]
```

- **`ORDER BY kg DESC, a.name`**: the most honey first; the name settles ties.
:::

:::step{type=predict title="Guess first"}
:::question
Someone moves the year condition out of the `ON` and into a `WHERE hv.harvested_on >= ... AND hv.harvested_on < ...`.
What happens to the 2026 report?
:::
- [ ] Nothing: ON and WHERE filter the same way
- [x] Tapola Lakeside disappears, and Manghar Ridge shows 2 hives instead of 3
- [ ] Postgres refuses the query
:::explain
`ON` decides which harvests join; rows without one stay, with NULLs. `WHERE` runs after the join and removes every row
whose date is NULL, because NULL compared with anything is not true. We ran it:

```text
     apiary     | hives | harvests |  kg
----------------+-------+----------+-------
 Bhilar Orchard |     2 |        3 | 29.75
 Manghar Ridge  |     2 |        4 | 23.75
(2 rows)
```

MR-03's empty row went, and with it a hive; Tapola's two empty rows went, and with them the whole apiary.
:::
:::

:::step{type=concept title="The other slip: counting rows instead of hives"}
Replace `count(DISTINCT h.id)` with `count(h.id)` and the query still runs, with numbers that look believable:

```text
     apiary      | hives | harvests |  kg
-----------------+-------+----------+-------
 Bhilar Orchard  |     3 |        3 | 29.75
 Manghar Ridge   |     5 |        4 | 23.75
 Tapola Lakeside |     2 |        0 |     0
(3 rows)
```

Manghar Ridge has 3 hives, not 5: the join repeated MR-01 for each of its three harvests. Tapola looks right only
because it had no harvests to repeat anything. Wrong numbers that look plausible are the most dangerous kind of bug,
and the reason the second task of this chapter is tests.
:::

:::step{type=task task=season_report title="Your turn: the season report" file="21-capstone/routes/reports.js" line="10-16"}
Write `GET /season` in `routes/reports.js`.

Step by step:

1. Delete the TODO. Make the schema:
   `const SeasonQuery = z.object({ year: z.coerce.number({ error: "a year such as 2026" }).int().min(2000).max(2100) });`
   (the `error` option gives one friendly message for every problem with `year`).
2. Put the SQL from the step before into a constant named `SEASON`, as a template string (between backticks), so it
   can span several lines.
3. The route: `router.get("/season", requireAuth, async (req, res) => { ... })`, and inside it:
   - `const parsed = SeasonQuery.safeParse(req.query);` and, when it fails,
     `return res.status(400).json({ error: "invalid query", details: details(parsed.error) });`
   - `const { year } = parsed.data;` and `const { rows } = await pool.query(SEASON, [year]);`
   - the total: `const totalKg = Math.round(rows.reduce((sum, r) => sum + r.kg, 0) * 100) / 100;` (rounded to two
     decimals, because adding decimal numbers in JavaScript can leave tiny remainders such as `0.30000000000000004`)
   - `res.json({ year, apiaries: rows, totalKg });`
4. Restart, sign in as Ravi (chapter 15) and ask for both seasons and a wrong year:

```text
$ curl -si "localhost:3000/reports/season?year=2026" | sed -n '1p;$p'
HTTP/1.1 401 Unauthorized
{"error":"sign in first"}
$ curl -s -H "Authorization: Bearer $TOKEN" "localhost:3000/reports/season?year=2025"
{"year":2025,"apiaries":[{"apiary":"Manghar Ridge","village":"Manghar","hives":3,"harvests":3,"kg":18.5},{"apiary":"Tapola Lakeside","village":"Tapola","hives":2,"harvests":2,"kg":17},{"apiary":"Bhilar Orchard","village":"Bhilar","hives":2,"harvests":1,"kg":10}],"totalKg":45.5}
$ curl -s -H "Authorization: Bearer $TOKEN" "localhost:3000/reports/season?year=abc"
{"error":"invalid query","details":[{"path":"year","message":"a year such as 2026"}]}
```

In 2025, Tapola was second, and Manghar's three harvests include MR-02's 2 kg from 31 December: the range kept the last
day of the year. A year with no harvests at all, such as 2030, still lists all three apiaries with 0.

The usual slips, each with its own message from Check: the year filter in a `WHERE` (an apiary or a hive goes missing),
`count(h.id)` without `DISTINCT` (too many hives), no casts (`"29.75"` as text), and `z.number()` instead of
`z.coerce.number()` (every year refused: everything in `req.query` is text).

Press **Check**. It asks for 2026, 2025 and 2030, three wrong years, and once without a token.
:::

:::step{type=concept title="Tests that guard the report"}
The report works today. The tests make sure it still works after next year's "small simplification". Chapter 17's
rule applies: a test that never fails catches nothing. So Check runs your tests twice over:

1. on a correct Hivelog, where they must all **pass**;
2. on four copies of Hivelog, each with one planted bug, where they must **fail**:
   - the report is open to anyone (no `requireAuth`);
   - the year filter moved into a `WHERE`, so Tapola vanishes;
   - `count(h.id)` without `DISTINCT`, so Manghar shows 5 hives;
   - no cast, so `kg` is the text `"29.75"`.

One test with `assert.deepEqual` on the whole 2026 answer catches the last three at once, because it compares every
apiary and every number, types included: `29.75` and `"29.75"` are not equal. Here is that test failing on the
counting bug, with `LOG_LEVEL=warn` to keep the request lines out of the way:

```text
✔ GET /reports/season refuses a year that is not a number
✔ GET /reports/season needs a signed-in keeper
✖ GET /reports/season gives every apiary of 2026, the best first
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

:::step{type=task task=report_tests title="Your turn: test the report" file="21-capstone/test/reports.test.js" line="15-17"}
Add two tests to `test/reports.test.js`, after the example one.

Step by step:

1. Delete the TODO.
2. A test that `GET /reports/season?year=2026` without a token answers 401: `request(app).get(...)` with no `.set(...)`,
   then `assert.equal(res.status, 401);`.
3. A test that, as a keeper (`.set(authAs("keeper"))`), the 2026 report is exactly right:
   `assert.equal(res.status, 200);` and then `assert.deepEqual(res.body, { year: 2026, apiaries: [...], totalKg: 53.5 });`
   with the three apiaries written out in full: their names, villages, hives, harvests and kg, in the order of the
   report. Work the numbers out from the data table two steps back, not from your app's answer: a test copied from
   the code's output would also copy its bugs.
4. Run them: `LOG_LEVEL=warn npm test`. All twelve tests of Hivelog pass:

```text
✔ POST /hives without a token is 401
✔ POST /hives as a keeper is 201
✔ POST /hives with 12 frames is 400
✔ DELETE /hives/:id as a keeper is 403
✔ test/helpers.js
✔ GET /health counts the hives
✔ GET /hives/:id gives one hive
✔ GET /hives/:id answers 404 for a hive that does not exist
✔ GET /hives?status=weak keeps only the weak hives
✔ GET /reports/season refuses a year that is not a number
✔ GET /reports/season needs a signed-in keeper
✔ GET /reports/season gives every apiary of 2026, the best first
ℹ tests 12
ℹ pass 12
ℹ fail 0
```

(`test/helpers.js` is listed too because `node --test` runs every file in `test/`; it holds no tests, so it passes.)

The usual slip: **testing only the status and the length**, such as `assert.equal(res.body.apiaries.length, 3)`. Three
lines come back even when Manghar has 5 hives and every kg is text; only the full comparison catches those.

Press **Check**. It runs your file on a correct Hivelog and on the four broken ones.
:::

:::step{type=concept title="What you built"}
In chapter 1, Hivelog was one small file that said it was alive and listed three apiaries from a JavaScript file. Now it is a
real service:

| Part | What Hivelog does now |
|---|---|
| Foundations (1 to 5) | an Express 5 app on Node 22, packages from npm, routes, status codes and JSON |
| A REST API (6 to 10) | middleware in a deliberate order, a router per resource, zod checks on every input, one error handler, pages, 404 and 409 |
| Data (11 to 14) | Postgres 19 through a pool, parameters against injection, a data layer, transactions, migrations, static files and a CSV export |
| Production (15 to 21) | scrypt passwords and signed tokens, roles, helmet, CORS, a login rate limit, tests with planted bugs, checked settings, JSON logs with request ids, a free event loop, caching, health checks, a graceful shutdown, and a report built and guarded end to end |

That is the shape of most real APIs, in any language: the same questions (who is calling, is the input valid, what if
the database is slow or down, how do we know it still works) come back in every project.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the report's test compare the whole answer with `assert.deepEqual` instead of checking a few fields?
:::
- [ ] deepEqual is faster
- [x] It fails on any wrong value or type anywhere in the answer, including a hive count of 5 or a kg of "29.75"
- [ ] node:test requires it
:::explain
Field-by-field checks catch only what the author thought of. A full comparison against numbers worked out by hand
catches everything that differs, including mistakes nobody predicted.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which query keeps an apiary with no harvests that year in the report?
:::
- [ ] `apiaries JOIN hives JOIN harvests ... WHERE` the date is in the year
- [x] `apiaries LEFT JOIN hives LEFT JOIN harvests ON ... AND` the date is in the year
- [ ] `apiaries LEFT JOIN hives LEFT JOIN harvests ... WHERE` the date is in the year
:::explain
Only a LEFT JOIN keeps rows without a match, and only a condition in its ON keeps them after the join: a WHERE on the
right-hand table's columns turns the LEFT JOIN back into an inner join.
:::
:::

:::step{type=deep-dive title="Go deeper: where to go from here"}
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
