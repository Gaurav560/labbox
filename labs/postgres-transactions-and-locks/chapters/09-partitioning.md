:::step{type=story title="A billion readings"}
Today only the 1,000 meters at the heads of the feeders send half-hourly readings. Next year all 50,000 meters will:
50,000 × 48 readings a day × 365 days is **876 million rows a year**. The regulator wants three months kept online;
older readings go to the archive.

Tonight `readings` has 89 days of the 1,000 feeder-head meters: 4.27 million rows, 213 MB. The retention job deletes
September with one `DELETE`. Nandini asks you to run it on a copy first and watch, then to read what the manual says
about **partitioning**.

:::mission
Turn `readings` into a table partitioned by month, so that queries read only the months they need; then apply the
retention policy by dropping September's partition instead of deleting its rows.
:::
:::

:::step{type=concept title="What a big DELETE costs"}
Do what Nandini asks: copy the table, and run the retention job on the copy. Around the DELETE, this block also measures how
much WAL it writes (chapter 3; `\gset` keeps a result in a psql variable, here `before`), and looks at the size of the copy
three times: before, after, and after a VACUUM.

```bash run
psql <<'SQL'
CREATE TABLE readings_copy AS SELECT * FROM readings;
VACUUM ANALYZE readings_copy;
SELECT pg_size_pretty(pg_relation_size('readings_copy')) AS size_before;
SELECT pg_current_wal_insert_lsn() AS before \gset
\timing on
DELETE FROM readings_copy WHERE read_at < '2026-10-01 00:00+05:30';
\timing off
SELECT pg_size_pretty(pg_current_wal_insert_lsn() - :'before') AS wal_written;
SELECT pg_stat_force_next_flush();
SELECT pg_size_pretty(pg_relation_size('readings_copy')) AS size_after, n_live_tup, n_dead_tup
FROM pg_stat_user_tables WHERE relname = 'readings_copy';
VACUUM readings_copy;
SELECT pg_size_pretty(pg_relation_size('readings_copy')) AS size_after_vacuum;
DROP TABLE readings_copy;
SQL
```

```text
SELECT 4272000
VACUUM
 size_before 
-------------
 213 MB
(1 row)

Timing is on.
DELETE 1440000
Time: 903.001 ms
Timing is off.
 wal_written 
-------------
 93 MB
(1 row)

 pg_stat_force_next_flush 
--------------------------
 
(1 row)

 size_after | n_live_tup | n_dead_tup 
------------+------------+------------
 213 MB     |    2832000 |    1440000
(1 row)

VACUUM
 size_after_vacuum 
-------------------
 213 MB
(1 row)

DROP TABLE
```

(`pg_stat_force_next_flush()` makes the session report its counts at once; otherwise they come up to a second later.) Read it
with chapters 2 and 3 in mind:

- **0.9 seconds** for 1.44 million rows: each one is found and marked with `xmax` (chapter 2).
- **93 MB of WAL**: a record for every deleted row, and copies of whole pages when a checkpoint came shortly before. In other
  runs we saw 77 MB and 149 MB. That WAL is written to disk, sent to every replica and kept in the archive, for data you
  wanted to be rid of.
- **213 MB** afterwards: the file is exactly as big as before, with 1.44 million dead rows in it. VACUUM makes their space
  free for new rows (chapter 14), but the file keeps its size.

With all 50,000 meters, one month is about 72 million rows, fifty times as many. Every month that DELETE would write about
5 GB of WAL and leave a table full of holes.
:::

:::step{type=concept title="Partitioning"}
A **partitioned table** is one table to your queries and many tables on disk. You declare a **partition key** and
create one **partition** per range of it; Postgres puts each row into its partition and, for a query, reads only the
partitions whose range can match.

:::diagram{name="pg-partitions"}
A partitioned table with one partition per month: rows are routed by read_at, queries read only matching months, and a month leaves by dropping its partition.
:::

Build a small one: the recharge API's log, one line per request, with a partition for each **day**. The first statement makes
the table and names the partition key. It holds no rows itself. The next two make its partitions, each with the range it takes:

```bash run
psql <<'SQL'
CREATE TABLE api_log (
  at   timestamptz NOT NULL,
  path text        NOT NULL,
  ms   integer     NOT NULL
) PARTITION BY RANGE (at);

CREATE TABLE api_log_nov26 PARTITION OF api_log
  FOR VALUES FROM ('2026-11-26 00:00+05:30') TO ('2026-11-27 00:00+05:30');
CREATE TABLE api_log_nov27 PARTITION OF api_log
  FOR VALUES FROM ('2026-11-27 00:00+05:30') TO ('2026-11-28 00:00+05:30');

INSERT INTO api_log
SELECT timestamptz '2026-11-26 00:00+05:30' + n * interval '1 second', '/recharge', 20 + n % 30
FROM generate_series(0, 2 * 86400 - 1) AS n;

SELECT tableoid::regclass AS partition, count(*), min(at), max(at) FROM api_log GROUP BY 1 ORDER BY 1;
SQL
```

```text
CREATE TABLE
CREATE TABLE
CREATE TABLE
INSERT 0 172800
   partition   | count |          min           |          max           
---------------+-------+------------------------+------------------------
 api_log_nov26 | 86400 | 2026-11-25 18:30:00+00 | 2026-11-26 18:29:59+00
 api_log_nov27 | 86400 | 2026-11-26 18:30:00+00 | 2026-11-27 18:29:59+00
(2 rows)
```

The INSERT named only `api_log`, and every row found its day. (`tableoid` is a hidden column like `ctid`: the table a row is
stored in.) A range's lower bound is included and its upper bound is not, so the days fit together with no gap and no overlap.

`\d+ api_log` prints the bounds in the server's time zone, UTC. Midnight in India is 18:30 of the day before:

```bash run
psql -c "\d+ api_log" | grep -E "^Partition|FOR VALUES"
```

```text
Partition key: RANGE (at)
Partitions:
    api_log_nov26 FOR VALUES FROM ('2026-11-25 18:30:00+00') TO ('2026-11-26 18:30:00+00')
    api_log_nov27 FOR VALUES FROM ('2026-11-26 18:30:00+00') TO ('2026-11-27 18:30:00+00')
```

An index created on the partitioned table is created on every partition, also on those you add later:

```bash run
psql <<'SQL'
CREATE INDEX api_log_at_brin ON api_log USING brin (at);
ANALYZE api_log;
SELECT indrelid::regclass AS on_table, indexrelid::regclass AS index FROM pg_index WHERE indrelid::regclass::text LIKE 'api_log%';
SQL
```

```text
CREATE INDEX
ANALYZE
   on_table    |        index         
---------------+----------------------
 api_log       | api_log_at_brin
 api_log_nov26 | api_log_nov26_at_idx
 api_log_nov27 | api_log_nov27_at_idx
(3 rows)
```

**From a plain table to a partitioned one.** An existing table cannot be turned into a partitioned table. You create the
partitioned table beside it, copy the rows with `INSERT INTO new_table SELECT * FROM old_table`, and then swap the names:
`ALTER TABLE old_name RENAME TO new_name`, twice, in **one transaction**. The applications see the old table or the new one,
and never a moment without any.
:::

:::step{type=concept title="Pruning, and what partitioning does not do"}
One hour of the log, and then a question that does not mention the time:

```bash run
psql <<'SQL'
EXPLAIN (COSTS OFF) SELECT avg(ms) FROM api_log WHERE at >= '2026-11-27 19:00+05:30' AND at < '2026-11-27 20:00+05:30';
EXPLAIN (COSTS OFF) SELECT avg(ms) FROM api_log WHERE ms > 45;
SQL
```

```text
                                                                      QUERY PLAN                                                                      
------------------------------------------------------------------------------------------------------------------------------------------------------
 Aggregate
   ->  Bitmap Heap Scan on api_log_nov27 api_log
         Recheck Cond: ((at >= '2026-11-27 13:30:00+00'::timestamp with time zone) AND (at < '2026-11-27 14:30:00+00'::timestamp with time zone))
         ->  Bitmap Index Scan on api_log_nov27_at_idx
               Index Cond: ((at >= '2026-11-27 13:30:00+00'::timestamp with time zone) AND (at < '2026-11-27 14:30:00+00'::timestamp with time zone))
(5 rows)

                   QUERY PLAN                    
-------------------------------------------------
 Aggregate
   ->  Append
         ->  Seq Scan on api_log_nov26 api_log_1
               Filter: (ms > 45)
         ->  Seq Scan on api_log_nov27 api_log_2
               Filter: (ms > 45)
(6 rows)
```

In the first plan only `api_log_nov27` appears: the planner compared the query's range with each partition's bounds and
**pruned** the other. That is the big win: next year, a question about one week of readings reads one month, not a year.

Partitioning is not an index, though. The second query does not filter on the partition key, so it reads **every** partition.
Choose the partition key from the queries and the retention policy: for the readings, both are about time.

And a row whose key fits no partition is refused:

```bash run
psql -c "INSERT INTO api_log VALUES ('2026-11-28 09:00+05:30', '/recharge', 25)"
```

```text
ERROR:  no partition of relation "api_log" found for row
DETAIL:  Partition key of the failing row contains (at) = (2026-11-28 03:30:00+00).
```

So partitions are created **ahead** of time (a monthly job, or the `pg_partman` extension), or a `DEFAULT` partition
catches the rest.
:::

:::step{type=predict title="Guess first"}
:::question
You write the bounds as `FROM ('2026-09-01') TO ('2026-10-01')`, without the offset, and copy the readings in. What
happens?
:::
- [ ] Nothing special: a date is a date, with or without an offset
- [x] The copy stops at the first reading: no partition takes it
- [ ] The rows of each month's first hours land in the wrong month, silently
:::explain
The first reading is from 00:00 on 1 September in India, which is 18:30 on 31 August in UTC. We tried it:

```text
ERROR:  no partition of relation "readings_p" found for row
DETAIL:  Partition key of the failing row contains (read_at) = (2026-08-31 18:30:00+00).
```

The server's time zone is UTC (chapter 5), so a date without an offset means UTC midnight. Had there been an August
partition, the first five and a half hours of every month would have gone to the month before, silently.
:::
:::

:::step{type=task task=partition_readings title="Your turn: partition readings by month" file="09-partitioning/partition.sql" line="4-9"}
Turn `readings` into a table partitioned by month. In `partition.sql`, the way you built `api_log`:

1. a new table `readings_p` with the same three columns as `readings` (`\d readings` shows them), partitioned by `read_at`;
2. a partition for each month from September to December 2026, called `readings_2026_09` to `readings_2026_12`. A month starts
   at midnight **in India**;
3. every reading copied into it, and then chapter 7's index on `read_at`: a BRIN index;
4. in one transaction, the swap: `readings` becomes `readings_old`, and `readings_p` becomes `readings`. An
   `ANALYZE readings;` at the end gives the planner its numbers.

Run the file from its folder. `ON_ERROR_STOP` makes psql stop at the first error, instead of going on and giving the name
`readings` to an empty table:

```bash
cd /workspace/09-partitioning
psql -v ON_ERROR_STOP=1 -f partition.sql
psql -c "SELECT tableoid::regclass AS partition, count(*) FROM readings GROUP BY 1 ORDER BY 1"
psql -f hour.sql
```

The copy takes a few seconds. Then the readings are in their months (December is still empty), and one hour of November reads
one partition:

```text
    partition     |  count  
------------------+---------
 readings_2026_09 | 1440000
 readings_2026_10 | 1488000
 readings_2026_11 | 1344000
(3 rows)

   ->  Bitmap Heap Scan on readings_2026_11 readings (actual time=0.732..1.476 rows=2000.00 loops=1)
         Rows Removed by Index Recheck: 38192
         Heap Blocks: lossy=256
         ->  Bitmap Index Scan on readings_2026_11_read_at_idx (actual time=0.028..0.029 rows=2560.00 loops=1)
 Execution Time: 1.596 ms
```

If it stops half way, correct the file and remove what was already made with `DROP TABLE readings_p;` (its partitions go with
it), then run the file again. If `readings` itself is lost, open another chapter and come back: that builds this chapter's
database again and keeps your files.

The usual slip: **bounds without the offset, and then a partition for August to quiet the error**. The copy goes through, and
every month begins at 05:30 in India. In the next task September would take the first 11,000 readings of October with it.

Press **Check**. It counts October and November, looks where the first and the last minute of each month land, and reads the
hour's plan. It also looks at every partition (an index on `readings_p` reaches all of them, one on a single partition does not), and
in your file for the one transaction around the swap.
:::

:::step{type=concept title="Retention by dropping a partition"}
A partition can leave its table and be deleted like any other table. On the log, the 26th goes:

```bash run
psql <<'SQL'
SELECT pg_current_wal_insert_lsn() AS before \gset
\timing on
ALTER TABLE api_log DETACH PARTITION api_log_nov26;
DROP TABLE api_log_nov26;
\timing off
SELECT pg_size_pretty(pg_current_wal_insert_lsn() - :'before') AS wal_written;
SELECT tableoid::regclass AS partition, count(*) FROM api_log GROUP BY 1 ORDER BY 1;
DROP TABLE api_log;
SQL
```

```text
Timing is on.
ALTER TABLE
Time: 2.949 ms
DROP TABLE
Time: 7.897 ms
Timing is off.
 wal_written 
-------------
 5792 bytes
(1 row)

   partition   | count 
---------------+-------
 api_log_nov27 | 86400
(1 row)

DROP TABLE
```

86,400 rows are gone without one of them being touched, for less than 6 kB of WAL. `DETACH` turns the partition into an
ordinary table, and `DROP TABLE` deletes its file: the disk space is free at once, and there are no dead rows for VACUUM. The
work does not depend on the number of rows. (Your numbers may be higher, for two reasons that have nothing to do with the rows.
Right after a checkpoint the WAL holds copies of the whole catalog pages that change, chapter 3: we also saw 106 kB. And the
disk must confirm each step: with other work going on we also saw 250 ms.) Between the two steps you could archive the table
(`pg_dump -t api_log_nov26`, chapter 16).

`DETACH` briefly takes a strong lock on the partitioned table. On a busy system, `DETACH PARTITION ... CONCURRENTLY`
avoids blocking queries, at the cost of two steps (and it cannot run inside a transaction).
:::

:::step{type=task task=drop_old title="Your turn: apply the retention policy" file="09-partitioning/retention.sql" line="3-4"}
The policy keeps two full months and the current one, so September must go. In `retention.sql`, without a DELETE:

1. September's partition leaves `readings` and is deleted;
2. `readings_old`, the plain table that nobody reads any more, is deleted too. It is 213 MB.

```bash
cd /workspace/09-partitioning
psql -f retention.sql
psql -c "SELECT min(read_at) FROM readings"
```

The oldest reading is now from midnight on 1 October in India:

```text
          min           
------------------------
 2026-09-30 18:30:00+00
(1 row)
```

We measured these two statements on September's partition as well: 1.1 ms and 5.5 ms, and 4 kB of WAL, for 1.44 million rows.
The DELETE at the start of this chapter took 0.9 seconds and 93 MB.

The usual slips: **a DELETE on the partitioned table**, `WHERE read_at < ...`. It works, slowly, writes all that WAL, and leaves
an empty September partition behind. And **stopping after `DETACH`**: then `readings` is right, and September's rows still fill
the disk, in a table that nobody reads. Check notices both.

Press **Check**.
:::

:::step{type=history title="Partitioning in Postgres"}
For years Postgres users partitioned by hand, with table inheritance, CHECK constraints and triggers to route rows:
it worked, and it was easy to get wrong.

:::timeline
- **2017** PostgreSQL 10: declarative partitioning, `PARTITION BY` and `PARTITION OF`.
- **2018** PostgreSQL 11: indexes on partitioned tables, DEFAULT partitions, pruning while a query runs, primary keys across partitions.
- **2019** PostgreSQL 12: fast with thousands of partitions; foreign keys pointing at partitioned tables.
- **2021** PostgreSQL 14: `DETACH PARTITION ... CONCURRENTLY`.
:::

Partitioning is now how most large time-series tables in Postgres are kept: logs, events, readings, payments by month.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`readings` is partitioned by month. Which of these queries reads fewer rows because of that?
:::
- [ ] `SELECT sum(kwh) FROM readings WHERE meter_id = 42`
- [ ] `SELECT count(*) FROM readings`
- [x] `SELECT sum(kwh) FROM readings WHERE read_at >= '2026-11-20'`
:::explain
Pruning needs a condition on the partition key, `read_at`. This one reads November and December and skips the older months. The
other two read every partition.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is dropping a partition so much cheaper than deleting its rows?
:::
- [x] It removes a whole file at once: no row is visited, marked or logged
- [ ] Deleting from one partition needs no lock, so it never waits for other sessions
- [ ] Postgres only marks the file, and VACUUM deletes the rows later, at a quiet time
:::explain
DROP TABLE writes a small WAL record that says "this file is gone", not one per row. Retention by partition turns an
hours-long, WAL-heavy job into a catalog change.
:::
:::

:::step{type=deep-dive title="Go deeper: designing partitions"}
**How many partitions.** Each partition is a table with its own files and statistics. Hundreds are fine; tens of
thousands make planning slower. Choose the size by the retention policy and by how much a typical query reads.

**Primary keys and unique constraints** on a partitioned table must include the partition key: Postgres checks
uniqueness within each partition only.

**pg_partman** creates future partitions and drops old ones on a schedule, so nobody forgets December.

**Other kinds.** `PARTITION BY LIST (circle_id)` for categories; `PARTITION BY HASH (meter_id)` to spread rows evenly
when there is no natural range.

**Attaching a loaded table.** For a big load, fill an ordinary table first, add a CHECK constraint matching the
bounds, then `ALTER TABLE ... ATTACH PARTITION`: the check lets Postgres skip scanning it again.
:::

:::step{type=recap}
You can now:

- explain what a big DELETE costs: time, WAL, and dead rows that do not shrink the table;
- create a range-partitioned table with monthly partitions in the right time zone, move data into it and swap it in;
- read partition pruning in a plan, and know which queries do not benefit;
- create partitions ahead of time, and apply retention by detaching and dropping a partition in milliseconds.

Part 2 ends here. Next, chapter 10: Part 3 begins, and money vanishes from a wallet.
:::
