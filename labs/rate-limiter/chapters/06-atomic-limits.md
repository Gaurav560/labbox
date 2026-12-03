:::step{type=story title="Forty requests, ten tokens"}
Chapter 5 gave Pinpoint a shared count, but a fixed window, with its edge burst. Chapter 4's token bucket is better,
so a teammate moved it into Redis: the bucket's tokens and time now live in a Redis **hash** (a small record of named
fields under one key), shared by both servers. It passed every test they tried by hand.

Then a partner's batch job started 40 lookups **at the same moment**, from 40 threads. A full bucket holds 10 tokens.
Pinpoint let 34 of them through.

Nothing in the code is wrong line by line. The bug is in the **gaps between the lines**, where other requests can run.
This chapter is about those gaps: what a **race condition** is, why it appears the moment two things share data, and
how Redis lets you close the gaps completely.

:::mission
See the race with a real burst, then make the token bucket take its tokens in one atomic step inside Redis, cost
included.
:::
:::

:::step{type=try title="Forty at once" file="06-atomic-limits/at_once.js"}
Start this chapter's two copies:

```bash run
cd /workspace/06-atomic-limits && bash run.sh
```

`at_once.js` is a k6 script that starts `N` senders and has each send one lookup at the same moment, all with one new
API key (made once, in `setup()`). Run it with 40 senders:

```bash run
k6 run --quiet -e N=40 at_once.js 2>&1 | grep -E "answered"
```

Captured twice with the starter:

```text
     answered_200...................: 34     391.323884/s
     answered_429...................: 6      69.057156/s
```

```text
     answered_200...................: 32     307.803434/s
     answered_429...................: 8      76.950858/s
```

A full bucket holds `CAPACITY = 10` tokens, so 10 should get through. It was 34, then 32: a different number each time,
which is the signature of a race. Send them one at a time instead and the starter gets it exactly right, because then
nothing overlaps.
:::

:::step{type=concept title="Read, think, write: where the race hides" file="06-atomic-limits/limiter.py" line="44-54"}
Read the starter's `take()`, lines 44 to 54:

1. Line 46: **read** the bucket from Redis (`HGETALL`, every field of the hash).
2. Lines 47 to 51: **think** in Python: refill, and decide.
3. Lines 52 and 53: **write** the new tokens back (`HSET`), and its lifetime.

Each `await` is a gap. While this request waits for Redis to answer line 46, the same server runs other requests,
and the other server runs its own. Imagine two requests, A and B, arriving together when the bucket holds 1 token:

:::trace{title="Two requests, one token, no atomic step"}
| step | request A | request B | tokens in Redis | note |
|---|---|---|---|---|
| 1 | reads: 1 token | | 1 | |
| 2 | | reads: 1 token | 1 | B reads before A has written |
| 3 | decides: 1 >= 1, allow | | 1 | |
| 4 | | decides: 1 >= 1, allow | 1 | B decides on the same old value |
| 5 | writes 0 | | 0 | |
| 6 | | writes 0 | 0 | B overwrites A's write with the same 0 |
:::

Both requests were allowed with one token, and the bucket says 0, as if only one had been. With 40 requests
overlapping, many read the same full bucket before any write lands. This pattern has a name: **read-modify-write**, or
**check-then-act**. It is safe only when nothing can run between the read and the write.

A **race condition** is any bug whose result depends on the timing of things running at once. It is easy to miss:
every test that sends one request at a time passes, and it only shows under real load, differently every time.

:::diagram{name="rl-race"}
Press Play: two requests read the same token before either writes, then the same two inside one atomic step.
:::
:::

:::step{type=predict title="Guess first"}
:::question
Would the race go away if Pinpoint ran only **one** copy of the app?
:::
- [ ] Yes, one process cannot race with itself
- [x] No, requests inside one process also run between each other's awaits
- [ ] Only if Redis runs on the same machine
:::explain
FastAPI runs many requests at once on one event loop. While one request awaits Redis's answer, another runs, reads the
same tokens, and both decide on the old value. Two servers make the race more likely, but one is enough.
:::
:::

:::step{type=concept title="Atomic: nothing in between"}
An operation is **atomic** when nothing else can happen in the middle of it: other operations see the state from
before it or after it, never halfway. In chapter 5, `INCR` was atomic, which is why the counter was safe: reading,
adding 1 and writing happen inside one Redis command.

A token bucket needs more than one command: read two fields, compute, write two fields, set a lifetime. Two classic
ways to make several steps atomic:

| Approach | How | Cost |
|---|---|---|
| A lock | take a lock, read, write, release (chapter 11 of Redis in practice) | an extra round trip or two, and what if the holder dies? |
| Optimistic retry | `WATCH` the key, read, then `MULTI ... EXEC`; Redis cancels the write if the key changed, and you try again | many retries under heavy contention |
| Run it inside Redis | a **Lua script**: Redis runs the whole script as one command | the logic is written in Lua |

Redis can run small programs written in **Lua**, a small language designed to be embedded in other programs. The rule
that matters: **Redis runs a script from its first line to its last with nothing else in between**, exactly as it runs
one `INCR`. Every other client waits until the script ends. So read, think and write inside one script, and the race
is impossible.

The price: while a script runs, Redis does nothing else, so scripts must be short. In this lab, Redis's own statistics
(`INFO commandstats`) report about 32 microseconds of Redis time per call of Pinpoint's bucket script.
:::

:::step{type=example title="Worked example: Lua from redis-cli"}
Before reading Pinpoint's script, try the basics by hand. `EVAL` runs a script; after the script come the number of
key names, then the key names, then any other arguments. Inside the script they are the tables `KEYS` and `ARGV`
(Lua counts from 1, not 0), and `redis.call(...)` runs a Redis command:

```bash run
redis-cli EVAL "return redis.call('INCR', KEYS[1])" 1 demo:count
```

```text
1
```

A script that only hands out 2 tickets (key `demo:tickets`, limit `2` in `ARGV[1]`), run three times:

```bash run
redis-cli EVAL "local n = redis.call('INCR', KEYS[1]) if n > tonumber(ARGV[1]) then return 0 end return 1" 1 demo:tickets 2
```

Captured, three runs:

```text
1
1
0
```

`local` makes a variable, `tonumber` turns the argument (which always arrives as text) into a number, and `if ... then
... end` is Lua's if. One trap is worth seeing now:

```text
$ redis-cli EVAL "return 0.5" 0
0
$ redis-cli EVAL "return tostring(0.5)" 0
0.5
```

Redis turns a Lua number into an **integer** on the way out, so `0.5` arrives as `0`. To return a fraction, return
it as text with `tostring` and convert it back in Python. Pinpoint's script does exactly that, because a wait of 0.4
seconds must not arrive as 0, which would mean "allowed".
:::

:::step{type=concept title="Pinpoint's bucket script, line by line" file="06-atomic-limits/limiter.py" line="14-34"}
Now read the script on lines 14 to 33. It is chapter 4's token bucket, word for word, in Lua:

- **Lines 15 and 16** read Redis's own clock with `TIME`, which returns whole seconds and microseconds; `now` joins
  them into one number. Using Redis's clock instead of each server's means the two servers can never disagree about
  the time, even if one server's clock is a little off.
- **Lines 17 to 19** read the arguments: capacity, rate and cost.
- **Lines 20 to 22** read the bucket's two fields with `HMGET`. A new key has neither, so `tonumber(nil)` is `nil`,
  and `or capacity` starts it full; `or now` gives it no refill.
- **Line 23** is the lazy refill, with `math.max(0, ...)` so time can never run backwards.
- **Lines 24 to 29** decide: take `cost` tokens, or work out the wait for the missing ones.
- **Lines 30 to 32** write the bucket back, give it a 60-second lifetime (a full bucket is the same as no bucket, so
  idle keys can safely vanish), and return the wait as text.

Line 34, `r.register_script(BUCKET_LUA)`, gives you an object to call from Python:

```python
wait = await bucket(keys=["bucket:alice"], args=[10, 10, 1])
```

It sends the script's **SHA1 hash** (a fixed-length fingerprint of its text) with `EVALSHA`, so the whole script text
is not sent on every request. The first time each process calls it, Redis does not know the hash yet, answers
`NOSCRIPT`, and the client loads the full script once (`SCRIPT LOAD`) and tries again.
:::

:::step{type=task task=atomic_bucket title="Your turn: one atomic step"}
Make `take()` call the bucket script instead of reading and writing from Python.

Step by step:

1. In `limiter.py`, below the TODOs on line 40, replace lines 44 to 54 with one call:
   `await bucket(keys=[...], args=[...])` for the key `bucket:<api key>`, with `CAPACITY`, `RATE` and a cost of 1.
2. The script returns the wait as text: return it as a `float`.
3. Run `bash run.sh`, then the 40 senders again. Captured twice with the finished code:

```text
     answered_200...................: 10     215.899472/s
     answered_429...................: 30     647.698416/s
```

```text
     answered_200...................: 10     277.730664/s
     answered_429...................: 30     833.191992/s
```

Exactly 10, every time.

4. Look at one bucket in Redis after a single lookup (`HGETALL` prints each field's name, then its value):

```bash run
K=see$RANDOM; curl -s -o /dev/null -H "X-API-Key: $K" http://lb:8080/pin/411001; redis-cli HGETALL bucket:$K; redis-cli TTL bucket:$K
```

```text
tokens
9
ts
1796280008.670747
60
```

The usual slip: forgetting `float(...)`. The script's answer is text, like `"0"`. In Python any non-empty text is
true, so `if wait:` treats every request as refused, and then `math.ceil("0")` fails: every lookup answers 500, and
`/tmp/pinpoint-8001.log` ends with `TypeError: must be real number, not str`.

Press **Check**. It sends 40 lookups for one new key at the same moment, through both servers.
:::

:::step{type=task task=atomic_cost title="Your turn: bulk lookups pay inside the script"}
A bulk lookup of 5 PIN codes must take 5 tokens, in the same atomic step.

Step by step:

1. Pass `take()`'s `cost` as the script's third argument instead of 1. The script already compares, subtracts and
   computes the wait with `ARGV[3]`.
2. Run `bash run.sh`, then 10 bulk lookups of 5 at the same moment:

```bash run
k6 run --quiet -e N=10 -e BULK=1 at_once.js 2>&1 | grep -E "answered"
```

Captured with the starter, then with the finished code:

```text
     answered_200...................: 10     80.34471/s
```

```text
     answered_200...................: 2      85.889428/s
     answered_429...................: 8      343.557711/s
```

With the starter, all 10 got through: 50 lookups from a bucket of 10. Now 2 bulk lookups, 10 tokens.

Press **Check**. It runs a bulk of 10 then a single lookup, and 10 bulk lookups of 5 at once.
:::

:::step{type=history title="Interlocking"}
Railways met race conditions long before computers. Two trains must never be given conflicting routes, and in the
19th century signalmen set routes by pulling heavy levers that moved the points and signals. A tired signalman could
pull two levers that set conflicting routes.

The answer was **interlocking**: a mechanical frame under the levers in which pulling one lever physically locks every
lever that would conflict with it. The decision and the action became one step that nothing could come between.

:::photo{src="/lesson-images/rate-limiter/lever.webp" alt="A row of tall railway signal levers in red, yellow and black standing in an iron frame on the wooden floor of a signal tower" credit="SriMesh" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ALever_frame_Oban_Tower_SRM.jpg"}
The lever frame of the Oban interlocking tower, now at the Saskatchewan Railway Museum in Canada.
:::

Software reinvented the idea many times: locks in operating systems, transactions in databases (Postgres on call,
chapter 10), compare-and-swap instructions in processors, and scripts in Redis. Each one turns "check, then act" into
a single step.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A teammate says: "Our limiter test sends 100 requests one after another and gets exactly 10 through. So there is no
race." What is wrong with the test?
:::
- [ ] Nothing, 10 is right
- [x] Requests one after another never overlap; a race only shows when requests run at the same moment
- [ ] It should send 1,000 requests
:::explain
Sequential requests each finish before the next starts, so the gap between read and write is never used by anyone
else. Race conditions need concurrency to show, which is why `at_once.js` starts 40 senders together.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the script read the time with Redis's `TIME` instead of receiving `time.time()` from the app?
:::
- [x] So every server uses the same clock, even if one server's clock is a little off
- [ ] Because Lua cannot do arithmetic on times
- [ ] Because it is faster
:::explain
Each server has its own clock, and clocks drift. A server whose clock is 2 seconds ahead would refill buckets with 20
tokens that were never earned. Redis's one clock is the same for everyone.
:::
:::

:::step{type=deep-dive title="Go deeper: scripts in production, and Redis Cluster"}
A few rules real teams follow for Redis scripts:

- **Keep them short.** Redis runs nothing else while a script runs. Pinpoint's takes about 32 microseconds; a script
  that loops over thousands of keys can freeze Redis for everyone. After 5 seconds by default
  (`busy-reply-threshold`), Redis starts answering every other client with a `BUSY` error until someone stops the script
  with `SCRIPT KILL`; by then the damage is done.
- **Name every key in `KEYS`.** Redis Cluster splits keys across several servers by their names. A script may only
  touch keys passed in `KEYS`, and all of them must live on the same server: in a cluster, keys can be forced
  together with a **hash tag**, a part of the name in braces, like `bucket:{alice}` and `quota:{alice}`, which are
  then always stored together.
- **Functions.** Since Redis 7, scripts can also be loaded once as named **functions** (`FUNCTION LOAD`, `FCALL`),
  which survive restarts and are easier to version than a script hash.

Stripe's 2017 post describes a token bucket per user in Redis for its request limiter, and the example code its
author published alongside the post does the whole check in one Lua script, relying on scripts running atomically.
:::

:::step{type=recap}
You can now:

- explain a race condition, and show one with a real burst of concurrent requests;
- recognise the read-modify-write pattern and why every `await` in it is a gap;
- run Lua scripts in Redis with `EVAL`, and read one line by line, `KEYS`, `ARGV` and `redis.call`;
- move a token bucket into one atomic script, with Redis's own clock and the request's cost.

Next, chapter 7: a limit for everyone together, and plans that give partners different limits.
:::
