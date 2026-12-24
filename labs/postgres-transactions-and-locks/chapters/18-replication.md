:::step{type=story title="Reports off the primary"}
Thursday. Finance runs its reports on the same server as the recharges: the monthly statement (chapter 4), regulator
extracts, ad-hoc questions that read a million rows. At month end they compete with recharges for the one CPU, and
twice this year a report's long transaction held back vacuum (chapter 14).

The decision from Monday's meeting: a **replica**, a second server that stays a live copy of the primary, read-only,
for reports. If the primary ever dies, the replica is also the fastest way back.

Nandini adds one warning: "The first long report on a replica gets cancelled. Everyone meets that error once. Tonight
you meet it on purpose."

:::mission
Build a streaming replica of Gridpay's server on your machine and query it; then stop long reports on it from being
cancelled by conflicts with recovery.
:::
:::

:::step{type=concept title="Streaming replication"}
Chapter 17 recovered a copy by replaying archived WAL, once, up to a point. A **replica** (or standby) does the same
thing **for ever**: it starts from a base backup and keeps replaying the primary's WAL as it arrives, a few
milliseconds behind.

:::diagram{name="pg-replica"}
The primary's walsender streams WAL to the replica's walreceiver; the replica replays it and answers read-only queries.
:::

`pg_basebackup` can prepare such a copy by itself. Two options do it:

- **`-R`** makes the copy a replica. It adds the file `standby.signal`, which says "replay for ever" (chapter 17's
  `recovery.signal` said "replay up to the target"), and writes the connection to the primary, `primary_conninfo`, into
  `postgresql.auto.conf`.
- **`-C -S name`** also creates a replication slot with that name on the primary and writes it into the replica's
  configuration. With a slot, the primary keeps its WAL until the replica has received it, so the replica can be
  switched off for a while and still catch up.
:::

:::step{type=try title="A practice replica"}
Build a throw-away replica first, without a slot, in `/tmp`, on port **5434**. In this chapter a second Postgres runs on
**your** machine, so see first whether chapter 17 left something there: a recovered server on port 5433, the archive, or its
big folders. (Gridpay's own server is on another machine; these lines do not touch it.)

```bash run
pkill -INT -x postgres; pkill -x pg_receivewal; sleep 1
pg_isready -h 127.0.0.1 -p 5433
du -sh /workspace /tmp 2> /dev/null
```

```text
127.0.0.1:5433 - no response
324K	/workspace
16K	/tmp
```

"No response" is the good answer here: the port is free. And your folders are small. If `/workspace` or `/tmp` shows 100M or
more, the backups of chapters 16 and 17 are still there. They belong to a database that has been built again since then, so
nobody needs them, and `/workspace` may hold 500 MB at most (chapter 17). Delete them:

```bash
rm -rf /workspace/16-backups/*.dump /workspace/17-pitr/base /workspace/17-pitr/wal /tmp/restore /tmp/drill
```

(Still more than 100M? `du -sh /workspace/*/* | sort -h | tail -3` names the biggest three.)

Now the copy, and a look at what `-R` added:

```bash run
pg_basebackup -D /tmp/practice-replica -R -X stream -c fast
ls /tmp/practice-replica/*.signal
grep -v '^#' /tmp/practice-replica/postgresql.auto.conf | fold -w 110
```

```text
/tmp/practice-replica/standby.signal
primary_conninfo = 'user=postgres password=labpass channel_binding=prefer host=db port=5432 sslmode=prefer ssl
negotiation=postgres sslcompression=0 sslcertmode=allow sslsni=1 ssl_min_protocol_version=TLSv1.2 gssencmode=p
refer krbsrvname=postgres gssdelegation=0 target_session_attrs=any load_balance_hosts=disable dbname=gridpay'
```

The password is there in plain text. On a real server, use a role made for replication, and a `.pgpass` file that only
the server's user can read. Start it, and read its log:

```bash run
pg_ctl -D /tmp/practice-replica -o "-p 5434 -c unix_socket_directories=/tmp" -l /tmp/practice.log -w start
sleep 1
grep -E "standby|consistent|ready|streaming" /tmp/practice.log | cut -d' ' -f5-
```

```text
waiting for server to start.... done
server started
LOG:  entering standby mode
LOG:  consistent recovery state reached at 0/0F000128
LOG:  database system is ready to accept read-only connections
LOG:  started streaming WAL from primary at 0/10000000 on timeline 1
```

It starts like chapter 17's copy, but there is no target and no end: after the last line it goes on replaying whatever
the primary writes. Queries work on it, writes do not:

```bash run
PGHOST=127.0.0.1 PGPORT=5434 psql -c "SELECT pg_is_in_recovery(), count(*) FROM recharges" -c "INSERT INTO circles VALUES (6, 'Solapur')"
```

```text
 pg_is_in_recovery |  count  
-------------------+---------
 t                 | 1000000
(1 row)

ERROR:  cannot execute INSERT in a read-only transaction
```

A replica is always "in recovery", and a server in recovery takes no writes of its own. Put the practice away:

```bash run
pg_ctl -D /tmp/practice-replica -m fast stop
rm -r /tmp/practice-replica
```

```text
waiting for server to shut down.... done
server stopped
```

(This lab's machine uses the same operating system and C library as the database server, on purpose. A physical copy
on a machine whose C library sorts text differently would warn about a "collation version mismatch", and text indexes
could be subtly wrong. Replicas must match their primary's platform.)
:::

:::step{type=task task=replica_query title="Your turn: a replica on port 5433" file="18-replication/README.md" line="6-7"}
Build the replica that finance will use. Work in `/workspace/18-replication`:

| What | How it must be |
|---|---|
| The data folder | `/tmp/replica`, prepared as a replica (it is a copy of the whole server, and it grows with every change: too big for `/workspace`) |
| The slot | a replication slot on the primary named `reports_replica`, used by the replica |
| The server | running on port **5433**, with its log in `replica.log` |

When it runs, ask it, and see a new recharge arrive. The first line writes to the primary, the second reads from the
replica:

```bash run
psql -c "INSERT INTO recharges (meter_id, amount_paise, channel, status, created_at) VALUES (11, 50000, 'upi', 'success', now()) RETURNING id"
sleep 0.5
PGHOST=127.0.0.1 PGPORT=5433 psql -c "SELECT pg_is_in_recovery(), id, meter_id, amount_paise, created_at FROM recharges ORDER BY id DESC LIMIT 1"
```

```text
   id    
---------
 1000001
(1 row)

INSERT 0 1
 pg_is_in_recovery |   id    | meter_id | amount_paise |          created_at           
-------------------+---------+----------+--------------+-------------------------------
 t                 | 1000001 |       11 |        50000 | 2026-12-24 01:49:01.525697+00
(1 row)
```

Three situations you may meet:

- **After a break** the replica is stopped, because your machine was. Start it again with the same line. The slot kept
  the WAL, and the replica catches up by itself.
- **A second try**: `pg_basebackup` refuses a folder that is not empty, and says `replication slot "reports_replica"
  already exists` if the slot is there from the first try.
- **You come back from another chapter**: Gridpay's database was built again, and an old replica follows a slot that is gone.

In the last two, start afresh (complaints about things that do not exist are fine here):

```bash
cd /workspace/18-replication
pg_ctl -D /tmp/replica -m fast stop
psql -c "SELECT pg_drop_replication_slot('reports_replica')"
rm -rf /tmp/replica
```

Press **Check**. It looks for the slot, makes a small write on the primary and waits for your replica to replay it.
:::

:::step{type=try title="How far behind?" file="18-replication/lag.sql" lines="2-5"}
On the primary, **`pg_stat_replication`** has one row per connected replica. `lag.sql` reads it. Run it right after a
change:

```bash run
cd /workspace/18-replication
psql -q -c "UPDATE circles SET name = name"
psql -f lag.sql
```

```text
 application_name |   state   | behind  |    write_lag    |    flush_lag    |   replay_lag    
------------------+-----------+---------+-----------------+-----------------+-----------------
 walreceiver      | streaming | 0 bytes | 00:00:00.002539 | 00:00:00.008434 | 00:00:00.008491
(1 row)
```

- `behind`: how much WAL the replica has not replayed yet, `pg_current_wal_lsn()` minus `replay_lsn`.
- `write_lag`, `flush_lag`, `replay_lag`: how long after the primary the replica had the last change written, flushed to
  disk, and replayed. A query on the replica sees a change only when it is replayed.
- When nothing happens on the primary for a few seconds, the three columns become empty: there is nothing left to
  measure.

Now give it work. A big `UPDATE` changes half a million recharges, and every half second you ask how far behind the
replica is:

```bash run
( psql -q -c "UPDATE recharges SET status = status WHERE id <= 500000" &
  for i in $(seq 12); do
    psql -At -F ' | ' -c "SELECT to_char(clock_timestamp(), 'HH24:MI:SS.MS'), pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)), replay_lag FROM pg_stat_replication"
    sleep 0.5
  done; wait )
```

```text
01:49:05.420 | 0 bytes | 00:00:00.008491
01:49:05.950 | 10208 kB | 00:00:00.19602
01:49:06.477 | 8192 kB | 00:00:00.099928
01:49:07.000 | 21 MB | 00:00:00.929447
01:49:07.516 | 20 MB | 00:00:00.664487
01:49:08.031 | 32 MB | 00:00:01.123271
01:49:08.549 | 24 MB | 00:00:00.678165
01:49:09.075 | 28 MB | 00:00:00.807963
01:49:09.620 | 36 MB | 00:00:00.607541
01:49:10.135 | 20 MB | 00:00:00.657122
01:49:10.649 | 26 MB | 00:00:00.665321
01:49:11.169 | 0 bytes | 00:00:00.375168
```

Many megabytes behind for a few seconds, then caught up. On a busy day this decides whether a report on the replica sees
the last minutes. Replicas are **eventually** consistent: a recharge that committed on the primary may not be visible on
the replica for a few milliseconds, or longer under load.
:::

:::step{type=try title="Reading your own write"}
A consumer recharges, and the app then shows the balance, read from the replica. If the replica is a moment behind,
the consumer sees the old balance and calls support. Two answers are old: read such pages from the primary, or make each
commit wait for the replica (`synchronous_commit = remote_apply` with a synchronous replica, chapter 3), which slows
down every commit.

Postgres 19 adds a third: the reader waits. Every write ends at a position in the WAL. The app remembers it, and asks the
replica to wait until it has replayed that far:

```bash run
LSN=$(psql -qAt -c "UPDATE wallets SET balance_paise = balance_paise + 50000 WHERE meter_id = 11" -c "SELECT pg_current_wal_insert_lsn()")
echo "the recharge ends at $LSN"
PGHOST=127.0.0.1 PGPORT=5433 psql -c "WAIT FOR LSN '$LSN' WITH (TIMEOUT '2s')" -c "SELECT meter_id, balance_paise FROM wallets WHERE meter_id = 11"
```

```text
the recharge ends at 0/1C48BB40
 status  
---------
 success
(1 row)

 meter_id | balance_paise 
----------+---------------
       11 |         53902
(1 row)
```

`success` means that everything up to that position is visible now, so the second query sees the new balance for sure.
If the replica does not get there within the timeout, `WAIT` ends with an error, and the app can ask the primary
instead. Only this one reader waits; all the others go on.
:::

:::step{type=try title="A report gets cancelled" file="18-replication/long-report.sh"}
Now the error everyone meets once. `long-report.sh` runs a report on the replica, in one `REPEATABLE READ` transaction:
it adds up all wallets, works for 15 seconds, and adds them up again. Meanwhile the primary changes every wallet and
vacuums the table, as autovacuum would.

VACUUM removes the old row versions (chapter 14), and that removal travels to the replica in the WAL. But the report
there still needs those versions. The replica must choose: pause the replay (and fall behind), or cancel the report. It
waits as long as `max_standby_streaming_delay` says, 30 seconds by default, then cancels. Make it five, so that you do
not wait so long. `ALTER SYSTEM` is allowed on a replica: it writes the replica's own `postgresql.auto.conf`, not a table:

```bash run
PGHOST=127.0.0.1 PGPORT=5433 psql -c "ALTER SYSTEM SET max_standby_streaming_delay = '5s'" -c "SELECT pg_reload_conf()"
PGHOST=127.0.0.1 PGPORT=5433 psql -c "SHOW max_standby_streaming_delay"
```

```text
ALTER SYSTEM
 pg_reload_conf 
----------------
 t
(1 row)

 max_standby_streaming_delay 
-----------------------------
 5s
(1 row)
```

```bash run
cd /workspace/18-replication
bash long-report.sh
```

```text
replica: first sum   3747367905 paise
primary: every wallet changes, then VACUUM
tuples: 50000 removed, 50000 remain, 0 are dead but not yet removable
removable cutoff: 740, which was 0 XIDs old when operation ended
ERROR:  canceling statement due to conflict with recovery
DETAIL:  User query might have needed to see row versions that must be removed.
replica: the report was CANCELLED after 9 s
```

Two seconds in, the primary vacuumed: `50000 removed`, because no query **on the primary** needed them. Five seconds
later the replica gave up waiting and cancelled the report: "conflict with recovery". Nothing is wrong with the query.
Started again, it can meet the same fate.

The fix most teams choose is **`hot_standby_feedback = on`** on the replica: it tells the primary the oldest
transaction its queries still need, and the primary's VACUUM keeps those versions, exactly as if the report ran on the
primary.
:::

:::step{type=predict title="Guess first"}
:::question
Instead of `hot_standby_feedback`, someone sets `max_standby_streaming_delay = -1` (wait for ever) on the replica. What
happens during a long report?
:::
- [x] The report survives, and the replica falls behind until it ends
- [ ] The report survives, and the primary holds back its commits until it ends
- [ ] The report is cancelled at once, because a negative delay means no waiting
:::explain
Either the primary keeps old rows (feedback), or the replica pauses replay (delay), or the query is cancelled. A
replica meant only for long reports may accept delay; one meant for failover should not fall behind.
:::
:::

:::step{type=task task=standby_feedback title="Your turn: no more cancelled reports" file="18-replication/README.md" line="9-10"}
Let the replica tell the primary what its queries still need. When you are done:

- `hot_standby_feedback` is `on` **on the replica** (port 5433), in a new session too;
- on the primary, the slot `reports_replica` has an `xmin`: the oldest transaction the replica needs.

You changed another setting of the replica in the step before. The same way works here.

Two usual slips: **forgetting the reload** (the file says `on`, the server still runs with `off`), and **changing the
primary instead** (your terminal's psql goes there unless you say otherwise; on a primary the setting does nothing).

Then run the same report again:

```bash run
cd /workspace/18-replication
bash long-report.sh
```

```text
replica: first sum   3747367905 paise
primary: every wallet changes, then VACUUM
tuples: 0 removed, 100000 remain, 50000 are dead but not yet removable
removable cutoff: 749, which was 1 XIDs old when operation ended
replica: 15 s of work
replica: second sum  3747367905 paise
replica: the report FINISHED after 15 s
```

It finished, and both sums agree. Look at the primary's line now: `0 removed`, and 50,000 `dead but not yet removable`.
That is the price, which you know from chapter 14. The replica's needs arrive through the slot, and when the report is
over, the next VACUUM can clean up:

```bash run
sleep 11
psql -c "SELECT slot_name, active, xmin, age(xmin) FROM pg_replication_slots"
psql -c "VACUUM (VERBOSE) wallets" 2>&1 | grep -E "^tuples:|^removable cutoff"
```

```text
    slot_name    | active | xmin | age 
-----------------+--------+------+-----
 reports_replica | t      |  751 |   0
(1 row)

tuples: 50000 removed, 50000 remain, 0 are dead but not yet removable
removable cutoff: 751, which was 0 XIDs old when operation ended
```

(`sleep 11` because the replica reports its `xmin` every ten seconds. If your line says `0 removed` and `0 are dead`, autovacuum
came first; it looks once a minute.) A replica with a three-hour report holds the
primary's vacuum back for three hours. Watch the slot's `xmin` age as you watched `backend_xmin` in chapter 14.

Press **Check**.
:::

:::step{type=try title="The primary dies: a failover by hand"}
A replica is also the fastest way back when the primary is lost. You cannot pull the plug of Gridpay's primary, because it is
another machine. So practise on two small servers of your own, in `/tmp`: **A**, the primary, on port 5441, and **B**, its
replica, on 5442. `initdb` makes a new, empty server (chapter 4), and `wal_keep_size` tells it to keep its last 64 MB of WAL,
which we shall need at the end:

```bash run
( export PGHOST=127.0.0.1 PGDATABASE=postgres
  initdb -D /tmp/a -U postgres -A trust -c unix_socket_directories=/tmp -c wal_keep_size=64MB > /dev/null
  pg_ctl -D /tmp/a -o "-p 5441" -l /tmp/a.log -w start
  psql -p 5441 -c "CREATE TABLE payments (id int PRIMARY KEY, paise int)" -c "INSERT INTO payments VALUES (1, 50000)"
  pg_basebackup -p 5441 -D /tmp/b -R -c fast
  pg_ctl -D /tmp/b -o "-p 5442" -l /tmp/b.log -w start
  psql -p 5442 -c "SELECT pg_is_in_recovery(), * FROM payments" )
```

```text
waiting for server to start.... done
server started
CREATE TABLE
INSERT 0 1
waiting for server to start.... done
server started
 pg_is_in_recovery | id | paise 
-------------------+----+-------
 t                 |  1 | 50000
(1 row)
```

(The round brackets keep the two `export` settings inside this block, so that your own psql still goes to gridpay. If you ever
want to begin this drill again, stop both servers with `pg_ctl -D /tmp/a -m immediate stop` and the same for `/tmp/b`, and
delete the two folders.)

**Now A dies.** `-m immediate` stops a server without any goodbye, like a power cut. The app should not have to know which machine
is the primary: its connection string names both servers, and `target_session_attrs=read-write` picks the one that takes writes.
The app tries before the failover, somebody promotes B, and the app tries again:

```bash run
( export PGHOST=127.0.0.1 PGDATABASE=postgres
  APP="host=127.0.0.1,127.0.0.1 port=5441,5442 target_session_attrs=read-write"
  pg_ctl -D /tmp/a -m immediate stop
  psql "$APP" -c "INSERT INTO payments VALUES (2, 70000)"
  psql -p 5442 -c "SELECT pg_promote()"
  psql "$APP" -c "INSERT INTO payments VALUES (2, 70000)" -c "SELECT * FROM payments" )
```

```text
waiting for server to shut down.... done
server stopped
psql: error: connection to server at "127.0.0.1", port 5441 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?
connection to server at "127.0.0.1", port 5442 failed: session is read-only
 pg_promote 
------------
 t
(1 row)

INSERT 0 1
 id | paise 
----+-------
  1 | 50000
  2 | 70000
(2 rows)
```

For a moment the app had no server: A was gone, and B said `session is read-only`. `pg_promote()` ended B's recovery and opened a new
timeline (chapter 17), and from then on B is the primary. The app found it without a change. What can be lost in such a night are
the last commits that A had not sent to B yet. Synchronous replication (chapter 3) closes that gap, and costs time at every commit.

**Then A comes back.** Somebody repairs its power supply, and it starts as what it was, a primary:

```bash run
( export PGHOST=127.0.0.1 PGDATABASE=postgres
  pg_ctl -D /tmp/a -o "-p 5441" -l /tmp/a.log -w start
  psql -p 5441 -c "INSERT INTO payments VALUES (2, 20000)" -c "SELECT pg_is_in_recovery(), * FROM payments"
  psql -p 5442 -c "SELECT pg_is_in_recovery(), * FROM payments" )
```

```text
waiting for server to start.... done
server started
INSERT 0 1
 pg_is_in_recovery | id | paise 
-------------------+----+-------
 f                 |  1 | 50000
 f                 |  2 | 20000
(2 rows)

 pg_is_in_recovery | id | paise 
-------------------+----+-------
 f                 |  1 | 50000
 f                 |  2 | 70000
(2 rows)
```

Two primaries, and payment 2 is two different payments. This is **split brain**, and no command mends it: people compare the rows
by hand. So the first rule of every failover is: **before you promote, make sure that the old primary is dead and stays dead** (its
power off, or its address taken away). It may come back only as a replica of the new one.

`pg_rewind` prepares it for that, without a whole new copy. It finds the point where the two histories part, and takes every block
that A has changed since then from B:

```bash run
( export PGHOST=127.0.0.1 PGDATABASE=postgres
  pg_ctl -D /tmp/a -m fast stop
  pg_rewind --target-pgdata=/tmp/a --source-server="host=127.0.0.1 port=5442" --write-recovery-conf
  pg_ctl -D /tmp/a -o "-p 5441" -l /tmp/a.log -w start
  sleep 1
  psql -p 5441 -c "SELECT pg_is_in_recovery(), * FROM payments"
  psql -p 5442 -c "SELECT application_name, state FROM pg_stat_replication"
  pg_ctl -D /tmp/a -m fast stop > /dev/null; pg_ctl -D /tmp/b -m fast stop > /dev/null
  rm -r /tmp/a /tmp/b )
```

```text
waiting for server to shut down.... done
server stopped
pg_rewind: servers diverged at WAL location 0/03000000 on timeline 1
pg_rewind: rewinding from last common checkpoint at 0/02000080 on timeline 1
pg_rewind: Done!
waiting for server to start.... done
server started
 pg_is_in_recovery | id | paise 
-------------------+----+-------
 t                 |  1 | 50000
 t                 |  2 | 70000
(2 rows)

 application_name |   state   
------------------+-----------
 walreceiver      | streaming
(1 row)
```

A is in recovery again, it has B's payment 2, and B streams to it: the roles are swapped. A's own payment 2, the ₹200, is gone:
`pg_rewind` throws away what the old primary wrote alone, so save such rows before you run it.

It needs two things. Data checksums, which `initdb` switches on by default since version 18 (or the setting `wal_log_hints`). And
A's own WAL, back to the last checkpoint before the split: that is why we set `wal_keep_size`. Without it, the same command ended
with `could not open file "/tmp/a/pg_wal/000000010000000000000002": No such file or directory`, and then only a new base backup
helps.

A failover is these four steps, whoever does them: be sure that the primary is dead, promote the replica that has received the most,
let the app find it, and bring the old one back as a replica.
:::

:::step{type=history title="From log shipping to streaming"}
:::timeline
- **2006** Warm standby (PostgreSQL 8.2): archived WAL files are shipped to a second server that replays them, one 16 MB file at a time, and that cannot be queried.
- **2010** PostgreSQL 9.0 adds streaming replication and hot standby: replicas a few milliseconds behind, open for reads.
- **2011** PostgreSQL 9.1 adds synchronous replication: a commit waits until a replica has it too.
- **2017** PostgreSQL 10 adds logical replication: tables, not whole servers, even across major versions.
- **2019** PostgreSQL 12 adds `pg_promote()`, and replica settings move into postgresql.conf.
- **2026** PostgreSQL 19 adds `WAIT FOR LSN`: a reader on a replica can wait for its own write.
:::

Postgres itself does not decide when to fail over. Tools such as Patroni (from Zalando, 2015) do the four steps of the failover
without a person. The primary has to renew a lock every few seconds, in a small store that all the servers share (etcd, for example).
If it cannot, it stops taking writes, and only the replica that gets the lock is promoted. That is how they keep split brain out.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A consumer recharges, and the app immediately shows their balance from the replica. Sometimes it shows the old balance.
Why?
:::
- [ ] The replica rolled the recharge back, because it takes no writes
- [x] The replica had not replayed the commit yet
- [ ] The replica shows new rows only after its next checkpoint
:::explain
Replication is asynchronous: the replica replays the commit a few milliseconds later, or more under load. Read your own
writes from the primary, or wait on the replica for the write's position; use replicas for reports and for pages where a
little delay is acceptable.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The replica's machine is switched off for a week. Its slot stays on the primary. What happens?
:::
- [ ] The primary drops the slot after a day, and the replica must be built again
- [x] The primary keeps all the WAL of that week, and its disk can fill up
- [ ] The primary stops taking writes at once, until the replica is back
:::explain
A slot is a promise to keep WAL, and by default nothing limits it. If feedback was on, its `xmin` holds back vacuum
too. Monitor slots (`pg_replication_slots`: active, restart_lsn, xmin) and drop the ones you no longer need.
`max_slot_wal_keep_size` caps how much WAL one slot may hold.
:::
:::

:::step{type=deep-dive title="Go deeper: locks, and single tables"}
**Feedback does not help with locks.** An `ALTER TABLE`, `DROP` or `TRUNCATE` on the primary takes an ACCESS EXCLUSIVE lock
(chapter 12), and the replica must take the same lock when it replays it. A query that reads the table there is in the
way, whatever `hot_standby_feedback` says. Try it with a bare lock, held for a moment only:

```bash run
( PGHOST=127.0.0.1 PGPORT=5433 psql -q -c "BEGIN" -c "SELECT count(*) FROM circles" -c "SELECT pg_sleep(12)" &
  sleep 1; psql -c "BEGIN" -c "LOCK TABLE circles IN ACCESS EXCLUSIVE MODE" -c "COMMIT"; wait )
```

```text
 count 
-------
     5
(1 row)

BEGIN
LOCK TABLE
COMMIT
ERROR:  canceling statement due to conflict with recovery
DETAIL:  User was holding a relation lock for too long.
```

So plan schema changes for a time without long reports, on the replica too.

**Logical replication: tables instead of a server.** A streaming replica is a copy of the whole server, byte for byte: read-only, and
of the same major version. Logical replication sends the *rows* that change in the tables you choose. The other side is an ordinary
server that takes writes of its own, and it may be of another version. The sender makes a **publication**, the receiver a
**subscription** to it, which copies the rows that are there and then follows. Here a small server of your own follows Gridpay's
list of circle offices:

```bash run
( export PGHOST=127.0.0.1 PGPORT=5443 PGDATABASE=postgres
  GRIDPAY="host=db port=5432 dbname=gridpay user=postgres password=labpass"
  initdb -D /tmp/own -U postgres -A trust > /dev/null
  pg_ctl -D /tmp/own -o "-p 5443 -c unix_socket_directories=/tmp" -l /tmp/own.log -w start > /dev/null
  psql "$GRIDPAY" -c "CREATE PUBLICATION offices FOR TABLE circles"
  pg_dump "$GRIDPAY" --schema-only --no-privileges --table=circles | psql -q -o /dev/null
  psql -c "CREATE SUBSCRIPTION offices CONNECTION '$GRIDPAY' PUBLICATION offices"
  sleep 2
  psql "$GRIDPAY" -c "INSERT INTO circles VALUES (6, 'Solapur')"
  sleep 1
  psql -c "SELECT * FROM circles ORDER BY id"
  psql -c "DROP SUBSCRIPTION offices"
  psql "$GRIDPAY" -c "DROP PUBLICATION offices" -c "DELETE FROM circles WHERE id = 6"
  pg_ctl -D /tmp/own -m fast stop > /dev/null; rm -r /tmp/own )
```

```text
CREATE PUBLICATION
NOTICE:  created replication slot "offices" on publisher
CREATE SUBSCRIPTION
INSERT 0 1
 id |    name    
----+------------
  1 | Pune Urban
  2 | Pune Rural
  3 | Satara
  4 | Kolhapur
  5 | Sangli
  6 | Solapur
(6 rows)

NOTICE:  dropped replication slot "offices" on publisher
DROP SUBSCRIPTION
DROP PUBLICATION
DELETE 1
```

The five offices were copied at the start, and the sixth arrived on its own. Teams use this to feed one table into another system, and
to move to a new major version almost without a pause (chapter 20). What it does not carry: table definitions (an `ALTER TABLE` must
be run on both sides), and, unless you publish them too, the counters behind `id` columns. If the sender is Postgres 18 or older, it
first needs `wal_level = logical` in its settings, and a restart. Version 19 switches that on by itself when the first subscription
comes.

**Cascading replicas.** A replica can feed other replicas, sparing the primary's network.

**Delayed replicas.** `recovery_min_apply_delay = '1h'` keeps a replica an hour behind on purpose: a live safety net
against chapter 17's DELETE, ready in minutes.

**Monitoring.** On the primary: `pg_stat_replication` (lag), `pg_replication_slots` (WAL kept, xmin). On the replica:
`pg_stat_wal_receiver` and `pg_last_xact_replay_timestamp()` (the commit time of the last replayed transaction).
:::

:::step{type=try title="Put the replica away"}
Both tasks green, and done with trying things out? Press Check first, because it looks for a running replica. Then stop the replica,
drop its slot (a slot whose replica never comes back keeps WAL on the primary for ever), and delete the copy: the next chapter
builds Gridpay's database again, and a replica of a server that is gone is of no use.

```bash
cd /workspace/18-replication
pg_ctl -D /tmp/replica -m fast stop
psql -c "SELECT pg_drop_replication_slot('reports_replica')"
du -sh /tmp/replica
rm -r /tmp/replica
```
:::

:::step{type=recap}
You can now:

- build a streaming replica with `pg_basebackup -R` and a slot, start it, and query it read-only;
- read replication lag in `pg_stat_replication`, and explain why replicas are eventually consistent;
- let a reader wait for its own write with `WAIT FOR LSN`;
- explain conflicts with recovery, and choose between `hot_standby_feedback`, delay, and cancelled queries;
- watch slots: the WAL they keep and the xmin they hold;
- fail over by hand: promote the replica, let the app find it, bring the old primary back with `pg_rewind`, and say how two
  primaries (split brain) happen and are prevented;
- publish one table to another server with logical replication.

Next, chapter 19: who may see what.
:::
