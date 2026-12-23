:::step{type=story title="Where does an app keep 12,000 bookings?"}
Open a bus booking app and search for Pune to Mumbai tomorrow. In less than a second it shows you every trip, the
seats left on each, the fare, and maybe the seat you picked last time. Somewhere, a program found those answers
among millions of facts: cities, routes, buses, trips, passengers, bookings.

Where are those facts kept, so that thousands of people can search and book **at the same time** without two of
them getting the same seat, and so that nothing is lost when a server restarts? The answer, for almost every app
you have ever used, is a **database**, and the language you use to talk to it is **SQL**.

In this course you will look after the data of **Safar**, a bus ticket booking app that runs buses between Pune,
Mumbai, Goa, Bengaluru and four more cities. Its database is real, running next to you, with 480 trips and
12,005 bookings from November 2026. You will learn to ask it any question, change it safely, and make it fast.

Safar's trips run on long-distance coaches like this one, a Shivneri of the Maharashtra state bus company on the Pune to Mumbai road. Every booked seat on it is a row in a table somewhere.

:::photo{src="/lesson-images/sql/shivneri-bus.webp" alt="A light blue long-distance Volvo coach with large tinted windows, parked on a concrete bus stand" credit="Rsrikanth05" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:MSRTC-Shivneri-Volvo-B7R.jpg"}
An MSRTC Shivneri coach, which runs between Pune and Mumbai.
:::

:::mission
Meet the database, look around its tables, and ask your first two questions in SQL.
:::
:::

:::step{type=concept title="Tables, rows and columns"}
A **relational database** keeps data in **tables**. A table is like a sheet in a spreadsheet, with one strict
difference: every row has exactly the same columns, and every column holds one kind of value. Here is Safar's
`cities` table, all of it:

```text
 id |   name    |    state
----+-----------+-------------
  1 | Pune      | Maharashtra
  2 | Mumbai    | Maharashtra
  3 | Nagpur    | Maharashtra
  4 | Kolhapur  | Maharashtra
  5 | Panaji    | Goa
  6 | Bengaluru | Karnataka
  7 | Hyderabad | Telangana
  8 | Chennai   | Tamil Nadu
```

- A **row** is one thing: one city.
- A **column** is one fact about every row: its `id`, its `name`, its `state`. Each column has a **type**:
  `id` holds whole numbers, `name` holds text.
- The **primary key**, here `id`, is a value that is different for every row, so each row can be found and
  pointed at without confusion. Two cities could share a name; they can never share an id.

Tables point at each other through those ids. A route does not repeat "Pune" and "Mumbai"; it stores
`from_city_id = 1` and `to_city_id = 2`, and you combine the tables when you ask a question (chapter 5).

Where does the word **relational** come from? Not from those links, although many people think so. It comes from
mathematics, where a set of rows with the same columns is called a **relation**. The man who invented these
databases was a mathematician, and he used the word he knew. So a relation is simply a table, and a relational
database is a database made of tables.

Safar has six tables: `cities`, `routes` (from one city to another, with a distance), `buses` (each with an
operator, a kind and a number of seats), `trips` (one bus on one route at one time, with a fare), `passengers`,
and `bookings` (one passenger, one seat, on one trip).

**Check yourself:** why does `routes` store city ids instead of city names? (So each city's name lives in one
place: rename it once in `cities`, and every route sees the change.)
:::

:::step{type=history title="The story of SQL and Postgres"}
SQL is more than fifty years old, and it is still the most widely used language for data in the world.

:::before{title="Before relational databases"}
In the 1960s every program kept its data in its own files, in its own format. To find "all bookings for
Tuesday", a programmer wrote a program that read one booking, then followed a note stored with it that said where
the next booking was, and so on until the end. Early database systems, such as IBM's IMS (built in the late 1960s
for the parts lists of the Apollo moon programme), worked the same way: you had to know **how** the data was stored
to get anything out. Change the storage, and every program that read it broke.
:::

In June 1970 **Edgar F. Codd**, a mathematician at IBM's research lab in San Jose, published a paper called "A
Relational Model of Data for Large Shared Data Banks". His idea: keep data in simple tables, and let people ask
for **what** they want, not **how** to find it. The database itself works out the how.

:::solved
**Ask for what, not how.** With a relational database you describe the answer you want, in one language, and
the database decides how to find it, using indexes and plans it chooses itself. Programs keep working when the
storage changes, and one database can be shared safely by many programs at once.
:::

At IBM, **Donald Chamberlin** and **Raymond Boyce** turned Codd's idea into a language you could type, called
**SEQUEL** (1974). Its name was later shortened to **SQL**, because "SEQUEL" was already a trademark. Meanwhile,
at the University of California, Berkeley, **Michael Stonebraker** built Ingres, and in 1986 started its
successor, **Postgres** ("post-Ingres"). It gained SQL in 1994 and was renamed **PostgreSQL** in 1996.

This is Don Chamberlin, standing beside an exhibit about SQL, the language he designed with Raymond Boyce.

:::photo{src="/lesson-images/sql/don-chamberlin.webp" alt="Don Chamberlin in a dark suit with a flower in his lapel, standing next to a museum panel with his own picture on it" credit="Dicklyon" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Don_Chamberlin.jpg"}
Don Chamberlin, co-designer of SQL.
:::

:::timeline
- **1970** Edgar F. Codd publishes the relational model at IBM.
- **1974** Chamberlin and Boyce describe SEQUEL, later SQL.
- **1979** Oracle ships the first commercial SQL database.
- **1986** SQL becomes an ANSI standard; Stonebraker starts Postgres at Berkeley.
- **1996** PostgreSQL gets its name and its open-source community.
:::

Today PostgreSQL is developed by the **PostgreSQL Global Development Group**, a worldwide community of volunteers
and companies, under a free open-source licence. Codd received the Turing Award, computing's highest prize, in
1981; Stonebraker received it in 2014.

And this is Michael Stonebraker, whose Ingres and Postgres projects at Berkeley led to the database you are using in
this course.

:::photo{src="/lesson-images/sql/michael-stonebraker.webp" alt="Michael Stonebraker, smiling, with glasses and grey hair, in a red shirt" credit="Dcoetzee" license="CC0" source="https://commons.wikimedia.org/wiki/File:Michael_Stonebraker_2.jpg"}
Michael Stonebraker, creator of Ingres and Postgres.
:::

:::usedby{title="Used for"}
- Bookings and orders
- Banking and payments
- Online shops
- Maps and location data
- Analytics and reports
- Almost every web app
:::

:::usedby{title="Postgres is used at"}
- Instagram
- Reddit
- Twitch
- OpenAI, behind ChatGPT
:::

:::funfact
People still argue about how to say it: "S-Q-L" or "sequel". Both are fine. The "sequel" pronunciation is a
leftover from the language's first name.
:::
:::

:::step{type=try title="Meet psql"}
Now you meet the real database. Two new things stand between you and it, and each is a place where you type.

**The terminal.** At the top of this page is a switch with two words, **Read** and **Action**. Choose **Action**. The
lesson stays on the left, and on the right you get your files, an editor, and under the editor a **terminal**: a window
in which you tell a computer what to do by typing instead of clicking. (On a phone you see only the lesson. For the
tasks, use a computer or a tablet.) The terminal shows a line like this, and waits:

```text
learner@sql-from-zero:/workspace$
```

That line is a **prompt**. `/workspace` is the folder you are in, and the `$` at the end means "your turn". You type a
command after it and press **Enter**.

**psql.** The program for talking to a Postgres database from the terminal is called `psql`. It is installed on your
machine, and it already knows where Safar's database is. Press **Run in terminal** on the box below, which types the
command for you, then press **Enter** in the terminal:

```bash run
psql
```

The prompt changes. Now it shows the name of the database, `safar`:

```text
safar=#
```

From here on you have two prompts, and each understands its own language:

| The line ends in | You are talking to | It understands |
|---|---|---|
| `$` | the terminal | commands for the computer, such as `psql` |
| `safar=#` | psql | SQL, and a few commands of psql itself |

In this course, a box with the label **sql** is something to type at the `safar=#` prompt. You can also press **Copy**,
click in the terminal, paste it (**Ctrl+Shift+V**, on a Mac **Cmd+V**, or a right click and Paste), and press **Enter**.
The box under it shows what comes back.

**Look around.** Commands that start with a backslash (`\`) are psql's own helpers, not SQL. `\dt` lists the tables:

```sql
\dt
```

```text
             List of tables
 Schema |    Name    | Type  |  Owner
--------+------------+-------+----------
 public | bookings   | table | postgres
 public | buses      | table | postgres
 public | cities     | table | postgres
 public | passengers | table | postgres
 public | routes     | table | postgres
 public | trips      | table | postgres
(6 rows)
```

`\d trips` describes one table: its columns, their types, its keys and how it points at other tables:

```sql
\d trips
```

```text
                           Table "public.trips"
   Column   |            Type             | Collation | Nullable | Default
------------+-----------------------------+-----------+----------+---------
 id         | integer                     |           | not null |
 route_id   | integer                     |           | not null |
 bus_id     | integer                     |           | not null |
 departs_at | timestamp without time zone |           | not null |
 fare_paise | integer                     |           | not null |
Indexes:
    "trips_pkey" PRIMARY KEY, btree (id)
Foreign-key constraints:
    "trips_bus_id_fkey" FOREIGN KEY (bus_id) REFERENCES buses(id)
    "trips_route_id_fkey" FOREIGN KEY (route_id) REFERENCES routes(id)
Referenced by:
    TABLE "bookings" CONSTRAINT "bookings_trip_id_fkey" FOREIGN KEY (trip_id) REFERENCES trips(id)
```

That is a lot at once, so read it in pieces. There are five columns. `departs_at` is a date and a time. `fare_paise` is a
whole number of paise (Rs 330 is 33000 paise, so no rounding trouble ever). **Nullable** says `not null` for every
column: none of them may be left empty. Under **Indexes** you find the primary key, `id`. (What `btree` and an index are
is the subject of chapter 12; you do not need them before.)

The **foreign keys** say that `bus_id` must be the id of a real bus, and `route_id` of a real route: the database refuses
anything else. **Referenced by** is the other direction: the `bookings` table points at `trips`, so every booking's
`trip_id` must be a real trip.

**The way out.** `\q` (for "quit") leaves psql and brings the `$` prompt back. Typing `psql` opens it again, as often as
you like. If a long answer ever fills the screen and stops at a `:` or at `(END)`, press the key `q` to come back: psql
shows long answers page by page on many computers. In this lab it prints everything at once.

Try `\d bookings` and `\d passengers` yourself, and look for their foreign keys.
:::

:::step{type=example title="Worked example: your first questions"}
A question in SQL is a **query**, and the simplest one asks for rows from a table. Open psql if it is not open (type
`psql` at the `$` prompt), and ask for the first three trips:

```sql
SELECT * FROM trips ORDER BY id LIMIT 3;
```

```text
 id | route_id | bus_id |     departs_at      | fare_paise
----+----------+--------+---------------------+------------
  1 |        1 |      1 | 2026-11-01 09:00:00 |      33000
  2 |        2 |      2 | 2026-11-01 13:15:00 |      24000
  3 |        3 |      3 | 2026-11-01 21:30:00 |      50600
(3 rows)
```

Read it word by word:

1. `SELECT *`: give me columns. `*` means all of them.
2. `FROM trips`: from the `trips` table.
3. `ORDER BY id`: sorted by id. Without it, a database may return rows in any order it finds convenient.
4. `LIMIT 3`: only the first three.
5. `;` ends the statement. **Without it psql keeps waiting**: you press Enter, nothing happens, and the prompt turns
   into `safar-#`, with a minus sign. That means "go on, I am listening". Type the missing `;` and press Enter, or
   press **Ctrl+C** to throw the unfinished statement away and start again.

You rarely need every column. Instead of `*`, name the ones you want, with a comma between them. Here are the first
three cities in the alphabet, only their names and states:

```sql
SELECT name, state FROM cities ORDER BY name LIMIT 3;
```

```text
   name    |   state
-----------+------------
 Bengaluru | Karnataka
 Chennai   | Tamil Nadu
 Hyderabad | Telangana
(3 rows)
```

The columns come back in the order in which you named them. There is a comma **between** two names and none after the
last one. The parts of the query always stand in this order: `SELECT`, `FROM`, `ORDER BY`, `LIMIT`.

A last question: how many bookings are there?

```sql
SELECT COUNT(*) FROM bookings;
```

```text
 count
-------
 12005
(1 row)
```

`COUNT(*)` counts rows instead of listing them. The answer is a tiny table: one column, one row. SQL keywords
are not case sensitive (`select count(*) from bookings` works too), but writing them in capitals makes queries easier
to read.
:::

:::step{type=predict title="Guess first"}
:::question
`SELECT * FROM buses` returns 16 rows with 4 columns. What does `SELECT COUNT(*) FROM buses` return?
:::
- [x] One row with one column: 16
- [ ] 16 rows, each with a count
- [ ] One row with one column: 4
:::explain
`COUNT(*)` turns all the rows into one number. You get a result with one row and one column named `count`. How many
columns the table has plays no part in it.
:::
:::

:::step{type=task task=count_cities title="Your turn: how many cities?"}
So far your queries were gone as soon as they were answered. In the tasks of this course you keep them in a file, so you
can run them again, and so **Check** can read them.

Open `01-why-databases/q1.sql` in the editor. The first lines start with `--`. Those are **comments**, notes for
people, and SQL skips them. (`TODO` in them means: this is waiting for you.) Below them, write one query that
returns **how many cities** Safar serves: one number.

The last worked example is your model. It counted the bookings; you need to count the rows of another table (`\dt`
showed you their names). End the query with a `;`.

Then run the file. This is a command for the terminal, so leave psql first with `\q`: the line must end in `$`, not in
`safar=#`.

```bash run
cd /workspace/01-why-databases && psql -f q1.sql
```

Three new pieces are in that line. `cd` moves the terminal into a folder, here the folder of this chapter. `&&` means
"and if that worked, do the next one". `psql -f q1.sql` runs the file (`-f` for "file") and comes straight back, instead
of opening the `safar=#` prompt.

:::tip
Going in and out of psql gets tiring. The **+** button next to the terminal's tab opens a second terminal: keep psql
open in one of them, and run your files in the other.
:::

The usual slips:

- **`SELECT * FROM ...`** lists the cities instead of counting them, and Check says `returns 3 column(s); the answer has
  1`.
- **The wrong table.** Counting `routes` gives 16, and Check tells you where the cities are.
- **Typing the number itself.** Check looks twice. It adds a city for a moment, runs your query again, and expects the
  answer to change.
- **The file command typed inside psql.** Nothing happens, and the prompt turns into `safar-#`: psql waits for a `;`.
  Press **Ctrl+C**, then `\q`, and run the command again at the `$` prompt.

Press **Check**: it runs your query and compares the answer.
:::

:::step{type=concept title="When the database says no"}
Sooner or later every query has a typo. Postgres does not just fail; it tells you where, and often what you
meant. Here is a misspelt column name:

```sql
SELECT nmae FROM cities;
```

```text
ERROR:  column "nmae" does not exist
LINE 1: SELECT nmae FROM cities;
               ^
HINT:  Perhaps you meant to reference the column "cities.name".
```

Read an error in three parts:

1. **ERROR**: what went wrong. There is no column called `nmae`.
2. **LINE 1** and the `^`: where Postgres stopped understanding.
3. **HINT**: Postgres's guess at what you meant. Often exactly right.

Not every error has a hint. This query has a comma too many, after the last column:

```sql
SELECT name, state, FROM cities;
```

```text
ERROR:  syntax error at or near "FROM"
LINE 1: SELECT name, state, FROM cities;
                            ^
```

The `^` points at `FROM`, but `FROM` is not the mistake. It is only the first word that did not fit: after a comma,
Postgres expected another column. So when you see `syntax error at or near`, look at the place of the `^` **and at what
stands just before it**.

An error changes nothing and costs nothing: fix the query and run it again. Every engineer who writes SQL sees
these every day.
:::

:::step{type=task task=first_trips title="Your turn: the first five trips"}
In `01-why-databases/q2.sql`, write one query that returns the **first five trips by id**: only their `id` and
`departs_at`, lowest id first.

Everything you need is in the worked example: naming columns, sorting, and keeping only the first rows. This time the
table is `trips`, and the rows are sorted by `id`. Try it at the `safar=#` prompt first if you like, then put the query
that works into the file.

You are done when the file prints two columns and five rows, trips 1 to 5. The first leaves at `2026-11-01 09:00:00`,
the fifth at `2026-11-01 23:30:00`.

```bash run
cd /workspace/01-why-databases && psql -f q2.sql
```

The usual slips:

- **`SELECT *`** returns all five columns, and Check says `returns 5 column(s); the answer has 2`.
- **Sorting by `departs_at`.** The earliest buses are not the ones with the lowest ids: trips 6 and 12 leave at 06:30.
- **No `ORDER BY` at all.** Today the rows happen to come back in id order, so the answer looks right, but Check
  refuses it: without `ORDER BY` the order is luck (the second quick check below explains why).

Press **Check** when the five rows look right.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Safar store `fare_paise` as a whole number of paise instead of rupees with decimals?
:::
- [ ] Postgres has no type for numbers with decimals, so a fare has to be a whole number
- [ ] A whole number takes far less room on the disk than a number with decimals
- [x] Whole numbers add up exactly, with nothing to round
:::explain
Many languages store decimal fractions only nearly, so money with decimals can pick up tiny errors when it is added up.
Postgres does have an exact type for decimals (`numeric`), but counting money in its smallest unit is a simple habit that
avoids rounding trouble everywhere: in the database, in Python, in JavaScript.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A query without `ORDER BY` returns trips in id order today. Can you rely on that order tomorrow?
:::
- [ ] Yes: rows always come back in the order in which they were added
- [x] No: without `ORDER BY`, the database may send the rows in any order
- [ ] Yes, because the primary key keeps the table sorted by id
:::explain
The order of rows is not part of the answer unless you ask for it. After updates, or with a different plan, it
can change. If the order matters, say `ORDER BY`.
:::
:::

:::step{type=deep-dive title="Go deeper: why not just a spreadsheet?"}
A spreadsheet is a table too, so why does every app use a database?

**Many people at once.** A database lets thousands of programs read and write the same data at the same moment,
and a rule in it makes sure that two bookings never take the same seat (chapters 9 and 11).

**Rules it enforces.** A spreadsheet cell can hold anything. A database refuses a trip for a bus that does not
exist, a missing fare, or a duplicate id (chapter 9). Bad data is stopped at the door.

**It survives crashes.** Postgres writes every change to a log on disk before saying "done", so a crash or a power
cut never leaves half a booking behind.

**Size and speed.** An Excel sheet stops at 1,048,576 rows, and most spreadsheets get slow long before that. A database
handles billions, and with indexes (chapter 12) finds one row among them in a fraction of a millisecond.

**One language.** SQL works, with small differences, on Postgres, MySQL, SQLite, SQL Server, Oracle and many
analytics tools. What you learn here works almost everywhere.
:::

:::step{type=recap}
You can now:

- explain tables, rows, columns, primary keys and foreign keys;
- tell the story of SQL: Codd's relational model, SEQUEL at IBM, and Stonebraker's Postgres;
- explore a database in psql with `\dt` and `\d`;
- write your first queries with `SELECT`, `FROM`, `ORDER BY`, `LIMIT` and `COUNT(*)`, and read an error.

Next, chapter 2: asking for exactly the rows you need, with `WHERE`.

:::photo{src="/lesson-images/sql/sql-01-notes.webp" alt="Handwritten notes about why databases?: a table = rows and columns; primary key: each row's own id; foreign key: points at another table; SQL: say what, not how; Codd 1970, Postgres 1986" ai="true"}
One page of notes for this chapter.
:::
:::
