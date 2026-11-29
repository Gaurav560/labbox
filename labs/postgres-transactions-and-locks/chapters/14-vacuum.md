:::step{type=story title="A table that only grows"}
Saturday morning, the weekly capacity check. `wallets` has 50,000 rows, the same as last week. Last week it was 2.5 MB.
This week it is **22 MB**, and the History tab, which reads a wallet for every page, is a little slower each day.
Autovacuum is on. It ran. It did nothing useful.

Nandini looks at one column in `pg_stat_activity` and finds the cause in a minute: a nightly export that began on
Friday at 01:00, read one table inside a transaction, and never finished. "Every update since then has left its old
row behind, and the cleaner is not allowed to touch any of them. Tonight: vacuum, and the thing that stops it."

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

VACUUM reads the table, removes dead versions (and their index entries), and records the freed space in the free space
map, so new versions can go there. It does **not** give the space back to the disk: the file keeps its size, with holes
inside. (`VACUUM FULL`, chapter 2, rewrites the table and shrinks it, under the strongest lock.)

**Autovacuum** runs VACUUM by itself: a launcher process wakes every minute (`autovacuum_naptime`) and starts a worker
on any table where dead versions exceed 50 rows plus 20% of the table (`autovacuum_vacuum_threshold`,
`autovacuum_vacuum_scale_factor`). It also runs ANALYZE (chapter 6) on a similar rule.

Two places show dead versions: the statistics in **`pg_stat_user_tables`** (`n_live_tup`, `n_dead_tup`, estimates kept
as rows change), and the extension **`pgstattuple`**, which reads every page and counts exactly:

```text
gridpay=# SELECT table_len, tuple_count, dead_tuple_count, round(dead_tuple_percent::numeric, 1) AS dead_pct,
gridpay-#        free_space, round(free_percent::numeric, 1) AS free_pct FROM pgstattuple('wallets');
 table_len | tuple_count | dead_tuple_count | dead_pct | free_space | free_pct
-----------+-------------+------------------+----------+------------+----------
  23486464 |       50000 |           400000 |     81.8 |      17656 |      0.1
```

50,000 live rows, 400,000 dead ones (eight updates of every wallet this week), 81.8% of the file, and almost no free
space. That gap between live data and file size is called **bloat**.
:::

:::step{type=task task=find_bloat title="Your turn: a bloat report" file="14-vacuum/bloat.sql" line="3-5"}
Write `bloat.sql`: every table, the most dead versions first.

Step by step:

1. `SELECT relname AS table_name, n_live_tup AS live, n_dead_tup AS dead,`
2. `round(100.0 * n_dead_tup / nullif(n_live_tup + n_dead_tup, 0), 1) AS dead_pct,` (`nullif(x, 0)` turns a 0 into
   NULL, so an empty table gives NULL instead of a division by zero)
3. `pg_size_pretty(pg_relation_size(relid)) AS size, last_autovacuum`
4. `FROM pg_stat_user_tables ORDER BY n_dead_tup DESC;`
5. Run it:

```text
 table_name |  live  |  dead  | dead_pct |    size    | last_autovacuum
------------+--------+--------+----------+------------+-----------------
 wallets    |  50000 | 400000 |     88.9 | 22 MB      |
 circles    |      5 |      0 |      0.0 | 8192 bytes |
 meters     |  50000 |      0 |      0.0 | 3336 kB    |
 consumers  |  50000 |      0 |      0.0 | 3336 kB    |
 recharges  | 200000 |      0 |      0.0 | 13 MB      |
```

(`dead_pct` here is 88.9 against pgstattuple's 81.8: the statistics count rows, pgstattuple counts bytes.)

Press **Check**. Run it again after the next task: the numbers change, and Check compares them with the live
statistics.
:::

:::step{type=concept title="The horizon: why VACUUM removed nothing"}
Last night's VACUUM did run. `VACUUM (VERBOSE)` says what it found:

```text
INFO:  finished vacuuming "gridpay.public.wallets": index scans: 0
pages: 0 removed, 2867 remain, 2867 scanned (100.00% of total), 0 eagerly scanned
tuples: 0 removed, 450000 remain, 400000 are dead but not yet removable
removable cutoff: 476181, which was 8 XIDs old when operation ended
```

**400,000 are dead but not yet removable.** The **removable cutoff** is the oldest transaction id any running snapshot
still needs: VACUUM may remove a version only if it became dead before that point. Each session's
`pg_stat_activity.backend_xmin` is the oldest transaction its snapshot needs, so the cutoff is the oldest
`backend_xmin` on the server. `horizon.sql` lists them:

```text
 pid | application_name |        state        | backend_xmin | xmin_age |    open_for
-----+------------------+---------------------+--------------+----------+-----------------
 863 | nightly-export   | idle in transaction |       476181 |        8 | 00:00:01.529292
 873 | psql             | active              |       476189 |        0 | 00:00:00
```

476181: exactly the cutoff. The nightly export began `REPEATABLE READ`, so its snapshot was taken at its first query and
lasts until it ends. Every version made dead since then might, in theory, still be read by it. (In the lab it has been
open for seconds and only 8 transaction ids have passed; Friday's real one had been open for hours.)

:::diagram{name="pg-vacuum"}
An old snapshot keeps every version made dead after it began; once it ends, VACUUM removes them all and their space is reused.
:::

Anything that holds an old snapshot holds VACUUM back: an idle-in-transaction session (chapter 12), a very long
report, a replica with `hot_standby_feedback` (chapter 18), an abandoned replication slot, a forgotten prepared
transaction.
:::

:::step{type=predict title="Guess first"}
:::question
You end the export and run `VACUUM wallets`. 400,000 dead versions are removed. What is the size of `wallets` now?
:::
- [ ] 2.5 MB, as before the week
- [x] Still 22 MB: VACUUM frees the space inside the file for reuse, but does not shrink the file
- [ ] 0 bytes
:::explain
Captured after the fix: `tuples: 400000 removed`, size still `22 MB`, pgstattuple's `free_pct 88.6`. Then one more
update of all 50,000 wallets: still 22 MB, because the new versions went into the free space. The table stops growing;
getting the 20 MB back needs a rewrite (VACUUM FULL, or an online tool such as pg_repack) at a quiet hour.
:::
:::

:::step{type=task task=vacuum_blocker title="Your turn: free the cleaner" file="14-vacuum/horizon.sql" line="9-10"}
End the session that holds the oldest snapshot, then vacuum `wallets`.

Step by step:

1. `psql -f horizon.sql`: the `nightly-export` session, idle in transaction, has the oldest `backend_xmin`.
2. Below the TODO: `SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE application_name = 'nightly-export'
   AND state = 'idle in transaction';`
3. Then `VACUUM (VERBOSE) wallets;` and run the file. Captured:

```text
tuples: 400000 removed, 50000 remain, 0 are dead but not yet removable
removable cutoff: 476530, which was 0 XIDs old when operation ended
visibility map: 2867 pages set all-visible, 2547 pages set all-frozen (0 were all-visible)
index scan needed: 2548 pages from table (88.87% of total) had 400000 dead item identifiers removed
```

4. Run `bloat.sql` again: `wallets` has 0 dead.

The **visibility map** line matters for chapter 5's index-only scans: every page is now marked "all visible", so an
index-only scan can skip the table. And "all-frozen" is about the next step.

The usual slip: **running VACUUM without ending the export**: `0 removed`, and Check names the session.

Press **Check**.
:::

:::step{type=concept title="Wraparound: why vacuum is not optional"}
Transaction ids are 32-bit numbers: about 4.2 billion, used in a circle. To decide whether a row's `xmin` is in the past
or the future, Postgres compares it with the current id, looking up to about 2 billion ids back. A row older than that
would suddenly look like it came from the future, and vanish from every query: **transaction id wraparound**.

VACUUM prevents it by **freezing** old rows: marking them "older than everything", so their `xmin` no longer matters.
`age(datfrozenxid)` says how far back the oldest unfrozen id in a database is:

```text
 datname |  age
---------+--------
 gridpay | 475534
```

Autovacuum starts an aggressive, unskippable freezing vacuum when a table's age passes `autovacuum_freeze_max_age`
(200 million by default). If something blocks it (the same old snapshots as tonight) and the age keeps growing,
Postgres warns in the log, and close to the limit it refuses new transactions until a VACUUM has run. A forgotten
transaction is not only bloat: on a busy server it is a countdown.

Watch it: `SELECT datname, age(datfrozenxid) FROM pg_database;` is one of the few numbers every Postgres on-call
dashboard has.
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
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`VACUUM (VERBOSE)` says "N are dead but not yet removable". What do you look for?
:::
- [ ] A bigger maintenance_work_mem
- [x] The session (or slot, or prepared transaction) with the oldest `backend_xmin`: it holds the horizon back
- [ ] A missing index
:::explain
The removable cutoff in the output is that oldest xmin. Find who has it: `pg_stat_activity`, `pg_replication_slots`,
`pg_prepared_xacts`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A 500 GB table is updated all day. Autovacuum starts when 20% of it is dead. What could you change for that one table?
:::
- [ ] Turn autovacuum off and run VACUUM FULL every night
- [x] Lower its own threshold: `ALTER TABLE ... SET (autovacuum_vacuum_scale_factor = 0.01)`, so cleanup comes often and small
- [ ] Nothing: autovacuum settings are server-wide only
:::explain
20% of 500 GB is 100 GB of dead rows before any cleanup. Big, busy tables usually get their own, smaller scale factor,
and sometimes a higher `autovacuum_vacuum_cost_limit` so the worker can go faster.
:::
:::

:::step{type=deep-dive title="Go deeper: tuning autovacuum"}
**Watch it work.** `pg_stat_progress_vacuum` shows a running vacuum's phase and pages; `log_autovacuum_min_duration`
logs each autovacuum run that took longer than a threshold, with output like VACUUM VERBOSE's.

**Cost limits.** Autovacuum deliberately throttles itself (`autovacuum_vacuum_cost_limit`, `..._cost_delay`) so it does
not starve queries. On fast disks the defaults can be too gentle for busy tables.

**Workers.** `autovacuum_max_workers` (3 by default) workers share the cost limit. Many tables need cleaning at once?
More workers, and a higher limit, or they each go slower.

**Insert-only tables** (like readings) are vacuumed too, since PostgreSQL 13, to set the visibility map and freeze rows
early (`autovacuum_vacuum_insert_threshold`).

**Index bloat.** Indexes bloat as well (`wallets_pkey` was 689 pages, 5.4 MB, for 50,000 keys). `REINDEX INDEX
CONCURRENTLY` rebuilds one without blocking writes.
:::

:::step{type=recap}
You can now:

- explain dead row versions, what VACUUM does with them, and why the file does not shrink;
- measure bloat with `pg_stat_user_tables` and `pgstattuple`;
- read `VACUUM (VERBOSE)`: removed, dead but not yet removable, the removable cutoff, the visibility map;
- find what holds the horizon back with `backend_xmin`, and end it;
- explain transaction id wraparound, freezing, and why `age(datfrozenxid)` belongs on every dashboard.

Next, chapter 15: too many connections, and a pooler.
:::
