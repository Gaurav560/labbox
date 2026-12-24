:::step{type=story title="How many do I have left?"}
Pinpoint's limiter is now correct, shared and atomic. Partners still complain, but about something new: they cannot
see it. A shop's developer asks, "How close am I to the limit right now?" Another partner's code discovers the limit
only by being refused, then retries at once, is refused again, and fills its own logs with errors.

And sales has a new product: a free **trial**, 20 lookups a day, so developers can try Pinpoint before paying.
Per-second buckets cannot express "a day". Pinpoint needs a **quota**: a budget for a long period, counted and reset
on the calendar.

Good limits are not only enforced. They are **visible**: every answer tells the partner where it stands, and a refusal
says exactly when to come back. Well-behaved partners then pace themselves, and the limit rarely has to say no.

:::mission
Add a daily quota that renews at midnight in India, and put the quota on every answer with `X-RateLimit` headers, so
partners never have to guess.
:::
:::

:::step{type=concept title="Rates and quotas" file="08-quotas-and-headers/limiter.py" line="9-16"}
Two kinds of limit answer two different questions:

| | Rate limit | Quota |
|---|---|---|
| Question | how fast? | how much, in total? |
| Period | seconds or minutes | a day, a month |
| Protects | the system, right now | the business: plans, costs, fairness over time |
| Pinpoint | token buckets (chapters 4 to 7) | 1,000 lookups a day for free keys |

Lines 9 to 16 of `limiter.py` give each plan a third number, `daily`: free 1,000, pro 50,000, trial 20.

A request now passes two limits, and chapter 7's rule still holds: **a refused request takes nothing**. That decides the order.
`guard()` in `app.py`, lines 55 to 69, works in three steps:

1. It **looks** at today's quota, without using any of it. A request that does not fit into the rest of the day is refused here.
2. It takes tokens from the two buckets. A request that comes too fast is refused here, and has used nothing of its day.
3. Only then does it count the request in today's quota.

The look seems to be one question too many, because the third step would notice a used-up day as well. But by then the request has already
paid a token from everyone's bucket, for a lookup that never happens. Measured in this lab without the look: six trial keys whose day
was used up went on asking, 15 times a second each. They got no answer at all, and still a polite free partner with 2 lookups a second
got only 12 to 17 of its 21 through, in eight tries. With the look it got all 21.

A day has to start somewhere. Pinpoint's customers are in India, so its days start at **midnight in India**, which is
`UTC+05:30`: 18:30 UTC of the day before. Line 16, `INDIA = timezone(timedelta(hours=5, minutes=30))`, says so.
:::

:::step{type=concept title="Counting a day in Redis" file="08-quotas-and-headers/limiter.py" line="66-74"}
Two helpers on lines 66 to 74 are ready for you.

`quota_key()` names the day's counter after the key and the date **in India**: `quota:trial12771:2026-12-03`. When the
date changes at midnight in India, the name changes, so the new day starts at 0 by itself: the same idea as chapter
2's window numbers, with the date as the window.

`next_midnight()` works out when today ends in India, as a **Unix time** (seconds since 1970, the same number
everywhere on Earth). On 3 December 2026 its answer was `1796322600`. `date` turns such a number back into a date, here first
for UTC and then for India:

```bash run
date -u -d @1796322600; TZ=Asia/Kolkata date -d @1796322600
```

```text
Thu Dec  3 18:30:00 UTC 2026
Fri Dec  4 00:00:00 IST 2026
```

One moment, two clocks: 18:30 in UTC is midnight in India.

Counting is chapter 5 again, with three differences:

- **By `n` instead of 1.** A bulk lookup of 8 uses 8 of the day's lookups. `INCRBY key n` adds `n`; in Python it is `incrby(name, n)`.
- **Until a moment, not for some seconds.** `EXPIREAT key unix-time` takes the moment when the key disappears, which is what
  `next_midnight()` returns; in Python, `expireat(name, unix_time)`. Pinpoint keeps the counter one minute longer than the day, so
  that a request in the last second never finds it gone. Chapter 5's trap is here too: the count and its end belong in one transaction.
- **Only up to a bound.** Two bulk lookups can look at the quota at the same moment, see the same rest, and both go on. That is chapter
  6's race, so the count has the last word. But `INCRBY` adds first and answers afterwards. When its answer is over the limit, the
  refused request has already been counted, and what was left of the day is lost.

Chapter 5's `INCREX` can do all three in one command. Here it counts something else: the bytes that carol downloads in a day, at most
1,000 of them. She asks for 400, then for 700, then for 300:

```bash run
redis-cli DEL bytes:carol:2026-12-24; for n in 400 700 300; do redis-cli INCREX bytes:carol:2026-12-24 BYINT $n UBOUND 1000 EX 172800; done
```

```text
(integer) 0
1) (integer) 400
2) (integer) 400
1) (integer) 400
2) (integer) 0
1) (integer) 700
2) (integer) 300
```

(The first line is the answer to `DEL`.) Every other answer has two numbers: the total, and how much was added. `UBOUND` is the upper
bound. With 700 more, the total would be 1,100, so Redis added nothing, and the 300 after it still fitted. In Python, and with an end at
a Unix time (here 27 December, midnight UTC) instead of a number of seconds:

```python
total, added = await r.increx("bytes:carol:2026-12-24", byint=300, ubound=1000, exat=1798329600)
```

Check yourself: a trial key has used 18 of its 20 lookups and sends a bulk of 3. What does `INCREX` answer with an upper bound of 20,
and what can the key still do today? (18 and 0: nothing was added, so the bulk is refused. Two single lookups still fit.)

One more pair of words, because sales will ask for the second kind. A limit that refuses, like carol's, is a **hard limit**. A **soft
limit** lets everything through and only reacts: it sends an email at 80 percent, or puts the rest on the bill. The counter is the same,
only without the upper bound. Here is carol's day once more, with a soft limit:

```bash run
redis-cli DEL bytes:carol:2026-12-24; for n in 400 700 300; do redis-cli INCREX bytes:carol:2026-12-24 BYINT $n EX 172800; done
```

```text
(integer) 1
1) (integer) 400
2) (integer) 400
1) (integer) 1100
2) (integer) 700
1) (integer) 1400
2) (integer) 300
```

All three downloads went through. From the total of 1,100 on, the app knows that she is over her 1,000, and puts the rest on her bill:
100 bytes now, and 300 more with the next download. Trial and free keys get a hard limit. A partner who pays by the lookup would rather
get a bill than a 429.
:::

:::step{type=predict title="Guess first"}
:::question
By mistake, a developer in Pune lets the day's counter end at midnight **UTC**. When does the counter disappear, by the clock in
Pune?
:::
- [ ] At midnight
- [x] At 05:30 in the morning
- [ ] At 18:30 in the evening
:::explain
Midnight UTC is 05:30 in India (UTC+05:30). The counter's name still changes at midnight in India, so the new day starts at 0 as it
should. But a counter that was made after midnight disappears at 05:30 the same morning, and the partner gets a second quota for
one day.
:::
:::

:::step{type=try title="A trial key, before" file="08-quotas-and-headers/limiter.py" line="83-89"}
Start this chapter's copies:

```bash run
cd /workspace/08-quotas-and-headers && bash run.sh
```

Then make a trial key in Redis and send 24 lookups with it, 0.13 seconds apart. That is under 10 a second, so only the quota
could refuse them:

```bash run
K=trial$RANDOM; redis-cli SET plan:$K trial EX 600; for i in $(seq 24); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: $K" http://lb:8080/pin/411001; sleep 0.13; done; echo
```

Captured with the starter (`OK` is Redis's answer to `SET`):

```text
OK
200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200
```

A trial of 20 a day, and all 24 went through. Lines 83 to 89: `use_quota()` returns the full daily number every time
and counts nothing.
:::

:::step{type=task task=daily_quota title="Your turn: a daily quota"}
Make `use_quota()` count today's lookups, and refuse once the plan's daily number is used up. The TODO is on line 86 of
`limiter.py`.

When you are done, all of this is true:

- every request that passed the buckets is added to today's counter, the one that `quota_key(key)` names, with its `cost`: a
  bulk lookup of 8 counts as 8;
- the counter disappears by itself 60 seconds after today has ended in India, and it gets that lifetime in the same step as the
  count: one command, or one transaction;
- `use_quota()` returns how many lookups are left today. A trial key that has used 5 of its 20 has 15 left; after the twentieth it
  has 0 left, and that twentieth lookup is still answered;
- it returns `-1` for a request that does not fit into the day any more. `guard()` in `app.py` refuses then, with a Retry-After until
  midnight. The best answer also leaves the counter as it was.

Save the file and restart both copies:

```bash run
cd /workspace/08-quotas-and-headers && bash run.sh
```

This command sends the 24 lookups again with a new trial key. Then it shows one more refusal, the counter's name, its value, and the
seconds it has left to live:

```bash run
K=trial$RANDOM; redis-cli SET plan:$K trial EX 600; for i in $(seq 24); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: $K" http://lb:8080/pin/411001; sleep 0.13; done; echo; curl -si -H "X-API-Key: $K" http://lb:8080/pin/411001 | grep -iE "^HTTP|retry-after|detail"; for q in $(redis-cli --scan --pattern "quota:$K:*"); do echo $q; redis-cli GET $q; redis-cli TTL $q; done
```

Captured with the finished code, at 07:10 in the morning in India:

```text
OK
200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 429 429 429 429
HTTP/1.1 429 Too Many Requests
retry-after: 60596
{"detail":"Daily quota: 0 of 20 lookups left on the trial plan, and this request needs 1."}
quota:trial24251:2026-12-24
"20"
(integer) 60655
```

Twenty, then refusals. Retry-After says 60,596 seconds: 16 hours and 50 minutes, until midnight in India. The counter says 20, because
the look in `guard()` stopped the others before they were counted. It has 60,655 seconds left to live, a minute more than the day.

Now the bulk of 3 with 2 lookups left. This command gives a new trial key 18 used lookups by hand. Then it sends the bulk, and after it
three single lookups:

```bash run
K=trial$RANDOM; redis-cli SET plan:$K trial EX 600; redis-cli SET quota:$K:$(TZ=Asia/Kolkata date +%F) 18 EX 600; curl -s -H "X-API-Key: $K" -H "Content-Type: application/json" -d '{"pins": ["411001","560001","110001"]}' http://lb:8080/pin/bulk; echo; for i in 1 2 3; do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: $K" http://lb:8080/pin/411001; done; echo
```

```text
OK
OK
{"detail":"Daily quota: 2 of 20 lookups left on the trial plan, and this request needs 3."}
200 200 429
```

The bulk was refused and took nothing, so the two lookups were still there.

The usual slip: working out the end of the day from `time.time()` or `datetime.now()`, which gives midnight in UTC on this
machine. `next_midnight()` works in India's time.

Press **Check**. It makes a trial key, sends 24 lookups under the per-second limit, and reads the refusal and the counter: it must end a
minute after midnight in India. Then it sends one bulk lookup of 10, which must count as 10, and 10 single lookups at the same moment,
which must count as 10 too. For another key with 5 lookups left it sends 10 at the same moment: exactly 5 may go through. It also
watches Redis: the count and its lifetime must arrive in one step.
:::

:::step{type=history title="Telling clients the limit"}
For years every API told clients about its limits in its own way. Many settled on headers starting with
`X-RateLimit-`. GitHub's REST API, as its documentation describes today, sends these on every answer:

| Header | Meaning, from GitHub's documentation |
|---|---|
| `x-ratelimit-limit` | the maximum number of requests you can make per hour |
| `x-ratelimit-remaining` | the requests remaining in the current window |
| `x-ratelimit-used` | the requests you have made in the current window |
| `x-ratelimit-reset` | when the current window resets, in UTC epoch seconds (a Unix time) |
| `x-ratelimit-resource` | which limit the request counted against |

The `X-` at the start once marked a header as unofficial. The IETF, which writes the internet's standards, has been working on
official ones for several years, `RateLimit` and `RateLimit-Policy`. They are still a draft, so many APIs keep to the `X-RateLimit-`
headers, and Pinpoint follows GitHub's three main ones.
:::

:::step{type=concept title="Headers on every answer, 200 and 429" file="08-quotas-and-headers/app.py" line="38-69"}
Read `guard()` again, lines 55 to 69. It knows everything a partner wants to know: the plan's `daily` number, what is left
today (`left`), and when it renews (`next_midnight()`). It just does not say it.

Three headers carry it:

| Header | Pinpoint's value |
|---|---|
| `X-RateLimit-Limit` | the plan's daily number, like `1000` |
| `X-RateLimit-Remaining` | lookups left today, like `997` |
| `X-RateLimit-Reset` | the next midnight in India, as a Unix time, like `1796322600` |

Two ways to add headers in FastAPI:

- On a **successful** answer, through the `Response` parameter. `guard()` already receives it as `response`, and
  `response.headers.update({...})` adds to the headers of whatever the endpoint returns.
- On a **refusal**, the `HTTPException` is a different answer, so the headers go into it. `too_many()` (lines 38 to
  41) takes an optional `headers` dict and adds Retry-After to it. `over_quota()` (lines 44 to 48) makes the refusal for a used-up day
  with it.

A header's value is always text. A number has to be turned into text first, with `str(...)`.

A refusal **per second** has not touched the quota. What it has to say is the number that `guard()` saw when it looked, on line 61:
`quota_left()` in `limiter.py` (lines 77 to 80) does a plain `GET` and uses nothing up.

Why put headers on refusals too? That is the moment a partner's code most needs them: "refused, 0 left today, back at
midnight" is a very different situation from "refused, 997 left today, back in 0.3 seconds".

(One answer still goes out without them: the 404 for a PIN code that Pinpoint does not know. It is an `HTTPException` too, raised
after `guard()`. A stricter API would add the headers in one place for every answer, in a middleware, the function from chapter 5 that
every request passes through.)
:::

:::step{type=task task=ratelimit_headers title="Your turn: X-RateLimit headers on every answer"}
Make every 200 and every 429 carry the three headers. The TODO is in `guard()`, on line 58 of `app.py`; the refusals for a used-up day
are made in `over_quota()`, just above it.

When you are done, all of this is true:

- an answered lookup says the plan's daily number, what is left **after** it, and when the quota renews;
- a request that the per-second limit refuses says what is really left today, and uses none of it;
- a request that the quota refuses says what is really left too: 0, or less than it needs;
- the three names are the ones in the table above, and all three values are text;
- the moment in `X-RateLimit-Reset` is the next midnight in India, as a Unix time, on all three kinds of answer.

The same three headers are needed in three places, so a small helper function that builds them saves you from writing them three
times. Save the file and restart both copies:

```bash run
cd /workspace/08-quotas-and-headers && bash run.sh
```

Then watch them count down:

```bash run
K=shop$RANDOM; for i in 1 2 3; do curl -si -H "X-API-Key: $K" http://lb:8080/pin/560001 | grep -i "x-ratelimit"; echo; done
```

Captured with the finished code:

```text
x-ratelimit-limit: 1000
x-ratelimit-remaining: 999
x-ratelimit-reset: 1798137000

x-ratelimit-limit: 1000
x-ratelimit-remaining: 998
x-ratelimit-reset: 1798137000

x-ratelimit-limit: 1000
x-ratelimit-remaining: 997
x-ratelimit-reset: 1798137000
```

Then a refusal by the per-second limit, two bulk lookups of 10 right after each other. The second is refused, and it says that 990 are
left, not 980:

```bash run
K=shop$RANDOM; for i in 1 2; do curl -si -H "X-API-Key: $K" -H "Content-Type: application/json" -d '{"pins": ["411001","560001","110001","600001","700001","400001","500001","302001","380001","226001"]}' http://lb:8080/pin/bulk | grep -iE "^HTTP|x-ratelimit-remaining|retry-after"; echo; done
```

```text
HTTP/1.1 200 OK
x-ratelimit-remaining: 990

HTTP/1.1 429 Too Many Requests
x-ratelimit-remaining: 990
retry-after: 1
```

The usual slips: putting seconds-until-midnight in `X-RateLimit-Reset` (that is Retry-After's job; Reset is a moment,
not a duration), and headers on 200s only.

Press **Check**. It reads the headers of three lookups, then of a refusal by the per-second limit, and then of two refusals by the
quota: a bulk of 3 when 2 are left, and a single lookup when nothing is left.
:::

:::step{type=concept title="The other side: clients that wait well" file="08-quotas-and-headers/client.py" line="25-36"}
A limit works best when clients cooperate. `client.py` is a partner's well-behaved client: it looks up 30 PIN codes as
fast as it can, and on a 429 (lines 31 to 33) it waits **as long as Retry-After says, plus a little random time**. After 5
refused tries for the same PIN code it gives up. Run it:

```bash run
python3 /workspace/08-quotas-and-headers/client.py
```

Captured in this lab, with a free key (bursts of 10, then 10 a second):

```text
 0.44 s  lookup 14: 429, waiting 1.21 s (try 1)
 1.99 s  lookup 27: 429, waiting 1.16 s (try 1)
 3.24 s  done: 30 lookups
```

The first thirteen lookups went through: the full bucket of ten, and three whole tokens that arrived meanwhile. The fourteenth was
refused, so the client waited, and then thirteen more went through. One more refusal, one more wait, done. That is two refusals for
30 lookups, and the client never came back too early. (In your run another one may be refused first, the thirteenth or the fifteenth.
The longer each lookup takes, the more tokens arrive meanwhile.)

The random extra time is called **jitter**. In 2015 Marc Brooker, an engineer at Amazon Web Services, published
"Exponential Backoff And Jitter" on the AWS Architecture Blog. **Exponential backoff** means waiting longer after each
failure (1 second, then 2, then 4), so a struggling server gets more room. His simulations showed that backoff alone
is not enough: if many clients are refused at the same moment and all wait exactly the same time, they all come back
at the same moment and are refused together again. Adding a random part to each wait spreads them out, and in his
experiment it cut the number of calls by more than half. Most AWS SDKs now offer retries with backoff and jitter built in.

:::diagram{name="rl-backoff"}
Press Play: three clients refused together, retrying without jitter and then with it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A partner is refused by the per-second limit. Its answer says `X-RateLimit-Remaining: 640` and `Retry-After: 1`. What
should its code do?
:::
- [x] Wait one second, then go on
- [ ] Stop until midnight, when the quota renews
- [ ] Try again at once, because 640 are left
:::explain
Remaining is the daily quota, still 640. The refusal came from the per-second bucket, and Retry-After says it will
have a token within a second.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is a request that the per-second limit refuses not counted against the day's quota?
:::
- [ ] The day's counter leaves out every answer that is a 429
- [ ] `use_quota()` counts it first, and takes it off again when it is refused
- [x] The quota is counted only after the buckets have said yes
:::explain
`guard()` only looks at the quota before it asks the buckets, and a look uses nothing up. A request that the buckets refuse is gone
before `use_quota()` runs, so a partner that bursts too fast loses nothing from its day.
:::
:::

:::step{type=deep-dive title="Go deeper: monthly quotas and billing"}
Quotas are where rate limiting meets the business. Things real APIs add:

- **Monthly quotas** for billing. The key name takes the month (`quota:alice:2026-12`), and the reset is the first of
  the next month in the customer's time zone, or in UTC for a global API. Many companies send an email at 80% and 100%.
- **Accuracy**. A quota counted in Redis can be lost if Redis restarts without saving its data. For billing, the count
  is usually also written to a database from a log of requests, and Redis is only the fast gate.

Headers have a cost too: Pinpoint's three add about 85 bytes to every answer. At Pinpoint's scale that is nothing. For an API
with billions of answers a day, the draft standard suggests sending them only when a quota is nearly used up.
:::

:::step{type=recap}
You can now:

- tell rates from quotas, and hard limits from soft ones;
- count a daily quota in Redis that ends at a given moment and never goes over its bound;
- put several limits in an order in which a refused request takes nothing;
- reset a day at midnight in a chosen time zone, and convert between Unix time, UTC and India's time;
- put `X-RateLimit-Limit`, `-Remaining` and `-Reset` on every answer, refusals included;
- explain how clients should wait: Retry-After, exponential backoff, and jitter.

Next, chapter 9: limits that save real money, on an endpoint where every request costs Pinpoint an SMS.
:::
