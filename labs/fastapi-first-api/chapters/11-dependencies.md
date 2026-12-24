:::step{type=story title="The same five lines, everywhere"}
Open this chapter's `main.py` and look for repetition. `GET /items` reads `offset` and `limit` with their rules;
`GET /reports` will need exactly the same. `POST /items` checks the desk key by hand; `DELETE /items/{item_id}` needs
the same check, and does not have it. So anyone, with no key at all, can delete an item today.

Copying code between routes fails in a familiar way: one copy gets fixed, another is forgotten. FastAPI's answer is a
**dependency**: write the shared piece once, as a function, and let every route that needs it say so.

:::mission
Write `paginate`, a dependency both lists use, and `require_desk`, a dependency that guards `POST /items` and
`DELETE /items/{item_id}` and tells `POST` which desk logged the item.
:::
:::

:::step{type=try title="An item gone in one command" file="11-dependencies/main.py" line="30-58"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/11-dependencies && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

In the second terminal, delete an item without any key. Then ask both lists for two entries:

```bash run
curl -s -w "  %{http_code}\n" -X DELETE localhost:8000/items/1
curl -s "localhost:8000/items?limit=2"; echo
curl -s "localhost:8000/reports?limit=2"; echo
```

```text
  204
{"items":[{"id":2,"title":"blue school bag","logged_at":"Riverside"},{"id":3,"title":"silver phone","logged_at":"Riverside"}]}
{"reports":[{"id":1,"title":"grey laptop bag"},{"id":2,"title":"child's water bottle"},{"id":3,"title":"red scarf"},{"id":4,"title":"reading glasses"}]}
```

204: the umbrella is gone, and nobody asked for a key. The items came two at a time. The reports did not, because
their route knows no `limit` and ignored it.
:::

:::step{type=concept title="A function FastAPI calls for you"}
A dependency is an ordinary function. Its parameters are read from the request exactly like a route's parameters: query
parameters, headers, path parameters, even a body. Here is one that is not in your project. Station screens in two
languages call Lostdesk, and it finds out which language a screen wants:

```python
def language(accept_language: Annotated[str | None, Header()] = None) -> str:
    if accept_language and accept_language.startswith("hi"):
        return "hi"
    return "en"
```

A route asks for its result with `Depends`:

```python
from fastapi import Depends

@app.get("/welcome")
def welcome(lang: Annotated[str, Depends(language)]):
    return {"message": "स्वागत है" if lang == "hi" else "Welcome"}
```

You never call `language` yourself. For each request, FastAPI sees `Depends(language)`, reads the header for it, calls
it, and passes what it gives back as `lang`. A screen that sends `Accept-Language: hi-IN` gets `{"message":"स्वागत है"}`,
and one that sends nothing gets `{"message":"Welcome"}`. If you change the rule later (adding Marathi, say), you change
one function, and every route follows.

Because that `Annotated[...]` is long, it is usual to name it once:

```python
LangDep = Annotated[str, Depends(language)]


@app.get("/welcome")
def welcome(lang: LangDep): ...
```
:::

:::step{type=history title="Where the name comes from"}
The idea is older than FastAPI. Programs had long passed objects the things they need instead of letting them build
those things themselves, and in January 2004 the software writer Martin Fowler gave the pattern its name in an essay,
"Inversion of Control Containers and the Dependency Injection pattern". The thing a piece of code needs is its
**dependency**; handing it over from outside is **injecting** it.

Java's Spring framework made it everyday practice (LabBox's Spring Boot course, chapter 6, shows its version). FastAPI's
`Depends` is a light Python take on the same idea: you declare what a route needs, and the framework provides it.
:::

:::step{type=example title="Worked example: two values in one"}
This is not in your project either. Several routes about trains let the caller choose a time window, from one time to
another. A function gives back one thing, so the two times travel together in a small model:

```python
class Window(BaseModel):
    after: str
    before: str


def time_window(
    after: Annotated[str, Query(pattern=r"^\d\d:\d\d$")] = "00:00",
    before: Annotated[str, Query(pattern=r"^\d\d:\d\d$")] = "23:59",
) -> Window:
    return Window(after=after, before=before)


WindowDep = Annotated[Window, Depends(time_window)]


@app.get("/trains")
def list_trains(window: WindowDep):
    return {"trains": [t for t in TRAINS if window.after <= t <= window.before]}
```

1. `time_window` has two query parameters, each with its rule and its default, written as in a route.
2. It puts both into a `Window` and gives that back.
3. The route takes the `Window` and uses `window.after` and `window.before`. It does not know that they came from the
   query, and it does not repeat their rules.

`GET /trains?after=08:05&before=08:20` answers `{"trains":["08:09","08:16"]}`. `GET /trains?after=8` is refused with a
422, `String should match pattern '^\d\d:\d\d$'`. And every other route that takes a `WindowDep` behaves the same.
:::

:::step{type=task task=pagination_dep title="Your turn: paginate" file="11-dependencies/main.py" line="12-41"}
Both lists of Lostdesk should come a page at a time. Write a dependency `paginate` that reads `offset` and `limit` with
the rules `GET /items` has today, and gives both back together, in a small model of your own (`Page` is a good name).
Then let `GET /items` **and** `GET /reports` use it. When it works:

```bash run
curl -s "localhost:8000/reports?offset=1&limit=2"; echo
curl -s -w "  %{http_code}\n" "localhost:8000/reports?limit=50"
```

```text
{"reports":[{"id":2,"title":"child's water bottle"},{"id":3,"title":"red scarf"}]}
{"detail":[{"type":"less_than_equal","loc":["query","limit"],"msg":"Input should be less than or equal to 20","input":"50","ctx":{"le":20}}]}  422
```

Then open `/docs`: `GET /reports` now lists `offset` and `limit`, with their minimum, maximum and defaults, though the
route itself never mentions them. Press **Check**.

The usual slip: `Depends(paginate())`, with brackets. That calls the function once, while the file loads, and hands its
result to `Depends`. The app does not start: `TypeError: Page(offset=0, limit=10) is not a callable object`. `Depends`
wants the function itself, so that FastAPI can call it for each request.
:::

:::step{type=concept title="A guard that stops the request"}
A dependency can also refuse. This one is not in your project. Some stations are closed for repairs, and no route about
a station should work for a closed one. The dependency reads `station` from the path and raises:

```python
def open_station(station: str) -> str:
    if station in CLOSED:
        raise HTTPException(status_code=503, detail=f"{station} is closed for repairs")
    return station
```

A route that needs the value takes it as a parameter, as before. A route that needs only the guard has no use for the
value. There the dependency goes into the decorator, in a list:

```python
@app.get("/stations/{station}/trains")
def station_trains(name: Annotated[str, Depends(open_station)]):
    return {"station": name, "trains": TRAINS}


@app.post("/stations/{station}/help", status_code=202, dependencies=[Depends(open_station)])
def call_help():
    return {"message": "someone is on the way"}
```

For the closed station Old Market, both routes answer `{"detail":"Old Market is closed for repairs"}` with 503, and
neither function runs. (Since FastAPI 0.167, December 2026, that list also takes the short name: with
`OpenStation = Annotated[str, Depends(open_station)]` you may write `dependencies=[OpenStation]`.)

Your second task is a guard called `require_desk`. Press Play to follow a `DELETE` through it (`DeskDep` is its short
name there):

:::diagram{name="fastapi-dependency"}
Dependencies run before the route; one that raises stops the request, one that returns hands its value to the route.
:::
:::

:::step{type=predict title="Guess first"}
:::question
A guard on `DELETE /items/{item_id}` raises `HTTPException(status_code=401)`. What happens to the function
`delete_item`?
:::
- [ ] It runs, and the 401 is sent afterwards
- [ ] It runs, with `None` instead of the item's id
- [x] It never runs: the 401 is the answer
:::explain
Dependencies run first. A dependency that raises ends the request right there, exactly as if the route had raised.
:::
:::

:::step{type=task task=desk_dep title="Your turn: require_desk" file="11-dependencies/main.py" line="16-58"}
Write `require_desk`. It reads the header `X-Desk-Key`, answers 401 when the key is not in `DESK_KEYS`, and otherwise
gives back the desk's station. Use it twice:

- on `DELETE /items/{item_id}`, as a guard: no key or a wrong key gives 401, and the item stays;
- on `POST /items`, as a parameter, so that `logged_at` records the desk's station. Then remove the hand-written check
  there, so that the rule stands in one place.

When it works, a visitor without a key and the Airport desk get different answers:

```bash run
curl -s -w "  %{http_code}\n" -X DELETE localhost:8000/items/1
curl -s -w "  %{http_code}\n" --json '{"title": "red scarf"}' localhost:8000/items
curl -s -w "  %{http_code}\n" --json '{"title": "red scarf"}' -H "X-Desk-Key: airport-desk-2" localhost:8000/items
curl -s -w "  %{http_code}\n" -X DELETE -H "X-Desk-Key: airport-desk-2" localhost:8000/items/1
```

```text
{"detail":"Only staff at a desk can do this"}  401
{"detail":"Only staff at a desk can do this"}  401
{"id":7,"title":"red scarf","logged_at":"Airport"}  201
  204
```

Then press **Check**.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Where does a dependency's own parameter, like `limit`, come from?
:::
- [ ] From the route, which has to pass it on
- [x] From the request, as in a route
- [ ] From its default, because nobody calls it
:::explain
FastAPI treats a dependency's parameters like a route's: query, path, header, body, or even another dependency.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
When does a dependency go in `dependencies=[...]` instead of the parameters?
:::
- [x] When the route has no use for its value
- [ ] When it raises an exception to stop the route
- [ ] When it reads a header and not the query
:::explain
A guard whose answer the route does not use goes in the decorator; a dependency whose value the route uses is a
parameter.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Three routes use `PageDep`. You change `le=20` to `le=50` in `paginate`. How many routes change?
:::
- [ ] Only the first one in the file
- [x] All three
- [ ] None, until you edit each route too
:::explain
That is the point of a dependency: one definition, used everywhere.
:::
:::

:::step{type=deep-dive title="Go deeper: dependencies of dependencies, classes, and caching"}
**Sub-dependencies.** A dependency can itself use `Depends`. Chapter 17's `get_current_user` depends on the token,
which depends on the `Authorization` header; FastAPI works out the order.

**Classes as dependencies.** `Depends(Paging)` with a class works too: FastAPI calls the class, so its `__init__`
parameters are read from the request, and the route gets the object.

**Once per request.** If two dependencies of one route both depend on `paginate`, FastAPI calls `paginate` only once
for that request and reuses the result. (`Depends(paginate, use_cache=False)` turns that off.)

**For every route.** `FastAPI(dependencies=[Depends(require_api_key)])` applies a guard to the whole app, and
`APIRouter(dependencies=[...])` (chapter 14) to one group of routes.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write a dependency: a plain function whose parameters FastAPI reads from the request.
- Use it with `Annotated[..., Depends(...)]`, and give that a short name like `PageDep`.
- Write a guard that raises before the route runs, and attach it with `dependencies=[...]`.
- Explain dependency injection: the route declares what it needs, and FastAPI provides it.

:::photo{src="/lesson-images/fastapi/fa-11-sketch.webp" alt="Sketchnote: Dependencies. A dependency is a function FastAPI calls for you before the route. It can give the route a value, or stop the request. Flow: the request arrives, FastAPI sees Depends, it reads the dependency's own parameters, the dependency runs, its value reaches the route. Remember: Annotated[T, Depends(f)], often named like PageDep; A dependency that raises stops the route from running; A guard with no value goes in dependencies=[...]; Change the dependency once; every route follows." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 12: a real database, with a dependency that opens and closes a session for every request.
:::
