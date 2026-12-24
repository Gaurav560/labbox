:::step{type=story title="From the terminal to the app"}
Welcome to Part 2. So far you have talked to Redis yourself, one command at a time, in `redis-cli`. But customers
never type Redis commands. The Basket **app** does, thousands of times a second, from Python code running on a
server.

In this part you build that app's backend, one chapter folder at a time: customer profiles, cached prices, a
report of what the cache saves, protection against stampedes, safe counters and locks. Every chapter's code lives in
its own folder, like `06-redis-from-python/`, and Check calls your running app over HTTP exactly the way the real
Basket app would.

This chapter starts with the basics: connecting from Python, what Redis answers look like there, and the one
hidden cost that surprises everyone the first time: the **round trip**.

:::mission
Serve customer profiles straight from Redis, and make a 2000 row import fast by sending it in one go.
:::
:::

:::step{type=concept title="Talking to Redis from Python" file="06-redis-from-python/hello_redis.py" line="7-18"}
Python talks to Redis through a **client library** called `redis-py` (you import it as `redis`). It is already
installed in this lab. Look at `hello_redis.py`, on the right.

This line, near the top, creates the client, the object through which your program talks to Redis:

```python
r = redis.Redis(host=os.environ.get("REDIS_HOST", "redis"))
```

`host` is where Redis runs. In this lab the Redis server is reachable under the name `redis`, which the
environment variable `REDIS_HOST` also holds. (In production it would be an address like
`basket-cache.internal`.) The default port, 6379, needs no mention.

You make this object **once**, at the top of your program, and use it everywhere. Behind it, redis-py keeps a
small **pool** of open connections. It opens the first one when you send your first command, and then uses it again and
again, because opening a new network connection for every command would cost more than the command itself.

`r.set(...)` and `r.get(...)` are the `SET` and `GET` you know, as Python methods: every Redis command is a method with the
same name in lower case (`r.incr`, `r.hset`, `r.zadd`, and so on). One name is different: `DEL` is `r.delete(...)`, because
`del` is already a word of the Python language itself.

Now the surprise. By default, redis-py gives you **bytes**, not text, because a Redis value can be any bytes at
all. So the program then makes a second client, this time with `decode_responses=True`, which turns every answer into a
normal Python `str`. The Basket apps always use that.

The last line asks for a key that does not exist. In `redis-cli` that was `(nil)`; in Python it is `None`.
:::

:::step{type=try title="Run it" file="06-redis-from-python/hello_redis.py" line="13-18"}
Go into this chapter's folder and run it:

```bash run
cd /workspace/06-redis-from-python && python3 hello_redis.py
```

```text
b'Hello from Python'
Hello from Python
None
```

1. The first line is **bytes**: the little `b'...'` gives it away. Forget `decode_responses=True` in a real app,
   and you end up comparing `b'gold' == 'gold'`, which is `False`, and wondering why nothing matches.
2. The second line is the same value as a normal `str`.
3. The third is `None`: no such key.

Try it with your own name: change the text in `r.set("greeting", ...)`, and run it again.
:::

:::step{type=example title="Worked example: a hash, as Python sees it"}
Chapter 4's hash commands work the same way in Python. Here is what redis-py answered in this lab for Asha's
profile, and for a customer who does not exist (this code is only to read; it is not in your project):

```python
r = redis.Redis(host="redis", decode_responses=True)
print(r.hgetall("customer:42"))
print(r.hgetall("customer:7"))
print(type(r.hget("customer:42", "orders")))
```

```text
{'name': 'Asha', 'orders': '8', 'tier': 'gold'}
{}
<class 'str'>
```

Three lessons in three lines:

1. `hgetall` gives a real Python **dict**, not chapter 4's flat list of pairs.
2. A hash that does not exist gives an **empty dict**, `{}`, not `None` and not an error. So "is there such a
   customer?" is simply `if not profile:`.
3. Every value is a **string**, even `orders`. Redis stores text; turning `'8'` into the number `8` is your job,
   with `int(...)`.

Point 3 matters for an API: a client that receives `"orders": "8"` and adds one gets `"81"` in JavaScript. Always
give numbers their real type before they leave your app.
:::

:::step{type=try title="Start the app" file="06-redis-from-python/app.py" line="29-33"}
Now the real app. `app.py` is a small web API built with **FastAPI**: each function with `@app.get(...)` or
`@app.post(...)` above it answers one URL. Start it in the terminal, from this chapter's folder:

```bash run
cd /workspace/06-redis-from-python && uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

```text
INFO:     Will watch for changes in these directories: ['/workspace/06-redis-from-python']
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [31] using WatchFiles
INFO:     Started server process [33]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

`uvicorn` is the web server that runs FastAPI apps; `app:app` means "the `app` object in `app.py`"; `--reload`
restarts it whenever you save a file in the folder, so you never have to do that yourself. "Application startup
complete" is the line to wait for.

This terminal is now busy with the app. Leave it running, and open a **second terminal** (the + button) to call it.
First give Asha a profile:

```bash run
redis-cli HSET customer:42 name Asha orders 8 tier gold
```

Now ask the API for it, with `curl`. This program sends a web request from the terminal and prints the answer. Without
anything else it sends a **GET**, the request a browser sends when it opens a page:

```bash run
curl -i localhost:8000/customers/42
```

```text
HTTP/1.1 501 Not Implemented
date: Wed, 23 Dec 2026 22:31:49 GMT
server: uvicorn
content-length: 28
content-type: application/json

{"detail":"Not written yet"}
```

`-i` makes curl show the first lines of the answer too. **501** means "not implemented": look at `customer()` on the right,
the function only raises an error. That is your first task.

Look at the first terminal as well. `uvicorn` writes one line there for every request, with the answer at its end:

```text
INFO:     127.0.0.1:57602 - "GET /preview/redis-in-practice/8000/customers/42 HTTP/1.1" 501 Not Implemented
```

You asked for `/customers/42`. The long beginning is the address under which LabBox shows your app in its Preview tab. A setting
of this machine (`UVICORN_ROOT_PATH`) tells `uvicorn` about it, and you can leave it alone.

Three more options of `curl` will come up in the next chapters. `-X` names another kind of request (`-X POST`, `-X PUT`),
`-d` sends data along with it, and `-H` adds a line of extra information, for example that the data is JSON.

(You can also open the API's own page, **Basket API** in the preview, and try every endpoint in the browser. Its heading
tells you which chapter's app is running, here `Basket customers (chapter 6)`.)
:::

:::step{type=concept title="When the app stops answering"}
From now on you change `app.py` while the app is running. Sooner or later you will save it with a mistake inside, and what
happens then looks strange the first time: `curl` waits and waits, and nothing comes back. (**Ctrl+C** ends the waiting.)

`uvicorn` is still running and keeps the port open, but it could not load your file, so there is no app that could answer. It
has written the reason into the **first** terminal. The message is long, and you only need its **end**. Here somebody forgot
a colon:

```text
  File "/workspace/06-redis-from-python/app.py", line 34
    if not profile
                  ^
SyntaxError: expected ':'
```

Read it from the bottom up. The last line says **what** is wrong. The lines above it say **where**: the file, the number of
the line, and the line itself. Correct the line and save. `uvicorn` loads the file again by itself, and the words
`Application startup complete` tell you that the app is back.

There is a second way to stop the whole app, and it is harder to see. Perhaps you like to try a function with an extra line at
the bottom of the file, such as `print(customer(42))`. That line stands outside every function, so it runs each time the app
starts. If it ends in an error, the app does not start at all. With `customer()` as it is now, the terminal then says:

```text
  File "/workspace/06-redis-from-python/app.py", line 36, in <module>
    print(customer(42))
          ^^^^^^^^^^^^
  File "/workspace/06-redis-from-python/app.py", line 33, in customer
    raise HTTPException(status_code=501, detail="Not written yet")
fastapi.exceptions.HTTPException: 501: Not written yet
```

(`<module>` means "outside every function".) Repair such a line or take it out again. Better still, try your functions from
the second terminal with `curl`, as the lessons do. An error then ends only that one request: `curl` gets
`Internal Server Error`, the app keeps running, and the end of the message in the first terminal names the line, just as
here.

And if `curl` stands still and prints nothing at all? Then a mistake like this one has stopped the app, and `--reload` is
waiting for you to save a better file. `curl` waits too. Look at the first terminal, repair the line that it names, and save:
`curl` then gets its answer by itself.

If you press **Check** while the app does not answer, it says so, and it names the line that stops your app when it can find
it in the file.
:::

:::step{type=predict title="Guess first"}
:::question
`r.hgetall("customer:7")` runs for a customer who does not exist. What does it give?
:::
- [ ] `None`, like `r.get` for a missing key
- [ ] It raises a `KeyError`
- [x] `{}`, a dict without any fields
:::explain
For a missing hash, `hgetall` answers an empty dict. Test it with `if not profile:` and answer 404.
:::
:::

:::step{type=task task=profile_api title="Your turn: profiles from Redis"}
Write `GET /customers/{cid}` in `app.py`:

1. Read the whole hash `customer:<cid>` (for example `customer:42`) with one command. The number comes from the URL and is in
   the variable `cid`. Python puts a variable into a text with an **f-string**: when `store` is `"baner"`, `f"stock:{store}"`
   is `stock:baner`.
2. If it is empty, raise `HTTPException(status_code=404, detail=...)`. The text after `detail=` is yours: it is what the
   caller will read.
3. Otherwise return `{"id": cid, "name": ..., "orders": ..., "tier": ...}`, with `orders` as an **int**.

Save the file (uvicorn reloads it), and try `curl localhost:8000/customers/42` and `/customers/7`. Asha should come
back as `{"id":42,"name":"Asha","orders":8,"tier":"gold"}`, with `8` a number (no quotes), and customer 7 should get
a 404 with your text. Press **Check**: it creates a customer of its own with a random id, and asks your API.

The usual slips:

- Returning `profile["orders"]` as it came: the answer shows `"orders":"8"`, in quotes, and Check says orders must
  be a number, not text.
- Leaving out the empty test: for customer 7, `profile["name"]` on an empty dict raises a `KeyError`, and FastAPI
  answers `500 Internal Server Error` instead of 404. A missing customer is not a crash; say so with 404.
:::

:::step{type=concept title="Round trips: the hidden cost" file="06-redis-from-python/app.py" line="18-26"}
Look at `import_sales()` on the right. It reads `data/sales.csv`, 2000 rows of "store, item, units", and stores
each row in the hash `sales:import` with `r.hset(...)`, one call per row.

Each call is a **round trip**: Python sends one command over the network, then **waits** for Redis to answer,
then sends the next. Remember chapter 1: Redis needs a microsecond or two to do the work, and the rest of the
round trip is the network. So this loop spends almost all its time waiting.

You can watch it happen. Redis counts how many times it has read something from the network since it started:
`total_reads_processed`, in `INFO stats`. Look at that number before and after one import (your app must be running). The
`curl` in the middle starts the import: `-sS` hides its progress table but not its errors, and `-w` prints how long the
request took:

```bash run
redis-cli INFO stats | grep total_reads; curl -sS -w "  %{time_total} s\n" -X POST localhost:8000/import; redis-cli INFO stats | grep total_reads
```

```text
total_reads_processed:2036
{"imported":2000}  0.174189 s
total_reads_processed:4038
```

Subtract the first number from the last: about **two thousand reads**, one for every row. 174 milliseconds sounds
harmless, but this lab's Redis sits on the same computer as your app. In a real data centre a round trip is about
**0.5 ms** (chapter 1's ladder), and between cloud regions it can be 50 ms:

| Where Redis is | One round trip | 2000 rows, one by one |
|---|---|---|
| This lab (same computer) | about 0.1 ms | about 174 ms |
| Same data centre | about 0.5 ms | about **1 second** |
| Another region | about 50 ms | about **100 seconds** |

The fix is a **pipeline**: put all the commands in a queue on your side, send them **together**, and read all the
answers together. One wait instead of two thousand.

:::diagram{name="round-trips"}
One by one, every command waits for its answer; a pipeline sends them all, then reads all the answers at once.
:::
:::

:::step{type=example title="Worked example: a pipeline of reads"}
A pipeline in redis-py looks like this. Here it reads four prices at once (only to read; not in your project):

```python
pipe = r.pipeline(transaction=False)
for item in ["rice", "dal", "eggs", "paneer"]:
    pipe.get(f"price:{item}")
print(pipe.execute())
```

```text
['60', '120', '84', None]
```

1. `r.pipeline(transaction=False)` makes an empty pipeline. `transaction=False` says "just batch these"; the
   deep dive explains what a transaction would add.
2. Inside the loop, `pipe.get(...)` sends **nothing** yet. It only adds the command to the queue.
3. `pipe.execute()` sends all four commands in one go, waits once, and returns all the answers as a list, in the
   same order as the commands. `paneer` has no cached price, so its answer is `None`.

To feel the difference, run this. It stores 2000 values one by one, then 2000 in a pipeline, and times both. (The two
`PY` lines tell the terminal where the small Python program begins and ends.)

```bash run
python3 - <<'PY'
import os, time, redis
r = redis.Redis(host=os.environ["REDIS_HOST"], decode_responses=True)

start = time.perf_counter()
for i in range(2000):
    r.set("demo:speed", i)
one_by_one = (time.perf_counter() - start) * 1000

start = time.perf_counter()
pipe = r.pipeline(transaction=False)
for i in range(2000):
    pipe.set("demo:speed", i)
pipe.execute()
together = (time.perf_counter() - start) * 1000
print(f"{one_by_one:.1f} ms one by one, {together:.1f} ms pipelined")
PY
```

```text
285.6 ms one by one, 15.5 ms pipelined
```

Many times faster, even here, where a trip costs almost nothing. (The exact gap moves from run to run; the direction never
does.) On a real network it grows to hundreds of times, because the pipeline pays for the trip once.
:::

:::step{type=task task=bulk_import title="Your turn: a fast import"}
Make `import_sales()` in `app.py` send its 2000 rows to Redis **together**, in one pipeline. What it stores stays exactly
as it is: the hash `sales:import`, the same fields, the same values, and the same answer at the end. Only the waiting
has to go.

The worked example has the three moments you need: something before the loop, something inside it, and something once
after it. No transaction is needed.

Save the file, and see the difference yourself: run the counting command from the step "Round trips: the hidden cost" once
more. The import takes a fraction of the time now, and the two numbers are only about ten apart instead of two thousand.

Then press **Check**. It counts in the same way. For the finished import it said:
`2000 rows in 36 ms, and Redis read from the network 7 times instead of 2000.` (Why more than one? A big pipeline travels in
several pieces, and Redis reads them as they arrive. Your program still waits only once.)

The usual slip is to execute the pipeline **inside** the loop. Each pass then sends a pipeline of one command and waits
for it, which is the slow loop again, and Check counts about 2000 reads.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Inside a pipeline loop you write `value = pipe.get("price:rice")` and then `print(value)`. What does it print?
:::
- [ ] The price, because `get` returns it
- [x] The pipeline: nothing was sent yet
- [ ] `None`, because the key was not found
:::explain
Commands on a pipeline are only queued, and each one gives back the pipeline object itself. The answers arrive all
together from `pipe.execute()`, as a list in the order the commands were added.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your app runs in one data centre and Redis in another, 40 ms away. A page makes 25 Redis calls one by one. How
long does the page spend waiting for Redis?
:::
- [x] About a second: 25 trips of 40 ms, one after another
- [ ] About 40 ms, because the 25 calls travel together
- [ ] Almost nothing, because Redis answers in microseconds
:::explain
Redis being fast does not shorten the network. One by one means 25 trips of 40 ms, and that is a full second. A pipeline
turns them into one trip, and a Redis close to the app makes every trip short.
:::
:::

:::step{type=deep-dive title="Go deeper: pipelines, transactions and big batches"}
**Pipeline or transaction?** `r.pipeline()` without `transaction=False` promises more: Redis runs the commands as one
block, and no other client's command can run in the middle. That is a **transaction**. A plain pipeline only saves round
trips: other clients' commands may run between yours. Take the plain one when you only want speed, as here. When commands
must happen together, such as stock that moves from one store to the other, you need the transaction. Chapter 10 runs one,
and shows what happens when two of them clash.

**Batch size.** A pipeline of a million commands makes Redis build a million answers in memory before sending
them. Teams send big imports in chunks, say 1,000 to 10,000 commands per `execute()`.

**Connections.** Each `redis.Redis` object keeps a pool of connections, which grows as needed. In redis-py 8 it stops at
100 by default; a program that needs more at the same moment gets a `Too many connections` error, and you can raise the
number with `max_connections`. In a web app with many threads, one shared client is right. Creating a client per request
opens and closes a connection every time, which costs a round trip (or several, with TLS) on its own. For asyncio apps
there is `redis.asyncio.Redis`, with the same methods behind `await`.
:::

:::step{type=recap}
You can now:

- connect from Python with `redis.Redis(..., decode_responses=True)`, and read answers as `str`, `dict` or `None`;
- serve an API endpoint from a Redis hash, with proper types and a 404 for missing data;
- explain why round trips, not Redis, usually decide how long a batch takes;
- send many commands at once with a pipeline, and know when you would want a transaction instead.

Next, chapter 7: the reason most apps use Redis in the first place, caching.

:::photo{src="/lesson-images/redis/redis-06-notes.webp" alt="Handwritten notes about redis from python: decode_responses=True; missing key = None; hgetall gives an empty dict if missing; every round trip waits; pipeline: send all, wait once" ai="true"}
One page of notes for this chapter.
:::
:::
