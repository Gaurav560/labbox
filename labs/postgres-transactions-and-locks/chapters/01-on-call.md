:::step{type=story title="23:40, and the pager goes off"}
You joined Sahyadri Power's platform team on Monday. Tonight is your first night on the on-call rota, the list of
engineers who answer when something breaks outside office hours. At 23:40 your phone buzzes:

```text
[gridpay-db] WARNING  long-running query: application "statement-export" has run one query for 41 minutes
```

**Gridpay** is the company's prepaid electricity platform. Fifty thousand homes and shops in five districts around
Pune have a prepaid smart meter: they recharge it like a phone, with UPI, a card or cash at a counter, and the meter
draws on the balance as they use power. Gridpay keeps every meter's wallet and every recharge in one Postgres
database. If that database stops, nobody can recharge, and around midnight, meters whose balance runs out start
switching off.

Nandini, the database lead, answers your message in the team chat within a minute: "Before you touch anything, look
at what the database is doing right now. Who is connected, what is running, for how long. Then decide."

This course is that job, one night at a time: twenty incidents on Gridpay's real database, and under each one, how
Postgres actually works.

:::mission
Find the session behind the alert and stop its query without breaking anything else; then report how big each of
Gridpay's tables is.
:::
:::

:::step{type=concept title="Gridpay's database"}
A smart meter like this one measures electricity and reports it over the network; a prepaid one also keeps the
supply on only while its balance lasts. India's Revamped Distribution Sector Scheme, launched in 2021, plans about 250
million of them, so databases like Gridpay's are becoming common.

:::photo{src="/lesson-images/postgres/smart-meter.webp" alt="A white smart electricity meter on a wall, with a small digital display showing a reading and a barcode label" credit="RobbieIanMorrison" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File%3ALogarex_smart_household_electricity_meter_build_year_2023.jpg"}
A household smart meter on the day it was installed (Berlin, 2023).
:::

Gridpay's database is called `gridpay`. Each chapter rebuilds it for that night's incident, with the same rows for
every learner. Tonight it holds:

| Table | One row is | Rows tonight |
|---|---|---|
| `circles` | a circle office, which runs the network in one district (Pune Urban, Pune Rural, Satara, Kolhapur, Sangli) | 5 |
| `consumers` | a home or shop that buys electricity | 50,000 |
| `meters` | a prepaid smart meter, one per consumer | 50,000 |
| `wallets` | the money on a meter, in paise (100 paise make one rupee) | 50,000 |
| `recharges` | one recharge: which meter, how much, by which channel, whether it worked, when | 200,000 |

Money is stored as whole paise in integer columns, never as a decimal number of rupees: whole numbers add up exactly,
and a recharge of ₹500 is simply `50000`.

Your terminal is already connected: the lab sets `PGHOST=db`, `PGUSER`, `PGPASSWORD` and `PGDATABASE=gridpay` for
you, so `psql` alone opens a session on Gridpay's database. `db` is the machine that runs Postgres 19; your terminal
runs on another one, the **workspace**, and talks to it over the network, exactly like the real recharge API does.
:::

:::step{type=try title="Look around with psql"}
**psql** is Postgres's own terminal client. Besides SQL, it understands short commands that start with a backslash:
`\conninfo` (where am I connected?), `\dt+` (list the tables, with sizes), `\d recharges` (describe one table),
`\x` (show wide rows one field per line), `\q` (quit). Captured on the lab:

```text
$ psql
gridpay=# \conninfo
      Connection Information
      Parameter       |   Value
----------------------+------------
 Database             | gridpay
 Client User          | postgres
 Host                 | db
 Host Address         | 172.22.0.2
 Server Port          | 5432
 ...
 Backend PID          | 123
 Superuser            | on
 Hot Standby          | off
```

and the tables:

```text
gridpay=# \dt+
                                       List of tables
 Schema |   Name    | Type  |  Owner   | Persistence | Access method |  Size   | Description
--------+-----------+-------+----------+-------------+---------------+---------+-------------
 public | circles   | table | postgres | permanent   | heap          | 16 kB   |
 public | consumers | table | postgres | permanent   | heap          | 3376 kB |
 public | meters    | table | postgres | permanent   | heap          | 3376 kB |
 public | recharges | table | postgres | permanent   | heap          | 13 MB   |
 public | wallets   | table | postgres | permanent   | heap          | 2584 kB |
(5 rows)
```

Two lines in `\conninfo` deserve a second look. **Port 5432** is where Postgres listens by default. **Backend PID
123** is the process id of *your own* server process: the next step explains why you have one. (Your numbers will
differ.)
:::

:::step{type=concept title="One connection, one process"}
Postgres serves each connection with its own operating-system **process**. When the recharge API connects, the first
Postgres process, the **postmaster**, checks who it is and starts a new process just for that connection, called a
**backend**. That backend runs every query the connection sends, until the connection closes.

:::diagram{name="pg-connection"}
The client connects to port 5432; the postmaster starts a backend process for it; the backend reads through shared buffers and answers; background processes work for everyone.
:::

The processes share one area of memory, **shared buffers** (the pages of tables and indexes that were read recently),
so a page one backend read is there for the others. A few more processes work in the background for everyone. The
system view **`pg_stat_activity`** lists every one of them, one row per process. On the lab:

```text
gridpay=# SELECT pid, backend_type FROM pg_stat_activity
gridpay-#  WHERE backend_type <> 'client backend' ORDER BY pid;
 pid |         backend_type
-----+------------------------------
  71 | io worker
  72 | io worker
  73 | checkpointer
  74 | background writer
  76 | walwriter
  77 | autovacuum launcher
  78 | logical replication launcher
(7 rows)
```

You will meet each of them in this course: the **checkpointer** and **walwriter** in chapter 3 (how Postgres never
loses a committed recharge), the **autovacuum launcher** in chapter 14 (cleaning up old row versions). The **io
workers** are new in Postgres 18: they read data from disk ahead of time, so backends wait less.

Why does this matter on call? Because every connection costs a whole process, with its own memory. That is why Postgres
has a limit, `max_connections` (100 here), and why chapter 15 is about running out of them.
:::

:::step{type=concept title="Reading pg_stat_activity"}
The rows for **client backends**, the connections of applications and people, are what you read first in an
incident. The columns that matter most:

| Column | Tells you |
|---|---|
| `pid` | the backend's process id: the handle for everything you do to this session |
| `application_name` | the name the client gave itself (`recharge-api`, `statement-export`, `psql`) |
| `state` | `active` (running a query now), `idle` (connected, waiting for work), `idle in transaction` (inside an unfinished transaction, chapter 12) |
| `query_start` | when the current query (or the last one, if idle) started |
| `wait_event_type`, `wait_event` | what an active query is waiting for, if anything: a lock, the disk, the client, a timer |
| `query` | the text of the current or last query |

`sessions.sql`, in this chapter's folder, lists the sessions on `gridpay` with how long each query has run. Captured
right after the chapter opened:

```text
$ cd 01-on-call
$ psql -f sessions.sql
 pid | application_name | state  |   running_for   |                       query
-----+------------------+--------+-----------------+----------------------------------------------------
 244 | statement-export | active | 00:00:00.165774 | SELECT m.serial, sum(r.amount_paise) AS paid FROM
 241 | recharge-api     | idle   |                 |
 243 | meter-feed       | idle   |                 |
 242 | meter-feed       | idle   |                 |
 240 | recharge-api     | idle   |                 |
 ...
(9 rows)
```

Read it like Nandini would:

- Six `recharge-api` connections and two `meter-feed` ones, all `idle`. That is normal: applications keep a **pool**
  of open connections ready, because opening one costs a new process each time.
- One `statement-export` connection is `active`. It builds the November statement for every meter. It started when
  this chapter opened (so it shows seconds, not the alert's 41 minutes), and it will run for hours. Its
  `wait_event` is `PgSleep`: in this lab the export's slowness is made with `pg_sleep`, so that it costs your machine
  nothing. A real runaway query would be burning a CPU, and slowing every recharge with it.
:::

:::step{type=concept title="Cancel or terminate"}
Postgres gives you two ways to stop another session's work, both functions you call with its `pid`:

| Function | What it does | The client sees |
|---|---|---|
| `pg_cancel_backend(pid)` | stops the **query** that is running; the session stays connected | `ERROR: canceling statement due to user request` |
| `pg_terminate_backend(pid)` | ends the whole **session**: its process exits, its open transaction is rolled back | `FATAL: terminating connection due to administrator command` |

Both captured on the lab, on two `SELECT pg_sleep(600)` sessions started for the test:

```text
--- cancel:
ERROR:  canceling statement due to user request
--- terminate:
FATAL:  terminating connection due to administrator command
server closed the connection unexpectedly
	This probably means the server terminated abnormally
	before or while processing the request.
connection to server was lost
```

Under the hood, cancel sends the backend the signal SIGINT and terminate sends SIGTERM (Linux on call, chapter 8).
Only a superuser, the session's own user, or a member of the role `pg_signal_backend` may do either.

The rule on call: **the gentlest tool that works**. Cancel first. Terminate when cancel is not enough, for example a
session that sits `idle in transaction` holding locks (chapter 12), because it has no running query to cancel.
:::

:::step{type=predict title="Guess first"}
:::question
The export job is written like many job runners: when its query is cancelled, it stops; when its connection is lost,
it assumes a network glitch, reconnects and starts again. What happens if you terminate its session?
:::
- [ ] The export stops for good
- [x] Three seconds later it reconnects and starts the same hours-long query again from the beginning
- [ ] Postgres refuses: you cannot terminate a running query
:::explain
We tried it: `pg_stat_activity` showed `statement-export` back, `active`, on a new connection (a new `pid` and a later
`backend_start`). Terminating looked like a network glitch to the job. Cancelling told it clearly to stop.
:::
:::

:::step{type=task task=find_sessions title="Your turn: stop the runaway export" file="01-on-call/sessions.sql" line="12-14"}
Stop the export's query, and only its query.

Step by step:

1. In the `01-on-call` folder, run `psql -f sessions.sql` and find the `statement-export` row that is `active`.
   Note its `pid`.
2. Open `psql` and cancel it: `SELECT pg_cancel_backend(244);` with your pid. It answers `t` (true): the signal was
   sent.
3. Run `psql -f sessions.sql` again. The export is still connected, now `idle`, and its last query is still shown:

```text
 pid | application_name | state |                  query
-----+------------------+-------+------------------------------------------
 120 | statement-export | idle  | SELECT m.serial, sum(r.amount_paise) AS
```

You can also write the cancel so it finds the pid itself, which is how runbooks (the team's written instructions for
incidents) usually put it:
`SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE application_name = 'statement-export' AND state = 'active';`

The usual slip: **reaching for `pg_terminate_backend`.** The job reconnects and starts again, and Check says so. If
that happens, cancel the new query: the export then stops.

Press **Check**.
:::

:::step{type=concept title="How big is Gridpay?"}
Nandini's next message: "While you are in there, how big are the tables? I need it for tomorrow's capacity review."

Every table and every index is stored in files on the database server, and Postgres can tell you their sizes:

| Function | Measures |
|---|---|
| `pg_relation_size(table)` | the table's own data |
| `pg_indexes_size(table)` | all the indexes on it |
| `pg_total_relation_size(table)` | everything: data, indexes and TOAST (chapter 2) |
| `pg_size_pretty(bytes)` | turns a number of bytes into text such as `13 MB` |
| `pg_database_size('gridpay')` | the whole database |

Where do the tables come from? Postgres describes itself in **system catalogs**, ordinary tables you can query. The
catalog **`pg_class`** has one row per table, index, view and sequence: `relname` is the name, `relkind` the kind
(`'r'` for an ordinary table, `'i'` for an index), and `oid` its internal id, which the size functions accept.
`relnamespace = 'public'::regnamespace` keeps the tables of the `public` schema, where Gridpay's live.

```text
gridpay=# SELECT pg_size_pretty(pg_relation_size('recharges')), pg_relation_size('recharges') AS bytes;
 pg_size_pretty |  bytes
----------------+----------
 13 MB          | 13959168
```

`\dt+` showed 13 MB for `recharges` too: it counts the table without its indexes. The primary key's index adds another
4408 kB, which only the total shows.
:::

:::step{type=task task=size_report title="Your turn: the size report" file="01-on-call/sizes.sql" line="3-6"}
Write the report in `sizes.sql`: one row per table, biggest first.

Step by step:

1. Below the TODO, `SELECT relname AS table_name,` and three sizes, each through `pg_size_pretty(...)`:
   `pg_relation_size(oid) AS table_size`, `pg_indexes_size(oid) AS indexes_size`,
   `pg_total_relation_size(oid) AS total_size`.
2. `FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace`
3. `ORDER BY pg_total_relation_size(oid) DESC;`
4. Run it with `psql -f sizes.sql`:

```text
 table_name | table_size | indexes_size | total_size
------------+------------+--------------+------------
 recharges  | 13 MB      | 4408 kB      | 18 MB
 meters     | 3336 kB    | 2664 kB      | 6040 kB
 consumers  | 3336 kB    | 1112 kB      | 4488 kB
 wallets    | 2552 kB    | 1112 kB      | 3696 kB
 circles    | 8192 bytes | 32 kB        | 48 kB
(5 rows)
```

(Your sizes may differ by a few kB from run to run.) `meters` has more index than `consumers` because it has two: the primary key and the unique `serial`. A table of five
rows still takes 8192 bytes, one **page**; chapter 2 explains why.

The usual slip: **`ORDER BY total_size DESC`**. That sorts the *text* `pg_size_pretty` made, letter by letter, and we
got:

```text
 table_name | table_size | indexes_size | total_size
------------+------------+--------------+------------
 meters     | 3336 kB    | 2664 kB      | 6040 kB
 circles    | 8192 bytes | 32 kB        | 48 kB
 consumers  | 3336 kB    | 1112 kB      | 4488 kB
 wallets    | 2552 kB    | 1112 kB      | 3688 kB
 recharges  | 13 MB      | 4408 kB      | 18 MB
```

`'6040 kB'` comes before `'18 MB'` because `6` comes after `1`. Order by the number.

Press **Check**. It runs your file read-only and compares it with the real sizes.
:::

:::step{type=history title="From Ingres to Postgres 19"}
Postgres began as a research project. In the 1970s, Michael Stonebraker and his colleagues at the University of
California, Berkeley built **Ingres**, one of the first relational databases. In 1986 Stonebraker started its
successor, **POSTGRES** ("post-Ingres"), to try new ideas: user-defined types, rules, and a storage system that never
overwrote data in place, the root of the row versions you will meet in chapter 11.

:::photo{src="/lesson-images/postgres/stonebraker.webp" alt="Michael Stonebraker, smiling, in a red shirt, after giving a talk" credit="Dcoetzee" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AMichael_Stonebraker_2.jpg"}
Michael Stonebraker after a talk at UC Berkeley. He received the Turing Award, computing's highest prize, in 2014.
:::

:::timeline
- **1970s** Ingres at UC Berkeley.
- **1986** The POSTGRES project begins, led by Michael Stonebraker.
- **1994** Andrew Yu and Jolly Chen add SQL: Postgres95.
- **1996** Renamed PostgreSQL; a worldwide group of volunteers takes it over.
- **1997** PostgreSQL 6.0, the first release under the new name.
- **2014** Stonebraker receives the Turing Award.
- **2026** PostgreSQL 19, the version in this lab; a new major version comes out every year.
:::

No company owns PostgreSQL. It is developed by the PostgreSQL Global Development Group, released under a short
permissive licence, and run today by banks, governments, startups and power companies alike. Most people simply call it
Postgres.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does every application keep a pool of idle connections instead of connecting for each query?
:::
- [ ] Postgres forbids closing connections
- [x] Each new connection costs a whole new server process; reusing open ones is much faster
- [ ] Idle connections make queries more correct
:::explain
Starting a backend process and checking the password takes milliseconds, far longer than a simple query. Chapter 15
measures it, and shows what happens when pools grow too big.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A session is `idle in transaction` and holds locks that block recharges. Which function frees them?
:::
- [ ] `pg_cancel_backend`: it is always the right first step
- [x] `pg_terminate_backend`: there is no running query to cancel, and ending the session rolls its transaction back
- [ ] Neither: wait for it to finish
:::explain
Cancel stops a running query. An idle session runs nothing, so cancel does nothing; terminating ends the session and
releases its locks. Chapter 12 is that night.
:::
:::

:::step{type=deep-dive title="Go deeper: more views for the first minute"}
**`pg_stat_database`** has one row per database: commits, rollbacks, blocks read from disk against found in memory,
deadlocks, temporary files. Two snapshots a minute apart show what changed.

**`pg_locks`** lists every lock held or awaited (chapter 12). **`pg_blocking_pids(pid)`** says who blocks a session.

**`pg_stat_progress_*`** views show long operations as they run: `pg_stat_progress_vacuum`,
`pg_stat_progress_create_index`, `pg_stat_progress_copy`.

**`log_min_duration_statement`** writes every query slower than a threshold to the server log, the usual source of
alerts like tonight's.

**Your own query.** `pg_backend_pid()` is your own session's pid; filtering it out (`pid <> pg_backend_pid()`), as
`sessions.sql` does, keeps your own query out of the list.
:::

:::step{type=recap}
You can now:

- connect with psql and find your way with `\conninfo`, `\dt+`, `\d` and `\x`;
- explain Postgres's process-per-connection design, shared buffers and the background processes;
- read `pg_stat_activity`: who is connected, what each session is doing, for how long, and what it waits for;
- choose between `pg_cancel_backend` (the query) and `pg_terminate_backend` (the session);
- measure tables and indexes with the size functions and the `pg_class` catalog, ordering by numbers, not text.

Next, chapter 2: what is inside a table, page by page.
:::
