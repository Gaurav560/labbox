:::step{type=story title="₹800 that went nowhere"}
Wednesday, 10:00. Ojas Sawant moved flats last week. The support desk moved his ₹800 balance from his old meter,
2210, to the new flat's meter, 41877. Today the new meter switched off for lack of balance. The old meter's wallet
says 0. The new one never received a paisa.

Nandini reads the support tool's script, `move_balance.sql`, and the evening's log, and finds a second problem while
she is there: one wallet, 3171, is at **−₹25**. The old app took one recharge's fee twice. "A wallet below zero should
be impossible," she says. "And money should never leave one wallet without arriving in another. The database can
promise both. The app cannot."

This is Part 3: many things happening at once, and how Postgres keeps them correct. It starts with one session, and
the oldest promise in databases: all or nothing.

:::mission
Make negative balances impossible, enforced by the database itself; then write a transfer that either fully happens or
does not happen at all.
:::
:::

:::step{type=concept title="Where did the money go?"}
The support tool's script, captured on tonight's database:

```text
gridpay=# SELECT meter_id, balance_paise FROM wallets WHERE meter_id IN (2210, 41877) ORDER BY meter_id;
 meter_id | balance_paise
----------+---------------
     2210 |         80000
    41877 |          1200
gridpay=# \i move_balance.sql
UPDATE 1
UPDATE 0
gridpay=# SELECT meter_id, balance_paise FROM wallets WHERE meter_id IN (2210, 41877) ORDER BY meter_id;
 meter_id | balance_paise
----------+---------------
     2210 |             0
    41877 |          1200
```

`UPDATE 0`. The agent typed the new meter as 418777, one 7 too many. There is no such meter, so the second UPDATE
matched nothing. **An UPDATE that matches no row is not an error**: it changes zero rows and reports success. The first
UPDATE had already been saved, on its own: psql, like most clients, runs each statement in its own transaction
(**autocommit**) unless you say otherwise. ₹800 left, nothing arrived.

Two separate failures: the script did not check that each step did what it should, and the two steps were not one unit.
:::

:::step{type=concept title="Transactions: all or nothing"}
A **transaction** groups statements so they succeed or fail together. `BEGIN` starts one; `COMMIT` makes its changes
permanent and visible to everyone at once; `ROLLBACK` throws them all away.

```sql
BEGIN;
UPDATE wallets SET balance_paise = balance_paise - 80000 WHERE meter_id = 2210;
UPDATE wallets SET balance_paise = balance_paise + 80000 WHERE meter_id = 41877;
COMMIT;
```

When anything fails inside a transaction, Postgres marks the whole transaction as failed. Captured:

```text
gridpay=# BEGIN;
gridpay=*# UPDATE wallets SET balance_paise = balance_paise - 500 WHERE meter_id = 4;
UPDATE 1
gridpay=*# SELECT 1/0;
ERROR:  division by zero
gridpay=!# SELECT balance_paise FROM wallets WHERE meter_id = 4;
ERROR:  current transaction is aborted, commands ignored until end of transaction block
gridpay=!# ROLLBACK;
gridpay=# SELECT balance_paise FROM wallets WHERE meter_id = 4;
 balance_paise
---------------
           800
```

The prompt shows it: `=*#` inside a transaction, `=!#` inside a failed one. Nothing more runs until `ROLLBACK`, and the
UPDATE is undone: meter 4 still has 800.

A **savepoint** is a point inside a transaction you can roll back to without losing everything:

```text
gridpay=# BEGIN;
gridpay=*# UPDATE wallets SET balance_paise = balance_paise - 500 WHERE meter_id = 4;
UPDATE 1
gridpay=*# SAVEPOINT before_fee;
gridpay=*# UPDATE wallets SET balance_paise = balance_paise - 500 WHERE meter_id = 4;
ERROR:  new row for relation "wallets" violates check constraint "wallets_balance_not_negative"
DETAIL:  Failing row contains (4, -200, 2026-11-28 17:30:00+00).
gridpay=!# ROLLBACK TO SAVEPOINT before_fee;
gridpay=*# SELECT balance_paise FROM wallets WHERE meter_id = 4;
 balance_paise
---------------
           300
gridpay=*# ROLLBACK;
```

That error comes from the constraint you are about to create.
:::

:::step{type=concept title="Constraints: rules the database enforces"}
A **CHECK constraint** is a rule checked on every row, on every INSERT and UPDATE, from every application, script and
person: `CHECK (balance_paise >= 0)`. A statement that would break it fails, and with it the transaction.

You cannot add a rule that the table already breaks:

```text
gridpay=# ALTER TABLE wallets ADD CONSTRAINT wallets_balance_not_negative CHECK (balance_paise >= 0);
ERROR:  check constraint "wallets_balance_not_negative" of relation "wallets" is violated by some row
```

Repair the data first. Here Gridpay takes the loss: the negative balance becomes 0 (the double fee is refunded
separately). Then the constraint goes on, and from then on:

```text
gridpay=# UPDATE wallets SET balance_paise = balance_paise - 900 WHERE meter_id = 4;
ERROR:  new row for relation "wallets" violates check constraint "wallets_balance_not_negative"
DETAIL:  Failing row contains (4, -100, 2026-11-28 17:30:00+00).
```

Postgres's other constraints work the same way: `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY` (a value must exist
in another table) and `EXCLUDE`. Every rule that must always hold belongs in the database, where no code path can
skip it.
:::

:::step{type=task task=no_negative title="Your turn: no wallet below zero" file="10-all-or-nothing/wallets.sql" line="4-5"}
Repair the bad wallet and add the rule.

Step by step:

1. Run `psql -f wallets.sql`: the query at the top shows meter 3171 at −2500.
2. Below the TODO: `UPDATE wallets SET balance_paise = 0 WHERE balance_paise < 0;`
3. Then `ALTER TABLE wallets ADD CONSTRAINT wallets_balance_not_negative CHECK (balance_paise >= 0);`
4. Run the file. Try to break the rule yourself:
   `UPDATE wallets SET balance_paise = -1 WHERE meter_id = 1;` fails with `violates check constraint`.

The usual slips: **adding the constraint first** (refused, as above), and **deleting the bad wallet** to make the
constraint fit (meter 3171 is a real consumer; Check counts the wallets).

Press **Check**.
:::

:::step{type=concept title="A function is one transaction"}
A **PL/pgSQL function** (Postgres's own procedural language: SQL plus variables, IF and loops) always runs inside one
transaction, the caller's. If it raises an error anywhere, every change it made is undone. So a function is a natural
home for "all or nothing".

Two details make the difference between a transfer that is safe and one that only looks safe:

- **`FOUND`** is a variable PL/pgSQL sets after every statement: true if it touched at least one row. After an UPDATE,
  `IF NOT FOUND THEN RAISE EXCEPTION ...` turns a silent `UPDATE 0` into an error, and the error rolls everything back.
- **`RAISE EXCEPTION 'no wallet for meter %', p_to;`** stops the function with an error; `%` is replaced by the value.

Why FOUND matters even with constraints: meter **50001** was installed this morning, and its wallet is only created on
its first recharge. The meter exists, so `transfers`' foreign key to `meters` is satisfied, and the wallet does not.
We tried a transfer written without the FOUND checks:

```text
gridpay=# SELECT transfer(1, 50001, 500);
 transfer
----------

gridpay=# SELECT * FROM transfers;
 id | from_meter | to_meter | amount_paise |          created_at
----+------------+----------+--------------+-------------------------------
  3 |          1 |    50001 |          500 | 2026-11-29 12:48:32.711699+00
```

"Success", a row in `transfers`, and ₹5 gone from meter 1 into a wallet that does not exist. The same bug as the
support tool's, inside a function.
:::

:::step{type=predict title="Guess first"}
:::question
Your transfer function takes 90,000 paise from meter 4, which has 800. The CHECK constraint exists. Do you also need an
`IF balance < amount` test in the function?
:::
- [ ] Yes: otherwise the balance goes negative
- [x] No: the first UPDATE breaks the CHECK constraint, which raises an error and rolls back the whole function
- [ ] Yes: constraints do not apply inside functions
:::explain
Captured with the finished function:

```text
gridpay=# SELECT transfer(4, 1, 90000);
ERROR:  new row for relation "wallets" violates check constraint "wallets_balance_not_negative"
DETAIL:  Failing row contains (4, -89200, 2026-11-29 12:48:15.517382+00).
CONTEXT:  SQL statement "UPDATE wallets SET balance_paise = balance_paise - p_amount, updated_at = now() WHERE meter_id = p_from"
PL/pgSQL function transfer(integer,integer,integer) line 3 at SQL statement
```

A check in the function could give a friendlier message, but the constraint is the guarantee: it also protects against
every other code path.
:::
:::

:::step{type=task task=atomic_transfer title="Your turn: transfer, all or nothing" file="10-all-or-nothing/transfer.sql" line="6-7"}
Write `transfer(p_from, p_to, p_amount)` in `transfer.sql`.

Step by step:

1. Replace the TODO and the `RAISE EXCEPTION 'transfer is not written yet';` line with:
   - `UPDATE wallets SET balance_paise = balance_paise - p_amount, updated_at = now() WHERE meter_id = p_from;`
   - `IF NOT FOUND THEN RAISE EXCEPTION 'no wallet for meter %', p_from; END IF;`
   - the same two lines for `p_to`, adding instead of taking
   - `INSERT INTO transfers (from_meter, to_meter, amount_paise) VALUES (p_from, p_to, p_amount);`
2. Load it: `psql -f transfer.sql` (and again after every change).
3. Try the three cases:

```text
gridpay=# SELECT transfer(2210, 41877, 1500);
 transfer
----------

gridpay=# SELECT transfer(4, 1, 90000);
ERROR:  new row for relation "wallets" violates check constraint "wallets_balance_not_negative"
gridpay=# SELECT transfer(2210, 418777, 500);
ERROR:  no wallet for meter 418777
CONTEXT:  PL/pgSQL function transfer(integer,integer,integer) line 9 at RAISE
gridpay=# SELECT meter_id, balance_paise FROM wallets WHERE meter_id IN (2210, 41877, 4) ORDER BY 1;
 meter_id | balance_paise
----------+---------------
        4 |           800
     2210 |         78500
    41877 |          2700
```

Only the good transfer changed anything. The typo transfer took 500 paise from 2210 in its first UPDATE, then failed,
and the failure undid it: 2210 has 78,500, not 78,000.

The usual slip: **leaving out the `FOUND` checks.** Check transfers to meter 50001, which has no wallet, and expects an
error with nothing changed.

Press **Check**. It runs every transfer inside a transaction it rolls back, so your balances stay as they are.
:::

:::step{type=history title="The transaction"}
In 1981, Jim Gray of Tandem Computers published "The Transaction Concept: Virtues and Limitations", describing a
transaction as a unit of work that is atomic, consistent and durable. Two years later, Theo Härder and Andreas Reuter
named the four properties that every database course still lists: **ACID**.

:::photo{src="/lesson-images/postgres/jim-gray.webp" alt="Jim Gray, white-bearded, in a jacket and red tie, speaking on a stage in front of a large screen showing his own image" credit="Microsoft Research" license="CC BY-SA 3.0 US" source="https://commons.wikimedia.org/wiki/File%3AJim_Gray_Computing_in_the_21st_Century_2006.jpg"}
Jim Gray speaking at the Computing in the 21st Century conference in Beijing, October 2006.
:::

| Letter | Means | In Postgres |
|---|---|---|
| **A**tomicity | all of a transaction or none of it | tonight: BEGIN, COMMIT, ROLLBACK, a function |
| **C**onsistency | every rule holds before and after | tonight: constraints |
| **I**solation | transactions running at the same time do not see each other's half-done work | chapter 11 |
| **D**urability | committed means it survives a crash | chapter 3, the WAL |

Jim Gray received the Turing Award in 1998 for his work on databases and transaction processing.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In psql, without `BEGIN`, you run two UPDATEs and the second fails. What happened to the first?
:::
- [ ] It was rolled back too
- [x] It was committed already: in autocommit, each statement is its own transaction
- [ ] It waits for a COMMIT
:::explain
That is exactly how Ojas's ₹800 left. Group statements that belong together in one transaction, or one function.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where should "a wallet is never negative" be enforced?
:::
- [ ] In the recharge app, before each UPDATE
- [x] In the database, with a CHECK constraint, so that every app, script and person is held to it
- [ ] In a nightly report that finds negative wallets
:::explain
Checks in the app are good for friendly messages. The guarantee must live where every write passes.
:::
:::

:::step{type=deep-dive title="Go deeper: transactions in practice"}
**Procedures.** `CREATE PROCEDURE` (called with `CALL`) may run `COMMIT` and `ROLLBACK` inside itself, which a function
cannot: useful for batch jobs that commit every thousand rows.

**Exceptions inside PL/pgSQL.** A `BEGIN ... EXCEPTION WHEN ... THEN ... END;` block inside a function is a savepoint:
the block's changes are undone and the function goes on. Handy, and each one costs a little.

**Deferrable constraints.** `UNIQUE` and foreign keys can be declared `DEFERRABLE INITIALLY DEFERRED`: checked at COMMIT
instead of at each statement, for changes that pass through a temporary rule break.

**`NOT VALID`.** On a huge table, `ADD CONSTRAINT ... NOT VALID` applies the rule to new writes at once, and
`VALIDATE CONSTRAINT` checks the old rows later without blocking writes.

**Idempotency.** If the app's connection drops just after COMMIT, it cannot know whether the transfer happened (chapter
3's crash test saw exactly that). Give each transfer a unique request id with a UNIQUE constraint, so that retrying is
safe.
:::

:::step{type=recap}
You can now:

- explain autocommit, and why `UPDATE 0` is not an error;
- group statements with BEGIN, COMMIT and ROLLBACK, recognise an aborted transaction, and use savepoints;
- repair data and add a CHECK constraint, and say why rules belong in the database;
- write a PL/pgSQL function that is one transaction, with FOUND checks that turn silent failures into errors;
- name the ACID properties and where Postgres provides each.

Next, chapter 11: two recharges at the same moment, and isolation.
:::
