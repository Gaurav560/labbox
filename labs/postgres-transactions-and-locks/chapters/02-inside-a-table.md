:::step{type=story title="Why is meters 26 MB?"}
Your second night. Nothing is on fire, so Nandini gives you homework from yesterday's size report: "`meters` has
fifty thousand rows of a serial number, a tariff and a date. Yesterday it was 6 MB. Tonight `\dt+` says 23 MB. Find
out where the space went, and whether we can have it back."

To answer, you need to know how Postgres actually stores a table: in **pages**, as **row versions** with hidden
columns, and, for big values, in a second table you never created. That is tonight's lesson.

:::mission
Measure how many pages Gridpay's two biggest tables fill and how many rows fit on a page; then find what made
`meters` grow, remove it, and give the space back to the disk.
:::
:::

:::step{type=concept title="A table is a file of 8 kB pages"}
On the database server, every table is a file (or several of 1 GB each, for big tables). Postgres reads and writes
that file in fixed blocks of **8192 bytes**, called **pages** (or blocks). A page is the unit of everything: Postgres
never reads less than a page from disk, shared buffers (chapter 1) hold whole pages, and the size functions you used
yesterday simply count pages.

```text
gridpay=# SHOW block_size;
 block_size
------------
 8192
gridpay=# SELECT pg_relation_filepath('recharges');
 pg_relation_filepath
----------------------
 base/17069/17133
```

`base/17069/17133` is the file inside the server's data folder: 17069 is the database's internal id, 17133 the table's
file number. Next to it sit two small companion files, `17133_fsm` (the **free space map**: which pages have room for
new rows) and `17133_vm` (the **visibility map**, chapter 14).

So `recharges`, 14,303,232 bytes tonight, is exactly 1,746 pages. A table of five rows, like `circles`, still takes
one whole page: 8192 bytes, which is why yesterday's report showed `8192 bytes` for it.
:::

:::step{type=concept title="Inside a page"}
`pageinspect` is an extension that reads raw pages; it is installed in `gridpay` for this chapter. `look.sql` in this
chapter's folder runs the queries below. The page header of `circles`' only page:

```text
gridpay=# SELECT lower, upper, pagesize FROM page_header(get_raw_page('circles', 0));
 lower | upper | pagesize
-------+-------+----------
    44 |  7992 |     8192
```

and the rows on it, as stored:

```text
gridpay=# SELECT lp, lp_off, lp_len, t_xmin, t_xmax, t_ctid, t_hoff FROM heap_page_items(get_raw_page('circles', 0));
 lp | lp_off | lp_len | t_xmin | t_xmax | t_ctid | t_hoff
----+--------+--------+--------+--------+--------+--------
  1 |   8152 |     37 |   1101 |   1103 | (0,1)  |     24
  2 |   8112 |     37 |   1101 |   1103 | (0,2)  |     24
  3 |   8072 |     33 |   1101 |   1103 | (0,3)  |     24
  4 |   8032 |     35 |   1101 |   1103 | (0,4)  |     24
  5 |   7992 |     33 |   1101 |   1103 | (0,5)  |     24
```

:::diagram{name="pg-page"}
A page: a 24-byte header, line pointers growing from the front, rows written from the back, free space in between; a ctid names a page and a line pointer.
:::

Now every number can be explained:

- The page starts with a **24-byte header**. After it come the **line pointers** (`lp`), 4 bytes each: five of them
  end at byte 24 + 5 × 4 = **44**, the `lower` mark.
- Rows are written from the **end** of the page backwards. "Pune Urban" (`lp_len` 37) starts at byte **8152**: 37
  bytes rounded up to 40, because rows start on 8-byte boundaries. The last row starts at **7992**, the `upper` mark.
- Between 44 and 7992 is free space: 7,948 bytes, room for many more circles.
- Each row starts with a **row header** (`t_hoff` 24 bytes): Pune Urban is 24 bytes of header, 2 bytes of `id`
  (a `smallint`) and 11 bytes of name (10 letters and a 1-byte length). On a narrow table, the header is most of the
  row.

How many rows fit on a page is therefore not "8192 divided by the data": headers, pointers and alignment take their
share. You will measure it for Gridpay's tables in the next task.
:::

:::step{type=concept title="Hidden columns: ctid, xmin, xmax"}
Every row carries columns you never created. Ask for them by name:

```text
gridpay=# SELECT ctid, id, name FROM circles;
 ctid  | id |    name
-------+----+------------
 (0,1) |  1 | Pune Urban
 (0,2) |  2 | Pune Rural
 (0,3) |  3 | Satara
 ...
```

- **`ctid`** is the row's physical address: `(page, line pointer)`. Indexes store ctids, which is how an index lookup
  finds its row in one jump.
- **`xmin`** is the id of the transaction that wrote this row version.
- **`xmax`** is the id of the transaction that deleted or replaced it (0 if none).

Why "row version"? Because Postgres **never changes a row in place**. An `UPDATE` writes a new copy and marks the old
one as replaced. Captured inside a transaction, on wallet 4242:

```text
gridpay=# BEGIN;
gridpay=*# SELECT ctid, xmin, xmax, balance_paise FROM wallets WHERE meter_id = 4242;
  ctid  | xmin | xmax | balance_paise
--------+------+------+---------------
 (27,3) | 1243 |    0 |        133590
gridpay=*# UPDATE wallets SET balance_paise = balance_paise + 50000 WHERE meter_id = 4242;
UPDATE 1
gridpay=*# SELECT txid_current() AS my_transaction;
 my_transaction
----------------
           1297
gridpay=*# SELECT ctid, xmin, xmax, balance_paise FROM wallets WHERE meter_id = 4242;
   ctid   | xmin | xmax | balance_paise
----------+------+------+---------------
 (318,75) | 1297 |    0 |        183590
gridpay=*# SELECT lp, t_xmin, t_xmax, t_ctid FROM heap_page_items(get_raw_page('wallets', 27)) WHERE lp = 3;
 lp | t_xmin | t_xmax |  t_ctid
----+--------+--------+----------
  3 |   1243 |   1297 | (318,75)
gridpay=*# ROLLBACK;
```

The new version lives on another page, `(318,75)`, written by transaction 1297. The old one is still on page 27,
now with `xmax` 1297 and a pointer to its successor. Other sessions keep seeing the old version until 1297 commits;
if it rolls back, as here, the old version simply stays the current one. This design, **multiversion concurrency
control (MVCC)**, is chapter 11; cleaning up old versions is chapter 14. (Your transaction ids will differ.)

It also answers part of Nandini's question: every updated row leaves an old version behind, and the space it took
is reused only after cleanup.
:::

:::step{type=predict title="Guess first"}
:::question
`pg_class` has columns `relpages` and `reltuples`: the number of pages and rows of each table. 5,000 recharges arrived
at 18:00 tonight. Will `relpages` and `reltuples` include them?
:::
- [ ] Yes, Postgres updates them with every insert
- [x] Not yet: they are estimates, refreshed by VACUUM and ANALYZE, which have not run since
- [ ] Only `reltuples`
:::explain
Captured: `relpages` 1704 and `reltuples` 200000, while the table really has 1746 pages and 205,000 rows. The planner
(chapter 6) works from these estimates; to know the truth, measure.
:::
:::

:::step{type=task task=page_count title="Your turn: pages and rows, measured" file="02-inside-a-table/pages.sql" line="4-7"}
Write `pages.sql`: one row for `recharges`, one for `meters`, with `table_name`, `pages`, `rows`, `rows_per_page`.

Step by step:

1. For recharges:
   `SELECT 'recharges' AS table_name, pg_relation_size('recharges') / 8192 AS pages, count(*) AS rows,`
   `round(count(*)::numeric / (pg_relation_size('recharges') / 8192), 1) AS rows_per_page FROM recharges`
2. `UNION ALL` and the same for `meters` (column names come from the first part).
3. The `::numeric` matters: dividing two whole numbers gives a whole number in SQL, and `round(..., 1)` needs a
   decimal.
4. Run it:

```text
$ psql -f pages.sql
 table_name | pages |  rows  | rows_per_page
------------+-------+--------+---------------
 recharges  |  1746 | 205000 |         117.4
 meters     |   469 |  50000 |         106.6
```

About 117 recharges fit on a page: each row is a 24-byte header plus about 40 bytes of data, plus its 4-byte line
pointer. Remember the number: chapter 5's slow query reads all 1,746 pages to find 20 rows.

The usual slip: **reading `relpages` and `reltuples` from `pg_class`.** They are tonight's estimates: 1704 pages and
200,000 rows. Check tells you when it sees them.

Press **Check**.
:::

:::step{type=concept title="TOAST: where big values go"}
A row must fit on one 8 kB page. So what happens to a value of several kilobytes? Postgres uses **TOAST**, "The
Oversized-Attribute Storage Technique". When a row would be bigger than about 2 kB, Postgres first **compresses** its
largest values, and if the row is still too big, **moves** them into a separate table, the table's **TOAST table**,
cut into chunks of about 2 kB. The row keeps an 18-byte pointer. You never query a TOAST table yourself: Postgres
fetches the chunks when you read the column.

That is what happened to `meters`. Last week the meter feed started storing each faulty meter's last firmware report in
a new column, `diagnostics`:

```text
gridpay=# SELECT count(*) FILTER (WHERE diagnostics IS NOT NULL) AS with_report,
gridpay-#        max(octet_length(diagnostics)) AS report_bytes, max(pg_column_size(diagnostics)) AS stored_bytes
gridpay-# FROM meters;
 with_report | report_bytes | stored_bytes
-------------+--------------+--------------
        5000 |         3631 |         3416
```

Each report is 3,631 bytes of text; compressed it takes 3,416 (it is mostly random-looking hex, which compresses
badly). Still too big for the row, so it went to TOAST:

```text
gridpay=# SELECT c.relname, t.relname AS toast_table, pg_size_pretty(pg_relation_size(c.oid)) AS main,
gridpay-#        pg_size_pretty(pg_relation_size(c.reltoastrelid)) AS toast,
gridpay-#        pg_size_pretty(pg_table_size(c.oid)) AS table_size, pg_size_pretty(pg_total_relation_size(c.oid)) AS total
gridpay-# FROM pg_class c JOIN pg_class t ON t.oid = c.reltoastrelid WHERE c.relname = 'meters';
 relname |  toast_table   |  main   | toast | table_size | total
---------+----------------+---------+-------+------------+-------
 meters  | pg_toast_17098 | 3752 kB | 20 MB | 23 MB      | 26 MB
```

The `main` file barely moved; the 20 MB are in `pg_toast_17098`. `\dt+` showed 23 MB because it counts the table with
its TOAST, without indexes. `pg_relation_size` alone hides TOAST: one more reason to look at the total.

`SHOW default_toast_compression` says `lz4` on this server: Postgres 19 compresses with lz4, a fast compressor;
older versions used `pglz`.
:::

:::step{type=predict title="Guess first"}
:::question
The reports are no longer needed. You run `ALTER TABLE meters DROP COLUMN diagnostics;` and then a plain
`VACUUM meters;`. How big is `meters` now?
:::
- [ ] About 6 MB: the column and its data are gone
- [x] Still 26 MB: dropping a column only marks it as dropped, and plain VACUUM does not rewrite rows
- [ ] 0 bytes
:::explain
Captured: `3752 kB | 20 MB | 26 MB`, exactly as before. `DROP COLUMN` is instant precisely because it changes
nothing in the rows: `pg_attribute` now lists the column as `........pg.dropped.6........`, and every row still
holds its old value. Only rewriting the rows frees the space.
:::
:::

:::step{type=task task=toast_size title="Your turn: give the space back" file="02-inside-a-table/reclaim.sql" line="4-5"}
Remove the reports and give their space back to the disk.

Step by step:

1. In `reclaim.sql`: `ALTER TABLE meters DROP COLUMN diagnostics;`
2. Then `VACUUM FULL meters;`. It writes a brand-new copy of the table with only the live rows and live columns,
   rebuilds its indexes, and deletes the old files.
3. Then the three sizes again (the query from the step before, or the one in `look.sql`'s style).
4. Run it with `psql -f reclaim.sql`. Captured (with `\timing on`, `VACUUM FULL` took 122 ms):

```text
  main   |  toast  |  total
---------+---------+---------
 3336 kB | 0 bytes | 6008 kB
```

Back to 6 MB. The main file shrank too, from 3752 kB to 3336 kB: the copy left behind the old row versions from last
week's updates. Run `pages.sql` again: `meters` now fills 417 pages, 119.9 rows each.

`VACUUM FULL` has a price, and on call you must know it before you type it: it takes the strongest lock there is
(`ACCESS EXCLUSIVE`), so nobody can even read `meters` until it finishes, and it needs room on disk for the new copy
while the old one still exists. 122 ms on 50,000 rows is fine at night; on a 200 GB table it could be an hour of
outage. Chapter 14 shows the gentler tools.

The usual slip: **stopping after `DROP COLUMN`, or using plain `VACUUM`.** The column is gone and the 20 MB are not;
Check says so.

Press **Check**.
:::

:::step{type=history title="Before TOAST, rows had a ceiling"}
In the first versions of PostgreSQL, a row simply had to fit in one page: about 8 kB, all values included. Storing a
long text or a document meant splitting it yourself, or using "large objects", a separate and awkward interface.

TOAST arrived in **PostgreSQL 7.1**, released in April 2001, written mainly by Jan Wieck. It made big values
invisible to users: a `text` column can hold up to 1 GB, and nobody needs to know where the bytes live. The
no-overwrite design of the original POSTGRES (chapter 1) survives in every `UPDATE` you run: a new version, never a
change in place.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the ctid `(318,75)` mean?
:::
- [ ] Transaction 318 wrote 75 rows
- [x] Page 318 of the table, line pointer 75 on that page
- [ ] Row 318 of 75 pages
:::explain
A ctid is a physical address. It changes when a row gets a new version, which is why your application should use the
primary key, never the ctid, to find a row again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must you think twice before running `VACUUM FULL` on a busy table?
:::
- [ ] It deletes rows
- [x] It locks the table against every read and write until it finishes, and needs disk space for a full copy
- [ ] It turns autovacuum off
:::explain
It rewrites the whole table under an `ACCESS EXCLUSIVE` lock. For big, busy tables, teams use plain VACUUM and
maintenance windows, or tools that rebuild a table online.
:::
:::

:::step{type=deep-dive title="Go deeper: alignment, fillfactor and storage modes"}
**Column order and alignment.** An `integer` starts on a 4-byte boundary and a `bigint` or `timestamptz` on an 8-byte
one, with padding before them when needed. Putting the 8-byte columns first and the small ones last can save a few
bytes per row; `pg_column_size(t.*)` measures a row.

**fillfactor.** `ALTER TABLE wallets SET (fillfactor = 80)` leaves 20% of each page free when rows are inserted, so
that an UPDATE can put the new version on the same page. Such a **HOT** update (heap-only tuple) need not touch the
indexes. Tables that are updated all day, like wallets, gain from it.

**Storage modes.** Each column has a storage mode (`attstorage` in `pg_attribute`): `p` plain (never TOAST, for
fixed-size types), `x` extended (compress, then move out), `m` main (compress, move out only as a last resort), `e`
external (move out without compressing, which makes reading part of a long text faster).
`ALTER TABLE ... ALTER COLUMN ... SET STORAGE` changes it, and `SET COMPRESSION lz4` or `pglz` the compressor.

**xmax without a delete.** On `circles`, every row showed `xmax` 1103 though none was deleted. `xmax` also records
row **locks**: while the consumers were inserted, each foreign key check locked its circle row (`FOR KEY SHARE`) so
that nobody could delete it meanwhile. Flags in the row header say whether `xmax` is a lock or a delete.
:::

:::step{type=recap}
You can now:

- explain that a table is a file of 8 kB pages, and find its file with `pg_relation_filepath`;
- read a page with pageinspect: the header, line pointers, rows written from the back, alignment;
- use the hidden columns `ctid`, `xmin` and `xmax`, and explain why an UPDATE writes a new row version;
- tell measured sizes and counts from `pg_class`'s estimates;
- explain TOAST, find a table's TOAST size, and know that DROP COLUMN frees nothing until a rewrite such as
  VACUUM FULL, with its lock and its disk cost.

Next, chapter 3: the write-ahead log, and why a committed recharge survives a power cut.
:::
