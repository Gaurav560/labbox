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
`pg_receivewal` cannot leave a gap in the archive. The price: a slot whose consumer never comes back keeps WAL for
ever, until the disk is full. (The setting `max_slot_wal_keep_size` puts a limit on it; by default there is none.) Drop
slots you no longer use.

Both tools connect with the replication protocol, which the server's `pg_hba.conf` must allow; the chapter's setup
added that line for your machine (chapter 19 explains `pg_hba.conf`).
:::

:::step{type=try title="Watch the WAL arrive"}
Try the first tool with practice names: a slot called `practice`, a folder in `/tmp`, and three seconds of streaming. In
the middle of them, `pg_switch_wal()` closes the current segment (chapter 3), and a small `UPDATE` writes into the next
one:

```bash run
mkdir -p /tmp/practice-wal
pg_receivewal --create-slot --slot=practice
( timeout 3 pg_receivewal -D /tmp/practice-wal --slot=practice --verbose & sleep 1.5
  psql -qAt -c "SELECT pg_switch_wal()" -c "UPDATE circles SET name = name"; wait )
ls -l /tmp/practice-wal
```

```text
pg_receivewal: starting log streaming at 0/06000000 (timeline 1)
0/062D2208
pg_receivewal: finished segment at 0/07000000 (timeline 1)
pg_receivewal: received interrupt signal, exiting
pg_receivewal: not renaming "000000010000000000000007.partial", segment is not complete
pg_receivewal: received interrupt signal, exiting
total 32768
-rw------- 1 learner learner 16777216 Dec 23 23:03 000000010000000000000006
-rw------- 1 learner learner 16777216 Dec 23 23:03 000000010000000000000007.partial
```

- `--create-slot` makes the slot and ends. It streams nothing: that is the second command's work.
- `-D` is the folder, `--slot` the slot to read through. `--verbose` prints what happens. `timeout 3` stops the program
  after three seconds; without it, `pg_receivewal` runs until someone stops it.
- **Two files.** The first segment is finished and has its final name. The second is being written: `.partial` says that
  it is not complete, and recovery will not look for a file with that name. So the last changes before an accident wait
  in a `.partial` file until their segment is closed.

The program has ended, and the slot is still there. See what it does now, then remove it:

```bash run
psql -c "SELECT slot_name, active, restart_lsn, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS kept FROM pg_replication_slots"
pg_receivewal --drop-slot --slot=practice
rm -r /tmp/practice-wal
```

```text
 slot_name | active | restart_lsn | kept  
-----------+--------+-------------+-------
 practice  | f      | 0/06000000  | 16 MB
(1 row)
```

`active` is `f`: nobody reads from it. `kept` is the WAL that the server must hold for it, and on a busy server that
number grows all night.
:::

:::step{type=try title="A program that outlives the terminal"}
The archive works only while `pg_receivewal` runs, so it must not depend on your terminal. The line below starts a small
clock in the background. It writes the time to a file every second, and ends by itself after 20 seconds:

```bash run
setsid nohup timeout 20 sh -c 'while sleep 1; do date +%T; done' > /tmp/clock.log 2>&1 < /dev/null &
sleep 3.5
cat /tmp/clock.log
```

```text
23:03:52
23:03:53
23:03:54
```

The first line returned at once, and the clock went on. Each piece around the program has one job:

| Piece | What it does |
|---|---|
| `&` at the end | the shell does not wait for the program |
| `setsid` | gives it a session of its own: closing the terminal ends the programs of the terminal's session, and this is not one of them |
| `nohup` | makes it ignore the "terminal is gone" signal (SIGHUP) |
| `> file 2>&1` | what it prints, errors included, goes to a file |
| `< /dev/null` | it has nothing to read from the terminal |

On a real server a systemd service does this work, and also starts the program again after a reboot.
:::

:::step{type=try title="A base backup, as one file"}
`pg_basebackup` copies the whole server: every database, the roles, the configuration. Here in the **tar** format,
compressed, which is good for storing or sending:

```bash run
time pg_basebackup -D /tmp/practice-base -F tar -z -X stream -c fast
ls -lh /tmp/practice-base
rm -r /tmp/practice-base
```

```text

real	0m5.702s
user	0m1.220s
sys	0m0.064s
total 11M
-rw------- 1 learner learner 184K Dec 23 23:04 backup_manifest
-rw------- 1 learner learner  11M Dec 23 23:04 base.tar.gz
-rw------- 1 learner learner  17K Dec 23 23:04 pg_wal.tar.gz
```

- `-D` is the folder to write to. It must be new or empty.
- `-X stream` also copies the WAL written during the copy (it is the default). With it the backup can be made consistent
  by itself, even without an archive.
- `-c fast` asks for an immediate checkpoint. Without it, the tool waits for a slow one, which can take minutes.
- `-F tar -z` packs and compresses. Without `-F` you get the **plain** format: a folder with the server's files, which a
  server can start from directly.
:::

:::step{type=task task=archive_on title="Your turn: archive, then base backup" file="17-pitr/README.md" line="5-6"}
It is still afternoon. Prepare Gridpay for the night, in the folder `/workspace/17-pitr`:

| What | How it must be |
|---|---|
| The slot | a replication slot named `pitr`, used by the `pg_receivewal` that runs |
| The archive | in `wal/` (make the folder first); it goes on after your command returns, and its messages go to `receivewal.log` |
| The base backup | in `base/`, in the plain format, taken **after** the archive has started |

The order matters. Recovery needs every change from the start of the base backup, so the archive must be running before
the copy begins.

When all three are there, look at them from the server's side:

```bash run
psql -c "SELECT application_name, state, sent_lsn, write_lsn, flush_lsn FROM pg_stat_replication" -c "SELECT slot_name, slot_type, active, restart_lsn FROM pg_replication_slots"
```

```text
 application_name |   state   |  sent_lsn  | write_lsn  | flush_lsn  
------------------+-----------+------------+------------+------------
 pg_receivewal    | streaming | 0/0A049F28 | 0/0A049F28 | 0/0A000000
(1 row)

 slot_name | slot_type | active | restart_lsn 
-----------+-----------+--------+-------------
 pitr      | physical  | t      | 0/0A000000
(1 row)
```

(Your positions are others.) And from your side:

```bash run
cd /workspace/17-pitr
ls wal
ls -m base
du -sh base
```

```text
000000010000000000000009  00000001000000000000000A.partial
backup_label, backup_manifest, base, current_logfiles, global, log, pg_commit_ts, pg_dynshmem, pg_hba.conf, pg_hosts.conf, pg_ident.conf, pg_logical, pg_multixact, pg_notify, pg_replslot, pg_serial,
pg_snapshots, pg_stat, pg_stat_tmp, pg_subtrans, pg_tblspc, pg_twophase, PG_VERSION, pg_wal, pg_xact, postgresql.auto.conf, postgresql.conf
79M	base
```

`base` is a whole data folder: `PG_VERSION`, `base/` (the databases), `pg_wal/`, `postgresql.conf`, and `backup_label`,
which tells a server starting from it where replay must begin.

**Been here before?** When you come back from another chapter, Gridpay's database is built again and the slot is gone, but
your folder still has the old files. Then `pg_basebackup` says `directory "base" exists but is not empty`, and
`receivewal.log` says `requested WAL segment ... has already been removed`. Old files are of no use to the new database.
Clear the folder and start afresh (complaints about things that do not exist are fine here):

```bash
cd /workspace/17-pitr
pkill -x pg_receivewal
pg_ctl -D restore -m fast stop
sleep 1
pg_receivewal --drop-slot --slot=pitr
rm -rf wal base restore drill *.log
```

Press **Check** before you go on. It looks for the running archive, its slot and the base backup, and that no segment
is missing between them. The README is a good place to keep the lines that worked: it is your runbook.
:::

:::step{type=try title="A drill: bring back a dropped table"}
Practise the recovery before you need it, on a small loss of your own. Make a table, mark the moment with a **named
restore point**, and drop the table. Then close the segment, so that all of it is in the archive:

```bash run
psql -c "CREATE TABLE holiday_tariffs AS SELECT 'Diwali' AS day, 90 AS percent"
psql -c "SELECT pg_create_restore_point('before the drill')"
psql -c "DROP TABLE holiday_tariffs"
psql -c "SELECT pg_switch_wal()"
```

```text
SELECT 1
 pg_create_restore_point 
-------------------------
 0/0A067290
(1 row)

DROP TABLE
 pg_switch_wal 
---------------
 0/0A067E38
(1 row)
```

Never recover over the damaged server: recover a **copy** next to it, take what you need, and keep the damaged one as
evidence until you are sure.

```bash run
cd /workspace/17-pitr
cp -a base drill
cat >> drill/postgresql.auto.conf <<'EOF'
restore_command = 'cp /workspace/17-pitr/wal/%f %p'
recovery_target_name = 'before the drill'
recovery_target_action = 'promote'
EOF
touch drill/recovery.signal
pg_ctl -D drill -o "-p 5434 -c unix_socket_directories=/tmp" -l drill.log -w start
```

```text
waiting for server to start........ done
server started
```

- `cp -a base drill`: the copy is what gets recovered. `base` stays as it is, for the next try.
- `restore_command` tells the server how to fetch a WAL segment: `%f` is its file name, `%p` where to put it.
- `recovery_target_name` is where to stop: here, the restore point you made. `recovery_target_time` takes a time instead.
- `recovery_target_action = 'promote'` makes the copy a normal, writable server once it gets there.
- `recovery.signal` (an empty file) says "recover from the archive" when the server starts.
- `pg_ctl` starts a second Postgres on **your** machine and writes its log to `drill.log`. The copied configuration says
  port 5432 and a socket folder that does not exist here, so `-o` gives it others.

**`server started` is not yet the end.** The copy answers read-only questions as soon as its files are consistent, and
the replay goes on behind them. It has arrived when `pg_is_in_recovery()` says `f`; if yours says `t`, wait a second and
ask again:

```bash run
PGHOST=127.0.0.1 PGPORT=5434 psql -c "SELECT pg_is_in_recovery()"
```

```text
 pg_is_in_recovery 
-------------------
 f
(1 row)
```

The log tells the story:

```bash run
cd /workspace/17-pitr
grep -E "recovery|restored|redo starts|timeline|ready" drill.log | grep -v checkpoint | cut -d' ' -f5-
```

```text
LOG:  restored log file "000000010000000000000009" from archive
LOG:  starting point-in-time recovery to "before the drill"
LOG:  redo starts at 0/09000028
LOG:  restored log file "00000001000000000000000A" from archive
LOG:  completed backup recovery with redo LSN 0/09000028 and end LSN 0/09000128
LOG:  consistent recovery state reached at 0/09000128
LOG:  database system is ready to accept read-only connections
LOG:  recovery stopping at restore point "before the drill", time 2026-12-23 23:04:29.321548+00
LOG:  restored log file "00000001000000000000000A" from archive
LOG:  selected new timeline ID: 2
LOG:  archive recovery complete
LOG:  database system is ready to accept connections
```

It replayed the segments one after the other, **stopped at the restore point**, and became a server of its own. The new
timeline, number 2, marks that its history now differs from the original's, so the two WAL histories never mix. The full
log also has lines such as `cp: cannot stat '...': No such file or directory`. They are normal: the server asks for the next
file until there is none.

The table is there. Copy it back into gridpay, look, and put the drill away:

```bash run
cd /workspace/17-pitr
PGHOST=127.0.0.1 PGPORT=5434 psql -c "SELECT * FROM holiday_tariffs"
pg_dump -h 127.0.0.1 -p 5434 --table=holiday_tariffs gridpay | psql -q -o /dev/null gridpay
psql -c "SELECT * FROM holiday_tariffs"
pg_ctl -D drill -m fast stop
rm -r drill
psql -c "DROP TABLE holiday_tariffs"
```

```text
  day   | percent 
--------+---------
 Diwali |      90
(1 row)

  day   | percent 
--------+---------
 Diwali |      90
(1 row)

waiting for server to shut down.... done
server stopped
DROP TABLE
```

The first answer comes from the copy on port 5434, the second from gridpay itself.
:::

:::step{type=predict title="Guess first"}
:::question
You set `recovery_target_time` to a moment **after** the DELETE's commit, and the archive reaches that far. What do you
get?
:::
- [ ] The wallets: recovery leaves out a DELETE that has no WHERE
- [ ] The wallets, as long as the base backup is older than the DELETE
- [x] No wallets: the DELETE is replayed too
:::explain
A recovery target is a stopping point, not an undo: everything before it is replayed, good and bad. If you overshoot,
stop the copy, remove it, copy `base` again and recover with an earlier target. The base backup and the archive are
untouched, so you can try as often as you need.
:::
:::

:::step{type=concept title="The accident, and finding the moment" file="17-pitr/night.sql" lines="4-10"}
`night.sql` replays tonight: some recharges at 02:10, a line in the support tool's log, two seconds, then its DELETE and
a second line. That log is the table `support_log`, and it is your witness: it holds the time of both lines, and in the
first one the number of wallets and their total.

The target is any moment after the last good change and before the DELETE's **commit**: somewhere between those two
lines. In a real incident you find it in the application's logs, or in the WAL itself ("Go deeper", near the end of this
chapter, shows how).

Write the target with its time zone, as `support_log` shows it: `+00` is UTC, this server's zone. A time without a zone
is read in the zone of the server's configuration, and on a server set to India time the same digits mean a moment five
and a half hours earlier.

One more step before recovering: the DELETE's WAL must be in the archive, in a **finished** segment. You closed one in
the drill.
:::

:::step{type=task task=recover_point title="Your turn: recover, and put the wallets back" file="17-pitr/README.md" line="8-9"}
First, is the archive still running? This must print one line:

```bash run
pgrep -ax pg_receivewal
```

```text
118 pg_receivewal -D wal --slot=pitr
```

If it prints nothing, start it again with the line you used before. That happens after a break: your machine was
stopped, and the program with it. The slot made the server keep the WAL in the meantime, so the archive has no gap.

Now the night. Run it **once** (it has no Run button for that reason):

```bash
cd /workspace/17-pitr
psql -f night.sql
```

```text
UPDATE 5
INSERT 0 1
 pg_sleep 
----------
 
(1 row)

DELETE 50000
INSERT 0 1
 id |              at               |     action      | wallets | wallets_total 
----+-------------------------------+-----------------+---------+---------------
  1 | 2026-12-23 23:05:12.094867+00 | before bulk fix |   50000 |    3747567905
  2 | 2026-12-23 23:05:14.136551+00 | bulk fix done   |       0 |              
(2 rows)
```

(The lab's clock is the real one, in UTC: your times are today's.) The wallets are gone. Bring them back:

1. Get the DELETE into the archive, in a finished segment.
2. Recover a copy of `base` in the folder `restore`, on port **5433**, with its log in `restore.log`. This time the
   target is a **time**, which you read from your own `support_log`.
3. Wait until the copy has arrived (`pg_is_in_recovery()`), then look at it before you touch anything else: it must have
   50,000 wallets, and exactly the total that the support tool wrote down.
4. Copy the rows back into gridpay. In the drill the table itself was gone. Here `wallets` still exists and only its rows
   are missing, so take the data alone: `pg_dump` has the option `--data-only` for that.
5. Now gridpay itself has the 50,000 wallets and the same total.

What can go wrong, and what you see then:

| You see | Because |
|---|---|
| `FATAL:  recovery ended before configured recovery target was reached`, and the copy does not start | The archive holds nothing as late as your target. The segment with the DELETE is still `.partial`, or the target is later than everything that has happened |
| The copy has no wallets either | The target is after the DELETE's commit |
| 50,000 wallets, but a lower total | The last recharges are missing: the copy is still replaying (ask again in a second), or the target is too early |
| `cp: cannot stat ...` in the log | Normal, as in the drill |

After a failed try: `pg_ctl -D restore -m fast stop` if it runs, `rm -r restore`, and again from `base`. If wrong rows
are already in gridpay, empty its table first (`TRUNCATE wallets`).

Press **Check** while the archive still runs. It compares gridpay's wallets with the total the support tool logged.
:::

:::step{type=try title="Put the tools away"}
Both tasks green? Then stop the recovered server and the archive, and drop the slot. The next chapter needs port 5433,
and a slot that nobody reads from keeps WAL for ever:

```bash
cd /workspace/17-pitr
pg_ctl -D restore -m fast stop
pkill -x pg_receivewal
sleep 1
pg_receivewal --drop-slot --slot=pitr
rm -r restore
```

(Do this after Check, which looks for a running archive.) The recovered copy goes too: it holds the data of every
customer, and nobody watches over it.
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
schedule, check them, expire old ones, and restore with one command. They do what you did tonight, at scale.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You have last night's dump from 01:00, a base backup from Sunday, and a WAL archive without a gap. The DELETE happens on
Wednesday at 02:13. What can you recover?
:::
- [ ] Only the state of 01:00, because a dump is the one complete copy
- [ ] Nothing useful, because the archive contains the DELETE as well as the good changes
- [x] Any moment from Sunday's backup up to 02:13
:::explain
The archive holds every change, the bad one included; the recovery target decides where replay stops. That is why
PITR brings the recovery point objective (chapter 16) down from a day to seconds.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why recover into a copy instead of the damaged server itself?
:::
- [x] Rows written after the accident would be lost
- [ ] Postgres refuses to recover into a folder that a server has already used
- [ ] A server without connected applications replays its WAL much faster
:::explain
After 02:13, new recharges kept arriving on the primary. Recovering over it would lose them. Recovering a copy and
copying back only the wallets keeps both. The damaged server also stays as evidence, and a wrong target costs only
another try.
:::
:::

:::step{type=deep-dive title="Go deeper: finding the DELETE in the WAL"}
**When nobody logged the time.** The archive itself knows. Count the deleted rows per transaction:

```bash run
cd /workspace/17-pitr
for f in $(ls wal | grep -v partial); do pg_waldump --rmgr=Heap wal/$f 2> /dev/null; done \
  | grep "desc: DELETE" | grep -o "tx: *[0-9]*" | sort | uniq -c | sort -rn | head -3
```

```text
  50000 tx:        727
     31 tx:        724
```

One transaction with 50,000 deletes: that is the one. (The 31 are from the drill: `DROP TABLE` deletes the table's rows in
Postgres's own catalogs.) The commit record has the time. Put your number in the place of 727:

```bash
for f in $(ls wal | grep -v partial); do pg_waldump --rmgr=Transaction --xid=727 wal/$f 2> /dev/null; done
```

```text
rmgr: Transaction len (rec/tot):     34/    34, tx:        727, lsn: 0/095380A0, prev 0/09538068, desc: COMMIT 2026-12-23 23:52:55.006476 UTC
```

(`2> /dev/null` hides `pg_waldump`'s complaint at the end of a segment that was closed early.) With the number you can stop
just before that one transaction, whatever the clock said: `recovery_target_xid` with `recovery_target_inclusive = off`.

**Other targets.** `recovery_target_lsn` stops at one WAL position. Named restore points, as in the drill, are a good
habit before risky changes: `SELECT pg_create_restore_point('before migration');`.

**`recovery_target_action = 'pause'`**, the default, stops at the target in read-only mode, so you can look first.
`SELECT pg_wal_replay_resume();` then ends the recovery there. If the target was wrong, stop the server, set a later
target and start it again; for an earlier one you need a new copy of `base`.

**How much can still be lost?** `pg_receivewal` writes each change as it arrives, but forces it to disk only when a
segment is finished. With `--synchronous` it does so at once.

**Timelines.** Each recovery that promotes starts a new timeline (2, 3, ...). When the recovered server archives its WAL
too, it adds a `.history` file that says where its timeline branched off, so a later recovery can follow the right
history.

**The operating system is part of the backup.** When we first built this lab, its machine ran a different operating
system from the database server, and connecting to the recovered copy printed a warning worth knowing:

```text
WARNING:  database "gridpay" has a collation version mismatch
DETAIL:  The database was created using collation version 2.41, but the operating system provides version 2.39.
```

A physical backup carries the server's files, and text indexes are sorted by the operating system's C library. A
different library version may sort some text differently, so indexes on text columns could be subtly wrong. Your lab
machine now uses the same system as the server, so you will not see it; on real servers, restore physical backups on
the same operating system version, or rebuild the text indexes.

**Test it.** As with dumps: restore from the archive regularly, to a scratch server, and measure how long replaying a
day of WAL takes. That number is your real recovery time.
:::

:::step{type=recap}
You can now:

- explain point-in-time recovery: a base backup plus a WAL archive, replayed to a target;
- archive WAL with `pg_receivewal` and a replication slot, and take a base backup with `pg_basebackup`;
- recover a copy with `restore_command`, a recovery target, `recovery.signal` and `pg_ctl`, and read its log;
- copy the lost data back to the damaged server, and know why you recover a copy;
- find the moment of an accident in a log table, or in the WAL itself;
- recognise a collation version mismatch after a physical restore on a different operating system.

Next, chapter 18: a replica for the reports.
:::
