:::step{type=story title="The recharges that were never there"}
Wednesday, 09:15. A complaint reaches the support desk: Priya Kale of Satara recharged ₹500 at 23:58 last night. Her
UPI app says the payment went through, Gridpay's app showed "Recharge successful", and this morning her meter shows
the old balance. Gridpay has no record of the recharge at all.

At 23:59 the database server had restarted after a power problem in the data centre. Nandini finds the rest in the
change log: last week someone made recharges "faster" with one line, `ALTER DATABASE gridpay SET synchronous_commit =
off`. "That line," she says, "told Postgres it may say *done* before the recharge is safe on disk. Tonight, learn what
*safe on disk* means in Postgres. Then put it back the way it should be."

:::mission
Find out who writes the most WAL on Gridpay, and make recharges durable again, keeping the fast setting only where
losing a little data is truly harmless.
:::
:::

:::step{type=concept title="Write-ahead logging"}
Chapter 2 showed that a change writes a new row version into a page. That happens in memory first: Postgres changes the
copy of the page in **shared buffers** (chapter 1), and the table's file on disk is behind for a while. Writing every
changed 8 kB page to its file at every commit would be slow: a recharge touches a table page, an index page and a wallet
page, scattered across files. So Postgres keeps a **write-ahead log (WAL)**: before any changed page may reach the table
file, a short **record** describing the change is appended to the log, one file after another, in order.

:::diagram{name="pg-wal"}
The change goes to a page in memory and a WAL record; at commit the WAL is flushed to disk before the client is told; pages are written later at a checkpoint; after a crash the WAL is replayed.
:::

The rule that makes it safe: **a transaction is committed when its commit record is on disk**, not when the table
files are updated. Appending to one file and flushing it once (`fsync`, which asks the disk to really store what it
holds in its cache) is fast. The table files catch up later, at a **checkpoint**. If the server crashes in between,
the start-up process reads the WAL from the last checkpoint and **redoes** every change.

The WAL lives in the folder `pg_wal`, in files of 16 MB called **segments**. A position in the WAL is an **LSN**
(log sequence number): the byte offset since the server was created, written as two hex halves.

```bash run
psql -c "SELECT pg_current_wal_lsn(), pg_walfile_name(pg_current_wal_lsn())" -c "SELECT count(*) AS files, pg_size_pretty(sum(size)) AS total FROM pg_ls_waldir()"
```

```text
 pg_current_wal_lsn |     pg_walfile_name      
--------------------+--------------------------
 0/078E23F0         | 000000010000000000000007
(1 row)

 files | total 
-------+-------
     6 | 96 MB
(1 row)
```

Six 16 MB segments here; yours may be more, up to 32 (`max_wal_size` is 512 MB). Old ones are recycled after each
checkpoint: renamed, and filled again.
:::

:::step{type=try title="One recharge, in the WAL" file="03-wal/measure.sql"}
`measure.sql` in this chapter's folder notes the WAL position, inserts one recharge, notes it again, and reads the
records in between with the `pg_walinspect` extension. (Two things in the file are psql's own: `\gset` at the end of a query
keeps its result in a variable instead of printing it, and `:'before'` puts that value into a later query.) Run it **twice**:

```bash run
cd /workspace/03-wal
psql -f measure.sql
psql -f measure.sql
```

The second time:

```text
SET
INSERT 0 1
 wal_bytes 
-----------
       256
(1 row)

 start_lsn  | resource_manager | record_type | record_length |                    description                     
------------+------------------+-------------+---------------+----------------------------------------------------
 0/078E9208 | Heap             | INSERT      |            95 | off: 74, flags: 0x00
 0/078E9268 | Btree            | INSERT_LEAF |            64 | off: 336
 0/078E92A8 | Heap             | LOCK        |            54 | xmax: 2934, off: 42, infobits: [LOCK_ONLY, KEYSHR_
 0/078E92E0 | Transaction      | COMMIT      |            34 | 2026-12-23 20:55:35.382763+00
(4 rows)
```

256 bytes, four records, each one a fact you know from chapter 2:

1. **Heap INSERT**: the new row, at line pointer 74 of its page.
2. **Btree INSERT_LEAF**: the new entry in the primary key's index.
3. **Heap LOCK** with `LOCK_ONLY, KEYSHR_LOCK`: the foreign key check locked meter 4242's row so nobody could delete the
   meter during the insert (the `xmax`-as-a-lock of chapter 2's deep dive).
4. **COMMIT**: the moment the recharge exists.

(If you get 280, nothing is wrong: WAL is written in pages of 8 kB, each begins with a header of 24 bytes, and your records
crossed into a new page.)

And the first time? The same insert wrote **20,336 bytes**:

```text
SET
INSERT 0 1
 wal_bytes 
-----------
     20336
(1 row)

 start_lsn  | resource_manager | record_type  | record_length |                    description                     
------------+------------------+--------------+---------------+----------------------------------------------------
 0/078E23F0 | Sequence         | LOG          |            99 | rel 1663/16385/16448
 0/078E2458 | Heap             | INSERT       |          5042 | off: 73, flags: 0x00
 0/078E3810 | Btree            | INSERT_LEAF  |          6793 | off: 335
 0/078E52B8 | XLOG             | FPI_FOR_HINT |          8233 | 
 0/078E7300 | Heap             | LOCK         |            54 | xmax: 2933, off: 42, infobits: [LOCK_ONLY, KEYSHR_
 0/078E7338 | Transaction      | COMMIT       |            34 | 2026-12-23 20:55:35.296259+00
(6 rows)
```

The `Sequence` record belongs to the counter behind `recharges.id`: it notes every 32nd number, so most inserts have none.
The three big records are the interesting part. A checkpoint had run just before, and **the first time a page changes
after a checkpoint, Postgres writes the whole page into the WAL**, a **full-page image**, not only the change. The next
step says why. (If your second run is a big one too, a new checkpoint came in between; there is one every five minutes.
Run it once more.)

`measure.sql` starts with `SET synchronous_commit = on`, for a reason you are about to see.
:::

:::step{type=concept title="Who writes the WAL?"}
WAL is not free: every byte is written to disk, copied to every replica (chapter 18) and kept in the archive
(chapter 17). The extension **pg_stat_statements** (chapter 8 covers it fully) keeps, for each kind of statement, how
many times it ran and how much WAL it wrote, in the column `wal_bytes`. Tonight it holds three kinds of work, each from
an application's own role: `recharge_api` (2,000 recharges), `meter_feed` (200 batches of 250 readings) and
`billing` (the monthly fixed charge: ₹15 taken from every wallet in one `UPDATE`).

Two more columns explain the numbers you will see:

- `wal_records`: how many records. An UPDATE that cannot keep the new version on the same page (chapter 2) needs a
  record for the new version and another for its new index entry.
- `wal_fpi`: **full-page images**, the big records of your first run. Why write a whole page? A crash in the middle of
  writing a page to its table file could leave it half old and half new (a "torn page"), and a small record cannot be
  applied to such a page. With a full copy in the WAL, redo can always start from a sound page. Right after a
  checkpoint, WAL grows fast.

The view is an ordinary table to query. Here are the statements that ran most often:

```bash run
psql -c "SELECT userid::regrole AS role, calls, rows, left(query, 60) AS query FROM pg_stat_statements ORDER BY calls DESC LIMIT 3"
```

```text
     role     | calls | rows  |                            query                             
--------------+-------+-------+--------------------------------------------------------------
 recharge_api |  2000 |  2000 | INSERT INTO recharges (meter_id, amount_paise, channel, stat
 meter_feed   |   200 | 50000 | INSERT INTO readings SELECT $1 + ($2 * $3 + g) % $4, timesta
 postgres     |     4 |     4 | SELECT pg_current_wal_insert_lsn() AS before
(3 rows)
```

`userid` is the role's internal id, and `::regrole` turns it into the name (chapter 1's `::`, with another `reg` type).
`$1`, `$2`: pg_stat_statements replaces constants with placeholders, so all 2,000 recharges count as one statement. The
last line is you: `measure.sql` asks for the position twice in each run.
:::

:::step{type=task task=wal_bytes title="Your turn: who wrote the most WAL?" file="03-wal/wal.sql" line="4-5"}
The busiest statement is not always the one that writes the most. Write `wal.sql`: the **three** statements that wrote the
most WAL tonight, the biggest writer first, with five columns:

| Column | Holds |
|---|---|
| `role` | who ran it, by name |
| `calls` | how many times |
| `wal` | the WAL it wrote in all, easy to read (`14 MB`) |
| `wal_per_call` | bytes of WAL for one call, a whole number (a cast with `::bigint` rounds to one) |
| `query` | the first 60 characters of the statement |

Run it with `psql -f wal.sql` in `/workspace/03-wal`. It should print:

```text
     role     | calls |   wal   | wal_per_call |                            query                             
--------------+-------+---------+--------------+--------------------------------------------------------------
 billing      |     1 | 14 MB   |     15081895 | UPDATE wallets SET balance_paise = balance_paise - $1, updat
 meter_feed   |   200 | 6348 kB |        32500 | INSERT INTO readings SELECT $1 + ($2 * $3 + g) % $4, timesta
 recharge_api |  2000 | 426 kB  |          218 | INSERT INTO recharges (meter_id, amount_paise, channel, stat
(3 rows)
```

Read it like an on-call engineer:

- **One** fixed-charge UPDATE wrote **14 MB**, more than everything else together, for a `wallets` table of 2.5 MB.
  It wrote about 151,000 records and 461 full-page images: `wallets` had 319 pages and its index 139, so nearly every
  page was copied whole, because a checkpoint had just run.
- A recharge costs about **218 bytes** of WAL: the four records you saw in `measure.sql`.

The usual slip: **ordering by `wal`**, the readable text, which puts `6348 kB` above `14 MB` (chapter 1's trap).

Press **Check**.
:::

:::step{type=concept title="synchronous_commit: when is done done?"}
`synchronous_commit` decides when Postgres tells the client a commit is done:

| Value | The client hears "done" | If the server crashes |
|---|---|---|
| `on` (the default) | after the commit record is flushed to disk | nothing acknowledged is lost |
| `off` | at once; the **walwriter** flushes the WAL a moment later (every `wal_writer_delay`, 200 ms here) | the last few hundred milliseconds of acknowledged commits are lost |

With `off`, the database never becomes inconsistent: a lost transaction is lost whole, as if it never happened. But
"done" was said and is not true, which for a payment is the worst possible lie.

We measured both on the lab's database, inserting recharges from one connection for 5 seconds with pgbench (a
benchmarking tool that comes with Postgres):

```text
== synchronous_commit=on
number of transactions actually processed: 10855
latency average = 0.460 ms
tps = 2173.445996 (without initial connection time)
== synchronous_commit=off
number of transactions actually processed: 149409
latency average = 0.033 ms
tps = 29916.994352 (without initial connection time)
```

Fourteen times faster: almost all of a commit's 0.46 ms is waiting for the disk flush. Then we crashed the server
for real: a program inserted rows as fast as it could, noting each commit Postgres acknowledged, and we killed every
Postgres process at once (`docker kill`, like pulling the plug on the database), restarted it, and counted:

```text
synchronous_commit=off: acknowledged 128433 commits, after the crash the table has 127824 rows
synchronous_commit=on: acknowledged 6666 commits, after the crash the table has 6667 rows
```

With `off`, **609 acknowledged commits were gone**: Priya's recharge was one of those, in last night's story. With
`on`, none: the one extra row is a commit that reached the disk just before the crash, whose "done" never reached the
client. The server's log shows the recovery:

```text
LOG:  database system was not properly shut down; automatic recovery in progress
LOG:  redo starts at 0/59897860
LOG:  redo done at 0/6230FFC0 system usage: CPU: user: 0.39 s, system: 0.03 s, elapsed: 0.43 s
LOG:  database system is ready to accept connections
```

Never confuse this with **`fsync = off`**, which tells Postgres not to flush at all, ever. That can corrupt the whole
database in a crash. `synchronous_commit = off` risks only the last moments; `fsync = off` risks everything.
:::

:::step{type=predict title="Guess first"}
:::question
`synchronous_commit` is `off` on the gridpay database. You run `ALTER SYSTEM SET synchronous_commit = on;` and
`SELECT pg_reload_conf();`. What does a new `recharge_api` session get?
:::
- [ ] `on`: ALTER SYSTEM speaks for the whole server, so it has the last word
- [x] `off`: the setting on the database is more specific, so it wins
- [ ] `on` in sessions that start after the reload, `off` in the older ones
:::explain
Captured: `recharge_api` still showed `off`, and `pg_settings` said `source: database`. Settings are layered: the
server's files, then the database's, then the role's, then the session's own `SET`. The more specific one wins.
Chapter 4 is all about this.
:::
:::

:::step{type=try title="A setting for a database, a setting for a role"}
`ALTER DATABASE ... SET` gives every new session on one database a value, and `ALTER ROLE ... SET` every new session of
one role. `RESET` in the place of `SET` takes such a setting away again. Try both with a harmless one, `statement_timeout`,
the longest time a single statement may run (`0` means no limit):

```bash run
psql -c "ALTER DATABASE gridpay SET statement_timeout = '10min'" -c "ALTER ROLE billing SET statement_timeout = '5min'"
for r in recharge_api billing; do echo -n "$r: "; PGUSER=$r psql -tAc "SHOW statement_timeout"; done
```

```text
ALTER DATABASE
ALTER ROLE
recharge_api: 10min
billing: 5min
```

The loop opens a new session as each role and asks (`-t` leaves out the header, `-A` the padding). Every role of this lab
has the same password, so `PGUSER=` is all you need to change. The recharge API got the database's value. For `billing` its
own setting won, because a role is more specific than a database. Now take both away:

```bash run
psql -c "ALTER DATABASE gridpay RESET statement_timeout" -c "ALTER ROLE billing RESET statement_timeout"
for r in recharge_api billing; do echo -n "$r: "; PGUSER=$r psql -tAc "SHOW statement_timeout"; done
```

```text
ALTER DATABASE
ALTER ROLE
recharge_api: 0
billing: 0
```

Both kinds take effect when a session **starts**. A connection that was open before keeps its old value until it
reconnects.
:::

:::step{type=task task=commit_setting title="Your turn: durable money, fast readings" file="03-wal/durability.sql" line="8-9"}
Money must be durable again: new sessions of `recharge_api` and `billing` commit with `synchronous_commit` `on`. The meter
feed, and only the meter feed, may keep `off`.

Why is that acceptable for readings? A meter keeps its own register and sends its readings again if Gridpay does not
confirm them, so a few lost in a crash come back on their own. A lost recharge does not.

Look first: `psql -f durability.sql`, in `/workspace/03-wal`, runs the query at the top of the file, which shows where
settings were made (from the catalog `pg_db_role_setting`):

```text
     role     | database |        setconfig         
--------------+----------+--------------------------
 (every role) | gridpay  | {synchronous_commit=off}
(1 row)
```

Then write the two statements below the TODO, run the file again, and ask each role in a new session:

```bash
for r in recharge_api meter_feed billing; do echo -n "$r: "; PGUSER=$r psql -tAc "SHOW synchronous_commit"; done
```

```text
recharge_api: on
meter_feed: off
billing: on
```

The usual slip: **`ALTER SYSTEM SET synchronous_commit = on`**. It changes the server's default, and the database's
`off` still wins. Check notices it.

Press **Check**.
:::

:::step{type=history title="The idea of the write-ahead log"}
Logging changes before applying them is older than Postgres. IBM's database research in the 1970s used logs for
recovery, and in 1992 C. Mohan and his colleagues at IBM published **ARIES**, the recovery method most databases still
follow: write-ahead logging, redo of everything after the last checkpoint, then undo of unfinished work.

:::timeline
- **1992** ARIES published by C. Mohan and colleagues at IBM.
- **2001** PostgreSQL 7.1 adds the WAL (with TOAST, chapter 2). Before it, every commit forced the changed table pages to disk.
- **2010** PostgreSQL 9.0 streams the WAL to replicas (chapter 18).
- **2022** PostgreSQL 15 adds pg_walinspect, which you used in measure.sql.
:::

Postgres needs no undo step: thanks to row versions (chapter 2), an unfinished transaction's rows are simply never
visible. Redo is all a recovery has to do, which is why the one in the log above took 0.43 seconds.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the first change to a page after a checkpoint write a full-page image into the WAL?
:::
- [ ] So that the checkpoint can delete the old copy of the page from the table file
- [ ] So that a replica can copy whole pages and skip the smaller records
- [x] So that recovery can repair a page that the crash left half written
:::explain
A disk may write part of an 8 kB page before a crash. The full image in the WAL lets recovery start from a complete
page. The cost is WAL volume, especially just after each checkpoint.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which data may sensibly use `synchronous_commit = off`?
:::
- [ ] Recharges: people stand at the meter and wait for the answer
- [x] Meter readings: the meter sends them again when they are not confirmed
- [ ] Refunds: there are far fewer of them, so a lost one is unlikely
:::explain
It is a per-session, per-role or per-transaction choice (`SET LOCAL synchronous_commit = off` inside one
transaction). Use it where losing the last fraction of a second is truly harmless.
:::
:::

:::step{type=deep-dive title="Go deeper: checkpoints, WAL size and replicas"}
**Checkpoint spacing.** A checkpoint begins every `checkpoint_timeout` (5 min here), or earlier when the WAL is about to grow
beyond `max_wal_size` (512 MB here). Rare checkpoints mean fewer full-page images and
less writing, but a longer recovery after a crash. `pg_stat_checkpointer` counts them (`num_timed`, `num_requested`);
many requested ones mean `max_wal_size` is too small.

**Spreading the writes.** `checkpoint_completion_target` (0.9 by default) spreads a checkpoint's writes over 90% of the
interval, so the disk is not flooded at once.

**pg_waldump.** The command-line twin of pg_walinspect: `pg_waldump` reads WAL files directly, for example on a backup.

**More values.** `synchronous_commit` also has `local`, `remote_write`, `remote_apply`: with a synchronous replica
(chapter 18), they decide whether "done" also waits for the replica.

**`wal_compression`.** Compresses full-page images (lz4 or zstd), trading a little CPU for much less WAL.
:::

:::step{type=recap}
You can now:

- explain write-ahead logging: records first, table pages later, commit means "the commit record is on disk";
- read WAL positions (LSNs) and segments, and inspect a transaction's records with pg_walinspect, full-page images included;
- find which statements write the most WAL with pg_stat_statements;
- explain what `synchronous_commit = off` risks (measured: 609 acknowledged commits lost in a crash) and what it
  never risks, and why `fsync = off` is a different, dangerous thing;
- set it per database or per role, and know that a database's setting wins over `ALTER SYSTEM`.

Next, chapter 4: configuration that matters, and where each setting really comes from.
:::
