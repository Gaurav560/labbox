:::step{type=story title="Why does matching an item take a second and a half?"}
When a clerk matches a found item to a passenger's report, Lostdesk sends the passenger a text message: "your laptop
bag has been found". The company that delivers the text messages is slow to answer, like many outside services. So the
clerk presses the button, and looks at an unfinished page for a second and a half. Every time.

All of that is spent waiting for someone else's server. Waiting is what web servers do most: for databases, for other
APIs, for files. Today you learn the two tools FastAPI gives you for it: **background tasks**, for work the client need
not wait for, and **async**, for doing several waits at once.

:::mission
Send the text message after the answer has gone, as a background task, and make `GET /search` run its two slow
searches at the same time with `asyncio.gather`.
:::
:::

:::step{type=try title="Hold the stopwatch" file="18-background/main.py" line="16-53"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/18-background && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

Two of its routes are slow. In the second terminal, match item 1 with report 1, and then search for a laptop. With `-w`,
curl prints something after the answer, here the seconds that it took:

```bash run
curl -s -w "\n%{time_total} s\n" -X POST localhost:8000/items/1/match/1
curl -s -w "\n%{time_total} s\n" "localhost:8000/search?q=laptop"
```

```text
{"item_id":1,"report_id":1,"notice":"queued"}
1.509227 s
{"reports":["grey laptop bag"],"logs":["grey laptop bag seen at Tech Park"]}
0.802780 s
```

No real text message leaves this machine. `send_text_message` waits for 1.5 seconds, as a real service might, and then it
writes a line into a file, `outbox.log`:

```bash run
cat /workspace/18-background/outbox.log
```

```text
to 98200 11111: Lostdesk: a grey laptop bag has been found. Bring ID to the Tech Park desk.
```

Look at the first answer again. It says `"notice":"queued"`, which means "waiting for its turn". That is not true yet: the
message was sent first, and only then did the clerk get an answer.
:::

:::step{type=example title="Worked example: answer first, then print" file="18-background/try_waiting.py" line="10-19"}
The clerk does not need to know that the text message has arrived, only that the match is recorded. So the message can
go out **after** the answer. FastAPI has a ready tool for that: `BackgroundTasks`.

`try_waiting.py` is a small app of its own, with another slow thing in it: an old label printer.

```python
def print_label(item_id: int) -> None:
    """The label printer at the desk is old: one label takes two seconds."""
    time.sleep(2)
    print(f"label for item {item_id} printed", flush=True)


@app.post("/labels/{item_id}")
def order_label(item_id: int, background_tasks: BackgroundTasks):
    background_tasks.add_task(print_label, item_id)
    return {"item_id": item_id, "label": "ordered"}
```

- FastAPI fills in a parameter of the type `BackgroundTasks` by itself, like a dependency. The client sends nothing for it.
- `add_task(print_label, item_id)` does **not** call `print_label`. It only notes: "later, call this function, with this
  argument". So the function stands there without brackets, and its arguments follow, with commas between them.
- FastAPI sends the answer, and **then** it works through its notes.

Stop Lostdesk in the first terminal with **Ctrl + C**, and start this app there:

```bash run
cd /workspace/18-background && fastapi dev try_waiting.py --host 0.0.0.0 --port 8000
```

Order a label in the second terminal, and then look at the first one:

```bash run
curl -s -w "\n%{time_total} s\n" -X POST localhost:8000/labels/7
```

```text
{"item_id":7,"label":"ordered"}
0.017604 s
```

The answer was there after 18 milliseconds, although the printer needs two seconds. In the server's terminal you see both:
first the request that was answered, and two seconds later the label.

```text
127.0.0.1:56238 - "POST /labels/7 HTTP/1.1" 200
label for item 7 printed
```
:::

:::step{type=task task=notify_background title="Your turn: a background task" file="18-background/main.py" line="35-44"}
Let the clerk go on with their work:

- `match` answers at once. The answer itself stays as it is, and now `queued` is true.
- The passenger still gets the text message, once, after the answer has gone: as a background task.
- For an item or a report that does not exist, the answer is still 404, and no message goes out.

Stop the small app, and start Lostdesk again in the first terminal:

```bash run
cd /workspace/18-background && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

When your change works, the answer is there at once, and the line in `outbox.log` comes later. These commands look into
the file right after the answer, and again after two seconds:

```bash run
curl -s -w "\n%{time_total} s\n" -X POST localhost:8000/items/1/match/1
cat /workspace/18-background/outbox.log
echo "two seconds later:"
sleep 2
cat /workspace/18-background/outbox.log
```

```text
{"item_id":1,"report_id":1,"notice":"queued"}
0.010753 s
to 98200 11111: Lostdesk: a grey laptop bag has been found. Bring ID to the Tech Park desk.
two seconds later:
to 98200 11111: Lostdesk: a grey laptop bag has been found. Bring ID to the Tech Park desk.
to 98200 11111: Lostdesk: a grey laptop bag has been found. Bring ID to the Tech Park desk.
```

The first line is an old one, from your try with the stopwatch. Every match adds a line, so you may have more of them. What
counts: the second look shows one line more than the first. Then press **Check**.

The usual slip: `send_text_message(...)` with its brackets, inside `add_task`. Then Python calls it at once, the clerk waits
for 1.5 seconds as before, and `add_task` gets only its result, `None`. After the answer, the server's terminal says
`TypeError: the first argument must be callable`: what you gave it is not a function.
:::

:::step{type=history title="How Python learned to wait"}
For most of its life, Python ran one thing at a time per thread: while a function waited for the network, its
thread sat idle. Running many threads helps, but each costs memory, and a server with thousands of slow connections
runs out.

- **2009**: Node.js showed that one thread can serve thousands of connections if nothing ever blocks it: an **event
  loop** switches to other work whenever a task is waiting.
- **2014**: Python 3.4 adds `asyncio`, an event loop for Python.
- **2015**: Python 3.5 adds the keywords `async` and `await` (PEP 492), which make such code read like normal code.
- **2018**: FastAPI is built on Starlette and ASGI, so `async def` routes run on an event loop from the start.
:::

:::step{type=concept title="One loop, and what blocks it"}
An `async def` function can `await` something slow. At each `await` it pauses and hands the event loop back, and the loop
serves other requests in the meantime. When the wait is over, the function goes on where it stopped. Press Play:

:::diagram{name="fastapi-event-loop"}
await gives the loop back while waiting; time.sleep inside async def holds it, and every other request waits too.
:::

The word `async` alone does nothing for you. What counts is the `await` inside. `time.sleep` is an ordinary function: it
knows nothing about the event loop, and simply stops everything until the time is over.
:::

:::step{type=example title="Worked example: five requests at the same moment" file="18-background/try_waiting.py" line="22-37"}
See it for yourself. The small app has three more routes. Each of them waits one second, each in another way:

```python
@app.get("/awaits")
async def awaits():
    await asyncio.sleep(1)
    return "done"


@app.get("/blocks")
async def blocks():
    time.sleep(1)
    return "done"


@app.get("/thread")
def in_a_thread():
    time.sleep(1)
    return "done"
```

Stop Lostdesk, and start the small app once more in the first terminal:

```bash run
cd /workspace/18-background && fastapi dev try_waiting.py --host 0.0.0.0 --port 8000
```

Now send **five requests at the same moment**, from the second terminal. `[1-5]` makes five addresses out of one (the routes
ignore the `n`), `-Z --parallel-immediate` sends them all at once, and each one prints how long it had to wait:

```bash run
curl -s -Z --parallel-immediate -o /dev/null -w "%{time_total} s\n" "localhost:8000/awaits?n=[1-5]"
```

```text
1.001693 s
1.001727 s
1.001808 s
1.001869 s
1.001912 s
```

All five waits lie on top of each other. Now the route with `time.sleep` inside `async def`:

```bash run
curl -s -Z --parallel-immediate -o /dev/null -w "%{time_total} s\n" "localhost:8000/blocks?n=[1-5]"
```

```text
1.001006 s
2.001789 s
3.002073 s
4.002626 s
5.003110 s
```

This is the classic mistake. While one request sleeps, the loop is stuck, so the five are served one after the other. The
last one waits five seconds, for a route that needs one. And with plain `def`?

```bash run
curl -s -Z --parallel-immediate -o /dev/null -w "%{time_total} s\n" "localhost:8000/thread?n=[1-5]"
```

```text
1.002651 s
1.002745 s
1.003302 s
1.003464 s
1.003584 s
```

That surprises many people. It is `time.sleep` again, but nobody has to queue. FastAPI runs a plain `def` route in a
**thread** beside the loop, so only that thread stands still. This is also why the routes with a database `Session` in
chapters 12 to 14 are plain `def`: they wait without `await`.

The rule of thumb from FastAPI's docs:

| Your route | Write |
|---|---|
| waits only with `await`, for a library that is made for it, like `httpx.AsyncClient` | `async def` |
| waits for a library without `await`, like our `Session` | `def` |
| you are not sure | `def` |
:::

:::step{type=predict title="Guess first"}
:::question
Three lookups take 0.3, 0.5 and 0.2 seconds, and none of them needs the answer of another. They are all started at the same
moment. When do you have all three answers?
:::
- [ ] After 1.0 s, the three times added up
- [x] After 0.5 s, when the slowest is done
- [ ] After 0.2 s, when the first of them is ready
:::explain
They wait at the same time, so the total is as long as the slowest one. The next step measures it.
:::
:::

:::step{type=example title="Worked example: three questions at once" file="18-background/try_gather.py" line="6-27"}
How do you start several waits at the same time? `try_gather.py` asks three stations for a lost umbrella. No server is needed
for it. Its function `ask` waits a little, and then answers:

```python
async def ask(station: str, seconds: float) -> str:
    await asyncio.sleep(seconds)
    print(f"  {station} has answered")
    return f"{station}: nothing found"
```

An `async def` function has a special habit: calling it does not run it. `ask("Airport", 0.3)` only prepares the work, and
`await` runs it, and waits for the end. So three lines with `await` run one after the other. `asyncio.gather` takes several
prepared calls, starts them all, and waits until the last one is done:

```python
airport = await ask("Airport", 0.3)
central = await ask("Central", 0.5)
riverside = await ask("Riverside", 0.2)

airport, central, riverside = await asyncio.gather(ask("Airport", 0.3), ask("Central", 0.5), ask("Riverside", 0.2))
```

The script does it both ways:

```bash run
cd /workspace/18-background && python3 try_gather.py
```

```text
one after the other
  Airport has answered
  Central has answered
  Riverside has answered
  1.00 s
all at the same time
  Riverside has answered
  Airport has answered
  Central has answered
  0.50 s
Airport: nothing found
Central: nothing found
Riverside: nothing found
```

- One second became half a second: as long as the slowest lookup.
- In the second part Riverside answered first, but its result still stands in the third place. `gather` gives the results
  back **in the order in which you passed the calls**.
- `asyncio.run(main())`, the last line of the script, starts an event loop. In FastAPI the server has started one already, so
  a route only needs the `await`.
:::

:::step{type=task task=parallel_search title="Your turn: two searches at once" file="18-background/main.py" line="47-53"}
`GET /search` asks two slow services, `search_reports` and `search_station_logs`. Each needs about 0.4 seconds, and the
route waits for the first before it asks the second. But neither needs the answer of the other.

Make `search` ask both at the same time, with `asyncio.gather`. Its answer stays the same: what `search_reports` found
under `reports`, and what `search_station_logs` found under `logs`.

Stop the small app, and start Lostdesk again in the first terminal:

```bash run
cd /workspace/18-background && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

When it works, a search takes half as long as before:

```bash run
curl -s -w "\n%{time_total} s\n" "localhost:8000/search?q=laptop"
```

```text
{"reports":["grey laptop bag"],"logs":["grey laptop bag seen at Tech Park"]}
0.402113 s
```

Then press **Check**. It looks whether both searches are on their way before one of them is done.

Two usual slips, both with `Internal Server Error` as the answer. The server's terminal shows the reason:

- An `await` in front of each search, inside the brackets of `gather`. Then they run one after the other again, and `gather`
  gets two finished lists: `TypeError: unhashable type: 'list'`.
- No `await` in front of `asyncio.gather`: `RuntimeError: await wasn't used with future`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
When does a function run that was given to `background_tasks.add_task`?
:::
- [ ] At once, while the route is still working
- [ ] When the server has no other requests to serve
- [x] After the answer has been sent
:::explain
That is the whole point: the client has its answer, and does not wait for the rest.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
An `async def` route waits three seconds for an old library that does not know `await`. What happens to all other requests
in that time?
:::
- [x] They wait too
- [ ] They are served, because the route is `async`
- [ ] They get an error, because the server is busy
:::explain
Only `await` gives the loop back. A call without it, inside `async def`, behaves like `/blocks`. Use a plain `def` route, or a
library that is made for async.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`x, y = await asyncio.gather(slow(), quick())`, and `quick` is done first. What is in `x`?
:::
- [ ] The result of `quick`, because it was ready first
- [ ] A list with both results
- [x] The result of `slow`, the first one passed
:::explain
The results come back in the order in which you passed the calls. So you always know which is which, however long each of
them takes.
:::
:::

:::step{type=deep-dive title="Go deeper: queues, threads, and the database with await"}
Background tasks run inside the same server process, after the response. That is perfect for small, quick jobs.
They are the wrong tool when:

- **the work must not be lost**: if the server restarts, queued background tasks are gone. Important jobs go into a
  real queue (a Redis list, a database table), and a separate program, a worker, takes them from there. Celery is the
  best-known tool for it in Python;
- **the work is long or heavy**: a report that takes minutes, or image processing that keeps the processor busy, competes
  with requests for the same process.

**Calculating is not waiting.** `await` only helps while waiting. A loop that calculates for two seconds holds the event
loop just like `time.sleep`; such work belongs in a plain `def` route, a process pool, or a worker.

**Threads are not endless.** The plain `def` routes share a pool of 40 threads. When 40 of them wait for something slow,
request 41 has to wait for a free one. For a service that waits a lot, `async def` with async libraries goes much further.

**The database, with `await`.** SQLModel can do that too. It needs two packages that this machine does not have, so this is
for **your own computer**: `pip install "sqlalchemy[asyncio]" aiosqlite`. (For PostgreSQL, the driver `psycopg` can wait too,
and the address begins with `postgresql+psycopg://`.) Then the engine, the session and every query change a little:

```python
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

engine = create_async_engine("sqlite+aiosqlite:///lostdesk.db")


async def get_session():
    async with AsyncSession(engine) as session:
        yield session


@app.get("/items")
async def list_items(session: Annotated[AsyncSession, Depends(get_session)]) -> list[Item]:
    result = await session.exec(select(Item))
    return result.all()
```

Everything that talks to the database waits now, so `session.get`, `session.commit` and `session.refresh` get an `await` as
well. The tables are made in the lifespan function with these two lines, because `create_all(engine)` does not know how to
wait:

```python
    async with engine.begin() as connection:
        await connection.run_sync(SQLModel.metadata.create_all)
```

Is it faster? We sent 60 requests at once, and each one waited a second in a PostgreSQL:

| | 15 connections, SQLModel's default | 60 connections |
|---|---|---|
| `def` with `Session` | 4.1 s | 2.2 s |
| `async def` with `AsyncSession` | 4.3 s | 1.7 s |

With 15 connections, only 15 questions can be at the database at a time, and then it does not matter who waits, a thread or
an `await`. Only with more connections than threads does the async version win. And one mixture is always wrong: `async def`
with the normal `Session`. Five such requests took 5.0 s, because each of them stopped the whole loop.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Move slow follow-up work after the response with `BackgroundTasks` and `add_task`.
- Explain the event loop: `await` gives it back; a blocking call in `async def` stops every request.
- Choose between `async def` (everything slow is awaited) and plain `def` (blocking libraries).
- Run independent waits at the same time with `asyncio.gather`, getting results in the order you asked.

:::photo{src="/lesson-images/fastapi/fa-18-sketch.webp" alt="Sketchnote: Async and background tasks. await gives the event loop back while waiting. Background tasks run after the answer has gone. Flow: the request arrives, the route answers, the response is sent, background tasks run, the client never waited. Remember: time.sleep inside async def blocks every request; Blocking libraries belong in plain def routes; asyncio.gather waits for several things at once; Important jobs need a real queue, not a background task." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 19: middleware that wraps every request, CORS, and settings from the environment.
:::
