:::step{type=story title="How do you know nothing broke?"}
Lostdesk changes every week now. Each change is small, and each one could break something three routes away: a
status code, a filter, a field. Until now you checked by hand, with `curl` and in `/docs`. With twenty routes, checking
them all after every change would take an hour, and nobody would do it.

Car makers faced the same question long ago: you cannot wait for real accidents to learn whether a car is safe. So
they crash cars on purpose, with a dummy inside that measures what a person would feel, again and again, the same way
every time.

:::photo{src="/lesson-images/fastapi/crash-test-dummy.webp" alt="A crash test dummy with a pink head and a yellow suit sits at the wheel of a blue car, its hands on a steering wheel marked with yellow and black tape" credit="Brady Holt" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:IIHS_crash_test_dummy_in_Hyundai_Tucson.jpg"}
A crash test dummy in a car at the Insurance Institute for Highway Safety's research centre.
:::

Automated **tests** are Lostdesk's crash tests: small programs that call the API with known inputs and check the
answers, in a second, every time anything changes.

:::mission
Give the tests their own throwaway database instead of `lostdesk.db`, then write tests good enough to catch bugs that
are planted in copies of Lostdesk.
:::
:::

:::step{type=history title="Where tests come from"}
Programmers have always tested by hand. Automated tests that live next to the code became a habit in the 1990s: Kent
Beck wrote a small testing framework for the Smalltalk language, and in 1997 he and Erich Gamma wrote JUnit for Java,
which spread the idea everywhere. Python's `unittest` copies JUnit's design (it began as PyUnit in 1999 and joined
the standard library in 2001).

**pytest** began in 2004, in Holger Krekel's `py` library, with a simpler idea: a test is just a function whose name
starts with `test_`, and checking is just Python's `assert`. It became the most used Python test runner, and it is
what FastAPI's docs use. (LabBox's Python course teaches it from the beginning, in chapter 18, Testing.)
:::

:::step{type=try title="Run the first test" file="15-testing/tests/test_items.py" line="1-17"}
`15-testing/main.py` is chapter 13's finished app. Its first test is there already, in `tests/test_items.py`:

```python
@pytest.fixture
def client():
    with TestClient(app) as test_client:  # "with" runs the app's lifespan, which creates the tables
        yield test_client


def test_unknown_item_is_404(client):
    response = client.get("/items/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "No item with that id"}
```

This chapter needs no server. You can stop the one of the last chapter with **Ctrl + C**, and use one terminal for
everything. Run the test:

```bash run
cd /workspace/15-testing && python -m pytest -q
```

```text
.                                                                                            [100%]
1 passed in 1.35s
```

pytest looked for files called `test_*.py`, found one, and ran every function in it whose name starts with `test_`. Each
dot is a test that passed; a failed one shows an `F`. (`-q` means "quiet": less text around the result. Your time will be
different.)

- **`TestClient`** calls the app directly, inside the same Python process: no server, no network, no port.
- A **fixture** (`@pytest.fixture`) prepares something that tests need. A test asks for it by its name, as a parameter:
  `client`. That is a little like FastAPI's `Depends`. The part before `yield` runs before the test, and the part after
  `yield` runs when the test is over.

The test client does what you did with `curl` until now:

| With curl | In a test |
|---|---|
| `curl localhost:8000/items/1` | `client.get("/items/1")` |
| `curl "localhost:8000/items?q=bag"` | `client.get("/items", params={"q": "bag"})` |
| `curl --json '{"title": "red scarf", ...}' localhost:8000/items` | `client.post("/items", json={"title": "red scarf", ...})` |
| `-w "%{http_code}"` shows the status code | `response.status_code` |
| the body is printed | `response.json()` gives it as a dictionary or a list |

Now look into the folder:

```bash run
ls -l /workspace/15-testing/lostdesk.db
```

```text
-rw-r--r-- 1 learner learner 16384 Dec 23 22:34 /workspace/15-testing/lostdesk.db
```

There was no server, and still `lostdesk.db` has appeared. The test used the **real** database.
:::

:::step{type=concept title="A database that is thrown away after every test"}
That one test only reads. The next ones will log items. In the real database they would leave rows behind, and a test
that counts items would find the rows of yesterday's run. Tests have to start from the same empty state every time.

So the tests need a database of their own. It takes two ideas.

**1. A database in memory.** You met one in chapter 13: `create_engine("sqlite://")`, with no file name, makes a database
that lives in memory and is gone afterwards. Under a test it needs two more arguments:

- `connect_args={"check_same_thread": False}`, for the same reason as in `main.py`. The test runs in one thread, and
  FastAPI runs your routes in another.
- `poolclass=StaticPool`, which makes everybody use one and the same connection. Without it, SQLAlchemy opens a new
  connection for each thread, and each one gets its own, empty database. The tables would be in one, and your routes would
  look into the other.

A new database has no tables. The lifespan of the app creates them for the real engine; the engine of the test needs the
same call, `SQLModel.metadata.create_all(...)`.

**2. A swap.** `app.dependency_overrides` is a dictionary in which you say: "where a route asks for this dependency, use
that one instead". Every route of Lostdesk asks for `get_session`. If you put another function in its place, all routes use
the other database, and not one line of `main.py` changes. Press Play:

:::diagram{name="fastapi-test-override"}
The override sends every route's get_session to the test's in-memory database, so lostdesk.db is never opened.
:::

(This is the recipe of the SQLModel docs, "Test Applications with FastAPI and SQLModel". FastAPI's own page about testing
a database sends you there.)
:::

:::step{type=example title="Worked example: swapping a guard" file="15-testing/try_override.py" line="28-48"}
Here is a swap on another dependency. `try_override.py` is a small app with one route, `POST /notes`, and the guard of
chapter 11: without the desk key it answers 401. A test about notes does not care about keys, so it takes the guard away:

```python
def no_guard() -> str:
    """Stands in for require_desk in the tests: no key needed, and the desk is always Airport."""
    return "Airport"


@pytest.fixture
def client():
    app.dependency_overrides[require_desk] = no_guard  # where a route asks for require_desk, call no_guard
    yield TestClient(app)                              # the test runs here
    app.dependency_overrides.clear()                   # the test is over: the real guard is back


def test_a_note_knows_its_desk(client):
    response = client.post("/notes", json={"text": "the lamp is broken"})
    assert response.status_code == 201
    assert response.json() == {"text": "the lamp is broken", "desk": "Airport"}
```

1. The stand-in is a function that gives the same **kind** of result as the real one: here the name of a desk.
2. The dictionary gets the functions themselves, without brackets: `no_guard`, not `no_guard()`. FastAPI calls it later,
   for every request.
3. `clear()` removes the swap after each test. The app is one object for all tests, so whatever you leave in it is still
   there for the next one.

A second test in the file, `test_without_a_key_nobody_gets_in`, does not use the fixture. For it, the real guard is in
place. Run both:

```bash run
cd /workspace/15-testing && python -m pytest -q try_override.py
```

```text
..                                                                                           [100%]
2 passed in 0.59s
```
:::

:::step{type=task task=override_db title="Your turn: a test database" file="15-testing/tests/test_items.py" line="8-21"}
Change the fixture `client`, so that every test gets a new, empty database in memory:

1. Make an engine for a database in memory, and create its tables.
2. Write a stand-in for `get_session`. It has to look like the real one in `main.py`: a function with `yield` that gives a
   session, but on your engine. Swap the two.
3. Yield a `TestClient(app)`. When the test is over, clear the swap.

You need three more imports at the top: `from sqlmodel import Session, SQLModel, create_engine`,
`from sqlmodel.pool import StaticPool`, and `get_session` from `main`, next to `app`.

To see that it works, delete the real database, run the tests, and look whether it comes back:

```bash run
cd /workspace/15-testing && rm -f lostdesk.db && python -m pytest -q
ls *.db 2>/dev/null || echo "no database file"
```

```text
.                                                                                            [100%]
1 passed in 0.79s
no database file
```

(If you kept `with TestClient(app)`, the lifespan still runs, and an empty `lostdesk.db` comes back. That does no harm:
no test writes a row into it.)

Then press **Check**. It runs your tests on a copy of Lostdesk whose real database refuses to work, so only tests that
use your swap can pass. It also logs an item in two tests of its own, to see that each one starts empty.

The usual slips, all tried:

- Without `poolclass=StaticPool`, or without `create_all`: `sqlite3.OperationalError: no such table: item`. The route
  looks into a database that has no tables.
- With brackets, `= get_test_session()`: `TypeError: <generator object ...> is not a callable object`. FastAPI wants the
  function, not what it gives back.
- The engine stands outside the fixture. Then all tests share one database, and the second test finds the rows of the
  first.
:::

:::step{type=concept title="What a good test checks"}
A test that passes proves only what it checks. For your next task, seven bugs are planted in copies of Lostdesk, and your
tests run against each copy. Each time, at least one test has to turn red. So think like somebody who might write such
a bug. Three habits help:

- **Arrange, act, assert.** Prepare the data, do the one thing that you test, then check the result. One rule per test,
  and the name of the test says the rule.
- **Check the status code, always.** A route that answers 200 instead of 201 still looks fine in a browser.
- **Compare whole answers.** A comparison with the complete dictionary or list finds a wrong field that you did not think
  of. A look at the title alone does not.

Here is a test for a rule that is not in your task, the search with `q`:

```python
def test_search_looks_into_the_title(client):
    client.post("/items", json={"title": "grey laptop bag", "category": "bag", "station": "Airport"})  # arrange
    client.post("/items", json={"title": "red scarf", "category": "clothing", "station": "Airport"})
    response = client.get("/items", params={"q": "laptop"})                                             # act
    assert [item["title"] for item in response.json()] == ["grey laptop bag"]                           # assert
```

It logs two items, one that should be found and one that should not. With only the bag on the shelf, the test would also
pass when the search does nothing at all.

**What a red test looks like.** In `try_override.py` we changed the guard's 401 to 403, as a colleague might do by
mistake, and ran its tests again:

```text
.F                                                                                           [100%]
============================================= FAILURES =============================================
________________________________ test_without_a_key_nobody_gets_in _________________________________

    def test_without_a_key_nobody_gets_in():
        response = TestClient(app).post("/notes", json={"text": "the lamp is broken"})
>       assert response.status_code == 401
E       assert 403 == 401
E        +  where 403 = <Response [403 Forbidden]>.status_code

try_override.py:48: AssertionError
===================================== short test summary info ======================================
FAILED try_override.py::test_without_a_key_nobody_gets_in - assert 403 == 401
1 failed, 1 passed in 0.66s
```

Read it from the `>`: that is the line that failed. The `E` lines below show what stood on both sides: the app gave 403,
and the test expected 401. The last line but one names the test, so you know at once which rule is broken.
:::

:::step{type=task task=write_tests title="Your turn: tests that catch bugs" file="15-testing/tests/test_items.py" line="14-25"}
Add a test for each of these rules. Each one uses your `client` fixture.

- `POST /items` answers **201** and gives back the new item: with an `id`, and with the status `held`.
- The new item can be read back with `GET /items/{id}`, and the answer is the same as the one that `POST` gave.
- `GET /items?station=...` gives the items of that station, and no others.

Run them:

```bash run
cd /workspace/15-testing && python -m pytest -q
```

```text
....                                                                                         [100%]
4 passed in 1.30s
```

Now make sure that they can fail. A test that you have never seen red proves little. In `main.py`, change
`HTTP_201_CREATED` in the decorator of `create_item` to `HTTP_200_OK`, and run the tests again. The last line should say
`1 failed, 3 passed`, or more failed, if more than one of your tests looks at the 201. Then change it back.

When all are green again, press **Check**. It runs your tests on the right app, where all of them have to pass, and on the
seven copies with a planted bug. If a bug slips through, it says which rule was broken, so you know which test to sharpen.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why does the engine of the tests need `StaticPool`?
:::
- [x] The test and the routes run in different threads, and have to share one connection
- [ ] A database in memory gets slower with every connection, and tests have to be fast
- [ ] Without it, SQLite writes the database in memory to a file when the test ends
:::explain
Without it, each thread gets a connection of its own, and each connection to `sqlite://` has its own, empty database. The
tables of the fixture would be in one, and the routes would look into another.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A fixture swaps a dependency, and nobody clears `app.dependency_overrides`. What can go wrong?
:::
- [ ] pytest stops, because a fixture has to end with a clean-up
- [ ] The rows of the test are written to `lostdesk.db` at the end
- [x] A later test still gets the swap, and tests the wrong thing
:::explain
`app` is one object, shared by every test of the run. What a test leaves in it is still there for the next one.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
All your tests are green. What do you know now?
:::
- [ ] That there are no bugs in Lostdesk
- [x] That Lostdesk keeps the rules that your tests check
- [ ] That every line of `main.py` was run at least once
:::explain
Tests are only as good as the mistakes that they can catch. That is why the check plants bugs. (Which lines were run at
all is another question. There is a tool that answers it: "Go deeper" names it.)
:::
:::

:::step{type=deep-dive title="Go deeper: what else gets tested"}
**Refused input.** One more line, `assert client.post("/items", json={"title": "ab", ...}).status_code == 422`, keeps a
rule from getting lost when somebody tidies up the models.

**One test, many inputs.** `@pytest.mark.parametrize("title", ["", "ab", "x" * 61])` above a test runs it three times, and
gives the next value to its parameter `title` each time.

**Async tests.** `TestClient` can call `async def` routes too, so most apps never need more. When the test itself has to
`await` something, FastAPI's docs have a page for it: "Async Tests".

**Coverage.** The plugin `pytest-cov` (not installed in this lab) shows which lines no test has run. It is a map of what
is not checked yet. It cannot tell you whether the checks are good.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write and run API tests with pytest and `TestClient`, without a server.
- Use fixtures, and swap a dependency in tests with `app.dependency_overrides`.
- Give every test its own database in memory, with `sqlite://` and `StaticPool`.
- Write tests that check status codes, whole answers and filters, and read a red pytest report.

:::photo{src="/lesson-images/fastapi/fa-15-sketch.webp" alt="Sketchnote: Testing your API. Tests call the app with TestClient and check the answers, every time anything changes, on a database of their own. Flow: a fixture prepares, dependency_overrides swaps the database, the test calls the app, assert checks the answer, clear the overrides. Remember: sqlite:// with StaticPool: one in-memory database; Check status codes and whole answers; One rule per test, named after the rule; Passing tests prove only what they check." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 3. Lostdesk has a database, a package layout and tests. Next, Part 4: production, starting
with passwords and tokens.
:::
