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

Your machine stops a few minutes after you leave the page. When you come back after a break, this incident is set up again
from its start; the files you wrote stay.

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
every learner. That helps when something goes badly wrong, too: open another chapter and come back, and the night starts
over with a fresh database, while the files you wrote stay as they are. (**Reset lab** in the Machine menu goes further:
it also deletes every file you wrote in this course.) Tonight the database holds:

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
`\x` (show wide rows one field per line), `\q` (quit).

There are two ways to use it. Type `psql` alone, and you get a prompt, `gridpay=#`, where you type SQL and these
commands until you leave with `\q`. Or give it one command with `-c`, or a file with `-f`: it answers and you are back
in the shell. This course mostly uses `-c` and `-f`, because the up arrow then repeats the whole step.

First question of any night: where am I connected?

```bash run
psql -c '\conninfo'
```

```text
       Connection Information
      Parameter       |    Value     
----------------------+--------------
 Database             | gridpay
 Client User          | postgres
 Host                 | db
 Host Address         | 10.88.14.114
 Server Port          | 5432
 Options              | 
 Protocol Version     | 3.0
 Password Used        | true
 GSSAPI Authenticated | false
 Backend PID          | 225
 SSL Connection       | false
 Superuser            | on
 Hot Standby          | off
(13 rows)
```

And which tables are there?

```bash run
psql -c '\dt+'
```

```text
                                       List of tables
 Schema |   Name    | Type  |  Owner   | Persistence | Access method |  Size   | Description 
--------+-----------+-------+----------+-------------+---------------+---------+-------------
 public | circles   | table | postgres | permanent   | heap          | 48 kB   | 
 public | consumers | table | postgres | permanent   | heap          | 3376 kB | 
 public | meters    | table | postgres | permanent   | heap          | 3376 kB | 
 public | recharges | table | postgres | permanent   | heap          | 13 MB   | 
 public | wallets   | table | postgres | permanent   | heap          | 2584 kB | 
(5 rows)
```

Two lines in `\conninfo` deserve a second look. **Port 5432** is where Postgres listens by default. **Backend PID
225** is the process id of *your own* server process: the next step explains why you have one. (Your address and your
number will differ. They differ on every run.)

:::tip
**Long results.** On most servers psql hands a result that does not fit the window to a pager, a program called `less`,
which then waits for your keys: whatever you type next goes into it, until you press `q`. This lab switches the pager
off (`PAGER=cat`), so everything is simply printed. On your own server, remember the `q`.
:::
:::

:::step{type=concept title="One connection, one process"}
Postgres serves each connection with its own operating-system **process**. When the recharge API connects, the first
Postgres process, the **postmaster**, starts a new process just for that connection, called a **backend**. The backend checks
who is asking (the password, for example), and then runs every query the connection sends, until the connection closes.

:::diagram{name="pg-connection"}
The client connects to port 5432; the postmaster starts a backend process for it; the backend reads through shared buffers and answers; background processes work for everyone.
:::

The processes share one area of memory, **shared buffers** (the pages of tables and indexes that were read recently),
so a page one backend read is there for the others. A few more processes work in the background for everyone. The
system view **`pg_stat_activity`** lists every one of them, one row per process. Ask it for the ones that serve no client:

```bash run
psql -c "SELECT pid, backend_type FROM pg_stat_activity WHERE backend_type <> 'client backend' ORDER BY pid"
```

```text
 pid |         backend_type         
-----+------------------------------
 190 | io worker
 191 | io worker
 192 | checkpointer
 193 | background writer
 195 | walwriter
 196 | autovacuum launcher
 197 | logical replication launcher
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
| `wait_event_type`, `wait_event` | what the session is waiting for, if anything: a lock, the disk, a timer, or the client's next query (`ClientRead`) |
| `query` | the text of the current or last query |

`sessions.sql`, in this chapter's folder, lists the sessions on `gridpay`, with how long each active query has run. Go
to the folder once, then run it:

```bash run
cd /workspace/01-on-call
psql -f sessions.sql
```

```text
 pid | application_name | state  | wait_event |   running_for   |                  query                   
-----+------------------+--------+------------+-----------------+------------------------------------------
 222 | statement-export | active | PgSleep    | 00:00:12.681623 | SELECT m.serial, sum(r.amount_paise) AS 
 215 | recharge-api     | idle   | ClientRead |                 | 
 216 | recharge-api     | idle   | ClientRead |                 | 
 217 | recharge-api     | idle   | ClientRead |                 | 
 214 | recharge-api     | idle   | ClientRead |                 | 
 219 | recharge-api     | idle   | ClientRead |                 | 
 220 | meter-feed       | idle   | ClientRead |                 | 
 221 | meter-feed       | idle   | ClientRead |                 | 
 218 | recharge-api     | idle   | ClientRead |                 | 
(9 rows)
```

Read it like Nandini would:

- Six `recharge-api` connections and two `meter-feed` ones, all `idle`: each waits for its client to send something
  (`ClientRead`). That is normal: applications keep a **pool** of open connections ready, because opening one costs a
  new process each time.
- One `statement-export` connection is `active`. It builds the November statement for every meter. It started when
  this chapter opened (so it shows seconds, not the alert's 41 minutes), and it will run for hours. Its
  `wait_event` is `PgSleep`: in this lab the export's slowness is made with `pg_sleep`, so that it costs your machine
  nothing. A real runaway query would be burning a CPU, and slowing every recharge with it.
- `running_for` is filled only for active sessions. For an idle one, `query_start` is when its *last* query began, so
  the difference would keep growing although nothing runs. Many real dashboards make that mistake.
:::

:::step{type=concept title="Cancel or terminate"}
Postgres gives you two ways to stop another session's work, both functions you call with its `pid`:

| Function | What it does | The client sees |
|---|---|---|
| `pg_cancel_backend(pid)` | stops the **query** that is running; the session stays connected | `ERROR: canceling statement due to user request` |
| `pg_terminate_backend(pid)` | ends the whole **session**: its process exits, its open transaction is rolled back | `FATAL: terminating connection due to administrator command` |

Try both on a harmless session of your own first. This starts a second psql in the background (the `&` at the end of the
line), names it `practice`, and gives it a query that only sleeps. A second later you cancel that query, and `wait`
waits until the background psql has ended:

```bash run
PGAPPNAME=practice psql -c "SELECT pg_sleep(600)" &
sleep 1
psql -c "SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE application_name = 'practice'"
wait $!
```

```text
 pg_cancel_backend 
-------------------
 t
(1 row)

ERROR:  canceling statement due to user request
```

`t` means the signal was sent. The practice session got an error for its query, and its connection was still fine; it
ended only because psql had nothing else to do. (Bash also prints a line of its own about its background job, such as
`[1] 812`.) Now the same with terminate:

```bash run
PGAPPNAME=practice psql -c "SELECT pg_sleep(600)" &
sleep 1
psql -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE application_name = 'practice'"
wait $!
```

```text
 pg_terminate_backend 
----------------------
 t
(1 row)

FATAL:  terminating connection due to administrator command
server closed the connection unexpectedly
	This probably means the server terminated abnormally
	before or while processing the request.
connection to server was lost
```

This time the connection itself is gone. An application sees that as a failure of the network or the server, and most
applications answer it by connecting again.

Under the hood, cancel sends the backend the signal SIGINT and terminate sends SIGTERM: the two signals that Ctrl+C and a
plain `kill` send on Linux.
Only a superuser, the session's own user, or a member of the role `pg_signal_backend` may do either.

The rule on call: **the gentlest tool that works**. Cancel first. Terminate when cancel is not enough, for example a
session that sits `idle in transaction` holding locks (chapter 12), because it has no running query to cancel.
:::

:::step{type=predict title="Guess first"}
:::question
The export job is written like many job runners: when its query is cancelled, it stops; when its connection is lost,
it assumes a network glitch, reconnects and starts again. What happens if you terminate its session?
:::
- [ ] The export stops for good, because its connection is gone
- [x] Three seconds later it is back, running the same query from the start
- [ ] Nothing: Postgres does not end a session while its query is still running
:::explain
We tried it: `pg_stat_activity` showed `statement-export` back, `active`, on a new connection (a new `pid` and a later
`backend_start`). Terminating looked like a network glitch to the job. Cancelling told it clearly to stop.
:::
:::

:::step{type=task task=find_sessions title="Your turn: stop the runaway export" file="01-on-call/sessions.sql" line="13-15"}
Stop the export's query, and only its query. At the end:

- `statement-export` is still connected, with the same `pid` as now, and its state is `idle`;
- nothing else was touched: six `recharge-api` and two `meter-feed` sessions, as before.

Run `psql -f sessions.sql` in `/workspace/01-on-call`, find the row that is `active`, and note its `pid`. Then decide which
of the two functions fits this job, and call it for that session: by its number, or by its name, as you did with the
practice session. **Runbooks**, the team's written instructions for incidents, use the name: a number copied from last
month's notes belongs to somebody else tonight.

Run `psql -f sessions.sql` again. Before and after, captured in one go:

```text
 pid | application_name | state  | wait_event |   running_for   |                  query                   
-----+------------------+--------+------------+-----------------+------------------------------------------
 222 | statement-export | active | PgSleep    | 00:01:20.722982 | SELECT m.serial, sum(r.amount_paise) AS 
```

```text
 pid | application_name | state | wait_event | running_for |                  query                   
-----+------------------+-------+------------+-------------+------------------------------------------
 222 | statement-export | idle  | ClientRead |             | SELECT m.serial, sum(r.amount_paise) AS 
```

The same `pid`, so it is the same session, and it waits for its client. The `query` column still shows its last query;
only `state` tells you that it no longer runs.

The usual slip: **reaching for `pg_terminate_backend`.** We tried it. For three seconds the export was gone from the list,
and then:

```text
 pid | application_name | state  | wait_event |   running_for   |                  query                   
-----+------------------+--------+------------+-----------------+------------------------------------------
 277 | statement-export | active | PgSleep    | 00:00:00.999969 | SELECT m.serial, sum(r.amount_paise) AS 
```

A new `pid`, and hours of work begun again. If that happens to you, Check says so: stop the new query the gentle way,
and the export stays quiet.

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

For one table:

```bash run
psql -c "SELECT pg_size_pretty(pg_relation_size('recharges')), pg_relation_size('recharges') AS bytes"
```

```text
 pg_size_pretty |  bytes   
----------------+----------
 13 MB          | 13959168
(1 row)
```

For a list, you need the names from somewhere. Postgres describes itself in **system catalogs**, ordinary tables you can
query. The catalog **`pg_class`** has one row per table, index, view and sequence: `relname` is the name, `relkind` the
kind (`'r'` for an ordinary table, `'i'` for an index), and `oid` its internal id, which the size functions accept.
`relnamespace` is the id of the schema it lives in. Gridpay's tables are in the schema `public`, and
`'public'::regnamespace` turns that name into the id: `::` converts a value to another type, and the types whose names
start with `reg` convert between a name and its id.

Here is a report of the **indexes**, the biggest first:

```bash run
psql -c "SELECT relname AS index_name, pg_size_pretty(pg_relation_size(oid)) AS size
  FROM pg_class WHERE relkind = 'i' AND relnamespace = 'public'::regnamespace
  ORDER BY pg_relation_size(oid) DESC"
```

```text
    index_name     |  size   
-------------------+---------
 recharges_pkey    | 4408 kB
 meters_serial_key | 1552 kB
 meters_pkey       | 1112 kB
 consumers_pkey    | 1112 kB
 wallets_pkey      | 1112 kB
 circles_name_key  | 16 kB
 circles_pkey      | 16 kB
(7 rows)
```

Look at the last line of the query: it orders by the number of bytes, not by the column `size`. With `ORDER BY size DESC`
we got this:

```text
    index_name     |  size   
-------------------+---------
 recharges_pkey    | 4408 kB
 circles_name_key  | 16 kB
 circles_pkey      | 16 kB
 meters_serial_key | 1552 kB
 meters_pkey       | 1112 kB
 consumers_pkey    | 1112 kB
 wallets_pkey      | 1112 kB
(7 rows)
```

`pg_size_pretty` returns text, and text is compared character by character: `16 kB` and `1552 kB` both start with `1`, then
`6` is higher than `5`, so `16 kB` counts as the bigger one. Sort by the number, print the text.
:::

:::step{type=task task=size_report title="Your turn: the size report" file="01-on-call/sizes.sql" line="3-5"}
Nandini wants the **tables**. Write the query in `sizes.sql`, below the TODO: one row per table of Gridpay, the biggest
first by its total size, with these four columns:

| Column | Holds |
|---|---|
| `table_name` | the table's name |
| `table_size` | the table's own data |
| `indexes_size` | all its indexes together |
| `total_size` | everything |

The index report above is your model; the functions are in the table before it. Make the sizes readable, and mind what you
order by. Run it with `psql -f sizes.sql` in `/workspace/01-on-call`. It should print:

```text
 table_name | table_size | indexes_size | total_size 
------------+------------+--------------+------------
 recharges  | 13 MB      | 4408 kB      | 18 MB
 meters     | 3336 kB    | 2664 kB      | 6040 kB
 consumers  | 3336 kB    | 1112 kB      | 4488 kB
 wallets    | 2552 kB    | 1112 kB      | 3696 kB
 circles    | 8192 bytes | 32 kB        | 80 kB
(5 rows)
```

`meters` has more index than `consumers` because it has two: the primary key and the unique `serial`. A table of five
rows still takes 8192 bytes, one **page**; chapter 2 explains why. And 8 kB and 32 kB do not add up to 80 kB: the total
also counts three small helper files, which chapter 2 names.

If `circles`, the smallest, comes out first, your query sorts the text (`8` is the highest first character in the
column).

Press **Check**. It runs your file read-only and compares it with the real sizes. Then it gives `wallets` one more index for a
moment and runs your file again: the order has to follow.
:::

:::step{type=history title="From Ingres to Postgres 19"}
Postgres began as a research project. In the 1970s, Michael Stonebraker and his colleagues at the University of
California, Berkeley built **Ingres**, one of the first relational databases. In 1986 Stonebraker started its
successor, **POSTGRES** ("post-Ingres"), to try new ideas: user-defined types, rules, and a storage system that never
overwrote data in place, the root of the row versions you will meet in chapter 2.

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
- [ ] An idle connection keeps the last page's results in memory for the next query
- [ ] Closing a connection would undo the changes that it has just committed
- [x] Opening one costs the server a new process, which takes longer than a simple query
:::explain
Starting a backend process and checking the password takes milliseconds, far longer than a simple query. Chapter 15
measures it, and shows what happens when pools grow too big.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A session is `idle in transaction` and holds locks that block recharges. Which function frees them?
:::
- [x] `pg_terminate_backend`: ending the session rolls its transaction back
- [ ] `pg_cancel_backend`: it ends whatever the session is doing, and is the gentler of the two
- [ ] Neither: an idle session gives its locks back by itself after a short while
:::explain
Cancel stops a running query, and this session runs none, so cancel changes nothing. Its locks stay until its
transaction ends, which can take for ever. Chapter 12 is that night.
:::
:::

:::step{type=deep-dive title="Go deeper: more views for the first minute"}
**`pg_stat_database`** has one row per database: commits, rollbacks, blocks read from disk against found in memory,
deadlocks, temporary files. Two snapshots a minute apart show what changed.

**`pg_locks`** lists every lock held or awaited (chapter 12). **`pg_blocking_pids(pid)`** says who blocks a session.

**`pg_stat_progress_*`** views show long operations as they run: `pg_stat_progress_vacuum`,
`pg_stat_progress_create_index`, `pg_stat_progress_copy`.

**`log_min_duration_statement`** writes every statement that took longer than a threshold to the server log, once it has
finished (chapter 8 tries it). It finds slow queries after the fact. Tonight's alert was about a query that was still running, and that kind
comes from a monitor that reads `pg_stat_activity` every minute or so.

**Your own query.** `pg_backend_pid()` is your own session's pid; filtering it out (`pid <> pg_backend_pid()`), as
`sessions.sql` does, keeps your own query out of the list.
:::

:::step{type=recap}
You can now:

- connect with psql and find your way with `\conninfo`, `\dt+`, `\d` and `\x`;
- explain Postgres's process-per-connection design, shared buffers and the background processes;
- read `pg_stat_activity`: who is connected, what each session is doing, for how long, and what it waits for;
- choose between `pg_cancel_backend` (the query) and `pg_terminate_backend` (the session);
- measure tables and indexes with the size functions and the `pg_class` catalog, ordering by the number, not by its text.

Next, chapter 2: what is inside a table, page by page.
:::
