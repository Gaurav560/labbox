:::step{type=story title="How much did each operator earn in November?"}
At the end of every month Safar pays its bus operators, and the finance team asks the same questions: how much
did each operator earn? Which route is the busiest? Who are our most loyal passengers?

Each answer is a **total**: not a list of rows, but a number per group. One total for Kaveri Travels, one for
Konkan Lines, and so on. That is what `GROUP BY` does, and with it SQL turns from a way of finding rows into a way
of **summarising** them. Reports, dashboards, invoices and monthly reviews are all built from this one idea.

Businesses printed totals per group long before SQL. An accounting machine like this IBM 407 read punched cards sorted by customer, added up each customer's amounts, and printed a subtotal every time the customer changed. GROUP BY does the same, without the cards.

:::photo{src="/lesson-images/sql/ibm-407.webp" alt="A woman operating a large grey IBM 407 accounting machine in an office, with card cabinets along the wall" credit="Pauli Lehtioksa" license="Public domain" source="https://commons.wikimedia.org/wiki/File:IBM-407-at-Nokia.jpg"}
An IBM 407 accounting machine at Nokia.
:::

:::mission
Total November's confirmed revenue per bus operator, and find Safar's busiest route.
:::
:::

:::step{type=concept title="Aggregates: many rows in, one value out"}
An **aggregate function** takes many rows and returns one value. You have met `COUNT(*)` already. Here are its four
companions: `SUM` adds the values up, `AVG` gives their average, and `MIN` and `MAX` the smallest and the largest. Open
psql, and try all five on the confirmed bookings:

```bash run
psql
```

```sql
SELECT COUNT(*), SUM(amount_paise), AVG(amount_paise), MIN(amount_paise), MAX(amount_paise)
FROM bookings WHERE status = 'confirmed';
```

```text
 count |    sum    |        avg         |  min  |  max
-------+-----------+--------------------+-------+--------
 10464 | 833231200 | 79628.363914373089 | 24000 | 184800
(1 row)
```

10,464 confirmed bookings brought in 833,231,200 paise: **Rs 83.3 lakh** in November. The average fare was about
Rs 796, the cheapest Rs 240 and the dearest Rs 1,848.

`AVG` gives many decimals. Tidy it with `round` (chapter 3), and convert to rupees on the way:

```sql
SELECT round(AVG(amount_paise) / 100.0, 2) AS average_rupees FROM bookings WHERE status = 'confirmed';
```

```text
 average_rupees
----------------
         796.28
(1 row)
```

A useful addition is `FILTER`: it lets one aggregate look at only some of the rows, so one query can give several counts:

```sql
SELECT COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled, COUNT(*) AS total FROM bookings;
```

```text
 cancelled | total
-----------+-------
      1541 | 12005
(1 row)
```

**Check yourself:** what does `MAX(distance_km)` on `routes` return, one row or sixteen? (One row: the longest
distance, 840.)
:::

:::step{type=example title="Worked example: one total per group"}
`GROUP BY` splits the rows into groups that share a value, and runs the aggregates once **per group**. How many
buses, and how many seats, of each kind?

```sql
SELECT kind, COUNT(*) AS buses, SUM(seats) AS seats
FROM buses
GROUP BY kind
ORDER BY kind;
```

```text
     kind      | buses | seats
---------------+-------+-------
 AC seater     |     5 |   200
 AC sleeper    |     7 |   210
 non-AC seater |     4 |   180
(3 rows)
```

Picture what happened:

1. `FROM buses`: 16 rows.
2. `GROUP BY kind`: put them in three piles, one per kind.
3. `SELECT kind, COUNT(*), SUM(seats)`: for each pile, one result row: the kind, how many buses, how many seats.
4. `ORDER BY kind`: sort the three result rows.

:::trace{title='GROUP BY kind, seven of the buses'}
| bus | kind | AC seater pile | AC sleeper pile | non-AC seater pile | note |
|---|---|---|---|---|---|
| 1 | AC sleeper |  | 1 bus, 30 seats |  | The first bus starts the AC sleeper pile. |
| 2 | AC seater | 1 bus, 40 seats | 1 bus, 30 seats |  | A new kind starts a new pile. |
| 3 | AC sleeper | 1 bus, 40 seats | 2 buses, 60 seats |  | Same kind as bus 1: same pile. |
| 4 | non-AC seater | 1 bus, 40 seats | 2 buses, 60 seats | 1 bus, 45 seats | A third pile. |
| 5 | AC seater | 2 buses, 80 seats | 2 buses, 60 seats | 1 bus, 45 seats | Each pile keeps its own count and sum. |
| 6 | AC sleeper | 2 buses, 80 seats | 3 buses, 90 seats | 1 bus, 45 seats | And so on, for all 16 buses. |
| 7 | non-AC seater | 2 buses, 80 seats | 3 buses, 90 seats | 2 buses, 90 seats | At the end, each pile becomes one result row. |
:::

The rule that follows from the piles: **every column in `SELECT` must either be in `GROUP BY` or be inside an
aggregate**. A pile of AC sleepers has many operators; which one should Postgres show? It refuses to guess:

```sql
SELECT kind, operator, COUNT(*) FROM buses GROUP BY kind;
```

```text
ERROR:  column "buses.operator" must appear in the GROUP BY clause or be used in an aggregate function
LINE 1: SELECT kind, operator, COUNT(*) FROM buses GROUP BY kind;
                     ^
```

Group by `kind, operator` instead, and you get one row per pair.

**Join first, then group.** Often the thing you group by lives in another table than the thing you count. Which home
cities do the travellers on trip 42 come from? A booking knows its passenger, and a passenger knows their city, so the
query walks from table to table, and groups at the end:

```sql
SELECT c.name, COUNT(*) AS travellers
FROM bookings b
JOIN passengers p ON p.id = b.passenger_id
JOIN cities c ON c.id = p.city_id
WHERE b.trip_id = 42 AND b.status = 'confirmed'
GROUP BY c.name
ORDER BY travellers DESC, c.name;
```

```text
   name    | travellers
-----------+------------
 Chennai   |          6
 Panaji    |          6
 Pune      |          5
 Kolhapur  |          4
 Mumbai    |          4
 Nagpur    |          4
 Bengaluru |          3
 Hyderabad |          3
(8 rows)
```

1. `FROM` and the two `JOIN`s: every booking gets its passenger and the passenger's home city beside it.
2. `WHERE`: only the confirmed bookings of trip 42 stay. Rows are filtered **before** they are put in piles.
3. `GROUP BY c.name`: one pile for each city.
4. `ORDER BY travellers DESC, c.name`: you may sort by a name that you gave in `SELECT` (the deep dive of chapter 3 said
   why). `c.name` is the tie-breaker.
:::

:::step{type=predict title="Guess first"}
:::question
`SELECT status, COUNT(*) FROM bookings GROUP BY status` runs over 12,005 bookings. How many rows does it return?
:::
- [ ] 12,005, one for each booking
- [ ] 1, with the number of all bookings
- [x] 2, one for each status
:::explain
One row per group, and there are two statuses. It answered `confirmed 10464` and `cancelled 1541`.
:::
:::

:::step{type=task task=q_revenue_by_outlet title="Your turn: revenue per operator"}
Finance needs the payouts. In `06-totals/q1.sql`, return the **confirmed revenue of each bus operator** in November,
biggest first. Two columns: the `operator`, and the total of `amount_paise` with the name `revenue_paise`.

The travellers' home cities are your model: walk from table to table, filter the rows, group, sort.

1. The money is on the booking and the operator is on the bus. A booking does not know its bus. Which table stands between
   them, and which two `ON` conditions connect the three? (`\d bookings` and `\d trips` show the keys. Give `buses` an alias
   such as `bu`, if `b` is already the booking.)
2. Which bookings bring in no money? Leave them out before you group.
3. One pile for each what? And which aggregate gives money, rather than a number of bookings?

You should see five rows. Kaveri Travels comes first with 207,934,600 paise, about Rs 20.8 lakh.

```bash run
cd /workspace/06-totals && psql -f q1.sql
```

The usual slips:

- **Cancelled bookings included.** Then operators are paid for seats that were given back, and Kaveri's total grows to
  235,628,000. Check says that the money of cancelled bookings is in your totals.
- **No `GROUP BY`.** Postgres refuses: `column "bu.operator" must appear in the GROUP BY clause`, the same error as above.
- **Grouped by the bus.** That gives 16 rows, one for each bus. Finance wants one row for each operator.
- **An `ON` is missing.** With two `JOIN`s and one `ON`, Postgres says `syntax error at or near "WHERE"`. Every `JOIN` needs
  its own.
- **The wrong key.** `bu.id = t.route_id` gives the same five totals today, because bus 1 runs route 1, bus 2 route 2, and so
  on. Check puts half of the trips on another bus for a moment, and then the money goes to the wrong operators. The bus of a
  trip is `t.bus_id`.

Press **Check**.
:::

:::step{type=concept title="Groups you compute: bookings per week"}
You can group by anything you can compute, not only by a column that is there. Reports often want a number per week or per
month, and `date_trunc` (chapter 4) gives every moment of a week the same value, its Monday. So all bookings of one week land
in one pile:

```sql
SELECT date_trunc('week', booked_at)::date AS week_from, COUNT(*) AS bookings
FROM bookings
GROUP BY week_from
ORDER BY week_from;
```

```text
 week_from  | bookings
------------+----------
 2026-10-12 |       43
 2026-10-19 |     1069
 2026-10-26 |     2343
 2026-11-02 |     2736
 2026-11-09 |     2871
 2026-11-16 |     2224
 2026-11-23 |      719
(7 rows)
```

Most seats were booked in the two weeks from 2 November on. The first line is so small for a simple reason: the first booking
was made on a Saturday, so that week has only two days. And in the last week, few trips of November were left to book. Always
look at the edges of such a report before you speak of a rise or a fall.
:::

:::step{type=concept title="HAVING: filtering the groups"}
`WHERE` filters **rows**, before they are grouped. To filter **groups** by their totals, use `HAVING`, which runs
after grouping. Which cities have more than one route starting there?

```sql
SELECT from_city_id, COUNT(*) AS routes FROM routes
GROUP BY from_city_id HAVING COUNT(*) > 1 ORDER BY from_city_id;
```

```text
 from_city_id | routes
--------------+--------
            1 |      6
            2 |      2
            5 |      2
            6 |      2
(4 rows)
```

Pune (city 1) is Safar's hub, with six routes leaving it. `WHERE COUNT(*) > 1` would be an error (`aggregate functions
are not allowed in WHERE`): when `WHERE` runs, there are no groups and no counts yet.

`WHERE` and `HAVING` often work together, each on its own side of the grouping. Who are Safar's most loyal passengers? Only
confirmed bookings count (a condition on **rows**), and we want those with 13 or more of them (a condition on **groups**):

```sql
SELECT passenger_id, COUNT(*) AS trips FROM bookings
WHERE status = 'confirmed'
GROUP BY passenger_id
HAVING COUNT(*) >= 13
ORDER BY trips DESC, passenger_id;
```

```text
 passenger_id | trips
--------------+-------
          224 |    15
           47 |    13
          192 |    13
          667 |    13
         1113 |    13
         1219 |    13
(6 rows)
```

`WHERE` threw the cancelled bookings away, `GROUP BY` made one pile for each passenger, and `HAVING` kept the six highest
piles.

The same clause finds values that are there more than once. Which email address do two passengers share?

```sql
SELECT email, COUNT(*) AS passengers FROM passengers
GROUP BY email
HAVING COUNT(*) > 1;
```

```text
 email | passengers
-------+------------
       |        285
(1 row)
```

No address is there twice. The only line has an empty email: those are the 285 passengers without one. Two NULLs are not equal
when you compare them with `=`, but `GROUP BY` puts **all NULLs into one pile**. In a report, give that line a name with
`COALESCE(email, '(no email)')`.

The full running order of a query, now complete:

| Step | Clause | What it does |
|---|---|---|
| 1 | `FROM`, `JOIN` | which rows to start from |
| 2 | `WHERE` | keep some rows |
| 3 | `GROUP BY` | make piles |
| 4 | `HAVING` | keep some piles |
| 5 | `SELECT` | compute the columns |
| 6 | `ORDER BY`, `LIMIT` | sort and cut |
:::

:::step{type=example title="A total that is far too big"}
This mistake costs real money, because the number looks fine and nothing warns you. Chapter 5 said that a join multiplies
rows. Now watch what that does to a sum. What do the fares of all 480 trips add up to?

```sql
SELECT SUM(fare_paise) FROM trips;
```

```text
   sum
----------
 40155000
(1 row)
```

Now the same sum, with the bookings joined in:

```sql
SELECT SUM(t.fare_paise) FROM trips t JOIN bookings b ON b.trip_id = t.id;
```

```text
    sum
-----------
 953617000
(1 row)
```

Almost 24 times as much. Look at the rows that were added up, for one trip:

```sql
SELECT t.id AS trip, t.fare_paise, b.id AS booking
FROM trips t JOIN bookings b ON b.trip_id = t.id
WHERE t.id = 42 ORDER BY b.id LIMIT 3;
```

```text
 trip | fare_paise | booking
------+------------+---------
   42 |     113600 |     936
   42 |     113600 |     937
   42 |     113600 |     938
(3 rows)
```

Trip 42 has 40 bookings. So after the join its one fare stands on 40 rows, and `SUM` adds it 40 times. The trip is the "one"
side of this join, and the bookings are the "many" side. Three habits keep your totals right:

- **Add up the "many" side.** `SUM(b.amount_paise)` is safe here, because every booking stands on one row only.
- **Add up the "one" side without the join**, as in the first query. When a report needs both numbers, work out each total in
  a step of its own, and join the finished totals. Chapter 7 shows how to name such steps, and the report in chapter 14 is
  built that way.
- **Count the rows** when a total surprises you: put `COUNT(*)` beside the `SUM`. 12,005 rows for 480 trips give it away.
:::

:::step{type=task task=q_top_item title="Your turn: the busiest route"}
In `06-totals/q2.sql`, find Safar's **busiest route**: the `route_id` with the most **confirmed** bookings, and that
number of bookings. Return only the top route: one row, two columns.

You have every piece already. Think it through in the order in which the database works:

1. Where does a booking find out its route? One join is enough this time.
2. Which rows count, and what makes a pile?
3. "The most" is a matter of sorting: which way round, and by what? Then keep one row (`LIMIT`, chapter 3).

The answer is route 8, Panaji to Mumbai, with 910 confirmed bookings. (We looked at the next few too, to be sure that the
top is not a tie: route 7 has 820.)

```bash run
cd /workspace/06-totals && psql -f q2.sql
```

The usual slips:

- **Counting every booking.** With the cancelled ones, route 8 shows 1,040. It is still the top route, so only the number
  tells you that something is wrong.
- **Forgetting `DESC`** gives the quietest route instead: route 9, with 393.
- **`bus_id` instead of `route_id`** shows 8 and 910 too, but it names the busiest **bus**. The two agree only as long as every
  bus stays on its own route, and Check tries what happens when it does not.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You want operators whose confirmed revenue is over Rs 15 lakh. Where does that condition go?
:::
- [x] In `HAVING`, after the groups are made
- [ ] In `WHERE`, next to `status = 'confirmed'`
- [ ] In `ORDER BY`, next to the revenue
:::explain
The total exists only after grouping, so the filter belongs in `HAVING SUM(amount_paise) > 150000000`. "Confirmed
only" is about single rows, so it stays in `WHERE`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`SELECT kind, COUNT(*) FROM buses GROUP BY kind, operator` returns more rows than `GROUP BY kind`. Why?
:::
- [ ] It counts every bus twice, once for its kind and once for its operator
- [x] It makes one group for every pair of kind and operator
- [ ] It lists the groups by kind first, and the groups by operator below them
:::explain
Grouping by two columns makes one pile for every combination that exists. There are three kinds and thirteen pairs of kind
and operator, so you get more and smaller piles. Each bus is still counted once.
:::
:::

:::step{type=deep-dive title="Go deeper: GROUPING SETS, and counting distinct things"}
**COUNT(DISTINCT ...).** `COUNT(DISTINCT passenger_id)` counts how many different passengers booked, not how many
bookings. On big tables it is expensive, because it has to remember every value it has seen.

**Subtotals in one query.** `GROUP BY ROLLUP (operator, kind)` returns a row per operator and kind, a subtotal row
per operator, and a grand total, with NULL marking the "all" columns. `GROUPING SETS` and `CUBE` give other
combinations. Reports that once took three queries take one.

**More groups you can compute.** `GROUP BY departs_at::date` gives daily totals, and `GROUP BY extract(dow FROM departs_at)`
answers "which weekday is busiest" (0 is Sunday). Chapter 8 builds a daily total with a running sum on top.
:::

:::step{type=recap}
You can now:

- summarise rows with `COUNT`, `SUM`, `AVG`, `MIN` and `MAX`, and count some rows only with `FILTER`;
- make one total per group with `GROUP BY`, per week too, and keep every selected column grouped or aggregated;
- filter groups by their totals with `HAVING`, and rows before grouping with `WHERE`;
- notice a total that a join has multiplied, and avoid it: add up the "many" side, or add up before you join.

Next, chapter 7: queries inside queries, and naming steps with WITH.

:::photo{src="/lesson-images/sql/sql-06-notes.webp" alt="Handwritten notes about totals: COUNT, SUM, AVG, MIN, MAX; GROUP BY: one row per group; select it, group it or total it; WHERE: rows, HAVING: groups; sum the many side" ai="true"}
One page of notes for this chapter.
:::
:::
