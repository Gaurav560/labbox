:::step{type=story title="Feeder 41 trips"}
Saturday, 02:10. Feeder 41, an 11 kV line out of substation 5, trips in a storm. The field crew will need about three
hours. Gridpay must send every consumer on that feeder an SMS ("Power is off in your area; your balance is not being
used"), with their name, phone and last recharge, so support can answer calls.

The outage tool's query works, and takes over five seconds for 250 meters. And while you look at its plan, you notice
something odd: Postgres expected **12** meters on feeder 41. There are 250.

Nandini: "The planner chooses a plan from its estimates. When an estimate is twenty times wrong, the plan it picked
was the right plan for a different query. Tonight, learn where estimates come from, and how joins are chosen."

:::mission
Fix the planner's estimate for the meters on one feeder; then rewrite the outage list so Postgres reads the recharges
once instead of 250 times.
:::
:::

:::step{type=concept title="Where estimates come from"}
The planner never counts rows before choosing a plan; that would cost as much as running the query. It estimates, from
**statistics** that `ANALYZE` collects (automatically, through autovacuum, or when you run it). ANALYZE reads a random
sample of each table (30,000 rows with the default settings) and stores, per column, in the view **`pg_stats`**:

| Column of pg_stats | Means |
|---|---|
| `n_distinct` | how many different values (a negative number is a fraction of the rows: -1 means "all different") |
| `null_frac` | the share of NULLs |
| `most_common_vals`, `most_common_freqs` | the most frequent values and how often each appears |
| `histogram_bounds` | the other values, cut into equal-sized buckets, for ranges like `>` and `<` |
| `correlation` | how well the column's order matches the rows' physical order (1 or -1: perfectly) |

Captured for `meters`:

```text
    attname    | n_distinct | null_frac |                   mcv                    |                  freqs                   | correlation
---------------+------------+-----------+------------------------------------------+------------------------------------------+-------------
 tariff        |          2 |         0 | {residential,commercial}                 | {0.8571333,0.14286667}                   |  0.75631106
 id            |         -1 |         0 |                                          |                                          |           1
 feeder_id     |        200 |         0 | {44,142,22,92}                           | {0.0057333335,0.005633333,0.0056,0.0056} | 0.007165811
 substation_id |         20 |         0 | {3,2,10,16,14,17,19,6,11,1,8,18,5,7,15,2 | {0.051533334,0.051266667,0.050666668,0.0 | 0.051905487
```

20 substations, 200 feeders. So `substation_id = 5` matches about 1/20 of the meters, and `feeder_id = 41` about
1/200. For **both** conditions together, the planner assumes they are unrelated and **multiplies**:

50,000 × 1/20 × 1/200 = **12.5**, rounded to 12.

But they are related: every feeder belongs to exactly one substation, so all 250 meters of feeder 41 are in
substation 5. The second condition removes nothing. The plan, from `outage.sql`:

```text
 Bitmap Heap Scan on meters  (cost=4.41..49.14 rows=12 width=42) (actual time=0.042..0.289 rows=250.00 loops=1)
   Recheck Cond: ((substation_id = 5) AND (feeder_id = 41))
```

`rows=12`, `actual ... rows=250.00`: twenty times off. Each condition alone is estimated well (2,488 against 2,500, and
249 against 250); only the combination is wrong.
:::

:::step{type=concept title="Why a wrong estimate matters"}
Every choice in a plan depends on how many rows the planner expects: an index or a full scan, which join method, which
table first, whether a sort fits in memory. Tonight, 250 meters is small enough that the plan Postgres picked for 12
still works. Estimates multiply through a plan, though: a join estimated at 12 rows feeds the next join with 12, and so
on, and a plan built for a few rows can be very slow for many thousands.

So the habit, whenever a query is slow: compare `rows=` (the estimate) with `actual rows` on every node, from the
inside out. **The first node where they are far apart is usually where the plan went wrong.**

Postgres can learn that two columns go together with **extended statistics**:

```sql
CREATE STATISTICS meters_feeder_stats (dependencies) ON substation_id, feeder_id FROM meters;
ANALYZE meters;
```

`dependencies` measures **functional dependencies**: how far knowing one column tells you the other. After ANALYZE:

```text
   statistics_name   |         attnames          |                        dependencies
---------------------+---------------------------+------------------------------------------------------------
 meters_feeder_stats | {feeder_id,substation_id} | [{"attributes": [6], "dependency": 7, "degree": 1.000000}]
```

Column 6 (`feeder_id`) determines column 7 (`substation_id`) with degree 1.0: always. Two other kinds exist:
`ndistinct` (how many distinct *combinations*, for GROUP BY estimates) and `mcv` (the most common combinations).
:::

:::step{type=predict title="Guess first"}
:::question
You run `CREATE STATISTICS ... ON substation_id, feeder_id FROM meters;` and then `EXPLAIN` the outage query straight
away. What estimate do you see?
:::
- [ ] About 250 at once
- [x] Still 12: a statistics object is only a definition until ANALYZE fills it
- [ ] An error: you must restart
:::explain
Captured: `rows=12` right after CREATE STATISTICS, and `rows=249` after `ANALYZE meters`. Like ordinary statistics,
extended statistics are collected by ANALYZE (and by autovacuum, later).
:::
:::

:::step{type=task task=fix_estimate title="Your turn: teach the planner" file="06-reading-plans/stats.sql" line="3-4"}
Give the planner the dependency between the two columns.

Step by step:

1. Run `psql -f outage.sql`: `rows=12`, `actual rows=250`.
2. In `stats.sql`: `CREATE STATISTICS meters_feeder_stats (dependencies) ON substation_id, feeder_id FROM meters;`
3. Then `ANALYZE meters;`
4. Run it, then `outage.sql` again:

```text
 Bitmap Heap Scan on meters  (cost=6.84..636.24 rows=249 width=42) (actual time=...)
```

249 against 250. With a third condition the dependency still helps: `AND tariff = 'commercial'` is now estimated at 35
rows, and there are 36.

The usual slip: **forgetting `ANALYZE`**. The statistics object exists but holds nothing yet; Check says so.

Press **Check**.
:::

:::step{type=concept title="Three ways to join"}
To join two tables, Postgres has three methods. We joined the 7,142 commercial meters to their wallets with each one
(turning the others off with `SET enable_hashjoin = off` and similar, which you should only ever do to learn):

:::diagram{name="pg-joins"}
Nested loop: an index lookup per outer row. Hash join: a hash table of one side, the other read once. Merge join: both sides sorted, walked together.
:::

```text
   ->  Hash Join (actual time=3.061..5.800 rows=7142.00 loops=1)
         Hash Cond: (w.meter_id = m.id)
 Execution Time: 5.988 ms
   ->  Merge Join (actual time=2.231..8.140 rows=7142.00 loops=1)
 Execution Time: 8.381 ms
   ->  Nested Loop (actual time=0.147..6.344 rows=7142.00 loops=1)
         ->  Index Scan using wallets_pkey on wallets w (actual time=0.000..0.000 rows=1.00 loops=7142)
 Execution Time: 6.558 ms
```

The planner picked the hash join, and it was the fastest. The number to watch in a nested loop is **`loops`**: the
inner side runs once for every outer row. 7,142 index lookups of a microsecond each is fine. 250 full scans of a
million rows is not, and that is the outage list.
:::

:::step{type=concept title="The outage list, read from its plan"}
The outage query asks for each meter's last recharge with a **subquery in the SELECT list**:

```sql
SELECT m.serial, c.name, c.phone,
       (SELECT max(r.created_at) FROM recharges r WHERE r.meter_id = m.id) AS last_recharge
FROM meters m JOIN consumers c ON c.id = m.consumer_id
WHERE m.substation_id = 5 AND m.feeder_id = 41
ORDER BY m.serial;
```

Its plan, shortened:

```text
 Sort (actual time=5555.740..5555.744 rows=250.00 loops=1)
   ->  Nested Loop (actual time=26.096..5555.444 rows=250.00 loops=1)
         ->  Bitmap Heap Scan on meters m (actual time=0.075..0.912 rows=250.00 loops=1)
         ->  Index Scan using consumers_pkey on consumers c (actual time=0.005..0.005 rows=1.00 loops=250)
         SubPlan expr_1
           ->  Aggregate (actual time=22.210..22.210 rows=1.00 loops=250)
                 Buffers: shared hit=2130250
                 ->  Seq Scan on recharges r (actual time=1.218..22.202 rows=19.95 loops=250)
                       Filter: (meter_id = m.id)
                       Rows Removed by Filter: 999956
 Execution Time: 5555.829 ms
```

A **SubPlan** is a subquery run once per row of the outer query: `loops=250`. Each run reads all of `recharges`
(about 22 ms) to find one meter's 20 recharges. 250 × 22 ms is the 5.6 seconds, and `shared hit=2130250` pages is
the whole table, 250 times.

Written as a join instead, Postgres reads `recharges` **once**, hashes the 250 meters, and keeps each meter's maximum:

```text
 ->  Hash Right Join (actual time=0.196..41.145 rows=4988.00 loops=1)
       Hash Cond: (r.meter_id = m.id)
       ->  Seq Scan on recharges r (actual time=0.005..19.617 rows=999976.00 loops=1)
 Execution Time: 44.974 ms
```

45 ms instead of 5,556: about 120 times faster, with no new index. "Right join" is the hash join's way of saying it
keeps every meter from the hashed side even without a recharge.
:::

:::step{type=task task=join_plan title="Your turn: read recharges once" file="06-reading-plans/last_recharge.sql" line="3-4"}
Rewrite `last_recharge.sql` as a join with GROUP BY.

Step by step:

1. Run `EXPLAIN ANALYZE` on the query first (paste it after `EXPLAIN ANALYZE` in psql): find the SubPlan and its
   `loops=250`.
2. Remove the subquery from the SELECT list and put `max(r.created_at) AS last_recharge` in its place.
3. Add `LEFT JOIN recharges r ON r.meter_id = m.id` after the join to consumers.
4. Add `GROUP BY m.serial, c.name, c.phone` before the `ORDER BY`.
5. Run it: 250 rows, and the first one has no last recharge at all:

```text
   serial   |    name     |   phone    |         last_recharge
------------+-------------+------------+-------------------------------
 GP00000160 | Rohan Patil | 9001267040 |
 GP00000360 | Aarti Patil | 9002850840 | 2026-11-19 13:06:37.611712+00
 GP00000560 | Isha Patil  | 9004434640 | 2026-11-27 15:23:29.326279+00
```

Meter GP00000160 was installed yesterday and has never been recharged. That is why it must be a **LEFT** join.

The usual slips, each caught by Check: **`JOIN` instead of `LEFT JOIN`** (GP00000160 disappears from the outage
list, and its consumer gets no SMS), and **`LEFT JOIN LATERAL (SELECT max(...) ...)`**, which looks like a join but
still runs the subquery once per meter (`loops=250`).

Press **Check**. It compares your rows and reads your plan.
:::

:::step{type=history title="The cost-based optimizer"}
In 1979, Pat Selinger and colleagues at IBM Research published "Access Path Selection in a Relational Database
Management System", from the System R project. It described what you used tonight: estimate how many rows each step
produces from statistics, give each possible plan a cost, and pick the cheapest, including the order of joins.

:::photo{src="/lesson-images/postgres/pat-selinger.webp" alt="Pat Selinger smiling, in a blue jacket, at an event with posters on the wall behind" credit="Jacek Ambroziak and Sam Madden" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File%3A01_Pat_Selinger_-_Stonebraker70_%28cropped%29.jpg"}
Pat Selinger at Michael Stonebraker's 70th birthday celebration.
:::

Nearly every SQL database since has a "Selinger-style" optimizer, Postgres included. Extended statistics, which you
used tonight, arrived much later: functional dependencies and ndistinct in PostgreSQL 10 (2017), most-common-value
lists in 12 (2019).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In a plan, a node shows `rows=40` and `actual ... rows=38000`. What do you suspect first?
:::
- [ ] The disk is slow
- [x] The planner's statistics: missing, out of date, or unable to see that two conditions go together
- [ ] work_mem is too small
:::explain
Run ANALYZE on the tables involved and look again. If the estimate stays wrong and several columns are filtered
together, consider extended statistics.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In a nested loop, the inner node shows `loops=250`. What does its `actual time` mean?
:::
- [ ] The total for all 250 runs
- [x] The average time of one run: multiply by loops for the total
- [ ] The time of the last run only
:::explain
`actual time=1.218..22.202 ... loops=250` means each run took about 22 ms, so the node cost about 5.5 seconds in all.
Rows are averages per loop too (`rows=19.95`).
:::
:::

:::step{type=deep-dive title="Go deeper: more about statistics and joins"}
**default_statistics_target** (100) sets how many most-common values and histogram buckets ANALYZE keeps, and the
sample size (300 times it). For one skewed column: `ALTER TABLE ... ALTER COLUMN ... SET STATISTICS 1000;` then
ANALYZE.

**Stale statistics.** After a bulk load, run ANALYZE yourself: autovacuum's analyze comes only after a share of the
table has changed (`autovacuum_analyze_scale_factor`, 10%), and the planner meanwhile believes the old numbers.

**Many joins.** With up to 8 tables (`join_collapse_limit`), Postgres considers every join order. Beyond
`geqo_threshold` (12 tables), it switches to a genetic search that finds a good order without trying them all.

**Correlated subqueries are not always bad.** With an index on `recharges (meter_id, created_at)`, the SubPlan would
be 250 fast index lookups. Reading the plan tells you which shape fits the data you have.

**`auto_explain`.** This module writes the plan of every slow query to the server log, with actual rows, so you can
read the plan of a query that was slow at 02:10 when you look at 09:00.
:::

:::step{type=recap}
You can now:

- read the statistics behind estimates in `pg_stats`, and explain why the planner multiplies conditions;
- find the node where estimate and reality part, and fix correlated columns with extended statistics and ANALYZE;
- name the three join methods, when each fits, and read `loops` in a nested loop;
- recognise a SubPlan that runs once per row, and rewrite it as a LEFT JOIN with GROUP BY.

Next, chapter 7: the right index for the job, from partial indexes to BRIN.
:::
