:::step{type=story title="Temporary files at midnight"}
Thursday, 00:20. A disk alert from the database server: "high write activity, gridpay". No recharges are slow, but
something writes and deletes files over and over. The server log shows it:

```text
LOG:  temporary file: path "base/pgsql_tmp/pgsql_tmp122.0", size 5390336
LOG:  temporary file: path "base/pgsql_tmp/pgsql_tmp123.1", size 7675904
LOG:  temporary file: path "base/pgsql_tmp/pgsql_tmp123.0", size 5390336
```

The `reports` role runs the monthly statement for each circle office at night, and every run writes about 13 MB of
temporary files. Last month a teammate "tuned" the server with a couple of `ALTER SYSTEM` commands; nobody remembers
exactly what changed.

Nandini's rule for configuration on call: "Know what is set, and where, before you change anything. Then change the
smallest thing that fixes the problem."

:::mission
Make the monthly statement sort in memory for the reports role only; then list everything that has been changed on
this server, and where each change was made.
:::
:::

:::step{type=concept title="Where a setting comes from"}
This server has 425 settings (`SELECT count(*) FROM pg_settings;`, extensions included). Each one can be set in several places, and
when two places disagree, the more specific one wins. From weakest to strongest:

| Place | How it is set | Applies to |
|---|---|---|
| built-in default | (compiled in) | everything |
| `postgresql.conf` | editing the file in the data folder | the server |
| `postgresql.auto.conf` | `ALTER SYSTEM SET name = value` (never edit it by hand) | the server |
| the command line | `postgres -c name=value` when the server starts | the server |
| a database | `ALTER DATABASE gridpay SET name = value` | new sessions on that database |
| a role | `ALTER ROLE reports SET name = value` | new sessions of that role |
| a role in a database | `ALTER ROLE reports IN DATABASE gridpay SET ...` | both at once |
| the session | `SET name = value` | this connection, until it ends |
| the transaction | `SET LOCAL name = value` | until COMMIT or ROLLBACK |

The view **`pg_settings`** shows each setting's current value with its `source` (which of these places it came
from), its `unit`, and its `context`: when a change can take effect.

| context | Takes effect |
|---|---|
| `postmaster` | only after a restart (`shared_buffers`, `max_connections`) |
| `sighup` | after a reload: `SELECT pg_reload_conf();` (`max_wal_size`, `log_directory`) |
| `superuser` | at once, but only a superuser may change it in a session (`log_lock_waits`) |
| `user` | at once, and anyone may change it for their own session (`work_mem`) |

Gridpay's server in this lab is started by Docker with many `-c` options on its command line, which is why so many
settings say `command line`.
:::

:::step{type=try title="The file says one thing, the server another"}
`pg_file_settings` shows what the configuration files contain, line by line. On the lab:

```text
gridpay=# SELECT sourcefile, sourceline, name, setting, applied FROM pg_file_settings ORDER BY sourcefile, sourceline;
                     sourcefile                     | sourceline |            name            |      setting       | applied
----------------------------------------------------+------------+----------------------------+--------------------+---------
 /var/lib/postgresql/19/docker/postgresql.auto.conf |          3 | random_page_cost           | 1.1                | t
 /var/lib/postgresql/19/docker/postgresql.auto.conf |          4 | log_temp_files             | 0                  | t
 /var/lib/postgresql/19/docker/postgresql.conf      |         62 | listen_addresses           | *                  | t
 /var/lib/postgresql/19/docker/postgresql.conf      |         67 | max_connections            | 100                | t
 /var/lib/postgresql/19/docker/postgresql.conf      |        136 | shared_buffers             | 128MB              | t
 ...
 /var/lib/postgresql/19/docker/postgresql.conf      |        284 | max_wal_size               | 1GB                | t
```

and what the server actually uses:

```text
gridpay=# SELECT name, setting, unit, source FROM pg_settings WHERE name IN ('max_wal_size', 'random_page_cost');
       name       | setting | unit |       source
------------------+---------+------+--------------------
 max_wal_size     | 512     | MB   | command line
 random_page_cost | 1.1     |      | configuration file
```

The file says `max_wal_size = 1GB`; the server runs with 512 MB, because the command line is stronger than both files.
Last month's teammate left two lines in `postgresql.auto.conf`: `random_page_cost = 1.1` (a planner setting for fast
disks, chapter 6) and `log_temp_files = 0` (log every temporary file, which is how tonight's alert could be read).
:::

:::step{type=concept title="Memory: shared_buffers, work_mem and friends"}
The memory settings that matter most:

| Setting | Here | What it is |
|---|---|---|
| `shared_buffers` | 128 MB | the page cache all backends share (chapter 1). A common start is a quarter of the machine's memory. |
| `work_mem` | 4 MB | memory **per sort or hash operation, per backend**, before it spills to temporary files |
| `maintenance_work_mem` | 64 MB | memory for VACUUM, CREATE INDEX and similar maintenance |
| `effective_cache_size` | 4 GB (the default) | not memory at all: a hint to the planner about how much the operating system probably caches |
| `max_connections` | 100 | each connection is a process with its own memory (chapter 1) |

`work_mem` is the dangerous one, because it multiplies. One query can run several sorts and hash joins at once, each
allowed `work_mem`, and every connection can do the same. With 100 connections and two sorts each, `work_mem = 32MB`
for everyone could ask for 6.4 GB, on a server that has 1 GB. So the rule is: keep the default small, and give more
only to the sessions that need it.

When a sort does not fit in `work_mem`, Postgres sorts in pieces on disk and merges them: an **external merge**. The
plan says so. `statement.sql` runs the monthly statement with `EXPLAIN (ANALYZE, BUFFERS)`, which runs the query and
shows what really happened (chapter 5 reads plans in depth). As the reports role:

```text
$ PGUSER=reports psql -f statement.sql
 Sort (actual time=143.398..162.559 rows=141453.00 loops=1)
   Sort Key: m.serial, r.created_at
   Sort Method: external merge  Disk: 7496kB
   Buffers: shared hit=17468 dirtied=1 written=1, temp read=1595 written=1600
   ->  WindowAgg (actual time=79.701..119.409 rows=141453.00 loops=1)
         ...
         ->  Sort (actual time=79.692..88.161 rows=141453.00 loops=1)
               Sort Key: r.meter_id, r.created_at
               Sort Method: external merge  Disk: 5264kB
 ...
 Execution Time: 167.028 ms
```

Two sorts, both on disk: one to compute each meter's running total, one to put the statement in serial-number order.
`temp read` and `temp written` count the 8 kB blocks of temporary files.
:::

:::step{type=predict title="Guess first"}
:::question
The bigger sort wrote 7,496 kB to disk. Is `work_mem = 8MB` enough for it to stay in memory?
:::
- [ ] Yes: 8 MB is more than 7.5 MB
- [x] No: in memory a sort keeps every row as a separate object with pointers, which takes more room than the compact temporary file
- [ ] Only with a restart
:::explain
We tried several values, three runs each. At 8 MB both sorts still spilled. At 16 MB both stayed in memory, and needed
13,310 kB and 12,092 kB, almost twice their size on disk:

```text
== work_mem 4MB
   Sort Method: external merge  Disk: 7496kB   Sort Method: external merge  Disk: 5264kB  Execution Time: 154.831 ms
== work_mem 16MB
   Sort Method: quicksort  Memory: 13310kB     Sort Method: quicksort  Memory: 12092kB  Execution Time: 128.137 ms
== work_mem 32MB
   Sort Method: quicksort  Memory: 14985kB     Sort Method: quicksort  Memory: 12775kB  Execution Time: 127.000 ms
```

18% faster here, because this machine's temporary files stayed in the operating system's cache. On a busy server with
real disk writes the gap is larger, and the disk alert goes away.
:::
:::

:::step{type=task task=work_mem_fix title="Your turn: memory for the reports, only" file="04-configuration/memory.sql" line="3-5"}
Give the reports role enough `work_mem` for the statement to sort in memory, and nobody else.

Step by step:

1. Try values in your own session first, which changes nothing for anyone else:
   `SET work_mem = '16MB';` then paste the query from `statement.sql`. Look at both `Sort Method` lines.
2. In `memory.sql`, below the TODO: `ALTER ROLE reports SET work_mem = '32MB';` (the plan needed 15 MB; 32 MB leaves
   room for next month, when the table is bigger).
3. Run `psql -f memory.sql`, then the statement again as reports, in a new session:

```text
$ PGUSER=reports psql -f statement.sql | grep -E "Sort Method|Execution"
   Sort Method: quicksort  Memory: 14985kB
               Sort Method: quicksort  Memory: 12775kB
 Execution Time: 132.128 ms
```

The usual slips, each with its own message from Check:

- **`ALTER SYSTEM SET work_mem = '32MB'`.** On this server it changes nothing at all: the command line's
  `-c work_mem=4MB` wins over `postgresql.auto.conf`. And on a server where it did work, every connection would get
  32 MB per sort.
- **A value that is still too small**, such as 8 MB: the sorts still spill.

Press **Check**. It runs the statement as reports and reads the plan.
:::

:::step{type=task task=setting_source title="Your turn: what has been changed here?" file="04-configuration/settings.sql" line="3-5"}
On a server you do not know, the first question is: what is not at its default? Write `settings.sql`.

Step by step:

1. `SELECT name, setting, unit, source FROM pg_settings`
2. `WHERE source NOT IN ('default', 'client', 'session', 'override')`: leave out the defaults, and what your own
   connection set (psql itself sets `application_name` and `client_encoding`, with source `client`).
3. `ORDER BY source, name;` and run it. 28 rows on the lab, starting:

```text
               name               |      setting       | unit |       source
----------------------------------+--------------------+------+--------------------
 jit                              | off                |      | command line
 log_directory                    | log                |      | command line
 ...
 work_mem                         | 4096               | kB   | command line
 autovacuum_worker_slots          | 16                 |      | configuration file
 ...
 random_page_cost                 | 1.1                |      | configuration file
 TimeZone                         | Etc/UTC            |      | configuration file
```

`setting` is in the unit shown: `work_mem` 4096 **kB**, `shared_buffers` 16384 **8kB** pages, which is 128 MB. To see
which file a `configuration file` setting came from, add the column `sourcefile`.

The usual slip: **`WHERE source <> 'default'`**, which brings in your own connection's settings (`application_name`,
`client_encoding` and more). Check names them.

Press **Check**.
:::

:::step{type=history title="From editing a file to ALTER SYSTEM"}
For most of Postgres's history, changing the server's configuration meant logging in to the machine, editing
`postgresql.conf` by hand, and reloading or restarting. A typo could stop the server from starting.

:::timeline
- **2014** PostgreSQL 9.4 adds `ALTER SYSTEM`, which writes `postgresql.auto.conf` from SQL.
- **2016** PostgreSQL 9.5 adds `pg_file_settings`, to see what the files contain and whether each line was applied, and `pending_restart` in pg_settings.
- **2026** PostgreSQL 19: still one rule, the more specific setting wins.
:::

Cloud databases (Amazon RDS, Google Cloud SQL, Azure) give you neither the file nor `ALTER SYSTEM`: you change
settings through their console (a **parameter group** on Amazon RDS, **flags** on Cloud SQL), and the layers below it (database, role, session) work
exactly as here.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You change `shared_buffers` with `ALTER SYSTEM` and run `SELECT pg_reload_conf();`. What happens?
:::
- [ ] The new size applies at once
- [x] Nothing yet: its context is postmaster, so it waits for a restart (`pending_restart` turns true in pg_settings)
- [ ] The server restarts by itself
:::explain
Shared memory is created when the server starts and cannot be resized while it runs. Plan such changes for a
maintenance window.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is `ALTER ROLE reports SET work_mem = '32MB'` safer than raising it for the whole server?
:::
- [ ] Roles get their own memory
- [x] Only the few report sessions can use the extra memory; the hundred application connections keep 4 MB per sort
- [ ] Role settings are ignored by the planner
:::explain
`work_mem` multiplies by operations and by connections. Raise it where it is needed: a role, a database, or even one
transaction (`SET LOCAL work_mem = '64MB'` before a single big query).
:::
:::

:::step{type=deep-dive title="Go deeper: settings worth knowing"}
**Planner costs.** `random_page_cost` (default 4) tells the planner how much more a random page read costs than a
sequential one. On SSDs, 1.1 to 1.5 is common, which makes index scans more attractive (chapter 6).
`effective_io_concurrency` tells it how many reads the storage can do at once.

**Logging.** `log_min_duration_statement = '250ms'` logs every slower query; `log_temp_files = 0` every temporary file;
`log_lock_waits = on` every lock wait longer than `deadlock_timeout` (chapter 12); `log_checkpoints` each checkpoint.

**hash_mem_multiplier.** Hash joins and hash aggregates may use `work_mem` times this (2 by default) before spilling.

**Tuning tools.** Calculators such as PGTune suggest a starting configuration from the machine's memory, CPUs and disk
type. Treat them as a start; measure, as you did tonight.

**`SHOW ALL`** lists every setting with its value; `RESET name` and `RESET ALL` undo your session's own `SET`s.
:::

:::step{type=recap}
You can now:

- explain the layers of configuration (files, command line, database, role, session, transaction) and which one wins;
- read `pg_settings` (source, unit, context) and `pg_file_settings`, and know what needs a reload or a restart;
- explain shared_buffers, work_mem, maintenance_work_mem and effective_cache_size, and why work_mem multiplies;
- spot a sort that spills to disk in a plan, measure the memory it needs, and give it to one role only;
- list everything changed on an unknown server.

Next, chapter 5: Part 2 begins, and the recharge page is slow.
:::
