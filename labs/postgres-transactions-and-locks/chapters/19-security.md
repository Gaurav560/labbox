:::step{type=story title="The auditor, and the circle offices"}
Friday. Two requests reach the database team on the same morning.

The regulator's auditor arrives on Monday and needs to read everything in Gridpay, and change nothing. Last year
someone gave the auditor the `postgres` password "to save time", which is how a superuser password ended up in an
auditor's notebook.

The circle offices want access too. Satara's staff should see Satara's consumers, Kolhapur's staff Kolhapur's, and no
office anyone else's: names and phone numbers are personal data, and the law says each office may only see what it
needs.

Nandini: "Every one of these is a role, a privilege, or a policy. The database can enforce all of it, for every tool
that connects. Tonight: who may see what."

:::mission
Give the auditor a read-only role that reads every table, including future ones; then make each circle office see only
its own consumers with row-level security, without cutting off the recharge API or the auditor.
:::
:::

:::step{type=concept title="Roles, and the four gates"}
In Postgres, users and groups are both **roles**. A role with `LOGIN` can connect; a role without it is a group that
others are members of, and they inherit its privileges. Tonight's roles:

```text
gridpay=# \du
                                List of roles
    Role name    |                         Attributes
-----------------+------------------------------------------------------------
 circle_kolhapur |
 circle_satara   |
 circle_staff    | Cannot login
 postgres        | Superuser, Create role, Create DB, Replication, Bypass RLS
 recharge_api    |
```

A **superuser** passes every check (it can even run programs on the server, as chapter 17's setup did with
`COPY ... TO PROGRAM`). It is for administration, never for applications or people who only read.

A query passes four gates before it returns a row:

:::diagram{name="pg-access"}
pg_hba.conf, the password, privileges, and row-level security: four gates between a user and a row.
:::

1. **`pg_hba.conf`** (host-based authentication) decides who may connect, from where, to which database, and how
   they must prove it. Its rules, from `pg_hba_file_rules`:

```text
 type  |   database    | user_name |  address  |  auth_method
-------+---------------+-----------+-----------+---------------
 local | {all}         | {all}     |           | trust
 host  | {all}         | {all}     | 127.0.0.1 | trust
 ...
 host  | {all}         | {all}     | all       | scram-sha-256
 host  | {replication} | {all}     | all       | scram-sha-256
```

   The first matching line wins. `trust` means "no password" (only for connections from the server itself here);
   `scram-sha-256` means a password exchange in which the password itself never travels. The last line is the one
   chapter 17's setup added for replication. On a real server, `all` addresses would be narrowed to the application
   servers' network.
2. **The password**: stored only as a salted SCRAM verifier (`pg_authid.rolpassword` starts with `SCRAM-SHA-256`).
3. **Privileges**: `GRANT SELECT ON wallets TO ...`. `\dp wallets` shows them: `recharge_api=arw` (insert, select,
   update), `circle_staff=r` (select only). As `circle_satara`, an UPDATE stops here:
   `ERROR: permission denied for table wallets`.
4. **Row-level security**: which rows of a table a role sees. The last part of tonight.
:::

:::step{type=concept title="A read-only role that stays read-only"}
The classic way to make a read-only role is three statements: allow it to connect, `GRANT SELECT ON ALL TABLES IN
SCHEMA public`, and `ALTER DEFAULT PRIVILEGES ... GRANT SELECT ON TABLES` so that tables created later are readable
too. The middle one alone is a common trap: `ALL TABLES` means "all tables that exist now". Next month's new table is
not included, and the auditor's query on it fails with `permission denied`.

Since PostgreSQL 14 there is a predefined role for exactly this: **`pg_read_all_data`**, which can read every table,
view and sequence in every database, present and future, and write nothing. (Its twin, `pg_write_all_data`, writes.)
Captured, with `GRANT pg_read_all_data TO auditor`:

```text
gridpay=> SELECT count(*) AS auditor_sees_recharges FROM recharges;
 auditor_sees_recharges
------------------------
                 200000
gridpay=> DELETE FROM recharges WHERE id = 1;
ERROR:  permission denied for table recharges
```

(The prompt ends in `=>` instead of `=#` when you are not a superuser.)
:::

:::step{type=task task=readonly_role title="Your turn: an account for the auditor" file="19-security/roles.sql" line="3-4"}
Create the auditor's role in `roles.sql`.

Step by step:

1. `CREATE ROLE auditor LOGIN PASSWORD 'labpass';`
2. `GRANT pg_read_all_data TO auditor;`
3. Run it, then try it as the auditor would connect: `PGUSER=auditor psql -c "SELECT count(*) FROM recharges"` (it
   works) and `PGUSER=auditor psql -c "UPDATE circles SET name = name"` (`permission denied`).

The usual slip: **`GRANT SELECT ON ALL TABLES IN SCHEMA public TO auditor;` alone**: today's tables only. Check creates
a new table in a transaction it rolls back, and tries to read it as the auditor.

Press **Check**.
:::

:::step{type=concept title="Row-level security"}
Privileges work per table: `circle_staff` may read `consumers`, all 50,000 rows. **Row-level security (RLS)** narrows
that to some rows. Two steps:

```sql
ALTER TABLE consumers ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_circle ON consumers FOR SELECT TO circle_staff
  USING (circle_id = (SELECT circle_id FROM staff_circles WHERE role_name = current_user));
```

A **policy** is a condition Postgres adds to every query on the table, for the roles it names. `USING` filters the
rows a role sees (and may change); `WITH CHECK` filters the rows it may write. `current_user` is the role running the
query, and `staff_circles` maps each office's role to its circle. The plan shows the hidden condition:

```text
gridpay=> EXPLAIN (COSTS OFF) SELECT * FROM consumers;   -- as circle_satara
 Seq Scan on consumers
   Filter: (circle_id = (InitPlan expr_1).col1)
   InitPlan expr_1
     ->  Seq Scan on staff_circles
           Filter: (role_name = CURRENT_USER)
```

The result, per role:

```text
satara_sees: 7414 (min circle 3, max circle 3)
kolhapur_sees: 7599
recharge_api_sees: 0
postgres_sees: 50000
```

Look at the third line. **When RLS is on, a role that no policy mentions sees no rows at all.** RLS is deny-by-default:
safe for data, and a production outage for the recharge API, which would suddenly find no consumers. `postgres` sees
everything because superusers (and roles with `BYPASSRLS`) skip policies, and so does the table's owner unless the table
says `FORCE ROW LEVEL SECURITY`.

Every role that needs the table needs a policy:

```sql
CREATE POLICY api_all ON consumers TO recharge_api USING (true) WITH CHECK (true);
```
:::

:::step{type=predict title="Guess first"}
:::question
The auditor has `pg_read_all_data`. After you enable RLS on consumers, how many consumers does the auditor see?
:::
- [ ] 50,000: pg_read_all_data reads everything
- [x] 0: pg_read_all_data grants the privilege to read the table, and RLS still applies; no policy names the auditor
- [ ] An error
:::explain
Captured: `auditor_sees_consumers: 0`. Privileges (gate 3) and policies (gate 4) are separate. The auditor needs a
read policy too, or the `BYPASSRLS` attribute, which only a superuser can give and which is best kept for very few
roles.
:::
:::

:::step{type=task task=row_security title="Your turn: each office sees its own" file="19-security/rls.sql" line="5-7"}
Turn on row-level security for `consumers` with the right policies.

Step by step, in `rls.sql`:

1. `ALTER TABLE consumers ENABLE ROW LEVEL SECURITY;`
2. The office policy: `CREATE POLICY own_circle ON consumers FOR SELECT TO circle_staff USING (circle_id = (SELECT
   circle_id FROM staff_circles WHERE role_name = current_user));`
3. A policy for the recharge API: `CREATE POLICY api_all ON consumers TO recharge_api USING (true) WITH CHECK (true);`
4. A read policy for the auditor: `CREATE POLICY auditor_all ON consumers FOR SELECT TO auditor USING (true);`
5. Run it, then `psql -f whoami.sql`. Its four answers, captured:

```text
 circle_satara   |  7414
 circle_kolhapur |  7599
 recharge_api    | 50000
 postgres        | 50000
```

The usual slip: **only the office policy.** The recharge API and the auditor see 0 consumers, and Check names whichever
it finds first.

Press **Check**.
:::

:::step{type=history title="Who may see what"}
:::timeline
- **2005** PostgreSQL 8.1 merges users and groups into roles.
- **2016** PostgreSQL 9.5 adds row-level security.
- **2017** PostgreSQL 10 adds SCRAM-SHA-256 passwords; 14 (2021) makes them the default, replacing MD5.
- **2021** PostgreSQL 14 adds pg_read_all_data and pg_write_all_data.
- **2023** PostgreSQL 16 lets a role with CREATEROLE manage only the roles it created, so day-to-day user administration no longer needs a superuser.
:::

Data protection laws, India's Digital Personal Data Protection Act of 2023 among them, ask for exactly what you built
tonight: access limited to what each person's job needs, enforced and auditable.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An application connects as a superuser "because it is simpler". What is the risk?
:::
- [ ] None, as long as the password is long
- [x] A bug or an injected query (Express course, chapter 11) can do anything: drop tables, read every row, run programs on the server
- [ ] Only slower queries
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
- [ ] Every consumer
- [x] Nothing: the subquery finds no circle for it, so the condition is never true
- [ ] An error
:::explain
`circle_id = NULL` is never true (SQL from zero, chapter 4). RLS fails closed: a mistake hides rows rather than showing
them. That is the right way round for personal data.
:::
:::

:::step{type=deep-dive title="Go deeper: more security tools"}
**Column privileges.** `GRANT SELECT (id, name, circle_id) ON consumers TO helpdesk;` hides the phone column entirely.

**Views with `security_barrier`** and **security definer functions** expose a computed answer without the underlying
table. A `SECURITY DEFINER` function runs with its owner's rights: set its `search_path` explicitly, or a caller can
trick it into running their own functions.

**Auditing.** `log_connections`, `log_disconnections`, and the `pgaudit` extension record who did what, for regulators.

**Encryption.** `ssl = on` with certificates encrypts connections; `hostssl` lines in pg_hba.conf require it. Data at
rest is encrypted by the disk or the cloud provider.

**Secrets in queries.** `pg_stat_statements` and the server log can contain query text: never put passwords or card
numbers in SQL text; pass them as parameters.
:::

:::step{type=recap}
You can now:

- explain roles, LOGIN, membership, and why applications and people never use a superuser;
- read pg_hba.conf rules and SCRAM authentication;
- grant privileges, and create a read-only role that covers future tables with pg_read_all_data;
- enable row-level security with policies, read the condition it adds to a plan, and remember that a role with no
  policy sees nothing.

Next, chapter 20: the capstone, a 2 a.m. incident that uses everything.
:::
