:::step{type=story title="Sorry, too many clients"}
Monday, 09:00. The team deploys a fourth instance of the recharge API to cope with the morning rush. It never starts.
Its log:

```text
FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
```

The database is not busy: CPU low, no locks, no slow queries. It is **full**. `pg_stat_activity` shows why: the
analytics team's new report tool was configured with a "pool of 70 connections, for speed". It holds 70 idle
connections all day. The recharge API's pool holds 20 more.

Nandini: "Connections are not free, and there are only a hundred. Today: what a connection costs, how to stop one tool from
taking them all, and the pooler that lets hundreds of clients share a few."

After a break, this incident is set up again from its start; the files you wrote stay.

:::mission
Limit the report tool to 5 connections; then put PgBouncer in front of Postgres so that 40 clients share at most 10
server connections, each lent for one transaction.
:::
:::

:::step{type=try title="What a connection costs"}
Chapter 1: each connection is its own Postgres **process**. Opening one means a new process, a password check, and memory of its
own. How much memory does your own session take, before it has done any work?

```bash run
psql -c "SELECT pg_size_pretty(sum(total_bytes)) AS my_backend_memory FROM pg_backend_memory_contexts"
```

```text
 my_backend_memory 
-------------------
 1439 kB
(1 row)
```

1.4 MB at rest, and much more while it sorts or hashes (`work_mem`, chapter 4). Multiply that by every connection.

Opening is slow, too. `wallet.bench` in this chapter's folder holds one tiny query of the recharge API, the balance of one
wallet. First `pgbench` sends it for 5 seconds from 4 clients that keep their connections:

```bash run
cd /workspace/15-connections
PGUSER=recharge_api pgbench -n -T 5 -c 4 -f wallet.bench gridpay 2>&1 | grep -E "latency|connection time|tps"
```

```text
latency average = 0.188 ms
initial connection time = 33.392 ms
tps = 21239.459397 (without initial connection time)
```

Now the same with `-C`, which opens a new connection for every single query:

```bash run
cd /workspace/15-connections
PGUSER=recharge_api pgbench -n -T 5 -c 4 -C -f wallet.bench gridpay 2>&1 | grep -E "latency|connection time|tps"
```

```text
latency average = 25.904 ms
average connection time = 6.432 ms
tps = 154.416430 (including reconnection times)
```

`tps` is the number of queries per second: 21,239 against 154. The query itself took 0.2 ms, and opening a connection for it
6.4 ms, most of it for the password exchange and for starting the process. (Your numbers depend on how busy the computer is; the
gap between the two stays.) That is why applications keep a **pool** of open connections. And it is why a pool that is too big
is a problem of its own: every idle connection still takes a place and memory.
:::

:::step{type=try title="All places taken"}
How many places are there? `max_connections` is 100 here, and the last 3 are kept for superusers
(`superuser_reserved_connections`), so that an administrator can always get in and repair things. The query in `limits.sql`
shows who has them:

```bash run
cd /workspace/15-connections
psql -f limits.sql
```

```text
   usename    | application_name | state  | count 
--------------+------------------+--------+-------
 reports      | report-tool      | idle   |    70
 recharge_api | recharge-api     | idle   |    20
 postgres     | psql             | active |     1
(3 rows)
```

90 are taken by two tools, all of them `idle`. Now play the new instance of the recharge API, which wants 10 connections at once.
The loop starts ten sessions in the background; each one stays for 2 seconds and then says that it was in:

```bash run
( for i in 1 2 3 4 5 6 7 8 9 10; do
    PGUSER=recharge_api psql -qAt -c "SELECT pg_sleep(2)" -c "SELECT 'connection $i is in'" 2>&1 | tail -1 &
  done; wait )
```

```text
psql: error: connection to server at "db" (10.88.210.114), port 5432 failed: FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
psql: error: connection to server at "db" (10.88.210.114), port 5432 failed: FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
psql: error: connection to server at "db" (10.88.210.114), port 5432 failed: FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
connection 2 is in
connection 3 is in
connection 1 is in
connection 10 is in
connection 6 is in
connection 8 is in
connection 5 is in
```

Seven got in, and three were refused with the message from this morning's log. A higher `max_connections` is not the answer: it
needs a restart, it costs memory for every place, and with hundreds of busy processes on a few CPUs, Postgres spends its time
switching between them. The real answers are limits and pooling.
:::

:::step{type=example title="A limit for one role"}
A role can have a connection limit of its own. (A database can have one too: `ALTER DATABASE gridpay CONNECTION LIMIT 80`.) Try it
on the recharge API, which has 20 connections open. Give its role a limit of 5, count its open connections, and ask for one
more:

```bash run
psql -c "ALTER ROLE recharge_api CONNECTION LIMIT 5"
psql -At -c "SELECT count(*) || ' open' FROM pg_stat_activity WHERE usename = 'recharge_api'"
PGUSER=recharge_api psql -c "SELECT 1"
```

```text
ALTER ROLE
20 open
psql: error: connection to server at "db" (10.88.210.114), port 5432 failed: FATAL:  too many connections for role "recharge_api"
```

Two things to remember:

- A new connection beyond the limit is refused, for this role only, with an error that names the role.
- The 20 connections that were open **stay open**. The limit is checked only when a connection starts.

The recharge API needs its places, so take the limit away again (`-1` means "no limit"):

```bash run
psql -c "ALTER ROLE recharge_api CONNECTION LIMIT -1"
```

```text
ALTER ROLE
```

This works only because the recharge API and the report tool sign in with different roles. Every application should have its
own, so that its connections can be counted and limited apart (chapter 19 is about roles).
:::

:::step{type=task task=conn_limit title="Your turn: the report tool gets five" file="15-connections/limits.sql" line="8-9"}
From now on the report tool may hold 5 connections at most, and the places it holds too many must be free again.

1. Below the TODO in `limits.sql`, write what makes sure of both. The tool signs in as the role `reports`. The example shows why
   a limit alone does not free anything today.
2. Run `psql -f limits.sql` in `/workspace/15-connections`, twice. The second time, `report-tool` is no longer in the list,
   and 70 places are free.
3. Then let the tool ask for seven connections:

```bash run
( for i in 1 2 3 4 5 6 7; do
    PGUSER=reports psql -qAt -c "SELECT pg_sleep(2)" -c "SELECT 'report connection $i is in'" 2>&1 | tail -1 &
  done; wait )
```

```text
psql: error: connection to server at "db" (10.88.210.114), port 5432 failed: FATAL:  too many connections for role "reports"
psql: error: connection to server at "db" (10.88.210.114), port 5432 failed: FATAL:  too many connections for role "reports"
report connection 2 is in
report connection 4 is in
report connection 3 is in
report connection 6 is in
report connection 7 is in
```

Five get in. The other two get an error that the analytics team can see and understand, and the recharge API keeps its places.

The usual slip: **setting the limit and stopping there.** The 70 old connections stay until they end. Check counts them, and also the 20
of the recharge API, which have to stay.

Press **Check**.
:::

:::step{type=concept title="PgBouncer: a connection pooler"}
**PgBouncer** is a small program that sits between applications and Postgres. Applications connect to it as if it
were Postgres (port 6432 by convention); it keeps a few real connections to the server and lends them out.

:::diagram{name="pg-pooler"}
Clients connect to PgBouncer; it keeps a small pool of server connections and lends one per transaction.
:::

A client's connection to PgBouncer is cheap: no Postgres process, only a few kilobytes. The setting `pool_mode` decides how
long a client keeps a server connection:

| `pool_mode` | A client keeps a server connection | Fits |
|---|---|---|
| `session` (default) | until it disconnects | apps that use session features (`SET`, temporary tables, advisory locks) |
| `transaction` | until its transaction ends | most web applications: the standard choice |
| `statement` | for one statement only | rare: no multi-statement transactions at all |

Most of the time an application's connection does nothing: it waits for the next request. In transaction mode, 40 such clients
need only as many server connections as there are transactions **at the same moment**. `default_pool_size` sets how many there
may be at most, for each user and database; a client that finds none free waits in PgBouncer's queue. The default is 20.

**And prepared statements?** Many database drivers prepare a statement once and then only send its name, in later transactions too. On
a connection that is lent for one transaction that name would be unknown the next time. For years this was the usual reason why
transaction mode broke an application. Since version 1.21 PgBouncer keeps track of such statements and prepares them again where
they are missing (`max_prepared_statements`, 200 for each connection by default).

The settings are in a file, one `name = value` per line. `pgbouncer.ini` in this chapter's folder has most of them already:
where the database is (`[databases]`), where to listen (`0.0.0.0:6432`, so that other machines can reach it), and how clients
sign in (`auth_file = userlist.txt`, with the password of the recharge API). PgBouncer checks passwords as Postgres does, on both
sides: with SCRAM, an exchange in which the password itself is never sent (chapter 19).
:::

:::step{type=predict title="Guess first"}
:::question
In transaction mode, the recharge API runs `SET work_mem = '64MB';` once when it connects, and then its queries. Does every
later query get 64 MB?
:::
- [ ] Yes: a `SET` lasts until the session ends, and the API stays connected to PgBouncer all day
- [x] No: the next transaction may run on another server connection, which never saw the `SET`
- [ ] No: PgBouncer refuses every `SET` in transaction mode, and the API gets an error for it
:::explain
The session on the server is shared, so what a client sets in it does not belong to that client. Use `SET LOCAL` inside the
transaction, or a setting on the role (chapter 4), which every server connection gets. The same goes for temporary tables and
for advisory locks of a session.
:::
:::

:::step{type=task task=use_pooler title="Your turn: start PgBouncer" file="15-connections/pgbouncer.ini" line="14-15"}
Finish `pgbouncer.ini` and start PgBouncer on your machine, so that a crowd of clients shares a few server connections.

1. Below the TODO, add the two settings from the step before. A client may keep a server connection only for the length of a
   **transaction**, and there may be at most **10** server connections for each user and database.
2. Start it from the chapter's folder. `-d` runs it in the background, and its log says whether it is up:

```bash
cd /workspace/15-connections
pgbouncer -d pgbouncer.ini; sleep 1
tail -1 pgbouncer.log
```

```text
2026-12-24 02:09:55.989 UTC [223] LOG process up: PgBouncer 1.26.2, libevent 2.1.13-stable (epoll), adns: c-ares 1.34.9, tls: OpenSSL 3.5.10 1 Dec 2026
```

3. Connect through it. Port 6432 of your own machine is PgBouncer, no longer Postgres itself:

```bash
PGHOST=127.0.0.1 PGPORT=6432 PGUSER=recharge_api psql -c "SELECT current_user"
```

```text
 current_user 
--------------
 recharge_api
(1 row)
```

Do you want to change `pgbouncer.ini` later? PgBouncer reads the file again when it gets the signal `HUP`, and no client loses its
connection:

```bash
cd /workspace/15-connections
kill -HUP $(cat pgbouncer.pid); sleep 1
tail -1 pgbouncer.log
```

```text
2026-12-24 02:09:57.012 UTC [223] LOG got SIGHUP, re-reading config
```

Only a few settings, such as `listen_addr` and `listen_port`, need a restart. That one ends the clients' connections:
`kill -INT $(cat pgbouncer.pid); sleep 1; pgbouncer -d pgbouncer.ini`.

(After a break your machine starts without PgBouncer: start it as in step 2. If it answers `pidfile 'pgbouncer.pid' exists, another
instance running?`, the file is a leftover from before the break: `rm pgbouncer.pid`, and start again.)

The usual slips, each with its own message from Check: **leaving `pool_mode` at `session`**, so that every client keeps its server
connection while it is idle and 40 clients take turns on 10 connections; and **leaving the pool at its default size**.

Press **Check**. It connects 40 clients to your machine's port 6432. Each one runs a transaction and stays connected. Then one after
the other begins a second transaction and stays in it, and no more than ten may get a server connection at the same moment.
:::

:::step{type=try title="Two hundred clients, ten connections"}
Now the crowd: 200 clients at once with the tiny query of the first step. Straight to Postgres, they do not even get in:

```bash run
cd /workspace/15-connections
PGUSER=recharge_api pgbench -n -T 5 -c 200 -f wallet.bench gridpay 2>&1 | tail -2
```

```text
pgbench: error: connection to server at "db" (10.88.52.210), port 5432 failed: FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
pgbench: error: could not create connection for client 77
```

The same 200 through PgBouncer. While they are busy, the second line counts what Postgres sees of them:

```bash run
cd /workspace/15-connections
( PGHOST=127.0.0.1 PGPORT=6432 PGUSER=recharge_api pgbench -n -T 5 -c 200 -f wallet.bench gridpay 2>&1 | grep -E "latency|tps" &
  sleep 3
  psql -At -c "SELECT count(*) || ' server connections' FROM pg_stat_activity WHERE application_name = 'pgbench'"
  wait )
```

```text
10 server connections
latency average = 11.595 ms
tps = 17249.251403 (without initial connection time)
```

Ten server connections did the work of 200 clients. The speed depends on the computer and on
what else it does; ours was busy.

Where are the other 190? PgBouncer has a console: a database named `pgbouncer` that does not exist on the server, with commands of
its own. `stats_users` says who may look at it. Add the line, reload, and ask for the pools while the crowd is at work:

```bash run
cd /workspace/15-connections
grep -q stats_users pgbouncer.ini || echo "stats_users = recharge_api" >> pgbouncer.ini
kill -HUP $(cat pgbouncer.pid)
( export PGHOST=127.0.0.1 PGPORT=6432 PGUSER=recharge_api
  pgbench -n -T 5 -c 200 -f wallet.bench gridpay > /dev/null 2>&1 &
  sleep 3
  psql pgbouncer -x -c "SHOW POOLS" | grep -E "^(database|cl_active|cl_waiting|sv_active|sv_idle|maxwait_us|pool_mode) "
  wait )
```

```text
database              | gridpay
cl_active             | 10
cl_waiting            | 190
sv_active             | 10
sv_idle               | 0
maxwait_us            | 10639
pool_mode             | transaction
database              | pgbouncer
cl_active             | 1
cl_waiting            | 0
sv_active             | 0
sv_idle               | 0
maxwait_us            | 0
pool_mode             | statement
```

The first block is the pool that matters. `sv_active` server connections are at work, and `cl_waiting` clients stand in the queue, the
first of them for `maxwait_us` microseconds, so short that nobody notices it. (`cl_active` counts the other clients: those who
are being served, and those who ask for nothing.) When the waits grow to seconds, the pool is too small, or somebody holds
transactions open. The second block is the console itself.
:::

:::step{type=history title="Poolers"}
One process per connection is an old design (chapter 1), and the way around it is almost as old: put something in front that
shares the connections. `pgpool`, by Tatsuo Ishii, appeared in the early 2000s. PgBouncer was written by Marko Kreen at
**Skype**, whose services ran on Postgres. It was released as open source in 2007 and is widely used today. Many platforms now
bring a pooler of their own, such as Amazon RDS Proxy and Supabase's Supavisor.

:::timeline
- **2007** PgBouncer, from Skype.
- **2023** PgBouncer 1.21 adds prepared statements in transaction mode.
- **2023** PostgreSQL 16 adds `reserved_connections` and the role `pg_use_reserved_connections`, so a monitoring role can keep its own slots without being a superuser.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why was `pgbench -C`, with a new connection for every query, so many times slower than pgbench with connections that stay open?
:::
- [x] Every connection starts a server process and checks a password, which takes far longer than the query
- [ ] The query has to be planned anew each time, because a new connection knows no plans yet
- [ ] Each new connection reads the wallet from disk, because the shared buffers belong to one connection
:::explain
For short queries, connecting costs more than everything else together. So applications keep pools; and when there are many
instances, each with a pool of its own, a pooler like PgBouncer pools the pools.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You run `ALTER ROLE reports CONNECTION LIMIT 5` while the report tool has 70 connections open. How many does it have a minute
later?
:::
- [x] Still 70: the limit is checked only when a connection starts
- [ ] 5: Postgres ends the ones that are over the limit, the idle ones first
- [ ] 0: a changed role has to sign in again, and then it gets at most 5
:::explain
Limits, and most settings of a role, count for new sessions. End the old ones with `pg_terminate_backend`; a well-made tool then
connects again, within the limit.
:::
:::

:::step{type=deep-dive title="Go deeper: sizing pools"}
**How many server connections?** Roughly: enough to keep the CPUs and disks busy, rarely more than a few per CPU core.
More active connections than that only add waiting. A small pool can serve a very large number of clients, as you saw.

**More of the console.** `SHOW STATS;` counts transactions, queries and waiting time, `SHOW CONFIG;` lists the settings and says which
can change without a restart. A user named in `admin_users` may also give orders: `RELOAD;` does the same as the signal `HUP`, and
`PAUSE;` lets the running transactions end and holds all new ones back, so that Postgres can be restarted behind PgBouncer: the
clients wait a moment and get no error. Then `RESUME;`.

**Timeouts on the pooler.** `query_wait_timeout` (how long a client may wait for a server connection),
`server_idle_timeout`, and `idle_transaction_timeout` (chapter 12's protection, at the pooler).

**Where to run it.** On each application server (no extra network hop, one pool per server), or next to the database
(one pool for all). Big systems often do both.
:::

:::step{type=recap}
You can now:

- explain what a connection costs: a process, memory, and several milliseconds to open, measured;
- read "too many clients" errors, and the slots kept for superusers;
- limit a role's connections, and end the ones it already holds;
- configure and run PgBouncer in transaction mode with a small pool, and know what transaction mode breaks (session
  state), and what it no longer breaks (prepared statements);
- change its settings while clients are connected, and read in its console who is waiting;
- serve 200 clients with 10 server connections.

Part 3 ends here. Next, chapter 16: Part 4 begins, with backups you have tested.
:::
