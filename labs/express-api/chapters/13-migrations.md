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
Opening this chapter emptied the `hivelog` database:

```bash run
psql -c '\dt'
```

```text
Did not find any tables.
```

Everything will be rebuilt by migrations. (If Hivelog from chapter 12 still runs in the first terminal, stop it with
**Ctrl + C**: its tables are gone.) Look at the folder:

```text
13-migrations/
  migrations/
    001_create_tables.sql     apiaries, hives, inspections and harvests, as you know them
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

A runner has to look into a folder and read files. Node's `fs` module does both. Here is a small program that reports the
size of every route file it has not seen before:

```js
const fs = require("node:fs");
const path = require("node:path");

const names = fs.readdirSync("routes").filter((n) => n.endsWith(".js")).sort();
const known = new Set(["apiaries.js", "hives.js"]);

for (const name of names) {
  if (known.has(name)) continue; // skip the ones we have seen
  const text = fs.readFileSync(path.join("routes", name), "utf8");
  console.log(name, text.length, "characters");
}
```

- `readdirSync` gives the names in a folder, as an array. `sort()` puts them in the order of their names.
- A `Set` is a collection without doubles, and `has` answers "is it in there?" at once.
- `path.join` builds the path of a file, and `readFileSync(..., "utf8")` gives its whole text.

Run in `13-migrations`, it printed:

```text
harvests.js 1835 characters
inspections.js 1004 characters
```

**Check yourself:** a teammate's database has applied 001 and 002; yours only 001. What does the runner do on yours?
(It applies 002 and nothing else.)
:::

:::step{type=predict title="Guess first"}
:::question
The runner has applied 001. You then add a new column inside `001_create_tables.sql` and run `npm run migrate` again.
What happens?
:::
- [ ] The column is added, because the file has changed
- [ ] An error, because the file no longer fits its record
- [x] Nothing, because the name of 001 already stands in `schema_migrations`
:::explain
The runner decides by name, not by content, so it skips 001. Your database stays without the column while a fresh
database would get it: two databases with different shapes from the same code. That is why a migration is never edited
after it runs.
:::
:::

:::step{type=task task=first_migration title="Your turn: the migration runner" file="13-migrations/migrate.js" line="9-17"}
Write `migrate()` in `migrate.js`. It applies the files this database has not seen yet, and gives back their names as an
array, which is empty when there was nothing to do.

- **The record.** A table `schema_migrations` with two columns: `name` (text, the primary key) and `applied_at` (a
  `timestamptz` that is never empty and fills itself with `now()`). The runner makes it when it is not there yet;
  `CREATE TABLE IF NOT EXISTS` does nothing when it is.
- **What is pending.** Every file in `DIR` that ends with `.sql` and whose name is not in that table, in the order of the
  names.
- **One transaction per file.** The file's SQL and the INSERT of its name into `schema_migrations` happen together or not
  at all. That is chapter 12's pattern, once for each file: one connection, `BEGIN`, both statements, `COMMIT`.
  (`client.query` can run the whole text of a file, also when it holds several statements.)
- **A failure stops the runner.** Undo the file, give the connection back, and throw an error whose message starts with the
  name of the file and says what Postgres said: `<file> failed: <message>`.

Save, and run it:

```bash run
cd /workspace/13-migrations && npm run migrate
```

```text
> hivelog@1.0.0 migrate
> node migrate.js

applied: 001_create_tables.sql
```

The two lines that start with `>` come from npm, as in chapter 3: the name of the script and its command. The outputs
below leave them out.

Run it a second time:

```bash run
npm run migrate
```

```text
nothing to apply
```

Now load the records, look into the runner's own table, and start Hivelog in the first terminal:

```bash run
npm run seed
psql -c 'SELECT * FROM schema_migrations'
```

```text
         name          |          applied_at
-----------------------+-------------------------------
 001_create_tables.sql | 2026-12-23 21:20:39.930452+00
(1 row)
```

```bash run
cd /workspace/13-migrations && npm run dev
```

```bash run
curl localhost:3000/hives/3
```

Hivelog answers with hive 3, from tables your own program has made.

The bottom of `migrate.js` (already written) runs `migrate()` when you start the file directly, prints the result,
and calls `pool.end()`, which closes the pool's connections. Without it, the open connections would keep the program
running after its work is done.

The usual slips (to start over with an empty database, run `bash /lab/setup/migrations.sh`):

- **Forgetting to record the name.** The first run works, but the second tries 001 again and stops:
  `001_create_tables.sql failed: relation "apiaries" already exists`. Check runs `migrate()` twice and expects the second
  run to apply nothing.
- **No `release()`.** The runner prints `applied: 001_create_tables.sql` and then never ends, because `pool.end()` waits for
  the connection that was not given back. **Ctrl + C** stops it.

Press **Check**. It runs your `migrate()` on an empty database of its own, and then on copies with more files in the folder:
a broken migration with a good one behind it, a text file that is no migration at all, and a `002` that arrives when `003`
has already run.
:::

:::step{type=try title="A migration that fails"}
Migrations fail too: a typo, a column that already exists. Make one that fails on purpose. This command writes a new file
with `textt` instead of `text`, and runs the runner (in the second terminal):

```bash run
cd /workspace/13-migrations && echo 'ALTER TABLE hives ADD COLUMN paint_colour textt;' > migrations/900_paint_colour.sql && npm run migrate
```

```text
900_paint_colour.sql failed: type "textt" does not exist
```

Which migrations does the database know now?

```bash run
psql -tAc 'SELECT name FROM schema_migrations'
```

```text
001_create_tables.sql
```

Because each file runs inside its own transaction, the failed one left nothing behind: not half a change, and no
record in `schema_migrations`. You could correct the file and run again. Editing a migration is fine **until it has been
applied somewhere**, and this one never was. For the same reason you may simply delete it. Do that now, or it will stop
every later run:

```bash run
rm /workspace/13-migrations/migrations/900_paint_colour.sql
```
:::

:::step{type=task task=add_column title="Your turn: migration 002" file="13-migrations/migrations/001_create_tables.sql" line="1-12"}
Add Hivelog's second migration: a column `queen_marked` in `hives`, a `boolean` that is never empty and starts as
`false` for every hive.

Create a new file in `migrations/`, named `002_add_queen_marked.sql` (any name that starts with `002_` and ends with
`.sql` works). In the editor, click the folder `migrations` in the list of files, and then the button **New file** above
the list (a page with a plus). The file holds one statement. The broken file of the step before has the right shape for
adding a column, and yours needs two more parts after the type: a rule against empty values, and a default.

The default matters. The table already has hives, and "never empty" needs a value for each of them. With a default,
Postgres fills it into every row that is there. Without one it refuses:
`column "queen_marked" of relation "hives" contains null values`.

Apply it, in the second terminal:

```bash run
cd /workspace/13-migrations && npm run migrate
```

```text
applied: 002_add_queen_marked.sql
```

```bash run
psql -c '\d hives'
```

```text
...
 queen_marked | boolean      |           | not null | false
...
```

Run `npm run migrate` once more, and it says `nothing to apply`. Every other database will get exactly this change the next
time its owner runs the same command.

The usual slip: **adding the column to 001 instead.** It looks simpler, but your database, which already applied 001,
never gets the column (the guess above). Check compares your 001 with the original and asks for a new file.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does each migration run in its own transaction?
:::
- [x] So that a failed one leaves nothing behind, neither a table nor its own record
- [ ] So that two migrations can run at the same time
- [ ] Because Postgres allows a `CREATE TABLE` only inside a transaction
:::explain
A half-applied migration is the worst state: neither the old shape nor the new one. Postgres can roll back almost
every schema change, which many other databases cannot.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You need to rename a column that the running code still reads. What is the safe way?
:::
- [ ] Rename it in one migration, and run that when few people use the app
- [x] Add the new column, move the code over, drop the old one later
- [ ] Change the name in migration 001, so that it is right from the start
:::explain
The old column goes in a later migration, when no running code reads it any more. While a new version of the code rolls
out, old and new copies run side by side. Changes that both can live with, done in steps, avoid errors in between.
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
