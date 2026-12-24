:::step{type=story title="What happens to the shelf when the server restarts?"}
Every chapter so far kept the found items in a Python dictionary, in the server's memory. Save `main.py`, the server
restarts, and every item you logged is gone. Run two copies of Lostdesk to share the load, and each has its own,
different shelf. A real lost-property office cannot work like that.

Keeping data safely outside a program's memory is one of computing's oldest problems. In 1956 IBM shipped the first
hard disk drive, the IBM 350, as part of its RAMAC computer: fifty metal disks, each 24 inches across, holding five
million characters in all.

:::photo{src="/lesson-images/fastapi/ramac-disk.webp" alt="The IBM 350 disk unit behind glass in a museum: a tall stack of large metal platters in a cylindrical housing, with an access arm mechanism and wiring on its left" credit="ArnoldReinhold" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:IBM_350_RAMAC_disk_mechanism.agr.jpg"}
The disk mechanism of an IBM 350, at the Computer History Museum.
:::

Today Lostdesk moves its found items into a **database**: a file on disk, managed by a program built to store,
find and protect data, which every copy of the server can share.

:::mission
Save found items as rows in a SQLite database with SQLModel: `POST /items` adds a row, and `GET /items/{item_id}`
reads one back.
:::
:::

:::step{type=concept title="Tables, rows, and SQLite"}
A **relational database** keeps data in **tables**: a table has named **columns**, and each thing is one **row**.
Lostdesk's item table looks like this:

| id | title | station | status |
|---|---|---|---|
| 1 | red scarf | University | held |
| 2 | black umbrella | Riverside | held |

Programs talk to it in **SQL** (Structured Query Language): `INSERT INTO item ...` adds a row, `SELECT ... FROM item
WHERE id = 1` reads one.

Lostdesk uses **SQLite**, a database that lives in a single file (`lostdesk.db`) and runs inside your program, with no
separate server. D. Richard Hipp wrote it in 2000, and Python has it built in. Its own website calls it the most
widely deployed database in the world: it is inside every phone and every major browser. For learning, and for many
small real services, it is exactly right; chapter 21 shows how the same code points at a bigger database.
:::

:::step{type=concept title="SQLModel: one class, two jobs" file="12-database/main.py" line="9-22"}
Writing SQL by hand for every query is slow and easy to get wrong. **SQLModel**, written in 2021 by FastAPI's own
author, lets one Python class be a Pydantic model **and** a database table:

```python
class Item(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    station: str
    status: str = "held"
```

- `table=True` makes it a table, named `item`.
- `primary_key=True`: `id` is the row's unique number. It is `None` until the database chooses it, which is why its
  type is `int | None`.
- `index=True` asks the database to keep an **index** on `title`: a sorted lookup list, so searching by title does
  not mean reading every row.
- `status` has a default: new rows start as `"held"`.

`ItemCreate`, just above it, is the input model: what staff may send (a title of 3 to 60 characters and a station).
It is a plain `SQLModel` without `table=True`, so it is only a Pydantic model. Under the hood SQLModel uses
**SQLAlchemy**, Python's best-known database toolkit, first released in 2006.
:::

:::step{type=concept title="The engine, the session, and yield" file="12-database/main.py" line="25-33"}
Three pieces connect Lostdesk to the file:

```python
engine = create_engine("sqlite:///lostdesk.db", connect_args={"check_same_thread": False})


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
```

- The **engine** knows where the database is: `sqlite:///lostdesk.db` means "the SQLite file lostdesk.db, in the
  folder the server runs in". One engine for the whole app.
- A **session** is one conversation with the database: you add and change objects in it, then `commit` to save them
  all at once.
- `get_session` is a dependency (chapter 11) with `yield` instead of `return`. FastAPI runs it up to the `yield`,
  hands the session to the route, and after the response has been sent, runs the rest: the `with` block ends and
  the session is closed. Every request gets its own session, and none is ever left open.

:::diagram{name="fastapi-session"}
Each request gets a session from get_session; the code after yield closes it once the answer has gone.
:::

(`check_same_thread: False` lets SQLite be used from the different threads FastAPI may run your routes in; the docs'
SQL tutorial uses the same line.)
:::

:::step{type=concept title="Creating the tables at start-up" file="12-database/main.py" line="36-42"}
A new database file is empty: no tables. Someone has to say `CREATE TABLE` once. Lostdesk does it when the server
starts, in a **lifespan** function:

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)  # create the tables, once, when the server starts
    yield


app = FastAPI(lifespan=lifespan)
```

Code before `yield` runs at start-up; code after it would run at shutdown. The decorator above it, `@asynccontextmanager`,
is from Python's own `contextlib`: it makes one thing of the two halves, so that FastAPI can run the first half, serve
requests, and run the second half at the end. You do not write these lines from memory; people copy them from project to
project. `create_all` creates every table class it knows about, and skips tables that already exist.

There is a newer way to say the same. Since version 0.166 (9 December 2026), a dependency can live as long as the whole
app, and FastAPI's SQL tutorial now creates its tables like this:

```python
def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


app = FastAPI(dependencies=[Depends(create_db_and_tables, scope="lifespan")])
```

We tried it with Lostdesk, and it does the same job. This course keeps the `lifespan` function: it is still supported,
and it is what you will meet in most FastAPI projects, because it has been there since 2023. In older code you may also
see `@app.on_event("startup")`. That one is deprecated: it still works, but new code should not use it.
:::

:::step{type=try title="An empty table in a real file" file="12-database/main.py" line="25-47"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/12-database && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

`GET /items` is already in the file. It asks the database for every row; chapter 13 takes its line of code apart. In the
second terminal, call it, and look for the database file:

```bash run
curl -s localhost:8000/items; echo
ls -l /workspace/12-database/lostdesk.db
```

```text
[]
-rw-r--r-- 1 learner learner 12288 Dec 23 21:55 /workspace/12-database/lostdesk.db
```

No items yet, but a real file of 12,288 bytes. Nobody made it by hand: the lifespan function created it, with one empty
table inside.
:::

:::step{type=example title="Worked example: saving a report, with its SQL" file="12-database/save_report.py" line="31-38"}
Saving a row always follows the same four steps. `save_report.py` does them once for another table, the reports of
passengers, without a server:

```python
with Session(engine) as session:
    row = Report.model_validate(report)  # 1. from the input model to a table row
    session.add(row)                     # 2. put it into the session
    session.commit()                     # 3. save it: INSERT, then COMMIT
    session.refresh(row)                 # 4. read it back, with the id the database chose
```

SQLModel writes the SQL for you, but it is not magic. This script prints every statement that the engine sends:

```bash run
cd /workspace/12-database && python3 save_report.py
```

It begins with two questions, whether the table is there already. We left them out here, and the short lines `[no key ...]`
too. Then:

```text
CREATE TABLE report (
	id INTEGER NOT NULL,
	title VARCHAR NOT NULL,
	contact VARCHAR NOT NULL,
	PRIMARY KEY (id)
)
   CREATE INDEX ix_report_title ON report (title)
   COMMIT
--- before the commit, the id is None
   BEGIN (implicit)
   INSERT INTO report (title, contact) VALUES (?, ?)
   [generated in 0.00013s] ('grey laptop bag', '98200 11111')
   COMMIT
   BEGIN (implicit)
   SELECT report.id, report.title, report.contact
FROM report
WHERE report.id = ?
   [generated in 0.00020s] (1,)
--- after the refresh, the id is 1
   ROLLBACK
```

Read it from the top: the table, its index on `title`, and then the row. The values travel separately, in place of the
`?` marks, so a title can never be mistaken for SQL. After the commit, `session.refresh` runs a `SELECT` to read back
the `id` that SQLite chose.

Do not let the last line worry you. `ROLLBACK` takes back what was not committed yet, and here there is nothing of that
kind: your row was saved by the `COMMIT` further up. After that the session only read, and when the `with` block ends,
SQLAlchemy closes this reading with a `ROLLBACK`.

Run the script a second time. There is no `CREATE TABLE` any more, and the id is 2: the first report is still in the
file `reports.db`.

Your own app can print its SQL too, with `create_engine(..., echo=True)`. It is very talkative, so take it out again
when you have seen enough.
:::

:::step{type=predict title="Guess first"}
:::question
You log a red scarf, then save `main.py` so the server restarts. What does `GET /items` show?
:::
- [x] The red scarf: it is in `lostdesk.db`
- [ ] An empty list: a restart wipes everything
- [ ] An error: the table `item` exists already
:::explain
The row is in the file, not in the program's memory. The lifespan's `create_all` skips the existing table, and the
data is still there.
:::
:::

:::step{type=task task=create_found title="Your turn: save a row" file="12-database/main.py" line="50-51"}
Add `POST /items`: it takes an `ItemCreate`, saves it as an `Item` row, and gives back the row with its new id and
status 201. The session comes in as a parameter, as in `list_items`. When it works:

```bash run
curl -s -w "  %{http_code}\n" --json '{"title": "red scarf", "station": "University"}' localhost:8000/items
```

```text
{"title":"red scarf","station":"University","status":"held","id":1}  201
```

Your keys may stand in another order, even from one start of the server to the next: SQLModel does not promise one. JSON
objects have no meaningful order, so clients never rely on it. And your id grows with every `POST`, because the file
keeps them all.

Now the point of the whole chapter. Stop the server with **Ctrl + C**, start it again, and ask for all items:

```bash run
curl -s localhost:8000/items; echo
```

```text
[{"title":"red scarf","station":"University","status":"held","id":1}]
```

The scarf survived. Then press **Check**. The check also opens `lostdesk.db` and looks for your row.

Two usual slips, both tried:

- No `session.commit()`. Nothing is saved, and `session.refresh` then has nothing in the database to read back. The
  client gets 500, and the terminal ends with `sqlalchemy.exc.InvalidRequestError: Instance '<Item at 0x79f763bd23f0>' is
  not persistent within this Session`. "Not persistent" means "not saved in the database". (The `0x...` number is a
  memory address and differs every run.)
- No `session.refresh(...)`. This one is quieter. The row is saved, but the answer is an empty object, `{}`: after a
  commit, the object forgets its values until they are read again.
:::

:::step{type=task task=read_found title="Your turn: read a row" file="12-database/main.py" line="54"}
Add `GET /items/{item_id}`: it gives back one row, or 404 when there is no row with that id.

To find one row by its primary key, a session has the method `get`. It takes the table's class and the id, and gives
the row, or `None`: `session.get(Report, 1)` would give the first report of the last example. When yours works:

```bash run
curl -s -w "  %{http_code}\n" localhost:8000/items/1
curl -s -w "  %{http_code}\n" localhost:8000/items/999
```

```text
{"title":"red scarf","station":"University","status":"held","id":1}  200
{"detail":"No item with that id"}  404
```

Then press **Check**.
:::

:::step{type=try title="When the table has to change" file="12-database/try_migration.py" line="16-39"}
Next month the counter asks for one thing more: on which shelf does an item lie? In Python that is one line in the class:

```python
    shelf: str | None = None
```

But the class is only one half. The other half is the table in the file, and it was made before anybody thought of shelves.
What happens when the two no longer fit? Make a guess, and then run `try_migration.py`. It has last month's table, with the
red scarf in it, and today's class:

```bash run
cd /workspace/12-database && python3 try_migration.py
```

```text
after create_all:
   OperationalError: no such column: item.shelf
after ALTER TABLE:
   [Item(title='red scarf', shelf=None, id=1)]
```

The first half is the trap. `create_all` makes the tables that are missing. A table that exists stays as it is, so the new
column never comes. And now every question about items fails, because SQLModel asks for all the columns of the class. In an
app, every one of these routes would answer 500.

The second half is the cure, one line of SQL. It changes the table and leaves its rows alone. The scarf is still there, and
its shelf is `None`, because nobody ever wrote it down:

```sql
ALTER TABLE item ADD COLUMN shelf VARCHAR
```

A change like this is called a **migration**. You could type it by hand, once. But your colleagues have databases too, and so
have the test server and the real one. Each of them needs every change, in the right order, and only once. So projects keep
their migrations as small files, next to the code. For SQLModel, the tool is **Alembic**. It compares your classes with the
database, and writes the file for you.

Alembic is not installed in this course's machine. This is for **your own computer**, in the folder of your project (the "Go
deeper" of chapter 1 makes one):

```bash
pip install alembic
alembic init migrations
```

The second command makes the file `alembic.ini` and the folder `migrations`. Tell them three things, once:

- In `alembic.ini`, where the database is: `sqlalchemy.url = sqlite:///lostdesk.db`
- In `migrations/env.py`, which classes are yours. In place of the line `target_metadata = None`, write:

  ```python
  import main
  from sqlmodel import SQLModel
  target_metadata = SQLModel.metadata
  ```

- In `migrations/script.py.mako`, the pattern for new files, add `import sqlmodel` below `import sqlalchemy as sa`.

From then on, every change of a class is followed by two commands. The first writes the migration, the second runs all those
that this database has not seen yet:

```bash
alembic revision --autogenerate -m "add shelf"
alembic upgrade head
```

We did this with the finished Lostdesk of this chapter and Alembic 1.20.1. The first command said `Detected added column
'item.shelf'`, and this is the heart of the file that it wrote:

```python
def upgrade() -> None:
    op.add_column('item', sa.Column('shelf', sqlmodel.sql.sqltypes.AutoString(), nullable=True))


def downgrade() -> None:
    op.drop_column('item', 'shelf')
```

- **Read the file before you run it.** When you rename a column, Alembic sees one column gone and another one new. It would
  drop the old one, with everything in it.
- **Alembic remembers.** A small table in your database, `alembic_version`, holds the number of its last migration. So
  nothing runs twice.
- **Begin early.** With a new, empty database, the first migration creates all your tables. Then `create_all` can go.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why is `id` typed `int | None` in the table model?
:::
- [ ] Because some found items never get an id
- [ ] Because a client may send `null` for it
- [x] Because the database chooses it later
:::explain
A new `Item` object has no id yet, so it is `None`. After `commit` and `refresh`, it holds the number SQLite gave the
row. Every row in the table has one.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
When does the code after `yield` in `get_session` run?
:::
- [x] After the response has been sent
- [ ] Before the route, to get ready for it
- [ ] When the server stops, for all sessions at once
:::explain
A dependency with `yield` wraps the request: set-up before, clean-up after.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `session.commit()` do?
:::
- [ ] It reads the row back, with its new id
- [ ] It closes the session for good
- [x] It saves what was added to the session
:::explain
Until the commit, nothing is written to the file. `refresh` reads back; the end of the `with` block closes.
:::
:::

:::step{type=deep-dive title="Go deeper: columns that must be filled, and other databases"}
**A new column that must not be empty.** `shelf: str | None` was the easy case. With `shelf: str`, the old rows are a
problem: what stands in their new column? SQLite refuses the change, `Cannot add a NOT NULL column with default value NULL`.
Give the database a value for them, and it works: `ALTER TABLE item ADD COLUMN shelf VARCHAR NOT NULL DEFAULT 'unsorted'`. In
an Alembic migration, this is `server_default="unsorted"` in the `sa.Column(...)`.

**Other databases.** The engine's URL decides the database. `postgresql://user:password@host/lostdesk` points the same
models and the same queries at PostgreSQL, the usual choice when many servers share one database. Two more things have
to change: Python needs a driver for it (`pip install "psycopg[binary]"`), and `connect_args` must go, because
`check_same_thread` is an option of SQLite and PostgreSQL refuses it. Chapter 21 does this move properly.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Describe a relational database: tables, columns, rows, a primary key and an index, spoken to in SQL.
- Write a SQLModel table model, and keep a separate input model for what clients send.
- Open one session per request with a `yield` dependency, and create tables in a `lifespan` function.
- Save a row (`add`, `commit`, `refresh`), read one (`session.get`), and see the SQL with `echo=True`.
- Say why `create_all` never changes a table that exists, and change it with a migration.

:::photo{src="/lesson-images/fastapi/fa-12-sketch.webp" alt="Sketchnote: A real database. A relational database keeps data in tables of rows. SQLModel makes one class both a model and a table. Flow: the input model, model_validate makes a row, session.add, session.commit saves it, session.refresh reads the id. Remember: The engine knows where the database is; get_session yields one session per request; The lifespan creates the tables at start-up; session.get finds a row by its primary key." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 13: the full set of create, read, update and delete, and searching with SQL.
:::
