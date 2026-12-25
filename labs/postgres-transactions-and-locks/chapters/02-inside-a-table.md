:::step{type=story title="Why is meters 23 MB?"}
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

```bash run
psql -c "SHOW block_size" -c "SELECT pg_relation_filepath('recharges')"
```

```text
 block_size 
------------
 8192
(1 row)

 pg_relation_filepath 
----------------------
 base/16385/16449
(1 row)
```

`base/16385/16449` is the file inside the server's data folder: 16385 is the database's internal id, 16449 the table's
file number (yours will differ). Next to it sit two small companion files, `16449_fsm` (the **free space map**: which
pages have room for new rows) and `16449_vm` (the **visibility map**, chapter 14).

So `recharges`, 14,303,232 bytes tonight, is exactly 1,746 pages. A table of five rows, like `circles`, still takes
one whole page: 8192 bytes, which is why yesterday's report showed `8192 bytes` for it. The rest of its 80 kB: 32 kB for
its two indexes, 24 kB for the free space map, 8 kB for the visibility map, and 8 kB for the index of its TOAST table,
which is empty (TOAST is explained later in this chapter).
:::

:::step{type=concept title="Inside a page"}
`pageinspect` is an extension that reads raw pages; it is installed in `gridpay` for this chapter. `look.sql`, in this
chapter's folder, uses it on the smallest table, `circles`, whose five rows fill one page:

```bash run
cd /workspace/02-inside-a-table
psql -f look.sql
```

```text
 ctid  | id |    name    
-------+----+------------
 (0,1) |  1 | Pune Urban
 (0,2) |  2 | Pune Rural
 (0,3) |  3 | Satara
 (0,4) |  4 | Kolhapur
 (0,5) |  5 | Sangli
(5 rows)

 lower | upper | pagesize 
-------+-------+----------
    44 |  7992 |     8192
(1 row)

 lp | lp_off | lp_len | t_xmin | t_xmax | t_ctid | t_hoff 
----+--------+--------+--------+--------+--------+--------
  1 |   8152 |     37 |    667 |    669 | (0,1)  |     24
  2 |   8112 |     37 |    667 |    669 | (0,2)  |     24
  3 |   8072 |     33 |    667 |    669 | (0,3)  |     24
  4 |   8032 |     35 |    667 |    669 | (0,4)  |     24
  5 |   7992 |     33 |    667 |    669 | (0,5)  |     24
(5 rows)

  ctid  | xmin | xmax | meter_id | balance_paise 
--------+------+------+----------+---------------
 (27,3) |  673 |    0 |     4242 |        133590
(1 row)
```

Four results. The second is the page's header and the third is the rows on it, exactly as they are stored; the first
and the last are for the next step.

:::diagram{name="pg-page"}
A page: a 24-byte header, line pointers growing from the front, rows written from the back, free space in between; a ctid names a page and a line pointer.
:::

Now every number of the two middle results can be explained:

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
Every row carries columns you never created. `SELECT *` leaves them out; you get them by asking for them by name, as
`look.sql` does in its first and last query:

- **`ctid`** is the row's physical address: `(page, line pointer)`. Indexes store ctids, which is how an index lookup
  finds its row in one jump.
- **`xmin`** is the id of the transaction that wrote this row version.
- **`xmax`** is the id of the transaction that deleted or replaced it (0 if none).

Why "row version"? Because Postgres **never changes a row in place**. An `UPDATE` writes a new copy and marks the old
one as replaced. See it happen on wallet 4242, inside a transaction that you roll back at the end, so nothing stays
changed (`<<'SQL'` gives psql all the lines up to the closing `SQL`):

```bash run
psql <<'SQL'
BEGIN;
SELECT ctid, xmin, xmax, balance_paise FROM wallets WHERE meter_id = 4242;
UPDATE wallets SET balance_paise = balance_paise + 50000 WHERE meter_id = 4242;
SELECT pg_current_xact_id() AS my_transaction;
SELECT ctid, xmin, xmax, balance_paise FROM wallets WHERE meter_id = 4242;
SELECT lp, t_xmin, t_xmax, t_ctid FROM heap_page_items(get_raw_page('wallets', 27)) WHERE lp = 3;
ROLLBACK;
SQL
```

```text
BEGIN
  ctid  | xmin | xmax | balance_paise 
--------+------+------+---------------
 (27,3) |  673 |    0 |        133590
(1 row)

UPDATE 1
 my_transaction 
----------------
            749
(1 row)

   ctid   | xmin | xmax | balance_paise 
----------+------+------+---------------
 (318,75) |  749 |    0 |        183590
(1 row)

 lp | t_xmin | t_xmax |  t_ctid  
----+--------+--------+----------
  3 |    673 |    749 | (318,75)
(1 row)

ROLLBACK
```

The new version lives on another page, `(318,75)`, written by transaction 749. The old one is still on page 27,
now with `xmax` 749 and a pointer to its successor. Other sessions keep seeing the old version until 749 commits;
if it rolls back, as here, the old version simply stays the current one. This design, **multiversion concurrency
control (MVCC)**, is chapter 11; cleaning up old versions is chapter 14.

Your transaction ids will differ. Run the block again and two more things change. The new version gets the next line
pointer, `(318,76)`: the one you rolled back still takes up its place on the page. And the first result already shows an
`xmax`, although the row is alive: Postgres looks up that this transaction was rolled back, and ignores the mark.

It also answers part of Nandini's question: every updated row leaves an old version behind, and the space it took
is reused only after cleanup.
:::

:::step{type=predict title="Guess first"}
:::question
`pg_class` has columns `relpages` and `reltuples`: the number of pages and rows of each table. 5,000 recharges arrived
at 18:00 tonight. Will `relpages` and `reltuples` include them?
:::
- [ ] Yes: every INSERT adds its rows to both counters
- [ ] Only `reltuples`: the number of pages needs a look at the file
- [x] Not until the next VACUUM or ANALYZE of the table
:::explain
Both are estimates. Captured: `relpages` 1704 and `reltuples` 200000, while the table really has 1746 pages and 205,000
rows. The planner (chapter 6) works from these estimates; to know the truth, measure.
:::
:::

:::step{type=try title="Measure one table"}
The truth is in the file: its size in bytes, divided by 8192, is the number of pages. And `count(*)` counts the rows that
are there now. For `wallets`:

```bash run
psql -c "SELECT pg_relation_size('wallets') AS bytes, pg_relation_size('wallets') / 8192 AS pages, count(*) AS rows FROM wallets"
```

```text
  bytes  | pages | rows  
---------+-------+-------
 2613248 |   319 | 50000
(1 row)
```

Two small tools for the task ahead. First, **division**. Dividing one whole number by another gives a whole number in
SQL, and the rest is thrown away. Turn one of them into a `numeric` (a decimal number) first, and `round(..., 1)` keeps
one decimal:

```bash run
psql -c "SELECT 50000 / 319 AS whole, round(50000::numeric / 319, 1) AS one_decimal"
```

```text
 whole | one_decimal 
-------+-------------
   156 |       156.7
(1 row)
```

Second, **`UNION ALL`** puts the rows of two SELECTs below each other in one result. Both need the same number of columns, and
the names come from the first one:

```bash run
psql -c "SELECT 'wallets' AS table_name, pg_relation_size('wallets') / 8192 AS pages
         UNION ALL
         SELECT 'circles', pg_relation_size('circles') / 8192"
```

```text
 table_name | pages 
------------+-------
 wallets    |   319
 circles    |     1
(2 rows)
```
:::

:::step{type=task task=page_count title="Your turn: pages and rows, measured" file="02-inside-a-table/pages.sql" line="4-7"}
Write `pages.sql`, for Nandini's two biggest tables: one row for `recharges` and one for `meters`, in one result, with
four columns:

| Column | Holds |
|---|---|
| `table_name` | `recharges` or `meters` |
| `pages` | how many pages the table's own file has, measured now |
| `rows` | how many rows it has, counted now |
| `rows_per_page` | rows divided by pages, with one decimal |

Run it with `psql -f pages.sql` in `/workspace/02-inside-a-table`. It should print:

```text
 table_name | pages |  rows  | rows_per_page 
------------+-------+--------+---------------
 recharges  |  1746 | 205000 |         117.4
 meters     |   469 |  50000 |         106.6
(2 rows)
```

About 117 recharges fit on a page: each row is a 24-byte header plus about 40 bytes of data, plus its 4-byte line
pointer. Remember the number of pages: chapter 5's slow query reads a whole table like this one to find 16 rows.

The usual slips: **reading `relpages` and `reltuples` from `pg_class`**, which are estimates (1704 pages and 200,000
rows tonight), and `117.0` instead of `117.4`: the division threw the rest away before `round` saw it. Check tells you
which of them it sees. It also runs your file while 2,000 rows of `recharges` are gone for a moment, so the rows have to be counted.

Press **Check**.
:::

:::step{type=concept title="TOAST: where big values go"}
A row must fit on one 8 kB page. So what happens to a value of several kilobytes? Postgres uses **TOAST**, "The
Oversized-Attribute Storage Technique". When a row would be bigger than about 2 kB, Postgres first **compresses** its
largest values, and if the row is still too big, **moves** them into a separate table, the table's **TOAST table**,
cut into chunks of about 2 kB. The row keeps an 18-byte pointer. You never query a TOAST table yourself: Postgres
fetches the chunks when you read the column.

That is what happened to `meters`. Last week the meter feed started storing each faulty meter's last firmware report in
a new column, `diagnostics` (it is there until you remove it, in this chapter's last task):

```bash run
psql -c "SELECT count(*) FILTER (WHERE diagnostics IS NOT NULL) AS with_report,
                max(octet_length(diagnostics)) AS report_bytes, max(pg_column_size(diagnostics)) AS stored_bytes
         FROM meters"
```

```text
 with_report | report_bytes | stored_bytes 
-------------+--------------+--------------
        5000 |         3631 |         3416
(1 row)
```

`octet_length` is the length of the text in bytes, `pg_column_size` what Postgres really stores. Each report is 3,631
bytes of text; compressed it takes 3,416 (it is mostly random-looking hex, which compresses badly). Still too big for the
row, so it went to TOAST. `reltoastrelid` in `pg_class` is the id of a table's TOAST table:

```bash run
psql -c "SELECT c.relname, t.relname AS toast_table, pg_size_pretty(pg_relation_size(c.oid)) AS main,
                pg_size_pretty(pg_relation_size(c.reltoastrelid)) AS toast,
                pg_size_pretty(pg_table_size(c.oid)) AS table_size, pg_size_pretty(pg_total_relation_size(c.oid)) AS total
         FROM pg_class c JOIN pg_class t ON t.oid = c.reltoastrelid WHERE c.relname = 'meters'"
```

```text
 relname |  toast_table   |  main   | toast | table_size | total 
---------+----------------+---------+-------+------------+-------
 meters  | pg_toast_16414 | 3752 kB | 20 MB | 23 MB      | 26 MB
(1 row)
```

The `main` file barely moved; the 20 MB are in `pg_toast_16414`. `\dt+` showed 23 MB because it counts the table with
its TOAST, without indexes. `pg_relation_size` alone hides TOAST: one more reason to look at the total.

`SHOW default_toast_compression` says `lz4` on this server: Postgres 19 compresses with lz4, a fast compressor;
older versions used `pglz`.
:::

:::step{type=predict title="Guess first"}
:::question
The reports are no longer needed. You run `ALTER TABLE meters DROP COLUMN diagnostics;` and then a plain
`VACUUM meters;`. How big is `meters` now?
:::
- [ ] About 6 MB: the column is gone, and its data with it
- [x] Still 26 MB: the column is only marked as dropped, and the rows stay as they were
- [ ] About 23 MB: the indexes lose the column, the table's own files keep it
:::explain
Captured: `3752 kB | 20 MB | 26 MB`, exactly as before. `DROP COLUMN` is instant precisely because it changes
nothing in the rows: `pg_attribute` now lists the column as `........pg.dropped.6........`, and every row still
holds its old value. Only rewriting the rows frees the space.
:::
:::

:::step{type=try title="REPACK, on a practice table"}
What rewrites the rows is **`REPACK`**, a command that is new in Postgres 19. It writes a brand-new copy of the table with
only the live rows and the columns that still exist, rebuilds its indexes, and deletes the old files. Try it on a table of
your own: 20,000 rows with a long filler text, which you then drop.

```bash run
psql <<'SQL'
CREATE TABLE practice AS SELECT id, repeat(md5(id::text), 20) AS filler FROM generate_series(1, 20000) AS id;
SELECT pg_size_pretty(pg_total_relation_size('practice')) AS created;
ALTER TABLE practice DROP COLUMN filler;
VACUUM practice;
SELECT pg_size_pretty(pg_total_relation_size('practice')) AS after_drop_and_vacuum;
REPACK practice;
SELECT pg_size_pretty(pg_total_relation_size('practice')) AS after_repack;
DROP TABLE practice;
SQL
```

```text
SELECT 20000
 created 
---------
 14 MB
(1 row)

ALTER TABLE
VACUUM
 after_drop_and_vacuum 
-----------------------
 14 MB
(1 row)

REPACK
 after_repack 
--------------
 712 kB
(1 row)

DROP TABLE
```

Until Postgres 18 this command was called **`VACUUM FULL`**, a name that made people think of a stronger VACUUM, although it
does something else entirely. The old name still works in 19, the manual calls it deprecated, and you will meet it in
every older runbook.
:::

:::step{type=task task=toast_size title="Your turn: give the space back" file="02-inside-a-table/reclaim.sql" line="4-5"}
The meter vendor keeps the firmware reports now, so Gridpay does not need them. In `reclaim.sql`, remove the column
`diagnostics` from `meters`, give its space back to the disk, and print the three sizes at the end (the main file, its
TOAST table, the total) to prove it. All 50,000 meters stay.

Run it with `psql -f reclaim.sql` in `/workspace/02-inside-a-table`. The sizes to reach:

```text
  main   |  toast  |  total  
---------+---------+---------
 3336 kB | 0 bytes | 6008 kB
(1 row)
```

Back to 6 MB. The main file shrank too, from 3752 kB to 3336 kB: the copy left behind the old row versions from last
week's updates. Run `pages.sql` again: `meters` now fills 417 pages, 119.9 rows each.

`REPACK` has a price, and on call you must know it before you type it. It takes the strongest lock there is
(`ACCESS EXCLUSIVE`), so nobody can even read `meters` until it finishes, and it needs room on disk for the new copy
while the old one still exists. With `\timing on` it took 420 ms here, which is fine at night; on a 200 GB table it could
be an hour of outage. For that case Postgres 19 has **`REPACK (CONCURRENTLY)`**: the table stays in use while the copy
is made, and the strong lock is needed only for the moment when the two are swapped. It is slower, needs a primary key, and
cannot run inside a transaction. Chapter 14 uses it.

The usual slip: **stopping after the column is dropped, or adding a plain `VACUUM`.** The column is gone and the 20 MB are
not; Check says so.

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
- [ ] Transaction 318 wrote 75 rows of this table
- [ ] The row is number 318, on page 75 of the table
- [x] Page 318 of the table, line pointer 75 on that page
:::explain
A ctid is a physical address. It changes when a row gets a new version, which is why your application should use the
primary key, never the ctid, to find a row again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must you think twice before running a plain `REPACK` (or its older name, `VACUUM FULL`) on a busy table?
:::
- [x] Nobody can read or write the table until it finishes, and the copy needs disk space
- [ ] It removes the old row versions, so a transaction that is open can no longer roll back
- [ ] Autovacuum stays switched off for this table until the next restart of the server
:::explain
It rewrites the whole table under an `ACCESS EXCLUSIVE` lock. For big, busy tables, teams use plain VACUUM as a routine, and
`REPACK (CONCURRENTLY)` when the space must really go back to the disk.
:::
:::

:::step{type=deep-dive title="Go deeper: alignment, fillfactor and storage modes"}
**Column order and alignment.** An `integer` starts on a 4-byte boundary and a `bigint` or `timestamptz` on an 8-byte
one, with padding before them when needed. Putting the 8-byte columns first and the small ones last can save a few
bytes per row; `pg_column_size(t.*)` measures a row.

**fillfactor.** `ALTER TABLE wallets SET (fillfactor = 80)` leaves 20% of each page free when rows are inserted, so
that an UPDATE can put the new version on the same page. If no indexed column changed either, such a **HOT** update
(heap-only tuple) need not touch the indexes. Tables that are updated all day, like wallets, gain from it.

**Storage modes.** Each column has a storage mode (`attstorage` in `pg_attribute`): `p` plain (never TOAST, for
fixed-size types), `x` extended (compress, then move out), `m` main (compress, move out only as a last resort), `e`
external (move out without compressing, which makes reading part of a long text faster).
`ALTER TABLE ... ALTER COLUMN ... SET STORAGE` changes it, and `SET COMPRESSION lz4` or `pglz` the compressor.

**xmax without a delete.** On `circles`, every row showed the same `xmax` (669 above) though none was deleted. `xmax` also records
row **locks**: while the consumers were inserted, each foreign key check locked its circle row (`FOR KEY SHARE`) so
that nobody could delete it meanwhile. Flags in the row header say whether `xmax` is a lock or a delete.
:::

:::step{type=recap}
You can now:

- explain that a table is a file of 8 kB pages, and find its file with `pg_relation_filepath`;
- read a page with pageinspect: the header, line pointers, rows written from the back, alignment;
- use the hidden columns `ctid`, `xmin` and `xmax`, and explain why an UPDATE writes a new row version;
- tell measured sizes and counts from `pg_class`'s estimates;
- explain TOAST, find a table's TOAST size, and know that DROP COLUMN frees nothing until a rewrite with REPACK, with its
  lock and its disk cost.

Next, chapter 3: the write-ahead log, and why a committed recharge survives a power cut.
:::
