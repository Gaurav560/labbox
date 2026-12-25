:::step{type=story title="1.5 seconds for every price"}
Here is the problem chapter 1 promised to solve. Every product page in Basket shows a price, and every price
comes from the catalogue service: always right, always slow, and billed per call.

The catalogue does not change its prices every second. Rice cost Rs 60 a moment ago, and it almost certainly
costs Rs 60 now. Asking again is pure waste. What if the app **remembered** the answer for a little while?

That is a **cache**: a fast place to keep copies of answers that are slow or expensive to get. Redis is one
of the most widely used caches in the world, and this chapter builds the most common way of using it. You will see a
price go from 1.5 seconds to about a millisecond, measured on your own app.

The word comes from the French cacher, to hide. Trappers and explorers in the far north left caches of food along their
routes, often raised on posts out of reach of animals, so they did not have to carry everything from home every time. A
Redis cache does the same for answers.

:::photo{src="/lesson-images/redis/alaska-cache.webp" alt="A small log storehouse raised high on wooden posts with a ladder, next to a log cabin in a forest in Alaska" credit="NPS Photo" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Gidding's_Cabin_at_Onion_Portage_(c54f6f71-1dd8-b71c-074c-75eb35032212).jpg"}
A log cache on posts beside a cabin at Onion Portage, Alaska.
:::

:::mission
Cache prices in Redis for 60 seconds, and make sure a price change shows up on the very next read.
:::
:::

:::step{type=try title="Feel the slowness" file="07-caching/app.py" line="33-40"}
Look at `price()` in `07-caching/app.py`, on the right. On every request it calls `lookup_price(item)`, the slow
catalogue (it lives in `catalogue.py` next to it: a 1.5 second wait, counted in the Redis key `catalogue:calls`).

If another chapter's app is still running in a terminal, stop it there with **Ctrl+C**: only one program can use port
8000. Then start this chapter's app:

```bash run
cd /workspace/07-caching && uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

The app keeps this terminal busy, so open a **second terminal** (the + button) for everything else in this chapter.
(If a command ever waits and nothing comes back, the app could not load your file. The last lines in the app's terminal
say which line stops it: chapter 6 shows how to read them.)

Ask for the price of rice three times. Two options of `curl` help here: `-sS` hides its progress table but not its errors, and
`-w` prints how long each request took:

```bash run
for i in 1 2 3; do curl -sS -w "  %{time_total} s\n" localhost:8000/price/rice; done
```

```text
{"item":"rice","price":60}  1.513988 s
{"item":"rice","price":60}  1.521993 s
{"item":"rice","price":60}  1.502858 s
```

The same answer, the same 1.5 second wait, three times. Now count the bill:

```bash run
redis-cli GET catalogue:calls
```

```text
"3"
```

Every request was a paid call. (The counter keeps growing across chapters and runs, so on your machine it may be
higher; what matters is that it goes up by one per request.) Ten customers opening the rice page means ten calls,
fifteen seconds of waiting and Rs 1. A million means Rs 100,000 (chapter 1's table).
:::

:::step{type=concept title="Cache-aside: look in Redis first"}
The pattern you will write is called **cache-aside** (also "lazy loading"), and it is three rules:

1. **Look in the cache first.** Ask Redis for `price:rice`.
2. **On a hit**, answer with what Redis gave you. The slow system is not asked at all.
3. **On a miss**, ask the slow system, **store its answer in Redis with a lifetime**, then answer.

A **hit** means the cache had the answer; a **miss** means it did not. The cache sits "aside" the real source:
the app talks to both, and Redis only ever holds copies.

:::diagram{name="cache-aside-flow"}
The first request misses and pays for the catalogue once; every request after it, until the copy expires, is a hit.
:::

Why the **lifetime** in rule 3? Because a copy can go out of date. If the pricing team changes the price of rice
and nobody tells the cache, customers would see the old price forever. With `EX 60`, the worst case is a minute
of the old price, and then Redis drops the copy and the next read asks the catalogue again. The lifetime is a
promise about how stale a copy can ever be.

Choosing it is a business question, not a technical one:

| Data | A sensible lifetime | Why |
|---|---|---|
| A product price | 1 minute | price changes must show up quickly |
| The list of categories | 1 hour | it changes a few times a year |
| A customer's delivery estimate | 5 minutes | traffic changes slowly |
| A login code | 5 minutes | for safety, not speed (chapter 3) |

**Check yourself:** with `EX 60`, a price changes at 10:00:00. What is the latest moment a customer could still
see the old price? (About 10:01:00, when the copy expires.)
:::

:::step{type=example title="Worked example: caching a delivery estimate"}
Here is cache-aside on a different problem: Basket asks a slow maps service how many minutes a delivery to a
pincode takes. This code is only to read; it is not in your project.

```python
def delivery_minutes(pincode):
    key = f"eta:{pincode}"
    cached = r.get(key)
    if cached is not None:
        return int(cached)
    minutes = slow_eta(pincode)
    r.set(key, minutes, ex=300)
    return minutes
```

Read it line by line:

1. `key = f"eta:{pincode}"`: one cache key per pincode, named with the colon convention.
2. `cached = r.get(key)`: rule 1, look in Redis first.
3. `if cached is not None`: a hit. Compare with `None`, not with "truthiness": a cached `0` or `""` is still a
   hit. `int(cached)` because Redis gives back text.
4. `minutes = slow_eta(pincode)`: a miss, so rule 3, ask the slow service.
5. `r.set(key, minutes, ex=300)`: keep the answer for five minutes.
6. `return minutes`: answer the caller.

Calling it three times in a row in this lab, with a maps service that takes one second, printed:

```text
14 minutes, answered in 1009.17 ms
14 minutes, answered in 0.23 ms
14 minutes, answered in 0.18 ms
```

The first call paid for the maps service; the next two were hits, thousands of times faster.
:::

:::step{type=predict title="Guess first"}
:::question
An item's cached value is an empty string, `""`. Your code checks `if cached:` instead of
`if cached is not None:`. What happens on every request for that item?
:::
- [ ] It is a hit, because the key exists in Redis
- [x] It is a miss, and the slow catalogue is asked again
- [ ] It is a miss once, and a hit after the value was stored again
:::explain
In Python an empty string counts as false, so `if cached:` treats a real cached value as a miss, on every request. Storing
it again does not help, because the next request reads the same `""`. `is not None` says exactly what you mean: "Redis had
a value".
:::
:::

:::step{type=task task=price_cache title="Your turn: cache the prices"}
Make `price()` in `07-caching/app.py` use cache-aside, following the worked example:

1. Look in Redis first, under `price:<item>` (for example `price:rice`).
2. On a hit, return `{"item": item, "price": ...}` with the price as an **int**.
3. On a miss, ask `lookup_price(item)` as now (keep the 404 for unknown items), store the price as one plain value (`SET`)
   under `price:<item>` with a lifetime of **60 seconds**, and return it.

Save the file, and uvicorn restarts the app by itself. Run the three-curl loop again: the first request should take
1.5 s, the next two a millisecond or so. Press **Check**: it empties the cache, times a cold and a warm request, and
looks at the lifetime you set. Then it puts another price under the key for a moment, to see whether a hit really comes from
Redis. For the finished app it said: `First call 1.51 s, second 3 ms: about 563 times faster.`

The usual slips:

- Storing without a lifetime: everything is fast, but `TTL price:atta` answers `-1`, and Check says the price must
  expire within 60 seconds. A price cached for ever never shows a change that bypasses your code.
- Giving the copy a new lifetime at every hit, with `EXPIRE` or `GETEX`. A price that somebody reads every few seconds would
  then never expire, and an old one could stay for ever. The 60 seconds begin when the price is stored, and run on.
- Returning the cached text as it is: a hit answers `"price": "60"` in quotes, while a miss answers `60`. Check
  compares the whole answer, so both must be an `int`.
:::

:::step{type=concept title="When the truth changes: invalidation" file="07-caching/app.py" line="19-30"}
Now look at `set_price()` on the right. The pricing team calls `PUT /price/<item>` to change a price, and the line
`PRICES[item] = body.price` updates the catalogue. But the cached copy in Redis does not know that.

Try it on your app, now that cache-aside works. Read the price of bread, change it to Rs 50, and read it again:

```bash run
curl localhost:8000/price/bread; echo
curl -X PUT localhost:8000/price/bread -H "content-type: application/json" -d '{"price": 50}'; echo
curl localhost:8000/price/bread; echo
```

```text
{"item":"bread","price":45}
{"item":"bread","price":50}
{"item":"bread","price":45}
```

(`echo` only adds a line break after each answer.) The catalogue says 50, and customers still see 45, for up to a
minute: until the copy's lifetime is over. For a price, that is a real problem: a customer sees one price on the product
page and another at checkout.

The fix is called **invalidation**: when the source of truth changes, **delete the cached copy**. The next read
misses, asks the catalogue, and caches the new price. You could also write the new price straight into Redis,
but deleting is safer: the copy is always rebuilt from the source of truth, so a bug in your update code can never
leave a wrong value cached.

In Python, the command `DEL` has another name: `r.delete(...)`, because `del` is already a word of the language itself. Take
the delivery estimates from the worked example. A bridge is closed, and every estimate for pincode 411038 is wrong from now
on. `r.delete("eta:411038")` throws the copy away, and the next question goes to the maps service again. If there is no copy,
nothing happens, and that is fine too.

There is a famous line in programming, often credited to Phil Karlton: "There are only two hard things in
computer science: cache invalidation and naming things." Now you know why the first one is on the list.
:::

:::step{type=task task=price_invalidate title="Your turn: when a price changes"}
In `set_price()`, after the catalogue is updated, make sure that the very next read of that item sees the new price. One
line is enough, right after `PRICES[item] = body.price`. Think of the key name: it must be the same one that `price()` uses.

Then run the bread commands above again: the second read should now answer 50, after a 1.5 second miss, and a read after
that should be fast again. (When you save `app.py`, the app restarts and bread costs 45 again: the catalogue of this lab
keeps its prices in memory.) Press **Check**.

A tempting shortcut is to write the new price straight into the cache with a plain `SET`. The next read does show 50. But
a plain `SET` also removes the lifetime (chapter 3), so `TTL price:bread` would answer `-1`, and this copy would live for
ever. Check looks at that too. Deleting is simpler and keeps the safety net.
:::

:::step{type=try title="Measure what you built"}
With both tasks done, run the measurement once more on your own app. `DEL` first makes sure that no copy is left from
before:

```bash run
redis-cli DEL price:rice; for i in 1 2 3; do curl -sS -w "  %{time_total} s\n" localhost:8000/price/rice; done
```

```text
(integer) 0
{"item":"rice","price":60}  1.521371 s
{"item":"rice","price":60}  0.001012 s
{"item":"rice","price":60}  0.001165 s
```

From 1.5 seconds to **about a thousandth of a second** for every request after the first, and the catalogue was asked
**once** instead of three times. Now change the price of rice, and look at what is left in Redis:

```bash run
curl -X PUT localhost:8000/price/rice -H "content-type: application/json" -d '{"price": 62}'; echo; redis-cli GET price:rice
```

```text
{"item":"rice","price":62}
(nil)
```

The copy is gone, so the next read pays once more and caches the new price:

```bash run
for i in 1 2; do curl -sS -w "  %{time_total} s\n" localhost:8000/price/rice; done
```

```text
{"item":"rice","price":62}  1.530745 s
{"item":"rice","price":62}  0.000978 s
```

Correct and fast. Chapter 8 measures how much this saves over a whole day.
:::

:::step{type=try title="When Redis itself does not answer"}
Your app now asks Redis before every price. So what happens on the day when Redis does not answer: it restarts, the network
is broken, or one slow command blocks it? The catalogue still knows every price. A cache is only there to make things
faster, so without it the shop should become slow, not stop.

`CLIENT PAUSE` lets you try it. It tells Redis to answer nobody for some time. This program asks for a cached price twice
while Redis is silent for 3 seconds, first with a client as you know it, then with a **strict** one:

```bash run
python3 - <<'PY'
import os, time, redis
from redis.backoff import ConstantBackoff
from redis.retry import Retry

host = os.environ["REDIS_HOST"]
plain = redis.Redis(host=host, decode_responses=True)
strict = redis.Redis(host=host, decode_responses=True, socket_connect_timeout=0.2, socket_timeout=0.2,
                     retry=Retry(ConstantBackoff(0.05), 1))
plain.set("price:rice", 60, ex=60)

def price(client):
    try:
        return f"{client.get('price:rice')} from Redis"
    except redis.RedisError as e:
        return f"no answer ({type(e).__name__}), ask the catalogue"

for name, client in (("plain", plain), ("strict", strict)):
    plain.client_pause(3000)  # Redis now answers nobody for 3 seconds
    start = time.perf_counter()
    answer = price(client)
    print(f"{name}: {answer}, after {time.perf_counter() - start:.2f} s")
PY
```

```text
plain: 60 from Redis, after 3.08 s
strict: no answer (TimeoutError), ask the catalogue, after 0.46 s
```

The plain client waited until Redis was back. That sounds loyal, but nobody told it how long Redis would be silent. Left to
itself, redis-py is very patient: since version 8 it waits up to 5 seconds for an answer, and then tries again, up to 10
times, with a pause in between. We let Redis be silent for longer, and one single `GET` gave up after 59.7 seconds. All that
time, one customer looks at an empty page. And FastAPI answers only 40 such requests at the same moment. When all 40 wait for
Redis, the whole shop stands still because of its cache.

The strict client has three settings of its own:

- `socket_connect_timeout=0.2` and `socket_timeout=0.2`: wait 0.2 seconds at most, first for the connection, then for each
  answer. A healthy Redis answers in about a millisecond, so this is still generous.
- `retry=Retry(ConstantBackoff(0.05), 1)`: after a failure, wait 0.05 seconds and try **once** more. A short hiccup is over by
  then. Two tries of 0.2 seconds and the pause between them make the 0.46.

After that, redis-py raises an error. Every error of redis-py is a `redis.RedisError`, so the program can catch it and take
the slow way. In `price()` it would look like this (only to read):

```python
try:
    cached = r.get(key)
except redis.RedisError:
    cached = None  # no cache today: go on as after a miss
```

The `r.set(...)` further down needs the same care. If the answer cannot be cached, the customer still gets it.

(In this lab, your app would wait all the same: its catalogue counts the calls in the same Redis.)

Be careful with this pattern in other places. A **cache** may be missing. A login-code limit (chapter 10) or a lock (chapter
11) may not: "Redis does not answer, so go on" would switch the protection off. There, a clear error is the better answer. And
think before you let a command be tried again. Perhaps only the answer got lost on its way back, and Redis has done the work
already. For a `GET` that does no harm, but an `INCR` is then counted twice.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the cached price get a lifetime, even though `set_price()` already deletes it on every change?
:::
- [ ] Because Redis wants a lifetime on every key of a cache
- [ ] To make the reads after a price change faster
- [x] As a safety net: a change made directly in the catalogue never calls `set_price()`
:::explain
Invalidation handles the changes you know about. The lifetime limits the damage from the ones you do not: another system,
a bug, a manual fix in the catalogue. Even then the old copy dies within a minute. Real systems use both. (It also lets
Redis drop copies nobody reads any more, which chapter 14 uses.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A price changes. Which is the safest way to update the cache?
:::
- [x] Delete `price:<item>`, so the next read asks the catalogue
- [ ] Write the new price into `price:<item>` with a plain `SET`, so the next read is fast
- [ ] Leave the copy alone, because its lifetime ends within a minute anyway
:::explain
Deleting means the cache is always rebuilt from the source of truth. A plain `SET` would also drop the lifetime
(chapter 3), and doing nothing shows the old price for up to a minute.
:::
:::

:::step{type=deep-dive title="Go deeper: other caching patterns, and what real teams add"}
**Write-through.** Every write goes to the database **and** the cache at the same time, so the cache is always
warm. It costs a cache write for data that may never be read, and it still needs care when two writes race.

**Write-behind.** Writes go to the cache first, and a background worker copies them to the database later. Very
fast, but a crash can lose writes the database never saw. Used for counters and analytics, rarely for money.

**Read-through.** The cache library itself calls the slow system on a miss; your code only ever talks to the
cache. Cache-aside is the same idea, written in your own code, which is why it is the most common.

**Negative caching.** `GET /price/caviar` misses, asks the catalogue for 1.5 seconds, and gets "no such item". Nothing is
cached, so the next request for caviar pays again. An attacker who sends random item names can make every request slow.
Teams cache the "not found" too, for a short time: a marker such as `none` under `price:caviar` for 30 seconds. The code
must then recognise the marker before it turns the value into a number.

**Keep cached values small, and versioned.** Cache what the page needs, not a whole database row. And put a
version in the key (`price:v2:rice`): when the format changes, new code reads new keys and the old ones simply
expire.

**The race that deleting leaves open.** A read misses and asks the slow system, which still answers the old price. In that
moment the price changes, and the copy is deleted. Then the read stores the **old** price, after the delete. It is rare, and
the lifetime ends it: after 60 seconds at the latest the copy is gone. That is one more reason to give every copy a lifetime.
Very large sites go further. They hand out a permission with each miss, called a **lease**, and a delete takes it back, so the
late answer is not stored. Or they store a version number with each value, and an older one never replaces a newer one.

**A cache is not the source of truth.** If Redis is restarted or empty, a cache-aside app must still work, just
slower. Never store something only in a cache that you cannot rebuild.
:::

:::step{type=recap}
You can now:

- explain hits, misses and cache-aside: look in Redis, answer on a hit, ask and store with a lifetime on a miss;
- choose a lifetime from how stale the data may be, and explain the trade-off;
- invalidate a cached copy when the source of truth changes, by deleting it;
- measure what a cache does to response time, with `curl -w` and the catalogue's call counter;
- give a Redis client short timeouts and few tries, and go on without the cache when Redis does not answer.

Next, chapter 8: count every hit and miss, and turn them into seconds and rupees saved.

:::photo{src="/lesson-images/redis/redis-07-notes.webp" alt="Handwritten notes about caching: 1. look in Redis first; 2. hit: answer at once; 3. miss: ask, then SET ... EX 60; price changed? delete the copy; 1.5 s became 1 ms" ai="true"}
One page of notes for this chapter.
:::
:::
