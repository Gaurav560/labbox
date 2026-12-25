:::step{type=story title="Bursts are not the enemy"}
The bank from chapter 2 is back. Its nightly job checks 300 forms at 2:00 and then sends nothing for 24 hours. The
shop's app sends 8 lookups at once when a customer opens a page with 8 saved addresses, then nothing for a minute. With
"6 in any 4 seconds", both are refused, although over an hour each sends far less than Pinpoint could easily serve.

What Pinpoint actually cares about is two things: the **average** rate a partner keeps up over time, which decides
how much database work it causes, and the **biggest burst** it can send at once, which decides how hard it can hit the
database in one moment. A good limiter lets you choose both numbers separately.

That limiter is the **token bucket**. Stripe uses it for its payments API. Amazon uses it for the API of EC2, its rented servers,
and in API Gateway, the service that companies put in front of their own APIs. Pinpoint also gets a bulk endpoint, where one
request asks for up to 10 PIN codes, so a request can now cost more than one lookup.

:::mission
Replace `/pin`'s sliding log with a token bucket (bursts of 10, an average of 2 a second), and make a bulk lookup pay
one token per PIN code.
:::
:::

:::step{type=concept title="Tokens, capacity and rate" file="04-token-bucket/limiter.py" line="6-11"}
Picture each API key with a small bucket of **tokens**. The rules:

1. Every request must take a token from its key's bucket. No token, no request: 429.
2. Tokens are added to the bucket at a steady **rate**, here `RATE = 2` a second.
3. The bucket holds at most **capacity** tokens, here `CAPACITY = 10`. Tokens that arrive when it is full are lost.
4. A new key's bucket starts full.

These two numbers answer Pinpoint's two questions. **Capacity is the biggest burst**: a key that has been quiet has a
full bucket and may send 10 at once. **Rate is the average**: over a long time a key cannot take more tokens than
arrive, 2 a second, whatever it does.

The photo shows a real token. For its first twenty years, Delhi Metro sold a round plastic token for every single
journey, and the exit gate took it back: no token, no ride. (Since 2023, tickets with a QR code have taken its place.) A
token bucket's tokens work the same way, except nobody buys them: they arrive by themselves, at the rate, into a bucket of
limited size.

:::photo{src="/lesson-images/rate-limiter/metrotoken.webp" alt="A small round blue plastic token resting on the palm of an open hand" credit="Boris Anthony" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3ADelhi_metro_token.jpg"}
A Delhi Metro token: one token, one journey.
:::

Now look at lines 6 to 11. Each bucket in `_buckets` is a pair: how many tokens it held, and **when** that was
counted. There is no timer adding tokens every half second. You will see why next.
:::

:::step{type=concept title="Lazy refill: no timer needed"}
The obvious way to add 2 tokens a second is a background loop that visits every bucket every half second and drops a
token in. With 100,000 keys, that loop does 200,000 updates a second, almost all for keys that are not even sending.

The token bucket does not need it. Since tokens arrive at a known, steady rate, you can work out how many **would
have** arrived since the bucket was last counted, at the moment you need to know:

```text
tokens now = min(capacity, tokens then + seconds since then x rate)
```

That is called a **lazy refill**: the bucket is brought up to date only when a request reads it. A key that sends
nothing costs nothing. The `min` keeps the bucket from overflowing: a key quiet for an hour has 10 tokens, not 7,210.

Here is a lazy refill in code, for another thing that fills up at a steady rate. This code is **only to read; it is not in
your project**. Electric buses charge in their depot, 20 percent an hour. The depot's screen reads a bus once, when it is
plugged in, and works out the rest whenever somebody looks:

```python
import time

FULL = 100      # percent
PER_HOUR = 20   # percent added in each hour at the charger

_bus = {}  # {bus: (percent, the time it was read)}

def percent_now(bus):
    percent, read_at = _bus[bus]
    hours = (time.time() - read_at) / 3600
    return min(FULL, percent + hours * PER_HOUR)
```

Two buses, captured in this lab:

```text
>>> _bus["KA-57"] = (35, time.time() - 2 * 3600)    # 35 percent, read two hours ago
>>> round(percent_now("KA-57"), 1)
75.0
>>> _bus["KA-12"] = (90, time.time() - 5 * 3600)    # 90 percent, read five hours ago
>>> round(percent_now("KA-12"), 1)
100
```

The first bus got 2 x 20 percent on top of its 35. The second would be at 190 percent without the `min`; with it, it is full.
Notice what is stored: the number **and the time it was true**. One without the other is worth nothing.

A token bucket adds one thing: somebody also takes tokens out. If `tokens now` is at least the request's **cost**, the request
goes through and the bucket keeps `tokens now - cost`, counted at this moment. If not, the request is refused, and the wait is
how long the missing tokens take to arrive:

```text
wait = (cost - tokens now) / rate
```

With 0.4 tokens and a cost of 1 at 2 a second, the wait is 0.6 / 2 = 0.3 seconds.
:::

:::step{type=example title="Worked example: a bucket, request by request"}
Watch one key's bucket with Pinpoint's numbers (capacity 10, rate 2 a second), with times in seconds from its first
request:

:::trace{title="One key's bucket (CAPACITY 10, RATE 2 a second)"}
| time | tokens then | refill | tokens now | cost | answer | stored | note |
|---|---|---|---|---|---|---|---|
| 0.00 | (new) | | 10 | 1 x 10 | 200 x 10 | 0 | a burst of 10 at once: a new bucket starts full |
| 0.10 | 0 | 0.2 | 0.2 | 1 | 429 | 0.2 | wait (1 - 0.2) / 2 = 0.4 s |
| 1.20 | 0.2 | 2.2 | 2.4 | 1 | 200 | 1.4 | 2.2 tokens arrived in 1.1 s |
| 1.21 | 1.4 | 0.02 | 1.42 | 1 | 200 | 0.42 | |
| 1.22 | 0.42 | 0.02 | 0.44 | 1 | 429 | 0.44 | empty again |
| 60.00 | 0.44 | 117.56 | 10 | 8 | 200 | 2 | a minute later: full, never above 10 |
:::

Two things to notice. A refused request still stores the refilled tokens with the new time, so nothing is counted
twice. And over the whole minute this key could not get more than 10 + 2 x 60 = 130 lookups through, however it
spread them: the burst plus the average.
:::

:::step{type=predict title="Guess first"}
:::question
A new key sends 12 lookups at once, then 4 more 1.1 seconds later. With capacity 10 and 2 tokens a second, how many
of the last 4 go through?
:::
- [ ] 0
- [x] 2
- [ ] 4
:::explain
The first 10 empty the full bucket and 2 are refused. In 1.1 seconds, 2.2 tokens arrive: enough for 2 more lookups,
not 4.
:::
:::

:::step{type=try title="The same test, before" file="04-token-bucket/limiter.py" line="21-23"}
Start this chapter's app. It stops the one that was running before:

```bash run
cd /workspace/04-token-bucket && bash run.sh
```

Then send the guess's 12 lookups at the same moment and 4 more after 1.1 seconds, from a new key (`$RANDOM` is a random number
from the shell). `xargs -P 12` starts 12 `curl`s side by side, and `sort | uniq -c` counts how often each answer came:

```bash run
K=k$RANDOM; seq 12 | xargs -P 12 -I{} curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: $K" localhost:8001/pin/411001 | sort | uniq -c; echo; sleep 1.1; seq 4 | xargs -P 4 -I{} curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: $K" localhost:8001/pin/411001 | sort | uniq -c
```

Captured with the starter:

```text
      6 200
      6 429

      4 429
```

Above the empty line are the 12, below it the 4. Lines 21 to 23 still call chapter 3's sliding log, 6 in any 4 seconds: 6 of the 12
go through, and then nothing for 4 seconds.
:::

:::step{type=task task=token_bucket title="Your turn: a token bucket per key"}
Make `take()` a token bucket. It is the function with the two TODOs, on lines 17 to 20 of `limiter.py`; this task is the first
of them. For now every request costs **one** token. The `cost` argument is your next task.

When you are done, all of this is true:

- `take()` returns `0.0` when the request may go through, and otherwise the seconds until a whole token is there. A fraction
  is fine: `app.py` rounds it up for the Retry-After header;
- `_buckets` holds one pair for each key: its tokens, and the time they were counted;
- a key that Pinpoint has never seen starts with a full bucket;
- before anything is decided, the bucket gets the tokens that have arrived since it was last counted, `RATE` a second, and
  it never holds more than `CAPACITY`;
- a request that goes through takes one token out, and the pair is stored again with this moment's time;
- a request that is refused takes nothing.

Lines 21 to 23, the calls to chapter 3's sliding log, are no longer needed then. Save the file and restart Pinpoint:

```bash run
cd /workspace/04-token-bucket && bash run.sh
```

Then send the same 12 lookups and 4 more:

```bash run
K=k$RANDOM; seq 12 | xargs -P 12 -I{} curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: $K" localhost:8001/pin/411001 | sort | uniq -c; echo; sleep 1.1; seq 4 | xargs -P 4 -I{} curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: $K" localhost:8001/pin/411001 | sort | uniq -c
```

Captured with the finished code:

```text
     10 200
      2 429

      2 200
      2 429
```

A burst of 10, and 1.1 seconds later the 2 tokens that have arrived since. The shop from the beginning is served now: its 8 lookups
at once go through, and 4 seconds later its bucket is full again. The bank is not, and you will come back to it.

The usual slips: starting a new key with 0 tokens (its very first request is refused), forgetting the `min` (a key
quiet for an hour can then burst thousands), storing the old time with the new tokens (the same seconds are then
refilled again on the next request), and cutting the tokens or the time to whole numbers with `int()`. A partner that asks five
times a second gets 0.4 of a token each time, and `int(0.4)` is 0: such a partner would never get in again.

Press **Check**. It sends the same 12 and, 1.1 s later, 4 more, and reads the wait of a refusal. Then it lets another key rest for 2
seconds and sends 14 at once: a full bucket never holds more than 10. Meanwhile a third key with an empty bucket asks every 0.2
seconds, and has to get in when a whole token has come together.
:::

:::step{type=concept title="Some requests cost more" file="04-token-bucket/app.py" line="54-65"}
Look at lines 54 to 65 of `app.py`. `POST /pin/bulk` takes up to 10 PIN codes in one request:

```json
{"pins": ["411001", "560001", "110001"]}
```

`Field(min_length=1, max_length=10)` on the `Bulk` model makes FastAPI refuse an empty list or more than 10 with 422,
before your code runs. Each PIN code is a database lookup, so 10 PIN codes in one request are 10 times the work of
one. If a bulk request took one token, a key could do 100 lookups with its 10 tokens, and the limit would mean
nothing.

So the endpoint asks for `cost=len(body.pins)` tokens. A limiter that charges by the work, not by the request, is
called **weighted** or **cost-based**. GitHub's GraphQL API works this way: each query costs a number of points, worked out
from how much data it asks for, and a user has 5,000 points an hour.

One rule follows from the bucket: a request can never cost more than the capacity. A bucket of 10 can never hold 11
tokens, so a request costing 11 would wait for ever. The bulk endpoint's limit of 10 PIN codes matches `CAPACITY = 10`
on purpose.
:::

:::step{type=task task=request_cost title="Your turn: one token per PIN code"}
Make a request pay `cost` tokens instead of one. `app.py` already passes the number of PIN codes as `cost`; a single lookup passes
nothing, and then `cost` is 1.

When you are done, all of this is true:

- a request goes through only when the bucket holds at least `cost` tokens, and then it takes that many out;
- a refused request is told how long until the bucket holds `cost` tokens. With 2 tokens there and a cost of 10, eight are
  missing, and at 2 a second that is 4 seconds;
- a refused request still takes nothing, so a smaller one right after it can go through.

Save the file and restart Pinpoint:

```bash run
cd /workspace/04-token-bucket && bash run.sh
```

Then send a bulk lookup of 8, a bulk of 3 and a single lookup, all from one new key:

```bash run
K=b$RANDOM; curl -s -H "X-API-Key: $K" -H "Content-Type: application/json" -d '{"pins": ["411001","560001","110001","600001","700001","400001","500001","302001"]}' localhost:8001/pin/bulk | cut -c1-90; curl -si -H "X-API-Key: $K" -H "Content-Type: application/json" -d '{"pins": ["411001","560001","110001"]}' localhost:8001/pin/bulk | grep -iE "^HTTP|retry-after|detail"; curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: $K" localhost:8001/pin/411001
```

Captured with the finished code (`cut` keeps the first 90 characters of the long answer):

```text
{"results":[{"pin":"411001","city":"Pune","state":"Maharashtra"},{"pin":"560001","city":"B
HTTP/1.1 429 Too Many Requests
retry-after: 1
{"detail":"Too many requests: 3 lookups need 3 tokens."}
200
```

The bulk of 8 left 2 tokens (and a tiny bit more from the time it took). A bulk of 3 needs 3: refused, with a wait of
about half a second, rounded up to 1. A single lookup costs 1: through.

The usual slip: comparing with `>`. A full bucket holds exactly 10 tokens, and they are enough for a bulk of 10.

Press **Check**. It sends a bulk of 8, then bulks of 3 and of 10, which must be refused with the right Retry-After, and then a
single lookup, all from one fresh key. Another key sends two bulks of 10, one right after the other: the first empties its full
bucket, and the second must be refused.
:::

:::step{type=history title="Leaky buckets and token buckets"}
The token bucket comes from the same place as chapter 1's leaky bucket: networks in the 1980s and 1990s, where
routers had to stop one computer from flooding a shared link. The two are mirror images. Turner's leaky bucket keeps
a counter that **rises** with each packet and **drains** at a fixed rate; a packet is refused when the counter would
overflow. The token bucket keeps tokens that **arrive** at a fixed rate and are **taken** by each packet; a packet is
refused when none are left. Used as limiters, they make exactly the same decisions.

The name "leaky bucket" is also used for something different: a real **queue**. It does not refuse a burst. It holds it and
lets it out slowly, like water dripping from a hole. Both meanings are common, so when someone says "leaky bucket", ask which
one. You will run the queue in the next step.

In 2017 Stripe described its main API limiter in the post "Scaling your API with rate limiters": a token bucket for
every user, in Redis, refusing a request when the user's bucket is empty, and allowing brief bursts above the
average for real events like a flash sale. You will build Pinpoint's version in Redis in chapter 6.
:::

:::step{type=try title="The other leaky bucket: requests wait in line" file="04-token-bucket/leaky.py" line="12-21"}
Now back to the bank. A token bucket lets 10 of its 300 forms through at once and refuses the other 290 until tokens arrive, 2 a
second. The last form gets its token after 145 seconds, and until then the bank's program is told no again and again. But at two in
the night nobody sits in front of a screen. These requests do not have to be refused. They can **wait in line**, and the limiter lets
them out one by one.

`leaky.py` is such a limiter. Read `wait_in_line()`, lines 12 to 21. There is no list of waiting requests, and again no timer. One
number, `_next`, says when the next request may go out. Every request works out its own turn from it, moves `_next` half a second
further for the one behind it, and sleeps until its turn has come. Only when that turn is more than `PLACES / RATE` seconds away, the
line is full, and the request is refused.

Run it. Twelve requests come at the same moment, the line has 5 places, and 2 a second go out:

```bash run
cd /workspace/04-token-bucket && python3 leaky.py
```

```text
request  7: refused at once, the line is full
request  8: refused at once, the line is full
request  9: refused at once, the line is full
request 10: refused at once, the line is full
request 11: refused at once, the line is full
request 12: refused at once, the line is full
request  1: answered after 0.00 s
request  2: answered after 0.50 s
request  3: answered after 1.00 s
request  4: answered after 1.50 s
request  5: answered after 2.00 s
request  6: answered after 2.50 s
```

The first request goes out at once, five wait for up to 2.5 seconds, and six find the line full. Compare that with your token bucket,
which has the same average of 2 a second:

| | Token bucket | Leaky bucket as a queue |
|---|---|---|
| These 12 requests | 10 answered at once, 2 refused | 1 answered at once, 5 one after the other, 6 refused |
| What the database sees | a burst of 10, then 2 a second | never more than one request each half second |
| What the client sees | an answer or a 429, both at once | an answer that comes later, or a 429 |
| Good for | people and programs that need the answer now | work that nobody is waiting for, and systems that cannot take a burst |

Making a stream of requests even by letting some of them wait is called **traffic shaping**.

Now set `PLACES` to 11, save the file, and run it again. Nobody is refused any more, and the twelfth request waits 5.5 seconds. That
is the price of a line: every waiting request holds a connection and some memory on both sides, and a client that waits too long
gives up and sends the same request again. So lines are kept short. With 300 places, the bank's last form would wait 149.5 seconds,
longer than most clients do.

For the bank, the best place for the line is its own program: it sends 2 forms a second and is never refused. In chapter 8 you will
meet a client that waits by itself. And in chapter 5 you will see this queue once more, built into a web server.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A partner sends 1 request a second, all day. Its bucket has capacity 10 and a rate of 2 a second. How many of its
requests are refused?
:::
- [x] None
- [ ] One in ten
- [ ] Half
:::explain
It takes 1 token a second and 2 arrive, so the bucket stays full. A token bucket never troubles a client that stays
under the average rate, however long it runs.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You want partners to send at most 600 lookups a minute on average, but never more than 50 at the same moment. What
are the capacity and the rate?
:::
- [ ] Capacity 600, rate 10 a second
- [ ] Capacity 50, rate 600 a second
- [x] Capacity 50, rate 10 a second
:::explain
The rate is the average: 600 a minute is 10 a second. The capacity is the biggest burst: 50. A capacity of 600 would
allow 600 at once.
:::
:::

:::step{type=deep-dive title="Go deeper: GCRA, and storing one number"}
A token bucket stores two numbers per key: tokens and a time. The **Generic Cell Rate Algorithm** (GCRA), which the
standards of the 1990s networks in chapter 1 use, makes exactly the same decisions with **one** number: the **theoretical
arrival time**, the moment at which the key's bucket would be full again. Each allowed request pushes that moment
forward by `1 / rate` seconds; a request is refused if it would push that moment more than `capacity / rate`
seconds into the future. Some Redis-based limiters use GCRA because one number per key is half the memory and one value to update.

Token buckets have one more property that matters in production: they are **fair to quiet clients** without any
special code. A partner that sent nothing for an hour has a full bucket, and its first requests are never refused,
while a partner sending without pause can never do better than the average.

Everything so far still lives in one Python process. In Part 2 you will run two copies of Pinpoint, see every limit
you built quietly double, and move the counts and buckets into Redis.
:::

:::step{type=recap}
You can now:

- explain a token bucket's two numbers: capacity is the biggest burst, rate is the average;
- refill a bucket lazily from the time since it was last counted, with no timer;
- work out how long a refused request must wait for the missing tokens;
- charge requests by the work they ask for, and keep every cost within the capacity;
- let requests wait in a line of limited length instead of refusing them, and say when that is the better answer.

Next, Part 2, chapter 5: two servers behind a load balancer, and one shared count in Redis.
:::
