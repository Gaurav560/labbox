:::step{type=story title="Every fare on Safar is now zero"}
Imagine this. An engineer means to correct the fare of one trip, types `UPDATE trips SET fare_paise = 0`, presses
Enter, and has forgotten the `WHERE`. Postgres answers `UPDATE 480`. Every trip, every route, every day: free. The
next twenty minutes are the longest of that engineer's year. Many companies have a story like this one.

Changing data takes three commands, and they are not hard: `INSERT` adds rows, `UPDATE` changes them, `DELETE`
removes them. What takes care is the **habit** around them: look before you change, change exactly the rows you
looked at, and know how to see what you changed. This chapter builds that habit.

:::mission
Put a new trip on sale, and raise one operator's fares on exactly the trips the announcement covers.
:::
:::

:::step{type=concept title="INSERT: adding rows"}
`INSERT INTO` names a table and its columns, then gives the values in the same order. Open psql, and add a city:

```bash run
psql
```

```sql
INSERT INTO cities (id, name, state) VALUES (9, 'Mysuru', 'Karnataka');
```

```text
INSERT 0 1
```

`INSERT 0 1` means that one row was inserted (the 0 is a leftover from older Postgres versions; ignore it). Several rows
can go in one statement, and `RETURNING` shows what was stored:

```sql
INSERT INTO cities (id, name, state)
VALUES (10, 'Belagavi', 'Karnataka'), (11, 'Nashik', 'Maharashtra') RETURNING *;
```

```text
 id |   name   |    state
----+----------+-------------
 10 | Belagavi | Karnataka
 11 | Nashik   | Maharashtra
(2 rows)

INSERT 0 2
```

Always list the columns, even when you give every one. A reader then sees which value goes where, and the statement keeps
its meaning when the table changes. Postgres also accepts an `INSERT` without the list, and fills the columns in the
table's own order. That is risky: `INSERT INTO cities VALUES (12, 'Gujarat', 'Surat')` stores a city called Gujarat in a
state called Surat, and nothing complains.

Every rule from chapter 9 applies. A duplicate id, a missing `NOT NULL` value or a reference to a row that does not exist
is refused, and nothing is stored.

**Check yourself:** what do you expect from inserting `(9, 'Mysuru', 'Karnataka')` a second time? (A duplicate key
error: `id` 9 is the primary key, and it is taken.)
:::

:::step{type=example title="Worked example: look, change, look again"}
`UPDATE` changes columns in the rows that match its `WHERE`. The habit that keeps you safe has three steps. Bus 4
has been refitted as a 40-seat AC seater. First, **look** at exactly the rows you mean to change, with a `SELECT`
using the same `WHERE`:

```sql
SELECT id, operator, kind, seats FROM buses WHERE id = 4;
```

```text
 id |   operator   |     kind      | seats
----+--------------+---------------+-------
  4 | Deccan Rides | non-AC seater |    45
(1 row)
```

One row, the right one. Second, **change**, with the very same `WHERE`:

```sql
UPDATE buses SET kind = 'AC seater', seats = 40 WHERE id = 4;
```

```text
UPDATE 1
```

`SET` lists each column and its new value, separated by commas. `UPDATE 1` is the number of rows changed: compare
it with what you saw. Third, **look again**:

```sql
SELECT id, operator, kind, seats FROM buses WHERE id = 4;
```

```text
 id |   operator   |   kind    | seats
----+--------------+-----------+-------
  4 | Deccan Rides | AC seater |    40
(1 row)
```

(The bus lost five seats, and there are 80 bookings for its seats 41 to 45. The database said nothing, because no rule
connects a booking's seat number with the seats of the bus. It guards only the rules that somebody gave it. In real life,
those passengers now need another bus.)

**A new value can be computed from the old one.** Route 13's fares go up by Rs 20 for trips from 25 November on. First
the count:

```sql
SELECT COUNT(*) FROM trips WHERE route_id = 13 AND departs_at >= '2026-11-25';
```

```text
 count
-------
     6
(1 row)
```

Then the change with the same `WHERE`, and a `RETURNING` to see every new value at once:

```sql
UPDATE trips SET fare_paise = fare_paise + 2000
WHERE route_id = 13 AND departs_at >= '2026-11-25' RETURNING id, fare_paise;
```

```text
 id  | fare_paise
-----+------------
 397 |      40500
 413 |      40500
 429 |      40500
 445 |      40500
 461 |      40500
 477 |      40500
(6 rows)

UPDATE 6
```

Six counted, six changed. `fare_paise = fare_paise + 2000` reads each row's current fare and adds 2,000 paise.
:::

:::step{type=predict title="Guess first"}
:::question
You run `UPDATE trips SET fare_paise = 0`, with no `WHERE`. What does Postgres do?
:::
- [x] It sets the fare of every trip to 0, at once and without asking
- [ ] It refuses, because an `UPDATE` must have a `WHERE`
- [ ] It asks "are you sure?" and waits for your answer
:::explain
No `WHERE` means every row, and Postgres answers `UPDATE 480`. SQL does exactly what it is told. The next step shows the
safety net: a transaction you can roll back.
:::
:::

:::step{type=try title="The missing WHERE, with a safety net"}
Let's make the famous mistake, safely. `BEGIN` starts a **transaction**: until you say `COMMIT`, nobody else can
see your changes, and `ROLLBACK` undoes them all. Make sure that you type `BEGIN` first:

```sql
BEGIN;
```

```text
BEGIN
```

The prompt has changed to `safar=*#`. The star means that a transaction is open. Now the mistake:

```sql
UPDATE trips SET fare_paise = 0;
```

```text
UPDATE 480
```

```sql
SELECT COUNT(*) FROM trips WHERE fare_paise = 0;
```

```text
 count
-------
   480
(1 row)
```

Every trip is free. Undo it, and count again:

```sql
ROLLBACK;
```

```text
ROLLBACK
```

```sql
SELECT COUNT(*) FROM trips WHERE fare_paise = 0;
```

```text
 count
-------
     0
(1 row)
```

As if it never happened. That is the professional habit for any change you are not completely sure of: `BEGIN`,
change, look at the result, then `COMMIT` if it is right or `ROLLBACK` if it is not.

Two warnings come with it. A change is saved **only** by `COMMIT`: if you leave psql without it, Postgres throws the
change away. And do not walk away with the star in your prompt. While your transaction is open, other terminals that want
to change the same rows have to wait for you. Chapter 11 is all about transactions; for now, this one trick is a seat
belt.
:::

:::step{type=task task=add_trip title="Your turn: a new trip on sale"}
Safar is extending into December. In `10-changing-data/add_trip.sql`, put this trip on sale:

| id | route_id | bus_id | departs_at | fare_paise |
|---|---|---|---|---|
| 481 | 1 | 1 | 1 December 2026, 09:00 | 33000 |

Mysuru, the new city of the concept step, is your model: name the table, list its columns, and give the values in the same
order. A date and a time are written as text in quotes, in the form of chapter 4: `'YYYY-MM-DD HH:MM'`. Numbers need no
quotes.

```bash run
cd /workspace/10-changing-data && psql -f add_trip.sql
```

psql answers `INSERT 0 1`. Then look at what you stored, at the `safar=#` prompt:

```sql
SELECT * FROM trips WHERE id = 481;
```

```text
 id  | route_id | bus_id |     departs_at      | fare_paise
-----+----------+--------+---------------------+------------
 481 |        1 |      1 | 2026-12-01 09:00:00 |      33000
(1 row)
```

The usual slips:

- **Running the file twice.** The second time, the primary key refuses: `duplicate key value violates unique constraint
  "trips_pkey"`. Nothing is wrong: trip 481 is already there.
- **A wrong value.** Check names the column. Correcting the file alone is not enough, because the wrong row is already
  stored. Take it out with `DELETE FROM trips WHERE id = 481;`, then run the corrected file.

Press **Check**.
:::

:::step{type=concept title="DELETE, and when not to"}
`DELETE FROM` removes the rows that match its `WHERE`. The three new cities were only an example, so take them out again:

```sql
DELETE FROM cities WHERE id IN (9, 10, 11);
```

```text
DELETE 3
```

Everything about `UPDATE` applies, doubled: a `DELETE` without `WHERE` empties the table. Look first, use the same
`WHERE`, count, and use a transaction when in doubt.

Foreign keys protect you here too. Deleting a city that routes still point at is refused:

```sql
DELETE FROM cities WHERE id = 1;
```

```text
ERROR:  update or delete on table "cities" violates foreign key constraint "routes_from_city_id_fkey" on table "routes"
DETAIL:  Key (id)=(1) is still referenced from table "routes".
```

Pune cannot vanish while routes start there.

And often, the right answer is **not to delete at all**. A cancelled booking is kept, with `status = 'cancelled'`,
so the refund, the customer's history and the monthly report still add up. This is called a **soft delete**: mark
it, do not destroy it. Real deletion is for data that should truly no longer exist, such as personal data a
customer asks you to erase.
:::

:::step{type=task task=raise_fares title="Your turn: Godavari Coaches raises its fares"}
Godavari Coaches, whose bus 7 runs route 7 (Mumbai to Panaji), announced a **10% fare rise on that route**, for trips
leaving **on or after 20 November 2026**. Earlier trips keep their fares, and no other route changes.

In `10-changing-data/raise_fares.sql`, write the `UPDATE`. Route 13 is your model, and the habit is the same:

1. **Look.** At the `safar=#` prompt, count the trips the announcement covers. Two conditions have to be true. You should
   count 11, one trip a day from 20 to 30 November.
2. **Change.** Put an `UPDATE` with the very same `WHERE` into the file. To add 10% to a whole number of paise, multiply
   it by 110 and then divide by 100. (Multiply first: that keeps the whole-number division of chapter 3 from cutting
   anything off.)
3. **Look again.** Those 11 trips now cost 71,390 paise instead of 64,900.

```bash run
cd /workspace/10-changing-data && psql -f raise_fares.sql
```

psql must answer `UPDATE 11`, the number that you counted. Run it **once**: every run raises the fares again. (Did you
type the worked example too, with bus 4 and route 13? That is fine: Check looks only for the 10% rise.)

The usual slips:

- **No condition on the route:** `UPDATE 176` or more, and Check says how many trips on other routes went up by 10% too.
- **No date:** every trip of route 7 goes up, and Check says `Fares before 20 November changed too`.
- **Two runs:** the fares are 78,529 paise, 10% up twice.
- **The division first:** with `fare_paise * (110 / 100)`, psql says `UPDATE 11`, and no fare has changed. In whole numbers, 110 / 100
  is 1.
- **The bookings raised, too:** those passengers have paid already. A new fare is for the seats that are sold from now on, so change only
  `trips`.
- **`bus_id = 7` instead of `route_id = 7`:** it finds the same trips today, because bus 7 runs only this route. The
  announcement is about the route, and Check asks for that word in your file.
- **`BEGIN` in the file, but no `COMMIT`:** psql says `UPDATE 11`, and the fares are still the old ones. The change was
  thrown away when psql closed.

**To start again**, put the old data back. Every table is then as it was on the first day, and your files stay as they are.
Trip 481 is gone too, so run `add_trip.sql` once more, and then your corrected `raise_fares.sql`:

```bash
psql -f /workspace/restore.sql
```

Press **Check**: it looks at every trip's fare, on every route.
:::

:::step{type=concept title="Loading a file: a list from a spreadsheet"}
So far you typed every row yourself. At work, rows usually arrive in a **file**: a partner sends a spreadsheet, or another
program writes out its data. The form that every program understands is **CSV**, "comma-separated values": plain text, one line
for each row, and commas between the columns.

A travel agent in Kolhapur has sent Safar such a file: people who asked for seats in December. Stay in psql. `\!` lets it run one
command of the shell for you, so you can look at the file first:

```sql
\! cat /workspace/10-changing-data/agent_list.csv
```

```text
name,phone,city,asked_on,seats
"Khan, Ravi",98000 23757,kolhapur,03/11/2026,2
"Menon, Arjun",98000-07919, Pune,05/11/2026,1
"Kale, Sunita",+91 98000 41873,PUNE,05/11/2026,4
"KHAN, RAVI",9800023757,Kolhapur ,03/11/2026,2
"Iyer, Ishaan",98000 55433,pune,12/11/2026,1
"Bhosale, Kiran",-,Kolhapur,12/11/2026,3
"Deshmukh, Anita",98000-58140,nagpur,17/11/2026,2
"kale, sunita",98000 41873,Pune,05/11/2026,4
"Naik, Rohit",98000 77315, Panaji,25/11/2026,1
```

The first line has the names of the columns. `"Khan, Ravi"` stands in double quotes, because this value has a comma inside.
And you can see that people typed this list: spaces in odd places, capitals here and there, a phone number in four different
forms.

Never load such a file straight into a table that matters. First make a **waiting room**: a table where every column is `text`,
without any rule, so that nothing is refused. The word `TEMPORARY` makes it private: only your psql sees it, and it disappears
when you leave psql. (So stay in this psql until the end of the next step.)

```sql
CREATE TEMPORARY TABLE agent_raw (name text, phone text, city text, asked_on text, seats text);
```

```text
CREATE TABLE
```

`\copy` loads the file. Like `\d`, it is an order to psql itself, so it stands on one line and needs no `;`. `HEADER` says that
the first line holds names, and no data:

```sql
\copy agent_raw FROM '/workspace/10-changing-data/agent_list.csv' WITH (FORMAT csv, HEADER)
```

```text
COPY 9
```

Nine rows, as they are in the file:

```sql
SELECT * FROM agent_raw;
```

```text
      name       |      phone      |   city    |  asked_on  | seats
-----------------+-----------------+-----------+------------+-------
 Khan, Ravi      | 98000 23757     | kolhapur  | 03/11/2026 | 2
 Menon, Arjun    | 98000-07919     |  Pune     | 05/11/2026 | 1
 Kale, Sunita    | +91 98000 41873 | PUNE      | 05/11/2026 | 4
 KHAN, RAVI      | 9800023757      | Kolhapur  | 03/11/2026 | 2
 Iyer, Ishaan    | 98000 55433     | pune      | 12/11/2026 | 1
 Bhosale, Kiran  | -               | Kolhapur  | 12/11/2026 | 3
 Deshmukh, Anita | 98000-58140     | nagpur    | 17/11/2026 | 2
 kale, sunita    | 98000 41873     | Pune      | 05/11/2026 | 4
 Naik, Rohit     | 98000 77315     |  Panaji   | 25/11/2026 | 1
(9 rows)
```

**With or without the backslash?** The SQL command behind it is `COPY`, and it does the same work, but Postgres then looks for
the file on **its own** computer, the database server. Your file is not there:

```sql
COPY agent_raw FROM '/workspace/10-changing-data/agent_list.csv' WITH (FORMAT csv, HEADER);
```

```text
ERROR:  could not open file "/workspace/10-changing-data/agent_list.csv" for reading: No such file or directory
HINT:  COPY FROM instructs the PostgreSQL server process to read a file. You may want a client-side facility such as psql's \copy.
```

The `HINT` says what to do: `\copy` reads the file on your side and sends it over. For a big file this is also by far the
fastest way in: one command, instead of thousands of `INSERT`s.
:::

:::step{type=concept title="Cleaning the list, and writing one out"}
The list waits in `agent_raw`. (Did you leave psql since the last step? Then the table is gone: make it again, and load the file
once more.) Before you change anything, find out what is wrong. The dates are the most dangerous part. The agent writes the day
first, and Postgres reads such a date the American way, with the month first:

```sql
SELECT '03/11/2026'::date AS what_postgres_reads;
```

```text
 what_postgres_reads
---------------------
 2026-03-11
(1 row)
```

The 11th of March, and no error. (For `'25/11/2026'` there would be one, because no year has 25 months.) `to_date` takes a
second value that says how to read the text, and then nobody has to guess.

So look first, with a `SELECT` that shows what each column would become. The functions are those of chapter 4:

```sql
SELECT initcap(split_part(name, ', ', 2) || ' ' || split_part(name, ', ', 1)) AS name,
       NULLIF(right(replace(replace(phone, ' ', ''), '-', ''), 10), '') AS phone,
       initcap(trim(city)) AS city,
       to_date(asked_on, 'DD/MM/YYYY') AS asked_on,
       seats::integer AS seats
FROM agent_raw;
```

```text
      name      |   phone    |   city   |  asked_on  | seats
----------------+------------+----------+------------+-------
 Ravi Khan      | 9800023757 | Kolhapur | 2026-11-03 |     2
 Arjun Menon    | 9800007919 | Pune     | 2026-11-05 |     1
 Sunita Kale    | 9800041873 | Pune     | 2026-11-05 |     4
 Ravi Khan      | 9800023757 | Kolhapur | 2026-11-03 |     2
 Ishaan Iyer    | 9800055433 | Pune     | 2026-11-12 |     1
 Kiran Bhosale  |            | Kolhapur | 2026-11-12 |     3
 Anita Deshmukh | 9800058140 | Nagpur   | 2026-11-17 |     2
 Sunita Kale    | 9800041873 | Pune     | 2026-11-05 |     4
 Rohit Naik     | 9800077315 | Panaji   | 2026-11-25 |     1
(9 rows)
```

1. **name**: cut at the comma, put the two pieces the other way round, and give every word a capital letter.
2. **phone**: the inner `replace` takes out the spaces, the outer one the dashes, and `right(..., 10)` keeps the last ten
   characters, so a `+91` in front falls away. Kiran's `-` has become an empty text. `NULLIF(x, '')` turns an empty text into
   NULL, the honest value for "we do not know it". (It is the opposite of `COALESCE`.)
3. **city**: `trim` first, then `initcap`.
4. **asked_on** and **seats** get their real types.

Now you can see what the raw list was hiding: Ravi Khan and Sunita Kale are in it **twice**. In the file their lines looked
different, so `DISTINCT` would have found nothing. Clean first, and remove the repeats afterwards.

The result goes into a real table, with real rules. An `INSERT` can take its rows from a `SELECT` instead of `VALUES`:

```sql
CREATE TABLE enquiries (
  name     text NOT NULL,
  phone    text CHECK (phone ~ '^[0-9]{10}$'),
  city     text NOT NULL,
  asked_on date NOT NULL,
  seats    integer NOT NULL CHECK (seats > 0)
);
INSERT INTO enquiries (name, phone, city, asked_on, seats)
SELECT DISTINCT initcap(split_part(name, ', ', 2) || ' ' || split_part(name, ', ', 1)),
       NULLIF(right(replace(replace(phone, ' ', ''), '-', ''), 10), ''),
       initcap(trim(city)), to_date(asked_on, 'DD/MM/YYYY'), seats::integer
FROM agent_raw;
```

```text
CREATE TABLE
INSERT 0 7
```

Nine lines became seven rows. And because the phone numbers now look like Safar's own, the two can be joined. Who on the
agent's list is a passenger already? `CREATE TABLE ... AS` keeps the answer of a query as a table, here a temporary one:

```sql
CREATE TEMPORARY TABLE answer AS
SELECT e.name, e.city, e.seats, p.id AS passenger_id
FROM enquiries e LEFT JOIN passengers p ON p.phone = e.phone;
SELECT * FROM answer ORDER BY name;
```

```text
SELECT 7
      name      |   city   | seats | passenger_id
----------------+----------+-------+--------------
 Anita Deshmukh | Nagpur   |     2 |
 Arjun Menon    | Pune     |     1 |            1
 Ishaan Iyer    | Pune     |     1 |            7
 Kiran Bhosale  | Kolhapur |     3 |
 Ravi Khan      | Kolhapur |     2 |            3
 Rohit Naik     | Panaji   |     1 |
 Sunita Kale    | Pune     |     4 |
(7 rows)
```

Three of the seven. The sales team would like this list as a file, for their spreadsheet. `\copy` works in the other direction
too, with `TO`, and it takes a query in brackets:

```sql
\copy (SELECT * FROM answer ORDER BY name) TO '/workspace/10-changing-data/enquiries_clean.csv' WITH (FORMAT csv, HEADER)
```

```text
COPY 7
```

```sql
\! cat /workspace/10-changing-data/enquiries_clean.csv
```

```text
name,city,seats,passenger_id
Anita Deshmukh,Nagpur,2,
Arjun Menon,Pune,1,1
Ishaan Iyer,Pune,1,7
Kiran Bhosale,Kolhapur,3,
Ravi Khan,Kolhapur,2,3
Rohit Naik,Panaji,1,
Sunita Kale,Pune,4,
```

Every spreadsheet program opens this file. An empty place after the last comma is a NULL. The list was only an example, so
remove the table (the two temporary ones go by themselves when you leave psql):

```sql
DROP TABLE enquiries;
```

```text
DROP TABLE
```

**Check yourself:** why was the raw table made of `text` columns, and not of a `date` and an `integer`? (Because one line that
does not fit stops the whole load, and nothing is stored. With `text`, everything comes in, and you repair it with SQL.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`SELECT COUNT(*) ... WHERE x` says 6, then `UPDATE ... WHERE x` says `UPDATE 480`. What should you do?
:::
- [ ] Nothing: `UPDATE` counts every row it reads, not only the changed ones
- [x] Stop and undo it: the two `WHERE`s cannot have been the same
- [ ] Run the `UPDATE` once more, until it answers `UPDATE 6`
:::explain
The count is your check. A different number means that the `UPDATE` did not touch the rows you looked at. Inside a
transaction, `ROLLBACK` makes it as if nothing happened. Without one, the old values have to come from a backup.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A customer cancels a booking. Why does Safar set `status = 'cancelled'` instead of deleting the row?
:::
- [ ] A deleted row leaves a gap in the ids, and ids must have no gaps
- [ ] A `DELETE` cannot be undone, not even inside a transaction
- [x] Refunds, the customer's history and the reports still need the booking
:::explain
A soft delete keeps the record and changes its meaning. Totals that count only confirmed bookings filter on
status, as you have done since chapter 2.
:::
:::

:::step{type=deep-dive title="Go deeper: upserts, and changing many rows at once"}
**Insert or update: ON CONFLICT.** "Add this city, or if the id exists, update its name" is one statement in
Postgres: `INSERT INTO cities (id, name, state) VALUES (9, 'Mysore', 'Karnataka') ON CONFLICT (id) DO UPDATE SET
name = EXCLUDED.name`. `EXCLUDED` is the row you tried to insert. `DO NOTHING` skips duplicates quietly.

**UPDATE with a join.** To change rows based on another table: `UPDATE trips t SET fare_paise = fare_paise + 1000
FROM buses b WHERE b.id = t.bus_id AND b.kind = 'AC sleeper'`.

**Big changes in batches.** Updating ten million rows in one statement locks them all and writes a huge amount of
log at once. Teams change big tables in batches of, say, 10,000 rows, in a loop, so other work keeps flowing.

**Backups are the last safety net.** Transactions protect a change while it happens. For mistakes noticed later,
production databases keep backups and a continuous log, so they can be restored to any moment, for example one
minute before the missing `WHERE`.
:::

:::step{type=recap}
You can now:

- add rows with `INSERT INTO ... (columns) VALUES ...`, and see them with `RETURNING`;
- change rows with `UPDATE ... SET ... WHERE`, including values computed from the old ones;
- follow the habit: look with a `SELECT`, change with the same `WHERE`, compare the counts, look again;
- load a CSV file with `\copy`, clean its text, dates and repeats with a `SELECT`, and write a result out to a file;
- try a risky change inside `BEGIN` and undo it with `ROLLBACK`, and prefer a soft delete to `DELETE`.

Next, chapter 11: transactions, all or nothing.

:::photo{src="/lesson-images/sql/sql-10-notes.webp" alt="Handwritten notes about changing data: INSERT INTO t (cols) VALUES; UPDATE ... SET ... WHERE; look, change, look again; no WHERE = every row!; soft delete: mark, keep" ai="true"}
One page of notes for this chapter.
:::
:::
