:::step{type=story title="When one file is not enough"}
Chapter 13's `main.py` is about a hundred lines, and it only knows about items. Add reports, claims, users, photos
and live updates, and it would pass a thousand. Two people changing it at once would trip over each other, and
finding the route you want would mean scrolling for a long time.

Most real FastAPI services are split up in the same way: one file for the models, one for the database, and a **router**
for each subject, with a short `main.py` that puts the pieces together. FastAPI's docs call it "Bigger Applications".
Today Lostdesk becomes a package.

:::mission
Move the report routes into their own router file with the prefix `/reports` and the tag `reports`, give the API a name, a
version and a one-line summary, and then change a table that a month of work is in, without losing a row.
:::
:::

:::step{type=concept title="The new shape of Lostdesk" file="14-bigger-app/app/main.py" line="1-21"}
This chapter's folder holds a **package** called `app`: a folder of Python files with an `__init__.py` in it (an
empty file that marks the folder as a package):

```text
14-bigger-app/
  app/
    __init__.py
    main.py          the app: creates FastAPI, includes the routers
    database.py      the engine, get_session, SessionDep
    models.py        every model: Item..., Report...
    routers/
      __init__.py
      items.py       every route about found items
```

Each file has one job, and its first line says which. What stood in one file in chapter 13 is now spread over four. (To
keep them short, `items.py` has only three of the item routes: log one, list all, read one.)

The files import from each other with **relative imports**. In `routers/items.py`, the line
`from ..database import SessionDep` means "from the module `database`, one level up". One dot is the folder that the file
is in (`routers`), and the second dot climbs one level, to `app`.
:::

:::step{type=try title="Start a package, and use the report routes" file="14-bigger-app/app/main.py" line="24-52"}
Starting the app changes a little: tell `fastapi dev` where `main.py` is now. Stop the server of the last chapter
(**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/14-bigger-app && fastapi dev app/main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

One of the first lines says `Using import string: app.main:app`. Read it as "the module `app.main`, and in it the variable
`app`".

A passenger lost a laptop bag. In the second terminal, send her report, and read it back:

```bash run
curl -s -w "  %{http_code}\n" --json '{"title": "grey laptop bag", "station": "Tech Park", "contact": "98200 11111"}' localhost:8000/reports
curl -s -w "  %{http_code}\n" localhost:8000/reports/1
```

```text
{"title":"grey laptop bag","station":"Tech Park","id":1,"status":"open"}  201
{"title":"grey laptop bag","station":"Tech Park","id":1,"status":"open"}  200
```

It works, and the contact stays private. But the three report routes still stand in `main.py`, between the parts that put
the app together. Open `/docs` in the Preview, and you see the difference: the item routes have a heading of their own,
**items**, and the report routes stand under **default**, where everything without a group ends up.

Keep these two commands in mind. When you have moved the routes, they must give the same answers: the people who call an
API should never notice that you tidied up behind it.
:::

:::step{type=concept title="A router is a small app" file="14-bigger-app/app/routers/items.py" line="1-30"}
Open `app/routers/items.py`:

```python
router = APIRouter(prefix="/items", tags=["items"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_item(item: ItemCreate, session: SessionDep) -> ItemPublic:
    ...


@router.get("/{item_id}")
def read_item(item_id: int, session: SessionDep) -> ItemPublic:
    ...
```

An **`APIRouter`** works like `app`: the same decorators, the same parameters, dependencies and response models. Two
arguments save repetition:

- `prefix="/items"` goes in front of every path in the file, so `"/{item_id}"` becomes `/items/{item_id}`, and `""`
  becomes `/items` itself. A prefix starts with a slash and does not end with one. (Do not write `"/"` for `""`. That makes
  the path `/items/`, with a slash at the end, and a request for `/items` gets only a **307 Temporary Redirect** to it.)
- `tags=["items"]` groups the routes under an "items" heading in `/docs`.

On its own a router does nothing. `main.py` includes it:

```python
app.include_router(items.router)
```

That one line gives the app all of the router's routes, with their prefix and tags.
:::

:::step{type=example title="Worked example: a stations router"}
This file is not in your project. A third subject, stations, would get its own file, `app/routers/stations.py`:

```python
"""Every route about stations. main.py includes this router under /stations."""
from fastapi import APIRouter

router = APIRouter(prefix="/stations", tags=["stations"])

STATIONS = ["Airport", "Old Market", "Riverside", "Tech Park", "University"]


@router.get("")
def list_stations():
    return {"stations": STATIONS}
```

Then `main.py` needs two changes, one word in an import and one new line:

```python
from .routers import items, stations

app.include_router(stations.router)
```

We added it to Lostdesk for a moment, and asked for `/stations`:

```text
{"stations":["Airport","Old Market","Riverside","Tech Park","University"]}
```

Nothing else in the app had to change. That is the point of routers: a new subject is a new file, and the old files stay
as they are.

`main.py` imports the **file** `stations`, not its router, because every file calls its router `router`. Two imports of
that name would overwrite each other.
:::

:::step{type=predict title="Guess first"}
:::question
A router has `prefix="/reports"`, and somebody writes `@router.get("/reports/{report_id}")` in it. Which path does the app
answer?
:::
- [ ] `/reports/{report_id}`: FastAPI sees that the prefix is there already
- [x] `/reports/reports/{report_id}`
- [ ] None: the server stops with an error
:::explain
The prefix goes in front of every path in the router, whatever the path says. We tried it: no error and no warning, and a
request for `/reports/1` gives 404. So inside a router, write only what comes **after** the prefix.
:::
:::

:::step{type=task task=reports_router title="Your turn: a reports router" file="14-bigger-app/app/main.py" line="29-52"}
The three report routes still live in `app/main.py`. Move them into a file of their own:

1. Create `app/routers/reports.py`, with a router that has the prefix `/reports` and the tag `reports`, and with the
   three routes on it. Call it `router`, as in `items.py`. (In the **Files** panel, click the folder `routers`, and then
   the button **New file**. Or in the terminal: `touch /workspace/14-bigger-app/app/routers/reports.py` makes an empty
   one.)
2. In `main.py`, import the new module next to `items`, and include its router.
3. Remove the old report routes from `main.py`, and the imports that only they needed.

`items.py` shows what the new file looks like from the first line to the last. While you are in the middle of it, the
server restarts after every save and may complain. That is normal: a half-moved route is broken. Look again after step 3.

When it works, the same commands as before give the same answers, only with the next id for the new report:

```bash run
curl -s -w "  %{http_code}\n" --json '{"title": "blue school bag", "station": "Airport", "contact": "98200 22222"}' localhost:8000/reports
curl -s -w "  %{http_code}\n" localhost:8000/reports/1
curl -s -w "  %{http_code}\n" localhost:8000/reports/99
```

```text
{"title":"blue school bag","station":"Airport","id":2,"status":"open"}  201
{"title":"grey laptop bag","station":"Tech Park","id":1,"status":"open"}  200
{"detail":"No report with that id"}  404
```

Reload `/docs` in the Preview: now there is a **reports** heading, with three routes. Then press **Check**.

Four usual slips, all tried:

- Steps 1 and 2 without step 3. Now every report route exists twice. The answers look right, but in `/docs` the reports
  still stand under **default**, and the terminal of the server prints, for each of the three:
  `UserWarning: Duplicate Operation ID create_report_reports_post for function create_report at
  /workspace/14-bigger-app/app/main.py`. The end of the line tells you where the second copy is.
- Steps 1 and 3 without the include. Nothing complains, but `/reports` gives `{"detail":"Not Found"}`.
- `"/"` in the place of `""`. Then the first command above prints nothing but `307`: the route is `/reports/` now.
- `app.include_router(reports)`, the file in the place of its router. The server stops with an error that is hard to read:
  `module 'app.routers.reports' has no attribute '_contains_router'`. It wants `reports.router`.
:::

:::step{type=concept title="The API's name tag"}
Look at the top of `/docs`. It says **FastAPI** and **0.1.0**. Those are only the defaults, and every new app has them.
The `FastAPI(...)` call takes the details of your own API. Here is another one, an API that knows the timetable of the
metro. It needs no server and no file; Python can run it from the command line:

```bash run
python3 -c "
from fastapi import FastAPI
app = FastAPI(title='Timetable', version='2.3.0', summary='When does the next train leave?')
print(app.openapi()['info'])"
```

```text
{'title': 'Timetable', 'summary': 'When does the next train leave?', 'version': '2.3.0'}
```

`app.openapi()` is the same description that `/docs` reads from `/openapi.json`. Programs read it too, for example the
ones that write client code for an API.

The `version` is the version of **your** API, not FastAPI's. Teams raise it when the API changes, so the people who call
it know what to expect.
:::

:::step{type=task task=app_metadata title="Your turn: a name and a version" file="14-bigger-app/app/main.py" line="18-19"}
Give the app the title `Lostdesk`, the version `1.0.0`, and a `summary`: one line that says what this API is for. Keep
`lifespan=lifespan` in the brackets as well. When it works:

```bash run
curl -s localhost:8000/openapi.json | python3 -c "import json, sys; print(json.load(sys.stdin)['info'])"
```

```text
{'title': 'Lostdesk', 'summary': 'The lost-property API of a city metro.', 'version': '1.0.0'}
```

Your summary will have other words. Reload `/docs` too: the name tag is at the top. Then press **Check**.

The usual slip: `lifespan=lifespan` gets lost while you type the new arguments. The server starts and `/docs` looks fine,
but nobody creates the tables. In a fresh folder, the first request for `/items` then gives 500, and the terminal says
`sqlite3.OperationalError: no such table: item`.
:::

:::step{type=try title="A table changes, and keeps its rows" file="14-bigger-app/migrations/versions/0001_first_tables.py" line="16-37"}
Chapter 12 showed the trap: `create_all` never changes a table that exists. So one new line in a class can break every route
that reads its table. The cure is a **migration**, a small file that changes the table and leaves its rows alone. Two things
in this chapter's folder are there for it, and both belong to the tool **Alembic**:

| | What it holds |
|---|---|
| `alembic.ini` | where the database is |
| `migrations/` | the changes, one file for each. The first one, `0001_first_tables.py`, makes the tables as they are now |

See Alembic at work once, on a **copy** of your project, so that yours stays as it is. Many passengers still know their seat, so
a report gets a field for it. Use the second terminal. (`last_month.py` puts a database with a few rows into the copy, and `sed`
writes the new line into the class, as you would in the editor.)

```bash run
rm -rf /tmp/try && cp -r /workspace/14-bigger-app /tmp/try && cd /tmp/try
python3 last_month.py && alembic upgrade head 2> /dev/null
sed -i 's/^class ReportBase(SQLModel):/&\n    seat: str | None = None/' app/models.py && grep -A 3 "^class ReportBase" app/models.py
```

```text
lostdesk.db is last month's again: 3 items, 2 reports
class ReportBase(SQLModel):
    seat: str | None = None
    title: str = Field(min_length=3, max_length=60)
    station: str
```

Now the class and the table do not fit any more. Alembic compares the two, and writes the file:

```bash run
cd /tmp/try && alembic revision --autogenerate -m "add seat"
grep -A 3 "^def" migrations/versions/*_add_seat.py
```

```text
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.autogenerate.compare.tables] Detected added column 'report.seat'
Generating /tmp/try/migrations/versions/0e967e838a7a_add_seat.py ...  done
def upgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    op.add_column('report', sa.Column('seat', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    # ### end Alembic commands ###
--
def downgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_column('report', 'seat')
    # ### end Alembic commands ###
```

(The number in the file's name will be another one for you.) `upgrade` is the way there, and `downgrade` the way back. Nothing has happened to the database yet. This runs the file:

```bash run
cd /tmp/try && alembic upgrade head
python3 -c "import sqlite3; print(*sqlite3.connect('lostdesk.db').execute('SELECT id, title, seat FROM report'), sep='\n')"
```

```text
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0e967e838a7a, add seat
(1, 'grey laptop bag', None)
(2, 'blue school bag', None)
```

- Both reports are still there. Nobody ever asked for their seat, so it is `None`.
- `upgrade head` runs every file that this database has not seen yet, one after the other. ("head" means the newest one.) A small
  table in the database, `alembic_version`, holds the number of the last one. So nothing runs twice.
- **Read the file before you run it.** When you rename a column, Alembic sees one column gone and another one new. It would drop the
  old one, with everything in it.
:::

:::step{type=task task=change_table title="Your turn: what colour is it?" file="14-bigger-app/app/models.py" line="5-23"}
"I lost a scarf." Which one? The counter wants to write down the **colour** of every item from now on. But Lostdesk has been in use
for a month, and none of its rows may get lost.

`last_month.py` gives you the database as it was last month, with 3 items and 2 reports, as often as you like. Change your own
project, in `/workspace/14-bigger-app`, until all of this is true:

| | What must be true |
|---|---|
| last month's database, after `alembic upgrade head` | every item and every report is still there. The old items have the colour `not noted` |
| `GET /items` and `GET /items/1` | they show the `colour`, too |
| `POST /items` with `"colour": "dark red"` | the item keeps it |
| `POST /items` without a colour | the colour is `not noted` |
| a new, empty database, after `alembic upgrade head` | it has all the tables, and the app works on it |

So one command must be enough for everybody who gets your project, whatever is in their database. This time you choose the way.

When you think that it is right, try it on last month's database:

```bash run
cd /workspace/14-bigger-app && python3 last_month.py && alembic upgrade head
```

Then ask the app, as the counter would:

```bash run
curl -s localhost:8000/items; echo
curl -s --json '{"title": "wool scarf", "category": "clothing", "station": "Airport", "colour": "dark red"}' localhost:8000/items; echo
```

You should see `"colour":"not noted"` three times, and then the new scarf with its colour. Press **Check**. It brings another
database of last month, with rows of its own, and an empty one.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`app/routers/items.py` says `from ..database import SessionDep`. Where does Python look?
:::
- [ ] In a module `database` next to `items.py`, in `routers`
- [ ] In a folder `database` outside `14-bigger-app`
- [x] In the module `database` one level up, in `app`
:::explain
One dot is the folder of the file itself (`routers`). Two dots go one level up (`app`), and there is `database.py`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
You write a router file, but forget `app.include_router(...)`. What does a request for one of its paths get?
:::
- [x] 404: the app does not know these routes
- [ ] 500: the app finds the file, but cannot use it
- [ ] The normal answer: every file in `routers` is loaded
:::explain
A router is only a collection of routes until the app includes it. The folder name `routers` means nothing to FastAPI.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `tags=["reports"]` change?
:::
- [ ] The paths: each one gets `/reports` in front
- [x] The headings in `/docs`
- [ ] Who is allowed to call the routes
:::explain
Tags are for people who read the documentation: they group routes under headings in `/docs`, and stand in
`/openapi.json`. The paths come from the prefix.
:::
:::

:::step{type=deep-dive title="Go deeper: versions in the address, Alembic from the start, and circular imports"}
**A version in the address.** A prefix can also come from outside, when a router is included. Many APIs put a version into every address this way. When
version 2 changes the answers, the phone apps that still ask for version 1 keep working. Here is the finished items router
in an app of its own, which prints its paths:

```bash run
cd /workspace/14-bigger-app && python3 -c "
from fastapi import FastAPI
from app.routers import items
app = FastAPI()
app.include_router(items.router, prefix='/api/v1')
print(*app.openapi()['paths'], sep='\n')"
```

```text
/api/v1/items
/api/v1/items/{item_id}
```

The outer prefix comes first, then the router's own one. The file `items.py` did not change, and it does not know.

**Dependencies for a whole router.** `APIRouter(prefix="/admin", dependencies=[Depends(require_desk)])` guards every
route in the file with one line: chapter 11's guard, applied to a group. Since FastAPI 0.167 (December 2026) the short name
works there too: `dependencies=[DeskDep]`. We tried both: without the key every route of the router answered 401.

**A start without a path.** FastAPI's docs advise a small file `pyproject.toml` next to the folder `app`, with these two
lines:

```toml
[tool.fastapi]
entrypoint = "app.main:app"
```

Then `fastapi dev` finds the app by itself, and so do editors and other tools. We tried it: the server started without
`app/main.py` in the command.

**Alembic in a project of your own.** `pip install alembic` and `alembic init migrations` make the same two things that you have
here. Tell them three things, once:

- In `alembic.ini`, where the database is: `sqlalchemy.url = sqlite:///lostdesk.db`
- In `migrations/env.py`, which classes are yours. Below the other imports: `import app.models` and `from sqlmodel import SQLModel`.
  And in place of the line `target_metadata = None`: `target_metadata = SQLModel.metadata`
- In `migrations/script.py.mako`, the pattern for new files, `import sqlmodel` below `import sqlalchemy as sa`.

Begin early. With a new, empty database, the first migration creates all your tables. Then nobody needs `create_all` any more, and
there is one way in which tables come and change.

**Circular imports.** If `models.py` imports something from `routers/items.py`, while `items.py` imports from
`models.py`, each file waits for the other. Python stops:

```text
ImportError: cannot import name 'Item' from partially initialized module 'app.models' (most likely due to a circular import)
```

The layout of this chapter avoids it, because every arrow points one way: routers import the models and the database,
`main.py` imports the routers, and nothing imports `main.py`.

**Where to stop.** A package like this has room for dozens of routers. When it still becomes too much, teams split it into
several services, each with its own app. That is a question of architecture, no longer one of FastAPI.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Lay out a FastAPI service as a package: `main.py`, `database.py`, `models.py` and a `routers` folder.
- Write an `APIRouter` with a `prefix` and `tags`, and include it with `app.include_router(...)`.
- Use relative imports like `from ..database import SessionDep`, and start the app with `fastapi dev app/main.py`.
- Give the API a title, version and summary for `/docs` and `/openapi.json`.
- Change a table that holds data with a migration, and bring every database up to date with `alembic upgrade head`.

:::photo{src="/lesson-images/fastapi/fa-14-sketch.webp" alt="Sketchnote: Bigger applications. A bigger service is a package: models, database and one router per subject, joined together in a short main.py. Flow: APIRouter(prefix, tags), routes on the router, main.py imports it, app.include_router(...), /docs groups by tag. Remember: The prefix goes in front of every path in the router; Two dots in an import climb one package up; A router does nothing until the app includes it; title and version describe your API, not FastAPI." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 15: tests that prove Lostdesk works, run against a throwaway database.
:::
