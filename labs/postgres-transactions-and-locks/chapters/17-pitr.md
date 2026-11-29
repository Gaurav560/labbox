:::step{type=story title="02:13: DELETE 50000"}
Wednesday, 02:13. A support engineer fixes one meter's wallet with the support tool's "bulk fix". The tool builds a
`DELETE FROM wallets WHERE ...`, and tonight, through a bug in its new version, the `WHERE` is empty. Postgres answers
as it should:

```text
DELETE 50000
```

Every wallet of every meter, gone, and committed. Fifty thousand prepaid balances: money people paid for.

Last night's dump (chapter 16) is 24 hours old: restoring it would lose every recharge since 01:00. Nandini, on the
phone at 02:20: "We don't need last night. We need **02:12**. Tell me you set up the WAL archive this afternoon."
You did. That is tonight's first task, done before the accident, because point-in-time recovery only works if it was
prepared in advance.

:::mission
Start a continuous WAL archive and take a base backup; then, after the accident, recover a copy of Gridpay to the
second before the DELETE and put every wallet back.
:::
:::

:::step{type=concept title="Base backup plus WAL: any moment in time"}
Chapter 3: every change is written to the WAL before anywhere else, and a crash is recovered by replaying the WAL from
the last checkpoint. **Point-in-time recovery (PITR)** uses the same machinery deliberately:

1. A **base backup**: a copy of the server's data files, taken while it runs (`pg_basebackup`). On its own it is
   inconsistent (files copied at slightly different moments), which is fine: replaying WAL fixes that, as after a
   crash.
2. A **WAL archive**: every WAL segment, kept somewhere safe, from the base backup onwards.
3. To recover: start a new server from a copy of the base backup, give it the archive, and tell it **where to stop**:
   a time, a transaction id, or an LSN. It replays every change up to that point and no further.

:::diagram{name="pg-pitr"}
Base backup, WAL archive, a second server that replays the archive and stops just before the DELETE, and the wallets copied back.
:::

There are two ways to fill the archive. On a server you manage, `archive_mode = on` with an `archive_command` that
copies each finished segment away (a restart is needed to turn it on). Or, from another machine, **`pg_receivewal`**,
which connects like a replica (chapter 18) and streams WAL into a folder as it is written. You will use
`pg_receivewal`, from your machine, into `17-pitr/wal/`.

A **replication slot** makes the server keep WAL until the slot's consumer has received it, so a pause in
`pg_receivewal` cannot leave a gap in the archive. (The price: a slot whose consumer is gone keeps WAL for ever and fills
the disk, chapter 14's deep dive. Drop slots you no longer use.)

Both tools connect with the replication protocol, which the server's `pg_hba.conf` must allow; the chapter's setup
added that line for your machine (chapter 19 explains `pg_hba.conf`).
:::

:::step{type=task task=archive_on title="Your turn: archive, then base backup" file="17-pitr/README.md" line="5-6"}
Start the WAL archive and take a base backup, from the `17-pitr` folder.

Step by step:

1. `mkdir -p wal`
2. Create a slot: `pg_receivewal -D wal --slot=pitr --create-slot`
3. Start the archive in the background, so it keeps running after this command:
   `setsid nohup pg_receivewal -D wal --slot=pitr > receivewal.log 2>&1 < /dev/null &`
4. Take the base backup: `pg_basebackup -D base -X stream -c fast` (`-X stream` also copies the WAL needed during the
   copy; `-c fast` asks for an immediate checkpoint instead of waiting for the next one). Captured: 0.17 s, 79 MB.
5. Look at them from the server's side:

```text
gridpay=# SELECT application_name, state, sent_lsn, write_lsn, flush_lsn FROM pg_stat_replication;
 application_name |   state   |  sent_lsn  | write_lsn  | flush_lsn
------------------+-----------+------------+------------+------------
 pg_receivewal    | streaming | 3/D0000000 | 3/CE000000 | 3/CE000000
gridpay=# SELECT slot_name, slot_type, active, restart_lsn FROM pg_replication_slots;
 slot_name | slot_type | active | restart_lsn
-----------+-----------+--------+-------------
 pitr      | physical  | t      | 3/CE000000
```

`ls base` shows a whole data folder: `PG_VERSION`, `base/` (the databases), `pg_wal/`, `postgresql.conf`, and
`backup_label`, which tells a server starting from it where replay must begin.

Press **Check** before you go on. Only then run the night.
:::

:::step{type=concept title="The accident, and finding the moment"}
`night.sql` replays tonight: some recharges at 02:10, the support tool's log line, two seconds, then its DELETE.
Captured:

```text
 id |              at               |     action      | wallets | wallets_total
----+-------------------------------+-----------------+---------+---------------
  1 | 2026-11-29 13:22:42.255371+00 | before bulk fix |   50000 |    3747567905
  2 | 2026-11-29 13:22:44.278915+00 | bulk fix done   |       0 |
```

(The lab's clock is the real one, in UTC; your times will be today's.) The target is any moment after the last good
change and before the DELETE's **commit**: here, `13:22:43+00`. In a real incident you find it from the application's
logs, or read the WAL itself (chapter 3's `pg_waldump` shows each transaction's commit time).

One more step before recovering: the DELETE's WAL must be in the archive. `pg_receivewal` writes the segment it is
receiving as `...partial`; `SELECT pg_switch_wal();` closes the current segment, so it is complete in `wal/`.
:::

:::step{type=concept title="Recovering a copy"}
Never recover over the damaged server: recover a **copy** next to it, take what you need, and keep the damaged one as
evidence until you are sure. From `17-pitr`:

```bash
cp -a base restore
cat >> restore/postgresql.auto.conf <<EOF
restore_command = 'cp /workspace/17-pitr/wal/%f %p'
recovery_target_time = '2026-11-29 13:22:43+00'
recovery_target_action = 'promote'
EOF
touch restore/recovery.signal
pg_ctl -D restore -o "-p 5433 -c unix_socket_directories=/tmp" -l restore.log -w start
```

- `restore_command` tells the server how to fetch a WAL segment: `%f` is its file name, `%p` where to put it.
- `recovery_target_time` is where to stop; `recovery_target_action = 'promote'` makes the copy a normal, writable
  server once it gets there.
- `recovery.signal` (an empty file) says "recover from the archive" when the server starts.
- `pg_ctl` starts a second Postgres on **your** machine, on port 5433 (the copied configuration says 5432, and `-o`
  overrides it), writing its log to `restore.log`.

The log tells the story:

```text
LOG:  starting backup recovery with redo LSN 3/D7000028, checkpoint LSN 3/D7000080, on timeline ID 1
LOG:  restored log file "0000000100000003000000D7" from archive
LOG:  starting point-in-time recovery to 2026-11-29 13:22:43+00
LOG:  redo starts at 3/D7000028
LOG:  restored log file "0000000100000003000000D8" from archive
LOG:  consistent recovery state reached at 3/D7000128
LOG:  recovery stopping before commit of transaction 477374, time 2026-11-29 13:22:44.267811+00
LOG:  selected new timeline ID: 2
LOG:  archive recovery complete
LOG:  database system is ready to accept connections
```

**"recovery stopping before commit of transaction 477374"**: the DELETE. Everything before it was replayed. "New
timeline 2" marks that this server's history now differs from the original's, so the two WAL histories never mix.

```text
$ PGHOST=127.0.0.1 PGPORT=5433 psql -c "SELECT count(*), sum(balance_paise) FROM wallets"
 count |    sum
-------+------------
 50000 | 3747567905
```

The same 3,747,567,905 paise the support tool logged before its fix.

When we first built this lab, its machine ran a different operating system from the database server, and connecting
to the recovered copy printed a warning worth knowing:

```text
WARNING:  database "gridpay" has a collation version mismatch
DETAIL:  The database was created using collation version 2.41, but the operating system provides version 2.39.
```

A physical backup carries the server's files, and text indexes are sorted by the operating system's C library. A
different library version may sort some text differently, so indexes on text columns could be subtly wrong. Your lab
machine now uses the same system as the server, so you will not see it; on real servers, restore physical backups on
the same operating system version, or rebuild the text indexes.
:::

:::step{type=predict title="Guess first"}
:::question
You set `recovery_target_time` to a moment **after** the DELETE's commit. What do you get?
:::
- [ ] The wallets, because the DELETE is skipped
- [x] An empty wallets table: recovery replays everything up to the target, the DELETE included
- [ ] An error
:::explain
A recovery target is a stopping point, not an undo. If you overshoot, remove `restore`, copy `base` again and recover
with an earlier target: the base backup and the archive are untouched, so you can try as often as you need.
:::
:::

:::step{type=task task=recover_point title="Your turn: recover, and put the wallets back" file="17-pitr/README.md" line="8-9"}
Run the accident, recover a copy to the moment before it, and copy the wallets back.

Step by step, from `17-pitr`:

1. `psql -f night.sql`, and note the `at` of `before bulk fix`.
2. `psql -c "SELECT pg_switch_wal()"`
3. The six lines of the step before, with your target: one second after `before bulk fix` (write it with `+00`).
4. `tail restore.log`, then `PGHOST=127.0.0.1 PGPORT=5433 psql -c "SELECT count(*), sum(balance_paise) FROM wallets"`:
   50,000 wallets and the logged total.
5. Copy them back into the damaged gridpay, whose wallets table is empty:
   `pg_dump -h 127.0.0.1 -p 5433 --data-only --table=wallets gridpay | psql gridpay`
6. `psql -c "SELECT count(*), sum(balance_paise) FROM wallets"` on gridpay: the same.
7. Tidy up for the next chapter: `pg_ctl -D restore -m fast stop` and `pkill -x pg_receivewal`.

The usual slips: **a target after the DELETE** (the copy has no wallets either), a target **without its time zone**
(read as the server's time zone, UTC, which happens to be right here, and wrong on a server in India time), and
**forgetting `pg_switch_wal()`** (the segment with the DELETE is still `.partial` and the archive has nothing past it,
so the copy stops with `FATAL: recovery ended before configured recovery target was reached`).

Press **Check**. It compares gridpay's wallets with the total the support tool logged.
:::

:::step{type=history title="Recovery to the second"}
:::timeline
- **2005** PostgreSQL 8.0 brings point-in-time recovery: `archive_command`, base backups, recovery targets.
- **2011** PostgreSQL 9.1 adds `pg_basebackup`, one command instead of a careful copy.
- **2014** PostgreSQL 9.4 adds replication slots, and `pg_receivexlog` (renamed `pg_receivewal` in 10) can use them.
- **2017** PostgreSQL 10 renames `pg_xlog` to `pg_wal`, after people deleted it, thinking "xlog" meant ordinary log files.
- **2024** PostgreSQL 17 adds incremental base backups (`pg_basebackup --incremental`, `pg_combinebackup`).
:::

Dedicated tools (pgBackRest, Barman, WAL-G) automate all of this: archive to cloud storage, take base backups on a
schedule, check them, expire old ones, and restore with one command. They do exactly what you did tonight, at scale.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your nightly dump runs at 01:00 and the WAL archive runs continuously. The DELETE happens at 02:13. What can you
recover?
:::
- [ ] Only 01:00, from the dump
- [x] Any moment up to 02:13, from the last base backup plus the archive
- [ ] Nothing: the DELETE is in the archive too
:::explain
The archive holds every change, the bad one included; the recovery target decides where replay stops. That is why
PITR brings the recovery point objective (chapter 16) down from a day to seconds.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why recover into a copy instead of the damaged server itself?
:::
- [ ] Postgres cannot recover a running server
- [x] So that nothing is lost if the target is wrong, the damaged server keeps everything written after the accident, and you copy back only what you need
- [ ] Copies are faster
:::explain
After 02:13, new recharges kept arriving on the primary. Recovering over it would lose them. Recovering a copy and
copying back only the wallets keeps both.
:::
:::

:::step{type=deep-dive title="Go deeper: targets and timelines"}
**Other targets.** `recovery_target_xid = '477374'` with `recovery_target_inclusive = false` stops just before one
transaction; `recovery_target_lsn` at one WAL position; `recovery_target_name` at a named point you created earlier
with `SELECT pg_create_restore_point('before migration');`, a good habit before risky changes.

**`recovery_target_action = 'pause'`** stops at the target in read-only mode, so you can look before deciding to promote
(`SELECT pg_wal_replay_resume();` goes on, `pg_promote()` finishes).

**Timelines.** Each recovery that promotes starts a new timeline (2, 3, ...). The archive keeps `.history` files that
say where each one branched off, so a later recovery can follow the right history.

**Test it.** As with dumps: restore from the archive regularly, to a scratch server, and measure how long replaying a
day of WAL takes. That number is your real recovery time.
:::

:::step{type=recap}
You can now:

- explain point-in-time recovery: a base backup plus a WAL archive, replayed to a target;
- archive WAL with `pg_receivewal` and a replication slot, and take a base backup with `pg_basebackup`;
- recover a copy with `restore_command`, `recovery_target_time`, `recovery.signal` and `pg_ctl`, and read its log;
- copy the lost data back to the damaged server, and know why you recover a copy;
- recognise a collation version mismatch after a physical restore on a different operating system.

Next, chapter 18: a replica for the reports.
:::
