:::step{type=story title="02:04, two alerts at once"}
Your first night on call alone. Nandini is on a train with no signal until 08:00. At 02:04 the pager fires twice:

```text
[gridpay] CRITICAL  recharge timeouts: meter 4242 (2 in the last 5 minutes)
[gridpay] WARNING   History queries hundreds of times slower than yesterday, database CPU at 90%
```

Two alerts, maybe one cause, maybe two. Twenty chapters ago you would have restarted the server and hoped. Tonight
you have a method: look at what the database is doing, follow the evidence, fix the smallest thing that restores
service, then make sure it cannot happen this way again, and write it down.

The lab's clock starts when you open the chapter: what began at 01:40 in the story began then on your machine. After a
break, this incident is set up again from its start; the files you wrote stay, so run them again.

Room first, so that nothing stops you at 02:10. The backups of chapters 16 and 17 are big, and when your files reach 500 MB, LabBox
can no longer save a file (chapter 17), `fix.sql` included:

```bash run
du -sh /workspace /tmp 2> /dev/null
```

```text
328K	/workspace
28K	/tmp
```

Does one of the two say 100M or more? Then something of chapters 16 to 18 is still there. It belongs to a database that has been
built again since then, so stop what runs there and delete it:

```bash
pkill -INT -x postgres; pkill -x pg_receivewal; sleep 1
rm -rf /workspace/16-backups/*.dump /workspace/17-pitr/base /workspace/17-pitr/wal /tmp/restore /tmp/drill /tmp/replica
```

If it is still that much, `du -sh /workspace/*/* | sort -h | tail -3` names the biggest three.

:::mission
Restore service (unblock the recharges, make the History tab fast without blocking writes); then add the safeguards
that would have prevented tonight, and write the incident report.
:::
:::

:::step{type=concept title="The first five minutes: a triage runbook"}
A **runbook** is the list you follow when you are tired and the pager is loud. Every line is a chapter of this course:

| Question | Where to look | Chapter |
|---|---|---|
| Who is connected, what is running, what waits? | `pg_stat_activity`: state, wait_event, `pg_blocking_pids` | 1, 12 |
| Is something holding locks? | `pg_locks`, sessions `idle in transaction` | 12, 13 |
| Which statements use the time? | `pg_stat_statements` by total and mean time | 8 |
| Why is that statement slow? | `EXPLAIN (ANALYZE, BUFFERS)`, estimates against actual rows | 5, 6, 7 |
| Is the server out of something? | connections against `max_connections`, temp files, disk | 4, 15 |
| Is cleanup held back? | the oldest `backend_xmin`, slots' `xmin`, `n_dead_tup` | 14, 18 |
| Is the data safe if I must act boldly? | the last tested backup, the WAL archive | 16, 17 |

And three rules: change one thing at a time; prefer the gentlest tool that works (chapter 1); and note the time of
everything you see and do, for the report.
:::

:::step{type=try title="What the database says at 02:05" file="20-capstone/triage.sql" lines="3-15"}
Do not type long queries at two in the morning. `triage.sql` holds the first questions of the runbook, ready to run. Keep
such a file on every server you look after:

```bash run
cd /workspace/20-capstone
psql -f triage.sql
```

```text
== Who is connected, and who waits for whom?
 pid |     app      |        state        | waits_for | blocked_by | open_for |               query                
-----+--------------+---------------------+-----------+------------+----------+------------------------------------
  96 | psql-support | idle in transaction | Client    | {}         | 00:00:10 | UPDATE wallets SET balance_paise =
 101 | recharge-api | active              | Lock      | {96}       | 00:00:09 | UPDATE wallets SET balance_paise =
 102 | recharge-api | active              | Lock      | {101}      | 00:00:09 | UPDATE wallets SET balance_paise =
(3 rows)

== Which statements use the time?
 calls | total_ms | mean_ms |                             query                             
-------+----------+---------+---------------------------------------------------------------
   200 |    12124 |   60.62 | SELECT id, amount_paise, channel, status, created_at FROM rec
     2 |        0 |    0.09 | SELECT count(*) FROM pg_stat_activity WHERE application_name 
     1 |        0 |    0.16 | UPDATE wallets SET balance_paise = balance_paise + $1 WHERE m
(3 rows)

== Is the server out of connections? Is cleanup held back?
 connections | allowed | oldest_xmin_age | oldest_transaction 
-------------+---------+-----------------+--------------------
          11 | 100     |               3 | 00:00:10.028082
(1 row)
```

Two separate problems. Look at the evidence for each.

**1. A lock chain** (chapter 12, at the row level of chapter 11). Two recharges for meter 4242 wait. Follow `blocked_by`: one
waits for the other, and that one waits for `psql-support`, a support engineer's psql session. It is `idle in transaction`
after an UPDATE of that wallet: a fix by hand, begun and never committed.

**2. A slow statement** (chapters 5 and 8). The History tab's query is on top of the list. Its average does not sound slow,
but this server has one CPU: a few dozen such queries a second use all of it, and nothing is left for the recharges.
Ask for the plan of one of them, for the indexes that the table has, and for the change log:

```bash run
cd /workspace/20-capstone
psql -c "EXPLAIN (ANALYZE, BUFFERS) SELECT id, amount_paise, channel, status, created_at FROM recharges WHERE meter_id = 4242 ORDER BY created_at DESC LIMIT 20"
psql -c "SELECT indexrelname, idx_scan FROM pg_stat_user_indexes WHERE relname = 'recharges'"
cat changes.md
```

```text
                                                        QUERY PLAN                                                        
--------------------------------------------------------------------------------------------------------------------------
 Limit  (cost=21021.46..21021.51 rows=20 width=32) (actual time=35.780..35.782 rows=16.00 loops=1)
   Buffers: shared hit=8524
   ->  Sort  (cost=21021.46..21021.51 rows=21 width=32) (actual time=35.778..35.780 rows=16.00 loops=1)
         Sort Key: created_at DESC
         Sort Method: quicksort  Memory: 26kB
         Buffers: shared hit=8524
         ->  Seq Scan on recharges  (cost=0.00..21021.00 rows=21 width=32) (actual time=2.365..35.715 rows=16.00 loops=1)
               Filter: (meter_id = 4242)
               Rows Removed by Filter: 999984
               Buffers: shared hit=8521
 Planning:
   Buffers: shared hit=96
 Planning Time: 0.351 ms
 Execution Time: 35.814 ms
(14 rows)

  indexrelname  | idx_scan 
----------------+----------
 recharges_pkey |        0
(1 row)

# Gridpay: change log

| When | Who | What |
|---|---|---|
| Fri 27 Nov, 17:30 | platform | moved the statistics dashboard; all statistics counters start again at 0 |
| Sat 28 Nov, 22:00 | clean-up job | dropped 1 index on recharges that nobody uses (idx_scan = 0) |
| Sun 29 Nov, 01:40 | support | ticket 8812: correct the balance of meter 4242 by hand |
```

A `Seq Scan` over a million rows, then a sort, for a handful of recharges; and no index but the primary key. The change
log has the reason. It is chapter 5's clean-up job again: it looked at counters that had been reset the evening before.

Neither problem is a reason to restart the server. A restart would also have ended the support session, and every other
session with it, and the History tab would still be slow afterwards.
:::

:::step{type=task task=capstone_fix title="Your turn: restore service" file="20-capstone/fix.sql" line="3-4"}
Write `fix.sql` and run it (`psql -f fix.sql` in `/workspace/20-capstone`). You know both fixes; the lesson gives no
commands this time. Service is restored when

- a recharge for meter 4242 goes through at once, and the forgotten transaction is gone;
- the History query needs neither the Seq Scan nor the Sort;
- recharges could go on being stored while you repaired it.

Before you run anything, decide and write down:

1. Which session do you end, and why does `pg_cancel_backend` not work on it?
2. Which index does the History tab need, so that it also avoids the sort (chapter 5)?
3. How do you build it without blocking the recharges that are about to flow again?
4. In which order do you do the two? If a statement seems to hang, leave it, run `triage.sql` in a second terminal, and
   read whom it waits for. (An index build that you stop with Ctrl+C leaves an `INVALID` index behind: drop it before the
   next try.)

Then check your work as you did in the chapters: `blocked_by` empty, a test recharge for 4242 (in a transaction you roll
back), and the History plan an index scan.

Press **Check**. It tries a recharge for 4242 with a 2-second lock timeout, runs the History query for three meters, and
looks at how the index was built.
:::

:::step{type=concept title="After the fire: prevention"}
Service is back at, say, 02:15. On-call work is not finished: tonight's causes will come back unless something
changes. Good prevention removes the *class* of problem, not just tonight's instance:

- A forgotten transaction can freeze a row (tonight), a table (chapter 12) or vacuum (chapter 14). One setting ends
  them all: `idle_in_transaction_session_timeout` on the database (chapter 12).
- A recharge that hangs is worse than a recharge that fails: the app cannot tell the consumer anything, and the hung
  connection holds a pool slot (chapter 15). `lock_timeout` on the `recharge_api` role makes it fail after a few
  seconds with `canceling statement due to lock timeout`, so the app can retry or report.
- The index clean-up needs a process (chapter 5's quick check): a month of scan counts, `stats_reset` checked, and a
  review. That is daylight work, written in the report, not a setting.

Then the **incident report**. Its job is to make the team better, not to find someone to blame: the support engineer
did what the tools allowed; the tools should not have allowed it. Four sections are enough: what happened when
(timeline), why (cause), what you changed (fix), and what stops it next time (prevention).
:::

:::step{type=task task=capstone_prevent title="Your turn: prevent, and write it down" file="20-capstone/prevent.sql" line="3-4"}
Write `prevent.sql`, run it, and write `report.md`.

**The settings.** In `prevent.sql`:

- on the **database** gridpay: a transaction that sits idle is ended after about a minute;
- on the **role** `recharge_api`: a statement that waits for a lock gives up after a few seconds. Only this role: a
  migration or a backup may have good reasons to wait longer.

Run the file, and look at both in new sessions. Read the units: `60ms` instead of `1min` means that a number had no unit
(chapter 12).

```bash run
psql -At -c "SHOW idle_in_transaction_session_timeout"
PGUSER=recharge_api psql -At -c "SHOW lock_timeout"
```

```text
1min
3s
```

**A test.** Here a session holds the wallet of meter 4242 for six seconds, and a recharge comes in:

```bash run
( psql -q -c "BEGIN" -c "UPDATE wallets SET balance_paise = balance_paise WHERE meter_id = 4242" -c "SELECT pg_sleep(6)" > /dev/null &
  sleep 1
  PGUSER=recharge_api psql -c "\timing on" -c "UPDATE wallets SET balance_paise = balance_paise + 50000 WHERE meter_id = 4242"; wait )
```

```text
Timing is on.
ERROR:  canceling statement due to lock timeout
CONTEXT:  waiting for ShareLock on transaction 745
while updating tuple (318,77) in relation "wallets"
Time: 3001.525 ms (00:03.002)
```

The app gets an answer after a few seconds, and can try again or tell the consumer. At 02:04 it got none.

**The report.** In `report.md`, replace each TODO with a few sentences: your timeline with clock times, the two causes and
the evidence for each, what you changed and how you verified it, and what should change in daylight.

Press **Check**. It reads both settings and your report's four sections: a clock time in the timeline, both causes (the
open transaction and the missing index) under Cause, and a few sentences of your own everywhere.
:::

:::step{type=try title="What should have rung at 01:45" file="20-capstone/alerts.sql" lines="11-24"}
The support engineer's transaction was open from 01:40. The pager rang at 02:04, when consumers were already waiting: both alerts came
from the app. Alerts like that are the most important ones, but the database could have warned you almost twenty minutes earlier.
`alerts.sql` asks it for six numbers that announce trouble, and gives each a limit:

```bash run
cd /workspace/20-capstone
psql -f alerts.sql
```

```text
               what                | value | ring_above | alarm 
-----------------------------------+-------+------------+-------
 oldest open transaction, seconds  |       |        300 | ok
 longest wait for a lock, seconds  |       |         10 | ok
 connections, % of max_connections |     1 |         80 | ok
 WAL kept for a slot, MB           |       |       1024 | ok
 a replica is behind, seconds      |       |         60 | ok
 oldest transaction id, millions   |     0 |        500 | ok
(6 rows)
```

| The number | What happens if nobody comes | Chapter |
|---|---|---|
| oldest open transaction | locks held, and vacuum held back | 12, 14 |
| longest wait for a lock | recharges hang, and the queue behind them grows | 12 |
| connections | at 100 % nobody gets in any more | 15 |
| WAL kept for a slot | the disk fills up, and the server stops | 18 |
| a replica is behind | reports are old, and a failover loses more | 18 |
| oldest transaction id | far away: a little above 2,100 million, the server takes no more writes | 14 |

(An empty value: there is nothing to measure. This server has no slot and no replica.) Now let it ring. A session holds a transaction
open, and `open_s` lowers the first limit to two seconds, so that you need not wait five minutes. The question is asked twice: by the
app's role, and by a new role `watcher`, which gets **`pg_monitor`**. That is a role that comes with Postgres. It may read all
statistics and settings, and no table:

```bash run
cd /workspace/20-capstone
psql -q -c "CREATE ROLE watcher LOGIN PASSWORD 'labpass'" -c "GRANT pg_monitor TO watcher"
( psql -q -c "BEGIN" -c "UPDATE wallets SET balance_paise = balance_paise WHERE meter_id = 4242" -c "SELECT pg_sleep(8)" > /dev/null &
  sleep 3
  for who in recharge_api watcher; do echo "== asked by $who"; PGUSER=$who psql -v open_s=2 -f alerts.sql | head -3; done; wait )
```

```text
== asked by recharge_api
               what                | value | ring_above | alarm 
-----------------------------------+-------+------------+-------
 oldest open transaction, seconds  |       |          2 | ok
== asked by watcher
               what                | value | ring_above | alarm 
-----------------------------------+-------+------------+-------
 oldest open transaction, seconds  |     3 |          2 | RING
```

`watcher` hears it. For `recharge_api` the first number is empty and the alarm says `ok`: a role without the right sees no other
role's transactions, and gets no error either. **A blind alarm looks exactly like a quiet night.** So make every new alarm ring once
on purpose, as you did here.

Two rules keep a pager useful. It wakes a person, so ring only for something that a person must do **now**; everything else
(dead rows, cache hits, the top ten statements) belongs on a dashboard that you look at in daylight. And ring before it hurts: at 80 %
of the connections, not at 100. What no query can tell you is the rest: a full disk, a server that is down, a backup that did not run.
Those need an alarm on the machine.

**On a real system** nobody runs the file by hand. Three free programs do it: an *exporter* asks the database, *Prometheus* collects
the answers every few seconds, keeps them and checks the limits, and *Grafana* draws them. With Docker on your own Linux computer and a
Postgres there, the first of the three is one command (this lab's machine has no internet, so it cannot run here):

```bash
docker run --net=host -e DATA_SOURCE_USER=watcher -e DATA_SOURCE_PASS=labpass \
  quay.io/prometheuscommunity/postgres-exporter --datasource.uri="localhost:5432/postgres?sslmode=disable"
```

In a second terminal, `curl http://localhost:9187/metrics` shows the numbers that Prometheus would collect.
:::

:::step{type=try title="The next major version, rehearsed"}
One more date stands in the calendar of everyone who looks after a server: the end of its version. Postgres gets a new **major**
version about once a year, and each one is looked after for five years. Version 19 gets its repairs until November 2031.

- A **minor** release (19.0 to 19.1) brings only repairs, and the data folder stays as it is: stop the server, install, start. From
  February 2027 there is one every two months (until then it was every three). Do it soon after each release.
- A **major** one (18 to 19) may change how the data folder is laid out inside, and a new server refuses an old folder. There are
  three ways across. You may skip versions with each of them:

| Way | The app waits for | Use it when |
|---|---|---|
| `pg_dump` and `pg_restore` (chapter 16) | the whole dump and restore | the database is small |
| `pg_upgrade` | minutes, however big the tables are | almost always |
| logical replication to a new server (chapter 18) | seconds, when you switch over | minutes are too long, and the extra work pays |

`pg_upgrade` makes new system tables in a new data folder and takes the files of your own tables as they are, because their format
seldom changes. Nobody should do that for the first time on the real server. You know how to make a copy, so rehearse. (This machine
has only one version, so here it goes from 19 to 19. The commands and the messages are the same.) First the "old" server, with Gridpay's
data from a dump:

```bash run
initdb -D /tmp/old -U postgres -A trust -c unix_socket_directories=/tmp > /dev/null
pg_ctl -D /tmp/old -o "-p 5450" -l /tmp/old.log -w start
psql -q -h 127.0.0.1 -p 5450 -d postgres -c "CREATE ROLE recharge_api" -c "CREATE DATABASE gridpay"
pg_dump gridpay | psql -q -o /dev/null -h 127.0.0.1 -p 5450 -d gridpay
psql -h 127.0.0.1 -p 5450 -d gridpay -c "SELECT count(*), sum(amount_paise) FROM recharges"
```

```text
waiting for server to start.... done
server started
  count  |     sum     
---------+-------------
 1000000 | 57517040000
(1 row)
```

Then a new, empty server, and the question whether the two fit together. `--check` changes nothing, and the old server may go on
working. `-b` and `-d` are the programs and the data of the old one, `-B` and `-D` those of the new one. (Coming from version 18, `-b`
would be `/usr/lib/postgresql/18/bin`. The brackets and `unset PGHOST` are there because `pg_upgrade` works on its own machine only.)

```bash run
initdb -D /tmp/new -U postgres -A trust -c unix_socket_directories=/tmp > /dev/null
cd /tmp; BIN=/usr/lib/postgresql/19/bin
( unset PGHOST; pg_upgrade --check --link -U postgres -b $BIN -B $BIN -d /tmp/old -D /tmp/new -p 5450 -P 5451 )
```

```text
Performing Consistency Checks on Old Live Server
------------------------------------------------
Checking cluster versions                                     ok
Checking database connection settings                         ok
Checking for unsupported encodings                            ok
Checking database user is the install user                    ok
Checking for prepared transactions                            ok
Checking oldestXID and oldestMultiXid consistency             ok
Checking for contrib/isn with bigint-passing mismatch         ok
Checking logical replication slots                            ok
Checking subscription state                                   ok
Checking data type usage                                      ok
Checking for objects affected by Unicode update               ok
Checking for presence of required libraries                   ok
Checking database user is the install user                    ok
Checking for prepared transactions                            ok
Checking new cluster tablespace directories                   ok

*Clusters are compatible*
```

Compatible. Now the real thing, with a clock. From here on the app would have to wait:

```bash run
cd /tmp; BIN=/usr/lib/postgresql/19/bin
pg_ctl -D /tmp/old -m fast stop
( unset PGHOST; time pg_upgrade --link -U postgres -b $BIN -B $BIN -d /tmp/old -D /tmp/new | tail -n 9 )
pg_ctl -D /tmp/new -o "-p 5451" -l /tmp/new.log -w start
du -sh /tmp/old /tmp/new
```

```text
waiting for server to shut down...... done
server stopped

Upgrade Complete
----------------
Some statistics are not transferred by pg_upgrade.
Once you start the new server, consider running these two commands:
    /usr/lib/postgresql/19/bin/vacuumdb -U postgres --all --analyze-in-stages --missing-stats-only
    /usr/lib/postgresql/19/bin/vacuumdb -U postgres --all --analyze-only
Running this script will delete the old cluster's data files:
    ./delete_old_cluster.sh

real	0m8.205s
user	0m0.122s
sys	0m0.202s
waiting for server to start.... done
server started
293M	/tmp/old
47M	/tmp/new
```

A few seconds for a million recharges. With `--link` the new folder does not copy the tables: both folders hold the same files under two
names, and that is why `du` finds so little in the second one. So the time depends on how many tables there are, not on how
big they are.

Three things are left: the statistics that did not come along, a look at the data, and the question of the way back:

```bash run
vacuumdb -h 127.0.0.1 -p 5451 --all --analyze-in-stages --missing-stats-only --quiet
psql -h 127.0.0.1 -p 5451 -d gridpay -c "SELECT count(*), sum(amount_paise) FROM recharges"
pg_ctl -D /tmp/old -o "-p 5450" -l /tmp/old.log -w start
```

```text
  count  |     sum     
---------+-------------
 1000000 | 57517040000
(1 row)

waiting for server to start....pg_ctl: error: could not open file "/tmp/old/global/pg_control" for reading: No such file or directory
```

The data is all there, and the old server no longer starts: `pg_upgrade` renamed its file `pg_control` on purpose, because two servers
on the same files would destroy them. After `--link` the only way back is a backup. (Without `--link` it copies the files. That takes longer
and needs the room twice, but the old folder stays good.)

For the night itself, a plan of six lines:

1. Read the "Migration" part of the release notes of every version you pass, and run the app's tests against the new one.
2. Rehearse on a restored backup of the real size, with `time`: that is how long the app will wait.
3. Announce it, and take a fresh backup.
4. Stop the app and the old server. `pg_upgrade --link`, copy your changes in `postgresql.conf` and `pg_hba.conf` by hand (it does
   not do that), start the new one, and run the two `vacuumdb` commands that it prints.
5. Look at the data and at the most important plans, then let the app in.
6. Build the replicas again: they belong to the old server. (The manual shows a faster way with `rsync`.)

Put the rehearsal away:

```bash run
pg_ctl -D /tmp/new -m fast stop
rm -r /tmp/old /tmp/new /tmp/delete_old_cluster.sh
```

```text
waiting for server to shut down..... done
server stopped
```
:::

:::step{type=history title="On call, and blameless reports"}
The words come from medicine and from operations teams, and the practice was shaped by the big web companies. In 2016,
Google published "Site Reliability Engineering", a book about how it runs production systems, including on-call
rotations, runbooks and **blameless postmortems**: reports that look for the conditions that made a mistake easy,
instead of the person who made it. GitLab's public report of its 2017 night (chapter 16) is a famous example.

Postgres itself grew from the same lessons: `idle_in_transaction_session_timeout` (2016), `lock_timeout` (2013),
`pg_blocking_pids` (2016) and the counting of statements by their shape in `pg_stat_statements` (2012) all answer the
questions of a night like this one.
:::

:::step{type=concept title="What you can do now"}
Twenty nights ago you looked at `pg_stat_activity` for the first time. Since then:

| Part | You learned to |
|---|---|
| How Postgres works (1 to 4) | read sessions and processes, pages and row versions, the WAL and durability, and where every setting comes from |
| Fast queries (5 to 9) | read plans, fix estimates, choose B-tree, partial, BRIN, GIN and covering indexes, find the worst query and N+1, partition by time |
| Concurrency (10 to 15) | use transactions and constraints, isolation levels and retries, untangle lock queues and deadlocks, keep vacuum working, pool connections |
| Keeping it alive (16 to 20) | test backups, recover to the second, run a replica, give each role exactly what it needs, and handle a real incident |

That is the daily work of a database engineer on call, on the same Postgres that runs banks, governments and power
companies.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
At 02:05, before knowing anything, why not restart the database server to clear "whatever it is"?
:::
- [ ] The recharges that were committed in the last few minutes would be lost
- [x] It ends every session, destroys the evidence, and leaves the History tab slow
- [ ] Postgres refuses to stop while a transaction is still open
:::explain
A restart treats symptoms by force. (It loses no committed change: the WAL has them, chapter 3.) Looking first took five
minutes and found two precise fixes, each a single statement, with no downtime.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What makes an incident report useful?
:::
- [ ] It names the person whose transaction it was, so that they are more careful next time
- [x] It shows the causes with their evidence, and what changes now
- [ ] It is as short as the alert, so that every manager reads it to the end
:::explain
The best prevention items remove the conditions (an idle transaction now lasts one minute, not half the night) rather
than asking people to be more careful. A report that blames someone teaches the others to keep quiet next time.
:::
:::

:::step{type=deep-dive title="Go deeper: beyond this course"}
**High availability.** Tonight you were the one who decided. Patroni and similar tools do chapter 18's failover without a person:
they need at least two servers and a small shared store such as etcd, and they are the next thing to learn if Gridpay may not wait
until you are awake. Practise it on virtual machines at home, and switch the primary off.

**A managed database.** In the cloud, the provider does the backups, the minor releases and the failover, and you get neither the data
folder nor a superuser. Everything about pages, plans, indexes, locks, vacuum, connections and roles stays your work, and the views in
`triage.sql` and `alerts.sql` are the same.

**The manual.** Every chapter of this course followed the PostgreSQL documentation at postgresql.org/docs: it is one
of the best manuals in software, and the place to go next.
:::

:::step{type=recap}
You can now:

- triage a live incident with a runbook: activity and locks, top statements, plans, resources, cleanup, safety;
- separate two causes that show up at once, and fix each with the smallest safe change;
- prevent a class of failure with timeouts on the database and on roles;
- write a blameless incident report: timeline, cause, fix, prevention;
- choose the few numbers that should ring before consumers notice, read them with a role in `pg_monitor`, and test the alarm;
- say how minor and major versions differ, rehearse a move with `pg_upgrade`, and plan the night.

That is the end of "Postgres on call". The pager is yours.
:::
