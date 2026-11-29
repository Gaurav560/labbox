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

`pg_basebackup -R` prepares a data folder to be a replica: it adds `standby.signal` and writes the connection to the
primary (`primary_conninfo`) into `postgresql.auto.conf`. With `-C -S reports_replica` it also creates a replication
slot, so the primary keeps WAL until the replica has received it. Captured:

```text
$ pg_basebackup -D replica -R -X stream -c fast -C -S reports_replica
real	0m0.177s
$ cat replica/postgresql.auto.conf
primary_conninfo = 'user=postgres password=labpass channel_binding=prefer host=db port=5432 ... dbname=gridpay'
primary_slot_name = 'reports_replica'
$ pg_ctl -D replica -o "-p 5433 -c unix_socket_directories=/tmp" -l replica.log -w start
LOG:  entering standby mode
LOG:  consistent recovery state reached at 3/F0000128
LOG:  database system is ready to accept read-only connections
LOG:  started streaming WAL from primary at 3/F1000000 on timeline 1
```

On the replica, queries work and writes do not:

```text
$ PGHOST=127.0.0.1 PGPORT=5433 psql -c "SELECT pg_is_in_recovery(), count(*) FROM recharges"
 pg_is_in_recovery |  count
-------------------+---------
 t                 | 1000000
$ PGHOST=127.0.0.1 PGPORT=5433 psql -c "INSERT INTO circles VALUES (6, 'Solapur')"
ERROR:  cannot execute INSERT in a read-only transaction
```

(The password is in plain text in `primary_conninfo`: on a real server, use a dedicated replication role and a
`.pgpass` file readable only by the server.)

This lab's machine uses the same operating system and C library as the database server, on purpose: a physical copy
on a machine whose C library sorts text differently would warn about a "collation version mismatch", and text indexes
could be subtly wrong. Replicas must match their primary's platform.
:::

:::step{type=task task=replica_query title="Your turn: a replica on port 5433" file="18-replication/README.md" line="6-7"}
Build the replica, start it, and query it, from the `18-replication` folder.

Step by step:

1. Port 5433 must be free: if chapter 17's recovered server still runs, `pg_ctl -D ../17-pitr/restore -m fast stop`.
2. `pg_basebackup -D replica -R -X stream -c fast -C -S reports_replica`
3. `pg_ctl -D replica -o "-p 5433 -c unix_socket_directories=/tmp" -l replica.log -w start`, then `tail replica.log`.
4. `PGHOST=127.0.0.1 PGPORT=5433 psql -c "SELECT pg_is_in_recovery(), count(*) FROM recharges"`
5. Make a change on the primary (`psql -c "UPDATE circles SET name = name"`) and see it on the replica at once.

Press **Check**. It makes a small write on the primary and waits for your replica to replay it.
:::

:::step{type=concept title="How far behind?"}
On the primary, **`pg_stat_replication`** has one row per connected replica. `lag.sql` shows it:

```text
 application_name |   state   | behind  |    write_lag    |    flush_lag    |   replay_lag
------------------+-----------+---------+-----------------+-----------------+-----------------
 walreceiver      | streaming | 0 bytes | 00:00:00.007122 | 00:00:00.007122 | 00:00:00.050738
```

- `behind`: how much WAL the replica has not replayed yet, `pg_current_wal_lsn()` minus `replay_lsn`.
- `write_lag`, `flush_lag`, `replay_lag`: how long ago the replica had written, flushed and replayed what the primary
  had at that moment. Replay is last because applying changes is the slow part.

While a big `UPDATE` of half a million recharges ran, sampled every 0.7 s:

```text
13:28:30.9|10 MB|00:00:00.05898
13:28:31.6|0 bytes|00:00:00.050738
13:28:32.3|0 bytes|00:00:00.050738
```

10 MB behind for a moment, then caught up. Two details: the `_lag` columns keep their last value when nothing is
happening (they measure the last change, not "now"), and on a busy day lag is what decides whether a report on the
replica sees the last minutes. Replicas are **eventually** consistent: a recharge that committed on the primary may
not be visible on the replica for a few milliseconds, or longer under load.
:::

:::step{type=concept title="Conflicts with recovery"}
Now the error everyone meets once. On the replica, a long report runs in a `REPEATABLE READ` transaction. On the
primary, wallets are updated and vacuumed: VACUUM removes the old row versions (chapter 14). That removal travels to
the replica in the WAL. But the report on the replica still needs those versions. The replica must choose: pause
replay (and fall behind), or cancel the report. It waits `max_standby_streaming_delay` (30 s), then cancels:

```text
report on the replica after 33 s: ERROR canceling statement due to conflict with recovery
DETAIL:  User query might have needed to see row versions that must be removed.
```

The fix most teams choose is **`hot_standby_feedback = on`** on the replica: it tells the primary the oldest
transaction its queries still need, and the primary's VACUUM keeps those versions, exactly as if the report ran on the
primary. With it on, the same report:

```text
report on the replica finished after 40 s
```

and on the primary, the price, which you know from chapter 14:

```text
tuples: 0 removed, 100000 remain, 50000 are dead but not yet removable
removable cutoff: 477578, which was 2 XIDs old when operation ended
```

The feedback arrives through the slot: `pg_replication_slots` shows `xmin 477580` for `reports_replica`. A replica
with a three-hour report holds the primary's vacuum back for three hours. Watch the slot's `xmin` age as you watched
`backend_xmin` in chapter 14.
:::

:::step{type=predict title="Guess first"}
:::question
Instead of `hot_standby_feedback`, someone sets `max_standby_streaming_delay = -1` (wait for ever) on the replica. What
happens during a long report?
:::
- [ ] Nothing changes
- [x] The report survives, and the replica stops replaying until it ends: the replica falls behind the primary, maybe by hours
- [ ] The primary stops
:::explain
Either the primary keeps old rows (feedback), or the replica pauses replay (delay), or the query is cancelled. A
replica meant only for long reports may accept delay; one meant for failover should not fall behind.
:::
:::

:::step{type=task task=standby_feedback title="Your turn: no more cancelled reports" file="18-replication/README.md" line="9-10"}
Turn on `hot_standby_feedback` on the replica.

Step by step:

1. Connect to the **replica**: `PGHOST=127.0.0.1 PGPORT=5433 psql`
2. `ALTER SYSTEM SET hot_standby_feedback = on;` (ALTER SYSTEM is allowed on a replica: it writes the replica's own
   `postgresql.auto.conf`, not a table.)
3. `SELECT pg_reload_conf();` and, in a new session, `SHOW hot_standby_feedback;`
4. On the primary: `SELECT slot_name, active, xmin FROM pg_replication_slots;` shows an `xmin` for `reports_replica`
   within a few seconds.

The usual slip: **forgetting the reload**: the file says `on`, the server still runs with `off`. Check sees the
difference and says so.

Press **Check**.
:::

:::step{type=history title="From log shipping to streaming"}
:::timeline
- **2006** Warm standby (PostgreSQL 8.2): archived WAL files are shipped to a second server that replays them, one 16 MB file at a time, and that cannot be queried.
- **2010** PostgreSQL 9.0 adds streaming replication and hot standby: replicas a few milliseconds behind, open for reads.
- **2011** PostgreSQL 9.1 adds synchronous replication: a commit waits until a replica has it too.
- **2017** PostgreSQL 10 adds logical replication: tables, not whole servers, even across major versions.
- **2019** PostgreSQL 12 adds `pg_promote()`, and replica settings move into postgresql.conf.
:::

Postgres itself does not decide when to fail over. Tools such as Patroni (from Zalando, 2015) watch the primary, and
when it dies, promote the most caught-up replica and point the others at it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A consumer recharges, and the app immediately shows their balance from the replica. Sometimes it shows the old balance.
Why?
:::
- [ ] The replica is broken
- [x] Replication is asynchronous: the replica replays the commit a few milliseconds later, so a read right after a write may not see it yet
- [ ] The recharge failed
:::explain
Read your own writes from the primary; use replicas for reports and for pages where a little delay is acceptable.
`synchronous_commit = remote_apply` with a synchronous replica (chapter 3's deep dive) makes the commit wait for the
replica, at a cost on every commit.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The replica's machine is switched off for a week. Its slot stays on the primary. What happens?
:::
- [ ] Nothing
- [x] The primary keeps every WAL segment since the replica left, and the disk fills; its xmin also holds back vacuum if feedback was on
- [ ] The slot is dropped automatically
:::explain
Monitor slots (`pg_replication_slots`: active, restart_lsn, xmin) and drop the ones you no longer need.
`max_slot_wal_keep_size` caps how much WAL one slot may hold.
:::
:::

:::step{type=deep-dive title="Go deeper: failover and promotion"}
**Promotion.** `SELECT pg_promote();` on the replica (or `pg_ctl promote`) ends recovery: it becomes a primary on a new
timeline (chapter 17). The old primary must not come back as a primary too: two writable servers with the same
history ("split brain") is the failure every failover tool is built to prevent.

**pg_rewind** turns an old primary that diverged slightly into a replica of the new one, without a full copy.

**Cascading replicas.** A replica can feed other replicas, sparing the primary's network.

**Delayed replicas.** `recovery_min_apply_delay = '1h'` keeps a replica an hour behind on purpose: a live safety net
against chapter 17's DELETE, ready in minutes.

**Monitoring.** On the primary: `pg_stat_replication` (lag), `pg_replication_slots` (WAL kept, xmin). On the replica:
`pg_stat_wal_receiver` and `pg_last_xact_replay_timestamp()` (the commit time of the last replayed transaction).
:::

:::step{type=recap}
You can now:

- build a streaming replica with `pg_basebackup -R` and a slot, start it, and query it read-only;
- read replication lag in `pg_stat_replication`, and explain why replicas are eventually consistent;
- explain conflicts with recovery, and choose between `hot_standby_feedback`, delay, and cancelled queries;
- watch slots: the WAL they keep and the xmin they hold;
- describe promotion, split brain and the tools that manage failover.

Next, chapter 19: who may see what.
:::
