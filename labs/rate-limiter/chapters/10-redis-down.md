:::step{type=story title="The limiter is down. Is Pinpoint?"}
Every limit you built lives in Redis now: buckets, quotas, the sign-in code logs. That made them shared and exact.
It also made Redis a part of every single request. So here is the question every system design review eventually
asks: **what happens when Redis stops answering?**

Not "Redis crashes cleanly", which is the easy case: connections are refused at once and errors come back fast. The
hard case is a Redis that is **slow** or **stuck**: busy with a long command, its server swapping memory, a network
problem that drops packets. Requests are sent and no answer comes. A program that waits politely for that answer
waits for as long as the trouble lasts.

Pinpoint's limiter protects Pinpoint. It must never be the thing that takes Pinpoint down.

:::mission
Make Pinpoint stay up when Redis stops answering: lookups keep being served (fail open), and sign-in codes, which cost
money, stop safely (fail closed), each within a fraction of a second.
:::
:::

:::step{type=try title="Pause Redis" file="10-redis-down/limiter.py" line="7-9"}
Start this chapter's copies (this chapter's app is chapter 9's finished app, with two new TODOs):

```bash run
cd /workspace/10-redis-down && bash run.sh
```

Redis has a command made for exactly this test: **`CLIENT PAUSE milliseconds ALL`** stops it from running any client's
commands for that long. Connections stay open and commands are accepted, but no answer comes until the pause ends:
the "stuck Redis" case. This command pauses Redis for 3 seconds, then sends a lookup and a sign-in code request at the
same moment (`&` runs the first `curl` in the background, `wait` waits for it), and finally counts the messages sent:

```bash run
redis-cli CLIENT PAUSE 3000 ALL; curl -s -o /dev/null -w "lookup: %{http_code} in %{time_total}s\n" -H "X-API-Key: calm" http://lb:8080/pin/411001 & curl -s -o /dev/null -w "code:   %{http_code} in %{time_total}s\n" -H "Content-Type: application/json" -d '{"phone": "+919833333333"}' http://lb:8080/otp; wait; sleep 1; redis-cli LLEN sms:outbox
```

Captured with the starter:

```text
OK
code:   200 in 3.092955s
lookup: 200 in 3.111961s
1
```

Both requests simply **waited**: 3.1 seconds, the whole pause, then carried on as if nothing had happened. That
sounds harmless. It is not:

- In those 3 seconds, every request to Pinpoint waits too. At 50 lookups a second, 150 requests pile up in the two
  servers, each holding memory and a connection. A pause of a minute would mean thousands.
- The partners' own code waits, and usually times out and **retries**, adding even more requests.
- The sign-in code was sent once Redis woke up. Here that was fine. But had Redis come back with its data lost, the
  limits would have started from zero, mid-attack.

Lines 7 to 9 of `limiter.py`: the Redis client is created with no **timeout**, so it waits for ever.
:::

:::step{type=concept title="Timeouts: decide how long to wait"}
A **timeout** is a promise to yourself: "if no answer comes within this long, stop waiting and treat it as an error".
Every call over a network needs one, because the network can always be slower than you planned.

`redis-py` takes two:

| Setting | Limits | Pinpoint |
|---|---|---|
| `socket_connect_timeout` | how long to wait while opening a connection | 0.2 s |
| `socket_timeout` | how long to wait for each answer once connected | 0.2 s |

Why 0.2 seconds? A healthy Redis answers Pinpoint's script in well under a millisecond (chapter 6 measured about 32
microseconds of Redis time per call). 0.2 seconds is hundreds of times longer than normal, so it never fires by
accident, and short enough that a partner barely notices when it does.

With timeouts, a stuck Redis no longer makes requests wait. It makes them **fail**, after 0.2 seconds, with
`redis.exceptions.TimeoutError`. Captured with timeouts set but nothing else changed:

```text
$ redis-cli CLIENT PAUSE 3000 ALL; curl -s -w " %{http_code} in %{time_total}s\n" -H "X-API-Key: calm" http://lb:8080/pin/411001
OK
Internal Server Error 500 in 0.201973s
$ grep -h "redis.exceptions" /tmp/pinpoint-800*.log | tail -1
redis.exceptions.TimeoutError: Timeout reading from redis:6379
```

Fast, but a 500: still down, just quicker. The timeout turns "waiting" into "an error you can handle". The next step
is deciding **what to do** with that error.
:::

:::step{type=concept title="Fail open, fail closed"}
When a check cannot be made, a system has two choices:

- **Fail open**: allow the request anyway. The service stays up; for a while, nobody is limited.
- **Fail closed**: refuse the request. Nothing unsafe happens; for a while, the service is down for that action.

Neither is right in general. The question is: **what does a mistake cost?**

| Endpoint | If we wrongly allow (fail open) | If we wrongly refuse (fail closed) | Choice |
|---|---|---|---|
| `GET /pin` lookups | a flooder gets through for a minute; the database may slow down | every partner's lookups fail, Pinpoint is down | **open** |
| `POST /otp` codes | an attacker sends thousands of paid messages | partners wait a minute to sign in | **closed** |

For lookups, the limiter exists to keep Pinpoint healthy, and failing closed would do the very thing it was meant to
prevent. For sign-in codes, the limiter exists to protect money, and an unlimited minute can cost real money. Stripe's
example code for its 2017 post, for instance, lets requests through when Redis errors: for its API, staying available
was the right default.

These names come from engineering. A **fail-safe** design picks the safe state for when something breaks. An electrical
**circuit breaker** cuts the power when a circuit draws too much current: it fails **open** (in electrical terms, an
open circuit carries no current), because a fire is worse than darkness.

:::photo{src="/lesson-images/rate-limiter/breaker.webp" alt="An open white electrical cabinet on a wall, showing a row of black and white circuit breakers with small switches" credit="Dmitry G" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AFuse_box_fixing_is_ready.JPG"}
Circuit breakers in a home's electrical cabinet. Each one picks a safe state when something goes wrong.
:::

Careful with the words: an electrical breaker that "opens" stops the current, while a limiter that "fails open" lets
requests through. The words are the same, the meanings opposite. Think about what each one lets **through**.
:::

:::step{type=predict title="Guess first"}
:::question
Pinpoint fails open for lookups. Redis is down for 10 minutes, and during that time a partner's bug floods 400 lookups
a second. What protects the database?
:::
- [ ] The token buckets
- [x] Nothing in the limiter, during those 10 minutes
- [ ] The daily quota
:::explain
All of Pinpoint's limits live in Redis, so failing open means none of them runs. That is the trade-off you accepted.
The Go deeper step shows what real systems add for it: a small limit in each server's own memory, used while Redis is
away.
:::
:::

:::step{type=task task=fail_open title="Your turn: lookups survive"}
Make lookups keep working, quickly, while Redis is not answering.

Step by step:

1. In `limiter.py`, below the TODO on line 7, create the client with `socket_timeout=0.2` and
   `socket_connect_timeout=0.2`.
2. In `app.py`, change `guard()` so that the limits run inside `try:` and a `redis.RedisError` (the base of every
   redis-py error, timeouts included) is caught: log a warning with the key and the error, and return without
   raising, so the request goes on. A neat way: move the body of `guard()` into a helper, `limits()`, and make
   `guard()` call it inside `try`.
3. You need `import logging` and a logger (`log = logging.getLogger("pinpoint")`), and `import redis.asyncio as redis`
   in `app.py` for the exception class.
4. Run `bash run.sh` and the pause command again. Captured with the finished code:

```text
OK
code:   503 in 0.202793s
lookup: 200 in 0.223056s
0
```

(The 503 for the code is the next task.) The lookup was served in 0.22 seconds while Redis was paused. And the logs
say so, which matters: someone must know the limiter is off.

```text
$ grep -hE "limiter" /tmp/pinpoint-800*.log | tail -2
limiter unavailable, no sign-in codes sent: TimeoutError('Timeout reading from redis:6379')
limiter unavailable, letting calm through: TimeoutError('Timeout reading from redis:6379')
```

The usual slip: catching every `Exception`. That would also hide your own bugs (a typo becomes "limiter unavailable").
Catch `redis.RedisError` only.

Press **Check**. It pauses Redis for 2.5 seconds and times a lookup.
:::

:::step{type=task task=fail_closed title="Your turn: no codes without limits"}
Make `POST /otp` refuse, quickly and clearly, when its limits cannot be checked, and send nothing.

Step by step:

1. In `send_code` (below the TODO on line 106), run the two `allow_in_window` checks inside `try:`.
2. Catch `redis.RedisError`: log an error, then raise an `HTTPException` with status **503 Service Unavailable**, a
   detail a person can read, and a `Retry-After` header (60 seconds is reasonable: Redis trouble rarely clears in
   less).
3. Keep the decisions after the `try`: refuse with 429 when a check said no, exactly as before.
4. The order is the safety: no code is made and no SMS is sent unless both checks really ran and said yes.
5. Run `bash run.sh` and the pause command once more: `code: 503` in about 0.2 seconds, and the outbox count stays 0.

Why 503 and not 429? 429 says "**you** sent too many". 503 says "**we** cannot do this right now", which is the truth,
and partners' clients treat it as a temporary server problem, with Retry-After saying when to try again.

Press **Check**. It pauses Redis, asks for a code, and counts the messages after Redis wakes up.
:::

:::step{type=history title="Release It!, and circuit breakers in software"}
In 2007 Michael Nygard, a software architect, published **Release It!**, a book of patterns from production failures he
had seen. One became famous: the **circuit breaker** for software. When calls to a dependency (a database, another
service, Redis) keep failing or timing out, the breaker "trips": for a while, the program stops calling it at all and
goes straight to its fallback, instead of paying a timeout on every request. Every so often it lets one call through to
test whether the dependency has recovered.

Pinpoint's code pays 0.2 seconds on every request while Redis is down. With a circuit breaker it would pay that only
until the breaker trips, then nothing. Libraries for most languages implement it, and service meshes and API gateways
have it built in.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A payment API's rate limiter cannot reach Redis. Its endpoints: "check a balance" and "send money". Which should fail
open?
:::
- [x] Checking a balance; sending money should fail closed
- [ ] Both, to stay available
- [ ] Both should fail closed
:::explain
Ask what a mistake costs. A balance check let through without a limit for a minute costs some load. Money sent without
its fraud and abuse limits can cost real money that may never come back.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why set a timeout of 0.2 seconds rather than 5 seconds, when Redis usually answers in under a millisecond?
:::
- [ ] Redis refuses longer timeouts
- [x] While Redis is stuck, every request waits the whole timeout; 5 seconds would pile up requests and slow every partner
- [ ] Shorter timeouts make Redis faster
:::explain
The timeout is the price every request pays while the dependency is in trouble. It should be far above normal (so it
never fires by accident) and far below what users would notice.
:::
:::

:::step{type=deep-dive title="Go deeper: running a limiter in production"}
What real teams add around a limiter like Pinpoint's:

- **A local fallback.** Each server keeps chapter 4's in-memory token bucket as a second line: used only while Redis is
  away, with the limit divided by the number of servers. Not exact, but a flood is still stopped.
- **A circuit breaker** around Redis calls, so a long outage costs one timeout, not one per request.
- **Metrics and alerts.** Count allowed and refused requests per layer and per key, and how often the limiter fails
  open. "Fail open" that nobody notices is the same as having no limiter.
- **Replicas.** Redis can keep a copy on a second server and switch to it (Sentinel, or a managed Redis), so outages are
  shorter. Limits lose a few seconds of counts in a switch, which is acceptable; quotas used for billing are also
  written to a database (chapter 8).
- **Load tests in CI.** The k6 checks you ran in this course are the kind of test that catches the chapter 5 and
  chapter 6 bugs before production does.

You have now built, from a dict to a production design, the same kinds of limiter that Stripe, Cloudflare and GitHub
describe in their own engineering writing: fixed and sliding windows, token buckets in Redis with Lua, layers and
plans, quotas and headers, limits chosen for money, and a plan for when the limiter itself fails.
:::

:::step{type=recap}
You can now:

- test a stuck dependency with `CLIENT PAUSE`, and measure what it does to every request;
- set connection and read timeouts, and explain how to choose their size;
- choose fail open or fail closed per endpoint, from what a mistake costs, and build both;
- answer 503 with Retry-After when your own system cannot serve, and 429 when the client sent too much.

That is the whole course: one dict at the start, and at the end a shared, atomic, layered limiter with quotas,
headers, abuse limits and a failure plan, every part measured with real load.
:::
