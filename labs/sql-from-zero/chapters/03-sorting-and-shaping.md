:::step{type=story title="Which are Safar's longest routes?"}
The marketing team is planning a "long journeys" campaign and asks: "What are our three longest routes?" You know
how to get rows out of a table. But the question is about **order** ("longest") and **how many** ("three"), and
you will soon want results shaped in other ways too: each value only once, a fare in rupees instead of paise, a
label like "long" or "short".

This chapter covers the parts of a query that shape its result: `ORDER BY` to sort, `LIMIT` to keep the top few,
`DISTINCT` to remove repeats, and expressions and `CASE` to compute new columns. Together with `WHERE`, they answer
many of the questions people ask a database every day. (Each such part of a query, `WHERE ...` or `ORDER BY ...`, is
called a **clause**.)

:::mission
Find the three longest routes, with equally long ones in a fixed order, and list every bus operator exactly once.
:::
:::

:::step{type=concept title="ORDER BY: sorting, and breaking ties"}
`ORDER BY` sorts the result by one or more columns. Smallest first is the default (`ASC`, for "ascending"). Add `DESC`
("descending") for largest first. Open psql, and ask for the five biggest buses:

```bash run
psql
```

```sql
SELECT id, seats FROM buses ORDER BY seats DESC LIMIT 5;
```

```text
 id | seats
----+-------
 15 |    45
  7 |    45
  4 |    45
 13 |    45
  5 |    40
(5 rows)
```

The seats go down from 45, as they should. Now look at the ids: 15, 7, 4, 13. These four buses all have 45 seats, and
they came back in no order that you can explain (yours may even stand in another order). When rows are **equal** in the
column you sort by, SQL promises nothing about their order. The database returns them in the order that is handiest for
it that day.

The last row is worse. Safar has five buses with 40 seats, and only one place was left in the list. Which of the five
gets it? You did not say, so that is luck too.

The fix is a **tie-breaker**: a second column to sort by, which is used only when the first one is equal. It stands after
a comma:

```sql
SELECT id, seats FROM buses ORDER BY seats DESC, id LIMIT 5;
```

```text
 id | seats
----+-------
  4 |    45
  7 |    45
 13 |    45
 15 |    45
  2 |    40
(5 rows)
```

Now the order is fully decided: most seats first, and among buses with the same number of seats, the lowest id first. The
same query gives the same answer every time.

Each column in `ORDER BY` has its own direction. `ORDER BY seats DESC, id` means "seats from high to low, then id from
low to high", because `DESC` belongs only to the column right in front of it. In the same way, `ORDER BY operator, seats
DESC` sorts the operators from A to Z, and within each operator the biggest buses first.

**Check yourself:** why does a tie-breaker matter most together with `LIMIT`? (Because `LIMIT` cuts the list. Without a
tie-breaker, luck decides **which** of the equal rows are kept.)
:::

:::step{type=example title="Worked example: pages of results"}
Apps rarely show all results at once. They show a page, say passengers 11 to 15. `LIMIT` takes a number of rows;
`OFFSET` skips some first:

```sql
SELECT id, name
FROM passengers
ORDER BY id
LIMIT 5 OFFSET 10;
```

```text
 id |      name
----+----------------
 11 | Neel Patil
 12 | Priya Shaikh
 13 | Rohan Kulkarni
 14 | Pooja Reddy
 15 | Dev Sharma
(5 rows)
```

1. `ORDER BY id`: a fixed order first. Pages without a fixed order can repeat or skip rows.
2. `OFFSET 10`: skip the first ten rows (page 1 and page 2, at 5 a page).
3. `LIMIT 5`: then keep five: page 3.

For page `p` with `n` rows a page, the offset is `(p - 1) * n`. (On huge tables, big offsets get slow, because the
database still walks through every skipped row; the deep dive shows what teams do instead.)
:::

:::step{type=predict title="Guess first"}
:::question
`SELECT status FROM bookings` returns 12,005 rows. What does `SELECT DISTINCT status FROM bookings` return?
:::
- [ ] 12,005 rows, sorted by status
- [ ] One row with one number: how many different statuses there are
- [x] Two rows, one for each different status
:::explain
`DISTINCT` removes repeated rows from the result, so each different value appears once: `confirmed` and
`cancelled`. To **count** them you would write `COUNT(DISTINCT status)`.
:::
:::

:::step{type=try title="See it: DISTINCT"}
Look at a few statuses as they stand in the table, then at the distinct ones:

```sql
SELECT status FROM bookings LIMIT 5;
```

```text
  status
-----------
 cancelled
 cancelled
 confirmed
 confirmed
 confirmed
(5 rows)
```

```sql
SELECT DISTINCT status FROM bookings;
```

```text
  status
-----------
 confirmed
 cancelled
(2 rows)
```

Exactly two values exist, in small letters. This is the habit that would have saved you from chapter 2's
`'Confirmed'` trap: before filtering on a text column, look at its distinct values.

`DISTINCT` removes repeats, and that is all it promises. The order of what is left is up to the database, so add an
`ORDER BY` when you want one. Here are the states in which Safar has cities:

```sql
SELECT DISTINCT state FROM cities ORDER BY state;
```

```text
    state
-------------
 Goa
 Karnataka
 Maharashtra
 Tamil Nadu
 Telangana
(5 rows)
```

Eight cities, five states: Maharashtra has four of the cities, and stands in the answer once. Without a direction,
`ORDER BY` sorts text from A to Z.

`DISTINCT` works on whole rows. With two columns, it removes only the rows in which **both** repeat:

```sql
SELECT DISTINCT kind, seats FROM buses ORDER BY kind;
```

```text
     kind      | seats
---------------+-------
 AC seater     |    40
 AC sleeper    |    30
 non-AC seater |    45
(3 rows)
```

Sixteen buses, but only three different pairs. So every bus of one kind has the same number of seats.
:::

:::step{type=task task=longest_routes title="Your turn: the three longest routes"}
Answer the marketing team. In `03-sorting-and-shaping/q1.sql`, return the **three longest routes**: their `id` and
`distance_km`, longest first. When two routes are equally long, the lower id comes first.

The biggest buses in the concept step are your model. This is another table with another column to sort by, and the
questions to ask yourself are the same:

1. Which table, and which two columns of it?
2. What is the first rule of the order, and in which direction? What is the second rule, for equal distances?
3. How many rows should be left?

You are done when you see routes 15 and 16 (840 km each) and then route 9 (710 km).

```bash run
cd /workspace/03-sorting-and-shaping && psql -f q1.sql
```

(As before: this is a command for the terminal, so leave psql first with `\q`, or run it in a second terminal.)

The usual slips:

- **No tie-breaker.** Routes 9 and 10 are both 710 km long. When we left the second rule out, route 10 came third. Check
  names the two routes and asks for the second rule.
- **Forgetting `DESC`** gives short routes (150, 150 and 230 km), and Check says so.
- **`DESC` after both columns.** `DESC` on the id as well puts route 16 before 15 and picks route 10: the higher id first.

Press **Check**.
:::

:::step{type=concept title="New columns: expressions, AS and CASE"}
Between `SELECT` and `FROM` you can write more than column names. You can **compute**: arithmetic, functions, labels.
Fares are stored in paise, and customers think in rupees. There are 100 paise in a rupee, and `/` divides:

```sql
SELECT id, fare_paise, fare_paise / 100 AS fare_rupees FROM trips ORDER BY id LIMIT 3;
```

```text
 id | fare_paise | fare_rupees
----+------------+-------------
  1 |      33000 |         330
  2 |      24000 |         240
  3 |      50600 |         506
(3 rows)
```

`AS fare_rupees` names the new column. Without it, Postgres would call it `?column?`. Nothing in the table changed: the
computed column exists only in this answer. (`+` adds, `-` subtracts and `*` multiplies.)

One trap with division: dividing a whole number by a whole number **throws away the fraction**. You can try such things
without any table, because a `SELECT` may stand alone:

```sql
SELECT 7 / 2 AS whole, 7 / 2.0 AS exact, round(7 / 2.0, 1) AS rounded;
```

```text
 whole |       exact        | rounded
-------+--------------------+---------
     3 | 3.5000000000000000 |     3.5
(1 row)
```

`7 / 2` is 3, not 3.5. Write one side as a decimal number (`2.0`) to keep the fraction, and use `round(value, places)` to
tidy it. (Safar's fares divide cleanly only because every fare in the data you start with is a whole number of rupees: we
counted, and no trip has paise left over.)

**CASE** turns values into labels: "when this is true, write that". It tries each `WHEN` from top to bottom, and uses the
first one that is true. `END` closes it:

```sql
SELECT id, distance_km,
  CASE WHEN distance_km < 300 THEN 'short'
       WHEN distance_km < 600 THEN 'medium'
       ELSE 'long' END AS length
FROM routes ORDER BY id LIMIT 6;
```

```text
 id | distance_km | length
----+-------------+--------
  1 |         150 | short
  2 |         150 | short
  3 |         230 | short
  4 |         230 | short
  5 |         450 | medium
  6 |         450 | medium
(6 rows)
```

Route 5 is 450 km: not under 300, but under 600, so `medium`. A route for which no `WHEN` is true gets the word after
`ELSE`. To see one, take `LIMIT 6` away and look at route 9.
:::

:::step{type=task task=distinct_operators title="Your turn: every operator, once"}
Safar works with several bus operators (the companies that own the buses), and each of them runs several buses. In
`03-sorting-and-shaping/q2.sql`, list **every operator's name exactly once**, from A to Z.

The list of states is your model. Two questions remain:

1. In which table do the operators' names stand, and what is the column called? (`\dt` and `\d` followed by a table's name
   tell you.)
2. What makes a name that stands there several times come once, and what puts the names in order?

You should see five names, from Deccan Rides to Sahyadri Travels. (The table has 16 rows: each operator runs three or
four buses.)

```bash run
cd /workspace/03-sorting-and-shaping && psql -f q2.sql
```

The usual slips:

- **No `DISTINCT`:** 16 rows, with every name three or four times. Check says that the names repeat.
- **No `ORDER BY`.** `DISTINCT` does not sort. Our run without it gave Sahyadri Travels, Godavari Coaches, Konkan Lines,
  Kaveri Travels, Deccan Rides: the right rows, in the wrong order.

Press **Check** when you see a short, sorted list without repeats.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You want page 4 of the passengers list, 20 per page, by id. Which clause is right?
:::
- [ ] `LIMIT 20 OFFSET 80`
- [x] `LIMIT 20 OFFSET 60`
- [ ] `LIMIT 80 OFFSET 20`
:::explain
Pages 1 to 3 hold 60 rows, so skip 60 (`(4 - 1) * 20`) and take 20.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `SELECT 450 / 60` return in Postgres?
:::
- [x] 7
- [ ] 7.5
- [ ] 8
:::explain
Whole number divided by whole number gives a whole number, with the fraction cut off ("rounded towards zero":
`-7 / 2` gives -3, not -4). `450 / 60.0` would give 7.5.
:::
:::

:::step{type=deep-dive title="Go deeper: the order SQL really runs in, and faster paging"}
**Written order and running order differ.** You write `SELECT ... FROM ... WHERE ... ORDER BY ... LIMIT`. The
database works through it as: `FROM` (which table), `WHERE` (which rows), `SELECT` (which columns and computed
values), `DISTINCT`, `ORDER BY`, then `LIMIT` and `OFFSET`. That explains some surprises. You can use a name that you
gave with `AS` in the `ORDER BY` (it already exists by then), but not in the `WHERE` (it does not exist yet).

**Keyset paging.** `OFFSET 100000` makes the database produce and throw away 100,000 rows to show 20. Apps with
deep pages instead remember the last row they showed and ask for what comes after it:
`WHERE id > 120 ORDER BY id LIMIT 20`. With an index on `id` (chapter 12; a primary key always has one), page 5,000 is as
fast as page 1.

**NULLS FIRST and LAST.** When a sort column has missing values (chapter 4), Postgres puts them last in ascending
order and first in descending order. `ORDER BY email DESC NULLS LAST` says where you want them.
:::

:::step{type=recap}
You can now:

- sort with `ORDER BY`, in either direction, and add a tie-breaker so the order is always the same;
- keep the top few with `LIMIT`, and page through results with `OFFSET`;
- remove repeats with `DISTINCT`, and look at a column's distinct values before filtering on it;
- compute new columns with arithmetic, `AS` and `CASE`, and avoid whole-number division.

Next, chapter 4: text, dates and the strange value called NULL.

:::photo{src="/lesson-images/sql/sql-03-notes.webp" alt="Handwritten notes about sorting and shaping: ORDER BY x DESC, id; LIMIT 5 OFFSET 10; DISTINCT: each value once; 7 / 2 = 3, but 7 / 2.0 = 3.5; CASE WHEN ... THEN ... END" ai="true"}
One page of notes for this chapter.
:::
:::
