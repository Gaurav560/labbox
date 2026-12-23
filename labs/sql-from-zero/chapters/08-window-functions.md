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

The same trick gives a running average, or an average over the last seven days
(`AVG(...) OVER (ORDER BY ... ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`).
:::

:::step{type=task task=running_total title="Your turn: November, day by day"}
Now the finance team's chart. In `08-window-functions/q2.sql`, return one row for **each day of November**, by the day the
trip **leaves**, ordered by day. Three columns:

| Column | What it holds |
|---|---|
| `day` | the date of departure, without the time |
| `revenue_paise` | the confirmed revenue of that day's trips |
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
table is numbered in one go, and only one booking gets number 1. (Keep number 1 in a CTE, since a window function cannot
stand in `WHERE`.)
:::
:::

:::step{type=deep-dive title="Go deeper: LAG, LEAD and frames"}
**Looking at neighbours.** `LAG(value) OVER (ORDER BY ...)` gives the value from the previous row, and
`LEAD(value)` from the next. "How much did revenue change from yesterday?" is
`revenue - LAG(revenue) OVER (ORDER BY day)`, asked of a CTE that holds each day's revenue. The first row has no previous
row, so `LAG` gives NULL there.

**Frames.** Inside `OVER`, `ROWS BETWEEN ... AND ...` says exactly which rows the window covers: `UNBOUNDED
PRECEDING` (from the start), `6 PRECEDING` (the six rows before), `CURRENT ROW`, `1 FOLLOWING`. That is how moving
averages are built.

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
- filter on a window's result by wrapping the query in a CTE.

That completes Part 2. Next, Part 3 starts with chapter 9: creating your own tables, with rules the database
enforces.

:::photo{src="/lesson-images/sql/sql-08-notes.webp" alt="Handwritten notes about window functions: SUM(x) OVER () keeps every row; PARTITION BY = groups, no squash; RANK: 1, 1, 3; ROW_NUMBER: 1, 2, 3; running total: ORDER BY in OVER" ai="true"}
One page of notes for this chapter.
:::
:::
