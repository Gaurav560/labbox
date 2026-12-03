:::step{type=story title="Two servers, twice the limit"}
Pinpoint is growing. One server is no longer enough, so the team now runs **two copies** of the app, and in front of
them a **load balancer**: a small server that receives every request and passes each one to one of the copies.
Partners still call one address and never know there are two.

The day after the switch, a partner writes in, puzzled. Its contract says 10 lookups a second. Its logs say it is
getting 20, and it wants to know whether it is about to be billed for them. Nobody changed the limiter. It is the same
code, counting correctly, on each server.

This is the most common rate limiting bug in the world, and the reason this course is filed under system design: a
limit that is correct on one server quietly multiplies when the system grows.

:::mission
Move the per-key limit into Redis so both servers share one count (10 a second per key, however many servers), and
make sure the counts clean themselves up.
:::
:::

:::step{type=concept title="Pinpoint now: two copies and a load balancer" file="05-shared-limit/run.sh" line="7-9"}
From this chapter on, your lab has two new machines next to your workspace:

| Name | What it is | Address |
|---|---|---|
| `lb` | the load balancer, **nginx** (a widely used web server, here only passing requests on) | `http://lb:8080` |
| `redis` | Redis 7.4, an in-memory data store that many programs can share | `redis:6379` |

Look at lines 7 to 9 of `run.sh`. It starts the app **twice**, on ports 8001 and 8002, each in its own process with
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
Start both copies:

```bash run
cd /workspace/05-shared-limit && bash run.sh
```

Ask the load balancer four times and watch `served_by`:

```bash run
for i in 1 2 3 4; do curl -s -H "X-API-Key: demo" http://lb:8080/pin/411001; echo; done
```

```text
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8001"}
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8002"}
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8002"}
{"pin":"411001","city":"Pune","state":"Maharashtra","served_by":"8002"}
```

Random, about half each. Now 30 lookups from one key, starting just after a new second begins (`sort | uniq -c`
counts each answer):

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
another, a thousand `INCR`s from a hundred servers give exactly a thousand. This is the textbook pattern: Redis's own
documentation for `INCR` describes a rate limiter built exactly this way, with one key per client and per second.

From Python, with the `redis.asyncio` client already set up on line 7 of `limiter.py`:

```python
count = await r.incr("rl:alice:1796279876")
```

`await` because the answer comes back over the network; while one request waits for Redis, the app serves others.
The key name follows a convention worth keeping: a prefix that says what the key is for (`rl`, for rate limit), then
the API key, then the second, joined with colons. With it you can find every limiter key with one pattern, `rl:*`.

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
and Redis's own documentation has teaching material on rate limiting, from the `INCR` pattern you are about to write
to the Lua scripts of chapter 6.
:::

:::step{type=task task=per_key_limit title="Your turn: count in Redis"}
Make `allow()` count in Redis, so the limit of 10 a second per key holds across both copies.

Step by step:

1. In `limiter.py`, below the TODOs on line 17, build the key's name: `rl:` + the API key + `:` + the current second
   (`int(time.time())`).
2. `await r.incr(name)` and keep the count it returns.
3. Return whether the count is at most `LIMIT`. Delete the three lines that used `_counts` (and the dict itself, lines
   11 and 12): nothing should count in memory any more.
4. Run `bash run.sh` and the 30-lookup command again. Captured with the finished code:

```text
     10 200
     20 429
```

5. Look at the keys in Redis. `redis-cli --scan --pattern "rl:*"` lists them (it walks through the keys a few at a
   time; never use `KEYS *` on a busy production Redis, which blocks it while it lists everything):

```bash run
redis-cli --scan --pattern "rl:*" | head -3
```

Press **Check**. It runs a real load test through the load balancer: one key at 30 a second for 3 seconds (about 10 a
second should get through), another at 4 a second (all should), and the 95th percentile must stay under 50 ms.
:::

:::step{type=concept title="Counters that clean up after themselves"}
Every second, every active key leaves a counter in Redis: `rl:alice:1796279876`, `rl:alice:1796279877`, and so on.
In chapter 2 you saw what never-forgotten counts cost in Python: about 15 GB a day for 1,000 busy partners. Redis
keeps everything in memory too, so it has the same problem, unless each key knows when to go.

**`EXPIRE key seconds`** gives a key a lifetime. When it runs out, Redis deletes the key by itself. `TTL key` shows the
seconds left: a positive number, `-1` if the key has no expiry (it will live for ever), or `-2` if the key does not
exist. A counter for one second is useless one second later, so an expiry of 2 seconds is plenty: long enough for
requests that arrive at the very end of their second, short enough to keep Redis small.

There is a trap in the order. If the app runs `INCR` and then, in a second command, `EXPIRE`, and the app crashes or
loses its connection between the two, the key is left with no expiry, for ever. Redis's documentation shows the fix:
send both in a **transaction**, `MULTI ... EXEC`, which Redis runs as one unit. In `redis.asyncio` that is a
**pipeline** with `transaction=True`: the commands are collected and sent together, and Redis runs them back to back.

```python
async with r.pipeline(transaction=True) as pipe:
    count, _ = await pipe.incr(name).expire(name, 2).execute()
```

`execute()` returns one result per command, in order: the new count, and `True` from `EXPIRE`, which the `_` throws
away.

Is the pipeline faster too? It sends both commands in one **round trip** (the time for a message to go to Redis and
the answer to come back) instead of two. Measured in this lab, where Redis is on the same machine:

| What, from the workspace | Time per call, measured in this lab |
|---|---|
| add 1 to a count in a Python dict | 0.12 microseconds |
| `await r.incr(...)`: one Redis round trip | 25.2 microseconds |
| `INCR`, then `EXPIRE`, as two awaits | 52.2 microseconds |
| `INCR` + `EXPIRE` in one pipeline with `transaction=True` | 47.4 microseconds |

Here the saving is small, because a round trip on one machine is only about 25 microseconds. Between two real
servers, every round trip also crosses the network, and then sending one instead of two matters more. Notice the
first two lines too: counting in Redis is about 200 times slower than counting in a dict. Still a fraction of a
millisecond, and the price of a limit that is right.
:::

:::step{type=task task=keys_expire title="Your turn: counters that disappear"}
Make every `rl:` counter expire a moment after its second ends.

Step by step:

1. Replace the plain `await r.incr(name)` with a pipeline (`transaction=True`) that sends `INCR` and `EXPIRE name 2`
   together.
2. Take the count from the first of `execute()`'s results.
3. Run `bash run.sh`, make a few lookups, and look at the counters' lifetimes:

```bash run
for k in $(redis-cli --scan --pattern "rl:*" | head -2); do echo "$k TTL $(redis-cli TTL $k)"; done
```

Captured with the finished code:

```text
rl:demo:1796279876 TTL 1
rl:blast:1796279878 TTL 2
```

Run it again a few seconds later: those keys are gone. A `TTL` of `-1` means a key will never expire.

The usual slip: calling `expire` only when the count is 1 (only on the first request of the second), in a separate
command. It works until the day the app restarts between the two commands.

Press **Check**. It reads the TTL of every counter the load test created.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why can't each server keep its own count and divide the limit by the number of servers (5 each for 2 servers)?
:::
- [ ] It would be too slow
- [x] The load balancer does not split one key's requests exactly evenly, so a key could be refused at 6 a second on one server while the other is idle
- [ ] Redis requires it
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

:::step{type=deep-dive title="Go deeper: when Redis itself is the bottleneck"}
Every request now makes one round trip to Redis. One Redis server handles a very large number of simple commands a
second, so for most APIs that is plenty. At very large scale, teams do one of three things:

- **Shard**: split the keys across several Redis servers (Redis Cluster does this by key name), so each holds part of
  the counts.
- **Count locally, sync often**: each server counts in memory and sends its counts to Redis every few hundred
  milliseconds. Less exact, far fewer round trips.
- **Limit at the edge**: count in the load balancer or a gateway (nginx has a `limit_req` module, a leaky bucket; API
  gateways have rate limiting built in) before requests reach the app at all.

Pinpoint's fixed window in Redis still has chapter 2's edge burst. In the next chapter you will move chapter 4's token
bucket into Redis, and meet the problem that makes that harder than it looks: a race between servers.
:::

:::step{type=recap}
You can now:

- explain why an in-memory limit multiplies by the number of servers, and show it with a real burst;
- count per key and per second in Redis with `INCR`, shared by every copy of the app;
- give every counter a lifetime with `EXPIRE`, sent in the same transaction as the `INCR`;
- read `TTL` and know what `-1` and `-2` mean, and list keys safely with `--scan`.

Next, chapter 6: two requests that read the same tokens at the same moment, and one atomic step that stops them.
:::
