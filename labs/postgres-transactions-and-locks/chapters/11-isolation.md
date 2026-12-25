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

When the snapshot is taken depends on the **isolation level** of the transaction. At the default level, READ COMMITTED, every
**statement** gets a new one. Read meter 777 twice in one transaction, and let another session add ₹100 in between. (`\!`
runs a shell command from inside psql: here a second psql, which is a second session.)

```bash run
psql <<'SQL'
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT balance_paise AS first_read FROM wallets WHERE meter_id = 777;
\! psql -c "UPDATE wallets SET balance_paise = balance_paise + 10000 WHERE meter_id = 777"
SELECT balance_paise AS second_read FROM wallets WHERE meter_id = 777;
COMMIT;
SQL
```

```text
BEGIN
 first_read 
------------
     138106
(1 row)

UPDATE 1
 second_read 
-------------
      148106
(1 row)

COMMIT
```

The same SELECT in the same transaction, and another answer: the other session had committed. At REPEATABLE READ, the whole
**transaction** works from one snapshot, taken at its first statement:

```bash run
psql <<'SQL'
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT balance_paise AS first_read FROM wallets WHERE meter_id = 777;
\! psql -c "UPDATE wallets SET balance_paise = balance_paise + 10000 WHERE meter_id = 777"
SELECT balance_paise AS second_read FROM wallets WHERE meter_id = 777;
COMMIT;
SELECT balance_paise AS after_commit FROM wallets WHERE meter_id = 777;
SQL
```

```text
BEGIN
 first_read 
------------
     148106
(1 row)

UPDATE 1
 second_read 
-------------
      148106
(1 row)

COMMIT
 after_commit 
--------------
       158106
(1 row)
```

The second read still shows the world as it was at the first. Only after COMMIT does a new snapshot show the change.

What can go wrong between two transactions has names. They are in the manual, and in many job interviews:

- a **dirty read**: seeing what another transaction has written and not committed yet;
- a **nonrepeatable read**: reading a row again and getting another value, as you just did at READ COMMITTED;
- a **phantom read**: asking the same question again and getting more rows, or fewer;
- a **serialization anomaly**: several transactions together leave a result that they could not have left by running one after
  another, in any order.

| Level | Snapshot taken | What can still happen in Postgres |
|---|---|---|
| `READ COMMITTED` (the default) | at the start of every statement | nonrepeatable reads, phantom reads, serialization anomalies |
| `REPEATABLE READ` | at the first statement of the transaction | serialization anomalies |
| `SERIALIZABLE` | the same, and Postgres also watches what these transactions read | none of them |

Dirty reads cannot happen in Postgres at any level. Both bugs of tonight are serialization anomalies, and each has a name of
its own: the **lost update** and **write skew**.
:::

:::step{type=concept title="The lost update"}
The recharge API's `credit` function, in `credit.sql`, reads the balance, waits about 200 ms for the payment gateway,
and writes the balance it read plus the amount. This line starts two credits for the same meter at the same moment. The `&`
starts a psql without waiting for it, and `wait` waits for both:

```bash run
psql -qAt -c "SELECT balance_paise FROM wallets WHERE meter_id = 4242"
( for i in 1 2; do psql -qAt -c '\timing on' -c "SELECT credit(4242, 50000)" & done; wait )
psql -qAt -c "SELECT balance_paise FROM wallets WHERE meter_id = 4242"
```

```text
133590
183590
Time: 282.759 ms
183590
Time: 286.825 ms
183590
```

(`-qAt` prints the values alone, without the table around them.) Two recharges of 50,000 paise, both reported as done, and the
balance grew by 50,000.

:::diagram{name="pg-lost-update"}
Both sessions read 133,590, both write 183,590, and one recharge is lost; with FOR UPDATE, the second read waits and both arrive.
:::

Both sessions read 133,590 before either wrote. Each wrote 133,590 + 50,000. The second write replaced the first:
a **lost update**. No error, no warning: at READ COMMITTED this is allowed.

There are three ways out:

1. **Do the arithmetic in the UPDATE**: `SET balance_paise = balance_paise + p_amount`. An UPDATE that finds its row
   changed by a transaction that just committed reads the newest version before it applies its change. Best when the
   new value depends only on the old one.
2. **Lock the row when reading it**, so that nobody else can change it until this transaction ends. Best when the code must
   look at the value before it decides, as `credit` does.
3. **A stricter isolation level.** At REPEATABLE READ the second credit fails instead of overwriting the first:

```bash run
( for i in 1 2; do psql -qAt -v VERBOSITY=verbose -c "BEGIN ISOLATION LEVEL REPEATABLE READ" -c "SELECT credit(4242, 50000)" -c "COMMIT" & done; wait )
```

```text
233590
ERROR:  40001: could not serialize access due to concurrent update
CONTEXT:  SQL statement "UPDATE wallets SET balance_paise = v_balance + p_amount, updated_at = now() WHERE meter_id = p_meter"
PL/pgSQL function credit(integer,integer) line 12 at SQL statement
LOCATION:  ExecUpdate, nodeModifyTable.c:2650
```

Safe, but now the application has to notice the error and run the whole transaction again. More on that below.
:::

:::step{type=try title="A read that locks"}
`SELECT ... FOR UPDATE` is the second way. It reads rows and locks them, as an UPDATE would, until the transaction ends. Watch
it on a consumer. The first session locks number 7 and keeps its transaction open for two seconds. Half a second later,
another session reads the same row twice: first plainly, then with a lock of its own.

```bash run
( psql -qAt -c "BEGIN; SELECT name FROM consumers WHERE id = 7 FOR UPDATE; SELECT pg_sleep(2); COMMIT" > /dev/null &
  sleep 0.5
  psql -qAt -c '\timing on' -c "SELECT name FROM consumers WHERE id = 7" -c "SELECT name FROM consumers WHERE id = 7 FOR UPDATE"
  wait )
```

```text
Bhushan Gokhale
Time: 0.963 ms
Bhushan Gokhale
Time: 1455.025 ms (00:01.455)
```

The plain read did not wait: in Postgres, readers never wait for a row lock. The second read asked for the lock too, so it
waited 1.5 seconds, until the first transaction ended. Had the first session changed the row, the second would now see the
**new** version. That is the point: a value read with `FOR UPDATE` is the newest one, and it stays true until you COMMIT.

Other rows are free the whole time. Only a session that wants *this* row waits.
:::

:::step{type=predict title="Guess first"}
:::question
With `FOR UPDATE` added to the read in `credit`, the two credits start at the same moment again. How long does the second one
take?
:::
- [ ] About 200 ms, like the first: both sessions sleep at the same time
- [ ] It fails at once: the row is locked, so the read returns an error
- [x] About 400 ms: it waits for the first, then does its own work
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
Make sure that no credit is lost: `credit` must lock the wallet's row when it reads the balance. The change is small, and it
belongs to the statement below the TODO in `credit.sql`. Then **load the function again**, because the database runs what was
loaded, not what is in the file:

```bash
cd /workspace/11-isolation
psql -f credit.sql
```

Run the race again, with the same line as before:

```bash
( for i in 1 2; do psql -qAt -c '\timing on' -c "SELECT credit(4242, 50000)" & done; wait )
psql -qAt -c "SELECT balance_paise FROM wallets WHERE meter_id = 4242"
```

Now the second one waits for the first, and both arrive:

```text
283590
Time: 243.666 ms
333590
Time: 457.886 ms
333590
```

The usual slips: **changing the file and not loading it**, and **locking the whole table**. A table lock gives the right
numbers too, and makes every recharge of the company wait in one queue. Check calls `credit` twice at once for one meter, as
the recharge API would. Then it calls it once more while another session takes money from the same wallet, as the meter does all
day, and at last for two different meters. It puts the wallets back afterwards.

Press **Check**.
:::

:::step{type=concept title="Write skew"}
The emergency credit rule is harder. `grant_emergency(meter)`, in `emergency.sql`, checks that the meter's consumer has no
open emergency credit, waits for the risk service, then inserts one. Ojas has two meters, 2210 and 41877. Both ask at the same
moment, at the default level and then at REPEATABLE READ:

```bash run
for level in "READ COMMITTED" "REPEATABLE READ"; do
  echo "== $level"
  ( for m in 2210 41877; do PGUSER=credit_desk psql -qAt -c "BEGIN ISOLATION LEVEL $level" -c "SELECT grant_emergency($m)" -c "COMMIT" & done; wait )
  psql -c "SELECT id, meter_id, consumer_id FROM emergency_credits"
  psql -q -c "DELETE FROM emergency_credits"
done
```

```text
== READ COMMITTED
1
2
 id | meter_id | consumer_id 
----+----------+-------------
  1 |     2210 |        2210
  2 |    41877 |        2210
(2 rows)

== REPEATABLE READ
3
4
 id | meter_id | consumer_id 
----+----------+-------------
  3 |     2210 |        2210
  4 |    41877 |        2210
(2 rows)
```

Two credits for consumer 2210, both times. Each transaction read "no open credit" and inserted a row that the other never saw.
The two rows are different rows, so no row lock and no conflict between UPDATEs can catch it. This is **write skew**: two
transactions read the same thing, then write different things, and together they break a rule that each of them checked.

`FOR UPDATE` has nothing to lock here: there is no row yet. (You could lock the consumer's row instead. That works, and every
such rule then needs its own lock, which is easy to forget.)
:::

:::step{type=concept title="SERIALIZABLE, and what it covers"}
**SERIALIZABLE** also remembers what a transaction *read*. When several SERIALIZABLE transactions read data that the others
then change, in a pattern that no order one after another could explain, Postgres cancels one of them:

```bash run
( for m in 2210 41877; do PGUSER=credit_desk psql -qAt -v VERBOSITY=verbose -c "BEGIN ISOLATION LEVEL SERIALIZABLE" -c "SELECT grant_emergency($m)" -c "COMMIT" & done; wait )
psql -c "SELECT id, meter_id, consumer_id FROM emergency_credits"
psql -q -c "DELETE FROM emergency_credits"
```

```text
6
5
ERROR:  40001: could not serialize access due to read/write dependencies among transactions
DETAIL:  Reason code: Canceled on identification as a pivot, during commit attempt.
HINT:  The transaction might succeed if retried.
LOCATION:  PreCommit_CheckForSerializationFailure, predicate.c:4652
 id | meter_id | consumer_id 
----+----------+-------------
  6 |     2210 |        2210
(1 row)
```

One credit. Which of the two meters gets it changes from run to run. `40001` is the error's **SQLSTATE**, a code of five
characters that every Postgres error has. Programs look at the code, because the text can change; this one is called
`serialization_failure`.

**It covers only transactions that run SERIALIZABLE themselves.** One transaction at the default level is not watched, and the
rule is open again:

```bash run
( PGUSER=credit_desk psql -qAt -c "BEGIN ISOLATION LEVEL SERIALIZABLE" -c "SELECT grant_emergency(2210)" -c "COMMIT" &
  PGUSER=credit_desk psql -qAt -c "BEGIN ISOLATION LEVEL READ COMMITTED" -c "SELECT grant_emergency(41877)" -c "COMMIT" & wait )
psql -c "SELECT id, meter_id, consumer_id FROM emergency_credits"
psql -q -c "DELETE FROM emergency_credits"
```

```text
8
7
 id | meter_id | consumer_id 
----+----------+-------------
  8 |     2210 |        2210
  7 |    41877 |        2210
(2 rows)
```

Two credits again, and no error. So before you rely on SERIALIZABLE for a rule, find out who writes the table. Here the
answer is short:

```bash run
psql -c "SELECT grantee AS role, string_agg(privilege_type, ', ' ORDER BY privilege_type) AS may FROM information_schema.role_table_grants
         WHERE table_name = 'emergency_credits' GROUP BY grantee"
```

```text
     role     |                              may                              
--------------+---------------------------------------------------------------
 credit_desk  | INSERT, SELECT, UPDATE
 postgres     | DELETE, INSERT, REFERENCES, SELECT, TRIGGER, TRUNCATE, UPDATE
 recharge_api | SELECT
(3 rows)
```

`credit_desk` is the only role that may write emergency credits, besides the superuser `postgres`. If all its transactions are
SERIALIZABLE, the rule holds.
:::

:::step{type=example title="The retry" file="11-isolation/desk.py" line="12-23"}
SERIALIZABLE has a price: **the application must run a transaction that fails with 40001 again**, from the beginning. Nothing
of the failed one was saved, and nothing is wrong with it. It only lost a race. `desk.py` is how the credit desk's service
asks for a credit:

```python
for attempt in range(1, attempts + 1):
    try:
        with psycopg.connect(user="credit_desk") as conn:  # one transaction: COMMIT at the end of this block
            credit = conn.execute("SELECT grant_emergency(%s)", (meter,)).fetchone()[0]
        print(f"meter {meter}, attempt {attempt}: granted, credit {credit}")
        break
    except errors.SerializationFailure:  # SQLSTATE 40001: this transaction lost a race, and nothing of it was saved
        print(f"meter {meter}, attempt {attempt}: 40001, serialization failure")
        time.sleep(0.1 * attempt)  # a short pause, longer every time
    except errors.RaiseException as e:  # the function said no: trying again would not change that
        print(f"meter {meter}, attempt {attempt}: refused, {e.diag.message_primary}")
        break
```

Three things make it a good retry:

- it repeats the **whole transaction**, with the check inside `grant_emergency`, not only the statement that failed. The world
  has changed, so the answer may be different now;
- it retries on 40001 **only**. A refusal by the rule is an answer, not an accident;
- it stops after a few attempts, with a pause between them, so that a busy moment does not become a storm.
:::

:::step{type=task task=serializable_retry title="Your turn: SERIALIZABLE for the credit desk" file="11-isolation/isolation.sql" line="3-5"}
Make every transaction of the role `credit_desk` SERIALIZABLE, without touching its code. A role can have its own default for
a setting (chapter 4), and the level has one too: `default_transaction_isolation`.

Only this role. The recharge API does not retry, so its transactions must stay at READ COMMITTED: a setting for the whole
database or server would give its customers errors that nobody handles.

Write the statement in `isolation.sql` and run it. A role's settings apply to its **new** sessions, so ask with a new one,
for both roles:

```bash
cd /workspace/11-isolation
psql -f isolation.sql
PGUSER=credit_desk psql -c "SHOW default_transaction_isolation"
PGUSER=recharge_api psql -c "SHOW default_transaction_isolation"
```

The first says `serializable`, the second `read committed`. Then let both of Ojas's meters ask through the service:

```bash
cd /workspace/11-isolation
( python3 desk.py 2210 & python3 desk.py 41877 & wait )
psql -q -c "DELETE FROM emergency_credits"
```

```text
meter 2210, attempt 1: 40001, serialization failure
meter 41877, attempt 1: granted, credit 9
meter 2210, attempt 2: refused, consumer 2210 already has an open emergency credit
```

One is granted. The other loses the race, tries again, sees the credit that is there now, and is refused by the rule.
`grant_emergency` itself did not change, and nobody had to work out which rows to lock. (The last line removes the credit, so
that you can try again.)

The usual slip: **REPEATABLE READ.** It stops lost updates, not write skew: both credits are granted. Check runs two
requests for Ojas's meters at the same moment, retrying on 40001 as the service does, and expects one grant and one
refusal.

Press **Check**. It removes the credits it created.
:::

:::step{type=try title="What a customer sees without the retry"}
`desk.py` takes the number of attempts as a second argument. With one attempt there is no retry:

```bash run
cd /workspace/11-isolation
( python3 desk.py 2210 1 & python3 desk.py 41877 1 & wait )
psql -q -c "DELETE FROM emergency_credits"
```

```text
meter 2210, attempt 1: 40001, serialization failure
meter 41877, attempt 1: granted, credit 11
meter 2210: gave up
```

The rule holds, and one request ends in an error that means nothing to a customer. Had these been two *different* consumers
who only happened to collide, one of them would sit in the dark for no reason. Never switch on SERIALIZABLE without a retry.
:::

:::step{type=history title="Snapshots in Postgres"}
:::timeline
- **1999** PostgreSQL 6.5 brings MVCC, mostly the work of Vadim Mikheev: readers no longer wait for writers.
- **2008** Michael Cahill, Uwe Röhm and Alan Fekete publish Serializable Snapshot Isolation: how to make snapshots truly serializable by tracking read/write dependencies.
- **2011** PostgreSQL 9.1 implements it, by Kevin Grittner and Dan Ports. Before that, Postgres's SERIALIZABLE was what REPEATABLE READ is today.
:::

Postgres was one of the first widely used databases to offer true serializability without locking every row read.
SERIALIZABLE is the strongest of the four levels in the SQL standard. (The fourth, READ UNCOMMITTED, would allow dirty reads.
Postgres accepts the name and gives you READ COMMITTED.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which change alone would also have saved Rohan's second recharge?
:::
- [ ] Running `credit` at REPEATABLE READ, and showing the error to the customer
- [x] Letting the UPDATE do the sum: `SET balance_paise = balance_paise + p_amount`
- [ ] A CHECK constraint that a balance may never become smaller
:::explain
An UPDATE with arithmetic on the column reads the newest committed version after it has waited. At REPEATABLE READ without a
retry, the second credit fails, and Rohan's money still does not arrive. And no constraint can see a lost update: 183,590 is
a perfectly legal balance.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your app runs at SERIALIZABLE. What must it do with SQLSTATE 40001?
:::
- [x] Run the whole transaction again, a few times if needed
- [ ] Run the statement that failed again, in the same transaction
- [ ] Go on: the data was saved, and 40001 is only a warning about a possible conflict
:::explain
A serialization failure means "this transaction lost a race; try again". Nothing it did was saved, and the transaction is over,
so repeating one statement in it only gives another error. Most drivers and frameworks leave the retry to you: write a small
loop like the one in `desk.py`, and use it everywhere.
:::
:::

:::step{type=deep-dive title="Go deeper: locks you can ask for"}
**Row locks.** `FOR UPDATE` (to change the row), `FOR NO KEY UPDATE` (to change it without touching its key, weaker),
`FOR SHARE` and `FOR KEY SHARE` (to keep it from changing or being deleted). Chapter 2's `xmax`-as-a-lock was a
`FOR KEY SHARE` taken by a foreign key check.

**`NOWAIT` and `SKIP LOCKED`.** `FOR UPDATE NOWAIT` fails at once instead of waiting. `FOR UPDATE SKIP LOCKED` skips
rows that others have locked. That is the usual way to build a **job queue** in Postgres. Here the jobs are messages to send, and
three workers come at the same moment. Each takes the first free job, does its work (one second), and deletes the job, all in one
transaction:

```bash run
psql -q <<'SQL'
CREATE TABLE sms_queue (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, meter_id integer NOT NULL, message text NOT NULL);
INSERT INTO sms_queue (meter_id, message) SELECT m, 'Your balance is low' FROM generate_series(1, 6) AS m;
SQL
( for w in 1 2 3; do
    psql -qAt -c "BEGIN" \
      -c "DELETE FROM sms_queue WHERE id = (SELECT id FROM sms_queue ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING 'worker $w sends message ' || id" \
      -c "DO 'BEGIN PERFORM pg_sleep(1); END'" -c "COMMIT" &
  done; wait )
psql -At -c "SELECT count(*) || ' messages left' FROM sms_queue" -c "DROP TABLE sms_queue"
```

```text
worker 1 sends message 1
worker 3 sends message 2
worker 2 sends message 3
3 messages left
DROP TABLE
```

Three workers, three different messages, and nobody waited for anybody. If a worker dies half way, its transaction is rolled back, the
lock is gone, and the message is free for the next worker. (Without `SKIP LOCKED` all three would queue for message 1.)

**Advisory locks** lock a number that means something only to your application, for rules that have no row to lock. Two app servers
both start the daily report at 06:00, and only one of them should send it:

```bash run
( for server in app1 app2; do
    psql -qAt -c "SELECT '$server: ' || CASE WHEN pg_try_advisory_lock(600) THEN 'I send the report' ELSE 'somebody else is doing it' END" \
      -c "DO 'BEGIN PERFORM pg_sleep(1); END'" &
  done; wait )
```

```text
app2: I send the report
app1: somebody else is doing it
```

`pg_try_advisory_lock` answers at once, and the lock lasts until the session ends. `pg_advisory_xact_lock` waits for its turn and lasts
until the transaction ends. ("One emergency credit per consumer" could lock the consumer's id that way.)

**Read-only serializable.** `BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY DEFERRABLE` waits for a safe snapshot, and then never
fails: ideal for long reports.
:::

:::step{type=recap}
You can now:

- explain snapshots and MVCC, name the four things that can go wrong, and say which level allows which;
- start two sessions at the same moment from one line, to see a race instead of guessing about it;
- recognise a lost update, and prevent it with arithmetic in the UPDATE or with `SELECT ... FOR UPDATE`;
- explain write skew, why row locks and REPEATABLE READ miss it, and how SERIALIZABLE catches it when every writer uses it;
- set a role's default isolation level, and retry the whole transaction on SQLSTATE 40001;
- share the jobs of a queue among workers with `FOR UPDATE SKIP LOCKED`, and let one of several servers do a job with an advisory lock.

Next, chapter 12: recharges are frozen, and someone is holding a lock.
:::
