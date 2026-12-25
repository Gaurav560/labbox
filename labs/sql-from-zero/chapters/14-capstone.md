:::step{type=story title="The November report"}
It is the first of December. Safar's founders meet the investors on Friday, and they need two answers from November,
on one page each:

1. **How did every route do?** Trips run, seats sold, money earned, best route first.
2. **Who are our best customers?** The top five by money spent, with a rank, for a thank-you gift.

Nobody will tell you which tables to use or in what order. That is the capstone: you plan the query from the
question, build it in steps, check every step against the data, and finish with a result someone else can trust.
Everything you need is in this course: joins (5), totals (6), steps with `WITH` (7), ranks (8).

Reports built from thousands of facts are not new. In 1839, George Bradshaw in Manchester gathered the timetables of
Britain's young railways into one small book, the first of its kind. Your report has the same job: many facts from many
places, on one page that a busy person can use.

:::photo{src="/lesson-images/sql/bradshaw-1840.webp" alt="The worn brown cloth cover of a small book with a pale label reading Bradshaw's Railway Companion" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Bradshaw's_Railway_Comanion_-_1840_-_cover.webp"}
Bradshaw's Railway Companion, 1840.
:::

:::mission
Build November's route report and the top five customers, each as one query.
:::
:::

:::step{type=concept title="Plan the query before you write it"}
Experienced engineers do not start typing `SELECT`. They start with the **shape of the answer** and work backwards.

**1. One row per what?** The route report has one row per **route**. So, somewhere, a `GROUP BY` route, or a join to
`routes` that keeps one row each.

**2. Which columns, and where does each live?**

| Column | Lives in | How |
|---|---|---|
| route id | `routes` | as is |
| from city, to city | `cities`, twice | join on `from_city_id` and `to_city_id` |
| trips run in November | `trips` | count per route |
| confirmed bookings | `bookings` | count per route, through `trips` |
| revenue | `bookings.amount_paise` | sum per route, through `trips` |

**3. Where are the traps?** Two of them, both from earlier chapters:

- **Joins multiply rows** (chapter 5). After a join with the bookings, every trip stands there once per booking. Whoever
  counts the trips then, counts bookings. So trips and bookings must be totalled **separately**, each in its own step,
  and then joined to the routes.
- **Missing matches disappear, or become NULL** (chapters 5 and 4). An inner join drops a route with no confirmed
  bookings. A `LEFT JOIN` keeps it, with NULL where the numbers should be, and `COALESCE(..., 0)` turns that NULL into 0.

**4. Which rows count?** Confirmed bookings only, and November only: trips that leave on or after `'2026-11-01'` and before
`'2026-12-01'`. Write both limits. Safar has no trips in October today, and only trip 481 of chapter 10 in December, but a
report is run again next month, with more data.

**5. In what order?** Highest revenue first; equal revenues by route id, so the order is always the same.

Writing those five answers down takes two minutes, and it turns a scary query into three small ones.
:::

:::step{type=example title="Worked example: one row per bus kind"}
**First, the data.** You changed some of it in chapters 10 to 13, and the numbers in this chapter come from the original.
To see exactly the same ones, put the original data back. This throws away what you changed in Safar's tables, and leaves
your files as they are:

```bash
psql -f /workspace/restore.sql
```

(You do not have to. Check always compares your answer with the data as it is now.)

Now the method, on a smaller question: **for each kind of bus, how many buses are there, and how many confirmed bookings did
they have in November?** Open psql, and paste the whole query:

```bash run
psql
```

```sql
WITH kind_buses AS (
  SELECT kind, COUNT(*) AS buses
  FROM buses
  GROUP BY kind
),
kind_sales AS (
  SELECT bu.kind, COUNT(*) AS bookings
  FROM bookings b
  JOIN trips t ON t.id = b.trip_id
  JOIN buses bu ON bu.id = t.bus_id
  WHERE b.status = 'confirmed'
    AND t.departs_at >= '2026-11-01' AND t.departs_at < '2026-12-01'
  GROUP BY bu.kind
)
SELECT k.kind, k.buses, COALESCE(s.bookings, 0) AS bookings
FROM kind_buses k
LEFT JOIN kind_sales s ON s.kind = k.kind
ORDER BY bookings DESC, k.kind;
```

```text
     kind      | buses | bookings
---------------+-------+----------
 AC seater     |     5 |     3947
 AC sleeper    |     7 |     3507
 non-AC seater |     4 |     3010
(3 rows)
```

1. `kind_buses`: one row per kind, counting buses. No bookings involved, so nothing multiplies.
2. `kind_sales`: one row per kind, counting confirmed November bookings. A booking does not know its bus, so the way leads
   through its trip.
3. The main query joins the two steps on `kind`, one row each, with `LEFT JOIN` and `COALESCE`, so that a kind with no
   sales still appears, with 0.

Nobody writes this in one go. Each step answers one small question, and it runs on its own: copy what stands inside its
brackets, put a semicolon behind it, and look at the rows. Only when they are right, write the next step:

```sql
SELECT bu.kind, COUNT(*) AS bookings
FROM bookings b
JOIN trips t ON t.id = b.trip_id
JOIN buses bu ON bu.id = t.bus_id
WHERE b.status = 'confirmed'
  AND t.departs_at >= '2026-11-01' AND t.departs_at < '2026-12-01'
GROUP BY bu.kind;
```

```text
     kind      | bookings
---------------+----------
 non-AC seater |     3010
 AC seater     |     3947
 AC sleeper    |     3507
(3 rows)
```

Three rows, one per kind, in no special order (a step does not need one). It is ready. The route report has the same shape,
with routes instead of kinds, plus the two city names.
:::

:::step{type=predict title="Guess first"}
:::question
Route 8 ran 30 trips in November and sold 910 seats. You join `trips` to the confirmed bookings, and then count the trips
of each route with `COUNT(*)`. What do you get for route 8?
:::
- [ ] 30
- [x] 910
- [ ] 940
:::explain
After the join there is one row for each booking, and `COUNT(*)` counts rows. That is why the report counts the trips in a
step of their own. (`COUNT(DISTINCT t.id)` after this join does not help. It gives 26, because four of the thirty trips
sold no seat, and the inner join has dropped them.)
:::
:::

:::step{type=task task=monthly_report title="Your turn: the route report"}
In `14-capstone/q1.sql`, build **November's route report**: one row for every route that ran in November, with these columns
and these names:

| Column | Meaning |
|---|---|
| `id` | the route's id |
| `from_city`, `to_city` | the two city names |
| `trips` | trips the route ran in November |
| `bookings` | confirmed bookings on those trips (0 if none) |
| `revenue_paise` | the money of those confirmed bookings (0 if none) |

Highest revenue first, and equal revenues by route id. Build it in three stages, and run each one on its own before you go
on:

1. **The trips of each route.** A step with one row per route: its id, and how many trips it ran in November. On its own it
   gives 16 rows, with 30 trips in each.
2. **The sales of each route.** A second step with one row per route: how many confirmed bookings its November trips have,
   and how much money they brought. A booking does not know its route. Which table knows it? On its own this step gives 16
   rows too, and route 8 has 910 bookings.
3. **The report.** Start from `routes`. Fetch the names of the two cities, as in chapter 5, and join your two steps. One of
   the two steps may have no row for a route. Which one, and which join keeps the route all the same? The columns from that
   step need a 0 where there is nothing.

```bash run
cd /workspace/14-capstone && psql -f q1.sql
```

```text
 id | from_city |  to_city  | trips | bookings | revenue_paise
----+-----------+-----------+-------+----------+---------------
 16 | Bengaluru | Pune      |    30 |      498 |      92030400
  8 | Panaji    | Mumbai    |    30 |      910 |      85904000
 10 | Nagpur    | Pune      |    30 |      680 |      77248000
 11 | Pune      | Hyderabad |    30 |      809 |      72486400
 15 | Pune      | Bengaluru |    30 |      750 |      69300000
 12 | Hyderabad | Pune      |    30 |      509 |      62708800
  9 | Pune      | Nagpur    |    30 |      393 |      61386600
  5 | Pune      | Panaji    |    30 |      793 |      57096000
  7 | Mumbai    | Panaji    |    30 |      820 |      53218000
 14 | Chennai   | Bengaluru |    30 |      659 |      50743000
  6 | Panaji    | Pune      |    30 |      458 |      45342000
 13 | Bengaluru | Chennai   |    30 |      817 |      31454500
  3 | Pune      | Kolhapur  |    30 |      441 |      22314600
  2 | Mumbai    | Pune      |    30 |      755 |      18120000
  1 | Pune      | Mumbai    |    30 |      549 |      18117000
  4 | Kolhapur  | Pune      |    30 |      623 |      15761900
(16 rows)
```

Route 16, Bengaluru to Pune, comes first. It sold far fewer seats than route 8, but it is a longer and dearer trip.

The usual slips:

- **One big join, then `COUNT(*)` for the trips.** The `trips` column then counts bookings: 498 for route 16 instead of 30.
  Check says so.
- **Adding up `fare_paise`.** It is close at hand, in `trips`. But it is the price of the trip, and the report asks for what
  was paid (chapter 13). Today the two are equal for every booking, so Check lets one passenger pay more for a moment.
- **Only one limit for the date, or a limit in only one of the steps.** To find out, Check puts a trip on 31 October and one
  on 5 December on sale for a moment, runs your query, and takes them back. Then it tries midnight on 1 December, which `<=` and
  `BETWEEN` let in, and a trip in November of another year.
- **An inner join to the sales.** Every route sold seats this November, so you cannot see this mistake yet. Check adds a
  route that ran and sold nothing, only for a moment, and it has to stand in your report with 0 and 0.
- **A `LEFT JOIN` to the trips as well.** Then a route that did not run in November would be in the report, with no trips. The report
  has one row for every route that ran.
- **No route id in the `ORDER BY`.** No two routes earned the same this November, so you cannot see this one either. Check adds a few
  routes that earned 0, and then the id has to decide.

Press **Check**.
:::

:::step{type=concept title="Ranks with ties, honestly"}
The second page wants the top five customers with a rank. Chapter 8 gave you three ways to number rows, and here the
choice matters, because Safar's data has a real tie. This is the answer that the page should show:

```text
     name     | trips | spent_paise | rank
--------------+-------+-------------+------
 Vikram Bose  |    13 |     1460500 |    1
 Zoya Reddy   |    15 |     1343700 |    2
 Priya Shaikh |    13 |     1223600 |    3
 Vikram Reddy |    12 |     1121300 |    4
 Rohan Khan   |     9 |     1121300 |    4
(5 rows)
```

Vikram Reddy and Rohan Khan spent exactly the same, Rs 11,213. `RANK()` gives them both 4th place, which is the
honest answer: neither is ahead. `ROW_NUMBER()` would call one of them 5th, and leave it to chance which one. We tried it on
two versions of Postgres: one put Rohan Khan 4th, the other Vikram Reddy.

Notice too: Zoya Reddy took the most trips (15), but Vikram Bose spent the most. "Best customer" depends on what you
measure, and a good report says which.

One more decision hides in "top five": `LIMIT 5` cuts after five rows, whatever stands in them. Had a sixth customer spent
Rs 11,213 as well, the cut would have gone right through the tie. Here the sixth, Farhan Sharma, spent Rs 11,047, so it is
clear. But the order of equal rows must still be fixed, here by the passenger's id, or the same report can look different
tomorrow.
:::

:::step{type=task task=top_passengers title="Your turn: the five best customers"}
In `14-capstone/q2.sql`, return **Safar's five best customers by confirmed spend**, with these columns and these names:

| Column | Meaning |
|---|---|
| `name` | the passenger's name |
| `trips` | their confirmed bookings |
| `spent_paise` | the total of their confirmed `amount_paise` |
| `rank` | `RANK()` by spend, 1 = spent the most |

Most first, equal spends by passenger id, five rows.

In chapter 8 you saw the kinds of bus ranked by their seats: groups, a total for each group, and a rank over that total.
That is your model. Three questions lead from there to here:

1. **One row per what?** 34 passengers are called Vikram Bose, so a name alone does not keep people apart. What do you have
   to group by?
2. **Which bookings count?** And in which part of the query does a condition on single bookings belong?
3. **Which order?** One `ORDER BY` decides the ranks, another one the order of the rows. The second needs one more rule, for
   customers who spent the same.

```bash run
cd /workspace/14-capstone && psql -f q2.sql
```

You should see the five rows of the last step.

The usual slips:

- **`ROW_NUMBER()` instead of `RANK()`.** One of the two 4th places becomes a 5th, and Check asks for the same rank.
- **Grouped by the name alone.** Then everybody who shares a name becomes one customer. In first place stands Rohan
  Kulkarni, with 208 trips.
- **No second rule in the last `ORDER BY`.** The rows may look right today, and Check says `only by luck`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Next month one route runs its trips but sells no seat. Your report then shows 15 routes instead of 16. What is the most
likely bug?
:::
- [x] An inner join between the routes and the sales step
- [ ] `COUNT(*)` where a `SUM` was needed
- [ ] An `ORDER BY` with the wrong column
:::explain
A route that sold nothing has no row in the sales step, and an inner join drops it. A `LEFT JOIN` keeps it, and `COALESCE`
writes the 0. Rows that silently disappear are almost always an inner join where a left join was needed. So count your rows
against what you know (16 routes) before you trust a report.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two customers spent the same amount and are 4th and 5th by spend. Which ranking is fair to both?
:::
- [ ] `ROW_NUMBER()`: one is 4th, and the other is 5th
- [ ] `ROW_NUMBER()` with the id as a second rule: the lower id is 4th
- [x] `RANK()`: both are 4th
:::explain
`RANK()` gives equal values the same rank. `ROW_NUMBER()` must pick an order, which says one is ahead when neither is. A
second rule makes that order the same every time, but not fairer.
:::
:::

:::step{type=deep-dive title="Go deeper: where to go from here"}
You can now read, change, protect, design and speed up a real relational database. A few directions for later:

**Postgres features worth knowing.** JSON columns (`jsonb`) for flexible data with indexes; full-text search; arrays;
`generate_series` for calendars (Safar's own data was made with it); extensions such as PostGIS for maps.

**Running a database.** Accounts for people and programs, and what each of them may read and change (`GRANT`); backups and
point-in-time recovery; replication to a standby; connection pooling (PgBouncer); `VACUUM`, and why Postgres needs it;
finding slow queries with `pg_stat_statements`. The course "Postgres on call" is about exactly these, one incident after the
other.

**SQL from code.** Every language talks to databases through a driver (psycopg in Python, JDBC in Java, pg in Node). Suppose
a program glues what a visitor types into its query: `SELECT COUNT(*) FROM passengers WHERE name = '`, then the name, then
`'`. Now a visitor types `x' OR 'a' = 'a`. This is what the database gets:

```sql
SELECT COUNT(*) FROM passengers WHERE name = 'x' OR 'a' = 'a';
```

```text
 count
-------
  2000
(1 row)
```

Nobody is called x, and still all 2,000 passengers are in the answer, because `'a' = 'a'` is true for every row. The visitor
has written a piece of your query. This attack is called **SQL injection**. The cure is to pass values as **parameters**: the
program sends `WHERE name = $1`, and the name beside it. Then the name is only a value, whatever stands in it. You build
exactly this, in a real program, in the course "Express, a real API".

Frameworks such as Spring Data or Django build queries for you, but the SQL they run is exactly what you now understand, and
when they are slow, `EXPLAIN` still tells you why.

**Analytics.** The same SQL powers data warehouses (BigQuery, Snowflake, Redshift, DuckDB), where window functions
and CTEs are everyday tools. The running total of chapter 8 is the rising line in many a dashboard.
:::

:::step{type=recap}
You can now:

- plan a query from the shape of its answer: one row per what, which columns from where, which traps, which rows,
  which order;
- build a report in steps with `WITH`, totalling each side separately to avoid multiplied rows;
- keep rows without matches with `LEFT JOIN` and `COALESCE`, and check row counts against what you know;
- rank fairly with `RANK()`, and make `LIMIT` cuts the same every time.

You have finished SQL from zero: from your first `SELECT` to normalised tables, transactions and indexes you measured
yourself. Well done.

:::photo{src="/lesson-images/sql/sql-14-notes.webp" alt="Handwritten notes about the report: 1. one row per what?; 2. which columns, from where?; 3. traps: multiplied rows, NULLs; build it step by step: WITH; RANK is fair to ties" ai="true"}
One page of notes for this chapter.
:::
:::
