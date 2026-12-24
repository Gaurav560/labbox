:::step{type=story title="Konkan Lines changes its name"}
A letter arrives at Safar: Konkan Lines has merged with another company and will be called "Konkan Coastal Lines"
from Monday. A simple change, surely. But the name is not stored once. It is typed out on every one of the
operator's buses, in the `buses` table. Open psql, and look:

```bash run
psql
```

```sql
SELECT id, operator, kind FROM buses WHERE operator = 'Konkan Lines' ORDER BY id;
```

```text
 id |   operator   |     kind
----+--------------+---------------
  5 | Konkan Lines | AC seater
  6 | Konkan Lines | AC sleeper
 13 | Konkan Lines | non-AC seater
(3 rows)
```

Three rows to change today. In a bigger company, three thousand, and the day someone updates most of them but not
all, Safar has two operators that are really one, and every total per operator is quietly wrong.

This is a **design** problem, not a query problem, and it has a well-known cure: store each fact in **one place**,
and point at it from everywhere else. This chapter teaches that idea, called **normalisation**, and you will apply it
to Safar's real tables.

:::mission
Give bus operators their own table, and make every bus point at its operator by id.
:::
:::

:::step{type=concept title="One fact, one place"}
Look at why `cities` was designed the way it was in chapter 1. A route does not say "Pune"; it says
`from_city_id = 1`, and the name lives once, in `cities`. Rename Pune in one row, and every route, every report and
every screen sees the change.

The operator's name breaks that rule: it is a fact about the **operator**, stored on every **bus**. That repetition
causes three classic problems, called **anomalies**:

| Anomaly | What goes wrong in Safar |
|---|---|
| Update anomaly | renaming Konkan Lines means changing every one of its buses, and missing one splits it in two |
| Insert anomaly | a new operator signed this week, with no buses yet, has nowhere to be stored |
| Delete anomaly | removing an operator's last bus erases the operator itself: nothing remembers that it ever existed |

The fix is always the same shape: a table for the thing (`operators`), with an id, and an **id column** wherever
the thing is used (`buses.operator_id`), protected by a foreign key.

Here is the rule of thumb behind normalisation, which database people put in formal steps ("normal forms"): **every
column in a table should describe that table's thing, the whole thing, and nothing but that thing.** `kind` and
`seats` describe a bus. The operator's name describes an operator, so it belongs in the operator's table.

**Check yourself:** a `trips` table with a `route_distance_km` column on every trip: is that one fact in one place?
(No: the distance is a fact about the route, so it belongs in `routes`, where it already is.)
:::

:::step{type=example title="Worked example: bus kinds get their own table"}
`kind` is repeated on every bus too, so here is the full move on that column. It is only an example, and at the end you
take it out again. It takes four steps.

**1. Make the new table**, with an id and a unique name:

```sql
CREATE TABLE bus_kinds (
  id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL UNIQUE
);
```

```text
CREATE TABLE
```

**2. Fill it** with the values that exist today, each once. `INSERT ... SELECT` stores the rows that a query returns, as
in chapters 10 and 11, and `DISTINCT` leaves out the repeats, as in chapter 3:

```sql
INSERT INTO bus_kinds (name) SELECT DISTINCT kind FROM buses ORDER BY kind RETURNING *;
```

```text
 id |     name
----+---------------
  1 | AC seater
  2 | AC sleeper
  3 | non-AC seater
(3 rows)

INSERT 0 3
```

Nobody typed a name, so nobody could mistype one.

**3. Point at it.** Every bus gets a new column for the id of its kind, with a foreign key:

```sql
ALTER TABLE buses ADD COLUMN kind_id integer REFERENCES bus_kinds(id);
```

```text
ALTER TABLE
```

The new column is still empty in all sixteen rows. This `UPDATE` fills it. It reads from a second table, which stands after
`FROM`, and its `WHERE` says which row of that table belongs to which bus: the one whose name is the bus's own kind.
(`b` and `k` are short names for the two tables, as in the joins of chapter 5.)

```sql
UPDATE buses b SET kind_id = k.id FROM bus_kinds k WHERE k.name = b.kind;
```

```text
UPDATE 16
```

Sixteen buses, sixteen rows. Look at the last four of them:

```sql
SELECT b.id, b.kind, b.kind_id, k.name
FROM buses b JOIN bus_kinds k ON k.id = b.kind_id WHERE b.id > 12 ORDER BY b.id;
```

```text
 id |     kind      | kind_id |     name
----+---------------+---------+---------------
 13 | non-AC seater |       3 | non-AC seater
 14 | AC sleeper    |       2 | AC sleeper
 15 | non-AC seater |       3 | non-AC seater
 16 | AC sleeper    |       2 | AC sleeper
(4 rows)
```

**4. Check, then lock it in.** No bus may be left without a kind:

```sql
SELECT COUNT(*) FROM buses WHERE kind_id IS NULL;
```

```text
 count
-------
     0
(1 row)
```

```sql
ALTER TABLE buses ALTER COLUMN kind_id SET NOT NULL;
```

```text
ALTER TABLE
```

(Why was the column not `NOT NULL` from the beginning? Because sixteen buses were already there, and in that moment none of
them had a value for it. Postgres would have refused.)

And what was all this good for? Renaming a kind now changes one row, however many buses there are. (2+1 is a common layout:
two berths on one side of the aisle, and one on the other.)

```sql
UPDATE bus_kinds SET name = 'AC sleeper (2+1)' WHERE name = 'AC sleeper';
SELECT b.id, b.operator, k.name FROM buses b JOIN bus_kinds k ON k.id = b.kind_id
WHERE k.name = 'AC sleeper (2+1)' ORDER BY b.id;
```

```text
UPDATE 1
 id |     operator     |       name
----+------------------+------------------
  1 | Sahyadri Travels | AC sleeper (2+1)
  3 | Deccan Rides     | AC sleeper (2+1)
  6 | Konkan Lines     | AC sleeper (2+1)
  9 | Kaveri Travels   | AC sleeper (2+1)
 12 | Deccan Rides     | AC sleeper (2+1)
 14 | Godavari Coaches | AC sleeper (2+1)
 16 | Sahyadri Travels | AC sleeper (2+1)
(7 rows)
```

`UPDATE 1`, and all seven AC sleepers have the new name. In a real company, the old text column `kind` would be dropped as
soon as every program reads the new one. Here, take the example out again:

```sql
ALTER TABLE buses DROP COLUMN kind_id;
DROP TABLE bus_kinds;
```

```text
ALTER TABLE
DROP TABLE
```
:::

:::step{type=predict title="Guess first"}
:::question
After the move, a program inserts a bus with `kind_id = 9`, and there is no kind 9. What happens?
:::
- [x] The foreign key refuses it
- [ ] The bus is stored, and its `kind_id` stays empty
- [ ] Postgres adds a kind 9 without a name to `bus_kinds`
:::explain
The foreign key from chapter 9 does the guarding: a bus can only point at a kind that exists. With a text column,
a typo like `'AC sleepr'` would have been stored without a word.
:::
:::

:::step{type=task task=operators_table title="Your turn: an operators table"}
Now the operators get a table of their own. In `13-designing-tables/operators.sql`, write two statements:

1. **Create the table** `operators` with two columns: an `id`, a whole number which the database fills in by itself and which
   is the primary key, and a `name`, which is a text, must be given, and may never be there twice.
2. **Fill it** with every operator name that appears in `buses`, each name once. Do not type the names. Let a query find
   them.

Steps 1 and 2 of the worked example are your model. There, the names came from the column `kind`. Which column of `buses`
do they come from this time?

```bash run
cd /workspace/13-designing-tables && psql -f operators.sql
```

psql answers `CREATE TABLE` and `INSERT 0 5`. Look at your new table, at the `safar=#` prompt:

```sql
SELECT * FROM operators ORDER BY id;
```

```text
 id |       name
----+------------------
  1 | Deccan Rides
  2 | Godavari Coaches
  3 | Kaveri Travels
  4 | Konkan Lines
  5 | Sahyadri Travels
(5 rows)
```

(Your operators may have other ids. That is fine: an id only has to be unique.)

The usual slips:

- **Running the file twice.** Then both statements are refused: `relation "operators" already exists`, and `duplicate key
  value violates unique constraint "operators_name_key"`. The table stays as it was, with five operators. The rules that
  you wrote are already protecting it.
- **A rule is missing.** Check names it. Correcting the file alone is not enough, because the table already exists. Take it
  away with `DROP TABLE operators CASCADE;` in psql, then run the corrected file. (`CASCADE` also takes away the foreign
  keys that point at the table. So if you have done the next task already, `buses` needs its key back: `ALTER TABLE buses
  DROP COLUMN operator_id;`, and then run `operator_id.sql` once more.)

Press **Check**.
:::

:::step{type=task task=buses_operator_id title="Your turn: buses point at their operator"}
Finish the move. In `13-designing-tables/operator_id.sql`, write three statements:

1. **Add a column** `operator_id` to `buses`: a whole number that references `operators`.
2. **Fill it in**: every bus gets the id of its own operator.
3. **Lock it in**: make the column `NOT NULL`.

Steps 3 and 4 of the worked example did the same for the kinds. For the second statement, ask yourself two things. From
which table do you read the ids? And which two names must be equal, so that every bus finds its own operator?

(Keep the old text column `operator` for now. Check compares with it.)

```bash run
cd /workspace/13-designing-tables && psql -f operator_id.sql
```

psql answers `ALTER TABLE`, `UPDATE 16` and `ALTER TABLE`. And now the letter from the beginning of this chapter. The new
name counts from Monday, so try it inside a transaction and take it back:

```sql
BEGIN;
UPDATE operators SET name = 'Konkan Coastal Lines' WHERE name = 'Konkan Lines';
SELECT b.id, o.name, b.kind FROM buses b JOIN operators o ON o.id = b.operator_id
WHERE o.name = 'Konkan Coastal Lines' ORDER BY b.id;
ROLLBACK;
```

```text
BEGIN
UPDATE 1
 id |         name         |     kind
----+----------------------+---------------
  5 | Konkan Coastal Lines | AC seater
  6 | Konkan Coastal Lines | AC sleeper
 13 | Konkan Coastal Lines | non-AC seater
(3 rows)

ROLLBACK
```

One row changed, and all three buses carry the new name. With three thousand buses, it would still be one row.

The usual slips:

- **Running this file before `operators.sql`.** Postgres answers `relation "operators" does not exist`. Do the task before
  this one first, then run this file again.
- **No `WHERE` in the `UPDATE`.** psql still answers `UPDATE 16`, but now all the buses have the same operator, and Check says
  how many of them point at the wrong one. Correct the file and run it again. Its first statement is then refused, because
  the column already exists. That is fine: the other two do their work.
- **`NOT NULL` already in the first statement.** Postgres answers `column "operator_id" of relation "buses" contains null
  values`, for the reason in the worked example. Add first, then fill, then lock.

Press **Check**.
:::

:::step{type=example title="Many to many: a table in the middle"}
One operator has many buses, and each bus belongs to one operator. That is called **one to many**, and you have just built
it: the foreign key stands on the side of the many.

Teams draw their tables as a map, called an **ER diagram** (E for entity, the thing in a table, and R for relationship).
Here is Safar's, with your new table. Each line is a foreign key. The spread toes at one end of it, `<`, `>` or `^`, are
called a **crow's foot**, and they stand on the side where there can be many rows:

```text
+-----------+      +-------+      +-------+      +--------+      +--------+
| operators |-----<| buses |-----<| trips |>-----| routes |>-----| cities |
+-----------+      +-------+      +-------+      +--------+      +--------+
                                      |                               |
                                      ^                               |
                                 +----------+      +------------+     |
                                 | bookings |>-----| passengers |>----+
                                 +----------+      +------------+
```

Read the line between `trips` and `bookings` aloud: one trip has many bookings, and each booking belongs to one trip. (Between
`routes` and `cities` there are really two foreign keys, one for the start and one for the end.) You can draw such a map of
any database: `\d` with a table's name shows the lines that leave it (`Foreign-key constraints`), and the lines that arrive
(`Referenced by`).

Now look for the line between `passengers` and `trips`. There is none, although one passenger takes many trips, and one trip
carries many passengers. That is **many to many**, and no foreign key alone can say it. It needs a **table in the middle**,
with a foreign key to both sides. Each of its rows ties one from the left to one from the right. `bookings` is that table:
every row ties one passenger to one trip. It even has room for the facts about this tie, which are the seat, the price and
the status. (Other names for such a table are link table and junction table.)

Build one yourself. Safar wants to show what a bus has on board: blankets, charging points, a toilet. One bus has several of
these, and each of them is in many buses. Why not simply a text column with `'blanket, toilet'`? Because then several facts
hide in one cell, and nothing stops `'blankets'` in the next one. And three columns, `feature_1` to `feature_3`, are one too
few for the first bus that has four. So:

```sql
CREATE TABLE features (
  id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL UNIQUE
);
CREATE TABLE bus_features (
  bus_id     integer REFERENCES buses(id),
  feature_id integer REFERENCES features(id),
  PRIMARY KEY (bus_id, feature_id)
);
```

```text
CREATE TABLE
CREATE TABLE
```

`bus_features` is the table in the middle. Its primary key consists of **both** columns. So the same pair can be there only
once, and neither half of it may be empty. Now fill the two tables:

```sql
INSERT INTO features (name) VALUES ('blanket'), ('charging point'), ('toilet') RETURNING *;
INSERT INTO bus_features (bus_id, feature_id)
VALUES (1, 1), (1, 2), (1, 3), (2, 2), (3, 1), (3, 2);
```

```text
 id |      name
----+----------------
  1 | blanket
  2 | charging point
  3 | toilet
(3 rows)

INSERT 0 3
INSERT 0 6
```

Bus 1 has all three, bus 2 only charging points, and bus 3 has blankets and charging points. To read that with names, go
through the table in the middle, with two joins. `string_agg` is an aggregate for texts: it writes all the texts of a group
into one, with a separator between them:

```sql
SELECT b.id, b.kind, string_agg(f.name, ', ' ORDER BY f.name) AS on_board
FROM buses b
JOIN bus_features bf ON bf.bus_id = b.id
JOIN features f ON f.id = bf.feature_id
GROUP BY b.id, b.kind
ORDER BY b.id;
```

```text
 id |    kind    |            on_board
----+------------+---------------------------------
  1 | AC sleeper | blanket, charging point, toilet
  2 | AC seater  | charging point
  3 | AC sleeper | blanket, charging point
(3 rows)
```

And which buses have blankets **and** charging points? `WHERE f.name = 'blanket' AND f.name = 'charging point'` finds
nothing, because every row holds only one name. Let `WHERE` keep the rows of both, and let `HAVING` keep the buses that have
two such rows:

```sql
SELECT bf.bus_id
FROM bus_features bf JOIN features f ON f.id = bf.feature_id
WHERE f.name IN ('blanket', 'charging point')
GROUP BY bf.bus_id
HAVING COUNT(*) = 2
ORDER BY bf.bus_id;
```

```text
 bus_id
--------
      1
      3
(2 rows)
```

Can that count go wrong, when somebody enters the charging points of bus 2 twice? Then bus 2 would have two rows as well,
without a single blanket. But the primary key is watching:

```sql
INSERT INTO bus_features (bus_id, feature_id) VALUES (2, 2);
```

```text
ERROR:  duplicate key value violates unique constraint "bus_features_pkey"
DETAIL:  Key (bus_id, feature_id)=(2, 2) already exists.
```

Take the example out again. The table in the middle goes first, because it points at the other one:

```sql
DROP TABLE bus_features;
DROP TABLE features;
```

```text
DROP TABLE
DROP TABLE
```
:::

:::step{type=example title="Views: a query with a name"}
Safar's accountants have a report of their own. It reads the text column `operator` in `buses`, and one day that column will
be gone. Do they have to learn your new tables now? No. Give them a **view**: a query with a name, which you can read like a
table.

```sql
CREATE VIEW bus_list AS
SELECT b.id, o.name AS operator, b.kind, b.seats
FROM buses b JOIN operators o ON o.id = b.operator_id;
```

```text
CREATE VIEW
```

```sql
SELECT * FROM bus_list WHERE operator = 'Konkan Lines' ORDER BY id;
```

```text
 id |   operator   |     kind      | seats
----+--------------+---------------+-------
  5 | Konkan Lines | AC seater     |    40
  6 | Konkan Lines | AC sleeper    |    30
 13 | Konkan Lines | non-AC seater |    45
(3 rows)
```

It looks like a table, but it stores **no rows**. Postgres keeps only the query, and runs it each time when somebody reads
the view. So a view is never out of date. Rename the operator, and read the view again:

```sql
BEGIN;
UPDATE operators SET name = 'Konkan Coastal Lines' WHERE name = 'Konkan Lines';
SELECT * FROM bus_list WHERE operator LIKE 'Konkan%' ORDER BY id;
ROLLBACK;
```

```text
BEGIN
UPDATE 1
 id |       operator       |     kind      | seats
----+----------------------+---------------+-------
  5 | Konkan Coastal Lines | AC seater     |    40
  6 | Konkan Coastal Lines | AC sleeper    |    30
 13 | Konkan Coastal Lines | non-AC seater |    45
(3 rows)

ROLLBACK
```

What is a view good for?

- A long join is written once, and everybody uses it by its name.
- A word like "income" means the same in every report, because it is worked out in one place.
- An old program still finds the shape it knows, while you improve the tables below.
- People can read a view of `passengers` that leaves out the phone numbers, instead of the table itself.

**When the query is slow.** A view is as slow as its query, because that runs every time. Sometimes the answer takes long,
and may be a little old. Then let Postgres **store** the rows of the answer. That is a **materialized view**:

```sql
CREATE MATERIALIZED VIEW route_income AS
SELECT t.route_id, COUNT(*) AS bookings, SUM(b.amount_paise) / 100 AS rupees
FROM bookings b JOIN trips t ON t.id = b.trip_id
WHERE b.status = 'confirmed'
GROUP BY t.route_id;
```

```text
SELECT 16
```

Sixteen rows are stored, one for each route. A question to `route_income` adds nothing up any more. It reads these rows. The
price for that: they stay as they are, whatever happens to the bookings, until you say `REFRESH`. Cancel one booking of
route 8, and look at the stored row before and after it:

```sql
BEGIN;
UPDATE bookings SET status = 'cancelled' WHERE id = 201;
SELECT * FROM route_income WHERE route_id = 8;
REFRESH MATERIALIZED VIEW route_income;
SELECT * FROM route_income WHERE route_id = 8;
ROLLBACK;
```

```text
BEGIN
UPDATE 1
 route_id | bookings | rupees
----------+----------+--------
        8 |      910 | 859040
(1 row)

REFRESH MATERIALIZED VIEW
 route_id | bookings | rupees
----------+----------+--------
        8 |      909 | 858096
(1 row)

ROLLBACK
```

The first answer still counts 910 bookings, although one was cancelled a moment ago. After the refresh, it is 909. Many teams
refresh such a view every night, for a report that a hundred people open in the morning.

Now you know three things that can be read like a table:

| | Stores rows | What it shows | Gone when |
|---|---|---|---|
| view | no | the data of this moment | you drop it |
| materialized view | yes | the data of the last `REFRESH` | you drop it |
| temporary table (chapter 10) | yes | what you have put into it | you leave psql |

Take both examples away again:

```sql
DROP VIEW bus_list;
DROP MATERIALIZED VIEW route_income;
```

```text
DROP VIEW
DROP MATERIALIZED VIEW
```
:::

:::step{type=concept title="Do not split too far"}
Normalisation is a tool, not a religion. Two honest warnings.

**Not every repeated value is a problem.** `status` repeats `'confirmed'` on ten thousand bookings, but
`'confirmed'` is not a thing with its own facts (no address, no contact person, no name that might change). A short
fixed set of values is fine as text, ideally with a `CHECK (status IN ('confirmed', 'cancelled'))`. By this rule, our three
bus kinds could stay as text too. They earn their own table on the day a kind gets facts of its own, such as a photo or a
price per kilometre.

**Some copies are deliberate.** A booking stores `amount_paise`, even though the trip has a fare. That is not a
mistake: the fare can change later (you raised fares in chapter 10), but what this passenger **paid** must never
change. A value that records what was true **at a moment** belongs on the record of that moment.

Systems for reports and statistics go further and keep wide tables full of repeats on purpose (called **denormalised**),
because they are read all the time and hardly ever changed. Apps that take bookings, like Safar, keep their working tables
normalised, because they are updated all day and must never contradict themselves.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A `passengers` table has columns `city_name` and `city_state`. What is the better design?
:::
- [ ] One text column for both, such as `'Pune, Maharashtra'`
- [ ] The same two columns, but both of them `NOT NULL`
- [x] A `city_id` that points at `cities`
:::explain
The state is a fact about the city, not about the passenger. Safar stores each city's name and state once, in `cities`, and
every passenger points at the row. One text column would be worse still: then you cannot even ask for a state alone.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `bookings` keep its own `amount_paise` instead of always reading the trip's current fare?
:::
- [ ] Reading the fare from `trips` would need a join, and joins are to be avoided
- [x] What a passenger paid must stay as it was, even when the trip's fare changes later
- [ ] It is a mistake in the design, and a foreign key would repair it
:::explain
The booking records a moment. Copies that keep history are deliberate. Normalise the facts that should be the same
everywhere, and keep a snapshot of the facts that must not change after the event.
:::
:::

:::step{type=deep-dive title="Go deeper: normal forms, and changing a live database"}
**The normal forms.** First normal form: one value per cell (no "Pune, Mumbai, Goa" in one column; that is a separate
table of rows). Second and third: every column depends on the key, the whole key, and nothing but the key, the rule
of thumb from this chapter. Beyond third normal form there are more (Boyce-Codd, fourth and fifth), but most real
designs stop at the third.

**Migrations.** In a real app the four steps of the worked example ship as a **migration**: a versioned script the
deploy runs once, recorded in a table so it never runs twice (tools such as Flyway, Liquibase and Alembic do this).
Big tables are migrated in small, safe steps: add the column, fill it in batches, switch the code, add `NOT NULL`, and
only later drop the old column.
:::

:::step{type=recap}
You can now:

- spot repeated facts, and name the update, insert and delete anomalies they cause;
- move a repeated value into its own table: create, fill with `INSERT ... SELECT`, point with a foreign key, fill with
  `UPDATE ... FROM`, and lock in with `NOT NULL`;
- read an ER diagram, and connect many to many with a table in the middle;
- give a query a name with `CREATE VIEW`, and store its answer in a materialized view;
- tell a harmful repeat from a harmless one (a fixed set of values) and from a deliberate snapshot (what was paid);
- explain why booking apps keep normalised tables.

Next, chapter 14, the capstone: November's report, from everything you have learned.

:::photo{src="/lesson-images/sql/sql-13-notes.webp" alt="Handwritten notes about designing tables: one fact, one place; repeated name? own table + id; INSERT ... SELECT DISTINCT; UPDATE ... FROM to fill ids; snapshots: what was paid" ai="true"}
One page of notes for this chapter.
:::
:::
