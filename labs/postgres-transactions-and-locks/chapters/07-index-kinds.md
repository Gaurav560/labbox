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
The refund desk's query, from `refunds.sql`:

```text
 Limit (actual time=29.935..29.937 rows=50.00 loops=1)
   ->  Sort (actual time=29.933..29.934 rows=50.00 loops=1)
         Sort Key: created_at DESC
         Sort Method: top-N heapsort  Memory: 32kB
         ->  Seq Scan on recharges (actual time=0.035..25.640 rows=39917.00 loops=1)
               Filter: (status = 'failed'::text)
               Rows Removed by Filter: 960083
 Execution Time: 29.969 ms
```

Only 39,917 of a million recharges failed (`top-N heapsort` keeps just the best 50 while scanning, so the sort is
cheap; the scan is not). The obvious index, `(status, created_at)`, works: 0.044 ms. It is also **30 MB**, because it
holds all million recharges, 95% of which are `success` and never looked up this way.

A **partial index** has a `WHERE` of its own and holds only the rows that match it:

```sql
CREATE INDEX recharges_failed_idx ON recharges (created_at DESC) WHERE status = 'failed';
```

**896 kB** instead of 30 MB, built in 60 ms instead of 597, and as fast:

```text
 Limit (actual time=0.013..0.030 rows=50.00 loops=1)
   ->  Index Scan Backward using recharges_failed_idx on recharges (actual time=0.012..0.028 rows=50.00 loops=1)
 Execution Time: 0.035 ms
```

There is no `Index Cond` at all: every entry in the index is already a failed recharge. ("Backward" means the scan
reads the index from its far end; a B-tree can be read in either direction.) A successful recharge never touches this
index, so the busiest insert in Gridpay pays nothing for it.

The rule for using it: the query's WHERE must **imply** the index's WHERE. `status = 'failed'` does; `status =
'refunded'` does not, and plans a Seq Scan.
:::

:::step{type=task task=partial_index title="Your turn: the refund queue's own index" file="07-index-kinds/indexes.sql" line="3-4"}
Create a partial index for the refund desk.

Step by step:

1. Run `psql -f refunds.sql` and look at the Seq Scan.
2. In `indexes.sql`, below the first TODO:
   `CREATE INDEX IF NOT EXISTS recharges_failed_idx ON recharges (created_at DESC) WHERE status = 'failed';`
   (`IF NOT EXISTS` lets you run the file again later without an error.)
3. Run `psql -f indexes.sql` (the second TODO is still a comment), then `refunds.sql` again.
4. Compare sizes: `\di+ recharges_failed_idx`.

The usual slip: **the full index on `(status, created_at)`.** It is fast, and Check accepts the speed but not the 30 MB:
drop it (`DROP INDEX ...`) and keep the partial one.

Press **Check**.
:::

:::step{type=concept title="BRIN: an index for data that arrives in order"}
The hourly grid load, from `grid_load.sql`: 54 ms, a Seq Scan, `Rows Removed by Filter: 2878000` to keep 2,000. A
B-tree on `read_at` makes it 0.21 ms, at the price of 20 MB and an index entry for every one of the 48,000 readings
written each day.

`readings` has a property the B-tree does not use: the meter feed writes readings **in time order**, and nobody updates
them. So the table itself is already sorted by `read_at`. A **BRIN** index (Block Range INdex) stores, for each range
of 128 pages, just the lowest and the highest `read_at` in it.

:::diagram{name="pg-brin"}
Readings fill the table in time order; BRIN keeps the lowest and highest read_at of each 128-page range; a query skips every range that cannot match.
:::

```sql
CREATE INDEX readings_read_at_brin ON readings USING brin (read_at);
```

24 kB. The plan:

```text
 Aggregate (actual time=0.740..0.741 rows=1.00 loops=1)
   Buffers: shared hit=133
   ->  Bitmap Heap Scan on readings (actual time=0.269..0.646 rows=2000.00 loops=1)
         Recheck Cond: ((read_at >= '2026-11-27 13:30:00+00'::timestamp with time zone) AND (read_at < '2026-11-27 14:30:00+00'::timestamp with time zone))
         Rows Removed by Index Recheck: 18096
         Heap Blocks: lossy=128
         ->  Bitmap Index Scan on readings_read_at_brin (actual time=0.018..0.018 rows=1280.00 loops=1)
 Execution Time: 0.753 ms
```

BRIN is **lossy**: it can only say "the hour might be in these 128 pages". Postgres reads them all (`lossy=128`) and
rechecks each row, throwing away 18,096 to keep 2,000. 0.75 ms against the B-tree's 0.21: a little slower, at a
thousandth of the size.

| Index on read_at | Size | Built in | Grid load |
|---|---|---|---|
| none | 0 | | 54.459 ms |
| B-tree | 20 MB | 438 ms | 0.209 ms |
| BRIN | 24 kB | 163 ms | 0.753 ms |

BRIN works only while the column follows the physical order. We found that out by accident: our first load of the
lab's readings wrote them meter by meter, not hour by hour. `pg_stats` showed a `correlation` of -0.005 for `read_at`
(1 is perfect order), and with the same BRIN index the planner chose the Seq Scan, rightly: every range held every
time of day.
:::

:::step{type=predict title="Guess first"}
:::question
Someone runs `UPDATE readings SET read_at = read_at + interval '5 minutes'` to fix a clock error on all the meters.
What happens to the BRIN index's usefulness?
:::
- [ ] Nothing: the index is updated
- [x] It gets worse: the new row versions are written wherever there is free space (often at the end), so ranges stop matching time
- [ ] It becomes a B-tree
:::explain
An UPDATE writes new row versions (chapter 2), not necessarily on the same page. Time order on disk is lost and the
summaries widen. BRIN suits append-only data: logs, readings, events.
:::
:::

:::step{type=task task=brin_readings title="Your turn: a BRIN index for the grid load" file="07-index-kinds/indexes.sql" line="6-7"}
Give the hourly grid load a BRIN index.

Step by step:

1. Run `psql -f grid_load.sql`: the Seq Scan over 2.88 million rows.
2. Check the order first: `SELECT correlation FROM pg_stats WHERE tablename = 'readings' AND attname = 'read_at';`
   It should be close to 1 on your database.
3. In `indexes.sql`, below the second TODO:
   `CREATE INDEX IF NOT EXISTS readings_read_at_brin ON readings USING brin (read_at);`
4. Run `psql -f indexes.sql`.
5. Run `grid_load.sql` again: `Bitmap Index Scan on readings_read_at_brin`, under a millisecond.

The usual slip: **a B-tree on `read_at`.** Fast, 20 MB, and an extra write for every reading. Check asks for BRIN.

Press **Check**.
:::

:::step{type=concept title="More kinds of index"}
Three more, all measured on tonight's database:

**An expression index.** Support staff search meters by serial, in whatever case the caller says it:
`WHERE lower(serial) = 'gp00004242'`. Chapter 5 showed that a function of a column hides it from its index. Unless the
index is on the expression itself:

```text
CREATE INDEX meters_serial_lower_idx ON meters (lower(serial));
  before: Seq Scan on meters ... Rows Removed by Filter: 49999 ... Execution Time: 7.411 ms
  after:  Bitmap Index Scan on meters_serial_lower_idx ... Execution Time: 0.023 ms
```

**A covering index** (`INCLUDE`). The wallet screen sums a meter's recharges. An index on `meter_id` that also
*includes* `amount_paise` answers without touching the table at all:

```text
CREATE INDEX recharges_meter_cover_idx ON recharges (meter_id) INCLUDE (amount_paise);
 Aggregate (actual time=0.020..0.020 rows=1.00 loops=1)
   ->  Index Only Scan using recharges_meter_cover_idx on recharges (actual time=0.015..0.016 rows=16.00 loops=1)
         Index Cond: (meter_id = 4242)
         Heap Fetches: 0
```

An **index-only scan**. `Heap Fetches: 0` means no table page was needed, thanks to the visibility map (chapter 14).

**A GIN index on JSON.** Meters send events as JSON in `meter_events.payload`: heartbeats, low-balance warnings, and
572 tamper alarms among 300,000 events. Finding the tamper alarms with `payload @> '{"type": "tamper"}'` (`@>` means
"contains") scans everything: 34 ms. A **GIN** index (Generalized Inverted iNdex) keeps, for each key and value
inside the JSON, the list of rows that contain it, like the index at the back of a book:

```text
CREATE INDEX meter_events_payload_gin ON meter_events USING gin (payload jsonb_path_ops);
  2064 kB, built in 106 ms
 Bitmap Index Scan on meter_events_payload_gin (actual time=0.050..0.051 rows=572.00 loops=1)
   Index Cond: (payload @> '{"type": "tamper"}'::jsonb)
 Execution Time: 0.517 ms
```

`jsonb_path_ops` is a smaller GIN variant that supports `@>` only; the default one also supports key-exists
operators. GIN also indexes arrays and full-text search.

| Kind | Best for |
|---|---|
| B-tree (default) | equality and ranges on ordinary values, sorting |
| partial | a small, often-queried part of a big table |
| expression | queries on a computed value (`lower(...)`, a date in India time) |
| covering (`INCLUDE`) | index-only scans for one frequent query |
| BRIN | huge append-only tables in natural order (time series) |
| GIN | values that contain many things: JSONB, arrays, text search |
| GiST, SP-GiST | geometry, ranges, nearest-neighbour searches |
| hash | equality only; rarely better than a B-tree |
:::

:::step{type=history title="An index for every shape of data"}
Postgres is unusual in letting new kinds of index be added without changing the core, an idea from the original
POSTGRES project. Most of tonight's kinds came from that openness.

:::timeline
- **1989** Michael Stonebraker's paper "The Case for Partial Indexes".
- **1995** Joseph Hellerstein and colleagues at Berkeley describe GiST, the generalized search tree.
- **2006** PostgreSQL 8.2 adds GIN, written by Oleg Bartunov and Teodor Sigaev.
- **2014** PostgreSQL 9.4 adds the jsonb type, with GIN support.
- **2016** PostgreSQL 9.5 adds BRIN, by Álvaro Herrera.
- **2018** PostgreSQL 11 adds INCLUDE columns for covering indexes.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which queries can use `CREATE INDEX ... ON recharges (created_at DESC) WHERE status = 'failed'`?
:::
- [ ] Any query on recharges ordered by created_at
- [x] Queries whose WHERE includes `status = 'failed'`
- [ ] Queries on status alone, any value
:::explain
A partial index exists only for rows matching its predicate. The planner uses it when the query's conditions guarantee
the same rows are wanted.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`events` grows by 10 million rows a day, appended in time order, queried by time range. Which index fits best?
:::
- [ ] A GIN index on the time column
- [x] A BRIN index on the time column: kilobytes instead of gigabytes, and almost no cost on insert
- [ ] No index: Seq Scans are fine
:::explain
At that rate a B-tree would grow by hundreds of megabytes a day and slow every insert. Chapter 9 adds the other half
of the answer: partitioning by time.
:::
:::

:::step{type=deep-dive title="Go deeper: costs, BRIN tuning, and unused indexes"}
**Every index costs writes.** An INSERT adds an entry to every index on the table (a partial index only when the row
matches). Many indexes also stop UPDATEs from being HOT (chapter 2's deep dive). Count your indexes on busy tables.

**BRIN tuning.** `WITH (pages_per_range = 32)` makes ranges smaller: a slightly bigger index, fewer rows to recheck.
New pages are summarised by autovacuum or `brin_summarize_new_values()`; until then they are always read.

**Multicolumn order.** In `(status, created_at)`, the index helps queries on `status`, or on `status` and `created_at`,
but not on `created_at` alone (as a directory sorted by surname does not help find all the Rohans).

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
