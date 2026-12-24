:::step{type=story title="Which seats on trip 42 are taken?"}
A customer calls Safar's helpline: "I want to sit near my friend on trip 42. Which seats are already taken?"
The answer is somewhere among 12,005 bookings. Listing all of them and scrolling would take all day.

What you need is a way to say **which rows** you want: only bookings, only on trip 42, only the confirmed ones.
That is the `WHERE` clause, and it is the part of SQL you will write more than any other. By the end of this
chapter you can pick any rows you like out of a table, and you will know the three small traps that catch nearly
everyone in their first week.

For decades, Indian Railways answered this question on paper. A few hours before a train left, a reservation chart was
printed with every booked berth, coach by coach. It was pinned to a board on the platform, and passengers crowded around
boards like this one to find their names. A `WHERE` clause gives you exactly the lines of the chart that you need.

:::photo{src="/lesson-images/sql/reservation-chart.webp" alt="Passengers reading long printed reservation charts pinned to a board at a New Delhi railway station" credit="Bahnfrend" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Reservation_chart_board,_New_Delhi,_2008.JPG"}
A reservation chart board at a New Delhi station.
:::

:::mission
List the taken seats on trip 42, and count how many bookings were cancelled.
:::
:::

:::step{type=concept title="WHERE: keep only the rows you want"}
`WHERE` comes after `FROM` and holds a **condition**. The database checks the condition for every row, and keeps
only the rows where it is **true**. Open psql and try every query of this chapter as you read:

```bash run
psql
```

```sql
SELECT id, name FROM passengers WHERE id = 42;
```

```text
 id |     name
----+---------------
 42 | Anjali Shaikh
(1 row)
```

Out of 2,000 passengers, one row: the one whose `id` equals 42. Conditions compare a column with a value:

| Operator | Means | Example |
|---|---|---|
| `=` | equal | `seats = 40` |
| `<>` | not equal (`!=` works too) | `kind <> 'AC sleeper'` |
| `<`, `>` | less, greater | `distance_km > 500` |
| `<=`, `>=` | less or equal, greater or equal | `seats >= 40` |

**Text goes in single quotes.** `'AC sleeper'` is a piece of text; without quotes, Postgres would think you meant
a column called that:

```sql
SELECT id, operator, kind FROM buses WHERE kind = 'AC sleeper';
```

```text
 id |     operator     |    kind
----+------------------+------------
  1 | Sahyadri Travels | AC sleeper
  3 | Deccan Rides     | AC sleeper
  6 | Konkan Lines     | AC sleeper
  9 | Kaveri Travels   | AC sleeper
 12 | Deccan Rides     | AC sleeper
 14 | Godavari Coaches | AC sleeper
 16 | Sahyadri Travels | AC sleeper
(7 rows)
```

Numbers need no quotes: `WHERE distance_km > 500`.

**Check yourself:** does `WHERE seats >= 40` keep a bus with exactly 40 seats? (Yes: 40 is greater than **or equal** to
40.)
:::

:::step{type=example title="Worked example: two conditions at once"}
Real questions have several conditions. `AND` keeps a row only if **both** sides are true; `OR` keeps it if
**either** is. Here are the cancelled seats on trip 7:

```sql
SELECT id, seat_no
FROM bookings
WHERE trip_id = 7 AND status = 'cancelled';
```

```text
 id  | seat_no
-----+---------
 159 |       4
 160 |       5
 166 |      11
 183 |      28
 184 |      29
 188 |      33
 189 |      34
 192 |      37
 194 |      39
 198 |      43
(10 rows)
```

(A query can be typed over several lines. psql shows `safar-#` while it waits for the rest, and starts at the `;`.)

1. `FROM bookings`: start with all 12,005 bookings.
2. `trip_id = 7`: keep those on trip 7.
3. `AND status = 'cancelled'`: of those, keep the cancelled ones.
4. `SELECT id, seat_no`: show just these two columns.

Notice the order the database "thinks" in: first **FROM** (which table), then **WHERE** (which rows), and only then
**SELECT** (which columns). You write `SELECT` first, but it happens last.
:::

:::step{type=predict title="Guess first"}
:::question
Every booking's status is stored in small letters: `'confirmed'` or `'cancelled'`. What does
`SELECT COUNT(*) FROM bookings WHERE status = 'Confirmed'` return?
:::
- [ ] 10,464, the number of confirmed bookings
- [x] 0
- [ ] An error: no booking has a status with that name
:::explain
Text comparison with `=` is exact, capital letters included. No row equals `'Confirmed'`, so the count is 0, with
no error at all. That is the most dangerous kind of mistake: a quiet wrong answer. When a count looks surprising,
look at the real values first (`SELECT DISTINCT status FROM bookings`, chapter 3).
:::
:::

:::step{type=try title="Two classic mistakes, on purpose"}
Make both mistakes yourself, now, so you recognise them forever. First, capital letters:

```sql
SELECT COUNT(*) FROM bookings WHERE status = 'Confirmed';
```

```text
 count
-------
     0
(1 row)
```

Zero, and no warning. Second, forgetting the quotes:

```sql
SELECT COUNT(*) FROM bookings WHERE status = confirmed;
```

```text
ERROR:  column "confirmed" does not exist
LINE 1: SELECT COUNT(*) FROM bookings WHERE status = confirmed;
                                                     ^
```

Without quotes, `confirmed` looks like a column name, and there is no such column. At least this one shouts. (Double
quotes do not help: in SQL, `"confirmed"` is also the name of a column. Text always goes in single quotes.)

Now run it correctly, with `'confirmed'`, and see the real number. You do not have to type it all again: at the
`safar=#` prompt, the **up arrow** key brings back the lines you entered before. Change the word, and press Enter.
:::

:::step{type=task task=q_paid_coffee title="Your turn: the taken seats on trip 42"}
Help the customer on the helpline. In `02-asking-for-rows/q1.sql`, list the `seat_no` and `passenger_id` of every
**confirmed** booking on **trip 42**, sorted by `seat_no`, so the customer can read the seats from 1 upwards.

The cancelled seats of trip 7 in the worked example are your model. The questions to ask yourself are the same:

1. Which table has the answer, and which two columns of it?
2. Which two conditions must a row pass? Both have to be true.
3. In which order should the rows come? `ORDER BY` (chapter 1) stands after `WHERE`.

Try it at the `safar=#` prompt until it is right, then put it into the file. You are done when you see 35 rows, from
seat 1 (passenger 398) to seat 40 (passenger 754).

This runs the file. Remember to leave psql first with `\q`, or to use a second terminal (the **+** button):

```bash run
cd /workspace/02-asking-for-rows && psql -f q1.sql
```

The usual slips:

- **Only the trip, not the status.** That gives 40 rows, and Check says that the cancelled seats are in your list too. A
  cancelled seat is free again.
- **`'Confirmed'`** with a capital C gives 0 rows, with no error.
- **Sorted by `passenger_id`**: the right rows in the wrong order, and Check says so.

Press **Check**.
:::

:::step{type=concept title="AND before OR: the trap with brackets"}
Mixing `AND` and `OR` hides a trap. Suppose you want the short routes (under 300 km) that start **or** end in Pune
(city 1). Here is the obvious way to write it, and what it returns:

```sql
SELECT id, from_city_id, to_city_id, distance_km FROM routes
WHERE from_city_id = 1 OR to_city_id = 1 AND distance_km < 300 ORDER BY id;
```

```text
 id | from_city_id | to_city_id | distance_km
----+--------------+------------+-------------
  1 |            1 |          2 |         150
  2 |            2 |          1 |         150
  3 |            1 |          4 |         230
  4 |            4 |          1 |         230
  5 |            1 |          5 |         450
  9 |            1 |          3 |         710
 11 |            1 |          7 |         560
 15 |            1 |          6 |         840
(8 rows)
```

Eight routes, including route 15, which is 840 km long. What happened? Like multiplication before addition in
arithmetic, **`AND` is worked out before `OR`**. Postgres read the condition as:

```text
from_city_id = 1  OR  (to_city_id = 1 AND distance_km < 300)
```

so every route **from** Pune came back, whatever its length. Brackets say what you mean:

```sql
SELECT id, from_city_id, to_city_id, distance_km FROM routes
WHERE (from_city_id = 1 OR to_city_id = 1) AND distance_km < 300 ORDER BY id;
```

```text
 id | from_city_id | to_city_id | distance_km
----+--------------+------------+-------------
  1 |            1 |          2 |         150
  2 |            2 |          1 |         150
  3 |            1 |          4 |         230
  4 |            4 |          1 |         230
(4 rows)
```

The rule worth keeping: **whenever a condition mixes AND and OR, add brackets**, even when you think you do not
need them. The next person to read it will thank you.
:::

:::step{type=concept title="IN, BETWEEN and NOT: shorter ways to say it"}
Three `OR`s in a row on the same column are tiring to write and easy to get wrong. `IN` takes a list, and keeps a row whose
value is **any of these**. The cities in three states:

```sql
SELECT name, state FROM cities
WHERE state IN ('Goa', 'Karnataka', 'Telangana') ORDER BY name;
```

```text
   name    |   state
-----------+-----------
 Bengaluru | Karnataka
 Hyderabad | Telangana
 Panaji    | Goa
(3 rows)
```

`BETWEEN` takes two ends, and keeps everything from the first to the second, **both ends included**:

```sql
SELECT id, distance_km FROM routes
WHERE distance_km BETWEEN 300 AND 500 ORDER BY id;
```

```text
 id | distance_km
----+-------------
  5 |         450
  6 |         450
 13 |         350
 14 |         350
(4 rows)
```

It is exactly `distance_km >= 300 AND distance_km <= 500`, only shorter. The smaller end comes first: `BETWEEN 500 AND 300`
finds nothing, and Postgres does not warn you.

And `NOT` turns a condition round: it keeps the rows that the condition would leave out. It stands in front of `IN` or
`BETWEEN`. The cities outside Maharashtra and Goa:

```sql
SELECT name, state FROM cities
WHERE state NOT IN ('Maharashtra', 'Goa') ORDER BY name;
```

```text
   name    |   state
-----------+------------
 Bengaluru | Karnataka
 Chennai   | Tamil Nadu
 Hyderabad | Telangana
(3 rows)
```

`NOT` can also stand in front of a whole condition in brackets. The step before found the 4 short routes that touch Pune.
How many of the 16 routes are **not** like that?

```sql
SELECT COUNT(*) FROM routes
WHERE NOT ((from_city_id = 1 OR to_city_id = 1) AND distance_km < 300);
```

```text
 count
-------
    12
(1 row)
```

Twelve and four make sixteen: a condition and its `NOT` share the rows between them. (There is one exception, a value that
is missing. Chapter 4 shows it, and the trap that `NOT IN` sets there.)
:::

:::step{type=task task=q_count_refunds title="Your turn: how many cancellations?"}
The operations team wants one number for their weekly report. In `02-asking-for-rows/q2.sql`, return **how many
bookings were cancelled**, in one column with the name `cancelled`.

The column of a `COUNT(*)` is called `count` until you give it a better name. Write `AS` and the name after it, **without
quotes**: single quotes are for texts in the data, and this is a name. Here is a different question answered that way: how
many routes are longer than 500 km?

```sql
SELECT COUNT(*) AS long_routes FROM routes WHERE distance_km > 500;
```

```text
 long_routes
-------------
           8
(1 row)
```

Now answer the team's question: another table, another condition, and the name they asked for. You should see one column
headed `cancelled` with the number 1541. (The other 10,464 of the 12,005 bookings are confirmed.)

```bash run
cd /workspace/02-asking-for-rows && psql -f q2.sql
```

The usual slips:

- **No name.** The number is right but the column is called `count`, and Check asks for the name.
- **The name in quotes**: `AS 'cancelled'` gives `syntax error at or near "'cancelled'"`. A name stands without quotes.
- **The status without quotes**: `column "cancelled" does not exist`, and Check reminds you about the quotes.
- **`'Cancelled'` or `'canceled'`** counts 0. A text must match letter for letter: small letters, two l's.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which condition keeps the routes between 300 and 500 km, both included?
:::
- [x] `distance_km BETWEEN 300 AND 500`
- [ ] `distance_km > 300 AND distance_km < 500`
- [ ] `distance_km BETWEEN 300 OR 500`
:::explain
`BETWEEN` includes both ends, and it always goes with `AND`. With `>` and `<`, a route of exactly 300 or 500 km would be
left out.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `WHERE status = 'cancelled' OR status = 'confirmed' AND trip_id = 7` keep?
:::
- [ ] The cancelled and the confirmed bookings of trip 7, and nothing else
- [ ] Nothing at all, because no booking has two statuses at once
- [x] The cancelled bookings of every trip, and the confirmed bookings of trip 7
:::explain
`AND` binds first, so it reads `cancelled OR (confirmed AND trip 7)`. Brackets around the two statuses, or
`status IN ('cancelled', 'confirmed')`, say what was meant.
:::
:::

:::step{type=deep-dive title="Go deeper: how the database finds the rows"}
For a `WHERE` like `trip_id = 42`, Postgres has two main ways to find the rows.

**Read everything.** A **sequential scan** reads every row of the table and keeps the matching ones. For Safar's
12,005 bookings that took about half a millisecond when we measured it. For a billion rows, it takes minutes.

**Look it up.** With an **index** on `trip_id`, Postgres jumps straight to the bookings of trip 42, like using the
index at the back of a book instead of reading every page. Chapter 12 builds one and measures the difference.

You never choose between them in your query: you say **what** you want, and Postgres's **planner** picks the
fastest way, using statistics it keeps about every table. That is Codd's idea from chapter 1, working every time
you press Enter. The word `EXPLAIN` in front of any query shows the plan it chose, without running the query:

```sql
EXPLAIN SELECT * FROM bookings WHERE trip_id = 42;
```

```text
                         QUERY PLAN
------------------------------------------------------------
 Seq Scan on bookings  (cost=0.00..263.06 rows=40 width=38)
   Filter: (trip_id = 42)
(2 rows)
```

`Seq Scan` is the sequential scan, and `Filter` is your condition. At this point of the course `bookings` has no index
on `trip_id`, so reading everything is Postgres's only choice. The numbers in brackets are the planner's own guesses about the
work. Chapter 12 reads them with you, and shows what an index changes.
:::

:::step{type=recap}
You can now:

- keep only the rows you need with `WHERE`, using `=`, `<>`, `<`, `>`, `<=` and `>=`;
- quote text with single quotes, and remember that text comparison is exact;
- combine conditions with `AND` and `OR`, with brackets whenever the two meet;
- say it shorter with `IN` and `BETWEEN`, and turn a condition round with `NOT`;
- name a result column with `AS`.

Next, chapter 3: putting results in order, keeping the top few, and shaping what comes back.

:::photo{src="/lesson-images/sql/sql-02-notes.webp" alt="Handwritten notes about asking for rows: SELECT columns FROM table; WHERE keeps matching rows; text in 'single quotes'; 'Confirmed' is not 'confirmed'; AND before OR: add brackets!" ai="true"}
One page of notes for this chapter.
:::
:::
