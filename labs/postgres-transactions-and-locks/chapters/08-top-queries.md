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
:::

:::step{type=task task=top_query title="Your turn: rank the statements" file="08-top-queries/top.sql" line="3-5"}
Write `top.sql`: the five statements that used the most time in all.

Step by step:

1. `SELECT calls, round(total_exec_time) AS total_ms, round(mean_exec_time::numeric, 3) AS mean_ms,`
2. the share of all time: `round((100 * total_exec_time / sum(total_exec_time) OVER ())::numeric, 1) AS share,`
   (`sum(...) OVER ()` is a window function: the total of all rows, written next to each row)
3. `left(query, 60) AS query FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 5;`
4. Run it:

```text
 calls | total_ms | mean_ms | share |                            query
-------+----------+---------+-------+--------------------------------------------------------------
 20000 |      281 |   0.014 |  56.5 | SELECT id, amount_paise, channel, status, created_at FROM re
     1 |      134 | 133.608 |  26.9 | SELECT m.serial, r.created_at, r.amount_paise,              +
       |          |         |       |        sum(r.
     5 |       41 |   8.161 |   8.2 | SELECT m.id, m.serial, c.name, c.phone FROM meters m JOIN co
 24115 |       27 |   0.001 |   5.5 | SELECT balance_paise FROM wallets WHERE meter_id = $1
 12950 |       14 |   0.001 |   2.8 | SELECT balance_paise FROM wallets WHERE meter_id = $1
```

Read it before you go on:

- The biggest user of time is the **cheapest** statement: the History tab, 0.014 ms a call, run 20,000 times. Making it
  twice as fast would save more than removing the monthly statement altogether.
- The monthly statement is the slowest per call (134 ms) and only a quarter of the time. Sorting by the mean, you would
  have spent your day on it.
- The same wallet lookup appears **twice**, with 37,065 calls between them. More on both in a moment.

The usual slip: **`ORDER BY mean_exec_time`**, which answers the other question. Check says so.

Press **Check**. (Your numbers will differ a little; the order will not.)
:::

:::step{type=concept title="The N+1 pattern"}
37,065 calls of `SELECT balance_paise FROM wallets WHERE meter_id = $1` in a day with five page views. That shape,
"one query for a list, then one more query for every item in it", is called **N+1**. `page.py`, in this chapter's
folder, is the office's page. Its core:

```python
meters = conn.execute("""SELECT m.id, m.serial, c.name, c.phone FROM meters m JOIN consumers c ON c.id = m.consumer_id
                         WHERE c.circle_id = %s ORDER BY m.serial""", (3,)).fetchall()
for meter_id, serial, name, phone in meters:  # one more query for every meter: the N+1 pattern
    balance = conn.execute("SELECT balance_paise FROM wallets WHERE meter_id = %s", (meter_id,)).fetchone()[0]
    if balance < 5000:
        rows.append((serial, name, phone, balance))
```

Run it with `python3 page.py`:

```text
249 meters under ₹50 in Satara: 7415 queries, 153 ms
```

7,414 meters, so 7,415 queries, to show 249 of them. Here is the surprise: pg_stat_statements says the database spent
**1 microsecond** on each wallet lookup (`mean_ms 0.001`), 41 ms on all of them. The page took 153 ms, and nearly all of
that was **travel**: each query is a round trip from the app to the database and back, and the app waits for every
answer before asking the next question.

:::diagram{name="pg-n-plus-1"}
7,415 round trips for one page, against one query with a join that returns only the 249 rows the page shows.
:::

On the lab the app and the database are on the same computer, so a round trip costs about 20 microseconds. Between two
machines in a data centre or a cloud, a round trip typically costs 0.2 to 1 ms. Our estimate for the real office:
7,415 trips × 0.5 ms ≈ **3.7 seconds**, which is what Satara reported. pg_stat_statements cannot show that cost; only
`calls` gives it away.

Why does the same lookup appear twice? psycopg, the Python driver, sends a Python whole number as the smallest
integer type that fits: `smallint` for meter ids under 32,768, `integer` above. To Postgres those are two different
statements, so they are counted separately. When a query seems to be missing from the ranking, look for its twins.
:::

:::step{type=predict title="Guess first"}
:::question
Would an index make the low-balance page fast?
:::
- [ ] Yes: an index on `wallets.meter_id`
- [x] No: each lookup already uses the primary key and takes a microsecond; the time is in the 7,415 round trips
- [ ] Yes: a BRIN index on balances
:::explain
The database is not the slow part of this page. Fewer questions is the fix: let the database do the matching in one
query, and send back only the 249 rows the page needs.
:::
:::

:::step{type=task task=fix_n_plus_1 title="Your turn: one query for the page" file="08-top-queries/low_balance.sql" line="4-5"}
Write the page's single query in `low_balance.sql`. `page.py` switches to it as soon as the file holds a query.

Step by step:

1. `SELECT m.serial, c.name, c.phone, w.balance_paise`
2. `FROM meters m JOIN consumers c ON c.id = m.consumer_id JOIN wallets w ON w.meter_id = m.id`
3. `WHERE c.circle_id = 3 AND w.balance_paise < 5000 ORDER BY m.serial;`
4. Run `psql -f low_balance.sql` (249 rows), then the page:

```text
$ python3 page.py
249 meters under ₹50 in Satara: 1 queries, 6 ms
   GP00000126 Tushar Jadhav 9000997794 1220
   GP00000319 Bhushan Kale 9002526161 2434
   GP00000400 Rohan Patil 9003167600 3277
```

6 ms instead of 153 on the lab: 25 times faster here, and on a real network the difference is seconds.

The usual slips: **filtering the balance in Python** after fetching every wallet (one query, but 7,414 rows travel to
show 249), and **leaving out `ORDER BY`** (rows come back in whatever order the join produced). Check compares your rows
with the page's.

Press **Check**.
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
Statement A: 1 call, 2,000 ms. Statement B: 400,000 calls, 0.02 ms each. Which matters more for the server's load?
:::
- [ ] A: it is 100,000 times slower
- [x] B: 8,000 ms in all, four times A's total
- [ ] Neither
:::explain
Total time is calls × mean. A busy cheap statement often dominates. A matters to the one person waiting two seconds;
B matters to everyone.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
How do you spot N+1 in pg_stat_statements?
:::
- [ ] By its high mean_exec_time
- [x] By a tiny, simple statement whose calls are many times the number of page views, usually `WHERE id = $1`
- [ ] It appears as a SubPlan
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
statements whose planning costs as much as running them; prepared statements plan once.

**The rest of the picture.** `pg_stat_user_tables` (sequential against index scans per table), `pg_stat_io` (reads and
writes by kind), and in the application, tracing (chapter 18 of the Express course) to see round trips per request.
:::

:::step{type=recap}
You can now:

- read pg_stat_statements: calls, total and mean time, rows, buffers, WAL, per kind of statement;
- rank by total time for capacity and by mean for user-facing slowness, and compute each statement's share;
- recognise N+1 by its calls, and explain why its cost is round trips that the database's own timing cannot see;
- replace it with one query that joins and filters in the database;
- explain why the same statement can appear twice (different parameter types).

Next, chapter 9: a billion readings, and partitioning.
:::
