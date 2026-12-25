:::step{type=story title="The limiter is down. Is Pinpoint?"}
Every limit you built lives in Redis now: buckets, quotas, the sign-in code logs. So Redis is a part of every single request, and
here is the question every system design review eventually asks: **what happens when Redis stops answering?**

A Redis that crashes cleanly is the easy case: connections are refused at once, and errors come back fast. The hard case is a
Redis that is **slow** or **stuck**, busy with a long command, or behind a network that drops packets. Requests are sent, and no
answer comes. A program that waits politely for that answer waits for as long as the trouble lasts.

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

The next command clears the messages and the sign-in code counts from before, so that they do not disturb the test. Then it pauses Redis
for 3 seconds, and sends a lookup and a sign-in code request at the same moment (`&` runs the first `curl` in the background, `wait`
waits for it). At the end it counts the messages that were sent:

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

Both requests simply **waited**: 3 seconds, the whole pause, then carried on as if nothing had happened. That sounds harmless. It is not.
Every other request to Pinpoint waits too: at 50 lookups a second, 150 of them pile up in these 3 seconds, each holding memory and a
connection. And the partners' own programs give up, **try again**, and add even more.

With a longer pause, both would have gone on waiting. Lines 7 to 9 of `limiter.py` create the Redis client without a word about how
long it may wait, so it uses its own ideas about that.
:::

:::step{type=concept title="Timeouts: decide how long to wait"}
A **timeout** is a promise to yourself: "if no answer comes within this long, stop waiting and treat it as an error".
Every call over a network needs one, because the network can always be slower than you planned.

`redis-py`, the client library, has timeouts of its own: 5 seconds to open a connection, and 5 seconds for each answer. It also
does something helpful: when a call fails, it **tries the call again**, up to 10 more times, with a short pause before each new
try. For most programs that is a good idea, because a small hiccup repairs itself and nobody notices.

For a limiter that runs before every request, it is a disaster: eleven tries of 5 seconds each. Measured in this lab with a Redis
that stayed silent for a minute and a half, one call gave up after **58.7 seconds**.

So three settings together decide how long a call can take:

| Setting | What it limits | redis-py 8's own value | Pinpoint |
|---|---|---|---|
| `socket_connect_timeout` | the wait while a connection is opened | 5 s | 0.2 s |
| `socket_timeout` | the wait for each answer, once connected | 5 s | 0.2 s |
| `retry` | how often a failed call is tried again, and the pauses before that | 10 more times, pauses of up to 1 s | not again: one try |

**Why 0.2 seconds?** A healthy Redis answers Pinpoint's script in well under a millisecond. 0.2 seconds is hundreds of times longer, so
it hardly ever fires by accident, and short enough that a partner barely notices when it does.

**Why only one try?** Because tries **multiply** the timeout. With both timeouts at 0.2 seconds and the third setting left alone, the
same silent Redis still cost 5.1 to 6.6 seconds a call: eleven tries of 0.2 seconds, and growing pauses between them.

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

With Pinpoint's three settings, a stuck Redis no longer makes requests wait. It makes them **fail**. A lookup during a pause then ends
after 0.2 seconds, with a `500 Internal Server Error`: still down, just quicker. The timeout turns "waiting" into "an error you can
handle". The next step is deciding **what to do** with that error.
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
prevent. For sign-in codes, the limiter exists to protect money, and an unlimited minute can cost real money. (Stripe's example code
from 2017 fails open: for its API, staying available was the right default.)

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
Make lookups keep working, quickly, while Redis is not answering. There are two places to work in:

1. **The Redis client** in `limiter.py` (the TODO on line 7) gets the three settings: 0.2 seconds for opening a connection, 0.2 for an
   answer, and one try. The two imports that the third one needs go to the top of the file.
2. **`guard()`** in `app.py` (the TODO on line 71) catches `redis.RedisError`. Then it writes a **warning** with the key and the error to
   the log, and lets the lookup through.

`app.py` has two things ready for you: line 13 imports `redis`, for the name of the error, and line 21 makes `log`, a logger. For
example, `log.warning("no answer for %s: %s", key, error)` writes one line, with the two values in the places of the two `%s`.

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

The usual slip: catching every `Exception`. It looks safer, and it switches your limits off for good. The 429 that `guard()` raises
is an exception too: it would be caught, and the refused request would go through, also on days when Redis is healthy.

Press **Check**. It pauses Redis for 2.5 seconds, times a lookup, and looks for its key and the error in the app's log. Then, with Redis
healthy again, it makes sure that a partner over its limit still gets its 429. A pause cannot show every setting, so Check also reads the
three in `limiter.py`.
:::

:::step{type=task task=fail_closed title="Your turn: no codes without limits"}
Make `POST /otp` refuse, quickly and clearly, when its limits cannot be checked. The TODO is in `send_code`, below its first line. What
happens depends on the two checks:

| The two checks | What `send_code` does |
|---|---|
| both ran, and both said yes | it makes the code and sends it, as before |
| one said no | it answers 429, as before. After a no for the address it does not ask about the number |
| Redis cannot answer (`redis.RedisError`) | it answers **503 Service Unavailable**, and sends nothing |

The 503 has a detail that a person can read, and a `Retry-After` header: 60 seconds is reasonable, because trouble with Redis rarely
clears in less. And the log gets a line about it, this time as an **error**, because partners cannot sign in now.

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
An electrical **circuit breaker** cuts the power when a circuit draws too much current. It picks the safe state for when something goes
wrong, because a fire is worse than darkness. Engineers call such a design **fail-safe**.

:::photo{src="/lesson-images/rate-limiter/breaker.webp" alt="An open white electrical cabinet on a wall, showing a row of black and white circuit breakers with small switches" credit="Dmitry G" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AFuse_box_fixing_is_ready.JPG"}
Circuit breakers in a home's electrical cabinet. Each one picks a safe state when something goes wrong.
:::

Careful with the words: an electrical breaker that "opens" stops the current, while a limiter that "fails open" lets
requests through. The words are the same, the meanings opposite. Think about what each one lets **through**.

In 2007 Michael Nygard, a software architect, published **Release It!**, a book of patterns from production failures he
had seen. One became famous: the circuit breaker for software. When calls to a dependency (a database, another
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

:::step{type=try title="On your own: a flood in the silent minutes" file="10-redis-down/app.py" line="69-89"}
Last night, Redis was silent for ten minutes. No partner lost a lookup, because Pinpoint fails open. But in the same minutes, one
partner's script ran wild. Play it again, with three partners at once, for 5 seconds. (`one` sends the lookups of one partner, with
`one_key.js` from chapter 7. The bank is a pro partner, and it was here a moment before.)

```bash run
one() { k6 run --quiet -e KEY=$1 -e RATE=$2 /workspace/07-global-limit/one_key.js 2>&1 | grep -E "answered|http_req_d|ERRO" | sed "s/^ */$1  /"; }
redis-cli SET plan:bank pro EX 600
for i in $(seq 10); do curl -s -o /dev/null -H "X-API-Key: bank" http://lb:8080/pin/411001; done
redis-cli CLIENT PAUSE 9000 ALL
( one script 100 & one shop 2 & one bank 20 & wait ) | sort
```

This is Pinpoint today:

```text
OK
OK
bank  answered_200...................: 100    19.30516/s
bank  http_req_duration..............: med=226.18ms p(95)=312.62ms
script  answered_200...................: 500    95.094144/s
script  http_req_duration..............: med=226.32ms p(95)=306.72ms
shop  answered_200...................: 11     2.097449/s
shop  http_req_duration..............: med=225.8ms  p(95)=299.68ms
```

All 500 lookups of the script reached the database, at ten times the speed that its plan allows. And every single lookup waited 0.2 seconds
for a Redis that said nothing.

So the team wishes for a second line of defence. While Redis is silent, each copy of Pinpoint keeps the limits by itself, as well as it
can. This time there is no Check and no TODO. What a copy keeps in its memory, and when it counts alone, is your design.

| While Redis is silent | What must come out |
|---|---|
| `script`, a free key, sends 100 lookups a second | about 70 of its 500 get through. The others hear 429, with a `Retry-After` |
| `shop`, a free key, sends 2 a second | every one is answered |
| `bank`, a pro key, sends 20 a second | every one is answered: it pays for 30 |
| a free key asks for 10 PIN codes in one request (`/pin/bulk`) | 200, as on every other day |
| how long it takes | the median is back at about 20 ms |

When Redis answers again, everything is as before. Restart both copies, and run the block above once more. With our version:

```text
OK
OK
bank  answered_200...................: 101    20.073368/s
bank  http_req_duration..............: med=23.62ms p(95)=39.2ms
script  answered_200...................: 66     13.080658/s
script  answered_429...................: 435    86.213426/s
script  http_req_duration..............: med=3.12ms p(95)=29.93ms
shop  answered_200...................: 11     2.183401/s
shop  http_req_duration..............: med=24.55ms p(95)=120.44ms
```

And this is the list of 10. It should say `HTTP/1.1 200 OK`:

```bash
redis-cli CLIENT PAUSE 3000 ALL; curl -si -H "X-API-Key: list$RANDOM" -H "Content-Type: application/json" -d '{"pins": ["411001","560001","110001","600001","700001","400001","500001","302001","380001","226001"]}' http://lb:8080/pin/bulk | head -1
```

| You see | Look here |
|---|---|
| about 115 lookups of `script` get through | each of the two copies allows the whole limit (chapter 5) |
| `bank` has a line `answered_429` | its plan stands in Redis, too. Who has seen it last? |
| the list of 10 gets 429, however often you try | a bucket for 5 tokens never holds 10 (chapter 4) |
| the median stays above 200 ms | every lookup still asks the silent Redis first. The step about "Release It!" has an idea |

Chapters 4, 5 and 7 have the pieces. Take as long as you like, tomorrow too. One way to do it is further down, in "Go deeper: running a
limiter in production".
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
**One way to build the second line.** Look here after your own try. Yours may look different and be just as good. This goes to the end of
`limiter.py` (with `import time` at its top):

```python
# ---------- the second line: while Redis is silent, every copy counts alone ----------
COPIES = 2                                     # each copy sees about half of the lookups
silent_until = 0.0                             # 0.0: Redis answers. Otherwise: when to ask it again
_plans: dict[str, str] = {}                    # {key: its plan}, for keys that are not free
_buckets: dict[str, tuple[float, float]] = {}  # {name: (tokens, when they were counted)}


async def redis_is_silent() -> bool:
    """Every 2 seconds, one lookup asks a silent Redis again. The others do not wait for it."""
    global silent_until
    if silent_until and time.time() > silent_until:
        silent_until = time.time() + 2
        try:
            await r.ping()
            silent_until = 0.0
            _buckets.clear()
        except redis.RedisError:
            pass
    return silent_until > 0


def take_here(key: str, cost: int) -> float:
    """take(), in this copy's own memory: whole bursts, and this copy's share of the averages."""
    now, wait, tokens = time.time(), 0.0, {}
    for name, limit in ((f"bucket:{key}", PLANS[_plans.get(key, "free")]), ("bucket:all", EVERYONE)):
        rate = limit["rate"] / COPIES
        left, then = _buckets.get(name, (limit["capacity"], now))
        tokens[name] = min(limit["capacity"], left + (now - then) * rate)
        wait = max(wait, (cost - tokens[name]) / rate)
    for name, left in tokens.items():
        _buckets[name] = (left if wait else left - cost, now)  # both buckets pay, or none
    return wait
```

`plan_of()` remembers the plans, instead of its one line:

```python
    plan = await r.get(f"plan:{key}")
    if plan:
        _plans[key] = plan  # remembered, for the time when Redis is silent
    else:
        _plans.pop(key, None)
    return plan or "free"
```

And `guard()` in `app.py` decides who counts:

```python
async def guard(key: str, cost: int, response: Response) -> None:
    """The limits for one request. While Redis is silent, this copy counts alone."""
    if not await limiter.redis_is_silent():
        try:
            return await limits(key, cost, response)
        except redis.RedisError as e:
            if not limiter.silent_until:  # one line in the log for each silence
                log.warning("Redis is silent, this copy counts alone. First lookup: %s, %s", key, e)
            limiter.silent_until = time.time() + 2
    wait = limiter.take_here(key, cost)
    if wait:
        raise too_many("Too many requests a second.", wait)
```

- **The rate is divided, the bucket is not.** Each copy sees about half of the lookups, so it allows half of the average. But a list of 10
  goes to one copy, and has to fit into its bucket. The price is a burst of up to 20 in place of 10.
- **Everyone's bucket comes along** (chapter 7), because the second line is there for the database. Of the 401 lookups of `partners.js`, 347
  got through; with Redis it is 299. There is no `await` in `take_here()`, so no other lookup can come in between (chapter 6).
- **Only one lookup asks again.** This is the circuit breaker. In a version where every lookup asked, the median stayed at 208 ms, and the log
  got a line for each of them. Now it gets one for each silence.
- **Only the plans that are not free are remembered.** Otherwise, somebody who sends a new key with every lookup could fill the memory.
- **What it leaves alone.** In these minutes nothing counts against the daily quota, and sign-in codes still fail closed. A few free lookups
  cost little. A few thousand messages do not.

What else real teams add around a limiter like Pinpoint's:

- **One more try, sometimes.** With a single try, one lost packet is enough for a warning in the log. Some teams allow a second try
  at once, and accept that a stuck Redis then costs 0.4 seconds a call instead of 0.2. (Older versions of redis-py did not try again by
  themselves, so much advice on the web speaks of the two timeouts only.)
- **A place for all the counts.** A monitoring system such as Prometheus collects the counters of every server, draws them as graphs
  and sends the alerts. "Fail open" that nobody notices is the same as having no limiter.
- **Replicas.** A second Redis server, a **replica**, keeps a copy of everything. When the first one dies, Sentinel (a watcher that comes
  with Redis) or the company that runs your Redis makes the copy the new main server, so outages are shorter. (Without a copy, a
  Redis that comes back empty starts every limit from zero, perhaps in the middle of an attack.) The copy is always a
  moment behind, so limits lose their last counts in a switch, which is acceptable; quotas used for billing are also written to a
  database (chapter 8).
- **Load tests for every change.** The k6 checks you ran in this course are the kind of test that a company runs automatically whenever
  somebody changes the code (CI, continuous integration). It catches the bugs of chapters 5 and 6 before production does.
:::

:::step{type=recap}
You can now:

- test a stuck dependency with `CLIENT PAUSE`, and measure what it does to every request;
- set connection and read timeouts, explain how to choose their size, and why tries multiply them;
- choose fail open or fail closed per endpoint, from what a mistake costs, and build both;
- answer 503 with Retry-After when your own system cannot serve, and 429 when the client sent too much;
- try a new limit without refusing anybody, count what it would do, and switch it off at once when its number is wrong.

That is the whole course: one dict at the start, and at the end a shared, atomic, layered limiter with quotas,
headers, abuse limits and a failure plan, every part measured with real load. Stripe, Cloudflare and GitHub describe the same kinds of
limiter in their own engineering writing.
:::
