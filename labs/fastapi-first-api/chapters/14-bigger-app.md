:::step{type=story title="When one file is not enough"}
Chapter 13's `main.py` is about a hundred lines, and it only knows about items. Add reports, claims, users, photos
and live updates, and it would pass a thousand. Two people changing it at once would trip over each other, and
finding the route you want would mean scrolling for a long time.

Most real FastAPI services are split up in the same way: one file for the models, one for the database, and a **router**
for each subject, with a short `main.py` that puts the pieces together. FastAPI's docs call it "Bigger Applications".
Today Lostdesk becomes a package.

:::mission
Move the report routes into their own router file with the prefix `/reports` and the tag `reports`, and give the API
a name, a version and a one-line summary.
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

:::step{type=example title="Worked example: a stations router, and a version in the address"}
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

A prefix can also come from outside, when a router is included. Many APIs put a version into every address this way. When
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

:::step{type=deep-dive title="Go deeper: router dependencies, a start without a path, and circular imports"}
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
- Write an `APIRouter` with a `prefix` and `tags`, and include it with `app.include_router(...)`, also under a version like
  `/api/v1`.
- Use relative imports like `from ..database import SessionDep`, and start the app with `fastapi dev app/main.py`.
- Give the API a title, version and summary for `/docs` and `/openapi.json`.

:::photo{src="/lesson-images/fastapi/fa-14-sketch.webp" alt="Sketchnote: Bigger applications. A bigger service is a package: models, database and one router per subject, joined together in a short main.py. Flow: APIRouter(prefix, tags), routes on the router, main.py imports it, app.include_router(...), /docs groups by tag. Remember: The prefix goes in front of every path in the router; Two dots in an import climb one package up; A router does nothing until the app includes it; title and version describe your API, not FastAPI." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 15: tests that prove Lostdesk works, run against a throwaway database.
:::
