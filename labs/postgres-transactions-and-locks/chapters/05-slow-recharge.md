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
recharges among a million. Captured:

```text
$ psql -f history.sql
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

17 ms does not sound slow. It is 8,521 pages of work for 16 rows, and it is done for every tap on History.
:::

:::step{type=predict title="Guess first"}
:::question
At 19:30, eight app servers ask for History pages at the same time, as fast as they can. One query takes 17 ms of CPU.
How many History pages per second can Gridpay's one-CPU database serve?
:::
- [ ] About 470: eight times 1000 / 17
- [x] About 45: the eight queries share one CPU, so they queue, and each waits for the others
- [ ] Thousands: the table is in memory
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
and DELETE waits. We caught it by keeping a build's transaction open for a few seconds:

```text
 pid | application_name |        state        | wait_event_type | wait_event | blocked_by |                  query
-----+------------------+---------------------+-----------------+------------+------------+------------------------------------------
 229 | index-builder    | idle in transaction | Client          | ClientRead | {}         | CREATE INDEX demo_idx ON recharges (mete
 230 | recharge-api     | active              | Lock            | relation   | {229}      | INSERT INTO recharges (meter_id, amount_

 pid |       mode       | granted
-----+------------------+---------
 229 | ShareLock        | t
 230 | RowExclusiveLock | f
```

The recharge waits (`granted f`) for as long as the build runs: 275 ms here, half an hour on a table of a few
hundred million rows. On Friday evening that is half an hour without recharges.

**`CREATE INDEX CONCURRENTLY`** builds without blocking writes. It scans the table twice and waits for older
transactions to finish, so it is slower (370 ms here instead of 275), and it has two rules: it cannot run inside a
transaction block (`BEGIN ... COMMIT`), and if it fails (a duplicate in a unique index, a cancel), it leaves an index
marked **INVALID**, which costs on every write and helps no query. Drop it and try again.
:::

:::step{type=task task=add_index title="Your turn: fix the History tab" file="05-slow-recharge/index.sql" line="3-4"}
Create the index the History tab needs, without blocking recharges.

Step by step:

1. In `index.sql`, below the TODO:
   `CREATE INDEX CONCURRENTLY recharges_meter_created_idx ON recharges (meter_id, created_at DESC);`
2. Run `psql -f index.sql`, then `psql -f history.sql` again: an `Index Scan using recharges_meter_created_idx`, no
   Sort, under a millisecond.
3. Look at your index: `\d recharges` lists it at the bottom; `\di+ recharges_meter_created_idx` shows its size.

The usual slips: **putting it inside `BEGIN; ... COMMIT;`** (Postgres refuses: `CREATE INDEX CONCURRENTLY cannot run
inside a transaction block`), and **leaving an INVALID index behind** after a failed attempt. Check looks for both.

Press **Check**. It runs the History query for three meters, including a busy commercial one, and wants an index scan
under 5 ms. It also reports the time it measured.
:::

:::step{type=concept title="When an index exists and is not used"}
The morning report, `daily.sql`, adds up yesterday's successful recharges in India time. There *is* an index on
`created_at`. The plan:

```text
 Aggregate  (cost=28544.76..28544.77 rows=1 width=16) (actual time=180.616..180.617 rows=1.00 loops=1)
   Buffers: shared hit=8521
   ->  Seq Scan on recharges  (cost=0.00..28521.00 rows=4751 width=4) (actual time=80.139..180.511 rows=5290.00 loops=1)
         Filter: ((status = 'success'::text) AND (((created_at AT TIME ZONE 'Asia/Kolkata'::text))::date = '2026-11-27'::date))
         Rows Removed by Filter: 994710
 Execution Time: 180.635 ms
```

The whole table again. The WHERE asks about `(created_at AT TIME ZONE 'Asia/Kolkata')::date`: not `created_at`, but
a value computed from it. The index is sorted by `created_at`; it knows nothing about that computed value, so Postgres
must compute it for every row. The rule: **to use an index on a column, compare the column itself**, here with a
range:

```sql
WHERE status = 'success'
  AND created_at >= '2026-11-27 00:00+05:30'
  AND created_at <  '2026-11-28 00:00+05:30'
```

Same answer (5,290 recharges, ₹30,29,100), and now `Index Scan using recharges_created_at_idx`, 0.531 ms instead of
181. Look at its `Index Cond`: Postgres turned your India times into the server's time zone,
`'2026-11-26 18:30:00+00'`. The server runs in UTC, so a date written without an offset means UTC midnight, which is
05:30 in India.
:::

:::step{type=task task=plan_read title="Your turn: the morning report" file="05-slow-recharge/daily.sql" line="3-4"}
Rewrite the WHERE in `daily.sql` so the index can be used, with the same answer.

Step by step:

1. Add `EXPLAIN ANALYZE` in front of the query and run it: see the `Seq Scan` and the `Filter`. Take it off again.
2. Replace the `::date = '2026-11-27'` line with the range from the step before.
3. Run it: `5290 | 3029100`, as before. Then with `EXPLAIN ANALYZE`: an `Index Scan`.

The usual slip: **`created_at >= '2026-11-27' AND created_at < '2026-11-28'`**, without the offset. It is fast, and
wrong: that is 27 November in UTC, from 05:30 to 05:30 India time, and it gives `4089 | 2367500`. Check catches it.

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
- [ ] `WHERE date_trunc('day', created_at) = '2026-11-27'`
- [x] `WHERE created_at >= '2026-11-27 00:00+05:30' AND created_at < '2026-11-28 00:00+05:30'`
- [ ] `WHERE created_at::date = '2026-11-27'`
:::explain
Only a comparison of the column itself. Functions and casts of the column hide it from the index, unless you build an
index on that very expression (chapter 7).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did last week's clean-up wrongly think the meter_id index was unused?
:::
- [ ] B-tree indexes never count their scans
- [x] Its scan counter (`idx_scan` in `pg_stat_user_indexes`) had been reset the day before, so it showed 0
- [ ] The index was invalid
:::explain
Usage statistics count since their last reset (`pg_stat_reset()`, or a crash). Before dropping an index as unused,
check `stats_reset` in `pg_stat_database` and watch the counter over a full business cycle, including month end.
:::
:::

:::step{type=deep-dive title="Go deeper: more about plans and indexes"}
**Bitmap scans.** With the one-column index, Postgres chose a `Bitmap Index Scan` then a `Bitmap Heap Scan`: it first
collects the ctids of all matching rows, sorts them by page, and then reads each table page once. Good when many rows
match; for a few rows, a plain Index Scan is as good.

**Index-only scans.** If the index holds every column the query needs, Postgres may skip the table entirely, as long
as the visibility map (chapter 14) says the pages are all-visible. `INCLUDE` columns (chapter 7) help.

**Unused indexes, properly.** `SELECT indexrelname, idx_scan FROM pg_stat_user_indexes ORDER BY idx_scan;` lists
candidates, but check `stats_reset` and replicas too: an index used only by reports on a replica shows 0 on the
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
