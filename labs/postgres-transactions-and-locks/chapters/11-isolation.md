:::step{type=story title="Two recharges, one balance"}
Thursday. Rohan Patil recharged his meter twice within a second last night, ₹500 from his phone and ₹500 from his
wife's, because the app seemed stuck. Both payments went through at the bank. His wallet shows only one.

The same night, the credit desk granted Ojas Sawant **two** emergency credits, one for each of his meters, though the
rule says one per consumer. Both requests arrived at 02:14:07.

No error in any log. Every statement did exactly what it was written to do. "This is the hardest kind of bug," says
Nandini: "each transaction is correct alone, and wrong together. Tonight: isolation."

:::mission
Make two credits to the same wallet at the same moment both arrive; then make the emergency-credit rule hold even when
two requests race, with the SERIALIZABLE isolation level and a retry.
:::
:::

:::step{type=concept title="Snapshots"}
Chapter 2 showed that an UPDATE writes a new row version and keeps the old one. That is what lets Postgres give each
transaction a consistent view without making readers wait for writers: **MVCC**, multiversion concurrency control.
Each statement (or transaction) works from a **snapshot**: the set of transactions that had committed when it was
taken. Row versions written by anyone else after that are invisible to it.

When the snapshot is taken depends on the **isolation level**:

| Level | Snapshot taken | What can still go wrong |
|---|---|---|
| `READ COMMITTED` (the default) | at the start of **every statement** | lost updates, write skew |
| `REPEATABLE READ` | at the first statement of the transaction | write skew |
| `SERIALIZABLE` | as REPEATABLE READ, and Postgres also watches what each transaction read | nothing: the result is as if transactions ran one after another |

Captured: one session reads meter 777, another session adds ₹100 and commits, the first reads again.

```text
read committed: first read 138106, after the other session's commit 148106, after our own commit 148106
repeatable read: first read 148106, after the other session's commit 148106, after our own commit 158106
```

At READ COMMITTED, the second read sees the other commit. At REPEATABLE READ, the whole transaction keeps seeing the
world as it was at its first statement, and only after its own COMMIT does a new snapshot show the change.
:::

:::step{type=concept title="The lost update"}
The recharge API's `credit` function, in `credit.sql`, reads the balance, waits about 200 ms for the payment gateway,
and writes the balance it read plus the amount. Two credits for the same meter, started at the same moment:

:::diagram{name="pg-lost-update"}
Both sessions read 133,590, both write 183,590, and one recharge is lost; with FOR UPDATE, the second read waits and both arrive.
:::

```text
before: 133590
session 1: credit returned 183590 after 211 ms
session 2: credit returned 183590 after 211 ms
after: 183590  (expected 233590)
```

Both sessions read 133,590 before either wrote. Each wrote 133,590 + 50,000. The second write replaced the first:
a **lost update**. No error, no warning: at READ COMMITTED this is allowed.

There are three ways out:

1. **Do the arithmetic in the UPDATE**: `SET balance_paise = balance_paise + p_amount`. An UPDATE that finds its row
   changed by a transaction that just committed re-reads the newest version before applying its change. Best when the
   new value depends only on the old one.
2. **Lock the row when reading it**: `SELECT ... FOR UPDATE`. The row is locked until the transaction ends; a second
   `FOR UPDATE` on it waits, then reads the committed new balance. Best when the code must look at the value before
   deciding, as `credit` does.
3. **A stricter isolation level**: at REPEATABLE READ the second credit fails instead of overwriting:

```text
session 1: credit returned 233590 after 216 ms
session 2: ERROR 40001 could not serialize access due to concurrent update
```

Safe, but now the application must catch error 40001 and retry the whole transaction.
:::

:::step{type=predict title="Guess first"}
:::question
With `FOR UPDATE` added to the read, the two credits start at the same moment again. How long does the second one take?
:::
- [ ] About 200 ms, like the first
- [x] About 400 ms: it waits for the first transaction to commit, then does its own 200 ms of work
- [ ] It fails with an error
:::explain
Captured:

```text
before: 233590
session 1: credit returned 283590 after 216 ms
session 2: credit returned 333590 after 425 ms
after: 333590  (expected 333590)
```

Correct, and slower for the second one. Locks turn races into queues. Keep the work done while holding a lock short,
chapter 12's lesson in the making.
:::
:::

:::step{type=task task=lost_update title="Your turn: no more lost credits" file="11-isolation/credit.sql" line="8-9"}
Make `credit` lock the wallet's row when it reads it.

Step by step:

1. In `credit.sql`, delete the TODO, and add `FOR UPDATE` at the end of the `SELECT balance_paise INTO v_balance ...`
   line, before its semicolon.
2. Load it: `psql -f credit.sql`.
3. Test it with two psql windows (open a second terminal tab): in both, type `SELECT credit(4242, 50000);` and press
   Enter in one, then quickly in the other. The second one takes about twice as long, and the balance grows by 100,000.

The usual slip: **`FOR UPDATE` on a different query**, or adding it and forgetting to reload the function. Check calls
`credit` twice at once, as the recharge API would, and puts the wallet back afterwards.

Press **Check**.
:::

:::step{type=concept title="Write skew, and SERIALIZABLE"}
The emergency credit rule is harder. `grant_emergency(meter)` checks that the meter's consumer has no open emergency
credit, waits for the risk service, then inserts one. Ojas's two meters, 2210 and 41877, asked at the same moment:

```text
meter 2210: granted, credit id 2
meter 41877: granted, credit id 1
```

Two credits. Each transaction read "no open credit" and inserted a row the other never saw, and the two rows are
different rows, so no lock and no UPDATE conflict can catch it. This is **write skew**. REPEATABLE READ does not help
either: we tried it, and both were granted again.

`FOR UPDATE` has nothing to lock here: there is no row yet. (You could lock the consumer's row instead; that works,
and every such rule needs its own lock, which is easy to forget.)

**SERIALIZABLE** watches what every transaction *read*, not only what it wrote. When two transactions read data the
other then changed, in a pattern no serial order could explain, Postgres cancels one of them:

```text
meter 2210: ERROR 40001 could not serialize access due to read/write dependencies among transactions
meter 41877: granted, credit id 4
```

The rule holds. The price: **the application must retry** a transaction that fails with SQLSTATE `40001`
(`serialization_failure`), from the beginning. We wrote the retry the way the credit desk's service does, and watched:

```text
meter 2210, attempt 1: could not serialize access due to read/write dependencies among transactions -> retry
meter 41877, attempt 1: granted, credit id 5
meter 2210, attempt 2: could not serialize access due to read/write dependencies among transactions -> retry
meter 2210, attempt 3: refused: consumer 2210 already has an open emergency credit
```

The second attempt started before 41877's transaction had committed, so it failed again. The third saw the committed
credit and refused cleanly. Retry more than once, and with a short pause between attempts.
:::

:::step{type=task task=serializable_retry title="Your turn: SERIALIZABLE for the credit desk" file="11-isolation/isolation.sql" line="3-4"}
Make every transaction of the `credit_desk` role SERIALIZABLE.

Step by step:

1. In `isolation.sql`: `ALTER ROLE credit_desk SET default_transaction_isolation = 'serializable';`
2. Run it. Role settings apply to **new** sessions: `PGUSER=credit_desk psql -c "SHOW default_transaction_isolation"`
   says `serializable`.
3. `grant_emergency` itself does not change: SERIALIZABLE protects any code that reads and then decides, without
   knowing which rows to lock.

The usual slip: **REPEATABLE READ.** It stops lost updates, not write skew: both credits are granted. Check runs two
requests for Ojas's meters at the same moment, retrying on 40001 as the service does, and expects one grant and one
refusal.

Press **Check**. It removes the credits it created.
:::

:::step{type=history title="Snapshots in Postgres"}
:::timeline
- **1999** PostgreSQL 6.5 brings MVCC, mostly the work of Vadim Mikheev: readers no longer wait for writers.
- **2008** Michael Cahill, Uwe Röhm and Alan Fekete publish Serializable Snapshot Isolation: how to make snapshots truly serializable by tracking read/write dependencies.
- **2011** PostgreSQL 9.1 implements it, by Kevin Grittner and Dan Ports. Before that, Postgres's SERIALIZABLE was what REPEATABLE READ is today.
:::

Postgres was one of the first widely used databases to offer true serializability without locking every row read, and
it is still the strongest guarantee you can ask a database for.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which change alone would also have stopped Rohan's lost recharge?
:::
- [ ] Running the credit at REPEATABLE READ, without retrying
- [x] Writing `UPDATE wallets SET balance_paise = balance_paise + p_amount`, without reading the balance first
- [ ] An index on wallets.meter_id
:::explain
An UPDATE with arithmetic on the column re-reads the newest committed version when it has to wait. At REPEATABLE READ
without a retry, the second credit would fail, and Rohan's money would still not arrive.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your app runs at SERIALIZABLE. What must it do with SQLSTATE 40001?
:::
- [ ] Show the user an error
- [x] Run the whole transaction again from the start, a few times, before giving up
- [ ] Ignore it: the data was saved
:::explain
A serialization failure means "this transaction lost a race; try again". Nothing it did was saved. Most drivers and
frameworks have a retry helper for it.
:::
:::

:::step{type=deep-dive title="Go deeper: locks you can ask for"}
**Row locks.** `FOR UPDATE` (to change the row), `FOR NO KEY UPDATE` (to change it without touching its key, weaker),
`FOR SHARE` and `FOR KEY SHARE` (to keep it from changing or being deleted). Chapter 2's `xmax`-as-a-lock was a
`FOR KEY SHARE` taken by a foreign key check.

**`NOWAIT` and `SKIP LOCKED`.** `FOR UPDATE NOWAIT` fails at once instead of waiting. `FOR UPDATE SKIP LOCKED` skips
rows others have locked: the standard way to build a job queue in Postgres, where many workers each take a different
job.

**Advisory locks.** `pg_advisory_xact_lock(42)` locks a number of your choosing, for rules that have no row to lock
("one emergency credit per consumer" could lock the consumer's id).

**Read-only serializable.** `SET TRANSACTION READ ONLY DEFERRABLE` at SERIALIZABLE waits for a safe snapshot and then
never fails: ideal for long reports.
:::

:::step{type=recap}
You can now:

- explain snapshots and MVCC, and what each isolation level sees;
- recognise a lost update, and prevent it with arithmetic in the UPDATE or with `SELECT ... FOR UPDATE`;
- explain write skew, why row locks and REPEATABLE READ miss it, and how SERIALIZABLE catches it;
- set a role's default isolation, and retry on SQLSTATE 40001, more than once.

Next, chapter 12: recharges are frozen, and someone is holding a lock.
:::
