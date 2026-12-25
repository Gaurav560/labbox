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
Chapter 11's `FOR UPDATE` and every `UPDATE` take **row locks**, held until the transaction ends. `settle(p_from, p_to,
p_amount)` updates the first wallet, writes an audit line (half a second), and then updates the second. Now let two workers
settle the same two wallets at the same moment, in opposite directions:

| | Worker 1: `settle(A, B)` | Worker 2: `settle(B, A)` |
|---|---|---|
| at first | updates A and holds its row lock | updates B and holds its row lock |
| half a second later | wants B, so it waits for worker 2 | wants A, so it waits for worker 1 |

Neither can ever finish: a **deadlock**. Postgres does not wait for ever. When a session has waited for a lock longer than
`deadlock_timeout` (1 second by default), the **deadlock detector** looks at who waits for whom. If it finds a cycle, it
aborts one of the transactions with `deadlock detected` (error code `40P01`). That transaction's changes are rolled back and
its locks released, so the other one finishes.

So a deadlock costs one failed transaction and about a second, not an outage. It is still a bug: each one is a failed
payment that the application has to try again, and at month end they multiply.
:::

:::step{type=try title="Make one yourself"}
Before you read last night's report, make a deadlock of your own. Two clerks correct the phone numbers of consumers 10 and
20. The file below does it for the two ids that psql gives it as `first` and `second`, with half a second between the two
updates (`phone = phone` changes nothing, but it locks the row like any update). One clerk goes from 10 to 20, the other from
20 to 10. The brackets with `&` start both at once, and `wait` waits for both:

```bash run
cat > /tmp/clerk.sql <<'SQL'
BEGIN;
UPDATE consumers SET phone = phone WHERE id = :first;
\! sleep 0.5
UPDATE consumers SET phone = phone WHERE id = :second;
COMMIT;
SQL
( psql -q -v first=10 -v second=20 -f /tmp/clerk.sql &
  psql -q -v first=20 -v second=10 -f /tmp/clerk.sql &
  wait )
```

```text
psql:/tmp/clerk.sql:4: ERROR:  deadlock detected
DETAIL:  Process 113 waits for ShareLock on transaction 726; blocked by process 112.
Process 112 waits for ShareLock on transaction 725; blocked by process 113.
HINT:  See server log for query details.
CONTEXT:  while updating tuple (0,20) in relation "consumers"
```

One clerk got an error after about a second and a half. The other one finished without a word.
:::

:::step{type=try title="Read the report in the server's log"}
The clerk's error message says who waited for whom, but not what the other side was doing. The server's log has the whole
story. Gridpay's server writes its log to a file in its data folder, and a superuser can read that file from SQL with
**`pg_read_file`**. Here is the last deadlock report in it, yours:

```bash run
psql -At -c "SELECT pg_read_file('log/postgresql.log')" | grep -A 7 "deadlock detected" | tail -8
```

```text
2026-12-23 22:08:37.163 UTC [113] ERROR:  deadlock detected
2026-12-23 22:08:37.163 UTC [113] DETAIL:  Process 113 waits for ShareLock on transaction 726; blocked by process 112.
	Process 112 waits for ShareLock on transaction 725; blocked by process 113.
	Process 113: UPDATE consumers SET phone = phone WHERE id = 20;
	Process 112: UPDATE consumers SET phone = phone WHERE id = 10;
2026-12-23 22:08:37.163 UTC [113] HINT:  See server log for query details.
2026-12-23 22:08:37.163 UTC [113] CONTEXT:  while updating tuple (0,20) in relation "consumers"
2026-12-23 22:08:37.163 UTC [113] STATEMENT:  UPDATE consumers SET phone = phone WHERE id = 20;
```

Every line has a job:

- **DETAIL** gives the cycle: each process waits for the other's transaction. "ShareLock on transaction" is how waiting for a
  row lock looks: a session that wants a row waits for the transaction that locked it to end.
- The two **Process** lines with a statement show what each side was running at that moment. One wanted consumer 20, the
  other one consumer 10.
- **CONTEXT** says which row the victim was after: `(0,20)` is a ctid, page 0, item 20 (chapter 2).
- **STATEMENT** is what the victim's client had sent.

You can search the log in SQL as well, which helps when SQL is all you have. `regexp_split_to_table` cuts the file into one
row per line, and `~` matches a regular expression:

```bash run
psql -At <<'SQL'
SELECT line
FROM regexp_split_to_table(pg_read_file('log/postgresql.log'), E'\n') AS line
WHERE line ~ 'ERROR: ';
SQL
```

```text
2026-12-23 22:08:23.247 UTC [110] ERROR:  deadlock detected
2026-12-23 22:08:37.163 UTC [113] ERROR:  deadlock detected
```

(If you did earlier chapters in this lab, their errors are in the log too.) Two deadlocks: the last one is yours. The one
before it is the settlement of last night.
:::

:::step{type=task task=read_deadlock title="Your turn: which wallets?" file="13-deadlocks/deadlock.sql" line="4-5"}
Which two wallets did last night's settlement workers fight over? Find them in the log, and answer in `deadlock.sql`.

1. Below the TODO, write a log query like the last one, with a filter of your own. You want the lines that show what each
   **Process** was running. The workers called `settle(from, to, amount)`, and the finance team knows the two amounts:
   25000 and 18000 paise. (The log keeps every deadlock, so your own is in there, and Check adds more.)
2. Run it (`psql -f deadlock.sql`, in `/workspace/13-deadlocks`) and read the two meter ids.
3. Below that query, add your answer as a second statement: one row with two numbers, `meter_a` the smaller id and `meter_b`
   the larger one. A `SELECT` needs no table for that: `SELECT 7 AS answer;` returns the number 7.

Press **Check**. It reads the last row that your file prints.
:::

:::step{type=concept title="The cure: one order for everyone"}
A deadlock needs a cycle, and a cycle needs two transactions that take the same locks in **different orders**. If every
transaction takes its locks in one agreed order, no cycle can form: whoever comes second waits at its first lock, and holds
nothing that the first one needs.

:::diagram{name="pg-deadlock"}
Last night's two workers, step by step; then the same two when both lock in the order of meter_id.
:::

For `settle` the order can be "by meter_id": lock **both** wallets first, the smaller id before the larger one, and only then
move the money. The order must not depend on the direction in which the money flows.
:::

:::step{type=example title="Both rows first, in one order"}
Give the two clerks one more statement at the start. It locks both rows before anything is changed:

```bash run
cat > /tmp/clerk.sql <<'SQL'
BEGIN;
SELECT id FROM consumers WHERE id IN (:first, :second) ORDER BY id FOR UPDATE;
UPDATE consumers SET phone = phone WHERE id = :first;
\! sleep 0.5
UPDATE consumers SET phone = phone WHERE id = :second;
COMMIT;
SQL
( psql -qAt -v first=10 -v second=20 -f /tmp/clerk.sql &
  psql -qAt -v first=20 -v second=10 -f /tmp/clerk.sql &
  wait )
```

```text
10
20
10
20
```

No error, and both clerks locked 10 before 20, whatever their direction: with `ORDER BY`, Postgres sorts the rows first and
locks them in that order. The clerk who came second waited at row 10 with nothing in hand, until the first one had
committed.

The list `IN (20, 10)` alone would promise nothing. Without `ORDER BY`, rows are locked in the order in which the plan finds
them.
:::

:::step{type=predict title="Guess first"}
:::question
Instead of fixing the order, someone raises `deadlock_timeout` to 10 seconds. What happens to the month-end deadlocks?
:::
- [x] They still happen, and each one now holds up both workers for 10 seconds before one is aborted
- [ ] They stop, because 10 seconds is more than enough for either worker to finish its settlement first
- [ ] Postgres finds them sooner, because the detector gets more time to look for a cycle
:::explain
`deadlock_timeout` only decides how long a session waits for a lock before the (fairly costly) detector looks. The cycle is
there either way. A higher value makes sense on servers with many ordinary lock waits; it never cures a deadlock.
:::
:::

:::step{type=task task=ordered_updates title="Your turn: lock in one order" file="13-deadlocks/settle.sql" line="6-7"}
Change `settle` so that two workers on the same two wallets can never deadlock, whichever way the money moves.

1. At the TODO, before the first `UPDATE`, lock the wallets of `p_from` and `p_to`, always in the order of `meter_id`. In
   PL/pgSQL, a `SELECT` whose rows you do not need is written with the word `PERFORM` in the place of `SELECT`.
2. Keep the two `UPDATE`s and the half second for the audit line as they are.
3. Load the function, and let two settlements cross (`\timing on` prints how long each one took):

```bash run
cd /workspace/13-deadlocks
psql -f settle.sql
( psql -qAt -c '\timing on' -c "SELECT settle(1207, 3388, 100)" &
  psql -qAt -c '\timing on' -c "SELECT settle(3388, 1207, 100)" &
  wait )
```

```text
CREATE FUNCTION

Time: 506.266 ms

Time: 1009.902 ms (00:01.010)
```

Both finish (each prints an empty line, because `settle` returns nothing). One needs half a second, its audit line. The other
one takes about twice as long, because it had to queue. Before your change, the same lines end with
`ERROR:  deadlock detected` for one of the two: run them first if you want to see it.

The usual slips:

- **Locking in the order of the arguments**, one `FOR UPDATE` for `p_from` and then one for `p_to`. That is the same opposite
  order as before, only one statement earlier.
- **`IN (p_from, p_to)` without `ORDER BY`.** It may settle a hundred times without a deadlock, because tonight's plan finds the
  rows in the order of the index. Nothing promises that.

Press **Check**. It lets two settlements cross, with a third one on two other wallets at the same time (which must not wait),
and puts the balances back afterwards. It also reads how your function locks the two rows.
:::

:::step{type=try title="A queue, not a cycle"}
The log shows the difference too. Half a second is too short for `log_lock_waits` to notice, so these two sessions lower
`deadlock_timeout` to 200 ms for themselves (`PGOPTIONS` passes settings to the server when psql connects; this one is for
superusers only):

```bash run
export PGOPTIONS='-c deadlock_timeout=200ms'
( psql -q -o /dev/null -c "SELECT settle(1207, 3388, 100)" &
  psql -q -o /dev/null -c "SELECT settle(3388, 1207, 100)" &
  wait )
unset PGOPTIONS
psql -At -c "SELECT pg_read_file('log/postgresql.log')" | grep -A 9 "still waiting for ShareLock" | tail -10 | cut -c 1-150
```

```text
2026-12-23 22:08:42.181 UTC [125] LOG:  process 125 still waiting for ShareLock on transaction 735 after 200.044 ms
2026-12-23 22:08:42.181 UTC [125] DETAIL:  Process holding the lock: 126. Wait queue: 125.
2026-12-23 22:08:42.181 UTC [125] CONTEXT:  waiting for ShareLock on transaction 735
	while locking tuple (318,84) in relation "wallets"
	SQL statement "SELECT 1 FROM wallets WHERE meter_id IN (p_from, p_to) ORDER BY meter_id FOR UPDATE"
	PL/pgSQL function settle(integer,integer,integer) line 5 at PERFORM
2026-12-23 22:08:42.181 UTC [125] STATEMENT:  SELECT settle(1207, 3388, 100)
2026-12-23 22:08:42.484 UTC [125] LOG:  process 125 acquired ShareLock on transaction 735 after 503.140 ms
2026-12-23 22:08:42.484 UTC [125] CONTEXT:  waiting for ShareLock on transaction 735
	while locking tuple (318,84) in relation "wallets"
```

The second worker waited at its *first* lock ("while locking tuple"). The detector looked at the queue after 200 ms, found no
cycle, and left it alone. Then the first worker committed, and the second one went on.
:::

:::step{type=history title="Deadlocks and the dining philosophers"}
In 1965 Edsger Dijkstra set his students a problem that Tony Hoare later retold as five philosophers at a round
table, with one fork between each pair. Each needs two forks to eat. If every philosopher picks up the fork on the left
first, they can all hold one fork and wait for ever. His fix is tonight's fix, a single order for everyone: number the forks,
and always pick up the lower number first.

Databases chose a different default: let transactions lock freely, detect cycles, and abort a victim. Postgres's
detector runs only when a wait has lasted `deadlock_timeout`, because most waits end on their own long before that.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A transaction fails with error `40P01`, a deadlock. What should the application do?
:::
- [ ] Nothing: Postgres repeats the aborted transaction itself as soon as the lock is free
- [x] Run the whole transaction again, because everything it did was rolled back
- [ ] Repeat only the statement that failed, because the ones before it are already saved
:::explain
Like `40001` (chapter 11), `40P01` means "you lost a race, try again". Trying again makes a deadlock harmless; one lock order
for everyone makes it rare or impossible.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A job updates many wallets in one transaction, `UPDATE wallets SET ... WHERE meter_id IN (...)`. Another job does the same
with a different list. How can the two avoid a deadlock?
:::
- [ ] Sort the ids inside the `IN (...)` list, because an UPDATE locks its rows in the order of that list
- [ ] Run both jobs at the SERIALIZABLE level, because then neither of them has to lock any rows
- [x] First lock the rows in a fixed order, with `ORDER BY meter_id FOR UPDATE`, and then update them
:::explain
An UPDATE locks rows in the order in which its plan finds them, and SERIALIZABLE transactions lock the rows they update like
all others. Taking the locks in sorted order first removes the cycle. Smaller transactions make deadlocks rarer, not
impossible.
:::
:::

:::step{type=deep-dive title="Go deeper: other deadlock shapes"}
**Foreign keys, and only one row.** Inserting a recharge takes a weak lock (`FOR KEY SHARE`) on its meter's row, so that
nobody can delete the meter in that moment (chapter 2's deep dive). Two transactions can both hold it. If each of them then asks
for the same meter `FOR UPDATE`, each waits for the other's weak lock. We ran exactly that on meter 42, and one of the two
got `deadlock detected ... while locking tuple (0,42) in relation "meters"`. The cure is the same idea: take the strongest
lock you will need first.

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
