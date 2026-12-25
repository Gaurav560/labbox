:::step{type=story title="Friday, 19:30: the History tab times out"}
Friday evening is Gridpay's busiest hour: people get home, see the meter's low-balance warning and recharge. At 19:30
the recharge app's **History** tab, which shows a meter's last 20 recharges, starts timing out. The database server's
CPU sits at 100%. Recharges themselves still go through, slowly.

The change log has one suspect. Last week, a "clean-up of unused indexes" dropped `recharges_meter_id_idx`: it showed
`idx_scan = 0` in Postgres's statistics. Nobody noticed that those statistics had been reset the day before, so the
index looked unused when it was the busiest one on the table.

This is Part 2: fast queries. It starts with the most important skill in the whole course: reading a query plan.

:::mission
Make the History tab fast again with the right index, built without blocking recharges; then read a second plan,
find why the morning report ignores an index that exists, and fix the query.
:::
:::

:::step{type=concept title="Reading a plan"}
Before running a query, Postgres's **planner** considers ways to run it and picks the one it estimates cheapest: the
**plan**. `EXPLAIN` shows the plan; `EXPLAIN ANALYZE` also runs the query and shows what really happened; `BUFFERS`
adds how many pages each step touched. `history.sql` runs the History tab's query for meter 4242, which has 16
recharges among a million:

```bash run
cd /workspace/05-slow-recharge
psql -f history.sql
```

```text
                                                        QUERY PLAN
--------------------------------------------------------------------------------------------------------------------------
 Limit  (cost=21021.46..21021.51 rows=20 width=32) (actual time=17.330..17.331 rows=16.00 loops=1)
   Buffers: shared hit=8524
   ->  Sort  (cost=21021.46..21021.51 rows=21 width=32) (actual time=17.329..17.330 rows=16.00 loops=1)
         Sort Key: created_at DESC
         Sort Method: quicksort  Memory: 26kB
         Buffers: shared hit=8524
         ->  Seq Scan on recharges  (cost=0.00..21021.00 rows=21 width=32) (actual time=1.131..17.311 rows=16.00 loops=1)
               Filter: (meter_id = 4242)
               Rows Removed by Filter: 999984
               Buffers: shared hit=8521
 Planning Time: 0.022 ms
 Execution Time: 17.338 ms
```

A plan is a tree, read **from the innermost line outwards**: each `->` node feeds its rows to the node above it.

- **`Seq Scan on recharges`**: read the whole table, page by page, and test each row against the `Filter`.
  `Rows Removed by Filter: 999984`: it looked at a million rows to keep 16.
- **`Sort`** puts the 16 in `created_at DESC` order; **`Limit`** stops after 20.
- **`cost=0.00..21021.00`**: the planner's estimate, in its own units (roughly "reading one page in order costs 1"),
  for the first row..all rows. Only useful for comparing plans.
- **`rows=21`** is the estimate; **`actual ... rows=16.00`** what happened. Close here. Chapter 6 is about when they
  are far apart.
- **`actual time=1.131..17.311`**: milliseconds to the first row and to the last. **`loops=1`**: the node ran once.
- **`Buffers: shared hit=8521`**: pages found in shared buffers. `read=` would count pages read from disk. 8,521 pages
  is the whole table (chapter 2: about 117 recharges per page).

17 ms does not sound slow. It is 8,521 pages of work for 16 rows, and it is done for every tap on History. (Your
milliseconds depend on the machine, and change from run to run. The rows and the pages do not. Your plan also has a
line `Planning:` with the pages the planner itself read; that is not the query's work.)
:::

:::step{type=predict title="Guess first"}
:::question
At 19:30, eight app servers ask for History pages at the same time, as fast as they can. One query takes 17 ms of CPU.
How many History pages per second can Gridpay's one-CPU database serve?
:::
- [ ] About 470: eight times what one of them gets alone
- [ ] Thousands: the whole table is already in memory
- [x] About 45: all eight share the one CPU, and queue for it
:::explain
Measured with pgbench, 8 connections for 10 seconds: `tps = 45.6`, `latency average = 175.286 ms`. One CPU does 1000 /
17 ≈ 59 full-table scans a second at best, and the History tab asked for more. Every other query queued behind them,
which is why the whole server felt slow.
:::
:::

:::step{type=concept title="A B-tree index"}
A telephone directory is sorted by surname, then by first name. To find every "Loh Siew", you do not read the book
from the first page: you open it near the right place, and all the Loh Siews are together, already in order.

:::photo{src="/lesson-images/postgres/phone-directory.webp" alt="Two pages of a residential telephone directory, densely printed columns of names sorted by surname, each with an address and a phone number" credit="ProjectManhattan" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ASingapore_Yellow_Pages_2.jpg"}
A residential telephone directory (Singapore): sorted by surname, then first name.
:::

A **B-tree index** is that, for a table: a separate structure holding each row's key (here, `meter_id`) with its ctid
(chapter 2), kept sorted. It is a tree of 8 kB pages: a root page points to lower pages, and so on down to the
**leaf** pages, which hold the keys in order. With a million rows the tree is about three levels deep, so finding a
meter takes three or four page reads instead of 8,521.

An index can have several columns, sorted like the directory. `(meter_id, created_at DESC)` keeps each meter's
recharges together **and** newest first. For the History tab that means: go to meter 4242, read the first 20
entries, done, with no sort at all. We tried both:

| Index | Plan | Pages | Time |
|---|---|---|---|
| none | Seq Scan, Sort | 8,524 | 17.338 ms |
| `(meter_id)` | Bitmap Index Scan, Bitmap Heap Scan, Sort | 19 | 0.060 ms |
| `(meter_id, created_at DESC)` | Index Scan, no Sort | 19 | 0.035 ms |

With the two-column index, the plan is two nodes:

```text
 Limit  (cost=0.42..84.58 rows=20 width=32) (actual time=0.015..0.025 rows=16.00 loops=1)
   Buffers: shared hit=16 read=3
   ->  Index Scan using recharges_meter_created_idx on recharges  (cost=0.42..88.79 rows=21 width=32) (actual time=0.014..0.024 rows=16.00 loops=1)
         Index Cond: (meter_id = 4242)
         Index Searches: 1
 Execution Time: 0.035 ms
```

`Index Cond` is the part of the WHERE the index answers. `read=3`: the three index pages that were not in memory yet,
then 16 table pages for the 16 rows. And the eight app servers again, with the index: `tps = 17680.9`,
`latency average = 0.452 ms`. Nearly four hundred times as many History pages.

Indexes are not free. This one is 30 MB, next to a 67 MB table, and every new recharge must now also be added to it
(chapter 3: one more WAL record per recharge). Index what is queried, not everything.
:::

:::step{type=concept title="Building an index on a live table"}
A plain `CREATE INDEX` takes a **SHARE** lock on the table while it builds: reads continue, but every INSERT, UPDATE
and DELETE waits. Watch it on another table, `wallets`. The first command builds an index and then keeps its transaction
open for five seconds, as a build on a much bigger table would take; the second is a recharge that comes in meanwhile;
the third looks at both:

```bash run
PGAPPNAME=index-builder psql -q -c "BEGIN; CREATE INDEX demo_idx ON wallets (balance_paise); SELECT pg_sleep(5); ROLLBACK;" > /dev/null &
BUILD=$!
sleep 1
PGAPPNAME=recharge-api psql -c '\timing on' -c "UPDATE wallets SET updated_at = now() WHERE meter_id = 4242" &
RECHARGE=$!
sleep 1
psql -c "SELECT pid, application_name, state, wait_event_type, wait_event, pg_blocking_pids(pid) AS blocked_by, left(query, 40) AS query
         FROM pg_stat_activity WHERE application_name IN ('index-builder', 'recharge-api')"
wait $BUILD $RECHARGE
```

```text
Timing is on.
 pid | application_name | state  | wait_event_type | wait_event | blocked_by |                  query                   
-----+------------------+--------+-----------------+------------+------------+------------------------------------------
 231 | index-builder    | active | Timeout         | PgSleep    | {}         | BEGIN; CREATE INDEX demo_idx ON wallets 
 232 | recharge-api     | active | Lock            | relation   | {231}      | UPDATE wallets SET updated_at = now() WH
(2 rows)

UPDATE 1
Time: 4019.126 ms (00:04.019)
```

An update of one row took four seconds, all of them spent waiting (`wait_event_type` is `Lock`, `blocked_by` names the
index builder). On `recharges`, a build takes 275 ms here, and half an hour on a table of a few hundred million rows. On
Friday evening that is half an hour without recharges.

**`CREATE INDEX CONCURRENTLY`** builds without blocking writes. It scans the table twice and waits for older
transactions to finish, so it is slower (370 ms on `recharges` instead of 275), and it has two rules: it cannot run
inside a transaction block (`BEGIN ... COMMIT`), and if it fails (a duplicate in a unique index, a cancel), it leaves an
index marked **INVALID**, which costs on every write and helps no query. Drop it and try again. On `wallets`, for a list
of the emptiest ones:

```bash run
psql -c '\timing on' -c "CREATE INDEX CONCURRENTLY wallets_balance_idx ON wallets (balance_paise)"
psql -c "EXPLAIN SELECT meter_id, balance_paise FROM wallets WHERE balance_paise < 1000 ORDER BY balance_paise LIMIT 10"
psql -c "DROP INDEX CONCURRENTLY wallets_balance_idx"
```

```text
Timing is on.
CREATE INDEX
Time: 106.649 ms
                                          QUERY PLAN                                          
----------------------------------------------------------------------------------------------
 Limit  (cost=0.29..26.74 rows=10 width=12)
   ->  Index Scan using wallets_balance_idx on wallets  (cost=0.29..894.20 rows=338 width=12)
         Index Cond: (balance_paise < 1000)
(3 rows)

DROP INDEX
```

One index did two jobs here: it found the wallets under 1000 paise, and gave them back in order of balance. The query has
an `ORDER BY`, and the plan has no `Sort`.
:::

:::step{type=task task=add_index title="Your turn: fix the History tab" file="05-slow-recharge/index.sql" line="3-4"}
It is Friday evening, and Gridpay is open. Write one statement in `index.sql` that builds the index the History tab needs:

- it finds one meter's recharges without reading the table;
- it has them in the page's order already, newest first, so the plan needs no `Sort`;
- while it is being built, recharges keep flowing.

Run it with `psql -f index.sql` in `/workspace/05-slow-recharge`, then look at the plan again with `psql -f history.sql`. You
want an `Index Scan`, about 19 pages instead of 8,524, and well under a millisecond. The columns were discussed two steps
ago, the way to build on a live table in the last one. Any name will do; ours is `recharges_meter_created_idx`.

Look at what you made: `psql -c '\d recharges'` lists the indexes at the bottom, and `psql -c '\di+ recharges*'` shows their
sizes.

The usual slips: **a plain build** (it works, and stops every recharge while it runs), **an index that only finds the
rows**, so that each page still sorts, **putting the statement between `BEGIN` and `COMMIT`** (Postgres refuses: `CREATE
INDEX CONCURRENTLY cannot run inside a transaction block`), and **leaving an INVALID index behind** after a failed
attempt. Check looks for all of them.

Press **Check**. It runs the History query for three meters, including a busy commercial one, and wants each under 5 ms.
It also reports the time it measured.
:::

:::step{type=concept title="When an index exists and is not used" file="05-slow-recharge/daily.sql"}
The morning report, `daily.sql`, adds up yesterday's successful recharges in India time. There *is* an index on
`created_at`. Run the report, then ask for its plan: the second line puts `EXPLAIN (ANALYZE, BUFFERS)` in front of the
file's query without changing the file.

```bash run
cd /workspace/05-slow-recharge
psql -f daily.sql
(echo "EXPLAIN (ANALYZE, BUFFERS)"; cat daily.sql) | psql
```

```text
 recharges | rupees  
-----------+---------
      5290 | 3029100
(1 row)

                                                           QUERY PLAN                                                           
--------------------------------------------------------------------------------------------------------------------------------
 Aggregate  (cost=28544.78..28544.79 rows=1 width=16) (actual time=328.650..328.651 rows=1.00 loops=1)
   Buffers: shared hit=8521
   ->  Seq Scan on recharges  (cost=0.00..28521.00 rows=4756 width=4) (actual time=326.439..328.449 rows=5290.00 loops=1)
         Filter: ((status = 'success'::text) AND (((created_at AT TIME ZONE 'Asia/Kolkata'::text))::date = '2026-11-27'::date))
         Rows Removed by Filter: 994710
         Buffers: shared hit=8521
 Planning:
   Buffers: shared hit=92
 Planning Time: 0.311 ms
 Execution Time: 328.703 ms
(10 rows)
```

The whole table again. The WHERE asks about `(created_at AT TIME ZONE 'Asia/Kolkata')::date`: not `created_at`, but
a value computed from it. The index is sorted by `created_at`; it knows nothing about that computed value, so Postgres
must compute it for every row. The rule: **to use an index on a column, compare the column itself.**

Here is the same mistake in another report, and its repair. The support desk asks how many recharges failed on Friday 20
November between 19:00 and 20:00. With a computed hour:

```bash run
psql -c "EXPLAIN (ANALYZE, BUFFERS) SELECT count(*) AS failed FROM recharges WHERE status = 'failed'
  AND date_trunc('hour', created_at AT TIME ZONE 'Asia/Kolkata') = '2026-11-20 19:00'"
```

```text
                                                                                   QUERY PLAN                                                                                    
---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
 Aggregate  (cost=28521.49..28521.50 rows=1 width=8) (actual time=50.078..50.079 rows=1.00 loops=1)
   Buffers: shared hit=8521
   ->  Seq Scan on recharges  (cost=0.00..28521.00 rows=196 width=0) (actual time=47.353..50.069 rows=5.00 loops=1)
         Filter: ((status = 'failed'::text) AND (date_trunc('hour'::text, (created_at AT TIME ZONE 'Asia/Kolkata'::text)) = '2026-11-20 19:00:00'::timestamp without time zone))
         Rows Removed by Filter: 999995
         Buffers: shared hit=8521
 Planning:
   Buffers: shared hit=108
 Planning Time: 0.227 ms
 Execution Time: 50.120 ms
(10 rows)
```

An hour is also a **range**: everything from its first moment up to, but not including, the first moment of the next
hour. Written that way, the column stands alone on its side of each comparison:

```bash run
psql -c "EXPLAIN (ANALYZE, BUFFERS) SELECT count(*) AS failed FROM recharges WHERE status = 'failed'
  AND created_at >= '2026-11-20 19:00+05:30' AND created_at < '2026-11-20 20:00+05:30'"
```

```text
                                                                           QUERY PLAN                                                                           
----------------------------------------------------------------------------------------------------------------------------------------------------------------
 Aggregate  (cost=14.67..14.68 rows=1 width=8) (actual time=0.042..0.043 rows=1.00 loops=1)
   Buffers: shared hit=39
   ->  Index Scan using recharges_created_at_idx on recharges  (cost=0.42..14.65 rows=9 width=0) (actual time=0.021..0.040 rows=5.00 loops=1)
         Index Cond: ((created_at >= '2026-11-20 13:30:00+00'::timestamp with time zone) AND (created_at < '2026-11-20 14:30:00+00'::timestamp with time zone))
         Filter: (status = 'failed'::text)
         Rows Removed by Filter: 224
         Index Searches: 1
         Buffers: shared hit=39
 Planning:
   Buffers: shared hit=122
 Planning Time: 0.275 ms
 Execution Time: 0.077 ms
(12 rows)
```

The same five recharges, from 39 pages instead of 8,521. Look at the `Index Cond`: Postgres turned your India times into the
server's time zone, `'2026-11-20 13:30:00+00'`. The server runs in UTC, so a time written **without** an offset means
UTC: `'2026-11-20 19:00'` would be half past midnight in India.
:::

:::step{type=task task=plan_read title="Your turn: the morning report" file="05-slow-recharge/daily.sql" line="3-4"}
Rewrite the WHERE of `daily.sql` so that the index on `created_at` can be used. The answer must stay exactly the same:
yesterday, 27 November 2026, from midnight to midnight **in India**, successful recharges only.

Run it as before, first the report and then its plan:

```bash
cd /workspace/05-slow-recharge
psql -f daily.sql
(echo "EXPLAIN (ANALYZE, BUFFERS)"; cat daily.sql) | psql
```

The report still says `5290 | 3029100`. The plan has an `Index Scan using recharges_created_at_idx` and touches 624 pages
instead of 8,521; ours took 1 ms instead of 329.

The usual slips:

- **A range without the offset.** It is fast, and wrong: that is 27 November in UTC, from 05:30 to 05:30 India time, and it gives
  `4089 | 2367500`.
- **The end of the day.** `BETWEEN` takes both of its limits, so a recharge at exactly 00:00 on the 28th would count for the 27th; and
  a limit of `23:59:59` leaves out the last second. Tonight nobody recharged in these moments, so the totals look right. Check adds four
  recharges at the edges of the day for a moment, and sees the difference.

Press **Check**. It runs your file and reads its plan.
:::

:::step{type=history title="The B-tree"}
In 1970, Rudolf Bayer and Edward McCreight, working at Boeing's research laboratories, described a tree that stays
balanced as keys are added and removed, with wide nodes sized to fit a disk page: the **B-tree**. Their paper was
published in 1972 in the journal Acta Informatica. They never said what the B stands for (Boeing, balanced, broad and Bayer have all been suggested).

:::timeline
- **1970** Bayer and McCreight describe the B-tree at Boeing Scientific Research Laboratories.
- **1972** Their paper appears in Acta Informatica.
- **1981** Philip Lehman and S. Bing Yao publish a B-tree that many processes can read and change at once, with little locking. Postgres's B-tree follows it.
- **2026** Fifty years on, almost every database's default index is still a B-tree.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which WHERE can use a B-tree index on `created_at`?
:::
- [x] `WHERE created_at >= now() - interval '1 hour'`
- [ ] `WHERE date_trunc('hour', created_at) = '2026-11-27 19:00+05:30'`
- [ ] `WHERE to_char(created_at, 'HH24') = '19'`
:::explain
Only a comparison of the column itself. The other side may be computed: `now() - interval '1 hour'` is worked out once,
before the search. A function or a cast of the column hides it from the index, unless you build an index on that very
expression (chapter 7).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did last week's clean-up wrongly think the meter_id index was unused?
:::
- [ ] Postgres counts the scans of a table, not those of each of its indexes
- [ ] Each scan was so short, under a millisecond, that it was not counted
- [x] Its scan counter had been reset the day before, so it stood at 0
:::explain
The counter is `idx_scan` in `pg_stat_user_indexes`, and it counts since the last reset (`pg_stat_reset()`, or a crash).
Before dropping an index as unused, look at the column `stats_reset` (in `pg_stat_database`; since Postgres 19 also in
`pg_stat_user_indexes` itself) and watch the counter over a full business cycle, including month end.
:::
:::

:::step{type=deep-dive title="Go deeper: more about plans and indexes"}
**Bitmap scans.** With the one-column index, Postgres chose a `Bitmap Index Scan` then a `Bitmap Heap Scan`: it first
collects the ctids of all matching rows, sorts them by page, and then reads each table page once. Good when many rows
match; for a few rows, a plain Index Scan is as good.

**Index-only scans.** If the index holds every column the query needs, Postgres may skip the table entirely, as long
as the visibility map (chapter 14) says the pages are all-visible. `INCLUDE` columns (chapter 7) help.

**Unused indexes, properly.** `SELECT indexrelname, idx_scan FROM pg_stat_user_indexes ORDER BY idx_scan;` lists
candidates, but check `stats_reset` and the replicas too: an index used only by reports on a replica shows 0 on the
primary.

**`EXPLAIN (ANALYZE)` runs the query.** For an UPDATE or DELETE, wrap it: `BEGIN; EXPLAIN ANALYZE UPDATE ...; ROLLBACK;`.

**Reading big plans.** Tools such as explain.depesz.com and explain.dalibo.com draw a plan and highlight the slow
nodes (only paste plans you are allowed to share).
:::

:::step{type=recap}
You can now:

- read `EXPLAIN (ANALYZE, BUFFERS)`: nodes from the inside out, estimates against actual rows and times, loops, pages;
- explain a B-tree index, multi-column order, and why `(meter_id, created_at DESC)` removes the sort;
- measure the difference under load (45 against 17,681 pages a second) and say what an index costs;
- build an index on a live table with `CREATE INDEX CONCURRENTLY`, and handle an INVALID one;
- see why a function of a column hides it from an index, rewrite it as a range, and get time zones right.

Next, chapter 6: when the planner's estimates are wrong, and how joins are chosen.
:::
