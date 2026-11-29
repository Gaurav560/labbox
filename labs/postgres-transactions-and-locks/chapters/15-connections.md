:::step{type=story title="Sorry, too many clients"}
Monday, 09:00. The team deploys a fourth instance of the recharge API to cope with the morning rush. It never starts.
Its log:

```text
FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
```

The database is not busy: CPU low, no locks, no slow queries. It is **full**. `pg_stat_activity` shows why: the
analytics team's new report tool was configured with a "pool of 70 connections, for speed". It holds 70 idle
connections all day. The recharge API's pool holds 20 more.

Nandini: "Connections are not free, and there are only a hundred. Tonight: what a connection costs, how to stop one
tool from taking them all, and the pooler that lets hundreds of clients share a few."

:::mission
Limit the report tool to 5 connections; then put PgBouncer in front of Postgres so that 40 clients share at most 10
server connections, each lent for one transaction.
:::
:::

:::step{type=concept title="What a connection costs"}
Chapter 1: each connection is its own Postgres **process**. Opening one means a new process, a password check, and
memory of its own. Your own backend's memory, from `pg_backend_memory_contexts`:

```text
 my_backend_memory
-------------------
 1439 kB
```

1.4 MB at rest, much more while it sorts or hashes (`work_mem`, chapter 4), times every connection. And opening is
slow. The same tiny query (one wallet's balance) from 4 clients for 5 seconds with pgbench, first reusing its
connections, then opening a new one for every query (`-C`):

```text
== pgbench
latency average = 0.072 ms
tps = 55419.655892 (without initial connection time)
== pgbench -C
latency average = 20.400 ms
average connection time = 5.087 ms
tps = 196.074277 (including reconnection times)
```

55,420 queries a second against **196**. Each new connection took 5 ms (most of it the SCRAM password exchange and
starting the process); the query itself 0.07 ms. This is why applications keep a **pool** of open connections, and
why a pool that is too big is its own problem: every idle connection holds a slot and memory.

The limit is `max_connections` (100 here), of which `superuser_reserved_connections` (3) are kept for superusers, so
an administrator can always get in to fix things. Ninety used by two tools, plus seven more from the new instance:

```text
connection 8: ... FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
connection 9: ... FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
connection 10: ... FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
7 of 10 new recharge API connections opened
```

Raising `max_connections` needs a restart and costs memory on every one; with hundreds of active processes on a few
CPUs, Postgres spends its time switching between them. The real fixes are limits and pooling.
:::

:::step{type=concept title="Limits per role and per database"}
A role (or a database) can have its own connection limit:

```sql
ALTER ROLE reports CONNECTION LIMIT 5;
ALTER DATABASE gridpay CONNECTION LIMIT 80;
```

New connections beyond it are refused, for that role only. Connections already open stay: the limit is checked when a
connection starts. Captured, after the limit and with the old sessions ended, a tool asking for seven:

```text
report connection 6 : ... FATAL:  too many connections for role "reports"
report connection 7 : ... FATAL:  too many connections for role "reports"
5 of 7 report connections opened
```

The report tool gets an error it can see, and the recharge API keeps its slots. Every application should have its own
role (chapter 19 is about roles), so that its connections can be counted and limited apart.
:::

:::step{type=task task=conn_limit title="Your turn: the report tool gets five" file="15-connections/limits.sql" line="8-9"}
Limit the reports role to 5 connections and end the 70 it holds.

Step by step:

1. `psql -f limits.sql`: who holds the connections, grouped.
2. Below the TODO: `ALTER ROLE reports CONNECTION LIMIT 5;`
3. Then end its sessions: `SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity WHERE usename = 'reports';`
4. Run the file again: `report-tool` is gone (it would reconnect with at most 5), and 70 slots are free.

The usual slip: **setting the limit and stopping there.** The 70 old connections stay until they end. Check counts them.

Press **Check**.
:::

:::step{type=concept title="PgBouncer: a connection pooler"}
**PgBouncer** is a small program that sits between applications and Postgres. Applications connect to it as if it
were Postgres (port 6432 by convention); it keeps a few real connections to the server and lends them out.

:::diagram{name="pg-pooler"}
Clients connect to PgBouncer; it keeps a small pool of server connections and lends one per transaction.
:::

A client connection to PgBouncer is cheap: no Postgres process, a few kilobytes. The **pool mode** decides how long a
client keeps a server connection:

| `pool_mode` | A client keeps a server connection | Fits |
|---|---|---|
| `session` (default) | until it disconnects | apps that use session features (`SET`, temporary tables, advisory locks) |
| `transaction` | until its transaction ends | most web applications: the standard choice |
| `statement` | for one statement only | rare: no multi-statement transactions at all |

In transaction mode, 40 app servers that are idle between requests most of the time need only as many server
connections as are *in a transaction at the same moment*. `default_pool_size` caps them per user and database.

`pgbouncer.ini` in this chapter's folder has most of a configuration: where the database is (`[databases]`), where to
listen (`0.0.0.0:6432`, so other machines can reach it), and how clients sign in (`auth_file = userlist.txt`, with the
recharge API's password). PgBouncer 1.26 speaks SCRAM to both sides.

Measured through PgBouncer (transaction mode, 10 server connections):

```text
== direct: pgbench -c 200
pgbench: error: connection to server at "db" (172.22.0.2), port 5432 failed: FATAL:  remaining connection slots are reserved for roles with the SUPERUSER attribute
== through PgBouncer: pgbench -c 200
latency average = 4.756 ms
tps = 42053.327865 (without initial connection time)
   usename    | application_name | count
--------------+------------------+-------
 recharge_api | pgbench          |    10
```

Two hundred clients, which Postgres alone refused, served at 42,053 queries a second over **10** server connections.
:::

:::step{type=predict title="Guess first"}
:::question
In transaction mode, the recharge API runs `SET work_mem = '64MB';` once when it connects, then its queries. Does every
later query get 64 MB?
:::
- [ ] Yes: SET lasts for the session
- [x] Not reliably: in transaction mode the next transaction may run on a different server connection, which never saw the SET
- [ ] PgBouncer refuses SET
:::explain
The session on the server is shared. Use `SET LOCAL` inside the transaction, or settings on the role (chapter 4), which
every server connection gets. The same goes for temporary tables and session advisory locks.
:::
:::

:::step{type=task task=use_pooler title="Your turn: start PgBouncer" file="15-connections/pgbouncer.ini" line="14-15"}
Finish `pgbouncer.ini` and start PgBouncer on your machine.

Step by step:

1. Below the TODO in `pgbouncer.ini`: `pool_mode = transaction` and `default_pool_size = 10`.
2. From the chapter's folder: `pgbouncer -d pgbouncer.ini` (`-d` runs it in the background). `tail pgbouncer.log`
   should end with `process up: PgBouncer 1.26.1`.
3. Connect through it: `PGHOST=127.0.0.1 PGPORT=6432 PGUSER=recharge_api psql -c "SELECT current_user"`.
4. Try the 200 clients, with the one-query script in the folder:
   `PGHOST=127.0.0.1 PGPORT=6432 PGUSER=recharge_api pgbench -n -T 5 -c 200 -f wallet.bench gridpay`
5. After changing the file, restart it: `kill $(cat pgbouncer.pid)`, then `pgbouncer -d pgbouncer.ini` again.

The usual slips, each with its own message from Check: **leaving `pool_mode` at `session`** (each client keeps its
server connection while idle, and 40 clients wait for 10 connections in turns) and **leaving the pool at its default
of 20**.

Press **Check**. It connects 40 clients to your machine's port 6432 at once, each running two transactions with a
pause between them, and watches how many server connections appear.
:::

:::step{type=history title="Poolers"}
Process-per-connection is old (chapter 1), and so is the workaround: put something in front that multiplexes.
`pgpool`, by Tatsuo Ishii, appeared in the early 2000s. PgBouncer was written by Marko Kreen at **Skype** in 2007,
where tens of thousands of clients talked to Postgres; it was released as open source and became the default pooler
almost everywhere. Many platforms now build one in: Amazon RDS Proxy, Supabase's Supavisor, and poolers inside
application frameworks.

:::timeline
- **2007** PgBouncer, from Skype.
- **2023** PgBouncer 1.21 adds prepared statements in transaction mode.
- **2023** PostgreSQL 16 adds `reserved_connections` and the role `pg_use_reserved_connections`, so a monitoring role can keep its own slots without being a superuser.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is `pgbench -C` (a new connection for every query) 280 times slower than reusing connections?
:::
- [ ] The query is planned again
- [x] Every connection starts a new server process and does a password exchange: 5 ms, against 0.07 ms for the query
- [ ] PgBouncer is slower
:::explain
Connection setup dominates short queries. Applications must pool; with many application instances, a pooler like
PgBouncer pools their pools.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You set `ALTER ROLE reports CONNECTION LIMIT 5`. The report tool had 70 connections open. How many does it have now?
:::
- [ ] 5: Postgres closes the rest
- [x] Still 70: the limit is checked only when a connection starts
- [ ] 0
:::explain
Limits and most settings apply to new sessions. End the old ones (`pg_terminate_backend`), and well-behaved tools
reconnect within the limit.
:::
:::

:::step{type=deep-dive title="Go deeper: sizing pools"}
**How many server connections?** Roughly: enough to keep the CPUs and disks busy, rarely more than a few per CPU core.
More active connections than that only adds waiting. A pool of 10 to 20 often serves thousands of clients.

**Watching PgBouncer.** With `admin_users` set, `psql -p 6432 pgbouncer` opens its console: `SHOW POOLS;` (clients
waiting, servers active and idle), `SHOW STATS;`, `RELOAD;` (re-read the file without dropping clients).

**Timeouts on the pooler.** `query_wait_timeout` (how long a client may wait for a server connection),
`server_idle_timeout`, and `idle_transaction_timeout` (chapter 12's protection, at the pooler).

**Where to run it.** On each application server (no extra network hop, one pool per server), or next to the database
(one pool for all). Big systems often do both.
:::

:::step{type=recap}
You can now:

- explain what a connection costs: a process, memory, and about 5 ms to open, measured;
- read "too many clients" errors, and the slots kept for superusers;
- limit a role's connections, and end the ones it already holds;
- configure and run PgBouncer in transaction mode with a small pool, and know what transaction mode breaks (session
  state);
- serve 200 clients with 10 server connections.

Part 3 ends here. Next, chapter 16: Part 4 begins, with backups you have tested.
:::
