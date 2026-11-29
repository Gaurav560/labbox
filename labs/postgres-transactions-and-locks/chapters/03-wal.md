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
Chapter 2 showed that a change goes into a page in **shared buffers**, in memory. Writing every changed 8 kB page to its
table file at every commit would be slow: a recharge touches a table page, an index page and a wallet page, scattered
across files. So Postgres keeps a **write-ahead log (WAL)**: before any changed page may reach the table file, a short
**record** describing the change is appended to the log, one file after another, in order.

:::diagram{name="pg-wal"}
The change goes to a page in memory and a WAL record; at commit the WAL is flushed to disk before the client is told; pages are written later at a checkpoint; after a crash the WAL is replayed.
:::

The rule that makes it safe: **a transaction is committed when its commit record is on disk**, not when the table
files are updated. Appending to one file and flushing it once (`fsync`, which asks the disk to really store what it
holds in its cache) is fast. The table files catch up later, at a **checkpoint**. If the server crashes in between,
the start-up process reads the WAL from the last checkpoint and **redoes** every change.

The WAL lives in the folder `pg_wal`, in files of 16 MB called **segments**. A position in the WAL is an **LSN**
(log sequence number): the byte offset since the server was created, written as two hex halves.

```text
gridpay=# SELECT pg_current_wal_lsn(), pg_walfile_name(pg_current_wal_lsn());
 pg_current_wal_lsn |     pg_walfile_name
--------------------+--------------------------
 0/68400000         | 000000010000000000000068
gridpay=# SELECT count(*) AS files, pg_size_pretty(sum(size)) AS total FROM pg_ls_waldir();
 files | total
-------+--------
    12 | 192 MB
```

Twelve 16 MB segments are kept ready; old ones are recycled after each checkpoint.
:::

:::step{type=try title="One recharge, in the WAL"}
`measure.sql` in this chapter's folder notes the WAL position, inserts one recharge, notes it again, and reads the
records in between with the `pg_walinspect` extension. Captured:

```text
$ psql -f measure.sql
 wal_bytes
-----------
       256

 start_lsn  | resource_manager | record_type | record_length |                    description
------------+------------------+-------------+---------------+----------------------------------------------------
 0/685BE0A8 | Heap             | INSERT      |            95 | off: 75, flags: 0x00
 0/685BE108 | Btree            | INSERT_LEAF |            64 | off: 337
 0/685BE148 | Heap             | LOCK        |            54 | xmax: 468972, off: 42, infobits: [LOCK_ONLY, KEYSH
 0/685BE180 | Transaction      | COMMIT      |            34 | 2026-11-29 11:54:41.2224+00
```

256 bytes, four records, each one a fact you know from chapter 2:

1. **Heap INSERT**: the new row, at line pointer 75 of its page.
2. **Btree INSERT_LEAF**: the new entry in the primary key's index.
3. **Heap LOCK** with `LOCK_ONLY, KEYSHARE`: the foreign key check locked meter 4242's row so nobody could delete the
   meter during the insert (the `xmax`-as-a-lock of chapter 2's deep dive).
4. **COMMIT**: the moment the recharge exists.

(`measure.sql` starts with `SET synchronous_commit = on`, for a reason you are about to see.)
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
- `wal_fpi`: **full-page images**. The first time a page changes after a checkpoint, Postgres writes the *whole* 8 kB
  page into the WAL, not just the change. A crash in the middle of writing a page could leave it half old and half
  new (a "torn page"); with a full copy in the WAL, redo can always start from a sound page. Right after a checkpoint,
  WAL grows fast.
:::

:::step{type=task task=wal_bytes title="Your turn: who wrote the most WAL?" file="03-wal/wal.sql" line="4-5"}
Write `wal.sql`: the three statements that wrote the most WAL tonight.

Step by step:

1. `SELECT userid::regrole AS role, calls, pg_size_pretty(wal_bytes) AS wal,`
   `(wal_bytes / calls)::bigint AS wal_per_call, left(query, 60) AS query`
2. `FROM pg_stat_statements ORDER BY wal_bytes DESC LIMIT 3;`
3. `userid::regrole` turns the role's internal id into its name. Run it:

```text
$ psql -f wal.sql
     role     | calls |   wal   | wal_per_call |                            query
--------------+-------+---------+--------------+--------------------------------------------------------------
 billing      |     1 | 14 MB   |     15060423 | UPDATE wallets SET balance_paise = balance_paise - $1, updat
 meter_feed   |   200 | 6348 kB |        32500 | INSERT INTO readings SELECT $1 + ($2 * $3 + g) % $4, timesta
 recharge_api |  2000 | 426 kB  |          218 | INSERT INTO recharges (meter_id, amount_paise, channel, stat
```

Read it like an on-call engineer:

- **One** fixed-charge UPDATE wrote **14 MB**, more than everything else together, for a `wallets` table of 2.5 MB.
  It wrote 151,000 records and 457 full-page images: `wallets` is 319 pages and its index about 139, so nearly every
  page was copied whole, because a checkpoint had just run.
- A recharge costs about **218 bytes** of WAL: the four records you saw in `measure.sql`.
- `$1`, `$2`: pg_stat_statements replaces constants with placeholders, so all 2,000 recharges count as one statement.

The usual slip: **`ORDER BY wal`**, the readable text, which puts `6348 kB` above `14 MB` (chapter 1's trap).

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
- [ ] `on`: ALTER SYSTEM is the server's own setting, it wins
- [x] `off`: a setting on a database (or a role) wins over the server's configuration
- [ ] An error
:::explain
Captured: `recharge_api` still showed `off`, and `pg_settings` said `source: database`. Settings are layered: the
server's files, then the database's, then the role's, then the session's own `SET`. The more specific one wins.
Chapter 4 is all about this.
:::
:::

:::step{type=task task=commit_setting title="Your turn: durable money, fast readings" file="03-wal/durability.sql" line="8-9"}
Put `synchronous_commit` back to `on` for money, and keep it `off` only for the meter feed.

Step by step:

1. Run `psql -f durability.sql`: the query at the top shows where settings are made, from `pg_db_role_setting`:

```text
     role     | database |        setconfig
--------------+----------+--------------------------
 (every role) | gridpay  | {synchronous_commit=off}
```

2. Below the TODO: `ALTER DATABASE gridpay RESET synchronous_commit;` removes the database's setting, so the default
   (`on`) applies again.
3. Then `ALTER ROLE meter_feed SET synchronous_commit = off;`. Why is that acceptable? A meter keeps its own register
   and sends its readings again if Gridpay does not confirm them; a few lost in a crash come back on their own. A lost
   recharge does not.
4. Run the file, then check each role in a new session (role settings apply when a session starts):

```text
$ for r in recharge_api meter_feed billing; do echo -n "$r: "; PGUSER=$r psql -tAc "SHOW synchronous_commit"; done
recharge_api: on
meter_feed: off
billing: on
```

(The three roles use the lab's usual password, so `PGUSER=` is all you need to change.)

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
visible. Redo is all a recovery has to do, which is why last night's took 0.43 seconds.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the first change to a page after a checkpoint write a full-page image into the WAL?
:::
- [ ] To make backups smaller
- [x] So that a page torn by a crash during writing can be rebuilt from a sound copy before redo
- [ ] Because checkpoints delete the table files
:::explain
A disk may write part of an 8 kB page before a crash. The full image in the WAL lets recovery start from a complete
page. The cost is WAL volume, especially just after each checkpoint.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which data may sensibly use `synchronous_commit = off`?
:::
- [ ] Payments, because they must be fast
- [x] Data that is sent again or can be rebuilt if the last moments are lost, such as meter readings or click logs
- [ ] Nothing ever
:::explain
It is a per-session, per-role or per-transaction choice (`SET LOCAL synchronous_commit = off` inside one
transaction). Use it where losing the last fraction of a second is truly harmless.
:::
:::

:::step{type=deep-dive title="Go deeper: checkpoints, WAL size and replicas"}
**Checkpoint spacing.** A checkpoint runs every `checkpoint_timeout` (5 min here) or when `max_wal_size` (512 MB here)
of WAL has been written since the last one, whichever comes first. Rare checkpoints mean fewer full-page images and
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
- read WAL positions (LSNs) and segments, and inspect a transaction's records with pg_walinspect;
- find which statements write the most WAL with pg_stat_statements, and explain full-page images after checkpoints;
- explain what `synchronous_commit = off` risks (measured: 609 acknowledged commits lost in a crash) and what it
  never risks, and why `fsync = off` is a different, dangerous thing;
- set it per database or per role, and know that a database's setting wins over `ALTER SYSTEM`.

Next, chapter 4: configuration that matters, and where each setting really comes from.
:::
