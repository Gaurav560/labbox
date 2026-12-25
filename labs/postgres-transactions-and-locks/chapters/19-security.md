:::step{type=story title="The auditor, and the circle offices"}
Friday. Two requests reach the database team on the same morning.

The regulator's auditor arrives on Monday and needs to read everything in Gridpay, and change nothing. Last year
someone gave the auditor the `postgres` password "to save time", which is how a superuser password ended up in an
auditor's notebook.

The circle offices want access too. Satara's staff should see Satara's consumers, Kolhapur's staff Kolhapur's, and no
office anyone else's: names and phone numbers are personal data, and each office may only see what it needs.

Nandini: "Every one of these is a role, a privilege, or a policy. The database can enforce all of it, whatever tool
connects, as long as we leave no side door open. Tonight: who may see what."

:::mission
Give the auditor a read-only role that reads every table, including future ones; then make each circle office see only
its own consumers with row-level security, without cutting off the recharge API or the auditor.
:::
:::

:::step{type=concept title="Roles, and the four gates"}
In Postgres, users and groups are both **roles**. A role with `LOGIN` can connect; a role without it is a group that
others are members of, and they inherit its privileges.

A **superuser** passes every check (it can even run programs on the server, as chapter 17's setup did with
`COPY ... TO PROGRAM`). It is for administration, never for applications or people who only read.

For everyone else, a query passes four gates before it returns a row:

:::diagram{name="pg-access"}
pg_hba.conf, the password, privileges, and row-level security: four gates between a user and a row.
:::

1. **`pg_hba.conf`** (host-based authentication) decides who may connect, from where, to which database, and how
   they must prove it. The first line that matches a connection counts, and no other.
2. **The password**: stored only as a salted SCRAM verifier, from which the password cannot be read back.
3. **Privileges**: `GRANT SELECT ON wallets TO ...`. They work per table (or per column).
4. **Row-level security**: which rows of a table a role sees. The last part of tonight.
:::

:::step{type=try title="Look at the gates"}
Tonight's roles, and the rules of gate 1 (the view `pg_hba_file_rules` shows the file as the server reads it):

```bash run
psql -c "\du" -c "SELECT rule_number, type, database, user_name, address, auth_method FROM pg_hba_file_rules"
```

```text
                                List of roles
    Role name    |                         Attributes                         
-----------------+------------------------------------------------------------
 circle_kolhapur | 
 circle_satara   | 
 circle_staff    | Cannot login
 postgres        | Superuser, Create role, Create DB, Replication, Bypass RLS
 recharge_api    | 

 rule_number | type  |   database    | user_name |  address  |  auth_method  
-------------+-------+---------------+-----------+-----------+---------------
           1 | local | {all}         | {all}     |           | trust
           2 | host  | {all}         | {all}     | 127.0.0.1 | trust
           3 | host  | {all}         | {all}     | ::1       | trust
           4 | local | {replication} | {all}     |           | trust
           5 | host  | {replication} | {all}     | 127.0.0.1 | trust
           6 | host  | {replication} | {all}     | ::1       | trust
           7 | host  | {all}         | {all}     | all       | scram-sha-256
(7 rows)
```

- `circle_satara` and `circle_kolhapur` are the offices' accounts. Both are members of the group `circle_staff`, which
  cannot log in itself.
- `trust` means "no password needed". Here it is only for connections from the server's own machine.
- `scram-sha-256` means a password exchange in which the password itself never travels. Rule 7 is the one that lets you
  in, from any address (`all`). On a real server, narrow it to the network of the application servers.
- If you did chapter 17 or 18 before, you have one more line, for `{replication}` from `all`: their setup added it.

Gate 3 for one table, and what happens when it is closed:

```bash run
psql -c "\dp wallets"
PGUSER=circle_satara psql -c "UPDATE wallets SET balance_paise = 0 WHERE meter_id = 11"
```

```text
                                  Access privileges
 Schema |  Name   | Type  |     Access privileges      | Column privileges | Policies 
--------+---------+-------+----------------------------+-------------------+----------
 public | wallets | table | postgres=arwdDxtm/postgres+|                   | 
        |         |       | recharge_api=arw/postgres +|                   | 
        |         |       | circle_staff=r/postgres    |                   | 
(1 row)

ERROR:  permission denied for table wallets
```

Read the letters as a = append (INSERT), r = read (SELECT), w = write (UPDATE). So `recharge_api=arw` may do all three,
and `circle_staff=r` may only read. (`PGUSER=circle_satara` connects as that role. All roles of this course have the
password that your terminal already holds.)
:::

:::step{type=try title="A password does not belong in SQL"}
The short form in many guides is `CREATE ROLE ... LOGIN PASSWORD '...'`. Try it on a practice role, and then look into the
statistics of chapter 8:

```bash run
psql -c "CREATE ROLE report_tool LOGIN PASSWORD 'summer2026'"
psql -At -c "SELECT query FROM pg_stat_statements WHERE query LIKE 'CREATE ROLE report_tool%'"
```

```text
CREATE ROLE
CREATE ROLE report_tool LOGIN PASSWORD 'summer2026'
```

There it is, in plain text, for everyone who may read the statistics. On a server that logs such statements
(`log_statement = 'ddl'`) it is in the log as well, and if you typed it in a file, in every copy of that file.

psql has a better way: **`\password`** asks for the new password twice, shows nothing while you type, and sends only the
SCRAM verifier. Try it for the practice role. Type `labpass` both times, so that your terminal can log in with it:

```bash
psql -c '\password report_tool'
PGUSER=report_tool psql -c "SELECT current_user"
```

```text
Enter new password for user "report_tool": 
Enter it again: 
 current_user 
--------------
 report_tool
(1 row)
```

What the server received this time (from its log):

```text
ALTER USER "report_tool" PASSWORD 'SCRAM-SHA-256$4096:mafuZ54qcuCoXbBdDUI1Hg==$1JP6DNb1sSo03QweiyiDa/2XweCSw6GL3BhSVW1i+zc=:x6BmSaF6SZjmkqopeG6kZmrNexdSnQ4IFZll2ILtk8k='
```

Nobody can log in with that text. (Someone who steals it can still try likely passwords against it, so on a real server
choose a long one.)
:::

:::step{type=try title="Read-only, and next month's table"}
Now give `report_tool` something to read: every table of the schema. Then, a month later, somebody creates a new one:

```bash run
psql -c "GRANT SELECT ON ALL TABLES IN SCHEMA public TO report_tool"
psql -c "CREATE TABLE new_tariffs (id int)"
psql -c "SET ROLE report_tool" -c "SELECT count(*) FROM recharges" -c "SELECT count(*) FROM new_tariffs"
```

```text
GRANT
CREATE TABLE
SET
 count  
--------
 200000
(1 row)

ERROR:  permission denied for table new_tariffs
```

(`SET ROLE` lets a superuser act as another role: a quick way to test its rights.) `ALL TABLES` means "all tables that
exist now". The new table is not among them, and the report breaks on a day when nobody touched its account.

The classic repair is one more statement, `ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO ...`. It
covers tables created later, but only those created by the role that ran the statement.

For common jobs, Postgres also has **predefined roles**. You grant them like any group, and the member gets their rights:

| Predefined role | Its members may |
|---|---|
| `pg_monitor` | read all statistics and settings, for a metrics tool |
| `pg_signal_backend` | cancel the queries and end the sessions of other roles (not of superusers) |
| `pg_maintain` | run VACUUM, ANALYZE, REINDEX and the like on every table |
| `pg_read_all_data` | read every table, view and sequence, today's and tomorrow's |
| `pg_write_all_data` | insert, update and delete in every table, without the right to read it |

For example, an account for a metrics tool. It may count the server's WAL files, and not read one row of Gridpay's data:

```bash run
psql -c "CREATE ROLE metrics LOGIN" -c "GRANT pg_monitor TO metrics"
psql -c "SET ROLE metrics" -c "SELECT count(*) AS wal_files, pg_size_pretty(sum(size)) AS size FROM pg_ls_waldir()" -c "SELECT count(*) FROM recharges"
```

```text
CREATE ROLE
GRANT ROLE
SET
 wal_files | size  
-----------+-------
         6 | 96 MB
(1 row)

ERROR:  permission denied for table recharges
```

Put the practice roles away. A role that has rights cannot be dropped, so `DROP OWNED` takes them back first:

```bash run
psql -c "DROP OWNED BY report_tool, metrics" -c "DROP ROLE report_tool, metrics" -c "DROP TABLE new_tariffs"
```

```text
DROP OWNED
DROP ROLE
DROP TABLE
```
:::

:::step{type=task task=readonly_role title="Your turn: an account for the auditor" file="19-security/roles.sql" line="3-5"}
Create the auditor's account. The role and its rights go into `roles.sql`, which you run from its folder; the password
goes in by hand, so that no file has it.

- The role is called `auditor`, and it can log in.
- It can read every table of Gridpay, those created next month too, and change nothing. One of the predefined roles is
  made for this.
- Its password is `labpass`, set with `\password`. It is not written in `roles.sql`.

Then try the account as the auditor would, with one statement that must work and one that must not:

```bash run
PGUSER=auditor psql -c "SELECT count(*) FROM recharges" -c "UPDATE circles SET name = name"
```

```text
 count  
--------
 200000
(1 row)

ERROR:  permission denied for table circles
```

(`password authentication failed` means that the password is not set yet. In an interactive psql, the prompt shows the
difference too: it ends in `=#` for a superuser and in `=>` for everyone else.)

The usual slips: **`GRANT SELECT ON ALL TABLES` alone**, which covers today's tables only (Check creates a new table in a
transaction that it rolls back, and tries to read it as the auditor), and **the password in an SQL statement**. Then it stands in the
statistics, as you saw, and Check finds it there: set it again with `\password`, and clear them with `SELECT pg_stat_statements_reset();`.

Press **Check**.
:::

:::step{type=try title="Row-level security"}
Privileges work per table: `circle_staff` may read `consumers`, all 50,000 rows. **Row-level security (RLS)** narrows
that to some rows. See it on a small table first. In these shift notes, everyone sees only the notes they wrote:

```bash run
psql -q <<'SQL'
SET client_min_messages = warning;
DROP TABLE IF EXISTS shift_notes;
CREATE TABLE shift_notes (author text, note text);
GRANT SELECT, INSERT ON shift_notes TO circle_staff, recharge_api;
INSERT INTO shift_notes VALUES ('circle_satara', 'meter 4242: seal broken'), ('circle_kolhapur', 'transformer 7 is hot');
ALTER TABLE shift_notes ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_notes ON shift_notes TO circle_staff
  USING (author = current_user) WITH CHECK (author = current_user);
SQL
for who in circle_satara circle_kolhapur recharge_api postgres; do PGUSER=$who psql -At -F ': ' -c "SELECT current_user, count(*) FROM shift_notes"; done
```

```text
circle_satara: 1
circle_kolhapur: 1
recharge_api: 0
postgres: 2
```

Two steps: switch RLS on for the table, then write a **policy**, a condition that Postgres adds to every query on the
table, for the roles it names. `USING` filters the rows a role sees (and may change); `WITH CHECK` filters the rows it
may write. `current_user` is the role running the query. The plan shows the hidden condition, and a note in someone
else's name is refused:

```bash run
PGUSER=circle_satara psql -c "EXPLAIN (COSTS OFF) SELECT * FROM shift_notes" -c "INSERT INTO shift_notes VALUES ('circle_kolhapur', 'all quiet')"
```

```text
            QUERY PLAN             
-----------------------------------
 Seq Scan on shift_notes
   Filter: (author = CURRENT_USER)
(2 rows)

ERROR:  new row violates row-level security policy for table "shift_notes"
```

Now look at the third line of the first answer again: `recharge_api: 0`. It may read the table, but no policy mentions
it. **When RLS is on, a role without a policy sees no rows at all.** That is safe for the data, and on a real table it
would be an outage for the recharge API. Every role that needs the table needs a policy. For a role that may see
everything, the condition is just `true`:

```bash run
psql -c "CREATE POLICY api_notes ON shift_notes TO recharge_api USING (true) WITH CHECK (true)"
PGUSER=recharge_api psql -At -F ': ' -c "SELECT current_user, count(*) FROM shift_notes"
```

```text
CREATE POLICY
recharge_api: 2
```

`postgres` sees everything because superusers skip policies. So do roles with the attribute `BYPASSRLS`, and the table's
owner, unless the table says `FORCE ROW LEVEL SECURITY`.
:::

:::step{type=predict title="Guess first"}
:::question
The auditor is a member of `pg_read_all_data`. You enable RLS on consumers, with one policy, for the circle offices. How
many consumers does the auditor see now?
:::
- [ ] All 50,000, because `pg_read_all_data` reads every table
- [ ] None: the query fails with "permission denied"
- [x] None: the query returns 0 rows
:::explain
Privileges (gate 3) and policies (gate 4) are separate. `pg_read_all_data` opens gate 3, so there is no error; at gate 4
no policy names the auditor. It needs a read policy too, or the attribute `BYPASSRLS`. Only a superuser, or a role that
has `BYPASSRLS` itself, can give that one, and it is best kept for very few roles.
:::
:::

:::step{type=task task=row_security title="Your turn: each office sees its own" file="19-security/rls.sql" line="5-7"}
Turn on row-level security for `consumers`, in `rls.sql`, so that every role sees what its job needs:

| Role | The consumers it must see | And |
|---|---|---|
| `circle_satara` | 7,414: those of its circle, number 3 | reads only |
| `circle_kolhapur` | 7,599: those of its circle, number 4 | reads only |
| `recharge_api` | all 50,000 | also adds and changes consumers |
| `auditor` | all 50,000 | reads only |

One policy is enough for all the offices: it names their group, `circle_staff`. The table `consumers` has a `circle_id`,
and a small table says which circle each office's role belongs to. A policy's condition may contain a subquery, in round
brackets:

```bash run
psql -c "SELECT * FROM staff_circles"
```

```text
    role_name    | circle_id 
-----------------+-----------
 circle_satara   |         3
 circle_kolhapur |         4
(2 rows)
```

Run your file from its folder, and then ask as each role (`whoami.sql` does that):

```bash run
cd /workspace/19-security
psql -f whoami.sql
```

```text
SET
 current_user  | count 
---------------+-------
 circle_satara |  7414
(1 row)

SET
  current_user   | count 
-----------------+-------
 circle_kolhapur |  7599
(1 row)

SET
 current_user | count 
--------------+-------
 recharge_api | 50000
(1 row)

SET
 current_user | count 
--------------+-------
 auditor      | 50000
(1 row)

RESET
 current_user | count 
--------------+-------
 postgres     | 50000
(1 row)
```

The usual slips:

- **Only the office policy**: the recharge API and the auditor see 0 consumers. Check names whichever it finds first.
- **Policies without `ENABLE ROW LEVEL SECURITY`**: they do nothing, and every office still sees 50,000.
- **The circle's number in the policy** (`circle_id = 3`, and one more policy with a 4): right for the two offices of today. Check opens a
  third office for a moment, with its line in `staff_circles`, and it has to see its own consumers without a new policy.
- **Running the file again** says `policy ... already exists`. Put `DROP POLICY IF EXISTS name ON consumers;` before each
  `CREATE POLICY`, and you can run it as often as you like.

Press **Check**.
:::

:::step{type=try title="The side door: a view"}
A week later, someone makes a handy list for the offices, without the phone numbers:

```bash run
psql -c "CREATE VIEW consumer_list AS SELECT id, name, circle_id FROM consumers" -c "GRANT SELECT ON consumer_list TO circle_staff"
PGUSER=circle_satara psql -c "SELECT count(*) AS in_the_table FROM consumers" -c "SELECT count(*) AS in_the_view FROM consumer_list"
```

```text
CREATE VIEW
GRANT
 in_the_table 
--------------
         7414
(1 row)

 in_the_view 
-------------
       50000
(1 row)
```

Satara sees every consumer again, through the view. A view reads its tables with the rights of the view's **owner**, and
this owner is `postgres`, who skips all policies. Since PostgreSQL 15 a view can use the rights of the role that asks:

```bash run
psql -c "ALTER VIEW consumer_list SET (security_invoker = true)"
PGUSER=circle_satara psql -c "SELECT count(*) AS in_the_view FROM consumer_list"
psql -c "DROP VIEW consumer_list"
```

```text
ALTER VIEW
 in_the_view 
-------------
        7414
(1 row)

DROP VIEW
```

So after you enable RLS on a table, go through the views on it. Functions marked `SECURITY DEFINER` are the same kind of
door, and a copy of the data (an export, a materialized view) knows nothing of the table's policies.
:::

:::step{type=history title="Who may see what"}
:::timeline
- **2005** PostgreSQL 8.1 merges users and groups into roles.
- **2016** PostgreSQL 9.5 adds row-level security.
- **2017** PostgreSQL 10 adds SCRAM-SHA-256 passwords; 14 (2021) makes them the default, replacing MD5.
- **2021** PostgreSQL 14 adds pg_read_all_data and pg_write_all_data.
- **2022** PostgreSQL 15 adds `security_invoker` views.
- **2023** PostgreSQL 16 lets a role with CREATEROLE manage only the roles it created; before, it could change any role that is not a superuser.
- **2026** PostgreSQL 19 warns every role that still logs in with an MD5 password.
:::

Data protection laws ask companies to protect personal data with reasonable safeguards, India's Digital Personal Data
Protection Act of 2023 among them. Access limited to what each person's job needs, enforced by the database, is one of
the first.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An application connects as a superuser "because it is simpler". What is the risk?
:::
- [x] One injected query can drop tables, read every row, or run programs on the server
- [ ] Its queries are slower, because Postgres checks every privilege of a superuser
- [ ] Its password travels in plain text, because superusers do not use SCRAM
:::explain
Least privilege: each application gets its own role with exactly the grants it needs. A bug in the report tool should
at worst read too much, never drop a table.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A new role, `circle_sangli`, is created and made a member of `circle_staff`, but nobody adds it to `staff_circles`. What
does it see in consumers?
:::
- [ ] Every consumer, because the policy names its group
- [ ] An error, because the subquery finds no circle
- [x] Nothing at all
:::explain
The subquery finds no row, so the condition is `circle_id = NULL`, which is never true. RLS fails closed: a mistake hides
rows rather than showing them. That is the right way round for personal data.
:::
:::

:::step{type=deep-dive title="Go deeper: more security tools"}
**Column privileges.** A help desk may need names, and not phone numbers. Grant only some columns (and because
`consumers` has RLS now, a policy too):

```bash run
psql -q -c "CREATE ROLE helpdesk" -c "GRANT SELECT (id, name, circle_id) ON consumers TO helpdesk" -c "CREATE POLICY helpdesk_all ON consumers FOR SELECT TO helpdesk USING (true)"
psql -c "SET ROLE helpdesk" -c "SELECT id, name, circle_id FROM consumers ORDER BY id LIMIT 2" -c "SELECT * FROM consumers ORDER BY id LIMIT 2"
psql -q -c "DROP OWNED BY helpdesk" -c "DROP ROLE helpdesk"
```

```text
SET
 id |      name      | circle_id 
----+----------------+-----------
  1 | Harish Bhosale |         3
  2 | Ojas Kulkarni  |         1
(2 rows)

ERROR:  permission denied for table consumers
```

The phone column is out of reach, and so is `SELECT *`, because it asks for every column: queries must name the columns
they want.

**Functions.** A `SECURITY DEFINER` function runs with its owner's rights, which is useful when a role should get one
computed answer and not the table behind it. Set its `search_path` explicitly, or a caller can trick it into running
their own functions.

**Auditing.** `log_connections` and `log_disconnections` record who came and went. The `pgaudit` extension records what
they read and changed, for regulators.

**Encryption.** `ssl = on` with certificates encrypts connections; `hostssl` lines in pg_hba.conf require it. Data at
rest is encrypted by the disk or the cloud provider.

**Secrets in queries.** What happened to the password can happen to a card number: `pg_stat_statements` replaces constants
in ordinary queries with `$1`, but the server log keeps the full text of slow and failed ones. Pass such values as
parameters, and keep them out of SQL text.
:::

:::step{type=recap}
You can now:

- explain roles, LOGIN, membership, and why applications and people never use a superuser;
- read pg_hba.conf rules and SCRAM authentication, and set a password that no log and no file can show;
- grant privileges, and create a read-only role that covers future tables with a predefined role;
- enable row-level security with policies, read the condition it adds to a plan, and remember that a role with no
  policy sees nothing;
- close the side door that a view leaves open.

Next, chapter 20: the capstone, a 2 a.m. incident that uses everything.
:::
