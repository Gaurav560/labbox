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
This server has 425 settings (`SELECT count(*) FROM pg_settings;`, extensions included). Each one can be set in
several places, and when two places disagree, the more specific one wins. From weakest to strongest:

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
`pg_file_settings` shows what the configuration files contain, line by line:

```bash run
psql -c "SELECT regexp_replace(sourcefile, '.*/', '') AS file, sourceline AS line, name, setting, applied
         FROM pg_file_settings ORDER BY file, line"
```

```text
         file         | line |            name            |      setting       | applied 
----------------------+------+----------------------------+--------------------+---------
 postgresql.auto.conf |    3 | random_page_cost           | 1.1                | t
 postgresql.auto.conf |    4 | log_temp_files             | 0                  | t
 postgresql.conf      |   62 | listen_addresses           | *                  | t
 postgresql.conf      |   67 | max_connections            | 100                | t
 postgresql.conf      |  136 | shared_buffers             | 128MB              | t
 postgresql.conf      |  159 | dynamic_shared_memory_type | posix              | t
 postgresql.conf      |  284 | max_wal_size               | 1GB                | t
 postgresql.conf      |  285 | min_wal_size               | 80MB               | t
 postgresql.conf      |  685 | log_timezone               | Etc/UTC            | t
 postgresql.conf      |  727 | autovacuum_worker_slots    | 16                 | t
 postgresql.conf      |  827 | datestyle                  | iso, mdy           | t
 postgresql.conf      |  829 | timezone                   | Etc/UTC            | t
 postgresql.conf      |  843 | lc_messages                | en_US.utf8         | t
 postgresql.conf      |  845 | lc_monetary                | en_US.utf8         | t
 postgresql.conf      |  846 | lc_numeric                 | en_US.utf8         | t
 postgresql.conf      |  847 | lc_time                    | en_US.utf8         | t
 postgresql.conf      |  853 | default_text_search_config | pg_catalog.english | t
(17 rows)
```

(`regexp_replace` only cuts the long folder name off the front of the file's name.) And what does the server actually use?

```bash run
psql -c "SELECT name, setting, unit, source FROM pg_settings WHERE name IN ('max_wal_size', 'random_page_cost')"
```

```text
       name       | setting | unit |       source       
------------------+---------+------+--------------------
 max_wal_size     | 512     | MB   | command line
 random_page_cost | 1.1     |      | configuration file
(2 rows)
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
shows what really happened (chapters 5 and 6 read plans in depth). Run it as the reports role:

```bash run
cd /workspace/04-configuration
PGUSER=reports psql -f statement.sql
```

It prints about thirty lines, some of them wide. These are the ones to look for:

```text
 Sort (actual time=139.507..159.335 rows=141453.00 loops=1)
   Sort Key: m.serial, r.created_at
   Sort Method: external merge  Disk: 7496kB
   Buffers: shared hit=8947, temp read=1595 written=1600
   ...
   ->  WindowAgg (actual time=72.471..114.385 rows=141453.00 loops=1)
         ...
         ->  Sort (actual time=72.461..81.701 rows=141453.00 loops=1)
               Sort Key: r.meter_id, r.created_at
               Sort Method: external merge  Disk: 5264kB
 ...
 Execution Time: 163.780 ms
```

Two sorts, both on disk: one to compute each meter's running total, one to put the statement in serial-number order.
`temp read` and `temp written` count the 8 kB blocks of temporary files.
:::

:::step{type=predict title="Guess first"}
:::question
The bigger sort wrote 7,496 kB to disk. Is `work_mem = 8MB` enough for it to stay in memory?
:::
- [x] No: in memory the same rows need more room than in the file
- [ ] Yes: 8 MB is more than 7,496 kB, which is about 7.3 MB
- [ ] Yes, but only after a restart, because it changes the server's memory
:::explain
In memory, a sort keeps every row as a separate object with pointers to it; the temporary file is packed tightly. We
tried several values, three runs each. At 8 MB both sorts still spilled. At 16 MB both stayed in memory, and needed
13,310 kB and 12,092 kB, about twice their size on disk:

```text
== work_mem 4MB
   Sort Method: external merge  Disk: 7496kB   Sort Method: external merge  Disk: 5264kB  Execution Time: 154.831 ms
== work_mem 16MB
   Sort Method: quicksort  Memory: 13310kB     Sort Method: quicksort  Memory: 12092kB  Execution Time: 128.137 ms
== work_mem 32MB
   Sort Method: quicksort  Memory: 14985kB     Sort Method: quicksort  Memory: 12775kB  Execution Time: 127.000 ms
```

18% less time here, and not more, because this machine's temporary files stayed in the operating system's cache. On a busy server with
real disk writes the gap is larger, and the disk alert goes away.
:::
:::

:::step{type=try title="Try a setting on one connection"}
Before you change a setting for a role, try it where it can hurt nobody: on one connection. `PGOPTIONS` hands settings to
the connection that psql is about to open, as if you had typed `SET` first. The rest of the server does not notice.

```bash run
cd /workspace/04-configuration
PGOPTIONS="-c work_mem=8MB" PGUSER=reports psql -f statement.sql | grep -E "Sort Method|Execution"
```

```text
   Sort Method: external merge  Disk: 7480kB
               Sort Method: external merge  Disk: 5264kB
 Execution Time: 165.387 ms
```

Both sorts still go to disk. Change the number and run it again, until both lines say `quicksort`. Then you know how much
this statement needs today.
:::

:::step{type=task task=work_mem_fix title="Your turn: memory for the reports, only" file="04-configuration/memory.sql" line="3-5"}
From now on, every new session of `reports` must have enough `work_mem` for the monthly statement to sort in memory. Every
other session keeps its 4 MB.

You have what you need: the value from your own tries (leave some room, because next month the table is bigger, but
take no more than 256 MB, a quarter of this server's memory), and from chapter 3 the way to give one role its own setting. Write the statement in `memory.sql`, below the TODO, and run it with
`psql -f memory.sql` in `/workspace/04-configuration`. Then run the statement again as reports, in a new session and
without `PGOPTIONS`:

```bash
cd /workspace/04-configuration
PGUSER=reports psql -f statement.sql | grep -E "Sort Method|Execution"
```

With 32 MB we got:

```text
   Sort Method: quicksort  Memory: 14985kB
               Sort Method: quicksort  Memory: 12775kB
 Execution Time: 132.128 ms
```

The usual slips, each with its own message from Check:

- **`SET work_mem = ...` in `memory.sql`.** `SET` lasts as long as its session, and that is the psql that runs the file. When
  the file ends, the setting is gone, and the next session of `reports` starts with 4 MB again.
- **`ALTER SYSTEM`.** On this server it changes nothing at all: the command line's `-c work_mem=4MB` wins over
  `postgresql.auto.conf`. And on a server where it did work, every connection would get the bigger value for every sort.
- **A value that is still too small**: the sorts still spill, or they fit with nothing to spare. With 12 MB the bigger one took
  12,193 of the 12,288 kB. Tonight that fits. We tried it with the rows of a whole month of 31 days as well: then 12 MB and 13 MB went to
  disk, and 14 MB was enough.

Press **Check**. It runs the statement as reports and reads the plan.
:::

:::step{type=try title="Sort the settings by where they came from"}
On a server you do not know, the first question is: what is not at its default? The column `source` answers it. First,
how many settings come from each place?

```bash run
psql -c "SELECT source, count(*) FROM pg_settings GROUP BY source ORDER BY count(*) DESC"
```

```text
       source       | count 
--------------------+-------
 default            |   387
 configuration file |    15
 command line       |    13
 override           |     8
 client             |     2
(5 rows)
```

Three of the sources a view like this can show say nothing about what people changed on the server:

- `client`: what your own connection asked for when it opened. psql always sends its name and its text encoding.
- `session`: what you changed with `SET` in this session (none here).
- `override`: values Postgres works out or fixes by itself, such as the path of its data folder.
:::

:::step{type=task task=setting_source title="Your turn: what has been changed here?" file="04-configuration/settings.sql" line="3-5"}
Write `settings.sql`: every setting that **somebody changed on this server**, in its files, on its command line, for the
database or for the role you connect as. Leave out the defaults, what your own connection set, and what Postgres
overrides itself. Four columns: `name`, `setting`, `unit`, `source`. Order the rows by source, then by name.

Run it with `psql -f settings.sql` in `/workspace/04-configuration`. It should print 28 rows, starting and ending like this:

```text
               name               |      setting       | unit |       source       
----------------------------------+--------------------+------+--------------------
 jit                              | off                |      | command line
 log_directory                    | log                |      | command line
 log_filename                     | postgresql.log     |      | command line
 ...
 work_mem                         | 4096               | kB   | command line
 autovacuum_worker_slots          | 16                 |      | configuration file
 ...
 random_page_cost                 | 1.1                |      | configuration file
 TimeZone                         | Etc/UTC            |      | configuration file
(28 rows)
```

`setting` is in the unit shown: `work_mem` 4096 **kB**, `shared_buffers` 16384 pages of **8kB**, which is 128 MB.

The usual slips: **leaving out only the defaults**, which brings in your own connection's settings (`application_name`,
`client_encoding` and more), and **listing the two sources that you see tonight**. The next server may have a setting for a database
or for a role, and your list must show it: Check runs your query once more with one of each. Name the sources that do not count.

Press **Check**.
:::

:::step{type=try title="What your list does not show"}
`settings.sql` answers for **one** connection, yours. Look for your own change from the first task: it is not there. You made it for
the role `reports`, and you are connected as `postgres`. psql's `\drds` lists what was set for roles and for databases, all of them
(it reads `pg_db_role_setting`, the catalog from chapter 3):

```bash run
psql -c '\drds'
```

```text
          List of settings
  Role   | Database |   Settings    
---------+----------+---------------
 reports |          | work_mem=32MB
(1 row)
```

An empty `Database` means: in every database. On a real server this is the list that people forget, and then nobody understands why
one role behaves differently from all the others.

The second thing your list does not say is **which file** a `configuration file` setting came from. `postgresql.conf` has had its
lines since the server was made, and `ALTER SYSTEM` writes into `postgresql.auto.conf`. The column `sourcefile` tells them apart. So
what did last month's teammate change?

```bash run
psql -c "SELECT name, setting, sourcefile, sourceline FROM pg_settings WHERE sourcefile LIKE '%auto.conf'"
```

```text
       name       | setting |                     sourcefile                     | sourceline 
------------------+---------+----------------------------------------------------+------------
 log_temp_files   | 0       | /var/lib/postgresql/19/docker/postgresql.auto.conf |          4
 random_page_cost | 1.1     | /var/lib/postgresql/19/docker/postgresql.auto.conf |          3
(2 rows)
```

Two lines, and nobody has to remember them any more. So "what has been changed here?" has three parts on a server you do not know:
`pg_settings` without the defaults, `sourcefile` for the files, and `\drds` for the roles and databases.
:::

:::step{type=try title="A server of your own: reload or restart?"}
Gridpay's server was running before you came. Where does a server come from? The programs are on your machine too, so make one, in
`/tmp`. **`initdb`** creates its data folder: the system tables, the first databases, `postgresql.conf`, and `pg_hba.conf`, which
says who may connect (chapter 19). The manual calls such a folder, with the server that runs on it, a **cluster**, although it is one
server on one machine:

```bash run
initdb -D /tmp/mine -U postgres -A trust --locale=en_US.utf8
```

```text
The files belonging to this database system will be owned by user "learner".
This user must also own the server process.

The database cluster will be initialized with locale "en_US.utf8".
The default database encoding has accordingly been set to "UTF8".
The default text search configuration will be set to "english".

Data page checksums are enabled.

creating directory /tmp/mine ... ok
creating subdirectories ... ok
selecting dynamic shared memory implementation ... posix
selecting default "max_connections" ... 100
selecting default "shared_buffers" ... 128MB
selecting default time zone ... Etc/UTC
creating configuration files ... ok
running bootstrap script ... ok
performing post-bootstrap initialization ... ok
syncing data to disk ... ok

Success. You can now start the database server using:

    pg_ctl -D /tmp/mine -l logfile start
```

(`-U` names the superuser. `-A trust` lets anybody in without a password: all right for ten minutes in `/tmp`, never for a real
server.) Two of these lines are decisions:

- **Data page checksums**: every page carries a checksum, so that Postgres notices when a disk gives back wrong bytes. On by default
  since version 18.
- The **locale** says how text is sorted, and which letters are capitals. It is chosen when a server or a database is made, and
  changing it later means loading the data again.

Start the server, on port 5440, and see what the locale does. The second column sorts the same names with the locale `C`, which knows
no language and compares bytes:

```bash run
pg_ctl -D /tmp/mine -o "-p 5440 -c unix_socket_directories=/tmp" -l /tmp/mine.log -w start
psql -h 127.0.0.1 -p 5440 -d postgres -c "SELECT string_agg(n, ' ' ORDER BY n) AS en_us, string_agg(n, ' ' ORDER BY n COLLATE \"C\") AS c FROM (VALUES ('Zaveri'), ('amar'), ('Émile'), ('Bose')) AS names (n)"
```

```text
waiting for server to start.... done
server started
         en_us          |           c            
------------------------+------------------------
 amar Bose Émile Zaveri | Bose Zaveri amar Émile
(1 row)
```

On your own server you disturb nobody, so try the two kinds of change that need more than a `SET`. `max_wal_size` has the context
`sighup`, `max_connections` the context `postmaster`. Change both, **reload**, look, then **restart** and look again:

```bash run
( export PGHOST=127.0.0.1 PGPORT=5440 PGDATABASE=postgres
  LOOK="SELECT name, setting, unit, context, pending_restart FROM pg_settings WHERE name IN ('max_wal_size', 'max_connections')"
  psql -q -o /dev/null -c "ALTER SYSTEM SET max_wal_size = '2GB'" -c "ALTER SYSTEM SET max_connections = 120" -c "SELECT pg_reload_conf()"
  sleep 1
  echo "== after the reload"; psql -c "$LOOK"
  pg_ctl -D /tmp/mine -l /tmp/mine.log -w restart
  echo "== after the restart"; psql -c "$LOOK" )
```

```text
== after the reload
      name       | setting | unit |  context   | pending_restart 
-----------------+---------+------+------------+-----------------
 max_connections | 100     |      | postmaster | t
 max_wal_size    | 2048    | MB   | sighup     | f
(2 rows)

waiting for server to shut down.... done
server stopped
waiting for server to start.... done
server started
== after the restart
      name       | setting | unit |  context   | pending_restart 
-----------------+---------+------+------------+-----------------
 max_connections | 120     |      | postmaster | f
 max_wal_size    | 2048    | MB   | sighup     | f
(2 rows)
```

(The round brackets keep the three `export` settings inside the block, so your own psql still goes to gridpay.) After the reload the
server works with the new `max_wal_size`. `max_connections` is still 100, and `pending_restart` says `t`: the file has another value,
and it waits for a restart. A reload disturbs nobody. A restart ends every session, so you plan it. Put your server away:

```bash run
pg_ctl -D /tmp/mine -m fast stop
rm -r /tmp/mine
```

```text
waiting for server to shut down.... done
server stopped
```

**On your own computer** the programs come first. On Ubuntu, the distribution's own package is one fixed version, often an older one, so
use the package source of the PostgreSQL project:

```bash
sudo apt install -y postgresql-common
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh
sudo apt update
sudo apt install postgresql-19
```

The package runs `initdb` for you and starts the server. On a Mac, Postgres.app does the same. And wherever you have Docker, one line
is enough: `docker run --name pg -e POSTGRES_PASSWORD=choose-one -p 5432:5432 -d postgres:19`.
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
- [ ] The new size applies to every session that connects from now on
- [x] Nothing yet: this setting waits for a restart of the server
- [ ] The new size applies at once, and the pages in memory are thrown away
:::explain
Its `context` is `postmaster`: shared memory is created when the server starts, and cannot be resized while it runs.
`pg_settings` then shows `pending_restart` as true. Plan such changes for a maintenance window.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is `ALTER ROLE reports SET work_mem = '32MB'` safer than raising it for the whole server?
:::
- [x] Only the few report sessions can use the extra memory; a hundred others keep 4 MB per sort
- [ ] The role's sessions share one block of 32 MB, so they can never use more than that together
- [ ] A role's setting takes effect only when the server has memory left over
:::explain
`work_mem` multiplies by operations and by connections. Raise it where it is needed: a role, a database, or even one
transaction (`SET LOCAL work_mem = '64MB'` before a single big query).
:::
:::

:::step{type=deep-dive title="Go deeper: settings worth knowing"}
**Planner costs.** `random_page_cost` (default 4) tells the planner how much more a random page read costs than a
sequential one. On SSDs, 1.1 to 1.5 is common, which makes index scans more attractive (chapter 6).
`effective_io_concurrency` tells Postgres how many reads the storage can do at once, so that it can ask for several blocks
ahead.

**Logging.** `log_min_duration_statement = '250ms'` logs every slower statement, once it has finished. `log_temp_files`
logs temporary files (`0` means every one of them), `log_lock_waits` every lock wait longer than `deadlock_timeout`
(chapter 12; on by default since Postgres 19), and `log_checkpoints` each checkpoint.

**hash_mem_multiplier.** Hash joins and hash aggregates may use `work_mem` times this (2 by default) before spilling.

**Tuning tools.** Calculators such as PGTune suggest a starting configuration from the machine's memory, CPUs and disk
type. Treat them as a start; measure, as you did tonight.

**Tablespaces.** Tables live below the data folder, unless you give the server a second place, usually on another disk. Here is one on
a server of your own again:

```bash run
initdb -D /tmp/mine -U postgres -A trust > /dev/null; mkdir /tmp/cold
pg_ctl -D /tmp/mine -o "-p 5440 -c unix_socket_directories=/tmp" -l /tmp/mine.log -w start > /dev/null
psql -h 127.0.0.1 -p 5440 -d postgres -c "CREATE TABLESPACE cold LOCATION '/tmp/cold'" \
  -c "CREATE TABLE old_recharges TABLESPACE cold AS SELECT n AS id FROM generate_series(1, 100000) AS n" \
  -c "SELECT pg_relation_filepath('old_recharges')"
du -sh /tmp/cold
pg_ctl -D /tmp/mine -m fast stop > /dev/null; rm -r /tmp/mine /tmp/cold
```

```text
CREATE TABLESPACE
SELECT 100000
          pg_relation_filepath           
-----------------------------------------
 pg_tblspc/16384/PG_19_202610061/5/16385
(1 row)

3.6M	/tmp/cold
```

The usual reason today is money: last year's partitions (chapter 9) on a slower, cheaper disk. From then on that folder belongs to the
server, and a backup without it is worth nothing.

**The operating system.** On a Linux machine that runs only Postgres, two settings of the kernel are worth knowing.
`vm.overcommit_memory = 2`: Linux normally promises more memory than it has, and when it runs out it kills a process, sometimes the
postmaster, and with it the whole server. In the strict mode, asking for too much ends in an error for one session. **Huge pages**: a
big `shared_buffers` in pieces of 2 MB instead of 4 kB costs the system less work. Postgres uses them by itself (`huge_pages = try`) if
the kernel has set some aside, and `postgres -D <data folder> -C shared_memory_size_in_huge_pages`, run while the server is
stopped, says how many it needs. Both are set with `sysctl` on the database's own machine.

**`SHOW ALL`** lists every setting with its value; `RESET name` and `RESET ALL` undo your session's own `SET`s.
:::

:::step{type=recap}
You can now:

- explain the layers of configuration (files, command line, database, role, session, transaction) and which one wins;
- read `pg_settings` (source, unit, context) and `pg_file_settings`, and know what needs a reload or a restart;
- explain shared_buffers, work_mem, maintenance_work_mem and effective_cache_size, and why work_mem multiplies;
- spot a sort that spills to disk in a plan, measure the memory it needs, and give it to one role only;
- list everything changed on an unknown server: the settings, the files they stand in, and what was set for roles and databases;
- make a server with `initdb`, start it, and tell a change that needs a reload from one that waits for a restart.

Next, chapter 5: Part 2 begins, and the recharge page is slow.
:::
