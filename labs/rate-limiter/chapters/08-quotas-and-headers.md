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

Lines 9 to 16 of `limiter.py` give each plan a third number, `daily`: free 1,000, pro 50,000, trial 20. A request now
passes the buckets first and then the quota. The order matters: a request refused by the per-second limit must not
use up any of the day's quota, so the quota is counted only after the buckets said yes.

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

Counting is chapter 5 again, with two differences. **`INCRBY key n`** adds `n` instead of 1, because a bulk lookup
of 8 uses 8 of the day's lookups. And **`EXPIREAT key unix-time`** sets the **moment** the key disappears, as a Unix time,
rather than the seconds from now: exactly what `next_midnight()` returns. In Python they are `incrby(name, n)` and
`expireat(name, unix_time)`. Pinpoint keeps the counter one minute longer than the day, so that a request in the last second
never finds it gone. The trap of chapter 5 is here too: the two belong in one transaction, a pipeline with
`transaction=True`.

Check yourself: a trial key has used 18 lookups today and sends a bulk of 3. What does `INCRBY` return, and is it
allowed? (21. Over 20, so it is refused; the counter keeps 21, which is harmless: it only needs to say "over".)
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
- the counter disappears by itself 60 seconds after today has ended in India, and it gets that lifetime in the same transaction
  as the count;
- `use_quota()` returns how many lookups are left today. A trial key that has used 5 of its 20 has 15 left; after the twentieth it
  has 0 left, and that twentieth lookup is still answered;
- it returns `-1` for a request that goes over the day's number. `guard()` in `app.py` refuses then, with a Retry-After until
  midnight (lines 58 to 61).

Save the file and restart both copies:

```bash run
cd /workspace/08-quotas-and-headers && bash run.sh
```

This command sends the 24 lookups again with a new trial key. Then it shows one more refusal, the counter's name, its value, and the
seconds it has left to live:

```bash run
K=trial$RANDOM; redis-cli SET plan:$K trial EX 600; for i in $(seq 24); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: $K" http://lb:8080/pin/411001; sleep 0.13; done; echo; curl -si -H "X-API-Key: $K" http://lb:8080/pin/411001 | grep -iE "^HTTP|retry-after|detail"; for q in $(redis-cli --scan --pattern "quota:$K:*"); do echo $q; redis-cli GET $q; redis-cli TTL $q; done
```

Captured with the finished code, at 03:41 at night in India:

```text
OK
200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 429 429 429 429
HTTP/1.1 429 Too Many Requests
retry-after: 73090
{"detail":"Daily quota used: 20 lookups a day on the trial plan."}
quota:trial18916:2026-12-24
"25"
(integer) 73150
```

Twenty, then refusals. Retry-After says 73,090 seconds: 20 hours and 18 minutes, until midnight in India. The counter says 25,
because `INCRBY` counts the refused ones too. It has 73,150 seconds left to live, a minute more than the day.

The usual slip: working out the end of the day from `time.time()` or `datetime.now()`, which gives midnight in UTC on this
machine. `next_midnight()` works in India's time.

Press **Check**. It makes a trial key, sends 24 lookups under the per-second limit, and reads the refusal and the counter. Then it
sends one bulk lookup of 10, which must count as 10, and 10 single lookups at the same moment, which must count as 10 too. It also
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

The `X-` at the start once marked a header as unofficial. For several years the IETF's HTTP API working group has
been writing a standard version, the "RateLimit header fields for HTTP" Internet-Draft. It has changed shape several
times. Early drafts had `RateLimit-Limit`, `RateLimit-Remaining` and `RateLimit-Reset`. The newest, draft 12 of November
2026, has two main fields: `RateLimit-Policy` for the limits, and `RateLimit` for what is left. (A third,
`RateLimit-Partition`, says by what a limit is counted, for example by user.) It is still a draft, not a standard, and many
APIs send `X-RateLimit-` headers. Pinpoint follows GitHub's three main ones.
:::

:::step{type=concept title="Headers on every answer, 200 and 429" file="08-quotas-and-headers/app.py" line="48-61"}
Read `guard()`, lines 48 to 61. It knows everything a partner wants to know: the plan's `daily` number, what is left
today (`use_quota()`'s answer), and when it renews (`next_midnight()`). It just does not say it.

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
  41) takes an optional `headers` dict and adds Retry-After to it.

A header's value is always text. A number has to be turned into text first, with `str(...)`.

A refusal **per second** has not touched the quota, so it reads what is left without using any: `quota_left()` in
`limiter.py` (lines 77 to 80) does a plain `GET`.

Why put headers on refusals too? That is the moment a partner's code most needs them: "refused, 0 left today, back at
midnight" is a very different situation from "refused, 997 left today, back in 0.3 seconds".

(One answer still goes out without them: the 404 for a PIN code that Pinpoint does not know. It is an `HTTPException` too, raised
after `guard()`. A stricter API would add the headers to every answer in one place, in a middleware.)
:::

:::step{type=task task=ratelimit_headers title="Your turn: X-RateLimit headers on every answer"}
Make every 200 and every 429 carry the three headers. Everything happens in `guard()`, at the TODO on line 52 of `app.py`.

When you are done, all of this is true:

- an answered lookup says the plan's daily number, what is left **after** it, and when the quota renews;
- a request that the per-second limit refuses says what is really left today, and uses none of it: `quota_left()` only reads;
- a request that the quota refuses says that 0 are left;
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

Press **Check**. It reads the headers of three lookups, then of a refusal by the per-second limit, then of a refusal by the
quota.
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
 0.32 s  lookup 13: 429, waiting 1.17 s (try 1)
 1.78 s  lookup 25: 429, waiting 1.44 s (try 1)
 3.37 s  done: 30 lookups
```

The first twelve lookups went through: the full bucket of ten, and two whole tokens that arrived meanwhile. The thirteenth was
refused, so the client waited, and then twelve more went through. One more refusal, one more wait, done. That is two refusals for
30 lookups, and the client never came back too early.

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
`guard()` checks the per-second buckets first. A request they refuse returns before `use_quota()` runs, so a partner
that bursts too fast loses nothing from its day.
:::
:::

:::step{type=deep-dive title="Go deeper: monthly quotas, billing and soft limits"}
Quotas are where rate limiting meets the business. Things real APIs add:

- **Monthly quotas** for billing. The key name takes the month (`quota:alice:2026-12`), and the reset is the first of
  the next month in the customer's time zone, or in UTC for a global API. Many companies send an email at 80% and 100%.
- **Soft limits**. Instead of refusing at 100%, let paying customers go over and bill the extra. The counter is the
  same; only the decision differs.
- **Accuracy**. A quota counted in Redis can be lost if Redis restarts without saving its data. For billing, the count
  is usually also written to a database from a log of requests, and Redis is only the fast gate.

Headers have a cost too: Pinpoint's three add about 85 bytes to every answer. At Pinpoint's scale that is nothing. For an API
with billions of answers a day, the draft standard suggests sending them only when a quota is nearly used up.
:::

:::step{type=recap}
You can now:

- tell rates from quotas, and count a daily quota in Redis with `INCRBY` and `EXPIREAT`;
- reset a day at midnight in a chosen time zone, and convert between Unix time, UTC and India's time;
- put `X-RateLimit-Limit`, `-Remaining` and `-Reset` on every answer, refusals included;
- explain how clients should wait: Retry-After, exponential backoff, and jitter.

Next, chapter 9: limits that save real money, on an endpoint where every request costs Pinpoint an SMS.
:::
