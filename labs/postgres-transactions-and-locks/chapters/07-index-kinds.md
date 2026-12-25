:::step{type=story title="Two slow screens and a full disk"}
Monday's planning meeting brings two requests and a warning.

The refund desk works through failed recharges all day: the 50 newest, again and again. Their screen takes 30 ms a
time, and they refresh it every few seconds. The grid operations team wants the city's load for any hour, from the
readings of the 1,000 meters at the heads of the feeders. That query reads all 2.88 million readings each time.

The warning comes from Nandini: "Someone will suggest an index on every column. Indexes cost disk, memory and a write
on every insert. `readings` gets 48,000 new rows a day and is already 143 MB. Choose the right *kind* of index, not
just *an* index."

:::mission
Give the refund queue an index that holds only the failed recharges; then give the hourly grid load a BRIN index of a
few kilobytes instead of a B-tree of twenty megabytes.
:::
:::

:::step{type=concept title="A partial index"}
The refund desk's query is in `refunds.sql`: the 50 newest recharges that failed. Run it:

```bash run
cd /workspace/07-index-kinds
psql -f refunds.sql
```

```text
                                                           QUERY PLAN                                                           
--------------------------------------------------------------------------------------------------------------------------------
 Limit  (cost=22359.74..22359.86 rows=50 width=24) (actual time=30.868..30.871 rows=50.00 loops=1)
   Buffers: shared hit=635 read=7889
   I/O Timings: shared read=0.265
   ->  Sort  (cost=22359.74..22460.49 rows=40300 width=24) (actual time=30.867..30.868 rows=50.00 loops=1)
         Sort Key: created_at DESC
         Sort Method: top-N heapsort  Memory: 32kB
         Buffers: shared hit=635 read=7889
         I/O Timings: shared read=0.265
         ->  Seq Scan on recharges  (cost=0.00..21021.00 rows=40300 width=24) (actual time=0.074..26.433 rows=39917.00 loops=1)
               Filter: (status = 'failed'::text)
               Rows Removed by Filter: 960083
               Buffers: shared hit=632 read=7889
               I/O Timings: shared read=0.265
 Planning:
   Buffers: shared hit=96
 Planning Time: 0.221 ms
 Execution Time: 30.890 ms
(17 rows)
```

Only 39,917 of a million recharges failed. Postgres reads all million to find them, then keeps the 50 newest (`top-N heapsort`
remembers only the best 50 while the rows go by, so the sort is cheap; the scan is not).

You could index `status` and `created_at` together. That index would be fast, and hold a million entries, 95% of them
successful recharges that nobody looks up this way. Another screen in the building has the same problem, so try it there
first. The field team wants the newest **tamper alarms**: somebody opened the cover of a meter. They are in the table
`meter_events`, among 300,000 other messages from the meters. What kind of message it is stands inside a JSON column, and
`payload->>'type'` takes it out as text:

```bash run
psql <<'SQL'
SELECT payload->>'type' AS type, count(*) FROM meter_events GROUP BY 1 ORDER BY 2 DESC;
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF)
SELECT id, meter_id, at FROM meter_events WHERE payload->>'type' = 'tamper' ORDER BY at DESC LIMIT 20;
SQL
```

```text
    type     | count  
-------------+--------
 heartbeat   | 209622
 low_balance |  89806
 tamper      |    572
(3 rows)

                                      QUERY PLAN                                      
--------------------------------------------------------------------------------------
 Limit (actual time=26.269..26.271 rows=20.00 loops=1)
   ->  Sort (actual time=26.267..26.268 rows=20.00 loops=1)
         Sort Key: at DESC
         Sort Method: top-N heapsort  Memory: 27kB
         ->  Seq Scan on meter_events (actual time=0.147..26.190 rows=572.00 loops=1)
               Filter: ((payload ->> 'type'::text) = 'tamper'::text)
               Rows Removed by Filter: 299428
 Planning Time: 0.191 ms
 Execution Time: 26.289 ms
(9 rows)
```

572 rows in 300,000. A **partial index** has a `WHERE` of its own and holds only the rows that match it. Build an ordinary
index and a partial one, and compare. (The ordinary one is on a computed value, the type that stands inside the JSON. Such an
expression needs parentheses of its own; there is more about it below.)

```bash run
psql <<'SQL'
\timing on
CREATE INDEX meter_events_type_idx ON meter_events ((payload->>'type'), at DESC);
CREATE INDEX meter_events_tamper_idx ON meter_events (at DESC) WHERE payload->>'type' = 'tamper';
\timing off
SELECT relname AS index, pg_size_pretty(pg_relation_size(oid)) AS size FROM pg_class
WHERE relname IN ('meter_events_type_idx', 'meter_events_tamper_idx');
DROP INDEX meter_events_type_idx;
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF)
SELECT id, meter_id, at FROM meter_events WHERE payload->>'type' = 'tamper' ORDER BY at DESC LIMIT 20;
SQL
```

```text
Timing is on.
CREATE INDEX
Time: 399.703 ms
CREATE INDEX
Time: 49.715 ms
Timing is off.
          index          | size  
-------------------------+-------
 meter_events_type_idx   | 12 MB
 meter_events_tamper_idx | 32 kB
(2 rows)

DROP INDEX
                                                  QUERY PLAN                                                  
--------------------------------------------------------------------------------------------------------------
 Limit (actual time=0.018..0.034 rows=20.00 loops=1)
   ->  Index Scan using meter_events_tamper_idx on meter_events (actual time=0.017..0.033 rows=20.00 loops=1)
         Index Searches: 1
 Planning Time: 0.176 ms
 Execution Time: 0.044 ms
(5 rows)
```

12 MB against 32 kB. The partial index has 572 entries, already in the order of `at`, so Postgres reads the first 20 and
stops. There is no `Index Cond` line in the plan: every entry in this index is a tamper alarm, so there is nothing left to
search for. And a heartbeat, the message that arrives all day long, never touches it: for those inserts it costs nothing.

The rule for using it: the query's WHERE must **imply** the index's WHERE. `type = 'tamper'` does. Any other type does not,
and the plan is a Seq Scan again:

```bash run
psql -c "EXPLAIN (COSTS OFF) SELECT id, meter_id, at FROM meter_events WHERE payload->>'type' = 'low_balance' ORDER BY at DESC LIMIT 20"
```

```text
                                QUERY PLAN                                
--------------------------------------------------------------------------
 Limit
   ->  Sort
         Sort Key: at DESC
         ->  Seq Scan on meter_events
               Filter: ((payload ->> 'type'::text) = 'low_balance'::text)
(5 rows)
```
:::

:::step{type=task task=partial_index title="Your turn: the refund queue's own index" file="07-index-kinds/indexes.sql" line="3-4"}
Give the refund desk an index of its own. It must hold **only the failed recharges**, in the order the desk reads them:
newest first. The query in `refunds.sql` stays as it is.

Write the statement in `indexes.sql`, below the first TODO, and call the index `recharges_failed_idx`. `CREATE INDEX IF
NOT EXISTS ...` is handy here: you will run this file again for the next task, and then it skips what is already there. (On a
live server it would be `CREATE INDEX CONCURRENTLY IF NOT EXISTS ...`, because a plain build holds up every new recharge while it
runs, chapter 5. Check accepts both.)
The second TODO is a comment for now, so you can run the file as soon as the first statement is written:

```bash
cd /workspace/07-index-kinds
psql -f indexes.sql
psql -f refunds.sql
psql -c "\di+ recharges_failed_idx"
```

Then the query's plan has these lines, and `\di+` shows 896 kB:

```text
   ->  Index Scan using recharges_failed_idx on recharges  (cost=0.29..1348.29 rows=38800 width=24) (actual time=0.013..0.027 rows=50.00 loops=1)
 Execution Time: 0.042 ms
```

31 ms became 0.04. Its build took 70 ms.

The usual slip: **an index on all recharges, with `status` as its first column.** We measured that one too: just as fast
(0.055 ms), but 30 MB, 810 ms to build, and one more write for every recharge that Gridpay sells. Check accepts its speed
and not its size: drop it (`DROP INDEX ...`) and keep the partial one.

Press **Check**.
:::

:::step{type=concept title="BRIN: an index for data that arrives in order"}
Some tables are written in time order: logs, events, measurements. Rows are added at the end and never changed. Such a
table is already sorted by time, on disk, and a B-tree ignores that: it keeps one entry for every row.

A **BRIN** index (Block Range INdex) uses it. For each range of 128 pages it stores just two values: the lowest and the
highest time in those pages.

:::diagram{name="pg-brin"}
Readings fill the table in time order; BRIN keeps the lowest and highest read_at of each 128-page range; a query skips every range that cannot match.
:::

Try it on a log. This makes a table of a million text messages, one every five seconds since 1 October, and asks how many
went out between 19:00 and 20:00 on 20 November, first without an index and then with a BRIN index:

```bash run
psql <<'SQL'
CREATE TABLE sms_log AS
  SELECT n AS id, 1 + n % 50000 AS meter_id,
         timestamptz '2026-10-01 00:00+05:30' + n * interval '5 seconds' AS sent_at
  FROM generate_series(1, 1000000) AS n;
VACUUM ANALYZE sms_log;
EXPLAIN (ANALYZE, COSTS OFF)
SELECT count(*) FROM sms_log WHERE sent_at >= '2026-11-20 19:00+05:30' AND sent_at < '2026-11-20 20:00+05:30';
CREATE INDEX sms_log_sent_brin ON sms_log USING brin (sent_at);
SELECT pg_size_pretty(pg_relation_size('sms_log')) AS table_size, pg_size_pretty(pg_relation_size('sms_log_sent_brin')) AS brin_size;
EXPLAIN (ANALYZE, COSTS OFF)
SELECT count(*) FROM sms_log WHERE sent_at >= '2026-11-20 19:00+05:30' AND sent_at < '2026-11-20 20:00+05:30';
SQL
```

The first plan is a `Seq Scan` with `Rows Removed by Filter: 999280` and took 19.6 ms. After the index:

```text
CREATE INDEX
 table_size | brin_size 
------------+-----------
 43 MB      | 24 kB
(1 row)

                                                                           QUERY PLAN                                                                           
----------------------------------------------------------------------------------------------------------------------------------------------------------------
 Aggregate (actual time=0.862..0.862 rows=1.00 loops=1)
   Buffers: shared hit=133
   ->  Bitmap Heap Scan on sms_log (actual time=0.079..0.850 rows=720.00 loops=1)
         Recheck Cond: ((sent_at >= '2026-11-20 13:30:00+00'::timestamp with time zone) AND (sent_at < '2026-11-20 14:30:00+00'::timestamp with time zone))
         Rows Removed by Index Recheck: 22960
         Heap Blocks: lossy=128
         Buffers: shared hit=133
         ->  Bitmap Index Scan on sms_log_sent_brin (actual time=0.013..0.014 rows=1280.00 loops=1)
               Index Cond: ((sent_at >= '2026-11-20 13:30:00+00'::timestamp with time zone) AND (sent_at < '2026-11-20 14:30:00+00'::timestamp with time zone))
               Index Searches: 1
               Buffers: shared hit=5
 Planning:
   Buffers: shared hit=8
 Planning Time: 0.057 ms
 Execution Time: 0.874 ms
(15 rows)
```

An index of 24 kB for a table of 43 MB. It is so small that you can read it. `pageinspect` (chapter 2) shows its entries:

```bash run
psql <<'SQL'
CREATE EXTENSION IF NOT EXISTS pageinspect;
SELECT blknum AS from_page, value AS lowest_and_highest
FROM brin_page_items(get_raw_page('sms_log_sent_brin', 2), 'sms_log_sent_brin') ORDER BY blknum LIMIT 4;
SQL
```

```text
CREATE EXTENSION
 from_page |                 lowest_and_highest                 
-----------+----------------------------------------------------
         0 | {2026-09-30 18:30:05+00 .. 2026-10-02 03:23:20+00}
       128 | {2026-10-02 03:23:25+00 .. 2026-10-03 12:16:40+00}
       256 | {2026-10-03 12:16:45+00 .. 2026-10-04 21:10:00+00}
       384 | {2026-10-04 21:10:05+00 .. 2026-10-06 06:03:20+00}
(4 rows)
```

(The `2` is the page of the index. Page 0 describes the index, page 1 is a map of the ranges, and the entries begin on page 2.)

One line for every 128 pages. The question "20 November, 19:00 to 20:00" can only match one of these lines, so Postgres
reads 128 pages of the table and skips the other 5,312.

BRIN is **lossy**: it can only say "the hour might be in these 128 pages", not in which rows. Postgres reads them all
(`lossy=128`) and tests every row again: it threw away 22,960 to keep 720. That is the price for the size.
:::

:::step{type=try title="Where BRIN does not help"}
BRIN depends on one thing: that the column follows the order of the rows on disk. `pg_stats` measures it as `correlation`
(chapter 6): 1 or -1 is perfect order, 0 is none. The meters' messages in `meter_events` were stored in no particular order.
Give them the same kind of index:

```bash run
psql <<'SQL'
SELECT tablename, attname, correlation FROM pg_stats
WHERE (tablename, attname) IN (('sms_log', 'sent_at'), ('meter_events', 'at'));
CREATE INDEX meter_events_at_brin ON meter_events USING brin (at);
SELECT blknum AS from_page, value AS lowest_and_highest
FROM brin_page_items(get_raw_page('meter_events_at_brin', 2), 'meter_events_at_brin') ORDER BY blknum LIMIT 3;
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF)
SELECT count(*) FROM meter_events WHERE at >= '2026-11-20 19:00+05:30' AND at < '2026-11-20 20:00+05:30';
DROP INDEX meter_events_at_brin;
DROP TABLE sms_log;
SQL
```

```text
  tablename   | attname | correlation  
--------------+---------+--------------
 meter_events | at      | -0.005273622
 sms_log      | sent_at |            1
(2 rows)

CREATE INDEX
 from_page |                        lowest_and_highest                        
-----------+------------------------------------------------------------------
         0 | {2026-09-29 18:49:10.982202+00 .. 2026-11-28 18:08:31.205669+00}
       128 | {2026-09-29 18:32:52.129715+00 .. 2026-11-28 18:22:53.403674+00}
       256 | {2026-09-29 18:37:52.497696+00 .. 2026-11-28 18:26:52.573019+00}
(3 rows)

                                                                 QUERY PLAN                                                                 
--------------------------------------------------------------------------------------------------------------------------------------------
 Aggregate (actual time=7.200..7.201 rows=1.00 loops=1)
   ->  Seq Scan on meter_events (actual time=0.032..7.193 rows=209.00 loops=1)
         Filter: ((at >= '2026-11-20 13:30:00+00'::timestamp with time zone) AND (at < '2026-11-20 14:30:00+00'::timestamp with time zone))
         Rows Removed by Filter: 299791
 Planning Time: 0.110 ms
 Execution Time: 7.220 ms
(6 rows)

DROP INDEX
DROP TABLE
```

Every range reaches from the end of September to the end of November. "It might be in these pages" is then true for all of
them, the index rules nothing out, and the planner is right to ignore it.

So look at `correlation` before you create a BRIN index, and ask how the table is written.
:::

:::step{type=predict title="Guess first"}
:::question
A table of readings is written in time order, with a BRIN index on the time. From today, one reading in a hundred arrives up
to a week late, from meters that had no signal. What happens to a query for one hour?
:::
- [ ] Nothing: every insert updates the index, so it stays as exact as it was
- [ ] It misses the late readings, until the index is built again
- [x] It has to read many more pages: one late reading stretches its whole range by days
:::explain
Measured on a copy of `readings` with 1% of the rows up to a week late: the query for one hour read 2,304 pages instead of
128, and took 16.6 ms. The answer stays correct. But each range of 128 pages now holds a few old readings, so its lowest time
is days back, and it "might" contain any hour of that week. The correlation still said 0.9997, so it does not warn you here.
What helps is chapter 9: a table in partitions, one for each month or day. A late reading then goes into the partition of its own
day, and leaves all the others as they were.
:::
:::

:::step{type=task task=brin_readings title="Your turn: a small index for the grid load" file="07-index-kinds/indexes.sql" line="6-7"}
Now the grid operations team. Their query, in `grid_load.sql`, adds up one hour of readings, and reads all 2.88 million to do
it:

```bash
cd /workspace/07-index-kinds
psql -f grid_load.sql
```

```text
   ->  Seq Scan on readings  (cost=0.00..61544.00 rows=1832 width=5) (actual time=66.647..68.202 rows=2000.00 loops=1)
         Rows Removed by Filter: 2878000
 Execution Time: 68.409 ms
```

The meter feed writes readings as they arrive, 48,000 a day, and nobody changes them. Make sure that this shows in the
table's order (look up the correlation of `read_at` in `pg_stats`: it should be very close to 1). Then add an index to
`indexes.sql`, below the second TODO, that uses it: of the kind that keeps two values for 128 pages. Call it
`readings_read_at_brin`, and run the file again.

Afterwards `grid_load.sql` prints a plan with these lines:

```text
         Rows Removed by Index Recheck: 18096
         Heap Blocks: lossy=128
         ->  Bitmap Index Scan on readings_read_at_brin  (cost=0.00..12.03 rows=20000 width=0) (actual time=0.060..0.060 rows=1280.00 loops=1)
 Execution Time: 1.179 ms
```

This is how the choices compare, all measured on this table (the fastest of five builds, and of six queries):

| Index on `read_at` | Size | Built in | Grid load |
|---|---|---|---|
| none | 0 | | 68 ms |
| B-tree | 20 MB | 743 ms | 0.28 ms |
| BRIN | 24 kB | 199 ms | 0.92 ms |

BRIN is a little slower than the B-tree, at a thousandth of the size, and it costs almost nothing on each insert. (These sizes are
from `pg_relation_size`. `\di+` also counts the small map of free space next to a BRIN index, and shows 48 kB.)

The usual slip: **`CREATE INDEX ... (read_at)` without naming a kind.** That builds a B-tree, the default. It is fast, takes
20 MB, and every new reading must be written into it. Check asks for the small one, and tries two different hours.

Press **Check**.
:::

:::step{type=concept title="More kinds of index"}
Three more, each on tonight's database. Run them and compare the plans before and after.

**An expression index.** Support staff look up a meter by its serial, in capitals or not. Chapter 5 showed that a function
around a column hides the column from its index. Unless the index is on the expression itself:

```bash run
psql <<'SQL'
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF) SELECT id, serial FROM meters WHERE lower(serial) = 'gp00004242';
CREATE INDEX meters_serial_lower_idx ON meters (lower(serial));
ANALYZE meters;
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF) SELECT id, serial FROM meters WHERE lower(serial) = 'gp00004242';
SQL
```

```text
                            QUERY PLAN                            
------------------------------------------------------------------
 Seq Scan on meters (actual time=1.185..10.099 rows=1.00 loops=1)
   Filter: (lower(serial) = 'gp00004242'::text)
   Rows Removed by Filter: 49999
 Planning Time: 0.295 ms
 Execution Time: 10.152 ms
(5 rows)

CREATE INDEX
ANALYZE
                                           QUERY PLAN                                            
-------------------------------------------------------------------------------------------------
 Index Scan using meters_serial_lower_idx on meters (actual time=0.027..0.028 rows=1.00 loops=1)
   Index Cond: (lower(serial) = 'gp00004242'::text)
   Index Searches: 1
 Planning Time: 7.097 ms
 Execution Time: 0.040 ms
(5 rows)
```

**A covering index** (`INCLUDE`). The wallet screen adds up one meter's recharges. An index on `meter_id` that also carries
`amount_paise` has everything this query asks for, so Postgres need not open the table at all:

```bash run
psql <<'SQL'
CREATE INDEX recharges_meter_cover_idx ON recharges (meter_id) INCLUDE (amount_paise);
VACUUM ANALYZE recharges;
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF) SELECT sum(amount_paise) FROM recharges WHERE meter_id = 4242;
SQL
```

```text
CREATE INDEX
VACUUM
                                                    QUERY PLAN                                                    
------------------------------------------------------------------------------------------------------------------
 Aggregate (actual time=0.038..0.039 rows=1.00 loops=1)
   ->  Index Only Scan using recharges_meter_cover_idx on recharges (actual time=0.032..0.033 rows=16.00 loops=1)
         Index Cond: (meter_id = 4242)
         Heap Fetches: 0
         Index Searches: 1
 Planning Time: 0.158 ms
 Execution Time: 0.060 ms
(7 rows)
```

This is an **index-only scan**. `Heap Fetches: 0` means that it read no page of the table. (The heap is Postgres' word for
the table itself.) How it knows that it can skip them is chapter 14's subject, the visibility map; the VACUUM in the middle
brought it up to date. The index is 21 MB, so this pays for a query that runs all day, not for every query.

**A GIN index on JSON.** The partial index above answers one fixed question about the JSON. For questions you do not know yet
("all events with this firmware"), index everything in it. `payload @> '{"type": "tamper"}'` asks for the rows whose
payload **contains** that key and value. A GIN index (Generalized Inverted iNdex) keeps, for each key and value inside the
JSON, the list of rows that have it, like the index at the back of a book:

```bash run
psql <<'SQL'
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF) SELECT id, at FROM meter_events WHERE payload @> '{"type": "tamper"}';
CREATE INDEX meter_events_payload_gin ON meter_events USING gin (payload jsonb_path_ops);
SELECT pg_size_pretty(pg_relation_size('meter_events_payload_gin')) AS gin_size;
EXPLAIN (ANALYZE, COSTS OFF, BUFFERS OFF) SELECT id, at FROM meter_events WHERE payload @> '{"type": "tamper"}';
SQL
```

```text
                                QUERY PLAN                                
--------------------------------------------------------------------------
 Seq Scan on meter_events (actual time=0.073..34.499 rows=572.00 loops=1)
   Filter: (payload @> '{"type": "tamper"}'::jsonb)
   Rows Removed by Filter: 299428
 Planning Time: 0.277 ms
 Execution Time: 34.541 ms
(5 rows)

CREATE INDEX
 gin_size 
----------
 2064 kB
(1 row)

                                             QUERY PLAN                                             
----------------------------------------------------------------------------------------------------
 Bitmap Heap Scan on meter_events (actual time=0.141..0.686 rows=572.00 loops=1)
   Recheck Cond: (payload @> '{"type": "tamper"}'::jsonb)
   Heap Blocks: exact=538
   ->  Bitmap Index Scan on meter_events_payload_gin (actual time=0.078..0.079 rows=572.00 loops=1)
         Index Cond: (payload @> '{"type": "tamper"}'::jsonb)
         Index Searches: 1
 Planning Time: 0.216 ms
 Execution Time: 0.718 ms
(8 rows)
```

`jsonb_path_ops` is a smaller variant of GIN that supports `@>` and little else; the default one also answers "does this key
exist?" (`payload ? 'cover'`). GIN also indexes arrays and full-text search.

| Kind | Best for |
|---|---|
| B-tree (default) | equality and ranges on ordinary values, sorting |
| partial | a small, often-queried part of a big table |
| expression | queries on a computed value (`lower(...)`, a date in India time) |
| covering (`INCLUDE`) | index-only scans for one frequent query |
| BRIN | huge tables that are written in the order you search them (time series) |
| GIN | values that contain many things: JSONB, arrays, text search |
| GiST, SP-GiST | geometry, ranges, nearest-neighbour searches |
| hash | equality only; rarely better than a B-tree |
:::

:::step{type=history title="An index for every shape of data"}
Postgres is unusual in letting new kinds of index be added without changing the core, an idea from the original
POSTGRES project. GiST, GIN and BRIN came out of that openness. Partial, expression and covering indexes are not kinds of
their own: they are the ordinary B-tree with one more idea.

:::timeline
- **1989** Michael Stonebraker's paper "The Case for Partial Indexes".
- **1995** Joseph Hellerstein, Jeffrey Naughton and Avi Pfeffer describe GiST, the generalized search tree.
- **2006** PostgreSQL 8.2 adds GIN, written by Oleg Bartunov and Teodor Sigaev.
- **2014** PostgreSQL 9.4 adds the jsonb type, with GIN support.
- **2016** PostgreSQL 9.5 adds BRIN, by Álvaro Herrera.
- **2018** PostgreSQL 11 adds INCLUDE columns for covering indexes.
- **2025** PostgreSQL 18 adds the skip scan, which lets a B-tree help with its second column alone (see Go deeper).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An index is defined on `recharges (created_at DESC) WHERE status = 'failed'`. Which queries can use it?
:::
- [ ] All queries on `recharges` that sort by `created_at` or filter on it, whatever the status
- [ ] Queries that filter on `status`, whichever of the three values they ask for
- [x] Queries whose own WHERE asks for failed recharges only
:::explain
A partial index exists only for rows matching its predicate. The planner uses it when the query's conditions guarantee
the same rows are wanted.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A table `events` grows by 10 million rows a day. They are written in time order, never changed, and read by time range. Which
index on the time column fits best?
:::
- [x] BRIN: kilobytes instead of gigabytes, and almost no cost on each insert
- [ ] GIN: it is made for tables with very many rows, and finds each of them quickly
- [ ] A B-tree: the only kind that can answer a question about a range of times
:::explain
A B-tree would answer it too, and faster, but it would grow by about 200 MB a day (`recharges_pkey` needs 21 MB for a
million rows), and every insert would have to write into it. GIN is for values that contain many things, such as JSON.
Chapter 9 adds the other half of the answer: partitioning by time.
:::
:::

:::step{type=deep-dive title="Go deeper: costs, BRIN tuning, and unused indexes"}
**Every index costs writes.** An INSERT adds an entry to every index on the table (a partial index only when the row
matches). Many indexes also stop UPDATEs from being HOT (chapter 2's deep dive). Count your indexes on busy tables.

**BRIN tuning.** `WITH (pages_per_range = 32)` makes ranges smaller: a slightly bigger index, fewer rows to recheck.
New pages are summarised by autovacuum or `brin_summarize_new_values()`; until then they are always read.

**A partial index and a parameter.** An application rarely writes `status = 'failed'` into the query. It sends `status = $1` and
the value apart from it. For each call Postgres normally makes a plan with the value in it, and then it can use the partial index.
But it may also make one **generic plan** for all values, once, when that does not look more expensive, and such a plan
cannot use the index: next time `$1` could be `success`. Here we force the second case:

```bash run
psql <<'SQL'
PREPARE newest(text) AS SELECT id FROM recharges WHERE status = $1 ORDER BY created_at DESC LIMIT 50;
EXPLAIN (COSTS OFF) EXECUTE newest('failed');
SET plan_cache_mode = force_generic_plan;
EXPLAIN (COSTS OFF) EXECUTE newest('failed');
SQL
```

```text
PREPARE
                        QUERY PLAN                        
----------------------------------------------------------
 Limit
   ->  Index Scan using recharges_failed_idx on recharges
(2 rows)

SET
             QUERY PLAN              
-------------------------------------
 Limit
   ->  Sort
         Sort Key: created_at DESC
         ->  Seq Scan on recharges
               Filter: (status = $1)
(5 rows)
```

If such a query is slow in the application and fast in psql, look for this. The way out: write the constant into the query, or set
`plan_cache_mode = force_custom_plan` for that role.

**Several columns, and the skip scan.** An index on `(status, created_at)` is sorted by status first, like a list sorted by
surname and then by first name. It is made for questions about a status, or a status and a time. Until PostgreSQL 17 it was
nearly useless for a time alone. Since version 18, Postgres can **skip**: when the first column has only a few different
values, it searches the times below each value in turn. `status` has three:

```bash run
psql <<'SQL'
CREATE INDEX status_created_idx ON recharges (status, created_at);
EXPLAIN (ANALYZE, COSTS OFF)
SELECT count(*) FROM recharges WHERE created_at >= '2026-11-27 19:00+05:30' AND created_at < '2026-11-27 19:05+05:30';
DROP INDEX status_created_idx;
SQL
```

```text
CREATE INDEX
                                                                           QUERY PLAN                                                                           
----------------------------------------------------------------------------------------------------------------------------------------------------------------
 Aggregate (actual time=0.089..0.089 rows=1.00 loops=1)
   Buffers: shared hit=17 read=10
   I/O Timings: shared read=0.035
   ->  Index Only Scan using status_created_idx on recharges (actual time=0.045..0.085 rows=19.00 loops=1)
         Index Cond: ((created_at >= '2026-11-27 13:30:00+00'::timestamp with time zone) AND (created_at < '2026-11-27 13:35:00+00'::timestamp with time zone))
         Heap Fetches: 0
         Index Searches: 6
         Buffers: shared hit=17 read=10
         I/O Timings: shared read=0.035
 Planning:
   Buffers: shared hit=72 read=1 dirtied=2
   I/O Timings: shared read=0.012
 Planning Time: 0.268 ms
 Execution Time: 0.128 ms
(14 rows)

DROP INDEX
```

`Index Searches: 6`: a few short searches instead of one, and no scan of the table. With `meter_id` as the first column,
which has 50,000 values, it would not pay. So the old advice still holds for most indexes: put the column you always filter
on first.

**Find duplicates and bloat.** Two indexes with the same leading columns usually means one can go. `pgstattuple`'s
`pgstatindex()` shows how full an index's pages are (chapter 14).
:::

:::step{type=recap}
You can now:

- build a partial index for a small, hot part of a table, and know when a query can use it;
- choose BRIN for append-only data in natural order, check the order with `pg_stats.correlation`, and read a lossy
  bitmap scan;
- use expression indexes, covering indexes with INCLUDE (index-only scans), and GIN for JSONB;
- weigh an index's size and its cost on every write against what it saves.

Next, chapter 8: finding the worst query in the whole system with pg_stat_statements.
:::
