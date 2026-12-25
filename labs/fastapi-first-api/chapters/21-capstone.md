:::step{type=story title="From the shelf to its owner"}
Here is the journey Lostdesk exists for. A cleaner finds a grey laptop bag at Tech Park and the desk logs it. That
evening its owner files a report. The next morning a clerk sees that the two match and records a **claim**. Two days
later the owner comes to the desk with ID, collects the bag, and the claim is closed.

Every chapter so far built one piece of that journey. Today you build the last two steps, the claim and the
collection, in an app that already has a database, settings and sign-in. There is one catch, and it is the most
interesting problem of the course: a metro has many desks, and sooner or later two clerks give the same umbrella to
two different people, at the same moment.

:::mission
Add `POST /claims`, which matches an item to a report and never gives one item to two people, and
`POST /claims/{claim_id}/collect`, which records the owner collecting it.
:::
:::

:::step{type=concept title="The capstone app" file="21-capstone/main.py" line="15-83"}
This chapter's folder brings together what the course built:

| File | What is in it | From chapter |
|---|---|---|
| `main.py` | the tables, the input models with their rules, the session, the routes | 5, 7, 8, 12, 13 |
| `signin.py` | password hashes, tokens, `POST /token` and `CurrentUser` | 16, 17 |
| `settings.py` | `Settings`: `LOSTDESK_DATABASE_URL` and `LOSTDESK_SECRET_KEY` | 19 |
| `test_claims.py` | a test in which two clerks race for one umbrella | 15 |
| `lockers.py` | a small experiment for this chapter, not part of Lostdesk | |

You will work in `main.py`; the other files are finished. (File uploads, background tasks and the live feed are left
out to keep it short. They would join the same way, as more routes.)

**Who may call what.** The routes are split in two groups:

| Route | Who may call it |
|---|---|
| `POST /reports` | anyone: a passenger who lost something has no account. The answer leaves out the phone number |
| `POST /token` | staff, to sign in |
| `GET /health` | anyone: the load balancer (chapter 2) asks every few seconds whether the server is alive |
| `GET` and `POST /items`, `GET /reports`, `GET /claims`, and your two new routes | staff with a token |

The second group hangs on a router of its own (line 83):

```python
desk = APIRouter(dependencies=[Depends(get_current_user)])
```

A dependency given to a router runs before **every** route of that router. A new route written with `@desk.get(...)` or
`@desk.post(...)` is protected from its first day; nobody can forget the check. `/health` is on `app` on purpose: the load
balancer has no token, and with a 401 it would decide that Lostdesk is down.

**What can happen to a thing.** Each one has a **status** that only moves forward:

| | starts as | after a claim | after the collection |
|---|---|---|---|
| item | `held` | `claimed` | `returned` |
| report | `open` | `matched` | `matched` |
| claim | | a new row; `made_by` is the clerk, `collected_on` is empty | `collected_on` is the date |
:::

:::step{type=try title="Start it, sign in, log a bag" file="21-capstone/main.py" line="86-121"}
If a server from another chapter is still running, stop it with **Ctrl + C**. Then start this one in the first terminal:

```bash run
cd /workspace/21-capstone && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

Wait for `Application startup complete.`, and leave it running: it restarts by itself each time you save. Open a second
terminal (the **+** button) for the rest. First, the two groups of routes, without signing in:

```bash run
curl -s localhost:8000/health; echo; curl -s localhost:8000/items; echo
```

```text
{"status":"ok"}
{"detail":"Not authenticated"}
```

(`echo` only starts a new line, because an API's answer does not end with one.)

If `/health` answers `{"detail":"Not Found"}` on your machine, another `main.py` is running. Look into the first
terminal. If it says `Address already in use`, the server of an earlier chapter still runs: stop it, and start this one
again. If not, your file comes from an older version of this chapter, with a shared desk key and no sign-in. Check
accepts your work in that file too, but the commands here need the new one. **Reset lab**, in the menu **Machine**,
brings it. That deletes your files of this lab (your passed tasks stay), so copy what you want to keep first.

Now sign in as Meera, and keep her token in a file, so that every later command can use it:

```bash run
curl -s -X POST localhost:8000/token -d "username=meera&password=riverside-umbrella-42" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/meera
```

It prints nothing: the small piece of Python takes `access_token` out of the answer, and `>` writes it to `/tmp/meera`.
Meera logs a bag, and its owner, who needs no token, files a report. (`--json` makes curl send a `POST` with a JSON body.)

```bash run
curl -s localhost:8000/items -H "Authorization: Bearer $(cat /tmp/meera)" --json '{"title": "grey laptop bag", "station": "Tech Park"}'; echo
```

```text
{"station":"Tech Park","title":"grey laptop bag","id":1,"status":"held"}
```

```bash run
curl -s localhost:8000/reports --json '{"title": "laptop bag, tiger sticker", "contact": "98200 11111"}'; echo
```

```text
{"id":1,"title":"laptop bag, tiger sticker","status":"open"}
```

The owner's phone number is saved, but it is not in the answer. If you prefer buttons to curl, open the **Preview** at
`/docs`, press **Authorize**, sign in there, and use **Try it out**.

A token lives for 30 minutes. When a command answers `{"detail":"Could not check who you are"}`, run the sign-in command
again.
:::

:::step{type=concept title="Two promises of the database" file="21-capstone/main.py" line="48-64"}
A claim touches three tables at once. The database can make two promises about that.

**Every link leads somewhere.** A claim ties one item to one report, with two foreign keys like the `station_id` of
chapter 13:

```python
item_id: int = Field(foreign_key="item.id")
report_id: int = Field(foreign_key="report.id")
```

PostgreSQL and most other databases check such a number on every save. SQLite writes the rule into the table, but it
**ignores the rule** until a connection asks for it, so that programs from before the feature existed keep working. Its
documentation says it in one sentence: "Foreign key constraints are disabled by default (for backwards compatibility), so
must be enabled separately for each database connection."

Lines 60 to 64 do that. `@event.listens_for(engine, "connect")` tells SQLAlchemy, the library under SQLModel, to call the
function below it for every new connection, and the function sends SQLite one command:

```python
@event.listens_for(engine, "connect")
def guard_foreign_keys(connection, _):
    if IS_SQLITE:
        connection.execute("PRAGMA foreign_keys = ON")
```

Now try to save a claim on an item and a report that do not exist. (`tail -4` shows the last lines of a long error.)

```bash run
cd /workspace/21-capstone && python -c "from main import *; s = Session(engine); s.add(Claim(item_id=999, report_id=999, made_by='meera')); s.commit()" 2>&1 | tail -4
```

```text
sqlalchemy.exc.IntegrityError: (sqlite3.IntegrityError) FOREIGN KEY constraint failed
[SQL: INSERT INTO claim (item_id, report_id, made_by, collected_on) VALUES (?, ?, ?, ?)]
[parameters: (999, 999, 'meera', None)]
(Background on this error at: https://sqlalche.me/e/21/gkpj)
```

The database refused. We changed `ON` to `OFF` and ran the same command: no error, and the table held a claim on nothing.

A foreign key is a safety net, not an answer to a clerk: without a check of your own, an unknown id would reach the
client as `500 Internal Server Error`. Your route looks first, and answers 404.

**All or nothing.** A claim changes three rows: the item becomes `claimed`, the report becomes `matched`, and a new `Claim`
row is added. What if the server stopped after the first change? The database would hold an item marked as claimed, with no
claim to explain it, and nobody would ever give it back.

Databases solve this with **transactions**: all changes made in one session are saved together by one `commit`, or not
at all. Here is the idea on another example, moving an item to another desk. It also changes two rows, the item and a
new line in a table of moves:

```python
item.station = "Riverside"
session.add(item)
session.add(Move(item_id=item.id, to="Riverside"))
session.commit()        # both rows are saved here, or neither
```

A second `session.commit()` in the middle would break the promise: whatever happens between the two, the first half
stays.

What happens to changes that were never committed? When a route raises an exception, an `HTTPException` too, the `with
Session(engine)` block in `get_session` ends, and the session is closed. Closing throws away everything that was not
committed; databases call that a **rollback**. So a route may change a row, find a problem, and simply raise: the
change is gone.
:::

:::step{type=concept title="Two clerks, one umbrella"}
Your first idea for the claim is probably the rule from chapter 8: look first, then change. Read the item; if its status
is not `held`, answer 409; otherwise change it. That is right for one clerk. Now let Meera at Riverside and Arjun at
Airport claim the same umbrella for two different people, at the same moment. Press Play:

:::trace{title="Look first, then change, twice at once"}
| moment | Meera's request | Arjun's request | item 1 in the database |
|---|---|---|---|
| 1 | reads item 1: it is held | | held |
| 2 | | reads item 1: it is held | held |
| 3 | writes claimed, adds her claim, commits | | claimed |
| 4 | | still believes it is held: writes claimed, adds his claim, commits | claimed |
| 5 | gets 201 | gets 201 | claimed, for two people |
:::

Both checks were right when they were made. Between looking and changing, the world moved on. A bug like this, where the
result depends on who is a little faster, is called a **race condition**. One commit does not help: each of the two
commits was complete.

It is not rare, either. We wrote the route that way, started the server, and let two clients claim the same item at the
same moment, 40 times: **37 times both got 201**. (FastAPI runs `def` routes in a pool of threads, as chapter 18 showed,
so two requests really do overlap.)

A lock inside Python (`threading.Lock`) looks like a cure, and it is not one. In production several copies of Lostdesk
run side by side, and each copy has its own lock. With two copies, 29 of 40 umbrellas still went to two people. The one
thing that all copies share is the database, so the database has to decide.
:::

:::step{type=try title="Let the database decide" file="21-capstone/lockers.py" line="21-40"}
`lockers.py` is a small experiment, apart from Lostdesk: station lockers, and two people who press the button for the
same free locker at the same moment. It has two ways of taking a locker. The first one looks, then changes. The second
one is this:

```python
result = session.exec(
    update(Locker).where(Locker.id == locker_id, Locker.state == "free").values(state="taken")
)
session.commit()
return result.rowcount == 1
```

- `update(Locker)...` becomes one SQL statement: `UPDATE locker SET state='taken' WHERE id=? AND state='free'`. Looking
  and changing are now **one step**, and the database lets only one writer at a time do it to a row. The second one
  waits its turn.
- When its turn comes, the locker is not `free` any more. The `where` matches nothing, and nothing is changed.
- `rowcount` is the number of rows the statement changed: `1` means "it is yours", `0` means "you were too late".

Run it. It holds 40 races for each way, which takes a few seconds:

```bash run
cd /workspace/21-capstone && python lockers.py
```

```text
check_then_change: 28 of 40 lockers were given to two people
change_if_still_free: 0 of 40 lockers were given to two people
```

Your first number will be another one: we ran it seven times and saw everything from 12 to 40. The second number was 0
every time. This pattern has a name, a **conditional update**, and it works the same way for the last concert ticket, the
last hotel room and the last umbrella.
:::

:::step{type=task task=claim_flow title="Your turn: POST /claims" file="21-capstone/main.py" line="124-127"}
Add `POST /claims` to the `desk` router. It takes a `ClaimIn` and gives back the saved `Claim`, with status 201.
`made_by` is the username of the clerk who is signed in; `CurrentUser` among the route's parameters gives you the clerk,
as in chapter 17.

What must be refused, and what the answer is:

- the item or the report does not exist: 404;
- the item is not `held` any more, or the report is not `open` any more: 409, with a `detail` that says so. This must also
  hold when two clerks claim at the same moment, and with several copies of the server: exactly one of them gets 201, for
  the item and for the report alike.

What must be saved: the item is `claimed`, the report is `matched`, and there is one new claim. All of it in one commit.
A claim that is refused changes nothing at all.

`update` is already imported at the top. When your route is done, claim the bag for its owner:

```bash run
curl -s localhost:8000/claims -H "Authorization: Bearer $(cat /tmp/meera)" --json '{"item_id": 1, "report_id": 1}'; echo
```

```text
{"collected_on":null,"report_id":1,"item_id":1,"made_by":"meera","id":1}
```

(The keys may come in another order: a JSON object has no fixed order, and clients read it by name.) Run the same command
again, and it is refused. The words of `detail` are yours to choose:

```text
{"detail":"Item 1 is not held any more"}
```

Then press **Check**. It claims things that do not exist, stops the server in the middle of a claim to see what the
database keeps, and lets a second clerk claim at the worst possible moment.
:::

:::step{type=try title="Race your own route" file="21-capstone/test_claims.py" line="18-33"}
A race that shows up only now and then needs a test, so that nobody breaks it again next year. `test_claims.py` signs in
two clerks, logs an umbrella, and sends two claims for it from two threads. It does that ten times, with a database of
its own in a temporary folder. The rule is its last line: one 201 and one 409, every time.

```bash run
cd /workspace/21-capstone && python -m pytest -q test_claims.py
```

```text
.                                                                        [100%]
1 passed in 4.08s
```

With a route that looks first and then changes, the same test stopped in the second race:

```text
>               assert sorted(answers) == [201, 409], f"race {number}: one clerk must get 201 and the other 409"
E               AssertionError: race 2: one clerk must get 201 and the other 409
E               assert [201, 201] == [201, 409]
```

Look at the number: the first race had gone well. That is why such bugs reach production. One quiet try on your own
laptop proves nothing.
:::

:::step{type=task task=collect_item title="Your turn: the owner collects" file="21-capstone/main.py" line="130-132"}
Add `POST /claims/{claim_id}/collect` to the `desk` router. The owner is at the desk, and the clerk presses the button:

- the item becomes `returned`, the claim's `collected_on` becomes today's date (`date.today()`), in one commit, and the
  answer is the claim;
- an unknown claim gives 404;
- a claim that was collected before gives 409. Two clerks may press the button at the same moment here too: one gets 200,
  the other 409.

It is the same pattern again, with one new detail. This time "still free" means that `collected_on` is **empty**. An
empty column holds `NULL` in SQL, and `NULL` is not equal to anything, not even to another `NULL`. SQL has its own words
for the question, `IS NULL`, and SQLModel writes it with `is_`:

```python
select(Report).where(col(Report.contact).is_(None))     # the reports without a contact
```

(`col(...)` tells your editor that this is a column and not a plain value; you met it in chapter 13.)

```bash run
curl -s -X POST localhost:8000/claims/1/collect -H "Authorization: Bearer $(cat /tmp/meera)"; echo; curl -s localhost:8000/items -H "Authorization: Bearer $(cat /tmp/meera)"; echo
```

```text
{"collected_on":"2026-12-23","report_id":1,"item_id":1,"made_by":"meera","id":1}
[{"station":"Tech Park","title":"grey laptop bag","id":1,"status":"returned"}]
```

You will see today's date. The bag has gone home. Then press **Check**.
:::

:::step{type=concept title="Going live: fastapi run"}
`fastapi dev` is for working: it watches your files and restarts. In production you use `fastapi run`, which does
neither, listens on every address by default, and can start several **workers**: copies of Lostdesk, each a process of
its own, so that more than one processor core serves requests. Stop the server in the first terminal with **Ctrl + C**,
and start it again this way:

```bash run
cd /workspace/21-capstone && fastapi run main.py --port 8000 --workers 2
```

```text
 ▕  Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
 ▕  Started parent process [19544]
 ▕  Started server process [19691]
 ▕  Waiting for application startup.
 ▕  Application startup complete.
 ▕  Started server process [19690]
 ▕  Waiting for application startup.
 ▕  Application startup complete.
```

"Application startup complete" appears twice, once for each copy. Your token still works, and so does the claim: we sent
40 pairs of claims to two workers, and every pair got one 201 and one 409.

**The same bug, at start-up.** Lostdesk creates its tables when it starts (`lifespan`, line 77), and now two copies start
at the same moment. `create_all` looks which tables exist, and then creates the missing ones. Look first, then change! We
started two workers on a fresh, empty database 49 times, and 5 times it ended like this:

```text
    sqlalchemy.exc.OperationalError: (sqlite3.OperationalError) table report already exists
...
 ▕  Application startup failed. Exiting.
...
 ▕  Child process [27242] failed to start, stopping the parent process.
```

Both copies saw no `report` table, both tried to create it, one lost, and the whole server stopped. Start it again and it
works, because now the tables exist. A bug that appears in one start out of ten, and only with an empty database, is easy
to miss.

The cure is to create the tables **once, before** the workers start, as a step of its own:

```bash
python -c "from main import SQLModel, engine; SQLModel.metadata.create_all(engine)"
fastapi run main.py --port 8000 --workers 2
```

We did that 12 times with an empty database, and all 12 starts went well. Real projects run their migrations at this point
(`alembic upgrade head`, chapter 12), because those can also change tables that hold data already.
:::

:::step{type=concept title="The same app on PostgreSQL" file="21-capstone/main.py" line="56-57"}
SQLite keeps everything in one file on one machine, and lets one writer in at a time. When several machines run Lostdesk,
they need a **database server** that all of them can reach, and PostgreSQL is the usual choice.

This lab's machine has none. So this step and the next two are for **your own computer**, with Docker on it, and the Python
files of this chapter in a project folder (the "Go deeper" of chapter 1 makes one). One command starts a PostgreSQL:

```bash
docker run -d --name lostdesk-db -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=lostdesk -e POSTGRES_PASSWORD=the-password -e POSTGRES_DB=lostdesk \
  -v lostdesk-data:/var/lib/postgresql postgres:19
```

The three `-e` choose a user, a password and a name for the database. `-p` opens its port for programs on your computer, and
`-v` keeps the data outside the container, so that it is still there when the container goes. Then Lostdesk moves:

```bash
pip install "fastapi[standard]" sqlmodel pyjwt "pwdlib[argon2]" "psycopg[binary]"
LOSTDESK_DATABASE_URL=postgresql://lostdesk:the-password@localhost:5432/lostdesk fastapi run main.py --port 8000
```

Two things in these lines are new:

1. **The driver.** Python has SQLite built in. For PostgreSQL it needs a **driver**, the package that speaks the
   database's language: `psycopg`. Without it, Lostdesk stops with `ModuleNotFoundError: No module named 'psycopg'`.
2. **The address**, in the environment. `settings.py` reads it, and no line of code changes.

The second one works only because `main.py` is ready for it. `check_same_thread` is an option of SQLite; given to
PostgreSQL, it is an error: `invalid connection option "check_same_thread"`. That is why line 57 sends it only when the
address starts with `sqlite`. When you move an app of your own, look for such places first.

Sign in, log a bag and claim it, as before. Then look at the claim from the other side, with PostgreSQL's own terminal:

```bash
docker exec lostdesk-db psql -U lostdesk -c "SELECT * FROM claim"
```

```text
 id | item_id | report_id | made_by | collected_on
----+---------+-----------+---------+--------------
  1 |       1 |         1 | meera   |
(1 row)
```

Your queries stay the same, but the two databases do not always answer the same:

| | SQLite | PostgreSQL |
|---|---|---|
| many writers at once | one after the other | at the same time |
| a claim on item 999 | refused only after `PRAGMA foreign_keys = ON` | always refused |
| `contains("LAPTOP")` | finds the laptop bag | finds nothing. `icontains` finds it, on both |
| a title of 70 letters where 60 are allowed | saved, if no model stopped it | `value too long for type character varying(60)` |

We tried the last three on both. And the race? 40 pairs of claims at the same moment on PostgreSQL 19, once with one worker
and once with two: every pair got one 201 and one 409. The route that looks first and then changes gave the item away twice
in 40 of 40.
:::

:::step{type=concept title="One package for every server"}
On your computer, Lostdesk runs because the right Python and the right packages are there. A server has neither. A
**container image** brings everything along: a small Linux, Python, the packages and your code. Where Docker runs, the image
runs. (LabBox itself runs every lab machine, including this one, as a container.)

Put three files beside your Python files. The first is `requirements.txt`, the packages with the versions that you tested.
These are the ones of this course:

```text
fastapi[standard]==0.168.4
sqlmodel==0.0.51
pydantic-settings==2.16.4
pyjwt==2.15.1
pwdlib[argon2]==0.4.2
psycopg[binary]==3.3.11
```

The second is `Dockerfile`, the recipe for the image. It follows FastAPI's page "FastAPI in Containers":

```text
FROM python:3.14-slim
WORKDIR /code
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py signin.py settings.py ./
CMD ["fastapi", "run", "main.py", "--port", "80"]
```

The packages come first and your code last, on purpose. Docker remembers every line that is done, and starts again at the
first one that changed. Our first build took 38 seconds. After a change in `main.py`, it took 3.

The third is `compose.yaml`. It says what has to run together, the database and the app:

```yaml
services:
  db:
    image: postgres:19
    environment:
      POSTGRES_USER: lostdesk
      POSTGRES_PASSWORD: ${DB_PASSWORD}
      POSTGRES_DB: lostdesk
    volumes:
      - lostdesk-data:/var/lib/postgresql
    healthcheck:
      test: pg_isready -h localhost -U lostdesk
      interval: 5s
      start_period: 60s
    restart: unless-stopped

  app:
    build: .
    ports:
      - "8000:80"
    environment:
      LOSTDESK_DATABASE_URL: postgresql://lostdesk:${DB_PASSWORD}@db:5432/lostdesk
      LOSTDESK_SECRET_KEY: ${LOSTDESK_SECRET_KEY}
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

volumes:
  lostdesk-data:
```

The values in `${...}` come from a file called `.env`. It holds the secrets, so it stays on that one machine. (Write its name
into the file `.gitignore`, and git leaves it alone.) Make it once, with random values, and start everything:

```bash
echo "LOSTDESK_SECRET_KEY=$(openssl rand -hex 32)" > .env
echo "DB_PASSWORD=$(openssl rand -hex 16)" >> .env
docker compose up -d --build
curl localhost:8000/health
```

- **`db` in the address** is the name of the other service. Compose makes its name an address.
- **`healthcheck` and `depends_on`** let the app wait until the database answers. Without the `start_period`, our first start
  failed: a new PostgreSQL needs some seconds to make its files, and Compose lost its patience.
- **`restart: unless-stopped`** brings both back after a crash, and after the server was switched off and on.
- **The volume** keeps the data. We threw the app's container away and made a new one, and the claim was still there.
:::

:::step{type=concept title="Tests on every push, and the rest of the list"}
You can write tests since chapter 15. But a test helps only when somebody runs it. So let a machine do that, whenever the
code changes. This is called **continuous integration**, CI for short. When your project is on GitHub, it takes one file,
`.github/workflows/tests.yml`:

```yaml
name: Tests
on: [push, pull_request]
permissions:
  contents: read
jobs:
  tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.14"
      - run: pip install -r requirements.txt pytest
      - run: pytest
```

After every push, GitHub takes a fresh Linux machine, fetches your code, installs Python and your list of packages, and runs
`pytest`. If a test fails, a red cross stands beside the commit, and you see it before your passengers do. The two `run`
lines are ordinary commands. We gave them to an empty container with Python 3.14, and this is how it ended:

```text
test_claims.py .                                                         [100%]

============================== 1 passed in 1.62s ===============================
```

What else does a server on the internet need? FastAPI's "Deployment" pages walk through it. For Lostdesk:

| Concern | What to do |
|---|---|
| HTTPS | a proxy in front speaks HTTPS with the world and passes the requests on, for example Caddy |
| secrets | in the environment, never in the code. `LOSTDESK_SECRET_KEY` is the same for every copy, and anyone who knows it can make tokens |
| start-up | migrations first, once, and then the app |
| more traffic | several workers on a machine, several machines behind a load balancer, one database for all of them |
| two at once | rules that must hold are decided by the database, in one statement |
| health | the load balancer asks `GET /health`, which needs no token |

For Caddy, the whole file `Caddyfile` is this:

```text
lostdesk.example.com {
    reverse_proxy localhost:8000
}
```

Write your own name in the first line. As soon as that name leads to your server, and its ports 80 and 443 are open, Caddy
fetches a certificate and renews it in time, by itself.

And if you would rather have no server of your own: `fastapi deploy` sends an app to FastAPI Cloud, the hosting service of the
people who make FastAPI.
:::

:::step{type=try title="On your own: the tiger is on the other bag" file="21-capstone/main.py" line="48-53"}
One more grey laptop bag comes in, this time from Airport, and Meera sees a tiger sticker on it. So the claim that she made this
morning names the wrong bag. Play it through, with an empty database of its own. Stop the server in the first terminal, and start it
like this:

```bash run
cd /workspace/21-capstone && rm -f saturday.db && LOSTDESK_DATABASE_URL=sqlite:///saturday.db fastapi dev main.py --port 8000
```

In the second terminal, `as meera` asks with Meera's token, and prints the status code behind the answer:

```bash run
sign_in() { curl -s localhost:8000/token -d "username=$1&password=$2" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/$1; }
as() { curl -s -w " %{http_code}\n" -H "Authorization: Bearer $(cat /tmp/$1)" localhost:8000$2 "${@:3}"; }
sign_in meera riverside-umbrella-42; sign_in arjun airport-keys-77
as meera /items --json '{"title": "grey laptop bag", "station": "Tech Park"}'
as meera /reports --json '{"title": "laptop bag, tiger sticker", "contact": "98200 11111"}'
as meera /claims --json '{"item_id": 1, "report_id": 1}'
as meera /items --json '{"title": "grey laptop bag", "station": "Airport"}'
as meera /claims --json '{"item_id": 2, "report_id": 1}'
```

```text
{"station":"Tech Park","title":"grey laptop bag","id":1,"status":"held"} 201
{"id":1,"title":"laptop bag, tiger sticker","status":"open"} 201
{"collected_on":null,"report_id":1,"item_id":1,"made_by":"meera","id":1} 201
{"station":"Airport","title":"grey laptop bag","id":2,"status":"held"} 201
{"detail":"Report 1 is not open any more"} 409
```

The right bag is here, and Lostdesk says no: it only moves forward. The desk wishes for a way back, `DELETE /claims/1`:

| At the desk | Afterwards |
|---|---|
| Arjun, the supervisor, takes claim 1 back | both bags are `held`, and a claim for bag 2 gives 201 |
| Meera, who is a clerk, tries it | 403, and nothing has changed |
| the owner has collected the bag already | 409, and nothing has changed |
| Arjun's browser sends it once more, after the right claim was made; or somebody still presses "collected" for claim 1 | refused; the right claim stays, and bag 1 stays `held` |
| taking back and collecting come in the same moment | one of them works and the other does not, in ten races out of ten |
| in January, the office asks which claims were wrong | Lostdesk still knows the claim, who made it, and who took it back |

This time there is no Check and no TODO. You can see for yourself whether it works. Play the story once more, with both commands
from above, and go on:

```bash
as arjun /claims/1 -X DELETE
as meera /items
as meera /claims --json '{"item_id": 2, "report_id": 1}'
as arjun /claims/1 -X DELETE
as meera /claims/1/collect -X POST
as meera /claims
```

Two bags are `held`, the new claim ends with 201, the next two lines are refused, and at the end the right claim is still in the
list. Our first version ended with an empty list. (The number of the new claim told us why.) The race needs a test:
`test_claims.py` shows how two clerks can start at the same moment.

One warning. `create_all` never changes a table that exists (chapter 12). If one of yours gets a new column, begin with a new
file: the first command does that. The old `lostdesk.db` can go, too.

Chapters 9, 15 and 17 hold pieces that fit, and so does this one. Take an hour, or come back tomorrow. One way to do it is further
down, in "Where to go from here".
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
The server loses power after the item was changed to `claimed`, but before `session.commit()`. What is in the database?
:::
- [ ] The item is claimed, and the claim row is missing
- [x] Exactly what was there before the request
- [ ] The item is claimed, and the claim row has empty columns
:::explain
Changes that were not committed are thrown away together: the item is still `held`, the report still `open`. That is why
the route makes every change first and commits once.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`UPDATE item SET status='claimed' WHERE id=7 AND status='held'` ran without an error, and `rowcount` is 0. What happened?
:::
- [ ] The database was busy, so the route should send the same statement again
- [ ] Item 7 was changed, but the change is not visible before the commit
- [x] No row matched: item 7 does not exist, or it is not held any more
:::explain
An `UPDATE` that matches nothing is not an error; it simply changes no rows. The route has to look at `rowcount` and
answer 409 itself. (The unknown id was sorted out before, with 404.)
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Two workers start on an empty database, and the server stops with "table item already exists". What is the right cure?
:::
- [x] Create the tables in a step of its own, before the workers start
- [ ] Use one worker for ever, because SQLite cannot serve two processes
- [ ] Remove `create_all`, because `fastapi run` creates missing tables by itself
:::explain
Each worker is a process with its own lifespan, and both ran `create_all` at the same moment. Done once, before they
start, there is nothing left to race for. SQLite can serve several processes; it lets one of them write at a time.
:::
:::

:::step{type=deep-dive title="Where to go from here"}
**One way to take a claim back.** Look here after your own try. Yours may look different and be just as good. In `main.py`, a
claim remembers one thing more:

```python
class Claim(SQLModel, table=True):
    ...
    taken_back_by: str | None = None  # the supervisor, when it was the wrong item
```

The guard is the one from chapter 17, and the route follows the pattern of this chapter:

```python
def require_supervisor(user: CurrentUser) -> dict:
    if user["role"] != "supervisor":
        raise HTTPException(status_code=403, detail="Only a supervisor can do this")
    return user


@desk.delete("/claims/{claim_id}")
def take_back(claim_id: int, session: SessionDep, user: Annotated[dict, Depends(require_supervisor)]) -> Claim:
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="No claim with that id")
    undone = session.exec(
        update(Claim)
        .where(Claim.id == claim_id, col(Claim.collected_on).is_(None), col(Claim.taken_back_by).is_(None))
        .values(taken_back_by=user["username"])
    )
    if undone.rowcount == 0:
        raise HTTPException(status_code=409, detail=f"Claim {claim_id} is closed already")
    session.exec(update(Item).where(Item.id == claim.item_id).values(status="held"))
    session.exec(update(Report).where(Report.id == claim.report_id).values(status="open"))
    session.commit()
    session.refresh(claim)
    return claim
```

The `where` in `collect` gets the same third question, `col(Claim.taken_back_by).is_(None)`, and its 409 now says `is closed already`,
too. And the race, in `test_claims.py`:

```python
def test_a_claim_is_taken_back_or_collected_but_never_both():
    with TestClient(app) as client, ThreadPoolExecutor(2) as desks:
        meera = sign_in(client, "meera", "riverside-umbrella-42")
        arjun = sign_in(client, "arjun", "airport-keys-77")
        for number in range(1, 11):
            item = client.post("/items", json={"title": "grey laptop bag", "station": "Airport"}, headers=meera).json()["id"]
            report = client.post("/reports", json={"title": "laptop bag", "contact": "98200 11111"}).json()["id"]
            claim = client.post("/claims", json={"item_id": item, "report_id": report}, headers=meera).json()["id"]
            back = desks.submit(client.delete, f"/claims/{claim}", headers=arjun)
            fetched = desks.submit(client.post, f"/claims/{claim}/collect", headers=meera)
            codes = back.result().status_code, fetched.result().status_code
            shelf = {i["id"]: i["status"] for i in client.get("/items", headers=meera).json()}
            assert (*codes, shelf[item]) in [(200, 409, "held"), (409, 200, "returned")], f"race {number}"
```

The route is called DELETE, and it deletes nothing. Our first version did. Then SQLite gave the next claim the number 1 again, and
Arjun's second click threw the right claim away. (SQLite takes the highest number in the table plus one. PostgreSQL counts on.) A
row that stays keeps its number, and it can answer January's question. Chapter 9 called that a soft delete.

One `UPDATE` decides who was first, and it asks both questions: not collected, and not taken back. The version that looked first
said yes to both people in 47 of 120 races. The owner went home with the bag, and in Lostdesk it still lay on the shelf.

Deleting the row can be just as right. Then a second table has to keep what was deleted, and SQLite has to be told, with
`__table_args__ = {"sqlite_autoincrement": True}` in `Claim`, that no number may come back. We tried it, and `collect` needed no
change. One thing does not go with our way: the unique column of the next paragraph. Bag 1 will get a second claim one day, and the
first one is still there.

**A second belt.** You can also let the table itself refuse a second claim, with
`item_id: int = Field(foreign_key="item.id", unique=True)`. Then even a route that forgets the rule cannot save two
claims for one item: the database raises an `IntegrityError`, and the route turns it into a 409. Many teams use both, the
conditional update for a clear answer and the unique column for safety.

You know the FastAPI that real services are made of. Next steps, in LabBox and beyond:

- **LabBox's Forward Deployed Engineer course** builds Claimdesk, an insurance claims assistant, on FastAPI, with an
  AI model behind it: everything from this course, used on a real-world kind of job.
- **FastAPI's Advanced User Guide** covers what this course left out: WebSockets, custom responses, OpenAPI
  callbacks, sub-applications.
- **PostgreSQL**, the database that many servers share: LabBox's **Postgres on call** goes deep into transactions, locks
  and races. **Docker from zero to ship** does the same for images, volumes and Compose.

And the shelf of umbrellas from chapter 1? Every one of them now has a way home.
:::

:::step{type=recap title="Course complete"}
You can now:

- Build a FastAPI service from the first route to a tested, secured, documented API with a real database.
- Design a flow with statuses that move forward, and save changes that belong together with one commit.
- Recognise a race condition, and let one conditional `UPDATE` and its `rowcount` decide who was first.
- Run the app in production with `fastapi run` and workers, and explain why tables are created before they start.
- Move it to PostgreSQL with a driver and an address, and say where the two databases differ.
- Pack it into an image, start it together with its database, and let the tests run on every push.
- Name the rest of the list: HTTPS, secrets, migrations, health checks.

:::photo{src="/lesson-images/fastapi/fa-21-sketch.webp" alt="Sketchnote: Capstone: claims, and going live. Check first, then make every change and commit once: all or nothing. In production, fastapi run with workers. Flow: item held, claim: item claimed, report matched, one commit, owner collects, item returned. Remember: A foreign key links a claim to its item and report; Without a commit, nothing is saved; Create tables once, before the workers start; HTTPS, settings and a shared database for production." ai="true"}
One page of notes for this chapter. Add one line of your own: change the row only if it is still held, and look at `rowcount`.
:::

That is FastAPI, all twenty-one chapters. Lostdesk began as two routes over a dictionary; it ends as a service that
follows a lost bag all the way home. Well done.
:::
