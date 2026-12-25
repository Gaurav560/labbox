:::step{type=story title="23:05: every recharge hangs"}
Friday, 23:05. The recharge app spins and spins. No errors, no timeouts yet, just nothing: every recharge for every
meter is waiting. The database server's CPU is idle. Within minutes, prepaid meters with an empty balance will start
switching off for the night.

The day's deploy included a small migration, a new column on `wallets` for low-balance alerts. "Adding a column with a
default is instant in modern Postgres," says the developer on the call. It is. So why has it been running for ten
minutes?

Nandini, calmly: "Nothing is slow. Something is waiting. Find what it waits for."

After a break, this incident is set up again from its start; the files you wrote stay.

:::mission
Find the session at the root of the blocking chain and end it, so the recharges flow again; then make sure a forgotten
transaction can never freeze recharges for long again.
:::
:::

:::step{type=concept title="Table locks, and which ones conflict"}
Every statement takes a **lock** on each table it uses, held until its **transaction** ends. Most are weak and share
happily; a few are exclusive. The ones in tonight's incident:

| Lock mode | Taken by | Conflicts with |
|---|---|---|
| `ACCESS SHARE` | `SELECT` | only `ACCESS EXCLUSIVE` |
| `ROW EXCLUSIVE` | `INSERT`, `UPDATE`, `DELETE` | `SHARE` and stronger (chapter 5's `CREATE INDEX` took `SHARE`) |
| `ACCESS EXCLUSIVE` | most forms of `ALTER TABLE`, `DROP`, `TRUNCATE`, a plain `REPACK` (chapter 2) | **everything**, even a SELECT |

Two rules turn this into an outage:

1. A lock is held **until the transaction ends**, not until the statement ends. A SELECT inside a transaction that is
   never committed keeps its `ACCESS SHARE` for ever.
2. Locks are granted **in order of arrival**. A request that conflicts with a request already *waiting* must wait
   behind it, even if it would not conflict with the locks actually held. Otherwise a stream of small locks could make
   the big one wait for ever.

:::diagram{name="pg-lock-queue"}
The forgotten analysis holds a weak lock; the migration waits for the strongest; every recharge queues behind the migration.
:::
:::

:::step{type=try title="Follow the chain"}
`blockers.sql` lists the sessions on `gridpay`. The column that matters most tonight is `blocked_by`: it comes from the
function **`pg_blocking_pids(pid)`**, which names the sessions that a session waits for.

```bash run
cd /workspace/12-recharges-frozen
psql -f blockers.sql
```

```text
 pid | application_name |        state        | wait_event_type | wait_event | blocked_by | in_transaction_for |                     query                     
-----+------------------+---------------------+-----------------+------------+------------+--------------------+-----------------------------------------------
 152 | tariff-analysis  | idle in transaction | Client          | ClientRead | {}         | 00:00:26.830369    | SELECT tariff, count(*), sum(balance_paise) F
 154 | migration        | active              | Lock            | relation   | {152}      | 00:00:26.61446     | ALTER TABLE wallets ADD COLUMN low_balance_al
 162 | recharge-api     | active              | Lock            | relation   | {154}      | 00:00:24.881703    | UPDATE wallets SET balance_paise = balance_pa
 161 | recharge-api     | active              | Lock            | relation   | {154}      | 00:00:24.880205    | UPDATE wallets SET balance_paise = balance_pa
 163 | recharge-api     | active              | Lock            | relation   | {154}      | 00:00:24.88012     | UPDATE wallets SET balance_paise = balance_pa
(5 rows)
```

Your pids will differ, and `in_transaction_for` is short: the lab's incident begins when you open the chapter.

Read it from the bottom up:

- The three **recharges** have `wait_event_type` `Lock`. Their `blocked_by` is the pid of the migration.
- The **migration** waits for a lock too. Its `blocked_by` is the pid of the tariff analysis.
- The **tariff analysis** has `{}`: it waits for nobody. It is the **root** of the chain.

The root's state is `idle in transaction`. It began a transaction, ran a query, and has done nothing since: an analyst ran a
report and went home. `ClientRead` means that the server is waiting for the client's next command, which will never come.

`pg_locks` shows the same chain from the side of the locks. It has one row per lock, and `granted` says whether the session
holds the lock (`t`) or waits for it (`f`):

```bash run
psql <<'SQL'
SELECT l.pid, a.application_name, l.mode, l.granted
FROM pg_locks l JOIN pg_stat_activity a USING (pid)
WHERE l.relation = 'wallets'::regclass
ORDER BY a.xact_start;
SQL
```

```text
 pid | application_name |        mode         | granted 
-----+------------------+---------------------+---------
 152 | tariff-analysis  | AccessShareLock     | t
 154 | migration        | AccessExclusiveLock | f
 162 | recharge-api     | RowExclusiveLock    | f
 161 | recharge-api     | RowExclusiveLock    | f
 163 | recharge-api     | RowExclusiveLock    | f
(5 rows)
```

The recharges' `RowExclusiveLock` does not conflict with the analysis's `AccessShareLock`. They wait only because the
migration's request arrived first.

Even reading has to queue. This `SELECT` gives up after 2 seconds, because the session sets a `lock_timeout` first. Without
it your terminal would hang like the recharge app (and `Ctrl+C` would get you out):

```bash run
psql -c "SET lock_timeout = '2s'" -c "SELECT balance_paise FROM wallets WHERE meter_id = 4242"
```

```text
SET
ERROR:  canceling statement due to lock timeout
LINE 1: SELECT balance_paise FROM wallets WHERE meter_id = 4242
                                  ^
CONTEXT:  waiting for AccessShareLock on relation 16434 of database 16385
```
:::

:::step{type=predict title="Guess first"}
:::question
You run `pg_cancel_backend` on the tariff analysis, the session that is idle in transaction. What happens?
:::
- [ ] Its transaction is rolled back, its lock is released, and the recharges start to flow again
- [x] Nothing changes: there is no running query to stop, so it keeps its transaction and its lock
- [ ] The migration is cancelled in its place, because it is the one that is waiting for the lock
:::explain
Cancel stops a **query**. This session is not running one. The next step tries it.
:::
:::

:::step{type=try title="Cancel, and see what it does"}
Cancelling is safe to try, so ask for it, and look at the session again:

```bash run
psql -c "SELECT pid, pg_cancel_backend(pid) FROM pg_stat_activity WHERE application_name = 'tariff-analysis'"
psql -c "SELECT pid, state FROM pg_stat_activity WHERE application_name = 'tariff-analysis'"
```

```text
 pid | pg_cancel_backend 
-----+-------------------
 152 | t
(1 row)

 pid |        state        
-----+---------------------
 152 | idle in transaction
(1 row)
```

`t` only means that the signal was delivered. The session had no query to stop, so it ignored the signal: same pid, still
`idle in transaction`, still holding its lock. Chapter 1 had a second tool, for when there is nothing to cancel.
:::

:::step{type=task task=kill_blocker title="Your turn: unfreeze the recharges" file="12-recharges-frozen/blockers.sql" line="10-11"}
End the session at the root of the chain, and leave the others alone.

1. Below the TODO in `blockers.sql`, write one `SELECT` that ends that session. Find it by **what it is**, its
   `application_name` and its `state`, and not by its pid: a pid is different every night, and a file with last week's
   pid can end a stranger's session.
2. Run `psql -f blockers.sql` in `/workspace/12-recharges-frozen`. The first result is the chain as it was, the second one
   says `t` for the session you ended.
3. Run it once more. Nobody waits any more, and there is nothing left to end:

```text
 pid | application_name | state | wait_event_type | wait_event | blocked_by | in_transaction_for | query 
-----+------------------+-------+-----------------+------------+------------+--------------------+-------
(0 rows)

 pg_terminate_backend 
----------------------
(0 rows)
```

As soon as the analysis is gone, its transaction is rolled back and its lock is released. The migration gets its lock, adds
the column in milliseconds and finishes, and the three recharges go through. `psql -c '\d wallets'` now shows the new
`low_balance_alert` column.

The usual slip: **ending the migration, or the waiting recharges.** They are victims, not the cause. The recharges come back
(the API tries again) and wait again. Without the migration the recharges do flow, but the forgotten transaction is still
there, and the next `ALTER TABLE` will queue behind it and freeze everything a second time. The migration itself has done
nothing then: its column is missing, and its `ALTER TABLE` has to run again.

Press **Check**. It looks for the forgotten session and for the migration's new column, and it tries a recharge for meter
4242 with a 2-second lock timeout, inside a transaction that it rolls back.
:::

:::step{type=concept title="Timeouts that prevent the next freeze"}
Four settings turn an incident like tonight's from "frozen until someone notices" into "a short wait and a clear error":

| Setting | What it ends | Where to set it |
|---|---|---|
| `idle_in_transaction_session_timeout` | a session that sits idle inside a transaction for longer than this | on the database, for everyone |
| `lock_timeout` | a statement that waits longer than this for a lock | in a migration, before the `ALTER TABLE`; on an application's role |
| `statement_timeout` | a statement that takes longer than this, working or waiting | on a role: applications, reports |
| `transaction_timeout` (since PostgreSQL 17) | a session whose transaction lasts longer than this, busy or idle | on the role of a web application; never for backups and long reports |

For all four, `0` is the default and means "no limit", and a number **without a unit means milliseconds**: `60` is 60 ms. So
always write the unit, `'60s'` or `'1min'`.
:::

:::step{type=try title="Two of the timeouts at work"}
**The idle timeout.** This session gives itself 2 seconds, opens a transaction, and then does nothing for 3 (`\!` runs a
shell command from inside psql, so psql itself stays silent):

```bash run
psql <<'SQL'
SET idle_in_transaction_session_timeout = '2s';
BEGIN;
SELECT count(*) FROM circles;
\! sleep 3
SELECT count(*) FROM circles;
SQL
```

```text
SET
BEGIN
 count 
-------
     5
(1 row)

FATAL:  terminating connection due to idle-in-transaction timeout
server closed the connection unexpectedly
	This probably means the server terminated abnormally
	before or while processing the request.
connection to server was lost
```

The first `SELECT` answered. By the time the second one was sent, the server had ended the session. The transaction was
rolled back and its locks were released, without anyone being woken up at 23:05.

**The lock timeout.** The migration should have protected itself. Here is a small copy of tonight's incident. One session
reads `circles` and leaves its transaction open. A second session (`\!` again) wants to add a column to the same table:

```bash run
psql <<'SQL'
BEGIN;
SELECT count(*) FROM circles;
\! psql -c "SET lock_timeout = '2s'" -c "ALTER TABLE circles ADD COLUMN opened_on date"
COMMIT;
SQL
```

```text
BEGIN
 count 
-------
     5
(1 row)

SET
ERROR:  canceling statement due to lock timeout
CONTEXT:  waiting for AccessExclusiveLock on relation 16386 of database 16385
COMMIT
```

After 2 seconds the `ALTER TABLE` gave up, and whatever had queued behind it could go on. The deploy simply tries again
later. A migration that can wait for ever is a migration that can freeze production.
:::

:::step{type=task task=idle_timeout title="Your turn: no more forgotten transactions" file="12-recharges-frozen/timeout.sql" line="4-5"}
From now on the server itself must end a session on `gridpay` that sits idle inside a transaction for more than a minute,
whoever opened it.

1. Write one statement in `timeout.sql`. It has to hold for every **new session on the database**. A plain `SET` is not
   enough: it ends together with the session that ran it. In chapter 3 you gave the whole database a `statement_timeout`;
   this is the same kind of statement, with another setting.
2. Give the time a unit.
3. Run the file, and then ask a new session what it got (each `psql -c` is a new session):

```bash run
cd /workspace/12-recharges-frozen
psql -f timeout.sql
psql -c "SHOW idle_in_transaction_session_timeout"
```

```text
ALTER DATABASE
 idle_in_transaction_session_timeout 
-------------------------------------
 1min
(1 row)
```

If you see `0`, new sessions do not get it yet. If you see `60ms`, the unit is missing.

Want to watch it? Start `psql`, type `BEGIN; SELECT 1;`, wait for more than a minute, and type `SELECT 2;`.

How long should it be? Long enough for a person who types in psql or for a slow step of a batch job, and short enough that a
forgotten session cannot hold up recharges for long. One minute is a reasonable start. Check accepts anything from 1 second
to 5 minutes, but not `0`, which means "never".

Press **Check**.
:::

:::step{type=history title="Lock queues in production"}
A lock queue is hard to see in the numbers that measure *work*. The CPU and the disk look calm, and `pg_stat_statements`
counts a statement only when it has finished, so the frozen ones are missing there. You have to ask who waits for whom.

:::timeline
- **2013** PostgreSQL 9.3 adds `lock_timeout`.
- **2016** PostgreSQL 9.6 adds `idle_in_transaction_session_timeout` and `pg_blocking_pids()`.
- **2018** PostgreSQL 11 makes `ADD COLUMN ... DEFAULT` instant for a constant default: no rewrite, only a moment of the strongest lock. That is exactly why the queue, and not the work, froze tonight.
- **2024** PostgreSQL 17 adds `transaction_timeout`.
- **2026** PostgreSQL 19 writes long lock waits to the server log by default (`log_lock_waits`).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why did the recharges wait, although their lock does not conflict with the one that the analysis holds?
:::
- [x] The migration already waited for a stronger lock, and later requests have to queue behind it
- [ ] Postgres locks the whole database while a migration runs, so that nobody can write to any table
- [ ] The analysis read so many rows that no memory and no CPU were left for the recharges
:::explain
Lock requests are granted in order of arrival. The waiting `ACCESS EXCLUSIVE` request holds up everything that comes after
it, which is why a migration should always run with a short `lock_timeout`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does the state `idle in transaction` in `pg_stat_activity` tell you?
:::
- [ ] The session has finished its work, so it is harmless: all that it still uses is a connection
- [ ] The session is waiting for a lock, and will go on as soon as the other transaction ends
- [x] Its transaction is open and waits for the client: every lock it took is still held
:::explain
It holds back VACUUM too (chapter 14). A session that has been idle in transaction for minutes is almost always a bug or a
forgotten terminal.
:::
:::

:::step{type=deep-dive title="Go deeper: safe migrations and lock monitoring"}
**Safe migration pattern.** `SET lock_timeout = '3s';` then the DDL, with a few retries spaced out. Split big changes:
add a column without a costly rewrite, fill it in batches, then add constraints `NOT VALID` and validate them later
(chapter 10's deep dive). Build indexes `CONCURRENTLY` (chapter 5).

**`log_lock_waits`** writes to the server log whenever a session waits for a lock for longer than `deadlock_timeout` (1
second). PostgreSQL 19 has it on by default; before that you had to switch it on. So the evidence for an incident that you
slept through is there in the morning. This is what the server wrote about tonight's migration (chapter 13 reads the log
properly):

```bash run
psql -tAc "SELECT pg_read_file('log/postgresql.log')" > /tmp/server.log
grep -B 3 "STATEMENT:  ALTER TABLE wallets" /tmp/server.log | grep "LOG:  process" | tail -2
grep -B 3 "STATEMENT:  UPDATE wallets .* + 50000" /tmp/server.log | grep "Wait queue" | tail -1
```

```text
2026-12-25 00:15:37.370 UTC [115] LOG:  process 115 still waiting for AccessExclusiveLock on relation 16434 of database 16385 after 1002.129 ms
2026-12-25 00:15:56.685 UTC [115] LOG:  process 115 acquired AccessExclusiveLock on relation 16434 of database 16385 after 20317.328 ms
2026-12-25 00:15:38.300 UTC [119] DETAIL:  Process holding the lock: 113. Wait queue: 115, 120, 118, 119.
```

The first line was written one second after the migration began to wait, the second one when you ended the forgotten session.
The third is from one of the recharges, which had to wait too. `Wait queue` is the queue from the picture: the migration in
front, the three recharges behind it.

**Row locks.** UPDATEs of the same row wait for each other too (chapter 11). They show the `wait_event` `transactionid`
instead of `relation`. `pg_blocking_pids` follows both kinds.

**Limits in the pooler.** PgBouncer (chapter 15) has a limit of its own for forgotten transactions,
`idle_transaction_timeout`, and many application frameworks can limit a transaction's time on the client's side.
:::

:::step{type=recap}
You can now:

- explain table lock modes, which conflict, and why a lock lasts until the transaction ends;
- explain the lock queue, and why a waiting ACCESS EXCLUSIVE request freezes everything behind it;
- follow a blocking chain with `pg_blocking_pids` and `pg_locks` to its root;
- end an idle-in-transaction blocker with `pg_terminate_backend`, knowing why cancel does nothing;
- prevent the next freeze with `idle_in_transaction_session_timeout`, a `lock_timeout` in migrations,
  `statement_timeout` and `transaction_timeout`, each with its unit.

Next, chapter 13: the deadlock at month end.
:::
