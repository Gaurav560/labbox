:::step{type=story title="A seat lost between two statements"}
Passenger 398 calls the helpline: "I booked trip 42, but I need to travel two days later instead. Same seat if
possible." Moving a booking is two changes: cancel the old booking, create the new one.

Now imagine the server crashes, or the new seat turns out to be taken, **between** those two statements. The old
booking is cancelled; the new one never happened. The passenger has paid and has no seat. Or do it the other way
round, and a failure leaves them holding **two** seats.

Some changes only make sense **together**. A database guarantees that with a **transaction**: a group of statements
that either all happen, or none do. Banks move money with them, shops take orders with them, and Safar moves
bookings with them. This chapter shows how they work, what they protect you from, and what other users see while
yours is still open.

:::mission
Move a passenger's booking to another trip as one transaction, and cancel a whole trip's bookings in one go.
:::
:::

:::step{type=concept title="BEGIN, COMMIT, ROLLBACK"}
A transaction starts with `BEGIN` and ends with one of two words:

- `COMMIT`: make every change permanent, all at once.
- `ROLLBACK`: throw every change away, as if none had happened.

So a booking move has this shape, whether you type it at the prompt or keep it in a file:

```text
BEGIN;
  cancel the old booking;
  make the new booking;
COMMIT;
```

Between `BEGIN` and `COMMIT`, the changes exist only for your own session (your open psql). If something goes wrong in the
middle, two things can happen:

- **The server crashes, or your connection is lost.** Then the database takes the changes back by itself. The same happens
  when psql closes before a `COMMIT`.
- **A statement fails with an error.** Then Postgres refuses everything else in this transaction, and waits for you to say
  `ROLLBACK`.

Either way, there is no state in which the first change happened and the second did not.

These promises have a famous name, **ACID**:

| Letter | Promise | In Safar |
|---|---|---|
| **A**tomic | all or nothing | a booking move is never half done |
| **C**onsistent | every rule (chapter 9) holds at the end | no seat is ever sold twice |
| **I**solated | others do not see your half-finished work | a seat map never shows a move halfway |
| **D**urable | once committed, it survives a crash | a confirmed booking is never lost |

In fact, every single statement you run without a `BEGIN` is a small transaction of its own: an `UPDATE` of 480 rows
either changes all 480 or none. `BEGIN` lets you put **several** statements into one.

The idea that a transfer must be written on both sides or not at all is older than computers. In 1494 Luca Pacioli, the friar in this painting, published the first printed description of double-entry bookkeeping: every movement of money is written twice, once where it leaves and once where it arrives, so the books always balance.

:::photo{src="/lesson-images/sql/luca-pacioli.webp" alt="A Renaissance painting of a friar in grey robes at a table with a book and geometry instruments, a young man standing beside him" credit="Jacopo de' Barbari" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Jacopo_de'_Barbari_(attributed_to)_Portrait_of_Luca_Pacioli_(1445_1517)_with_a_student_(Guidobaldo_da_Montefeltro)_(2).jpg"}
Luca Pacioli, painted around 1495.
:::

**Check yourself:** the server crashes after the old booking was cancelled, but before the `COMMIT`. After the restart, is
that booking cancelled? (No: the transaction never committed, so its change was taken back.)
:::

:::step{type=example title="Worked example: a failure in the middle"}
Here is a move that fails halfway. The new booking gets an id that already exists. Open psql, then copy the whole **sql**
box and paste it there, all at once:

```bash run
psql
```

```sql
BEGIN;
UPDATE bookings SET status = 'cancelled' WHERE id = 940;
INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise)
VALUES (1, 74, 5, 2, 'confirmed', now(), 33000);
SELECT status FROM bookings WHERE id = 940;
ROLLBACK;
SELECT status FROM bookings WHERE id = 940;
```

```text
BEGIN
UPDATE 1
ERROR:  duplicate key value violates unique constraint "bookings_pkey"
DETAIL:  Key (id)=(1) already exists.
ERROR:  current transaction is aborted, commands ignored until end of transaction block
ROLLBACK
  status
-----------
 confirmed
(1 row)
```

Line by line:

1. `BEGIN`: the transaction starts.
2. `UPDATE 1`: the old booking (940) is cancelled, but only inside this transaction.
3. The `INSERT` fails: booking id 1 is taken.
4. Postgres now marks the whole transaction as failed. The next statement, a `SELECT`, is not even run: "current
   transaction is aborted, commands ignored until end of transaction block". When you see that sentence, look further up
   for the first error, and type `ROLLBACK;` to go on. (In an open psql, the prompt shows `safar=!#` until you do.)
5. `ROLLBACK`, and booking 940 is `confirmed` again. The half-move never happened.

Without the transaction, booking 940 would have stayed cancelled, with no new booking: the passenger's seat lost
between two statements.

**An `INSERT` that looks something up.** Instead of `VALUES`, an `INSERT` can take its rows from a `SELECT`, as you saw with the
agent's list in chapter 10. Whatever the `SELECT` returns is stored. Suppose Safar wants a trip on 2 December that is like
trip 5: the same route, bus and fare. You could look the fare up and type it again, and one day you would type it wrong. Let
the database copy it. (This trip is only an example, so the transaction ends with `ROLLBACK`.)

```sql
BEGIN;
INSERT INTO trips (id, route_id, bus_id, departs_at, fare_paise)
SELECT 490, route_id, bus_id, '2026-12-02 23:30', fare_paise FROM trips WHERE id = 5
RETURNING *;
ROLLBACK;
```

```text
BEGIN
 id  | route_id | bus_id |     departs_at      | fare_paise
-----+----------+--------+---------------------+------------
 490 |        5 |      5 | 2026-12-02 23:30:00 |      72000
(1 row)

INSERT 0 1
ROLLBACK
```

The `SELECT` finds one row, trip 5. The new id and the new time are values that you write yourself. `route_id`, `bus_id`
and `fare_paise` have no quotes, so they are columns, copied from the row that was found.
:::

:::step{type=predict title="Guess first"}
:::question
Session A runs `BEGIN; UPDATE trips SET fare_paise = 99900 WHERE id = 5;` and has not committed yet. Session B
now reads trip 5's fare. What does B see?
:::
- [ ] 99900, because the `UPDATE` has already run
- [x] The old fare
- [ ] Nothing yet: B has to wait until A has finished
:::explain
That is isolation: A's change is private until A commits. In Postgres, a reader does not wait for a writer. It sees the
last committed value. The next step shows it happening.
:::
:::

:::step{type=try title="Two sessions, one trip"}
Now see it with your own eyes. You play both people, each in a terminal of their own. In **terminal 1**, where psql is open,
start a transaction and change the fare of trip 5:

```sql
BEGIN;
UPDATE trips SET fare_paise = 99900 WHERE id = 5;
```

```text
BEGIN
UPDATE 1
```

Leave it like that, with the star in the prompt (`safar=*#`). Press the **+** button beside the terminal's tab to open a
second one, and start `psql` there too. In **terminal 2**, read the fare:

```sql
SELECT fare_paise FROM trips WHERE id = 5;
```

```text
 fare_paise
------------
      72000
(1 row)
```

The old fare, and the answer came at once. Terminal 1 has changed the fare but not committed, so nobody else sees it. Go
back to **terminal 1**, and commit:

```sql
COMMIT;
```

```text
COMMIT
```

And ask again in **terminal 2**:

```sql
SELECT fare_paise FROM trips WHERE id = 5;
```

```text
 fare_paise
------------
      99900
(1 row)
```

Terminal 2 saw the old fare and then the new one. It never saw anything in between, and it never had to wait. Put the fare
back before you go on:

```sql
UPDATE trips SET fare_paise = 72000 WHERE id = 5;
```

```text
UPDATE 1
```
:::

:::step{type=task task=move_booking title="Your turn: move a booking, all or nothing"}
Passenger 398 holds **booking 936**: trip 42, seat 1. Move them to **trip 74**, which leaves two days later on the same
route, at the same time. Write it in `11-transactions/move_booking.sql`, as **one transaction** with two changes:

1. **Cancel booking 936.** Its `status` becomes `'cancelled'`. The row stays, so that everybody can see what happened.
2. **Make a new booking** with these values:

| id | trip_id | passenger_id | seat_no | status | booked_at | amount_paise |
|---|---|---|---|---|---|---|
| 12006 | 74 | 398 | 1 | `'confirmed'` | the time now: `now()` | the fare of trip 74 |

The first change is an `UPDATE` as in chapter 10. For the second, do not type the fare: copy it from trip 74, the way the
worked example copied it from trip 5. List all seven columns after `INSERT INTO bookings`.

Then put the transaction around both of them. What stands before the first statement, and what after the last?

```bash run
cd /workspace/11-transactions && psql -f move_booking.sql
```

You are done when psql prints `BEGIN`, `UPDATE 1`, `INSERT 0 1` and `COMMIT`. If a statement fails, the last line is
`ROLLBACK` instead, and nothing has changed. Correct the file and run it again.

The usual slips:

- **No `COMMIT` at the end.** psql prints `UPDATE 1` and `INSERT 0 1`, and it looks finished. But when psql closes,
  Postgres throws both changes away. The same happens with the `ROLLBACK` of the worked example.
- **`WHERE trip_id = 42` in the `UPDATE`.** Then every passenger of trip 42 loses their seat: psql says `UPDATE 40`, and you wanted
  `UPDATE 1`.
- **No `BEGIN` and `COMMIT` at all.** The tables look the same afterwards, but these were two separate steps, and a crash
  between them would have cost the passenger their seat. Postgres notes for every row which transaction wrote it, and Check
  compares the two.
- **A typed amount**, such as 33000: Check says that it should be trip 74's fare, 113,600 paise. If you type the right number, Check
  still asks for the `SELECT`: a number that is copied is never mistyped.
- **Running a finished file a second time.** Booking 12006 exists now, so the `INSERT` fails, and the `COMMIT` answers
  `ROLLBACK`: a failed transaction cannot be committed. The second run changed nothing, which is exactly the protection
  this chapter is about.

**To try again from the start** after a wrong run that was saved, take both changes back in psql:

```sql
DELETE FROM bookings WHERE id = 12006;
UPDATE bookings SET trip_id = 42, status = 'confirmed' WHERE id = 936;
```

Press **Check**.
:::

:::step{type=concept title="Many rows, one decision"}
A transaction does not need several tables to be useful. Sometimes it is one change across many rows that must
happen together, and a second change that depends on it.

Trip 100 has been called off by its operator: the bus broke down. Every booking on it must be cancelled (kept, for
the refunds). That is one change on 38 rows, and Postgres already makes a single statement all or nothing, so it never
stops halfway through the bus. In a real app the same transaction would also record a refund for each booking and an
announcement to send, and all of that should happen together or not at all.

Two habits make transactions safe in daily work:

- **Keep them short.** While a transaction holds changed rows, other writers that want those rows must wait. Do the
  slow work (calling a payment service, sending emails) outside it.
- **Look before `COMMIT`.** Inside the transaction, a `SELECT` shows your changes. If the numbers are wrong,
  `ROLLBACK` costs nothing.
:::

:::step{type=task task=refund_trip title="Your turn: the trip that was called off"}
In `11-transactions/refund_trip.sql`, cancel **every confirmed booking on trip 100**, in a transaction. Keep the rows
(their status becomes `'cancelled'`), and change nothing on any other trip.

Use the habit of chapter 10:

1. **Look.** At the `safar=#` prompt, count the bookings that you are about to change. You should count 38. (The trip has
   45 bookings, and 7 of them were cancelled before.)
2. **Change.** Write one `UPDATE` with the very same `WHERE`, inside a transaction.
3. **Compare.** psql must answer `UPDATE 38`, the number that you counted.

```bash run
cd /workspace/11-transactions && psql -f refund_trip.sql
```

The usual slips:

- **`UPDATE 45`:** the `WHERE` names only the trip, so the 7 old cancellations were written again as well. The result is the
  same this time. But the count did not match, and that is the moment to look twice.
- **`WHERE id = 100`:** psql says `UPDATE 1`. That is the booking with the number 100, one seat on another trip. A booking names its
  trip in `trip_id`.
- **No `COMMIT`.** psql says `UPDATE 38`, and trip 100 still has its 38 confirmed bookings.
- **`DELETE` instead of `UPDATE`.** The refunds need the rows, and Check says how many bookings were deleted. This is the
  way back (it puts all of Safar's tables back as they were on the first day, so run `move_booking.sql` again too):

```bash
psql -f /workspace/restore.sql
```

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Inside a transaction in Postgres, the third of five statements fails. What happens to the first two?
:::
- [ ] They stay, because only the statement that failed is undone
- [ ] They stay, and the fourth and the fifth statement still run
- [x] They are undone together with the third, as if none of them had run
:::explain
That is what atomic means: the transaction is one unit. Postgres refuses the fourth and the fifth statement, and even a
`COMMIT` at the end answers `ROLLBACK`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why should a transaction not call a slow payment service in the middle?
:::
- [x] Others who want to change the same rows wait all that time
- [ ] Postgres ends every transaction that is open for more than a few seconds
- [ ] A `ROLLBACK` would then take the payment back as well
:::explain
A transaction keeps the rows it has changed locked until it ends. So keep transactions short: gather what you need first,
then change the data quickly and commit. (A `ROLLBACK` undoes only what happened in the database. A payment that has gone
out stays out, which is one more reason to keep the two apart.)
:::
:::

:::step{type=deep-dive title="Go deeper: isolation levels and locks"}
**How Postgres keeps readers and writers apart.** Postgres keeps old versions of changed rows for as long as
someone might need them (this is called MVCC, multi-version concurrency control). A reader sees a snapshot, and a
writer makes a new version. That is why session B never waited.

**Two writers, one row.** Two transactions updating the **same** row do wait: the second waits until the first
commits or rolls back, then works on the new version. `SELECT ... FOR UPDATE` takes that lock while reading, which
is how a booking app reserves a seat it is about to sell.

**Isolation levels.** The default, **Read Committed**, shows each statement the latest committed data. **Repeatable
Read** shows the whole transaction one snapshot. **Serializable** makes concurrent transactions behave as if they
ran one after another, refusing (with an error you retry) the rare ones that cannot. Stricter levels prevent
subtler anomalies, at the cost of more retries.

**Deadlocks.** If A waits for B's row while B waits for A's, neither can ever go on. Postgres notices after about a second,
stops one of them with the error `deadlock detected`, and the app tries again. Touching rows in the same order everywhere
prevents most deadlocks.

The course "Postgres on call" goes on from here: a credit that gets lost because two programs change the same row, a lock
that freezes a whole table, and a deadlock at the end of the month. There you find each cause yourself, and repair it.
:::

:::step{type=recap}
You can now:

- group changes into one unit with `BEGIN` and `COMMIT`, and undo them with `ROLLBACK`;
- explain ACID: atomic, consistent, isolated, durable;
- recognise "current transaction is aborted" and go on with `ROLLBACK`;
- copy values from one row into a new one with `INSERT ... SELECT`;
- predict what other sessions see while your transaction is open, and keep transactions short.

That completes Part 3. Next, Part 4 starts with chapter 12: indexes, and making slow queries fast.

:::photo{src="/lesson-images/sql/sql-11-notes.webp" alt="Handwritten notes about transactions: BEGIN ... COMMIT; ROLLBACK undoes it all; ACID: all or nothing; error? ROLLBACK first; keep transactions short" ai="true"}
One page of notes for this chapter.
:::
:::
