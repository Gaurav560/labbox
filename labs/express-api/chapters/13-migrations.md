:::step{type=story title="It works on my laptop"}
Keepers have asked for one more fact per hive: whether the queen is **marked**, carrying a small dot of paint on her
back so she can be found among thousands of workers (the colour even tells her age). That is one new column,
`queen_marked`, in `hives`.

Easy on one machine: type `ALTER TABLE hives ADD COLUMN ...` into psql, done. But Hivelog's database exists in more
than one place: on your laptop, on the cooperative's server, on a teammate's machine, and in the checks. Each one
needs exactly the same change, applied exactly once, in the right order with every other change. Typed by hand, one
of them is always forgotten, and then the code asks for a column that is not there.

The answer is to treat the database's **shape** as code: numbered SQL files kept with the project, and a small program
that applies the ones a database has not seen yet. They are called **migrations**.

:::mission
Write the migration runner, `migrate.js`, then add Hivelog's second migration: a `queen_marked` column.
:::
:::

:::step{type=concept title="Migrations: the schema as numbered files" file="13-migrations/migrations/001_create_tables.sql" line="1-12"}
Opening this chapter emptied the `hivelog` database: no tables at all (`psql -c '\dt'` says
`Did not find any tables.`). Everything will be rebuilt by migrations. Look at the folder:

```text
13-migrations/
  migrations/
    001_create_tables.sql     the four tables, exactly as chapter 11 had them
  migrate.js                  the runner (your task)
  seed.sql                    the starting records (npm run seed)
```

A **migration** is one SQL file that changes the schema from one version to the next. The rules that make them work:

| Rule | Why |
|---|---|
| **Numbered names** (`001_...`, `002_...`) | the runner applies them in name order, so the order is the same everywhere |
| **Applied once per database** | a table `schema_migrations` records each file's name when it is applied |
| **Each in a transaction** | a migration that fails half way leaves nothing behind (Postgres can roll back `CREATE` and `ALTER`) |
| **Never edited after it has run** | databases that already applied it would never see the edit; changes go in a new file |

`package.json` has two new scripts: `npm run migrate` runs `node migrate.js`, and `npm run seed` loads the starting
records with psql (`-o /dev/null` hides psql's own output).

**Check yourself:** a teammate's database has applied 001 and 002; yours only 001. What does the runner do on yours?
(It applies 002 and nothing else.)
:::

:::step{type=predict title="Guess first"}
:::question
The runner has applied 001. You then add a new column inside `001_create_tables.sql` and run `npm run migrate` again.
What happens?
:::
- [ ] The column is added
- [x] Nothing: 001 is already recorded in schema_migrations, so the runner skips it, and your change is never applied
- [ ] An error: the file changed
:::explain
The runner decides by name, not by content. Your database stays without the column while a fresh database would get
it: two databases with different shapes from the same code. That is why a migration is never edited after it runs.
:::
:::

:::step{type=task task=first_migration title="Your turn: the migration runner" file="13-migrations/migrate.js" line="9-18"}
Write `migrate()` in `migrate.js`. It gives back the names of the files it applied this time.

Step by step:

1. `await pool.query(...)` to create the record table if it is not there yet:
   `CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())`.
2. The names already applied: `const { rows } = await pool.query("SELECT name FROM schema_migrations");` and
   `const done = new Set(rows.map((r) => r.name));` (a `Set` answers "is it in there?" at once).
3. The files: `fs.readdirSync(DIR).filter((f) => f.endsWith(".sql")).sort()`. `readdirSync` lists a folder;
   `sort()` puts `001_` before `002_`.
4. For each file not in `done`: borrow a connection (`pool.connect()`), and inside `try`: `BEGIN`, run the file's text
   (`fs.readFileSync(path.join(DIR, file), "utf8")`), `INSERT INTO schema_migrations (name) VALUES ($1)` with the name,
   `COMMIT`, and push the name into an `applied` array. In `catch`: `ROLLBACK` and
   `throw new Error(`${file} failed: ${err.message}`)`. In `finally`: `release()`. Chapter 12's pattern, once per file.
5. `return applied;`
6. Run it twice, then load the records and start Hivelog:

```text
$ npm run migrate
> hivelog@1.0.0 migrate
> node migrate.js

applied: 001_create_tables.sql
$ npm run migrate
...
nothing to apply
$ npm run seed
$ psql -c 'SELECT * FROM schema_migrations'
         name          |          applied_at
-----------------------+-------------------------------
 001_create_tables.sql | 2026-11-29 10:59:03.190286+00
(1 row)
```

The bottom of `migrate.js` (already written) runs `migrate()` when you start the file directly, prints the result,
and calls `pool.end()`, which closes the pool's connections. Without it, the open connections would keep the program
running after its work is done.

The usual slip: **forgetting the `INSERT INTO schema_migrations`.** The first run works, but the second tries 001
again and stops: `001_create_tables.sql failed: relation "apiaries" already exists`. Check runs `migrate()` twice and
expects the second run to apply nothing.

Press **Check**. It runs your `migrate()` on an empty database of its own.
:::

:::step{type=try title="A migration that fails"}
Migrations fail too: a typo, a column that already exists. Here is a 002 with `boolen` instead of `boolean`, run on a
database that had applied 001:

```text
$ npm run migrate
002_add_queen_marked.sql failed: type "boolen" does not exist
$ psql -tAc 'SELECT name FROM schema_migrations'
001_create_tables.sql
```

Because each file runs inside its own transaction, the failed one left nothing behind: not half a change, and no
record in `schema_migrations`. Fix the file and run again:

```text
applied: 002_add_queen_marked.sql
```

Editing a migration is fine **until it has been applied somewhere**. This one never was.
:::

:::step{type=task task=add_column title="Your turn: migration 002" file="13-migrations/migrations/001_create_tables.sql" line="1-12"}
Add Hivelog's second migration: a column `queen_marked` in `hives`, a `boolean` that is never empty and starts as
`false` for every hive.

Step by step:

1. Create a new file in `migrations/`, named `002_add_queen_marked.sql` (any name that starts with `002_` and ends
   with `.sql` works).
2. Write one statement: `ALTER TABLE hives ADD COLUMN queen_marked boolean NOT NULL DEFAULT false;`. `DEFAULT false`
   matters: the table already has hives, and `NOT NULL` needs a value for each of them. With the default, Postgres
   fills `false` into every existing row.
3. `npm run migrate`: `applied: 002_add_queen_marked.sql`. Then `psql -c '\d hives'` lists it:

```text
 queen_marked | boolean      |           | not null | false
```

4. Run it once more: `nothing to apply`. Every other database will get exactly this change the next time its owner
   runs `npm run migrate`.

The usual slip: **adding the column to 001 instead.** It looks simpler, but your database, which already applied 001,
never gets the column (the guess above). Check compares your 001 with the original and asks for a new file.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does each migration run in its own transaction?
:::
- [ ] Postgres requires it
- [x] So a migration that fails half way leaves nothing behind, and is not recorded as applied
- [ ] To make it faster
:::explain
A half-applied migration is the worst state: neither the old shape nor the new one. Postgres can roll back almost
every schema change, which many other databases cannot.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You need to rename a column that the running code still reads. What is the safe way?
:::
- [ ] One migration that renames it, deployed whenever
- [x] Add the new column, make the code use it (and fill it), and remove the old one in a later migration
- [ ] Edit migration 001
:::explain
While a new version of the code rolls out, old and new copies run side by side. Changes that both can live with,
done in steps, avoid errors in between.
:::
:::

:::step{type=deep-dive title="Go deeper: migration tools, down migrations and big tables"}
**Tools.** Most teams use a ready-made runner that works like yours: node-pg-migrate, Knex migrations, Prisma Migrate
and Flyway (the Spring Boot course uses it) all keep a table of applied names and apply the rest in order. Writing
your own once shows that there is no magic.

**Down migrations.** Some tools pair each migration with an "undo" file. Many teams skip them: undoing a dropped column
cannot bring its data back, so they fix forward with a new migration instead.

**Big tables.** `ADD COLUMN ... DEFAULT false` is instant in modern Postgres, even on a huge table. Other changes are
not: adding an index locks the table while it builds unless you use `CREATE INDEX CONCURRENTLY`, which cannot run
inside a transaction. The Postgres on call course measures it.

**When to run them.** Usually once per deploy, before the new code starts, by a single process (two runners at once
could both try 003). Some runners take a Postgres advisory lock so only one can work at a time.
:::

:::step{type=recap}
You can now:

- explain migrations: numbered SQL files, applied once per database, in order, recorded in `schema_migrations`;
- write a runner that applies pending files, each in its own transaction, and skips the rest;
- add a column safely with `ALTER TABLE ... ADD COLUMN ... NOT NULL DEFAULT ...`;
- explain why a migration is never edited after it has run anywhere.

Next, chapter 14: static files, and a CSV download of the season's harvests.
:::
