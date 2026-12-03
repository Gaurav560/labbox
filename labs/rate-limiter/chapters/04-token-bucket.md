:::step{type=story title="Bursts are not the enemy"}
The bank from chapter 2 is back. Its nightly job checks 300 forms at 2:00 and then sends nothing for 24 hours. The
shop's app sends 20 lookups in one busy second when a customer pastes an address, then nothing for a minute. With
"6 in any 4 seconds", both are refused, although over an hour each sends far less than Pinpoint could easily serve.

What Pinpoint actually cares about is two things: the **average** rate a partner keeps up over time, which decides
how much database work it causes, and the **biggest burst** it can send at once, which decides how hard it can hit the
database in one moment. A good limiter lets you choose both numbers separately.

That limiter is the **token bucket**, and it is what most large APIs use. Pinpoint also gets a bulk endpoint, where one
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

The photo shows real tokens. Delhi Metro gives every passenger a round plastic token for a single journey, and the
exit gate takes it back: no token, no ride. A token bucket's tokens work the same way, except nobody buys them: they
arrive by themselves, at the rate, into a bucket of limited size.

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

Then, if `tokens now` is at least the request's **cost**, the request goes through and the bucket keeps `tokens now -
cost`, counted at `now`. If not, the request is refused, and the wait is how long the missing tokens take to arrive:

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
Start this chapter's app:

```bash run
cd /workspace/04-token-bucket && bash run.sh
```

Then send the guess's 12 lookups at once and 4 more after 1.1 seconds, from a new key (`$RANDOM` is a random number
from the shell):

```bash run
K=k$RANDOM; for i in $(seq 12); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: $K" localhost:8001/pin/411001; done; echo; sleep 1.1; for i in $(seq 4); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: $K" localhost:8001/pin/411001; done; echo
```

Captured with the starter:

```text
200 200 200 200 200 200 429 429 429 429 429 429
429 429 429 429
```

Lines 21 to 23 still call chapter 3's sliding log, 6 in any 4 seconds: a burst of 6, and then nothing for 4 seconds.
:::

:::step{type=task task=token_bucket title="Your turn: a token bucket per key"}
Make `take()` a token bucket. It returns `0.0` when the request may go through, and otherwise the seconds to wait.

Step by step:

1. Below the TODOs on line 17, read `now`.
2. Read this key's `(tokens, then)` from `_buckets`; a new key starts with `(CAPACITY, now)`.
3. Refill: tokens plus the seconds since `then` times `RATE`, but never more than `CAPACITY`.
4. If there is at least one token, store one fewer together with `now`, and return `0.0`.
5. If not, store the refilled tokens with `now`, and return how long until a whole token is there.
6. Run `bash run.sh` and the try step's command again. Captured with the finished code:

```text
200 200 200 200 200 200 200 200 200 200 429 429
200 200 429 429
```

The usual slips: starting a new key with 0 tokens (its very first request is refused), forgetting the `min` (a key
quiet for an hour can then burst thousands), and storing the old time with the new tokens (the same seconds are then
refilled again on the next request).

Press **Check**. It sends the same 12 and, 1.1 s later, 4 more.
:::

:::step{type=concept title="Some requests cost more" file="04-token-bucket/app.py" line="51-62"}
Look at lines 51 to 62 of `app.py`. `POST /pin/bulk` takes up to 10 PIN codes in one request:

```json
{"pins": ["411001", "560001", "110001"]}
```

`Field(min_length=1, max_length=10)` on the `Bulk` model makes FastAPI refuse an empty list or more than 10 with 422,
before your code runs. Each PIN code is a database lookup, so 10 PIN codes in one request are 10 times the work of
one. If a bulk request took one token, a key could do 100 lookups with its 10 tokens, and the limit would mean
nothing.

So the endpoint asks for `cost=len(body.pins)` tokens. A limiter that charges by the work, not by the request, is
called **weighted** or **cost-based**, and it is how many large APIs work: GitHub's GraphQL API, for example, gives
each query a cost in points from how much data it asks for.

One rule follows from the bucket: a request can never cost more than the capacity. A bucket of 10 can never hold 11
tokens, so a request costing 11 would wait for ever. The bulk endpoint's limit of 10 PIN codes matches `CAPACITY = 10`
on purpose.
:::

:::step{type=task task=request_cost title="Your turn: one token per PIN code"}
Make `take()` charge `cost` tokens instead of one.

Step by step:

1. Compare the refilled tokens with `cost`, not with 1.
2. Subtract `cost` when there are enough.
3. When there are not, the wait is the **missing** tokens, `cost - tokens`, divided by `RATE`.
4. Run `bash run.sh`, then a bulk lookup of 8, a bulk of 3 and a single lookup from one new key:

```bash run
K=b$RANDOM; curl -s -w " %{http_code}\n" -H "X-API-Key: $K" -H "Content-Type: application/json" -d '{"pins": ["411001","560001","110001","600001","700001","400001","500001","302001"]}' localhost:8001/pin/bulk | cut -c1-90; curl -si -H "X-API-Key: $K" -H "Content-Type: application/json" -d '{"pins": ["411001","560001","110001"]}' localhost:8001/pin/bulk | grep -iE "^HTTP|retry-after|detail"; curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: $K" localhost:8001/pin/411001
```

Captured with the finished code:

```text
{"results":[{"pin":"411001","city":"Pune","state":"Maharashtra"},{"pin":"560001","city":"B
HTTP/1.1 429 Too Many Requests
retry-after: 1
{"detail":"Too many requests: 3 lookups need 3 tokens."}
200
```

The bulk of 8 left 2 tokens (and a tiny bit more from the time it took). A bulk of 3 needs 3: refused, with a wait of
about half a second, rounded up to 1. A single lookup costs 1: through.

Press **Check**. It runs the same three requests with a fresh key.
:::

:::step{type=history title="Leaky buckets and token buckets"}
The token bucket comes from the same place as chapter 1's leaky bucket: networks in the 1980s and 1990s, where
routers had to stop one computer from flooding a shared link. The two are mirror images. Turner's leaky bucket keeps
a counter that **rises** with each packet and **drains** at a fixed rate; a packet is refused when the counter would
overflow. The token bucket keeps tokens that **arrive** at a fixed rate and are **taken** by each packet; a packet is
refused when none are left. Used as limiters, they make exactly the same decisions.

The name "leaky bucket" is also used for something different: a real **queue** that lets requests out at a fixed
rate, like water dripping from a hole. That version does not refuse a burst; it holds it and releases it slowly. It
smooths traffic for whatever comes after it, at the cost of making requests wait. Both meanings are common, so when
someone says "leaky bucket", ask which one.

In 2017 Stripe described its main API limiter in the post "Scaling your API with rate limiters": a token bucket for
every user, in Redis, refusing a request when the user's bucket is empty, and allowing brief bursts above the
average for real events like a flash sale. You will build Pinpoint's version in Redis in chapter 6.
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
- [x] Capacity 50, rate 10 a second
- [ ] Capacity 50, rate 600 a second
:::explain
The rate is the average: 600 a minute is 10 a second. The capacity is the biggest burst: 50. A capacity of 600 would
allow 600 at once.
:::
:::

:::step{type=deep-dive title="Go deeper: GCRA, and storing one number"}
A token bucket stores two numbers per key: tokens and a time. The **Generic Cell Rate Algorithm** (GCRA), the ATM
standard's version mentioned in chapter 1, makes exactly the same decisions with **one** number: the **theoretical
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
- charge requests by the work they ask for, and keep every cost within the capacity.

Next, Part 2, chapter 5: two servers behind a load balancer, and one shared count in Redis.
:::
