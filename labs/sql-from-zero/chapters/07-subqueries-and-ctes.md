:::step{type=story title="Which trips cost more than average?"}
The pricing team asks a question that sounds simple: "Which trips cost more than the average fare?" Try to write
it with what you know. `WHERE fare_paise > AVG(fare_paise)`? Postgres refuses, with
`aggregate functions are not allowed in WHERE`: `WHERE` runs before any totals exist (chapter 6's running order).

The answer needs **two steps**: first work out the average, then compare every trip with it. SQL lets you put a
whole query inside another one, as a **subquery**, and lets you give a step a name, with `WITH`, so a long
question reads like a short recipe. This chapter is about building answers in steps.

:::mission
Find the routes longer than average, and count the trips that were at least 90% full.
:::
:::

:::step{type=concept title="A query inside a query"}
Open psql. First, the average on its own:

```bash run
psql
```

```sql
SELECT AVG(fare_paise) FROM trips;
```

```text
        avg
--------------------
 83656.250000000000
(1 row)
```

A query that returns exactly **one value** (one row, one column) can be used anywhere a single value can, inside
brackets. That is a **subquery**:

```sql
SELECT id, fare_paise FROM trips
WHERE fare_paise > (SELECT AVG(fare_paise) FROM trips)
ORDER BY id LIMIT 4;
```

```text
 id | fare_paise
----+------------
  6 |      99000
  8 |      94400
  9 |     156200
 10 |     113600
(4 rows)
```

Postgres runs the inner query first (the average, Rs 836.56), then uses its answer in the outer `WHERE`, exactly
as if you had typed `83656.25` there yourself. But unlike a typed number, it is always up to date.

The brackets matter. Without them, Postgres does not see a subquery:

```sql
SELECT id FROM trips WHERE fare_paise > SELECT AVG(fare_paise) FROM trips;
```

```text
ERROR:  syntax error at or near "SELECT"
LINE 1: SELECT id FROM trips WHERE fare_paise > SELECT AVG(fare_pais...
                                                ^
```

A subquery can also return a **list** of values, for `IN`. The names of the passengers who booked seats 1 to 3 on trip 42:

```sql
SELECT name FROM passengers
WHERE id IN (SELECT passenger_id FROM bookings WHERE trip_id = 42 AND seat_no <= 3)
ORDER BY name;
```

```text
    name
-------------
 Pooja Rao
 Sana Pillai
 Zoya Rao
(3 rows)
```

**Check yourself:** could you write that last question as a join instead? (Yes: join `passengers` to `bookings`.
Many questions can be written both ways; use whichever reads more clearly.)
:::

:::step{type=example title="Worked example: a subquery as a table"}
A subquery can also stand in for a whole **table**, in `FROM`. How many confirmed bookings does a trip have, on
average? That is an average of counts, two levels of totals:

```sql
SELECT AVG(n)
FROM (
  SELECT trip_id, COUNT(*) AS n
  FROM bookings
  WHERE status = 'confirmed'
  GROUP BY trip_id
) AS per_trip;
```

```text
         avg
---------------------
 32.2962962962962963
(1 row)
```

1. The inner query makes a small table: one row per trip, with its count `n`.
2. `AS per_trip` gives that table a name. Postgres before version 16 insisted on one, and MySQL still does, so make it a
   habit.
3. The outer query averages the counts: about 32 confirmed bookings per trip that has any.

A subquery can even refer to the outer query's row. "Passengers for whom no booking exists":

```sql
SELECT COUNT(*)
FROM passengers p
WHERE NOT EXISTS (SELECT 1 FROM bookings b WHERE b.passenger_id = p.id);
```

```text
 count
-------
     3
(1 row)
```

These are the same three passengers that chapter 5 found with a `LEFT JOIN`. `p.id` inside the brackets is the passenger
of the outer query, so the question is asked again for each of them. `EXISTS` is true when the subquery returns at least
one row. `SELECT 1` is a convention: only "is there a row?" matters, not what is in it.

You may also meet `WHERE id NOT IN (SELECT passenger_id FROM bookings)`. Here it gives the same three, because `passenger_id`
is never empty. But if a single NULL gets into such a list, the answer is suddenly nobody at all (chapter 4). `NOT EXISTS`
does not have this trap, so make it your habit.
:::

:::step{type=predict title="Guess first"}
:::question
A subquery used as `WHERE fare_paise > (SELECT ...)` accidentally returns **two** rows. What happens?
:::
- [x] An error: `>` cannot compare with two values
- [ ] Postgres takes the first of the two rows and ignores the other
- [ ] Postgres compares with both, and keeps a trip that is above either
:::explain
`>` needs one value on each side, so Postgres stops with `more than one row returned by a subquery used as an
expression`. For a list of values, use `IN` (or `> ALL (...)`, `> ANY (...)`).
:::
:::

:::step{type=task task=above_average title="Your turn: longer than average"}
In `07-subqueries-and-ctes/q1.sql`, list the **routes that are longer than the average route**: their `id` and
`distance_km`, ordered by id.

This is the question about the fares, asked about another table. Build it from the inside out:

1. Write the inner query first, and run it alone: how long is the average route? You should get 485 km.
2. Then write the outer query around it, and put the inner one in brackets where a number would stand.

You should see eight routes: 7 and 8 (590 km), 9 and 10 (710), 11 and 12 (560), 15 and 16 (840).

```bash run
cd /workspace/07-subqueries-and-ctes && psql -f q1.sql
```

The usual slips:

- **Typing 485 instead of the subquery.** It gives the same eight rows today, but the answer goes stale on the day a route
  is added. Check adds a very long route for a moment, and then your list no longer follows.
- **No brackets around the inner query**: `syntax error at or near "SELECT"`, as above.

Press **Check**.
:::

:::step{type=concept title="WITH: giving each step a name"}
Subqueries inside subqueries get hard to read quickly. A **common table expression**, or **CTE**, does the same
job with a name, written first, with `WITH`. Which passengers are Safar's most loyal, with ten or more confirmed
trips?

```sql
WITH loyal AS (
  SELECT passenger_id, COUNT(*) AS trips
  FROM bookings
  WHERE status = 'confirmed'
  GROUP BY passenger_id
)
SELECT COUNT(*) AS passengers, MAX(trips) AS most
FROM loyal
WHERE trips >= 10;
```

```text
 passengers | most
------------+------
         79 |   15
(1 row)
```

Read it top to bottom like a recipe:

1. `WITH loyal AS (...)`: first, make a temporary table called `loyal`: one row per passenger with their trip
   count. It exists only while this query runs.
2. The main query uses `loyal` like any table: 79 passengers have ten or more trips; the most loyal has 15.

And because `loyal` is a table, you can join it. The same step again, now with the names of the top three:

```sql
WITH loyal AS (
  SELECT passenger_id, COUNT(*) AS trips
  FROM bookings
  WHERE status = 'confirmed'
  GROUP BY passenger_id
)
SELECT p.name, l.trips
FROM loyal l
JOIN passengers p ON p.id = l.passenger_id
ORDER BY l.trips DESC, p.id
LIMIT 3;
```

```text
     name     | trips
--------------+-------
 Zoya Reddy   |    15
 Ishaan Joshi |    13
 Priya Shaikh |    13
(3 rows)
```

A `WITH` can define several steps, separated by commas, each one able to use the ones before it. Long reports become a
list of small, named, readable steps.

**A step that counts the zeros too.** `loyal` has no row for a passenger without a confirmed booking. Often that is fine.
But sometimes 0 is an answer too, and then the step has to be written with care. How many long routes, over 500 km, leave
from each city?

```sql
SELECT c.name, COUNT(r.id) AS long_routes
FROM cities c
LEFT JOIN routes r ON r.from_city_id = c.id AND r.distance_km > 500
GROUP BY c.id, c.name
ORDER BY c.id;
```

```text
   name    | long_routes
-----------+-------------
 Pune      |           3
 Mumbai    |           1
 Nagpur    |           1
 Kolhapur  |           0
 Panaji    |           1
 Bengaluru |           1
 Hyderabad |           1
 Chennai   |           0
(8 rows)
```

Kolhapur and Chennai have no long route, and they are in the answer with a 0. Three decisions made that happen:

1. `LEFT JOIN` keeps every city, with NULLs on the route's side when no route matches (chapter 5).
2. The condition `r.distance_km > 500` stands in the `ON`, so it only decides **which routes match**. In a `WHERE`, it
   would be tested on Kolhapur's row too. There it compares with NULL, which is not true, and Kolhapur would be gone.
3. `COUNT(r.id)`, not `COUNT(*)`. Kolhapur has one row after the join, the one with the NULLs. `COUNT(*)` would count it,
   and say 1. `COUNT(r.id)` counts only the routes that are really there (chapter 4).
:::

:::step{type=task task=almost_full title="Your turn: the almost full trips"}
Safar's planners want to know how often buses nearly sell out. In `07-subqueries-and-ctes/q2.sql`, return **how
many trips were at least 90% full**: one number. A trip is at least 90% full when its confirmed bookings are at least
`0.9 *` the seats of its bus.

That is a question in two steps, so write it with `WITH`:

1. **A step with one row for every trip**: the trip's id, the seats of its bus, and the number of its confirmed bookings,
   with a 0 for a trip that has none. The cities and their long routes are your model. The seats are in `buses`, so this
   step needs one more join, a plain one. Group by the trip's id and the seats.
2. **The main query** counts the rows of that step that pass the 90% test.

Do not write it all at once. Put a small main query under the first step: `SELECT * FROM` its name, sorted by the trip's
id, with `LIMIT 5`. Look at what the step holds: trip 1 has 0 confirmed bookings, and trip 2 has 32. When that is right,
write the real main query.

The answer is 131.

```bash run
cd /workspace/07-subqueries-and-ctes && psql -f q2.sql
```

The usual slips:

- **No condition on the status.** Counting cancelled seats too makes the buses look fuller than they were: 324 trips.
- **A division, `confirmed / seats >= 0.9`.** Both are whole numbers, so 28 / 30 gives 0 (chapter 3), and only the
  completely full trips are left: 2. Multiply the seats by 0.9 instead.
- **`>` instead of `>=`**: 73 trips. "At least 90%" includes a bus that is exactly 90% full.

(You may also get 131 with the status in a `WHERE`, or with `COUNT(*)`. For this question both are harmless, because an
empty bus is never 90% full. For the question "which trips have no confirmed booking?" both give a wrong answer.)

Press **Check**.
:::

:::step{type=concept title="UNION, INTERSECT and EXCEPT: two results in one"}
A join puts two tables **side by side**: the rows get more columns. Sometimes you want two results **one below the other**
instead. A report about the buses, with a line for the whole fleet at the end, is made of two queries: one total per kind, and
one total of everything. `UNION ALL` between them puts the rows of the second under the rows of the first:

```sql
SELECT kind, COUNT(*) AS buses, SUM(seats) AS seats FROM buses GROUP BY kind
UNION ALL
SELECT 'all buses', COUNT(*), SUM(seats) FROM buses
ORDER BY buses;
```

```text
     kind      | buses | seats
---------------+-------+-------
 non-AC seater |     4 |   180
 AC seater     |     5 |   200
 AC sleeper    |     7 |   210
 all buses     |    16 |   590
(4 rows)
```

Three rules make the two fit together:

1. Both queries return the **same number of columns**, with the same kind of value in each place: text under text, numbers under
   numbers.
2. The **names** of the columns come from the first query.
3. There is **one `ORDER BY`**, at the very end, and it sorts the whole result.

`UNION` without `ALL` does one thing more: it throws repeated rows away. Which cities have a very long route, over 700 km, at
either end? A route has its cities in two columns, so ask twice and put the answers together:

```sql
SELECT from_city_id AS city_id FROM routes WHERE distance_km > 700
UNION
SELECT to_city_id FROM routes WHERE distance_km > 700
ORDER BY city_id;
```

```text
 city_id
---------
       1
       3
       6
(3 rows)
```

Pune, Nagpur and Bengaluru, each of them once. Write `UNION ALL` there and run it again: 8 rows, because Pune is an end of all
four long routes. Throwing repeats away is extra work for the database, so use `UNION ALL` when you know that there are none, or
when you want to see them.

Two more words **compare** the rows of two queries. `INTERSECT` keeps what is in **both**. Trip 42 goes from Nagpur to Pune.
Which of its passengers also have a seat the other way, on route 9 from Pune to Nagpur?

```sql
SELECT passenger_id FROM bookings WHERE trip_id = 42 AND status = 'confirmed'
INTERSECT
SELECT b.passenger_id FROM bookings b JOIN trips t ON t.id = b.trip_id
WHERE t.route_id = 9 AND b.status = 'confirmed'
ORDER BY passenger_id;
```

```text
 passenger_id
--------------
          346
          415
          494
          564
         1804
         1863
(6 rows)
```

And `EXCEPT` keeps what the first query has and the second has **not**. All passengers, except those with a booking:

```sql
SELECT id FROM passengers
EXCEPT
SELECT passenger_id FROM bookings
ORDER BY id;
```

```text
  id
------
  304
 1075
 1123
(3 rows)
```

The three from chapter 5 again. You now know three ways to them: `LEFT JOIN` with `IS NULL`, `NOT EXISTS`, and `EXCEPT`. The
last one is the shortest, but it can only show the columns that both queries have, so it gives ids and no names.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why can't you write `WHERE fare_paise > AVG(fare_paise)`?
:::
- [ ] `AVG` works only on whole numbers
- [ ] `AVG` may stand only in the `SELECT` part
- [x] `WHERE` looks at one row at a time, before any totals exist
:::explain
The average needs its own step: a subquery in brackets, or a CTE. (`AVG` itself is not the problem. It works on every kind
of number, and you may use it in `HAVING` and `ORDER BY` too, where the groups are ready.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In a LEFT JOIN from trips to bookings, where should `b.status = 'confirmed'` go so that trips with no confirmed
bookings still appear with a count of 0?
:::
- [ ] In the `WHERE`, so that it filters the finished rows
- [x] In the `ON`, so that it only decides which bookings match
- [ ] In either of the two, because the result is the same
:::explain
A `WHERE` on the right table's column throws away the rows where it is NULL, quietly turning the LEFT JOIN back
into an inner join. In the `ON`, it only limits which bookings match, and every trip stays.
:::
:::

:::step{type=deep-dive title="Go deeper: CTEs in Postgres, recursive queries, and the median"}
**CTEs are not slower any more.** Older Postgres versions always ran a CTE completely before the main query, which could
be slow. Since Postgres 12, a simple CTE used once is folded into the main query and optimised together with it.
`WITH x AS MATERIALIZED (...)` forces the old behaviour when you want it.

**Recursive CTEs.** `WITH RECURSIVE` lets a step refer to itself. That is how SQL walks along a chain of unknown length: an
employee, her manager, the manager's manager, and so on. Or this: which cities can you reach from Pune, when you may change
buses, and with how many rides?

```sql
WITH RECURSIVE reach AS (
  SELECT 1 AS city_id, 0 AS rides
  UNION
  SELECT r.to_city_id, reach.rides + 1
  FROM reach JOIN routes r ON r.from_city_id = reach.city_id
  WHERE reach.rides < 3
)
SELECT c.name, MIN(reach.rides) AS rides
FROM reach JOIN cities c ON c.id = reach.city_id
GROUP BY c.name
ORDER BY rides, c.name;
```

```text
   name    | rides
-----------+-------
 Pune      |     0
 Bengaluru |     1
 Hyderabad |     1
 Kolhapur  |     1
 Mumbai    |     1
 Nagpur    |     1
 Panaji    |     1
 Chennai   |     2
(8 rows)
```

The first `SELECT` is the start: Pune, city 1, with 0 rides. The second one reads from `reach` itself. It takes the cities of
the last round and adds those that are one ride further, and Postgres repeats that until a round brings nothing new. Here
`rides < 3` ends it, or it would go from Pune to Mumbai and back for ever. The answer shows that Chennai has no direct bus
from Pune: it takes two rides.

**Look closely at Safar's data.** The average of 32 bookings was only over trips that have confirmed bookings. Count the
trips that have **no** bookings at all, with the `LEFT JOIN` of chapter 5, and you find 156 of the 480. Now compare the
bookings of the other 324 with the seats of their bus: every one of them sold every seat. (Some of those seats were
cancelled later.) No real bus company looks like that. Safar's data was made by a script, and the script fills a bus
completely or not at all. When you meet such a pattern in real data, ask where the data comes from before you trust it.

An average hides such a thing. So put the **median** beside it: sort all the values, and take the one in the middle. In
Postgres that is `percentile_cont(0.5)`, and what to sort by stands behind `WITHIN GROUP`:

```sql
WITH per_trip AS (
  SELECT t.id, COUNT(b.id) AS sold
  FROM trips t
  LEFT JOIN bookings b ON b.trip_id = t.id AND b.status = 'confirmed'
  GROUP BY t.id
)
SELECT round(AVG(sold), 1) AS average,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY sold) AS median
FROM per_trip;
```

```text
 average | median
---------+--------
    21.8 |     27
(1 row)
```

The empty trips pull the average down to 21.8 seats, while the trip in the middle sold 27. When the two numbers are far
apart, look at the rows behind them before you report either.
:::

:::step{type=recap}
You can now:

- use a subquery as one value (in brackets), as a list (with `IN`), or as a table (in `FROM`, with a name);
- test whether related rows exist with `EXISTS` and `NOT EXISTS`;
- build an answer in named steps with `WITH`, and join a CTE like any table;
- keep a LEFT JOIN a left join, by putting conditions on the right table in its `ON`;
- put the rows of two queries together with `UNION ALL` and `UNION`, and compare them with `INTERSECT` and `EXCEPT`.

Next, chapter 8: window functions, for ranks and running totals.

:::photo{src="/lesson-images/sql/sql-07-notes.webp" alt="Handwritten notes about subqueries and ctes: ( SELECT AVG(...) ) = one value; IN ( SELECT ... ) = a list; WITH step AS ( ... ); EXISTS / NOT EXISTS; LEFT JOIN rules go in ON" ai="true"}
One page of notes for this chapter.
:::
:::
