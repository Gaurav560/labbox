:::step{type=story title="One partner, and everyone waits"}
Welcome to **Pinpoint**, a small company in Pune with one product: a **PIN code lookup API**. A delivery app sends
`411001` and gets back `Pune, Maharashtra`. A bank checks that the PIN code on a form belongs to the state the
customer typed. A shop's checkout fills in the city by itself. Each of these customers, called **partners**, sends
its requests with its own **API key**, a secret string that says who is asking.

This morning one partner, a delivery app, shipped a bug: a loop that looks up the same PIN code again and again, as
fast as it can, 400 times a second. Pinpoint did not crash. It did something worse: it became slow for **everyone**.
A bank whose code makes 5 polite lookups a second now waits more than a second for each answer, and some of its
requests are never even sent.

Nobody at Pinpoint did anything wrong. Pinpoint simply had no way to say "that is enough from you". In this course
you will build that way, step by step, the way real APIs do it: first on one server, then across many servers with
Redis, then with the details production needs.

:::mission
Measure what one flooding partner does to a polite one, then give Pinpoint its first rate limit: at most 5 requests a
second per API key, refused with the right HTTP answer.
:::
:::

:::step{type=history title="The story of rate limiting"}
:::before{title="Before there were limits"}
Every shared system meets the same problem sooner or later: a few users ask for much more than their share, and
everyone else waits. Early computer networks met it in the 1980s, when telephone companies began to carry computer
data. A network link carries a fixed number of bits a second; one computer that sends too fast fills the switches'
queues, and every other computer's data waits behind it.
:::

In 1986 **Jonathan S. Turner**, a computer scientist at Washington University in St. Louis, described a simple rule
for this in a paper in IEEE Communications Magazine: give each user a counter that goes up with every packet they
send and drains at a fixed rate, and refuse packets while the counter is too high. It became known as the **leaky
bucket**, and you will meet its close relative, the **token bucket**, in chapter 4. The standards for ATM networks
in the 1990s wrote a version of it down as the Generic Cell Rate Algorithm.

The web met the same problem when websites became **APIs**: programs calling programs, with no human clicking in
between. A program can send thousands of requests a second without noticing. For years every API answered "too
many" in its own way: some with `403 Forbidden`, some with `503 Service Unavailable`, some with made-up codes.

In April 2012 the IETF, the group that writes the internet's standards, published **RFC 6585**, "Additional HTTP
Status Codes". It gave rate limits their own answer: **429 Too Many Requests**. Its two authors were Mark
Nottingham, who has worked on HTTP's standards for many years, and Roy Fielding, one of the authors of HTTP/1.1
itself.

:::photo{src="/lesson-images/rate-limiter/fielding.webp" alt="Roy Fielding speaking on a stage, looking to the side, in a light shirt" credit="Phil Whitehouse" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3ARoy_Fielding_%28cropped%29.jpg"}
Roy Fielding at OSCON in 2008. He co-wrote HTTP/1.1 in the 1990s and, with Mark Nottingham, RFC 6585, which added 429 Too Many Requests in 2012.
:::

:::timeline
- **1986** Jonathan Turner describes the leaky bucket for shared networks.
- **1990s** ATM network standards write it down as the Generic Cell Rate Algorithm.
- **2012** RFC 6585 adds 429 Too Many Requests and suggests a Retry-After header with it.
- **2017** Stripe and Cloudflare publish how they limit requests at scale, both with Redis-style shared counters.
- **Today** Almost every public API has limits: GitHub's REST API allows 60 requests an hour without signing in and 5,000 with.
:::

:::solved
**Fair sharing.** A limit turns "whoever sends fastest wins" into "everyone gets a fair share". One buggy loop gets
refused quickly and cheaply, and the polite partners never notice it.
:::

:::usedby{title="Used at"}
Stripe (payments), Cloudflare (it sells rate limiting to millions of websites), GitHub, every cloud provider's API,
banks' and telecom companies' APIs, and the login pages of nearly every website.
:::

:::funfact
The same idea controls traffic on motorways. The first **ramp meters**, traffic lights that let cars onto a busy
motorway one at a time, were tried on Chicago's Eisenhower Expressway in 1963. The very first version was a police
officer standing on the ramp, waving cars on.
:::
:::

:::step{type=concept title="Pinpoint's code" file="01-why-limits/app.py" line="13-43"}
Let's read the app before we change it. Open `01-why-limits/app.py` on the right.

**Lines 13 to 15** create the FastAPI app and load `pincodes.json`: ten real head post office PIN codes, like
`411001` for Pune and `110001` for New Delhi, each with its city and state. `PINCODES` is a dict from PIN code to
place, so a lookup is one dict read.

**Lines 17 to 25** are the interesting part. A real Pinpoint would read a database, and a database does a limited
amount of work at once. This stand-in behaves the same way: `asyncio.Semaphore(5)` lets at most 5 lookups in at the
same time, and each one takes 20 ms (`asyncio.sleep(0.02)`). The sixth lookup waits at the `async with` until one of
the five finishes. So Pinpoint can answer at most **5 lookups every 20 ms, which is 250 lookups a second**. That
number is this lab's stand-in; a real database has a limit of its own, often much higher, but always some limit.

**Lines 33 to 43** are the endpoint. `GET /pin/411001` reads the PIN code from the path and the API key from the
`X-API-Key` header (FastAPI turns the parameter name `x_api_key` into that header name). Line 35 asks the limiter
whether this request may go through. Then it looks the PIN code up, answers `404` if Pinpoint does not know it, and
returns the place.

Now open `limiter.py`. Line 10's `allow()` is where your limit will live. Right now it is one line, `return True`:
everyone may always go through.

Check yourself: if 300 lookups arrive in the same second, how many can finish within that second? (250: the database
stand-in's limit. The other 50 wait.)
:::

:::step{type=try title="Ask Pinpoint something" file="01-why-limits/run.sh"}
Start Pinpoint in the terminal. `run.sh` starts one copy of the app on port 8001:

```bash run
cd /workspace/01-why-limits && bash run.sh
```

Now look up Pune's PIN code with an API key:

```bash run
curl -s -H "X-API-Key: demo" localhost:8001/pin/411001; echo
```

```text
{"pin":"411001","city":"Pune","state":"Maharashtra"}
```

And without one:

```bash run
curl -s localhost:8001/pin/411001; echo
```

```text
{"detail":[{"type":"missing","loc":["header","x-api-key"],"msg":"Field required","input":null}]}
```

FastAPI refused it before your code ran: `Header()` makes the header required. So every request that reaches
`allow()` has a key, and the key tells us **who** is asking. That is the first thing every limit needs.

Finally, eight lookups in a row from one key:

```bash run
for i in $(seq 8); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: alice" localhost:8001/pin/411001; done; echo
```

```text
200 200 200 200 200 200 200 200
```

All eight went through. With `return True`, nothing ever will be refused.
:::

:::step{type=try title="Measure what a flood does" file="01-why-limits/flood.js"}
First, how fast is one polite lookup when nothing else is happening? `curl -w` prints the time each request took:

```bash run
for i in 1 2 3 4 5; do curl -s -o /dev/null -w "%{http_code} %{time_total}s\n" -H "X-API-Key: polite" localhost:8001/pin/560001; done
```

```text
200 0.020799s
200 0.019503s
200 0.020894s
200 0.020469s
200 0.020478s
```

About 20 ms: the database stand-in's time, and almost nothing else.

Now open `flood.js`. It is a script for **k6**, a load testing tool: a program that sends many requests on a
schedule and measures the answers. It runs two senders at the same time for 10 seconds. The `flood` scenario sends
400 lookups a second with the key `flood`, like the delivery app's buggy loop. The `polite` scenario sends 5 a
second with the key `polite`, like the bank, and records how long each one took in `polite_ms`. Run it (it takes 10
seconds):

```bash run
k6 run --quiet flood.js 2>&1 | grep -E "polite_ms|polite_ok|flood_ok|dropped|http_reqs"
```

Captured in this lab:

```text
     dropped_iterations.............: 1315   116.953877/s
     flood_ok.......................: 2698   239.955558/s
     http_reqs......................: 2737   243.424153/s
     polite_ms......................: med=1.23s   p(95)=1.24s   max=1.25s
     polite_ok......................: 39     3.468594/s
```

Read it line by line:

- `flood_ok 2698`: the flood got almost 240 lookups a second answered. That is nearly all of Pinpoint's 250.
- `polite_ms med=1.23s`: the polite partner's **median** lookup (the middle one, when all are sorted by time) took
  1.23 seconds instead of 20 ms, more than 60 times slower. `p(95)` is the **95th percentile**: 95 out of 100
  requests were at least this fast. Here even that is 1.24 s.
- `polite_ok 39`: the bank wanted 50 lookups in 10 seconds and got 39. `dropped_iterations 1315` counts requests
  k6 could not even start, because all its senders were stuck waiting for answers.

Why so slow? The flood asks for 400 a second and the database stand-in finishes 250 a second, so 150 more requests
join the queue every second. A polite request arrives at the back of that queue and waits behind hundreds of flood
requests. **The flood does not need to crash Pinpoint to hurt everyone; it only needs to fill the queue.**
:::

:::step{type=concept title="What a rate limit is"}
A **rate limit** is a rule of the form: **who** may make **how many** requests **per how long**. For Pinpoint's
first limit:

| Part | Pinpoint's answer | Why |
|---|---|---|
| Who | each API key | a key is one partner, so each partner gets its own share |
| How many | 5 | enough for a polite partner, far below the database's 250 |
| Per how long | one second | short, so a refused partner can try again soon |

The limit is checked **first**, at the top of the endpoint, before any real work. That is the whole trick: refusing
a request costs almost nothing (no database, no queue), so the flood is turned away cheaply and the database's
capacity stays free for everyone else.

The photo below shows the same idea on a road. A **ramp meter** is a traffic light at the entrance to a motorway.
It lets cars in at a fixed rate, often one car per green light, so the motorway itself keeps moving instead of
jamming. The cars that wait, wait on the ramp, not on the motorway.

:::photo{src="/lesson-images/rate-limiter/rampmeter.webp" alt="Two traffic lights showing green on poles beside a motorway on-ramp, with a small sign reading 1 car per green each lane, and a yellow merge sign" credit="Eric Polk" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ARamp_control_meter_in_California.jpg"}
A ramp meter in Downey, California. The small sign says the rule plainly: one car per green, each lane.
:::

Careful: a rate limit protects the **shared** part of the system, here the database, by limiting each **user**. It
does not make Pinpoint faster; it decides who waits. Polite partners should never notice it. A partner who notices
it is sending more than their share.
:::

:::step{type=example title="Worked example: counting per key and per second"}
Before you write Pinpoint's limiter, here is the exact pattern on a different problem. This code is **only to read;
it is not in your project**. Imagine a chat server that lets each user send at most 2 messages a second:

```python
import time

counts = {}  # {(user, second): messages so far}

def may_send(user):
    window = (user, int(time.time()))
    counts[window] = counts.get(window, 0) + 1
    return counts[window] <= 2
```

Line by line:

- `int(time.time())` is the current **Unix time** (seconds since 1 January 1970) without its fraction. Every moment
  within the same second gives the same whole number, so it names "this second".
- `window = (user, second)` is a **tuple**, a small fixed pair of values. Tuples can be dict keys, so each user gets
  a separate count for each second.
- `counts.get(window, 0)` reads the count so far, or 0 if this user has sent nothing yet this second. Adding 1 counts
  the message that is asking right now.
- `return counts[window] <= 2` allows the first and second message and refuses the third. Because we count first and
  compare after, the comparison is `<=`, not `<`.

Watch the dict as riya sends three messages in one second and kabir sends one:

:::trace{title="may_send, within second 1764748800"}
| call | window | counts after | returns | note |
|---|---|---|---|---|
| may_send("riya") | ("riya", 1764748800) | {riya: 1} | True | first message this second |
| may_send("riya") | ("riya", 1764748800) | {riya: 2} | True | second: still at most 2 |
| may_send("kabir") | ("kabir", 1764748800) | {riya: 2, kabir: 1} | True | a different user, a different count |
| may_send("riya") | ("riya", 1764748800) | {riya: 3, kabir: 1} | False | 3 is over 2: refused |
:::

A second later, `int(time.time())` is `1764748801`, a new tuple, a fresh count of 0. The old counts stay in the dict
for now; chapter 2 cleans them up.
:::

:::step{type=predict title="Guess first"}
:::question
With a limit of 5 a second per key, the flood sends 400 a second with one key. About how many of its lookups a second
reach the database?
:::
- [ ] 250, the database's limit
- [x] 5
- [ ] 0, because the key is blocked
:::explain
Every second the key starts a fresh count, so the first 5 go through and the other 395 are refused before they reach
the database. The key is never blocked for good; it simply gets its fair share each second.
:::
:::

:::step{type=task task=count_per_key title="Your turn: count each key's requests"}
Give Pinpoint its first limit: at most `LIMIT` (5) requests a second for each API key.

Step by step:

1. In `limiter.py`, below the TODO in `allow()`, work out this request's window: the key and the current second.
2. Add 1 to that window's count in `_counts` (starting from 0 if it has none).
3. Return whether the count is at most `LIMIT`, instead of `return True`.
4. Restart Pinpoint so it runs your new code: `bash run.sh`.
5. Try it: the loop of eight lookups from the try step should now print five `200`s, then three refusals.

The usual slips: counting with one number for everybody (then one partner's flood blocks the bank too), comparing
with `<` (only 4 get through), or forgetting to restart the app.

Press **Check**. It sends 8 lookups from one fresh key within one second, then 3 from another.
:::

:::step{type=concept title="Saying no the right way: 429 and Retry-After" file="01-why-limits/app.py" line="35-39"}
Look at lines 35 to 39. When `allow()` says no, Pinpoint answers `403 Forbidden`. That answer is wrong, and the
difference matters to the partner's program.

**403** means "you are not allowed to do this". A well-written client treats it as permanent: wrong key, no access,
stop trying, alert a human. A partner whose code sees 403 during a busy minute might switch Pinpoint off.

**429 Too Many Requests** (RFC 6585) means "you may do this, just not this often". It is temporary by definition. The
RFC adds two details:

- The answer **may include a `Retry-After` header**: how many seconds to wait before trying again. A careful client
  waits exactly that long, instead of guessing or, worse, retrying at once and making the flood bigger.
- The answer should say what happened, in its body, so a developer reading logs understands it. (The RFC also says
  a 429 must never be stored by a cache, so a refusal is never served to someone else later.)

In FastAPI, an `HTTPException` takes a `headers` dict for exactly this:

```python
raise HTTPException(
    status_code=503,
    detail="Down for maintenance until 02:00.",
    headers={"Retry-After": "120"},
)
```

That is only an example of the shape, not Pinpoint's code: a server under maintenance may also send Retry-After,
with `503 Service Unavailable`. Header values are always **strings**, so a number of seconds is written `"120"`, not
`120`.

Check yourself: Pinpoint's limit is per second. A partner refused now can safely try again after how long? (At most
1 second: by then a new second has started, with a fresh count.)
:::

:::step{type=task task=answer_429 title="Your turn: answer 429 with Retry-After"}
Make refused lookups get the answer HTTP has for rate limits.

Step by step:

1. In `app.py`, replace the `403` on line 39 with status `429`.
2. Give the exception `headers={"Retry-After": "1"}`.
3. Write a `detail` that tells a developer what happened, like `f"Too many requests: at most {limiter.LIMIT} a second
   per API key."`
4. Run `bash run.sh`, then look at a refusal in full with `curl -i`, which prints the status line and the headers:

```bash run
for i in 1 2 3 4 5; do curl -s -o /dev/null -H "X-API-Key: bob" localhost:8001/pin/411001; done; curl -si -H "X-API-Key: bob" localhost:8001/pin/411001
```

Captured with the finished code:

```text
HTTP/1.1 429 Too Many Requests
date: Thu, 03 Dec 2026 06:27:52 GMT
server: uvicorn
retry-after: 1
content-length: 63
content-type: application/json

{"detail":"Too many requests: at most 5 a second per API key."}
```

(HTTP header names are not case-sensitive: `Retry-After` and `retry-after` are the same header.)

Press **Check**. It sends 7 lookups in one second and reads the refusals.
:::

:::step{type=try title="The flood again, with the limit" file="01-why-limits/flood.js"}
Run the same flood as before, now with your limiter in place:

```bash run
k6 run --quiet flood.js 2>&1 | grep -E "polite_ms|polite_ok|flood_ok|flood_429|http_reqs"
```

Captured in this lab:

```text
     flood_429......................: 3946   393.766881/s
     flood_ok.......................: 55     5.488388/s
     http_reqs......................: 4052   404.344502/s
     polite_ms......................: med=20.24ms  p(95)=21.08ms  max=24.24ms
     polite_ok......................: 51     5.089232/s
```

Compare the two runs:

| | No limit | Limit of 5 a second per key |
|---|---|---|
| polite partner, median | 1.23 s | 20.24 ms |
| polite partner, 95th percentile | 1.24 s | 21.08 ms |
| polite lookups answered | 39 | 51 |
| flood lookups answered | 2,698 | 55 |
| flood requests refused with 429 | 0 | 3,946 |

The polite partner is back to the 20 ms it got when it was alone. The flood still sent 400 a second, but 394 of every
400 were refused in well under a millisecond, without touching the database. (55 rather than exactly 50 got through
because 10 seconds of sending touch 11 different seconds, each with its own fresh count of 5.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A partner's code gets `403 Forbidden` from an API during a busy minute. What will a careful client most likely do?
:::
- [ ] Wait a second and try again
- [x] Treat it as permanent: stop and report a problem with its access
- [ ] Send the same request faster
:::explain
403 means "not allowed", which does not get better by waiting. That is why rate limits use 429, which means "not now",
together with Retry-After, which says when.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where in the endpoint should the limit be checked?
:::
- [x] First, before the database is touched
- [ ] After the lookup, before the answer is sent
- [ ] In the partner's own code
:::explain
A limit protects the shared database, so it must refuse before the expensive part. A refusal after the lookup would
save nothing: the database would already have done the work.
:::
:::

:::step{type=deep-dive title="Go deeper: how big companies decide their limits"}
Real limits are chosen from two sides. From below: what can the shared parts (database, other services, the bill for
a paid upstream API) handle in total? From above: what does a normal, polite client need? The limit sits between
them, usually well above normal use, so only bugs and abuse hit it.

GitHub's REST API, as its documentation states today, allows 60 requests an hour per network address without signing
in, and 5,000 an hour per user with a token. Stripe described four separate limiters in 2017: a request rate limiter
per user, a limit on requests running at the same time, and two "load shedders" that refuse less important traffic
when the whole fleet is busy.

Two things in your limiter will not survive production, and the next chapters fix them. `_counts` grows by one entry
for every key in every second and never shrinks (chapter 2). And it lives in this one process's memory: run two copies
of Pinpoint behind a load balancer and each counts on its own, so every partner gets twice the limit (chapter 5).
:::

:::step{type=recap}
You can now:

- measure what a flood does to other users, with k6's median and 95th percentile;
- write a rate limit as who, how many, and per how long, and check it before any expensive work;
- count requests per key and per second with a dict keyed by a tuple;
- refuse with `429 Too Many Requests` and a `Retry-After` header, instead of 403.

Next, chapter 2: windows longer than a second, the burst that slips through at a window's edge, and a Retry-After
that is exactly right.
:::
