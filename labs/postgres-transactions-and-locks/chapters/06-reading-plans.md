:::step{type=story title="Feeder 41 trips"}
Saturday, 02:10. Feeder 41, an 11 kV line out of substation 5, trips in a storm. The field crew will need about three
hours. Gridpay must send every consumer on that feeder an SMS ("Power is off in your area; your balance is not being
used"), with their name, phone and last recharge, so support can answer calls.

The outage tool's query works, and takes over five seconds for 250 meters. And while you look at its plan, you notice
something odd: Postgres expected about **12** meters on feeder 41. There are 250.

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

For four columns of `meters`:

```bash run
psql -c "SELECT attname, n_distinct, null_frac, left(most_common_vals::text, 40) AS most_common,
                left(most_common_freqs::text, 40) AS freqs, correlation
         FROM pg_stats WHERE tablename = 'meters' AND attname IN ('id', 'tariff', 'feeder_id', 'substation_id')"
```

```text
    attname    | n_distinct | null_frac |               most_common                |                  freqs                   | correlation 
---------------+------------+-----------+------------------------------------------+------------------------------------------+-------------
 tariff        |          2 |         0 | {residential,commercial}                 | {0.85686666,0.14313333}                  |   0.7524018
 id            |         -1 |         0 |                                          |                                          |           1
 feeder_id     |        200 |         0 | {35,80,101}                              | {0.005566667,0.005566667,0.005566667}    | 0.008500528
 substation_id |         20 |         0 | {2,18,9,4,12,3,19,5,10,8,11,13,14,17,7,1 | {0.052166667,0.0519,0.051033333,0.050733 | 0.053572375
(4 rows)
```

(Your numbers will be close to these and not the same: the sample is random.)

20 substations, 200 feeders. So `substation_id = 5` matches about 1/20 of the meters, and `feeder_id = 41` about
1/200. For **both** conditions together, the planner assumes they are unrelated and **multiplies**:

50,000 × 1/20 × 1/200 = **12.5**, so 12 or 13.

But they are related: every feeder belongs to exactly one substation, so all 250 meters of feeder 41 are in
substation 5. The second condition removes nothing. `outage.sql` shows the estimate next to the truth:

```bash run
cd /workspace/06-reading-plans
psql -f outage.sql
```

```text
                                                           QUERY PLAN                                                           
--------------------------------------------------------------------------------------------------------------------------------
 Bitmap Heap Scan on meters  (cost=4.42..52.72 rows=13 width=42) (actual time=0.075..0.502 rows=250.00 loops=1)
   Recheck Cond: ((substation_id = 5) AND (feeder_id = 41))
   Heap Blocks: exact=251
   Buffers: shared hit=255
   ->  Bitmap Index Scan on meters_feeder_idx  (cost=0.00..4.42 rows=13 width=0) (actual time=0.040..0.040 rows=251.00 loops=1)
         Index Cond: ((substation_id = 5) AND (feeder_id = 41))
         Index Searches: 1
         Buffers: shared hit=3
 Planning:
   Buffers: shared hit=114
 Planning Time: 0.392 ms
 Execution Time: 0.550 ms
(12 rows)
```

`rows=13`, `actual ... rows=250.00`: twenty times off. Each condition alone is estimated well (2,510 for the substation,
which has 2,500; 250 for the feeder, which has 250); only the combination is wrong.

(The inner node found 251 entries, and the table gave 250 rows. One of the meters was updated, and the index still has an
entry for its old row version, chapter 2. Postgres looked at that version and left it out.)
:::

:::step{type=concept title="Why a wrong estimate matters"}
Every choice in a plan depends on how many rows the planner expects: an index or a full scan, which join method, which
table first, whether a sort fits in memory. Tonight, 250 meters is small enough that the plan Postgres picked for 12
still works. Estimates multiply through a plan, though: a join estimated at 12 rows feeds the next join with 12, and so
on, and a plan built for a few rows can be very slow for many thousands.

So the habit, whenever a query is slow: compare `rows=` (the estimate) with `actual rows` on every node, from the
inside out. **The first node where they are far apart is usually where the plan went wrong.**

Postgres can learn that two columns go together with **extended statistics**. Here is another pair that does: a PIN code
belongs to one town. This makes a small table of addresses, 100 for each PIN code and 25 PIN codes in each town, and asks
for one PIN code *and* its town:

```bash run
psql <<'SQL'
CREATE TABLE addresses AS
  SELECT n AS id, 411001 + n % 500 AS pin_code, 'town ' || (n % 500) / 25 AS town FROM generate_series(1, 50000) AS n;
ANALYZE addresses;
SELECT count(*) FROM addresses WHERE pin_code = 411042 AND town = 'town 1';
EXPLAIN SELECT * FROM addresses WHERE pin_code = 411042 AND town = 'town 1';
SQL
```

```text
SELECT 50000
ANALYZE
 count 
-------
   100
(1 row)

                         QUERY PLAN                          
-------------------------------------------------------------
 Seq Scan on addresses  (cost=0.00..1070.00 rows=5 width=15)
   Filter: ((pin_code = 411042) AND (town = 'town 1'::text))
(2 rows)
```

100 rows, and the planner expects 5: again it multiplied. `CREATE STATISTICS` tells it which columns to look at together,
and the word in brackets says what to look for. `dependencies` measures **functional dependencies**: how far knowing one
column tells you the other.

```bash run
psql <<'SQL'
CREATE STATISTICS addresses_pin_town (dependencies) ON pin_code, town FROM addresses;
ANALYZE addresses;
EXPLAIN SELECT * FROM addresses WHERE pin_code = 411042 AND town = 'town 1';
SELECT statistics_name, attnames, dependencies FROM pg_stats_ext WHERE tablename = 'addresses';
DROP TABLE addresses;
SQL
```

```text
CREATE STATISTICS
ANALYZE
                          QUERY PLAN                           
---------------------------------------------------------------
 Seq Scan on addresses  (cost=0.00..1070.00 rows=100 width=15)
   Filter: ((pin_code = 411042) AND (town = 'town 1'::text))
(2 rows)

  statistics_name   |    attnames     |                        dependencies                        
--------------------+-----------------+------------------------------------------------------------
 addresses_pin_town | {pin_code,town} | [{"attributes": [2], "dependency": 3, "degree": 1.000000}]
(1 row)

DROP TABLE
```

100, exactly. The last result says why: column 2 (`pin_code`) determines column 3 (`town`) with degree 1.0, which means
always. The other way round it says nothing, and rightly: a town does not tell you the PIN code.

Two other kinds exist: `ndistinct` (how many distinct *combinations*, for GROUP BY estimates) and `mcv` (a list of the most
common combinations). They help with other questions about the same pair. Without a word in brackets, Postgres builds all three.
:::

:::step{type=predict title="Guess first"}
:::question
You create the statistics for `meters`, on the substation and the feeder, and `EXPLAIN` the outage query straight away,
before any `ANALYZE`. What estimate do you see?
:::
- [x] Still about 12: the statistics object is empty until ANALYZE fills it
- [ ] About 250 at once: the planner now knows that the two go together
- [ ] About 250, but only in sessions that connect from now on
:::explain
Captured: `rows=13` right after CREATE STATISTICS, as before, and `rows=250` after `ANALYZE meters`. Like ordinary statistics,
extended statistics are collected by ANALYZE (and by autovacuum, later).
:::
:::

:::step{type=task task=fix_estimate title="Your turn: teach the planner" file="06-reading-plans/stats.sql" line="3-4"}
Make the planner expect the right number of meters for one feeder. The query in `outage.sql` stays as it is; what changes
is what Postgres knows about `meters`: that a feeder tells you its substation. Write the statements in `stats.sql`, the
way you did it for the PIN codes, and run it with `psql -f stats.sql` in `/workspace/06-reading-plans`.

Then `psql -f outage.sql` should begin like this:

```text
                                                           QUERY PLAN                                                            
---------------------------------------------------------------------------------------------------------------------------------
 Bitmap Heap Scan on meters  (cost=6.85..638.37 rows=250 width=42) (actual time=0.061..0.422 rows=250.00 loops=1)
   Recheck Cond: ((substation_id = 5) AND (feeder_id = 41))
```

250 expected, 250 found (a few more or less are as good: the sample again). With a third condition the dependency still helps:
`AND tariff = 'commercial'` is now estimated at 36 rows, and there are 36.

The usual slips:

- **Stopping after the statistics object is created.** It exists, and holds nothing yet.
- **Leaving out the word in brackets.** Then the object also gets the list of common pairs, and the planner asks that list
  first. It has room for 100 pairs, and there are 200 feeders: we measured all of them, and for exactly half the planner still
  expected 12. Whether feeder 41 is on the list is a matter of luck, so Check tries 20 feeders.

Press **Check**.
:::

:::step{type=concept title="Three ways to join"}
To join two tables, Postgres has three methods. Join the 7,142 commercial meters to their wallets with each one, by
turning the others off for one connection. (`enable_hashjoin` and its relatives are for learning: never leave them off on
a real server.)

:::diagram{name="pg-joins"}
Nested loop: an index lookup per outer row. Hash join: a hash table of one side, the other read once. Merge join: both sides sorted, walked together.
:::

```bash run
Q="EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF) SELECT m.serial, w.balance_paise FROM meters m JOIN wallets w ON w.meter_id = m.id WHERE m.tariff = 'commercial'"
psql -c "$Q"
psql -c "SET enable_hashjoin = off" -c "$Q"
psql -c "SET enable_hashjoin = off" -c "SET enable_mergejoin = off" -c "$Q"
```

The first plan is the planner's own choice, a **hash join**: read the 7,142 meters into a hash table in memory, then read
`wallets` once and look every row up in it.

```text
 Hash Join (actual time=2.846..5.669 rows=7142.00 loops=1)
   Hash Cond: (w.meter_id = m.id)
   ->  Seq Scan on wallets w (actual time=0.003..0.968 rows=50000.00 loops=1)
   ->  Hash (actual time=2.817..2.818 rows=7142.00 loops=1)
         ...
 Execution Time: 5.758 ms
```

Then the **merge join**: both sides in order of the meter's id, walked together like two sorted lists.

```text
 Merge Join (actual time=2.845..6.932 rows=7142.00 loops=1)
   Merge Cond: (w.meter_id = m.id)
   ->  Index Scan using wallets_pkey on wallets w (actual time=0.005..2.651 rows=49995.00 loops=1)
         Index Searches: 1
   ->  Sort (actual time=2.835..2.929 rows=7142.00 loops=1)
         ...
 Execution Time: 7.049 ms
```

And the **nested loop**: for each meter, one lookup in the wallets' index.

```text
 Nested Loop (actual time=0.351..6.263 rows=7142.00 loops=1)
   ->  Seq Scan on meters m (actual time=0.341..2.457 rows=7142.00 loops=1)
         ...
   ->  Index Scan using wallets_pkey on wallets w (actual time=0.000..0.000 rows=1.00 loops=7142)
         Index Cond: (meter_id = m.id)
         Index Searches: 7142
 Execution Time: 6.365 ms
```

The planner picked the hash join, and it was the fastest. (The times move a
little from run to run, and with them, now and then, the order of the last two.) The number to watch in a nested loop is
**`loops`**: the inner side runs once for every outer row. 7,142 index lookups of a microsecond each is fine. 250 full
scans of a million rows is not, and that is the outage list.
:::

:::step{type=concept title="The outage list, read from its plan"}
The outage query, in `last_recharge.sql`, asks for each meter's last recharge with a **subquery in the SELECT list**. Here
it is with `EXPLAIN` in front. It takes several seconds:

```bash run
psql <<'SQL'
EXPLAIN (ANALYZE, COSTS OFF)
SELECT m.serial, c.name, c.phone,
       (SELECT max(r.created_at) FROM recharges r WHERE r.meter_id = m.id) AS last_recharge
FROM meters m JOIN consumers c ON c.id = m.consumer_id
WHERE m.substation_id = 5 AND m.feeder_id = 41
ORDER BY m.serial;
SQL
```

```text
                                             QUERY PLAN                                              
-----------------------------------------------------------------------------------------------------
 Nested Loop (actual time=22.895..5265.798 rows=250.00 loops=1)
   Buffers: shared hit=2131856
   ->  Index Scan using meters_serial_key on meters m (actual time=0.029..6.106 rows=250.00 loops=1)
         Filter: ((substation_id = 5) AND (feeder_id = 41))
         Rows Removed by Filter: 49750
         Index Searches: 1
         Buffers: shared hit=856
   ->  Index Scan using consumers_pkey on consumers c (actual time=0.007..0.007 rows=1.00 loops=250)
         Index Cond: (id = m.consumer_id)
         Index Searches: 250
         Buffers: shared hit=750
   SubPlan expr_1
     ->  Aggregate (actual time=21.024..21.024 rows=1.00 loops=250)
           Buffers: shared hit=2130250
           ->  Seq Scan on recharges r (actual time=1.150..21.006 rows=19.95 loops=250)
                 Filter: (meter_id = m.id)
                 Rows Removed by Filter: 999956
                 Buffers: shared hit=2130250
 Planning:
   Buffers: shared hit=241
 Planning Time: 0.466 ms
 Execution Time: 5265.992 ms
(22 rows)
```

Read it from the inside out, and look for the time. Finding the 250 meters took 6 ms: with the better estimate, Postgres now
walks the index on `serial`, so that the meters come out in the right order and need no sort. Their consumers took 250 times
0.007 ms. Neither is the problem.

The **SubPlan** is. A SubPlan is a subquery run once per row of the outer query: `loops=250`. Each run reads all of
`recharges` (about 21 ms) to find one meter's 20 recharges. 250 × 21 ms is the 5.3 seconds, and `shared hit=2130250` pages
is the whole table, 250 times.
:::

:::step{type=try title="One question, asked once"}
A small example of the same shape: each circle office with the day its newest consumer joined. As a subquery, it reads all
50,000 consumers once **for every circle**:

```bash run
psql <<'SQL'
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF)
SELECT ci.name, (SELECT max(c.joined_on) FROM consumers c WHERE c.circle_id = ci.id) AS last_joined
FROM circles ci
ORDER BY ci.name;
SQL
```

```text
                                          QUERY PLAN                                          
----------------------------------------------------------------------------------------------
 Index Scan using circles_name_key on circles ci (actual time=1.647..8.234 rows=5.00 loops=1)
   Index Searches: 1
   SubPlan expr_1
     ->  Aggregate (actual time=1.640..1.641 rows=1.00 loops=5)
           ->  Seq Scan on consumers c (actual time=0.002..1.426 rows=10000.00 loops=5)
                 Filter: (circle_id = ci.id)
                 Rows Removed by Filter: 40000
 Planning Time: 0.299 ms
 Execution Time: 8.289 ms
(9 rows)
```

`loops=5`: five circles, five full reads. Now think of the question the other way round. Put the consumers next to their
circle with a join, once; then make one group per circle, and take the maximum of each group:

```bash run
psql <<'SQL'
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF)
SELECT ci.name, max(c.joined_on) AS last_joined
FROM circles ci
LEFT JOIN consumers c ON c.circle_id = ci.id
GROUP BY ci.name
ORDER BY ci.name;
SQL
```

```text
                                         QUERY PLAN                                          
---------------------------------------------------------------------------------------------
 Sort (actual time=9.142..9.145 rows=5.00 loops=1)
   Sort Key: ci.name
   Sort Method: quicksort  Memory: 25kB
   ->  HashAggregate (actual time=9.120..9.123 rows=5.00 loops=1)
         Group Key: ci.name
         Batches: 1  Memory Usage: 32kB
         ->  Hash Right Join (actual time=0.022..4.898 rows=50000.00 loops=1)
               Hash Cond: (c.circle_id = ci.id)
               ->  Seq Scan on consumers c (actual time=0.003..1.171 rows=50000.00 loops=1)
               ->  Hash (actual time=0.010..0.011 rows=5.00 loops=1)
                     Buckets: 1024  Batches: 1  Memory Usage: 9kB
                     ->  Seq Scan on circles ci (actual time=0.006..0.006 rows=5.00 loops=1)
 Planning Time: 0.394 ms
 Execution Time: 9.212 ms
(14 rows)
```

`consumers` is read once (`loops=1`). With five circles both ways take about the same time; what matters is how it grows.
With 250 circles the first query would read the table 250 times, and the second still once.

Why `LEFT JOIN`? A plain `JOIN` keeps only circles that have a consumer. A circle office that opened this morning would
vanish from the list; a LEFT join keeps it, with an empty `last_joined`, exactly as the subquery does.
:::

:::step{type=task task=join_plan title="Your turn: read recharges once" file="06-reading-plans/last_recharge.sql" line="3-4"}
Rewrite the query in `last_recharge.sql` so that Postgres reads `recharges` **once**. Everything about the answer stays:

- the same four columns: `serial`, `name`, `phone`, `last_recharge`;
- the same 250 meters, in the order of their serial;
- a meter that has never been recharged stays on the list, with an empty `last_recharge`. There is one: GP00000160 was
  installed yesterday.

Every column of the SELECT that is not inside `max(...)` must be named in `GROUP BY`. Run your file, first the list, then
its plan:

```bash
cd /workspace/06-reading-plans
psql -f last_recharge.sql
(echo "EXPLAIN (ANALYZE, COSTS OFF)"; cat last_recharge.sql) | psql
```

The list starts like this and has 250 rows:

```text
   serial   |    name     |   phone    |         last_recharge         
------------+-------------+------------+-------------------------------
 GP00000160 | Rohan Patil | 9001267040 | 
 GP00000360 | Aarti Patil | 9002850840 | 2026-11-19 13:06:37.611712+00
 GP00000560 | Isha Patil  | 9004434640 | 2026-11-27 15:23:29.326279+00
```

The plan is long, and has no `SubPlan`. Look for these lines in it:

```text
                           ->  Hash Right Join (actual time=0.378..41.773 rows=4988.00 loops=1)
                                 Hash Cond: (r.meter_id = m.id)
                                 ...
                                 ->  Seq Scan on recharges r (actual time=0.009..19.028 rows=999976.00 loops=1)
 Execution Time: 44.636 ms
```

45 ms instead of 5,266: more than 100 times faster, with no new index. ("Right join" is the hash join's way of saying that it keeps
every meter from the hashed side, even without a recharge.)

The usual slips, each caught by Check:

- **`JOIN` instead of `LEFT JOIN`**: GP00000160 disappears from the outage list, and its consumer gets no SMS.
- **A subquery inside `LATERAL`**: it looks like a join, and still runs once per meter (`loops=250`).
- **`ORDER BY` lost on the way**: tonight the list still comes out in order, because this plan sorts the rows for the
  `GROUP BY`. Another plan would not. Only `ORDER BY` promises an order.

Press **Check**. It compares your rows and reads your plan. It also gives one meter to another consumer for a moment: in this
database every meter has the same number as its consumer, so a join on the wrong pair of numbers would look right.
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
- [ ] The disk, which delivered the rows far more slowly than planned
- [x] The statistics: old, missing, or blind to two columns that go together
- [ ] The setting `work_mem`, which is too small for so many rows
:::explain
Run ANALYZE on the tables involved and look again. If the estimate stays wrong and several columns are filtered
together, consider extended statistics.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In a nested loop, the inner node shows `loops=250`. What does its `actual time` mean?
:::
- [ ] The total of all 250 runs, as for every other node
- [x] The average of one run; times 250, it gives the total
- [ ] The time of the slowest run, so that you see the worst case
:::explain
`actual time=1.150..21.006 ... loops=250` means each run took about 21 ms, so the node cost about 5.3 seconds in all.
Rows are averages per loop too (`rows=19.95`).
:::
:::

:::step{type=deep-dive title="Go deeper: more about statistics and joins"}
**default_statistics_target** (100) sets how many most-common values and histogram buckets ANALYZE keeps, and the
sample size (300 times it). For one skewed column: `ALTER TABLE ... ALTER COLUMN ... SET STATISTICS 1000;` then
ANALYZE.

**Stale statistics.** After a bulk load, run ANALYZE yourself: autovacuum's analyze comes only after a share of the
table has changed (`autovacuum_analyze_scale_factor`, 10%), and the planner meanwhile believes the old numbers.

**Many joins.** For up to 8 tables joined with `JOIN` (`join_collapse_limit`), Postgres compares every join order. A longer chain
is planned in parts, and then the order in which you wrote the joins begins to matter: the ones that keep few rows belong at the
front. When 12 tables or more are to be ordered in one go (`geqo_threshold`), Postgres does not try every order. A genetic search
looks for a good one.

**Correlated subqueries are not always bad.** With an index on `recharges (meter_id, created_at)`, the SubPlan would
be 250 fast index lookups. Reading the plan tells you which shape fits the data you have.

**`auto_explain`.** This module writes the plan of every slow query to the server log, so you can read at 09:00 the plan
of a query that was slow at 02:10. By default it logs only the estimates. With `auto_explain.log_analyze = on` it adds the
actual rows and times, and then every statement on the server is measured, slow or not, which costs time: try it on one
role or one session first. Chapter 8 does that.

**Parallel plans.** On your own server you will soon meet a plan with `Gather` in it: several processes read one table together, each
its own part. Gridpay's small server has this switched off on its command line (`max_parallel_workers_per_gather = 0`, chapter 4).
Switch it on for one session:

```bash run
psql -q -c "SET max_parallel_workers_per_gather = 2" -c "EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF) SELECT count(*) FROM recharges"
```

```text
                                             QUERY PLAN                                              
-----------------------------------------------------------------------------------------------------
 Finalize Aggregate (actual time=29.515..33.022 rows=1.00 loops=1)
   ->  Gather (actual time=29.436..33.014 rows=3.00 loops=1)
         Workers Planned: 2
         Workers Launched: 2
         ->  Partial Aggregate (actual time=26.687..26.688 rows=1.00 loops=3)
               ->  Parallel Seq Scan on recharges (actual time=0.010..13.718 rows=333325.33 loops=3)
 Planning Time: 0.255 ms
 Execution Time: 33.095 ms
(8 rows)
```

Read it from below. Two workers and your session's own process make `loops=3`, and `rows` is the average of one loop: three times
333,325 is the million. Each counts its part, and the process on top adds up three numbers. Six runs took 24 to 47 ms, and 38 to 62 ms
without workers. The work did not get less, three processes did it at once. So on a server whose CPUs are all busy, nothing is won. And
each worker may use `work_mem` of its own.
:::

:::step{type=recap}
You can now:

- read the statistics behind estimates in `pg_stats`, and explain why the planner multiplies conditions;
- find the node where estimate and reality part, and fix correlated columns with extended statistics and ANALYZE;
- name the three join methods, when each fits, and read `loops` in a nested loop;
- recognise a SubPlan that runs once per row, and rewrite it as a LEFT JOIN with GROUP BY.

Next, chapter 7: the right index for the job, from partial indexes to BRIN.
:::
