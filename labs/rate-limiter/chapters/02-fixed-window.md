:::step{type=story title="Per minute, please"}
Pinpoint's limiter works: 5 a second per key, and the flood is gone. Then the partners write in. A bank's nightly job
checks 300 forms at once, every night at 2:00. A shop's app looks up all of a customer's saved addresses when a page
opens, which can be 8 in one busy second and none for the next minute. "Five a second" refuses both of them, although
neither sends much over a whole day.

Real APIs usually count over longer **windows**: 60 a minute, 1,000 an hour, 10,000 a day. A longer window lets a
partner spend its share in bursts, as long as the total stays inside the limit.

In this chapter Pinpoint's window is **6 requests every 4 seconds**. That is short on purpose: you can watch several
windows go by in your terminal. Everything you learn works the same with 60 seconds or an hour.

:::mission
Count in windows of any size, see the burst that slips through at a window's edge, and tell refused partners exactly
how long to wait.
:::
:::

:::step{type=concept title="Numbering windows of any size" file="02-fixed-window/limiter.py" line="12-17"}
In chapter 1 every second was its own window, named by `int(time.time())`. For windows of `WINDOW` seconds we need
a number that stays the same for `WINDOW` seconds, then goes up by one.

**Floor division** does exactly that. `now // WINDOW` divides and rounds down, so `now // 4` stays the same for four
seconds in a row. Captured in this lab:

```text
>>> t = time.time()
>>> t, t // 4, int(t // 4), int(t // 4) * 4
1796279452.2318637 449069863.0 449069863 1796279452
```

Read the four numbers: the current Unix time; how many whole 4-second windows have passed since 1970 (as a float,
because `t` is a float); the same as an int, which is our **window number**; and that number times 4, the Unix time at
which this window **started**. Every moment from `1796279452.0` up to (not including) `1796279456.0` gets window
number `449069863`.

These windows are called **fixed windows**: they start at fixed moments on the clock (here every 4 seconds since 1970),
the same for every partner, whatever time their first request came.

Now look at lines 12 to 17 of `limiter.py`. `window_number()` still returns `int(now)`, chapter 1's one-second window.
`WINDOW = 4` on line 6 is never used, so each second gets a fresh count of 6, which is 24 every 4 seconds instead of 6.

Check yourself: with `WINDOW = 60`, which window does 10:00:59 belong to, the one with 10:00:00 or the one with
10:01:00? (The one with 10:00:00. Windows of 60 seconds since 1970 start exactly on each minute.)
:::

:::step{type=example title="Worked example: hourly reports"}
Here is the same pattern on a different problem. This code is **only to read; it is not in your project**. A
monitoring tool groups events into hours:

```python
HOUR = 3600

def hour_number(now):
    return int(now // HOUR)

def hour_start(now):
    return hour_number(now) * HOUR
```

`hour_number` counts whole hours since 1970. `hour_start` turns the number back into the Unix time the hour began. Three
events a little apart:

:::trace{title="Which hour does each event belong to?"}
| now (Unix time) | now // 3600 | hour_number | hour_start | note |
|---|---|---|---|---|
| 1796277599.5 | 498965.0 | 498965 | 1796274000 | half a second before 06:00 UTC |
| 1796277600.0 | 498966.0 | 498966 | 1796277600 | 06:00:00 UTC: a new hour, a new number |
| 1796281199.9 | 498966.0 | 498966 | 1796277600 | 06:59:59.9: still the same hour |
| 1796281200.0 | 498967.0 | 498967 | 1796281200 | 07:00:00: the next hour |
:::

Half a second apart, the first two events land in different hours; almost an hour apart, the second and third share one.
That is what "fixed" means: the edges are on the clock, not where the events happen to be.
:::

:::step{type=predict title="Guess first"}
:::question
With the starter's `window_number()` (one-second windows) and `LIMIT = 6`, a partner sends 8 lookups spread over 2
seconds, starting at the beginning of a 4-second window. How many go through?
:::
- [ ] 4
- [ ] 6
- [x] 8
:::explain
Spread over 2 seconds, the 8 lookups fall into two different one-second windows, about 4 in each, and each window
allows 6. With true 4-second windows they would all share one count, and only 6 would go through.
:::
:::

:::step{type=try title="See the one-second windows" file="02-fixed-window/limiter.py" line="17"}
Stop chapter 1's app and start this chapter's. Each chapter folder has its own `run.sh`, and it always stops the app
that was running before:

```bash run
cd /workspace/02-fixed-window && bash run.sh
```

This command first sleeps until the next 4-second window starts, then sends 8 lookups, a quarter of a second apart:

```bash run
sleep $(python3 -c "import time; print(4 - time.time() % 4 + 0.1)"); for i in $(seq 8); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: dev" localhost:8001/pin/411001; sleep 0.25; done; echo
```

Captured with the starter:

```text
200 200 200 200 200 200 200 200
```

All 8 within 2 seconds of one window. (`time.time() % 4` is the remainder after dividing by 4: how far into the
current window we are. `4 - that + 0.1` is how long until a tenth of a second after the next window starts.)
:::

:::step{type=task task=window_any_size title="Your turn: windows of WINDOW seconds"}
Make `window_number()` number windows of `WINDOW` seconds, so that all requests in the same 4 seconds share one count. It
is the function with the TODO on line 14 of `limiter.py`.

When you are done, all of this is true:

- it returns an int: how many whole windows of `WINDOW` seconds have passed since 1970;
- every moment inside one window gives the same number, and the next window gives the next number;
- it uses the name `WINDOW`. Somebody who writes `WINDOW = 60` on line 6 gets windows of a minute, and changes nothing else.

`allow()` already calls this function, so there is nothing else to do. Save the file and restart Pinpoint:

```bash run
cd /workspace/02-fixed-window && bash run.sh
```

Then send the eight lookups of the try step again:

```bash run
sleep $(python3 -c "import time; print(4 - time.time() % 4 + 0.1)"); for i in $(seq 8); do curl -s -o /dev/null -w "%{http_code} " -H "X-API-Key: dev" localhost:8001/pin/411001; sleep 0.25; done; echo
```

Captured with the finished code:

```text
200 200 200 200 200 200 429 429
```

Six, then two refusals: one count for all 4 seconds.

The usual slip: `int(now / WINDOW * WINDOW)`, which multiplies back and gives `int(now)` again. Read it aloud: the
window **number** is how many windows, not when the window starts.

Press **Check**. It sends 4 lookups at the start of a window and 4 more 2.2 seconds later, then one in the next window. Requests
cannot show the number itself, so Check also reads your function and works out what it gives, with `WINDOW = 4` and with 60.
:::

:::step{type=concept title="The burst at the edge" file="02-fixed-window/edge.py" line="22-33"}
Fixed windows have one well-known weakness. Each window starts with a fresh count, whatever happened a moment before.
So a partner can use the whole limit at the very end of one window, and the whole limit again at the very start of
the next.

`edge.py` does exactly that. Lines 22 to 33: it waits until 0.2 seconds before a window edge, sends 6 lookups, waits
until just after the edge, and sends 6 more. Run it (it waits up to 8 seconds for its edge first):

```bash run
python3 /workspace/02-fixed-window/edge.py
```

Captured with the finished code:

```text
 0.00 s  just before the edge  [200, 200, 200, 200, 200, 200]
 0.25 s  just after the edge   [200, 200, 200, 200, 200, 200]
12 of 12 went through within 0.38 seconds
```

The limit says 6 every 4 seconds, and 12 went through in 0.38 seconds: **twice the limit, in under a tenth of the
window**. Here is the count as the windows see it:

:::trace{title="One key around a window edge (LIMIT 6, WINDOW 4)"}
| time | window | count after | answer | note |
|---|---|---|---|---|
| 3.80 s to 3.92 s | N | 1 to 6 | 200 x 6 | the end of one window |
| 4.00 s | N + 1 | 0 | | a new window starts with a fresh count |
| 4.05 s to 4.17 s | N + 1 | 1 to 6 | 200 x 6 | the full limit again |
:::

Bursts at a window's start happen without anyone planning them, too. Indian Railways sells **Tatkal** tickets, its
last-minute quota, from 10:00 for AC classes and 11:00 for the others, one day before the journey. Thousands of people
are ready at 10:00:00 exactly, so the booking system sees an enormous burst in the first seconds of a window and
little after. The photo shows the same thing at a station counter.

:::photo{src="/lesson-images/rate-limiter/queue.webp" alt="A crowd of men and one woman in a yellow sari pressed around a railway ticket counter window, a timetable board above" credit="David Brossard" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3ATicket_Queue_-_Bharatpur_Junction_Railway_Station_-_India_%284609964299%29.jpg"}
A ticket queue at Bharatpur Junction. When a window opens at a fixed moment, everyone arrives at once.
:::

Is the edge burst a problem? It depends on what the limit protects. Pinpoint's database can take 250 lookups a second,
so 12 of them in 0.38 seconds do no harm. But the edge comes at the same moment for everybody. If 20 partners do this
together, 240 lookups arrive in those 0.38 seconds, and the database can answer 95 in that time. And a limit that
protects something fragile, like an SMS provider or a password check, may need a window without edges even for one
partner. That is chapter 3.
:::

:::step{type=concept title="A Retry-After that is exactly right" file="02-fixed-window/limiter.py" line="28-32"}
`retry_after()` on lines 28 to 32 says `1` every time. With 4-second windows that is wrong: a partner refused half a
second into a window waits 1 second, tries again, is refused again, waits again, and so on for 3.5 seconds. Each try
is a wasted request, and a partner whose code gives up after three tries gives up for nothing.

The end of the window is easy to work out, because the windows are numbered. The current one has the number
`window_number(now)`, and it started at that number times `WINDOW`: the worked example's `hour_start`, with 4 seconds
instead of an hour. It ends at the moment the **next** window starts. The seconds left are that moment minus `now`.

Retry-After must be a **whole** number of seconds, because HTTP allows no fractions in it. So we round, and we round
**up**. Python's `math.ceil` does that: `math.ceil(3.56)` is 4. Rounding down to 3 would send the partner back 0.56 seconds early,
into the same window, to be refused once more. Waiting a fraction too long costs a partner almost nothing; coming back
too early costs a refusal. (`too_many()` in `app.py`, lines 36 to 38, puts exactly the number that `retry_after()` returns
into the header. The rounding is yours to do.)

Check yourself: refused 2.4 seconds into a 4-second window, what should Retry-After say? (1.6 seconds are left, so 2.)
:::

:::step{type=task task=retry_after_exact title="Your turn: Retry-After until the window ends"}
Make `retry_after()` say how many whole seconds are left until the current window ends. The TODO is on line 30 of
`limiter.py`.

When you are done, all of this is true:

- half a second into a 4-second window it returns 4, and 2.4 seconds into it, 2;
- the answer is always a whole number, rounded up, so a client that waits that long is never early;
- it is never 0. Even at the very end of a window a little time is left, and that rounds up to 1.

You have all the pieces: the current time, `window_number()` from your last task, `WINDOW` and `math.ceil`.

Save the file and restart Pinpoint:

```bash run
cd /workspace/02-fixed-window && bash run.sh
```

This command waits for a new window, uses up a key's six lookups, prints how far into the window we are, and then shows
the refusal:

```bash run
sleep $(python3 -c "import time; print(4 - time.time() % 4 + 0.1)"); for i in $(seq 6); do curl -s -o /dev/null -H "X-API-Key: carol" localhost:8001/pin/411001; done; python3 -c "import time; print(round(time.time() % 4, 2), 's into the window')"; curl -si -H "X-API-Key: carol" localhost:8001/pin/411001 | grep -iE "^HTTP|retry-after|detail"
```

Captured with the finished code:

```text
0.26 s into the window
HTTP/1.1 429 Too Many Requests
retry-after: 4
{"detail":"Too many requests: at most 6 every 4 seconds."}
```

At 0.26 seconds into the window, 3.74 seconds are left, rounded up to 4.

The usual slip: reading `time.time()` twice, once for the window and once for the subtraction. A new window can begin
between the two readings, and then the difference is wrong. Read it once and use the same `now` for both.

Press **Check**. It is refused at two different points in a window and reads Retry-After each time. Then it reads your function,
because two refusals cannot show a clock that is read twice, or a 4 in the place of `WINDOW`.
:::

:::step{type=concept title="Forgetting old windows" file="02-fixed-window/limiter.py" line="35-38"}
In chapter 1, `_counts` gained an entry for every key in every second and never lost one. How much does that matter?
Measured in this lab: one million counts like `("key-42", 1796279452): 3` take **178 MB**, about **178 bytes each**.

Now imagine 1,000 partners, each making at least one request every second. That is 1,000 new counts a second, 86.4
million a day (1,000 x 86,400 seconds), about 15 GB of memory a day, for numbers nobody will ever read again. A server
with 4 GB of memory would be full after about six hours.

`forget_old_windows()` on lines 35 to 38 is already written for you. Every time `allow()` runs, it deletes the counts
of windows older than the current one: once a window is over, its count can never change a decision again. It builds a
list of old keys first and deletes them after, because Python refuses to change a dict's size while you are looping
over it.

Notice the cost: every request loops over every count in the dict. With a few hundred active keys that takes
microseconds; with a million it would be slow. Real limiters clean up in the background or, as you will see in
chapter 5, let Redis delete old counts by itself.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A limit says 100 requests per minute in fixed windows. What is the most one partner can get through in any 2 seconds?
:::
- [ ] 3
- [ ] 100
- [x] 200
:::explain
100 in the last second of one minute and 100 in the first second of the next: twice the limit, because each window
starts its count from zero.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
45.2 seconds into a 60-second window, a partner is refused. What should Retry-After say?
:::
- [ ] 14
- [x] 15
- [ ] 60
:::explain
14.8 seconds are left, rounded up to 15. With 14, the partner would come back 0.8 seconds too early and be refused
again; with 60, it would wait 45 seconds longer than needed.
:::
:::

:::step{type=deep-dive title="Go deeper: fixed windows in production"}
Fixed windows are very common because they are the cheapest: one number per key per window, and nothing to clean up if
the store deletes old keys by itself. Redis's own documentation shows this pattern, with
`INCR` on a key named after the client and the current second, and you will build it in chapter 5.

Their edges have one more effect worth knowing. If many clients are refused near the start of a window and all wait
exactly until the next window, they all come back at the same moment, and the next window starts with a burst. Two
common fixes: windows that start when each key's first request arrives (so different keys have different edges), and
clients that add a little random time to their wait, called **jitter** (chapter 8).

A limit's size and its window are chosen together. "60 a minute" and "1 a second" allow the same average, but the
first allows a burst of 60 and the second never more than 1. Choose the window from the burst you can accept.
:::

:::step{type=recap}
You can now:

- number fixed windows of any size with floor division, and say when the current window started and ends;
- explain and show the edge burst: up to twice the limit in a moment around a window's edge;
- send a Retry-After that is exactly the seconds left, rounded up;
- explain why old counts must be forgotten, with the memory they would cost.

Next, chapter 3: sliding windows, which have no edges at all.
:::
