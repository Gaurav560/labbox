:::step{type=story title="A window without edges"}
Pinpoint has a new endpoint, `/search`. A shop types the first letters of a city, `pu`, and gets back every place
whose name starts with them. Searching is more work than looking up one PIN code, and partners will call it on every
key press.

Chapter 2 left one problem open: with fixed windows, a partner gets twice the limit around a window's edge. For
lookups that was harmless. For something more fragile you want a promise without small print: **never more than 6 in
any 4 seconds**, wherever those 4 seconds start.

There are two classic ways to keep that promise. One is exact and remembers every request. The other remembers just
two numbers and is very nearly exact. You will build both, one for each endpoint, and see what each costs.

:::mission
Give `/pin` a sliding log, exact to the request, and `/search` a sliding window counter, nearly exact with two numbers
per key.
:::
:::

:::step{type=concept title="The sliding log: remember when" file="03-sliding-window/limiter.py" line="9-19"}
A fixed window asks "how many requests in **this** window?" A **sliding window** asks "how many requests in **the
last** 4 seconds?", measured back from this very moment. The window moves with time, so it has no edge to slip
through.

The most direct way to answer is to remember **when** each request happened. That is a **sliding log**: for each key,
a list of the times of its recent requests, oldest first. When a request arrives at time `now`:

1. Drop every time that is `WINDOW` seconds old or older: those requests no longer count.
2. Count the times that are left. If there are already `LIMIT`, refuse.
3. Otherwise, add `now` to the log and allow the request.

Look at lines 9 to 19. `_logs` maps a key to a **deque** (from Python's `collections`, pronounced "deck"): a list
that is fast to change at both ends. Times are added on the right with `append`, and the oldest is removed from the
left with `popleft`, both in constant time, however long the deque is. (A plain list's `pop(0)` has to move every
other element, so it gets slower as the list grows.) Because times are always appended in order, the oldest is
always `log[0]`.

Notice step 3: only requests that are **allowed** go into the log. A partner who keeps sending while refused does not
push its own wait further and further away; the refused requests cost nothing and change nothing.

Right now `allow()` on line 19 simply calls `allow_fixed()`, chapter 2's fixed window, kept further down the file.
:::

:::step{type=example title="Worked example: three wrong passwords"}
The same pattern on a different problem. This code is **only to read; it is not in your project**. A login page
locks an account for a while after 3 wrong passwords in any 60 seconds:

```python
import time
from collections import deque

failures = {}  # {username: deque of failure times}

def too_many_failures(user):
    now = time.time()
    log = failures.setdefault(user, deque())
    while log and log[0] <= now - 60:
        log.popleft()
    return len(log) >= 3

def record_failure(user):
    failures.setdefault(user, deque()).append(time.time())
```

`setdefault(user, deque())` returns the user's deque, creating an empty one the first time. The `while` loop drops
failures from the left as long as the oldest is 60 or more seconds old. What is left are the failures of the last
minute. Watch it, with times in seconds from the first failure:

:::trace{title="Failures for one user (3 in any 60 seconds)"}
| time | log before | dropped | log after | locked? | note |
|---|---|---|---|---|---|
| 0 | [] | | [0] | no | first failure recorded |
| 20 | [0] | | [0, 20] | no | |
| 50 | [0, 20] | | [0, 20, 50] | yes | 3 failures within 60 s |
| 65 | [0, 20, 50] | 0 | [20, 50] | no | the failure at 0 is now 65 s old |
| 75 | [20, 50] | | [20, 50] | no | still only 2 in the last minute |
:::

At 65 seconds the user may try again, and not at 60 seconds past some clock edge: exactly 60 seconds after the oldest
failure that counted.
:::

:::step{type=predict title="Guess first"}
:::question
With a sliding log (6 in any 4 seconds), a key sends 6 lookups at 3.8 s and 6 more at 4.05 s, just across a fixed
window's edge. How many of the second 6 go through?
:::
- [x] 0
- [ ] 3
- [ ] 6
:::explain
At 4.05 s the log still holds 6 times from the last 0.25 seconds, all far younger than 4 seconds. The fixed window's
edge does not exist for the log, so the second burst is refused.
:::
:::

:::step{type=try title="The edge test, before" file="03-sliding-window/limiter.py" line="19"}
Start this chapter's app. As always, it stops the app that was running before:

```bash run
cd /workspace/03-sliding-window && bash run.sh
```

Then run chapter 2's `edge.py` against it. It still sends 6 lookups just before a 4-second edge and 6 just after:

```bash run
python3 /workspace/02-fixed-window/edge.py
```

Captured with the starter:

```text
 0.00 s  just before the edge  [200, 200, 200, 200, 200, 200]
 0.25 s  just after the edge   [200, 200, 200, 200, 200, 200]
12 of 12 went through within 0.38 seconds
```

The same edge burst as in chapter 2, because `allow()` still uses the fixed window.
:::

:::step{type=task task=sliding_log title="Your turn: a sliding log for /pin"}
Make `allow()` a sliding log: at most `LIMIT` lookups in any `WINDOW` seconds, wherever those seconds start. It is the
function with the TODO on line 16 of `limiter.py`.

The worked example splits the work into two functions: one looks at the log, the other adds to it. Here `allow()` does
both, because it decides and writes down in one go. When you are done, all of this is true:

- `_logs` holds one deque for each key, with the times of the lookups that were **let through**, oldest first;
- a key that Pinpoint has never seen simply starts with an empty log;
- a time that is `WINDOW` seconds old or older is gone from the log before anything is counted;
- a lookup goes through, and `allow()` returns `True`, only when fewer than `LIMIT` times are left. Then its own time is
  added to the log;
- a refused lookup returns `False`, and its time is not added.

The line that calls `allow_fixed(key)` is no longer needed in `allow()`. Save the file and restart Pinpoint:

```bash run
cd /workspace/03-sliding-window && bash run.sh
```

Then run the edge test again:

```bash run
python3 /workspace/02-fixed-window/edge.py
```

Captured with the finished code:

```text
 0.00 s  just before the edge  [200, 200, 200, 200, 200, 200]
 0.25 s  just after the edge   [429, 429, 429, 429, 429, 429]
6 of 12 went through within 0.26 seconds
```

The first six went through and the second six were refused, although a new 4-second window had just begun: the log does
not know about windows.

Two usual slips. Adding the time **before** deciding: refused lookups then fill the log, and a key that keeps asking is
locked out for ever. And reading the log with `_logs.get(key, deque())`: for a new key that makes a deque which is never put
into `_logs`, so every lookup finds an empty log and goes through.

Press **Check**. It sends 6 lookups and 6 more across a window edge, 1.3 seconds later. Then it sends one more once the first
6 are more than 4 seconds old: that one must go through.
:::

:::step{type=concept title="When may a refused partner come back?" file="03-sliding-window/limiter.py" line="22-27"}
With a sliding log, Retry-After is no longer "until the window ends", because there is no fixed end. It is "until
the oldest request in the log is `WINDOW` seconds old": at that moment it drops out, and one place is free.

`retry_after_log()` on lines 22 to 27 does that: `log[0] + WINDOW` is when the oldest entry expires, minus `now`,
rounded up. In the edge test, the first 6 were sent at about 3.8 s, so a refusal at 4.05 s says to come back after
about 3.75 seconds, rounded up to 4.

Check yourself: a key's log holds times 10.0, 10.5, 11.0, 11.5, 12.0, 12.5 (6 entries, LIMIT 6, WINDOW 4). It is
refused at 13.2. What does Retry-After say? (The oldest, 10.0, expires at 14.0, 0.8 s away, rounded up to 1.)
:::

:::step{type=concept title="What the log costs"}
The sliding log is exact, but it remembers one time for every allowed request in the window. With `LIMIT = 6` that is
nothing. With a real limit, like 1,000 requests an hour, each busy key carries up to 1,000 times.

Measured in this lab with the finished code, for 1,000 keys:

| Limiter | What each key stores | Memory for 1,000 busy keys | Per key |
|---|---|---|---|
| Sliding log, limit 1,000 | up to 1,000 times | 33.3 MB | about 33,300 bytes |
| Sliding window counter | 2 counts | 0.23 MB | about 230 bytes |

The log needs more than 100 times the memory, and it grows with the limit: double the limit, double the log. Each
check also has to drop old times, which is more work when many expire at once. For a login page with a limit of 3 it
does not matter. For an API with a million keys and limits in the thousands, it does.
:::

:::step{type=history title="Cloudflare's two numbers"}
In 2017 Cloudflare, which protects millions of websites, launched rate limiting for all its customers and wrote down
how it worked in a blog post, "How we built rate limiting capable of scaling to millions of domains". A sliding log
for every visitor of every website was far too much memory. Instead they kept **two counts** per visitor and
estimated the rest.

Their example: a limit of 50 requests a minute. A visitor made 42 requests in the whole previous minute, and 18 so far
in the current minute, which started 15 seconds ago. The last 60 seconds therefore contain the last 45 seconds of the
previous minute and the 15 seconds of this one. Assume the previous minute's 42 requests were spread evenly; then 45
of its 60 seconds, three quarters, still count:

```text
rate = 42 x ((60 - 15) / 60) + 18
     = 42 x 0.75 + 18
     = 49.5
```

49.5 is under 50, so this request is allowed, but the visitor is right at the edge.

Is the evenly-spread assumption good enough? Cloudflare checked it against an exact log on 400 million requests from
270,000 different sources: **0.003% of requests were wrongly allowed or refused**, and the estimate was on average 6%
away from the real rate. No source under the limit was ever refused.

:::solved
**Sliding limits at the memory cost of fixed windows.** Two counts per key, no edge burst, and an answer within a few
percent.
:::
:::

:::step{type=concept title="The sliding window counter, with Pinpoint's numbers" file="03-sliding-window/limiter.py" line="30-46"}
For `/search`, Pinpoint keeps the same two counts per key in `_search` (line 32): requests let through in the current
4-second window, and in the previous one. `forget_old_search()` on lines 43 to 46 keeps exactly those two and drops
anything older.

When a search arrives, `allow_search()` needs three numbers:

1. **How far into the current window we are**, in seconds. The window started at its number times `WINDOW`, as in chapter 2.
2. **How much of the previous window still counts.** The last 4 seconds reach back into it. At the very start of a window,
   all of the previous one is inside those 4 seconds: a share of 1. One second later, three of its four seconds are: 0.75.
   At the end of the window none of it is left: 0.
3. **The estimate:** the previous window's count times that share, plus this window's count.

If the estimate has reached `LIMIT`, the search is refused and nothing is counted. Otherwise it is counted in this window
and goes through.

A key makes 6 searches at 3.0 s into a window, then searches again 0.8 s into the next one:

:::trace{title="One key's searches (LIMIT 6, WINDOW 4)"}
| time in window | previous | this | share | estimate | answer | note |
|---|---|---|---|---|---|---|
| 3.0 (window N) | 0 | 0 to 5 | 0.25 | 0 to 5 | 200 x 6 | an empty previous window |
| 0.8 (window N + 1) | 6 | 0 | 0.8 | 4.8 | 200 | 4.8 is below 6 |
| 0.8 | 6 | 1 | 0.8 | 5.8 | 200 | 5.8 is below 6 |
| 0.8 | 6 | 2 | 0.8 | 6.8 | 429 | over: refused |
:::

Only 1.8 seconds after the first 6, two more searches fit. An exact log would say 0 (all 6 are younger than 4
seconds); the counter assumes the previous window's 6 were spread over all 4 seconds, so it thinks some of them are
already old. That is the price of two numbers: an estimate, close but not exact.

Check yourself: 3 seconds into a window, the previous window had 4 searches and this one has 2. What is the estimate? (One
of the previous window's four seconds still counts, a share of 0.25: 4 x 0.25 + 2 = 3.)
:::

:::step{type=task task=sliding_counter title="Your turn: a sliding window counter for /search"}
Make `allow_search()` decide with the estimate instead of the fixed window. It is the function with the TODO on line 37 of the
starter's `limiter.py`; if you wrote the sliding log above it, it now stands a few lines lower.

When you are done, all of this is true:

- `_search` holds the number of searches that were let through, under `(key, window number)`. A count that is not there is 0;
- counts older than the previous window are gone: `forget_old_search()` does that when you give it the current window's
  number;
- the estimate is worked out from the two counts and the share, exactly as in the trace;
- a search is refused, with `False`, when the estimate is `LIMIT` or more, and then nothing is counted;
- otherwise it is counted in the current window, and `allow_search()` returns `True`.

Read the clock once and use that `now` for everything. `window_number()`, further down in the file, turns it into the
window's number. Save the file and restart Pinpoint:

```bash run
cd /workspace/03-sliding-window && bash run.sh
```

Now try the trace's moment. This command waits until 3.0 s into a window, searches 6 times, waits until 0.8 s into the next, and
searches 5 more times:

```bash run
sleep $(python3 -c "import time; print((3.0 - time.time() % 4) % 4 or 4)"); for i in $(seq 6); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: shop" "localhost:8001/search?q=pu"; done; echo; sleep $(python3 -c "import time; print((0.8 - time.time() % 4) % 4)"); for i in $(seq 5); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: shop" "localhost:8001/search?q=pu"; done; echo
```

Captured with the finished code:

```text
200 200 200 200 200 200
200 200 429 429 429
```

With the starter's fixed window, the same command printed this:

```text
200 200 200 200 200 200
200 200 200 200 200
```

The usual slip: weighting by the share that has **passed** instead of the share that is **left**. Then the previous window
counts for almost nothing right after an edge, exactly when it matters most.

Press **Check**. It runs the trace above with a fresh key, and once more with a key that sent 12 searches instead of 6. Both
must get the same 2 through, because refused searches are not counted.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which limiter should guard a "send me a sign-in code" button, where each request costs money and the limit is 3 an
hour per phone number?
:::
- [ ] The sliding window counter: it always uses less memory
- [ ] A fixed window: the edge burst does not matter
- [x] The sliding log: it is exact, and 3 times per number are little to keep
:::explain
With a limit of 3, the log stores at most 3 times per number, so its memory is no issue, and an exact answer matters
when every request costs money. A fixed window would allow 6 within a few seconds around the edge.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Halfway through a window, the previous window had 40 requests and this one has 15. The limit is 50. What is the
counter's estimate?
:::
- [ ] 15
- [x] 35
- [ ] 55
:::explain
Half of the previous window is still inside the sliding window: 40 x 0.5 = 20, plus this window's 15, is 35. Below 50,
so the request is allowed.
:::
:::

:::step{type=deep-dive title="Go deeper: choosing between the three"}
| | Fixed window | Sliding log | Sliding window counter |
|---|---|---|---|
| Stores per key | 1 count | 1 time per allowed request | 2 counts |
| Edge burst | up to 2 x the limit | none | none, within the estimate |
| Exact? | yes, per window | yes | an estimate (Cloudflare: 0.003% wrong decisions) |
| Good for | cheap, large limits | small limits on costly actions | large limits at scale |

The counter's estimate is only as good as its assumption that the previous window's requests were evenly spread. A key
that sent all 6 in the last tenth of the previous window is estimated as if they were spread out, so it gets a little
more than an exact log would allow. Cloudflare's measurement says real traffic rarely cares.

In chapter 9 you will build a sliding log again, this time in Redis, with a **sorted set**: each request is a member
scored by its time, `ZREMRANGEBYSCORE` drops the old ones and `ZCARD` counts what is left. Same idea, shared by many
servers.
:::

:::step{type=recap}
You can now:

- explain a sliding window: the last WINDOW seconds measured back from now, with no edge;
- build a sliding log with a deque, and work out its Retry-After from the oldest entry;
- build a sliding window counter from two fixed-window counts and a weight;
- compare fixed windows, logs and counters by memory and accuracy, with measured numbers.

Next, chapter 4: the token bucket, which allows bursts on purpose and keeps the average.
:::
