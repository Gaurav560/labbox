:::step{type=story title="When did you last restore a backup?"}
Tuesday. The regulator's annual audit reaches IT. Question 14: "Describe your database backups. When was a backup last
restored, and how long did the restore take?"

Gridpay has backups: a script runs at 01:00 every night and writes a file. Nobody has ever restored one. Nandini has
seen this before: "A backup you have not restored is not a backup. It is a hope. Today we turn it into a fact." She
also tells the team a true story from 2017, which you will read below, about a company that had five kinds of backup.

This is Part 4: keeping Gridpay alive when things go badly wrong. It starts with the simplest safety net.

:::mission
Back up Gridpay, restore it into a new database and prove every row came back; then test last night's backup, find
what it is missing, and fix the script that makes it.
:::
:::

:::step{type=concept title="Two kinds of backup"}
| | Logical backup | Physical backup |
|---|---|---|
| Tool | `pg_dump` | `pg_basebackup` (chapter 17) |
| Contains | the SQL needed to recreate tables and their rows | a copy of the server's data files |
| Scope | one database (or one table) | the whole server, every database |
| Restore to | any Postgres version, any machine, a different database | the same major version |
| Point in time | the moment the dump began | any moment, with the WAL archive (chapter 17) |
| Speed for big databases | slow: every row is read and written again | fast: files are copied |

**`pg_dump`** is where every team starts: one command, a file you can restore anywhere. It connects like any client and
reads every table inside one `REPEATABLE READ` transaction (chapter 11). So the dump is **consistent**: all tables as
they were at one instant, even while recharges keep arriving.

Its formats:

| `--format=` | File | Restore with |
|---|---|---|
| `plain` (default) | a text file of SQL | `psql -f` |
| `custom` (`-Fc`) | one compressed file with a table of contents | `pg_restore`: choose tables, restore in parallel |
| `directory` (`-Fd`) | a folder, one file per table | `pg_restore`; can also *dump* in parallel (`--jobs`) |

Use `custom` or `directory` for real backups. On tonight's database (a million recharges): the plain SQL is 68.6 MB,
the custom file 15.9 MB.
:::

:::step{type=try title="Back up and restore, measured"}
From this chapter's folder, captured:

```text
$ time pg_dump --format=custom --file=gridpay.dump gridpay
real	0m1.309s
$ ls -l gridpay.dump
-rw-r--r-- 1 learner learner 15856268 Nov 29 13:18 gridpay.dump
$ createdb gridpay_restore
$ time pg_restore --jobs=2 --dbname=gridpay_restore gridpay.dump
real	0m1.190s
```

`--jobs=2` restores two tables (and builds their indexes) at once. Then the proof, with `compare.sql` in each database:

```text
gridpay:         1000000 | 50000 | 3747317905
gridpay_restore: 1000000 | 50000 | 3747317905
```

The same recharges, the same wallets, the same total of money to the paisa. **That** is a tested backup: you know it
restores, how long it takes (1.2 s for 80 MB of tables; scale that up honestly for the real database), and that
nothing is missing.

`pg_restore --list gridpay.dump` prints the dump's table of contents without restoring anything: each table, each
table's data, each index, each grant. Grants are included (`\dp wallets` in the restored database shows
`recharge_api=arw`), but **roles are not**: they belong to the server, not the database. Back them up with
`pg_dumpall --globals-only > roles.sql`.
:::

:::step{type=task task=dump_restore title="Your turn: a tested backup" file="16-backups/README.md" line="3-4"}
Back up Gridpay, restore it, and compare.

Step by step, from the `16-backups` folder:

1. `pg_dump --format=custom --file=gridpay.dump gridpay`
2. `createdb gridpay_restore`
3. `pg_restore --jobs=2 --dbname=gridpay_restore gridpay.dump`
4. `psql -d gridpay -f compare.sql` and `psql -d gridpay_restore -f compare.sql`: the same six numbers.
5. Time steps 1 and 3 with `time` in front: those are your answers to the auditor.

The usual slip: **restoring into `gridpay` itself.** pg_restore would stop with errors such as
`relation "circles" already exists`. Always restore into a new database, then compare.

Press **Check**. It reads your dump's table of contents and compares the two databases.
:::

:::step{type=concept title="Test the backup you actually have"}
Your dump works. But your dump is not the one that would save Gridpay at 03:00: last night's is, made by cron with
`nightly_backup.sh`. Its table of contents:

```text
$ pg_restore --list /tmp/gridpay-backups/nightly.dump
...
225; 1259 62379 TABLE public circles postgres
...
230; 1259 62442 TABLE public recharges postgres
3501; 0 62379 TABLE DATA public circles postgres
3502; 0 62390 TABLE DATA public consumers postgres
3503; 0 62407 TABLE DATA public meters postgres
3504; 0 62427 TABLE DATA public wallets postgres
```

The table `recharges` is there; its **data** is not. Restored into a database of its own:

```text
gridpay_nightly: 0|50000|3747317905
```

Zero recharges. The script has `--exclude-table-data=recharges`, added "because the backup was getting slow". For a
year, every nightly backup has silently skipped Gridpay's most important table, and it would have been discovered on
the worst night possible.
:::

:::step{type=predict title="Guess first"}
:::question
Would checking that the backup file exists and is not empty every morning have caught this?
:::
- [ ] Yes: the file would be empty
- [x] No: the file was 1.2 MB, made without errors, every night
- [ ] Yes: pg_dump prints a warning
:::explain
Only restoring and comparing catches it. Teams automate exactly that: restore last night's backup on a spare machine
every day, run checks like `compare.sql`, and alert when they differ.
:::
:::

:::step{type=task task=restore_check title="Your turn: test last night's backup" file="16-backups/nightly_backup.sh" line="5-7"}
Restore last night's backup, see what is missing, and fix the script.

Step by step, from the `16-backups` folder:

1. `pg_restore --list /tmp/gridpay-backups/nightly.dump | grep "TABLE DATA"`: four tables of data, not five.
2. `createdb gridpay_nightly` and `pg_restore --dbname=gridpay_nightly /tmp/gridpay-backups/nightly.dump`
3. `psql -d gridpay_nightly -f compare.sql`: 0 recharges.
4. In `nightly_backup.sh`, remove `--exclude-table-data=recharges` (and delete the TODO).
5. Run the fixed script once: `bash nightly_backup.sh`. Then `pg_restore --list nightly.dump | grep "TABLE DATA public recharges"`
   finds the line.

Press **Check**. It looks for gridpay_nightly, reads your script, and reads the new nightly.dump's table of contents.
:::

:::step{type=history title="The night five backups failed"}
On 31 January 2017, an engineer at GitLab, working late on a replication problem, ran a delete command on the primary
database server instead of the secondary. About 300 GB of data were removed before they stopped it. GitLab had five
ways of backing up or replicating that database. During the recovery they found that none of them worked as
expected: the regular `pg_dump` backups had been failing silently for a long time (a version mismatch, with error
emails that were never delivered), and other copies were missing or unusable. They restored from a staging copy taken
six hours earlier and lost six hours of data.

GitLab live-streamed the recovery and published a detailed public report. It became the industry's best-known lesson
on the subject: **monitor that backups succeed, and regularly restore them**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
pg_dump takes 40 minutes on a busy database. Recharges continue during it. Is the dump consistent?
:::
- [ ] No: tables dumped later contain newer rows
- [x] Yes: pg_dump reads every table inside one REPEATABLE READ snapshot, as of the moment it began
- [ ] Only if writes are stopped
:::explain
That is chapter 11's snapshot at work. The dump is the database as it was when pg_dump started; changes after that are
in the next dump (or, with chapter 17's WAL archive, recoverable to the minute).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You restore a pg_dump file onto a brand-new server. Every GRANT fails with `role "recharge_api" does not exist`. Why?
:::
- [ ] The dump is corrupt
- [x] Roles belong to the server, not the database, so pg_dump does not include them; restore `pg_dumpall --globals-only` first
- [ ] pg_restore cannot restore grants
:::explain
Keep the roles' backup next to the database backup, and test them together.
:::
:::

:::step{type=deep-dive title="Go deeper: a backup policy"}
**RPO and RTO.** The *recovery point objective* is how much data you may lose (a nightly dump: up to 24 hours); the
*recovery time objective* is how long a restore may take. Measure both; chapter 17 brings RPO down to minutes.

**3-2-1.** Three copies of the data, on two kinds of storage, one of them off site (another region or provider). A
backup on the same disk as the database dies with it.

**Selective restore.** `pg_restore --list gridpay.dump > toc.txt`, comment out lines, then
`pg_restore --use-list=toc.txt`; or `-t wallets` for one table. Handy for "restore yesterday's wallets next to today's".

**Encryption and retention.** Backups contain every consumer's name and phone: encrypt them, restrict who can read
them, and delete old ones on a schedule (a legal requirement in many places).

**Big databases.** Past a few hundred gigabytes, logical dumps become too slow; physical backups with tools such as
pgBackRest or Barman take over, which is chapter 17.
:::

:::step{type=recap}
You can now:

- choose between logical (pg_dump) and physical backups, and between pg_dump's formats;
- back up with `pg_dump --format=custom`, restore with `pg_restore --jobs`, and prove it with counts and sums;
- read a dump's table of contents with `pg_restore --list`, and spot missing table data;
- remember that roles need `pg_dumpall --globals-only`, and that only a restore tests a backup.

Next, chapter 17: someone runs a DELETE without a WHERE, and you recover to the minute before.
:::
