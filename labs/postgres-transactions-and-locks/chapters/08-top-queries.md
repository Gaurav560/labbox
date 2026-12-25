:::step{type=story title="Where does the time go?"}
Tuesday. No alert, no outage, but two complaints. The Satara circle office says its low-balance page, which lists the
meters about to run out so staff can phone the consumers, "takes seconds". And the finance team wants to know
whether Gridpay needs a bigger database server next year.

Both are the same question: where does the time go? You could guess, or read logs for hours. Nandini opens one view
instead: "pg_stat_statements has been counting every statement this server ran today. Start there."

:::mission
Rank the statements by the time they used and read the ranking correctly; then find the page that asks the database
7,415 questions where one would do, and write that one query.
:::
:::

:::step{type=concept title="pg_stat_statements"}
**pg_stat_statements** is an extension that ships with Postgres. Loaded at server start (this lab's server has
`shared_preload_libraries=pg_stat_statements`, chapter 4) and created in the database with `CREATE EXTENSION`, it keeps
one row per **kind** of statement, with running totals:

| Column | Means |
|---|---|
| `query` | the statement's text, with constants replaced by `$1`, `$2`: every History-tab query is one row |
| `calls` | how many times it ran |
| `total_exec_time`, `mean_exec_time` | milliseconds spent executing, in all and per call |
| `rows` | rows returned or changed, in all |
| `shared_blks_hit`, `shared_blks_read` | pages found in shared buffers, and read from outside |
| `wal_bytes` | WAL written (chapter 3) |
| `userid`, `dbid` | which role and database |

The totals count since the last `pg_stat_statements_reset()`. Tonight's setup reset them, then replayed a short
working day: 20,000 History-tab queries (with chapter 5's index), the Satara low-balance page five times, and one
monthly statement.

Two ways to sort it answer two different questions:

- **by `total_exec_time`**: where does the server's time go? This is the capacity question: halve the top line and the
  whole server gets lighter.
- **by `mean_exec_time`**: which statement is slowest each time? This is what one user waiting feels.

Start with the second. `round(..., 3)` works on exact numbers only, so the time is turned into one with `::numeric` first, and
`left(query, 60)` keeps the lines short:

```bash run
psql <<'SQL'
SELECT calls, round(mean_exec_time::numeric, 3) AS mean_ms, rows, left(query, 60) AS query
FROM pg_stat_statements
ORDER BY mean_exec_time DESC
LIMIT 3;
SQL
```

```text
 calls | mean_ms |  rows  |                            query                             
-------+---------+--------+--------------------------------------------------------------
     1 | 216.754 | 141453 | SELECT m.serial, r.created_at, r.amount_paise,              +
       |         |        |        sum(r.
     5 |  10.346 |  37070 | SELECT m.id, m.serial, c.name, c.phone FROM meters m JOIN co
     1 |   0.050 |      1 | SELECT pg_stat_statements_reset()
(3 rows)
```

(The `+` means that the statement goes on in the next line.) The monthly statement is the slowest, 217 ms. Is that where the
server's time goes? This list cannot tell, because it does not multiply by the calls.
:::

:::step{type=try title="A row's share of the total"}
To see where the time goes, each statement needs one more number: its **share** of all the time. That takes every row's own
value and the total of all rows, on the same line. A window function does it: `sum(...) OVER ()` is the sum over all rows of
the result, repeated next to each one.

With another question, on the meters: which share of them is commercial?

```bash run
psql <<'SQL'
SELECT tariff, count(*) AS meters,
       sum(count(*)) OVER () AS all_meters,
       round(100 * count(*) / sum(count(*)) OVER (), 1) AS share
FROM meters
GROUP BY tariff
ORDER BY meters DESC;
SQL
```

```text
   tariff    | meters | all_meters | share 
-------------+--------+------------+-------
 residential |  42858 |      50000 |  85.7
 commercial  |   7142 |      50000 |  14.3
(2 rows)
```

`count(*)` is the group's own number, `sum(count(*)) OVER ()` the 50,000 of all groups together, and 100 times one divided by
the other is the share in per cent.
:::

:::step{type=task task=top_query title="Your turn: rank the statements" file="08-top-queries/top.sql" line="3-5"}
Write `top.sql`: the five statements that used the most time **in all**, the most first. Five columns, in this order and with
these names:

- `calls`;
- `total_ms`: all its execution time, rounded to whole milliseconds;
- `mean_ms`: its execution time per call, with 3 decimals;
- `share`: its part of the execution time of *all* statements, in per cent, with 1 decimal;
- `query`: the first 60 characters.

Run it with `psql -f top.sql` in `/workspace/08-top-queries`. This is what our run printed:

```text
 calls | total_ms | mean_ms | share |                            query                             
-------+----------+---------+-------+--------------------------------------------------------------
 20000 |      587 |   0.029 |  56.6 | SELECT id, amount_paise, channel, status, created_at FROM re
     1 |      217 | 216.754 |  20.9 | SELECT m.serial, r.created_at, r.amount_paise,              +
       |          |         |       |        sum(r.
 24115 |      131 |   0.005 |  12.6 | SELECT balance_paise FROM wallets WHERE meter_id = $1
     5 |       52 |  10.346 |   5.0 | SELECT m.id, m.serial, c.name, c.phone FROM meters m JOIN co
 12950 |       47 |   0.004 |   4.5 | SELECT balance_paise FROM wallets WHERE meter_id = $1
(5 rows)
```

Your times will differ, and the lines below the first may change places: some of these totals are close together. The calls
are the same for everybody. (Your own statements are counted as well. A slow one can get into the list.)

Read it before you go on:

- The biggest user of time is the **cheapest** statement: the History tab, 0.029 ms a call, run 20,000 times. Making it
  twice as fast would save more than removing the monthly statement altogether.
- The monthly statement is the slowest per call (217 ms), and only a fifth of the time. Sorting by the mean, you would have
  spent your day on it.
- The same wallet lookup appears **twice**, with 37,065 calls between them. More on both in a moment.

The usual slips: **sorting by the mean**, which answers the other question, and **the share of the five lines alone**, worked out
after `LIMIT` has cut the list: the task asks for the share of all statements. Tonight the two are close together, so Check also
runs your file with a copy of the statistics in which they are far apart.

Press **Check**.
:::

:::step{type=concept title="The N+1 pattern"}
37,065 calls of `SELECT balance_paise FROM wallets WHERE meter_id = $1` in a day with five page views. (Five times 7,414
meters would be 37,070. The last lookup of each view is missing: `page.py` ends without closing its transaction, and
Postgres counts a statement only when it is finished.) That shape, "one query for a list, then one more query for every item
in it", is called **N+1**. `page.py`, in this chapter's folder, is the office's page. Its core:

```python
meters = conn.execute("""SELECT m.id, m.serial, c.name, c.phone FROM meters m JOIN consumers c ON c.id = m.consumer_id
                         WHERE c.circle_id = %s ORDER BY m.serial""", (3,)).fetchall()
for meter_id, serial, name, phone in meters:  # one more query for every meter: the N+1 pattern
    balance = conn.execute("SELECT balance_paise FROM wallets WHERE meter_id = %s", (meter_id,)).fetchone()[0]
    if balance < 5000:
        rows.append((serial, name, phone, balance))
```

Run it:

```bash run
cd /workspace/08-top-queries
python3 page.py
```

```text
249 meters under ₹50 in Satara: 7415 queries, 486 ms
   GP00000126 Tushar Jadhav 9000997794 1220
   GP00000319 Bhushan Kale 9002526161 2434
   GP00000400 Rohan Patil 9003167600 3277
```

7,414 meters, so 7,415 queries, to show 249 of them. Here is the surprise: pg_stat_statements says that the database spent
0.004 to 0.005 ms on each wallet lookup, and 178 ms on the lookups of all five page views together. That is 36 ms for one
page. The page took 486 ms, and most of that was **travel**: each query is a round trip from the app to the database and back,
and the app waits for every answer before it asks the next question.

:::diagram{name="pg-n-plus-1"}
7,415 round trips for one page, against one query with a join that returns only the 249 rows the page shows.
:::

In the lab the app and the database are on the same
computer, so a round trip costs well under a tenth of a millisecond. Between two machines in a data centre or a cloud, it
typically costs 0.2 to 1 ms. Our estimate for the real office: 7,415 trips × 0.5 ms ≈ **3.7 seconds**, which is what Satara
reported. pg_stat_statements cannot show that cost; only `calls` gives it away.

Why does the same lookup appear twice? Ask for the number by which Postgres tells kinds of statement apart, `queryid`:

```bash run
psql -c "SELECT calls, queryid, query FROM pg_stat_statements WHERE query LIKE 'SELECT balance_paise%' ORDER BY calls DESC"
```

```text
 calls |       queryid       |                         query                         
-------+---------------------+-------------------------------------------------------
 53053 | 5478711561783412890 | SELECT balance_paise FROM wallets WHERE meter_id = $1
 28490 | 9157467132397105489 | SELECT balance_paise FROM wallets WHERE meter_id = $1
(2 rows)
```

(More calls than before, because we had run the page six more times.) The text is the same and the `queryid` is not. psycopg, the Python driver, sends a Python whole number as the smallest
integer type that fits: `smallint` for meter ids under 32,768, `integer` above. To Postgres those are two different
statements, so they are counted separately. When a query seems to be missing from the ranking, look for its twins.
:::

:::step{type=predict title="Guess first"}
:::question
Would an index make the low-balance page fast?
:::
- [ ] Yes: an index on `wallets.meter_id`, the column that every lookup asks for
- [x] No: each lookup is already as cheap as it gets, and the page needs 7,415 of them
- [ ] Yes: an index on `wallets.balance_paise`, so that low balances are found at once
:::explain
`meter_id` is the primary key of `wallets`, so every lookup uses its index already and takes about 0.005 ms. The app never
asks for low balances, so an index on them would not be used. The database is not the slow part of this page. Fewer questions
is the fix: let the database do the matching in one query, and send back only the 249 rows the page needs.
:::
:::

:::step{type=try title="From N+1 to one"}
The refund desk's screen has the same shape on a small scale. It asks for the three newest failed recharges, and then, for
each one, for the serial of its meter:

```bash run
psql <<'SQL'
SELECT id, meter_id, amount_paise FROM recharges WHERE status = 'failed' ORDER BY created_at DESC LIMIT 3;
SELECT serial FROM meters WHERE id = 36535;
SELECT serial FROM meters WHERE id = 19943;
SELECT serial FROM meters WHERE id = 10157;
SQL
```

```text
   id   | meter_id | amount_paise 
--------+----------+--------------
 999991 |    36535 |        10000
 999959 |    19943 |       100000
 999922 |    10157 |        50000
(3 rows)

   serial   
------------
 GP00036535
(1 row)

   serial   
------------
 GP00019943
(1 row)

   serial   
------------
 GP00010157
(1 row)
```

Four round trips. In one query, the table of the small lookups moves into the list as a **JOIN**, and the lookup's condition
becomes the join's condition:

```bash run
psql <<'SQL'
SELECT r.id, m.serial, r.amount_paise
FROM recharges r
JOIN meters m ON m.id = r.meter_id
WHERE r.status = 'failed'
ORDER BY r.created_at DESC
LIMIT 3;
SQL
```

```text
   id   |   serial   | amount_paise 
--------+------------+--------------
 999991 | GP00036535 |        10000
 999959 | GP00019943 |       100000
 999922 | GP00010157 |        50000
(3 rows)
```

And if the app threw rows away after looking at the value it fetched (`if balance < 5000` on the low-balance page), that test
goes into the WHERE. Then those rows never travel at all.
:::

:::step{type=task task=fix_n_plus_1 title="Your turn: one query for the page" file="08-top-queries/low_balance.sql" line="4-5"}
Write the page's single query in `low_balance.sql`. Its answer must be exactly what the page shows today:

- every meter of Satara (circle 3) with a balance under 5,000 paise;
- four columns: `serial`, the consumer's `name` and `phone`, and `balance_paise`;
- in the order of the serial.

`page.py`, above, has both queries that it must replace, and the test on the balance. Run your query first, then the page: it
switches to your query as soon as the file holds one. (It sends the file to the server as it is, so keep psql's own commands,
such as `\timing`, out of it.)

```bash
cd /workspace/08-top-queries
psql -f low_balance.sql
python3 page.py
```

The query prints 249 rows, and the page:

```text
249 meters under ₹50 in Satara: 1 queries, 7 ms
   GP00000126 Tushar Jadhav 9000997794 1220
   GP00000319 Bhushan Kale 9002526161 2434
   GP00000400 Rohan Patil 9003167600 3277
```

7 ms instead of 486, with the database on the same computer. On a real network the difference is seconds.

The usual slips: **leaving the balance test to Python** (one query, but 7,414 rows travel to show 249), and **no `ORDER BY`**.
Without it the rows come back in whatever order the join produced. Tonight that happens to be the order of the serial, and
nothing promises it for tomorrow. Check looks for both. Then it sets one wallet to exactly 5,000 paise and gives one meter to another
consumer, both for a moment: under 5,000 is under 5,000, and tonight every meter has the same number as its consumer.

Press **Check**.
:::

:::step{type=try title="One slow call: the slow-query log, with the plan"}
`pg_stat_statements` keeps sums. One slow call among many fast ones disappears in the mean, and `$1` hides which value it was. That
is the job of the **slow-query log**: with `log_min_duration_statement`, the server writes every statement that took longer than a
limit into its log, with the time of day and the real values.

Switch it on for one role, `reports`, with a limit of 20 ms. (On a real server the limit is more often between 250 ms and a second.)
Then the report tool adds up the recharges of four groups of meters:

```bash run
psql -q -c "ALTER ROLE reports SET log_min_duration_statement = '20ms'"
for meters in "100 AND 110" "7000 AND 7010" "1 AND 30000" "300 AND 320"; do
  PGUSER=reports psql -q -o /dev/null -c "SELECT sum(amount_paise) FROM recharges WHERE meter_id BETWEEN $meters"
done
psql -c "SELECT calls, round(mean_exec_time::numeric, 1) AS mean_ms, round(max_exec_time::numeric, 1) AS max_ms, query
         FROM pg_stat_statements WHERE query LIKE 'SELECT sum(amount_paise) FROM recharges%'"
psql -At -c "SELECT pg_read_file('log/postgresql.log')" | grep "duration:" | tail -3
```

```text
 calls | mean_ms | max_ms |                                  query                                   
-------+---------+--------+--------------------------------------------------------------------------
     4 |    10.8 |   39.3 | SELECT sum(amount_paise) FROM recharges WHERE meter_id BETWEEN $1 AND $2
(1 row)

2026-12-24 02:14:09.403 UTC [147] LOG:  duration: 40.289 ms  statement: SELECT sum(amount_paise) FROM recharges WHERE meter_id BETWEEN 1 AND 30000
```

The mean gives nobody a reason to look. `max_ms` says that one of the four calls was slow, and the log says **which one**, and when: the
meters 1 to 30,000. (`pg_read_file` reads a file on the database's machine, here the server's log. Only a superuser may do that, or a
role that was given the right.)

Now the next question: why? You could run the statement again with EXPLAIN. But the plan at 09:00 need not be the plan of 02:10.
**`auto_explain`**, a module that comes with Postgres, writes the plan that was really used into the log. The role's sessions load it when
they start:

```bash run
psql -q -c "ALTER ROLE reports SET session_preload_libraries = 'auto_explain'" -c "ALTER ROLE reports SET auto_explain.log_min_duration = '20ms'"
PGUSER=reports psql -q -o /dev/null -c "SELECT sum(amount_paise) FROM recharges WHERE meter_id BETWEEN 1 AND 30000"
psql -At -c "SELECT pg_read_file('log/postgresql.log')" | grep -A 4 "plan:" | tail -5
```

```text
2026-12-24 02:14:10.059 UTC [152] LOG:  duration: 37.194 ms  plan:
	Query Text: SELECT sum(amount_paise) FROM recharges WHERE meter_id BETWEEN 1 AND 30000
	Aggregate  (cost=25054.74..25054.75 rows=1 width=8)
	  ->  Seq Scan on recharges  (cost=0.00..23521.00 rows=613497 width=4)
	        Filter: ((meter_id >= 1) AND (meter_id <= 30000))
```

For a few meters, the planner uses the index on `meter_id`. For more than half of the table, reading all of it is cheaper. One line in
`pg_stat_statements`, two plans, and only the log can tell you so.

Before you switch this on for a whole server, think of three things:

- **The limit.** A low one on a busy server fills the disk with log and costs time of its own.
- **The values.** The log now holds what the queries held: names, phone numbers, amounts. Protect it like the tables.
- **`auto_explain.log_analyze = on`** adds the real rows and times to the plan. But then every statement is measured, the fast ones too,
  and that can slow down the whole server. Use it for a short time, and with `auto_explain.log_timing = off`.

Nobody reads such a log by eye every day: `pgBadger`, a free program, turns it into a report with the slowest statements and an example
of each. Put the role back as it was:

```bash run
psql -q -c "ALTER ROLE reports RESET log_min_duration_statement" -c "ALTER ROLE reports RESET session_preload_libraries" -c "ALTER ROLE reports RESET auto_explain.log_min_duration"
psql -c '\drds'
```

```text
          List of settings
  Role   | Database |   Settings    
---------+----------+---------------
 reports |          | work_mem=32MB
(1 row)
```

(`work_mem` stays: chapter 4 gave it to this role.)
:::

:::step{type=history title="Counting statements"}
:::timeline
- **2009** PostgreSQL 8.4 ships pg_stat_statements, written by Takahiro Itagaki. Each different text was a different row, so `meter_id = 4242` and `meter_id = 4243` were counted apart.
- **2012** PostgreSQL 9.2: Peter Geoghegan's normalisation replaces constants with placeholders, and one kind of statement becomes one row. It turned the extension into the first tool most teams reach for.
- **2020** PostgreSQL 13 adds planning time and WAL columns.
:::

The name "N+1" comes from object-relational mappers (ORMs), libraries that turn rows into objects. Asking a list of
objects for a related object, one at a time, quietly sends one query each; most ORMs have a way to load them together
(`select_related` in Django, `joinedload` in SQLAlchemy, `include` in many others).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The monthly report: 1 call, 2,000 ms. The balance query: 400,000 calls, 0.02 ms each. Which one costs the server more?
:::
- [x] The balance query: 8,000 ms in all, four times as much
- [ ] The report: its one call is 100,000 times slower than the other's
- [ ] Neither: a slow rare statement and a fast busy one cost about the same
:::explain
Total time is calls × mean. A busy cheap statement often dominates. The report matters to the one person waiting two
seconds; the balance query matters to everyone.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
How do you spot N+1 in pg_stat_statements?
:::
- [ ] By a high `mean_exec_time`: the page is slow, so its statement is slow
- [x] By a tiny lookup with far more calls than the page has views
- [ ] By its text: the ranking marks a statement that is run inside a loop
:::explain
Each call is fast, so it never shows up as slow. The giveaway is the count. Compare `calls` with how often the page
or job runs.
:::
:::

:::step{type=deep-dive title="Go deeper: using pg_stat_statements well"}
**Reset and compare.** Totals since the last reset mix good days and bad. Take snapshots (copy the view into a table
every hour) and compare them, or reset before a test: `SELECT pg_stat_statements_reset();`.

**I/O, not only time.** `ORDER BY shared_blks_read DESC` finds the statements that read most from outside shared
buffers: candidates for an index or more memory.

**Planning time.** `pg_stat_statements.track_planning = on` adds `total_plan_time`, useful for very short, very frequent
statements whose planning costs as much as running them. A prepared statement can save most of it: after five runs with a
fresh plan each, Postgres may keep one plan for all the runs that follow.

**The rest of the picture.** `pg_stat_user_tables` (sequential against index scans per table), `pg_stat_io` (reads and
writes by kind), and in the application, tracing: a record of each request with every query it sent, where N+1 is hard to miss.
:::

:::step{type=recap}
You can now:

- read pg_stat_statements: calls, total and mean time, rows, buffers, WAL, per kind of statement;
- rank by total time for capacity and by mean for user-facing slowness, and compute each statement's share;
- recognise N+1 by its calls, and explain why its cost is round trips that the database's own timing cannot see;
- replace it with one query that joins and filters in the database;
- explain why the same statement can appear twice (different parameter types);
- catch a single slow call in the slow-query log, with its values and the plan it really used (`auto_explain`).

Next, chapter 9: a billion readings, and partitioning.
:::
