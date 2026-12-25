:::step{type=story title="What happens when everyone arrives at once?"}
A cache is wonderful on an ordinary day. Now picture Basket's big sale. At exactly 6 pm a notification goes out:
"Paneer, 30% off". Thousands of phones open the paneer page in the same second.

The cached price of paneer happened to expire a moment ago. So the first request misses and asks the catalogue.
And so does the second, which arrived a millisecond later, before the first one had an answer to store. And the
third. In that one second, **every** request misses, and every one asks the slow, paid catalogue at the same time.

This has a name: a **cache stampede**, or the **thundering herd problem**. It is one of the classic ways busy
systems fall over: the cache is fine 99.99% of the time, and in the one moment it is empty, the whole crowd runs
straight past it to the system it was protecting.

Every year hundreds of thousands of wildebeest cross the Mara River in East Africa, and when the first ones go, the whole
herd follows at once. To the system behind a cache, a stampede of requests looks just the same.

:::photo{src="/lesson-images/redis/wildebeest-crossing.webp" alt="A dense herd of wildebeest pouring down a dusty riverbank into a brown river, splashing as they cross" credit="Naturaltracksafaris" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Wildebeests_migration_crossing.jpg"}
Wildebeest crossing the Mara River during the great migration.
:::

:::mission
Let only one request ask the catalogue when the cache is empty, and stop prices cached together from expiring
together.
:::
:::

:::step{type=try title="Watch a stampede" file="09-stampede/stampede.py" line="21-40"}
`stampede.py` in this chapter's folder recreates the sale: it empties the cache for one item, sends **30 requests
at the same moment** to your app, and counts how many reached the catalogue.

Stop another chapter's app if one is still running (**Ctrl+C** in its terminal), and start this one. It already has the
cache and the counters from chapters 7 and 8:

```bash run
cd /workspace/09-stampede && uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Wait until it says `Application startup complete.` Then go to a **second terminal** (the + button), where you can stay for the
rest of the chapter:

```bash run
cd /workspace/09-stampede && python3 stampede.py paneer
```

```text
30 requests for paneer: 30 answered in 1.7 s
catalogue calls: 30
```

Every one of the 30 requests asked the catalogue. Thirty times the fee, and thirty slow calls landing on the
catalogue in the same instant. With 30 requests that is annoying; with 30,000, the catalogue falls over, its
callers time out and retry, and the outage feeds itself.

Before reading on, think about it: the cache code is correct. Each request did exactly what cache-aside says. So
what is missing?
:::

:::step{type=concept title="Only one asks; the others wait"}
What is missing is **coordination**. Thirty requests each decided on their own "it is a miss, I will ask".
What we want is: **one** of them asks, and the other 29 wait a moment for its answer.

Redis can make that decision for us, with a tiny **lock**: a key that only one request can create.
Chapter 2's deep dive mentioned `SET ... NX`, "set only if it does **not** exist". Open `redis-cli` in the second terminal
and watch it (`>` is its prompt, shortened):

```text
> SET lock:price:paneer 1 NX EX 5
OK
> SET lock:price:paneer 1 NX EX 5
(nil)
```

The first `SET` created the key and answered `OK`. The second found it already there, changed nothing, and
answered `(nil)`. Remember the rule from chapter 2, one command at a time: if thirty requests send this command at
the same instant, Redis runs them one after another, and **exactly one** gets `OK`. That one is the winner.

So on a miss, the new plan is:

1. **Try to take the lock**, `lock:price:<item>`, with `NX`.
2. **The winner** asks the catalogue, stores the price, removes the lock, and answers.
3. **Everyone else** waits a short moment (say 100 ms), then looks in the cache again, until the winner's answer
   appears there.

And the `EX 5`? It is the lock's own lifetime. If the winner crashes halfway, nobody would ever remove the lock,
and the others would wait forever. With a lifetime, the lock disappears on its own after 5 seconds at the most.

:::diagram{name="stampede"}
Without a lock all 30 miss and all 30 ask; with one, a single winner asks and the rest read its answer.
:::
:::

:::step{type=example title="Worked example: one worker builds the nightly report"}
Here is the same `NX` trick on a different problem. Basket runs three copies of its report worker, for safety, and
each one wakes at midnight to build the daily sales report. The report must be built **once**, not three times.
This code is only to read; it is not in your project.

```python
if r.set("lock:report", "1", nx=True, ex=600):
    build_report()
    r.delete("lock:report")
else:
    print("another worker is building it")
```

In redis-py, `set(..., nx=True)` gives back `True` when it created the key and `None` when the key was already
there. Running it twice in this lab:

```python
print(r.set("lock:report", "1", nx=True, ex=5))
print(r.set("lock:report", "1", nx=True, ex=5))
```

```text
True
None
```

1. `nx=True` is the `NX` option: only one caller can get `True`.
2. `ex=600` makes the lock expire after ten minutes, longer than a report takes, in case a worker crashes.
3. The winner removes the lock when it is done. The others do nothing.

The stampede is the same shape, with one difference: the losers do not give up. They still need the answer, so they
**wait and look again**. Suppose the finished report is kept in the key `report:today`, and somebody opens the report page
while it is still being built:

```python
def todays_report():
    for _ in range(20):
        report = r.get("report:today")
        if report is not None:
            return report  # the winner has finished it
        time.sleep(0.5)
    return build_report()  # nobody finished it: do it ourselves
```

The loop looks, rests half a second, and looks again, at most 20 times. The limit is important: without it, one crashed
winner would leave the others waiting for ever.
:::

:::step{type=predict title="Guess first"}
:::question
The winner takes the lock, asks the catalogue, and crashes before storing the price or removing the lock. The lock
was set with `EX 5`. What happens to the 29 waiting requests?
:::
- [x] They wait a few seconds at most, then ask themselves
- [ ] They wait for ever, because nobody removes the lock
- [ ] They get an error at the moment when the winner crashes
:::explain
Redis removes the lock after 5 seconds, so a crashed winner cannot block everyone. And each waiter looks only a limited
number of times (50 tries of 100 ms in the task below) before it asks the catalogue itself. Every request gets an answer,
at worst a few seconds late.
:::
:::

:::step{type=task task=stampede_lock title="Your turn: survive the stampede"}
Change `price()` in `09-stampede/app.py` so that on a miss, only one request asks the catalogue:

1. On a miss, try to take a lock called `lock:price:<item>`. One command takes it and gives it a lifetime of 5 seconds.
2. If you got it: ask the catalogue, store the price and count the miss as now, then **delete the lock**. Python's
   `try: ... finally: ...` runs the `finally` part in every case, so the lock is deleted even if something fails.
3. If you did not: wait 0.1 s and look in Redis again, up to 50 times. When the price appears, count a hit and
   return it. If it never appears, ask the catalogue yourself.

(`time.sleep` needs an `import time` at the top of the file. If the same four lines appear twice in your code, you can
move them into a function of their own.)

Run `python3 stampede.py paneer` again: it should say `catalogue calls: 1`. (If it says `No answer on port 8000` instead, the
app could not load your file. The last lines in the app's terminal say which line stops it: chapter 6 shows how to read them.)
Press **Check**. It needs about ten seconds, because it also plays a winner that crashes.

The usual slip: checking the lock and taking it in **two** commands, first a `GET`, then a `SET`. That is chapter 2's
read-then-write race again: two requests can both see "no lock" before either of them sets it. On a computer this small it
often goes well by luck, and under real load many requests would slip through the gap. So Check also looks at the commands
that your app sends to Redis, and wants "is it free?" and "take it" in one step.
:::

:::step{type=concept title="A herd of expiries: why lifetimes need jitter"}
There is a quieter version of the same problem. It shows when several prices are cached at the same moment, for example
right after a deploy, or when the home page loads six items at once. Play that moment:

```bash run
items="rice dal mangoes eggs atta onions"
for it in $items; do redis-cli DEL price:$it > /dev/null; done
(for it in $items; do curl -sS localhost:8000/price/$it > /dev/null & done; wait)
for it in $items; do echo "$it $(redis-cli TTL price:$it)"; done
```

```text
rice 60
dal 60
mangoes 60
eggs 60
atta 60
onions 60
```

(The second line empties the cache. The third asks for all six prices at once: `&` sends each request into the background,
and `wait` waits until all have an answer. The last line prints how many seconds each price has left.)

Six prices, six identical lifetimes. Sixty seconds from now they all expire **in the same second**, so the next
visitor misses six times at once, and the catalogue gets a burst. Then they are all cached again together, with
identical lifetimes again, and a minute later the burst repeats. On a real shop with thousands of items cached
in the first second after a deploy, these bursts can last for hours.

The fix is beautifully simple: give each key a slightly **random** lifetime, called **jitter**. Say a shop signs in
thousands of people at 9 in the morning, and every session lives for 30 minutes. At half past nine they would all have to
sign in again, in the same second. With jitter, each session gets between 25 and 30 minutes:

```python
import random

r.set(f"session:{token}", customer, ex=random.randint(1500, 1800))
```

`randint(1500, 1800)` gives a random whole number from 1500 to 1800, both included. Six calls in this lab gave
`[1675, 1584, 1767, 1757, 1769, 1633]`. The expiries spread out over five minutes, the slow system sees a gentle
trickle instead of a burst, and no session lives longer than before.
:::

:::step{type=task task=jitter_ttl title="Your turn: spread out the expiries"}
In the same `price()`, store each price with a **random** lifetime between **45 and 60** seconds instead of the
fixed 60. The worst case for an old price must stay one minute. (Python's `random` module needs an `import random` at the
top of the file.)

Run the six-price commands from the step before again and look at the numbers: they should differ. Press **Check**: it
caches six prices at the same moment and compares their lifetimes.

The usual slip is a random number with decimals, such as 51.7, which `random.uniform` gives. redis-py refuses it with
`DataError: ex must be datetime.timedelta, int, or a digit string`, so every request fails with a 500. The lifetime must
be a whole number of seconds.
:::

:::step{type=try title="The stampede, tamed"}
With both tasks done, look at everything together. Set the two counters back, then the stampede first:

```bash run
redis-cli DEL stats:price:hits stats:price:misses; cd /workspace/09-stampede && python3 stampede.py paneer
```

```text
(integer) 1
30 requests for paneer: 30 answered in 1.6 s
catalogue calls: 1
```

(The first number says how many of the two counters there were to delete. Yours may be 2.) The same 30 requests, and
everyone still waits for one catalogue answer, but it is **one** call instead of thirty: one fee instead of thirty, and
no burst on the catalogue. Now six prices cached together:

```bash run
items="rice dal mangoes eggs atta onions"
for it in $items; do redis-cli DEL price:$it > /dev/null; done
(for it in $items; do curl -sS localhost:8000/price/$it > /dev/null & done; wait)
for it in $items; do echo "$it $(redis-cli TTL price:$it)"; done
```

```text
rice 49
dal 57
mangoes 55
eggs 58
atta 59
onions 47
```

The expiries are now spread out instead of landing in one second. Yours are different numbers each time, because they are
random, and two of them may be the same. That is fine: what matters is that they no longer all arrive together. Do the
counters agree with the story?

```bash run
redis-cli MGET stats:price:hits stats:price:misses
```

```text
1) "29"
2) "7"
```

29 hits: the stampede's waiters, who were served from the cache. 7 misses: the stampede's single winner, plus the six new
prices.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `SET lock NX` pick exactly one winner, even when 30 requests send it at the same instant?
:::
- [ ] redis-py sends the losers' commands again a moment later
- [ ] The last request to arrive overwrites the lock of the others
- [x] Redis runs them one after another, and only the first one finds the key missing
:::explain
Redis runs the 30 commands one after another. The first creates the key, and every later one finds it there. There is no
gap between "is the key there?" and "create it" inside one command, so two requests can never both see "not there". The
same one-at-a-time rule made `INCR` safe in chapter 2.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Prices are cached with `EX 60`. What does adding jitter (a random lifetime from 45 to 60 seconds) change about the
worst case for a stale price?
:::
- [ ] It gets worse, because some copies now live longer
- [x] Nothing: 60 seconds is still the most
- [ ] It disappears, because no copy is old any more
:::explain
The upper limit stays at 60 seconds, so the promise to the pricing team is unchanged. Jitter only spreads the
expiries out, so they do not all arrive together.
:::
:::

:::step{type=deep-dive title="Go deeper: other ways to stop a herd"}
**Serve stale while refreshing.** Some caches keep the old value a little past its lifetime, and while one
request refreshes it in the background, everyone else gets the slightly old value at once instead of waiting.
You store two times with the value: a "soft" expiry when a refresh should start, and a "hard" one for the key.

**Refresh before expiry.** A popular key can be refreshed early by a background job, so it never expires during
traffic at all. Some systems refresh with a probability that rises as the expiry approaches (a technique known as
"probabilistic early expiration" or XFetch), so that in a crowd usually exactly one request does it.

**Request coalescing inside one server.** If one app server receives 30 requests for the same missing key, it can
make one call and share the answer among its own threads, without Redis. A Redis lock is still needed across
many app servers.

**What if the winner crashes?** Play it. Take the lock by hand, like a request that crashes right after that, and then let the
crowd come:

```bash run
cd /workspace/09-stampede && redis-cli SET lock:price:paneer 1 NX EX 5; python3 stampede.py paneer
```

```text
OK
30 requests for paneer: 30 answered in 6.6 s
catalogue calls: 30
```

Everybody got an answer, so nobody waits for ever. But all 30 waited for the same five seconds, gave up together, and asked
together: the stampede only came later. A careful version does more in each round than look into the cache. Every waiter also
tries to take the lock again. When the crashed winner's lock has run out, the first one to try becomes the new winner, and the
others go on waiting for its answer. With that change, the same crowd made one call here.

**The lock here is a hint, not a guarantee.** This lock only saves work: if it ever fails (say Redis restarts
and loses it), two requests ask the catalogue, which costs a little money and nothing worse. When a lock must
**guarantee** correctness, as with a delivery slot that only one customer may book, it needs more care. That is
chapter 11.
:::

:::step{type=recap}
You can now:

- explain a cache stampede, and see one happen on your own app;
- pick exactly one winner with `SET key value NX EX seconds`, and let the others wait and re-read the cache;
- give a lock a lifetime, so a crashed winner can never block everyone;
- add jitter to lifetimes, so keys cached together do not expire together.

Next, chapter 10: counters and checks that must never be fooled by requests that arrive together.

:::photo{src="/lesson-images/redis/redis-09-notes.webp" alt="Handwritten notes about the stampede: empty cache + a crowd = stampede; SET lock NX EX 5: one winner; the rest wait and read again; jitter: EX 45 to 60, random; 30 requests, 1 call" ai="true"}
One page of notes for this chapter.
:::
:::
