:::step{type=story title="Slow every morning at eight"}
Every morning at eight, when the keepers start their rounds, they all sign in at once, and for a few seconds the whole
of Hivelog feels slow: the dashboard, the hive list, even `/health`, which only counts rows. The cooperative's server is
not busy; its CPU graph barely moves. Yet requests that should take two milliseconds take two hundred.

The cause is one line. Last week a teammate "simplified" the password check in `auth/passwords.js`: they replaced
`await scrypt(...)` with `crypto.scryptSync(...)`, which gives exactly the same answer and reads more simply. The tests
still pass. And yet it freezes Hivelog. To see why, you need the idea at the heart of Node: the **event loop**.

:::mission
Find what freezes Hivelog when keepers sign in, and fix it; then let clients cache the apiary list with
`Cache-Control` and Express's ETags.
:::
:::

:::step{type=concept title="The event loop: one thread, many requests"}
Node runs your JavaScript on **one thread**: one line at a time. It can still serve thousands of requests at once
because most of a request is **waiting**: for Postgres, for the network, for a file. While a request waits, Node puts it
aside and runs others. When the answer arrives, the request's code continues. The **event loop** is the part of Node
that keeps choosing what runs next: a request that just arrived, a database answer that came back, a timer.

This works as long as no piece of JavaScript keeps the thread for long. **Synchronous** work, such as a long loop, a big
`JSON.parse`, or a function with `Sync` in its name, holds the thread until it is done, and every other request waits
behind it.

Node has a second place for heavy work: **libuv's thread pool** (libuv is the C library under Node's event loop),
four threads by default. Asynchronous functions such as `crypto.scrypt` (without `Sync`), file reads and compression
hand their work to it, and the event loop stays free.

:::diagram{name="ex-event-loop"}
With scryptSync, five logins hold the only JavaScript thread and /health waits behind them; with the asynchronous scrypt, the hashing moves to the thread pool and /health answers at once.
:::

We measured it on the lab's limits (one CPU): five logins sent at once, then `GET /health` right behind them.

| `verifyPassword` uses | `/health` took (three runs) |
|---|---|
| `crypto.scryptSync` (the "simplified" one) | 161 to 190 ms |
| `await scrypt(...)` (asynchronous) | 25 to 27 ms |

One scrypt costs about 25 ms here. Five of them on the event loop add up to 125 ms or more, and `/health`, which needs
2 ms of work, waits for all of them.
:::

:::step{type=predict title="Guess first"}
:::question
`scryptSync` and `await scrypt` give exactly the same hash. Would a test like chapter 17's (one login, check the 200)
notice the difference?
:::
- [ ] Yes: the sync version fails the test
- [x] No: with one request at a time both pass; the cost only shows when requests arrive together
- [ ] Only on a fast machine
:::explain
Correctness tests send one request at a time. Event-loop problems need concurrency to appear, which is why the check
for this chapter sends five logins and a /health together, and why teams also run load tests.
:::
:::

:::step{type=task task=unblock_loop title="Your turn: unfreeze the event loop" file="19-performance/auth/passwords.js" line="15-24"}
Put the asynchronous scrypt back into `verifyPassword`.

Step by step:

1. In `auth/passwords.js`, delete the TODO lines.
2. Replace `crypto.scryptSync(password, Buffer.from(saltHex, "hex"), expected.length)` with
   `await scrypt(password, Buffer.from(saltHex, "hex"), expected.length)`. `scrypt` (the promise version, made with
   `promisify` at the top of the file) already exists; `hashPassword` uses it.
3. The function is already `async`, so nothing else changes. Restart and sign in: the answer is the same, and the
   event loop is free while the hash is computed.

The usual slip: **leaving one `scryptSync`** somewhere, for example in a helper someone added. Check looks for it in
`auth/passwords.js` and also measures `/health` behind five logins.

Press **Check**.
:::

:::step{type=try title="A load test with autocannon"}
How fast is Hivelog, really? **autocannon** (by Matteo Collina, who also wrote pino) sends as many requests as it can,
from many connections at once, and reports how long they took. It is installed in this lab. With Hivelog running (its
log level at `warn`, so it does not print a line for every request), 20 connections for 5 seconds:

```text
$ autocannon -c 20 -d 5 localhost:3000/hives/3
Running 5s test @ http://localhost:3000/hives/3
20 connections

┌─────────┬──────┬──────┬───────┬───────┬─────────┬─────────┬───────┐
│ Stat    │ 2.5% │ 50%  │ 97.5% │ 99%   │ Avg     │ Stdev   │ Max   │
├─────────┼──────┼──────┼───────┼───────┼─────────┼─────────┼───────┤
│ Latency │ 2 ms │ 2 ms │ 36 ms │ 47 ms │ 4.71 ms │ 8.51 ms │ 72 ms │
└─────────┴──────┴──────┴───────┴───────┴─────────┴─────────┴───────┘
┌───────────┬─────────┬─────────┬────────┬─────────┬─────────┬──────────┬─────────┐
│ Stat      │ 1%      │ 2.5%    │ 50%    │ 97.5%   │ Avg     │ Stdev    │ Min     │
├───────────┼─────────┼─────────┼────────┼─────────┼─────────┼──────────┼─────────┤
│ Req/Sec   │ 2,005   │ 2,005   │ 4,343  │ 4,999   │ 3,838.4 │ 1,188.71 │ 2,005   │
└───────────┴─────────┴─────────┴────────┴─────────┴─────────┴──────────┴─────────┘

19k requests in 5.02s, 21.2 MB read
```

Read it:

- **Latency** percentiles: half of the requests (the **50%**, the median) took 2 ms; 97.5% took 36 ms or less; the
  slowest, 72 ms. Averages hide the slow ones, so teams watch the high percentiles (p95, p99): they are what an unlucky
  keeper feels.
- **Req/Sec**: about 3,800 requests a second on average, each with a Postgres query, on one CPU (the lab's limit). The
  first second was slower (2,005): Node and Postgres were still warming up.

Start Hivelog with `LOG_LEVEL=warn npm start` and try it yourself; your numbers will differ with the machine.
:::

:::step{type=concept title="Caching: not asking again"}
The fastest request is the one never sent. HTTP has two ways to save work:

1. **`Cache-Control: public, max-age=60`**: "you may keep this answer for 60 seconds without asking again". The
   browser (or a proxy) answers from its copy. Right for data that changes rarely, such as the three apiaries.
2. **ETags**: an **ETag** is a fingerprint of the response body, and Express adds one to every `res.json` and
   `res.send` (you have seen `ETag: W/"..."` since chapter 1). When the copy is older than `max-age`, the client asks
   again with `If-None-Match: <the ETag>`. If the body would be identical, Express answers **304 Not Modified** with no
   body at all. Captured for `/apiaries`:

```text
HTTP/1.1 304 Not Modified
X-Request-Id: 1bc8174c-7f9c-40c8-a21e-407dc4c9e036
...
```

The route still runs its query (Express compares fingerprints after the route answers), but nothing travels back, which
on a hillside phone connection is what matters.

Not everything should be cached. A hive's status changes all day; a keeper must never see an old one. Hivelog caches
the apiary list only.
:::

:::step{type=task task=etag title="Your turn: cache the apiary list" file="19-performance/routes/apiaries.js" line="8-14"}
Let clients keep `GET /apiaries` for 60 seconds.

Step by step:

1. Delete the TODO in `routes/apiaries.js`.
2. In the `GET /` route, before `res.json(rows)`: `res.set("Cache-Control", "public, max-age=60");`.
3. Try it, with the ETag from the first answer:

```text
$ curl -sI localhost:3000/apiaries | grep -i -e cache-control -e etag
Cache-Control: public, max-age=60
ETag: W/"..."
$ curl -si -H 'If-None-Match: W/"..."' localhost:3000/apiaries | head -1
HTTP/1.1 304 Not Modified
```

(Paste the real ETag, with its quotes and `W/`. `W/` means a "weak" ETag: same meaning, possibly different bytes.)

The usual slip: **`app.use` with the header for every route.** Then hive statuses are cached too, and a keeper may
see a hive as strong a minute after it was marked weak. Check makes sure `/hives/3` does not get `max-age=60`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which of these blocks Node's event loop?
:::
- [ ] `await pool.query(...)`
- [x] A loop that hashes 10,000 passwords with `scryptSync`
- [ ] `setTimeout(fn, 1000)`
:::explain
Waiting for the database or a timer leaves the thread free. Heavy synchronous work keeps it. Big computations belong in
the thread pool (asynchronous APIs), in a worker thread (`node:worker_threads`), or in another service.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does a 304 Not Modified save?
:::
- [ ] The database query
- [x] Sending the body again: the client reuses the copy it has
- [ ] The whole request
:::explain
The request still travels and the route still runs; only the body stays home. `max-age` is what saves the request
itself.
:::
:::

:::step{type=deep-dive title="Go deeper: measuring, compression and scaling"}
**Measure first.** `node --cpu-prof server.js` records where the time goes; `clinic` and Chrome's DevTools (with
`node --inspect`) show it as a graph. Optimise what the measurements point at, not what looks slow.

**Watching the event loop.** `perf_hooks.monitorEventLoopDelay()` reports how late the loop is running. A healthy
server stays at a few milliseconds; spikes mean something synchronous is hogging it.

**Compression.** `app.use(compression())` (the `compression` package, in this lab's image) gzips responses for clients
that accept it, which can shrink large JSON several times over. It costs CPU, so big platforms often do it in the proxy
instead.

**More than one CPU.** One Node process uses one CPU for JavaScript. To use eight, run eight copies behind a load
balancer (or with `node:cluster`), with no state in memory: the database (and Redis, for shared rate limits) holds it.
:::

:::step{type=recap}
You can now:

- explain the event loop, synchronous work that blocks it, and libuv's thread pool;
- find and fix a blocking call, and measure its effect on other requests;
- load-test with autocannon and read latency percentiles and requests per second;
- cache with `Cache-Control` and ETags, and choose what may be cached.

Next, chapter 20: health checks and a graceful shutdown, ready for production.
:::
