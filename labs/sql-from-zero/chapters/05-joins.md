:::step{type=story title="Trip 42 leaves at 22:45. On which bus?"}
Welcome to Part 2. So far every question had its answer in one table. Real questions almost never do.

Ask the database about trip 42 and it says: route 10, bus 10, 3 November at 22:45. That is all a trip knows: ids
pointing at other tables. Which operator runs bus 10? What kind of bus is it? Where does route 10 go? Those facts
live in `buses`, `routes` and `cities`, each stored **once**, on purpose (chapter 1: rename a city in one place, and every
route sees the change).

To answer a real question, you **join** tables back together along their keys. Joins are where SQL becomes
powerful, and also where most surprising results come from, so this chapter goes slowly: what a join really
does, the two kinds you will use every day, and the rows that can quietly appear or disappear.

Maps have joined places for a long time. This railway map of India from 1870 is mostly cities and the lines between them, which is exactly what Safar's routes table holds: a line is just two city ids, and the names live with the cities.

:::photo{src="/lesson-images/sql/india-railway-map-1870.webp" alt="An old pale map of India with thin railway lines drawn between cities" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Railway_map_of_India_1870.jpg"}
A railway map of India, 1870.
:::

:::mission
List every route with the names of its two cities, and find the passengers who have never booked a seat.
:::
:::

:::step{type=concept title="JOIN: matching rows along a key"}
Open psql, and look at trip 42 on its own:

```bash run
psql
```

```sql
SELECT id, route_id, bus_id, departs_at FROM trips WHERE id = 42;
```

```text
 id | route_id | bus_id |     departs_at
----+----------+--------+---------------------
 42 |       10 |     10 | 2026-11-03 22:45:00
(1 row)
```

(Route 10 and bus 10: that is no accident. Safar gives every route a bus of its own, and so far bus 1 runs route 1, bus 2
runs route 2, and so on. The two columns still mean different things. A query that mixes them up looks right today, and goes
wrong on the first day another bus helps out.)

To see the bus, put both tables in `FROM` with `JOIN`, and say **how rows match** with `ON`:

```sql
SELECT t.id, t.departs_at, b.operator, b.kind
FROM trips t JOIN buses b ON b.id = t.bus_id
WHERE t.id = 42;
```

```text
 id |     departs_at      |    operator    |   kind
----+---------------------+----------------+-----------
 42 | 2026-11-03 22:45:00 | Kaveri Travels | AC seater
(1 row)
```

Read it carefully:

1. `FROM trips t JOIN buses b`: two tables. `t` and `b` are **aliases**, short names for the tables in this
   query, so you can write `t.id` instead of `trips.id`.
2. `ON b.id = t.bus_id`: a trip row and a bus row belong together when the bus's id equals the trip's `bus_id`.
   This is exactly the foreign key you saw in `\d trips`.
3. The result rows have the columns of **both** tables, so `SELECT` can take `departs_at` from the trip and
   `operator` from the bus.

Think of it as: for every trip, find the bus whose id matches, and glue the two rows side by side. Trip 42 runs
on an AC seater from Kaveri Travels.

When both tables have a column with the same name, you must say which one you mean, or Postgres refuses:

```sql
SELECT id, name FROM routes JOIN cities ON cities.id = routes.from_city_id LIMIT 1;
```

```text
ERROR:  column reference "id" is ambiguous
LINE 1: SELECT id, name FROM routes JOIN cities ON cities.id = route...
               ^
```

"Ambiguous" means that it could be one or the other: `routes` and `cities` both have an `id`. Write `routes.id` (or `r.id`
with an alias) and the error is gone.

**Check yourself:** in `ON b.id = t.bus_id`, which side is the primary key and which the foreign key? (`b.id` is
the bus's primary key; `t.bus_id` is the trip's foreign key pointing at it.)
:::

:::step{type=example title="Worked example: who sits where on trip 42"}
A booking knows its passenger only by `passenger_id`. To show names on a seat map, join `bookings` to
`passengers`:

```sql
SELECT b.id, b.seat_no, p.name
FROM bookings b
JOIN passengers p ON p.id = b.passenger_id
WHERE b.trip_id = 42 AND b.status = 'confirmed'
ORDER BY b.seat_no
LIMIT 4;
```

```text
 id  | seat_no |    name
-----+---------+-------------
 936 |       1 | Sana Pillai
 937 |       2 | Pooja Rao
 938 |       3 | Zoya Rao
 939 |       4 | Vikram Rao
(4 rows)
```

1. `FROM bookings b JOIN passengers p ON p.id = b.passenger_id`: each booking finds its passenger.
2. `WHERE` filters the **joined** rows: only trip 42, only confirmed. Conditions can use columns from either
   table.
3. `ORDER BY` and `LIMIT` work exactly as before.

**More than two tables.** A query can join as many tables as it needs, one `JOIN ... ON ...` after another. This map shows
the ways between Safar's six tables. Each arrow is a foreign key, with its column beside it, and it points at the `id` of
the other table:

```text
+----------+   trip_id    +-------+   bus_id    +-------+
| bookings |------------->| trips |------------>| buses |
+----------+              +-------+             +-------+
     |                        |
     | passenger_id           | route_id
     v                        v
+------------+            +--------+  from_city_id  +--------+
| passengers |            | routes |--------------->| cities |
+------------+            +--------+   to_city_id   +--------+
     |                                                   ^
     |  city_id                                          |
     +---------------------------------------------------+
```

So every `ON` compares the column on an arrow with the `id` that the arrow points at. Here is trip 42 again, now with its
bus **and** its route. From `trips`, that is two arrows, so it takes two joins:

```sql
SELECT t.id, b.operator, r.distance_km
FROM trips t
JOIN buses b ON b.id = t.bus_id
JOIN routes r ON r.id = t.route_id
WHERE t.id = 42;
```

```text
 id |    operator    | distance_km
----+----------------+-------------
 42 | Kaveri Travels |         710
(1 row)
```

**The same table twice.** Sometimes one row points at the same table two times. Suppose Safar keeps a list of friends who
want seats side by side, as pairs of passenger ids: 1 with 2, and 3 with 4. (`VALUES` writes such a little table straight
into the query, and the words after `AS` name it: the table is called `pairs`, and its columns `first_id` and `second_id`.
It is stored nowhere, which makes it handy for trying things out.) To show both names, join `passengers` **twice**, each
time with its own alias and its own `ON`:

```sql
SELECT a.name AS first_friend, b.name AS second_friend
FROM (VALUES (1, 2), (3, 4)) AS pairs(first_id, second_id)
JOIN passengers a ON a.id = pairs.first_id
JOIN passengers b ON b.id = pairs.second_id;
```

```text
 first_friend | second_friend
--------------+---------------
 Arjun Menon  | Anjali Joshi
 Ravi Khan    | Zoya Bose
(2 rows)
```

`a` and `b` are the same table, but they stand for two different rows of it: `a` is the passenger that `first_id` points
at, and `b` the one that `second_id` points at. One join cannot do that, because in each line of the result an alias
stands for one row only.
:::

:::step{type=predict title="Guess first"}
:::question
Safar has 2,000 passengers and 12,005 bookings, and every booking has a passenger. How many rows does
`SELECT COUNT(*) FROM passengers p JOIN bookings b ON b.passenger_id = p.id` count?
:::
- [ ] 2,000, one per passenger
- [x] 12,005, one per matching pair
- [ ] 14,005, the rows of both tables together
:::explain
A join makes one row for every **pair** that matches. A passenger with six bookings appears six times. So the count
is the number of bookings: 12,005. Joins multiply rows; keep that in mind whenever a total looks too big.
:::
:::

:::step{type=task task=route_names title="Your turn: routes with city names"}
In `05-joins/q1.sql`, list **every route** with both city names, ordered by route id. Three columns: the route's `id`, the
name of the city where it starts, called `from_city`, and the name of the city it goes to, called `to_city`.

A route points at `cities` twice, once with `from_city_id` and once with `to_city_id`. So this is the pair of friends
again, with other tables:

1. Which table do you start from, and which table do you join two times?
2. Give each of the two joins an alias that tells you which end of the route it is. What does each `ON` compare?
3. Two of the columns get a new name with `AS`. Which table alias does each of them come from?

You should see 16 rows. The first three are 1 Pune to Mumbai, 2 Mumbai to Pune, and 3 Pune to Kolhapur.

```bash run
cd /workspace/05-joins && psql -f q1.sql
```

The usual slips:

- **One join, used for both ends.** Then route 1 goes from Pune to Pune. Check says which city is there twice: the other
  end needs a join of its own.
- **One join with both keys in its `ON`**, `c.id = r.from_city_id AND c.id = r.to_city_id`: 0 rows. That asks for a city
  that is both ends of a route, and no route has one.
- **The two keys swapped**: route 1 from Mumbai to Pune. Read each `ON` aloud: "the city whose id is the route's
  `from_city_id`".
- **`column reference "name" is ambiguous`**: both joined cities have a `name`, so write the alias in front of it.

Press **Check**.
:::

:::step{type=concept title="LEFT JOIN: keep the rows that have no match"}
The join you have used is an **inner join**: it keeps only pairs that match. A row with no partner simply
disappears. Usually that is what you want. Sometimes, the rows **without** a partner are the whole point.

Here is the difference on a tiny example: three passengers, and bookings for two of them. (Both little tables are written
with `VALUES`, so nothing in Safar's tables changes.)

```sql
SELECT p.name, b.seat FROM (VALUES (1, 'Asha'), (2, 'Ravi'), (3, 'Meera')) AS p(id, name)
JOIN (VALUES (1, 12), (1, 13), (3, 7)) AS b(passenger_id, seat) ON b.passenger_id = p.id
ORDER BY p.id, b.seat;
```

```text
 name  | seat
-------+------
 Asha  |   12
 Asha  |   13
 Meera |    7
(3 rows)
```

Ravi has no booking, so the inner join dropped him. The same query with `LEFT JOIN` instead of `JOIN`:

```sql
SELECT p.name, b.seat FROM (VALUES (1, 'Asha'), (2, 'Ravi'), (3, 'Meera')) AS p(id, name)
LEFT JOIN (VALUES (1, 12), (1, 13), (3, 7)) AS b(passenger_id, seat) ON b.passenger_id = p.id
ORDER BY p.id, b.seat;
```

```text
 name  | seat
-------+------
 Asha  |   12
 Asha  |   13
 Ravi  |
 Meera |    7
(4 rows)
```

`LEFT JOIN` keeps **every row of the left table** (the one before `JOIN`). When a row has no match on the right,
it still appears once, with **NULL** in every column from the right table. Ravi's seat is NULL.

That gives you a classic pattern: **find what has no match**, with a `LEFT JOIN` and then a `WHERE` that keeps only the
rows whose right side is NULL. Which trips did nobody book? Start from the trips, keep all of them, and look for those
without a booking:

```sql
SELECT t.id, t.departs_at
FROM trips t
LEFT JOIN bookings b ON b.trip_id = t.id
WHERE b.id IS NULL
ORDER BY t.id
LIMIT 5;
```

```text
 id |     departs_at
----+---------------------
  1 | 2026-11-01 09:00:00
  3 | 2026-11-01 21:30:00
  9 | 2026-11-01 21:30:00
 10 | 2026-11-01 22:45:00
 12 | 2026-11-01 06:30:00
(5 rows)
```

A real booking always has an id. So where `b.id` is NULL, there is no booking.

Passengers can be without a booking too. Count the rows with both kinds of join:

```sql
SELECT COUNT(*) FROM passengers p JOIN bookings b ON b.passenger_id = p.id;
```

```text
 count
-------
 12005
(1 row)
```

```sql
SELECT COUNT(*) FROM passengers p LEFT JOIN bookings b ON b.passenger_id = p.id;
```

```text
 count
-------
 12008
(1 row)
```

Three more rows with the `LEFT JOIN`. Each one is a passenger with no booking at all, kept with NULLs on the
booking side. Who are they? That is your next task.

:::diagram{name="left-join"}
An inner join keeps only matching pairs; a left join keeps every left row, with NULLs where nothing matches.
:::
:::

:::step{type=task task=never_booked title="Your turn: passengers who never booked"}
Safar wants to send a welcome offer to people who signed up but never booked. In `05-joins/q2.sql`, list **the
passengers who have never booked anything**: their `id` and `name`, ordered by id.

The trips that nobody booked are your model. Answer these before you type:

1. Whose rows must all stay in the result, even without a match? That table comes first, in front of `LEFT JOIN`.
2. What connects a booking to its passenger? That is your `ON`.
3. How do you recognise a passenger for whom no booking was found?

You should see the three passengers that the two counts promised: 304 Zoya Bose, 1075 Dev Desai and 1123 Ravi Kulkarni.

```bash run
cd /workspace/05-joins && psql -f q2.sql
```

The usual slips:

- **`JOIN` instead of `LEFT JOIN`.** The inner join has already dropped the passengers without bookings, so nobody is left
  to find: 0 rows.
- **`bookings` in front of `LEFT JOIN`.** Then every booking stays, and the passengers without one are dropped after all:
  0 rows again.
- **No `WHERE`**: 12,008 rows. The join has kept the three you are looking for, but it does not pick them out.
- **`= NULL`**: 0 rows again, and Check reminds you to write `IS NULL`.

Press **Check**.
:::

:::step{type=concept title="The other joins: a table with itself, RIGHT, FULL and CROSS"}
Four more joins, each for one kind of question. You will write them less often, and you should know them when you meet them.

**A table joined with itself.** Kolhapur (city 4) has only one route, to Pune. Where can you get from Kolhapur if you change
the bus once? You need two rows of the **same** table side by side: the route that leaves Kolhapur, and a second one that
starts where the first one ends. So `routes` stands in the query twice, with two aliases, and the `ON` connects the two rides:

```sql
SELECT c.name AS to_city, leg1.distance_km + leg2.distance_km AS km
FROM routes leg1
JOIN routes leg2 ON leg2.from_city_id = leg1.to_city_id
JOIN cities c ON c.id = leg2.to_city_id
WHERE leg1.from_city_id = 4 AND leg2.to_city_id <> 4
ORDER BY km;
```

```text
  to_city  |  km
-----------+------
 Mumbai    |  380
 Panaji    |  680
 Hyderabad |  790
 Nagpur    |  940
 Bengaluru | 1070
(5 rows)
```

Five cities with one change. This is called a **self-join**, and you need one whenever a row belongs to another row of its own
table: an employee and the manager, a comment and the reply to it.

**RIGHT JOIN** is `LEFT JOIN` seen from the other side: it keeps every row of the table **after** `JOIN`. The passengers from
the last example come second here, and Ravi is still in the list:

```sql
SELECT p.name, b.seat FROM (VALUES (1, 12), (1, 13), (3, 7)) AS b(passenger_id, seat)
RIGHT JOIN (VALUES (1, 'Asha'), (2, 'Ravi'), (3, 'Meera')) AS p(id, name) ON b.passenger_id = p.id
ORDER BY p.id, b.seat;
```

```text
 name  | seat
-------+------
 Asha  |   12
 Asha  |   13
 Ravi  |
 Meera |    7
(4 rows)
```

Most people swap the two tables and write `LEFT JOIN`, because it reads more easily.

**FULL JOIN** keeps the rows without a match on **both** sides. That is the way to compare two lists that should agree. Here are
three bookings, and three payments from the bank:

```sql
SELECT b.id AS booking, b.fare, p.booking_id AS paid_for, p.amount
FROM (VALUES (1, 330), (2, 240), (3, 506)) AS b(id, fare)
FULL JOIN (VALUES (1, 330), (3, 506), (8, 720)) AS p(booking_id, amount) ON p.booking_id = b.id
ORDER BY COALESCE(b.id, p.booking_id);
```

```text
 booking | fare | paid_for | amount
---------+------+----------+--------
       1 |  330 |        1 |    330
       2 |  240 |          |
       3 |  506 |        3 |    506
         |      |        8 |    720
(4 rows)
```

Two rows need a phone call: booking 2 was never paid, and somebody paid for a booking 8 that Safar does not know. An inner
join would have hidden both.

**CROSS JOIN** pairs **every** row with **every** row, so it has no `ON`. It is right when you want all combinations, such as an
empty timetable to fill in:

```sql
SELECT k.kind, d.day
FROM (VALUES ('AC sleeper'), ('AC seater'), ('non-AC seater')) AS k(kind)
CROSS JOIN (VALUES ('Saturday'), ('Sunday')) AS d(day)
ORDER BY k.kind, d.day;
```

```text
     kind      |   day
---------------+----------
 AC seater     | Saturday
 AC seater     | Sunday
 AC sleeper    | Saturday
 AC sleeper    | Sunday
 non-AC seater | Saturday
 non-AC seater | Sunday
(6 rows)
```

Three kinds times two days are six rows. With real tables the number grows fast, and that is a mistake everybody makes once.
Older queries write their tables with a comma between them, and the condition in `WHERE`. If the condition is forgotten, the
result is a cross join:

```sql
SELECT COUNT(*) FROM trips, buses;
```

```text
 count
-------
  7680
(1 row)
```

480 trips times 16 buses. With `JOIN` this cannot happen to you: a `JOIN` without its `ON` is a syntax error.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`SELECT ... FROM cities c LEFT JOIN routes r ON r.from_city_id = c.id`. A new city with no routes yet is in
`cities`. Is it in the result?
:::
- [ ] No, because there is no route that matches it
- [ ] Yes, once for every route in the table
- [x] Yes, once, with NULL in the route columns
:::explain
A left join keeps every row of the left table. The new city appears once, with NULLs on the right side, which is
exactly how you would find "cities without routes".
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A query joins `trips` (480 rows) and `bookings` (12,005 rows) on `b.trip_id = t.id`, then sums `t.fare_paise`.
Why is the total far bigger than the sum of all fares? (We ran both: 40,155,000 paise for all 480 fares, and
953,617,000 after the join, almost 24 times as much.)
:::
- [x] The fare of a trip is added once for each of its bookings, not once in all
- [ ] The cancelled bookings are counted as well as the confirmed ones
- [ ] Without a `WHERE`, every trip is paired with every booking
:::explain
Joins multiply rows: a trip with 30 bookings appears 30 times, and its fare is added 30 times. (Cancelled bookings are only
one in eight, so they cannot explain so much.) Whenever you add up a value from the "one" side after joining it to the
"many" side, you count it many times. Chapter 6 shows how to total properly.
:::
:::

:::step{type=deep-dive title="Go deeper: how Postgres runs a join"}
**How Postgres joins.** For each join, the planner picks a method: a **nested loop** (for each row on one side, look
up its partners, great with an index), a **hash join** (build a hash table of one side in memory, then stream the
other side through it), or a **merge join** (sort both sides by the key and walk them together). `EXPLAIN` shows
which one it chose. You still just say what you want.

**USING.** When both key columns have the same name, `JOIN cities USING (city_id)` is a shorter `ON`.
:::

:::step{type=recap}
You can now:

- join tables along their keys with `JOIN ... ON ...`, using aliases and naming columns that exist in both;
- join one table twice under two aliases, as for a route's two cities;
- explain why a join multiplies rows, one per matching pair;
- keep unmatched rows with `LEFT JOIN`, and find "what has no match" with `IS NULL` on the right side;
- join a table with itself, compare two lists with `FULL JOIN`, and recognise a cross join, wanted or by accident.

Next, chapter 6: totals per group, with GROUP BY.

:::photo{src="/lesson-images/sql/sql-05-notes.webp" alt="Handwritten notes about joins: JOIN ... ON a.id = b.a_id; one row per matching pair; joins multiply rows!; LEFT JOIN keeps every left row; no match? WHERE b.id IS NULL" ai="true"}
One page of notes for this chapter.
:::
:::
