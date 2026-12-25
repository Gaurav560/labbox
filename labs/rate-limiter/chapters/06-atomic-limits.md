:::step{type=story title="Forty requests, ten tokens"}
Chapter 5 gave Pinpoint a shared count, but a fixed window, with its edge burst. Chapter 4's token bucket is better,
so a teammate moved it into Redis: the bucket's tokens and time now live in a Redis **hash** (a small record of named
fields under one key), shared by both servers. It passed every test they tried by hand.

Then a partner's batch job started 40 lookups **at the same moment**, from 40 threads. A full bucket holds 10 tokens.
Pinpoint let 38 of them through.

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
k6 run --quiet -e N=40 /workspace/06-atomic-limits/at_once.js 2>&1 | grep -E "answered|ERRO"
```

Captured twice with the starter:

```text
    answered_200...................: 38     244.080612/s
    answered_429...................: 2      12.846348/s
```

```text
    answered_200...................: 26     269.601521/s
    answered_429...................: 14     145.17005/s
```

A full bucket holds `CAPACITY = 10` tokens, so 10 should get through. It was 38, then 26: a different number each time,
which is the signature of a race. Send them one at a time instead and the starter gets it exactly right, because then
nothing overlaps.
:::

:::step{type=concept title="Read, think, write: where the race hides" file="06-atomic-limits/limiter.py" line="45-55"}
Read the starter's `take()`, lines 45 to 55:

1. Line 47: **read** the bucket from Redis (`HGETALL`, every field of the hash).
2. Lines 48 to 52: **think** in Python: refill, and decide.
3. Lines 53 and 54: **write** the new tokens back (`HSET`), and its lifetime.

Each `await` is a gap. While this request waits for Redis to answer line 47, the same server runs other requests,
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

A token bucket needs more than one command: read two fields, compute, write two fields, set a lifetime. There are three
classic ways to make several steps atomic:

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
(`INFO commandstats`) report about 15 to 30 microseconds of Redis time per call of Pinpoint's bucket script, and a little more when the
computer is busy.
:::

:::step{type=example title="Worked example: Lua from redis-cli"}
Before reading Pinpoint's script, try the basics by hand. `EVAL` runs a script; after the script come the number of
key names, then the key names, then any other arguments. Inside the script they are the tables `KEYS` and `ARGV`
(Lua counts from 1, not 0), and `redis.call(...)` runs a Redis command:

```bash run
redis-cli EVAL "return redis.call('INCR', KEYS[1])" 1 demo:count
```

```text
(integer) 1
```

Next, a script that hands out only so many tickets. How many there are arrives as its first argument:

```lua
local n = redis.call('INCR', KEYS[1])
if n > tonumber(ARGV[1]) then
  return 0
end
return 1
```

`local` makes a variable, `tonumber` turns the argument (which always arrives as text) into a number, and `if ... then
... end` is Lua's if. Ask three times for one of 2 tickets. The first command starts the count again from nothing:

```bash run
redis-cli DEL demo:tickets; for i in 1 2 3; do redis-cli EVAL "local n = redis.call('INCR', KEYS[1]) if n > tonumber(ARGV[1]) then return 0 end return 1" 1 demo:tickets 2; done
```

```text
(integer) 0
(integer) 1
(integer) 1
(integer) 0
```

The first line is the answer to `DEL`: there was nothing to delete yet. Then two tickets, and no third.

Arithmetic looks as in Python, and `math.min` and `math.max` do what Python's `min` and `max` do. Here are chapter 4's electric
buses again, 20 percent an hour and never above 100. The `0` says that this script uses no keys:

```bash run
redis-cli EVAL "return math.min(100, tonumber(ARGV[1]) + tonumber(ARGV[2]) * 20)" 0 35 2; redis-cli EVAL "return math.min(100, tonumber(ARGV[1]) + tonumber(ARGV[2]) * 20)" 0 90 5
```

```text
(integer) 75
(integer) 100
```

One trap is worth seeing now:

```bash run
redis-cli EVAL "return 0.5" 0; redis-cli EVAL "return tostring(0.5)" 0
```

```text
(integer) 0
"0.5"
```

Redis turns a Lua number into an **integer** on the way out, so `0.5` arrives as `0`. To return a fraction, return
it as text with `tostring` and convert it back in Python. Pinpoint's script does exactly that, because a wait of 0.4
seconds must not arrive as 0, which would mean "allowed".
:::

:::step{type=concept title="Pinpoint's bucket script, line by line" file="06-atomic-limits/limiter.py" line="14-35"}
Now read the script on lines 14 to 34. It is chapter 4's token bucket in Lua, with one line missing:

- **Lines 15 and 16** read Redis's own clock with `TIME`, which returns whole seconds and microseconds; `now` joins
  them into one number. Using Redis's clock instead of each server's means the two servers can never disagree about
  the time, even if one server's clock is a little off.
- **Lines 17 to 19** read the arguments: capacity, rate and cost, in this order.
- **Lines 20 to 22** read the bucket's two fields with `HMGET`. A new key has neither, and Redis hands the script `false` for each.
  `tonumber(false)` is `nil`, so `or capacity` starts the bucket full; `or now` means that no time has passed since it was counted.
- **Lines 23 and 24** are where the lazy refill belongs. (Two dashes, `--`, begin a comment in Lua, as `#` does in Python.) It is
  missing, and without it a bucket only ever gets emptier. You will write it.
- **Lines 25 to 30** decide: take `cost` tokens, or work out the wait for the missing ones.
- **Lines 31 to 33** write the bucket back, give it a 60-second lifetime (a full bucket is the same as no bucket, so
  idle keys can safely vanish), and return the wait as text.

Line 35, `r.register_script(BUCKET_LUA)`, gives you an object that you can call from Python. With the tickets script it would look
like this:

```python
tickets = r.register_script(TICKETS_LUA)
got_one = await tickets(keys=["demo:tickets"], args=[2])
```

`keys` arrives as `KEYS`, `args` as `ARGV`, in the same order, and you get back what the script returns.

What goes over the network is not the script but its **SHA1 hash** (a fixed-length fingerprint of its text), with the command
`EVALSHA`. Redis keeps the scripts it knows in its own memory. The very first time, it does not know this one yet and answers
`NOSCRIPT`; the client then loads the full text once (`SCRIPT LOAD`) and tries again. After that, every server can use the
hash, because they all talk to the same Redis. It happens again only when Redis has forgotten its scripts, after a restart for
example, and the client repairs that by itself in the same way.
:::

:::step{type=task task=atomic_bucket title="Your turn: one atomic step"}
Make `take()` use the bucket script, so that nothing can come between the reading and the writing. There are two places to work
in: the missing line of the script (the TODO on line 23) and `take()` itself (the TODO on line 41).

When you are done, all of this is true:

- the script brings the bucket up to date before it decides: `tokens` has grown by what arrived between `last` and `now`, at
  `rate` tokens a second, and is never above `capacity`. Should a clock ever be set back, the time that passed counts as 0, never
  as less;
- `take()` asks Redis **once** for each request: it calls the script for the key `bucket:<api key>` with the three arguments that
  the script reads, in the script's order. The cost is 1 for now;
- `take()` returns the wait as a number. The script answers with text, and you saw why;
- the reading, thinking and writing in Python, lines 45 to 55, are gone.

Save the file. As in the last chapter, you can try `take()` by itself first, without the app:

```bash run
cd /workspace/06-atomic-limits && python3 -c "import asyncio, limiter; print(asyncio.run(limiter.take('me')))"
```

```text
0.0
```

No waiting: the bucket of the key `me` is full. (A plain `0` instead of `0.0` means that the answer is still text.)

A mistake in the Lua shows here too. The last line of the error says what Redis did not understand, and in which line of the script:

```text
redis.exceptions.ResponseError: user_script:10: Script attempted to access nonexistent global variable 'lst' script: d00268d34b59827cd9c907fa043593ef1f1af4e4, on @user_script:10.
```

Here `last` was written `lst`. 10 is the line of the script, and line 14 of `limiter.py` is its line 1, so the mistake is in line 23.

Now restart both copies:

```bash run
cd /workspace/06-atomic-limits && bash run.sh
```

Then send the 40 lookups again:

```bash run
k6 run --quiet -e N=40 /workspace/06-atomic-limits/at_once.js 2>&1 | grep -E "answered|ERRO"
```

Captured twice with the finished code:

```text
    answered_200...................: 10     87.022693/s
    answered_429...................: 30     261.068079/s
```

```text
    answered_200...................: 10     144.600061/s
    answered_429...................: 30     433.800183/s
```

Exactly 10, both times. (If your burst takes longer than a tenth of a second you may see 11: at 10 tokens a second, one more has
arrived by then, and it was earned.)

Look at one bucket in Redis after a single lookup (`HGETALL` prints each field's name, then its value):

```bash run
K=see$RANDOM; curl -s -o /dev/null -H "X-API-Key: $K" http://lb:8080/pin/411001; redis-cli HGETALL bucket:$K; redis-cli TTL bucket:$K
```

```text
1) "tokens"
2) "9"
3) "ts"
4) "1798063058.51365"
(integer) 60
```

If every lookup answers 500, look at the end of the two logs, `tail -n 3 /tmp/pinpoint-800*.log`. A common mistake is
`TypeError: must be real number, not str`: the script's answer was not turned into a number. It is text, like `"0"`. In Python any
non-empty text is true, so `if wait:` treats every request as refused, and then `math.ceil("0")` fails.

Press **Check**. It sends 40 lookups for one new key at the same moment, through both servers. After a rest of 2.5 seconds it
sends 40 more for the same key: about 10 again, because the bucket is full, and not fuller. Then it puts two buckets into Redis by
hand, one that was counted 2 seconds ago, and one whose time lies ahead, as after a clock that was set back.
:::

:::step{type=task task=atomic_cost title="Your turn: bulk lookups pay inside the script"}
A bulk lookup of 5 PIN codes must pay 5 tokens, in the same atomic step.

When you are done, all of this is true:

- a bulk lookup takes one token for each of its PIN codes, or, when there are not enough, none at all;
- a single lookup still takes one;
- the script has not changed. It already compares, subtracts and works out the wait with its third argument, so the only
  question is what `take()` gives it.

Save the file and restart both copies:

```bash run
cd /workspace/06-atomic-limits && bash run.sh
```

Then send 10 bulk lookups of 5 at the same moment:

```bash run
k6 run --quiet -e N=10 -e BULK=1 /workspace/06-atomic-limits/at_once.js 2>&1 | grep -E "answered|ERRO"
```

Captured before this task, when every request paid one token, and then after it:

```text
    answered_200...................: 10     57.749673/s
```

```text
    answered_200...................: 2      34.215335/s
    answered_429...................: 8      136.86134/s
```

Before, all 10 got through: 50 lookups from a bucket of 10. Now 2 bulk lookups do, and they pay 10 tokens.

Press **Check**. It sends a bulk of 10 and, right after it, another bulk of 10, which must be refused. A third bulk of 10 meets a
bucket with 5 tokens, and must leave them there. Then it sends 10 bulk lookups of 5 at the same moment.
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
chapter 10), compare-and-swap instructions in processors ("write this only if the old value is still there"), and scripts
in Redis. Each one turns "check, then act" into a single step.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A teammate says: "Our limiter test sends 100 requests one after another and gets exactly 10 through. So there is no
race." What is wrong with the test?
:::
- [x] Its requests never overlap, and a race needs that
- [ ] Nothing: exactly 10 of 100 is right, so the limiter is right
- [ ] It sends too few: a race shows only after a thousand requests or more
:::explain
Sequential requests each finish before the next starts, so the gap between read and write is never used by anyone
else. Race conditions need concurrency to show, which is why `at_once.js` starts 40 senders together.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the script read the time with Redis's `TIME` instead of receiving `time.time()` from the app?
:::
- [ ] Because a script cannot do arithmetic with a time that Python sends
- [ ] Because reading the clock in Redis is faster than reading it in Python
- [x] So that every server goes by the same clock
:::explain
Each server has its own clock, and clocks drift. A server whose clock is 2 seconds ahead would add 2 seconds' worth of
tokens that were never earned, enough to fill an empty bucket at once. Redis's one clock is the same for everyone.
:::
:::

:::step{type=deep-dive title="Go deeper: scripts in production, and Redis Cluster"}
A few rules real teams follow for Redis scripts:

- **Keep them short.** Redis runs nothing else while a script runs. Pinpoint's script takes some microseconds, but a script
  that loops over thousands of keys can freeze Redis for everyone.
  After 5 seconds by default (`busy-reply-threshold`), Redis starts answering every other client with a `BUSY` error. Somebody
  can then stop the script with `SCRIPT KILL`, but only as long as it has not written anything. Once it has, stopping it halfway
  would leave half its work behind, so Redis refuses, and the only way out is `SHUTDOWN NOSAVE`: switch Redis off without
  saving.
- **Name every key in `KEYS`.** Redis Cluster splits keys across several servers by their names. A script may only
  touch keys passed in `KEYS`, and all of them must live on the same server: in a cluster, keys can be forced
  together with a **hash tag**, a part of the name in braces, like `bucket:{alice}` and `quota:{alice}`, which are
  then always stored together.
- **Functions.** Since Redis 7, scripts can also be loaded once as named **functions** (`FUNCTION LOAD`, `FCALL`),
  which are saved together with the data and are easier to version than a script hash.

You can ask Redis what your own script costs. `usec_per_call` is the average time of a call, in microseconds:

```bash run
redis-cli INFO commandstats | grep evalsha
```

```text
cmdstat_evalsha:calls=52,usec=1269,usec_per_call=24.40,rejected_calls=0,failed_calls=1
```

`failed_calls=1` is the very first call: Redis did not know the script yet and answered `NOSCRIPT`.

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
