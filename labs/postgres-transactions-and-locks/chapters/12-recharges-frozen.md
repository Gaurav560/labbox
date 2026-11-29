:::step{type=story title="23:05: every recharge hangs"}
Friday, 23:05. The recharge app spins and spins. No errors, no timeouts yet, just nothing: every recharge for every
meter is waiting. The database server's CPU is idle. Within minutes, prepaid meters with an empty balance will start
switching off for the night.

The day's deploy included a small migration, a new column on `wallets` for low-balance alerts. "Adding a column with a
default is instant in modern Postgres," says the developer on the call. It is. So why has it been running for ten
minutes?

Nandini, calmly: "Nothing is slow. Something is waiting. Find what it waits for."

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
| `ACCESS EXCLUSIVE` | most `ALTER TABLE`, `DROP`, `TRUNCATE`, `VACUUM FULL` | **everything**, even a SELECT |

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
`blockers.sql` lists the sessions on `gridpay` with **`pg_blocking_pids(pid)`**, the sessions each one waits for.
Captured right after the incident started:

```text
 pid | application_name |        state        | wait_event_type | wait_event | blocked_by | in_transaction_for |                     query
-----+------------------+---------------------+-----------------+------------+------------+--------------------+-----------------------------------------------
 722 | tariff-analysis  | idle in transaction | Client          | ClientRead | {}         | 00:00:01.015669    | SELECT tariff, count(*), sum(balance_paise) F
 725 | migration        | active              | Lock            | relation   | {722}      | 00:00:00.784473    | ALTER TABLE wallets ADD COLUMN low_balance_al
 728 | recharge-api     | active              | Lock            | relation   | {725}      | 00:00:00.198776    | UPDATE wallets SET balance_paise = balance_pa
 729 | recharge-api     | active              | Lock            | relation   | {725}      | 00:00:00.197551    | UPDATE wallets SET balance_paise = balance_pa
 727 | recharge-api     | active              | Lock            | relation   | {725}      | 00:00:00.197107    | UPDATE wallets SET balance_paise = balance_pa
```

Read it bottom-up. The recharges (`wait_event_type Lock`) are blocked by **725**, the migration. The migration is
blocked by **722**. And 722 is blocked by nobody: it is the **root**. Its state, `idle in transaction`, says it began a
transaction, ran a query, and has done nothing since: an analyst ran a report in a transaction and went home. Its
`wait_event ClientRead` means the server is waiting for the client to send the next command, which will never come.

`pg_locks` shows the same chain from the locks' side:

```text
 pid | application_name |        mode         | granted
-----+------------------+---------------------+---------
 722 | tariff-analysis  | AccessShareLock     | t
 725 | migration        | AccessExclusiveLock | f
 727 | recharge-api     | RowExclusiveLock    | f
 728 | recharge-api     | RowExclusiveLock    | f
 729 | recharge-api     | RowExclusiveLock    | f
```

The recharges' `RowExclusiveLock` does not conflict with the analysis's `AccessShareLock`. They wait only because the
migration's request arrived first.
:::

:::step{type=predict title="Guess first"}
:::question
You run `pg_cancel_backend` on 722, the idle-in-transaction session. What happens?
:::
- [ ] Its transaction rolls back and everything is unblocked
- [x] Nothing: cancel stops a running query, and 722 runs none; it stays idle in transaction, holding its lock
- [ ] The migration is cancelled instead
:::explain
Captured: `pg_cancel_backend` returned `t` (the signal was delivered), and 722 was still `idle in transaction` a moment
later. Chapter 1's rule: when there is nothing to cancel, terminate.
:::
:::

:::step{type=task task=kill_blocker title="Your turn: unfreeze the recharges" file="12-recharges-frozen/blockers.sql" line="10-11"}
End the session at the root of the chain.

Step by step:

1. Run `psql -f blockers.sql` and follow `blocked_by` to the session that blocks others and waits for nobody.
2. Below the TODO, end it:
   `SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE application_name = 'tariff-analysis' AND state = 'idle in transaction';`
   (or with its pid).
3. Run the file again. The chain is gone: the analysis's transaction was rolled back, the migration got its lock,
   added the column in milliseconds and finished, and the three recharges went through:

```text
 pid | application_name | state | wait_event_type | wait_event | blocked_by | in_transaction_for | query
-----+------------------+-------+-----------------+------------+------------+--------------------+-------
(0 rows)
```

`\d wallets` now shows the new `low_balance_alert` column.

The usual slip: **terminating the waiting recharges or the migration.** They are victims, not the cause: the
recharges come back (the API retries), and the analysis still holds its lock. Terminating the migration does unfreeze
the recharges, but the migration must then run again, and it will queue behind the same forgotten session.

Press **Check**. It tries a recharge for meter 4242 with a 2-second lock timeout, inside a transaction it rolls back.
:::

:::step{type=concept title="Timeouts that prevent the next freeze"}
Three settings turn tonight's incident from "frozen until someone notices" into "a short wait and a clear error":

| Setting | Ends | Where to set it |
|---|---|---|
| `idle_in_transaction_session_timeout` | a session idle inside a transaction for longer than this | on the database, for everyone |
| `lock_timeout` | a statement that waits longer than this for a lock | in migrations, before the `ALTER TABLE` |
| `statement_timeout` | a statement that runs longer than this, waiting or not | per role, for apps and reports |

The idle timeout in action, on a session that began a transaction and then went quiet for longer than a 2-second
timeout:

```text
BEGIN
 ?column?
----------
        1
FATAL:  terminating connection due to idle-in-transaction timeout
server closed the connection unexpectedly
```

Its transaction is rolled back and its locks released, without anyone being woken up at 23:05.

And the migration should have protected itself: `SET lock_timeout = '3s';` before the `ALTER TABLE`. Waiting for the
lock, it would have given up after 3 seconds with `canceling statement due to lock timeout`, the recharges queued
behind it would have continued, and the deploy could simply try again later. A migration that can wait for ever is a
migration that can freeze production.
:::

:::step{type=task task=idle_timeout title="Your turn: no more forgotten transactions" file="12-recharges-frozen/timeout.sql" line="4-5"}
Set an idle-in-transaction timeout on the `gridpay` database.

Step by step:

1. In `timeout.sql`: `ALTER DATABASE gridpay SET idle_in_transaction_session_timeout = '60s';`
2. Run it. Database settings apply to **new** sessions: open a new psql and run
   `SHOW idle_in_transaction_session_timeout;` to see `1min`.
3. Try it: `BEGIN; SELECT 1;`, then wait more than a minute and type `SELECT 2;`.

How long? Long enough for a person typing in psql or a slow batch step, short enough that a forgotten session cannot
freeze recharges for long. One minute is a common choice for application databases. Check accepts anything from 1
second to 5 minutes, but not 0, which means "never".

Press **Check**.
:::

:::step{type=history title="Lock queues in production"}
Tonight's incident is one of the most common Postgres outages, and it is invisible in every metric that measures
*work*: CPU, disk and query times all look calm while everything waits.

:::timeline
- **2013** PostgreSQL 9.3 adds `lock_timeout`.
- **2016** PostgreSQL 9.6 adds `idle_in_transaction_session_timeout` and `pg_blocking_pids()`.
- **2018** PostgreSQL 11 makes `ADD COLUMN ... DEFAULT` instant: no rewrite, only a moment of the strongest lock, which is exactly why the queue, not the work, froze tonight.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why did recharges wait, though their lock does not conflict with the analysis's?
:::
- [ ] Postgres locks the whole database during a migration
- [x] Lock requests are granted in order: the migration's conflicting request was already waiting, and the recharges queued behind it
- [ ] The analysis was using all the CPU
:::explain
The waiting ACCESS EXCLUSIVE request blocks everything that arrives after it. That is why a migration should always
run with a short `lock_timeout`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `idle in transaction` in pg_stat_activity tell you?
:::
- [ ] The session is idle and harmless
- [x] It opened a transaction and is waiting for its client; it still holds every lock (and old snapshot) it took
- [ ] It is waiting for a lock
:::explain
And it holds back VACUUM too (chapter 14). An idle-in-transaction session that is minutes old is almost always a bug or
a forgotten terminal.
:::
:::

:::step{type=deep-dive title="Go deeper: safe migrations and lock monitoring"}
**Safe migration pattern.** `SET lock_timeout = '3s';` then the DDL, with a few retries spaced out. Split big changes:
add a column without a costly rewrite, fill it in batches, then add constraints `NOT VALID` and validate them later
(chapter 10's deep dive). Build indexes `CONCURRENTLY` (chapter 5).

**`log_lock_waits`** (on in this lab) writes a line to the server log whenever a lock wait lasts longer than
`deadlock_timeout` (1 s), with who waited for whom: the evidence for an incident you were not awake for.

**Row locks.** UPDATEs on the same row wait for each other too (chapter 11), and show `wait_event transactionid`
instead of `relation`. `pg_blocking_pids` follows both kinds.

**Kill switches in pools.** PgBouncer (chapter 15) and many frameworks can also cap transaction time on the client side.
:::

:::step{type=recap}
You can now:

- explain table lock modes, which conflict, and why a lock lasts until the transaction ends;
- explain the lock queue, and why a waiting ACCESS EXCLUSIVE request freezes everything behind it;
- follow a blocking chain with `pg_blocking_pids` and `pg_locks` to its root;
- end an idle-in-transaction blocker with `pg_terminate_backend`, knowing why cancel does nothing;
- prevent the next freeze with `idle_in_transaction_session_timeout`, `lock_timeout` in migrations and
  `statement_timeout`.

Next, chapter 13: the deadlock at month end.
:::
