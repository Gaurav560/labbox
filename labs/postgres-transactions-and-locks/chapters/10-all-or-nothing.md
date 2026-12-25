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
Tonight's database has the wallets as they were before the move. Run the support tool's script, with a look at both wallets
before and after:

```bash run
cd /workspace/10-all-or-nothing
psql <<'SQL'
SELECT meter_id, balance_paise FROM wallets WHERE meter_id IN (2210, 41877) ORDER BY meter_id;
\i move_balance.sql
SELECT meter_id, balance_paise FROM wallets WHERE meter_id IN (2210, 41877) ORDER BY meter_id;
SQL
```

```text
 meter_id | balance_paise 
----------+---------------
     2210 |         80000
    41877 |          1200
(2 rows)

UPDATE 1
UPDATE 0
 meter_id | balance_paise 
----------+---------------
     2210 |             0
    41877 |          1200
(2 rows)
```

(`\i` runs a file of SQL, like `psql -f`.)

Look at `UPDATE 0`. The agent typed the new meter as 418777, one 7 too many. There is no such meter, so the second UPDATE
matched nothing. **An UPDATE that matches no row is not an error**: it changes zero rows and reports success. The first
UPDATE had already been saved, on its own: psql, like most clients, runs each statement in its own transaction
(**autocommit**) unless you say otherwise. ₹800 left, nothing arrived.

Two separate failures: the script did not check that each step did what it should, and the two steps were not one unit.

Put the ₹800 back into the old wallet. At the end of the chapter you move them properly:

```bash run
psql -c "UPDATE wallets SET balance_paise = 80000 WHERE meter_id = 2210"
```

```text
UPDATE 1
```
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

When anything fails inside a transaction, Postgres marks the whole transaction as failed. Try it with meter 4, which has 800
paise. `SELECT 1/0` stands for any statement that goes wrong half way:

```bash run
psql <<'SQL'
BEGIN;
UPDATE wallets SET balance_paise = balance_paise - 500 WHERE meter_id = 4;
SELECT 1/0;
SELECT balance_paise FROM wallets WHERE meter_id = 4;
ROLLBACK;
SELECT balance_paise FROM wallets WHERE meter_id = 4;
SQL
```

```text
BEGIN
UPDATE 1
ERROR:  division by zero
ERROR:  current transaction is aborted, commands ignored until end of transaction block
ROLLBACK
 balance_paise 
---------------
           800
(1 row)
```

After the error nothing more runs, not even a simple SELECT, until `ROLLBACK`. And the UPDATE is undone: meter 4 still has
800. When you type statements into `psql` one by one, its prompt shows where you are: `gridpay=#` outside a transaction,
`gridpay=*#` inside one, `gridpay=!#` inside a failed one.

A **savepoint** is a point inside a transaction to which you can roll back without losing everything. Here the second
statement fails, because there is no meter 999999, and only that part is given up:

```bash run
psql <<'SQL'
BEGIN;
UPDATE wallets SET balance_paise = balance_paise - 500 WHERE meter_id = 4;
SAVEPOINT before_log;
INSERT INTO transfers (from_meter, to_meter, amount_paise) VALUES (4, 999999, 500);
ROLLBACK TO SAVEPOINT before_log;
SELECT balance_paise FROM wallets WHERE meter_id = 4;
ROLLBACK;
SQL
```

```text
BEGIN
UPDATE 1
SAVEPOINT
ERROR:  insert or update on table "transfers" violates foreign key constraint "transfers_to_meter_fkey"
DETAIL:  Key (to_meter)=(999999) is not present in table "meters".
ROLLBACK
 balance_paise 
---------------
           300
(1 row)

ROLLBACK
```

The transaction went on after the error, with the first UPDATE still in it: 300. The last ROLLBACK then undid that too.
:::

:::step{type=concept title="Constraints: rules the database enforces"}
A **CHECK constraint** is a rule checked on every row, on every INSERT and UPDATE, from every application, script and
person: `CHECK (balance_paise >= 0)`. A statement that would break it fails, and with it the transaction.

Try one on a small table of prices per unit of electricity. The old app left a mistake in it, a price below zero:

```bash run
psql <<'SQL'
CREATE TABLE rates (tariff text PRIMARY KEY, paise_per_unit integer NOT NULL);
INSERT INTO rates VALUES ('residential', 650), ('commercial', -1100);
ALTER TABLE rates ADD CONSTRAINT rates_positive CHECK (paise_per_unit > 0);
UPDATE rates SET paise_per_unit = 1100 WHERE tariff = 'commercial';
ALTER TABLE rates ADD CONSTRAINT rates_positive CHECK (paise_per_unit > 0);
UPDATE rates SET paise_per_unit = 0 WHERE tariff = 'residential';
DROP TABLE rates;
SQL
```

```text
CREATE TABLE
INSERT 0 2
ERROR:  check constraint "rates_positive" of relation "rates" is violated by some row
UPDATE 1
ALTER TABLE
ERROR:  new row for relation "rates" violates check constraint "rates_positive"
DETAIL:  Failing row contains (residential, 0).
DROP TABLE
```

The first `ALTER TABLE` is refused: you cannot add a rule that the table already breaks. So the order is: repair the data, then
add the rule. From then on the database refuses every statement that would break it, and says which row and which rule. The
name after `ADD CONSTRAINT` is yours to choose, and it is what people will read in the error message.

Postgres's other constraints work the same way: `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY` (a value must exist
in another table) and `EXCLUDE`. Every rule that must always hold belongs in the database, where no code path can
skip it.
:::

:::step{type=task task=no_negative title="Your turn: no wallet below zero" file="10-all-or-nothing/wallets.sql" line="4-5"}
One wallet is below zero, and nothing stops the next one. Make negative balances impossible. In `wallets.sql`:

1. repair the bad wallet: Gridpay takes the loss, so its balance becomes 0 (the double fee is refunded separately);
2. add the rule to `wallets`, as a constraint with the name `wallets_balance_not_negative`: a balance is zero or more.

The file starts with a query that lists the wallets below zero. Run it before and after you write the rest:

```bash
cd /workspace/10-all-or-nothing
psql -f wallets.sql
```

The first time it prints the bad wallet. Once the rule is in place, try to break it yourself:

```bash
psql -c "UPDATE wallets SET balance_paise = -1 WHERE meter_id = 1"
```

```text
ERROR:  new row for relation "wallets" violates check constraint "wallets_balance_not_negative"
DETAIL:  Failing row contains (1, -1, 2026-11-28 17:30:00+00).
```

The usual slips: **adding the rule first** (refused, as you saw with the prices), and **deleting the bad wallet** to make the
rule fit. Meter 3171 belongs to a real consumer, and Check counts the wallets. The slip that costs most is **an `UPDATE` without its
`WHERE`**: it empties fifty thousand wallets, not one, so Check looks at the others as well.

Press **Check**.
:::

:::step{type=concept title="A function is one transaction"}
A **PL/pgSQL function** (Postgres's own procedural language: SQL plus variables, IF and loops) always runs inside one
transaction, the caller's. If it raises an error anywhere, every change it made is undone. So a function is a natural
home for "all or nothing".

Two details make the difference between a transfer that is safe and one that only looks safe:

- **`FOUND`** is a variable that PL/pgSQL sets after an INSERT, an UPDATE, a DELETE and a `SELECT ... INTO`: true if the statement
  touched at least one row. After an UPDATE, `IF NOT FOUND THEN ... END IF;` catches a silent `UPDATE 0`. Ask it directly after
  the statement you mean, because the next one sets it again. (SQL that you build as a text and run with `EXECUTE` does not set it.)
- **`RAISE EXCEPTION 'text %', value;`** stops the function with an error, and the error rolls everything back; `%` is
  replaced by the value.

Both in a small function that changes a consumer's phone number. The body stands between the two `$$`, and the arguments are
used like columns; the `p_` in front keeps their names apart from the table's:

```bash run
psql <<'SQL'
CREATE OR REPLACE FUNCTION set_phone(p_consumer integer, p_phone text) RETURNS void AS $$
BEGIN
  UPDATE consumers SET phone = p_phone WHERE id = p_consumer;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'no consumer with number %', p_consumer;
  END IF;
END;
$$ LANGUAGE plpgsql;
SELECT set_phone(2210, '9000012345');
SELECT set_phone(990000, '9000012345');
SQL
```

```text
CREATE FUNCTION
 set_phone 
-----------
 
(1 row)

ERROR:  no consumer with number 990000
CONTEXT:  PL/pgSQL function set_phone(integer,text) line 5 at RAISE
```

The first call returns nothing (`void`), which means that it worked. The second one says what is wrong, with the line in the
function.

FOUND matters even with constraints in place. Meter **50001** was installed this morning, and its wallet is only created on
its first recharge. The meter exists, so the foreign key from `transfers` to `meters` has no objection. The wallet does not
exist, and nothing in the database says so. We tried a transfer function written without the FOUND checks:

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
support tool's, inside a function. The other way round is no better: when 50001 is the payer, the ₹5 arrive at meter 1 out of
nowhere.
:::

:::step{type=predict title="Guess first"}
:::question
Your transfer function takes 90,000 paise from meter 4, which has 800. The CHECK constraint exists. Do you also need an
`IF balance < amount` test in the function?
:::
- [ ] Yes: without it the balance goes below zero before the constraint is looked at
- [ ] Yes: constraints are checked for statements that you type, not inside functions
- [x] No: the UPDATE breaks the CHECK constraint, and the error undoes the whole function
:::explain
Captured with the finished function:

```text
gridpay=# SELECT transfer(4, 1, 90000);
ERROR:  new row for relation "wallets" violates check constraint "wallets_balance_not_negative"
DETAIL:  Failing row contains (4, -89200, 2026-11-29 12:48:15.517382+00).
```

(psql also prints CONTEXT lines, which quote the function's own code. We left them out, because writing it is your task.)

A check in the function could give a friendlier message, but the constraint is the guarantee: it also protects against
every other code path.
:::
:::

:::step{type=task task=atomic_transfer title="Your turn: transfer, all or nothing" file="10-all-or-nothing/transfer.sql" line="6-7"}
Write the body of `transfer(p_from, p_to, p_amount)` in `transfer.sql`. It moves `p_amount` paise from one meter's wallet to
another's, or changes nothing:

- the money leaves the wallet of `p_from` and arrives in the wallet of `p_to` (set `updated_at` to `now()` in both);
- the move is recorded as one row in `transfers` (`\d transfers` shows its columns; two of them fill themselves);
- when one of the two meters has no wallet, the payer or the receiver, the function stops with the error `no wallet for meter ...`,
  with the number of that meter;
- an overdraft needs no code of yours: the constraint refuses it.

The line `RAISE EXCEPTION 'transfer is not written yet';` goes away. Load the function, and **load it again after every
change**: the database runs what was loaded, not what is in the file. Then move Ojas's ₹800, and try what must be refused: an
overdraft, a typing error, and a payer without a wallet:

```bash
cd /workspace/10-all-or-nothing
psql -f transfer.sql
psql -c "SELECT transfer(2210, 41877, 80000)"
psql -c "SELECT transfer(4, 1, 90000)"
psql -c "SELECT transfer(1, 418777, 500)"
psql -c "SELECT transfer(50001, 1, 500)"
psql -c "SELECT meter_id, balance_paise FROM wallets WHERE meter_id IN (1, 4, 2210, 41877) ORDER BY 1"
```

```text
CREATE FUNCTION
 transfer 
----------
 
(1 row)

ERROR:  new row for relation "wallets" violates check constraint "wallets_balance_not_negative"
DETAIL:  Failing row contains (4, -89200, 2026-12-24 02:05:45.611119+00).
ERROR:  no wallet for meter 418777
ERROR:  no wallet for meter 50001
 meter_id | balance_paise 
----------+---------------
        1 |         90125
        4 |           800
     2210 |             0
    41877 |         81200
(4 rows)
```

(The CONTEXT lines are left out here too. On your screen they name the line of your function that stopped.)

Ojas's money has arrived, and his new meter switches on again. The other three changed nothing. The one with the typing error had
already taken 500 paise from meter 1 in its first UPDATE. Then it failed, and the failure undid that: meter 1 has 90,125, as before.

The usual slip: **one `FOUND` check for two UPDATEs.** A meter without a wallet can stand on either side. Check tries meter 50001
as the receiver and as the payer, and then the typing error, 418777. Each time it expects an error with that number, and nothing
changed. (If the `INSERT` comes first, the foreign key stops 418777 before your own error can: the support desk then reads about a
constraint, and not `no wallet for meter 418777`. Record the move last.)

Press **Check**. It runs every transfer inside a transaction that it rolls back, so your balances stay as they are.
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
- [x] It is saved: without BEGIN, each statement is a transaction of its own
- [ ] It was rolled back together with the second one, because both ran in one session
- [ ] It waits: psql saves it when you leave, or when you type COMMIT
:::explain
That is exactly how Ojas's ₹800 left. Group statements that belong together in one transaction, or one function.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where should "a wallet is never negative" be enforced?
:::
- [x] In the database, as a CHECK constraint
- [ ] In the recharge app, with a test before each UPDATE that takes money
- [ ] In a nightly job that finds wallets below zero and repairs them before the morning
:::explain
Checks in the app are good for friendly messages. But support tools, scripts and people write to the table too, and the
guarantee must live where every write passes.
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
