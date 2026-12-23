:::step{type=story title="Two million searches, and a slow app"}
Welcome to Part 4: fast and safe. Safar's app records every search people make, "Pune to Mumbai on 20 November",
to learn what people want. After three weeks, the `searches` table holds **two million rows**. (Opening this
chapter has just created it for you.)

Two screens read it all day. "My recent searches" shows one passenger's searches. The "how busy is this route"
badge counts the searches for one route and one date. Both were instant when the table was small. Now each of them needs
about a twentieth of a second. That sounds short, but it is a twentieth of a second of hard work for the database's
processor, every time, and hundreds of people open these screens every second. The processor is busy all day, and the team
is talking about a bigger, more expensive server.

They do not need one. They need an **index**. In this chapter you will measure, with the database's own numbers, how an
index of only 14 MB makes such a query about fifty times faster.

:::mission
Make a passenger's searches fast, and make the app's trip search fast, each with the right index.
:::
:::

:::step{type=try title="How slow is it, exactly?"}
Never guess about speed; measure. In psql, `\timing on` makes every statement report how long it took. It starts with a
backslash, like `\d` and `\q`, so it is an order to psql itself. Such an order has no semicolon, and it stands alone: press
Enter after it, before you go on with SQL.

```bash run
psql
```

```sql
\timing on
```

```text
Timing is on.
```

Now count the searches of one passenger:

```sql
SELECT COUNT(*) FROM searches WHERE passenger_id = 42;
```

```text
 count
-------
  1000
(1 row)

Time: 144.882 ms
```

The last line is the answer, in milliseconds (1 ms is a thousandth of a second). Now run the same query a few more times.
The first run is usually the slowest: once, on a busy computer, it took us two seconds. After that we saw 35 to 90 ms. The
time is never quite the same, and it depends on what else the computer is doing.

To find out **why** it takes that long, put `EXPLAIN ANALYZE` in front of a query. Postgres then runs the query, but it
does not show the rows. It shows its **plan**: what it did, step by step, with the real times. It brings its own clock, so
switch psql's clock off first:

```sql
\timing off
```

```text
Timing is off.
```

Then ask for the plan:

```sql
EXPLAIN ANALYZE SELECT * FROM searches WHERE passenger_id = 42;
```

```text
                                                   QUERY PLAN
----------------------------------------------------------------------------------------------------------------
 Seq Scan on searches  (cost=0.00..39706.00 rows=996 width=32) (actual time=0.191..36.392 rows=1000.00 loops=1)
   Filter: (passenger_id = 42)
   Rows Removed by Filter: 1999000
   Buffers: shared hit=7335 read=7371 written=47
 Planning:
   Buffers: shared hit=14 read=2 dirtied=1 written=2
 Planning Time: 0.141 ms
 Execution Time: 36.437 ms
(8 rows)
```

The lines are long. In a narrow terminal they go on in the next line, which does no harm. Four things in this plan matter
now:

1. **Seq Scan on searches**: a sequential scan. Postgres read the table from its first page to its last, and looked at
   **every row**.
2. **Rows Removed by Filter: 1999000**: of the two million rows, it threw away all but the 1,000 of passenger 42.
3. **Buffers**: a table is stored in **pages** of 8 kB. `hit` counts the pages that were already in Postgres's own memory,
   `read` the pages that it had to fetch from outside. Add the two in the line below `Rows Removed by Filter`: 14,706
   pages. That is the whole table, 115 MB, for one passenger. (`written` and `dirtied`, if you see them, are
   housekeeping.)
4. **Execution Time**: how long it took. It moves from run to run as well. So compare times in rough sizes, never to the
   last digit.

(Two more words you will meet: `cost` and the first `rows` are what Postgres expected before it started, and `actual` is
what really happened. The lines under `Planning` say what it had to look up to make the plan. When you ask the same thing
again, they are often missing.)

To find 1,000 rows, Postgres looked at 2,000,000. That is the whole problem.
:::

:::step{type=concept title="What an index is"}
An **index** is a separate, sorted structure that points into the table, like the index at the back of a book:
instead of reading every page to find "passengers", you look it up in the index and go straight to pages 112 and
340.

Books have had indexes for centuries. This one is from an atlas of China, printed in 1655: sorted words, each with the
pages where it appears.

:::photo{src="/lesson-images/sql/atlas-index.webp" alt="A page of an old printed book titled INDEX, with columns of names in alphabetical order and page numbers" credit="Martino Martini (atlas), edited by Waldyrious" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Novus_Atlas_Sinensis_-_First_page_of_the_index.jpg"}
The index of the Novus Atlas Sinensis, 1655.
:::

Postgres's standard index is a **B-tree**. At the bottom it keeps every value of the column in sorted order, each with the
place of its row in the table. Above that stands a small tree of signposts: the top page says which page to read next for
which values, and that page says the same for the level below it. For our two million rows, the tree is three pages high,
so any value is found after reading three pages. A table a hundred times bigger needs only one page more.

Try it with a question about time: what did people search for in the one minute after 18:00 on 20 October? First without
an index:

```sql
EXPLAIN ANALYZE SELECT * FROM searches
WHERE searched_at >= '2026-10-20 18:00' AND searched_at < '2026-10-20 18:01';
```

```text
                                                                       QUERY PLAN
--------------------------------------------------------------------------------------------------------------------------------------------------------
 Seq Scan on searches  (cost=0.00..44706.00 rows=65 width=32) (actual time=11.154..63.296 rows=60.00 loops=1)
   Filter: ((searched_at >= '2026-10-20 18:00:00'::timestamp without time zone) AND (searched_at < '2026-10-20 18:01:00'::timestamp without time zone))
   Rows Removed by Filter: 1999940
   Buffers: shared hit=7382 read=7324 written=47
 Planning:
   Buffers: shared hit=5 read=2 written=2
 Planning Time: 0.090 ms
 Execution Time: 63.310 ms
(8 rows)
```

The same picture as before: a sequential scan through two million rows, to keep 60 of them. Now build an index.
`CREATE INDEX` takes a name for the new index, then `ON`, the table, and in brackets the column to sort by:

```sql
CREATE INDEX searches_time_idx ON searches (searched_at);
```

```text
CREATE INDEX
```

That took a second or two: Postgres read the whole table once, sorted the two million moments, and wrote them down. The
name is your choice. Table, column and `idx` is a common habit, and it makes plans easy to read. Now the same question again:

```sql
EXPLAIN ANALYZE SELECT * FROM searches
WHERE searched_at >= '2026-10-20 18:00' AND searched_at < '2026-10-20 18:01';
```

```text
                                                                         QUERY PLAN
------------------------------------------------------------------------------------------------------------------------------------------------------------
 Index Scan using searches_time_idx on searches  (cost=0.43..9.73 rows=65 width=32) (actual time=0.021..0.029 rows=60.00 loops=1)
   Index Cond: ((searched_at >= '2026-10-20 18:00:00'::timestamp without time zone) AND (searched_at < '2026-10-20 18:01:00'::timestamp without time zone))
   Index Searches: 1
   Buffers: shared read=5
 Planning:
   Buffers: shared hit=18 read=2
 Planning Time: 0.201 ms
 Execution Time: 0.048 ms
(8 rows)
```

**Index Scan using searches_time_idx**: Postgres went down the tree to 18:00, walked along the sorted times until 18:01,
and fetched only the rows it met there.

- `Index Cond` is the condition that it looked up in the index. `Index Searches: 1` says that it went down the tree once.
- `Rows Removed by Filter` is gone: no row was read for nothing.
- `Buffers` says 5 pages, instead of 14,706.
- `Execution Time` is less than a tenth of a millisecond, instead of 63 ms. That is more than a thousand times faster.

Nothing in the query changed, and it does not mention the index. The **planner**, the part of Postgres that decides how
each query is answered, saw the index and chose it by itself.

`\d` lists a table's indexes below its columns:

```sql
\d searches
```

```text
                           Table "public.searches"
    Column    |            Type             | Collation | Nullable | Default
--------------+-----------------------------+-----------+----------+---------
 id           | bigint                      |           | not null |
 passenger_id | integer                     |           | not null |
 from_city_id | integer                     |           | not null |
 to_city_id   | integer                     |           | not null |
 travel_date  | date                        |           | not null |
 searched_at  | timestamp without time zone |           | not null |
Indexes:
    "searches_pkey" PRIMARY KEY, btree (id)
    "searches_time_idx" btree (searched_at)
```

**Check yourself:** `searches_time_idx` is yours. Where does `searches_pkey` come from? (From `PRIMARY KEY`, chapter 9.
Postgres makes an index for every primary key by itself. So looking up one `id` was fast from the beginning.)
:::

:::step{type=example title="Worked example: what a fast query is worth"}
A fast answer is only half of it. Think about what the database's processor has to do. A processor has several **cores**,
and one core works on one query at a time.

Take the screen "my recent searches". Without an index, its query needed 35 to 90 ms of work when we ran it. Let us
calculate with 45 ms: then one core can answer about **22 of them a second** (1000 / 45). With the index that you build in
the next task, it needed 0.5 to 0.9 ms. Let us take 0.7 ms: then one core can answer about **1,400 a second**
(1000 / 0.7). Suppose the screen is opened 300 times a second at the evening peak:

| | Time per query | Queries per core per second | Cores busy at 300 a second |
|---|---|---|---|
| No index | 45 ms | about 22 | about **14** |
| With the index | 0.7 ms | about 1,400 | about **0.2** |

(Rough arithmetic from this lab's measurements. A real server has caches, and other work to do. The shape is what
matters.)

Without the index, that one screen needs a large, expensive database server of its own. With it, the screen costs
almost nothing. This is why the first question about a slow database is "which index is missing?", long before "which
bigger server should we buy?".

**An index has a price too.** It takes space. How much?

```sql
SELECT pg_size_pretty(pg_relation_size('searches')) AS table_size,
       pg_size_pretty(pg_relation_size('searches_time_idx')) AS index_size;
```

```text
 table_size | index_size
------------+------------
 115 MB     | 43 MB
(1 row)
```

(`pg_relation_size` gives the size of a table or an index in bytes, and `pg_size_pretty` writes it for people.) And it
makes writing slower, because every new row must be entered in every index as well. We added 200,000 rows to this table to
see it: 0.4 to 0.8 seconds with the primary key alone, 1.6 to 2.4 seconds with three more indexes. So you index the
columns that your important queries **filter, join and sort on**, not every column.
:::

:::step{type=predict title="Guess first"}
:::question
You have an index on `passenger_id`. Does `SELECT COUNT(*) FROM searches`, with no `WHERE`, get faster too?
:::
- [ ] Yes, as much as the search for one passenger does
- [ ] Yes, but only if the index was made before the rows
- [x] No, because it has to count every row anyway
:::explain
An index helps to find **some** rows without looking at the others. This question is about all of them, so there is
nothing to leave out. The planner knows that and keeps the sequential scan: 77 ms in our run, with the index in place.
:::
:::

:::step{type=task task=index_passenger title="Your turn: fast recent searches"}
The screen "my recent searches" asks for `WHERE passenger_id = 42`, with the number of whoever is looking. You measured it
at the start of this chapter: a sequential scan through two million rows, 36 ms in our plan.

In `12-indexes/passenger_index.sql`, create an index on the `searches` table that this query can use. The index on
`searched_at` is your model. Ask yourself one question: by which column must the index be sorted, so that all the searches
of one passenger stand together? A good name for it is `searches_passenger_idx`.

```bash run
cd /workspace/12-indexes && psql -f passenger_index.sql
```

psql answers `CREATE INDEX` after a second or two. Now measure, at the `safar=#` prompt. Run this **twice** and look at the
second plan (the first time, many of the pages are not in Postgres's memory yet):

```sql
EXPLAIN ANALYZE SELECT * FROM searches WHERE passenger_id = 42;
```

```text
                                                               QUERY PLAN
----------------------------------------------------------------------------------------------------------------------------------------
 Bitmap Heap Scan on searches  (cost=12.15..3140.16 rows=996 width=32) (actual time=0.200..0.813 rows=1000.00 loops=1)
   Recheck Cond: (passenger_id = 42)
   Heap Blocks: exact=1000
   Buffers: shared hit=1004
   ->  Bitmap Index Scan on searches_passenger_idx  (cost=0.00..11.90 rows=996 width=0) (actual time=0.091..0.092 rows=1000.00 loops=1)
         Index Cond: (passenger_id = 42)
         Index Searches: 1
         Buffers: shared hit=4
 Planning Time: 0.065 ms
 Execution Time: 0.845 ms
(10 rows)
```

Less than a millisecond, instead of 36. This plan has two steps, and you read it from the inside out:

1. **Bitmap Index Scan on searches_passenger_idx**: Postgres looked up passenger 42 in your index and collected the places
   of the 1,000 rows.
2. **Bitmap Heap Scan on searches**: then it fetched the rows from the table, which Postgres calls the heap. They lie in
   1,000 different pages (`Heap Blocks: exact=1000`). So it sorted the places first, to read the pages in order.

For a few rows that lie close together, like the 60 of one minute, Postgres takes the simpler `Index Scan`. For hundreds
of rows all over the table, it likes this way better. Both use the index.

The usual slips:

- **Running the file twice.** The second time, Postgres answers `relation "searches_passenger_idx" already exists`. The
  index is there, and nothing is wrong.
- **The plan still says `Seq Scan`.** Then the index is sorted by another column. `\d searches` shows which one.
  `DROP INDEX searches_passenger_idx;` takes it away, and you can correct the file and run it again.

Press **Check**: it looks at the indexes and at the plan.
:::

:::step{type=concept title="One index, several columns"}
Every morning, Safar's managers ask another question: how many people want to travel to Mumbai on 20 November? Mumbai is
city 2, so the `WHERE` has two conditions:

```sql
EXPLAIN ANALYZE SELECT * FROM searches
WHERE to_city_id = 2 AND travel_date = '2026-11-20';
```

```text
                                                   QUERY PLAN
-----------------------------------------------------------------------------------------------------------------
 Seq Scan on searches  (cost=0.00..44706.00 rows=5667 width=32) (actual time=0.193..55.318 rows=5556.00 loops=1)
   Filter: ((to_city_id = 2) AND (travel_date = '2026-11-20'::date))
   Rows Removed by Filter: 1994444
   Buffers: shared hit=7862 read=6844 written=47
 Planning:
   Buffers: shared hit=5 read=1 written=1
 Planning Time: 6.000 ms
 Execution Time: 55.447 ms
(8 rows)
```

A sequential scan again, to keep 5,556 rows of two million. (The planning took longer this time: for a new question,
Postgres has to look a few things up first. When we asked a second time, it needed a tenth of a millisecond.)

An index can hold **several columns**. They stand in the same pair of brackets, separated by commas:

```sql
CREATE INDEX searches_arrival_idx ON searches (to_city_id, travel_date);
```

```text
CREATE INDEX
```

This index is sorted by the first column, and where the first is the same, by the second. A phone book works like that: by
surname, and within one surname by first name. So all searches for Mumbai stand together, and among them all those for 20
November. Ask again (twice, as before):

```sql
EXPLAIN ANALYZE SELECT * FROM searches
WHERE to_city_id = 2 AND travel_date = '2026-11-20';
```

```text
                                                              QUERY PLAN
---------------------------------------------------------------------------------------------------------------------------------------
 Bitmap Heap Scan on searches  (cost=78.51..11067.72 rows=5667 width=32) (actual time=0.793..3.980 rows=5556.00 loops=1)
   Recheck Cond: ((to_city_id = 2) AND (travel_date = '2026-11-20'::date))
   Heap Blocks: exact=5556
   Buffers: shared hit=5564
   ->  Bitmap Index Scan on searches_arrival_idx  (cost=0.00..77.10 rows=5667 width=0) (actual time=0.309..0.310 rows=5556.00 loops=1)
         Index Cond: ((to_city_id = 2) AND (travel_date = '2026-11-20'::date))
         Index Searches: 1
         Buffers: shared hit=8
 Planning Time: 0.060 ms
 Execution Time: 4.084 ms
(10 rows)
```

One search in the index, and it knew all 5,556 places.

**The order of the columns matters.** A phone book helps you when you know the surname. When you know only the first name,
Asha, it is not much use, because the Ashas are spread over the whole book. We asked our new index three questions and
looked at the line `Index Searches`, which says how often Postgres went down the tree:

| The question | Index Searches | Why |
|---|---|---|
| `to_city_id = 2` | 1 | all the searches for Mumbai stand together |
| `to_city_id = 2 AND travel_date = '2026-11-20'` | 1 | and within them, each date stands together |
| `travel_date = '2026-11-20'` | 10 | the date appears once in every city's part, so Postgres jumps from city to city |

This jumping is called a **skip scan**. It is new in Postgres 18, and it only pays when the first column has few different
values, like our eight cities. We also tried an index on `(searched_at, passenger_id)`. There, every row has its own time,
and for passenger 42 Postgres went back to the sequential scan of the whole table.

So put the columns first that your question compares with `=`, and among those, the one that most of your other questions
use too.

You do not need this index any more. `DROP INDEX` takes an index away, and the rows of the table stay as they are:

```sql
DROP INDEX searches_arrival_idx;
```

```text
DROP INDEX
```
:::

:::step{type=task task=index_trip_search title="Your turn: fast trip search"}
The badge "how busy is this route" asks three things at once: the city people leave from, the city they go to, and the
date. Measure it first:

```sql
EXPLAIN ANALYZE SELECT * FROM searches
WHERE from_city_id = 1 AND to_city_id = 2 AND travel_date = '2026-11-20';
```

You see a sequential scan once more: two million rows read, 793 kept.

In `12-indexes/trip_search_index.sql`, create **one** index that makes this query fast. The index of the last step is your
model: it had two columns, because the question had two conditions. What does this question need? (All three conditions use
`=`, so for this query the order does not matter. Safar also asks "everything that leaves from Pune", which is a good
reason to put one of the three first.) A good name is `searches_trip_idx`.

```bash run
cd /workspace/12-indexes && psql -f trip_search_index.sql
```

Then ask the same question again, twice, and find your index in the plan:

```sql
EXPLAIN ANALYZE SELECT * FROM searches
WHERE from_city_id = 1 AND to_city_id = 2 AND travel_date = '2026-11-20';
```

```text
                                                            QUERY PLAN
----------------------------------------------------------------------------------------------------------------------------------
 Bitmap Heap Scan on searches  (cost=14.30..2534.63 rows=774 width=32) (actual time=0.135..0.676 rows=793.00 loops=1)
   Recheck Cond: ((from_city_id = 1) AND (to_city_id = 2) AND (travel_date = '2026-11-20'::date))
   Heap Blocks: exact=793
   Buffers: shared hit=796
   ->  Bitmap Index Scan on searches_trip_idx  (cost=0.00..14.10 rows=774 width=0) (actual time=0.060..0.060 rows=793.00 loops=1)
         Index Cond: ((from_city_id = 1) AND (to_city_id = 2) AND (travel_date = '2026-11-20'::date))
         Index Searches: 1
         Buffers: shared hit=3
 Planning Time: 0.074 ms
 Execution Time: 0.706 ms
(10 rows)
```

The usual slips:

- **Three indexes, one for each column.** They help, but less. Postgres combined them for us (a `BitmapAnd` in the plan):
  about 250,000 places for each of the cities, 44,444 for the date, and then the 793 that are in all three lists. That took
  13 to 20 ms. Check says `One index per column is not the same: the search needs all three together, in one index`.
- **Two of the three columns.** Then Postgres has to fetch rows and throw them away again. With the index of the last step,
  it read 5,556 rows and threw away 4,763. Check says `No index starts with from_city_id, to_city_id and travel_date yet`.

`DROP INDEX name;` removes an index that you do not want to keep.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An index exists on `(from_city_id, to_city_id, travel_date)`. Which question does it serve best?
:::
- [x] `WHERE from_city_id = 1 AND to_city_id = 2`
- [ ] `WHERE to_city_id = 2 AND travel_date = '2026-11-20'`
- [ ] `WHERE travel_date = '2026-11-20'`
:::explain
The index is sorted by the city of departure first. A question that names it finds everything in one place, with one
index search. The other two leave it out, so their rows are spread over the whole index. When we tried, Postgres 19 needed
10 and 71 index searches for them. Versions before 18 cannot jump like that, and read far more.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why not simply create an index on every column of every table?
:::
- [ ] Postgres uses only one index of a table, the one that was made first
- [x] Each index takes disk space, and every new row has to be entered in it as well
- [ ] Every query would have to read all the indexes of the table first
:::explain
Reading gets faster only where an index fits the question, and writing gets slower with every index. So index what your
important queries filter, join and sort on, and look with `EXPLAIN ANALYZE` whether the index is used. (A query reads only
the indexes that help it. The planner picks them.)
:::
:::

:::step{type=deep-dive title="Go deeper: reading plans, and indexes in production"}
**Index Scan, Bitmap Scan, Index Only Scan.** An Index Scan walks the index and fetches each row as it goes. A
Bitmap Scan first collects every matching place from the index, then reads the table's pages in order, good for
hundreds or thousands of rows. An Index Only Scan answers from the index alone, almost without touching the table, when
the index holds every column the query needs (`INCLUDE (...)` can add columns for that). Put `EXPLAIN ANALYZE` in front of
the `COUNT(*)` from the start of this chapter, and you will probably see one: with your index on `passenger_id`, it needs
nothing from the table.

**EXPLAIN ANALYZE really runs the statement.** In front of a `SELECT` that is harmless. In front of an `UPDATE` or a
`DELETE`, the rows are really changed. Write `BEGIN;` before it and `ROLLBACK;` after it, or use `EXPLAIN` alone, which
shows the plan without running anything.

**When the planner ignores your index.** If a query matches a large share of the table, reading it all is cheaper
than jumping around, so the planner keeps the sequential scan, correctly. It decides using statistics about each
column, which `ANALYZE` refreshes (Postgres also does it automatically, in the background).

**Building indexes on a live table.** A plain `CREATE INDEX` blocks writes to the table while it builds. On a busy
production table, teams use `CREATE INDEX CONCURRENTLY`, which takes longer but lets the app keep writing.

**Other kinds of index.** Besides B-trees, Postgres has GIN (for searching inside arrays, JSON and full text), GiST
(for ranges and geography), BRIN (tiny indexes for huge tables in time order) and hash indexes.

**Finding what to index.** The extension `pg_stat_statements`, once it is switched on, adds up for every kind of query how
often it ran and how much time it took. Sort by the total time, and the top few are where an index pays off most. The
course "Postgres on call" goes on from here: reading bigger plans, choosing between the kinds of index, and finding the
queries that cost most.
:::

:::step{type=recap}
You can now:

- measure a query with `\timing` and `EXPLAIN ANALYZE`, and read Seq Scan, Index Scan, Buffers and Rows Removed by Filter;
- create an index with `CREATE INDEX`, and see the planner choose it by itself;
- design an index with several columns for a query, and explain why their order matters;
- weigh an index's cost (slower writes, disk) against what it saves (processor time, servers, waiting customers).

Next, chapter 13: designing tables so that every fact lives in one place.

:::photo{src="/lesson-images/sql/sql-12-notes.webp" alt="Handwritten notes about indexes: EXPLAIN ANALYZE: measure!; Seq Scan reads every row; CREATE INDEX ON t (col); 84 ms became 0.7 ms; many columns: order matters" ai="true"}
One page of notes for this chapter. (The times on it are from an earlier run; yours are different.)
:::
:::
