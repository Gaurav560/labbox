:::step{type=story title="Slow every morning at eight"}
Every morning at eight, when the keepers start their rounds, they all sign in at once, and for a moment the whole of
Hivelog stands still: the dashboard, the hive list, even `/health`, which only counts rows. Requests that normally take
a few milliseconds take more than half a second. The graph of the server's CPU shows nothing unusual, because it has one
point for every minute, and a CPU that was full for half a second of that minute looks idle.

Last week a teammate made one line of Hivelog shorter. The new line gives exactly the same answers as the old one, and
all the tests still pass. And yet it is this line that freezes Hivelog every morning. In this chapter you make it eight
o'clock whenever you like, find the line, and repair it. For that you need the idea at the heart of Node: the
**event loop**.

:::mission
Find what freezes Hivelog when keepers sign in, and fix it; then let clients cache the apiary list with
`Cache-Control` and Express's ETags.
:::
:::

:::step{type=concept title="The event loop: one thread, many requests"}
Node runs your JavaScript on **one thread**: one line at a time, never two lines at once. It can still serve thousands of
requests, because most of a request is **waiting**: for Postgres, for the network, for a file. While a request waits,
Node puts it aside and runs others. When the answer arrives, the request's code continues. The **event loop** is the part
of Node that keeps choosing what runs next: a request that just arrived, a database answer that came back, a timer.

This works as long as no piece of JavaScript keeps the thread for long. **Synchronous** work, such as a long loop, a big
`JSON.parse`, or a function with `Sync` in its name, holds the thread until it is done, and every other request waits
behind it. People say that it **blocks** the event loop.

Node has a second place for heavy work: **libuv's thread pool** (libuv is the C library under Node's event loop), four
threads by default. Asynchronous functions for reading files, packing data and hashing passwords hand their work to it,
and the event loop stays free.

You can watch the difference. `ticks.js` packs 50 MB of hive records twice, while a timer counts every 10 milliseconds.
These are its important lines:

```js
const gzip = promisify(zlib.gzip); // zlib.gzip wants a callback; this version gives back a promise

const timer = setInterval(() => { ticks += 1; }, 10);

const packed = zlib.gzipSync(records); // first the synchronous function

const packedToo = await gzip(records); // then the asynchronous one
```

```bash run
cd /workspace/19-performance && node ticks.js
```

```text
gzipSync:   145575 bytes, 0 ticks
await gzip: 145575 bytes, 10 ticks
```

Both times the same 145,575 bytes come out. But while `gzipSync` worked, the timer did not run once: the thread was
taken. While `await gzip` worked, the event loop turned as usual, and the timer ran ten times. In a server, the first
line would have let everybody wait for about a tenth of a second.

Now Hivelog itself. Start this chapter's copy in the first terminal (stop chapter 18's with **Ctrl + C** first).
`LOG_LEVEL=warn` keeps the terminal quiet, because this chapter sends thousands of requests. Even the line
`Hivelog listening` is missing, since its level is info:

```bash run
cd /workspace/19-performance && LOG_LEVEL=warn npm run dev
```

`morning.js` is eight o'clock in one command: 20 keepers send the same request at the same moment, and one visitor asks
for `GET /health` right behind them. Try it in the second terminal, first with keepers who only look at a hive:

```bash run
cd /workspace/19-performance && node morning.js GET /hives/3
```

```text
20 x GET /hives/3: 200, the last answer after 19 ms
GET /health: 200 after 19 ms, answer number 21 of 21
```

The visitor came last and was answered last, after 19 ms. Nobody notices that. (Your milliseconds will differ, and your
visitor may be answered a place or two earlier.) Now 20 keepers sign in:

```bash run
cd /workspace/19-performance && node morning.js POST /login '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}'
```

```text
20 x POST /login: 200, the last answer after 614 ms
GET /health: 200 after 615 ms, answer number 21 of 21
```

Now the same visitor waits for 615 ms, and `/health` has not changed at all. Checking one password costs about 30 ms of
hard work, on purpose (chapter 15: a slow hash makes guessing expensive). Twenty of them, one after the other, are 600
ms, and that is how long the only thread was busy. The visitor's small request had to wait for its turn behind them.

(In `morning.js` every keeper sends from an address of their own, so chapter 16's limit of five logins for each address
leaves you five runs. After that the logins get `429`. Stop Hivelog with **Ctrl + C** and start it again, and it counts
from zero.)
:::

:::step{type=predict title="Guess first"}
:::question
A test signs Ravi in and checks that the answer is 200. It passed before the teammate made that line shorter. What does
it do now?
:::
- [ ] It fails, because `node:test` notices that the event loop stood still
- [x] It passes: a single login works just as before
- [ ] It fails, because a synchronous function makes a different hash
:::explain
A test like this sends one request at a time, and each one gets its right answer. A blocked event loop does harm only
when requests arrive together. That is why `morning.js` sends 21 at once, and why teams run load tests as well as
tests of right and wrong.
:::
:::

:::step{type=task task=unblock_loop title="Your turn: unfreeze the event loop" file="19-performance/auth/passwords.js" line="18-28"}
Find the line that freezes Hivelog, and repair it.

- **Where to look.** The rush pointed at one route, `POST /login`. Its code is in `routes/login.js`, and the function that
  does the hard work for it, `verifyPassword`, is in `auth/passwords.js`.
- **What must change.** While a password is being checked, the event loop goes on turning, as it did with `await gzip`.
- **What must stay.** The answers: the right password gives a token, a wrong one gets 401, and the hashes in the table
  `keepers` still match.

When you save, Hivelog restarts. Then run the rush again:

```bash run
cd /workspace/19-performance && node morning.js POST /login '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}'
```

```text
20 x POST /login: 200, the last answer after 635 ms
GET /health: 200 after 11 ms, answer number 1 of 21
```

The hashes are the same work as before, so the last keeper waits as long as before. But the visitor, who came last, is
now answered first, after 11 ms.

The usual slips:

- **An `await` in front of the old call.** `await` cannot make a synchronous function asynchronous. The function holds the
  thread first, and then `await` waits for a result that is already there.
- **No `await` in front of the new one.** Then the function compares a promise with the stored hash, and every login
  answers 500.
- **`crypto.scrypt` itself.** It wants a callback, just like `zlib.gzip`, and every login answers 500 too.

Press **Check**. It looks whether the event loop turns while a password is being checked. It uses no clock, so a slow
computer makes no difference.
:::

:::step{type=try title="A load test with autocannon"}
First your repair as a picture, with five logins instead of twenty. Press Play:

:::diagram{name="ex-event-loop"}
With scryptSync, the logins hold the only JavaScript thread one after the other and /health waits behind them; with the asynchronous scrypt, the hashing moves to the thread pool and /health answers at once.
:::

`morning.js` asks how long one visitor waits. The other question is how much Hivelog can take in all. **autocannon** (by
Matteo Collina, who also wrote pino) sends as many requests as it can, from many connections at once, and reports how
long they took. It is installed in this lab. Hivelog still runs with `LOG_LEVEL=warn`, so it does not print a line for
every request. Here are 20 connections for 5 seconds:

```bash run
autocannon -c 20 -d 5 localhost:3000/hives/3
```

```text
Running 5s test @ http://localhost:3000/hives/3
20 connections

┌─────────┬──────┬──────┬───────┬───────┬────────┬─────────┬───────┐
│ Stat    │ 2.5% │ 50%  │ 97.5% │ 99%   │ Avg    │ Stdev   │ Max   │
├─────────┼──────┼──────┼───────┼───────┼────────┼─────────┼───────┤
│ Latency │ 1 ms │ 4 ms │ 31 ms │ 38 ms │ 5.7 ms │ 6.76 ms │ 50 ms │
└─────────┴──────┴──────┴───────┴───────┴────────┴─────────┴───────┘
┌───────────┬─────────┬─────────┬─────────┬────────┬─────────┬─────────┬─────────┐
│ Stat      │ 1%      │ 2.5%    │ 50%     │ 97.5%  │ Avg     │ Stdev   │ Min     │
├───────────┼─────────┼─────────┼─────────┼────────┼─────────┼─────────┼─────────┤
│ Req/Sec   │ 1,389   │ 1,389   │ 3,363   │ 4,159  │ 3,223.6 │ 978.91  │ 1,389   │
├───────────┼─────────┼─────────┼─────────┼────────┼─────────┼─────────┼─────────┤
│ Bytes/Sec │ 1.53 MB │ 1.53 MB │ 3.72 MB │ 4.6 MB │ 3.56 MB │ 1.08 MB │ 1.53 MB │
└───────────┴─────────┴─────────┴─────────┴────────┴─────────┴─────────┴─────────┘
...
16k requests in 5.02s, 17.8 MB read
```

Read it:

- **Latency** is the time that one request took. The columns are **percentiles**: half of the requests (the **50%**, the
  median) took 4 ms or less, and 97.5% took 31 ms or less. The slowest took 50 ms. An average hides the slow ones, so
  teams watch the high percentiles (they write p95 and p99): these are what an unlucky keeper feels.
- **Req/Sec** is the number of requests answered in one second: about 3,200 on average, each with a query to Postgres, on
  one CPU (the lab's limit). The slowest second had 1,389. Usually that is the first one, while Node and Postgres are
  still warming up.

Your numbers will differ with the machine, and from run to run. A load test is for comparing: the same test before and
after a change, on the same computer.
:::

:::step{type=concept title="Caching: not asking again"}
The fastest request is the one never sent. HTTP has two ways to save work:

1. **`Cache-Control: public, max-age=60`** says "you may keep this answer for 60 seconds and use it again without asking".
   The browser then answers from its own copy. `public` means that everyone on the way may keep one too, for example a
   proxy (a server in between that passes requests on). It is right for data that changes rarely, such as the three
   apiaries.
2. **ETags.** An **ETag** is a fingerprint of the answer's body, and Express adds one to every `res.json` and `res.send`
   (you have seen `ETag: W/"..."` since chapter 1). When a copy is older than `max-age`, the client asks again and sends
   the fingerprint along, in the header `If-None-Match`. If the body would be the same, Express answers
   **304 Not Modified**, without a body.

A browser does all this by itself. curl can play the browser: it saves the ETag of the first answer in a file and sends
it with the second request:

```bash run
curl -s --etag-save /tmp/apiaries.etag localhost:3000/apiaries
echo
cat /tmp/apiaries.etag
curl -si --etag-compare /tmp/apiaries.etag localhost:3000/apiaries
```

```text
[{"id":1,"name":"Manghar Ridge","village":"Manghar"},{"id":2,"name":"Bhilar Orchard","village":"Bhilar"},{"id":3,"name":"Tapola Lakeside","village":"Tapola"}]
W/"9e-EUIPYkewCSwqRPuciF0RS11fD40"
HTTP/1.1 304 Not Modified
...
ETag: W/"9e-EUIPYkewCSwqRPuciF0RS11fD40"
...
```

The first answer has the list, the second has only headers. (`W/` means a "weak" ETag: the same content, but perhaps not
the same byte for byte.)

What does a 304 save? Not the query: Express can compare the fingerprints only after the route has answered. It saves the
body. For three apiaries that is 158 bytes, less than the headers around it; for a long list on a phone connection in the
hills it is most of the waiting. `max-age` saves more, because within the 60 seconds nothing is sent at all.

In a route, `res.set(name, value)` sets a header. A list of the villages, which may be an hour old, would look like this:

```js
router.get("/villages", async (req, res) => {
  const { rows } = await pool.query("SELECT DISTINCT village FROM apiaries ORDER BY village");
  res.set("Cache-Control", "public, max-age=3600"); // one hour
  res.json(rows);
});
```

The header comes after the query on purpose. When the query fails, `await` throws, the error handler answers 500, and
nobody has been told to keep that answer.

Not everything should be cached. The status of a hive changes all day, and a keeper must never see an old one. So Hivelog
lets clients keep the list of apiaries, and nothing else.
:::

:::step{type=task task=etag title="Your turn: cache the apiary list" file="19-performance/routes/apiaries.js" line="9-14"}
Let clients keep the list of apiaries for 60 seconds.

- **The header:** `GET /apiaries` answers with `Cache-Control: public, max-age=60`.
- **Only a good answer may be kept.** When the query fails, the 500 goes out without this header. Otherwise a browser would
  go on showing the error for a minute after the database is back.
- **Only this one route.** `/hives/3` and `/apiaries/1/hives` hold statuses, so they do not get the header.

Save, and play the browser once more: look for the header, and then ask again with the fingerprint:

```bash run
curl -sI --etag-save /tmp/apiaries.etag localhost:3000/apiaries | grep -i cache-control
curl -si --etag-compare /tmp/apiaries.etag localhost:3000/apiaries | head -1
```

```text
Cache-Control: public, max-age=60
HTTP/1.1 304 Not Modified
```

The usual slips:

- **`app.use` or `router.use` with the header.** Then other answers carry it too, and a keeper may see a hive as strong a
  minute after it was marked weak.
- **The header as the first line of the route.** It works until the database is down, and then the error is cached.

Press **Check**. It also asks for hives, and it asks for the apiaries once with a database that does not exist.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which of these blocks Node's event loop?
:::
- [x] A loop that hashes 10,000 passwords with `scryptSync`
- [ ] `await pool.query(...)`, when the query takes ten seconds
- [ ] `setTimeout(report, 60_000)`, during the minute before `report` runs
:::explain
Waiting for the database or for a timer leaves the thread free, however long it takes. Heavy synchronous work keeps it.
Big computations belong in the thread pool (asynchronous functions), in a worker thread (`node:worker_threads`, a second
thread for your own JavaScript), or in another service.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does a 304 Not Modified save?
:::
- [ ] The query: Express remembers the rows it sent last time
- [ ] The whole request: nothing travels in either direction
- [x] The body: the client uses the copy it already has
:::explain
The request still travels and the route still runs its query; only the body stays at home. `max-age` is what saves the
request itself.
:::
:::

:::step{type=deep-dive title="Go deeper: measuring, compression and scaling"}
**Measure first.** `morning.js` showed you the route, and by reading you found the line. In a bigger program a
**profiler** finds the line: a thousand times a second it notes which function is running. `node --cpu-prof server.js` does
that, and writes a file that Chrome's DevTools can open (in the Performance panel). It writes the file when the program
ends by itself. Today's Hivelog, stopped with Ctrl + C, leaves no file. The Hivelog of chapter 20 ends by itself on
Ctrl + C, and leaves one; we tried both. `node --inspect server.js` lets the DevTools connect while the program runs.
Improve what the measurements point at, not what looks slow.

**Watching the event loop.** `monitorEventLoopDelay()`, from `node:perf_hooks`, measures how late a timer runs. Its numbers
are nanoseconds, and with the usual settings the 10 ms between two measurements are part of them. So about 10 ms is what
a healthy, idle server shows (we measured a mean of 10.1 ms). Look for values far above that: something synchronous held
the thread.

**Compression.** `app.use(compression())` (the `compression` package, installed in this lab) packs answers of 1 kB and more
for clients that accept it. JSON packs well, since the same field names come back in every row: a list of 1,000 made-up
inspections went from 90 kB to 9 kB with gzip. It costs CPU time, so big platforms often do it in the proxy instead.

**More than one CPU.** One Node process uses one CPU for its JavaScript. To use eight, run eight copies behind a load
balancer (or with `node:cluster`), with no state in memory: the database holds it (and Redis, for shared rate limits).
:::

:::step{type=recap}
You can now:

- explain the event loop, synchronous work that blocks it, and libuv's thread pool;
- find a blocking call by measuring how long others wait, and repair it;
- load-test with autocannon and read latency percentiles and requests per second;
- cache with `Cache-Control` and ETags, and choose what may be cached.

Next, chapter 20: health checks and a graceful shutdown, ready for production.
:::
