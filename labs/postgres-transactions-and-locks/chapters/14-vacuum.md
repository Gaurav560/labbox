:::step{type=story title="A table that only grows"}
Saturday morning, the weekly capacity check. `wallets` has 50,000 rows, the same as last week. Last week it was 2.5 MB.
This week it is **22 MB**, and the History tab, which reads a wallet for every page, is a little slower each day.
Autovacuum is on. It ran. It did nothing useful.

Nandini looks at one column in `pg_stat_activity` and finds the cause in a minute: a nightly export that began eight days
ago, on a Friday at 01:00, read one table inside a transaction, and never finished. "Every update since then has left its
old row behind, and the cleaner is not allowed to touch any of them. Tonight: vacuum, and the thing that stops it."

After a break, this incident is set up again from its start; the files you wrote stay.

:::mission
Measure which tables carry dead row versions; then find the session that holds VACUUM back, end it, and let VACUUM
remove 400,000 dead versions.
:::
:::

:::step{type=concept title="Dead row versions, and VACUUM"}
Chapter 2: an UPDATE writes a new version of the row and marks the old one with its `xmax`; a DELETE only marks. The old
versions stay in the table's pages, because a transaction that started earlier may still need to see them (chapter
11's snapshots). Once **no snapshot still running** could see an old version, it is **dead**, and its space can be
reused. Something must find those versions and free them: **VACUUM**.

VACUUM looks through the table's pages, removes dead versions (and their index entries), and records the freed space in the
free space map, so that new versions can go there. It does **not** give the space back to the disk: the file keeps its size,
with holes inside. (Chapter 2's `REPACK` writes the table anew and does shrink it.)

**Autovacuum** runs VACUUM by itself. A launcher process sends a worker into every database once a minute (`autovacuum_naptime`). The
worker goes through that database's tables, and runs VACUUM on each one in which enough rows have died since the last time. How many
are enough?

- 50 rows plus 20% of the table (`autovacuum_vacuum_threshold` and `autovacuum_vacuum_scale_factor`);
- but 100 million at the most, since PostgreSQL 18 (`autovacuum_vacuum_max_threshold`). Without this limit a table with 5
  billion rows would wait for 1 billion dead ones.

Autovacuum also runs ANALYZE (chapter 6), by a similar rule.
:::

:::step{type=try title="Count the dead versions"}
The extension **`pgstattuple`** reads every page of a table and counts exactly. (It is installed in the lab. On a big table it
takes as long as reading the whole table, so think before you run it at noon.)

```bash run
psql <<'SQL'
SELECT table_len, tuple_count, dead_tuple_count, round(dead_tuple_percent::numeric, 1) AS dead_pct,
       free_space, round(free_percent::numeric, 1) AS free_pct
FROM pgstattuple('wallets');
SQL
```

```text
 table_len | tuple_count | dead_tuple_count | dead_pct | free_space | free_pct 
-----------+-------------+------------------+----------+------------+----------
  23486464 |       50000 |           400000 |     81.8 |      17656 |      0.1
(1 row)
```

50,000 live rows, and 400,000 dead ones: every wallet was updated once a day, for eight days. The dead ones are 81.8% of the file, and
there is almost no free space. The gap between the live data and the size of the file is called **bloat**.
:::

:::step{type=example title="A first report from the statistics"}
You will not run `pgstattuple` on every table of a big database. Postgres also keeps cheap counters as rows change, in the view
**`pg_stat_user_tables`**, one row per table. Here is a report from it: how often was each table updated, and how many of those
updates were HOT, the cheap kind that needs no new index entry (chapter 2)?

```bash run
psql <<'SQL'
SELECT relname                                                 AS table_name,
       n_tup_upd                                               AS updated,
       n_tup_hot_upd                                           AS updated_hot,
       round(100.0 * n_tup_hot_upd / nullif(n_tup_upd, 0), 1)  AS hot_pct
FROM pg_stat_user_tables
ORDER BY n_tup_upd DESC, relname;
SQL
```

```text
 table_name | updated | updated_hot | hot_pct 
------------+---------+-------------+---------
 wallets    |  400000 |           0 |     0.0
 circles    |       0 |           0 |        
 consumers  |       0 |           0 |        
 meters     |       0 |           0 |        
 recharges  |       0 |           0 |        
(5 rows)
```

Only `wallets` was updated, 400,000 times. None of those updates was HOT, because its pages were full, so every one of them
left something behind in the index as well.

Two details of the percentage are worth copying:

- **`100.0`**, not `100`. With whole numbers only, Postgres divides whole numbers and drops everything after the point.
- **`nullif(n_tup_upd, 0)`** turns a 0 into NULL. A table without updates then gets an empty field instead of stopping the
  whole report with `division by zero`.
:::

:::step{type=task task=find_bloat title="Your turn: a bloat report" file="14-vacuum/bloat.sql" line="3-5"}
Write the report that Nandini wants to see every Saturday: which tables carry dead row versions, the worst first.

One row for each table of Gridpay, from `pg_stat_user_tables`, with six columns:

| Column | What it holds |
|---|---|
| `table_name` | the table |
| `live` | live rows, from `n_live_tup` |
| `dead` | dead versions, from `n_dead_tup` |
| `dead_pct` | the dead as a percentage of live and dead together, one decimal; an empty table must not stop the report |
| `size` | the size of the table's own file, readable; the view has the table's id in `relid`, which `pg_relation_size` takes |
| `last_autovacuum` | when autovacuum last cleaned it |

Run it with `psql -f bloat.sql` in `/workspace/14-vacuum`. The order of the tables without dead versions does not matter:

```text
 table_name |  live  |  dead  | dead_pct |    size    |        last_autovacuum        
------------+--------+--------+----------+------------+-------------------------------
 wallets    |  50000 | 400000 |     88.9 | 22 MB      | 2026-12-23 22:21:28.484117+00
 consumers  |  50000 |      0 |      0.0 | 3336 kB    | 
 circles    |      5 |      0 |      0.0 | 8192 bytes | 
 meters     |  50000 |      0 |      0.0 | 3336 kB    | 
 recharges  | 200000 |      0 |      0.0 | 13 MB      | 
(5 rows)
```

`dead_pct` is 88.9 here, and pgstattuple said 81.8. Both are right: the statistics count rows, and pgstattuple counts bytes.
`last_autovacuum` is filled for `wallets` as soon as the chapter has been open for a minute or two: autovacuum notices the
400,000 dead versions, comes every minute, and still does not remove any. The next step shows why.

Press **Check**. It runs your report three times: as it is, with one new, empty table among the others, and with a copy of the view in
which more tables than `wallets` have dead versions. You can run the report again after the next task: the numbers change, and Check
always compares them with the live statistics.
:::

:::step{type=try title="The horizon: why VACUUM removed nothing"}
Last night's VACUUM did run. Run it again, and let it say what it finds:

```bash run
psql -c "VACUUM (VERBOSE) wallets"
```

```text
INFO:  vacuuming "gridpay.public.wallets"
INFO:  finished vacuuming "gridpay.public.wallets": index scans: 0
pages: 0 removed, 2867 remain, 2867 scanned (100.00% of total), 0 eagerly scanned
tuples: 0 removed, 450000 remain, 400000 are dead but not yet removable
removable cutoff: 723, which was 65 XIDs old when operation ended
frozen: 0 pages from table (0.00% of total) had 0 tuples frozen
visibility map: 0 pages set all-visible, 0 pages set all-frozen (0 were all-visible)
index scan not needed: 0 pages from table (0.00% of total) had 0 dead item identifiers removed
I/O timings: read: 0.000 ms, write: 0.000 ms
avg read rate: 0.000 MB/s, avg write rate: 0.000 MB/s
buffer usage: 5780 hits, 0 reads, 0 dirtied
WAL usage: 0 records, 0 full page images, 0 bytes, 0 full page image bytes, 0 buffers full
memory usage: dead item storage 0.02 MB accumulated across 0 resets (limit 64.00 MB each)
system usage: CPU: user: 0.01 s, system: 0.00 s, elapsed: 0.01 s
VACUUM
```

The line to read is **"400000 are dead but not yet removable"**. VACUUM saw all of them, and it was not allowed to remove a
single one. The next line says why. The **removable cutoff** is a transaction id: only versions that died before it may go.
Every running snapshot has an oldest transaction that it still needs, and the cutoff is the oldest of them all.
`pg_stat_activity` shows it for each session as `backend_xmin`, and `horizon.sql` lists them:

```bash run
cd /workspace/14-vacuum
psql -f horizon.sql
```

```text
 pid | application_name |        state        | backend_xmin | xmin_age |    open_for     
-----+------------------+---------------------+--------------+----------+-----------------
 111 | nightly-export   | idle in transaction |          723 |       65 | 00:01:27.041517
 129 | psql             | active              |          788 |        0 | 00:00:00
(2 rows)
```

The `backend_xmin` of `nightly-export` is exactly the cutoff. The export began a `REPEATABLE READ` transaction, so its snapshot
was taken at its first query and lasts until the transaction ends. Every version that died since then might, in theory, still
be read by it. (In the lab the export began when you opened the chapter, and only a few transactions have passed since then.
Gridpay's real one had been open for eight days.)

:::diagram{name="pg-vacuum"}
An old snapshot keeps every version made dead after it began; once it ends, VACUUM removes them all and their space is reused.
:::

Anything that keeps an old snapshot holds VACUUM back: a session that is idle in transaction (chapter 12), a very long
report, a replica with `hot_standby_feedback` (chapter 18), an abandoned replication slot, a forgotten prepared
transaction.
:::

:::step{type=predict title="Guess first"}
:::question
You end the export and run `VACUUM wallets`. 400,000 dead versions are removed. How big is the file of `wallets` now?
:::
- [ ] 2.5 MB, as it was a week ago: the dead versions took up all the rest
- [ ] 22 MB at first, but autovacuum gives the free space back to the disk within a few minutes
- [x] 22 MB: the space is free, but inside the file, ready for new versions
:::explain
VACUUM can only cut off pages at the very end of the file, and only when they are completely empty. Here the newest versions
sit at the end. After the next task you can see it: still 22 MB, 88.6% of it free. The table stops growing, because new
versions go into that space. How to get the 20 MB back is the step after the task.
:::
:::

:::step{type=task task=vacuum_blocker title="Your turn: free the cleaner" file="14-vacuum/horizon.sql" line="9-10"}
Make VACUUM remove the 400,000 dead versions of `wallets`.

Below the TODO in `horizon.sql`, write two statements:

1. One that ends the session which holds the oldest snapshot, and only that one. You did the same in chapter 12: find it by its
   `application_name` and its `state`.
2. A `VACUUM` of `wallets` that tells you what it did.

Run the file with `psql -f horizon.sql` in `/workspace/14-vacuum`. After the list of sessions and the `t` of the ended one,
VACUUM reports:

```text
psql:horizon.sql:14: INFO:  vacuuming "gridpay.public.wallets"
psql:horizon.sql:14: INFO:  finished vacuuming "gridpay.public.wallets": index scans: 1
pages: 0 removed, 2867 remain, 2867 scanned (100.00% of total), 0 eagerly scanned
tuples: 400000 removed, 50000 remain, 0 are dead but not yet removable
removable cutoff: 788, which was 0 XIDs old when operation ended
new relfrozenxid: 730, which is 57 XIDs ahead of previous value
frozen: 0 pages from table (0.00% of total) had 0 tuples frozen
visibility map: 2867 pages set all-visible, 2547 pages set all-frozen (0 were all-visible)
index scan needed: 2548 pages from table (88.87% of total) had 400000 dead item identifiers removed
index "wallets_pkey": pages: 689 in total, 0 newly deleted, 0 currently deleted, 0 reusable
...
```

`0 are dead but not yet removable`. Run `bloat.sql` again: `wallets` has 0 dead versions now.

The line that begins with **visibility map** matters for chapter 5's index-only scans. Every page is now marked "all visible",
so an index-only scan does not have to look into the table. What "all frozen" means comes at the end of this chapter.

The usual slip: **running VACUUM while the export is still there.** Then it says `0 removed`, and Check names the session. On a
busy machine this can happen even with both statements in the right order: `pg_terminate_backend(pid)` only sends the order to
stop and returns at once, and VACUUM may start before the session is gone. With a number of milliseconds behind the pid,
`pg_terminate_backend(pid, 5000)` waits until it has ended, 5 seconds at most.

Press **Check**.
:::

:::step{type=try title="Give the 20 MB back, while recharges go on"}
VACUUM made the space free, but the file is as big as before:

```bash run
psql -At <<'SQL'
SELECT 'wallets: ' || pg_size_pretty(pg_relation_size('wallets'))
    || ', free: ' || round(free_percent::numeric, 1) || '%' FROM pgstattuple('wallets');
SELECT 'its index: ' || pg_size_pretty(pg_relation_size('wallets_pkey'));
SQL
```

```text
wallets: 22 MB, free: 88.6%
its index: 5512 kB
```

Often that is fine: next week's updates will use the space. If it is not, the table has to be written anew. In chapter 2 you
used a plain `REPACK`; while it works, nobody else can read or write the table. For a table that is in use all day, Postgres 19
has **`REPACK (CONCURRENTLY)`**. It copies the live rows while everyone goes on working, collects what they change in the
meantime, and needs the strongest lock only for the moment when the new file takes the place of the old one. Before Postgres 19
you needed an extension for this, such as `pg_repack`.

Try it with recharges running. `pgbench` (chapter 5) sends recharges for 3 seconds without a pause, and the table is rewritten
in the middle of it:

```bash run
echo "UPDATE wallets SET balance_paise = balance_paise + 100 WHERE meter_id = 4242;" > /tmp/recharge.sql
( pgbench -n -T 3 -f /tmp/recharge.sql gridpay | grep -E "processed|failed" &
  sleep 1
  psql -c '\timing on' -c "REPACK (CONCURRENTLY) wallets"
  wait )
psql -At -c "SELECT pg_size_pretty(pg_relation_size('wallets')), pg_size_pretty(pg_relation_size('wallets_pkey'))"
```

```text
Timing is on.
REPACK
Time: 461.761 ms
number of transactions actually processed: 653
number of failed transactions: 0 (0.000%)
2560 kB|1112 kB
```

No recharge failed, and the table and its index are small again. Know its limits before you use it at work: the table needs a
primary key, there must be room on the disk for the second copy, it cannot run inside a transaction, and it is slower than
the plain one.

And look for old snapshots before you start it. A transaction whose snapshot is older than the swap finds the new table
**empty**, and gets no error. We tried it: in a `REPEATABLE READ` transaction that had begun before,
`SELECT count(*) FROM wallets` gave 0 afterwards, and 50,000 in a new one. For a nightly export, that is a file without
wallets. The plain `REPACK` does not do this.
:::

:::step{type=concept title="Wraparound: why vacuum is not optional"}
Transaction ids are 32-bit numbers: about 4.3 billion of them, used in a circle. To decide whether a row's `xmin` lies in the
past or in the future, Postgres compares it with the current id, and it can look about 2 billion ids back. A row older than
that would suddenly look as if it came from the future, and vanish from every query: **transaction id wraparound**.

VACUUM prevents it by **freezing** old rows. It marks them as "older than everything", and then their `xmin` no longer
matters. How far back the oldest id is that is not yet frozen, you can ask for every database:

```bash run
psql -c "SELECT datname, age(datfrozenxid) FROM pg_database ORDER BY 2 DESC"
```

```text
  datname  | age 
-----------+-----
 postgres  | 787
 template1 | 787
 template0 | 787
 gridpay   | 784
(4 rows)
```

Autovacuum starts a VACUUM that freezes the whole table when a table's age passes `autovacuum_freeze_max_age` (200 million by
default), even if autovacuum is switched off. If something holds that VACUUM back, an old snapshot like tonight's, the age
keeps growing. When 100 million ids are left, Postgres writes warnings. When 3 million are left, it refuses every
transaction that wants to write, until a VACUUM has run. So a forgotten transaction is not only bloat: on a busy server it is
a countdown.

That is why the query above belongs on every on-call dashboard.
:::

:::step{type=history title="Why it is called VACUUM"}
The original POSTGRES never overwrote data (chapter 1): old versions stayed for "time travel" queries, and a separate
"vacuum cleaner" process moved them to archival storage. Time travel went away; the name stayed.

:::timeline
- **2003** PostgreSQL 7.4 ships `pg_autovacuum`, an add-on that ran VACUUM automatically.
- **2005** PostgreSQL 8.1 builds autovacuum into the server.
- **2008** PostgreSQL 8.3 adds HOT updates (chapter 2), so many updates need no index cleanup.
- **2009** PostgreSQL 8.4 adds the visibility map: VACUUM skips pages with nothing to do.
- **2024** PostgreSQL 17 makes VACUUM's memory for dead rows far smaller, and faster.
- **2025** PostgreSQL 18 limits autovacuum's threshold to 100 million dead rows, so huge tables are cleaned earlier.
- **2026** PostgreSQL 19 adds `REPACK`, with `CONCURRENTLY`, and lets autovacuum clean the indexes of one table with several workers.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`VACUUM (VERBOSE)` says "N are dead but not yet removable". What do you look for?
:::
- [ ] A value of `maintenance_work_mem` that is too small for VACUUM to remember all the dead rows
- [x] The session, slot or prepared transaction that holds the oldest snapshot
- [ ] A missing index on the table, because VACUUM finds the dead rows through an index
:::explain
The removable cutoff in the output is the oldest transaction that somebody still needs. `pg_stat_activity`,
`pg_replication_slots` and `pg_prepared_xacts` show who that is.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A table with 100 million rows is updated all day. With the default rule, autovacuum waits until 20 million of them are dead.
What could you change for this one table?
:::
- [ ] Switch autovacuum off for it, and run a plain `REPACK` every night instead
- [ ] Nothing for this table alone: autovacuum's thresholds are settings of the whole server
- [x] Lower its own scale factor with `ALTER TABLE ... SET (autovacuum_vacuum_scale_factor = 0.01)`
:::explain
Then the worker comes at 1 million dead rows: more often, with less to do each time. Busy tables often get a scale factor of
their own, and sometimes a higher `autovacuum_vacuum_cost_limit`, so that the worker may go faster.
:::
:::

:::step{type=deep-dive title="Go deeper: tuning autovacuum"}
**Watch it work.** `pg_stat_progress_vacuum` shows a running vacuum's phase and pages; `log_autovacuum_min_duration`
logs each autovacuum run that took longer than a threshold, with output like VACUUM VERBOSE's.

**Cost limits.** Autovacuum deliberately throttles itself (`autovacuum_vacuum_cost_limit`, `..._cost_delay`) so it does
not starve queries. On fast disks the defaults can be too gentle for busy tables.

**Workers.** There are 3 workers by default (`autovacuum_max_workers`), and they share the cost limit. If many tables need
cleaning at once, you need more workers and a higher limit: with more workers alone, each of them only goes slower.

**Insert-only tables** (like readings) are vacuumed too, since PostgreSQL 13, to set the visibility map and freeze rows
early (`autovacuum_vacuum_insert_threshold`).

**Index bloat.** Indexes bloat as well: before `REPACK`, `wallets_pkey` took 5512 kB for 50,000 keys.
`REINDEX INDEX CONCURRENTLY` rebuilds a single index without blocking writes, and `pgstatindex('wallets_pkey')`, from the
same extension as `pgstattuple`, shows how full its pages are.
:::

:::step{type=recap}
You can now:

- explain dead row versions, what VACUUM does with them, and why the file does not shrink;
- measure bloat with `pg_stat_user_tables` and `pgstattuple`;
- read `VACUUM (VERBOSE)`: removed, dead but not yet removable, the removable cutoff, the visibility map;
- find what holds the horizon back with `backend_xmin`, and end it;
- give a bloated table's space back to the disk while it stays in use, with `REPACK (CONCURRENTLY)`;
- explain transaction id wraparound, freezing, and why `age(datfrozenxid)` belongs on every dashboard.

Next, chapter 15: too many connections, and a pooler.
:::
