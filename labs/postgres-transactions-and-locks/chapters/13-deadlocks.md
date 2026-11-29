:::step{type=story title="The month-end settlement"}
1 December, 00:30. At month end, franchise recharge counters settle with Gridpay: money moves between each counter's
float wallet and the wallets of consumers who paid cash. Four settlement workers run at once. This morning, one
settlement out of a few thousand failed with:

```text
ERROR:  deadlock detected
```

The worker retried it and it went through, so nothing was lost. But it happens every month end, a little more each
time, and the finance team wants to know why. Nandini: "A deadlock is never bad luck. Two transactions took the same
locks in opposite orders. The server log says exactly which. Read it, then fix the order."

:::mission
Read the deadlock report in the server's log and name the two wallets; then change `settle` so that workers always lock
wallets in the same order and can never deadlock.
:::
:::

:::step{type=concept title="What a deadlock is"}
Chapter 11's `FOR UPDATE` and every UPDATE take **row locks**, held until the transaction ends. `settle(p_from, p_to,
amount)` updates the first wallet, writes an audit line (half a second), then updates the second. Two workers on the
same pair, in opposite directions:

:::diagram{name="pg-deadlock"}
Each worker holds one wallet and waits for the other's: a cycle that waiting cannot resolve, until Postgres aborts one; locking in meter_id order turns it into a queue.
:::

Worker 1 holds 1207 and waits for 3388; worker 2 holds 3388 and waits for 1207. Neither can ever finish: a
**deadlock**. Postgres does not wait for ever. When a session has waited for a lock longer than `deadlock_timeout`
(1 second by default), the **deadlock detector** looks at who waits for whom; if it finds a cycle, it aborts one of the
transactions with `ERROR 40P01 deadlock detected`. That transaction's changes are rolled back and its locks released,
so the other one finishes.

So a deadlock costs one failed transaction and about a second, not an outage. It is still a bug: each one is a failed
payment for the application to retry, and at month end they multiply.
:::

:::step{type=try title="Read the log"}
Gridpay's server writes its log to a file in its data folder (the lab starts it with `logging_collector=on`,
chapter 4). A superuser can read it from SQL with **`pg_read_file`**:

```sql
SELECT line
FROM regexp_split_to_table(pg_read_file('log/postgresql.log'), E'\n') AS line
WHERE line ~ 'deadlock detected|Process [0-9]+: |while updating tuple';
```

(`regexp_split_to_table` cuts the file into one row per line; `~` matches a regular expression.) The full report from
the setup's month-end run, captured:

```text
2026-11-29 13:07:44.172 UTC [821] ERROR:  deadlock detected
2026-11-29 13:07:44.172 UTC [821] DETAIL:  Process 821 waits for ShareLock on transaction 475986; blocked by process 822.
	Process 822 waits for ShareLock on transaction 475985; blocked by process 821.
	Process 821: SELECT settle(1207, 3388, 25000)
	Process 822: SELECT settle(3388, 1207, 18000)
2026-11-29 13:07:44.172 UTC [821] HINT:  See server log for query details.
2026-11-29 13:07:44.172 UTC [821] CONTEXT:  while updating tuple (21,91) in relation "wallets"
	SQL statement "UPDATE wallets SET balance_paise = balance_paise + p_amount WHERE meter_id = p_to"
	PL/pgSQL function settle(integer,integer,integer) line 7 at SQL statement
2026-11-29 13:07:44.172 UTC [821] STATEMENT:  SELECT settle(1207, 3388, 25000)
```

Every line has a job:

- **DETAIL** gives the cycle: 821 waits for 822's transaction, and 822 waits for 821's. "ShareLock on transaction"
  is how a row lock wait shows: a session waiting for a row waits for the transaction that locked it to end.
- The **Process** lines give each side's statement: `settle(1207, 3388, ...)` and `settle(3388, 1207, ...)`. Same
  pair, opposite directions.
- **CONTEXT** says where the victim was: its second UPDATE (line 7 of the function), on the row at `(21,91)`, a ctid
  (chapter 2).

With `log_lock_waits` (also on here), long lock waits that end without a deadlock are logged too, as you will see
in a moment.
:::

:::step{type=task task=read_deadlock title="Your turn: which wallets?" file="13-deadlocks/deadlock.sql" line="4-5"}
Find the two wallets in the log, and answer in `deadlock.sql`.

Step by step:

1. Paste the log query from the step before into `deadlock.sql` and run `psql -f deadlock.sql`. (The log holds every
   deadlock since the server started, including any from Check; the settlement workers' lines name the amounts
   25000 and 18000.)
2. Below it, answer with one row: `SELECT 1207 AS meter_a, 3388 AS meter_b;` with the two meter ids you found, smaller
   first.

Press **Check**. It reads the last row your file prints.
:::

:::step{type=concept title="The cure: one order for everyone"}
Deadlocks need a cycle, and a cycle needs two transactions taking the same locks in **different orders**. If every
transaction takes its locks in one agreed order, no cycle can form: whoever is second simply waits, holding nothing the
first needs.

For `settle`, the order can be "by meter_id": lock both wallets first, the smaller id first, then do the work.

```sql
PERFORM 1 FROM wallets WHERE meter_id IN (p_from, p_to) ORDER BY meter_id FOR UPDATE;
```

(`PERFORM` runs a query in PL/pgSQL and throws its rows away.) With `ORDER BY`, Postgres sorts the two rows before
locking them, so it locks 1207 then 3388, whichever direction the money flows. Captured with the fixed function and two
crossing workers:

```text
LOG:  process 841 still waiting for ShareLock on transaction 476053 after 200.039 ms
DETAIL:  Process holding the lock: 840. Wait queue: 841.
CONTEXT:  waiting for ShareLock on transaction 476053
	while locking tuple (318,81) in relation "wallets"
	SQL statement "SELECT 1 FROM wallets WHERE meter_id IN (p_from, p_to) ORDER BY meter_id FOR UPDATE"
LOG:  process 841 acquired ShareLock on transaction 476053 after 501.260 ms
```

Worker 841 waited half a second at the *first* lock, holding nothing, then got it and finished. A queue, not a cycle.
:::

:::step{type=predict title="Guess first"}
:::question
Instead of fixing the order, someone raises `deadlock_timeout` to 10 seconds. What happens to the month-end deadlocks?
:::
- [ ] They stop
- [x] They still happen; each one now blocks both workers for 10 seconds before one is aborted
- [ ] Postgres detects them sooner
:::explain
`deadlock_timeout` only decides how long a lock wait lasts before the (fairly costly) detector runs. The cycle is there
either way. Raising it is sensible on servers with many ordinary lock waits; it never cures deadlocks.
:::
:::

:::step{type=task task=ordered_updates title="Your turn: lock in one order" file="13-deadlocks/settle.sql" line="6-7"}
Make `settle` lock both wallets first, in meter_id order.

Step by step:

1. In `settle.sql`, replace the TODO with:
   `PERFORM 1 FROM wallets WHERE meter_id IN (p_from, p_to) ORDER BY meter_id FOR UPDATE;`
2. Keep the two UPDATEs and the audit line as they are.
3. Load it: `psql -f settle.sql`.
4. Try it in two terminals at the same moment: `SELECT settle(1207, 3388, 100);` and
   `SELECT settle(3388, 1207, 100);`. Both finish; one takes about twice as long.

The usual slip: **locking the rows in the order of the arguments**
(`... WHERE meter_id = p_from FOR UPDATE; ... WHERE meter_id = p_to FOR UPDATE;`). That is the same opposite order as
before, one statement earlier. Check runs the two crossing settlements together and expects both to succeed.

Press **Check**. It puts the two balances back afterwards.
:::

:::step{type=history title="Deadlocks and the dining philosophers"}
In 1965 Edsger Dijkstra set his students a problem that Tony Hoare later retold as five philosophers at a round
table, with one fork between each pair. Each needs two forks to eat. If every philosopher picks up the fork on the left first, they can all hold one fork and wait for ever.
His fix, number the forks and always pick up the lower number first, is tonight's fix: a single global order.

Databases chose a different default: let transactions lock freely, detect cycles, and abort a victim. Postgres's
detector runs only when a wait has lasted `deadlock_timeout`, because most waits end on their own long before that.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
After ERROR 40P01, what should the application do?
:::
- [ ] Nothing: the transaction was saved
- [x] Retry the whole transaction: it was rolled back
- [ ] Restart the database
:::explain
Like 40001 (chapter 11), 40P01 means "you lost a race; try again". Retrying makes a deadlock harmless; a consistent
lock order makes it rare or impossible.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A job updates many rows in one transaction: `UPDATE wallets SET ... WHERE meter_id IN (...)`, in whatever order the
list arrives. Another job does the same with a different list. How can they avoid deadlocking?
:::
- [ ] Use smaller transactions only
- [x] Lock the rows first in a fixed order: `SELECT ... WHERE meter_id IN (...) ORDER BY meter_id FOR UPDATE`, then update
- [ ] Use SERIALIZABLE
:::explain
A single UPDATE locks rows in the order it finds them, which depends on the plan. Taking the locks in sorted order
first removes the cycle. Smaller transactions make deadlocks rarer, not impossible.
:::
:::

:::step{type=deep-dive title="Go deeper: other deadlock shapes"}
**Foreign keys.** Inserting a child row takes `FOR KEY SHARE` on the parent (chapter 2's deep dive). Two transactions
that each insert children of two parents, in opposite orders, then update those parents, can deadlock too.

**Table locks.** An `ALTER TABLE` on two tables in one migration, run while an app touches the same tables in the
other order, can deadlock at the table level.

**Advisory locks** (chapter 11's deep dive) obey the same rule: take several in a fixed order.

**`log_lock_waits`** is how you find the near-misses before they become deadlocks: long waits on the same rows show
where the contention is.
:::

:::step{type=recap}
You can now:

- explain how a deadlock forms (two locks, opposite orders) and how Postgres breaks it (the detector, ERROR 40P01);
- read a deadlock report in the server log with `pg_read_file`: the cycle, each side's statement, and the row;
- prevent deadlocks by taking locks in one global order (`ORDER BY ... FOR UPDATE` first);
- treat 40P01 like 40001: retry the transaction.

Next, chapter 14: vacuum, bloat, and the transaction that kept the cleaner away.
:::
