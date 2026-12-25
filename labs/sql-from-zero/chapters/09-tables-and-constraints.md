:::step{type=story title="Can a passenger give a trip 11 stars?"}
Welcome to Part 3. Until now you have only read Safar's data. From here on you change it, starting with the most
important change of all: making a new table, and deciding what may go into it.

Safar wants passengers to review their trips: one to five stars and an optional comment. You could make a table
that accepts anything. Then one day a bug in the app sends 11 stars, another sends a review for booking 99999999,
which does not exist, and a third sends a review with no stars at all. Every report built on that table quietly
becomes wrong.

A database can refuse bad data at the door, every time, whatever program sends it. The rules are called
**constraints**, and you write them once, when you create the table. This chapter teaches you to design a table
the way experienced engineers do: with the rules built in.

:::mission
Create the reviews table with every rule a review needs, and make it impossible to sell the same seat twice.
:::
:::

:::step{type=concept title="CREATE TABLE: columns and types"}
A table is created with `CREATE TABLE`, a name, and a list of columns. Each column has a name and a **type**,
which decides what kind of value it can hold:

| Type | Holds | Example |
|---|---|---|
| `integer` | whole numbers (up to 2,147,483,647, about 2 billion) | `14`, `33000` |
| `bigint` | bigger whole numbers | ids of a huge table |
| `text` | text of any length | `'Suresh Pawar'` |
| `numeric(10, 2)` | exact decimals: here at most 10 digits, 2 of them after the point | `796.28` |
| `boolean` | true or false | `true` |
| `date` | a day | `'2026-11-22'` |
| `timestamp` | a day and a time | `'2026-11-22 21:30'` |

The type is already a first rule: `integer` refuses `'fourteen'` (`invalid input syntax for type integer`), and `date`
refuses `'2026-13-45'` (`date/time field value out of range`). Choose the most precise type that fits: a number stored
as text cannot be added up or sorted properly.

Open psql, and make the smallest useful table. psql answers with the name of what it did:

```bash run
psql
```

```sql
CREATE TABLE notes (
  id   integer,
  body text
);
```

```text
CREATE TABLE
```

It works, but it accepts anything. `INSERT INTO` adds rows: name the table and its columns, and after `VALUES` give each
row's values in brackets, in the same order (chapter 10 is about it). Here come three bad notes at once: two with the
same id, and one with no id and no text:

```sql
INSERT INTO notes (id, body) VALUES (1, 'check bus 4'), (1, 'check bus 7'), (NULL, NULL);
```

```text
INSERT 0 3
```

`INSERT 0 3` means that three rows were added. (The 0 is left over from old versions of Postgres, and always 0 now.) No
complaint, and three useless rows. The rest of this chapter adds the rules. This table has done its work, so remove it.
`DROP TABLE` deletes a table with all its rows. There is no undo, so read the name twice before you press Enter:

```sql
DROP TABLE notes;
```

```text
DROP TABLE
```
:::

:::step{type=example title="Worked example: a table of drivers, with every rule"}
Here is a table for Safar's bus drivers, with one rule of each kind. It is only an example, and you remove it at the end
of the chapter:

```sql
CREATE TABLE drivers (
  id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name       text NOT NULL,
  licence_no text NOT NULL UNIQUE,
  bus_id     integer REFERENCES buses(id),
  years      integer CHECK (years >= 0),
  joined_on  date NOT NULL DEFAULT current_date
);
```

```text
CREATE TABLE
```

Each line is one column: its name, its type, then its rules. There is a comma between two columns, and none after the
last. Read it rule by rule:

1. `GENERATED ALWAYS AS IDENTITY`: the database fills in the id itself, 1, 2, 3, and so on, so no two programs
   can ever pick the same one. `PRIMARY KEY`: unique and never empty.
2. `NOT NULL`: a driver must have a name.
3. `UNIQUE`: no two drivers can share a licence number.
4. `REFERENCES buses(id)`: a **foreign key**. `bus_id` must be a real bus (or empty, since it allows NULL here).
5. `CHECK (years >= 0)`: any condition you like. A row for which it is false is refused.
6. `DEFAULT current_date`: when no value is given, use today's date.

Now a good row. `RETURNING *` makes the `INSERT` show the row it stored, defaults filled in:

```sql
INSERT INTO drivers (name, licence_no, bus_id, years)
VALUES ('Suresh Pawar', 'MH12-2011-0042', 1, 14) RETURNING *;
```

```text
 id |     name     |   licence_no   | bus_id | years | joined_on
----+--------------+----------------+--------+-------+------------
  1 | Suresh Pawar | MH12-2011-0042 |      1 |    14 | 2026-12-23
(1 row)

INSERT 0 1
```

You gave four values, and the row has six. The database filled in the id (1) and the date. (`joined_on` is the day on
which we ran this. Yours shows today.) Try to choose the id yourself, and Postgres refuses with `cannot insert a
non-DEFAULT value into column "id"`: `ALWAYS` means always.
:::

:::step{type=try title="Break every rule, on purpose"}
Now try four bad drivers and watch each rule say no. Every refused `INSERT` changes nothing. A missing name:

```sql
INSERT INTO drivers (licence_no, bus_id, years) VALUES ('MH14-2019-0007', 2, 6);
```

```text
ERROR:  null value in column "name" of relation "drivers" violates not-null constraint
DETAIL:  Failing row contains (2, null, MH14-2019-0007, 2, 6, 2026-12-23).
```

A licence number that is already taken:

```sql
INSERT INTO drivers (name, licence_no, bus_id, years) VALUES ('Imran Shaikh', 'MH12-2011-0042', 3, 9);
```

```text
ERROR:  duplicate key value violates unique constraint "drivers_licence_no_key"
DETAIL:  Key (licence_no)=(MH12-2011-0042) already exists.
```

A bus that does not exist:

```sql
INSERT INTO drivers (name, licence_no, bus_id, years) VALUES ('Lata Jadhav', 'GA07-2015-0110', 99, 8);
```

```text
ERROR:  insert or update on table "drivers" violates foreign key constraint "drivers_bus_id_fkey"
DETAIL:  Key (bus_id)=(99) is not present in table "buses".
```

A negative number of years:

```sql
INSERT INTO drivers (name, licence_no, bus_id, years) VALUES ('Lata Jadhav', 'GA07-2015-0110', 5, -2);
```

```text
ERROR:  new row for relation "drivers" violates check constraint "drivers_years_check"
DETAIL:  Failing row contains (5, Lata Jadhav, GA07-2015-0110, 5, -2, 2026-12-23).
```

Each error names the rule that refused, and `DETAIL` shows what was wrong. Notice one curious thing in the last `DETAIL`:
the id is 5. Every attempt took the next id, even the refused ones. So a good driver now gets number 6, not 2:

```sql
INSERT INTO drivers (name, licence_no, bus_id, years) VALUES ('Lata Jadhav', 'GA07-2015-0110', 5, 8) RETURNING *;
```

```text
 id |    name     |   licence_no   | bus_id | years | joined_on
----+-------------+----------------+--------+-------+------------
  6 | Lata Jadhav | GA07-2015-0110 |      5 |     8 | 2026-12-23
(1 row)

INSERT 0 1
```

(Your number is higher if you tried more.) Gaps in such ids are normal and harmless: an id is a name, not a count.

`\d drivers` lists every rule in one place, each with the name that stood in its error:

```sql
\d drivers
```

```text
                           Table "public.drivers"
   Column   |  Type   | Collation | Nullable |           Default
------------+---------+-----------+----------+------------------------------
 id         | integer |           | not null | generated always as identity
 name       | text    |           | not null |
 licence_no | text    |           | not null |
 bus_id     | integer |           |          |
 years      | integer |           |          |
 joined_on  | date    |           | not null | CURRENT_DATE
Indexes:
    "drivers_pkey" PRIMARY KEY, btree (id)
    "drivers_licence_no_key" UNIQUE CONSTRAINT, btree (licence_no)
Check constraints:
    "drivers_years_check" CHECK (years >= 0)
Foreign-key constraints:
    "drivers_bus_id_fkey" FOREIGN KEY (bus_id) REFERENCES buses(id)
```

Keep the table for now. You change it once more after the next task.
:::

:::step{type=predict title="Guess first"}
:::question
In `drivers`, the column is `years integer CHECK (years >= 0)`. An app adds a driver and gives **no** value for `years`.
What happens?
:::
- [ ] The row is refused, because an empty value is not 0 or more
- [ ] The row is saved with 0 years, the smallest value the rule allows
- [x] The row is saved, and `years` stays empty
:::explain
A `CHECK` refuses a row only when its condition is **false**. Here it compares NULL with 0, and the result is unknown
(chapter 4), which passes. The database never makes up a value either: only a `DEFAULT` fills one in. So a column that
must always have a value needs `NOT NULL` **and** its `CHECK`.
:::
:::

:::step{type=task task=reviews_table title="Your turn: the reviews table"}
Write the `CREATE TABLE` for `reviews` in `09-tables-and-constraints/reviews.sql`, with these columns and rules:

| Column | Rules |
|---|---|
| `id` | a whole number that the database fills in itself; the primary key |
| `booking_id` | a whole number; always there; must be a real booking |
| `stars` | a whole number; always there; from 1 to 5, both included |
| `comment` | text; optional |
| `created_at` | a day and a time; always there; the current time when none is given (`now()`) |

You have used every one of these rules on `drivers`. For each column here, find the driver's column with the same kind of
rule, and change what is different: the table it points at, the condition, the default. Every column here except
`comment` needs two rules. (For "from 1 to 5" you may use `BETWEEN`, chapter 2.)

This runs the file:

```bash run
cd /workspace/09-tables-and-constraints && psql -f reviews.sql
```

psql answers `CREATE TABLE`. Then `\d reviews` at the `safar=#` prompt should list one primary key, one check and one
foreign key, with `not null` beside every column except `comment`.

**If something is wrong**, correct the file and run it again. If the table was already made, Postgres says `relation
"reviews" already exists`. Then remove the old one first, with `DROP TABLE reviews;` in psql.

The usual slips, and what Check says:

- **No `CHECK` on the stars:** `A review with 0 stars was accepted`.
- **`stars > 1 AND stars < 5`** leaves out 1 and 5 themselves: `A review with 1 star was refused`.
- **No default for the time:** `created_at should fill itself in`. And `current_date`, the default of `joined_on`, is a day
  without a time: every review would seem to be written at midnight.
- **`now()` in quotes:** `DEFAULT 'now()'` is a text, and Postgres works it out only once, when it makes the table. Then every
  review gets that same moment.
- **`syntax error at or near ")"`**: there is a comma after the last column.

Press **Check**: it tries a few good reviews and two bad ones, and takes them all back at once, so your table stays empty.
:::

:::step{type=concept title="Rules for a table that already exists"}
Tables change as an app grows, so rules can be added later with `ALTER TABLE`. Back to the `drivers` table of the worked
example. (Did you remove it? Go back, and run its `CREATE TABLE` and the two good drivers, Suresh and Lata, again.)

```sql
ALTER TABLE drivers ADD COLUMN phone text;
ALTER TABLE drivers ADD CONSTRAINT phone_digits CHECK (phone ~ '^[0-9]{10}$');
```

```text
ALTER TABLE
ALTER TABLE
```

The first line adds a column, which is empty in every existing row. The second adds a rule and gives it a name of your
own choice, `phone_digits`, which will stand in its error messages. (`~` compares a text with a pattern. This one means
"exactly ten digits".)

When you add a rule to a table that already has data, Postgres first checks **every existing row**. Lata has 8 years, so
this rule comes too late:

```sql
ALTER TABLE drivers ADD CONSTRAINT long_service CHECK (years >= 10);
```

```text
ERROR:  check constraint "long_service" of relation "drivers" is violated by some row
```

The whole `ALTER TABLE` is refused, and nothing has changed. So before you add a rule, look for the rows that would break
it.

**Taking a rule out again.** Rules can be wrong too. Some drivers want to give their number with the country code, `+91` in
front, and `phone_digits` refuses that. A rule goes out by its name, and this is where a good name helps:

```sql
ALTER TABLE drivers DROP CONSTRAINT phone_digits;
```

```text
ALTER TABLE
```

Only the rule is gone. Every row is still there. (`ALTER TABLE drivers DROP COLUMN phone;` would take out the column itself, with
everything in it, so be slower with that one.) You cannot change a rule in place: you drop it, and add the right one.
:::

:::step{type=concept title="A rule about two columns together"}
Suppose every bus has one driver for the day and one for the night. A bus may stand in the table twice, and the word `day` many
times. It is the **pair** of bus and shift that may appear only once. `UNIQUE` can take several columns, and then it looks at
them together:

```sql
ALTER TABLE drivers ADD COLUMN shift text NOT NULL DEFAULT 'day';
ALTER TABLE drivers ADD CONSTRAINT one_driver_per_shift UNIQUE (bus_id, shift);
INSERT INTO drivers (name, licence_no, bus_id, years, shift) VALUES ('Imran Shaikh', 'MH12-2016-0311', 1, 9, 'night');
```

```text
ALTER TABLE
ALTER TABLE
INSERT 0 1
```

Suresh drives bus 1 by day, and now Imran drives it by night. A second night driver for the same bus is refused:

```sql
INSERT INTO drivers (name, licence_no, bus_id, years, shift) VALUES ('Omkar Patil', 'MH12-2020-0450', 1, 5, 'night');
```

```text
ERROR:  duplicate key value violates unique constraint "one_driver_per_shift"
DETAIL:  Key (bus_id, shift)=(1, night) already exists.
```

(And two night drivers who have no bus yet? Both are let in. Their `bus_id` is NULL, and NULL is not equal to NULL, chapter 4. So
`UNIQUE` never finds two empty values to be the same.)

That is the end of the example, so remove the table:

```sql
DROP TABLE drivers;
```

```text
DROP TABLE
```

**Safar's biggest risk** has the same shape: two passengers holding **the same seat on the same trip**. Today the app
avoids it by looking first ("is seat 1 free?") and then booking. But two requests that look at the same instant can both
be told yes, and then both book. Only the database can make it impossible.

The rows of `bookings` have to be clean before the rule can be added. Is any seat taken twice on one trip? Put the
bookings of each trip and seat in a pile, and keep the piles with more than one booking (chapter 6):

```sql
SELECT trip_id, seat_no, COUNT(*) FROM bookings GROUP BY trip_id, seat_no HAVING COUNT(*) > 1;
```

```text
 trip_id | seat_no | count
---------+---------+-------
(0 rows)
```

No rows: the data is clean, so the rule can be added.
:::

:::step{type=task task=one_seat_one_booking title="Your turn: one seat, one booking"}
In `09-tables-and-constraints/one_seat.sql`, add a rule to the existing `bookings` table, so that **no two bookings can
have the same `trip_id` and `seat_no`**. Give it a name that you would understand in an error message, such as
`one_booking_per_seat`.

The rule about a bus and its shift is your model: one `ALTER TABLE`, with another table, another name and another pair of
columns.

```bash run
cd /workspace/09-tables-and-constraints && psql -f one_seat.sql
```

psql answers `ALTER TABLE`. Now try to sell seat 1 of trip 42 a second time:

```sql
INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise)
VALUES (99999, 42, 5, 1, 'confirmed', now(), 33000);
```

```text
ERROR:  duplicate key value violates unique constraint "one_booking_per_seat"
DETAIL:  Key (trip_id, seat_no)=(42, 1) already exists.
```

(If it answers `INSERT 0 1` instead, the rule was not there yet, and the seat has been sold twice. Take that row out again
with `DELETE FROM bookings WHERE id = 99999;`, then go back to your file.)

The usual slips:

- **A rule about `seat_no` alone.** Every bus has a seat 1, so that seat number stands on hundreds of trips. Postgres checks the
  existing rows and refuses: `Key (seat_no)=(1) is duplicated`. It is the pair that must be unique.
- **One column too many.** With `UNIQUE (trip_id, seat_no, passenger_id)` only the **same** passenger is stopped from booking a
  seat twice. Another one still gets in, as the `INSERT` above shows.
- **`relation "one_booking_per_seat" already exists`**: your first try is still there, and its name is taken. Take it out with
  `ALTER TABLE bookings DROP CONSTRAINT one_booking_per_seat;` in psql, then run the corrected file.

Press **Check**. Then read on: this rule has one fault, and the next step repairs it.
:::

:::step{type=concept title="A better rule: only confirmed bookings count"}
Safar keeps cancelled bookings, with their seat numbers. Seat 7 of trip 42 was cancelled, so it is free, and passenger 5 would
like to have it:

```sql
INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise)
VALUES (99999, 42, 5, 7, 'confirmed', now(), 113600);
```

```text
ERROR:  duplicate key value violates unique constraint "one_booking_per_seat"
DETAIL:  Key (trip_id, seat_no)=(42, 7) already exists.
```

Refused. With your rule, a seat that was cancelled once can never be sold again, and the bus leaves with an empty seat. What
Safar really means is: at most one **confirmed** booking for each seat.

A `UNIQUE` constraint cannot have a condition. But behind every such constraint stands a **unique index**, a sorted list that
Postgres uses to find a duplicate quickly (chapter 12 is about indexes), and an index can have a `WHERE`. So take the old rule
out, and make the better one as an index. Only the confirmed bookings go into its list:

```sql
ALTER TABLE bookings DROP CONSTRAINT one_booking_per_seat;
CREATE UNIQUE INDEX one_confirmed_booking_per_seat ON bookings (trip_id, seat_no) WHERE status = 'confirmed';
```

```text
ALTER TABLE
CREATE INDEX
```

(Did you give your rule another name? `\d bookings` lists it.) Now the cancelled seat can be sold:

```sql
INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise)
VALUES (99999, 42, 5, 7, 'confirmed', now(), 113600);
```

```text
INSERT 0 1
```

And seat 1, which is taken, is as safe as before:

```sql
INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise)
VALUES (99998, 42, 5, 1, 'confirmed', now(), 113600);
```

```text
ERROR:  duplicate key value violates unique constraint "one_confirmed_booking_per_seat"
DETAIL:  Key (trip_id, seat_no)=(42, 1) already exists.
```

That was only a trial, so take the new booking out again. (`DELETE` removes rows, and the next chapter is about it.)

```sql
DELETE FROM bookings WHERE id = 99999;
```

```text
DELETE 1
```

The better rule may stay. Press **Check** in your last task once more if you like: it accepts both rules, because both stop a
seat from being sold twice.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why let the database fill in ids (`GENERATED ALWAYS AS IDENTITY`) instead of the app choosing the next number?
:::
- [ ] An app has no way to find out which ids are taken already
- [x] Two apps that ask at the same moment never get the same number
- [ ] The ids have no gaps then, so the highest id is also the number of rows
:::explain
An app that reads the highest id and adds one looks first and acts later. Two apps can do that at the same moment, and
pick the same number. An identity hands out each number once, even to many programs at the same instant. Gaps are normal:
you saw the refused drivers use up their numbers.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You add `CHECK (fare_paise > 0)` to `trips`, but one old trip has a fare of 0. What happens?
:::
- [x] The `ALTER TABLE` is refused until the bad row is fixed
- [ ] The rule is added, and the old trip is deleted
- [ ] The rule is added, but it applies only to rows that come later
:::explain
Postgres checks every existing row when a rule is added, so that no row in the table breaks the rule. Fix the row, then
add the rule. (For very large tables there is an extra, `NOT VALID`, that leaves the old rows for a later check.)
:::
:::

:::step{type=deep-dive title="Go deeper: why rules belong in the database"}
**Apps change; the database stays.** Today one app writes bookings. Next year a second app, an admin tool, a data
import and a teammate's one-off script do too. A rule in one app's code protects only that app. A rule in the
database protects every path in.

**Constraints are documentation.** `\d reviews` tells a new teammate what a review is allowed to be, precisely, and
it can never go out of date.

**Deleting with foreign keys.** If a booking has reviews, Postgres refuses to delete the booking (the reviews would
point at nothing). `REFERENCES bookings(id) ON DELETE CASCADE` deletes the reviews with it; `ON DELETE SET NULL`
empties the column. The default, refusing, is the safest.
:::

:::step{type=recap}
You can now:

- create a table with fitting types, and let the database fill in ids and defaults;
- protect data with `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `REFERENCES` and `CHECK`, and read the errors they raise;
- add columns and rules to an existing table with `ALTER TABLE`, after checking the data first, and drop a rule by its name;
- make a pair of columns unique, so the database itself prevents double-selling a seat;
- make such a rule for some of the rows only, with a unique index and a `WHERE`.

Next, chapter 10: adding, changing and deleting rows, safely.

:::photo{src="/lesson-images/sql/sql-09-notes.webp" alt="Handwritten notes about tables and constraints: NOT NULL, UNIQUE, CHECK; REFERENCES = a foreign key; IDENTITY fills in the id; DEFAULT now(); UNIQUE (trip_id, seat_no)" ai="true"}
One page of notes for this chapter.
:::
:::
