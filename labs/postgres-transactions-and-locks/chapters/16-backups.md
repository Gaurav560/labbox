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
| Restore to | the same or a newer Postgres version, any machine, a database with another name | the same major version |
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

Use `custom` or `directory` for real backups. For today's Gridpay with its million recharges, the plain SQL file is 68.6 MB and
the custom file 15.9 MB.
:::

:::step{type=try title="A small backup, there and back"}
Learn the three commands on something small first: the table `circles`, five rows. `pg_dump` writes the table into a file.
`createdb` makes a new, empty database for practice. `pg_restore` reads the file and creates everything in it again, in the
database that you name:

```bash run
cd /workspace/16-backups
dropdb --if-exists --force gridpay_practice
pg_dump --format=custom --table=circles --file=/tmp/circles.dump gridpay
createdb gridpay_practice
pg_restore --dbname=gridpay_practice /tmp/circles.dump
psql -d gridpay_practice -c "SELECT * FROM circles"
```

```text
NOTICE:  database "gridpay_practice" does not exist, skipping
 id |    name    
----+------------
  1 | Pune Urban
  2 | Pune Rural
  3 | Satara
  4 | Kolhapur
  5 | Sangli
(5 rows)
```

No news is good news: neither `pg_dump` nor `pg_restore` says anything when all is well. (The `dropdb` line removes the practice
database of an earlier try, so that you can run the block again. The first time there is none, and the notice says so.)
:::

:::step{type=try title="Restoring where the tables already are"}
Now the mistake that people make at 3 a.m.: they restore into a database that already has the tables. First make a table
without a primary key in the practice database, with three rows, and back it up. Then restore it into the same database:

```bash run
psql -q -d gridpay_practice -c "CREATE TABLE visits AS SELECT 'meter ' || n AS note FROM generate_series(1, 3) AS n"
pg_dump --format=custom --table=visits --file=/tmp/visits.dump gridpay_practice
pg_restore --dbname=gridpay_practice /tmp/visits.dump
psql -d gridpay_practice -At -c "SELECT count(*) || ' rows' FROM visits"
```

```text
pg_restore: error: could not execute query: ERROR:  relation "visits" already exists
Command was: CREATE TABLE public.visits (
    note text
);


pg_restore: warning: errors ignored on restore: 1
6 rows
```

Read it twice. `CREATE TABLE` failed, because the table was there. But `pg_restore` did **not** stop: by default it goes on after
an error, and counts the errors at the end. So it loaded the three rows into the old table, and now there are six. (Only a
primary key would have refused the copies.) `--exit-on-error` makes it stop at the first problem.

The rule is simple: always restore into a **new, empty** database, and compare.
:::

:::step{type=task task=dump_restore title="Your turn: a tested backup" file="16-backups/README.md" line="3-4"}
Now the whole of Gridpay. Make a backup of it, restore it into a new database, and prove that every row came back.

- The backup is one file in the custom format, `gridpay.dump`, in `/workspace/16-backups`.
- The new database is `gridpay_restore`.
- `--jobs=2` lets `pg_restore` work on two tables (and their indexes) at once.
- Write `time` in front of the two long commands. How long they take is your answer to the auditor.

Then ask both databases the same question. `compare.sql` counts the rows of every table and adds up the money:

```bash
cd /workspace/16-backups
for d in gridpay gridpay_restore; do echo "$d"; psql -d $d -f compare.sql; done
```

```text
gridpay
 circles | consumers | meters | recharges | wallets | money_paise 
---------+-----------+--------+-----------+---------+-------------
       5 |     50000 |  50000 |   1000000 |   50000 |  3747317905
(1 row)

gridpay_restore
 circles | consumers | meters | recharges | wallets | money_paise 
---------+-----------+--------+-----------+---------+-------------
       5 |     50000 |  50000 |   1000000 |   50000 |  3747317905
(1 row)
```

The same rows, and the same money to the last paisa. **That** is a tested backup: you know that it restores, how long that
takes, and that nothing is missing. (Here it is a matter of seconds. For a big database it can be hours, and you want to know
that before the bad night.)

If something went wrong half way, start again with `dropdb gridpay_restore`.

Press **Check**. It reads your dump's table of contents and compares the two databases.
:::

:::step{type=try title="The same rows, or only as many?"}
`compare.sql` counts rows and adds up the money. It would not notice a name that changed, or two meters that changed places. To
compare row by row, both tables must be in **one** query, and a query sees only the tables of the database it runs in.

That is a job for an **extension**: a package that gives Postgres new functions, new kinds of index, or new abilities. You have used
some already: `pageinspect` (chapter 2), `pg_stat_statements` (chapter 8), `pgstattuple` (chapter 14). An extension has two halves.
Its files are installed on the server's machine, and `CREATE EXTENSION` switches it on in one database.
`pg_available_extensions` shows both:

```bash run
psql -c "SELECT count(*) FROM pg_available_extensions"
psql -c "SELECT name, default_version, installed_version, comment FROM pg_available_extensions WHERE name IN ('pg_trgm', 'postgres_fdw', 'amcheck')"
```

```text
 count 
-------
    47
(1 row)

     name     | default_version | installed_version |                              comment                              
--------------+-----------------+-------------------+-------------------------------------------------------------------
 amcheck      | 1.5             |                   | functions for verifying relation integrity
 postgres_fdw | 1.3             |                   | foreign-data wrapper for remote PostgreSQL servers
 pg_trgm      | 1.6             |                   | text similarity measurement and index searching based on trigrams
(3 rows)
```

`installed_version` is empty: the files are there, but in `gridpay` none of these three is switched on.

**`postgres_fdw`** (a *foreign data wrapper*) lets a database use the tables of another Postgres database as if they were its own, on
the same server or on another machine. It wants to know **where** (a server) and **as whom** (a user mapping), and
`IMPORT FOREIGN SCHEMA` then fetches the definitions of the tables. We put them into a schema of their own, `restored`:

```bash run
psql <<'SQL'
CREATE EXTENSION postgres_fdw;
CREATE SERVER restored FOREIGN DATA WRAPPER postgres_fdw OPTIONS (dbname 'gridpay_restore');
CREATE USER MAPPING FOR postgres SERVER restored OPTIONS (user 'postgres');
CREATE SCHEMA restored;
IMPORT FOREIGN SCHEMA public FROM SERVER restored INTO restored;
\det restored.*
SQL
```

```text
CREATE EXTENSION
CREATE SERVER
CREATE USER MAPPING
CREATE SCHEMA
IMPORT FOREIGN SCHEMA
     List of foreign tables
  Schema  |   Table   |  Server  
----------+-----------+----------
 restored | circles   | restored
 restored | consumers | restored
 restored | meters    | restored
 restored | recharges | restored
 restored | wallets   | restored
(5 rows)
```

(For another machine, the server's `OPTIONS` also get a `host` and a `port`, and the user mapping a `password`.)

From now on `consumers` is Gridpay's table, and `restored.consumers` is the one that came out of your dump. `EXCEPT` gives the rows of
the first query that the second one does not have. To see that this finds something, spoil one row of the copy first:

```bash run
cd /workspace/16-backups
psql -q -d gridpay_restore -c "UPDATE consumers SET name = 'Nobody' WHERE id = 7"
for d in gridpay gridpay_restore; do psql -At -d $d -f compare.sql; done
psql -c "SELECT * FROM consumers EXCEPT SELECT * FROM restored.consumers"
```

```text
5|50000|50000|1000000|50000|3747317905
5|50000|50000|1000000|50000|3747317905
 id |      name       | circle_id |   phone    | joined_on  
----+-----------------+-----------+------------+------------
  7 | Bhushan Gokhale |         2 | 9000055433 | 2024-04-08
(1 row)
```

For `compare.sql` the two are equal, and `EXCEPT` names the one row that is not. Put the name right again, through the same window,
and compare the biggest table too:

```bash run
psql -c "UPDATE restored.consumers AS r SET name = c.name FROM consumers AS c WHERE c.id = r.id AND r.id = 7"
psql -c "\timing on" -c "SELECT count(*) AS different FROM (SELECT * FROM consumers EXCEPT SELECT * FROM restored.consumers) AS d" \
     -c "SELECT count(*) AS different FROM (SELECT * FROM recharges EXCEPT SELECT * FROM restored.recharges) AS d"
```

```text
UPDATE 1
Timing is on.
 different 
-----------
         0
(1 row)

Time: 54.201 ms
 different 
-----------
         0
(1 row)

Time: 1912.193 ms (00:01.912)
```

A million recharges, compared column by column in a few seconds. The numbers of rows agree as well, so the copy has no row too many
either. That is a much stricter test than counting. (On a live database the original has moved on since the dump. There you compare
only the rows that are older than the backup.)

One more thing about extensions belongs to backups. What does a dump hold of them?

```bash run
pg_dump --schema-only gridpay | grep "^CREATE EXTENSION"
```

```text
CREATE EXTENSION IF NOT EXISTS postgres_fdw WITH SCHEMA public;
```

One line, not the extension itself. So its package must be installed on the machine where you restore, or this line fails, and
everything that uses the extension fails with it. And when a newer package comes to the machine, each database goes on with the old
version of the SQL part until you run `ALTER EXTENSION postgres_fdw UPDATE`. Close the window again:

```bash run
psql -c "DROP SCHEMA restored CASCADE" -c "DROP EXTENSION postgres_fdw CASCADE"
```

```text
NOTICE:  drop cascades to 5 other objects
DETAIL:  drop cascades to foreign table restored.circles
drop cascades to foreign table restored.consumers
drop cascades to foreign table restored.meters
drop cascades to foreign table restored.recharges
drop cascades to foreign table restored.wallets
DROP SCHEMA
NOTICE:  drop cascades to 2 other objects
DETAIL:  drop cascades to server restored
drop cascades to user mapping for postgres on server restored
DROP EXTENSION
```
:::

:::step{type=try title="What is in the file, and what is not"}
A custom dump has a table of contents. `pg_restore --list` prints it without restoring anything. Here are the lines about
two of the tables:

```bash run
cd /workspace/16-backups
pg_restore --list gridpay.dump | grep -E "circles|wallets"
```

```text
225; 1259 16386 TABLE public circles postgres
3513; 0 0 ACL public TABLE circles postgres
228; 1259 16434 TABLE public wallets postgres
3517; 0 0 ACL public TABLE wallets postgres
3501; 0 16386 TABLE DATA public circles postgres
3504; 0 16434 TABLE DATA public wallets postgres
3331; 2606 16396 CONSTRAINT public circles circles_name_key postgres
3333; 2606 16394 CONSTRAINT public circles circles_pkey postgres
3341; 2606 16442 CONSTRAINT public wallets wallets_pkey postgres
3346; 2606 16443 FK CONSTRAINT public wallets wallets_meter_id_fkey postgres
```

After the numbers comes the kind of thing: **`TABLE`** is the definition of the table, **`TABLE DATA`** its rows, `CONSTRAINT` its
keys, and `ACL` the grants on it. The definition and the rows are two separate entries. Keep that in mind for the next task.

What is not in the file: the **roles**. They belong to the server and not to one database, and a grant to a role that does not
exist fails. `pg_dumpall` writes them:

```bash run
pg_dumpall --globals-only | grep -E "^CREATE ROLE"
```

```text
CREATE ROLE postgres;
CREATE ROLE recharge_api;
CREATE ROLE reports;
```
:::

:::step{type=task task=restore_check title="Your turn: test last night's backup" file="16-backups/nightly_backup.sh" line="5-7"}
Your dump works. But it is not the one that would have to save Gridpay tonight. That one is made by the script
`nightly_backup.sh`, at 01:00 every night, and last night's file is `/tmp/gridpay-backups/nightly.dump`. It was made without an
error message. Nobody has ever restored it.

1. Restore it into a new database, `gridpay_nightly`, and compare it with `gridpay`.
2. Something is missing. What is it, what does the file's table of contents say about it, and which part of
   `nightly_backup.sh` is to blame?
3. Repair the script, so that it backs up everything, and take the TODO out.
4. Run it once with `bash nightly_backup.sh` in `/workspace/16-backups`. It writes a new `nightly.dump` there. Look into its
   table of contents: is everything in it now?

Press **Check**. It looks for `gridpay_nightly`, reads your script, and reads the table of contents of the new `nightly.dump`.
:::

:::step{type=predict title="Think it over"}
:::question
Every morning, someone checks that the backup file is there and is not empty. Would that have caught this mistake?
:::
- [ ] Yes: without the recharges, the file would have been empty
- [x] No: the file was there, 1.2 MB big, and made without a single error
- [ ] Yes: `pg_dump` prints a warning when an option leaves out the rows of a table
:::explain
The definition of `recharges` was in the dump and its rows were not, because of one option that somebody added when the backup
got slow. Every night the file looked fine. Only restoring and comparing shows such a thing. Teams automate exactly that: a
spare machine restores last night's backup every day, runs checks like `compare.sql`, and raises an alert when they differ.
:::
:::

:::step{type=history title="The night five backups failed"}
On 31 January 2017, an engineer at GitLab, working late on a replication problem, ran a delete command on the primary
database server instead of the secondary. About 300 GB of data were removed before they stopped it. GitLab had five
ways of backing up or replicating that database. During the recovery they found that none of them worked as
expected: the regular `pg_dump` backups had been failing silently for a long time (a version mismatch, with error
emails that were never delivered), and other copies were missing or unusable. They restored from a staging copy taken
six hours earlier and lost six hours of data.

GitLab streamed the recovery live and published a detailed report for everyone to learn from. Its lesson: **watch that backups
succeed, and restore them regularly**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
pg_dump takes 40 minutes on a busy database, and recharges go on during it. Is the dump consistent?
:::
- [ ] No: the tables that are dumped last contain newer rows than the first ones
- [ ] Only if the applications stop writing for as long as the dump runs
- [x] Yes: it reads every table with one snapshot, as of the moment it began
:::explain
That is chapter 11's snapshot at work: pg_dump reads everything inside one `REPEATABLE READ` transaction. What changes after
its start is in the next dump, or in chapter 17's WAL archive, which can bring back any minute.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You restore a pg_dump file on a brand-new server. Every GRANT fails with `role "recharge_api" does not exist`. Why?
:::
- [x] Roles belong to the server, so a dump of one database has no roles: restore those first
- [ ] The dump is damaged: a complete one creates every role that is mentioned in its grants
- [ ] pg_restore needs `--jobs` to create roles, because they are made by a second connection
:::explain
`pg_dumpall --globals-only > roles.sql` saves them. Keep that file next to the database's backup, and test the two together.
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

**Big databases.** Somewhere in the hundreds of gigabytes, a logical dump takes too long for most teams. Then physical backups take
over (chapter 17), with tools such as pgBackRest or Barman.
:::

:::step{type=try title="Put it away"}
Both tasks green? Press **Check** first, because it reads the files. Then give the space back: the next chapters make much bigger
copies, and there is not room for everything.

| What | What it is | Why it may go now |
|---|---|---|
| `gridpay.dump`, `nightly.dump` | your two backups, 16 MB each | the next chapter builds Gridpay's database again, so they are backups of a database that is gone |
| `gridpay_restore`, `gridpay_nightly`, `gridpay_practice` | copies of Gridpay on the server, made for the test | a test copy is deleted when the test is over; it holds every consumer's name and phone |

```bash
cd /workspace/16-backups
rm gridpay.dump nightly.dump
for d in gridpay_restore gridpay_nightly gridpay_practice; do dropdb --if-exists --force $d; done
```

At work you do only the second half: the test databases go, and the backups stay as long as your policy says.
:::

:::step{type=recap}
You can now:

- choose between logical (pg_dump) and physical backups, and between pg_dump's formats;
- back up with `pg_dump --format=custom`, restore with `pg_restore --jobs` into a new database, and prove it with counts and sums;
- say what `pg_restore` does after an error, and why restoring over existing tables can double their rows;
- say what an extension is and what a dump holds of it, and compare two databases row by row with `postgres_fdw`;
- read a dump's table of contents with `pg_restore --list`, and spot missing table data;
- remember that roles need `pg_dumpall --globals-only`, and that only a restore tests a backup.

Next, chapter 17: someone runs a DELETE without a WHERE, and you recover to the minute before.
:::
