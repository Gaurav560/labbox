:::step{type=story title="Rank the operators, but keep the details"}
The operators' meeting is on Monday, and the finance team wants a league table: every operator, their revenue,
and their **rank**: first, second, third. They also want a chart of November's revenue, day by day, with a line
that climbs as the month goes on: the **running total**.

`GROUP BY` can total things, but it squashes rows into one per group: you lose the details. Ranks and running
totals need something different: a calculation that looks **across** rows while keeping every row. SQL calls
these **window functions**, and they are one of the most useful tools in reporting. Many people who have used
SQL for years have never learned them; after this chapter, you will have.

:::mission
Rank the operators by revenue, and build November's daily revenue with a running total.
:::
:::

:::step{type=concept title="OVER: a total that keeps the rows"}
How many buses does Safar have, and how many seats? `COUNT(*)` and `SUM(seats)` alone give you one row, and the single
buses are gone. A **window function** is a function followed by `OVER (...)`. It gives the total **on every row**, and
the rows stay. Open psql, and see:

```bash run
psql
```

```sql
SELECT id, operator, seats,
  COUNT(*) OVER () AS all_buses, SUM(seats) OVER () AS all_seats
FROM buses ORDER BY id LIMIT 3;
```

```text
 id |     operator     | seats | all_buses | all_seats
----+------------------+-------+-----------+-----------
  1 | Sahyadri Travels |    30 |        16 |       590
  2 | Sahyadri Travels |    40 |        16 |       590
  3 | Deccan Rides     |    30 |        16 |       590
(3 rows)
```

Each bus keeps its own row, and beside it sit the totals over its **window**. `OVER ()`, with nothing inside,
means "the window is all the rows". Now each row can be compared with the whole: bus 1 has 30 of the 590 seats.

`PARTITION BY` splits the window into groups, like `GROUP BY` but without squashing:

```sql
SELECT id, operator, seats, SUM(seats) OVER (PARTITION BY operator) AS operator_seats
FROM buses ORDER BY operator, id LIMIT 5;
```

```text
 id |     operator     | seats | operator_seats
----+------------------+-------+----------------
  3 | Deccan Rides     |    30 |            105
  4 | Deccan Rides     |    45 |            105
 12 | Deccan Rides     |    30 |            105
  7 | Godavari Coaches |    45 |            115
  8 | Godavari Coaches |    40 |            115
(5 rows)
```

Every Deccan Rides bus sees the Deccan Rides total (105 seats); every Godavari bus sees Godavari's.

**Check yourself:** how many rows does `SELECT operator, SUM(seats) OVER (PARTITION BY operator) FROM buses`
return? (16, one per bus. `GROUP BY operator` would return 5.)
:::

:::step{type=example title="Worked example: ranking routes by length"}
With `ORDER BY` inside `OVER`, the window has an order, and a whole family of functions becomes possible. Here are
three ways to number the routes from longest to shortest:

```sql
SELECT id, distance_km,
       RANK()       OVER (ORDER BY distance_km DESC) AS rank,
       DENSE_RANK() OVER (ORDER BY distance_km DESC) AS dense,
       ROW_NUMBER() OVER (ORDER BY distance_km DESC, id) AS row_no
FROM routes
ORDER BY row_no
LIMIT 6;
```

```text
 id | distance_km | rank | dense | row_no
----+-------------+------+-------+--------
 15 |         840 |    1 |     1 |      1
 16 |         840 |    1 |     1 |      2
  9 |         710 |    3 |     2 |      3
 10 |         710 |    3 |     2 |      4
  7 |         590 |    5 |     3 |      5
  8 |         590 |    5 |     3 |      6
(6 rows)
```

Look at how they treat the ties (routes 15 and 16 are both 840 km):

1. `RANK()` gives equal rows the same rank, then **skips**: 1, 1, 3. Like a race where two people share first
   place and the next runner is third.
2. `DENSE_RANK()` gives equal rows the same rank, **without** gaps: 1, 1, 2.
3. `ROW_NUMBER()` numbers every row differently, 1 to 16, using the tie-breaker (`id`) to decide.

Which one is right depends on the question. A league table usually wants `RANK()`. "The newest booking per
passenger" wants `ROW_NUMBER()` with `PARTITION BY passenger_id`, then keeping row number 1.

**Ranking totals.** A window can also look at groups. In a query with `GROUP BY`, the grouping happens first, and the
window then sees one row for each group. So the thing you rank by can be a total. Which kind of bus has the most seats?

```sql
SELECT kind, SUM(seats) AS seats, RANK() OVER (ORDER BY SUM(seats) DESC) AS rank
FROM buses
GROUP BY kind
ORDER BY rank;
```

```text
     kind      | seats | rank
---------------+-------+------
 AC sleeper    |   210 |    1
 AC seater     |   200 |    2
 non-AC seater |   180 |    3
(3 rows)
```

The `SUM(seats)` inside the `OVER` is the total of a group, the same number that stands in the second column. The last
`ORDER BY` sorts the finished rows. The one inside the `OVER` only decides who gets which rank.
:::

:::step{type=predict title="Guess first"}
:::question
Three operators have revenues of 100, 100 and 80. What `RANK()` does the third one get, ordering by revenue, highest
first?
:::
- [ ] 2
- [x] 3
- [ ] 1
:::explain
The first two share rank 1, and `RANK()` skips the rank they used up, so the next is 3. `DENSE_RANK()` would give 2.
:::
:::

:::step{type=task task=rank_operators title="Your turn: the operators' league table"}
In `08-window-functions/q1.sql`, build the league table, ordered by rank. Three columns: the `operator`, their confirmed
revenue as `revenue_paise`, and their `rank` (1 for the most revenue).

You have written most of it already. Chapter 6's first task (`06-totals/q1.sql`) gives the revenue of each operator: open
your file and start from a copy of that query. (If you came here without it: join `bookings` to `trips` and `trips` to
`buses`, keep the confirmed bookings, and group by the operator.) Then give it the third column. The kinds of bus and
their seats are your model:

1. What do you rank by, and should the largest or the smallest get rank 1?
2. The grouping comes first and the window second. So what stands inside the `OVER` is the group's total.
3. By which column should the finished table be sorted?

You should see five rows: Kaveri Travels has rank 1 (207,934,600 paise), and Deccan Rides rank 5.

```bash run
cd /workspace/08-window-functions && psql -f q1.sql
```

The usual slips:

- **The name `revenue_paise` inside the `OVER`.** Postgres answers `column "revenue_paise" does not exist`: a name that you
  give with `AS` is not known in there yet. Write the `SUM(...)` out again, as the model does.
- **No `DESC` inside the `OVER`.** Then the smallest revenue gets rank 1, and Check says so.
- **`ORDER BY` only inside the `OVER`.** That order decides the ranks, not the order of the rows. The rows often come out
  right all the same, by luck, and Check asks for an `ORDER BY` at the end.

Press **Check**.
:::

:::step{type=concept title="Running totals"}
An aggregate with `ORDER BY` inside its `OVER` becomes a **running** aggregate: for each row, it covers every row
up to this one. A tiny example, with a table of three rows written straight into the query:

```sql
SELECT d, n, SUM(n) OVER (ORDER BY d) AS running
FROM (VALUES (1, 10), (2, 5), (3, 20)) AS t(d, n)
ORDER BY d;
```

```text
 d | n  | running
---+----+---------
 1 | 10 |      10
 2 |  5 |      15
 3 | 20 |      35
(3 rows)
```

:::trace{title='SUM(n) OVER (ORDER BY d)'}
| d | n | running | note |
|---|---|---|---|
| 1 | 10 | 10 | Only row 1 so far: 10. |
| 2 | 5 | 15 | Rows 1 and 2: 10 + 5. |
| 3 | 20 | 35 | Rows 1 to 3: 10 + 5 + 20. |
:::

That is the climbing line the finance team wants for November. For a line day by day, each day needs its own total first
(a `GROUP BY` on the day), and then a running sum **of those totals**. Here is such a line for another question. People
book a seat up to two weeks before they travel: how many bookings came in on each day, and how many so far?

```sql
SELECT booked_at::date AS day, COUNT(*) AS bookings,
       SUM(COUNT(*)) OVER (ORDER BY booked_at::date) AS so_far
FROM bookings
GROUP BY day
ORDER BY day
LIMIT 5;
```

```text
    day     | bookings | so_far
------------+----------+--------
 2026-10-17 |        4 |      4
 2026-10-18 |       39 |     43
 2026-10-19 |       55 |     98
 2026-10-20 |      106 |    204
 2026-10-21 |      133 |    337
(5 rows)
```

`SUM(COUNT(*))` looks odd the first time. Read it from the inside out:

1. `GROUP BY day` makes one pile of bookings for each day. (`booked_at::date` is the day without the time, chapter 4.)
2. `COUNT(*)` is the size of one pile: 39 bookings on 18 October.
3. `SUM(...) OVER (ORDER BY ...)` adds those sizes up, from the first day to this one: 4 + 39 = 43.

Notice that `booked_at::date` is written out again inside the `OVER`. `GROUP BY` and the last `ORDER BY` know the name
`day` that you gave it. Inside `OVER` the name does not exist yet, and Postgres would answer `column "day" does not
exist`.
:::

:::step{type=task task=running_total title="Your turn: November, day by day"}
Now the finance team's chart. In `08-window-functions/q2.sql`, return one row for **each day of November**, by the day the
trip **leaves**, ordered by day. Three columns:

| Column | What it holds |
|---|---|
| `day` | the date of departure, without the time |
| `revenue_paise` | the confirmed revenue (`amount_paise`) of that day's trips |
| `running_total` | the confirmed revenue from 1 November up to and including that day |

The bookings per day are your model, with three differences to think about:

1. The day comes from another table than the money. Which join brings them together?
2. You add up money instead of counting rows. So what stands where `COUNT(*)` stood, in both places?
3. Cancelled bookings bring in nothing.

You should see thirty rows. On 1 November both numbers are 24,579,700. On 2 November the day brought in 27,520,000, and the
running total is 52,099,700. The last running total, on 30 November, is 833,231,200: the whole month, as in chapter 6.

```bash run
cd /workspace/08-window-functions && psql -f q2.sql
```

The usual slips:

- **`column "b.amount_paise" must appear in the GROUP BY clause or be used in an aggregate function`.** There is one `SUM`
  too few. After grouping, single bookings no longer exist. The window needs the day's total, which is a `SUM` of its own,
  and adds those totals up with another `SUM` around it.
- **`OVER ()` with nothing inside**: every row shows the total of the whole month. The line climbs only with an `ORDER BY`
  in the `OVER`.
- **`booked_at` instead of `departs_at`**: 44 rows, because people booked from the middle of October on.

Press **Check**.
:::

:::step{type=concept title="The row before, and the average of the last seven days"}
A report always brings the next question: is that more or less than **last week**? The number you need stands one row higher up,
and `LAG` fetches it from there. `LEAD` does the same in the other direction, and fetches it from the row below. Start from the
bookings per week (chapter 6), as a step with a name, and look up and down:

```sql
WITH per_week AS (
  SELECT date_trunc('week', booked_at)::date AS week_from, COUNT(*) AS bookings
  FROM bookings
  GROUP BY week_from
)
SELECT week_from, bookings,
       LAG(bookings)  OVER (ORDER BY week_from) AS week_before,
       LEAD(bookings) OVER (ORDER BY week_from) AS week_after,
       bookings - LAG(bookings) OVER (ORDER BY week_from) AS change
FROM per_week
ORDER BY week_from;
```

```text
 week_from  | bookings | week_before | week_after | change
------------+----------+-------------+------------+--------
 2026-10-12 |       43 |             |       1069 |
 2026-10-19 |     1069 |          43 |       2343 |   1026
 2026-10-26 |     2343 |        1069 |       2736 |   1274
 2026-11-02 |     2736 |        2343 |       2871 |    393
 2026-11-09 |     2871 |        2736 |       2224 |    135
 2026-11-16 |     2224 |        2871 |        719 |   -647
 2026-11-23 |      719 |        2224 |            |  -1505
(7 rows)
```

1. `ORDER BY week_from` inside the `OVER` says what "before" means. Without an order there is no row before.
2. The first week has no row above it, so `LAG` gives NULL there, and the change is unknown too. `LEAD` has the same gap in the
   last week.
3. `change` is an ordinary subtraction: this row's number minus the one that `LAG` brought. From the middle of November on it
   is negative.

`LAG(bookings, 2)` looks two rows up. And `FIRST_VALUE(bookings) OVER (ORDER BY week_from)` puts the number of the first week
beside every week, for a report like "compared with the start".

**A calmer line.** Numbers per day jump up and down, and a chart of them is hard to read. So reports show an average over the
last seven days, which moves along with the line. For that, tell the window exactly which rows to look at:

```sql
WITH per_day AS (
  SELECT booked_at::date AS day, COUNT(*) AS bookings
  FROM bookings
  GROUP BY day
)
SELECT day, bookings,
       round(AVG(bookings) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS last_7_days
FROM per_day
ORDER BY day
LIMIT 10;
```

```text
    day     | bookings | last_7_days
------------+----------+-------------
 2026-10-17 |        4 |         4.0
 2026-10-18 |       39 |        21.5
 2026-10-19 |       55 |        32.7
 2026-10-20 |      106 |        51.0
 2026-10-21 |      133 |        67.4
 2026-10-22 |      146 |        80.5
 2026-10-23 |      182 |        95.0
 2026-10-24 |      217 |       125.4
 2026-10-25 |      230 |       152.7
 2026-10-26 |      254 |       181.1
(10 rows)
```

`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` is the **frame**: the six rows before this one, and the row itself. On 23 October it
covers seven days for the first time, the 17th to the 23rd. On 24 October it lets go of the 17th and takes in the 24th. The
first six lines are averages of fewer days, because there is nothing before them.

One thing to watch: the frame counts **rows**, not days. If a day had no booking at all, it would have no row here, and "the last
seven rows" would reach further back than a week.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between `GROUP BY operator` and `OVER (PARTITION BY operator)`?
:::
- [x] `GROUP BY` gives one row for each operator; the window keeps all the rows of the table
- [ ] `GROUP BY` can work with every aggregate; the window can only rank the rows
- [ ] There is none: both give one row for each operator, only the order differs
:::explain
Both split rows by operator. `GROUP BY` squashes each group into one row; a window keeps the rows and shows the
group's total, rank or running value beside each one.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You want each passenger's **first** booking. The plan: number the bookings with `ROW_NUMBER() OVER (...)`, and keep
number 1. What belongs inside the brackets of the `OVER`?
:::
- [ ] `ORDER BY passenger_id, booked_at`
- [ ] `PARTITION BY booked_at ORDER BY passenger_id`
- [x] `PARTITION BY passenger_id ORDER BY booked_at`
:::explain
The window is split by passenger, and in each part the earliest booking gets number 1. Without `PARTITION BY`, the whole
table is numbered in one go, and only one booking gets number 1. (Number the bookings in a CTE, and keep number 1 in the
main query: a window function itself cannot stand in `WHERE`.)
:::
:::

:::step{type=deep-dive title="Go deeper: the frame you did not ask for, and where windows run"}
**The frame you did not ask for.** A running total has a frame too. With only an `ORDER BY` in the `OVER`, Postgres takes all rows
from the start up to this one, **and every row with the same value as this one**. With one row per day you never notice. With two
rows for the same day you do:

```sql
SELECT day, n, SUM(n) OVER (ORDER BY day) AS ties_together,
       SUM(n) OVER (ORDER BY day ROWS UNBOUNDED PRECEDING) AS row_by_row
FROM (VALUES (1, 10), (1, 5), (2, 20)) AS t(day, n);
```

```text
 day | n  | ties_together | row_by_row
-----+----+---------------+------------
   1 | 10 |            15 |         10
   1 |  5 |            15 |         15
   2 | 20 |            35 |         35
(3 rows)
```

Both rows of day 1 show 15 in the third column: they count as equal, so they come in together. `ROWS UNBOUNDED PRECEDING` ("from
the first row on") goes strictly row by row. For a bank statement that is what you want, with a tie-breaker in the `ORDER BY`.

**Where windows run.** Window functions run after `WHERE`, `GROUP BY` and `HAVING`, just before `ORDER BY`. So you
cannot filter on a window's result in the same query. (`WHERE RANK() OVER (...) <= 3` answers
`window functions are not allowed in WHERE`, and `HAVING` refuses them too.) Wrap the query in a CTE (chapter 7) and
filter in the main query, for example with `WHERE rank <= 3` for a top three.
:::

:::step{type=recap}
You can now:

- add a total beside every row with `OVER ()`, and per group with `PARTITION BY`;
- rank rows with `RANK`, `DENSE_RANK` and `ROW_NUMBER`, and choose the right one for ties;
- build running totals with `SUM(...) OVER (ORDER BY ...)`, including over `GROUP BY` totals;
- compare a row with the one before it with `LAG`, and smooth a line with an average over the last seven rows;
- filter on a window's result by wrapping the query in a CTE.

That completes Part 2. Next, Part 3 starts with chapter 9: creating your own tables, with rules the database
enforces.

:::photo{src="/lesson-images/sql/sql-08-notes.webp" alt="Handwritten notes about window functions: SUM(x) OVER () keeps every row; PARTITION BY = groups, no squash; RANK: 1, 1, 3; ROW_NUMBER: 1, 2, 3; running total: ORDER BY in OVER" ai="true"}
One page of notes for this chapter.
:::
:::
