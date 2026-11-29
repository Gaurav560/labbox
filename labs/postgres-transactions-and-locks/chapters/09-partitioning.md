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
The retention job, run on the lab's copy:

```text
gridpay=# DELETE FROM readings WHERE read_at < '2026-10-01 00:00+05:30';
DELETE 1440000
Time: 396.307 ms
 wal_written
-------------
 121 MB
 table_size | n_live_tup | n_dead_tup
------------+------------+------------
 213 MB     |    4272000 |          0
```

Read every line with chapters 2 and 3 in mind:

- **396 ms** for 1.44 million rows: each one is found and marked with `xmax` (chapter 2).
- **121 MB of WAL**: a record for every deleted row, plus full-page images. That WAL is written to disk, sent to every
  replica and kept in the archive, for data you wanted to be rid of.
- **213 MB** afterwards: the table file is exactly as big as before. The deleted rows are dead versions now, and the
  space is reused only after VACUUM (chapter 14). (The statistics have not even noticed yet: `n_dead_tup` is still 0
  a moment after the DELETE.)

With all 50,000 meters, one month is about 72 million rows. That DELETE would run for many minutes, write gigabytes of
WAL, and leave a table full of dead rows every month.
:::

:::step{type=concept title="Partitioning"}
A **partitioned table** is one table to your queries and many tables on disk. You declare a **partition key** and
create one **partition** per range of it; Postgres routes each row to its partition and, for a query, reads only the
partitions whose range can match.

:::diagram{name="pg-partitions"}
A partitioned table with one partition per month: rows are routed by read_at, queries read only matching months, and a month leaves by dropping its partition.
:::

```sql
CREATE TABLE readings_p (
  meter_id integer       NOT NULL,
  read_at  timestamptz   NOT NULL,
  kwh      numeric(8, 3) NOT NULL
) PARTITION BY RANGE (read_at);

CREATE TABLE readings_2026_09 PARTITION OF readings_p
  FOR VALUES FROM ('2026-09-01 00:00+05:30') TO ('2026-10-01 00:00+05:30');
```

A range's lower bound is included and its upper bound excluded, so months fit together with no gap and no overlap.
`\d+ readings` shows the bounds in the server's time zone:

```text
Partition key: RANGE (read_at)
Partitions:
    readings_2026_09 FOR VALUES FROM ('2026-08-31 18:30:00+00') TO ('2026-09-30 18:30:00+00')
    readings_2026_10 FOR VALUES FROM ('2026-09-30 18:30:00+00') TO ('2026-10-31 18:30:00+00')
    readings_2026_11 FOR VALUES FROM ('2026-10-31 18:30:00+00') TO ('2026-11-30 18:30:00+00')
    readings_2026_12 FOR VALUES FROM ('2026-11-30 18:30:00+00') TO ('2026-12-31 18:30:00+00')
```

Moving the data: `INSERT INTO readings_p SELECT * FROM readings;` copied the 4.27 million rows in 1.8 s, and they
landed in their months:

```text
    partition     |  count
------------------+---------
 readings_2026_09 | 1440000
 readings_2026_10 | 1488000
 readings_2026_11 | 1344000
```

An index created on the partitioned table is created on every partition, including ones you add later. Then two
renames in one transaction swap the tables, so the applications never see a moment without `readings`.
:::

:::step{type=concept title="Pruning, and what partitioning does not do"}
The hour of grid load from chapter 7, on the partitioned table:

```text
 Aggregate (actual time=1.476..1.477 rows=1.00 loops=1)
   ->  Bitmap Heap Scan on readings_2026_11 readings (actual time=0.663..1.392 rows=2000.00 loops=1)
         Rows Removed by Index Recheck: 38192
         Heap Blocks: lossy=256
         ->  Bitmap Index Scan on readings_2026_11_read_at_idx (actual time=0.027..0.027 rows=2560.00 loops=1)
 Execution Time: 1.493 ms
```

Only `readings_2026_11` appears: the planner compared the query's range with each partition's bounds and **pruned**
the others. That is the big win: next year, a question about one week reads one month, not a year.

Partitioning is not an index, though. A query that does not filter on the partition key reads **every** partition:

```text
gridpay=# EXPLAIN (COSTS OFF) SELECT count(*) FROM readings WHERE meter_id = 42;
 Aggregate
   ->  Append
         ->  Seq Scan on readings_2026_09 readings_1
         ->  Seq Scan on readings_2026_10 readings_2
         ->  Seq Scan on readings_2026_11 readings_3
         ->  Seq Scan on readings_2026_12 readings_4
```

Choose the partition key from the queries and the retention policy: here both are about time. And a row whose key fits
no partition is refused:

```text
gridpay=# INSERT INTO readings VALUES (42, '2027-01-01 00:00+05:30', 0.4);
ERROR:  no partition of relation "readings" found for row
DETAIL:  Partition key of the failing row contains (read_at) = (2026-12-31 18:30:00+00).
```

So partitions are created **ahead** of time (a monthly job, or the `pg_partman` extension), or a `DEFAULT` partition
catches the rest.
:::

:::step{type=predict title="Guess first"}
:::question
You write the bounds as `FROM ('2026-09-01') TO ('2026-10-01')`, without the offset, and copy the readings in. What
happens?
:::
- [ ] Nothing: dates are dates
- [x] The copy stops: the first reading, 00:00 on 1 September in India, is 18:30 on 31 August in UTC, and no partition takes it
- [ ] The rows go to the wrong months silently
:::explain
We tried it:

```text
ERROR:  no partition of relation "readings_p" found for row
DETAIL:  Partition key of the failing row contains (read_at) = (2026-08-31 18:30:00+00).
```

The server's time zone is UTC (chapter 5), so a date without an offset means UTC midnight. Had there been an August
partition, the first five and a half hours of every month would have gone to the month before, silently.
:::
:::

:::step{type=task task=partition_readings title="Your turn: partition readings by month" file="09-partitioning/partition.sql" line="3-8"}
Write `partition.sql` and run it.

Step by step:

1. `CREATE TABLE readings_p (...) PARTITION BY RANGE (read_at);` with the same three columns as `readings`
   (`\d readings` shows them).
2. Four partitions, September to December 2026, each `FOR VALUES FROM ('2026-MM-01 00:00+05:30') TO (the next month)`.
3. `INSERT INTO readings_p SELECT * FROM readings;`
4. `CREATE INDEX readings_p_read_at_brin ON readings_p USING brin (read_at);`
5. `BEGIN; ALTER TABLE readings RENAME TO readings_old; ALTER TABLE readings_p RENAME TO readings; COMMIT;` and
   `ANALYZE readings;`
6. Run it with `psql -v ON_ERROR_STOP=1 -f partition.sql` (stop at the first error instead of renaming an empty table),
   then `psql -f hour.sql`: one partition in the plan.

If something goes wrong half way, opening the chapter again rebuilds the plain table.

Press **Check**. It counts October and November, tries a December reading, and reads the hour's plan.
:::

:::step{type=concept title="Retention by dropping a partition"}
Now September can leave the way partitioning intends:

```text
gridpay=# ALTER TABLE readings DETACH PARTITION readings_2026_09;
ALTER TABLE
Time: 1.098 ms
gridpay=# DROP TABLE readings_2026_09;
DROP TABLE
Time: 5.457 ms
```

7 ms instead of 396, almost no WAL instead of 121 MB, and the 72 MB of September's file are gone from the disk at once:
no dead rows, nothing for VACUUM. `DETACH` turns the partition into an ordinary table; you could also archive it
first (`pg_dump -t readings_2026_09`, chapter 16) and drop it after.

`DETACH` briefly takes a strong lock on the partitioned table. On a busy system, `DETACH PARTITION ... CONCURRENTLY`
avoids blocking queries, at the cost of two steps (and it cannot run inside a transaction).
:::

:::step{type=task task=drop_old title="Your turn: apply the retention policy" file="09-partitioning/retention.sql" line="3-4"}
Remove September by its partition, and drop the old plain table.

Step by step:

1. In `retention.sql`: `ALTER TABLE readings DETACH PARTITION readings_2026_09;`
2. `DROP TABLE readings_2026_09;`
3. `DROP TABLE readings_old;` (213 MB that nobody reads any more)
4. Run it, then: `SELECT min(read_at) FROM readings;` gives `2026-09-30 18:30:00+00`, which is midnight on 1 October
   in India.

The usual slip: **`DELETE FROM readings WHERE read_at < ...`** on the partitioned table. It works, slowly, writes the
121 MB of WAL, and leaves an empty September partition behind. Check notices the partition still accepting September
rows.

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
Which query benefits from partitioning readings by month?
:::
- [ ] `SELECT ... WHERE meter_id = 42`
- [x] `SELECT ... WHERE read_at >= '2026-11-20' AND read_at < '2026-11-21'`
- [ ] `SELECT count(*) FROM readings`
:::explain
Pruning needs a condition on the partition key. The other two read every partition, as before.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is dropping a partition so much cheaper than deleting its rows?
:::
- [ ] Postgres deletes faster in partitions
- [x] It removes a whole table's file at once: no row is visited, marked, logged or left for VACUUM
- [ ] DROP is not logged at all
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
