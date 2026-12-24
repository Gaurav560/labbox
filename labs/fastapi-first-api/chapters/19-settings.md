:::step{type=story title="How long did that take, and where does it run?"}
Two production questions arrive in the same week. A station screen feels slow: which requests are slow, and by how
much? And Lostdesk is about to run in three places, a laptop, a test server and the real one, each with a different
app name, photo limit and allowed website. Editing the code for each would be asking for mistakes.

Railways care about both: every platform has a clock everyone can trust, and every train carries its own timetable
without the station being rebuilt.

:::photo{src="/lesson-images/fastapi/station-clock.webp" alt="A round station clock with a white face and black numbers hanging under a platform roof, showing about twenty-five past four, with railway tracks and a sky behind it" credit="Panamitsu" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Clock_at_Wellington_railway_station.jpg"}
One of the clocks above the platforms of Wellington railway station, New Zealand.
:::

:::mission
Add a middleware that times every request in an `X-Process-Time` header, and move the app's settings into a
`Settings` class that reads environment variables.
:::
:::

:::step{type=try title="Two things that are missing" file="19-settings/main.py" line="8-32"}
Stop the server of the last chapter (**Ctrl + C** in its terminal). Start this chapter's Lostdesk there, and tell it at the
same time that photos may have 5 MB here:

```bash run
cd /workspace/19-settings && LOSTDESK_MAX_PHOTO_MB=5 fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

`LOSTDESK_MAX_PHOTO_MB=5` in front of the command is an **environment variable**: a named value that the system hands to a
program when it starts. (To keep the file short, this chapter's Lostdesk has only two routes and one item. In the capstone,
everything comes together.) In the second terminal, ask for the items with all headers (`-i`), and for the settings:

```bash run
curl -s -i localhost:8000/items; echo
curl -s localhost:8000/info; echo
```

```text
HTTP/1.1 200 OK
date: Wed, 23 Dec 2026 23:01:30 GMT
server: uvicorn
content-length: 45
content-type: application/json
vary: Origin

{"items":[{"id":1,"title":"black umbrella"}]}
{"app_name":"Lostdesk","max_photo_mb":2}
```

No header says how long the request took. And the limit is still 2: nobody in `main.py` reads the environment, because the
three values at the top are written into the code. You will repair both.
:::

:::step{type=concept title="Middleware: code around every request"}
Start with the time. You could measure it inside every route, but then you write the same lines again and again, and forget
one. A **middleware** is a function that every request passes through on its way in, and every response on its way out,
whatever the route. It always has the same shape:

```python
@app.middleware("http")
async def name_of_your_choice(request: Request, call_next):
    ...                                    # before the route
    response = await call_next(request)    # everything else: other middlewares, dependencies, your route
    ...                                    # after the route
    return response
```

- `request` is the request as it came in. `request.method` is its method, like `GET`, and `request.url.path` is its path, like
  `/items`.
- `call_next` is a function that FastAPI gives you. It passes the request on, and gives back the response. It is an
  `async` function, so it needs an `await` (chapter 18).
- The middleware has to `return` the response. Otherwise the client gets nothing.

Press Play to follow one request through Lostdesk's two middlewares, as they will be after your first task. The timer is the
one that you will write. The outer one, called CORS, comes later in this chapter, and so does the header `Origin`; for now,
take it as one more function around the app:

:::diagram{name="fastapi-middleware"}
Every request passes through each middleware on the way in and back out, so one function can time or label them all.
:::
:::

:::step{type=predict title="Guess first"}
:::question
A middleware adds a header to the response. Somebody asks for `/no-such-page`, and there is no route for it. What does the
client get?
:::
- [ ] 404, without the header, because no route ran
- [x] 404, with the header
- [ ] The header with an empty 200 answer, because the middleware ran
:::explain
A 404 is a response like any other, and it passes the middleware on its way out. The next step shows it.
:::
:::

:::step{type=example title="Worked example: a number for every request" file="19-settings/try_middleware.py" line="6-29"}
`try_middleware.py` is a small app of its own. Its middleware, the doorman, writes down who comes, gives every request a
number, and tells the client that number in a header:

```python
@app.middleware("http")
async def doorman(request: Request, call_next):
    seen.append(request.url.path)
    number = len(seen)
    print(f"{number} in:  {request.method} {request.url.path}")
    response = await call_next(request)
    print(f"{number} out: {response.status_code}")
    response.headers["X-Request-Number"] = str(number)
    return response
```

`response.headers` works like a dictionary. Its values have to be texts, so the number goes through `str(...)`; an f-string
does it too. The script sends two requests with the `TestClient`, so no server is needed:

```bash run
cd /workspace/19-settings && python3 try_middleware.py
```

```text
1 in:  GET /lines
  the route runs
1 out: 200
  the client got 200 and X-Request-Number: 1
2 in:  GET /no-such-page
2 out: 404
  the client got 404 and X-Request-Number: 2
```

Read it from the top: first the part before `call_next`, then the route, then the part after it. The second request has no
route, and gets its number all the same.

Headers that a company makes up for itself often start with `X-`. The internet standards have advised against it since 2012,
but the habit is alive, and you will meet it in many APIs.
:::

:::step{type=task task=timing_header title="Your turn: time every request" file="19-settings/main.py" line="15-20"}
Every response of Lostdesk should say how long it took, in a header `X-Process-Time`, as a number of milliseconds and the
word `ms`, like `0.42 ms`. That includes a 404.

You need a clock. `time.perf_counter()` is made for measuring short times: it gives a number of **seconds**. One reading alone
means nothing, but the difference between two readings is the time in between, as in `try_gather.py` of chapter 18.

Write it above the CORS part, where the TODO stands. Then ask for a page that exists, and for one that does not. `grep -i`
shows only the lines with "process", in capitals or not:

```bash run
curl -s -i localhost:8000/items | grep -i process
curl -s -i localhost:8000/no-such-page | grep -i process
```

```text
x-process-time: 1.22 ms
x-process-time: 0.17 ms
```

Your numbers will differ. (Capitals do not matter in the names of headers.) When you see two lines, press **Check**. It also
measures a route that waits for 80 milliseconds.

Three usual slips, all tried:

- No `return response`: every request gets 500, and the server's terminal says `TypeError: 'NoneType' object is not callable`.
- No `await` in front of `call_next`: `AttributeError: 'coroutine' object has no attribute 'headers'`.
- Seconds with `ms` behind them: `0.00 ms` everywhere. A second has 1000 milliseconds.
:::

:::step{type=concept title="CORS: which websites may call Lostdesk" file="19-settings/main.py" line="22-27"}
The second middleware is there already. The station screens are a web page from another address,
`https://screens.metro.example`. Browsers protect people with a rule from Netscape's early days (1995), the **same-origin
policy**: JavaScript on one site may not read answers from another site, unless that other site says it may. It says so with
**CORS** (Cross-Origin Resource Sharing): response headers that name the sites which are allowed.

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN],
    allow_methods=["GET"],
    allow_headers=["*"],
)
```

A browser puts the site that a page came from into the header `Origin`. You can play the browser with curl. First the
station screens, then some other site:

```bash run
curl -s -i localhost:8000/items -H "Origin: https://screens.metro.example"; echo
curl -s -i localhost:8000/items -H "Origin: https://evil.example"; echo
```

```text
HTTP/1.1 200 OK
date: Wed, 23 Dec 2026 23:01:38 GMT
server: uvicorn
content-length: 45
content-type: application/json
x-process-time: 0.34 ms
access-control-allow-origin: https://screens.metro.example
vary: Origin

{"items":[{"id":1,"title":"black umbrella"}]}
HTTP/1.1 200 OK
date: Wed, 23 Dec 2026 23:01:38 GMT
server: uvicorn
content-length: 45
content-type: application/json
x-process-time: 0.44 ms
vary: Origin

{"items":[{"id":1,"title":"black umbrella"}]}
```

Both got the items! The only difference is one line, `access-control-allow-origin`. A **browser** looks for that line. When it
is missing, the browser throws the answer away, and the page never sees it. `curl`, a phone app or another server do not
care. So CORS protects people who browse the web. It does not protect your API from programs; that is the work of chapter
17's tokens.

A simple `GET` like this one goes straight out, and so does a web form. For anything more, the browser asks for permission
**first**: when the request carries JSON, when it has a header like the `Authorization` of chapter 17, or when its method is
`PUT`, `PATCH` or `DELETE`. It asks with an `OPTIONS` request, a **preflight**. Suppose that a page of the station screens
wants to do two things, read the items with a clerk's token, and log a new item with a `POST` and JSON:

```bash run
curl -s -i -X OPTIONS localhost:8000/items -H "Origin: https://screens.metro.example" -H "Access-Control-Request-Method: GET" -H "Access-Control-Request-Headers: authorization"; echo
curl -s -i -X OPTIONS localhost:8000/items -H "Origin: https://screens.metro.example" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type"; echo
```

```text
HTTP/1.1 200 OK
date: Thu, 24 Dec 2026 01:46:02 GMT
server: uvicorn
vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers, Access-Control-Request-Private-Network
access-control-allow-methods: GET
access-control-max-age: 600
access-control-allow-origin: https://screens.metro.example
access-control-allow-headers: authorization
content-length: 2
content-type: text/plain; charset=utf-8

OK
HTTP/1.1 400 Bad Request
date: Thu, 24 Dec 2026 01:46:02 GMT
server: uvicorn
vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers, Access-Control-Request-Private-Network
access-control-allow-methods: GET
access-control-max-age: 600
access-control-allow-origin: https://screens.metro.example
access-control-allow-headers: content-type
content-length: 22
content-type: text/plain; charset=utf-8

Disallowed CORS method
```

After the first answer, the browser sends the real `GET`. After the second, it sends nothing: `allow_methods` names only
`GET`, and the page gets an error. That is why a web page can often read from an API, and yet its first `POST` with JSON
fails. The site has to be allowed, and the method, and the headers too.

These two answers have no `x-process-time`. A new middleware is always laid **around** everything that is there already. CORS
was added after your timer, so it is the outer one, and it answered the preflight itself: the request never came as far as
your timer.

Keep the list of sites short and exact. `allow_origins=["*"]` lets the pages of every website in.
:::

:::step{type=concept title="Settings from the environment" file="19-settings/main.py" line="8-13"}
Now the second question: three places, and three different settings. Lostdesk's `APP_NAME`, `MAX_PHOTO_MB` and
`ALLOWED_ORIGIN` are written into the code. Engineers at Heroku, a cloud company, published a guide in 2011, "The
Twelve-Factor App", and most teams now follow its rule: whatever differs between the places where a program runs belongs in
**environment variables**. Then the code is the same everywhere.

You set one at the start of this chapter, in front of the command: `LOSTDESK_MAX_PHOTO_MB=5 fastapi dev main.py ...`. It holds
for that one program only. In production, the hosting platform sets them for you.

Inside Python, every environment variable is a text, even `5`. Somebody has to look for the right names, turn the texts into
numbers, know the defaults, and complain when a value makes no sense. You know a tool that does all of that for JSON: a
Pydantic model. The package `pydantic-settings`, which stands next to FastAPI in this lab, does it for the environment.
:::

:::step{type=example title="Worked example: the sign on the door" file="19-settings/try_settings.py" line="5-13"}
Every desk has a sign at its door. `try_settings.py` prints it:

```python
class DoorSign(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DESK_")

    station: str = "Riverside"
    opens_at: int = 8


sign = DoorSign()
print(f"{sign.station} desk: open from {sign.opens_at}:00 to {sign.opens_at + 10}:00")
```

- `BaseSettings` is a Pydantic model that fills itself from the environment. So `DoorSign()` needs nothing in its brackets.
- Each field looks for a variable with its own name, and with the prefix in front: `station` reads `DESK_STATION`. (Small
  letters or capitals, that does not matter here. Capitals are only the habit.) When there is no such variable, the field
  keeps its default. The prefix keeps your names apart from those of other programs.
- `opens_at` is an `int`, so the text `6` becomes the number 6, and the script can calculate with it.

Run it without any variable, and then with two:

```bash run
cd /workspace/19-settings && python3 try_settings.py
DESK_STATION=Airport DESK_OPENS_AT=6 python3 try_settings.py
```

```text
Riverside desk: open from 8:00 to 18:00
Airport desk: open from 6:00 to 16:00
```

And with a value that is no number?

```bash run
cd /workspace/19-settings && DESK_OPENS_AT=early python3 try_settings.py
```

The script stops with a long error. Its last lines say what is wrong:

```text
pydantic_core._pydantic_core.ValidationError: 1 validation error for DoorSign
opens_at
  Input should be a valid integer, unable to parse string as an integer [type=int_parsing, input_value='early', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/int_parsing
```

That is what you want. A typo in a setting stops the program at once, when it starts and somebody is watching, instead of at
3 a.m. with the first photo.
:::

:::step{type=example title="Worked example: a .env file"}
This one is not in your project. On a laptop it is tedious to type every variable before every start. So `pydantic-settings`
can read them from a file too:

```python
class DoorSign(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DESK_", env_file=".env")
```

The file stands next to the code, and is called `.env`:

```text
DESK_STATION=Central
DESK_OPENS_AT=7
```

1. Real environment variables win over the file. We tried it with this file and `DESK_STATION=Airport` in front of the
   command: the station was `Airport`, and it opened at 7. So production can override anything.
2. A `.env` file often holds secrets. Keep it out of git: write its name into the file `.gitignore`.
:::

:::step{type=task task=settings_env title="Your turn: a Settings class" file="19-settings/main.py" line="8-32"}
Let the environment decide:

- A class `Settings` reads `LOSTDESK_APP_NAME`, `LOSTDESK_MAX_PHOTO_MB` and `LOSTDESK_ALLOWED_ORIGIN`. The fields are called
  `app_name`, `max_photo_mb` and `allowed_origin`. Their defaults are the values that stand in the code today.
- One object of it is called `settings`, and the whole file uses it. The three constants are used in four places: look for
  each of them, and then delete the constants.

Stop the server with **Ctrl + C**, and start it again with two variables. (A program reads its environment only when it
starts. A variable that you set in another terminal never reaches it.)

```bash run
cd /workspace/19-settings && LOSTDESK_MAX_PHOTO_MB=5 LOSTDESK_APP_NAME="Lostdesk Airport" fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

```bash run
curl -s localhost:8000/info; echo
```

```text
{"app_name":"Lostdesk Airport","max_photo_mb":5}
```

`/docs` has the new name at the top as well. Then press **Check**. It starts Lostdesk without any variable, and then with all
three, and it asks for permission as a website, as you did with the preflight.

The usual slips: an old constant that is still used in one of the four places, and `settings = Settings` without the
brackets. That is the class itself, not an object of it. Lostdesk then does not start, and its long error ends with
`AttributeError: app_name`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
In a middleware, when does the code after `await call_next(request)` run?
:::
- [ ] Before the route, while the request is still on its way in
- [ ] Only when the route has raised an error
- [x] When the response is on its way out
:::explain
`call_next` runs the rest of the app and gives back its response. The middleware can still change it, for example add a header.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Lostdesk allows only `https://screens.metro.example`. A Python script on some server calls Lostdesk directly. Does CORS stop
it?
:::
- [x] No, only browsers care about CORS
- [ ] Yes, because the script sends no `Origin` header
- [ ] Yes, except for `GET`, which is in `allow_methods`
:::explain
CORS stops the JavaScript of other websites, inside a browser, from reading answers. Who may use the API at all is decided
by the tokens of chapter 17.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Somebody sets `LOSTDESK_MAX_PHOTO_MB=lots`. When does Lostdesk notice?
:::
- [ ] With the first photo that is larger than 2 MB
- [ ] Never: it takes the default, because the value makes no sense
- [x] When it starts: it refuses to
:::explain
`Settings()` runs while the file is loaded, and checks every value. So a bad setting never meets a request.
:::
:::

:::step{type=deep-dive title="Go deeper: where the time goes, more middleware, and settings in tests"}
**How long, and why?** `X-Process-Time` says that a request took 122 ms. It does not say what took so long. FastAPI can tell
you: since version 0.142 (September 2026) it measures the parts of every request by itself. `try_trace.py` collects these
parts for one request and prints them:

```bash run
cd /workspace/19-settings && python3 try_trace.py
```

```text
  122.4 ms  GET /items/{item_id}
   20.7 ms  fastapi.dependencies
  100.1 ms  fastapi.endpoint
    0.0 ms  fastapi.serialization
   50.3 ms  fastapi.background_task
```

The route itself is the slow part, and a dependency adds 21 ms. The background task took 50 ms, but the client did not wait
for it: the first line was over before. The record of one request is called a **trace**, and the standard for it is
**OpenTelemetry**. A real service sends its traces to a program that keeps and draws them. And when one service asks
another, the number of the trace travels along in a header, `traceparent`, so that both show up in the same picture.
FastAPI's page "OpenTelemetry" has the settings.

**Ready-made middleware.** FastAPI and Starlette ship several: `GZipMiddleware` compresses large answers,
`TrustedHostMiddleware` refuses requests for host names you do not serve, `HTTPSRedirectMiddleware` sends plain HTTP
to HTTPS. They are added with `app.add_middleware(...)`, and the last one added is the outermost.

**Headers of your own, and browsers.** JavaScript on another website sees only a few standard headers of an answer. If the
station screens should read `X-Process-Time`, name it in `CORSMiddleware`, with `expose_headers=["X-Process-Time"]`. If they
should also send cookies along, set `allow_credentials=True`. Then none of the lists may be `["*"]`: every site, method and
header has to be named.

**Settings as a dependency.** FastAPI's "Settings and Environment Variables" page shows a `get_settings()` dependency
(cached with `functools.lru_cache`), so tests can override the settings with `app.dependency_overrides`, exactly as
chapter 15 overrode the database.

**Secrets.** Chapter 16's `SECRET_KEY` belongs here: `secret_key: str` with **no default**, so the server cannot start
without it.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write an HTTP middleware with `@app.middleware("http")` and `call_next`, and add headers to every response.
- Explain the same-origin policy and CORS, configure `CORSMiddleware`, and read a preflight.
- Read settings from environment variables with a `BaseSettings` class and a prefix, checked at start-up.
- Keep what differs between laptop, test and production out of the code.

:::photo{src="/lesson-images/fastapi/fa-19-sketch.webp" alt="Sketchnote: Middleware, CORS and settings. Middleware wraps every request on the way in and out. Settings come from environment variables, checked at start-up. Flow: request in, middleware before, call_next runs the app, middleware after, response out. Remember: CORS tells browsers which websites may read the answers; CORS does not stop curl or other servers; BaseSettings reads LOSTDESK_ variables with types; A bad setting stops the server at start-up." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 20: live updates, so station screens see new finds the moment they are logged.
:::
