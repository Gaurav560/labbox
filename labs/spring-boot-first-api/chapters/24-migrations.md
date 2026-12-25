:::step{type=story title="The database outlives the app"}
Until now, Hibernate created the tables every time the app started (`ddl-auto=create-drop`) and threw them
away when it stopped. Perfect for learning. Impossible in real life: the production database holds every
customer, every order, every product the shop has ever had. It lives for years, through hundreds of versions
of your app.

So how does the database change when the app changes? Version 12 of the Shop API adds a `category` to
products. The production database's `product` table has no such column, and it is full of real data that must
not be lost. Someone has to run `ALTER TABLE` (the SQL command that changes an existing table's structure), exactly once,
on every database (your laptop, the test server,
production), in the right order, and remember that it was done.

That someone is a **migration tool**. In this chapter you use the most common one in the Java world,
**Flyway**, and change a live schema the way professional teams do.

:::mission
Add a category column with a Flyway migration, then fill in the categories with a second one.
:::
:::

:::step{type=concept title="Migrations: the schema has a history, like your code"}
The idea is simple and powerful: every change to the database structure is a small **SQL script**, numbered in
order, stored **with your code**:

```text
src/main/resources/db/migration/
  V1__create_product.sql      the first version of the schema
  V2__add_category.sql        version 2: add a column
  V3__set_categories.sql      version 3: fill it in
```

At start-up, Flyway looks at the database and asks: "which of these scripts have already run here?" It runs
**only the new ones**, **in version order**, and records each one in a table it manages,
`flyway_schema_history`. Next start-up, nothing to do. On a brand new database, it runs all of them, from V1,
and ends up with exactly the same schema as everywhere else.

:::diagram{name="flyway-versions"}
Each file runs once, in version order, on every database.
:::

So the schema gets a history, just like your code in git: you can see every change, who made it (git blame on
the file), and every environment is guaranteed to have the same structure.
:::

:::step{type=concept title="The rules of a migration file"}
Flyway is strict about names, and for good reasons:

- **The name** is `V<version>__<description>.sql`: a capital **V**, the version number, **two** underscores,
  then a description with underscores for spaces. `V2__add_category.sql` is version 2, "add category".
  With a single underscore, or a lower-case `v`, Flyway does not run the file, and only a quiet line in the log says so.
- **Never edit a migration that has run.** Flyway stores a **checksum** of each applied script (a number computed
  from the file's exact contents; change one character and the number changes). If you change
  `V1__create_product.sql` after it ran, the next start-up **fails** (we tried it on a database that is kept in a file:
  `Migration checksum mismatch for migration version 1`): the file no longer describes what was actually done. To change
  something, you always add a **new** version.
- **Versions only go forward.** You fix a mistake in V2 with a V3, not by rewriting V2.

These rules feel strict at first. They are what makes it safe to run the same scripts, months apart, on
databases full of real data.
:::

:::step{type=concept title="Hibernate stops creating tables: ddl-auto=validate" file="24-migrations/src/main/resources/application.properties" line="1-4"}
With Flyway in charge of the schema, Hibernate must stop creating tables. Look at this project's settings, on the
right:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

**`validate`** means: Hibernate does not create or change anything; it only **checks** at start-up that the
tables match the entities. If an entity has a field whose column is missing, the app refuses to start. That is a
safety check: you find out on deploy, not when the first customer opens a product page.

Adding Flyway to a Spring Boot project is one dependency, **`spring-boot-starter-flyway`** (it is in this project's
`pom.xml`). It brings Flyway itself, and Spring Boot then runs the migrations from `db/migration` automatically at start-up,
before Hibernate validates. (Older projects name the library itself, `org.flywaydb:flyway-core`. Since Spring Boot 4 that
alone is not enough: Flyway is there, but nobody starts it. PostgreSQL and most other databases also need a small module of
Flyway's own, such as `flyway-database-postgresql`.)

The project already has `V1__create_product.sql`, which creates the table and inserts three products (in real
life, data like that often comes from the app, but a migration can insert rows too).
:::

:::step{type=try title="The entity is ahead of the database" file="24-migrations/src/main/java/com/shop/product/Product.java" line="21"}
The `Product` entity, on the right, has a new field: `category`. Version 12 of the app wants it. The database
(made by V1) does not have that column. Build the app and start it in Terminal 1:

```bash run
cd /workspace/24-migrations && mvn -q -o package -DskipTests && java -jar target/migrations.jar
```

It refuses to start. The last line that begins with `Caused by:` says why:

```text
Caused by: org.hibernate.tool.schema.spi.SchemaManagementException: Schema validation: missing column [category] in table [product]
```

That is `validate` doing its job: the code and the database disagree, and it would be wrong to start. Now go up to
the beginning of the log, to Flyway's own lines. These three are among them (we left out the first half of each line, with the
time and the name of the logger):

```text
Successfully validated 1 migration (execution time 00:00.008s)
Migrating schema "PUBLIC" to version "1 - create product"
Successfully applied 1 migration to schema "PUBLIC", now at version v1 (execution time 00:00.004s)
```

(`PUBLIC` is H2's default **schema**: a named group of tables inside one database. There is also a warning that this H2 is
newer than the version Flyway has been verified with. It works; you can ignore it here.)

Flyway ran V1. Now you need a V2.
:::

:::step{type=example title="Worked example: a migration that adds a column"}
Here is a migration that adds a `phone` column to an existing `customer` table full of real customers:

```sql
-- V7__add_customer_phone.sql
-- Customers gain a phone number. Existing customers have none yet.
ALTER TABLE customer ADD COLUMN phone VARCHAR(15);
```

And one that adds a **required** column. Existing rows need *some* value, or the `NOT NULL` rule would be broken
the moment the column appears, so you give a **default**:

```sql
-- V8__add_customer_tier.sql
ALTER TABLE customer ADD COLUMN tier VARCHAR(20) DEFAULT 'regular' NOT NULL;
```

Every existing customer gets `regular`; new ones can be given anything. A comment at the top, saying *why*, is a
gift to whoever reads the history next year.
:::

:::step{type=task task=add_category_column title="Your turn: V2 adds the category column"}
Create **`src/main/resources/db/migration/V2__add_category.sql`** (next to V1) that adds to `product` a column
**`category`**: `VARCHAR(40)`, **not null**, with the **default** `'other'`.

(To make a new file, choose the folder `migration` in the list of files, press the button for a new file, and type its name.)
Mind the name: capital `V`, `2`, **two underscores**.

Build and start again in Terminal 1. The word `clean` is new: it empties the folder `target/` first, so that a file you
renamed or deleted does not live on in there.

```bash run
cd /workspace/24-migrations && mvn -q -o clean package -DskipTests && java -jar target/migrations.jar
```

Flyway's lines now say:

```text
Migrating schema "PUBLIC" to version "1 - create product"
Migrating schema "PUBLIC" to version "2 - add category"
Successfully applied 2 migrations to schema "PUBLIC", now at version v2 (execution time 00:00.018s)
```

(Flyway runs V1 again because this lab's H2 database lives in memory and starts empty each time. On a real
database it would run only V2.) And the app starts. Ask for the products in the second terminal:

```bash run
curl localhost:8080/products
```

```text
[{"name":"Mango kulfi","pricePaise":2000,"category":"other","sku":"KUL-1","id":1},{"name":"Fruit custard","pricePaise":3000,"category":"other","sku":"CUS-1","id":2},{"name":"Samosa","pricePaise":1800,"category":"other","sku":"SAM-1","id":3}]
```

Press **Check**.

Usual slips:

- One underscore, `V2_add_category.sql`. The app still says `missing column [category]`, because Flyway did not run the file.
- `NOT NULL` without the default. The three products that are there already would have no category, so the database refuses:
  `NULL not allowed for column "CATEGORY"`.
- A renamed file, built without `clean`. The old name is still in `target/`, and Flyway stops with
  `Found more than one migration with version 2`. We fell into exactly this ourselves.
:::

:::step{type=concept title="Data migrations"}
A migration does not have to change the structure. It can change **data** too. Now that every product has
the category `other`, someone has to sort them: the kulfis and custards are sweets, the samosa is a snack.

That is also a migration, with the next version number, so it runs exactly once on every database, after the
column exists. For the customers from the example it could look like this:

```sql
-- V9__tier_for_big_spenders.sql
UPDATE customer SET tier = 'gold' WHERE total_spent_paise > 5000000;
```

Why not run that `UPDATE` by hand on production? Because then the test server, every developer's laptop and the
next new environment would *not* have it. Anything the database needs, it gets through a migration.
:::

:::step{type=task task=set_categories title="Your turn: V3 sets the categories"}
Create **`V3__set_categories.sql`**: the two sweets, **KUL-1** and **CUS-1**, get the category **`sweets`**,
and **SAM-1** gets **`snacks`**. (Use `UPDATE ... SET ... WHERE sku ...`; `WHERE sku IN ('A', 'B')` matches
several values.)

Build and start again in Terminal 1:

```bash run
cd /workspace/24-migrations && mvn -q -o clean package -DskipTests && java -jar target/migrations.jar
```

Flyway now migrates to version 3. Look at the products in the second terminal:

```bash run
curl localhost:8080/products
```

```text
[{"name":"Mango kulfi","pricePaise":2000,"category":"sweets","sku":"KUL-1","id":1},{"name":"Fruit custard","pricePaise":3000,"category":"sweets","sku":"CUS-1","id":2},{"name":"Samosa","pricePaise":1800,"category":"snacks","sku":"SAM-1","id":3}]
```

Press **Check**.

Usual slips: double quotes around the values (in SQL, `"KUL-1"` means a *column* called KUL-1, so the app stops with
`Column "KUL-1" not found`, or with `Column "sweets" not found`; a text stands in single quotes: `'sweets'`), or editing V2 to
set the categories instead of adding V3.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
You notice a typo in V2__add_category.sql, which has already run on production. What do you do?
:::
- [ ] Correct V2, and start the app again
- [ ] Delete the table `flyway_schema_history`
- [x] Leave V2, and correct it in a V4
:::explain
Editing an applied migration breaks its checksum, and the next start-up fails. History only moves forward: a
new version fixes it, on every database.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A file is named `V4_add_index.sql` (one underscore). What happens?
:::
- [ ] Flyway runs it as version 4, like any other file
- [x] Flyway does not run it, and only one line in the log says so
- [ ] The app stops and shows the wrong name
:::explain
The separator is two underscores. With one, the name does not match Flyway's pattern. We tried it with V2 named
`V2_add_category.sql`. Flyway ran V1, skipped V2, and then V3 failed, because the column V2 should have added was not there.
Between the other log lines stood: `1 SQL migrations were detected but not run because they did not follow the filename
convention.` In your own projects, set `spring.flyway.validate-migration-naming=true`. Then the app stops at once and names
the file.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
With `ddl-auto=validate`, an entity has a column the table lacks. What happens?
:::
- [x] The app refuses to start
- [ ] Hibernate adds the missing column
- [ ] The app starts, and the field is always `null`
:::explain
`validate` only checks. It never changes the schema; that is Flyway's job. A mismatch stops the start-up, so it is
found on deploy, not by a customer.
:::
:::

:::step{type=deep-dive title="Go deeper: production migrations"}
**Big tables.** On a table with millions of rows, some `ALTER TABLE`s lock it for minutes. Teams then split a
change into small, safe steps across several releases (add a nullable column, backfill in batches, then add the
constraint).

**Backward compatible changes.** While a new version is being deployed, old and new copies of the app run side by
side against the same database. So a migration must not break the old version: add before you remove, rename in
two steps (add the new column, copy, switch the code, drop the old one later).

**Liquibase** is the other common migration tool, with changes described in XML, YAML or SQL. The ideas are the
same.

**Undo.** Flyway's free edition has no automatic "down" migrations, on purpose: in production you fix forward with
a new version, which is tested like any other change.
:::

:::step{type=recap title="What you can do now"}
You can now change a database that holds real data, safely:

- A **migration tool** (Flyway) runs numbered SQL scripts from `db/migration` in version order, **once each**, and
  records them in `flyway_schema_history`. Every environment ends up identical.
- Names: **`V<version>__<description>.sql`** (capital V, two underscores). Another name is not run
  (`spring.flyway.validate-migration-naming=true` turns that into an error). Never edit an applied migration; fix forward
  with a new version.
- **`ddl-auto=validate`**: Hibernate only checks that tables match entities; Flyway owns the schema.
- New required columns need a **default** for existing rows; **data** changes are migrations too.

:::photo{src="/lesson-images/spring/spring-24-notes.webp" alt="Sketchnote: Migrations with Flyway. Every database change is a numbered SQL file, run once, in order, on every database. Flow: V1, V2, V3, recorded in flyway_schema_history. Remember: the name is V, the version, two underscores, a description; never edit an applied migration; ddl-auto=validate only checks; a new required column on a table with rows needs a default." ai="true"}
One page of notes for this chapter.
:::

That completes Part 3: the Shop API has a real, evolving database. Part 4 makes it production-ready, starting
with chapter 25: writing your own tests.
:::
