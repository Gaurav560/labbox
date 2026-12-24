:::step{type=story title="Two servers, twice the limit"}
Pinpoint is growing. One server is no longer enough, so the team now runs **two copies** of the app, and in front of
them a **load balancer**: a small server that receives every request and passes each one to one of the copies.
Partners still call one address and never know there are two.

The day after the switch, a partner writes in, puzzled. Its contract says 10 lookups a second. Its logs say it is
getting 20, and it wants to know whether it is about to be billed for them. Nobody changed the limiter. It is the same
code, counting correctly, on each server.

This happens to almost every team whose limiter counts in the app's own memory, and it is the reason this course is filed
under system design: a limit that is correct on one server quietly multiplies when the system grows.

:::mission
Move the per-key limit into Redis so both servers share one count (10 a second per key, however many servers), and
make sure the counts clean themselves up.
:::
:::

:::step{type=concept title="Pinpoint now: two copies and a load balancer" file="05-shared-limit/run.sh" line="16-22"}
From this chapter on, you use two more machines, which run next to your workspace:

| Name | What it is | Address |
|---|---|---|
| `lb` | the load balancer, **nginx** (a widely used web server, here only passing requests on) | `http://lb:8080` |
| `redis` | Redis 8.12, an in-memory data store that many programs can share | `redis:6379` |

Look at lines 16 to 22 of `run.sh`. This loop starts the app **twice**, on ports 8001 and 8002, each in its own process with
its own memory, like two separate servers. The environment variable `PORT` tells each copy which one it is, and the
app returns it as `served_by`, so you can see who answered.

The load balancer is configured in this lab's settings with one rule: for each request, pick port 8001 or 8002 at
random, half and half (nginx's `split_clients`, keyed by each request's random id). Partners call `lb:8080` only.

A **process** is a running program with its own private memory. That is the whole problem in one sentence: chapter
1's `_counts` dict lives in a process's memory, so two processes have two dicts, and neither knows what the other
has counted.

:::diagram{name="rl-two-servers"}
Press Play: one partner's requests are split between two copies, each with its own count, then with one count in Redis.
:::
:::

:::step{type=try title="See both copies answer" file="05-shared-limit/limiter.py" line="11-24"}
Start both copies. As before, `run.sh` first stops the app that was running, and you run it again after every change:

```bash run
cd /workspace/05-shared-limit && bash run.sh
```

Ask the load balancer four times and watch `served_by`:

```bash run
for i in 1 2 3 4; do curl -s -H "X-API-Key: demo" http://lb:8080/pin/411001; echo; done
```

Captured in this lab:

```text
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8001"}
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8001"}
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8001"}
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8002"}
```

The choice is random: here three answers came from one copy and one from the other. Over many lookups it is about half each.

Now 30 lookups from one key, starting just after a new second begins (`sort | uniq -c` counts each answer):

```bash run
sleep $(python3 -c "import time; print(1.05 - time.time() % 1)"); for i in $(seq 30); do curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: blast" http://lb:8080/pin/411001; done | sort | uniq -c
```

Captured with the starter:

```text
     20 200
     10 429
```

`LIMIT = 10`, and 20 got through. Each copy saw about 15 of the 30, allowed 10 of them and refused 5. Lines 11 to 24 of
`limiter.py` are chapter 1's dict, unchanged: correct on each server, wrong for the system.

(Now and then it is 19. The choice is random, and when one copy happens to get fewer than 10 of the 30, it refuses none of them.)
:::

:::step{type=predict title="Guess first"}
:::question
Pinpoint grows to 5 copies behind the load balancer, each with the in-memory limiter of 10 a second. One key floods.
About how many lookups a second get through?
:::
- [ ] 10
- [ ] 20
- [x] 50
:::explain
Each copy allows 10 a second, and the flood reaches all five: about 50. The more Pinpoint grows, the weaker its limit
becomes, which is the opposite of what anyone wants.
:::
:::

:::step{type=concept title="One count that every server shares"}
The fix is to keep the count in **one place that every copy can reach**. That place must be:

- **shared**: every server reads and changes the same number;
- **fast**: it is checked on every request, so it must answer in well under a millisecond;
- **atomic** for counting: two servers adding 1 at the same moment must give +2, never +1.

Redis fits all three. It keeps data in memory, answers over the network, and runs one command at a time, so a single
command can never be interrupted halfway by another.

The command for counting is **`INCR key`**: add 1 to the number stored at `key` and return the new value. If the key
does not exist, Redis treats it as 0 first, so the first `INCR` returns 1. Because Redis runs commands one after
another, a thousand `INCR`s from a hundred servers give exactly a thousand.

Try it on something that has nothing to do with limits: a website that counts its visitors, with one counter for each page and
day. `redis-cli` sends one command to Redis and prints the answer:

```bash run
redis-cli INCR visits:home:2026-12-24; redis-cli INCR visits:home:2026-12-24; redis-cli INCR visits:contact:2026-12-24
```

```text
(integer) 1
(integer) 2
(integer) 1
```

Two visits to the home page and one to the contact page. Run it again and the counts go on from there: a counter stays in Redis
until somebody deletes it.

In Python, every Redis command is a method of the client, with the same name in small letters. The client is already set up on
line 7 of `limiter.py`:

```python
visitors = await r.incr("visits:home:2026-12-24")
```

`await` because the answer comes back over the network; while one request waits for Redis, the app serves others.

The names follow a convention worth keeping: a prefix that says what the key is for (`visits`), then what is counted (`home`),
then the period (the day), joined with colons. Pinpoint's counters do the same with the prefix `rl`, for rate limit, the API
key and the current second: `rl:alice:1796279876` counts alice's lookups in one second. With such names you can find every
limiter key with one pattern, `rl:*`. Redis's own documentation for `INCR` describes a rate limiter built exactly this way,
with one key per client and per second.

Check yourself: two servers call `INCR rl:alice:1796279876` at the same moment, on a key that does not exist yet. What
do they get back? (One gets 1 and the other 2, in some order. Never 1 and 1.)
:::

:::step{type=history title="Redis, and the man who built it"}
Redis was written in 2009 by **Salvatore Sanfilippo**, known online as antirez, an Italian programmer. He was building
a real-time web analytics tool and his database could not keep up with the writes, so he wrote a small server that
kept its data in memory and offered simple commands on simple structures: strings, counters, lists, sets. He released
it as open source, and it spread quickly to companies that needed fast shared state: counters, caches, queues, and
rate limiters.

:::photo{src="/lesson-images/rate-limiter/antirez.webp" alt="Portrait of a smiling man with curly dark hair, a beard and black glasses, in a checked shirt, holding a clicker on a stage" credit="dotconferences" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3ASalvatore_Sanfilippo.png"}
Salvatore Sanfilippo, who created Redis in 2009, speaking at a conference.
:::

Rate limiting is one of the jobs Redis is best known for. Stripe described in 2017 that its rate limiters run on Redis,
and Redis's own documentation has teaching material on rate limiting, from the `INCR` pattern you are about to build
to the Lua scripts of chapter 6.
:::

:::step{type=task task=per_key_limit title="Your turn: count in Redis"}
Make `allow()` count in Redis, so that the limit of 10 a second per key holds across both copies. The TODO is on line 17 of
`limiter.py`; the second TODO, on line 20, is your next task.

When you are done, all of this is true:

- every lookup adds 1 to a counter in Redis and gets the new count back;
- each key has one counter for each second, named `rl:<api key>:<second>`, for example `rl:alice:1796279876`. The second is the
  Unix time as a whole number;
- `allow()` returns `True` as long as the count is at most `LIMIT`, and `False` above it;
- nothing is counted in the app's own memory any more. `_counts` is gone, from line 12 and from the function.

Save the file. You can try `allow()` by itself first, without the app. It is an `async` function, so `asyncio.run` has to run it:

```bash run
cd /workspace/05-shared-limit && python3 -c "import asyncio, limiter; print(asyncio.run(limiter.allow('me')))"
```

```text
True
```

The first lookup of the key `me` may go through. A mistake in your code shows here at once, with its line.

Try it in the terminal, as here, and do not leave such a line at the bottom of `limiter.py`. The app would run that line too, while
it starts, and the connection to Redis that the line opens is dead as soon as the line has ended. The app's first lookups would then
answer `500`, with `RuntimeError: Event loop is closed` in the log.

Now restart both copies:

```bash run
cd /workspace/05-shared-limit && bash run.sh
```

Then send the 30 lookups again:

```bash run
sleep $(python3 -c "import time; print(1.05 - time.time() % 1)"); for i in $(seq 30); do curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: blast" http://lb:8080/pin/411001; done | sort | uniq -c
```

Captured with the finished code:

```text
     10 200
     20 429
```

Now look at the counters in Redis. `redis-cli --scan --pattern "rl:*"` lists them. It walks through the keys a few at a time;
never use `KEYS *` on a busy production Redis, which blocks it while it lists everything:

```bash run
redis-cli --scan --pattern "rl:*" | head -3
```

```text
rl:blast:1798065659
rl:me:1798065626
```

One counter for the 30 lookups, and one for `me`, from your own try. The number at the end of each name is the second.

If Pinpoint answers `500` now, the end of `/tmp/pinpoint-8001.log` names the line. A common reason is a forgotten `await`: then
`count` is not a number yet, and Python cannot compare it with `LIMIT`
(`TypeError: '<=' not supported between instances of 'coroutine' and 'int'`).

Press **Check**. It sends 14 lookups from one key within one second, one after the other: exactly 10 may go through. Then it sends
40 at the same moment, and again only 10 may pass. That is the hard case: reading the count and writing it back as two commands
passes the first part and fails this one. Last comes a real load test through the load balancer: one key at 30 a second for 3
seconds (about 10 a second should get through), another at 4 a second (all should), and the 95th percentile must stay under 50 ms.

Do not be surprised when Check reports 13 a second for the first key. Three seconds of load touch four seconds on the clock, the
first and the last one only in part, and each of them allows 10. So up to 40 lookups get through a limiter that is right.
:::

:::step{type=concept title="Counters that clean up after themselves"}
Every second, every active key leaves a counter in Redis: `rl:alice:1796279876`, `rl:alice:1796279877`, and so on.
In chapter 2 you saw what never-forgotten counts cost in Python: about 15 GB a day for 1,000 busy partners. Redis
keeps everything in memory too, so it has the same problem, unless each key knows when to go.

**`EXPIRE key seconds`** gives a key a lifetime. When it runs out, Redis deletes the key by itself. `TTL key` shows the
seconds left: a positive number, `-1` if the key has no lifetime (it will stay for ever), or `-2` if the key does not
exist. Ask about the visitors' counter from before, give it a minute to live, and ask again:

```bash run
redis-cli TTL visits:home:2026-12-24; redis-cli EXPIRE visits:home:2026-12-24 60; redis-cli TTL visits:home:2026-12-24
```

```text
(integer) -1
(integer) 1
(integer) 60
```

How long should a lifetime be? A counter for one second is useless one second later, so 2 seconds is plenty: long enough for
requests that arrive at the very end of their second, short enough to keep Redis small.

There is a trap in the order. If the app runs `INCR` and then, in a second command, `EXPIRE`, and the app crashes or
loses its connection between the two, the key is left with no lifetime, for ever. Redis's documentation shows the fix:
send both in a **transaction**, `MULTI ... EXEC`, which Redis runs as one unit. In `redis.asyncio` that is a
**pipeline** with `transaction=True`: the commands are collected and sent together, and Redis runs them back to back.

Here it is on a different counter. This code is **only to read; it is not in your project**. A download service adds up the
bytes that each customer fetches in a day, and keeps each day's total for two days, 172,800 seconds:

```python
name = "bytes:alice:2026-12-24"
async with r.pipeline(transaction=True) as pipe:
    total, _ = await pipe.incrby(name, 512).expire(name, 172800).execute()
```

`INCRBY` is `INCR` with an amount. Nothing is sent until `execute()`, which returns one result for each command, in order: the
new total, and `True` from `EXPIRE`, which the `_` throws away.

Redis 8.8 and newer have one command that does both, **`INCREX`** (increment and expire), and this lab's Redis is new
enough:

```bash run
redis-cli INCREX bytes:bob:2026-12-24 BYINT 512 EX 172800 ENX
```

```text
1) (integer) 512
2) (integer) 512
```

It answers with the new total and with how much was added. `ENX` sets the lifetime only when the key has none yet. In Python
that is `await r.increx(name, byint=512, ex=172800, enx=True)`, which returns the same two numbers as a list. The transaction
works on every Redis you will meet, also an older one; `INCREX` is shorter. Both are safe, and you may use either.

What do they cost? One **round trip** is the time for a message to go to Redis and the answer to come back. Measured in this
lab, where Redis runs on the same computer:

| What, from the workspace | Time per call, measured in this lab |
|---|---|
| chapter 1's `allow()`: a count in a Python dict | 0.23 microseconds |
| `await r.incr(...)`: one Redis round trip | 67 microseconds |
| `INCR`, then `EXPIRE`, as two awaits | 128 microseconds |
| `INCR` + `EXPIRE` in one pipeline with `transaction=True` | 108 microseconds |
| `INCREX`, one command for both | 78 microseconds |

Each number is the middle one of 20,000 calls. The computer was busy with other work at the time, so your numbers may well be
smaller. How they compare with each other stayed about the same in thirteen runs.

Three things are worth seeing:

- **Counting in Redis takes about 300 times as long as in a dict**, and it is still less than a tenth of a millisecond. That is the
  price of a count that is right on every server.
- **Two awaits cost two round trips.** The pipeline sends its commands in one message, so there is one round trip. It saves only a
  little here, because the way to a Redis on the same computer is short. Between two real servers every round trip crosses the network,
  and saving one counts for more.
- **`INCREX` costs little more than `INCR` alone**: one short command, one round trip.
:::

:::step{type=task task=keys_expire title="Your turn: counters that disappear"}
Make every `rl:` counter disappear by itself a moment after its second ends.

When you are done, all of this is true:

- every new counter has a lifetime of 2 seconds, also one that counts a single lookup and never another;
- the count and its lifetime reach Redis in one step that cannot be cut in half: one transaction, or one command that does
  both;
- `allow()` still answers from the count, exactly as before. Take care which part of Redis's answer is the count.

Save the file and restart both copies:

```bash run
cd /workspace/05-shared-limit && bash run.sh
```

Then make five lookups, and ask for the lifetime of the counters they left:

```bash run
for i in $(seq 5); do curl -s -o /dev/null -H "X-API-Key: demo" http://lb:8080/pin/411001; done; for k in $(redis-cli --scan --pattern "rl:demo:*"); do echo "$k TTL $(redis-cli TTL $k)"; done
```

Captured with the finished code:

```text
rl:demo:1798063034 TTL 2
```

(Two lines, if the five lookups were not all in the same second.) Three seconds later they are gone:

```bash run
sleep 3; redis-cli --scan --pattern "rl:demo:*" | wc -l
```

```text
0
```

The counters that your last task left behind have no lifetime, and they keep it that way: new code does not change old keys. In
production you would delete them once by hand.

The usual slip: `INCR` first, and then `EXPIRE` as a second command, perhaps only when the count is 1. It works until the day the
app stops between the two.

The order inside the transaction matters too. `EXPIRE` on a counter that does not exist yet does nothing. So a transaction that
begins with it leaves the counter without a lifetime after the first lookup, and most partners never make a second one in the
same second.

Press **Check**. It makes 8 lookups with a new key and reads how long each of its counters will live. Then a key asks just once, and
Check watches what reaches Redis: the count and the lifetime must arrive together, and the counter must have its lifetime afterwards.
:::

:::step{type=try title="Where should a limiter live?"}
Your limiter sits in Pinpoint's code. That is not the only place for one. On its way from the partner's program to the database, a
request passes several places, and each of them could say no:

| Place | What it knows about a request | Good for |
|---|---|---|
| The partner's own program | everything it is going to send | clients that wait by themselves. It protects nobody from the others |
| The edge: a **CDN** (content delivery network), servers all over the world that stand between the visitors and you | address and path | floods, stopped far away from your servers |
| The load balancer, or an **API gateway** (a load balancer that also checks keys and counts usage) | address, path and headers | one coarse limit in front of many services |
| A **sidecar**: a small program next to each copy of a service, through which all its requests pass | the same, for one service | companies with many services in many languages |
| The app: the endpoint, or a **middleware** (a function that every request of the app passes through) | everything: the partner's plan, the number of PIN codes | limits by plan, by cost, by what the request does |

The further out a limiter stands, the more work it saves, and the less it knows.

You can try the third place now. nginx has a limiter built in, and this lab's load balancer uses it for one extra path:
`http://lb:8080/edge/...` leads to the same two copies, but through nginx's limiter. These lines of its settings do it:

```nginx
limit_req_zone $http_x_api_key zone=edge:1m rate=2r/s;
limit_req_status 429;

location /edge/ {
    limit_req zone=edge burst=5;
    ...
}
```

nginx keeps one state for each value of the `X-API-Key` header, in 1 megabyte of its own memory. `rate=2r/s` is 2 requests a second,
and `burst=5` lets 5 more come at once. The second line makes a refusal a 429; without it, nginx answers 503. There is no Python and
no Redis in it.

What will these settings do with 12 lookups that arrive at the same moment? Make a guess, then send them. `curl` prints how long each
answer took, and what kind of answer it was:

```bash run
seq 12 | xargs -P 12 -I{} curl -s -o /dev/null -w "%{http_code} after %{time_total} s  %{content_type}\n" -H "X-API-Key: night" http://lb:8080/edge/pin/411001 | sort
```

```text
200 after 0.024843 s  application/json
200 after 0.523798 s  application/json
200 after 1.020323 s  application/json
200 after 1.525491 s  application/json
200 after 2.018477 s  application/json
200 after 2.518736 s  application/json
429 after 0.000689 s  text/html
429 after 0.000740 s  text/html
429 after 0.000740 s  text/html
429 after 0.000829 s  text/html
429 after 0.000833 s  text/html
429 after 0.001070 s  text/html
```

It is chapter 4's `leaky.py`, to the half second: one is answered at once, five wait in line, and six are refused. nginx's
documentation says that this limiter uses the "leaky bucket" method, and `burst` is the number of places in the line. With
`burst=5 nodelay` nobody waits: six are answered at once, and after that 2 a second, like a token bucket.

Now look at the last column. nginx wrote the refusals itself, as a page in HTML and without a `Retry-After`. Pinpoint never saw
these six requests. That is what a limiter out here is good at, and it is also its weakness:

- it counts requests. It does not know that one bulk request asks for ten PIN codes, or that some partners pay for more;
- a request without a key has an empty header, and nginx does not count those at all;
- every nginx counts for itself. With two load balancers the limit doubles, and you are back at the start of this chapter. (Only
  nginx's paid version can share these counts between servers.)

So big systems limit in more than one place. Outside stands a wide limit that knows little and stops floods cheaply. The exact limits
stand in the app. Pinpoint's contracts speak of keys, plans and lookups, so its limiter belongs in the app, and nginx in front of it
could still refuse an address that sends hundreds of requests a second.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why can't each server keep its own count and divide the limit by the number of servers (5 each for 2 servers)?
:::
- [x] One key's requests are not split evenly, so one server refuses while another is idle
- [ ] The parts do not add up: 5 on each of 2 servers would let more than 10 through in total
- [ ] Each server must first ask the others for their counts, and that takes too long
:::explain
It is a real technique (local limits, no shared store), but only approximate: the split is random, servers come and
go, and a busy key can hit one server's half-limit while the other half is unused. A shared count is exact.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`TTL rl:alice:1796279876` returns `-1`. What does it mean?
:::
- [ ] The key expired a second ago
- [x] The key exists and will never expire
- [ ] The key does not exist
:::explain
-1 means no expiry is set: the key will stay in Redis's memory until someone deletes it. A key that does not exist
returns -2.
:::
:::

:::step{type=try title="Will one Redis be enough? Do the sum first" file="05-shared-limit/estimate.py" line="10-14"}
In a system design interview, and in a real project, this step comes before the first line of code: write down what the system has
to do, and work out what that costs. You do it now because you have seen the two things that a lookup costs: one question to Redis,
and at most one small counter.

First the requirements. Each line is a question that you would ask the team:

| Question | Pinpoint's answer |
|---|---|
| Who is counted? | every API key, over all servers together |
| What may one key do? | 10 lookups a second |
| How exact must it be? | exact: partners pay by the lookup and read their contract |
| How many lookups are there? | 10 million a day from all partners, and in the busiest second five times the average |
| How long may the check take? | less than 1 millisecond. The lookup itself takes 20 |
| What happens while Redis is down? | lookups go on. You will build that in chapter 10 |

The numbers stand on lines 10 to 14 of `estimate.py`. The program does the sum, and for the last line it measures how long one question
to Redis takes:

```bash run
cd /workspace/05-shared-limit && python3 estimate.py
```

```text
10,000,000 lookups a day
an average second:   116 lookups
the busiest second:  579 lookups, and each one asks Redis once
one Redis server:    0.6% busy in that second
counters in Redis:   at most 1,157, together 0.1 MB
asking Redis once:   0.10 ms, and 2.49 ms with a new connection every time
```

Line by line:

- A day has 86,400 seconds, so 10 million lookups are only 116 in an average second, and five times that in the busiest one.
- One Redis server handles about 100,000 simple commands a second. For Pinpoint it would be busy 0.6 percent of the time.
- A counter lives for 2 seconds, so there are never more of them than lookups in the last 2 seconds. One of them takes about 100
  bytes with its name and its lifetime (between 87 and 115, measured in this lab). Pinpoint needs a tenth of a
  megabyte.
- One question takes a tenth of a millisecond, far below the 1 that is allowed.

**One small Redis is enough for Pinpoint, with a lot of room.** That is a design decision, and it stands on numbers now. More servers
would only be more things that can break.

The last line shows something else. A new connection for every question makes it about twenty times slower. So the client on line 7 of
`limiter.py` keeps its connections open and uses them again: a command borrows a free one and gives it back. That is called a
**connection pool**. This client's pool opens at most 100 connections. When 150 lookups on one copy ask at the same moment, 50 of them
fail with `MaxConnectionsError: Too many connections`. A `BlockingConnectionPool` lets them wait for a free one instead.

And where does the 100,000 come from? Redis brings a program that measures it:

```bash run
redis-benchmark -q -n 20000 -t incr
```

```text
INCR: 23121.39 requests per second, p50=0.919 msec
```

This lab's Redis gets only half of one processor core, on a computer with a lot of other work. Redis's own documentation shows runs
with 72,000 and with 180,000 `SET`s a second. Measure your own server before you rely on such a number.

Now let Pinpoint grow a thousand times. Set `LOOKUPS_A_DAY` to `10_000_000_000`, save the file, and run `estimate.py` again:

```text
10,000,000,000 lookups a day
an average second:   115,741 lookups
the busiest second:  578,704 lookups, and each one asks Redis once
one Redis server:    578.7% busy in that second
counters in Redis:   at most 1,157,407, together 115.7 MB
asking Redis once:   0.11 ms, and 2.47 ms with a new connection every time
```

The memory is still no problem. The work is: it is almost six times what one Redis can do. These are the ways out, and big systems use
several of them together:

- **Shard.** Spread the counters over several Redis servers by their names, so that each counter always lives on the same one. Six
  servers carry this load, and eight leave some room. Redis Cluster does the spreading by itself.
- **Remember a no.** Sharding does not help against one single key with 200,000 lookups a second, because all of its counting happens
  on one server. That is called a **hot key**. But once a key is over its limit, it stays over it until the second ends. A copy of the
  app that remembers this for the rest of the second does not have to ask Redis again.
- **Count here, add up later.** Each copy counts in its own memory and tells Redis its sum a few times a second: a handful of commands
  instead of thousands. The price is exactness. Between two messages no copy knows what the others let through, and a sudden burst can
  pass the limit.
- **One Redis for each region.** Light in a glass fibre needs more than 60 milliseconds from Mumbai to Frankfurt and back. A check that
  may take 1 millisecond cannot ask a Redis on another continent. So each region gets its own Redis, and its own share of the limit.

Every one of them costs exactness, or more machines to look after. Take it when the sum says that you need it, and not before.

Pinpoint's fixed window in Redis still has chapter 2's burst at the edge. In the next chapter you will move chapter 4's token
bucket into Redis, and meet the problem that makes that harder than it looks: a race between servers.
:::

:::step{type=recap}
You can now:

- explain why an in-memory limit multiplies by the number of servers, and show it with a real burst;
- count per key and per second in Redis with `INCR`, shared by every copy of the app;
- give every counter a lifetime with `EXPIRE`, sent in the same transaction as the `INCR`;
- read `TTL` and know what `-1` and `-2` mean, and list keys safely with `--scan`;
- say what a limiter can know at the edge, in the load balancer and in the app, and choose the place for a limit;
- work out from the lookups of a day whether one Redis server is enough, and name the ways out when it is not.

Next, chapter 6: two requests that read the same tokens at the same moment, and one atomic step that stops them.
:::
