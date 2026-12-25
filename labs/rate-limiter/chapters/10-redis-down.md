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
the "stuck Redis" case.

The next command does four things. It deletes the messages and the sign-in code counts from before, so that they do not disturb
the test. It pauses Redis for 3 seconds. It sends a lookup and a sign-in code request at the same moment (`&` runs the first
`curl` in the background, `wait` waits for it). And it counts the messages that were sent:

```bash run
redis-cli DEL sms:outbox $(redis-cli --scan --pattern "otp:*"); redis-cli CLIENT PAUSE 3000 ALL; curl -s -o /dev/null -w "lookup: %{http_code} in %{time_total}s\n" -H "X-API-Key: calm" http://lb:8080/pin/411001 & curl -s -o /dev/null -w "code:   %{http_code} in %{time_total}s\n" -H "Content-Type: application/json" -d '{"phone": "+919833333333"}' http://lb:8080/otp; wait; sleep 1; redis-cli LLEN sms:outbox
```

Captured with the starter:

```text
(integer) 1
OK
code:   200 in 3.040377s
lookup: 200 in 3.061705s
(integer) 1
```

The first line is the number of keys that were deleted; yours will differ. `OK` is the pause, and the last line is the number of
messages sent.

Both requests simply **waited**: 3 seconds, the whole pause, then carried on as if nothing had happened. That
sounds harmless. It is not:

- In those 3 seconds, every request to Pinpoint waits too. At 50 lookups a second, 150 requests pile up in the two
  servers, each holding memory and a connection. A pause of a minute would mean thousands.
- The partners' own code waits, and usually times out and **retries**, adding even more requests.
- The sign-in code was sent once Redis woke up. Here that was fine. But had Redis come back with its data lost, the
  limits would have started from zero, mid-attack.

And had the pause been longer, both would have gone on waiting. Lines 7 to 9 of `limiter.py`: the Redis client is created without a
word about how long it may wait, so it uses its own ideas about that.
:::

:::step{type=concept title="Timeouts: decide how long to wait"}
A **timeout** is a promise to yourself: "if no answer comes within this long, stop waiting and treat it as an error".
Every call over a network needs one, because the network can always be slower than you planned.

`redis-py`, the client library, has timeouts of its own: 5 seconds to open a connection, and 5 seconds for each answer. It also
does something helpful: when a call fails, it **tries the call again**, up to 10 more times, with a short pause before each new
try. For most programs that is a good idea, because a small hiccup repairs itself and nobody notices.

For a limiter that runs before every request, it is a disaster. Eleven tries of 5 seconds each: measured in this lab with a Redis
that stayed silent for a minute and a half, one call gave up after **58.7 seconds**.

So three settings together decide how long a call can take:

| Setting | What it limits | redis-py 8's own value | Pinpoint |
|---|---|---|---|
| `socket_connect_timeout` | the wait while a connection is opened | 5 s | 0.2 s |
| `socket_timeout` | the wait for each answer, once connected | 5 s | 0.2 s |
| `retry` | how often a failed call is tried again, and the pauses before that | 10 more times, pauses of up to 1 s | not again: one try |

Why 0.2 seconds? A healthy Redis answers Pinpoint's script in well under a millisecond (chapter 6 measured about 15 to 30
microseconds of Redis time per call). 0.2 seconds is hundreds of times longer than normal, so it hardly ever fires by
accident, and short enough that a partner barely notices when it does.

And why only one try? Because tries **multiply** the timeout. With both timeouts at 0.2 seconds and the third setting left alone, the
same silent Redis cost between 5.1 and 6.6 seconds a call, measured four times: eleven tries of 0.2 seconds, and growing pauses
between them. A timeout is only as short as the number of tries allows. (Older versions of redis-py did not try again by
themselves, so much advice on the web speaks of the two timeouts only.)

Here are all three settings on another client. This code is **only to read; it is not in your project**. A game shows its list of
high scores from Redis, and can wait a little longer:

```python
import redis.asyncio as redis
from redis.asyncio.retry import Retry
from redis.backoff import ConstantBackoff

board = redis.Redis(
    host="scores",
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
    retry=Retry(ConstantBackoff(0.1), 2),
)
```

`Retry` takes two things: the pauses, and how many **more** tries there may be after the first. `ConstantBackoff(0.1)` pauses a
tenth of a second each time. So this client makes at most 3 tries: 3 x 0.5 + 2 x 0.1 = 1.7 seconds. Measured with a paused Redis:

```text
TimeoutError: Timeout reading from redis:6379 after 1.70 s
```

`redis.backoff` has other kinds of pauses too. `NoBackoff()` is the one that does not pause at all.

Check yourself: what do 0.2 seconds, one more try and no pause cost at most? (2 x 0.2 = 0.4 seconds.)

With Pinpoint's three settings, a stuck Redis no longer makes requests wait. It makes them **fail**, after 0.2 seconds. This is a
lookup during a pause with the settings in place and nothing else changed, and the end of the app's log after it:

```text
Internal Server Error 500 in 0.203406s
```

```text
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

In code, the choice is a `try` with an `except` for Redis's errors. Here it is for the game's high scores, with the client `board` from
the last step. This code is again **only to read; it is not in your project**:

```python
try:
    best = await board.zrange("scores", 0, 9, desc=True)
except redis.RedisError as error:
    log.warning("no high scores: %s", error)
    best = []
```

As long as Redis answers, the `except` part never runs. `redis.RedisError` is the parent of all of redis-py's errors, timeouts
included, and `log.warning` writes a line to the app's log, with the error in the place of the `%s`. Run with a paused Redis, this code had an empty list after 1.71 seconds, and its log said:

```text
WARNING:game:no high scores: Timeout reading from redis:6379
```

The players miss a list for a while, and play on.
:::

:::step{type=predict title="Guess first"}
:::question
Pinpoint fails open for lookups. Redis is down for 10 minutes, and during that time a partner's bug floods 400 lookups
a second. What protects the database?
:::
- [x] Nothing in the limiter, during those 10 minutes
- [ ] The token buckets of each server
- [ ] The daily quota of that partner
:::explain
All of Pinpoint's limits live in Redis, so failing open means none of them runs. That is the trade-off you accepted.
The Go deeper step shows what real systems add for it: a small limit in each server's own memory, used while Redis is
away.
:::
:::

:::step{type=task task=fail_open title="Your turn: lookups survive"}
Make lookups keep working, quickly, while Redis is not answering. There are two places to work in: the Redis client in
`limiter.py` (the TODO on line 7), and `guard()` in `app.py` (the TODO on line 71).

When you are done, all of this is true:

- a call to a Redis that does not answer is given up after 0.2 seconds: 0.2 for opening a connection, 0.2 for an answer, and one
  try. The two imports that the third setting needs go to the top of `limiter.py`;
- when Redis cannot answer, `guard()` lets the lookup through, and writes a **warning** with the key and the error to the log;
- `guard()` catches `redis.RedisError` and nothing wider;
- while Redis answers, everything is as before. A partner over its limit still gets its 429.

`app.py` has two things ready for you: line 13 imports `redis`, for the name of the error, and line 21 makes `log`, a logger. For
example, `log.warning("no answer for %s: %s", key, error)` writes one line, with the two values in the places of the two `%s`.

The usual slip: catching every `Exception`. It looks safer, and it switches your limits off for good. The 429 that `guard()` raises
is an exception too: it would be caught, and the refused request would go through, also on days when Redis is healthy.

Save both files and restart both copies:

```bash run
cd /workspace/10-redis-down && bash run.sh
```

Then pause Redis again, with the same command as before:

```bash run
redis-cli DEL sms:outbox $(redis-cli --scan --pattern "otp:*"); redis-cli CLIENT PAUSE 3000 ALL; curl -s -o /dev/null -w "lookup: %{http_code} in %{time_total}s\n" -H "X-API-Key: calm" http://lb:8080/pin/411001 & curl -s -o /dev/null -w "code:   %{http_code} in %{time_total}s\n" -H "Content-Type: application/json" -d '{"phone": "+919833333333"}' http://lb:8080/otp; wait; sleep 1; redis-cli LLEN sms:outbox
```

Captured with this task done:

```text
(integer) 0
OK
code:   500 in 0.205013s
lookup: 200 in 0.238478s
(integer) 0
```

The lookup was served in about a quarter of a second while Redis was paused. The sign-in code still fails with a 500, now fast; that
is your next task. And the log says what happened, which matters: somebody must know that the limiter is off. Your line has the key in it, so
you can find it by that:

```bash run
grep -h "calm" /tmp/pinpoint-800*.log | tail -1
```

```text
limiter unavailable, letting calm through: Timeout reading from redis:6379
```

Press **Check**. It pauses Redis for 2.5 seconds, times a lookup, and looks for its key and the error in the app's log. Then, with Redis
healthy again, it makes sure that the limits still refuse. A pause cannot show every setting, so Check also reads the three in
`limiter.py`.
:::

:::step{type=task task=fail_closed title="Your turn: no codes without limits"}
Make `POST /otp` refuse, quickly and clearly, when its limits cannot be checked, and send nothing. The TODO is in `send_code`,
below its first line.

When you are done, all of this is true:

- when Redis cannot answer, the answer is **503 Service Unavailable**, with a detail that a person can read and a `Retry-After`
  header. 60 seconds is reasonable: trouble with Redis rarely clears in less;
- the log gets a line about it, this time as an **error**, because partners cannot sign in now;
- no code is made and no SMS is sent unless both checks really ran and both said yes;
- while Redis answers, everything is as before: a check that says no is still a 429, and the number is asked about only when the
  address was fine;
- again, only `redis.RedisError` counts as "Redis cannot answer".

Save the file and restart both copies:

```bash run
cd /workspace/10-redis-down && bash run.sh
```

Then pause Redis once more:

```bash run
redis-cli DEL sms:outbox $(redis-cli --scan --pattern "otp:*"); redis-cli CLIENT PAUSE 3000 ALL; curl -s -o /dev/null -w "lookup: %{http_code} in %{time_total}s\n" -H "X-API-Key: calm" http://lb:8080/pin/411001 & curl -s -o /dev/null -w "code:   %{http_code} in %{time_total}s\n" -H "Content-Type: application/json" -d '{"phone": "+919833333333"}' http://lb:8080/otp; wait; sleep 1; redis-cli LLEN sms:outbox
```

Captured with the finished code:

```text
(integer) 0
OK
code:   503 in 0.203767s
lookup: 200 in 0.223947s
(integer) 0
```

A clear answer in a fifth of a second, and 0 messages. Both decisions are in the logs now:

```bash run
grep -ih "timeout" /tmp/pinpoint-800*.log | tail -2
```

```text
limiter unavailable, no sign-in codes sent: Timeout reading from redis:6379
limiter unavailable, letting calm through: Timeout reading from redis:6379
```

Why 503 and not 429? 429 says "**you** sent too many". 503 says "**we** cannot do this right now", which is the truth,
and partners' clients treat it as a temporary server problem, with Retry-After saying when to try again.

Press **Check**. It pauses Redis, asks for a code, counts the messages after Redis wakes up, and looks for your line in the log. Then it
asks for 4 codes for one number with Redis healthy: three are sent, the fourth gets a 429. Last, an address that has used up its ten asks
for a new number, and that number must stay untouched.
:::

:::step{type=history title="Release It!, and circuit breakers in software"}
In 2007 Michael Nygard, a software architect, published **Release It!**, a book of patterns from production failures he
had seen. One became famous: the **circuit breaker** for software. When calls to a dependency (a database, another
service, Redis) keep failing or timing out, the breaker "trips": for a while, the program stops calling it at all and
goes straight to its fallback, instead of paying a timeout on every request. Every so often it lets one call through to
test whether the dependency has recovered.

Pinpoint's code pays 0.2 seconds on every request while Redis is down. With a circuit breaker it would pay that only
until the breaker trips, then nothing. Libraries for most languages implement it. API gateways have it built in, and so do service
meshes, which put a sidecar (chapter 5) next to every service.
:::

:::step{type=try title="The other failure: a limit that is too low" file="10-redis-down/watch_only.py" line="8-10"}
A limiter can fail in a second way, with a healthy Redis and correct code: its number is wrong, and it refuses partners who did nothing
bad. How do you find a good number? Not by guessing one and waiting for angry calls.

Stripe's post from 2017 has this advice: "Dark launch each rate limiter to watch the traffic they would block." In a **dark launch**,
the new limit already runs and decides about every request, but nobody obeys it yet. You count what it would have refused. Other names
for it are watch-only, dry run and shadow mode.

Say Pinpoint wants a stricter limit for new partners: 4 lookups at once, and 4 a second. `watch_only.py` tries it on ten seconds of
traffic from three partners:

- `bank` sends 3 lookups in every second;
- `shop` sends 8 at once, whenever a customer opens a page with 8 saved addresses;
- `script` sends 40 a second, from a loop that somebody forgot to stop.

For every lookup it asks the same bucket script as Pinpoint. It counts the decisions in Redis with `HINCRBY`, in one hash for each
partner, so that the numbers of all servers would add up in one place. Run it; it takes ten seconds:

```bash run
cd /workspace/10-redis-down && python3 watch_only.py
```

```text
partner   sent   got through   the limit says no
bank        30            30             0 (0%)
shop        23            23            11 (48%)  ALERT: more than 5%
script     400           400           360 (90%)  ALERT: more than 5%
```

Nobody was refused: every lookup got through. The last column says what the limit would have done. An **alert** is a rule that calls a
person, here when the limit says no to more than 5 percent of one partner's lookups. There are two, and they mean different things:

- `script` is what the limit is for. It should be refused.
- `shop` pays for its lookups and behaves well. With this limit, almost half of them would fail while its customers wait for the page.

So the number is wrong, and you know it before a single customer has noticed. Set `CAPACITY` on line 8 to 8, save the file, and run it
again:

```text
partner   sent   got through   the limit says no
bank        30            30             0 (0%)
shop        23            23             0 (0%)
script     400           400           356 (89%)  ALERT: more than 5%
```

The shop is fine now, and the script still gets its no. This limit can be switched on. Set `MODE` on line 9 to `"on"` and run it a
third time: only 44 of the script's 400 lookups get through, and the other two partners notice nothing.

`MODE` can also be `"off"`, and that is just as important. Stripe's post asks for "kill switches to disable the rate limiters should
they kick in erroneously". A **kill switch** turns a limit off at once, without a new version of the code. A good place for it is the
file with the rules from chapter 7: one more field in each rule, and every server knows it within a second.

After the launch the counting goes on, because partners change. For Pinpoint, these counts are worth an alert:

| What is counted | What it means |
|---|---|
| one partner is refused more than 5 percent of the time | a mistake in its code, or a limit that it has outgrown: call the partner |
| everyone's bucket says no | the database is at its limit: somebody has to look now |
| lookups that were let through because Redis was silent | in these minutes there was no limit at all |

The limiters that you met on the way have this mode too: `limit_req_dry_run on` in nginx, and `shadow_mode` in Envoy's `ratelimit`.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A payment API's rate limiter cannot reach Redis. Its endpoints: "check a balance" and "send money". Which should fail
open?
:::
- [ ] Both, to stay available
- [x] Checking a balance, but not sending money
- [ ] Neither of the two
:::explain
Ask what a mistake costs. A balance check let through without a limit for a minute costs some load. Money sent without
its fraud and abuse limits can cost real money that may never come back.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Redis usually answers in under a millisecond. Why does Pinpoint give up after 0.2 seconds, and not after 5?
:::
- [x] A stuck Redis costs every request the whole timeout
- [ ] Redis itself closes a connection that waits longer than that
- [ ] After 5 seconds the bucket is full again, so its answer is worth nothing
:::explain
The timeout is the price every request pays while the dependency is in trouble. With 5 seconds, requests would pile up and every
partner would wait. It should be far above normal, so that it hardly ever fires by accident, and far below what users would notice.
:::
:::

:::step{type=deep-dive title="Go deeper: running a limiter in production"}
What real teams add around a limiter like Pinpoint's:

- **A local fallback.** Each server keeps chapter 4's in-memory token bucket as a second line: used only while Redis is
  away, with the limit divided by the number of servers. Not exact, but a flood is still stopped.
- **A circuit breaker** around Redis calls, so a long outage costs one timeout, not one per request.
- **One more try, sometimes.** With a single try, one lost packet is enough for a warning in the log. Some teams allow a second try
  at once, and accept that a stuck Redis then costs 0.4 seconds a call instead of 0.2.
- **A place for all the counts.** A monitoring system such as Prometheus collects the counters of every server, draws them as graphs
  and sends the alerts. "Fail open" that nobody notices is the same as having no limiter.
- **Replicas.** A second Redis server, a **replica**, keeps a copy of everything. When the first one dies, Sentinel (a watcher that comes
  with Redis) or the company that runs your Redis makes the copy the new main server, so outages are shorter. The copy is always a
  moment behind, so limits lose their last counts in a switch, which is acceptable; quotas used for billing are also written to a
  database (chapter 8).
- **Load tests for every change.** The k6 checks you ran in this course are the kind of test that a company runs automatically whenever
  somebody changes the code (CI, continuous integration). It catches the bugs of chapters 5 and 6 before production does.

You have now built, from a dict to a production design, the same kinds of limiter that Stripe, Cloudflare and GitHub
describe in their own engineering writing: fixed and sliding windows, token buckets in Redis with Lua, layers and
plans, quotas and headers, limits chosen for money, and a plan for when the limiter itself fails.
:::

:::step{type=recap}
You can now:

- test a stuck dependency with `CLIENT PAUSE`, and measure what it does to every request;
- set connection and read timeouts, explain how to choose their size, and why tries multiply them;
- choose fail open or fail closed per endpoint, from what a mistake costs, and build both;
- answer 503 with Retry-After when your own system cannot serve, and 429 when the client sent too much;
- try a new limit without refusing anybody, count what it would do, and switch it off at once when its number is wrong.

That is the whole course: one dict at the start, and at the end a shared, atomic, layered limiter with quotas,
headers, abuse limits and a failure plan, every part measured with real load.
:::
